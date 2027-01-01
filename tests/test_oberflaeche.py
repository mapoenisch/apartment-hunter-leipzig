"""Cockpit im echten Browser, mit eigener Datenbank und eigenem Profil auf einem freien Port."""
import json
import threading
from datetime import date
from http.server import ThreadingHTTPServer

import pytest
from playwright.sync_api import expect, sync_playwright

import cockpit
import followup
import profil
import suche
from models import Listing
from storage.db import get_connection, set_listing_status, upsert_listing


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


def wohnung(nr, **felder):
    return Listing(**{"source": "vlw_eg", "external_id": nr, "title": f"Wohnung {nr}", "address": "Teststraße 1, 04103 Leipzig",
                      "stadtteil": "Zentrum-Ost", "kaltmiete": 450.0, "warmmiete": 600.0, "link": f"https://example.org/{nr}",
                      "vermietertyp": "genossenschaft", **felder})


@pytest.fixture
def seite(browser, tmp_path, monkeypatch):
    db = tmp_path / "t.db"
    monkeypatch.setattr(cockpit, "get_connection", lambda: get_connection(db))
    monkeypatch.setattr(cockpit, "build_dashboard", lambda *a, **k: None)
    monkeypatch.setattr(cockpit, "LAUF_INFO", tmp_path / "lauf.json")
    monkeypatch.setattr(cockpit, "LAUF_LOG", tmp_path / "lauf.log")
    monkeypatch.setattr(cockpit, "LAUNCH_ORDNER", tmp_path)
    monkeypatch.setattr(followup, "KALENDER_CACHE", tmp_path / "kalender.json")
    monkeypatch.setattr(profil, "PROFIL_PFAD", tmp_path / "profil.json")
    monkeypatch.setattr(profil, "UNTERLAGEN_DIR", tmp_path / "unterlagen")
    monkeypatch.setattr(profil, "MAPPEN_DIR", tmp_path / "mappen")
    monkeypatch.setattr(suche, "lade", lambda: dict(suche.STANDARD))
    mails = []
    monkeypatch.setattr(profil, "oeffne_mail", lambda w, an, **k: mails.append(an) or {"ok": True})
    with get_connection(db) as conn:
        upsert_listing(conn, wohnung("1", kontakt_email="info@vlw-eg.de", verfuegbar_ab=date(2027, 2, 1)))
        upsert_listing(conn, wohnung("2", source="bgl"))
        upsert_listing(conn, wohnung("3"))
        upsert_listing(conn, wohnung("4"))
        set_listing_status(conn, 4, "beworben")
        conn.execute("UPDATE listings SET fehlt_laeufe = 2, zuletzt_gesehen = '2026-12-30T08:00:00' WHERE id IN (3, 4)")

    server = ThreadingHTTPServer(("127.0.0.1", 0), cockpit.Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    page = browser.new_page()
    page.set_default_timeout(5000)
    fehler = []
    page.on("pageerror", lambda e: fehler.append(str(e)))
    page.basis, page.mails, page.profil = f"http://127.0.0.1:{server.server_port}/", mails, tmp_path / "profil.json"
    yield page
    page.close()
    server.shutdown()
    server.server_close()
    assert fehler == []


def test_ergebnisse_zeigen_einzugsdatum_und_offline_marke(seite):
    seite.goto(seite.basis + "#ergebnisse")
    zeilen = seite.locator("#tbody tr")
    expect(zeilen).to_have_count(3)
    expect(zeilen.filter(has_text="Wohnung 1")).to_contain_text("frei ab 01.02.2027")
    expect(zeilen.filter(has_text="Wohnung 4")).to_contain_text("nicht mehr online zuletzt gesehen am 30.12.2026")
    seite.select_option("#f-status", "neu")
    expect(zeilen).to_have_count(2)
    seite.select_option("#f-status", "alle")
    expect(zeilen).to_have_count(4)


def test_anfrage_mit_bekannter_adresse(seite):
    seite.goto(seite.basis + "#ergebnisse")
    seite.click('[data-mail="1"]')
    expect(seite.locator("#m-an")).to_have_value("info@vlw-eg.de")
    seite.fill("#m-an", "andere@vlw-eg.de")
    seite.click("#m-los")
    expect(seite.locator("#dialog")).not_to_be_visible()
    assert seite.mails == ["andere@vlw-eg.de"]


def test_anfrage_ohne_adresse_verweist_auf_das_inserat(seite):
    seite.goto(seite.basis + "#ergebnisse")
    seite.click('[data-mail="2"]')
    expect(seite.locator("#m-an")).to_have_value("")
    expect(seite.locator("#dialog")).to_contain_text(
        "Diese Quelle nennt keine Mailadresse. Nutze das Kontaktformular im Inserat.")
    assert seite.locator("#dialog a", has_text="Inserat öffnen").get_attribute("href") == "https://example.org/2"


def im_profil_tippen(seite):
    """Erst Ergebnisse, dann Profil: So gibt es einen Eintrag für die Zurück-Taste."""
    seite.goto(seite.basis + "#ergebnisse")
    expect(seite.locator("#tbody tr").first).to_be_visible()
    seite.click('#nav a[data-view="profil"]')
    seite.fill('#p-form [name="vorname"]', "Kim")


WECHSEL = {
    "klick": lambda s: s.click('#nav a[data-view="finden"]'),
    "zurueck": lambda s: s.evaluate("history.back()"),
    "tastatur": lambda s: (s.evaluate("document.activeElement.blur()"), s.keyboard.press("2")),
}


@pytest.mark.parametrize("weg", WECHSEL)
@pytest.mark.parametrize("bleiben", ["knopf", "escape"])
def test_hier_bleiben_erhaelt_adresse_und_eingaben(seite, weg, bleiben):
    im_profil_tippen(seite)
    WECHSEL[weg](seite)
    expect(seite.locator("#bestaetigen")).to_be_visible()
    if bleiben == "knopf":
        seite.click("#bestaetigen button:text-is('Hier bleiben')")
    else:
        seite.keyboard.press("Escape")
    expect(seite.locator("#bestaetigen")).not_to_be_visible()
    assert seite.url.endswith("#profil")
    expect(seite.locator('#p-form [name="vorname"]')).to_have_value("Kim")
    expect(seite.locator('#nav a[aria-current="page"]')).to_have_attribute("data-view", "profil")


@pytest.mark.parametrize("weg,ziel", [("klick", "finden"), ("zurueck", "ergebnisse"), ("tastatur", "finden")])
def test_verwerfen_wechselt_ohne_zu_speichern(seite, weg, ziel):
    im_profil_tippen(seite)
    WECHSEL[weg](seite)
    seite.click("#bestaetigen button:text-is('Verwerfen')")
    expect(seite.locator('#nav a[aria-current="page"]')).to_have_attribute("data-view", ziel)
    assert seite.url.endswith("#" + ziel)
    assert not seite.profil.exists()


def test_speichern_wechselt_danach(seite):
    im_profil_tippen(seite)
    WECHSEL["klick"](seite)
    seite.click("#bestaetigen button:text-is('Speichern')")
    expect(seite.locator('#nav a[aria-current="page"]')).to_have_attribute("data-view", "finden")
    assert json.loads(seite.profil.read_text(encoding="utf-8"))["vorname"] == "Kim"


def test_fehler_beim_speichern_bleibt_im_profil(seite):
    im_profil_tippen(seite)
    seite.fill('#p-form [name="email"]', "kim@ungueltig")
    WECHSEL["klick"](seite)
    seite.click("#bestaetigen button:text-is('Speichern')")
    expect(seite.locator(".toast.fehler")).to_be_visible()
    assert seite.url.endswith("#profil")
    expect(seite.locator('#p-form [name="vorname"]')).to_have_value("Kim")


def test_ohne_aenderung_keine_rueckfrage(seite):
    im_profil_tippen(seite)
    seite.fill('#p-form [name="vorname"]', "")
    WECHSEL["klick"](seite)
    expect(seite.locator('#nav a[aria-current="page"]')).to_have_attribute("data-view", "finden")


def test_ende_eines_suchlaufs_verwirft_keine_eingaben(seite):
    im_profil_tippen(seite)
    seite.evaluate("route()")  # so zeichnet das Cockpit nach einem Suchlauf neu
    expect(seite.locator('#p-form [name="vorname"]')).to_have_value("Kim")
    expect(seite.locator("#bestaetigen")).not_to_be_visible()


@pytest.mark.parametrize("geaendert", [True, False])
def test_browser_warnt_beim_schliessen(seite, geaendert):
    im_profil_tippen(seite)
    if not geaendert:
        seite.click("#p-speichern")
        expect(seite.locator("#p-ungespeichert")).not_to_be_visible()
    warnungen = []
    seite.on("dialog", lambda d: (warnungen.append(d.type), d.accept()))
    seite.reload()
    assert warnungen == (["beforeunload"] if geaendert else [])


def test_dashboard_zeigt_stand_der_automatik(seite, tmp_path):
    seite.goto(seite.basis + "#dashboard")
    expect(seite.locator(".automatik")).to_contain_text("Automatische Suche: aus")
    expect(seite.locator(".automatik code")).to_contain_text("starter/automatik.sh")
    import plistlib
    (tmp_path / "de.apartmenthunter.suche.plist").write_bytes(plistlib.dumps({
        "ProgramArguments": ["python", str(cockpit.BASIS / "run.py")], "StartCalendarInterval": {"Hour": 8, "Minute": 0}}))
    seite.reload()
    expect(seite.locator(".automatik")).to_have_text("Automatische Suche: täglich 08:00")


def test_dashboard_vertraegt_ein_noch_laufendes_altes_cockpit(seite, monkeypatch):
    """Nach einem Update liefert der laufende Server schon die neue Oberfläche, aber noch die alten Daten."""
    neu = cockpit.uebersicht_api
    monkeypatch.setattr(cockpit, "uebersicht_api", lambda: {
        k: v for k, v in neu().items() if k not in ("automatik", "nicht_mehr_online")})
    seite.goto(seite.basis + "#dashboard")
    expect(seite.locator(".hero")).to_contain_text("2 neue Wohnungen warten auf dich.")
    expect(seite.locator(".automatik")).to_have_text("Das Cockpit läuft noch mit einem alten Stand. Bitte neu starten.")
