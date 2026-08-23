"""euclid — one command surface for the whole construction (Book XXVII).

  python3 -m euclid selftest        fast core proofs, no dependencies
  python3 -m euclid test            full pytest suite
  python3 -m euclid ingest N [K]    build memory from the FineWeb slice
  python3 -m euclid demo            corpus -> memory -> generate -> replay -> metrics
  python3 -m euclid generate "txt"  prompt through the model (needs tiktoken)
  python3 -m euclid bench-tensor    reference vs tensor throughput
  python3 -m euclid longctx         needle + step-cost experiment
  python3 -m euclid rtl-vectors     regenerate golden vectors from the oracle
  python3 -m euclid rtl-sim         iverilog three-way parity run
  python3 -m euclid report          rebuild the lab cockpit from results/
"""
import json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
RES = os.path.join(HERE, "results")

def selftest():
    """The acceptance core with zero external dependencies (no tiktoken, no
    numpy needed for these): algebra, fold, order, memory, generation, replay."""
    from euclid.algebra.zeckendorf import canonicalize, encode_value, value, validate
    from euclid.algebra.fold import fold_ordered, unfold_ordered
    from euclid.memory.store import Memory
    from euclid.generation.model import generate
    from euclid.trace.replay import replay, verify
    import itertools, random
    ok = 0
    def T(name, cond):
        nonlocal ok
        assert cond, name
        ok += 1
        print(f"  PASS {name}")
    random.seed(1)
    Z = {2: 5, 3: 2, 7: 1}
    C, _ = canonicalize(Z)
    T("Prop1 value preservation", value(C) == value(Z))
    T("Prop2 idempotence", canonicalize(C)[0] == C)
    T("Prop3 uniqueness", sorted(C) == encode_value(value(Z)) and validate(C))
    seqs = list(itertools.product(range(4), repeat=4))
    T("Prop4 fold injectivity (256 seqs)",
      len({fold_ordered(list(s)) for s in seqs}) == 256)
    s = [random.randrange(0, 50257) for _ in range(30)]
    T("fold roundtrip", unfold_ordered(*fold_ordered(s)) == s)
    TOY = [1, 2, 3, 4, 1, 2, 3, 5, 1, 2, 3, 4]
    M = Memory(K=4).observe(TOY)
    a, _ = generate([1, 2], M, 6)
    b, _ = generate([1, 2], M, 6)
    T("Theorem E determinism", a == b and len(a) == 6)
    filler = [11, 13] * 300
    out, _ = generate([50101, 50102] + filler + [50101], Memory(K=4), 1)
    T("Theorem G needle via overlay", out == [50102])
    o1, t1 = replay([1, 2], M, 6)
    T("Theorem K replay identity", verify([1, 2], M, o1, [dict(r) for r in t1]))
    A = Memory(K=3).observe(TOY[:7]); B = Memory(K=3).observe(TOY[7:])
    C2 = Memory(K=3).observe(TOY[:7]).observe(TOY[7:])
    T("memory confluence (document batches)", A.merge(B).snapshot_eq(C2))
    print(f"selftest: {ok}/{ok} PASS")

def demo():
    from euclid.experiments.fineweb_ingest import ingest
    from euclid.corpus.store import BitsCorpus
    from euclid.generation.model import generate
    from euclid.trace.ledger import Ledger
    from euclid.trace.replay import verify
    from euclid.corpus import tokenizer as tok
    corp = BitsCorpus(os.path.join(RES, "slice40m.bits"),
                      os.path.join(RES, "manifest_head.jsonl"))
    print("[1/5] ingest 200k tokens ...")
    M, st = ingest(200_000, 8)
    print("     ", json.dumps(st))
    prompt = list(corp.tokens(1_000, 24))
    print("[2/5] prompt:", repr(tok.decode(prompt))[:100])
    sink = []
    t0 = time.time()
    out, state = generate(prompt, M, 40, trace_sink=sink)
    dt = time.time() - t0
    print("[3/5] generated %d tokens in %.2fs:" % (len(out), dt))
    print("     ", repr(tok.decode(out))[:200])
    led = Ledger(os.path.join(RES, "demo_trace.jsonl"))
    for r in sink:
        led.write("step", r)
    led.close()
    print("[4/5] ledger: results/demo_trace.jsonl (%d records)" % len(sink))
    ok = verify(prompt, M, out, sink)
    print("[5/5] replay identity:", "EXACT" if ok else "DIVERGED")
    amb = sum(1 for r in sink if r.get("resolution", {}).get("survivors", [1])[0] > 1)
    print("      ambiguous steps resolved: %d/%d | tiers used: %s"
          % (amb, len(sink),
             {t: sum(1 for r in sink if r.get('tier') == t) for t in ('live', 'longterm')}))
    json.dump(dict(prompt=prompt, emitted=out, seconds=round(dt, 2),
                   replay_exact=ok, ambiguous=amb, steps=len(sink)),
              open(os.path.join(RES, "demo_summary.json"), "w"), indent=1)

