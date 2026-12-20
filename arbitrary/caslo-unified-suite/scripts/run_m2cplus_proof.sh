#!/usr/bin/env bash
set -euo pipefail
export PYTHONPATH="${PYTHONPATH:-src:.}"

echo '[1/4] M-2C+ new gates'
python -m pytest -q tests/test_fm_pack_m2cplus.py tests/test_m2cplus.py

echo '[2/4] core algebra/memory/generation/tensor/parity'
python -m pytest -q tests/algebra tests/memory tests/generation tests/tensor tests/parity

echo '[3/4] system/QA/long-context/live gates'
python -m pytest -q \
  tests/test_audit.py tests/test_canonicalizer.py tests/test_natural_long_context.py \
  tests/test_protocol.py tests/test_qa.py tests/test_recursive_qa.py tests/test_runtime.py \
  tests/test_scheduler.py tests/test_semantic_retrieval.py tests/test_trace_replay.py \
  tests/test_typed_relations.py tests/test_zeckendorf.py tests/long_context

echo '[4/4] three-domain calibration + trace capture'
python -m experiments.m2cplus_calibration

echo 'M-2C+ proof complete: read results/M2C_PLUS_REPORT.md'
