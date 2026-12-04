#!/bin/bash
# Installs the Daily Engineering Report as a macOS launchd job for the current user.
# Safe to re-run (e.g. after changing DAY_END_HOUR in config.env).
set -euo pipefail
cd "$(dirname "$0")"
DIR="$(pwd)"
LABEL="com.user.engineering-report"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"

fail() { echo "✗ $1"; exit 1; }
[ "$(uname)" = "Darwin" ] || fail "macOS only (uses launchd and Google Chrome for PDF rendering)."
PY=$(command -v python3) || fail "python3 not found."
"$PY" -c 'import sys; sys.exit(sys.version_info < (3, 9))' || fail "Python 3.9+ required."
CLAUDE=$(command -v claude || true); [ -z "$CLAUDE" ] && [ -x "$HOME/.local/bin/claude" ] && CLAUDE="$HOME/.local/bin/claude"
[ -n "$CLAUDE" ] || fail "Claude Code CLI not found. Install it and log in first: https://docs.claude.com/en/docs/claude-code"
[ -d "/Applications/Google Chrome.app" ] || fail "Google Chrome not found in /Applications (used to print the PDF)."

if [ ! -f config.env ]; then
  cat > config.env <<EOF
# Daily Engineering Report settings (sourced by run.sh). Re-run ./install.sh after changing DAY_END_HOUR.
START_DATE=$(date +%F)                     # never process days before this
DAY_END_HOUR=22                            # a report day runs 22:00 -> 22:00; the job runs at this hour
OUT_ROOT="\$HOME/Desktop/Engineering Reports"  # PDFs go to OUT_ROOT/<Month YYYY>/<D Mon>.pdf
MODEL=sonnet                               # model passed to \`claude -p\` (sonnet / opus)
PYTHON=$PY
CLAUDE_BIN=$CLAUDE
SLACK_ENV="\$HOME/.config/engineering-report/slack.env"   # optional, see README
EOF
  echo "✓ wrote config.env (START_DATE=$(date +%F))"
fi
. ./config.env
mkdir -p work logs
chmod +x run.sh

mkdir -p "$HOME/Library/LaunchAgents"
cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key><array><string>/bin/bash</string><string>$DIR/run.sh</string></array>
  <key>StartCalendarInterval</key><dict><key>Hour</key><integer>$DAY_END_HOUR</integer><key>Minute</key><integer>0</integer></dict>
  <key>RunAtLoad</key><true/>
  <key>EnvironmentVariables</key><dict>
    <key>PATH</key><string>$(dirname "$CLAUDE"):$(dirname "$PY"):/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin</string>
    <key>HOME</key><string>$HOME</string>
  </dict>
  <key>StandardOutPath</key><string>$DIR/logs/run.log</string>
  <key>StandardErrorPath</key><string>$DIR/logs/run.log</string>
</dict></plist>
EOF
plutil -lint "$PLIST" >/dev/null
launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$PLIST"

echo "✓ installed: runs daily at ${DAY_END_HOUR}:00 and at login (catches up missed days)"
echo "  PDFs: $(eval echo "$OUT_ROOT")"
echo "  logs: $DIR/logs/run.log"
echo "  build one day now: ./run.sh $(date +%F)"
