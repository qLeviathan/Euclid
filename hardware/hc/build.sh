#!/usr/bin/env bash
# Rebuild the existing HC image for comparison only. No flash step.
set -euo pipefail
out=${1:?Supply a new output directory}
mkdir "$out"
out=$(cd "$out" && pwd)
cd hardware/hc
yosys -q -l "$out/yosys.log" -p "read_verilog -sv rtl/hc_uart.sv rtl/hc_cascade.sv rtl/hc_top.sv; synth_ice40 -nobram -top hc_top -json $out/hc.json"
nextpnr-ice40 --up5k --package sg48 --freq 12 --pcf hc.pcf --json "$out/hc.json" \
    --asc "$out/hc.asc" -l "$out/nextpnr.log" -q
icepack "$out/hc.asc" "$out/hc.bin"
grep 'Max frequency' "$out/nextpnr.log"
sha256sum "$out/hc.bin"
