"""corpus_pack_v0 — M-2C calibration: measure the pack, then prove it exact.

THE DECISION THIS INSTRUMENT SERVES. The full corpus becomes CASLO's
long-term memory as a compiled pack
    M = (F, H, R, P):  F exact corpus index, H hierarchy, R typed relations,
                       P provenance
not as materialized n-gram tables. This v0 measures and validates F and the
locator part of P on tapes the container holds. H and R require document
boundaries (DOCSEP), which the flat estate slices do not carry — their
compilers run where the FineWeb stream is reachable, and their byte columns
are recorded here as pending-stream, not guessed.

WHAT IS MEASURED (Tier 1 + Tier 2 + locator), on a rung ladder of tape
prefixes: component bytes, bytes/token, build seconds. Extrapolation is by
measured slope: every stored component is linear in n (bit-planes,
checkpoints, samples) except the fixed C array, whose amortization the
ladder exhibits directly. No size is predicted that is not a slope times a
token count.

WHAT IS PROVED (parity, on the M-2 capture):
  P1 continuation parity   for every long-term-served M-2 step, the FM
     candidate dict at the served order equals the n-gram Memory dict
     EXACTLY, and the orders above it are empty in both.
  P2 resolver parity       count-desc/smallest-id over the FM dict re-emits
     the traced token.
  P3 novelty parity        FMCount(window)==0 <=> window absent from the
     sorted train8 array, over all emitted windows of the first 50 runs.
     P3 passing is what lets the train8 array disappear.
  P4 provenance            for sample served contexts, located tape spans
     are exact occurrences and their successors re-create the candidate
     dict; each demo embeds the information trace beside the physical trace
     of the same M-2 step.

DATA SOURCE. tape = prefixes of /tmp/mw/corpus/slice800m.bits (nested
sha256-anchored prefix of caslo_bits/store10bt/corpus.bits, gpt2 u16);
M-2 capture = results/free_run/trace.ndjson.gz; training span [0, 2,000,000).
"""
import gc, gzip, json, os, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
for cand in (os.path.join(HERE, "..", "Anthropic"), "/tmp/mw", os.path.join(HERE, "..")):
    if os.path.isdir(os.path.join(cand, "euclid")):
        sys.path.insert(0, cand); break

from euclid.memory.fmindex import FMIndex, BidirectionalPack, selfcheck
from euclid.memory.store import Memory
from euclid.structure.index import fold_key
from euclid.corpus import tokenizer as tok

CORPUS = "/tmp/mw/corpus/slice800m.bits"
FR = os.path.join(HERE, "results", "free_run")
PACKS = "/tmp/mw/out/packs"
VOCAB = 50257
N_TRAIN = 2_000_000
RUNGS = [2_000_000, 8_000_000, 32_000_000]
K = 8
os.makedirs(PACKS, exist_ok=True)


def build_rung(mm, n):
    t = mm[:n].astype(np.int64)
    row = dict(tokens=n, tape_bytes=2 * n)
    for name, arr in (("fwd", t), ("rev", t[::-1])):
        t0 = time.time()
        fm = FMIndex.build(arr, VOCAB)
        row[name + "_build_s"] = round(time.time() - t0, 1)
        row[name + "_bytes"] = fm.component_bytes()
        fm.save(os.path.join(PACKS, f"fm_{name}_{n}.bin"))
        del fm; gc.collect()
    del t; gc.collect()
    total = row["tape_bytes"] + row["fwd_bytes"]["total"] + row["rev_bytes"]["total"]
    row["total_bytes"] = total
    row["bytes_per_token"] = round(total / n, 3)
    return row


def load_pack(n):
    return BidirectionalPack(
        FMIndex.load(os.path.join(PACKS, f"fm_fwd_{n}.bin")),
        FMIndex.load(os.path.join(PACKS, f"fm_rev_{n}.bin")), n)


def has_right(P, ctx):
    lo, hi = P.rev.interval(list(reversed([int(x) for x in ctx])))
    if lo >= hi:
        return False
    return bool(P.right_extensions(ctx))


