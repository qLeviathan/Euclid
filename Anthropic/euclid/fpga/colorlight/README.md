# Colorlight self-test and capacity study

Board: **Colorlight 5A-75B V7.0** — Lattice ECP5 `LFE5U-25F`, CABGA256, one
25 MHz oscillator, 8 HUB75 ports, two Broadcom B50612D gigabit PHYs, a 25Q16
SPI flash, and an unpopulated 4-pin JTAG header. Pin map from the chubby75
hardware notes; **verify the silkscreen revision before flashing**, because
V6.1 is CABGA381 with a different map.

| signal | pin | note |
|---|---|---|
| `clk` | P6 | 25 MHz oscillator, the only external clock |
| `led` | P11 | DATA_LED-, active low |
| `uart_tx_pin` | F15 | HUB75 `E` line, borrowed; change one line in the LPF to move it |
| JTAG | TCK J27, TMS J31, TDI J32, TDO J30 | 4-pin header, unpopulated |

## What is here

- `uart_tx.sv` — 8N1 transmitter with a compile-time divisor.
- `selftest_top.sv` — runs 120 golden vectors through the canonicalizer on
  power-up, holds the LED steady when all match and blinks it otherwise, and
  emits one 8-byte record per second: `'E','5'`, passes, failures, firings.
- `fabric.sv` / `fabric_top.sv` — `LANES` independent canonicalizer lanes for
  the capacity study.
- `colorlight_5a75b_v7.lpf`, `fabric_top.lpf` — constraints.
- `Makefile` — `yosys` → `nextpnr-ecp5` → `ecppack`; `make flash` uses
  `openFPGALoader -c ft232`.
- `synth_sweep.sh` — synthesis-only sweep across lane counts.
- `vectors_in.mem` / `vectors_out.mem` — the 120 golden vectors of the 260
  whose states fit in 45 bits.

## Measured on this tree

Self-test bitstream: **1,147 LUT4s, 216 flip-flops, 0 of 56 block RAMs**,
**Fmax 59.81 MHz**, PASS against the 25 MHz constraint, 114,818 bytes packed.

Capacity study, real place-and-route at 25 MHz:

| lanes | LUT4s | utilization | flip-flops | block RAMs | Fmax | margin |
|---|---|---|---|---|---|---|
| F(6) = 8 | 2,271 | 9% | 484 | 0 | 66.58 MHz | 166% |
| F(7) = 13 | 3,701 | 15% | 730 | 0 | 60.76 MHz | 143% |
| F(8) = 21 | 6,022 | 24% | 1,123 | 0 | 56.41 MHz | 126% |
| F(9) = 34 | 9,653 | 39% | 1,761 | 0 | 38.68 MHz | 55% |
| F(10) = 55 | 15,166 | 62% | 2,790 | 0 | 26.34 MHz | 5% |

A lane costs about **281 LUT4s** on the part. The priority encoder that finds
the highest adjacent pair dominates it; the 45 state bits do not. **F(9) = 34
lanes is the working target** — 39% utilized with 55% timing margin. F(10) = 55
also passes, at a 5% margin, which is a fit rather than a reserve.

Fmax falls with lane count because the completion reduction across lanes and
the firing accumulator lengthen the combinational path. Pipelining that
reduction is the next change, and it decides whether F(11) = 89 lanes ever
becomes reachable on this part.

## Baud

The only external clock is 25 MHz, so the exact baud set is 25 MHz / 2^n. A
nominal 3,000,000 baud lands on 3,125,000 — 4.17% away, wider than 8N1
tolerates. The exact ladder:

| divisor | baud | bytes/s | shell |
|---|---|---|---|
| 2 | 12,500,000 | 1,250,000 | F(30) |
| 4 | 6,250,000 | 625,000 | F(29) |
| 8 | 3,125,000 | 312,500 | F(27) |
| 16 | 1,562,500 | 156,250 | F(26) |
| 217 | 115,207 | 11,521 | F(21) |

One event per cycle at 25 MHz is shell F(37). The fastest exact link is
F(30) — **seven shells below**, a factor bracketed by [21, 34] and quoted as
L(7) = 29. So a design that ships every rule firing over UART fills the link
whatever baud it picks; the reduction belongs on-chip, at roughly one summary
record per 29 events. The board's gigabit PHY is F(40), three shells *above*
the fabric, so the natural split is UART for control and pass/fail, Ethernet
for full trace.

## Claim boundary

Everything above is synthesis and place-and-route on this tree. Nothing here
has been run on hardware yet — `make flash` is the untested step, and the LED
and UART report exist so that the first hardware run produces evidence rather
than an impression.
