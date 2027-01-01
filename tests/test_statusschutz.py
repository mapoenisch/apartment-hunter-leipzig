"""Ein Suchlauf darf einen von Hand gesetzten Stand nie überschreiben."""
import json
from copy import deepcopy

import pytest

import run
import suche
from adapters.base import SourceAdapter
from models import Listing
from storage.db import get_connection, set_listing_status


@pytest.mark.parametrize("alt,quelle,grund,erwartet", [
    ("beworben", "manuell", "Warmmiete über Maximum", ("beworben", "manuell")),
    ("besichtigung", None, "Warmmiete über Maximum", ("besichtigung", "manuell")),
    ("zugesagt", "manuell", "Warmmiete über Maximum", ("zugesagt", "manuell")),
    ("abgesagt", "manuell", None, ("abgesagt", "manuell")),
    ("neu", "manuell", "Warmmiete über Maximum", ("neu", "manuell")),
    ("aussortiert", "manuell", None, ("aussortiert", "manuell")),
    ("aussortiert", "manuell", "Warmmiete über Maximum", ("aussortiert", "manuell")),
    ("neu", None, "Warmmiete über Maximum", ("aussortiert", "auto")),
    ("neu", None, None, ("neu", None)),
    ("aussortiert", "auto", None, ("neu", None)),
    ("aussortiert", "auto", "Warmmiete über Maximum", ("aussortiert", "auto")),
])
def test_bestimme_status(alt, quelle, grund, erwartet):
    assert run.bestimme_status(alt, quelle, grund) == erwartet


class FakeAdapter(SourceAdapter):
    def fetch_listings(self):
        return [Listing(source="test", external_id="1", title="Testwohnung", address="Teststraße 1, 04103 Leipzig",
                        stadtteil="Zentrum-Ost", kaltmiete=450.0, warmmiete=600.0, nebenkosten=150.0,
                        link="https://example.org/1", vermietertyp="genossenschaft", groesse_m2=50.0, zimmer=2.0)]


@pytest.fixture
def suchlauf(tmp_path, monkeypatch):
    """Führt run() mit eigener Datenbank aus und liefert die Wohnung danach."""
    monkeypatch.setattr(run, "STOP_DATEI", tmp_path / "stop")
    monkeypatch.setattr(run.profil, "lade_profil", lambda: {"wbs_vorhanden": "nein"})
    db = tmp_path / "test.db"

    def ausfuehren(**filter_):
        einstellungen = {**deepcopy(suche.STANDARD), **filter_}
        ergebnis = run.run([("test", FakeAdapter())], db, tmp_path / "dashboard.html", einstellungen)
        assert ergebnis["fehler"] == []
        return lies()

    def lies():
        with get_connection(db) as conn:
            zeile = dict(conn.execute("SELECT * FROM listings").fetchone())
        return {**zeile, "score_details": json.loads(zeile["score_details"])}

    def setze(status, quelle="manuell"):
        with get_connection(db) as conn:
            set_listing_status(conn, 1, status, quelle)

    ausfuehren.setze = setze
    return ausfuehren


# Mietgrenze läuft über die Scoring-Engine, Zimmer über die Sucheinstellungen.
@pytest.mark.parametrize("passt,zu_streng", [
    ({"warm_max": 800}, {"warm_max": 500}),
    ({"warm_max": 800}, {"warm_max": 800, "zimmer_min": 3}),
])
@pytest.mark.parametrize("status", ["beworben", "besichtigung", "zugesagt", "abgesagt"])
def test_filterwechsel_behaelt_bewerbung(suchlauf, status, passt, zu_streng):
    vorher = suchlauf(**passt)
    suchlauf.setze(status)

    streng = suchlauf(**zu_streng)
    assert streng["status"] == status
    assert streng["score"] == vorher["score"] > 0
    assert streng["score_details"]["hinweis"]
    assert "ausschlussgrund" not in streng["score_details"]

    zurueck = suchlauf(**passt)
    assert zurueck["status"] == status
    assert "hinweis" not in zurueck["score_details"]


def test_neue_wohnung_wechselt_weiter_automatisch(suchlauf):
    assert suchlauf(warm_max=800)["status"] == "neu"
    streng = suchlauf(warm_max=500)
    assert (streng["status"], streng["status_quelle"]) == ("aussortiert", "auto")
    assert streng["score_details"]["ausschlussgrund"]
    assert suchlauf(warm_max=800)["status"] == "neu"


def test_manuell_aussortiert_bleibt_aussortiert(suchlauf):
    suchlauf(warm_max=800)
    suchlauf.setze("aussortiert")
    zeile = suchlauf(warm_max=800)
    assert (zeile["status"], zeile["status_quelle"]) == ("aussortiert", "manuell")
    assert zeile["score_details"]["ausschlussgrund"] == "Manuell aussortiert"
