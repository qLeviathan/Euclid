# CASLO Low-Latency FPGA Infrastructure

## Do not put the corpus on the FPGA

The model has two radically different memory temperatures.

Cold/large host memory:

```text
F  exact FM corpus substrate
H  sentence/paragraph/document hierarchy
R  typed relation arrays
P  provenance/source locators
```

Hot FPGA state:

```text
N                 W-bit canonical state
candidate workset token/support/depth/delta
live overlay cache bounded prompt state
scheduler scratch
R1/R3 frontier queues
winner/result FIFO
trace/CRC counters
```

The full FineWeb pack belongs on NVMe + host RAM/page cache.  The FPGA receives a bounded
workset, not a model dump.

## Host process

Run one long-lived process per model bundle.

1. mmap the sealed corpus pack and relation store;
2. keep tokenizer/intern dictionaries resident;
3. let the OS page cache retain frequently used FM/rank pages;
4. retrieve exact corpus + proof candidates on the host;
5. pack at most `fpga.candidate_batch` candidates into one work packet;
6. enqueue to FPGA;
7. emit the winner as soon as its result packet returns;
8. write full traces asynchronously unless audit mode is explicitly enabled.

The host should never copy the whole mmap into a Python list.  Hot page prewarming is
optional and measurable.

## FPGA role

The first efficient hardware division is:

```text
HOST                                   FPGA
----                                   ----
FM lookup                              candidate delta masks
hierarchy/proof lookup                 simultaneous schedule
candidate support/depth        --->    low->high schedule
source provenance                      high->low schedule
                                       R1/R3 settle
                                <---   winner + N' + CRC + metrics
```

The semantic corpus stays software-addressable while the repeated state-transition kernel
becomes hardware.

`src/caslo_lm/runtime/fpga_transport.py` defines a v1 bounded work packet for W<=64.  It is
small enough for UDP/RGMII and deliberately independent of corpus size.

## Buffering

Use two candidate banks:

```text
bank A = FPGA evaluating token t
bank B = host filling next admitted workset
```

On result:

```text
swap A/B
emit token
update history/proof cursor
start next exact retrieval
```

Keep trace output off the critical path.  Fast mode returns winner token, selected schedule,
N', state CRC, rule/cycle/touched counters.  Evidence-grade event streams are sampled or
captured under an audit flag.

## BRAM allocation policy

Treat EBR as hot-cache/scratch memory, not long-term model storage.  Reserve budgets by
function and let PnR decide the final split:

- live overlay/window cache;
- candidate input FIFO;
- candidate result FIFO;
- active frontier/event queue;
- optional hot relation/proof nodes;
- trace ring buffer.

Never hard-code an inferred model capacity from BRAM size.  Bounds are parameters and loud
asserts.

## Transport ladder

1. UART: bring-up, selftest, debug, exact trace capture.
2. UDP over RGMII: normal low-latency workset transport on a Colorlight carrier with the PHY
   pins actually routed/confirmed.
3. Gigabit trace/export: only after the work packet path is stable.

The existing tape-replay UART remains a validation path; it should not dictate production
inference transport.

## Process topology

```text
NVMe model bundle
      |
      v
CASLO resident daemon ---- async provenance/trace writer
      |
      +-- mmap FM worker
      +-- relation/proof worker
      +-- arbitration
      |
      v
lock-free/bounded candidate queue
      |
      v
RGMII/UDP gateway
      |
      v
ECP5 CASLO kernel
      |
      v
winner/N'/CRC
```

For one machine, pin the serving process and avoid other memory-heavy jobs during latency
measurements.  At larger deployments, shard F/H/R/P by corpus partition but keep one logical
proof namespace and deterministic merge order.

## What to measure

Per token:

- host FM lookup time;
- hierarchy/proof lookup time;
- candidate count;
- host->FPGA wire bytes;
- FPGA queue wait;
- FPGA settle latency;
- FPGA->host result bytes;
- time to emitted token;
- rules/cycles/touched;
- state CRC;
- board watts and joules/token only after synchronized meter capture.

This decomposition will show whether the bottleneck is memory retrieval, wire transport, or
canonical computation instead of blending them into one tokens/sec number.
