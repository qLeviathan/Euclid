#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONPATH=src:.
python -m pytest -q
python -m caslo_lm.cli typed-qa-bench --manifest data/fineweb_runtime84_manifest.json --out results/typed_relation_fineweb84.json
python -m caslo_lm.cli typed-qa --manifest data/fineweb_runtime84_manifest.json --question "What did Knox College host in the Lincoln-Douglas story, when did it honor Lincoln, and who directs its Lincoln Studies Center?" --out results/typed_relation_knox_proof.json >/dev/null
printf 'Typed relation proof complete.\n'
