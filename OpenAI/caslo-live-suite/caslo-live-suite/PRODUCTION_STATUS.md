# Production status

## Verified in this environment

- 8/8 Python automated tests pass.
- Zeckendorf round-trip and canonical arithmetic oracle checks pass.
- Parallel reference canonicalizer matches an independent serial schedule and integer oracle in randomized tests.
- Equal sparse deltas under simultaneous / low-to-high / high-to-low arrival schedules produce identical final canonical states.
- Binary protocol parser rejects CRC corruption and resynchronizes.
- Simulated device produces framed trace records with no sequence gaps.
- NDJSON SHA-256 audit chain detects record modification.
- Trace replay reconstructs canonical state and validates state checksums.
- FastAPI/WebSocket live path was smoke-tested end-to-end through a COMMIT event.

## Hardware boundary

The SystemVerilog modules are production-shaped integration RTL, including a streaming CRC32 trace frame transmitter, FIFO, trace tap, and UART TX. No SystemVerilog compiler/simulator is installed in the current execution environment, so those RTL files have **not** been compile- or timing-verified here. They must be compiled in the target FPGA toolchain before being called production bitstream RTL.

Board-specific clocking, pin constraints, reset synchronization, CDC, existing canonicalizer interfaces, and power instrumentation remain target-specific integration tasks.

## Evidence language

Until RTL switching activity / on-board power is measured, fields such as touched positions, rewrite count, cycles, and activity proxy are scheduling/activity metrics—not joules and not proof of energy efficiency.
