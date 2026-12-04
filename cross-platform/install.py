#!/usr/bin/env python3
"""Install the Daily Engineering Report as a daily job for the current user.

  macOS   -> launchd LaunchAgent (runs at DAY_END_HOUR and at login)
  Windows -> Task Scheduler task (runs at DAY_END_HOUR; if the PC was off or asleep, runs as soon as it can)
  Linux   -> crontab (runs at DAY_END_HOUR and after reboot)

Safe to re-run, e.g. after changing DAY_END_HOUR in config.env.
  python3 install.py            (Windows: py install.py)
  python3 install.py --uninstall
"""
import os, platform, re, shutil, subprocess, sys, tempfile
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAME = "EngineeringReport"
MAC_LABEL = "com.user.engineering-report"
CRON_TAG = "# engineering-report"
SYSTEM = platform.system()


def fail(msg):
    sys.exit(f"✗ {msg}")


def ok(msg):
    print(f"✓ {msg}")


def find_claude():
    c = shutil.which("claude")
    for p in (Path.home() / ".local" / "bin" / "claude", Path.home() / ".local" / "bin" / "claude.exe"):
        if not c and p.exists():
            c = str(p)
    return c


def desktop():
    for p in (Path.home() / "Desktop", Path.home() / "OneDrive" / "Desktop"):
        if p.is_dir():
            return p
    return Path.home()


def write_config(claude):
    f = HERE / "config.env"
    if f.exists():
        ok("config.env already exists, keeping it")
        return
    f.write_text(f"""# Daily Engineering Report settings. Re-run install.py after changing DAY_END_HOUR.
START_DATE={date.today()}
DAY_END_HOUR=22
OUT_ROOT={desktop() / 'Engineering Reports'}
MODEL=sonnet
CLAUDE_BIN={claude}
SLACK_ENV={Path.home() / '.config' / 'engineering-report' / 'slack.env'}
# BROWSER_BIN=   optional: full path to Chrome / Edge / Chromium if it isn't found automatically
""", encoding="utf-8")
    ok(f"wrote config.env (START_DATE={date.today()})")


def day_end_hour():
    m = re.search(r"^DAY_END_HOUR=(\d+)", (HERE / "config.env").read_text(encoding="utf-8"), re.M)
    return int(m.group(1)) if m else 22


# ---------- macOS: launchd ----------
def mac_plist():
    return Path.home() / "Library" / "LaunchAgents" / f"{MAC_LABEL}.plist"


def mac_install(hour, claude):
    plist = mac_plist()
    plist.parent.mkdir(parents=True, exist_ok=True)
    path = ":".join(dict.fromkeys([os.path.dirname(claude), os.path.dirname(sys.executable),
                                   "/usr/local/bin", "/opt/homebrew/bin", "/usr/bin", "/bin", "/usr/sbin", "/sbin"]))
    plist.write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>{MAC_LABEL}</string>
  <key>ProgramArguments</key><array><string>{sys.executable}</string><string>{HERE / 'run.py'}</string></array>
  <key>StartCalendarInterval</key><dict><key>Hour</key><integer>{hour}</integer><key>Minute</key><integer>0</integer></dict>
  <key>RunAtLoad</key><true/>
  <key>EnvironmentVariables</key><dict>
    <key>PATH</key><string>{path}</string>
    <key>HOME</key><string>{Path.home()}</string>
  </dict>
  <key>StandardOutPath</key><string>{HERE / 'logs' / 'launchd.log'}</string>
  <key>StandardErrorPath</key><string>{HERE / 'logs' / 'launchd.log'}</string>
