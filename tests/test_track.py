from datetime import datetime

import pytest

import dashboard.generator
from models import Listing
from storage.db import get_connection, upsert_listing
from track import track_listing


@pytest.fixture(autouse=True)
def _dashboard_nicht_ins_repo_schreiben(tmp_path, monkeypatch):
    monkeypatch.setattr(dashboard.generator, "DEFAULT_OUTPUT_PATH", tmp_path / "default_index.html")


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


def test_track_listing_baut_dashboard_mit_neuem_status_neu(tmp_path):
    db_path, listing_id = _db_mit_listing(tmp_path)
    dashboard_path = tmp_path / "index.html"

    track_listing(listing_id, "beworben", db_path=db_path, dashboard_output=dashboard_path)

    inhalt = dashboard_path.read_text(encoding="utf-8")
    assert "Schöne Wohnung" in inhalt
    assert "<td>beworben</td>" in inhalt


def test_track_listing_baut_dashboard_bei_fehler_nicht_neu(tmp_path):
    db_path, _ = _db_mit_listing(tmp_path)
    dashboard_path = tmp_path / "index.html"

    track_listing(999, "beworben", db_path=db_path, dashboard_output=dashboard_path)

    assert not dashboard_path.exists()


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


def test_track_listing_kalenderfehler_aendert_status_nicht(tmp_path):
    db_path, listing_id = _db_mit_listing(tmp_path)

    def fake_calendar_creator(**kwargs):
        raise RuntimeError("Calendar-App nicht erreichbar")

    ergebnis = track_listing(
        listing_id,
        "besichtigung",
        termin=datetime(2026, 9, 28, 17, 0),
        db_path=db_path,
        calendar_creator=fake_calendar_creator,
    )

    assert ergebnis["ok"] is False
    assert "Calendar-App nicht erreichbar" in ergebnis["fehler"]
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT status FROM listings WHERE id = ?", (listing_id,)).fetchone()
    assert row["status"] == "neu"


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
