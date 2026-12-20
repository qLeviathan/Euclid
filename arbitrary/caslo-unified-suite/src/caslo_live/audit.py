from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Iterable

from .events import TraceEvent


def canonical_json(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


class AuditWriter:
    """Append-only NDJSON with a host-side SHA-256 chain.

    This chain protects the captured record sequence after receipt. It does not prove the FPGA
    produced a record unless the hardware link itself is authenticated.
    """
    def __init__(self, path: str | Path, resume: bool = False):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.prev = "0" * 64
        mode = "w"
        if resume and self.path.exists() and self.path.stat().st_size:
            ok, _count, err = verify_audit(self.path)
            if not ok:
                raise ValueError(f"cannot resume invalid audit chain: {err}")
            last = None
            with self.path.open("r", encoding="utf-8") as prior:
                for line in prior:
                    if line.strip():
                        last = json.loads(line)
            if last is not None:
                self.prev = last["hash"]
            mode = "a"
        self.f = self.path.open(mode, encoding="utf-8")

    def write(self, event: TraceEvent) -> dict:
        record = event.to_dict()
        material = self.prev.encode() + canonical_json(record)
        digest = hashlib.sha256(material).hexdigest()
        envelope = {"prev": self.prev, "hash": digest, "event": record}
        self.f.write(json.dumps(envelope, separators=(",", ":")) + "\n")
        self.f.flush()
        self.prev = digest
        return envelope

    def close(self):
        self.f.close()


def verify_audit(path: str | Path) -> tuple[bool, int, str | None]:
    prev = "0" * 64
    count = 0
    with Path(path).open("r", encoding="utf-8") as f:
        for line_no, line in enumerate(f, 1):
            env = json.loads(line)
            if env.get("prev") != prev:
                return False, count, f"prev mismatch at line {line_no}"
            digest = hashlib.sha256(prev.encode() + canonical_json(env["event"])).hexdigest()
            if digest != env.get("hash"):
                return False, count, f"hash mismatch at line {line_no}"
            prev = digest
            count += 1
    return True, count, None
