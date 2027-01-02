"""Dateizugriffe bleiben in ihrem Ordner, und die E-Mail-Prüfung bleibt schnell."""

import threading
import time
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

import cockpit
import followup
import profil


@pytest.fixture
def ablage(tmp_path, monkeypatch):
    basis = tmp_path.resolve()
    unterlagen = basis / "data" / "unterlagen"
    unterlagen.mkdir(parents=True)
    (basis / "geheim.txt").write_text("geheim")
    (basis / "data2").mkdir()
    (basis / "data2" / "x.pdf").write_text("x")
    monkeypatch.setattr(profil, "BASIS", basis)
    monkeypatch.setattr(profil, "UNTERLAGEN_DIR", unterlagen)
    monkeypatch.setattr(profil, "PROFIL_PFAD", basis / "data" / "profil.json")
    return basis


@pytest.mark.parametrize("rel", ["../geheim.txt", "geheim.txt", "data/../geheim.txt", "/etc/hosts",
                                 "data2/x.pdf", "data/a\0b.pdf", "data", ""])
def test_pfad_ausserhalb_von_data_wird_abgelehnt(ablage, rel):
    with pytest.raises(ValueError):
        profil.sicherer_pfad(rel)


def test_verknuepfung_nach_draussen_wird_abgelehnt(ablage):
    (ablage / "data" / "link.txt").symlink_to(ablage / "geheim.txt")
    with pytest.raises(ValueError):
        profil.sicherer_pfad("data/link.txt")


def test_hochladen_bleibt_in_der_kategorie_und_ueberschreibt_nichts(ablage):
    erste = profil.lade_hoch("schufa", "../../../boese.pdf", b"1")
    zweite = profil.lade_hoch("schufa", "../../../boese.pdf", b"2")
    assert erste["pfad"] == "data/unterlagen/schufa/boese.pdf"
    assert zweite["pfad"] == "data/unterlagen/schufa/boese_2.pdf"
    assert profil.sicherer_pfad(erste["pfad"]).read_bytes() == b"1"


@pytest.mark.parametrize("kategorie", ["../mappen", "", "unbekannt"])
def test_hochladen_nur_in_bekannte_kategorien(ablage, kategorie):
    with pytest.raises(ValueError, match="Unbekannte Kategorie"):
        profil.lade_hoch(kategorie, "a.pdf", b"1")


def test_loeschen_nur_in_unterlagen(ablage):
    (ablage / "data" / "profil.json").write_text("{}")
    with pytest.raises(ValueError, match="Nur Unterlagen"):
        profil.loesche("data/profil.json")


def test_import_bleibt_im_importordner(tmp_path):
    ordner = tmp_path.resolve() / "importe"
    ziel = followup.speichere_import("../../boese.txt", b"hallo", ordner)
    assert ziel.parent == ordner
    assert followup.text_aus_datei(ziel) == "hallo"


def test_webserver_liefert_nur_dateien_aus_app():
    server = ThreadingHTTPServer(("127.0.0.1", 0), cockpit.Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"
    try:
        assert urllib.request.urlopen(url + "/").status == 200
        with pytest.raises(urllib.error.HTTPError) as fehler:
            urllib.request.urlopen(url + "/../cockpit.py")
        assert fehler.value.code == 403
    finally:
        server.shutdown()
        server.server_close()


@pytest.mark.parametrize("email", ["a@b.de", "vor.nach+x@mail.firma.co.uk", ""])
def test_gueltige_email(ablage, email):
    assert profil.speichere_profil({"email": email})["profil"]["email"] == email


@pytest.mark.parametrize("email", ["a@b", "a b@c.de", "a@@b.de", "a@b..de", "a@b.de.", "@b.de", "a@.de", "ab.de"])
def test_ungueltige_email(ablage, email):
    with pytest.raises(ValueError):
        profil.speichere_profil({"email": email})


def test_email_pruefung_bleibt_bei_langer_eingabe_schnell(ablage):
    start = time.perf_counter()
    with pytest.raises(ValueError):
        profil.speichere_profil({"email": "!@" + "!." * 20_000 + "@"})
    assert time.perf_counter() - start < 1
