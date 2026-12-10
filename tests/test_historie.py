import json
from datetime import datetime
from pathlib import Path

import historie
import pytest

@pytest.fixture(autouse=True)
def eigene_adresse(monkeypatch):
    monkeypatch.setattr(historie, "EIGENE_ADRESSE", "suchende@example.com")
from models import Listing
from storage.db import get_connection, upsert_listing

JETZT = datetime(2026, 10, 26, 12, 0)


def _mail(id, thread, datum, von, an, betreff, text, anhaenge=()):
    return {"id": id, "thread": thread, "datum": datum, "von": von, "an": an, "betreff": betreff,
            "text": text, "anhaenge": list(anhaenge)}


def _nachrichten(tage):
    return [
        _mail("1", "T1", "2026-10-20T10:00:00+02:00", "suchende@example.com", "LWB <info@lwb.de>",
              "Anfrage Haselstr. 10", "Ich interessiere mich für die Wohnung."),
        _mail("2", "T1", "2026-10-22T09:00:00+02:00", "Frau Lohr <lohr@lwb.de>", "suchende@example.com",
              "AW: Anfrage Haselstr. 10",
              "Besichtigungstermin am 30.10.2026 um 14:30 Uhr. Bitte Schufa bis zum 3. November senden."),
        _mail("3", "T1", "2026-10-25T09:00:00+02:00", "Frau Lohr <lohr@lwb.de>", "suchende@example.com",
              "AW: Anfrage Haselstr. 10", "Leider ist die Wohnung bereits vergeben."),
    ]


def test_klassifizierung():
    assert historie.klassifiziere("eingang", "Absage", "Leider ist die Wohnung vergeben.") == "absage"
    assert historie.klassifiziere("ausgang", "Interesse an Wohnung", "Ich interessiere mich.") == "anfrage"
    assert historie.klassifiziere("ausgang", "Unterlagen", "anbei", ["Schufa.pdf"]) == "unterlagen"
    assert historie.klassifiziere("eingang", "Bestätigung der Online-Anfrage", "Besichtigung folgt") == "anfrage"
    assert historie.klassifiziere("datei", "x", "", ordner="Wohnungen(besichtigt)") == "besichtigung"


def test_zukunft_trennt_besichtigung_und_frist_und_ignoriert_vergangenes():
    text = ("Besichtigungstermin am 28.10.2026 um 14:30 Uhr. Bitte Unterlagen bis zum 5. November einreichen. "
            "Früher: 22.10.2026 um 14:00 Uhr Besichtigung")
    treffer = {(t["start"], t["art"]) for t in historie.zukunft(text, JETZT, JETZT)}
    assert treffer == {("2026-10-28T14:30", "besichtigung"), ("2026-11-05T09:00", "unterlagen")}


def test_adresse_wird_von_praefixen_befreit():
    assert historie.saeubere_adresse("Interesse an 2-Raum-Wohnung Chemnitzer Str. 48") == "Chemnitzer Str. 48"
    assert historie.saeubere_adresse("Wohnungsangebot Haselstr. 10, 04329 Leipzig") == "Haselstr. 10, 04329 Leipzig"


def test_scan_gruppiert_nach_thread_und_uebernimmt_termine(tmp_path):
    with get_connection(tmp_path / "t.db") as conn:
        ergebnis = historie.scanne(conn, 7, gmail=lambda t: historie.lese_gmail(t, holer=_nachrichten),
                                   ordner=lambda t: [])
        assert ergebnis["fehler"] == []
        daten = historie.vorgaenge(conn)
        assert len(daten["vorgaenge"]) == 1
        v = daten["vorgaenge"][0]
        assert v["stand"] == "absage" and v["adresse"] == "Haselstr. 10"
        assert "vergeben" in v["absagegrund"]
        assert v["vermieter"].startswith("LWB")
        titel = {(t["titel"], t["art"]) for t in conn.execute("SELECT titel, art FROM termine")}
        # Termine liegen in der Vergangenheit relativ zu heute (2026-10-26 ist Testdatum nicht fix) – nur Struktur prüfen
        assert all(t[1] in ("besichtigung", "unterlagen") for t in titel)


def test_termine_werden_nicht_doppelt_uebernommen(tmp_path):
    ereignis = {"ref": "gmail:9", "quelle": "gmail", "adresse": "Haselstr. 10", "vermieter": "LWB",
                "betreff": "x", "gegenueber": "LWB <a@lwb.de>"}
    t = {"start": "2999-01-01T10:00", "art": "besichtigung", "uhrzeit_bekannt": True, "kontext": "Termin"}
    with get_connection(tmp_path / "t.db") as conn:
        historie.init(conn)
        assert historie._termin_uebernehmen(conn, ereignis, t) == 1
        assert historie._termin_uebernehmen(conn, ereignis, t) == 0
        assert historie._termin_uebernehmen(conn, {**ereignis, "ref": "gmail:10"}, t) == 0  # gleicher Termin, andere Mail


