#!/bin/bash
# Schaltet die tägliche Suche ein oder aus. Den Zeitplan führt launchd aus, der Zeitplaner von macOS.
# Aufruf: starter/automatik.sh an [HH:MM] | aus | status
# Für Tests: LAUNCH_ORDNER legt den Zielordner fest, TROCKEN=1 meldet nichts bei launchd an.
set -u
PROJEKT="$(cd "$(dirname "$0")/.." && pwd)"
NAME="de.apartmenthunter.suche"
ORDNER="${LAUNCH_ORDNER:-$HOME/Library/LaunchAgents}"
DATEI="$ORDNER/$NAME.plist"
DOMAIN="gui/$(id -u)"

hilfe() { echo "Aufruf: starter/automatik.sh an [HH:MM] | aus | status" >&2; exit 2; }
abmelden() {
  [ "${TROCKEN:-}" = 1 ] && return
  launchctl bootout "$DOMAIN/$NAME" 2>/dev/null
  # Das Abmelden braucht einen Moment, ein sofortiges Anmelden schlüge fehl.
  for _ in $(seq 1 20); do
    launchctl print "$DOMAIN/$NAME" >/dev/null 2>&1 || return
    sleep 0.25
  done
}

case "${1:-}" in
  an)
    ZEIT="${2:-08:00}"
    [[ "$ZEIT" =~ ^([01]?[0-9]|2[0-3]):[0-5][0-9]$ ]] || hilfe
    PY="$PROJEKT/.venv/bin/python"
    if ! "$PY" -c "" 2>/dev/null; then
      echo "Die Python-Umgebung fehlt. Bitte zuerst starter/einrichten.sh ausführen." >&2
      exit 1
    fi
    mkdir -p "$ORDNER" "$PROJEKT/data"
    abmelden
    "$PY" - "$PROJEKT" "$NAME" "$ZEIT" "$DATEI" <<'PYTHON' || exit 1
import plistlib
import sys

projekt, name, zeit, datei = sys.argv[1:]
stunde, minute = map(int, zeit.split(":"))
protokoll = f"{projekt}/data/automatik.log"
with open(datei, "wb") as f:
    plistlib.dump({
        "Label": name,
        "ProgramArguments": [f"{projekt}/.venv/bin/python", f"{projekt}/run.py", "--automatisch"],
        "WorkingDirectory": projekt,
        "StartCalendarInterval": {"Hour": stunde, "Minute": minute},
        "EnvironmentVariables": {"LANG": "de_DE.UTF-8", "PYTHONUNBUFFERED": "1"},
        "StandardOutPath": protokoll,
        "StandardErrorPath": protokoll,
    }, f)
PYTHON
    if [ "${TROCKEN:-}" != 1 ] && ! launchctl bootstrap "$DOMAIN" "$DATEI"; then
      rm -f "$DATEI"
      echo "macOS hat den Zeitplan nicht angenommen. Bitte noch einmal versuchen." >&2
      exit 1
    fi
    bash "$0" status
    ;;
  aus)
    abmelden
    rm -f "$DATEI"
    echo "Automatische Suche: aus"
    ;;
  status)
    if [ -f "$DATEI" ]; then
      printf 'Automatische Suche: täglich %02d:%02d\n' \
        "$(plutil -extract StartCalendarInterval.Hour raw "$DATEI")" \
        "$(plutil -extract StartCalendarInterval.Minute raw "$DATEI")"
    else
      echo "Automatische Suche: aus"
    fi
    ;;
  *) hilfe ;;
esac
