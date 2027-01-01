"""LWB: Angaben aus dem Detailtext lesen und mit der eingestellten Mietgrenze suchen."""
from datetime import date

import pytest

import run
import suche
from adapters import lwb

# Echter Aufbau der Detailansicht (geprüft am 01.01.2027).
VOLLTEXT = ("Perfekt für Senioren\nSiegfriedstr. 8, 04279 Leipzig, OG02/RE\nWohnfläche\n50,00 m²\n"
            "Gesamtmiete\n505,21 EUR\nZimmer\n2\nVerfügbar ab\nsofort\nAngaben zum Objekt")


def rohdaten(volltext=VOLLTEXT):
    return {"title": "Perfekt für Senioren", "link": "https://example.org/lwb", "volltext": volltext,
            "felder": {"Mietobjektnummer (Angebotsobjekt)": "1000/1/1 (4711)", "Gesamtmiete": "505,21 EUR",
                       "Kaltmiete": "300,00 EUR (6,00 EUR/m²)", "Stadtteil": "Lößnig"}}


def test_lwb_liest_volltext():
    wohnung = lwb._build_listing(rohdaten())
    assert wohnung.groesse_m2 == 50.0
    assert wohnung.zimmer == 2.0
    assert wohnung.verfuegbar_ab == date.today()
    assert wohnung.address == "Siegfriedstr. 8, 04279 Leipzig"


def test_lwb_ohne_angaben_bleibt_lesbar():
    wohnung = lwb._build_listing(rohdaten("Perfekt für Senioren\nAngaben zum Objekt"))
    assert (wohnung.groesse_m2, wohnung.zimmer, wohnung.verfuegbar_ab, wohnung.address) == (None, None, None, "")


def test_volltext_feld_ueberspringt_leere_zeilen():
    assert lwb._volltext_feld("Zimmer\n\n \n3\n", "Zimmer") == "3"
    assert lwb._volltext_feld("3 Zimmer, Küche\nBad", "Zimmer") is None
    assert lwb._volltext_feld("Zimmer", "Zimmer") is None


@pytest.mark.parametrize("alt,neu", [
    ("Siegfriedstr. 8", "Andere Str. 1"), ("50,00 m²", "61,00 m²"), ("Zimmer\n2", "Zimmer\n3"), ("sofort", "01.02.2027"),
])
def test_stabilitaet_beachtet_angaben_aus_dem_volltext(alt, neu):
    """Sonst landen Angaben der vorigen Wohnung bei der nächsten."""
    assert lwb._stabilitaets_werte(rohdaten()) != lwb._stabilitaets_werte(rohdaten(VOLLTEXT.replace(alt, neu)))


@pytest.mark.parametrize("warm_max,erwartet", [(800.0, "800"), (612.5, "613"), (None, "")])
def test_lwb_nutzt_mietgrenze(warm_max, erwartet):
    adapter = lwb.LwbAdapter()
    adapter.warm_max = warm_max
    assert adapter._suchgrenze() == erwartet


def test_run_uebergibt_mietgrenze_vor_dem_abruf(tmp_path, monkeypatch):
    monkeypatch.setattr(run, "STOP_DATEI", tmp_path / "stop")
    gesehen = []

    class Fake(lwb.SourceAdapter):
        def fetch_listings(self):
            gesehen.append(self.warm_max)
            return []

    run.run([("fake", Fake())], tmp_path / "t.db", tmp_path / "d.html", {**suche.STANDARD, "warm_max": 800})
    run.run([("fake", Fake())], tmp_path / "t.db", tmp_path / "d.html", dict(suche.STANDARD))
    assert gesehen == [800, run._lade_yaml("kriterien.yaml")["mietobergrenze_warm"]]