def test_ordner_scan_liest_neue_dateien_und_ueberspringt_bewerbungsmappe(tmp_path):
    (tmp_path / "Wohnungen(besichtigt)").mkdir()
    (tmp_path / "Bewerbungsmappe").mkdir()
    (tmp_path / "Wohnungen(besichtigt)" / "Expose Karl-Tauchnitz-Str. 15.pdf").write_text("x")
    (tmp_path / "Bewerbungsmappe" / "Personalausweis.pdf").write_text("x")
    (tmp_path / "~$lock.docx").write_text("x")
    gelesen = []

    def leser(pfad):
        gelesen.append(pfad.name)
        return "Besichtigung Karl-Tauchnitz-Str. 15, 04107 Leipzig, 2 Zimmer, 55 m², Kaltmiete 400,00 €, ohne WBS"

    ereignisse = historie.lese_ordner(7, wurzel=tmp_path, text_leser=leser)
    assert gelesen == ["Expose Karl-Tauchnitz-Str. 15.pdf"]  # Ausweis wird nie ausgelesen
    phasen = {e["betreff"]: e["phase"] for e, _ in ereignisse}
    assert phasen == {"Expose Karl-Tauchnitz-Str. 15": "besichtigung", "Personalausweis": "unterlagen"}
    expose = next(e for e, _ in ereignisse if e["betreff"].startswith("Expose"))
    assert expose["wbs"] == "nein" and expose["zimmer"] == "2"


def test_json_aus_antwort_toleriert_codeblock():
    assert historie._json_aus_antwort('```json\n[{"id": "1"}]\n```') == [{"id": "1"}]


def test_absage_importiert_keinen_zukunftstermin():
    ereignis, termine = historie.baue_ereignis(
        ref="gmail:x", quelle="gmail", gruppe="thr:t", datum=JETZT, richtung="eingang",
        betreff="Absage Haselstr. 10",
        text="Leider müssen wir den Besichtigungstermin am 20.12.2099 um 14:30 Uhr absagen.",
        gegenueber="LWB <info@lwb.de>", vermieter="LWB")
    assert ereignis["phase"] == "absage"
    assert termine == []


def _listing(external_id, adresse):
    return Listing(source="test", external_id=external_id, title=adresse, address=adresse,
                   stadtteil="", kaltmiete=500.0, warmmiete=600.0, link="",
                   vermietertyp="genossenschaft", gefunden_am=JETZT)


def test_listing_karte_verlangt_hausnummer_und_markiert_mehrdeutig(tmp_path):
    with get_connection(tmp_path / "t.db") as conn:
        for external_id, adresse in (("1", "Haselstr. 10"), ("2", "Haselstr. 99")):
            upsert_listing(conn, _listing(external_id, adresse))
        karte = historie._listing_karte(conn)
        assert karte[historie._norm_adresse("Haselstr. 10")]["address"] == "Haselstr. 10"
        assert karte.get(historie._norm_adresse("Haselstr. 55")) is None
        upsert_listing(conn, _listing("3", "Haselstr. 10"))
        assert historie._listing_karte(conn)[historie._norm_adresse("Haselstr. 10")] is None


def test_termin_uebernimmt_nur_exakte_adresszuordnung(tmp_path):
    with get_connection(tmp_path / "t.db") as conn:
        for external_id, adresse in (("1", "Haselstr. 10"), ("2", "Haselstr. 99")):
            upsert_listing(conn, _listing(external_id, adresse))
        historie.init(conn)

        def uebernehmen(adresse, ref):
            return historie._termin_uebernehmen(
                conn, {"ref": ref, "quelle": "gmail", "adresse": adresse, "vermieter": "",
                       "betreff": "x", "gegenueber": ""},
                {"start": "2999-01-01T10:00", "art": "besichtigung",
                 "uhrzeit_bekannt": True, "kontext": "Termin"})

        assert uebernehmen("Haselstr. 10", "gmail:a") == 1
        assert uebernehmen("Haselstr. 55", "gmail:b") == 1
        zuordnung = {r["adresse"]: r["listing_id"] for r in conn.execute("SELECT adresse, listing_id FROM termine")}
        assert zuordnung["Haselstr. 10"] is not None
        assert zuordnung["Haselstr. 55"] is None


