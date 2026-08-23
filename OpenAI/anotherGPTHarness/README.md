# CASLO current-environment harness

Files:

- `caslo_harness.py` - reference arithmetic, state, memory, generation, tensor implementation, and tests.
- `rtl/caslo_rewrite_engine.sv` - synthesizable-reference shape for the recurrence rewrite engine; not compiled in this environment because no HDL toolchain is installed.
- `results/` - raw result JSON from arithmetic, confluence, tensor, packing, streaming, long-context, and generation probes.
- `REPORT.md` - interpreted results and open propositions.

The PDF text used as a proxy natural-language corpus is intentionally not included in this package. Supply a text file with `--pdf-text`, or replace the corpus loader with a FineWeb shard reader when the real data is present.
