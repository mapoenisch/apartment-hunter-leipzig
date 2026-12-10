import json
from datetime import datetime
from urllib.parse import unquote

import pytest

import followup
import profil
import suche
from models import Listing
from storage.db import get_connection, upsert_listing


def _row(**kw):
    basis = {"address": "Teststr. 1, 04277 Leipzig", "stadtteil": "Connewitz", "zimmer": 2.0,
             "kaltmiete": 400.0, "warmmiete": 550.0, "wbs_pflicht": 0}
    return {**basis, **kw}


def test_standard_einstellungen_lassen_alles_durch():
    assert suche.ausschlussgrund(_row(), suche.STANDARD) is None


@pytest.mark.parametrize("aenderung, row", [
    ({"plz": ["04229"]}, _row()),
    ({"ortsteile": ["Plagwitz"]}, _row()),
    ({"zimmer_min": 3}, _row()),
    ({"warm_max": 500}, _row()),
    ({"kalt_min": 450}, _row()),
    ({"wbs": "ja"}, _row()),
    ({"wbs": "nein"}, _row(wbs_pflicht=1)),
])
def test_filter_sortiert_unpassendes_aus(aenderung, row):
    assert suche.ausschlussgrund(row, {**suche.STANDARD, **aenderung})


def test_unbekannte_werte_werden_nicht_aussortiert():
    e = {**suche.STANDARD, "zimmer_min": 3, "plz": ["04229"]}
    assert suche.ausschlussgrund(_row(zimmer=None, address="Teststr. 1"), e) is None


def test_sammel_stadtteil_passt_wenn_ein_teil_gewaehlt():
    e = {**suche.STANDARD, "ortsteile": ["Grünau-Ost"]}
    assert suche.ausschlussgrund(_row(stadtteil="Schönau/Grünau-Ost"), e) is None


def test_pruefe_lehnt_von_groesser_bis_ab():
    with pytest.raises(ValueError):
        suche.pruefe({**suche.STANDARD, "zimmer_min": 4, "zimmer_max": 2})


def test_speichern_und_laden(tmp_path):
    pfad = tmp_path / "s.json"
    suche.speichere({**suche.STANDARD, "plz": "04277, 04229", "warm_max": "700"}, pfad)
    geladen = suche.lade(pfad)
    assert geladen["plz"] == ["04229", "04277"] and geladen["warm_max"] == 700


def test_pruefe_lehnt_andere_stadt_ab():
    with pytest.raises(ValueError, match="nur Leipzig"):
        suche.pruefe({**suche.STANDARD, "stadt": "Dresden"})


def test_lade_begrenzt_stadt_auf_unterstuetzte_stadt(tmp_path):
    pfad = tmp_path / "s.json"
    pfad.write_text(json.dumps({**suche.STANDARD, "stadt": "Dresden"}, ensure_ascii=False), encoding="utf-8")
    assert suche.lade(pfad)["stadt"] == "Leipzig"


def test_extrahiere_liest_kerndaten():
    text = ("Betreff: Besichtigung\nGern laden wir Sie am 21.10.2026 um 17:30 Uhr ein.\n"
            "Selliner Straße 1, 04207 Leipzig. 2 Zimmer, 48,5 m², Kaltmiete 380,00 €\n"
            "Ansprechpartnerin: Frau Müller, Tel. 0341 992 1234, vermietung@lwb.de")
    d = followup.extrahiere(text)
    assert d["adresse"] == "Selliner Straße 1, 04207 Leipzig"
    assert (d["datum"], d["uhrzeit"]) == ("2026-10-21", "17:30")
    assert d["emails"] == ["vermietung@lwb.de"] and d["telefone"] == ["0341 992 1234"]
    assert d["details"]["Kaltmiete €"] == "380,00" and d["details"]["Zimmer"] == "2"


def test_datum_mit_monatsnamen():
    assert followup.extrahiere("Termin am 3. November 2026")["datum"] == "2026-11-03"


