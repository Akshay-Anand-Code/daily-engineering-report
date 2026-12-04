# Daily Engineering Report

A local agent that reads your Claude Code sessions every night and turns the day into a technical report (PDF), built for learning rather than status updates:

- **Work & Outcomes** what you built and where it ended up
- **Technical Deep Dive** the most valuable idea of the day, explained from first principles
- **Concepts** definition, mechanism, why it matters, how it showed up in your work, pitfalls. A tracker across days marks repeats as *Revisited* and adds a new angle instead of re-teaching
- **Commands & Tooling**, **Key Takeaways**, **Pitfalls Encountered**, **Decisions & Trade-offs**
- **Content Ideas** LinkedIn post ideas drawn from real work
- **Scenario Questions** realistic engineering situations to test yourself on

Every concept, takeaway and decision carries a source timestamp (e.g. `⟶ Thu 15:49`) pointing to the moment in the session it came from, so any card can be checked against exactly what the model read.

Everything runs on your own machine. Summarisation uses your existing Claude Code login (`claude -p`), so there is no API key and no server. Reports land in `Desktop/Engineering Reports/<Month YYYY>/<D Mon>.pdf`, and optionally in your Slack DM.

## Pick a version

| Folder | Use it if | Scheduler |
|---|---|---|
| [`mac/`](mac/) | You're on macOS. This is the original version, in daily use | launchd |
| [`cross-platform/`](cross-platform/) | You're on Windows or Linux (also works on macOS) | Task Scheduler / cron / launchd |

The cross-platform version is newer: tested end to end on macOS, not yet on a real Windows machine. Issues and fixes welcome.

## Quick start

```bash
git clone https://github.com/Akshay-Anand-Code/daily-engineering-report.git ~/daily-engineering-report
cd ~/daily-engineering-report/mac           # or cross-platform
```
Then follow the README in that folder. Requirements: Claude Code (logged in), Python 3.9+ (standard library only) and Chrome or Edge for PDF printing.

Before the first run, edit the "Who they are" paragraph in `prompt.md` to describe your role and level, so the reports pitch at the right depth.

## How it works

```
22:00 every night (catches up on missed days)
  extract   pull the day's messages, commands, code edits and errors from ~/.claude/projects (secrets redacted)
  tracker   add the list of concepts already learned on earlier days
  claude -p prompt + transcript → structured JSON
  render    JSON → PDF via headless Chrome
  slack     optional: send the PDF to your DM
```

## Privacy

Your transcripts never leave your machine except as input to your own Claude Code call. `config.env`, `concepts.json`, `work/` and `logs/` hold your personal data and are git-ignored. Redaction covers common token formats only; review `extract.py` if your sessions contain other sensitive data.

## License

MIT
