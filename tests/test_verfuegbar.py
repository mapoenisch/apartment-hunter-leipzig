"""Einzugsdatum: lesen, speichern und filtern."""
import sqlite3
from datetime import date

import pytest

import run
import suche
from adapters.base import SourceAdapter
from adapters.bgl import BglAdapter
from adapters.felder import parse_datum
from adapters.vlw_eg import VlwEgAdapter
from models import Listing
from storage import db

HEUTE = date(2027, 1, 1)


@pytest.mark.parametrize("text,erwartet", [
    ("sofort", HEUTE), ("ab sofort", HEUTE), ("Sofort", HEUTE),
    ("01.02.2027", date(2027, 2, 1)), ("ab 1.2.2027", date(2027, 2, 1)),
    ("nach Vereinbarung", None), ("31.02.2027", None), ("", None), (None, None),
])
def test_parse_datum(text, erwartet):
    assert parse_datum(text, HEUTE) == erwartet


def wohnung(nr, verfuegbar_ab):
    return Listing(source="test", external_id=nr, title=f"Wohnung {nr}", address="Teststraße 1, 04103 Leipzig",
                   stadtteil="Zentrum-Ost", kaltmiete=450.0, warmmiete=600.0, nebenkosten=150.0, groesse_m2=50.0,
                   zimmer=2.0, link="https://example.org", vermietertyp="genossenschaft", verfuegbar_ab=verfuegbar_ab)


def test_filter_verfuegbar(tmp_path, monkeypatch):
    monkeypatch.setattr(run, "STOP_DATEI", tmp_path / "stop")

    class Fake(SourceAdapter):
        def fetch_listings(self):
            return [wohnung("spaet", date(2027, 3, 1)), wohnung("frueh", date(2027, 1, 15)), wohnung("offen", None)]

    pfad = tmp_path / "t.db"
    ergebnis = run.run([("test", Fake())], pfad, tmp_path / "d.html",
                       {**suche.STANDARD, "warm_max": 800, "verfuegbar_ab": "2027-02-01"})
    assert ergebnis["fehler"] == []
    with db.get_connection(pfad) as conn:
        status = {r["external_id"]: r["status"] for r in conn.execute("SELECT * FROM listings")}
    assert status == {"spaet": "aussortiert", "frueh": "neu", "offen": "neu"}


def test_datum_wird_gespeichert_und_aktualisiert(tmp_path):
    with db.get_connection(tmp_path / "t.db") as conn:
        for datum, erwartet in ((date(2027, 2, 1), "2027-02-01"), (date(2027, 3, 1), "2027-03-01"), (None, None)):
            db.upsert_listing(conn, wohnung("1", datum))
            assert conn.execute("SELECT verfuegbar_ab FROM listings").fetchone()[0] == erwartet


def test_alte_datenbank_behaelt_alle_zeilen(tmp_path):
    pfad = tmp_path / "alt.db"
    alt = sqlite3.connect(pfad)
    alt.execute("CREATE TABLE listings (id INTEGER PRIMARY KEY AUTOINCREMENT, source TEXT NOT NULL, external_id TEXT NOT NULL, "
                "title TEXT NOT NULL, gefunden_am TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'neu', status_quelle TEXT, "
                "UNIQUE(source, external_id))")
    alt.executemany("INSERT INTO listings (source, external_id, title, gefunden_am, status) VALUES ('lwb', ?, 'T', '2026-12-01', ?)",
                    [("1", "beworben"), ("2", "neu")])
    alt.commit()
    alt.close()
    for _ in range(2):  # mehrfaches Öffnen darf nichts verändern
        with db.get_connection(pfad) as conn:
            zeilen = [dict(r) for r in conn.execute("SELECT * FROM listings ORDER BY id")]
    assert [(z["external_id"], z["status"], z["verfuegbar_ab"]) for z in zeilen] == [("1", "beworben", None), ("2", "neu", None)]


@pytest.mark.parametrize("bezeichnung", ["verfügbar ab", "Verfügbar ab"])
def test_bgl_liest_datum(bezeichnung):
    fakten = {"Kaltmiete": "300,00 €", "Gesamtmiete": "450,00 €", bezeichnung: "01.02.2027"}
    html = "<h1>BGL</h1><ul class='facts'>" + "".join(
        f"<li><span>{k}</span><strong>{v}</strong></li>" for k, v in fakten.items()) + "</ul>"
    assert BglAdapter()._parse_detail_page(html, "https://example.org").verfuegbar_ab == date(2027, 2, 1)


@pytest.mark.parametrize("bezeichnung", ["Bezugsfrei ab", "bezugsfrei ab"])
def test_vlw_liest_datum(bezeichnung):
    fakten = {"Kaltmiete": "300,00 €", "Gesamtmiete": "450,00 €", bezeichnung: "01.03.2027"}
    html = "<h1>VLW</h1><address><span>Weg 1</span></address>" + "".join(
        f"<div class='wohnung-detail-item'><div>{k}</div><div>{v}</div></div>" for k, v in fakten.items())
    assert VlwEgAdapter()._parse_detail_page(html, "1", "Mitte", "https://example.org").verfuegbar_ab == date(2027, 3, 1)
