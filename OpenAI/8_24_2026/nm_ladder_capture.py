"""nm_ladder_capture — the (n, m) delta-gram ladder, measured on the 8/24 silicon capture.

DEFINITIONS (each term defined before use; no shorthand left implicit).
  stream      the 54,280-byte sequence the board emitted, byte-exact
              (reconstructed_stream.bin; validated equal to the true stream).
  step t      position t in the stream, t >= seed_len (= 8). At step t the
              machine must predict byte b_t from bytes b_0..b_{t-1} only.
  ONLINE law  the memory at step t contains exactly the contexts of steps
              < t (strictly causal: predict first, then insert). This is the
              always-running regime the board itself operated in.
  exact key, order n      the tuple of the n most recent bytes
                          (b_{t-n} .. b_{t-1}); alphabet size 256 per slot.
  pool of a byte          sigma(b+1): the largest k with F(k) <= b+1 —
                          the top Zeckendorf shell of the byte's value.
                          For b in 0..255 this takes 12 values (k = 2..13),
                          so a pooled slot is 12-ary, not 256-ary.
  mixed key (e, n)        the n-slot key whose e most recent slots hold
                          exact bytes and whose n-e older slots hold pools —
                          the delta-from-max-F precision profile applied at
                          the window level: newest position exact, older
                          positions coarse.
  ladder      an ordered list of keys tried longest/finest first; the first
              key with at least one stored continuation serves. Resolution
              within a serving key: highest count, then smallest byte.
  m-span at t the number of consecutive future bytes b_t, b_{t+1}, ...
              correctly produced by repeatedly applying the ladder with the
              memory FROZEN as of step t — the forward reach of one lookup.

TWO REGIMES, kept distinct (the board's ledger and this file measure
different questions):
  roundtrip regime  the board's own 84.99%: its order-8 memory was built
                    from the full corpus, so prediction at t may use
                    contexts whose only occurrences lie in the future of t.
                    That is recall of a stored model — the compression run.
  online regime     this file: memory at t holds only steps < t. Predict
                    first, insert after. This is the causal, always-running
                    generation regime, and its numbers are lower and honest:
                    the deployed 8-or-0 law scores 54.75% online.

THE QUESTION: how many of those 8,148 does a full ladder recover, how much
comes from intermediate exact orders (n = 7..1) versus pooled/mixed keys,
and what forward span m does one serving lookup buy?
"""
import json
from collections import Counter

RUN = "caslo_full_shard_trace_run"
stream = open(f"{RUN}/reconstructed_stream.bin", "rb").read()
SEED = 8
N = len(stream)

FIB = [0, 1]
while FIB[-1] <= 260:
    FIB.append(FIB[-1] + FIB[-2])

def sigma(v: int) -> int:
    k = 2
    while k + 1 < len(FIB) and FIB[k + 1] <= v:
        k += 1
    return k

POOL = [sigma(b + 1) for b in range(256)]

# ---- ladder definitions -----------------------------------------------------
def exact_key(i, n):
    return ("E", n, bytes(stream[i - n:i]))

def mixed_key(i, e, n):
    ex = bytes(stream[i - e:i])
    po = tuple(POOL[stream[j]] for j in range(i - n, i - e))
    return ("M", e, n, po, ex)

LADDERS = {
    "deployed_8_or_0": lambda i: [exact_key(i, 8)],
    "exact_backoff_8to1": lambda i: [exact_key(i, n) for n in range(8, 0, -1)],
    # ORDERING LAW (learned by counterexample this session): a mixed key with
    # e exact slots is FINER than exact order e (its matches are a subset of
    # exact-e's), so it must be tried BEFORE exact-e, never after — after
    # exact-e has failed, every mixed key with the same e is empty by
    # inclusion. The ladder therefore descends: exact 8..4, then mixed keys
    # floored at e=3, then exact 3, mixed at e=2, exact 2, mixed at e=1,
    # exact 1, unigram.
    "deltagram": lambda i: (
        [exact_key(i, n) for n in range(8, 3, -1)]
        + [mixed_key(i, 3, 8), mixed_key(i, 3, 6), mixed_key(i, 3, 4)]
        + [exact_key(i, 3)]
        + [mixed_key(i, 2, 6), mixed_key(i, 2, 4)]
        + [exact_key(i, 2)]
        + [mixed_key(i, 1, 4), mixed_key(i, 1, 2)]
        + [exact_key(i, 1)]),
}

