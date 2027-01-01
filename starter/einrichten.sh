#!/bin/bash
# Richtet die Python-Umgebung für ApartmentHunter ein. Kann beliebig oft laufen.
set -e
cd "$(dirname "$0")/.."
if ! .venv/bin/python -c "" 2>/dev/null; then
  # Auch eine defekte Umgebung (z. B. nach einem Python-Update) wird neu angelegt.
  python3 -m venv --clear .venv
fi
.venv/bin/python -m pip install --quiet --disable-pip-version-check -r requirements.txt
.venv/bin/python -m playwright install chromium
echo "Fertig eingerichtet. Schreibtisch-App bauen mit: starter/baue_app.sh"