def bench_tensor():
    import numpy as np, random
    from euclid.tensor.canonical import inject
    from euclid.tensor.memory import TensorMemory
    from euclid.memory.store import Memory
    from euclid.algebra.zeckendorf import canonicalize, shells_of, mask_of, encode_value
    random.seed(7)
    toks = [random.randrange(0, 50257) for _ in range(20000)]
    masks = np.array([mask_of(encode_value(t + 1)) for t in toks], dtype=np.uint64)
    t0 = time.time()
    for t in toks[:2000]:
        canonicalize({k: 1 for k in encode_value(t + 1)})
    ref_ops = 2000 / (time.time() - t0)
    regs = np.zeros(len(masks), dtype=np.uint64)
    t0 = time.time()
    inject(regs, masks)
    ten_ops = len(masks) / (time.time() - t0)
    ids = [random.randrange(0, 2000) for _ in range(400_000)]
    t0 = time.time(); Memory(K=3).observe(ids); ref_b = len(ids) / (time.time() - t0)
    t0 = time.time(); TensorMemory(K=3).build(ids); ten_b = len(ids) / (time.time() - t0)
    out = dict(canonicalize_ref_per_s=int(ref_ops), canonicalize_tensor_per_s=int(ten_ops),
               canonicalize_speedup=round(ten_ops / ref_ops, 1),
               memory_build_ref_tok_s=int(ref_b), memory_build_tensor_tok_s=int(ten_b),
               memory_build_speedup=round(ten_b / ref_b, 1))
    json.dump(out, open(os.path.join(RES, "bench_tensor.json"), "w"), indent=1)
    print(json.dumps(out, indent=1))

def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "selftest"
    if cmd == "selftest":
        selftest()
    elif cmd == "test":
        sys.exit(subprocess.call([sys.executable, "-m", "pytest",
                                  os.path.join(HERE, "tests"), "-q"]))
    elif cmd == "ingest":
        from euclid.experiments.fineweb_ingest import ingest
        n = int(sys.argv[2]) if len(sys.argv) > 2 else 100_000
        K = int(sys.argv[3]) if len(sys.argv) > 3 else 8
        _, st = ingest(n, K)
        print(json.dumps(st))
    elif cmd == "demo":
        demo()
    elif cmd == "generate":
        from euclid.experiments.fineweb_ingest import ingest
        from euclid.generation.model import generate
        from euclid.corpus import tokenizer as tok
        M, _ = ingest(1_000_000, 8)
        ids = tok.encode(sys.argv[2])
        out, _ = generate(ids, M, int(sys.argv[3]) if len(sys.argv) > 3 else 40)
        print(tok.decode(out))
    elif cmd == "bench-tensor":
        bench_tensor()
    elif cmd == "longctx":
        subprocess.call([sys.executable, os.path.join(HERE, "experiments", "long_context.py")])
    elif cmd == "rtl-vectors":
        subprocess.call([sys.executable, os.path.join(HERE, "experiments", "rtl_vectors.py")])
    elif cmd == "rtl-sim":
        os.chdir(os.path.join(HERE, "rtl"))
        subprocess.call(["iverilog", "-g2012", "-o", "tb_all", "canonicalizer.sv",
                         "fold_append.sv", "resolver.sv", "tb_all.sv"])
        sys.exit(subprocess.call(["vvp", "tb_all"]))
    elif cmd == "report":
        from euclid.report import build
        print(build())
    else:
        print(__doc__)

if __name__ == "__main__":
    main()
