"""make_vectors.py — regenerate the self-test ROMs from the golden oracle.

DEFINITIONS.
  golden.txt   the three-way oracle vectors (python -m euclid rtl-vectors)
  W            the self-test register width (45)
  CAN lines    'CAN <in_hex> <out_hex> <firings>' canonicalizer vectors

The self-test carries every CAN vector whose input AND output fit in W bits.
This script is the one source of vectors_in.mem / vectors_out.mem — the ROMs
are never hand-edited.
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
W = int(sys.argv[1]) if len(sys.argv) > 1 else 45
golden = os.path.join(HERE, "..", "..", "rtl", "vectors", "golden.txt")
fit = []
for line in open(golden):
    if not line.startswith("CAN"):
        continue
    _, a, b, _ = line.split()
    ia, ib = int(a, 16), int(b, 16)
    if ia < (1 << W) and ib < (1 << W):
        fit.append((ia, ib))
open(os.path.join(HERE, "vectors_in.mem"), "w").write(
    "".join(f"{a:012x}\n" for a, _ in fit))
open(os.path.join(HERE, "vectors_out.mem"), "w").write(
    "".join(f"{b:012x}\n" for _, b in fit))
open(os.path.join(HERE, "vectors_n.txt"), "w").write(str(len(fit)))
print(f"{len(fit)} vectors fit W={W}; ROMs regenerated")
