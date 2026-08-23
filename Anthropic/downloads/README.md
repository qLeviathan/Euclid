# NIGHT

Drop this folder into the repo root. Nothing here assumes your files exist; it
declares the interfaces and degrades if caslod is not up.

    cd night
    python3 gate.py --selftest        # 12/12 expected
    python3 night.py plan
    python3 night.py run A            # the result. ~2s, exhaustive, cannot fail.
    python3 night.py run B            # go/no-go. long. start it early.
    python3 ledger.py close A PASS
    python3 night.py status

Set `TURBOVEC=/path/to/your/fork` and, if caslod is running,
`CASLOD_URL=http://127.0.0.1:8080` — receipts then forward to the daemon and the
local SQLite becomes a replay buffer rather than the store of record.

`AGENTS.md` is the doctrine file. kimi-code reads it by name; for Claude Code,
symlink it to `CLAUDE.md`.

Files:

    elements_book7_detection.py   Track A. Exact, exhaustive, integer-only.
    gate.py                       Closed action space, 12-case selftest.
    ledger.py                     Append-only receipts. Census, never digest.
    night.py                      Runner. Gates D behind B.
    AGENTS.md                     Doctrine + subagent briefs for B, C, D.
    hooks.json                    Wiring for kimi-code / Claude Code.
