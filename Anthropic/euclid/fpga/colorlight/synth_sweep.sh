#!/bin/bash
# Measure the real cost of a lane on the part, instead of estimating it.
set -e
OUT=/tmp/mw/work/synth
mkdir -p $OUT
echo "lanes,W,luts,ffs,carry,dff_lut,pct_of_24k"
for LANES in 1 21 34 55 89 144; do
  yosys -p "
    read_verilog -sv -DW=45 ../../rtl/canonicalizer.sv fabric.sv;
    chparam -set W 45 -set LANES $LANES fabric;
    hierarchy -top fabric;
    synth_ecp5 -json $OUT/f$LANES.json;
    stat
  " > $OUT/log$LANES.txt 2>&1
  L=$(grep -E "^\s+LUT4\s" $OUT/log$LANES.txt | tail -1 | awk '{print $2}')
  F=$(grep -E "^\s+TRELLIS_FF\s" $OUT/log$LANES.txt | tail -1 | awk '{print $2}')
  C=$(grep -E "^\s+CCU2C\s" $OUT/log$LANES.txt | tail -1 | awk '{print $2}')
  L=${L:-0}; F=${F:-0}; C=${C:-0}
  TOT=$((L + C*2))
  echo "$LANES,45,$L,$F,$C,$TOT,$(python3 -c "print(f'{100*$TOT/24000:.1f}')")"
done