def test_kalender_ausgabe_parsen():
    us, rs = "\x1f", "\x1e"
    satz = us.join(["uid1", "Besichtigung", "2026", "10", "21", str(17 * 3600 + 1800),
                    "2026", "10", "21", str(18 * 3600 + 1800), "Selliner Str. 1", "Notiz"])
    events = followup.parse_kalender_ausgabe(satz + rs)
    assert events[0]["start"] == "2026-10-21T17:30" and events[0]["ort"] == "Selliner Str. 1"
    assert followup.parse_kalender_ausgabe("KEIN_KALENDER\n") is None


def _listing():
    return Listing(source="vlw_eg", external_id="1", title="Schöne Wohnung", address="Musterstraße 1",
                   stadtteil="Connewitz", kaltmiete=400.0, link="https://example.com/1",
                   vermietertyp="genossenschaft", gefunden_am=datetime(2026, 9, 22))


def test_termin_anlegen_setzt_status_und_kalender(tmp_path):
    aufrufe = []
    with get_connection(db_path=tmp_path / "t.db") as conn:
        upsert_listing(conn, _listing())
        r = followup.termin_anlegen(conn, {"titel": "Besichtigung", "start": "2026-10-21T17:30", "listing_id": 1,
                                           "telefon": "0341 1"}, calendar_creator=lambda **kw: aufrufe.append(kw))
        assert r["ok"] and aufrufe[0]["start"] == datetime(2026, 10, 21, 17, 30)
        assert "0341 1" in aufrufe[0]["notes"]
        assert conn.execute("SELECT status FROM listings WHERE id=1").fetchone()[0] == "besichtigung"
        assert len(followup.termine(conn)) == 1


def test_termin_kalenderfehler_speichert_nichts(tmp_path):
    def kaputt(**kw):
        raise RuntimeError("kein Zugriff")
    with get_connection(db_path=tmp_path / "t.db") as conn:
        with pytest.raises(RuntimeError):
            followup.termin_anlegen(conn, {"titel": "X", "start": "2026-10-21T17:30"}, calendar_creator=kaputt)
        assert followup.termine(conn) == []


def test_ganztags_frist_bleibt_am_faelligkeitstag_kommend(tmp_path):
    basis = {"titel": "Frist", "art": "unterlagen", "erledigt": 0, "start": "2026-12-10T09:00"}
    assert followup.ist_kommend({**basis, "ganztags": 1}, "2026-12-10T12:00")
    assert not followup.ist_kommend({**basis, "ganztags": 1}, "2026-12-11T08:00")
    assert not followup.ist_kommend({**basis, "ganztags": 0}, "2026-12-10T09:01")
    assert followup.ist_kommend({**basis, "ganztags": 1, "erledigt": 1}, "2026-12-10T08:00") is False


def test_mail_link_nutzt_vorlage(monkeypatch):
    monkeypatch.setattr(profil, "lade_profil", lambda: {**profil.PROFIL_STANDARD, "vorname": "die nutzende Person", "nachname": "P"})
    link = unquote(profil.mail_link({"title": "2-Raum", "address": "Musterstr. 1", "link": "https://x.de"}))
    assert link.startswith("mailto:?subject=Mietanfrage: 2-Raum")
    assert "Musterstr. 1" in link and "die nutzende Person P" in link and "https://x.de" in link


def test_import_waehlt_gegenpartei_bei_gesendeter_eml(tmp_path, monkeypatch):
    monkeypatch.setattr(followup, "IMPORT_DIR", tmp_path)
    monkeypatch.setattr(profil, "lade_profil", lambda: {**profil.PROFIL_STANDARD, "email": "ich@example.com"})
    eml = (
        b"From: Ich <ich@example.com>\r\n"
        b"To: Vermieter <vermieter@lwb.de>\r\n"
        b"Subject: Besichtigung Haselstr. 10\r\n"
        b"\r\n"
        b"Wir sehen uns am 20.12.2099 um 14:30 Uhr.\r\n"
    )
    with get_connection(db_path=tmp_path / "t.db") as conn:
        res = followup.importiere(conn, "gesendet.eml", eml)
        assert res["felder"]["emails"][0] == "vermieter@lwb.de"
        assert "ich@example.com" not in res["felder"]["emails"]
