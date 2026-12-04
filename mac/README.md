# Daily Engineering Report

A local agent that turns your Claude Code sessions into a daily technical report (PDF): work done and outcomes, a technical deep dive, concept cards, commands and tooling, decisions and trade-offs, pitfalls, scenario questions and content ideas for LinkedIn posts. A concept tracker carries across days, so recurring topics are marked *Revisit* and extended rather than re-explained.

Everything runs on your Mac. Summarisation uses your existing Claude Code login (`claude -p`), so no API key is needed; usage counts against your Claude plan.

## Requirements
- macOS, Python 3.9+ (standard library only), Google Chrome
- Claude Code CLI, installed and logged in

## Install
```bash
git clone https://github.com/Akshay-Anand-Code/daily-engineering-report.git ~/daily-engineering-report
cd ~/daily-engineering-report/mac
./install.sh                 # writes config.env, schedules the job (daily at 22:00 + at login)
./run.sh "$(date +%F)"       # optional: build today's report now
```
PDFs are written to `~/Desktop/Engineering Reports/<Month YYYY>/<D Mon>.pdf`.

## Configure (`config.env`)
| Setting | Default | Meaning |
|---|---|---|
| `START_DATE` | install date | Days before this are never processed |
| `DAY_END_HOUR` | `22` | A report day runs 22:00 → 22:00; the job runs at this hour (re-run `./install.sh` after changing) |
| `OUT_ROOT` | `~/Desktop/Engineering Reports` | Output folder |
| `MODEL` | `sonnet` | Model for `claude -p` (`opus` for deeper write-ups, more plan usage) |

Edit the "Who they are" paragraph in `prompt.md` to match your role and goals.

## How it works
```
launchd (22:00 + login) → run.sh, for each finished day without a PDF (catches up after sleep or shutdown)
  1. extract.py   Reads ~/.claude/projects/*/*.jsonl (every project folder). Keeps messages whose local
                  timestamp falls in the day window: your prompts, Claude's replies, shell commands,
                  code edits (before/after) and tool errors. Drops tool output and thinking (~99% of size).
                  Redacts common secret formats.
  2. tracker.py   Adds the list of concepts and deep-dive topics already covered on earlier days.
  3. claude -p    Prompt + tracker context + transcript → structured JSON (retries on malformed JSON).
  4. render.py    JSON → HTML template → PDF via headless Chrome.
  5. slack.py     Optional: uploads the PDF to your Slack DM.
```
Every concept, takeaway, pitfall, decision and the deep dive carries a source timestamp (e.g. `⟶ Thu 15:49`). To check a card, open `work/<date>.txt` (exactly what Claude read that day) and search for `[Thu 15:49]`.

A lock prevents overlapping runs. Note Claude Code deletes session logs after ~30 days by default (`cleanupPeriodDays`), so missed days older than that can't be rebuilt.

## Optional: send each report to Slack
1. api.slack.com/apps → Create New App → From a manifest → JSON:
   ```json
   {"display_information":{"name":"Engineering Report"},"features":{"bot_user":{"display_name":"Engineering Report","always_online":false}},"oauth_config":{"scopes":{"bot":["files:write","im:write","chat:write"]}}}
   ```
2. Install to your workspace, copy the Bot User OAuth Token (`xoxb-…`), and your member ID (Slack profile → ⋮ → Copy member ID).
3. Save them without pasting the token anywhere else:
   ```bash
   mkdir -p ~/.config/engineering-report && chmod 700 ~/.config/engineering-report
   read -s "?Bot token: " T; echo; read "?Member ID: " U
   printf 'SLACK_BOT_TOKEN=%s\nSLACK_USER_ID=%s\n' "$T" "$U" > ~/.config/engineering-report/slack.env
   chmod 600 ~/.config/engineering-report/slack.env; unset T U
   ```
Reports then arrive in the app's DM. Failed sends retry on the next run.

## Privacy
Transcripts never leave your machine except as the input to your own Claude Code call (and the PDF, if Slack is enabled). Redaction covers common token formats only; review `extract.py` if your sessions contain other sensitive data.

## Files
`run.sh` orchestration · `extract.py` filtering · `tracker.py` concept memory (`concepts.json`) · `prompt.md` report spec · `render.py` PDF layout · `slack.py` delivery · `work/` intermediate files · `logs/` run logs

## Uninstall
`./uninstall.sh`, then delete the folder.
