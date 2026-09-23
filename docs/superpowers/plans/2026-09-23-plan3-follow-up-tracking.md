# Follow-up-Tracking (`track.py` + Apple-Calendar-Integration) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Einen CLI-Befehl `track.py` bauen, mit dem Marc den Bewerbungsstatus eines Inserats setzt und bei Terminvereinbarung automatisch einen Termin in Apple Calendar (iCloud) anlegt.

**Architecture:** Zwei neue, unabhängig testbare Module (`calendar_integration.py` für die AppleScript-Kalenderintegration, `track.py` für Statuslogik + CLI) plus zwei neue Helper-Funktionen in der bestehenden `storage/db.py`. Kein neuer Server, kein Scheduler — reiner manueller CLI-Aufruf, analog zu `run.py`.

**Tech Stack:** Python 3 Standardbibliothek (`argparse`, `subprocess`, `sqlite3`, `datetime`), `osascript` (macOS AppleScript-Interpreter) für die Calendar-App-Steuerung. Kein zusätzliches PyPI-Paket nötig.

**Spec:** [docs/superpowers/specs/2026-09-22-apartment-hunter-design.md](../specs/2026-09-22-apartment-hunter-design.md), Abschnitt 4.5 „Trigger & Follow-up-Tracking“.

## Global Constraints

- CLI-Signatur exakt laut Spec: `python track.py <listing_id> <status> [--termin "DD.MM.YYYY HH:MM"]`
- Kalenderintegration: Apple Calendar (iCloud), ausschließlich lokal über AppleScript (`calendar_integration.py`) — kein Cloud-Login, kein OAuth.
- Kein Webserver, kein Klick-Interface (§2 der Spec).
- Termin wird nur bei Status `besichtigung` angelegt, und nur wenn `--termin` übergeben wurde.
- Statuswerte lt. Spec (Beispiele in §4.5): `beworben`, `besichtigung`, `abgesagt`, `zugesagt`. Die vom Scoring automatisch vergebenen Status `neu`/`aussortiert` sind über `track.py` nicht manuell setzbar (die verwaltet ausschließlich `run.py`).
- Testkonvention dieses Projekts (siehe `tests/test_db.py`, `tests/test_run.py`): pytest, deutsche Testnamen, `tmp_path`-Fixtures für DB-Isolation, keine echten Netzwerk- oder Systemaufrufe in Tests — externe Aufrufe (hier: `osascript`) werden per Dependency Injection durch einen Fake ersetzt.
- Event-Dauer: Die Spec macht keine Vorgabe. Standard 60 Minuten, über einen Parameter änderbar (Annahme, dokumentiert im Code).

---

## File Structure

```
storage/db.py                        — MODIFY: get_listing_by_id(), set_listing_status() ergänzen
calendar_integration.py              — NEU: AppleScript-Terminerstellung in Apple Calendar (iCloud)
track.py                             — NEU: track_listing() Kernlogik + CLI-Einstiegspunkt
tests/test_db.py                     — MODIFY: Tests für die zwei neuen DB-Funktionen
tests/test_calendar_integration.py   — NEU: Tests für AppleScript-Bau + create_event()
tests/test_track.py                  — NEU: Tests für track_listing() und main()
README.md                            — MODIFY: Setup-Hinweis Kalenderzugriff, track.py-Nutzung, Statuscheckliste
```

---

### Task 1: DB-Helper für Einzel-Listing-Zugriff und Status-Update

**Files:**
- Modify: `storage/db.py`
- Test: `tests/test_db.py`

**Interfaces:**
- Produces: `get_listing_by_id(conn: sqlite3.Connection, listing_id: int) -> sqlite3.Row | None`
- Produces: `set_listing_status(conn: sqlite3.Connection, listing_id: int, status: str) -> bool` (True = Zeile aktualisiert, False = keine Zeile mit dieser id gefunden)

- [ ] **Step 1: Failing Tests schreiben**

An das Ende von `tests/test_db.py` anhängen:

