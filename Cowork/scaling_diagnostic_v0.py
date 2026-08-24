"""scaling_diagnostic_v0 — one axis for throughput, latency, index growth, answers.

Every prior measurement in this lab lived in its own run with its own config:
ingest rate here, held-out accuracy there, fabric throughput somewhere else.
This harness puts them on ONE axis (training tokens N) so the trade is
visible: what does another token buy, and what does it cost to hold.

Three paths, measured identically:
  dict    reference Memory, K=8   — the semantics of record
  tensor  TensorMemory, K=3       — hash-free sorted (khi,klo) + searchsorted
  fabric  DualRailBatch           — the physical register, work per token

Each configuration runs in ITS OWN PROCESS so peak RSS is a measurement
rather than an estimate. Latency is reported as p50/p99 over a fixed query
set, not a mean, because the mean hides the ladder's backoff behaviour.

The corpus is the verified store slice: gpt2 ids, u16 packed, byte-exact
provenance to caslo_bits/store10bt (9,939,175,715 tokens, bijection_fail=0).
"""
import json, os, resource, subprocess, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
for cand in (os.path.join(HERE, "..", "Anthropic"), "/tmp/mw", os.path.join(HERE, "..")):
    if os.path.isdir(os.path.join(cand, "euclid")):
        ROOT = cand; sys.path.insert(0, cand); break
RES = os.path.join(ROOT, "euclid", "results")
OUT = os.path.join(HERE, "results"); os.makedirs(OUT, exist_ok=True)
BITS = os.path.join(RES, "slice40m.bits")
MAN = os.path.join(RES, "manifest_head.jsonl")
HELD = 20000            # held-out tail, never trained on
NQ = 300                # cloze questions
GAPS = (4000,)

from euclid.bench import rss_mb, pctl as pct, guard_holdout

# ------------------------------------------------------------------ workers
def work_tensor(N):
    from euclid.corpus.store import BitsCorpus
    from euclid.tensor.memory import TensorMemory
    from euclid.tensor.fold import fold_windows
    K = 3
    corp = BitsCorpus(BITS, MAN)
    guard_holdout(N, corp.n_tokens, HELD)
    held = np.array(list(corp.tokens(corp.n_tokens - HELD, HELD)), dtype=np.int64)
    ids = np.array(list(corp.tokens(0, N)), dtype=np.int64)
    r0 = rss_mb(); t0 = time.time()
    tm = TensorMemory(K=K).build(ids)
    build_s = time.time() - t0
    r1 = rss_mb()
    entries = int(sum(len(tm.orders[k]["khi"]) for k in range(1, K + 1)))
    keys = {}
    for k in range(1, K + 1):
        khi, klo = tm.orders[k]["khi"], tm.orders[k]["klo"]
        keys[k] = int(np.count_nonzero(np.diff(khi.astype(np.int64)) |
                                       np.diff(klo.astype(np.int64))) + 1)
    lo = {k: fold_windows(held, k)[0] for k in range(1, K + 1)}
    hi = {k: fold_windows(held, k)[1] for k in range(1, K + 1)}
    top1 = top8 = served = steps = 0
    lat = []
    for i in range(K, len(held) - 1):
        steps += 1
        actual = int(held[i + 1])
        q0 = time.perf_counter()
        for k in range(K, 0, -1):
            r = tm.lookup(k, lo[k][i], hi[k][i])
            if r is None:
                continue
            nxt, cnt = r
            served += 1
            order = np.lexsort((nxt, -cnt))
            if int(nxt[order[0]]) == actual:
                top1 += 1
            if actual in set(int(x) for x in nxt[order[:8]]):
                top8 += 1
            break
        lat.append((time.perf_counter() - q0) * 1e6)
    return dict(path="tensor", K=K, N=N, build_s=round(build_s, 2),
                build_tok_per_s=int(N / build_s), rss_mb=r1, rss_build_mb=r1 - r0,
                bytes_per_token=round(r1 * 1024 * 1024 / N, 1),
                entries=entries, keys=keys, steps=steps, served=served,
                top1_pct=round(100 * top1 / steps, 2), top8_pct=round(100 * top8 / steps, 2),
                lat_p50_us=round(pct(lat, 50), 1), lat_p99_us=round(pct(lat, 99), 1),
                lat_mean_us=round(float(np.mean(lat)), 1))

