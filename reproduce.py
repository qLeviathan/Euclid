"""Euclid public checks. Default mode is offline, needs only Python and opens no hardware."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
CORE = ROOT / "Anthropic"
sys.path.insert(0, str(CORE))


def verify(condition, name):
    if not condition:
        raise ValueError(name)


def integrity():
    manifest = ROOT / "SHA256SUMS"
    if manifest.exists():
        entries = manifest.read_text(encoding="ascii").splitlines()
        for line in entries:
            sha, name = line.split("  ", 1)
            verify(hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name)
        print(f"Archive integrity: {len(entries)} files match SHA256SUMS")


def quick():
    from euclid.algebra.fold import fold_ordered, unfold_ordered
    from euclid.structure.fabric import settle

    data = "Euclid\nA B A B\nπ → 𝔽\n".encode("utf-8")
    bits, width = fold_ordered(data)
    verify(bytes(unfold_ordered(bits, width)) == data, "fold round trip")
    print(f"E01  Exact recovery of {len(data)} UTF-8 bytes from {width} bits")
    sample = settle([2, 2, 3])
    verify(sample == dict(shells=[2, 4], f_value=4, carries=0, splits=2), "settle")
    print(f"E08  [2, 2, 3] -> {sample['shells']} with {sample['splits']} splits")
    print("E09  Checking recorded requests and replies against regenerated expectations", flush=True)
    subprocess.run([sys.executable, "-B", "-S", "hardware/check.py", "replay",
                    "hardware/captures"], cwd=ROOT, check=True)


def fixtures():
    # The historical generators write their output in-place. Isolate them.
    with tempfile.TemporaryDirectory() as tmp:
        scratch = Path(tmp) / "euclid"
        src = CORE / "euclid"
        for name in ("experiments/rtl_vectors.py", "fpga/colorlight/make_vectors.py"):
            dst = scratch / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src / name, dst)
            subprocess.run([sys.executable, "-B", str(dst)], cwd=tmp, check=True,
                           env=dict(os.environ, PYTHONPATH=str(CORE)))
        for name in ("rtl/vectors/golden.txt", "fpga/colorlight/vectors_in.mem",
                     "fpga/colorlight/vectors_out.mem", "fpga/colorlight/vectors_n.txt"):
            verify((scratch / name).read_text() == (src / name).read_text(), name)
    print("Regenerated seed-77 vectors and self-test ROMs match after newline normalization")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true", help="also check GPT-2, fixtures and core tests")
    args = parser.parse_args()
    integrity()
    quick()
    if args.full:
        env = dict(os.environ, PYTHONPATH=str(CORE), PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
        subprocess.run([sys.executable, "-B", "verify_release_ledger.py"], cwd=ROOT, check=True, env=env)
        fixtures()
        subprocess.run([sys.executable, "-B", "-m", "pytest", "-p", "no:cacheprovider",
                        "-q", "euclid/tests"], cwd=CORE, env=env, check=True)
    print("PASS")


if __name__ == "__main__":
    main()