```python
from storage.db import get_listing_by_id, set_listing_status


def test_get_listing_by_id_findet_vorhandenes_listing(tmp_path):
    db_path = tmp_path / "test.db"
    with get_connection(db_path) as conn:
        upsert_listing(conn, _sample_listing(external_id="1"))
        inserted = conn.execute("SELECT id FROM listings").fetchone()

    with get_connection(db_path) as conn:
        row = get_listing_by_id(conn, inserted["id"])

    assert row is not None
    assert row["external_id"] == "1"


def test_get_listing_by_id_liefert_none_bei_unbekannter_id(tmp_path):
    db_path = tmp_path / "test.db"
    with get_connection(db_path) as conn:
        row = get_listing_by_id(conn, 999)

    assert row is None


def test_set_listing_status_aktualisiert_status(tmp_path):
    db_path = tmp_path / "test.db"
    with get_connection(db_path) as conn:
        upsert_listing(conn, _sample_listing(external_id="1"))
        listing_id = conn.execute("SELECT id FROM listings").fetchone()["id"]

    with get_connection(db_path) as conn:
        aktualisiert = set_listing_status(conn, listing_id, "beworben")

    assert aktualisiert is True
    with get_connection(db_path) as conn:
        row = get_listing_by_id(conn, listing_id)
    assert row["status"] == "beworben"


def test_set_listing_status_liefert_false_bei_unbekannter_id(tmp_path):
    db_path = tmp_path / "test.db"
    with get_connection(db_path) as conn:
        aktualisiert = set_listing_status(conn, 999, "beworben")

    assert aktualisiert is False
```

- [ ] **Step 2: Tests laufen lassen, Fehlschlag verifizieren**

Run: `python -m pytest tests/test_db.py -v`
Expected: FAIL mit `ImportError: cannot import name 'get_listing_by_id'`

- [ ] **Step 3: Implementierung**

An das Ende von `storage/db.py` anhängen:

```python
def get_listing_by_id(conn: sqlite3.Connection, listing_id: int) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM listings WHERE id = ?", (listing_id,)).fetchone()


def set_listing_status(conn: sqlite3.Connection, listing_id: int, status: str) -> bool:
    cursor = conn.execute("UPDATE listings SET status = ? WHERE id = ?", (status, listing_id))
    return cursor.rowcount > 0
```

- [ ] **Step 4: Tests laufen lassen, Erfolg verifizieren**

Run: `python -m pytest tests/test_db.py -v`
Expected: PASS (alle Tests in der Datei)

- [ ] **Step 5: Commit**

```bash
git add storage/db.py tests/test_db.py
git commit -m "feat: DB-Helper für Einzel-Listing-Abfrage und Status-Update"
```

---

### Task 2: Apple-Calendar-Integration über AppleScript

**Files:**
- Create: `calendar_integration.py`
- Test: `tests/test_calendar_integration.py`

**Interfaces:**
- Produces: `build_applescript(title: str, start: datetime, end: datetime, location: str = "", notes: str = "", calendar_name: str = "Wohnungssuche") -> str` (reine Funktion, kein Seiteneffekt — erzeugt nur den AppleScript-Quelltext)
- Produces: `create_event(title: str, start: datetime, location: str = "", notes: str = "", calendar_name: str = "Wohnungssuche", duration_minutes: int = 60, runner=subprocess.run) -> None` (ruft `runner(["osascript", "-e", script], capture_output=True, text=True)` auf; wirft `RuntimeError` bei `returncode != 0`)
- Consumes: nichts aus anderen neuen Modulen dieses Plans.

- [ ] **Step 1: Failing Tests schreiben**

`tests/test_calendar_integration.py` neu anlegen:

```python
from datetime import datetime

from calendar_integration import build_applescript, create_event


class _FakeResult:
    def __init__(self, returncode=0, stderr=""):
        self.returncode = returncode
        self.stderr = stderr


def test_build_applescript_enthaelt_titel_ort_notizen_kalendername():
    script = build_applescript(
        title="Besichtigung: Schöne Wohnung",
        start=datetime(2026, 9, 28, 17, 0),
        end=datetime(2026, 9, 28, 18, 0),
        location="Musterstraße 1, Leipzig",
        notes="https://example.com/inserat/1",
        calendar_name="Wohnungssuche",
    )

    assert "Besichtigung: Schöne Wohnung" in script
    assert "Musterstraße 1, Leipzig" in script
    assert "https://example.com/inserat/1" in script
    assert "Wohnungssuche" in script
    assert "Calendar" in script


def test_build_applescript_escaped_anfuehrungszeichen():
    script = build_applescript(
        title='Wohnung mit "Altbau-Charme"',
        start=datetime(2026, 9, 28, 17, 0),
        end=datetime(2026, 9, 28, 18, 0),
    )

    assert '\\"Altbau-Charme\\"' in script


def test_create_event_ruft_osascript_mit_erwartetem_kommando_auf():
    aufrufe = {}

    def fake_runner(cmd, **kwargs):
        aufrufe["cmd"] = cmd
        return _FakeResult(returncode=0)

    create_event(
        title="Besichtigung: Testwohnung",
        start=datetime(2026, 9, 28, 17, 0),
        location="Teststr. 1",
        notes="https://example.com/1",
        runner=fake_runner,
    )

    assert aufrufe["cmd"][0] == "osascript"
    assert aufrufe["cmd"][1] == "-e"
    assert "Besichtigung: Testwohnung" in aufrufe["cmd"][2]
    assert "Teststr. 1" in aufrufe["cmd"][2]


def test_create_event_wirft_fehler_bei_nichtnull_returncode():
    def fake_runner(cmd, **kwargs):
        return _FakeResult(returncode=1, stderr="Calendar-App nicht erreichbar")

    try:
        create_event(
            title="Besichtigung: Testwohnung",
            start=datetime(2026, 9, 28, 17, 0),
            runner=fake_runner,
        )
        assert False, "erwartete RuntimeError wurde nicht ausgelöst"
    except RuntimeError as exc:
        assert "Calendar-App nicht erreichbar" in str(exc)
```