def work_dict(N):
    from euclid.corpus.store import BitsCorpus
    from euclid.experiments.fineweb_ingest import ingest
    from euclid.memory.retrieve import retrieve
    from euclid.generation.model import seed_state, build_overlay
    K = 8
    r0 = rss_mb()
    M, st = ingest(N, K, BITS, MAN)
    r1 = rss_mb()
    corp = BitsCorpus(BITS, MAN)
    held = list(corp.tokens(corp.n_tokens - HELD, HELD))
    # cloze items from the held-out tail: last content token of a window
    rng = np.random.default_rng(11)
    items = []
    while len(items) < NQ:
        i = int(rng.integers(64, len(held) - 2))
        q, gold = held[i - 24:i], held[i]
        if len(q) == 24:
            items.append((q, gold))
    top1 = top8 = served = 0
    lat, ties, cands = [], [], []
    for q, gold in items:
        t0 = time.perf_counter()
        stt = seed_state(list(q))
        r = retrieve(stt, M, None)
        lat.append((time.perf_counter() - t0) * 1e6)
        c = r["candidates"]
        if not c:
            continue
        served += 1
        cmax = max(c.values())
        ties.append(sum(1 for v in c.values() if v == cmax))
        cands.append(len(c))
        ranked = [t for t, _ in sorted(c.items(), key=lambda kv: (-kv[1], kv[0]))]
        if ranked[0] == gold:
            top1 += 1
        if gold in ranked[:8]:
            top8 += 1
    return dict(path="dict", K=K, N=N, build_s=st["seconds"],
                build_tok_per_s=st["tok_per_s"], rss_mb=r1, rss_build_mb=r1 - r0,
                bytes_per_token=round(r1 * 1024 * 1024 / N, 1),
                entries=int(sum(st["orders"].values())), keys=st["orders"],
                docs=st["docs"], steps=NQ, served=served,
                top1_pct=round(100 * top1 / NQ, 2), top8_pct=round(100 * top8 / NQ, 2),
                tie_rate=round(float(np.mean([t > 1 for t in ties])) * 100, 1) if ties else None,
                mean_candidates=round(float(np.mean(cands)), 2) if cands else 0,
                lat_p50_us=round(pct(lat, 50), 1), lat_p99_us=round(pct(lat, 99), 1),
                lat_mean_us=round(float(np.mean(lat)), 1))

def work_fabric(B):
    from euclid.tensor.dualrail import DualRailBatch
    from euclid.algebra.fibonacci import F, L
    rng = np.random.default_rng(7)
    STEPS = 256
    dr = DualRailBatch(B)
    FT = np.array([F(i + 2) for i in range(45)], dtype=np.int64)
    LT = np.array([L(i + 2) for i in range(45)], dtype=np.int64)
    ks = rng.integers(0, 40, size=(STEPS, B))
    r0 = rss_mb(); t0 = time.time()
    for s in range(STEPS):
        m = (np.uint64(1) << ks[s].astype(np.uint64))
        dr.deposit(m, FT[ks[s]], LT[ks[s]])
    dt = time.time() - t0
    g = dr.gates()
    return dict(path="fabric", B=B, steps=STEPS, deposits=STEPS * B,
                sec=round(dt, 3), tok_per_s=int(STEPS * B / dt),
                carries_per_tok=round(float(dr.carries.sum()) / (STEPS * B), 3),
                splits_per_tok=round(float(dr.splits.sum()) / (STEPS * B), 3),
                rss_mb=rss_mb(), rss_delta_mb=rss_mb() - r0,
                lit_mean=round(float(np.mean([bin(int(x)).count("1") for x in dr.w])), 2),
                gates=g)

