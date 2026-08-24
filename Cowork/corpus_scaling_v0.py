"""corpus_scaling_v0 — the corpus axis past the RAM ceiling (Book XXI-B).

The in-RAM tensor index costs a measured 170 bytes per training token at
K=3, so a 7 GB machine stops near 38M tokens. This harness runs the same
measurement on the partitioned disk realization, where the bound is disk.

Corpus provenance, verified byte-for-byte this session: slice400m.bits is
the first 419,430,400 bytes of caslo_bits/store10bt/corpus.bits, and its
first 41,943,040 bytes hash-match euclid/results/slice40m.bits. So every
rung of this ladder is a NESTED prefix of the same verified stream, and the
held-out tail is taken from beyond the largest rung.

Reported per rung: build throughput, peak RSS, bytes on disk, distinct
entries, held-out top-1/top-8, serving order, and lookup latency p50/p99.
"""
import json, os, resource, subprocess, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
for cand in (os.path.join(HERE, "..", "Anthropic"), "/tmp/mw", os.path.join(HERE, "..")):
    if os.path.isdir(os.path.join(cand, "euclid")):
        ROOT = cand; sys.path.insert(0, cand); break
BITS = "/tmp/mw/corpus/slice400m.bits"
OUT = os.path.join(HERE, "results"); os.makedirs(OUT, exist_ok=True)
HELD = 20000
K = 3

# The pieces every harness in this lab needs live in euclid.bench, once.
from euclid.bench import rss_mb, pctl as pct, guard_holdout, Ladder

def run(N):
    from euclid.tensor.diskmemory import DiskTensorMemory
    from euclid.tensor.fold import fold_windows
    mm = np.memmap(BITS, dtype=np.uint16, mode="r")
    total = len(mm)
    guard_holdout(N, total, HELD)
    held = np.asarray(mm[total - HELD:], dtype=np.int64)
    dpath = f"/tmp/mw/dtm/N{N}"
    r0 = rss_mb(); t0 = time.time()
    dm = DiskTensorMemory(K=K, path=dpath, buckets=256, block=4_000_000).build(mm, N)
    build_s = time.time() - t0
    peak = rss_mb()
    lo = {k: fold_windows(held, k)[0] for k in range(1, K + 1)}
    hi = {k: fold_windows(held, k)[1] for k in range(1, K + 1)}
    top1 = top8 = served = steps = 0
    orders = {k: 0 for k in range(1, K + 1)}
    lat = []
    for i in range(K, len(held) - 1):
        steps += 1
        actual = int(held[i + 1])
        q0 = time.perf_counter()
        for k in range(K, 0, -1):
            r = dm.lookup(k, lo[k][i], hi[k][i])
            if r is None:
                continue
            nxt, cnt = r
            served += 1; orders[k] += 1
            o = np.lexsort((nxt, -cnt.astype(np.int64)))
            if int(nxt[o[0]]) == actual:
                top1 += 1
            if actual in set(int(x) for x in nxt[o[:8]]):
                top8 += 1
            break
        lat.append((time.perf_counter() - q0) * 1e6)
    return dict(path="disk", K=K, N=N, build_s=round(build_s, 1),
                build_tok_per_s=int(N / build_s), rss_peak_mb=peak,
                rss_build_mb=peak - r0,
                ram_bytes_per_token=round(peak * 1024 * 1024 / N, 2),
                disk_bytes=dm.bytes_on_disk,
                disk_bytes_per_token=round(dm.bytes_on_disk / N, 2),
                entries=dm.entries, steps=steps, served=served,
                top1_pct=round(100 * top1 / steps, 2),
                top8_pct=round(100 * top8 / steps, 2),
                order_served=orders,
                lat_p50_us=round(pct(lat, 50), 1), lat_p99_us=round(pct(lat, 99), 1),
                lat_mean_us=round(float(np.mean(lat)), 1))

if __name__ == "__main__":
    if len(sys.argv) == 2:
        print("@@" + json.dumps(run(int(sys.argv[1])))); sys.exit(0)
    meta = dict(corpus=dict(
        bits=BITS, bytes=os.path.getsize(BITS), tokens=os.path.getsize(BITS) // 2,
        provenance="first 419,430,400 bytes of caslo_bits/store10bt/corpus.bits; "
                   "first 41,943,040 bytes sha256-match euclid slice40m.bits",
        store_tokens=9_939_175_715, held_out_tail=HELD))
    Ladder(__file__, os.path.join(OUT, "corpus_scaling.json"), meta=meta).run(
        (4_000_000, 8_000_000, 16_000_000, 32_000_000,
         64_000_000, 128_000_000, 209_000_000),
        on_row=lambda r: os.system(f"rm -rf /tmp/mw/dtm/N{r['N']}"))
    print("wrote results/corpus_scaling.json")
