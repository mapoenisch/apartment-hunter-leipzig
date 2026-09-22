# Apartment Hunter Leipzig

Automatisierte Wohnungssuche in und um Leipzig. Siehe
[docs/superpowers/specs/2026-09-22-apartment-hunter-design.md](docs/superpowers/specs/2026-09-22-apartment-hunter-design.md)
für die vollständige Architektur-Entscheidung.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Suchlauf starten

```bash
python run.py
```

Ergebnis: `dashboard/index.html` (im Browser öffnen), plus Terminal-Zusammenfassung
der neuen Treffer und etwaiger Fehler pro Quelle.

## Tests ausführen

```bash
python -m pytest
cd wohnung-scoring-engine && python -m pytest
```

## Aktueller Stand (Plan 1 von 3 – MVP)

- ✅ Quelle: VLW eG (Genossenschaft)
- ⏳ Plan 2: weitere Genossenschaften, ImmoScout24, Immowelt, WG-Gesucht, Kleinanzeigen (E-Mail)
- ⏳ Plan 3: Follow-up-Tracking (`track.py`) + Apple-Calendar-Integration
