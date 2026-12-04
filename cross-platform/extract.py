#!/usr/bin/env python3
"""Step 1: pull one day's conversation out of Claude Code session logs.

Keeps only what you typed and what Claude wrote back. Drops tool calls,
tool output, thinking and subagent chatter (that's ~99% of the file size).
Splits by each message's own timestamp in local time, so a session that
spans several days lands in each day it touched.

A "day" runs from DAY_END_HOUR the evening before to DAY_END_HOUR that day
(default 22:00 -> 22:00), so "28 Nov" = 27 Nov 22:00 up to 28 Nov 21:59.

Usage: extract.py YYYY-MM-DD OUTFILE   -> prints number of sessions found
"""
import json, os, re, sys
from datetime import datetime, date, time, timedelta
from pathlib import Path

DAY_END_HOUR = int(os.environ.get("DAY_END_HOUR", "22"))


def day_window(day: date):
    """(start, end) of a report day in local time; end is exclusive."""
    end = datetime.combine(day, time(DAY_END_HOUR)).astimezone()
    return end - timedelta(days=1), end

PROJECTS = Path.home() / ".claude" / "projects"
def _cc_dir_name(path) -> str:
    """Claude Code names a project folder after its path, with every non-alphanumeric char -> '-'."""
    return re.sub(r"[^A-Za-z0-9]", "-", str(path))


SKIP_DIRS = {_cc_dir_name(Path(__file__).resolve().parent)}  # the nightly job's own session logs
HOME_PREFIX = _cc_dir_name(Path.home()) + "-"
MAX_MSG = {"ME": 3000, "CLAUDE": 9000}  # chars per message: your long pastes get trimmed, Claude's explanations mostly don't
MAX_CMD = 400         # chars per shell command kept
MAX_DIFF = 900        # chars per side of a code edit kept
MAX_ERR = 400         # chars of a failed tool's error message kept
MAX_TOTAL = 450_000   # chars per day (fits comfortably in one Claude call)
CODE_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}

SECRET_PATTERNS = [
    r"sk-[A-Za-z0-9_\-]{16,}", r"lsv2_[A-Za-z0-9_]{16,}", r"gh[pousr]_[A-Za-z0-9]{20,}",
    r"AKIA[0-9A-Z]{16}", r"AIza[0-9A-Za-z_\-]{30,}", r"xox[abpr]-[A-Za-z0-9\-]{10,}",
    r"[Bb]earer\s+[A-Za-z0-9._\-]{20,}", r"eyJ[A-Za-z0-9_\-]{20,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}",
    r"(?i:api[_-]?key|secret|password|token)\s*[=:]\s*\S{8,}",
]
SECRET_RE = re.compile("|".join(SECRET_PATTERNS))
NOISE_RE = re.compile(r"<(system-reminder|ide_selection|ide_opened_file|command-[a-z]+|local-command-stdout)>.*?</\1>", re.S)


def cut(text: str, n: int) -> str:
    return text if len(text) <= n else text[: n - 200] + "\n…[trimmed]…\n" + text[-200:]


def clean(text: str, limit: int) -> str:
    text = NOISE_RE.sub("", text)
    text = SECRET_RE.sub("[REDACTED]", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return cut(text, limit)


def short_path(p: str) -> str:
    home = str(Path.home())
    p = p or ""
    return "~" + p[len(home):] if p.startswith(home) else p


def actions_of(content) -> list:
    """Compact, learning-relevant view of what Claude *did*: commands run and code changed.
    Tool output is skipped except for errors (mistakes are worth remembering)."""
    out = []
    if not isinstance(content, list):
        return out
    for c in content:
        if c.get("type") == "tool_use":
            name, inp = c.get("name", ""), c.get("input") or {}
            if name == "Bash":
                desc = inp.get("description", "")
                out.append(f"ran `{cut(inp.get('command', ''), MAX_CMD)}`" + (f"  — {desc}" if desc else ""))
            elif name in ("Edit", "MultiEdit"):
                edits = inp.get("edits") or [inp]
                for ed in edits[:3]:
                    out.append(f"edited {short_path(inp.get('file_path'))}\n--- before\n{cut(ed.get('old_string', ''), MAX_DIFF)}"
                               f"\n+++ after\n{cut(ed.get('new_string', ''), MAX_DIFF)}")
            elif name == "Write":
                out.append(f"wrote {short_path(inp.get('file_path'))}\n{cut(inp.get('content', ''), MAX_DIFF)}")
        elif c.get("type") == "tool_result" and c.get("is_error"):
            body = c.get("content")
            body = body if isinstance(body, str) else " ".join(x.get("text", "") for x in body or [] if isinstance(x, dict))
            out.append(f"ERROR: {cut(body.strip(), MAX_ERR)}")
    return [SECRET_RE.sub("[REDACTED]", a) for a in out]


def text_of(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(c.get("text", "") for c in content if c.get("type") == "text")
    return ""


def main(day_str: str, out_path: str) -> None:
    day = date.fromisoformat(day_str)
    day_start, day_end = day_window(day)
    sessions = {}  # session id -> {title, project, msgs:[(time, role, text)]}

    for proj in PROJECTS.iterdir():
        if not proj.is_dir() or proj.name in SKIP_DIRS:
            continue
        for f in proj.glob("*.jsonl"):
            if datetime.fromtimestamp(f.stat().st_mtime).astimezone() < day_start:
                continue  # not touched since that day began
            sid = f.stem
            s = {"title": None, "project": proj.name.replace(HOME_PREFIX, "").replace("-", "/") or "~", "msgs": []}
            with open(f, encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    try:
                        d = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    t = d.get("type")
                    if t == "ai-title":
                        s["title"] = d.get("aiTitle")
                        continue
                    if t not in ("user", "assistant") or d.get("isSidechain"):
                        continue
                    ts = d.get("timestamp")
                    if not ts:
                        continue
                    local = datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone()
                    if not (day_start <= local < day_end):
                        continue
                    if t == "user" and (d.get("origin") or {}).get("kind") not in ("human", None):
                        continue
                    content = (d.get("message") or {}).get("content")
                    role = "ME" if t == "user" else "CLAUDE"
                    txt = clean(text_of(content), MAX_MSG[role])
                    if txt:
                        s["msgs"].append((local, role, txt))
                    for a in actions_of(content):
                        s["msgs"].append((local, "ACTION", a))
            if any(r == "ME" for _, r, _ in s["msgs"]):
                sessions[sid] = s

    parts = []
    for sid, s in sorted(sessions.items(), key=lambda kv: kv[1]["msgs"][0][0]):
        first, last = s["msgs"][0][0], s["msgs"][-1][0]
        parts.append(f"\n\n===== SESSION: {s['title'] or sid[:8]} | source: Claude Code | project: {s['project']} "
                     f"| {first:%a %H:%M}–{last:%a %H:%M} =====\n")
        for t, role, txt in s["msgs"]:
            parts.append(f"\n[{t:%a %H:%M}] {role}: {txt}\n")
    out = "".join(parts)
    if len(out) > MAX_TOTAL:
        out = out[: MAX_TOTAL // 2] + "\n\n…[middle of day trimmed for length]…\n\n" + out[-MAX_TOTAL // 2:]
    Path(out_path).write_text(out, encoding="utf-8")
    print(len(sessions))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
