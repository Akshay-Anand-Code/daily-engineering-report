#!/usr/bin/env python3
"""Step 4 (optional): send the day's PDF to your own Slack DM.

Needs $SLACK_ENV (default ~/.config/engineering-report/slack.env, chmod 600) with:
  SLACK_BOT_TOKEN=xoxb-...      bot token of your Slack app (scopes: files:write, im:write, chat:write)
  SLACK_USER_ID=U0123ABCD       your own Slack member ID

Usage: slack.py YYYY-MM-DD DAY.json FILE.pdf
Uses Slack's current upload flow: getUploadURLExternal -> POST bytes -> completeUploadExternal.
"""
import json, os, sys, urllib.parse, urllib.request
from datetime import date
from pathlib import Path

ENV = Path(os.environ.get("SLACK_ENV") or Path.home() / ".config" / "engineering-report" / "slack.env")


def config():
    vals = {}
    for line in ENV.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.strip().startswith("#"):
            k, v = line.split("=", 1)
            vals[k.strip()] = v.strip().strip('"').strip("'")
    return vals["SLACK_BOT_TOKEN"], vals["SLACK_USER_ID"]


def api(token, method, params=None, body_json=None):
    url = f"https://slack.com/api/{method}"
    if body_json is not None:
        req = urllib.request.Request(url, data=json.dumps(body_json).encode(),
                                     headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=utf-8"})
    else:
        req = urllib.request.Request(url, data=urllib.parse.urlencode(params or {}).encode(),
                                     headers={"Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(req, timeout=60) as r:
        res = json.loads(r.read())
    if not res.get("ok"):
        raise RuntimeError(f"{method}: {res.get('error')} {res.get('response_metadata', '')}")
    return res


def message(day: date, d: dict) -> str:
    concepts = d.get("concepts", [])
    new = sum(1 for c in concepts if not c.get("revisit"))
    lines = [f"*Daily Engineering Report · {day:%a} {day.day} {day:%b}*\n*{d.get('headline', '')}*", d.get("summary", "")]
    if (d.get("deep_dive") or {}).get("title"):
        lines.append(f"*Technical deep dive:* {d['deep_dive']['title']}")
    if concepts:
        lines.append(f"*Concepts:* {len(concepts)} ({new} new, {len(concepts) - new} revisited): "
                     + ", ".join(c.get("term", "") for c in concepts))
    if d.get("linkedin"):
        lines.append(f"*Content idea:* “{d['linkedin'][0].get('hook', '')}”")
    return "\n".join(lines)


def main(day_str, json_path, pdf_path):
    token, user = config()
    day, d, pdf = date.fromisoformat(day_str), json.loads(Path(json_path).read_text(encoding="utf-8")), Path(pdf_path)
    channel = api(token, "conversations.open", {"users": user})["channel"]["id"]
    data = pdf.read_bytes()
    up = api(token, "files.getUploadURLExternal", {"filename": pdf.name, "length": len(data)})
    urllib.request.urlopen(urllib.request.Request(up["upload_url"], data=data, method="POST"), timeout=120).read()
    api(token, "files.completeUploadExternal", body_json={
        "files": [{"id": up["file_id"], "title": f"Daily Engineering Report · {day.day} {day:%b %Y}"}],
        "channel_id": channel, "initial_comment": message(day, d)})
    print(f"  sent to Slack DM")


if __name__ == "__main__":
    main(*sys.argv[1:])
