"""Täglicher Suchlauf: Mitteilung, Sperre und Zeitplan. Ohne echtes launchd und ohne echte Mitteilung."""
import os
import plistlib
import subprocess
from pathlib import Path

import pytest

import benachrichtigung
import cockpit
import run
import sperre
import suche
from adapters.base import SourceAdapter
from models import Listing

PROJEKT = Path(__file__).resolve().parent.parent
SKRIPT = PROJEKT / "starter" / "automatik.sh"


def wohnung(nr, warmmiete=600.0):
    return Listing(source="test", external_id=nr, title=f"Wohnung {nr}", address="Teststraße 1, 04103 Leipzig",
                   stadtteil="Zentrum-Ost", kaltmiete=warmmiete - 150, warmmiete=warmmiete, nebenkosten=150.0,
                   groesse_m2=50.0, zimmer=2.0, link="https://example.org", vermietertyp="genossenschaft")


class Quelle(SourceAdapter):
    def __init__(self, *wohnungen, fehler=None, unvollstaendig=False):
        self.wohnungen, self.fehler, self.abrufe = wohnungen, fehler, 0
        self.unvollstaendig = unvollstaendig

    def fetch_listings(self):
        self.abrufe += 1
        if self.fehler:
            raise self.fehler
        return list(self.wohnungen)


@pytest.fixture
def automatik(tmp_path, monkeypatch):
    """Startet `run.py --automatisch` mit eigener Datenbank und sammelt die Mitteilungen."""
    monkeypatch.setattr(run, "STOP_DATEI", tmp_path / "stop")
    monkeypatch.setattr(sperre, "SPERRDATEI", tmp_path / "suchlauf.lock")
    monkeypatch.setattr(run, "_warte_auf_netz", lambda: None)
    meldungen = []
    monkeypatch.setattr(benachrichtigung, "melde", lambda titel, text: meldungen.append(text))
    echter_lauf = run.run

    def starten(*quellen, argumente=("--automatisch",)):
        meldungen.clear()
        monkeypatch.setattr(run, "run", lambda: echter_lauf(
            [(f"q{i}", q) for i, q in enumerate(quellen)], tmp_path / "t.db", tmp_path / "d.html",
            {**suche.STANDARD, "warm_max": 800}))
        return run.main(list(argumente)), list(meldungen)

    return starten


def test_meldet_nur_neue_passende(automatik):
    quelle = Quelle(wohnung("1"), wohnung("2"), wohnung("zu teuer", 900.0))
    assert automatik(quelle) == (0, ["2 neue passende Wohnungen"])
    assert automatik(quelle) == (0, [])


def test_einzahl(automatik):
    assert automatik(Quelle(wohnung("1"))) == (0, ["1 neue passende Wohnung"])


def test_ohne_treffer_keine_mitteilung(automatik):
    assert automatik(Quelle()) == (0, [])


def test_alle_quellen_fehlgeschlagen(automatik):
    kaputt = Quelle(fehler=RuntimeError("weg"))
    assert automatik(kaputt, kaputt) == (0, ["Suche fehlgeschlagen, bitte Cockpit öffnen"])
    assert automatik(kaputt, Quelle()) == (0, [])


def test_nur_gestoerte_detailseiten_gelten_als_fehlschlag(automatik):
    """Übersicht erreichbar, aber kein einziges Inserat lesbar: Das ist kein leeres Suchergebnis."""
    kaputt, unlesbar = Quelle(fehler=RuntimeError("weg")), Quelle(unvollstaendig=True)
    assert automatik(unlesbar, kaputt) == (0, ["Suche fehlgeschlagen, bitte Cockpit öffnen"])
    assert automatik(unlesbar, Quelle()) == (0, [])
    assert automatik(Quelle(wohnung("1"), unvollstaendig=True), kaputt) == (0, ["1 neue passende Wohnung"])


def test_absturz_wird_gemeldet(automatik, monkeypatch):
    monkeypatch.setattr(run, "build_dashboard", lambda *a, **k: 1 / 0)
    code, meldungen = automatik(Quelle())
    assert code == 1
    assert meldungen == ["Suche fehlgeschlagen, bitte Cockpit öffnen"]


def test_normaler_lauf_meldet_nichts(automatik):
    assert automatik(Quelle(wohnung("1")), argumente=()) == (0, [])


def test_belegte_sperre_beendet_den_zweiten_lauf(automatik):
    quelle = Quelle(wohnung("1"))
    with sperre.suchlauf_sperre() as frei:
        assert frei
        assert automatik(quelle) == (0, [])
    assert quelle.abrufe == 0
    assert automatik(quelle)[1] == ["1 neue passende Wohnung"]


