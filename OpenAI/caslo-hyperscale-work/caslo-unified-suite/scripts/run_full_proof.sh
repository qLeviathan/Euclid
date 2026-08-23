#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONPATH=src:.
python -m pytest -q
python -m caslo_lm.cli demo --corpus data/alice_sample.txt --prompt "Alice " --max-new 32 --out results/proof_demo.json --ledger results/proof_demo_ledger.ndjson
python -m caslo_lm.cli live-language-demo --corpus data/alice_sample.txt --prompt "Alice " --max-new 8 --out results/proof_live_language.json --audit results/proof_device_trace.ndjson
python -m caslo_lm.cli tensor-bench --batch 2000 --width 32 > results/proof_tensor_bench.json
python -m caslo_lm.cli long-context --sizes 32,128,512,2048 --max-context 8 > results/proof_long_context.json
python -m caslo_lm.cli hyperscale --sizes 2048,131072 --facts 16 --physical-sample 64 --paper-sample 16 --out results/proof_hyperscale.json > results/proof_hyperscale.log
python -m caslo_live.cli simulate --events 8 --out artifacts/proof_live_demo.ndjson > results/proof_live_sim.json
python -m caslo_live.cli verify artifacts/proof_live_demo.ndjson > results/proof_live_verify.json
python -m caslo_lm.cli env > results/environment.json
printf '\nProof run complete. Read results/FINAL_REPORT.md for claim boundaries and open theorems.\n'
