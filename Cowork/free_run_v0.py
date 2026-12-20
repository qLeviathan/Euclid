"""free_run_v0 — Gate M-2: closed-loop generation, fully instrumented.

DEFINITIONS (variables first).
  t        sequence position within one run (prompt tokens then emissions)
  y_t      the token emitted at step t (spaces and punctuation are tokens
           like any other and are retained in every trace)
  B        the run's packed frame sequence; the ordered state of record
  N_t      the canonical register after committing y_t (fibbinary mask)
  Q_t      the incoming redundant occupancy: the shell multiset deposited
           at step t = live register shells + the token's payload shells,
           BEFORE relaxation
  (n, d)   one rewrite event: rule fired at shell n during relaxation pass d
  F_t,L_t  the register's Fibonacci and Lucas coordinates after commit
           (exact integers on the two rails)
  arm      which store served the candidates: live / longterm / pool / none

ARCHITECTURE FROZEN. The resolver is the existing law — highest serving
order, then count descending, then smallest token id — with the pooled
(delta-from-max-F, depth-1) key consulted ONLY when the exact ladder returns
no candidates at any order. Geometry is measured, never consulted.

SEPARATION MAINTAINED. Three objects per step, none conflated:
  ordered state      = B (append-only; frame span of each emission recorded)
  redundant occupancy= Q_t (pre-relaxation multiset)
  canonical projection = N_t (post-relaxation register)
Distinct histories can share N_t; provenance lives in B and the event trace.

OUTPUTS
  results/free_run/summary.json      run-level metrics + replay verdict
  results/free_run/trace.ndjson.gz   one record per token: t, y, arm, order,
      candidates, tie class, Q (multiset), events [(rule, n, d)...],
      register before/after masks, changed cells, F and L coordinates,
      tape bit length and the emitted frame's span
The trace reconstructs the (n,d) heat map, shell-to-shell edge graph, and
cascade graph without re-running anything.
"""
import gzip, json, os, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
for cand in (os.path.join(HERE, "..", "Anthropic"), "/tmp/mw", os.path.join(HERE, "..")):
    if os.path.isdir(os.path.join(cand, "euclid")):
        sys.path.insert(0, cand); break

from euclid.memory.store import Memory
from euclid.memory.retrieve import retrieve
from euclid.generation.model import seed_state
from euclid.algebra.zeckendorf import encode_value, SHELL_LO
from euclid.algebra.fold import fibcode
from euclid.algebra.fibdelta import pool_id
from euclid.algebra.fibonacci import F, L
from euclid.structure.fabric import settle
from euclid.structure.index import fold_key
from euclid.bench import guard_holdout
from euclid.corpus import tokenizer as tok

CORPUS = "/tmp/mw/corpus/slice800m.bits"
OUT = os.path.join(HERE, "results", "free_run")
os.makedirs(OUT, exist_ok=True)
N_TRAIN = 2_000_000
PROMPT_AT = 5_000_000          # held-out region for prompts
PROMPT_LEN = 64
STEPS = 256
K, KP = 8, 4                   # exact ladder depth; pooled ladder depth
OVERLAY_EVERY = 32             # rebuild the live overlay each 32 emissions


def build_pool_memory(train, vocab):
    pid = [pool_id(u + 1, 1) for u in range(vocab)]
    tabs = [dict() for _ in range(KP + 1)]
    codes = {}
    stream = [pid[u] for u in train]
    for i in range(len(stream) - 1):
        nxt = train[i + 1]
        bits = 0; length = 0
        for k in range(1, KP + 1):
            j = i + 1 - k
            if j < 0:
                break
            c = codes.get(stream[j])
            if c is None:
                c = fibcode(stream[j]); codes[stream[j]] = c
            bits = c[0] | (bits << c[1]); length += c[1]
            d = tabs[k].setdefault((bits, length), {})
            d[nxt] = d.get(nxt, 0) + 1
    return pid, tabs, codes