- [ ] **Step 2: Tests laufen lassen, Fehlschlag verifizieren**

Run: `python -m pytest tests/test_calendar_integration.py -v`
Expected: FAIL mit `ModuleNotFoundError: No module named 'calendar_integration'`

- [ ] **Step 3: Implementierung**

`calendar_integration.py` neu anlegen:

```python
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
```

- [ ] **Step 4: Tests laufen lassen, Erfolg verifizieren**

Run: `python -m pytest tests/test_calendar_integration.py -v`
Expected: PASS (alle 4 Tests)

- [ ] **Step 5: Commit**

```bash
git add calendar_integration.py tests/test_calendar_integration.py
git commit -m "feat: Apple-Calendar-Integration über AppleScript (calendar_integration.py)"
```

---

### Task 3: `track.py` — Kernlogik (`track_listing`) + CLI (`main`)

**Files:**
- Create: `track.py`
- Test: `tests/test_track.py`

**Interfaces:**
- Consumes: `get_connection`, `get_listing_by_id`, `set_listing_status` aus `storage/db.py` (Task 1); `create_event` aus `calendar_integration.py` (Task 2, Signatur: `create_event(title, start, location="", notes="", calendar_name=..., duration_minutes=..., runner=...)`)
- Produces: `track_listing(listing_id: int, status: str, termin: datetime | None = None, db_path: Path | None = None, calendar_creator=create_event) -> dict` — Rückgabe bei Erfolg `{"ok": True, "listing_title": str, "calendar_event_created": bool}`, bei Fehler `{"ok": False, "fehler": str}`
- Produces: `main(argv: list[str] | None = None) -> int` (Exit-Code, 0 = Erfolg)
- Produces: `ALLOWED_STATUS: set[str]` = `{"beworben", "besichtigung", "abgesagt", "zugesagt"}`

#### Teil A: Kernlogik `track_listing`

- [ ] **Step 1: Failing Tests schreiben**

`tests/test_track.py` neu anlegen:

```python
from datetime import datetime

from models import Listing
from storage.db import get_connection, upsert_listing
from track import track_listing


def _sample_listing(external_id="1"):
    return Listing(
        source="vlw_eg",
        external_id=external_id,
        title="Schöne Wohnung",
        address="Musterstraße 1, Leipzig",
        stadtteil="Connewitz",
        kaltmiete=400.0,
        link="https://example.com/inserat/1",
        vermietertyp="genossenschaft",
        gefunden_am=datetime(2026, 9, 22, 10, 0, 0),
    )


def _db_mit_listing(tmp_path, external_id="1"):
    db_path = tmp_path / "test.db"
    with get_connection(db_path) as conn:
        upsert_listing(conn, _sample_listing(external_id=external_id))
        listing_id = conn.execute("SELECT id FROM listings").fetchone()["id"]
    return db_path, listing_id


def test_track_listing_setzt_status_ohne_termin(tmp_path):
    db_path, listing_id = _db_mit_listing(tmp_path)

    ergebnis = track_listing(listing_id, "beworben", db_path=db_path)

    assert ergebnis == {
        "ok": True,
        "listing_title": "Schöne Wohnung",
        "calendar_event_created": False,
    }
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT status FROM listings WHERE id = ?", (listing_id,)).fetchone()
    assert row["status"] == "beworben"


def test_track_listing_unbekannter_status(tmp_path):
    db_path, listing_id = _db_mit_listing(tmp_path)

    ergebnis = track_listing(listing_id, "quatsch-status", db_path=db_path)

    assert ergebnis["ok"] is False
    assert "quatsch-status" in ergebnis["fehler"]


def test_track_listing_unbekannte_listing_id(tmp_path):
    db_path = tmp_path / "test.db"
    with get_connection(db_path):
        pass  # DB anlegen, aber leer lassen

    ergebnis = track_listing(999, "beworben", db_path=db_path)

    assert ergebnis["ok"] is False
    assert "999" in ergebnis["fehler"]


def test_track_listing_termin_ohne_besichtigung_ist_fehler(tmp_path):
    db_path, listing_id = _db_mit_listing(tmp_path)

    ergebnis = track_listing(
        listing_id, "beworben", termin=datetime(2026, 9, 28, 17, 0), db_path=db_path
    )

    assert ergebnis["ok"] is False
    assert "besichtigung" in ergebnis["fehler"]


def test_track_listing_besichtigung_mit_termin_legt_kalendertermin_an(tmp_path):
    db_path, listing_id = _db_mit_listing(tmp_path)
    aufrufe = []

    def fake_calendar_creator(**kwargs):
        aufrufe.append(kwargs)

    ergebnis = track_listing(
        listing_id,
        "besichtigung",
        termin=datetime(2026, 9, 28, 17, 0),
        db_path=db_path,
        calendar_creator=fake_calendar_creator,
    )

    assert ergebnis["ok"] is True
    assert ergebnis["calendar_event_created"] is True
    assert len(aufrufe) == 1
    assert aufrufe[0]["title"] == "Besichtigung: Schöne Wohnung"
    assert aufrufe[0]["start"] == datetime(2026, 9, 28, 17, 0)
    assert aufrufe[0]["location"] == "Musterstraße 1, Leipzig"
    assert aufrufe[0]["notes"] == "https://example.com/inserat/1"


def test_track_listing_besichtigung_ohne_termin_legt_keinen_kalendertermin_an(tmp_path):
    db_path, listing_id = _db_mit_listing(tmp_path)
    aufrufe = []

    def fake_calendar_creator(**kwargs):
        aufrufe.append(kwargs)

    ergebnis = track_listing(
        listing_id, "besichtigung", db_path=db_path, calendar_creator=fake_calendar_creator
    )

    assert ergebnis["ok"] is True
    assert ergebnis["calendar_event_created"] is False
    assert aufrufe == []
```

- [ ] **Step 2: Tests laufen lassen, Fehlschlag verifizieren**

Run: `python -m pytest tests/test_track.py -v`
Expected: FAIL mit `ModuleNotFoundError: No module named 'track'`

- [ ] **Step 3: `track_listing` implementieren**

`track.py` neu anlegen (zunächst nur Kernlogik + Imports, CLI-Teil folgt in Teil B):

```python
import argparse
import sys
from datetime import datetime
from pathlib import Path

from calendar_integration import create_event
from storage.db import get_connection, get_listing_by_id, set_listing_status

ALLOWED_STATUS = {"beworben", "besichtigung", "abgesagt", "zugesagt"}
TERMIN_FORMAT = "%d.%m.%Y %H:%M"


def track_listing(
    listing_id: int,
    status: str,
    termin: datetime | None = None,
    db_path: Path | None = None,
    calendar_creator=create_event,
) -> dict:
    if status not in ALLOWED_STATUS:
        return {
            "ok": False,
            "fehler": f"Unbekannter Status '{status}'. Erlaubt: {', '.join(sorted(ALLOWED_STATUS))}",
        }

    if termin is not None and status != "besichtigung":
        return {
            "ok": False,
            "fehler": "--termin ist nur zusammen mit Status 'besichtigung' erlaubt.",
        }

    connection_kwargs = {"db_path": db_path} if db_path else {}
    with get_connection(**connection_kwargs) as conn:
        listing = get_listing_by_id(conn, listing_id)
        if listing is None:
            return {"ok": False, "fehler": f"Kein Listing mit id={listing_id} gefunden."}

        set_listing_status(conn, listing_id, status)

        calendar_event_created = False
        if status == "besichtigung" and termin is not None:
            calendar_creator(
                title=f"Besichtigung: {listing['title']}",
                start=termin,
                location=listing["address"] or "",
                notes=listing["link"] or "",
            )
            calendar_event_created = True

        listing_title = listing["title"]

    return {
        "ok": True,
        "listing_title": listing_title,
        "calendar_event_created": calendar_event_created,
    }
```

