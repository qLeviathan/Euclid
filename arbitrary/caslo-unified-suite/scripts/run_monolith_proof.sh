#!/usr/bin/env bash
set -euo pipefail
export PYTHONPATH="${PYTHONPATH:-}:src:."
python caslo.py build --config configs/monolith.json --output models/caslo_default
pytest -q tests/test_monolith_controller.py tests/test_m2cplus.py tests/test_fm_pack_m2cplus.py tests/test_typed_relations.py tests/test_recursive_qa.py tests/test_qa.py
pytest -q tests/algebra tests/memory tests/generation tests/tensor tests/parity
pytest -q tests/long_context tests/test_audit.py tests/test_canonicalizer.py tests/test_natural_long_context.py tests/test_protocol.py tests/test_runtime.py tests/test_scheduler.py tests/test_semantic_retrieval.py tests/test_trace_replay.py tests/test_zeckendorf.py
python experiments/monolith_multistep_bench.py --model models/caslo_default --out results/monolith_multistep_math.json
python caslo.py bench --model models/caslo_default --no-source-records --prewarm metadata --repeats 20 --math-programs 8 > results/monolith_latency.json
