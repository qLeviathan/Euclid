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
python -m caslo_lm.cli natural-demo --target-tokens 5000 --max-new 8 --out results/proof_natural_demo.json > results/proof_natural_demo.log
if [[ ! -f data/fineweb_viewer_sample.json ]]; then
  echo "FineWeb viewer fixture missing; attempting public Dataset Viewer fetch..."
  python scripts/fetch_fineweb_viewer_fixture.py || true
fi
if [[ -f data/fineweb_viewer_sample.json ]]; then
  python -m caslo_lm.cli semantic-demo --target-tokens 5000 --max-new 8 --out results/proof_semantic_demo.json > results/proof_semantic_demo.log
else
  echo "Semantic FineWeb smoke skipped: fixture unavailable. Core semantic unit tests still ran."
fi
python -m caslo_live.cli simulate --events 8 --out artifacts/proof_live_demo.ndjson > results/proof_live_sim.json
python -m caslo_live.cli verify artifacts/proof_live_demo.ndjson > results/proof_live_verify.json
python -m caslo_lm.cli qa-bench --out results/qa/proof_available_data_qa.json > results/qa/proof_available_data_qa.log
python -m caslo_lm.cli recursive-qa-bench --manifest data/fineweb_runtime64_manifest.json --out results/proof_recursive_qa.json > results/proof_recursive_qa.log
python -m caslo_lm.cli env > results/environment.json
printf '\nProof run complete. Read results/FINAL_REPORT.md for claim boundaries and open theorems.\n'
