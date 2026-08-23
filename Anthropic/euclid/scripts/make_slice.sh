#!/usr/bin/env bash
# Rebuild the working slice from the corpus of record (run at repo root).
set -e
mkdir -p euclid/results
dd if=caslo_bits/store10bt/corpus.bits of=euclid/results/slice40m.bits bs=1M count=40
head -c 3000000 caslo_bits/store10bt/corpus.manifest.jsonl > euclid/results/manifest_head.jsonl
echo "slice ready: euclid/results/slice40m.bits (20.97M tokens)"
