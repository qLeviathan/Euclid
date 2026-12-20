#!/usr/bin/env bash
# Run from the Euclid root with Icarus Verilog on PATH.
set -euo pipefail
d=$(mktemp -d)
cd Anthropic/euclid/rtl
iverilog -g2012 -s tb_all -o "$d/all" canonicalizer.sv fold_append.sv resolver.sv tb_all.sv
vvp "$d/all" | tee "$d/all.log"
grep -q '^VECTORS=260 PASS=260 FAIL=0 ALL-PASS' "$d/all.log"
cd ../fpga/colorlight
iverilog -g2012 -s tb_selftest -o "$d/rom" ../../rtl/canonicalizer.sv uart_tx.sv selftest_top.sv tb_selftest.sv
vvp "$d/rom" | tee "$d/rom.log"
grep -Eq '^VECTORS 120 PASS 120 FAIL 0 FIRINGS 71[[:space:]]+ALL-PASS' "$d/rom.log"
