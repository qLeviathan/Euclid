#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONPATH=src:.
python -m pytest -q
python -m caslo_lm.cli recursive-qa-bench \
  --manifest data/fineweb_runtime64_manifest.json \
  --out results/recursive_qa_fineweb64.json
python -m caslo_lm.cli recursive-qa \
  --manifest data/fineweb_runtime64_manifest.json \
  --question "Which number is larger: nations at the Nuclear Security Summit or experiments in the Magic School Bus polymer science kit, and by how many?" \
  --out results/recursive_qa_proof_question.json >/dev/null
printf 'Recursive QA proof complete.\n'