- [ ] **Step 4: Tests laufen lassen, Erfolg verifizieren**

Run: `python -m pytest tests/test_track.py -v`
Expected: PASS (alle 6 bisherigen Tests)

#### Teil B: CLI (`main`)

- [ ] **Step 5: Failing Tests für die CLI schreiben**

An `tests/test_track.py` anhängen:

```python
import track


def test_main_setzt_status_erfolgreich(monkeypatch, capsys):
    def fake_track_listing(listing_id, status, termin=None, **kwargs):
        assert listing_id == 3
        assert status == "beworben"
        assert termin is None
        return {"ok": True, "listing_title": "Schöne Wohnung", "calendar_event_created": False}

    monkeypatch.setattr(track, "track_listing", fake_track_listing)

    exit_code = track.main(["3", "beworben"])

    assert exit_code == 0
    ausgabe = capsys.readouterr().out
    assert "Schöne Wohnung" in ausgabe
    assert "beworben" in ausgabe


def test_main_mit_termin_parst_datum_und_meldet_kalendertermin(monkeypatch, capsys):
    aufrufe = {}

    def fake_track_listing(listing_id, status, termin=None, **kwargs):
        aufrufe["termin"] = termin
        return {"ok": True, "listing_title": "Schöne Wohnung", "calendar_event_created": True}

    monkeypatch.setattr(track, "track_listing", fake_track_listing)

    exit_code = track.main(["3", "besichtigung", "--termin", "28.09.2026 17:00"])

    assert exit_code == 0
    assert aufrufe["termin"] == datetime(2026, 9, 28, 17, 0)
    ausgabe = capsys.readouterr().out
    assert "Apple Calendar" in ausgabe


def test_main_ungueltiges_terminformat_gibt_fehler_und_exitcode_1(capsys):
    exit_code = track.main(["3", "besichtigung", "--termin", "nicht-ein-datum"])

    assert exit_code == 1
    ausgabe = capsys.readouterr().out
    assert "DD.MM.YYYY HH:MM" in ausgabe


def test_main_fehlerhafte_track_listing_gibt_exitcode_1(monkeypatch, capsys):
    def fake_track_listing(listing_id, status, termin=None, **kwargs):
        return {"ok": False, "fehler": "Kein Listing mit id=999 gefunden."}

    monkeypatch.setattr(track, "track_listing", fake_track_listing)

    exit_code = track.main(["999", "beworben"])

    assert exit_code == 1
    ausgabe = capsys.readouterr().out
    assert "999" in ausgabe


def test_main_lehnt_unbekannten_status_ueber_argparse_ab():
    try:
        track.main(["3", "quatsch-status"])
        assert False, "erwartete SystemExit (argparse) wurde nicht ausgelöst"
    except SystemExit as exc:
        assert exc.code == 2
```

- [ ] **Step 6: Tests laufen lassen, Fehlschlag verifizieren**

Run: `python -m pytest tests/test_track.py -v`
Expected: FAIL mit `AttributeError: module 'track' has no attribute 'main'`

- [ ] **Step 7: `_parse_args` und `main` implementieren**

An das Ende von `track.py` anhängen:

```python
def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Setzt den Bewerbungsstatus eines Wohnungs-Inserats und legt bei Bedarf einen Besichtigungstermin im Apple Calendar an."
    )
    parser.add_argument("listing_id", type=int)
    parser.add_argument("status", choices=sorted(ALLOWED_STATUS))
    parser.add_argument("--termin", help='Besichtigungstermin im Format "DD.MM.YYYY HH:MM"')
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)

    termin = None
    if args.termin:
        try:
            termin = datetime.strptime(args.termin, TERMIN_FORMAT)
        except ValueError:
            print('Fehler: --termin muss im Format "DD.MM.YYYY HH:MM" angegeben werden.')
            return 1

    ergebnis = track_listing(args.listing_id, args.status, termin=termin)

    if not ergebnis["ok"]:
        print(f"Fehler: {ergebnis['fehler']}")
        return 1

    print(f"Status von Listing {args.listing_id} (\"{ergebnis['listing_title']}\") auf '{args.status}' gesetzt.")
    if ergebnis["calendar_event_created"]:
        print("Termin im Apple Calendar (iCloud) angelegt.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 8: Tests laufen lassen, Erfolg verifizieren**

Run: `python -m pytest tests/test_track.py -v`
Expected: PASS (alle 11 Tests in der Datei)

- [ ] **Step 9: Gesamte Testsuite laufen lassen**

Run: `python -m pytest`
Expected: alle Tests grün (bisherige 57 + neue Tests aus Task 1–3)

- [ ] **Step 10: Commit**

```bash
git add track.py tests/test_track.py
git commit -m "feat: track.py CLI für Follow-up-Tracking + Apple-Calendar-Terminerstellung"
```

---

### Task 4: README aktualisieren

**Files:**
- Modify: `README.md`

- [ ] **Step 1: Abschnitt zur Kalender-Berechtigung ergänzen**

Nach dem Abschnitt „Setup: Kleinanzeigen-Mail-Adapter“ einfügen:

```markdown
## Setup: Follow-up-Tracking & Kalender-Integration

