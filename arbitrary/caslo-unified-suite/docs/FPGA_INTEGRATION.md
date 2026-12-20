# FPGA integration

## Minimum signals to tap

Your canonicalizer/scheduler should expose a one-cycle `rule_commit_valid` pulse plus:

- `event_id`
- `cycle_id`
- `rule_id`
- `fibonacci_position`
- focal digit `before` and `after`
- child/destination positions (`aux_a`, `aux_b`)
- active frontier width
- canonical-state checksum at commit boundaries

Feed those into `caslo_trace_tap`, then into `caslo_trace_fifo`, then `caslo_uart_trace_tx`.

## Backpressure policy

For validation builds, **never drop a trace silently**. If FIFO fills, either stall the canonicalizer or assert an explicit overflow/error record. A fast but incomplete trace is not deterministic evidence.

For production throughput, use a wider transport (USB FIFO, PCIe, Ethernet) or trace aggregation after the correctness phase.

## First board bring-up

1. Emit HELLO frames at reset.
2. Inject one known F2 event.
3. Confirm host CRC and sequence continuity.
4. Compare final FPGA state checksum with host oracle.
5. Force a `2F_k` split and an adjacency carry.
6. Force two non-overlapping violations in one cycle and verify parallel commit.
7. Fill the trace FIFO deliberately and verify explicit overflow behavior.
