#!/usr/bin/env python3
"""Optional: save your Slack bot token + member ID so each report is sent to your Slack DM.

The token is typed hidden (not echoed, not stored in shell history) and saved to SLACK_ENV
(default ~/.config/engineering-report/slack.env), readable only by you on macOS/Linux.
"""
import getpass, os, re
from pathlib import Path

HERE = Path(__file__).resolve().parent
target = Path.home() / ".config" / "engineering-report" / "slack.env"
cfg = HERE / "config.env"
if cfg.exists():
    m = re.search(r"^SLACK_ENV=(.+)$", cfg.read_text(encoding="utf-8"), re.M)
    if m:
        target = Path(os.path.expanduser(os.path.expandvars(m.group(1).strip().strip('"'))))

token = getpass.getpass("Bot token (xoxb-…, hidden): ").strip()
user = input("Your Slack member ID (U…): ").strip()
if not token.startswith("xoxb-") or not user.startswith("U"):
    raise SystemExit("✗ expected a token starting with xoxb- and a member ID starting with U")
target.parent.mkdir(parents=True, exist_ok=True)
target.write_text(f"SLACK_BOT_TOKEN={token}\nSLACK_USER_ID={user}\n", encoding="utf-8")
try:
    os.chmod(target.parent, 0o700); os.chmod(target, 0o600)
except OSError:
    pass  # Windows: the file is already inside your user profile
print(f"✓ saved to {target}")
