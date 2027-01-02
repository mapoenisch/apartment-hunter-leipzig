"""Follow-up: Termine (eigene Tabelle in der SQLite-DB), Kopie des Apple-
Kalenders „Wohnungssuche“ und Import gesendeter E-Mails/Exposés (PDF, PNG,
JPG, EML) mit Auslesen der wichtigsten Angaben.
"""

from __future__ import annotations

import email
import json
import os
import re
import subprocess
from datetime import datetime, timedelta
from email import policy
from pathlib import Path

from calendar_integration import DEFAULT_CALENDAR_NAME, _escape_applescript_string, create_event
from pfade import innerhalb

BASIS = Path(__file__).resolve().parent
IMPORT_DIR = BASIS / "data" / "importe"
KALENDER_CACHE = BASIS / "data" / "kalender_cache.json"
OCR_QUELLE = BASIS / "werkzeuge" / "ocr.swift"
OCR_BINARY = BASIS / "data" / ".ocr"

SCHEMA = """
CREATE TABLE IF NOT EXISTS termine (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    listing_id INTEGER,
    titel TEXT NOT NULL,
    start TEXT NOT NULL,
    dauer_min INTEGER NOT NULL DEFAULT 60,
    art TEXT NOT NULL DEFAULT 'besichtigung',
    adresse TEXT,
    kontakt TEXT,
    email TEXT,
    telefon TEXT,
    details TEXT,
    notizen TEXT,
    quelle_datei TEXT,
    im_kalender INTEGER NOT NULL DEFAULT 0,
    erledigt INTEGER NOT NULL DEFAULT 0,
    ganztags INTEGER NOT NULL DEFAULT 0,
    erstellt_am TEXT NOT NULL
);
"""

ARTEN = ("besichtigung", "nachfassen", "unterlagen", "sonstiges")
ERLAUBTE_ENDUNGEN = {".pdf", ".png", ".jpg", ".jpeg", ".heic", ".eml", ".txt"}

MONATE = {
    "januar": 1, "jan": 1, "februar": 2, "feb": 2, "märz": 3, "maerz": 3, "mär": 3, "april": 4, "apr": 4,
    "mai": 5, "juni": 6, "jun": 6, "juli": 7, "jul": 7, "august": 8, "aug": 8, "september": 9, "sep": 9,
    "sept": 9, "oktober": 10, "okt": 10, "november": 11, "nov": 11, "dezember": 12, "dez": 12,
}


def init(conn) -> None:
    conn.execute(SCHEMA)
    spalten = [r[1] for r in conn.execute("PRAGMA table_info(termine)")]
    if "quelle_ref" not in spalten:
        conn.execute("ALTER TABLE termine ADD COLUMN quelle_ref TEXT")  # Herkunft automatisch übernommener Termine
    if "ganztags" not in spalten:
        conn.execute("ALTER TABLE termine ADD COLUMN ganztags INTEGER NOT NULL DEFAULT 0")  # Frist ohne Uhrzeit
        # Bestehende Fristen ohne Uhrzeit (immer 09:00) gelten für den ganzen Tag.
        conn.execute("UPDATE termine SET ganztags = 1 WHERE notizen LIKE '%Uhrzeit nicht angegeben%'")


# ------------------------------------------------------------
# Termine
# ------------------------------------------------------------

def termine(conn) -> list[dict]:
    init(conn)
    zeilen = conn.execute(
        """SELECT t.*, l.title AS listing_titel FROM termine t
           LEFT JOIN listings l ON l.id = t.listing_id ORDER BY t.start"""
    ).fetchall()
    return [dict(z) for z in zeilen]


def ist_kommend(termin: dict, jetzt: str | None = None) -> bool:
    """Offener Termin, der noch nicht vorbei ist. Fristen ohne Uhrzeit (ganztags) laufen bis Tagesende."""
    if termin["erledigt"]:
        return False
    jetzt = jetzt or datetime.now().isoformat(timespec="minutes")
    if termin["start"] >= jetzt:
        return True
    return bool(termin.get("ganztags")) and termin["start"][:10] == jetzt[:10]


def _parse_start(wert: str) -> datetime:
    try:
        return datetime.fromisoformat(wert)
    except (TypeError, ValueError):
        raise ValueError("Datum und Uhrzeit ausfüllen") from None


