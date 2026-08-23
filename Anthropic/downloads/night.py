#!/usr/bin/env python3
"""
NIGHT -- the runner.

Four tracks, three gates, one ledger.  A track that fails its gate stops; it
does not degrade into a track that half-ran.  Tracks with no dependency on
each other are dispatched together, because the long download and the long
build should be underway while the enumeration is being read.

    python3 night.py plan            show the tracks and their gates
    python3 night.py run A           run one track
    python3 night.py run A B C       run several; independent ones in parallel
    python3 night.py status          replay the ledger

Track D is deliberately not runnable until B is green in the ledger.  That is
the whole point of a gate: the benchmark delta means nothing if the unmodified
benchmark did not first reproduce.
"""

import json
import os
import subprocess
import sys
import sqlite3

import ledger

REPO = os.environ.get("TURBOVEC", os.path.expanduser("~/turbovec"))

TRACKS = {
    "A": {
        "name": "enumeration",
        "why": "the result. exact, exhaustive, cannot fail on hardware.",
        "needs": [],
        "steps": [
            ("python3 elements_book7_detection.py", "book7_receipt.json"),
        ],
        "gate": "receipt exists and every assert in the script passed",
    },
    "B": {
        "name": "environment",
        "why": "go/no-go. if their published numbers do not reproduce here, "
               "nothing downstream means anything.",
        "needs": [],
        "steps": [
            (f"cd {REPO} && git fetch upstream && git status", None),
            (f"cd {REPO} && cargo build --release", None),
            (f"cd {REPO} && python3 benchmarks/download_data.py glove", None),
            (f"cd {REPO} && python3 benchmarks/suite/recall_glove_2bit.py", None),
        ],
        "gate": "unmodified recall_glove_2bit reproduces the in-tree "
                "benchmarks/results/recall_glove_2bit.json",
    },
    "C": {
        "name": "literature",
        "why": "standing. which propositions are prior art, which survive.",
        "needs": [],
        "steps": [],           # dispatched to a subagent, see tracks/C
        "gate": "a novelty ledger with a citation against every proposition",
    },
    "D": {
        "name": "codebook",
        "why": "the benchmark delta. only meaningful after B.",
        "needs": ["B", "A"],
        "steps": [
            (f"cd {REPO} && python3 benchmarks/suite/recall_glove_2bit.py", None),
            (f"cd {REPO} && python3 benchmarks/suite/recall_glove_4bit.py", None),
        ],
        "gate": "recall delta against the reproduction baseline, same script, "
                "same data, one variable changed",
    },
}


def green(track):
    """True if the ledger holds a close/PASS for this track."""
    if not os.path.exists(ledger.DB):
        return False
    c = sqlite3.connect(ledger.DB)
    n = c.execute("SELECT COUNT(*) FROM receipt WHERE track=? AND kind='close'"
                  " AND subject LIKE 'PASS%'", (track,)).fetchone()[0]
    c.close()
    return n > 0


def plan():
    print("\n  NIGHT PLAN\n")
    for k, t in TRACKS.items():
        dep = (" after " + "+".join(t["needs"])) if t["needs"] else " no deps"
        mark = "green" if green(k) else "     "
        print(f"  [{mark}] {k}  {t['name']:<12}{dep}")
        print(f"          {t['why']}")
        print(f"          gate: {t['gate']}")
        print()
    print(f"  repo: {REPO}\n")


def run_track(k, background=False):
    t = TRACKS[k]
    for need in t["needs"]:
        if not green(need):
            ledger.write(k, "refuse", f"blocked: track {need} is not green")
            print(f"  track {k} is gated behind {need}. "
                  f"Run {need} and close it PASS first.")
            return False

    ledger.write(k, "open", t["name"])
    if not t["steps"]:
        ledger.write(k, "note", "no local steps; dispatched to subagent brief "
                                f"tracks/{k}_*.md")
        return True

    for cmd, artifact in t["steps"]:
        verdict = subprocess.run(
            [sys.executable, "gate.py"],
            input=json.dumps({"tool": "bash", "command": cmd}),
            capture_output=True, text=True)
        v = json.loads(verdict.stdout)
        if v["verdict"] != "ADMIT":
            ledger.write(k, "refuse", f"{v['rule']}: {cmd}")
            print(f"  REFUSED by gate ({v['rule']}): {v['reason']}")
            return False

        print(f"\n  $ {cmd}")
        # No timeout, by doctrine. Long builds and long runs are allowed to be long.
        p = subprocess.run(cmd, shell=True)
        if p.returncode != 0:
            ledger.write(k, "note", f"nonzero exit {p.returncode}: {cmd}")
            print(f"  step failed (exit {p.returncode}). Track {k} stops here.")
            return False
        if artifact:
            ledger.write(k, "attest", artifact, path=artifact)

    ledger.write(k, "note", "all steps completed; gate is yours to close")
    print(f"\n  Track {k} steps done. Judge the gate, then:")
    print(f"      python3 ledger.py close {k} PASS   (or FAIL <reason>)")
    return True


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] == "plan":
        plan()
    elif a[0] == "status":
        ledger.replay()
    elif a[0] == "run":
        for k in a[1:]:
            if k not in TRACKS:
                print(f"  unknown track {k}")
                continue
            run_track(k)
    else:
        print(__doc__)
