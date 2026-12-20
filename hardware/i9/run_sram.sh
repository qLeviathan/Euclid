#!/usr/bin/env bash
# Run only on a confirmed Colorlight i9 v7.2. Replaces volatile configuration.
set -euo pipefail
if [[ $# != 6 || $1 != --i9-v72-sram || ! $2 =~ ^[ABC]$ || ! $3 =~ ^[[:xdigit:]]+$ ]]; then
    echo "usage: $0 --i9-v72-sram A|B|C DAP_SERIAL TTY BUILD_DIR CAPTURE_DIR" >&2
    exit 2
fi
board=$2
serial=$3
port=$4
build=$5
out=$6
test -d "$out"
test -s "$build/i9.bit"
test -c "$port"
test ! -e "$out/$board.json"
test ! -e "$out/$board.tx"
test ! -e "$out/$board.rx"
grep -q '^UART PASS 260 transactions' "$build/uart.log"
python3 -B - "$port" "$serial" "$build/report.json" <<'PY'
import json, sys
from serial.tools.list_ports import comports
ports = [p.device for p in comports() if (p.vid,p.pid,p.serial_number)
         == (0x0d28,0x0204,sys.argv[2])]
if ports != [sys.argv[1]]:
    raise SystemExit("wrong probe or serial port")
with open(sys.argv[3]) as f:
    clocks = list(json.load(f)["fmax"].values())
if len(clocks) != 1 or clocks[0]["constraint"] != 25 or clocks[0]["achieved"] < 25:
    raise SystemExit("expected one clock meeting 25 MHz")
PY
if fuser "$port"; then echo "UART in use" >&2; exit 1; fi
probe=0d28:0204:$serial
scan=$(ecpdap -p "$probe" scan 2>&1)
echo "$scan"
[[ $(grep -c 'IR length:' <<< "$scan") == 1 ]]
grep -Fq '0x41112043 (Lattice Semi.) [IR length: 8] [LFE5U-45]' <<< "$scan"
sha256sum "$build/i9.bit"
ecpdap -p "$probe" --no-fix-idcode program "$build/i9.bit"
python3 -B hardware/check.py capture "$out" "$board" "$port" "$build/i9.bit" --probe "$serial"
