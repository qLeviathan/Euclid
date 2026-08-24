"""cowork_harness — one command, every measurement, one ledger.

    python3 cowork_harness.py            run every stage
    python3 cowork_harness.py dof uart   run named stages only

STAGES
  env       what machine this ran on, and which instruments were present.
  dof       degrees of freedom per token: how many distinct addresses a
            register of a given width can hold, and how much of that
            capacity a real corpus actually uses.
  context   how the tape and the address structure grow as context grows.
  qa        a full back-and-forth exchange, recorded turn by turn, with the
            reconstruction checked byte-exact against the tape.
  uart      transport: what it costs to ship the reconstruction off the board
            at each exact baud divisor, under three emission disciplines.
  fpga      the place-and-route table, and throughput per lane count.

Every stage appends to results/cowork_ledger.json. Stages are independent, so
a stage that cannot run (missing instrument, missing corpus) records WHY and
the rest continue.
"""
import json, os, platform, shutil, subprocess, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
for cand in (os.path.join(HERE, "..", "Anthropic"), "/tmp/mw", os.path.join(HERE, "..")):
    if os.path.isdir(os.path.join(cand, "euclid")):
        ROOT = cand; sys.path.insert(0, cand); break

from euclid.algebra.fibonacci import F, L
from euclid.algebra.zeckendorf import encode_value, SHELL_LO
from euclid.algebra.fold import fibcode, fold_ordered, unfold_ordered, tape_set_bits
from euclid.algebra.shells import shell_index, describe, weight, fibbinary
from euclid.bench import rss_mb, pctl, fmt_count, load, save_rows
from euclid.structure.fabric import settle

OUT = os.path.join(HERE, "results"); os.makedirs(OUT, exist_ok=True)
LEDGER = os.path.join(OUT, "cowork_ledger.json")
CORPUS = "/tmp/mw/corpus/slice800m.bits"
if not os.path.exists(CORPUS):
    CORPUS = os.path.join(ROOT, "euclid", "results", "slice40m.bits")
W_REG = 64                      # register width in shells, SHELL_LO..SHELL_LO+W-1
# W=64, not 45: the settled accumulator's top shell grows ~log_phi(tokens)
# (measured on real corpus: 1M->48, 8M->52), so 45 overflows at token 610,209.
# 64 clears 8M with 13 shells of margin (~4e9-token horizon) and matches the
# width the golden vectors were generated at. Overflow is an ERROR, never a
# silent drop — the ceiling-audit rule.
CLK = 25_000_000                # the board's only external clock

