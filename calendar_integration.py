import subprocess
from datetime import datetime, timedelta

DEFAULT_CALENDAR_NAME = "Wohnungssuche"
DEFAULT_DURATION_MINUTES = 60


def _escape_applescript_string(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def _as_applescript_date(dt: datetime) -> str:
    return dt.strftime("%m/%d/%Y %I:%M:%S %p")


def build_applescript(
    title: str,
    start: datetime,
    end: datetime,
    location: str = "",
    notes: str = "",
    calendar_name: str = DEFAULT_CALENDAR_NAME,
) -> str:
    title_e = _escape_applescript_string(title)
    location_e = _escape_applescript_string(location)
    notes_e = _escape_applescript_string(notes)
    calendar_e = _escape_applescript_string(calendar_name)
    start_e = _as_applescript_date(start)
    end_e = _as_applescript_date(end)

    return f'''
tell application "Calendar"
    if not (exists calendar "{calendar_e}") then
        make new calendar with properties {{name:"{calendar_e}"}}
    end if
    tell calendar "{calendar_e}"
        make new event with properties {{summary:"{title_e}", start date:date "{start_e}", end date:date "{end_e}", location:"{location_e}", description:"{notes_e}"}}
    end tell
end tell
'''


def create_event(
    title: str,
    start: datetime,
    location: str = "",
    notes: str = "",
    calendar_name: str = DEFAULT_CALENDAR_NAME,
    duration_minutes: int = DEFAULT_DURATION_MINUTES,
    runner=subprocess.run,
) -> None:
    end = start + timedelta(minutes=duration_minutes)
    script = build_applescript(title, start, end, location, notes, calendar_name)
    result = runner(["osascript", "-e", script], capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"AppleScript-Fehler beim Anlegen des Kalendertermins: {result.stderr}")
