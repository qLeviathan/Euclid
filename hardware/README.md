# E09 · Physical parity

Three Colorlight i9 boards and one UPduino returned identical payloads for all **260 requests (257 distinct inputs)** on 20 December 2026. The host ran the boards sequentially. This tests the three [Euclid RTL modules](../Anthropic/euclid/rtl/) with data sent at runtime. The images contain no answer ROM.

| Board | Evidence for identity | Active design during capture | Checked replies | UART loop |
|---|---|---|---:|---:|
| [A](captures/A.json) | DAPLink, LFE5U-45 | i9 SRAM | 260/260 | 3.125 s |
| [B](captures/B.json) | DAPLink, LFE5U-45 | i9 SRAM | 260/260 | 3.126 s |
| [C](captures/C.json) | DAPLink, LFE5U-45 | i9 SRAM | 260/260 | 3.134 s |
| [D](captures/D.json) | tinyVision.ai UPduino v3.1, FT232H | temporary UP5K image | 260/260 | 4.165 s |

All three JTAG scans yielded IDCODE `0x41112043` with distinct ECP5 TraceIDs. The i9 v7.2 profile comes from the existing probe-to-board inventory and known wiring. No silkscreen inspection was made. The UPduino has no unique USB serial. Its USB model string, verified configuration prefix and UART exchange identify this session. Private device identifiers and backup images are omitted.

Timing starts immediately before the first UART write and ends after comparing the final reply. It includes host I/O, USB buffering and comparison. It excludes build time, programming, initial port checks and the final quiet interval. No measured clock frequency, power or model throughput follows from these times.

## Replay on any machine

From the release root run `python -B -S hardware/check.py replay hardware/captures`. The checker regenerates both directions of the protocol, checks exact stream lengths and bytes, compares the recorded digests and compares the four measured result streams directly. Files ending in `.tx` and `.rx` are binary streams without host timestamps. The JSON files store timing, configuration and provenance. A match verifies consistency of the record. Physical origin is based on the observed run, without device signatures.

| Operation | Rows | Checked output | Scope |
|---|---:|---|---|
| CAN | 120 | 64-bit canonical state and R1 firing count | Highest adjacent pair first. Each input is a binary mask, bit i represents F(i+2). |
| FLD | 60 | 256-bit OR-and-shift output and updated length | The historical generator can set bits above the initial logical length. These are operator tests. Fresh-space append is tested separately in Python. |
| RSV | 80 | valid flag and lane index | Eight candidates ranked by descending count, then ascending distance, token ID and lane. This is the RTL ranking rule. |

The [seed-77 file](../Anthropic/euclid/rtl/vectors/golden.txt) is reused on every board. The [translator](vectors.py) derives each expected reply from the file and checks the operations in Python. The 1,040 transactions represent four executions of one set. Excluding sequence numbers, CAN rows 21 and 32, 75 and 89, and 84 and 95 match in pairs (one-based). There are 117 distinct CAN, 60 FLD and 80 RSV inputs. There is no multi-board speedup claim.

### Wire format

All integer fields are little-endian. Use 115200 baud, 8N1, one outstanding request. A request is 47 bytes. It contains ASCII `EQ`, one opcode, a two-byte sequence, then a 42-byte operand buffer padded with zero bytes. Sequence numbers start at 0, 1000, 2000 and 3000 for A, B, C and D. A reply is 81 bytes. It contains `ER`, the 45 echoed bytes after `EQ` and 34 result bytes padded with zeros.

* `C` takes an 8-byte mask and returns an 8-byte result followed by the firing count.
* `F` takes 32 tape bytes, two length bytes, four code bytes and a one-byte width. The result is the new tape and two length bytes.
* `R` takes one validity byte, 16 packed count bytes, eight distance bytes and 17 packed ID bytes. The low three result bits select a lane and bit 3 reports a hit.

### Rebuild without programming

Run in Bash from the extracted root on Linux. Use new, space-free build paths. [results.json](results.json) records the tested tools, constraints, build digests, resource counts and rejected configuration. The original RTL tests used Icarus 11. The i9 and UP5K builds used OSS CAD Suite with Yosys 0.45+139, nextpnr 0.7-71-g4b63b111 and seed 1.

