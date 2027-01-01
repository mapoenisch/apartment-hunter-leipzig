"""Nicht mehr angebotene Wohnungen erkennen, ohne bei Störungen falsch zu markieren."""
from datetime import date

import pytest
import requests

import cockpit
import run
import suche
from adapters import bgl, lwb, vlw_eg
from adapters.base import SourceAdapter
from adapters.immowelt import ImmoweltAdapter
from adapters.kleinanzeigen_mail import KleinanzeigenMailAdapter
from models import Listing
from storage.db import get_active_listings, get_connection, set_listing_status


def wohnung(nr, warmmiete=600.0, source="lwb"):
    return Listing(source=source, external_id=nr, title=f"Wohnung {nr}", address="Teststraße 1, 04103 Leipzig",
                   stadtteil="Zentrum-Ost", kaltmiete=warmmiete - 150, warmmiete=warmmiete, nebenkosten=150.0,
                   groesse_m2=50.0, zimmer=2.0, link="https://example.org", vermietertyp="genossenschaft")


class Quelle(SourceAdapter):
    def __init__(self, *wohnungen, fehler=None, unvollstaendig=False, unlesbar=()):
        self.wohnungen, self.fehler, self.unvollstaendig = wohnungen, fehler, unvollstaendig
        self.unlesbar = set(unlesbar)

    def fetch_listings(self):
        if self.fehler:
            raise self.fehler
        return list(self.wohnungen)


class Portal(Quelle):
    liefert_bestand = False


@pytest.fixture
def lauf(tmp_path, monkeypatch):
    monkeypatch.setattr(run, "STOP_DATEI", tmp_path / "stop")
    pfad = tmp_path / "t.db"

    def ausfuehren(quelle, name="lwb", warm_max=800):
        return run.run([(name, quelle)], pfad, tmp_path / "d.html", {**suche.STANDARD, "warm_max": warm_max})

    def zeilen():
        with get_connection(pfad) as conn:
            return {r["external_id"]: dict(r) for r in conn.execute("SELECT * FROM listings")}

    ausfuehren.zeilen, ausfuehren.pfad = zeilen, pfad
    return ausfuehren


def fehlt(lauf):
    return {nr: z["fehlt_laeufe"] for nr, z in lauf.zeilen().items()}


def test_zaehler_steigt_und_springt_zurueck(lauf):
    beide, eine = Quelle(wohnung("1"), wohnung("2")), Quelle(wohnung("2"))
    lauf(beide)
    assert fehlt(lauf) == {"1": 0, "2": 0}
    lauf(eine)
    assert fehlt(lauf) == {"1": 1, "2": 0}
    lauf(eine)
    assert fehlt(lauf) == {"1": 2, "2": 0}
    assert lauf.zeilen()["1"]["status"] == "neu"
    lauf(beide)
    assert fehlt(lauf) == {"1": 0, "2": 0}


def test_zuletzt_gesehen_bleibt_beim_letzten_fund(lauf):
    lauf(Quelle(wohnung("1"), wohnung("2")))
    vorher = lauf.zeilen()["1"]["zuletzt_gesehen"]
    assert vorher[:10] == date.today().isoformat()
    lauf(Quelle(wohnung("2")))
    assert lauf.zeilen()["1"]["zuletzt_gesehen"] == vorher
    assert lauf.zeilen()["2"]["zuletzt_gesehen"] > vorher


def test_null_inserate_gleichen_nicht_ab(lauf):
    lauf(Quelle(wohnung("1")))
    ergebnis = lauf(Quelle())
    assert fehlt(lauf) == {"1": 0}
    assert ergebnis["hinweise"] == ["lwb: keine Inserate geliefert, Bestand nicht abgeglichen"]
    assert ergebnis["fehler"] == []


def test_fehler_gleicht_nicht_ab(lauf):
    lauf(Quelle(wohnung("1")))
    lauf(Quelle(fehler=RuntimeError("gestört")))
    assert fehlt(lauf) == {"1": 0}


def test_teilweise_gestoerte_quelle_gleicht_nicht_ab(lauf):
    """Einige Detailseiten waren nicht erreichbar: Fehlendes ist kein Beleg."""
    lauf(Quelle(wohnung("1"), wohnung("2")))
    ergebnis = lauf(Quelle(wohnung("2"), unvollstaendig=True))
    assert fehlt(lauf) == {"1": 0, "2": 0}
    assert ergebnis["hinweise"] == ["lwb: nicht alle Inserate lesbar, Bestand nicht abgeglichen"]


def test_unlesbares_inserat_ist_noch_online(lauf):
    """Steht in der Übersicht, nur die Angaben fehlen: weder verschwunden noch ein Hindernis für die anderen."""
    lauf(Quelle(wohnung("1"), wohnung("2"), wohnung("3")))
    lauf(Quelle(wohnung("2")))
    assert fehlt(lauf) == {"1": 1, "2": 0, "3": 1}
    lauf(Quelle(wohnung("2"), unlesbar=["1"]))
    assert fehlt(lauf) == {"1": 0, "2": 0, "3": 2}


def test_unlesbares_inserat_wird_auch_am_link_erkannt(lauf):
    eins, zwei = wohnung("1"), wohnung("2")
    eins.link = "https://example.org/eins"
    lauf(Quelle(eins, zwei))
    lauf(Quelle(zwei, unlesbar=["https://example.org/eins"]))
    assert fehlt(lauf) == {"1": 0, "2": 0}


def test_nur_unlesbare_inserate_sind_ein_fehler(lauf):
    ergebnis = lauf(Quelle(unlesbar=["1"]))
    assert ergebnis["fehler"] == ["lwb: Inserate gefunden, aber keines lesbar"]
    assert ergebnis["alle_gescheitert"]


