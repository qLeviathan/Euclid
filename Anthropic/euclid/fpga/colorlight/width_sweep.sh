#!/bin/bash
# width_sweep.sh — the real cost of REGISTER WIDTH alone, lanes fixed at 1.
#
# synth_sweep.sh fixes W and sweeps LANES (lane cost). This fixes LANES=1 and
# sweeps W (register cost), so "always use a larger register" can be priced
# in real LUTs and real place-and-route Fmax instead of guessed. Companion to
# register_overflow_v0.py, which finds the minimum W that never drops a bit
# on real corpus data — this script prices what each candidate W actually
# costs on the part.
#
# Needs a yosys/nextpnr-ecp5 pair from the SAME toolchain generation. The
# distro yosys (0.9) and this box's nextpnr-ecp5 (0.7) do not agree on JSON
# schema and nextpnr will error "Expecting string value but got integer" —
# use a matched pair, e.g. /opt/oss-cad-suite/bin, if that happens.
set -e
OUT=/tmp/mw/work/width_sweep
mkdir -p "$OUT"
cd "$(dirname "$0")"
echo "W,luts,ccu2c,ffs,fmax_mhz,timing,pct_of_24k" | tee "$OUT/width_pnr.csv"
for W in 24 32 45 64 89 128 144; do
  yosys -p "
    read_verilog -sv ../../rtl/canonicalizer.sv fabric.sv fabric_top.sv;
    chparam -set W $W -set LANES 1 fabric_top;
    hierarchy -top fabric_top;
    synth_ecp5 -json $OUT/w$W.json;
    stat
  " > "$OUT/synth_$W.log" 2>&1
  nextpnr-ecp5 --25k --package CABGA256 --speed 6 \
    --json "$OUT/w$W.json" --lpf fabric_top.lpf --textcfg "$OUT/w$W.config" \
    --freq 25 > "$OUT/pnr_$W.log" 2>&1 || true
  L=$(grep -E "^\s+LUT4\s" "$OUT/synth_$W.log" | tail -1 | awk '{print $2}')
  F=$(grep -E "^\s+TRELLIS_FF\s" "$OUT/synth_$W.log" | tail -1 | awk '{print $2}')
  C=$(grep -E "^\s+CCU2C\s" "$OUT/synth_$W.log" | tail -1 | awk '{print $2}')
  FMAX=$(grep "Max frequency for clock" "$OUT/pnr_$W.log" | tail -1 | grep -oE "[0-9]+\.[0-9]+ MHz" | head -1 | grep -oE "[0-9.]+")
  TIMING=$(grep "Max frequency for clock" "$OUT/pnr_$W.log" | tail -1 | grep -q "PASS" && echo PASS || echo FAIL)
  L=${L:-0}; F=${F:-0}; C=${C:-0}; FMAX=${FMAX:-0}
  TOT=$((L + C*2))
  echo "$W,$L,$C,$F,$FMAX,$TIMING,$(python3 -c "print(f'{100*$TOT/24000:.1f}')")" | tee -a "$OUT/width_pnr.csv"
done
cp "$OUT/width_pnr.csv" "$(dirname "$0")/width_pnr.csv"
echo "wrote width_pnr.csv"
