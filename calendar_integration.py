import subprocess
from datetime import datetime, timedelta

DEFAULT_CALENDAR_NAME = "Wohnungssuche"
DEFAULT_DURATION_MINUTES = 60


def _escape_applescript_string(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def _applescript_set_date_statements(var_name: str, dt: datetime) -> str:
    """Baut AppleScript-Statements, die ein Datum locale-unabhängig über
    Feldzuweisungen setzen (statt einen Datums-String zu parsen, dessen
    Interpretation von der System-Locale abhängt, z.B. MM/DD vs. DD/MM)."""
    seconds_since_midnight = dt.hour * 3600 + dt.minute * 60 + dt.second
    return (
        f"set {var_name} to current date\n"
        f"set day of {var_name} to 1\n"
        f"set year of {var_name} to {dt.year}\n"
        f"set month of {var_name} to {dt.month}\n"
        f"set day of {var_name} to {dt.day}\n"
        f"set time of {var_name} to {seconds_since_midnight}\n"
    )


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
    start_stmts = _applescript_set_date_statements("startDate", start)
    end_stmts = _applescript_set_date_statements("endDate", end)

    return f'''
{start_stmts}
{end_stmts}
tell application "Calendar"
    if not (exists calendar "{calendar_e}") then
        make new calendar with properties {{name:"{calendar_e}"}}
    end if
    tell calendar "{calendar_e}"
        make new event with properties {{summary:"{title_e}", start date:startDate, end date:endDate, location:"{location_e}", description:"{notes_e}"}}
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