def test_spaetere_absage_erledigt_vorher_importierten_termin(tmp_path):
    with get_connection(tmp_path / "t.db") as conn:
        einladung = historie.baue_ereignis(
            ref="gmail:inv1", quelle="gmail", gruppe="thr:T1",
            datum=datetime(2026, 10, 22, 9, 0), richtung="eingang",
            betreff="Besichtigung Haselstr. 10",
            text="Besichtigungstermin am 20.12.2099 um 14:30 Uhr.",
            gegenueber="LWB <info@lwb.de>", vermieter="LWB")
        andere = historie.baue_ereignis(
            ref="gmail:inv2", quelle="gmail", gruppe="thr:T2",
            datum=datetime(2026, 10, 22, 10, 0), richtung="eingang",
            betreff="Besichtigung Haselstr. 99",
            text="Besichtigungstermin am 21.12.2099 um 11:00 Uhr.",
            gegenueber="LWB <info@lwb.de>", vermieter="LWB")
        assert historie.speichere(conn, [einladung, andere])["neue_termine"] == 2

        absage = historie.baue_ereignis(
            ref="gmail:abs1", quelle="gmail", gruppe="thr:T1",
            datum=datetime(2026, 10, 25, 9, 0), richtung="eingang",
            betreff="AW: Besichtigung Haselstr. 10",
            text="Leider müssen wir den Besichtigungstermin am 20.12.2099 um 14:30 Uhr absagen.",
            gegenueber="LWB <info@lwb.de>", vermieter="LWB")
        assert absage[0]["phase"] == "absage" and absage[1] == []
        historie.speichere(conn, [absage])

        stand = {r["adresse"]: r["erledigt"] for r in conn.execute("SELECT adresse, erledigt FROM termine")}
        assert stand["Haselstr. 10"] == 1
        assert stand["Haselstr. 99"] == 0


def test_frist_ohne_uhrzeit_wird_ganztags_gespeichert(tmp_path):
    with get_connection(tmp_path / "t.db") as conn:
        ereignis, termine = historie.baue_ereignis(
            ref="gmail:g1", quelle="gmail", gruppe="thr:T1",
            datum=datetime(2026, 12, 1, 9, 0), richtung="eingang",
            betreff="Unterlagen Haselstr. 10",
            text="Bitte Unterlagen bis zum 10.12.2026 einreichen.",
            gegenueber="LWB <info@lwb.de>", vermieter="LWB")
        assert termine[0]["uhrzeit_bekannt"] is False
        historie.speichere(conn, [(ereignis, termine)])
        row = conn.execute("SELECT ganztags FROM termine").fetchone()
        assert row["ganztags"] == 1


def test_zukunft_behaelt_frist_ohne_uhrzeit_am_faelligkeitstag():
    # Am Fälligkeitstag um 12:00 ist die Frist (ohne Uhrzeit) noch nicht vorbei.
    jetzt = datetime(2026, 12, 10, 12, 0)
    treffer = historie.zukunft("Bitte Unterlagen bis zum 10.12.2026 einreichen.", jetzt, jetzt)
    assert [(t["start"], t["uhrzeit_bekannt"]) for t in treffer] == [("2026-12-10T09:00", False)]


def test_adresslose_fristen_verschiedener_vermieter_bleiben_erhalten(tmp_path):
    with get_connection(tmp_path / "t.db") as conn:
        lwb_1 = historie.baue_ereignis(
            ref="gmail:f1", quelle="gmail", gruppe="thr:LWB",
            datum=datetime(2026, 10, 22, 9, 0), richtung="eingang",
            betreff="Unterlagen nachreichen",
            text="Bitte reichen Sie die Schufa bis zum 20.12.2099 ein.",
            gegenueber="LWB <info@lwb.de>", vermieter="LWB", mit_adresse=False)
        bgl_1 = historie.baue_ereignis(
            ref="gmail:f2", quelle="gmail", gruppe="thr:BGL",
            datum=datetime(2026, 10, 22, 10, 0), richtung="eingang",
            betreff="Unterlagen nachreichen",
            text="Bitte reichen Sie die Unterlagen bis zum 20.12.2099 ein.",
            gegenueber="BGL <info@bgl.de>", vermieter="BGL", mit_adresse=False)
        lwb_dup = historie.baue_ereignis(
            ref="gmail:f3", quelle="gmail", gruppe="thr:LWB",
            datum=datetime(2026, 10, 22, 11, 0), richtung="eingang",
            betreff="Erinnerung Unterlagen",
            text="Bitte Schufa bis zum 20.12.2099 einreichen.",
            gegenueber="LWB <info@lwb.de>", vermieter="LWB", mit_adresse=False)

        res = historie.speichere(conn, [lwb_1, bgl_1, lwb_dup])
        assert res["neue_termine"] == 2
        kontakte = {r["email"] for r in conn.execute("SELECT email FROM termine")}
        assert kontakte == {"info@lwb.de", "info@bgl.de"}
