"""euclid.trace.ledger — append-only JSONL proof trace."""
import json

class Ledger:
    def __init__(self, path):
        self.path = path
        self._f = open(path, "a")
    def write(self, kind, rec):
        self._f.write(json.dumps(dict(kind=kind, **rec), separators=(",", ":")) + "\n")
        self._f.flush()
    def close(self):
        self._f.close()

def read(path):
    with open(path) as f:
        return [json.loads(l) for l in f if l.strip()]
