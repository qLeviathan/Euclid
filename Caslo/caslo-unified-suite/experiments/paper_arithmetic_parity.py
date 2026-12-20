from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

from caslo_live.canonicalizer import Canonicalizer
from caslo_lm.algebra.ahlbach_three_pass import add_three_pass
from caslo_lm.algebra.zeckendorf import encode_value, value


def random_canonical(rng: random.Random, width: int, density: float = 0.28) -> tuple[int, ...]:
    d = [0] * width
    prev = 0
    for i in range(width):
        if not prev and rng.random() < density:
            d[i] = 1
        prev = d[i]
    while len(d) > 1 and d[-1] == 0:
        d.pop()
    return tuple(d)


def run(width: int, trials: int, seed: int) -> dict:
    rng = random.Random(seed)
    failures = 0
    paper_windows = 0
    paper_rewrites = 0
    local_cycles = 0
    local_rules = 0
    local_touched = 0
    nonempty = 0

    for _ in range(trials):
        a = random_canonical(rng, width)
        b = random_canonical(rng, width)
        p, ptrace = add_three_pass(a, b, trace=True)

        c = Canonicalizer(width=width + 16)
        c.load(a)
        positions = [i for i, bit in enumerate(b) if bit]
        if positions:
            r = c.inject_positions(positions)
            local_cycles += r.cycles
            local_rules += r.rules
            local_touched += len(r.touched)
            nonempty += 1
            l = r.state
        else:
            l = c.snapshot()

        oracle = encode_value(value(a) + value(b))
        if p != oracle or l != oracle:
            failures += 1
        paper_windows += ptrace.total_windows
        paper_rewrites += ptrace.total_rewrites

    denom = max(nonempty, 1)
    return {
        "width": width,
        "trials": trials,
        "parity_failures": failures,
        "paper_mean_windows": paper_windows / trials,
        "paper_mean_rewrites": paper_rewrites / trials,
        "local_mean_cycles_nonempty": local_cycles / denom,
        "local_mean_rules_nonempty": local_rules / denom,
        "local_mean_touched_nonempty": local_touched / denom,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", type=int, default=1000)
    ap.add_argument("--widths", type=int, nargs="+", default=[32, 128, 512])
    ap.add_argument("--seed", type=int, default=20260823)
    ap.add_argument("--out", default="results/paper_arithmetic_parity.json")
    args = ap.parse_args()
    rows = [run(w, args.trials, args.seed + w) for w in args.widths]
    out = {"source": "Ahlbach et al. three-pass vs CASLO frontier vs greedy oracle", "rows": rows}
    Path(args.out).write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
