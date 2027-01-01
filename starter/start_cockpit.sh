#!/bin/bash
# Startet das ApartmentHunter-Cockpit (falls nicht schon aktiv) und öffnet es im Browser.
# Meldungen gehen nach stderr: Die Schreibtisch-App zeigt sie als Dialog.
cd "$(dirname "$0")/.." || exit 1
URL="http://127.0.0.1:${APARTMENTHUNTER_PORT:-8766}"
antwortet() { /usr/bin/curl -s -o /dev/null --max-time 1 "$URL/api/status"; }

if ! antwortet; then
  PY=".venv/bin/python"
  if ! "$PY" -c "" 2>/dev/null; then
    echo "Die Python-Umgebung fehlt. Bitte zuerst starter/einrichten.sh ausführen." >&2
    exit 1
  fi
  mkdir -p data
  LANG=de_DE.UTF-8 nohup "$PY" cockpit.py --kein-browser > data/cockpit.log 2>&1 &
  COCKPIT=$!
  for _ in $(seq 1 25); do
    antwortet && break
    kill -0 "$COCKPIT" 2>/dev/null || break  # abgestürzt: nicht weiter warten
    sleep 0.3
  done
  if ! antwortet; then
    echo "Das Cockpit ist nicht gestartet. Einzelheiten stehen in data/cockpit.log." >&2
    exit 1
  fi
fi
open "$URL"