`track.py` legt Besichtigungstermine automatisch in Apple Calendar (iCloud) an,
lokal über AppleScript – kein Cloud-Login nötig. Beim ersten Aufruf mit `--termin`
fragt macOS einmalig nach Zugriff auf die Calendar-App (Systemeinstellungen →
Datenschutz & Sicherheit → Kalender); diese Berechtigung muss erteilt werden,
sonst schlägt die Terminerstellung fehl. Termine landen in einem eigenen
Kalender namens „Wohnungssuche“, der beim ersten Termin automatisch angelegt wird.

Status setzen (ohne Termin):

\`\`\`bash
python track.py <listing_id> beworben
\`\`\`

Status setzen und Besichtigungstermin anlegen:

\`\`\`bash
python track.py <listing_id> besichtigung --termin "28.09.2026 17:00"
\`\`\`

Erlaubte Statuswerte: `beworben`, `besichtigung`, `abgesagt`, `zugesagt`.
Die `<listing_id>` steht in der ersten Spalte des Dashboards bzw. lässt sich
über die SQLite-DB (`data/apartment_hunter.db`, Tabelle `listings`) nachschlagen.
```

- [ ] **Step 2: Statuscheckliste aktualisieren**

Am Ende der Datei, im Abschnitt „Aktueller Stand“, die Zeile

```markdown
- ⏳ Plan 3: Follow-up-Tracking (`track.py`) + Apple-Calendar-Integration
```

ersetzen durch:

```markdown
- ✅ Plan 3: Follow-up-Tracking (`track.py`) + Apple-Calendar-Integration
```

und die Überschrift darüber von `## Aktueller Stand (Plan 1 + 2 von 3)` auf `## Aktueller Stand (Plan 1–3 von 3)` ändern.

- [ ] **Step 3: Commit**

```bash
git add README.md
git commit -m "docs: README für Follow-up-Tracking und Kalender-Setup aktualisieren"
```

---

## Self-Review

**Spec-Abdeckung (§4.5):**
- `python track.py <listing_id> <status> [--termin ...]` → Task 3 (`_parse_args`/`main`)
- Statuswerte-Beispiele (`beworben`, `besichtigung`, `abgesagt`, `zugesagt`) → `ALLOWED_STATUS` in Task 3
- Automatischer Kalendereintrag bei `besichtigung` + `--termin` → `track_listing()` in Task 3, ruft `calendar_integration.create_event()` aus Task 2
- Apple Calendar (iCloud), lokal über AppleScript, kein Cloud-Login → `calendar_integration.py` in Task 2 (reiner `osascript`-Aufruf, keine Netzwerk-/OAuth-Abhängigkeit)
- Fehlerbehandlung isoliert je Adapter (§5) ist für dieses Modul nicht einschlägig (kein Adapter-Kontext) — stattdessen hier: Kernlogik gibt strukturierte Fehler zurück (`{"ok": False, "fehler": ...}`) statt Exceptions durchzureichen, CLI meldet sie verständlich und setzt Exit-Code 1.
- Testing (§6): Unit-Tests für neue Kernlogik vorhanden (Task 1–3); kein HTML-Snapshot-Test nötig, da kein Adapter/Scraping betroffen ist.

**Placeholder-Scan:** Keine TBD/TODO-Platzhalter; jeder Code-Schritt enthält vollständigen, lauffähigen Code.

**Typkonsistenz:** `track_listing()` Rückgabeschlüssel (`ok`, `listing_title`, `calendar_event_created`, `fehler`) werden in Task 3 Teil A definiert und in Teil B (`main`) sowie allen Tests identisch verwendet. `calendar_creator`-Aufruf in `track_listing()` nutzt exakt die Keyword-Parameter (`title`, `start`, `location`, `notes`), die `create_event()` in Task 2 als erste vier Parameter definiert.
