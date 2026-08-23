# Architecture

## Separation of concerns

**FPGA truth plane**: current Fibbinary state, injection, local violation detection, active frontier, conflict-free scheduler, split/carry commit, cycle counter, trace record generation.

**Host control plane**: text/token conversion, experimental candidate selection, device commands, trace persistence, oracle comparison, deterministic replay, UI.

**Audit plane**: wire CRC protects transport corruption; frame/event sequence numbers expose loss/reordering; host SHA-256 chain protects captured order after receipt. These are different guarantees.

## State transition

`(N, D, schedule) -> transient frontier -> local rewrites -> canonical N' + trace`

The semantic arithmetic invariant is the final canonical `N'`. The physical realization is represented by the trace. Legal schedules should preserve `N'` while potentially changing cycles/activity.

## Why a binary wire protocol

UART is a transport, not the model representation. Encoding trace metadata in binary on the wire does not change the Fibbinary state semantics. Fixed frames are smaller and easier to verify in RTL than text logging.
