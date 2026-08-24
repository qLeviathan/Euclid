"""store_scaling_v0 — the same measurement against the WHOLE verified store.

Runs on the machine where caslo_bits/store10bt/corpus.bits actually lives
(9,939,175,715 gpt2 tokens, 19.88 GB, bijection_fail=0, 9,667,613 documents
byte-exact), so no corpus is copied anywhere.

Every rung is a nested prefix of that one stream. The held-out window is the
final 20,000 tokens of the store, so it is disjoint from every rung by
construction and the guard asserts it.

The index is built DIRECTLY in compressed form: buckets are partitioned by
the low bits of the fold word, aggregated one bucket at a time, and written
as delta-coded blocks with per-block byte widths. The uncompressed index is
never materialised, which is what makes a store-scale run fit on the disk
that is here.

Reported per rung: build throughput, peak RSS, compressed bytes on disk and
per token, distinct entries, held-out top-1/top-8, which order served, and
lookup latency p50/p99 read straight out of the compressed form.
"""
import json, os, resource, sys, time
import numpy as np

ROOT = os.path.expanduser("~/mnt/Euclid/Anthropic")
sys.path.insert(0, ROOT)
STORE = os.path.expanduser("~/mnt/_master_workflow_/caslo_bits/store10bt/corpus.bits")
WORK = os.path.expanduser("~/mnt/_master_workflow_/tmp/euclid_stage/idx")
OUT = os.path.expanduser("~/mnt/Euclid/Cowork/results")
os.makedirs(OUT, exist_ok=True)
HELD, K, P = 20000, 3, 256

from euclid.tensor.diskmemory import DiskTensorMemory
from euclid.tensor.packed import PackedTensorMemory
from euclid.tensor.fold import fold_windows


REMOVE_RUNS = os.environ.get("EUCLID_REMOVE_RUNS", "1") == "1"


def free_gb(p):
    st = os.statvfs(p)
    return st.f_bavail * st.f_frsize / 1e9


def rss_mb():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024


def pct(xs, p):
    a = np.sort(np.asarray(xs, dtype=np.float64))
    return float(a[min(len(a) - 1, int(round(p / 100.0 * (len(a) - 1))))])


def run(N, block):
    mm = np.memmap(STORE, dtype=np.uint16, mode="r")
    total = len(mm)
    assert N + HELD <= total, "LEAKAGE: rung reaches the held-out tail"
    held = np.asarray(mm[total - HELD:], dtype=np.int64)
    path = os.path.join(WORK, f"N{N}")
    assert not os.path.isdir(path) or not os.listdir(path), (
        f"{path} is not empty; each rung needs its own empty directory")
    os.makedirs(path, exist_ok=True)
    free0 = free_gb(WORK)
    r0 = rss_mb(); t0 = time.time()
    dm = DiskTensorMemory(K=K, path=path, buckets=P, block=block,
                          compress=True, remove_runs=REMOVE_RUNS).build(mm, N)
    build_s = time.time() - t0
    peak = rss_mb()
    pk = PackedTensorMemory(K=K, path=path, buckets=P); pk._open()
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
            r = pk.lookup(k, lo[k][i], hi[k][i])
            if r is None:
                continue
            nxt, cnt = r
            served += 1; orders[k] += 1
            o = np.lexsort((nxt, -cnt))
            if int(nxt[o[0]]) == actual:
                top1 += 1
            if actual in set(int(x) for x in nxt[o[:8]]):
                top8 += 1
            break
        lat.append((time.perf_counter() - q0) * 1e6)
    row = dict(path="store-packed", K=K, N=N, block=block,
               build_s=round(build_s, 1), build_tok_per_s=int(N / build_s),
               rss_peak_mb=peak, rss_build_mb=peak - r0,
               packed_bytes=dm.bytes_on_disk,
               packed_bytes_per_token=round(dm.bytes_on_disk / N, 3),
               entries=dm.entries, entries_per_token=round(dm.entries / N, 3),
               steps=steps, served=served,
               top1_pct=round(100 * top1 / steps, 2),
               top8_pct=round(100 * top8 / steps, 2),
               order_served=orders,
               lat_p50_us=round(pct(lat, 50), 1), lat_p99_us=round(pct(lat, 99), 1),
               lat_mean_us=round(float(np.mean(lat)), 1),
               scratch_kept_bytes=dm.scratch_bytes,
               disk_free_gb_before=round(free0, 1),
               disk_free_gb_after=round(free_gb(WORK), 1),
               index_dir=path)
    return row


if __name__ == "__main__":
    fp = os.path.join(OUT, "store_scaling.json")
    rows = json.load(open(fp))["rows"] if os.path.exists(fp) else []
    rungs = [int(x) for x in sys.argv[1:]] or [256_000_000, 512_000_000, 1_000_000_000]
    for N in rungs:
        if any(r["N"] == N for r in rows):
            continue
        t0 = time.time()
        try:
            r = run(N, block=2_000_000)
        except Exception as e:
            print(f"FAIL N={N}: {type(e).__name__}: {e}", flush=True); break
        r["wall_s"] = round(time.time() - t0, 1)
        rows.append(r)
        print(json.dumps({k: v for k, v in r.items() if k != "order_served"}), flush=True)
        json.dump(dict(corpus=dict(
            store=STORE, store_tokens=9_939_175_715, store_docs=9_667_613,
            store_bytes=19_878_351_430, dataset="HuggingFaceFW/fineweb-edu sample-10BT",
            encoder="gpt2 (tiktoken)", bijection_fail=0, held_out_tail=HELD,
            note="rungs are nested prefixes of the verified store; index built "
                 "directly in compressed form and read without inflating"),
            rows=rows), open(fp, "w"), indent=1)
    print("done", flush=True)