def termin_anlegen(conn, daten: dict, calendar_creator=create_event) -> dict:
    """Legt einen Termin in der DB an und – wenn gewünscht – im Apple-Kalender.
    Scheitert der Kalendereintrag, wird nichts gespeichert (wie track.py)."""
    init(conn)
    titel = (daten.get("titel") or "").strip()
    if not titel:
        raise ValueError("Titel fehlt")
    start = _parse_start(daten.get("start"))
    art = daten.get("art") or "besichtigung"
    if art not in ARTEN:
        raise ValueError("Unbekannte Terminart")
    dauer = int(daten.get("dauer_min") or 60)
    listing_id = daten.get("listing_id") or None
    if listing_id is not None:
        listing_id = int(listing_id)
        if conn.execute("SELECT 1 FROM listings WHERE id = ?", (listing_id,)).fetchone() is None:
            raise ValueError(f"Keine Wohnung mit Nr. {listing_id}")
    felder = {k: (daten.get(k) or "").strip() for k in ("adresse", "kontakt", "email", "telefon", "notizen", "quelle_datei")}
    details = daten.get("details") or {}

    im_kalender = bool(daten.get("kalender", True))
    if im_kalender:
        notiz = "\n".join(
            x for x in (
                felder["kontakt"] and f"Kontakt: {felder['kontakt']}",
                felder["telefon"] and f"Tel.: {felder['telefon']}",
                felder["email"] and f"E-Mail: {felder['email']}",
                *(f"{k}: {v}" for k, v in details.items() if v),
                felder["notizen"],
            ) if x
        )
        calendar_creator(title=titel, start=start, location=felder["adresse"], notes=notiz,
                         duration_minutes=dauer)

    cur = conn.execute(
        """INSERT INTO termine (listing_id, titel, start, dauer_min, art, adresse, kontakt, email, telefon,
           details, notizen, quelle_datei, im_kalender, erstellt_am)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (listing_id, titel, start.isoformat(timespec="minutes"), dauer, art, felder["adresse"],
         felder["kontakt"], felder["email"], felder["telefon"], json.dumps(details, ensure_ascii=False),
         felder["notizen"], felder["quelle_datei"], int(im_kalender), datetime.now().isoformat(timespec="seconds")),
    )
    if listing_id is not None and art == "besichtigung":
        conn.execute(
            "UPDATE listings SET status = 'besichtigung', status_quelle = 'manuell' "
            "WHERE id = ? AND status NOT IN ('zugesagt', 'abgesagt')",
            (listing_id,),
        )
    return {"ok": True, "id": cur.lastrowid, "im_kalender": im_kalender}


def termin_aendern(conn, daten: dict) -> dict:
    init(conn)
    tid = int(daten["id"])
    if daten.get("loeschen"):
        conn.execute("DELETE FROM termine WHERE id = ?", (tid,))
        return {"ok": True}
    conn.execute("UPDATE termine SET erledigt = ? WHERE id = ?", (int(bool(daten.get("erledigt"))), tid))
    return {"ok": True}


# ------------------------------------------------------------
# Apple-Kalender „Wohnungssuche“ (Kopie, per AppleScript gelesen)
# ------------------------------------------------------------

def _kalender_skript(name: str, von_tage: int, bis_tage: int) -> str:
    n = _escape_applescript_string(name)
    return f'''
set RS to character id 30
set US to character id 31
set ausgabe to ""
set vonD to (current date) - ({von_tage} * days)
set bisD to (current date) + ({bis_tage} * days)
tell application "Calendar"
    if not (exists calendar "{n}") then return "KEIN_KALENDER"
    set evs to (every event of calendar "{n}" whose start date ≥ vonD and start date ≤ bisD)
    repeat with ev in evs
        set s to start date of ev
        set e to end date of ev
        set ort to location of ev
        if ort is missing value then set ort to ""
        set bes to description of ev
        if bes is missing value then set bes to ""
        set ausgabe to ausgabe & (uid of ev) & US & (summary of ev) & US & (year of s) & US & ((month of s) as integer) & US & (day of s) & US & (time of s) & US & (year of e) & US & ((month of e) as integer) & US & (day of e) & US & (time of e) & US & ort & US & bes & RS
    end repeat
end tell
return ausgabe
'''


def _datum(y, m, d, sek) -> str:
    return (datetime(int(y), int(m), int(d)) + timedelta(seconds=int(sek))).isoformat(timespec="minutes")


def parse_kalender_ausgabe(text: str) -> list[dict] | None:
    text = text.rstrip("\n")
    if text == "KEIN_KALENDER":
        return None
    events = []
    for satz in text.split("\x1e"):
        teile = satz.split("\x1f")
        if len(teile) < 12:
            continue
        events.append({
            "uid": teile[0], "titel": teile[1],
            "start": _datum(*teile[2:6]), "ende": _datum(*teile[6:10]),
            "ort": teile[10], "notizen": "\x1f".join(teile[11:]).strip(),
        })
    return sorted(events, key=lambda e: e["start"])


def kalender_aktualisieren(name: str = DEFAULT_CALENDAR_NAME, runner=subprocess.run) -> dict:
    r = runner(["osascript", "-e", _kalender_skript(name, 30, 120)], capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise RuntimeError(
            "Kalender konnte nicht gelesen werden – Zugriff in Systemeinstellungen → Datenschutz → "
            f"Kalender erlauben. ({r.stderr.strip()[-200:]})"
        )
    events = parse_kalender_ausgabe(r.stdout)
    daten = {
        "stand": datetime.now().isoformat(timespec="seconds"),
        "kalender": name,
        "vorhanden": events is not None,
        "events": events or [],
    }
    KALENDER_CACHE.parent.mkdir(parents=True, exist_ok=True)
    KALENDER_CACHE.write_text(json.dumps(daten, ensure_ascii=False), encoding="utf-8")
    return daten


def kalender_kopie() -> dict:
    if KALENDER_CACHE.exists():
        return json.loads(KALENDER_CACHE.read_text(encoding="utf-8"))
    return {"stand": None, "kalender": DEFAULT_CALENDAR_NAME, "vorhanden": None, "events": []}


# ------------------------------------------------------------
# Import & Auslesen
# ------------------------------------------------------------

def _sicherer_name(name: str) -> str:
    stamm = re.sub(r"[^\w.\- äöüÄÖÜß]", "_", Path(name).stem).strip() or "Import"
    return stamm[:80]


def speichere_import(name: str, inhalt: bytes, ordner: Path = IMPORT_DIR) -> Path:
    endung = Path(name).suffix.lower()
    if endung not in ERLAUBTE_ENDUNGEN:
        raise ValueError("Erlaubt sind PDF, PNG, JPG, HEIC, EML und TXT")
    ordner.mkdir(parents=True, exist_ok=True)
    ziel = innerhalb(ordner, f"{datetime.now():%Y%m%d-%H%M%S}_{_sicherer_name(name)}{endung}")
    ziel.write_bytes(inhalt)
    return ziel


def _ocr(bild: Path) -> str:
    """Texterkennung über Apples Vision-Framework (kleines Swift-Programm,
    wird beim ersten Aufruf einmalig kompiliert)."""
    if not OCR_BINARY.exists() or OCR_BINARY.stat().st_mtime < OCR_QUELLE.stat().st_mtime:
        r = subprocess.run(["swiftc", "-O", str(OCR_QUELLE), "-o", str(OCR_BINARY)],
                           capture_output=True, text=True, timeout=300)
        if r.returncode != 0:
            raise RuntimeError(f"Texterkennung konnte nicht vorbereitet werden: {r.stderr.strip()[-300:]}")
    r = subprocess.run([str(OCR_BINARY), str(bild)], capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        raise RuntimeError(f"Texterkennung fehlgeschlagen: {r.stderr.strip()[-300:]}")
    return r.stdout


def text_aus_datei(pfad: Path) -> str:
    endung = pfad.suffix.lower()
    if endung == ".pdf":
        r = subprocess.run(["pdftotext", "-layout", str(pfad), "-"], capture_output=True, timeout=60)
        text = r.stdout.decode("utf-8", "replace")
        if len(text.strip()) < 30:  # gescanntes PDF ohne Textebene → erste Seiten per OCR
            ocr_texte = []
            stamm = pfad.with_suffix("")
            subprocess.run(["pdftoppm", "-png", "-r", "200", "-l", "3", str(pfad), str(stamm)],
                           capture_output=True, timeout=120)
            for seite in sorted(pfad.parent.glob(f"{stamm.name}-*.png")):
                ocr_texte.append(_ocr(seite))
                seite.unlink()
            text = "\n".join(ocr_texte)
        return text
    if endung in (".png", ".jpg", ".jpeg", ".heic"):
        return _ocr(pfad)
    if endung == ".eml":
        nachricht = email.message_from_bytes(pfad.read_bytes(), policy=policy.default)
        kopf = "\n".join(f"{k}: {nachricht[k]}" for k in ("From", "To", "Date", "Subject") if nachricht[k])
        teil = nachricht.get_body(preferencelist=("plain", "html"))
        inhalt = teil.get_content() if teil else ""
        if teil is not None and teil.get_content_type() == "text/html":
            inhalt = re.sub(r"<[^>]+>", " ", inhalt)
        return f"{kopf}\n\n{inhalt}"
    return pfad.read_text(encoding="utf-8", errors="replace")


def _datum_aus(text: str) -> str | None:
    m = re.search(r"\b(\d{1,2})\.\s?(\d{1,2})\.\s?(\d{4}|\d{2})\b", text)
    if m:
        t, mo, j = int(m.group(1)), int(m.group(2)), int(m.group(3))
    else:
        m = re.search(r"\b(\d{1,2})\.\s*([A-Za-zäÄ]{3,9})\.?\s+(\d{4})\b", text)
        if not m or m.group(2).lower() not in MONATE:
            return None
        t, mo, j = int(m.group(1)), MONATE[m.group(2).lower()], int(m.group(3))
    if j < 100:
        j += 2000
    try:
        return datetime(j, mo, t).date().isoformat()
    except ValueError:
        return None


def _betrag(text: str, *woerter: str) -> str:
    for wort in woerter:
        m = re.search(rf"{wort}[^\d]{{0,40}}(\d{{1,3}}(?:\.\d{{3}})*(?:,\d{{1,2}})?)\s*(?:€|EUR|Euro)", text, re.I)
        if m:
            return m.group(1)
    return ""


def extrahiere(text: str, eigene_email: str = "") -> dict:
    """Liest Adresse, Datum/Uhrzeit, Kontaktdaten und Wohnungsdetails aus
    dem Text einer Mail oder eines Exposés. Alles ist ein Vorschlag – die
    Oberfläche zeigt fehlende Felder zum Nachtragen an."""
    eigene = {e.strip().lower() for e in (eigene_email, os.environ.get("APARTMENT_HUNTER_EMAIL", "")) if e and e.strip()}
    alle_emails = list(dict.fromkeys(re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", text)))
    from_m = re.search(r"^From:\s*(.+)$", text, re.M | re.I)
    to_m = re.search(r"^To:\s*(.+)$", text, re.M | re.I)
    from_emails = re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", from_m.group(1)) if from_m else []
    to_emails = re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", to_m.group(1)) if to_m else []
    if eigene and any(e.lower() in eigene for e in from_emails):
        kandidaten = to_emails + alle_emails
    elif from_emails:
        kandidaten = from_emails + alle_emails
    else:
        kandidaten = alle_emails
    kandidaten = list(dict.fromkeys(kandidaten))
    fremde = [e for e in kandidaten if e.lower() not in eigene]
    emails = fremde or kandidaten
    telefone = []
    for m in re.finditer(r"(?:\+49|0)[\d][\d \-/()]{5,}\d", text):
        nummer = re.sub(r"\s+", " ", m.group(0)).strip()
        ziffern = re.sub(r"\D", "", nummer)
        if 8 <= len(ziffern) <= 15 and not re.fullmatch(r"0\d{4}", ziffern):
            telefone.append(nummer)
    telefone = list(dict.fromkeys(telefone))

    adresse = ""
    strasse = (r"([A-ZÄÖÜ][\wäöüß.\-]*(?:[ \-][A-ZÄÖÜ]?[\wäöüß.\-]+){0,3}?[ \-]?"
               r"(?:straße|strasse|str\.|weg|platz|allee|gasse|ring|damm|ufer|markt|hof)[ ]*\d+[ ]?[a-zA-Z]?\b)")
    m = re.search(strasse + r"[ ,]+(\d{5})[ ]+([A-ZÄÖÜ][\wäöüß\-]+)", text, re.I)
    if m:
        adresse = f"{m.group(1).strip()}, {m.group(2)} {m.group(3)}"
    else:
        m = re.search(strasse, text, re.I)
        if m:
            adresse = m.group(1).strip()
    adresse = re.sub(r"^.*\b(?:in der|in|der|die|im)\s+(?=[A-ZÄÖÜ])", "", adresse)
    adresse = re.sub(r"^(?:Besichtigung|Adresse|Objekt|Betreff)\s*:?\s*", "", adresse, flags=re.I)

    uhrzeit = ""
    m = re.search(r"\b([01]?\d|2[0-3])[:.]([0-5]\d)\s*Uhr", text) or re.search(r"\bum\s+([01]?\d|2[0-3])[:.]([0-5]\d)\b", text)
    if m:
        uhrzeit = f"{int(m.group(1)):02d}:{m.group(2)}"
    else:
        m = re.search(r"\bum\s+([01]?\d|2[0-3])\s*Uhr", text)
        if m:
            uhrzeit = f"{int(m.group(1)):02d}:00"

    zimmer = ""
    m = re.search(r"(\d(?:[,.]5)?)\s*-?\s*(?:Zimmer|Zi\.|Raum)", text)
    if m:
        zimmer = m.group(1).replace(".", ",")
    flaeche = ""
    m = re.search(r"(\d{2,3}(?:[,.]\d{1,2})?)\s*(?:m²|m2|qm)", text)
    if m:
        flaeche = m.group(1)

    kontakt = ""
    m = re.search(r"(?:Ansprechpartner(?:in)?|Kontakt|Ihr[e]? Ansprechpartner(?:in)?)\s*:?\s*((?:Frau|Herr)?\s*[A-ZÄÖÜ][\wäöüß\-]+(?:\s+[A-ZÄÖÜ][\wäöüß\-]+)?)", text)
    if m:
        kontakt = m.group(1).strip()
    else:
        m = re.search(r"\b((?:Frau|Herr)\s+[A-ZÄÖÜ][\wäöüß\-]+)", text)
        if m:
            kontakt = m.group(1)

    betreff = ""
    m = re.search(r"^Subject:\s*(.+)$", text, re.M) or re.search(r"^Betreff:\s*(.+)$", text, re.M)
    if m:
        betreff = m.group(1).strip()

    return {
        "adresse": adresse,
        "datum": _datum_aus(text) or "",
        "uhrzeit": uhrzeit,
        "emails": emails,
        "telefone": telefone,
        "kontakt": kontakt,
        "betreff": betreff,
        "details": {
            "Zimmer": zimmer,
            "Wohnfläche m²": flaeche,
            "Kaltmiete €": _betrag(text, "Kaltmiete", "Nettokaltmiete", "Grundmiete"),
            "Warmmiete €": _betrag(text, "Warmmiete", "Gesamtmiete", "Bruttowarmmiete"),
            "Kaution €": _betrag(text, "Kaution"),
        },
    }


def importiere(conn, name: str, inhalt: bytes) -> dict:
    from profil import lade_profil
    pfad = speichere_import(name, inhalt)
    text = text_aus_datei(pfad)
    daten = extrahiere(text, eigene_email=lade_profil().get("email", ""))
    # passende Wohnung aus der Datenbank vorschlagen (gleiche Straße)
    vorschlag = None
    strasse = re.sub(r"\s*\d.*$", "", daten["adresse"].split(",")[0]).strip()
    if len(strasse) > 4:
        row = conn.execute(
            "SELECT id, title FROM listings WHERE address LIKE ? OR title LIKE ? ORDER BY id DESC LIMIT 1",
            (f"%{strasse}%", f"%{strasse}%"),
        ).fetchone()
        if row:
            vorschlag = {"id": row["id"], "titel": row["title"]}
    return {
        "ok": True,
        "datei": str(pfad.relative_to(BASIS)),
        "text": text[:6000],
        "felder": daten,
        "listing": vorschlag,
    }
