#!/bin/bash
# Startet das ApartmentHunter-Cockpit (falls nicht schon aktiv) und öffnet es im Browser.
cd "$(dirname "$0")/.." || exit 1
URL="http://127.0.0.1:8766"
if ! /usr/bin/curl -s -o /dev/null --max-time 1 "$URL/api/status"; then
  mkdir -p data
  PY=".venv/bin/python"
  [ -x "$PY" ] || PY="venv/bin/python"
  # Ohne venv: System-Python. Einrichten mit: python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
  [ -x "$PY" ] || PY="$(command -v python3)"
  LANG=de_DE.UTF-8 nohup "$PY" cockpit.py --kein-browser > data/cockpit.log 2>&1 &
  for i in $(seq 1 25); do
    /usr/bin/curl -s -o /dev/null --max-time 1 "$URL/api/status" && break
    sleep 0.3
  done
fi
open "$URL"
