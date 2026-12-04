#!/bin/bash
# Daily Engineering Report: nightly run.
#   ./run.sh              -> process every finished day from the last 30 that has no PDF yet
#   ./run.sh 2026-11-27   -> (re)build one specific day
# A journal day runs DAY_END_HOUR -> DAY_END_HOUR: "28 Nov" = 27 Nov 22:00 up to 28 Nov 21:59.
set -uo pipefail
cd "$(dirname "$0")"
# settings live in config.env (written by install.sh); defaults below
DAY_END_HOUR=22; START_DATE=$(date +%F); OUT_ROOT="$HOME/Desktop/Engineering Reports"; MODEL=sonnet
SLACK_ENV="$HOME/.config/engineering-report/slack.env"
[ -f config.env ] && . ./config.env
export DAY_END_HOUR SLACK_ENV
PY=${PYTHON:-$(command -v python3)}
CLAUDE=${CLAUDE_BIN:-$(command -v claude || echo "$HOME/.local/bin/claude")}

# only one run at a time (the login run and the scheduled run can start together)
LOCK=.run.lock
if ! mkdir "$LOCK" 2>/dev/null; then
  if kill -0 "$(cat "$LOCK/pid" 2>/dev/null)" 2>/dev/null; then echo "[$(date '+%F %T')] already running, exiting"; exit 0; fi
  rm -rf "$LOCK"; mkdir "$LOCK"   # stale lock from a crashed run
fi
echo $$ > "$LOCK/pid"
trap 'rm -rf "$LOCK"' EXIT

pdf_path() {  # 2026-11-28 -> $OUT_ROOT/November 2026/28 Nov.pdf
  local month day
  month=$(date -j -f %Y-%m-%d "$1" "+%B %Y")
  day=$(date -j -f %Y-%m-%d "$1" "+%-d %b")
  echo "$OUT_ROOT/$month/$day.pdf"
}

process_day() {
  local d=$1 pdf; pdf=$(pdf_path "$d")
  echo "[$(date '+%F %T')] $d"
  local n; n=$($PY extract.py "$d" "work/$d.txt") || { echo "  extract failed"; return 1; }
  if [ "$n" = "0" ]; then echo "  no sessions, skipping"; return 0; fi
  echo "  $n session(s), $(wc -c < "work/$d.txt") chars -> asking Claude"
  $PY tracker.py context "$d" > "work/$d.known.txt"
  local ok=0 attempt
  for attempt in 1 2 3; do   # the model occasionally emits malformed JSON: just ask again
    cat prompt.md "work/$d.known.txt" "work/$d.txt" | "$CLAUDE" -p --model "$MODEL" --output-format text > "work/$d.raw" 2>>logs/claude-errors.log \
      || { echo "  claude failed (attempt $attempt)"; continue; }
    # keep only the JSON object (strip any stray fences/prose)
    if $PY -c 'import sys,json;t=open(sys.argv[1]).read();j=json.loads(t[t.index("{"):t.rindex("}")+1],strict=False);json.dump(j,open(sys.argv[2],"w"),indent=1)' \
      "work/$d.raw" "work/$d.json" 2>/dev/null; then ok=1; break; fi
    echo "  bad JSON from claude (attempt $attempt), retrying"
  done
  [ $ok = 1 ] || { echo "  giving up on $d"; return 1; }
  $PY tracker.py update "$d" "work/$d.json"
  $PY render.py "$d" "work/$d.json" "$pdf" "$n" && echo "  wrote $pdf"
  send_slack "$d"
}

send_slack() {  # optional; a failed send is retried on the next run (marker file = sent)
  local d=$1 pdf; pdf=$(pdf_path "$d")
  [ -f "$SLACK_ENV" ] && [ -f "$pdf" ] && [ -f "work/$d.json" ] && [ ! -f "work/$d.sent" ] || return 0
  $PY slack.py "$d" "work/$d.json" "$pdf" 2>>logs/slack-errors.log && touch "work/$d.sent" \
    || echo "  Slack send failed (see logs/slack-errors.log), will retry next run"
}

if [ $# -ge 1 ]; then
  process_day "$1"
else
  # a day is finished once its DAY_END_HOUR has passed: today counts from 22:00 onwards
  last=1; [ "$(date +%-H)" -ge "$DAY_END_HOUR" ] && last=0
  for i in $(seq 30 -1 $last); do   # oldest first, back to 30 days (Claude keeps sessions ~30 days)
    d=$(date -v-${i}d +%F)
    [[ "$d" < "$START_DATE" ]] && continue
    if [ -f "$(pdf_path "$d")" ]; then send_slack "$d"; else process_day "$d"; fi
  done
fi
