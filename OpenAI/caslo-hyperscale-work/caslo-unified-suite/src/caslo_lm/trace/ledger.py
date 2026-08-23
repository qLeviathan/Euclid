from __future__ import annotations
import hashlib,json
from pathlib import Path

class GenerationLedger:
    def __init__(self,path):
        self.path=Path(path); self.path.parent.mkdir(parents=True,exist_ok=True); self.f=self.path.open("w",encoding="utf-8"); self.prev="0"*64; self.count=0
    def write(self,record):
        payload=json.dumps(record,sort_keys=True,separators=(",",":"),ensure_ascii=False)
        h=hashlib.sha256((self.prev+payload).encode()).hexdigest()
        self.f.write(json.dumps({"prev":self.prev,"hash":h,"record":record},ensure_ascii=False)+"\n"); self.f.flush(); self.prev=h; self.count+=1
    def close(self): self.f.close()

def verify_ledger(path):
    prev="0"*64; count=0
    with Path(path).open(encoding="utf-8") as f:
        for line in f:
            row=json.loads(line); payload=json.dumps(row["record"],sort_keys=True,separators=(",",":"),ensure_ascii=False)
            h=hashlib.sha256((prev+payload).encode()).hexdigest()
            if row.get("prev")!=prev or row.get("hash")!=h: return False,count
            prev=h; count+=1
    return True,count