```sh
bash hardware/simulate.sh
bash hardware/hc/build.sh /tmp/euclid-hc
export PATH="/opt/oss-cad-suite/bin:$PATH"
bash hardware/i9/build.sh /tmp/euclid-i9
bash hardware/up5k/build.sh /tmp/euclid-up5k
```

The HC build uses the original system tools listed in the report. The i9 build runs a complete 260-frame UART simulation at a reduced divider of 8. The physical i9 runs at 25 MHz with divider 217. The routed estimate was 47.95 MHz. The first UP5K target of 12 MHz failed at 8.19 MHz and was never loaded. The working wrapper uses nominal 6 MHz and divider 52. Nextpnr inferred 6 MHz from the oscillator. The build additionally requires at least 6.6 MHz of timing capacity. It achieved 8.18 MHz. See the [Lattice oscillator reference](https://www.latticesemi.com/-/media/LatticeSemi/Documents/TechnicalBriefs/FPGA-TN-02026-3-3-iCE40-Technology-Library.ashx?document_id=52206#page=111).

### Optional physical runs

Confirm the carrier revision, wiring and an idle device before loading any design. The i9 uses clock P3, RX H18 and TX J17. The older 5A-75B board has different pins. For an i9 v7.2 use ecpdap 0.4.0, pyserial 3.5 and the matching probe serial and device node. This replaces any existing volatile design. Substitute the actual board letter and device values. Each capture needs unused output names.

```sh
mkdir -p /tmp/euclid-new
ecpdap probes
python3 -m serial.tools.list_ports -v
bash hardware/i9/run_sram.sh --i9-v72-sram A "$DAP_SERIAL" "$UART" /tmp/euclid-i9 /tmp/euclid-new
```

The UPduino v3.1 uses TX14, RX15 and flash select 16. The build scripts never write flash. For a new physical run, use the board owner's programming procedure with a verified rollback copy. In this run we took two independent 4 MiB reads, verified them against the original, replaced only the first two 64 KiB blocks while preserving the unused bytes, and compared a complete readback to the expected image. After capture we restored the original blocks and compared all 4,194,304 bytes with both backups. The [device profile](https://www.latticesemi.com/products/developmentboardsandkits/ice40_upduino_board) describes the on-board programmer.

With that specific Euclid image already loaded and a verified matching port, run the following. The bitstream argument records a file digest. The capture script does not identify the installed design by itself.

```sh
python3 -B hardware/check.py capture /tmp/euclid-new D "$UART" /tmp/euclid-up5k/up5k.bin
```

### Separate HC composition test

Board D originally ran the [HC cascade](hc/rtl/hc_cascade.sv), sourced from the local caslollmhc project. A rebuild matched the first 104,090 bytes of flash exactly. It accepts two canonical registers with **bit k representing F(k)**, restricted to shells 2 through 44. The descending sweep tries R1 then R3 at each site. Its schedule differs from the global relaxation used by Python. The comparison checks the final state against greedy encoding and settle, and checks the reported firing count, sweep count and error flags against a separate HC schedule model.

The [HC run](captures/hc/D.json) includes 91 edge cases, 2,000 seed-1 pairs and 109 CAN masks split into even and odd shells. Eleven original CAN masks need a shell outside HC's input domain. The temporary Euclid image handled all 120. No CUDA result is claimed. With HC already installed, use `python3 -B hardware/check.py capture /tmp/euclid-new D-HC "$UART" /tmp/euclid-hc/hc.bin`. Replay of a fresh directory expects all four Euclid captures and the HC capture.

The [post-restore run](captures/hc/restored.json) repeated all 2,200 cases. Both binary streams matched the initial run byte for byte. Only one copy of the identical streams is distributed. These repeat measurements are excluded from the four-board count.

The i9 and UP5K measurements cover these fixed inputs and these operations. They do not establish a full language model on FPGA, correctness for all possible inputs, energy savings or independent replication by a second laboratory.