def test_cockpit_knopf_bei_belegter_sperre(tmp_path, monkeypatch):
    monkeypatch.setattr(sperre, "SPERRDATEI", tmp_path / "suchlauf.lock")
    monkeypatch.setattr(cockpit, "LAUF_LOG", tmp_path / "lauf.log")
    monkeypatch.setattr(cockpit, "LAUF_STOP", tmp_path / "stop")
    monkeypatch.setattr(cockpit.subprocess, "Popen", lambda *a, **k: pytest.fail("Suchlauf gestartet"))
    with sperre.suchlauf_sperre():
        assert cockpit.starte_suchlauf() == {"ok": False, "fehler": "Ein Suchlauf läuft bereits"}


def test_mitteilung_uebergibt_text_als_argument(monkeypatch):
    aufrufe = []
    monkeypatch.setattr(benachrichtigung.subprocess, "run", lambda befehl, **k: aufrufe.append(befehl))
    boese = '" & (do shell script "touch /tmp/x") & "'
    benachrichtigung.melde("Titel", boese)
    befehl, = aufrufe
    assert befehl[-2:] == ["Titel", boese]
    assert all(boese not in teil for teil in befehl[:-1])


def skript(ordner, *argumente):
    return subprocess.run(["bash", str(SKRIPT), *argumente], capture_output=True, text=True,
                          env={**os.environ, "LAUNCH_ORDNER": str(ordner), "TROCKEN": "1"})


@pytest.mark.parametrize("argumente,stunde,minute", [(["an"], 8, 0), (["an", "18:45"], 18, 45), (["an", "09:08"], 9, 8)])
def test_automatik_an(tmp_path, monkeypatch, argumente, stunde, minute):
    ergebnis = skript(tmp_path, *argumente)
    assert ergebnis.returncode == 0, ergebnis.stderr
    datei = tmp_path / "de.apartmenthunter.suche.plist"
    subprocess.run(["plutil", "-lint", str(datei)], check=True, capture_output=True)
    inhalt = plistlib.loads(datei.read_bytes())
    assert inhalt["StartCalendarInterval"] == {"Hour": stunde, "Minute": minute}
    assert inhalt["ProgramArguments"] == [str(PROJEKT / ".venv/bin/python"), str(PROJEKT / "run.py"), "--automatisch"]
    assert inhalt["WorkingDirectory"] == str(PROJEKT)
    assert not inhalt.get("RunAtLoad")

    uhrzeit = f"{stunde:02d}:{minute:02d}"
    assert f"täglich {uhrzeit}" in skript(tmp_path, "status").stdout
    monkeypatch.setattr(cockpit, "LAUNCH_ORDNER", tmp_path)
    assert cockpit.automatik_status()["uhrzeit"] == uhrzeit


def test_automatik_aus(tmp_path, monkeypatch):
    skript(tmp_path, "an")
    assert skript(tmp_path, "aus").returncode == 0
    assert list(tmp_path.iterdir()) == []
    assert "aus" in skript(tmp_path, "status").stdout
    assert skript(tmp_path, "aus").returncode == 0  # erneut ausschalten schadet nicht
    monkeypatch.setattr(cockpit, "LAUNCH_ORDNER", tmp_path)
    status = cockpit.automatik_status()
    assert status["uhrzeit"] is None
    assert status["befehl"] == f"'{SKRIPT}' an" or status["befehl"] == f"{SKRIPT} an"


def test_automatik_aus_altem_projektordner_gilt_als_aus(tmp_path, monkeypatch):
    skript(tmp_path, "an")
    datei = tmp_path / "de.apartmenthunter.suche.plist"
    datei.write_bytes(datei.read_bytes().replace(str(PROJEKT).encode(), b"/alter/Ordner"))
    monkeypatch.setattr(cockpit, "LAUNCH_ORDNER", tmp_path)
    assert cockpit.automatik_status()["uhrzeit"] is None


@pytest.mark.parametrize("argumente", [[], ["an", "25:00"], ["an", "abc"], ["quatsch"]])
def test_automatik_falsche_eingabe(tmp_path, argumente):
    ergebnis = skript(tmp_path, *argumente)
    assert ergebnis.returncode == 2
    assert "automatik.sh an [HH:MM] | aus | status" in ergebnis.stderr
    assert list(tmp_path.iterdir()) == []


def test_wartet_nach_dem_aufwachen_auf_das_netz(monkeypatch):
    versuche = []

    class Verbindung:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

    def verbinde(*a, **k):
        versuche.append(a)
        if len(versuche) < 3:
            raise OSError("kein Netz")
        return Verbindung()

    monkeypatch.setattr(run.socket, "create_connection", verbinde)
    monkeypatch.setattr(run.time, "sleep", lambda s: None)
    run._warte_auf_netz()
    assert len(versuche) == 3
    versuche.clear()
    monkeypatch.setattr(run.socket, "create_connection", lambda *a, **k: versuche.append(a) or (_ for _ in ()).throw(OSError()))
    run._warte_auf_netz()  # gibt irgendwann auf, statt endlos zu warten
    assert 3 < len(versuche) < 50
