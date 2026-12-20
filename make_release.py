"""Build a results-only archive by default. Never publishes or contacts a remote."""
import argparse
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parent
CORE = "Anthropic/euclid/"
LIVE = "OpenAI/caslo-live-suite/caslo-live-suite/src/caslo_live/"
PATHS = """
README.md RELEASE_REPRODUCTION.md CITATION.cff PUBLISHING.md
publication/README.md publication/NOTICE.txt publication_guard.py
reproduce.py verify_release_ledger.py requirements-release.txt make_release.py
bridge/cross_validate.py bridge/results/generation_audit.ndjson bridge/results/cross_validation.json
hardware/README.md hardware/check.py hardware/vectors.py hardware/results.json hardware/captures/hc/restored.json
hardware/i9/build.sh hardware/i9/euclid_i9.sv hardware/i9/i9.lpf
hardware/i9/run_sram.sh hardware/i9/tb_uart.sv
hardware/hc/build.sh hardware/hc/hc.pcf hardware/hc/rtl/hc_cascade.sv
hardware/hc/rtl/hc_uart.sv hardware/hc/rtl/hc_top.sv
hardware/up5k/build.sh hardware/up5k/euclid_up5k.sv hardware/simulate.sh
""".split()
PATHS += [LIVE + f for f in ("__init__.py", "events.py", "audit.py")]
PATHS += [f"hardware/captures/{b}.{ext}" for b in ("A","B","C","D","hc/D")
          for ext in ("tx", "rx", "json")]
PATHS += [CORE + f for f in """
__init__.py experiments/__init__.py experiments/generation_eval.py
experiments/rtl_vectors.py experiments/fineweb_ingest.py
rtl/canonicalizer.sv rtl/fold_append.sv rtl/resolver.sv rtl/tb_all.sv rtl/vectors/golden.txt
fpga/colorlight/uart_tx.sv fpga/colorlight/selftest_top.sv fpga/colorlight/tb_selftest.sv
fpga/colorlight/make_vectors.py fpga/colorlight/vectors_n.txt
fpga/colorlight/vectors_in.mem fpga/colorlight/vectors_out.mem
""".split()]
MODULES = {
    "algebra": "__init__ fibdelta fibonacci fold phi products rewind schedule shells state threepass zeckendorf",
    "corpus": "__init__ hierarchy store tokenizer",
    "generation": "__init__ interact model resolve",
    "memory": "__init__ fmindex retrieve store",
    "structure": "fabric spine",
    "tensor": "__init__ canonical diskmemory dualrail fold memory packed state",
    "trace": "__init__ ledger replay schema",
    "tests": """__init__ test_algebra test_diskmemory test_dualrail test_fabric test_fibdelta
              test_fold test_generation test_long_context test_memory test_packed test_phi
              test_products test_replay test_resolution test_rewind test_schedule test_shells
              test_spine test_state_order test_tensor_parity""",
}
for module, names in MODULES.items():
    PATHS.extend(f"{CORE}{module}/{name}.py" for name in names.split())


def package_private():
    files = {}
    for name in sorted(PATHS):
        path = ROOT / name
        if path.resolve() != path or not path.is_file() or path.stat().st_size > 500000:
            raise ValueError(name)
        data = path.read_bytes()
        if path.suffix not in (".tx", ".rx"):
            data.decode("utf-8")
            data = data.replace(b"\r\n", b"\n")
        files[name] = data
    checks = "".join(f"{sha256(data).hexdigest()}  {name}\n" for name, data in files.items())
    files["SHA256SUMS"] = checks.encode("ascii")
    out = ROOT / "dist" / "private" / "PRIVATE-Euclid-research.zip"
    out.parent.mkdir(exist_ok=True, parents=True)
    with ZipFile(out, "w") as archive:
        for name, data in files.items():
            info = ZipInfo("Euclid/" + name)
            info.create_system = 3
            info.external_attr = (0o100755 if name.endswith(".sh") else 0o100644) << 16
            archive.writestr(info, data, ZIP_DEFLATED, compresslevel=9)
    digest = sha256(out.read_bytes()).hexdigest()
    out.with_suffix(".zip.sha256").write_bytes(f"{digest}  {out.name}\n".encode("ascii"))
    print(f"{out.name}: {len(files)} entries, {out.stat().st_size} bytes, SHA256 {digest}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--private", action="store_true", help="Include sensitive source and wire captures")
    mode.add_argument("--verify", action="store_true", help="Check the results-only archive without writing")
    opts = parser.parse_args()
    if opts.private:
        package_private()
    else:
        from publication_guard import public_package
        public_package(verify_only=opts.verify)