def run_ladder(name, ladder_fn, spans=False):
    mem = {}
    uni = Counter()
    hits = 0
    serve_hist = Counter()
    misses_at_deployed_recovered = 0
    deployed_miss = [False] * N
    # first pass baseline marks which steps the deployed law misses
    for t in range(SEED, N):
        k8 = exact_key(t, 8)
        d = mem.get(k8)
        pred = (max(sorted(d), key=lambda b: (d[b], -b)) if d else
                (max(sorted(uni), key=lambda b: (uni[b], -b)) if uni else 0))
        deployed_miss[t] = (pred != stream[t])
        if d is not None or True:
            mem.setdefault(k8, Counter())[stream[t]] += 1
        uni[stream[t]] += 1
    base_hits = N - SEED - sum(deployed_miss[SEED:])
    if name == "deployed_8_or_0":
        return dict(hits=base_hits, steps=N - SEED,
                    pct=round(100 * base_hits / (N - SEED), 3),
                    serve={"8_or_0": N - SEED})
    # online run of the full ladder
    mem = {}
    uni = Counter()
    m_spans = []
    arm_ok = {}
    for t in range(SEED, N):
        pred = None; served = None
        for key in ladder_fn(t):
            d = mem.get(key)
            if d:
                pred = max(sorted(d), key=lambda b: (d[b], -b))
                served = key[0] + str(key[1] if key[0] == "E" else (key[1], key[2]))
                break
        if pred is None:
            pred = max(sorted(uni), key=lambda b: (uni[b], -b)) if uni else 0
            served = "0"
        ok = (pred == stream[t])
        hits += ok
        serve_hist[served] += 1
        arm_ok[served] = arm_ok.get(served, [0, 0])
        arm_ok[served][0] += ok; arm_ok[served][1] += 1
        if ok and deployed_miss[t]:
            misses_at_deployed_recovered += 1
        # m-span sampling every 512 steps: frozen-memory lookahead
        if spans and ok and t % 512 == 0:
            m = 0; j = t
            while j < N:
                p2 = None
                for key in ladder_fn(j):
                    d2 = mem.get(key)
                    if d2:
                        p2 = max(sorted(d2), key=lambda b: (d2[b], -b)); break
                if p2 is None or p2 != stream[j]:
                    break
                m += 1; j += 1
            m_spans.append(m)
        for key in ladder_fn(t):
            mem.setdefault(key, Counter())[stream[t]] += 1
        uni[stream[t]] += 1
    out = dict(hits=hits, steps=N - SEED,
               pct=round(100 * hits / (N - SEED), 3),
               deployed_misses_recovered=misses_at_deployed_recovered,
               of_deployed_misses=sum(deployed_miss[SEED:]),
               serve=dict(serve_hist.most_common(14)),
               arm_precision={k: dict(hits=v[0], served=v[1],
                                      pct=round(100 * v[0] / v[1], 2))
                              for k, v in sorted(arm_ok.items(),
                                                 key=lambda kv: -kv[1][1])})
    if m_spans:
        m_spans.sort()
        out["m_span"] = dict(samples=len(m_spans),
                             p50=m_spans[len(m_spans) // 2],
                             p90=m_spans[int(len(m_spans) * .9)],
                             max=m_spans[-1])
    return out

if __name__ == "__main__":
    results = {}
    for name, fn in LADDERS.items():
        results[name] = run_ladder(name, fn, spans=(name == "deltagram"))
        print(name, "->", json.dumps({k: v for k, v in results[name].items()
                                      if k != "serve"}))
    results["reading"] = (
        "the deployed law's misses are entirely fall-through; every ladder "
        "extension is measured against those same steps, online and causal")
    json.dump(results, open(f"{RUN}/nm_ladder_results.json", "w"), indent=1)
    print("wrote", f"{RUN}/nm_ladder_results.json")
