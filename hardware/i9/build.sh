#!/usr/bin/env bash
# From the Euclid root. Only builds and simulates. No programmer is invoked.
set -euo pipefail
export LC_ALL=C
src=Anthropic/euclid
out=${1:?Supply a new output directory}
mkdir "$out"
out=$(cd "$out" && pwd)
files=("$src"/rtl/{canonicalizer,fold_append,resolver}.sv "$src/fpga/colorlight/uart_tx.sv" hardware/i9/euclid_i9.sv)
python3 -B hardware/check.py sim "$out"
iverilog -g2012 -s tb_uart -o "$out/uart" "${files[@]}" hardware/i9/tb_uart.sv
(cd "$out" && vvp ./uart) | tee "$out/uart.log"
grep -q '^UART PASS 260 transactions' "$out/uart.log"
# Run from a fixed relative source layout for a repeatable netlist.
yosys -q -l "$out/synth.log" -p "read_verilog -sv ${files[*]}; synth_ecp5 -top euclid_i9 -json $out/i9.json"
nextpnr-ecp5 --45k --package CABGA381 --speed 6 --freq 25 --seed 1 --threads 1 \
  --lpf hardware/i9/i9.lpf --json "$out/i9.json" --textcfg "$out/i9.config" \
  --report "$out/report.json" > "$out/route.log" 2>&1 || { tail -30 "$out/route.log"; exit 1; }
grep 'Max frequency' "$out/route.log"
ecppack --compress "$out/i9.config" "$out/i9.bit"
sha256sum "$out/i9.bit"