def work_tokenization(N):
    """What the tokens ARE: weight, depth, and the encoding cost, measured on
    the slice rather than quoted from the store metrics."""
    from euclid.corpus.store import BitsCorpus
    from euclid.algebra.zeckendorf import encode_value
    from euclid.algebra.fold import fibcode
    corp = BitsCorpus(BITS, MAN)
    ids = np.array(list(corp.tokens(0, N)), dtype=np.int64)
    vocab = int(ids.max()) + 1
    w = np.zeros(vocab, dtype=np.int64); d = np.zeros(vocab, dtype=np.int64)
    fl = np.zeros(vocab, dtype=np.int64)
    for t in range(vocab):
        sh = encode_value(t + 1)
        w[t] = len(sh); d[t] = sh[-1]
        fl[t] = fibcode(t)[1]
    cnt = np.bincount(ids, minlength=vocab).astype(np.int64)
    tot = int(cnt.sum())
    p = cnt[cnt > 0] / tot
    H0 = float(-(p * np.log2(p)).sum())
    used = int((cnt > 0).sum())
    return dict(path="tokenization", N=N, tokenizer="gpt2 (tiktoken)",
                vocab_declared=50257, distinct_ids_used=used,
                max_id=int(ids.max()),
                mean_weight=round(float((w[ids]).mean()), 3),
                max_weight=int(w[ids].max()),
                mean_depth=round(float((d[ids]).mean()), 3),
                max_depth=int(d[ids].max()),
                W_star=int(d[ids].max()) - 1,
                fibcode_bits_per_token=round(float(fl[ids].mean()), 3),
                u16_bits_per_token=16.0, H0_bits=round(H0, 3),
                store_bytes_per_token=2.0,
                depth_hist={int(k): int(v) for k, v in
                            zip(*np.unique(d[ids], return_counts=True))},
                weight_hist={int(k): int(v) for k, v in
                             zip(*np.unique(w[ids], return_counts=True))})

WORK = dict(tensor=work_tensor, dict=work_dict, fabric=work_fabric,
            tokenization=work_tokenization)

if __name__ == "__main__":
    if len(sys.argv) == 3:                      # worker mode
        print("@@" + json.dumps(WORK[sys.argv[1]](int(sys.argv[2]))))
        sys.exit(0)
    jobs = ([("tokenization", 4_000_000)]
            + [("dict", n) for n in (250_000, 500_000, 1_000_000, 2_000_000)]
            + [("tensor", n) for n in (500_000, 1_000_000, 2_000_000, 4_000_000,
                                       8_000_000, 16_000_000, 20_900_000)]
            + [("fabric", b) for b in (16, 256, 1024, 4096, 16384)])
    rows = []
    for mode, n in jobs:
        t0 = time.time()
        p = subprocess.run([sys.executable, __file__, mode, str(n)],
                           capture_output=True, text=True, timeout=3600)
        line = [l for l in p.stdout.splitlines() if l.startswith("@@")]
        if not line:
            print(f"FAIL {mode} {n}: {p.stderr.strip()[-300:]}"); continue
        r = json.loads(line[0][2:]); r["wall_s"] = round(time.time() - t0, 1)
        rows.append(r)
        keep = {k: v for k, v in r.items() if k not in
                ("keys", "depth_hist", "weight_hist", "gates")}
        print(json.dumps(keep))
    json.dump(dict(
        corpus=dict(slice_bits=BITS, slice_bytes=os.path.getsize(BITS),
                    slice_tokens=os.path.getsize(BITS) // 2,
                    store_tokens=9_939_175_715, store_docs=9_667_613,
                    store_bytes=19_878_351_430,
                    dataset="HuggingFaceFW/fineweb-edu sample-10BT",
                    filter="len>=200 and >=80% alpha/space",
                    encoder="gpt2 (tiktoken)", bijection_fail=0,
                    held_out_tail=HELD),
        rows=rows), open(os.path.join(OUT, "scaling_diagnostic.json"), "w"), indent=1)
    print("wrote results/scaling_diagnostic.json")
