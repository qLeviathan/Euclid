"""Book VI/XIV experiment: streaming ingestion from the verified store slice."""
import json, os, resource, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from euclid.corpus.store import BitsCorpus, manifest_provenance
from euclid.memory.store import Memory

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "..", "results")

def ingest(n_tokens, K=8, bits=None, manifest=None):
    bits = bits or os.path.join(RES, "slice40m.bits")
    manifest = manifest or os.path.join(RES, "manifest_head.jsonl")
    corp = BitsCorpus(bits, manifest)
    M = Memory(K=K)
    t0 = time.time()
    got = 0
    for doc_id, ids in corp.documents():
        if got + len(ids) > n_tokens:
            ids = ids[: n_tokens - got]
        if len(ids) > 1:
            M.observe(ids)
        got += len(ids)
        if got >= n_tokens:
            break
    dt = time.time() - t0
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024
    return M, dict(tokens=got, docs=M.n_docs, K=K, seconds=round(dt, 2),
                   tok_per_s=int(got / dt) if dt else 0, rss_mb=rss,
                   orders=M.stats()["orders"])

if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 100_000
    K = int(sys.argv[2]) if len(sys.argv) > 2 else 8
    M, st = ingest(n, K)
    prov = manifest_provenance(os.path.join(RES, "slice40m.bits"),
                               os.path.join(RES, "manifest_head.jsonl"),
                               dict(ingested=st))
    json.dump(prov, open(os.path.join(RES, "corpus_manifest.json"), "w"), indent=1)
    print(json.dumps(st))