def pool_lookup(ctx, pid, tabs, codes):
    pctx = [pid[u] for u in ctx]
    for k in range(min(KP, len(pctx)), 0, -1):
        bits = 0; length = 0
        for u in reversed(pctx[-k:]):
            c = codes.get(u)
            if c is None:
                c = fibcode(u); codes[u] = c
            bits = c[0] | (bits << c[1]); length += c[1]
        d = tabs[k].get((bits, length))
        if d:
            return d, k
    return None, 0


def run_one(prompt, M, pid, tabs, pcodes, sink):
    st = seed_state(list(prompt))
    ov = Memory(K); ov.observe(list(prompt))
    ctx = list(prompt)
    reg = 0
    arms = {"live": 0, "longterm": 0, "pool": 0}
    for step in range(STEPS):
        r = retrieve(st, M, ov)
        cands, arm, order = r["candidates"], r["tier"], r["order"]
        if not cands:
            got, k = pool_lookup(ctx, pid, tabs, pcodes)
            if got:
                cands, arm, order = got, "pool", k
        if not cands:
            sink(dict(t=len(ctx), halt="no candidates on any arm"))
            break
        cmax = max(cands.values())
        tie = sum(1 for v in cands.values() if v == cmax)
        y = min(u for u, v in cands.items() if v == cmax)
        arms[arm] += 1
        # ---- physical commit: deposit Q, relax, record every event
        tok_shells = encode_value(y + 1)
        live = [k2 for k2 in range(SHELL_LO, SHELL_LO + 64)
                if (reg >> (k2 - SHELL_LO)) & 1]
        Q = sorted(live + tok_shells)
        events = []
        res = settle(Q, events=events)
        assert res["omega_valid"] and res["f_conserved"]
        before = reg
        reg = 0
        for k2 in res["shells"]:
            assert k2 - SHELL_LO < 64, f"register overflow at shell {k2}"
            reg |= 1 << (k2 - SHELL_LO)
        cb, cl = fibcode(y)
        frame_start = st.tape_len
        st = st.commit(y)
        ctx.append(y)
        sink(dict(
            t=len(ctx) - 1, y=y,
            arm=arm, order=order, n_cands=len(cands), tie=tie,
            Q=Q, events=events, depth=(max(e[2] for e in events) if events else 0),
            reg_before=f"{before:x}", reg_after=f"{reg:x}",
            lit=bin(reg).count("1"),
            cells_changed=bin(before ^ reg).count("1"),
            F_coord=res["f_value"], L_coord=res["l_value"],
            tape_bits=st.tape_len, frame=[frame_start, st.tape_len - 1]))
        if (step + 1) % OVERLAY_EVERY == 0:
            ov = Memory(K); ov.observe(ctx)
    return ctx[len(prompt):], arms


