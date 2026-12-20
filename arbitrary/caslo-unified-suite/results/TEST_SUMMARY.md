# M-2C+ test summary

The complete repository was executed in three bounded test gates because the combined historical suite exceeds this environment's single command execution window.

- `tests/test_fm_pack_m2cplus.py tests/test_m2cplus.py`: **6 passed**
- `tests/algebra tests/memory tests/generation tests/tensor tests/parity`: **16 passed**
- system/QA/long-context/live group: **28 passed**

Total: **50 passed, 0 failed**.

Raw console captures:

- `results/test_gate_new.txt`
- `results/test_gate_core.txt`
- `results/test_gate_system.txt`

The M-2C+ calibration also completed independently and produced `results/m2cplus_calibration.json` and `results/m2cplus_trace.ndjson.gz`.
