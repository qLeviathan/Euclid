"""lego_remix — the estate's scaffold logic, reproduced on the FineWeb slice.

The corpomaker law (feb_20 v3.5-v3.9), restated:
  a sentence is a FIBONACCI-INDEX SKELETON; words are bricks; any word of the
  same index is the same brick shape; refilling slots yields sentences that
  never occurred, with coupling tiers (stride 1=LOCK, 2=RESO) preserved
  exactly, because coupling lives in the skeleton, not the words.

Here: index(t) = top Zeckendorf shell of t+1. We take a real corpus sentence,
extract its skeleton, refill every slot with a different same-index word
(deterministic rotation = the input), and verify against ALL 20.97M tokens
that the result appears nowhere in the corpus.
"""
import json, os, sys
import numpy as np
sys.path.insert(0, "/tmp/mw")
from euclid.corpus.store import BitsCorpus
from euclid.algebra.zeckendorf import encode_value
from euclid.corpus import tokenizer as tok

RES = "/tmp/mw/euclid/results"
corp = BitsCorpus(os.path.join(RES, "slice40m.bits"), os.path.join(RES, "manifest_head.jsonl"))
ids = np.array(list(corp.tokens(0, corp.n_tokens)), dtype=np.uint64)
print(f"corpus: {len(ids):,} tokens")

# corpus bigram set, packed (a<<32|b), for the novelty oracle
big = np.unique((ids[:-1] << np.uint64(32)) | ids[1:])
def bigram_in_corpus(a, b):
    v = np.uint64((a << 32) | b)
    i = np.searchsorted(big, v)
    return i < len(big) and big[i] == v

# index classes over the EFFECTIVE vocabulary, ranked by corpus frequency
freq = np.bincount(ids.astype(np.int64), minlength=50257)
D = np.array([encode_value(t + 1)[-1] for t in range(50257)], dtype=np.int64)
members = {}
for d in np.unique(D):
    cls = np.flatnonzero((D == d) & (freq > 20))          # real, attested words
    members[int(d)] = cls[np.argsort(-freq[cls])]

def skeleton(seq):  return [int(D[t]) for t in seq]
def tiers(sk):
    out = []
    for a, b in zip(sk, sk[1:]):
        s = abs(b - a)
        out.append("LOCK" if s == 1 else "RESO" if s == 2 else f"DIST{s}")
    return out

def remix(seq, rotation):
    """corpomaker _pick_word: same index, different word, deterministic
    rotation; no consecutive duplicates. rotation IS the input."""
    out = []
    counters = {}
    for t in seq:
        d = int(D[t])
        cls = members[d]
        k = counters.get(d, rotation)
        for probe in range(len(cls)):
            cand = int(cls[(k + probe) % len(cls)])
            if cand != t and (not out or cand != out[-1]):
                out.append(cand); counters[d] = k + probe + 1
                break
        else:
            out.append(int(t))
    return out

# find a clean corpus sentence: 9-14 tokens ending in '.', mostly wordy
DOT = tok.encode(".")[0]
start = None
for i in range(60_000, 200_000):
    if ids[i] == DOT:
        j = i + 1
        k = j
        while k < j + 20 and ids[k] != DOT:
            k += 1
        if 8 <= k - j <= 14:
            seg = [int(x) for x in ids[j:k + 1]]
            txt = tok.decode(seg)
            if txt.count("\n") == 0 and sum(c.isalpha() or c.isspace() for c in txt) > 0.85 * len(txt):
                start, seq = j, seg
                break
print(f"\nORIGINAL  (corpus @ token {start}):")
print("  ", repr(tok.decode(seq)))
sk = skeleton(seq)
print("   skeleton (top shells):", sk)
print("   coupling tiers       :", tiers(sk))

results = []
for rot in (1, 2, 5):
    r = remix(seq, rot)
    same_sk = skeleton(r) == sk
    novel_bigrams = sum(0 if bigram_in_corpus(a, b) else 1 for a, b in zip(r, r[1:]))
    in_corpus = novel_bigrams == 0
    results.append(dict(rotation=rot, tokens=r, text=tok.decode(r),
                        skeleton_identical=same_sk,
                        bigrams=len(r) - 1, bigrams_not_in_corpus=novel_bigrams,
                        sequence_in_corpus=in_corpus))
    print(f"\nREMIX rotation={rot}  skeleton_identical={same_sk}  "
          f"novel bigrams {novel_bigrams}/{len(r)-1}  -> "
          f"{'NOVEL SEQUENCE' if novel_bigrams else 'in corpus'}")
    print("  ", repr(tok.decode(r)))
json.dump(dict(original=dict(tokens=seq, text=tok.decode(seq), skeleton=sk, tiers=tiers(sk)),
               remixes=results, corpus_tokens=int(len(ids)),
               law="same skeleton => same coupling tiers; different words => never-seen sequence"),
          open("results/lego_remix.json", "w"), indent=1)
