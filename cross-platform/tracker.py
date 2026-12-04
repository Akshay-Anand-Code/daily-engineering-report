#!/usr/bin/env python3
"""Concept tracker: remembers every concept (and deep-dive topic) already taught,
so later days build on it instead of repeating it.

  tracker.py context YYYY-MM-DD           -> prints the "already learned" block for the prompt
  tracker.py update  YYYY-MM-DD DAY.json  -> records that day's concepts

Re-running a day is safe: its old entries are removed first, and only days
*before* the target day count as "already learned".
"""
import json, sys
from datetime import date
from pathlib import Path

DB = Path(__file__).with_name("concepts.json")
MAX_LISTED = 400  # most recent concepts shown to Claude


def load():
    return json.loads(DB.read_text(encoding="utf-8")) if DB.exists() else {"concepts": {}, "deep_dives": []}


def key(term: str) -> str:
    return " ".join(term.lower().replace("-", " ").split())


def nice(d: str) -> str:
    x = date.fromisoformat(d)
    return f"{x.day} {x:%b}"


def context(day: str) -> str:
    db = load()
    prior = [c for c in db["concepts"].values() if c["first_seen"] < day]
    prior.sort(key=lambda c: max(s for s in c["seen"] if s < day), reverse=True)
    dives = [x for x in db["deep_dives"] if x["date"] < day]
    if not prior and not dives:
        return "ALREADY LEARNED: nothing yet, this is the first day.\n\nTRANSCRIPTS:\n"
    lines = ["ALREADY LEARNED on earlier days (term | first seen | one-line recap):"]
    for c in prior[:MAX_LISTED]:
        lines.append(f"- {c['term']} | {nice(c['first_seen'])} | {c['recap']}")
    if dives:
        lines.append("\nPAST DEEP-DIVE TOPICS (don't repeat these; pick something new or a clearly deeper layer):")
        lines += [f"- {nice(x['date'])}: {x['title']}" for x in dives[-60:]]
    lines.append("""
How to use this list:
- If a concept from today is already in the list, set "revisit": true, reuse its EXACT term, set "first_seen" to its date, keep "what" to a one-line recap, and put the substance in "new_angle": what today added beyond the earlier explanation (a deeper mechanism, a new situation, an edge case). Only include a revisit if today genuinely added something.
- Fill most concept slots with concepts NOT in the list. New concepts: "revisit": false, "first_seen": "", "new_angle": "".
""")
    return "\n".join(lines) + "\nTRANSCRIPTS:\n"


def update(day: str, json_path: str) -> None:
    db, data = load(), json.loads(Path(json_path).read_text(encoding="utf-8"))
    # forget anything this day recorded before (idempotent re-runs)
    for k in list(db["concepts"]):
        c = db["concepts"][k]
        c["seen"] = [s for s in c["seen"] if s != day]
        if not c["seen"]:
            del db["concepts"][k]
        elif c["first_seen"] == day:
            c["first_seen"] = min(c["seen"])
    db["deep_dives"] = [x for x in db["deep_dives"] if x["date"] != day]

    for c in data.get("concepts", []):
        term = c.get("term", "").strip()
        if not term:
            continue
        entry = db["concepts"].setdefault(key(term), {"term": term, "first_seen": day, "seen": [], "recap": ""})
        entry["seen"] = sorted(set(entry["seen"] + [day]))
        entry["first_seen"] = min(entry["first_seen"], day)
        if entry["first_seen"] == day or not entry["recap"]:
            entry["recap"] = (c.get("what") or c.get("explanation") or "")[:220]
    dd = data.get("deep_dive") or {}
    if dd.get("title"):
        db["deep_dives"].append({"date": day, "title": dd["title"]})
        db["deep_dives"].sort(key=lambda x: x["date"])
    DB.write_text(json.dumps(db, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    if sys.argv[1] == "context":
        sys.stdout.write(context(sys.argv[2]))
    else:
        update(sys.argv[2], sys.argv[3])
