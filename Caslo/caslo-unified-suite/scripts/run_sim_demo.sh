#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
export PYTHONPATH="$ROOT/src"
python -m caslo_live.cli selftest
python -m caslo_live.cli simulate --events 64 --out artifacts/demo_trace.ndjson
python -m caslo_live.cli verify artifacts/demo_trace.ndjson
