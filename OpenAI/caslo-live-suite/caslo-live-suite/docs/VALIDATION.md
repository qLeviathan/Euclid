# Validation matrix

| Layer | Test | Pass condition |
|---|---|---|
| Arithmetic | local rewrite vs greedy Zeckendorf oracle | exact state match |
| Canonicality | state after COMMIT | digits in {0,1}, no adjacent ones |
| Scheduling | serial vs parallel legal schedules | exact final-state match |
| Delta phase | equal total D under different arrival partitions | exact final-state match; path metrics may differ |
| Transport | corrupted frame | rejected; parser resynchronizes |
| Transport | missing sequence | explicit gap count |
| Audit | edit one NDJSON line | chain verification fails |
| Replay | captured event sequence | state checksum progression matches |
| Reversal | reversible fixture | returns to initial state |
| Hardware | RTL switching activity | measured, not inferred from proxy |

Do not label host activity metrics as energy in joules. Use them to rank schedules until FPGA/RTL power data exists.