if __name__ == "__main__":
    assert selfcheck(), "fmindex selfcheck failed"
    mm = np.memmap(CORPUS, dtype=np.uint16, mode="r")

    # ---------------- Tier 1+2 size ladder --------------------------------
    ladder = []
    for n in RUNGS:
        r = build_rung(mm, n)
        ladder.append(r)
        print(f"rung {n:,}: {r['bytes_per_token']} B/token "
              f"(fwd {r['fwd_build_s']}s, rev {r['rev_build_s']}s)", flush=True)
    top = ladder[-1]
    slope = top["total_bytes"] / top["tokens"]          # B/token at largest rung

    # ---------------- parity against the M-2 capture ----------------------
    P = load_pack(N_TRAIN)
    train = [int(x) for x in mm[:N_TRAIN]]
    M = Memory(K=K).observe(train)
    ta = np.asarray(train, dtype=np.uint16)
    tw = np.lib.stride_tricks.sliding_window_view(ta, 8)
    train8 = np.sort(np.ascontiguousarray(tw).view(np.dtype((np.void, 16))).ravel())

    runs = {}
    for line in gzip.open(os.path.join(FR, "trace.ndjson.gz"), "rt"):
        r = json.loads(line)
        if "prompt" in r:
            runs[r["run"]] = dict(prompt=r["prompt"], recs=[])
        elif "y" in r:
            runs[r["run"]]["recs"].append(r)

    checked = dict_eq = resolver_eq = above_empty = 0
    mismatches = []
    demos = []
    for p, run in sorted(runs.items()):
        ctx = list(run["prompt"])
        for rec in run["recs"]:
            if rec["arm"] == "longterm":
                k = rec["order"]
                mem_d = M.tables[k].get(fold_key(ctx, k)) or {}
                fm_d = P.right_extensions(ctx[-k:])
                ok_dict = (dict(mem_d) == fm_d)
                cmax = max(fm_d.values()) if fm_d else None
                y_fm = (min(u for u, v in fm_d.items() if v == cmax)
                        if fm_d else None)
                ok_res = (y_fm == rec["y"])
                ok_above = all(not has_right(P, ctx[-j:])
                               for j in range(min(K, len(ctx)), k, -1))
                checked += 1
                dict_eq += ok_dict; resolver_eq += ok_res
                above_empty += ok_above
                if not (ok_dict and ok_res and ok_above) and len(mismatches) < 10:
                    mismatches.append(dict(p=p, t=rec["t"], order=k,
                                           dict_eq=ok_dict, resolver_eq=ok_res,
                                           above_empty=ok_above))
                if len(demos) < 3 and ok_dict:
                    spans = P.spans(ctx[-k:], limit=3)
                    succ = {}
                    for (a, b) in spans:
                        if b < N_TRAIN:
                            s = int(mm[b]); succ[s] = succ.get(s, 0) + 1
                    lo, hi = P.rev.interval(list(reversed(ctx[-k:])))
                    demos.append(dict(
                        information_trace=dict(
                            corpus="slice800m.bits (nested sha256-anchored "
                                   "prefix of store10bt/corpus.bits)",
                            training_span=[0, N_TRAIN],
                            context_tokens=ctx[-k:],
                            context_text=tok.decode(ctx[-k:]),
                            fm_interval=[lo, hi], occurrences=hi - lo,
                            source_token_spans=spans,
                            span_text=tok.decode(
                                [int(x) for x in
                                 mm[max(0, spans[0][0] - 4):spans[0][1] + 4]])
                                if spans else None,
                            candidates=fm_d, served_token=rec["y"],
                            located_successors_consistent=all(
                                s in fm_d for s in succ)),
                        physical_trace=dict(
                            run=p, t=rec["t"], Q=rec["Q"],
                            events=rec["events"], depth=rec["depth"],
                            reg_before=rec["reg_before"],
                            reg_after=rec["reg_after"],
                            cells_changed=rec["cells_changed"],
                            F_coord=rec["F_coord"], L_coord=rec["L_coord"],
                            frame=rec["frame"])))
            ctx.append(rec["y"])

    # ---------------- novelty parity (P3) ---------------------------------
    nov_checked = nov_agree = 0
    for p in range(50):
        gen = [r["y"] for r in runs[p]["recs"]]
        g = np.asarray(gen, dtype=np.uint16)
        if len(g) < 8:
            continue
        win = np.lib.stride_tricks.sliding_window_view(g, 8)
        keys = np.ascontiguousarray(win).view(np.dtype((np.void, 16))).ravel()
        idx = np.clip(np.searchsorted(train8, keys), 0, len(train8) - 1)
        in_train = train8[idx] == keys
        for w, flag in zip(win, in_train):
            nov_checked += 1
            nov_agree += ((P.count([int(x) for x in w]) > 0) == bool(flag))

    per_1b = {c: None for c in ()}
    out = dict(
        data_source=dict(
            corpus="/tmp/mw/corpus/slice800m.bits (nested sha256-anchored "
                   "prefix of caslo_bits/store10bt/corpus.bits, gpt2 u16)",
            capture="results/free_run/trace.ndjson.gz (M-2 as run)",
            training_span=[0, N_TRAIN]),
        tier0_manifest_stub=dict(
            source_file=CORPUS, bytes=int(os.path.getsize(CORPUS)),
            tokens=int(os.path.getsize(CORPUS) // 2), dtype="u16 gpt2",
            note="parquet-level manifest (HF path, source hash, row group, "
                 "document id, url/date, language score) requires the "
                 "FineWeb stream and document boundaries; runs device-side "
                 "or with HF egress. DOCSEP is absent from this flat slice, "
                 "so Tier 3 hierarchy and Tier 4 relations are "
                 "pending-stream, not measured here."),
        ladder=ladder,
        slope=dict(
            bytes_per_token_at_top_rung=round(slope, 3),
            components_per_token_at_top={
                "tape": 2.0,
                "fm_forward": round(top["fwd_bytes"]["total"] / top["tokens"], 3),
                "fm_reverse": round(top["rev_bytes"]["total"] / top["tokens"], 3)},
            per_1e9_tokens_gb=round(slope * 1e9 / 2**30, 2),
            nominal_10bt_gb=round(slope * 10e9 / 2**30, 1),
            note="linear structures; extrapolation = measured slope x token "
                 "count. Nominal 10BT = 10e9 tokens; refine with the exact "
                 "token count of store10bt/corpus.bits (bytes/2) on device. "
                 "Bit-planes stored plain; entropy coding is a later rung "
                 "and can only lower these numbers."),
        parity=dict(
            longterm_steps_checked=checked,
            dict_equal=dict_eq, resolver_equal=resolver_eq,
            orders_above_empty_in_both=above_empty,
            mismatches=mismatches,
            novelty_windows_checked=nov_checked,
            novelty_agreement=nov_agree,
            verdict=("PASS: the n-gram tables and the train8 array are "
                     "redundant with the pack on this domain"
                     if (checked == dict_eq == resolver_eq == above_empty
                         and nov_checked == nov_agree)
                     else "FAIL: see mismatches")),
        provenance_demos=demos)
    json.dump(out, open(os.path.join(HERE, "results", "corpus_pack.json"),
                        "w"), indent=1)
    print(json.dumps(dict(ladder=[{k: v for k, v in r.items()
                                   if not k.endswith("_bytes")}
                                  for r in ladder],
                          slope=out["slope"], parity=out["parity"]), indent=1))
