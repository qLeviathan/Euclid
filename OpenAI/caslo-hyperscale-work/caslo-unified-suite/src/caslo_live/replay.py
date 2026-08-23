from __future__ import annotations

import json
from pathlib import Path


def load_audit_events(path: str | Path):
    with Path(path).open("r", encoding="utf-8") as f:
        for line in f:
            yield json.loads(line)["event"]


def summarize(path: str | Path) -> dict:
    total = commits = injects = splits = carries = 0
    max_cycle = 0
    touched = set()
    event_ids = set()
    for ev in load_audit_events(path):
        total += 1
        event_ids.add(ev["event_id"])
        max_cycle = max(max_cycle, ev["cycle"])
        rule = ev["rule"]
        if rule == "COMMIT": commits += 1
        elif rule == "INJECT": injects += 1
        elif rule == "SPLIT": splits += 1
        elif rule == "CARRY": carries += 1
        if rule != "COMMIT": touched.add(ev["position"])
    return {"records": total, "logical_events": len(event_ids), "commits": commits,
            "inject_records": injects, "splits": splits, "carries": carries,
            "max_cycle": max_cycle, "unique_positions": len(touched)}
