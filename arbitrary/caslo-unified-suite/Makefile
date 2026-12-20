PYTHON ?= python
export PYTHONPATH := src:.

.PHONY: proof m2cplus-proof test demo tensor live-sim hyperscale env package

proof:
	./scripts/run_full_proof.sh

m2cplus-proof:
	./scripts/run_m2cplus_proof.sh

test:
	$(PYTHON) -m pytest -q

demo:
	$(PYTHON) -m caslo_lm.cli demo --corpus data/alice_sample.txt --prompt "Alice " --max-new 64

tensor:
	$(PYTHON) -m caslo_lm.cli tensor-bench --batch 10000 --width 32

hyperscale:
	$(PYTHON) -m caslo_lm.cli hyperscale --sizes 2048,8192,32768,131072,1048576 --facts 64 --out results/hyperscale_context.json

live-sim:
	$(PYTHON) -m caslo_live.cli simulate --events 32 --out artifacts/live_demo.ndjson

env:
	$(PYTHON) -m caslo_lm.cli env
