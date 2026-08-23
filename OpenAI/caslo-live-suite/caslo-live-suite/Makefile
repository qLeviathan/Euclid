.PHONY: test sim serve
export PYTHONPATH := $(CURDIR)/src

test:
	pytest -q
sim:
	python -m caslo_live.cli simulate --events 64 --out artifacts/demo_trace.ndjson
serve:
	python -m caslo_live.cli serve --mode sim --port 8765
