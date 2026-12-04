#!/usr/bin/env python3
"""Step 3: turn the day's JSON summary into a formatted PDF (via headless Chrome).

Usage: render.py YYYY-MM-DD SUMMARY.json OUT.pdf
"""
import html, json, os, platform, re, shutil, subprocess, sys, tempfile
from datetime import date, timedelta
from pathlib import Path

END = int(os.environ.get("DAY_END_HOUR", "22"))


def find_browser():
    """Any Chromium-based browser can print HTML to PDF headlessly (Chrome, Edge, Chromium, Brave)."""
    if os.environ.get("BROWSER_BIN"):
        return os.environ["BROWSER_BIN"]
    system = platform.system()
    if system == "Darwin":
        cands = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                 "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
                 "/Applications/Chromium.app/Contents/MacOS/Chromium",
                 "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"]
    elif system == "Windows":
        roots = [os.environ.get(k, "") for k in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")]
        cands = [os.path.join(r, *p) for r in roots if r for p in (
            ("Google", "Chrome", "Application", "chrome.exe"),
            ("Microsoft", "Edge", "Application", "msedge.exe"),
            ("BraveSoftware", "Brave-Browser", "Application", "brave.exe"))]
    else:
        cands = [shutil.which(n) or "" for n in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge", "brave-browser")]
    for c in cands:
        if c and os.path.exists(c):
            return c
    return None
STATUS = {"done": ("Done", "s-done"), "partial": ("Partial", "s-partial"), "open": ("Open", "s-open")}

CSS = """
@page { size: A4; margin: 18mm 16mm 18mm 16mm; }
* { box-sizing: border-box; }
body { font-family: -apple-system, "Helvetica Neue", Arial, sans-serif; color: #1d1d1f; font-size: 10.5pt; line-height: 1.55; margin: 0; background: #fff; }
header { border-bottom: 2px solid #1d1d1f; padding-bottom: 10px; margin-bottom: 18px; }
.date { font-size: 9pt; letter-spacing: .08em; text-transform: uppercase; color: #6e6e73; }
h1 { font-size: 20pt; line-height: 1.2; margin: 4px 0 8px; }
.summary { font-size: 11pt; color: #3a3a3c; margin: 0; }
.meta { margin-top: 8px; font-size: 8.5pt; color: #6e6e73; }
h2 { font-size: 12.5pt; margin: 22px 0 8px; padding: 4px 10px; border-left: 4px solid var(--c); background: var(--bg); break-after: avoid; }
section { break-inside: auto; }
.card { border: 1px solid #e5e5ea; border-radius: 6px; padding: 10px 12px; margin: 0 0 10px; break-inside: avoid; }
.card h3 { font-size: 11pt; margin: 0 0 6px; }
ul { margin: 4px 0; padding-left: 18px; } li { margin: 2px 0; }
.label { font-size: 8pt; text-transform: uppercase; letter-spacing: .06em; color: #6e6e73; margin-top: 6px; }
.tag { display: inline-block; font-size: 7.5pt; font-weight: 600; padding: 1px 7px; border-radius: 10px; margin-right: 6px; vertical-align: 1px; }
.s-done { background: #e3f4e8; color: #1e6b34; } .s-partial { background: #fff3d6; color: #8a5a00; } .s-open { background: #fde4e4; color: #9b1c1c; }
.s-new { background: #eef3fc; color: #2a56b0; } .s-revisit { background: #f3eefc; color: #5b34a8; }
.term .tag { margin-left: 6px; vertical-align: 2px; }
.outcomes { list-style: none; padding-left: 0; } .outcomes li { display: flex; align-items: baseline; } .outcomes .tag { flex-shrink: 0; }
.term { font-weight: 700; } .ex { color: #6e6e73; font-size: 9.5pt; margin-top: 3px; }
table { width: 100%; border-collapse: collapse; font-size: 9.5pt; }
th { text-align: left; font-size: 8pt; text-transform: uppercase; letter-spacing: .05em; color: #6e6e73; border-bottom: 1px solid #d1d1d6; padding: 5px 6px; }
td { border-bottom: 1px solid #ececf0; padding: 6px; vertical-align: top; } tr { break-inside: avoid; }
.hook { font-weight: 700; font-size: 11pt; } .src { font-size: 8.5pt; color: #6e6e73; margin-top: 4px; }
.qa { break-before: page; }
.q { font-weight: 600; margin-top: 12px; } .a { color: #3a3a3c; margin: 3px 0 0 14px; } .a .k { font-size: 8pt; text-transform: uppercase; letter-spacing: .05em; color: #6e6e73; margin-right: 6px; }
code { font-family: "SF Mono", Menlo, monospace; font-size: 8.8pt; background: #f3f3f5; padding: 1px 4px; border-radius: 3px; }
code.cmd { display: block; white-space: pre-wrap; word-break: break-all; background: none; padding: 0; }
pre { font-family: "SF Mono", Menlo, monospace; font-size: 8.5pt; line-height: 1.45; background: #f6f6f8; border: 1px solid #e5e5ea; border-radius: 5px; padding: 8px 10px; margin: 6px 0; white-space: pre-wrap; word-break: break-word; }
.row { display: flex; gap: 10px; margin-top: 4px; } .row .k { flex: 0 0 92px; font-size: 8pt; text-transform: uppercase; letter-spacing: .05em; color: #6e6e73; padding-top: 2px; } .row .v { flex: 1; }
.related { margin-top: 6px; font-size: 9pt; color: #6e6e73; }
.srcts { font-family: "SF Mono", Menlo, monospace; font-size: 7.5pt; color: #8e8e93; white-space: nowrap; margin-left: 6px; }
.deep { border: 1px solid #e5e5ea; border-radius: 6px; padding: 12px 16px; } .deep h3 { font-size: 12pt; margin: 0 0 6px; } .deep p { margin: 0 0 9px; }
.blue { --c:#3b6fd8; --bg:#eef3fc; } .violet { --c:#7a4fd0; --bg:#f3eefc; } .green { --c:#2f8f55; --bg:#ecf7f0; }
.amber { --c:#c98a12; --bg:#fdf6e7; } .red { --c:#c94a4a; --bg:#fcefef; } .teal { --c:#1d8a8a; --bg:#e9f6f6; } .gray { --c:#6e6e73; --bg:#f3f3f5; }
"""


def e(s):
    return html.escape(str(s or ""))


def rich(s):
    """Escape, then turn `backticks` into inline code."""
    return re.sub(r"`([^`\n]+)`", r"<code>\1</code>", e(s))


def src(item):
    """Transcript timestamp(s) an item came from, shown so it can be checked against work/<day>.txt."""
    s = item.get("source") if isinstance(item, dict) else ""
    return f'<span class="srcts">⟶ {e(s)}</span>' if s else ""


def txt(item):
    """learnings/gotchas: new format is {text, source}; older reports are plain strings."""
    return item.get("text", "") if isinstance(item, dict) else item


def field(label, value):
    return f'<div class="row"><span class="k">{label}</span><span class="v">{rich(value)}</span></div>' if value else ""


def concept_card(c):
    if "explanation" in c:  # older, shallow format
        return (f'<div class="card"><div class="term">{e(c.get("term"))}</div><div>{rich(c.get("explanation"))}</div>'
                f'<div class="ex">Today: {rich(c.get("example"))}</div></div>')
    code = f'<pre>{e(c["code"].strip())}</pre>' if (c.get("code") or "").strip() else ""
    related = (f'<div class="related">Related: ' + " · ".join(e(r) for r in c["related"]) + "</div>") if c.get("related") else ""
    badge = ""
    if c.get("revisit"):
        seen = c.get("first_seen") or ""
        try:
            seen = f" · first seen {date.fromisoformat(seen).day} {date.fromisoformat(seen):%b}"
        except ValueError:
            seen = ""
        badge = f' <span class="tag s-revisit">Revisited{seen}</span>'
    else:
        badge = ' <span class="tag s-new">New</span>'
    return (f'<div class="card"><div class="term">{e(c.get("term"))}{badge}{src(c)}</div>'
            + field("Definition", c.get("what")) + field("What's new", c.get("new_angle"))
            + field("Mechanism", c.get("how_it_works"))
            + field("Why it matters", c.get("why_it_matters")) + field("Applied", c.get("in_my_work"))
            + code + field("Pitfall", c.get("pitfall")) + related + "</div>")


def section(title, color, body, extra=""):
    return f'<section class="{color} {extra}"><h2>{e(title)}</h2>{body}</section>' if body else ""


def build(day: date, d: dict, sessions: str) -> str:
    projects = "".join(
        f'<div class="card"><h3>{e(p.get("name"))}</h3>'
        + ("<ul>" + "".join(f"<li>{rich(w)}</li>" for w in p.get("work", [])) + "</ul>" if p.get("work") else "")
        + ('<div class="label">Outcomes</div><ul class="outcomes">' + "".join(
            f'<li><span class="tag {STATUS.get(o.get("status"), STATUS["open"])[1]}">{STATUS.get(o.get("status"), STATUS["open"])[0]}</span>{rich(o.get("text"))}</li>'
            for o in p.get("outcomes", [])) + "</ul>" if p.get("outcomes") else "")
        + "</div>" for p in d.get("projects", []))
    concepts = "".join(concept_card(c) for c in d.get("concepts", []))
    dd = d.get("deep_dive") or {}
    deep = (f'<div class="deep"><h3>{e(dd.get("title"))}{src(dd)}</h3>' + "".join(
        f"<p>{rich(p)}</p>" for p in str(dd.get("body", "")).split("\n\n") if p.strip()) + "</div>") if dd.get("body") else ""
    commands = ("<table><tr><th style='width:38%'>Command</th><th>What it does</th><th style='width:26%'>When to use</th></tr>" + "".join(
        f'<tr><td><code class="cmd">{e(c.get("command"))}</code></td><td>{rich(c.get("what_it_does"))}</td><td>{rich(c.get("when_to_use"))}</td></tr>'
        for c in d.get("commands", [])) + "</table>") if d.get("commands") else ""
    bullets = lambda xs: "<ul>" + "".join(f"<li>{rich(txt(x))}{src(x)}</li>" for x in xs) + "</ul>" if xs else ""
    alts = ("<table><tr><th>Decision</th><th>Options considered</th><th>Chosen</th><th>Rationale</th></tr>" + "".join(
        f'<tr><td>{e(a.get("problem"))}</td><td>{e(a.get("tried"))}</td><td>{e(a.get("chosen"))}</td><td>{e(a.get("why"))}{src(a)}</td></tr>'
        for a in d.get("alternatives", [])) + "</table>") if d.get("alternatives") else ""
    linkedin = "".join(
        f'<div class="card"><div class="hook">“{e(l.get("hook"))}”</div><div>{e(l.get("angle"))}</div>'
        f'<div class="src">From: {e(l.get("source"))}</div></div>' for l in d.get("linkedin", []))
    qa = "".join(f'<div class="q">{i}. {rich(q.get("q"))}</div><div class="a"><span class="k">Answer</span> {rich(q.get("a"))}</div>'
                 for i, q in enumerate(d.get("questions", []), 1))

    return f"""<!doctype html><html><head><meta charset="utf-8"><title>Daily Engineering Report · {day.day} {day:%b %Y}</title><style>{CSS}</style></head><body>
<header><div class="date">Daily Engineering Report · {day:%A}, {day.day} {day:%B %Y}</div><h1>{e(d.get("headline"))}</h1>
<p class="summary">{e(d.get("summary"))}</p><div class="meta">{(day - timedelta(days=1)).day} {(day - timedelta(days=1)):%b} {END:02d}:00 → {day.day} {day:%b} {END:02d}:00 · {e(sessions)} session(s) · Claude Code</div></header>
{section("Work & Outcomes", "blue", projects)}
{section("Technical Deep Dive", "violet", deep)}
{section("Concepts", "violet", concepts)}
{section("Commands & Tooling", "gray", commands)}
{section("Key Takeaways", "green", bullets(d.get("learnings", [])))}
{section("Pitfalls Encountered", "red", bullets(d.get("gotchas", [])))}
{section("Decisions & Trade-offs", "teal", alts)}
{section("Content Ideas", "amber", linkedin)}
{section("Scenario Questions", "gray", qa, "qa")}
</body></html>"""


def main(day_str, json_path, out_pdf, sessions="?"):
    day = date.fromisoformat(day_str)
    data = json.loads(Path(json_path).read_text(encoding="utf-8"))
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as f:
        f.write(build(day, data, sessions))
    Path(out_pdf).parent.mkdir(parents=True, exist_ok=True)
    browser = find_browser()
    if not browser:
        sys.exit("No Chrome / Edge / Chromium found (set BROWSER_BIN in config.env)")
    subprocess.run([browser, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={Path(out_pdf).resolve()}", Path(f.name).as_uri()], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
    Path(f.name).unlink()


if __name__ == "__main__":
    main(*sys.argv[1:])
