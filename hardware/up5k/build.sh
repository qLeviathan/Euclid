#!/usr/bin/env bash
# Synthesis and packing only. No board access.
set -euo pipefail
export LC_ALL=C
src=Anthropic/euclid
out=${1:?Supply a new output directory}
mkdir "$out"
out=$(cd "$out" && pwd)
files=("$src"/rtl/{canonicalizer,fold_append,resolver}.sv "$src/fpga/colorlight/uart_tx.sv" hardware/i9/euclid_i9.sv hardware/up5k/euclid_up5k.sv)
yosys -q -l "$out/synth.log" -p "read_verilog -sv ${files[*]}; synth_ice40 -top euclid_up5k -json $out/up5k.json"
# Constrain the upper end of the nominal 6 MHz oscillator's 10% tolerance.
nextpnr-ice40 --up5k --package sg48 --freq 6.6 --seed 1 --threads 1 \
  --pcf hardware/hc/hc.pcf --json "$out/up5k.json" --asc "$out/up5k.asc" \
  --report "$out/report.json" > "$out/route.log" 2>&1 || { tail -28 "$out/route.log"; exit 1; }
grep -E 'ICESTORM_LC:|Max frequency' "$out/route.log"
# nextpnr derives a 6 MHz constraint from the HFOSC primitive itself.
python3 - "$out/report.json" <<'PY'
import json, sys
with open(sys.argv[1]) as f:
    clocks = list(json.load(f)["fmax"].values())
if len(clocks) != 1 or clocks[0]["achieved"] < 6.6:
    raise SystemExit("insufficient oscillator margin")
PY
icepack "$out/up5k.asc" "$out/up5k.bin"
sha256sum "$out/up5k.bin"
