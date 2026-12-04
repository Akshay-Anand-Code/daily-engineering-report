#!/usr/bin/env python3
"""Daily Engineering Report: nightly run (macOS, Windows, Linux).

  python3 run.py              -> process every finished day (last 30) that has no PDF yet
  python3 run.py 2026-11-27   -> (re)build one specific day

A report day runs DAY_END_HOUR -> DAY_END_HOUR: "28 Nov" = 27 Nov 22:00 up to 28 Nov 21:59.
Settings live in config.env (written by install.py).
"""
from __future__ import annotations
import json, os, shutil, subprocess, sys, time
from datetime import date, datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK, LOGS, LOCK = HERE / "work", HERE / "logs", HERE / ".run.lock"
PY = sys.executable


def load_config() -> dict:
    cfg = {"START_DATE": date.today().isoformat(), "DAY_END_HOUR": "22", "MODEL": "sonnet",
           "OUT_ROOT": str(Path.home() / "Desktop" / "Engineering Reports"),
           "SLACK_ENV": str(Path.home() / ".config" / "engineering-report" / "slack.env")}
    f = HERE / "config.env"
    if f.exists():
        for line in f.read_text(encoding="utf-8").splitlines():
            line = line.split(" #")[0].strip()
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                cfg[k.strip()] = os.path.expanduser(os.path.expandvars(v.strip().strip('"').strip("'")))
    return cfg


CFG = load_config()
END = int(CFG["DAY_END_HOUR"])
OUT_ROOT = Path(CFG["OUT_ROOT"])
SLACK_ENV = Path(CFG["SLACK_ENV"])
CLAUDE = (CFG.get("CLAUDE_BIN") or shutil.which("claude")
          or next((str(p) for p in (Path.home() / ".local" / "bin" / "claude", Path.home() / ".local" / "bin" / "claude.exe") if p.exists()), None))
ENV = {**os.environ, "PYTHONUTF8": "1", "DAY_END_HOUR": str(END), "SLACK_ENV": str(SLACK_ENV)}
if CFG.get("BROWSER_BIN"):
    ENV["BROWSER_BIN"] = CFG["BROWSER_BIN"]


def log(msg: str) -> None:
    line = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}"
    print(line, flush=True)
    with open(LOGS / "run.log", "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def pdf_path(d: date) -> Path:  # 2026-11-28 -> OUT_ROOT/November 2026/28 Nov.pdf
    return OUT_ROOT / f"{d:%B %Y}" / f"{d.day} {d:%b}.pdf"


def py(*args, **kw):
    return subprocess.run([PY, *map(str, args)], cwd=HERE, env=ENV, capture_output=True,
                          text=True, encoding="utf-8", errors="replace", **kw)


def ask_claude(prompt: str) -> dict | None:
    for attempt in (1, 2, 3):  # the model occasionally emits malformed JSON: just ask again
        r = subprocess.run([CLAUDE, "-p", "--model", CFG["MODEL"], "--output-format", "text"], input=prompt,
                           cwd=HERE, env=ENV, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=1800)
        if r.returncode != 0:
            with open(LOGS / "claude-errors.log", "a", encoding="utf-8") as fh:
                fh.write(f"[{datetime.now():%F %T}] {r.stderr}\n")
            log(f"  claude failed (attempt {attempt})")
            continue
        t = r.stdout
        try:  # keep only the JSON object (strip any stray fences/prose)
            return json.loads(t[t.index("{"):t.rindex("}") + 1], strict=False)
        except ValueError:
            log(f"  bad JSON from claude (attempt {attempt}), retrying")
    return None


def send_slack(d: date) -> None:  # optional; a failed send is retried on the next run (marker file = sent)
    pdf, js, sent = pdf_path(d), WORK / f"{d}.json", WORK / f"{d}.sent"
    if not (SLACK_ENV.exists() and pdf.exists() and js.exists()) or sent.exists():
        return
    r = py("slack.py", d, js, pdf)
    if r.returncode == 0:
        sent.touch(); log("  sent to Slack DM")
    else:
        with open(LOGS / "slack-errors.log", "a", encoding="utf-8") as fh:
            fh.write(f"[{datetime.now():%F %T}] {r.stderr}\n")
        log("  Slack send failed (see logs/slack-errors.log), will retry next run")


def process_day(d: date) -> None:
    log(str(d))
    txt = WORK / f"{d}.txt"
    r = py("extract.py", d, txt)
    if r.returncode != 0:
        log(f"  extract failed: {r.stderr.strip()[-300:]}"); return
    n = r.stdout.strip()
    if n == "0":
        log("  no sessions, skipping"); return
    log(f"  {n} session(s), {txt.stat().st_size} bytes -> asking Claude")
    known = py("tracker.py", "context", d).stdout
    data = ask_claude((HERE / "prompt.md").read_text(encoding="utf-8") + known + txt.read_text(encoding="utf-8"))
    if data is None:
        log(f"  giving up on {d}"); return
    js = WORK / f"{d}.json"
    js.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    py("tracker.py", "update", d, js)
    r = py("render.py", d, js, pdf_path(d), n)
    if r.returncode != 0:
        log(f"  render failed: {r.stderr.strip()[-300:]}"); return
    log(f"  wrote {pdf_path(d)}")
    send_slack(d)


def main() -> None:
    WORK.mkdir(exist_ok=True); LOGS.mkdir(exist_ok=True)
    if not CLAUDE:
        log("Claude Code CLI not found (set CLAUDE_BIN in config.env)"); sys.exit(1)
    # one run at a time (the login run and the scheduled run can start together)
    try:
        LOCK.mkdir()
    except FileExistsError:
        if time.time() - LOCK.stat().st_mtime < 6 * 3600:
            log("already running, exiting"); return
        log("removing stale lock")  # a crashed run left it behind
    try:
        if len(sys.argv) > 1:
            process_day(date.fromisoformat(sys.argv[1]))
            return
        # a day is finished once its DAY_END_HOUR has passed: today counts from that hour onwards
        last = 0 if datetime.now().hour >= END else 1
        start = date.fromisoformat(CFG["START_DATE"])
        for i in range(30, last - 1, -1):  # oldest first, back 30 days (Claude Code keeps sessions ~30 days)
            d = date.today() - timedelta(days=i)
            if d < start:
                continue
            if pdf_path(d).exists():
                send_slack(d)
            else:
                process_day(d)
    finally:
        shutil.rmtree(LOCK, ignore_errors=True)


if __name__ == "__main__":
    main()
