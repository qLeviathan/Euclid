# CASLO Live FPGA Harness

Production-shaped reference suite for connecting a CASLO/Fibbinary canonicalizer to a live host visualization and deterministic audit trail.

## Core contract

The FPGA is the source of truth for physical execution. The host sends perturbation commands and consumes trace records. The host may visualize, persist, verify, and replay those records, but it must not infer or invent FPGA rule firings.

```
Text/token event
    -> host token/address encoder
    -> transport (UART first)
    -> FPGA injection/frontier/scheduler/canonicalizer
    -> binary trace frames
    -> host frame parser + audit chain
    -> replay verifier
    -> CASLO State Cascade UI
```

## What is included

- Pure Python Zeckendorf reference model and bidirectional carry/split canonicalizer.
- Deterministic serial and parallel reference schedules.
- Binary framed wire protocol with CRC32, sequence numbers, typed records, and resynchronization.
- Simulator transport that behaves like a device, so the complete harness can run without hardware.
- Optional pyserial transport for a physical UART device.
- NDJSON audit writer with host-side SHA-256 chain.
- Reverse/replay verifier.
- FastAPI/WebSocket live server and a no-library browser State Cascade visualization.
- Synthesizable SystemVerilog trace package/FIFO/UART serializer/tap skeleton and a top-level integration shell.
- Tests for arithmetic invariants, protocol corruption, schedule invariance, replay, and end-to-end simulated device flow.

## Quick start: simulator

```bash
cd caslo-live-suite
PYTHONPATH=src python -m caslo_live.cli selftest
PYTHONPATH=src python -m caslo_live.cli simulate --events 32 --out artifacts/demo_trace.ndjson
```

To run the browser UI (FastAPI and uvicorn are installed in the current development environment):

```bash
PYTHONPATH=src python -m caslo_live.cli serve --mode sim --port 8765
```

Then open `http://127.0.0.1:8765`.

## Physical UART

Install the live extras on the machine connected to the FPGA:

```bash
pip install -e '.[live]'
caslo-live serve --mode uart --device /dev/ttyUSB0 --baud 3000000
```

The RTL side must emit the frame format in `docs/TRACE_PROTOCOL.md`. Start by wiring `caslo_trace_tap.sv` to the existing canonicalizer rule-commit signals.

## Acceptance gates before calling hardware results valid

1. Every committed state is canonical.
2. FPGA final state equals the independent host oracle for the same input delta.
3. Legal serial and parallel schedules reach the same final canonical state.
4. Trace sequence numbers are gap-free or gaps are explicitly reported.
5. CRC errors never silently become trace events.
6. Replaying the committed deltas reproduces each canonical state hash.
7. For reversible tests, applying inverse committed deltas returns to the original state.
8. Energy claims remain `activity proxies` until switching activity is measured from RTL/FPGA power tooling.

## Board-specific work still required

This repository does not know your FPGA family, clock, pinout, BRAM topology, or existing canonicalizer ports. `rtl/caslo_harness_top.sv` is therefore an integration shell, not a claim of a finished bitstream. The protocol and host side are intentionally board-independent.
