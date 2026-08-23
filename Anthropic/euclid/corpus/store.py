"""euclid.corpus.store — streaming FineWeb observation (Book VI).

Reads the estate's verified store (packed u16 gpt2 ids + JSONL manifest).
observe() is the single ingestion primitive: one document at a time, so one
shard, many shards, or continuing growth all reduce to repeated observe().
"""
import json, os, struct

class BitsCorpus:
    def __init__(self, bits_path, manifest_path=None):
        self.bits_path = bits_path
        self.manifest_path = manifest_path
        self.n_tokens = os.path.getsize(bits_path) // 2

    def tokens(self, start=0, count=None):
        """Stream token ids [start, start+count)."""
        count = self.n_tokens - start if count is None else min(count, self.n_tokens - start)
        with open(self.bits_path, "rb") as f:
            f.seek(start * 2)
            CH = 1 << 20
            left = count
            while left > 0:
                chunk = f.read(min(CH, left) * 2)
                if not chunk:
                    break
                ids = struct.unpack("<%dH" % (len(chunk) // 2), chunk)
                left -= len(ids)
                yield from ids

    def documents(self, limit=None):
        """Yield (doc_id, token_list) using the manifest for boundaries."""
        n = 0
        with open(self.manifest_path) as mf, open(self.bits_path, "rb") as bf:
            for line in mf:
                if limit is not None and n >= limit:
                    return
                r = json.loads(line)
                off, cnt = r["offset"], r["n_tokens"]
                if (off + cnt) * 2 > os.path.getsize(self.bits_path):
                    return
                bf.seek(off * 2)
                ids = list(struct.unpack("<%dH" % cnt, bf.read(cnt * 2)))
                yield r["doc_id"], ids
                n += 1

def manifest_provenance(bits_path, manifest_path, extra=None):
    d = dict(dataset="HuggingFaceFW/fineweb-edu sample-10BT",
             upstream_store="caslo_bits/store10bt (9,939,175,715 tokens, bijection_fail=0)",
             slice_bytes=os.path.getsize(bits_path),
             slice_tokens=os.path.getsize(bits_path) // 2,
             tokenizer="gpt2 (tiktoken)", vocab=50257,
             representation="Zeckendorf shells >= 2, fibcode tape, W by value")
    if extra:
        d.update(extra)
    return d