def test_abbruch_gleicht_nicht_ab(lauf):
    lauf(Quelle(wohnung("1"), wohnung("2")))

    class Abgebrochen(Quelle):
        def fetch_listings(self):
            run.STOP_DATEI.touch()
            return super().fetch_listings()

    lauf(Abgebrochen(wohnung("2")))
    assert fehlt(lauf) == {"1": 0, "2": 0}


def test_teurere_bewerbung_gilt_nicht_als_verschwunden(lauf):
    lauf(Quelle(wohnung("teuer", 700.0), wohnung("2")))
    with get_connection(lauf.pfad) as conn:
        set_listing_status(conn, lauf.zeilen()["teuer"]["id"], "beworben")
    for _ in range(2):
        lauf(Quelle(wohnung("2")), warm_max=600)
    zeile = lauf.zeilen()["teuer"]
    assert (zeile["fehlt_laeufe"], zeile["status"]) == (0, "beworben")


def test_portal_ohne_vollen_bestand_gleicht_nicht_ab(lauf):
    lauf(Portal(wohnung("1", source="immowelt"), wohnung("2", source="immowelt")), name="immowelt")
    ergebnis = lauf(Portal(wohnung("2", source="immowelt")), name="immowelt")
    assert fehlt(lauf) == {"1": 0, "2": 0}
    assert ergebnis["hinweise"] == []
    assert not ImmoweltAdapter.liefert_bestand and not KleinanzeigenMailAdapter.liefert_bestand
    assert lwb.LwbAdapter.liefert_bestand and bgl.BglAdapter.liefert_bestand and vlw_eg.VlwEgAdapter.liefert_bestand


def test_andere_quellen_bleiben_unberuehrt(lauf):
    lauf(Quelle(wohnung("1", source="bgl")), name="bgl")
    lauf(Quelle(wohnung("2")))
    assert fehlt(lauf) == {"1": 0, "2": 0}


def test_neue_offline_wohnung_zaehlt_nirgends_mehr_als_neu(lauf, monkeypatch):
    lauf(Quelle(wohnung("weg"), wohnung("weg-beworben"), wohnung("da")))
    with get_connection(lauf.pfad) as conn:
        set_listing_status(conn, lauf.zeilen()["weg-beworben"]["id"], "beworben")
    for _ in range(2):
        lauf(Quelle(wohnung("da")))

    with get_connection(lauf.pfad) as conn:
        assert {r["external_id"] for r in get_active_listings(conn)} == {"da", "weg-beworben"}

    monkeypatch.setattr(cockpit, "get_connection", lambda: get_connection(lauf.pfad))
    offline = {w["external_id"]: w["nicht_mehr_online"] for w in cockpit.listings_api()["listings"]}
    assert offline == {"weg": True, "weg-beworben": True, "da": False}
    monkeypatch.setattr(cockpit.followup, "kalender_kopie", lambda: {"events": []})
    uebersicht = cockpit.uebersicht_api()
    assert [w["external_id"] for w in uebersicht["top"]] == ["da"]
    assert (uebersicht["status"]["neu"], uebersicht["nicht_mehr_online"]) == (1, 1)


@pytest.mark.parametrize("modul,klasse,such_html,kennung", [
    (bgl, bgl.BglAdapter, '<div class="property-card"><h2 class="card-title"><a href="/1">A</a></h2></div>',
     bgl.BASE_URL.rstrip("/") + "/1"),
    (vlw_eg, vlw_eg.VlwEgAdapter, '<article data-id="1" data-art="WOHNEN"><a href="/1">A</a></article>', "1"),
])
def test_netzfehler_auf_detailseite_meldet_unvollstaendig(modul, klasse, such_html, kennung, monkeypatch):
    monkeypatch.setattr(modul.time, "sleep", lambda s: None)

    class Antwort:
        text = such_html

        def raise_for_status(self):
            pass

    detail_gestoert = True
    geloescht = requests.HTTPError("404")
    geloescht.response = requests.Response()
    geloescht.response.status_code = 404

    def get(url, **kw):
        if url != modul.SEARCH_URL and detail_gestoert:
            raise geloescht if detail_gestoert == "404" else requests.ConnectionError("weg")
        return Antwort()

    monkeypatch.setattr(modul.requests, "get", get)
    adapter = klasse()
    assert adapter.fetch_listings() == []
    assert adapter.unvollstaendig
    detail_gestoert = "404"  # Detailseite gelöscht: Das Inserat darf als verschwunden zählen
    adapter.fetch_listings()
    assert not adapter.unvollstaendig and not adapter.unlesbar
    detail_gestoert = False  # Seite lesbar, Inserat aber ohne Mietangabe: kein Ausfall der Quelle
    adapter.fetch_listings()
    assert not adapter.unvollstaendig
    assert adapter.unlesbar == {kennung}


def test_lwb_merkt_sich_inserat_ohne_miete(monkeypatch):
    from unittest.mock import MagicMock
    page = MagicMock(url="https://example.org/lwb")
    page.locator.return_value.count.return_value = 1
    monkeypatch.setattr(lwb, "launch_page", lambda: MagicMock(__enter__=lambda s: page, __exit__=lambda s, *a: None))
    monkeypatch.setattr(lwb, "_warte_auf_stabiles_detail", lambda *a: {
        "felder": {lwb.MIETOBJEKTNUMMER_LABEL: "12.34 (4711)"}, "title": "Ohne Miete", "volltext": ""})
    adapter = lwb.LwbAdapter()
    assert adapter.fetch_listings() == []
    assert adapter.unlesbar == {"4711"} and not adapter.unvollstaendig
