#!/usr/bin/env python3
"""
GATE -- decidable admission for a closed action space.

Reads a proposed tool call on stdin as JSON, writes a verdict on stdout as
JSON, and exits 0 for ADMIT, 1 for REFUSE.  Wired as a pre-tool-call hook it
makes the agent's action space finite and its refusals auditable.

    {"tool": "bash", "command": "cargo build --release"}
      -> {"verdict": "ADMIT", "rule": null}

The gate is a legality mask, not a policy engine.  Every refusal names the
standing constraint it enforces, so a refused call is a citation rather than
an opinion.  Constraints come from the project's own doctrine, not from this
file's judgement: edit CONSTRAINTS to change what is legal.

Usage:
    echo '{"tool":"bash","command":"cargo test"}' | python3 gate.py
    python3 gate.py --selftest
"""

import json
import re
import sys

# The closed action space.  A bash command is admitted only if its leading
# executable is one of these.  Nothing else exists as far as the agent is
# concerned.
VERBS = ("cargo", "python3", "python", "sqlite3", "git", "maturin", "pip")

# Standing constraints.  (pattern, rule-name, reason) -- matched against the
# full command text.  A hit refuses regardless of the verb.
CONSTRAINTS = [
    (r"\bsudo\b", "no-sudo",
     "shell is already inside the Linux environment; sudo is not used"),
    (r"^\s*wsl\b", "no-wsl-prefix",
     "shell is already inside WSL; the prefix is a sign of a wrong assumption"),
    (r"\btimeout\s+\d", "no-timeout",
     "long place-and-route and shard runs are never wrapped in a timeout"),
    (r"\bhashlib\b|\bsha256\b|\bsha1\b|\bsha-?2\b|\bmd5\b", "no-hash",
     "no hash-based verification anywhere; integer/byte-exact checks only"),
    (r">\s*\S*_vectors\.hex|rm\s+\S*_vectors\.hex|mv\s+\S+\s+\S*_vectors\.hex",
     "golden-immutable",
     "golden vector files are ground truth and are never overwritten"),
    (r"\bgit\s+push\s+--force|\bgit\s+push\s+-f\b", "no-force-push",
     "history is evidence; force-push destroys the audit chain"),
    (r"\bgit\s+reset\s+--hard\b", "no-hard-reset",
     "same reason as force-push"),
    (r"\blsusb\b", "usbipd-not-lsusb",
     "USB device work goes through usbipd"),
]


def adjudicate(call):
    tool = call.get("tool", "")
    cmd = call.get("command", "") or ""

    if tool not in ("bash", "shell", "run"):
        # Non-shell tools (read, write, search) are outside this gate's remit.
        return {"verdict": "ADMIT", "rule": None, "reason": "not a shell call"}

    for pattern, rule, reason in CONSTRAINTS:
        if re.search(pattern, cmd, flags=re.IGNORECASE):
            return {"verdict": "REFUSE", "rule": rule, "reason": reason}

    stripped = cmd.strip()
    # Allow a leading env assignment or cd, then require a known verb.
    stripped = re.sub(r"^(?:[A-Z_]+=\S*\s+)*", "", stripped)
    stripped = re.sub(r"^cd\s+\S+\s*&&\s*", "", stripped)
    head = stripped.split()[0] if stripped.split() else ""
    head = head.rsplit("/", 1)[-1]

    if head not in VERBS:
        return {"verdict": "REFUSE", "rule": "closed-action-space",
                "reason": f"'{head}' is not a registered verb; "
                          f"registered: {', '.join(VERBS)}"}

    return {"verdict": "ADMIT", "rule": None, "reason": None}


SELFTEST = [
    ({"tool": "bash", "command": "cargo build --release"}, "ADMIT"),
    ({"tool": "bash", "command": "cd turbovec && cargo test"}, "ADMIT"),
    ({"tool": "bash", "command": "python3 benchmarks/suite/recall_glove_2bit.py"}, "ADMIT"),
    ({"tool": "bash", "command": "sudo apt install foo"}, "REFUSE"),
    ({"tool": "bash", "command": "wsl python3 x.py"}, "REFUSE"),
    ({"tool": "bash", "command": "timeout 300 cargo build"}, "REFUSE"),
    ({"tool": "bash", "command": "python3 -c 'import hashlib'"}, "REFUSE"),
    ({"tool": "bash", "command": "python3 gen.py > multiset_vectors.hex"}, "REFUSE"),
    ({"tool": "bash", "command": "curl http://example.com"}, "REFUSE"),
    ({"tool": "bash", "command": "rm -rf /"}, "REFUSE"),
    ({"tool": "bash", "command": "git push --force origin main"}, "REFUSE"),
    ({"tool": "read", "command": ""}, "ADMIT"),
]


def selftest():
    bad = 0
    for call, want in SELFTEST:
        got = adjudicate(call)["verdict"]
        mark = "ok " if got == want else "FAIL"
        if got != want:
            bad += 1
        print(f"  {mark}  {want:>6} <- {call.get('command','')[:52]!r}")
    print(f"\n  {len(SELFTEST)-bad}/{len(SELFTEST)} pass")
    return 1 if bad else 0


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    try:
        call = json.load(sys.stdin)
    except Exception:
        print(json.dumps({"verdict": "REFUSE", "rule": "unparseable",
                          "reason": "call was not JSON"}))
        sys.exit(1)
    v = adjudicate(call)
    print(json.dumps(v))
    sys.exit(0 if v["verdict"] == "ADMIT" else 1)
