# Live demo runbook

1. Start `caslo-live serve --mode uart ...` (or `--mode sim`).
2. Verify UI says `live` and `/api/stats` shows zero CRC errors.
3. Inject a single low token ID and show the sparse cascade.
4. Inject a token that collides with current state and show carry/split propagation.
5. Point out: green injection, amber split, red carry, blue commit.
6. Show the same logical delta under two schedules and compare cycle/touch counts while the final checksum remains equal.
7. Open the NDJSON trace and verify the SHA-256 chain.
8. Run `caslo-live verify artifacts/live.ndjson`.

The visual claim is: same canonical information destination, different physical path; scheduling can optimize the path without changing arithmetic semantics.