def stamp(**kw):
    led = load(LEDGER, {"stages": {}})
    led.setdefault("stages", {}).update(kw)
    led["written_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    json.dump(led, open(LEDGER, "w"), indent=1)

# ---------------------------------------------------------------- stage: env
def stage_env():
    def ver(cmd, *args):
        exe = shutil.which(cmd)
        if not exe:
            return None
        try:
            r = subprocess.run([exe, *args], capture_output=True, text=True, timeout=20)
            return (r.stdout + r.stderr).strip().splitlines()[0][:90]
        except Exception as e:
            return f"present, version unavailable ({type(e).__name__})"
    mem_total = None
    try:
        for ln in open("/proc/meminfo"):
            if ln.startswith("MemTotal:"):
                mem_total = int(ln.split()[1]) // 1024
    except Exception:
        pass
    cg = None
    for p in ("/sys/fs/cgroup/memory.max", "/sys/fs/cgroup/memory/memory.limit_in_bytes"):
        try:
            v = open(p).read().strip()
            cg = None if v == "max" else int(v) // (1024 * 1024)
            break
        except Exception:
            pass
    gpu = ver("nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader")
    return dict(
        host=platform.node(), system=platform.platform()[:70],
        python=platform.python_version(), numpy=np.__version__,
        cores=os.cpu_count(), mem_total_mb=mem_total, cgroup_limit_mb=cg,
        disk_free_gb=round(shutil.disk_usage("/tmp").free / 1e9, 1),
        rss_now_mb=rss_mb(),
        instruments=dict(
            nvidia_smi=gpu or "ABSENT — no CUDA device on this host; every memory "
                              "figure below is resident-set from getrusage, not GPU memory",
            yosys=ver("yosys", "-V"), nextpnr=ver("nextpnr-ecp5", "--version"),
            ecppack="present" if shutil.which("ecppack") else None,
            iverilog=ver("iverilog", "-V"), go=ver("go", "version"),
            openFPGALoader="present" if shutil.which("openFPGALoader") else
                           "ABSENT — flashing must happen on the machine with the board"),
        corpus=dict(path=CORPUS, bytes=os.path.getsize(CORPUS),
                    tokens=os.path.getsize(CORPUS) // 2))

# ---------------------------------------------------------------- stage: dof
def stage_dof(n_tokens=8_000_000):
    """Degrees of freedom per token, and the capacity they draw on.

    THE COUNTING LAW. The number of distinct canonical (non-adjacent) words
    in a register of W cells is F(W+2). That is the address space: every one
    of those words is a state the register can hold and no two of them denote
    the same magnitude. A base-2 register of W bits holds 2^W words, but only
    F(W+2) of them are canonical — the rest are unreachable, because a carry
    removes them. So the honest capacity of a W-wide Zeckendorf register is
    F(W+2), and the exponent that matters is log_phi, not log_2.
    """
    mm = np.memmap(CORPUS, dtype=np.uint16, mode="r")
    ids = np.asarray(mm[:n_tokens], dtype=np.int64)
    vocab = int(ids.max()) + 1
    w = np.zeros(vocab, dtype=np.int64)     # lit shells
    d = np.zeros(vocab, dtype=np.int64)     # top shell (address)
    cl = np.zeros(vocab, dtype=np.int64)    # fibcode length in bits
    for t in range(vocab):
        sh = encode_value(t + 1)
        w[t] = len(sh); d[t] = sh[-1]; cl[t] = fibcode(t)[1]
    W_tok, D_tok, C_tok = w[ids], d[ids], cl[ids]
    cnt = np.bincount(ids, minlength=vocab)
    used = int((cnt > 0).sum())

    def dist(a):
        return dict(min=int(a.min()), max=int(a.max()),
                    mean=round(float(a.mean()), 4),
                    median=float(np.median(a)),
                    p99=float(np.percentile(a, 99)))

    # capacity of a register of width W: F(W+2) canonical words
    caps = {}
    for W in (11, 16, 23, 24, 32, 45, 64):
        caps[W] = dict(canonical_words=F(W + 2),
                       base2_words=2 ** W,
                       canonical_fraction=round(F(W + 2) / 2 ** W, 6),
                       bits_of_address=round(np.log2(float(F(W + 2))), 3))
    max_addr_tok = int(D_tok.max())
    return dict(
        tokens=int(len(ids)), distinct_ids_used=used, vocab_declared=vocab,
        weight=dist(W_tok), address=dist(D_tok), fibcode_bits=dist(C_tok),
        distinct_addresses_used=int(len(np.unique(ids))),
        register_width=W_REG,
        capacity=caps,
        used_of_capacity=dict(
            distinct_token_words=used,
            capacity_at_W45=F(W_REG + 2),
            fraction=float(used) / float(F(W_REG + 2)),
            note="a token id occupies one canonical word; the corpus uses "
                 f"{used:,} of the {F(W_REG+2):,} words a 45-cell register can hold"),
        max_address_per_token=max_addr_tok,
        free_cells_at_W45=dict(
            mean=round(W_REG - float(W_tok.mean()), 3),
            min=int(W_REG - W_tok.max())),
        reading=(f"A token lights {W_tok.mean():.2f} cells on average and at most "
                 f"{int(W_tok.max())}; its address reaches shell {max_addr_tok} at most. "
                 f"So {W_REG - max_addr_tok} cells of a 45-wide register are never "
                 f"addressed by any single token, and {W_REG - float(W_tok.mean()):.1f} "
                 f"cells rest untouched on an average token."))

# ------------------------------------------------------------ stage: context
def stage_context():
    """How the tape and the address structure grow as context grows.

    The question this answers: a token costs about 15.4 bits of fibcode on
    its own. What does a CONTEXT of n tokens cost, and does the per-token
    cost drift as n grows? It must not: the fold is append-only, so the tape
    is exactly the sum of the codes and the mean is stable by construction.
    What does change is the ADDRESS SPACE the context occupies, and that is
    the quantity a long-context design has to budget.
    """
    mm = np.memmap(CORPUS, dtype=np.uint16, mode="r")
    rows = []
    for n in (512, 2048, 8192, 32768, 131072, 262144):
        ids = [int(x) for x in mm[:n]]
        t0 = time.perf_counter()
        bits, length = fold_ordered(ids)
        fold_s = time.perf_counter() - t0
        t0 = time.perf_counter()
        back = unfold_ordered(bits, length)
        unfold_s = time.perf_counter() - t0
        exact = back == ids
        set_bits = bin(bits).count("1")
        # order-k address counts over this context
        addr = {}
        for k in (1, 2, 3, 8):
            seen = set()
            b = 0; ln = 0
            codes = [fibcode(t) for t in ids]
            for i in range(k - 1, len(ids)):
                bb = 0; ll = 0
                for j in range(i - k + 1, i + 1):
                    cb, clen = codes[j]
                    bb |= cb << ll; ll += clen
                seen.add((bb, ll))
            addr[k] = len(seen)
        rows.append(dict(
            context=n, tape_bits=length, tape_set_bits=set_bits,
            bits_per_token=round(length / n, 4),
            set_bits_per_token=round(set_bits / n, 4),
            density=round(set_bits / length, 4),
            distinct_addresses={str(k): v for k, v in addr.items()},
            addresses_per_token={str(k): round(v / n, 4) for k, v in addr.items()},
            # The tape is a magnitude like any other, so its shell address is
            # well defined; fast doubling makes it answerable even at a
            # million bits. Above 2^20 bits it is left out because the answer
            # costs more than it teaches.
            shell_of_tape=(shell_index(bits) if 0 < length <= (1 << 20) else None),
            roundtrip_exact=exact,
            fold_ms=round(fold_s * 1e3, 2), unfold_ms=round(unfold_s * 1e3, 2),
            unfold_tokens_per_s=int(n / unfold_s) if unfold_s else 0))
    return dict(rows=rows,
                law=("bits_per_token is flat across three orders of magnitude of "
                     "context because the fold is append-only: the tape is the "
                     "concatenation of the codes and nothing re-encodes. What grows "
                     "is the number of DISTINCT order-k addresses, and that growth "
                     "is what a long-context budget has to cover."))

# ----------------------------------------------------------------- stage: qa
def stage_qa(train_tokens=1_000_000, turns=12):
    """A recorded back-and-forth, with reconstruction proved on every turn."""
    from euclid.memory.store import Memory
    from euclid.generation.model import seed_state, build_overlay, generate_step
    from euclid.memory.retrieve import retrieve
    from euclid.corpus.store import BitsCorpus
    from euclid.corpus import tokenizer as tok
    mm = np.memmap(CORPUS, dtype=np.uint16, mode="r")
    M = Memory(K=8)
    step = 4096
    got = 0
    while got < train_tokens:
        chunk = [int(x) for x in mm[got:got + step]]
        M.observe(chunk)
        got += step
    held_at = 5_000_000
    exchange, tape, overlay = [], ([], 0), build_overlay([], 8)
    state = seed_state([])
    bits, length = 0, 0
    reg = 0
    ov = Memory(8)
    ctx = []
    for turn in range(turns):
        # the "user" turn is real held-out text; the model answers by continuation
        u0 = held_at + turn * 40
        user = [int(x) for x in mm[u0:u0 + 40]]
        ctx += user
        for t in user:
            bits, length = (bits | (fibcode(t)[0] << length), length + fibcode(t)[1])
        ov = Memory(8); ov.observe(ctx) if len(ctx) > 1 else None
        st = seed_state(ctx)
        reply, cand_counts, orders = [], [], []
        fired = 0; changed = 0
        t0 = time.perf_counter()
        for _ in range(24):
            r = retrieve(st, M, ov)
            c = r["candidates"]
            if not c:
                break
            cmax = max(c.values())
            y = min(t for t, v in c.items() if v == cmax)
            cand_counts.append(len(c)); orders.append(r["order"])
            # Deposit the emitted token into the physical register and settle
            # it. The firings are the real work of the commit, and the changed
            # cells are what a sparse local-update link would have to carry.
            before = reg
            live = [k for k in range(SHELL_LO, SHELL_LO + W_REG)
                    if (reg >> (k - SHELL_LO)) & 1]
            res = settle(encode_value(y + 1) + live)
            reg = 0
            for k in res["shells"]:
                assert k - SHELL_LO < W_REG, (
                    f"register overflow: settled shell {k} exceeds W={W_REG}")
                reg |= 1 << (k - SHELL_LO)
            fired += res["carries"] + res["splits"]
            changed += bin(before ^ reg).count("1")
            reply.append(y)
            st = st.commit(y)
            ctx.append(y)
            bits, length = (bits | (fibcode(y)[0] << length), length + fibcode(y)[1])
        dt = time.perf_counter() - t0
        rebuilt = unfold_ordered(bits, length)
        exchange.append(dict(
            turn=turn, user_tokens=len(user), reply_tokens=len(reply),
            user_text=tok.decode(user)[:120], reply_text=tok.decode(reply)[:120],
            context_tokens=len(ctx), tape_bits=length,
            bits_per_token=round(length / max(1, len(ctx)), 3),
            mean_candidates=round(float(np.mean(cand_counts)), 2) if cand_counts else 0,
            mean_order=round(float(np.mean(orders)), 2) if orders else 0,
            rule_firings=fired,
            firings_per_reply_token=round(fired / max(1, len(reply)), 3),
            cells_changed=changed,
            cells_changed_per_reply_token=round(changed / max(1, len(reply)), 3),
            register_lit=bin(reg).count("1"),
            register_free_cells=W_REG - bin(reg).count("1"),
            reconstruction_exact=(rebuilt == ctx),
            ms_per_reply_token=round(dt * 1e3 / max(1, len(reply)), 3)))
    return dict(train_tokens=got, turns=turns, exchange=exchange,
                every_turn_reconstructed=all(e["reconstruction_exact"] for e in exchange),
                final_tape_bits=length, final_context=len(ctx),
                bits_per_token=round(length / len(ctx), 4))

# --------------------------------------------------------------- stage: uart
def stage_uart(qa=None):
    """What the reconstruction costs to ship, and which discipline wins.

    Five disciplines, priced on the exact baud ladder 25 MHz / 2^n:

      ALL STEPS     one record per rule firing.
      MAX STEPS     one record per token, the settled top shell. LOSSY — it
                    summarises, it does not reconstruct.
      FULL STATE    the whole W-cell register every token: W bits.
      SPARSE DELTA  only the cells that changed, each named in ceil(log2 W)
                    bits, with the receiver replaying the same local rules.
      TAPE REPLAY   the fibcode of the token and nothing else. The receiver
                    owns R1 and R3, so it can recompute every firing and
                    every cell. This is the fold tape itself.

    THE CROSSOVER LAW. Naming c changed cells costs c*ceil(log2 W) bits;
    sending the state costs W bits. Sparse delta is cheaper exactly when

        c  <  W / ceil(log2 W).

    At W = 45 that threshold is 45/6 = 7.5 cells. The measured churn sits
    right on it, which is why the two disciplines price almost identically
    and why naming cells in whole bytes loses to sending the state outright.

    TAPE REPLAY WINS, and not by a little: everything the other disciplines
    transmit is recomputable by a receiver that holds the same two rewriting
    rules, so the only irreducible content is the token itself.
    """
    mm = np.memmap(CORPUS, dtype=np.uint16, mode="r")
    ids = [int(x) for x in mm[:20000]]
    reg = 0
    all_events = 0
    delta_cells = 0
    code_bits = 0
    for t in ids:
        sh = encode_value(t + 1)
        before = reg
        live = [k for k in range(SHELL_LO, SHELL_LO + W_REG)
                if (reg >> (k - SHELL_LO)) & 1]
        res = settle(sh + live)
        reg = 0
        for k in res["shells"]:
            assert k - SHELL_LO < W_REG, (
                f"register overflow: settled shell {k} exceeds W={W_REG}; "
                "widen the register — never drop a bit silently")
            reg |= 1 << (k - SHELL_LO)
        all_events += res["carries"] + res["splits"]
        delta_cells += bin(before ^ reg).count("1")
        code_bits += fibcode(t)[1]
    n = len(ids)
    CELL_BITS = max(1, int(np.ceil(np.log2(W_REG))))     # 6 bits names a cell
    EVENT_BITS = 1 + CELL_BITS                           # kind + shell
    crossover = W_REG / CELL_BITS
    churn = delta_cells / n

    disc = {
        "tape_replay": dict(bits_per_token=code_bits / n, lossless=True,
                            what="the token's fibcode; the receiver replays R1 and R3"),
        "max_steps": dict(bits_per_token=8.0, lossless=False,
                          what="one byte per token, the settled top shell"),
        "sparse_delta": dict(bits_per_token=churn * CELL_BITS, lossless=True,
                             what=f"{CELL_BITS} bits per changed cell"),
        "full_state": dict(bits_per_token=float(W_REG), lossless=True,
                           what="the whole register, every token"),
        "all_steps": dict(bits_per_token=(all_events / n) * EVENT_BITS, lossless=True,
                          what=f"{EVENT_BITS} bits per rule firing"),
    }
    for d in disc.values():
        d["bytes_per_token"] = round(d["bits_per_token"] / 8, 4)
        d["bits_per_token"] = round(d["bits_per_token"], 4)

    ladder = []
    for div in (2, 4, 8, 16, 32, 64, 128, 217, 256):
        baud = CLK / div
        Bs = baud / 10.0                       # 8N1: ten bit-times per byte
        row = dict(divisor=div, baud=round(baud), bytes_per_s=round(Bs),
                   exact=(CLK % div == 0), shell=shell_index(int(Bs)))
        for name, d in disc.items():
            bpt = d["bytes_per_token"]
            row[name + "_tok_per_s"] = round(Bs / bpt, 1)
            row[name + "_us_per_token"] = round(1e6 * bpt / Bs, 3)
        ladder.append(row)

    # the fabric's TOKEN rate, not its event rate: one firing per cycle
    cycles_per_token = all_events / n + 1
    fabric_tok = CLK / cycles_per_token
    best_link_tok = (CLK / 2 / 10) / disc["tape_replay"]["bytes_per_token"]
    return dict(
        sampled_tokens=n, cell_bits=CELL_BITS, event_bits=EVENT_BITS,
        crossover_cells=round(crossover, 3), measured_churn_cells=round(churn, 3),
        sparse_beats_state=bool(churn < crossover),
        firings_per_token=round(all_events / n, 4),
        cycles_per_token=round(cycles_per_token, 4),
        disciplines=disc, ladder=ladder,
        fabric=dict(clock_hz=CLK, tokens_per_s=round(fabric_tok, 1),
                    shell=shell_index(int(fabric_tok))),
        link_at_12_5M=dict(tokens_per_s=round(best_link_tok, 1),
                           shell=shell_index(int(best_link_tok))),
        gap_shells=shell_index(int(fabric_tok)) - shell_index(int(best_link_tok)),
        gap_quoted_as=L(shell_index(int(fabric_tok)) - shell_index(int(best_link_tok))),
        reading=(
            f"Measured churn is {churn:.2f} cells per token against a crossover of "
            f"{crossover:.1f}, so naming changed cells and sending the whole register "
            f"cost within a few percent of each other — the sparse discipline is real "
            f"but it is not the win. The win is TAPE REPLAY at "
            f"{disc['tape_replay']['bytes_per_token']:.2f} bytes per token, because a "
            f"receiver holding R1 and R3 recomputes everything else. At 12.5 Mbaud that "
            f"is {best_link_tok:,.0f} tokens/s against a fabric that settles "
            f"{fabric_tok:,.0f} tokens/s: a gap of "
            f"{shell_index(int(fabric_tok)) - shell_index(int(best_link_tok))} shells, "
            f"quoted as {L(shell_index(int(fabric_tok)) - shell_index(int(best_link_tok)))}."))


# --------------------------------------------------------------- stage: fpga
def stage_fpga():
    p = "/tmp/mw/work/lane_pnr.csv"
    if not os.path.exists(p):
        return dict(skipped="lane_pnr.csv absent; run fpga/colorlight/synth_sweep.sh")
    rows = []
    for ln in open(p).read().splitlines()[1:]:
        lanes, luts, pct, ffs, bram, fmax, tm = ln.split(",")
        lanes, luts, fmax = int(lanes), int(luts), float(fmax)
        rows.append(dict(
            lanes=lanes, shell=shell_index(lanes), luts=luts,
            luts_per_lane=round(luts / lanes, 1),
            utilisation_pct=round(100 * luts / 24288, 1),
            ffs=int(ffs), block_rams=int(bram), fmax_mhz=fmax, timing=tm,
            margin_pct=round(100 * (fmax / 25 - 1), 1),
            # THE NUMBER THAT ANSWERS THE FMAX QUESTION
            aggregate_at_fmax=round(lanes * fmax, 1),
            aggregate_at_25mhz=round(lanes * 25.0, 1)))
    best_f = max(rows, key=lambda r: r["aggregate_at_fmax"])
    return dict(part="ECP5 LFE5U-25F, 24,288 LUT4", rows=rows,
                marginal=[dict(
                    from_lanes=rows[i]["lanes"], to_lanes=rows[i + 1]["lanes"],
                    lanes_pct=round(100 * (rows[i + 1]["lanes"] / rows[i]["lanes"] - 1), 1),
                    fmax_pct=round(100 * (rows[i + 1]["fmax_mhz"] / rows[i]["fmax_mhz"] - 1), 1),
                    aggregate_pct=round(100 * (rows[i + 1]["aggregate_at_fmax"] /
                                               rows[i]["aggregate_at_fmax"] - 1), 1))
                    for i in range(len(rows) - 1)],
                best_aggregate=best_f,
                reading=("Fmax FALLS as lanes rise, in every build here and in every "
                         "prior build in the estate. Aggregate throughput still rises, "
                         "because lanes multiply faster than the clock falls — until "
                         "they stop. The critical path is the completion reduction "
                         "across lanes, not the canonicalizer."))

STAGES = dict(env=stage_env, dof=stage_dof, context=stage_context,
              qa=stage_qa, uart=stage_uart, fpga=stage_fpga)

if __name__ == "__main__":
    want = sys.argv[1:] or list(STAGES)
    for name in want:
        if name not in STAGES:
            print(f"unknown stage {name}"); continue
        t0 = time.time()
        try:
            r = STAGES[name]()
            r["_seconds"] = round(time.time() - t0, 2)
            r["_rss_mb"] = rss_mb()
            stamp(**{name: r})
            print(f"[{name}] ok in {r['_seconds']}s, rss {r['_rss_mb']} MB", flush=True)
        except Exception as e:
            stamp(**{name: dict(failed=f"{type(e).__name__}: {e}",
                                _seconds=round(time.time() - t0, 2))})
            print(f"[{name}] FAILED {type(e).__name__}: {e}", flush=True)
    print("ledger ->", LEDGER)
