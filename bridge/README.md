# bridge/ — euclid × caslo-live
euclid (Anthropic/) generates; caslo-live (OpenAI/) audits. Neither certifies itself.

    PYTHONPATH=OpenAI/caslo-live-suite/caslo-live-suite/src:Anthropic \
        python3 bridge/bridge_live.py --tokens 200000 --steps 40
    python3 bridge/memory_study.py        # memories forming under fold addressing
    python3 bridge/generation_study.py    # 4 configurations + the attractor diagnosis

Results land in bridge/results/ — including generation_audit.ndjson, a SHA-256
hash-chained ledger of every INJECT/CARRY/SPLIT/COMMIT, verified by the OpenAI
suite's own verify_audit. Findings and provenance: the "Marriage of Instruments"
report. Open frontier: overlay/long-term arbitration (rep4 0.754 vs needle recall),
and the cascade-native proposer study the CARRY/SPLIT ledger now enables.
