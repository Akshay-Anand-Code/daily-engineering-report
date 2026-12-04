# Daily Engineering Report (cross-platform: macOS, Windows, Linux)

A local agent that turns your Claude Code sessions into a daily technical report (PDF): work done and outcomes, a technical deep dive, concept cards, commands and tooling, decisions and trade-offs, pitfalls, scenario questions and content ideas for LinkedIn posts. A concept tracker carries across days, so recurring topics are marked *Revisited* and extended rather than re-explained.

Everything runs on your own machine. Summarisation uses your existing Claude Code login (`claude -p`), so no API key is needed; usage counts against your Claude plan.

## Requirements
- Python 3.9+ (standard library only, nothing to pip install)
- Claude Code CLI, installed and logged in (run `claude` once and sign in)
- A Chromium-based browser to print the PDF: Google Chrome, Microsoft Edge (built into Windows), Chromium or Brave

## Install

**macOS / Linux**
```bash
git clone https://github.com/Akshay-Anand-Code/daily-engineering-report.git ~/daily-engineering-report
cd ~/daily-engineering-report/cross-platform
python3 install.py                 # writes config.env and schedules the daily job
python3 run.py "$(date +%F)"       # optional: build today's report now
```

**Windows (PowerShell)**
```powershell
git clone https://github.com/Akshay-Anand-Code/daily-engineering-report.git $HOME\daily-engineering-report
cd $HOME\daily-engineering-report\cross-platform
py install.py                      # writes config.env and creates a Task Scheduler task
py run.py (Get-Date -Format yyyy-MM-dd)   # optional: build today's report now
```

PDFs go to `Desktop/Engineering Reports/<Month YYYY>/<D Mon>.pdf`.

### What the installer schedules
| OS | Scheduler | When it runs |
|---|---|---|
| macOS | launchd (LaunchAgent) | Daily at 22:00 and at login |
| Windows | Task Scheduler (task `EngineeringReport`) | Daily at 22:00; if the PC was off or asleep, as soon as it's back on |
| Linux | crontab | Daily at 22:00 and after a reboot |

Each run catches up on every finished day that has no PDF yet, so a missed night is never lost (within Claude Code's ~30 day log retention).

## Configure (`config.env`)
| Setting | Default | Meaning |
|---|---|---|
| `START_DATE` | install date | Days before this are never processed |
| `DAY_END_HOUR` | `22` | A report day runs 22:00 → 22:00; the job runs at this hour (re-run `install.py` after changing) |
| `OUT_ROOT` | `Desktop/Engineering Reports` | Output folder |
| `MODEL` | `sonnet` | Model for `claude -p` (`opus` for deeper write-ups, more plan usage) |
| `BROWSER_BIN` | auto-detected | Full path to Chrome / Edge / Chromium if it isn't found |

Edit the "Who they are" paragraph in `prompt.md` to match your role and goals.

## How it works
```
scheduler (22:00 + catch-up) → run.py, for each finished day without a PDF
  1. extract.py   Reads ~/.claude/projects/*/*.jsonl (every project folder). Keeps messages whose local
                  timestamp falls in the day window: your prompts, Claude's replies, shell commands,
                  code edits (before/after) and tool errors. Drops tool output and thinking (~99% of size).
                  Redacts common secret formats. Saves the result to work/<date>.txt.
  2. tracker.py   Adds the list of concepts and deep-dive topics already covered on earlier days.
  3. claude -p    Prompt + tracker context + transcript → structured JSON (retries on malformed JSON).
  4. render.py    JSON → HTML → PDF via headless Chrome / Edge.
  5. slack.py     Optional: uploads the PDF to your Slack DM.
```
Every concept, takeaway, pitfall, decision and the deep dive carries a source timestamp (e.g. `⟶ Thu 15:49`). To check a card, open `work/<date>.txt` (exactly what Claude read that day) and search for `[Thu 15:49]`.

A lock prevents overlapping runs. Claude Code deletes session logs after ~30 days by default (`cleanupPeriodDays`), so missed days older than that can't be rebuilt.

## Optional: send each report to Slack
1. api.slack.com/apps → Create New App → From a manifest → JSON:
   ```json
   {"display_information":{"name":"Engineering Report"},"features":{"bot_user":{"display_name":"Engineering Report","always_online":false}},"oauth_config":{"scopes":{"bot":["files:write","im:write","chat:write"]}}}
   ```
2. Install it to your workspace and copy the Bot User OAuth Token (`xoxb-…`). Copy your member ID too (Slack profile → ⋮ → Copy member ID).
3. Run `python3 setup_slack.py` (Windows: `py setup_slack.py`). The token is typed hidden and saved to `~/.config/engineering-report/slack.env`.

Reports then arrive in the app's DM. Failed sends retry on the next run.

## Troubleshooting
- Check `logs/run.log` first.
- **Windows:** open Task Scheduler → `EngineeringReport` → History, or run `py run.py` in PowerShell to see errors directly.
- **"Claude Code CLI not found"** when run by the scheduler: put the full path in `CLAUDE_BIN` in `config.env` (`where claude` on Windows, `which claude` elsewhere).
- **No PDF but JSON exists in `work/`:** the browser wasn't found; set `BROWSER_BIN`.

## Privacy
Transcripts never leave your machine except as the input to your own Claude Code call (and the PDF, if Slack is enabled). Redaction covers common token formats only; review `extract.py` if your sessions contain other sensitive data.

## Files
`run.py` orchestration · `install.py` scheduling (and `--uninstall`) · `extract.py` filtering · `tracker.py` concept memory (`concepts.json`) · `prompt.md` report spec · `render.py` PDF layout · `slack.py` + `setup_slack.py` delivery · `work/` intermediate files · `logs/` run logs

## Uninstall
`python3 install.py --uninstall` (Windows: `py install.py --uninstall`), then delete the folder.
