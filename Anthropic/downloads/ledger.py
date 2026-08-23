#!/usr/bin/env python3
"""
LEDGER -- append-only receipts for the night's work.

One writer, one table, no deletes, no updates.  A receipt carries an exact
integer census of whatever it attests to -- byte count, line count, and the
result figures themselves -- and never a digest, because a digest is a claim
you cannot check by hand and a census is one you can.

If caslod is up, receipts POST to it and this module is a thin client.  If it
is not, receipts land in a local SQLite file and can be replayed into caslod
later.  Either way the sequence is monotonic and gapless.

    python3 ledger.py open   A "exact enumeration of dark-channel detection"
    python3 ledger.py note    A "prop IV verified exhaustively to w=12"
    python3 ledger.py attest  A book7_receipt.json
    python3 ledger.py close   A PASS
    python3 ledger.py replay
"""

import json
import os
import sqlite3
import sys
import time
import urllib.request

DB = os.environ.get("NIGHT_LEDGER", "night_ledger.db")
CASLOD = os.environ.get("CASLOD_URL")  # e.g. http://127.0.0.1:8080

SCHEMA = """
CREATE TABLE IF NOT EXISTS receipt (
    seq        INTEGER PRIMARY KEY AUTOINCREMENT,
    at         INTEGER NOT NULL,
    track      TEXT    NOT NULL,
    kind       TEXT    NOT NULL,
    subject    TEXT    NOT NULL,
    bytes      INTEGER,
    lines      INTEGER,
    census     TEXT
);
"""


def conn():
    c = sqlite3.connect(DB)
    c.execute(SCHEMA)
    return c


def _post(row):
    if not CASLOD:
        return False
    try:
        req = urllib.request.Request(
            CASLOD.rstrip("/") + "/receipt",
            data=json.dumps(row).encode(),
            headers={"Content-Type": "application/json"},
            method="POST")
        urllib.request.urlopen(req, timeout=5)
        return True
    except Exception:
        return False


def write(track, kind, subject, path=None, census=None):
    nbytes = nlines = None
    if path and os.path.exists(path):
        raw = open(path, "rb").read()
        nbytes = len(raw)
        nlines = raw.count(b"\n")
        if census is None and path.endswith(".json"):
            try:
                census = json.loads(raw)
            except Exception:
                census = None
    row = {
        "at": int(time.time()), "track": track, "kind": kind,
        "subject": subject, "bytes": nbytes, "lines": nlines,
        "census": json.dumps(census) if census is not None else None,
    }
    c = conn()
    cur = c.execute(
        "INSERT INTO receipt (at,track,kind,subject,bytes,lines,census)"
        " VALUES (:at,:track,:kind,:subject,:bytes,:lines,:census)", row)
    c.commit()
    seq = cur.lastrowid
    row["seq"] = seq
    forwarded = _post(row)
    c.close()
    print(f"[{seq:>4}] {track} {kind:<7} {subject}"
          + (f"  ({nbytes}B/{nlines}L)" if nbytes is not None else "")
          + ("  -> caslod" if forwarded else ""))
    return seq


def replay():
    c = conn()
    rows = c.execute("SELECT seq,at,track,kind,subject,bytes,lines"
                     " FROM receipt ORDER BY seq").fetchall()
    prev = 0
    for seq, at, track, kind, subject, nb, nl in rows:
        gap = "" if seq == prev + 1 else "  <-- GAP"
        prev = seq
        ts = time.strftime("%H:%M:%S", time.localtime(at))
        print(f"[{seq:>4}] {ts} {track} {kind:<7} {subject}"
              + (f"  ({nb}B/{nl}L)" if nb is not None else "") + gap)
    print(f"\n  {len(rows)} receipts, sequence "
          f"{'gapless' if prev == len(rows) else 'BROKEN'}")
    c.close()


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] == "replay":
        replay()
    elif a[0] == "attest":
        write(a[1], "attest", os.path.basename(a[2]), path=a[2])
    elif a[0] in ("open", "note", "close", "refuse"):
        write(a[1], a[0], " ".join(a[2:]))
    else:
        print(__doc__)
        sys.exit(2)
