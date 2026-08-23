# Trace wire protocol v1

All multibyte fields are little-endian.

Frame:

| Field | Bytes |
|---|---:|
| magic `CA 51` | 2 |
| version | 1 |
| type | 1 |
| payload length | 2 |
| frame sequence | 4 |
| payload | N |
| CRC32(header+payload) | 4 |

Trace payload is 26 bytes:

| Field | Type |
|---|---|
| event_id | u32 |
| event_seq | u32 |
| cycle | u16 |
| rule | u8 |
| reserved | u8 |
| position | u16 |
| before | u8 |
| after | u8 |
| aux_a | u16 |
| aux_b | u16 |
| frontier_size | u16 |
| state_hash32 | u32 |

Rule IDs: 1 INJECT, 2 SPLIT, 3 CARRY, 4 COMMIT, 255 ERROR.

`state_hash32` is a lightweight state checksum for synchronization/debugging, not a cryptographic proof. The host audit file adds a SHA-256 record chain.
