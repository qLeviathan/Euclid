"""packed_compare_v0 — does the compressed index cost less AND answer faster?

Same rung, same queries, two realizations: the uncompressed partitioned index
(16 bytes a row, read by binary search over memmapped arrays) and the packed
one (delta-coded blocks with per-block byte widths, read by inflating exactly
one block per probe).

Both must return IDENTICAL rows — checked here on every held-out query, not
sampled — so any difference in bytes or latency is a property of the form,
not of the answers.
"""
import json, os, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
for cand in (os.path.join(HERE, "..", "Anthropic"), "/tmp/mw"):
    if os.path.isdir(os.path.join(cand, "euclid")):
        sys.path.insert(0, cand); break
from euclid.tensor.diskmemory import DiskTensorMemory
from euclid.tensor.packed import PackedTensorMemory
from euclid.tensor.fold import fold_windows
BITS = "/tmp/mw/corpus/slice400m.bits"
OUT = os.path.join(HERE, "results"); os.makedirs(OUT, exist_ok=True)
HELD, K = 20000, 3

from euclid.bench import pctl as _pctl

def pctl(xs, p):
    return round(_pctl(xs, p), 1)

def probe(mem, held, lo, hi, gold_sink=None):
    lat, out = [], []
    for i in range(K, len(held) - 1):
        t0 = time.perf_counter()
        got = None
        for k in range(K, 0, -1):
            r = mem.lookup(k, lo[k][i], hi[k][i])
            if r is not None:
                got = (k, tuple(int(x) for x in r[0]), tuple(int(x) for x in r[1]))
                break
        lat.append((time.perf_counter() - t0) * 1e6)
        out.append(got)
    return out, lat

if __name__ == "__main__":
    N = int(sys.argv[1]) if len(sys.argv) > 1 else 32_000_000
    mm = np.memmap(BITS, dtype=np.uint16, mode="r")
    held = np.asarray(mm[len(mm) - HELD:], dtype=np.int64)
    lo = {k: fold_windows(held, k)[0] for k in range(1, K + 1)}
    hi = {k: fold_windows(held, k)[1] for k in range(1, K + 1)}
    t0 = time.time()
    dm = DiskTensorMemory(K=K, path=f"/tmp/mw/dtm/cmp{N}", buckets=256,
                          block=4_000_000).build(mm, N)
    raw_build = time.time() - t0
    t0 = time.time()
    pk = PackedTensorMemory(K=K, path=f"/tmp/mw/pk/cmp{N}", buckets=256).compress_from(dm)
    comp_s = time.time() - t0
    a, la = probe(dm, held, lo, hi)
    b, lb = probe(pk, held, lo, hi)
    mismatches = sum(1 for x, y in zip(a, b) if x != y)
    row = dict(N=N, entries=dm.entries,
               raw_bytes=dm.bytes_on_disk, packed_bytes=pk.bytes_on_disk,
               raw_bytes_per_token=round(dm.bytes_on_disk / N, 2),
               packed_bytes_per_token=round(pk.bytes_on_disk / N, 2),
               compression_x=round(dm.bytes_on_disk / pk.bytes_on_disk, 2),
               raw_bits_per_entry=round(8 * dm.bytes_on_disk / dm.entries, 2),
               packed_bits_per_entry=round(8 * pk.bytes_on_disk / dm.entries, 2),
               build_s=round(raw_build, 1), compress_s=round(comp_s, 1),
               queries=len(a), row_mismatches=mismatches,
               raw_p50_us=pctl(la, 50), raw_p99_us=pctl(la, 99),
               packed_p50_us=pctl(lb, 50), packed_p99_us=pctl(lb, 99),
               speedup_p50=round(pctl(la, 50) / max(pctl(lb, 50), 0.01), 2))
    print(json.dumps(row, indent=1))
    fp = os.path.join(OUT, "packed_compare.json")
    rows = json.load(open(fp))["rows"] if os.path.exists(fp) else []
    rows = [r for r in rows if r["N"] != N] + [row]
    rows.sort(key=lambda r: r["N"])
    json.dump(dict(note="identical rows required; bytes and latency are the "
                        "only things allowed to differ", rows=rows),
              open(fp, "w"), indent=1)
    os.system(f"rm -rf /tmp/mw/dtm/cmp{N} /tmp/mw/pk/cmp{N}")