</dict></plist>
""", encoding="utf-8")
    uid = os.getuid()
    subprocess.run(["launchctl", "bootout", f"gui/{uid}/{MAC_LABEL}"], capture_output=True)
    subprocess.run(["launchctl", "bootstrap", f"gui/{uid}", str(plist)], check=True)
    ok(f"launchd job installed: daily at {hour}:00 and at login (catches up missed days)")


def mac_uninstall():
    subprocess.run(["launchctl", "bootout", f"gui/{os.getuid()}/{MAC_LABEL}"], capture_output=True)
    mac_plist().unlink(missing_ok=True)
    ok("launchd job removed")


# ---------- Windows: Task Scheduler ----------
def win_install(hour):
    pyw = Path(sys.executable).with_name("pythonw.exe")  # no console window
    exe = pyw if pyw.exists() else Path(sys.executable)
    xml = f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo><Description>Daily Engineering Report</Description></RegistrationInfo>
  <Triggers>
    <CalendarTrigger>
      <StartBoundary>{date.today()}T{hour:02d}:00:00</StartBoundary>
      <ScheduleByDay><DaysInterval>1</DaysInterval></ScheduleByDay>
    </CalendarTrigger>
  </Triggers>
  <Principals><Principal id="Author"><LogonType>InteractiveToken</LogonType><RunLevel>LeastPrivilege</RunLevel></Principal></Principals>
  <Settings>
    <StartWhenAvailable>true</StartWhenAvailable>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <ExecutionTimeLimit>PT6H</ExecutionTimeLimit>
  </Settings>
  <Actions Context="Author">
    <Exec><Command>{exe}</Command><Arguments>"{HERE / 'run.py'}"</Arguments><WorkingDirectory>{HERE}</WorkingDirectory></Exec>
  </Actions>
</Task>
"""
    with tempfile.NamedTemporaryFile("w", suffix=".xml", delete=False, encoding="utf-16") as f:
        f.write(xml)
    try:
        r = subprocess.run(["schtasks", "/Create", "/F", "/TN", NAME, "/XML", f.name], capture_output=True, text=True)
    finally:
        os.unlink(f.name)
    if r.returncode != 0:
        fail(f"Task Scheduler refused the task: {r.stderr.strip() or r.stdout.strip()}")
    ok(f"Task Scheduler task '{NAME}' installed: daily at {hour}:00; if the PC was off or asleep it runs as soon as it's back")


def win_uninstall():
    subprocess.run(["schtasks", "/Delete", "/F", "/TN", NAME], capture_output=True)
    ok(f"Task Scheduler task '{NAME}' removed")


# ---------- Linux: cron ----------
def cron_lines():
    r = subprocess.run(["crontab", "-l"], capture_output=True, text=True)
    return [l for l in (r.stdout.splitlines() if r.returncode == 0 else []) if CRON_TAG not in l]


def cron_write(lines):
    subprocess.run(["crontab", "-"], input="\n".join(lines) + "\n", text=True, check=True)


def linux_install(hour):
    if not shutil.which("crontab"):
        fail("crontab not found. Install cron, or schedule `python3 run.py` daily yourself (e.g. a systemd user timer).")
    cmd = f'cd "{HERE}" && "{sys.executable}" run.py >> logs/cron.log 2>&1'
    cron_write(cron_lines() + [f"0 {hour} * * * {cmd} {CRON_TAG}", f"@reboot sleep 120 && {cmd} {CRON_TAG}"])
    ok(f"cron job installed: daily at {hour}:00 and after reboot (catches up missed days)")


def linux_uninstall():
    if shutil.which("crontab"):
        cron_write(cron_lines())
    ok("cron job removed")


def main():
    if "--uninstall" in sys.argv:
        {"Darwin": mac_uninstall, "Windows": win_uninstall}.get(SYSTEM, linux_uninstall)()
        print("  Your reports, work/ and concepts.json are untouched. Delete the folder to remove everything.")
        return
    if sys.version_info < (3, 9):
        fail("Python 3.9+ required.")
    claude = find_claude()
    if not claude:
        fail("Claude Code CLI not found. Install it and log in first: https://docs.claude.com/en/docs/claude-code")
    sys.path.insert(0, str(HERE))
    from render import find_browser
    if not find_browser():
        fail("No Chrome, Edge or Chromium found (used to print the PDF). Install one, or set BROWSER_BIN in config.env.")
    (HERE / "work").mkdir(exist_ok=True)
    (HERE / "logs").mkdir(exist_ok=True)
    write_config(claude)
    hour = day_end_hour()
    {"Darwin": lambda: mac_install(hour, claude), "Windows": lambda: win_install(hour)}.get(SYSTEM, lambda: linux_install(hour))()
    run = "py run.py" if SYSTEM == "Windows" else "python3 run.py"
    print(f"  reports: {desktop() / 'Engineering Reports'} (change OUT_ROOT in config.env)")
    print(f"  logs:    {HERE / 'logs' / 'run.log'}")
    print(f"  build today's report now: {run} {date.today()}")


if __name__ == "__main__":
    main()