def loop_period(gen, pmax=96):
    """The smallest period p <= pmax such that the final 3p symbols are
    p-periodic; 0 when no such period exists. A measurement of the
    repetition attractor, defined on the emitted sequence alone."""
    n = len(gen)
    for p in range(1, min(pmax, n // 3) + 1):
        tail = gen[n - 3 * p:]
        if all(tail[i] == tail[i + p] for i in range(2 * p)):
            return p
    return 0


def novelty(gen, train8):
    """novel-8gram rate and longest verbatim run, via binary search over a
    SORTED uint8 view of the training 8-grams (32 MB, not a 600 MB set)."""
    if len(gen) < 8:
        return 1.0, 0
    g = np.asarray(gen, dtype=np.uint16)
    win = np.lib.stride_tricks.sliding_window_view(g, 8)
    keys = np.ascontiguousarray(win).view(np.dtype((np.void, 16))).ravel()
    idx = np.searchsorted(train8, keys)
    idx = np.clip(idx, 0, len(train8) - 1)
    seen = train8[idx] == keys
    novel = 1.0 - float(seen.mean())
    longest = run = 0
    for s_ in seen:
        run = run + 1 if s_ else 0
        longest = max(longest, run)
    return novel, (longest + 7 if longest else 0)


if __name__ == "__main__":
    n_prompts = int(sys.argv[1]) if len(sys.argv) > 1 else 500
    mm = np.memmap(CORPUS, dtype=np.uint16, mode="r")
    guard_holdout(N_TRAIN, PROMPT_AT, 0)
    train = [int(x) for x in mm[:N_TRAIN]]
    vocab = 50257
    t0 = time.time()
    M = Memory(K=K).observe(train)
    pid, tabs, pcodes = build_pool_memory(train, vocab)
    ta = np.asarray(train, dtype=np.uint16)
    tw = np.lib.stride_tricks.sliding_window_view(ta, 8)
    train8 = np.sort(np.ascontiguousarray(tw).view(
        np.dtype((np.void, 16))).ravel())
    build_s = time.time() - t0

    tracef = gzip.open(os.path.join(OUT, "trace.ndjson.gz"), "wt")
    runs = []
    t0 = time.time()
    for p in range(n_prompts):
        a = PROMPT_AT + p * (PROMPT_LEN * 4)
        prompt = [int(x) for x in mm[a:a + PROMPT_LEN]]
        rec = {"p": p}
        tracef.write(json.dumps({"run": p, "prompt": prompt}) + "\n")
        gen, arms = run_one(prompt, M, pid, tabs, pcodes,
                            lambda d: tracef.write(json.dumps(
                                {"run": p, **d}, separators=(",", ":")) + "\n"))
        nov, longest = novelty(gen, train8)
        runs.append(dict(p=p, emitted=len(gen), arms=arms,
                         novel8=round(nov, 4), longest_verbatim=longest,
                         loop_period=loop_period(gen),
                         distinct_ratio=round(len(set(gen)) / max(1, len(gen)), 3),
                         text_head=tok.decode(gen[:48])[:160]))
        if (p + 1) % 50 == 0:
            print(f"{p+1}/{n_prompts} runs  "
                  f"({(time.time()-t0)/(p+1):.2f}s/run)", flush=True)
    tracef.close()
    # ---- determinism: replay the first 10 prompts, byte-compare
    replay_ok = True
    for p in range(min(10, n_prompts)):
        a = PROMPT_AT + p * (PROMPT_LEN * 4)
        prompt = [int(x) for x in mm[a:a + PROMPT_LEN]]
        g1, _ = run_one(prompt, M, pid, tabs, pcodes, lambda d: None)
        g2, _ = run_one(prompt, M, pid, tabs, pcodes, lambda d: None)
        replay_ok &= (g1 == g2)
    em = [r["emitted"] for r in runs]
    summary = dict(
        prompts=n_prompts, steps_requested=STEPS, train_tokens=N_TRAIN,
        build_s=round(build_s, 1),
        full_length_runs=sum(1 for e in em if e == STEPS),
        full_length_rate=round(sum(1 for e in em if e == STEPS) / len(em), 4),
        emitted_mean=round(float(np.mean(em)), 1),
        arms_total={k: int(sum(r["arms"][k] for r in runs))
                    for k in ("live", "longterm", "pool")},
        novel8_mean=round(float(np.mean([r["novel8"] for r in runs])), 4),
        novel8_median=round(float(np.median([r["novel8"] for r in runs])), 4),
        longest_verbatim_max=int(max(r["longest_verbatim"] for r in runs)),
        longest_verbatim_median=int(np.median([r["longest_verbatim"] for r in runs])),
        distinct_ratio_mean=round(float(np.mean([r["distinct_ratio"] for r in runs])), 3),
        replay_exact_10=bool(replay_ok),
        looping_runs=sum(1 for r in runs if r["loop_period"] > 0),
        loop_free_rate=round(sum(1 for r in runs if r["loop_period"] == 0)
                             / len(runs), 4),
        seconds=round(time.time() - t0, 1),
        runs=runs)
    json.dump(summary, open(os.path.join(OUT, "summary.json"), "w"), indent=1)
    print(json.dumps({k: v for k, v in summary.items() if k != "runs"}, indent=1))
