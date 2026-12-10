"""Verlauf: durchsucht das Gmail-Postfach (IMAP, nur lesend) und den Ordner
„Wohnungssuche 2026“ nach Spuren der Wohnungssuche, ordnet sie Vorgängen
(= eine Wohnung bzw. ein Vermieter) zu und übernimmt zukünftige Termine/Fristen
in die Follow-up-Termine.

Gmail wird über Claude Code (`claude -p`) mit dem Gmail-Connector gelesen –
erlaubt sind dabei ausschließlich die lesenden Tools search_threads, get_thread
und get_message. Es wird nichts gesendet, gelöscht oder verändert.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
from datetime import date, datetime, timedelta
from email.utils import getaddresses
from pathlib import Path


import followup

BASIS = Path(__file__).resolve().parent
ORDNER = Path(os.environ.get("APARTMENT_HUNTER_ORDNER", str(Path.home() / "Wohnungssuche")))
MAX_MAILS = 200
AUSZUG = 600

PHASEN = ("inserat", "anfrage", "besichtigung", "unterlagen", "absage", "sonstiges")
PHASE_RANG = {p: i for i, p in enumerate(PHASEN)}

SCHEMA = """
CREATE TABLE IF NOT EXISTS verlauf (
    ref TEXT PRIMARY KEY,
    quelle TEXT NOT NULL,
    gruppe TEXT,
    datum TEXT NOT NULL,
    richtung TEXT NOT NULL,
    phase TEXT NOT NULL,
    betreff TEXT,
    gegenueber TEXT,
    vermieter TEXT,
    adresse TEXT,
    miete TEXT,
    zimmer TEXT,
    flaeche TEXT,
    wbs TEXT,
    absagegrund TEXT,
    aufgabe TEXT,
    anhaenge TEXT,
    auszug TEXT,
    gescannt_am TEXT NOT NULL
);
"""

GMAIL_SUCHE = ("(Wohnung OR Wohnungen OR Besichtigung OR Besichtigungstermin OR Vermietung OR Vermieter OR "
               "Genossenschaft OR Wohnungsgenossenschaft OR Wohnungsgesellschaft OR Wohnungsbau OR Mietinteresse OR "
               "Mietwohnung OR Wohnungsanfrage OR Expose OR WBS OR Mieterselbstauskunft OR Schufa OR Burgschaft OR "
               "Mietschuldenfreiheit OR LWB OR BGL OR Jobcenter OR Mietinteressent)")

_status = {"laeuft": False, "start": None, "ende": None, "schritt": "", "ergebnis": None, "fehler": None}
_lock = threading.Lock()


def init(conn) -> None:
    conn.execute(SCHEMA)
    followup.init(conn)


# ------------------------------------------------------------
# Textanalyse
# ------------------------------------------------------------

ABSAGE_RE = re.compile(
    r"absage|leider|bedauer|vergeben|nicht (?:mehr )?(?:berücksichtig|verfügbar|möglich)|anderweitig|"
    r"bereits vermietet|keine möglichkeit|nicht in betracht|zurückgezogen", re.I)
ABSAGE_STARK_RE = re.compile(
    r"absage|vergeben|anderweitig (?:vermietet|vergeben)|bereits vermietet|nicht (?:mehr )?berücksichtig|"
    r"leider.{0,120}(?:nicht|kein|vergeben|vermietet)", re.I | re.S)
BESICHT_RE = re.compile(r"besichtigung|besichtigungstermin|wohnungsübergabe|schlüsselübergabe|termin", re.I)
UNTERLAGEN_RE = re.compile(
    r"schufa|bürgschaft|einkommensnachweis|gehaltsnachweis|verdienstbescheinigung|bescheinigung|selbstauskunft|"
    r"mietschuldenfrei|bewerbungsmappe|unterlagen|bürgergeld|wbs|wohnberechtigungsschein|personalausweis|"
    r"interessentenbogen|nachweis", re.I)
UNTERLAGEN_STRIKT_RE = re.compile(
    r"schufa|bürgschaft|einkommensnachweis|gehaltsnachweis|verdienstbescheinigung|bescheinigung|selbstauskunft|"
    r"mietschuldenfrei|bewerbungsmappe|unterlagen|bürgergeld|interessentenbogen", re.I)
BESTAETIGUNG_RE = re.compile(r"bestätigung.{0,30}anfrage|eingangsbestätigung|anfrage.{0,20}eingegangen", re.I)
ANFRAGE_RE = re.compile(r"anfrage|interesse|interessiere|bewerbe|bewerbung|mietinteresse", re.I)
INSERAT_ABSENDER_RE = re.compile(r"kleinanzeigen|immowelt|immobilienscout|immonet|wg-gesucht|inberlin", re.I)
UNTERLAGEN_BITTE_RE = re.compile(
    r"(?:bitte|benötigen|erforderlich|reichen sie|senden sie|schicken sie)[^.\n]{0,160}"
    r"(?:senden|einreichen|nachreichen|zusenden|vorlegen|schicken|übersenden|mitbringen|unterlagen|nachweis)[^.\n]{0,100}",
    re.I)

FIRMA_RE = re.compile(r"\beG\b|gmbh|\bag\b|genossenschaft|gesellschaft|wohnungs|verwaltung|immobilien|\blwb\b|\bbgl\b|"
                      r"\bvlw\b|\bwbg\b|jobcenter|hausverwaltung|vermietung|baugenossenschaft", re.I)
PRIVAT_DOMAINS = {"gmail.com", "googlemail.com", "web.de", "gmx.de", "gmx.net", "t-online.de", "outlook.com",
                  "icloud.com", "yahoo.de", "yahoo.com", "freenet.de", "hotmail.com"}

BESICHT_KW = re.compile(r"besichtigung|besichtigungstermin|übergabe|termin|vor ort|kennenlern", re.I)
FRIST_KW = re.compile(r"bis (?:zum|spätestens|einschließlich|zu)|spätestens|frist|einreichen|nachreichen|"
                      r"vorlegen|zusenden|rückmeldung|antwort|zurück(?:senden|schicken)", re.I)
STORNO_RE = re.compile(
    r"absag\w*|abgesagt|(?:fällt|faellt|fäll|faell)\s+aus|entfällt|entfaellt|storniert|"
    r"nicht\s+statt|cancel\w*", re.I)
MONATE = followup.MONATE
DATUM_RE = re.compile(
    r"(?<![\d.])(\d{1,2})\.\s?(\d{1,2})\.(?:\s?(\d{4}|\d{2})(?!\d))?"
    r"|(?<![\d.])(\d{1,2})\.\s*(Januar|Februar|März|Maerz|April|Mai|Juni|Juli|August|September|Oktober|November|Dezember)"
    r"(?:\s+(\d{4}))?", re.I)
SATZENDE_RE = re.compile(r"(?<=[a-zäöüß\)\d])[!?]\s+|(?<=[a-zäöüß\)])\.\s+(?=[A-ZÄÖÜ])")
ZEIT_RE = re.compile(r"\b([01]?\d|2[0-3])[:.]([0-5]\d)\s*(?:Uhr|h)\b|\b(?:um|ab)\s+([01]?\d|2[0-3])\s*Uhr", re.I)


def ohne_zitat(text: str) -> str:
    """Schneidet zitierte Antworten ab, damit alte Termine nicht erneut gezählt werden."""
    zeilen = []
    for z in text.splitlines():
        if re.match(r"\s*(Am .{5,80} schrieb|On .{5,80} wrote:|-{3,}\s*(Original|Ursprüngliche|Weitergeleitete)|Von:\s.+)", z):
            break
        if z.lstrip().startswith(">"):
            continue
        zeilen.append(z)
    return "\n".join(zeilen)


def _norm_adresse(adresse: str) -> str:
    a = adresse.split(",")[0].lower()
    a = re.sub(r"stra(?:ß|ss)e|str\.", "str", a)
    a = re.sub(r"[\s\-.]", "", a)
    m = re.match(r"([^\d]+)(\d+[a-z]?)", a)
    return f"{m.group(1)}{m.group(2)}" if m else ""


def _wbs(text: str) -> str:
    if re.search(r"ohne\s+wbs|kein(?:en)?\s+wbs|wbs\s*(?:ist\s*)?nicht\s+erforderlich|nicht\s+wbs", text, re.I):
        return "nein"
    if re.search(r"mit\s+wbs|wbs[\s\-]*(?:pflicht|erforderlich|berechtigt|vorausgesetzt|schein)|wohnberechtigungsschein", text, re.I):
        return "ja"
    return ""


def _satz(text: str, muster: re.Pattern, maximal: int = 260) -> str:
    for satz in re.split(r"(?<=[.!?])\s+|\n{2,}", text):
        if muster.search(satz):
            return re.sub(r"\s+", " ", satz).strip()[:maximal]
    return ""


def klassifiziere(richtung: str, betreff: str, text: str, absender: str = "", anhaenge: list[str] | None = None,
                  ordner: str = "") -> str:
    kopf = f"{betreff}\n{text}"
    anhang = " ".join(anhaenge or [])
    if richtung == "eingang" and INSERAT_ABSENDER_RE.search(absender) and re.search(r"suchauftrag|neue|inserat|angebot", betreff, re.I):
        return "inserat"
    if ordner == "Wohnungsinserate(angefragt)":
        return "anfrage"
    if ordner == "Wohnungen(besichtigt)":
        return "besichtigung"
    if ordner in ("Bewerbungsmappe", "Formulare - Kontakt eG", "Jobcenter", "LWB"):
        return "unterlagen"
    if richtung != "ausgang" and ABSAGE_STARK_RE.search(f"{betreff}\n{text[:1500]}"):
        return "absage"
    if richtung == "ausgang":
        if UNTERLAGEN_STRIKT_RE.search(f"{betreff} {anhang}") or re.search(r"anbei|im anhang|angehängt", text, re.I) and anhaenge:
            return "unterlagen"
        if ANFRAGE_RE.search(kopf):
            return "anfrage"
        return "sonstiges"
    if BESTAETIGUNG_RE.search(betreff):
        return "anfrage"
    if BESICHT_RE.search(f"{betreff}\n{text[:2500]}") and re.search(r"besichtigung", kopf, re.I):
        return "besichtigung"
    if UNTERLAGEN_RE.search(f"{betreff}\n{text[:2500]}") and UNTERLAGEN_BITTE_RE.search(text):
        return "unterlagen"
    if ABSAGE_RE.search(betreff):
        return "absage"
    return "sonstiges"


def _vermieter(anzeige: str, adresse: str) -> str:
    anzeige = (anzeige or "").strip().strip('"')
    domain = adresse.split("@")[-1].lower() if "@" in adresse else ""
    if anzeige and FIRMA_RE.search(anzeige):
        return anzeige[:60]
    if domain and domain not in PRIVAT_DOMAINS:
        teile = domain.split(".")
        name = teile[-2] if len(teile) >= 2 else domain
        name = {"lwb": "LWB", "bgl": "BGL", "vlw": "VLW eG", "wbg-kontakt": "WBG Kontakt eG",
                "easysquare": "Easysquare (Vermietungsportal)"}.get(name, name.replace("-", " ").title())
        return f"{name}" + (f" ({anzeige})" if anzeige and anzeige.lower() not in name.lower() else "")
    return anzeige[:60] or adresse


def wohnungsdaten(betreff: str, text: str, mit_adresse: bool = True) -> dict:
    """Adresse, Miete, Zimmer, m² und WBS – zuerst aus dem Betreff, dann aus dem Text."""
    d_betreff = followup.extrahiere(betreff) if mit_adresse else {}
    d_text = followup.extrahiere(text[:6000])
    details = d_text["details"]
    adresse = saeubere_adresse(d_betreff.get("adresse") or d_text["adresse"]) if mit_adresse else ""
    if not mit_adresse:  # Formulare/Jobcenter: dort stehen des eigenen eigene Daten
        return {"adresse": "", "miete": "", "zimmer": "", "flaeche": "", "wbs": ""}
    miete = details.get("Warmmiete €") or details.get("Kaltmiete €")
    if miete and not details.get("Warmmiete €"):
        miete += " (kalt)"
    return {
        "adresse": adresse, "miete": miete or "", "zimmer": details.get("Zimmer", ""),
        "flaeche": details.get("Wohnfläche m²", ""), "wbs": _wbs(f"{betreff}\n{text}"),
    }


PRAEFIX_RE = re.compile(r"^.*\b(?:Wohnungsangebot|Wohnung|Besichtigung|Interesse an|Anfrage|Mietinteresse)\s+(?=[A-ZÄÖÜ])")


def saeubere_adresse(adresse: str) -> str:
    return PRAEFIX_RE.sub("", adresse or "").strip(" ,;:-–/")


def zukunft(text: str, referenz: datetime, jetzt: datetime | None = None) -> list[dict]:
    """Findet Besichtigungstermine und Fristen, die nach `jetzt` liegen."""
    jetzt = jetzt or datetime.now()
    treffer, gesehen = [], set()
    for m in DATUM_RE.finditer(text):
        try:
            if m.group(1):
                tag, monat, jahr = int(m.group(1)), int(m.group(2)), m.group(3)
            else:
                tag, monat, jahr = int(m.group(4)), MONATE[m.group(5).lower()], m.group(6)
            if jahr:
                jahr = int(jahr) + (2000 if int(jahr) < 100 else 0)
            else:
                jahr = referenz.year
                if date(jahr, monat, tag) < referenz.date() - timedelta(days=30):
                    jahr += 1
            tag_datum = date(jahr, monat, tag)
        except (ValueError, KeyError):
            continue
        von = max(text.rfind("\n", 0, m.start()) + 1, *(g.end() for g in SATZENDE_RE.finditer(text, 0, m.start())), 0)
        bis_m = SATZENDE_RE.search(text, m.end())
        bis = min(text.find("\n", m.end()) % (len(text) + 1) if "\n" in text[m.end():] else len(text),
                  bis_m.start() if bis_m else len(text))
        satz = text[von:bis]
        rel = m.start() - von
        vor = {"besichtigung": [x.start() for x in BESICHT_KW.finditer(satz) if x.start() < rel],
               "unterlagen": [x.start() for x in FRIST_KW.finditer(satz) if x.start() < rel]}
        kandidaten = {a: max(v) for a, v in vor.items() if v}
        if kandidaten:
            art = max(kandidaten, key=kandidaten.get)
        else:
            art = "besichtigung" if BESICHT_KW.search(satz) else "unterlagen" if FRIST_KW.search(satz) else None
        if art is None:
            continue
        kontext = satz
        if STORNO_RE.search(satz):
            continue
        zeit = ZEIT_RE.search(text[m.end(): bis]) or ZEIT_RE.search(text[von: m.start()])
        if zeit:
            std, minute = (zeit.group(1), zeit.group(2)) if zeit.group(1) else (zeit.group(3), "00")
            uhrzeit = f"{int(std):02d}:{minute}"
        else:
            uhrzeit = ""
        start = datetime.fromisoformat(f"{tag_datum.isoformat()}T{uhrzeit or '09:00'}")
        if start < jetzt - timedelta(minutes=1) and not (not uhrzeit and tag_datum >= jetzt.date()):
            continue
        schluessel = (start, art)
        if schluessel in gesehen:
            continue
        gesehen.add(schluessel)
        treffer.append({"start": start.isoformat(timespec="minutes"), "art": art, "uhrzeit_bekannt": bool(uhrzeit),
                        "kontext": re.sub(r"\s+", " ", kontext).strip()})
    return treffer


def baue_ereignis(*, ref: str, quelle: str, gruppe: str, datum: datetime, richtung: str, betreff: str, text: str,
                  gegenueber: str, vermieter: str, absender: str = "", anhaenge: list[str] | None = None,
                  ordner: str = "", nur_meta: bool = False, mit_adresse: bool = True) -> tuple[dict, list[dict]]:
    text = ohne_zitat(text) if quelle == "gmail" else text
    if nur_meta:
        text = ""
    phase = klassifiziere(richtung, betreff, text, absender, anhaenge, ordner)
    daten = wohnungsdaten(betreff, text, mit_adresse)
    grund = _satz(f"{betreff}. {text}", ABSAGE_RE) if phase == "absage" else ""
    aufgabe = ""
    if richtung != "ausgang" and phase in ("unterlagen", "besichtigung"):
        aufgabe = _satz(text, UNTERLAGEN_BITTE_RE, 220)
    ereignis = {
        "ref": ref, "quelle": quelle, "gruppe": gruppe, "datum": datum.isoformat(timespec="minutes"),
        "richtung": richtung, "phase": phase, "betreff": betreff[:200], "gegenueber": gegenueber[:120],
        "vermieter": vermieter, **daten, "absagegrund": grund, "aufgabe": aufgabe,
        "anhaenge": ", ".join(anhaenge or [])[:300],
        "auszug": re.sub(r"\s+", " ", text).strip()[:AUSZUG],
    }
    termine = zukunft(f"{betreff}\n{text}", datum) if text else []
    return ereignis, termine


# ------------------------------------------------------------
# Gmail (über den Gmail-Connector von Claude, nur lesende Tools)
# ------------------------------------------------------------

GMAIL_SERVER = os.environ.get("APARTMENT_HUNTER_GMAIL_SERVER", "mcp__gmail")
GMAIL_LESE_TOOLS = ",".join(f"{GMAIL_SERVER}__{t}" for t in ("search_threads", "get_thread", "get_message"))
EIGENE_ADRESSE = os.environ.get("APARTMENT_HUNTER_EMAIL", "").strip().lower()
GMAIL_PROMPT = """Du bist ein reines Lese-Werkzeug für des eigenen Gmail-Postfach (Konto {adresse}). Verändere nichts, sende nichts.
Suche in ALLEN Ordnern (Posteingang UND Gesendet) nach Mails der letzten {tage} Tage, die mit der Wohnungssuche zu tun haben:
Wohnung, Besichtigung/Besichtigungstermin, Absagen zu Wohnungsanfragen, Wohnungsgenossenschaften, Wohnungsgesellschaften,
Vermietungen/Vermieter, Exposé, WBS, Mieterselbstauskunft, Schufa, Bürgschaft, Einkommensnachweise, Mietschuldenfreiheit,
Jobcenter-Umzug. Nutze mehrere search_threads-Abfragen (z. B. `newer_than:{tage}d (Wohnung OR Besichtigung OR Vermietung OR
Genossenschaft OR Absage OR Mietinteresse OR WBS OR Schufa)` und `newer_than:{tage}d in:sent (Wohnung OR Anfrage OR Unterlagen)`)
und lies jeden relevanten Thread mit get_thread. Newsletter und Werbung ohne Bezug zu einer konkreten Wohnung auslassen.
Antworte AUSSCHLIESSLICH mit einem JSON-Array (kein Text davor oder danach, kein Codeblock). Ein Objekt pro einzelner Nachricht:
{{"id": Gmail-Nachrichten-ID, "thread": Thread-ID, "datum": "ISO-8601 mit Zeitzone", "von": "Name <adresse>",
"an": "Name <adresse>, ...", "betreff": "...", "anhaenge": ["Dateiname", ...],
"text": "Klartext der Nachricht OHNE zitierten Verlauf und ohne Signatur, höchstens 2500 Zeichen"}}
Gib maximal {maximal} Nachrichten aus. Wenn nichts gefunden wird: []"""


def _claude_programm() -> str:
    for kandidat in (shutil.which("claude"), "/opt/homebrew/bin/claude", "/usr/local/bin/claude",
                     str(Path.home() / ".local/bin/claude")):
        if kandidat and Path(kandidat).exists():
            return kandidat
    raise FileNotFoundError("Claude Code (`claude`) wurde nicht gefunden – wird für den Gmail-Abruf benötigt.")


def _json_aus_antwort(text: str) -> list[dict]:
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    anfang, ende = text.find("["), text.rfind("]")
    if anfang < 0 or ende < anfang:
        raise RuntimeError(f"Gmail-Abruf lieferte keine Liste: {text[:200]}")
    return json.loads(text[anfang: ende + 1])


def hole_gmail_nachrichten(tage: int, runner=subprocess.run) -> list[dict]:
    if not EIGENE_ADRESSE:
        raise ValueError("APARTMENT_HUNTER_EMAIL muss für den Gmail-Abruf gesetzt sein.")
    prompt = GMAIL_PROMPT.format(adresse=EIGENE_ADRESSE, tage=int(tage), maximal=MAX_MAILS)
    with tempfile.TemporaryDirectory() as tmp:  # neutrales Verzeichnis: kein Projektkontext nötig
        r = runner([_claude_programm(), "-p", prompt, "--allowedTools", GMAIL_LESE_TOOLS, "--output-format", "json"],
                   capture_output=True, text=True, timeout=1500, cwd=tmp)
    if r.returncode != 0:
        raise RuntimeError(f"Gmail-Abruf fehlgeschlagen: {(r.stderr or r.stdout).strip()[-300:]}")
    antwort = json.loads(r.stdout)
    if antwort.get("is_error"):
        raise RuntimeError(f"Gmail-Abruf fehlgeschlagen: {str(antwort.get('result'))[:300]}")
    return _json_aus_antwort(antwort.get("result") or "")


def _adresse_teil(feld: str) -> list[tuple[str, str]]:
    return getaddresses([feld or ""])


def nachricht_zu_ereignis(n: dict) -> tuple[dict, list[dict]] | None:
    von = _adresse_teil(n.get("von", ""))
    von_name, von_adr = von[0] if von else ("", "")
    richtung = "ausgang" if von_adr.lower() == EIGENE_ADRESSE else "eingang"
    gegen = [(a, b) for a, b in (_adresse_teil(n.get("an", "")) if richtung == "ausgang" else von)
             if b.lower() != EIGENE_ADRESSE]
    g_name, g_adr = gegen[0] if gegen else ("", "")
    try:
        datum = datetime.fromisoformat(str(n["datum"]).replace("Z", "+00:00")).astimezone().replace(tzinfo=None)
    except (KeyError, ValueError):
        datum = datetime.now()
    if not n.get("id"):
        return None
    return baue_ereignis(
        ref=f"gmail:{n['id']}", quelle="gmail", gruppe=f"thr:{n['thread']}" if n.get("thread") else "",
        datum=datum, richtung=richtung, betreff=str(n.get("betreff", "")).strip(), text=str(n.get("text", "")),
        gegenueber=f"{g_name} <{g_adr}>".strip(), vermieter=_vermieter(g_name, g_adr),
        absender=f"{von_name} {von_adr}", anhaenge=[str(a) for a in n.get("anhaenge") or []])


def lese_gmail(tage: int, holer=hole_gmail_nachrichten) -> list[tuple[dict, list[dict]]]:
    ergebnis = []
    for n in holer(tage)[:MAX_MAILS]:
        e = nachricht_zu_ereignis(n)
        if e:
            ergebnis.append(e)
    return ergebnis


# ------------------------------------------------------------
# Ordner „Wohnungssuche 2026“
# ------------------------------------------------------------

DATEIARTEN = {".pdf", ".docx", ".doc", ".rtf", ".txt", ".png", ".jpg", ".jpeg", ".heic", ".gdoc", ".gsheet", ".gslides"}
NUR_METADATEN = {"Bewerbungsmappe"}          # Ausweise, Bescheide … nicht auslesen
OHNE_ADRESSE = {"Formulare - Kontakt eG", "Jobcenter"}  # dort steht die eigene Adresse


def _text_aus_datei(pfad: Path) -> str:
    endung = pfad.suffix.lower()
    if endung in (".docx", ".doc", ".rtf"):
        r = subprocess.run(["textutil", "-convert", "txt", "-stdout", str(pfad)], capture_output=True, timeout=60)
        return r.stdout.decode("utf-8", "replace")
    if endung in (".gdoc", ".gsheet", ".gslides"):
        return ""  # nur eine Verknüpfung auf Google Drive
    with tempfile.TemporaryDirectory() as tmp:  # Kopie, damit die OCR nichts in den Ordner schreibt
        kopie = Path(tmp) / f"datei{endung}"
        shutil.copy2(pfad, kopie)
        return followup.text_aus_datei(kopie)


def lese_ordner(tage: int, wurzel: Path = ORDNER, text_leser=_text_aus_datei) -> list[tuple[dict, list[dict]]]:
    if not wurzel.exists():
        raise FileNotFoundError(f"Ordner nicht gefunden: {wurzel}")
    grenze = datetime.now() - timedelta(days=tage)
    ergebnis = []
    for pfad in sorted(wurzel.rglob("*")):
        if not pfad.is_file() or pfad.name.startswith((".", "~$")) or pfad.suffix.lower() not in DATEIARTEN:
            continue
        stat = pfad.stat()
        erstellt = datetime.fromtimestamp(getattr(stat, "st_birthtime", stat.st_mtime))
        if erstellt < grenze:
            continue
        rel = pfad.relative_to(wurzel)
        ordner = rel.parts[0] if len(rel.parts) > 1 else ""
        nur_meta = ordner in NUR_METADATEN
        try:
            text = "" if nur_meta else text_leser(pfad)
        except Exception as e:  # noqa: BLE001 – eine kaputte Datei stoppt nicht den Scan
            text = ""
            print(f"Verlauf: {rel} nicht lesbar: {e}")
        betreff = pfad.stem
        ereignis, termine = baue_ereignis(
            ref=f"datei:{rel}", quelle="datei", gruppe="", datum=erstellt, richtung="datei", betreff=betreff,
            text=f"{betreff}\n{text}" if not nur_meta else "", gegenueber=str(rel.parent) if ordner else "",
            vermieter="", ordner=ordner, nur_meta=nur_meta, mit_adresse=ordner not in OHNE_ADRESSE and not nur_meta)
        if pfad.suffix.lower() in (".gdoc", ".gsheet", ".gslides"):
            ereignis["auszug"] = "Google-Verknüpfung – Inhalt liegt in Drive und ist lokal nicht lesbar"
        if nur_meta:
            ereignis["auszug"] = ""
        ereignis["anhaenge"] = str(rel)
        ergebnis.append((ereignis, termine))
    return ergebnis


# ------------------------------------------------------------
# Speichern, Zuordnen, Termine übernehmen
# ------------------------------------------------------------

def _listing_karte(conn) -> dict:
    """Normalisierte Adresse (inkl. Hausnummer) → Listing-Zeile.
    Mehrdeutige Adressen werden auf None gesetzt und bleiben unverknüpft."""
    karte: dict[str, object] = {}
    for row in conn.execute(
            "SELECT id, address, warmmiete, kaltmiete, zimmer, groesse_m2, wbs_pflicht FROM listings"):
        norm = _norm_adresse(row["address"] or "")
        if not norm:
            continue
        karte[norm] = None if norm in karte else row
    return karte


def speichere(conn, ergebnisse: list[tuple[dict, list[dict]]]) -> dict:
    init(conn)
    karte = _listing_karte(conn)
    jetzt = datetime.now().isoformat(timespec="seconds")
    neu_termine = 0
    absagen = []
    for ereignis, termine in ergebnisse:
        conn.execute(
            """INSERT OR REPLACE INTO verlauf (ref, quelle, gruppe, datum, richtung, phase, betreff, gegenueber,
               vermieter, adresse, miete, zimmer, flaeche, wbs, absagegrund, aufgabe, anhaenge, auszug, gescannt_am)
               VALUES (:ref, :quelle, :gruppe, :datum, :richtung, :phase, :betreff, :gegenueber, :vermieter,
               :adresse, :miete, :zimmer, :flaeche, :wbs, :absagegrund, :aufgabe, :anhaenge, :auszug, :jetzt)""",
            {**ereignis, "jetzt": jetzt})
        if ereignis["phase"] == "absage":
            absagen.append(ereignis)
        for t in termine:
            neu_termine += _termin_uebernehmen(conn, ereignis, t, karte)
    _stornierte_termine_erledigen(conn, absagen)
    return {"ereignisse": len(ergebnisse), "neue_termine": neu_termine}


def _stornierte_termine_erledigen(conn, absagen: list[dict]) -> int:
    """Markiert offene importierte Termine als erledigt, wenn eine spätere Absage zum Vorgang vorliegt."""
    if not absagen:
        return 0
    offen = conn.execute(
        "SELECT id, adresse, quelle_ref, notizen FROM termine WHERE quelle_ref IS NOT NULL AND erledigt = 0"
    ).fetchall()
    if not offen:
        return 0
    quellen = {
        r["ref"]: r
        for r in conn.execute("SELECT ref, gruppe, adresse, datum FROM verlauf")
    }
    erledigt = 0
    for t in offen:
        ref = t["quelle_ref"].split("|", 1)[0]
        src = quellen.get(ref)
        if not src:
            continue
        src_adr = _norm_adresse(src["adresse"] or t["adresse"] or "")
        for a in absagen:
            if a["datum"] < src["datum"]:
                continue
            a_adr = _norm_adresse(a["adresse"] or "")
            selbe_gruppe = bool(a["gruppe"] and src["gruppe"] == a["gruppe"])
            selbe_adresse = bool(a_adr and src_adr == a_adr)
            if selbe_gruppe or selbe_adresse:
                notiz = t["notizen"] or ""
                if "(Abgesagt laut Verlauf)" not in notiz:
                    notiz = f"{notiz} (Abgesagt laut Verlauf)".strip()
                conn.execute("UPDATE termine SET erledigt = 1, notizen = ? WHERE id = ?", (notiz, t["id"]))
                erledigt += 1
                break
    return erledigt


def _gleiche_identitaet(conn, ereignis: dict, zeile) -> bool:
    """Prüft für adresslose Termine, ob beide aus demselben Thread bzw. vom selben Kontakt stammen."""
    gruppe = ereignis.get("gruppe") or ""
    if gruppe and zeile["quelle_ref"]:
        src_ref = zeile["quelle_ref"].split("|", 1)[0]
        src = conn.execute("SELECT gruppe FROM verlauf WHERE ref = ?", (src_ref,)).fetchone()
        if src and src["gruppe"]:
            return src["gruppe"] == gruppe
    mail = re.search(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", ereignis.get("gegenueber") or "")
    if mail and zeile["email"]:
        return zeile["email"].strip().lower() == mail.group(0).lower()
    vermieter = (ereignis.get("vermieter") or "").strip().lower()
    if vermieter and zeile["kontakt"]:
        return zeile["kontakt"].strip().lower() == vermieter
    return False


def _termin_uebernehmen(conn, ereignis: dict, t: dict, karte: dict | None = None) -> int:
    ref = f"{ereignis['ref']}|{t['start']}|{t['art']}"
    if conn.execute("SELECT 1 FROM termine WHERE quelle_ref = ?", (ref,)).fetchone():
        return 0
    strasse = _norm_adresse(ereignis["adresse"])
    for z in conn.execute("SELECT adresse, kontakt, email, quelle_ref FROM termine WHERE start = ? AND art = ?",
                          (t["start"], t["art"])):
        if strasse:
            if _norm_adresse(z["adresse"] or "") == strasse:
                return 0  # gleicher Termin wurde schon von Hand/Import angelegt
        elif _gleiche_identitaet(conn, ereignis, z):
            return 0
    wohnung = ereignis["adresse"] or ereignis["vermieter"] or ereignis["betreff"]
    titel = f"{'Besichtigung' if t['art'] == 'besichtigung' else 'Frist'}: {wohnung}"[:120]
    hinweis = "" if t["uhrzeit_bekannt"] else "Uhrzeit nicht angegeben – bitte prüfen. "
    row = (karte if karte is not None else _listing_karte(conn)).get(strasse)
    listing_id = row["id"] if row else None
    mail = re.search(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", ereignis["gegenueber"])
    conn.execute(
        """INSERT INTO termine (listing_id, titel, start, dauer_min, art, adresse, kontakt, email, notizen,
           im_kalender, ganztags, erstellt_am, quelle_ref) VALUES (?, ?, ?, 30, ?, ?, ?, ?, ?, 0, ?, ?, ?)""",
        (listing_id, titel, t["start"], t["art"], ereignis["adresse"], ereignis["vermieter"],
         mail.group(0) if mail else "", f"{hinweis}Automatisch aus {ereignis['quelle']} übernommen: {t['kontext'][:240]}",
         int(not t["uhrzeit_bekannt"]), datetime.now().isoformat(timespec="seconds"), ref))
    return 1


def scanne(conn, tage: int = 7, gmail=lese_gmail, ordner=lese_ordner, schritt=lambda s: None) -> dict:
    ergebnisse, fehler = [], []
    schritt("Gmail wird durchsucht …")
    try:
        ergebnisse += gmail(tage)
    except Exception as e:  # noqa: BLE001 – Gmail-Ausfall soll den Ordner-Scan nicht verhindern
        fehler.append(f"Gmail: {e}")
    schritt("Ordner „Wohnungssuche 2026“ wird durchsucht …")
    try:
        ergebnisse += ordner(tage)
    except Exception as e:  # noqa: BLE001
        fehler.append(f"Ordner: {e}")
    schritt("Ergebnisse werden zugeordnet …")
    ergebnis = speichere(conn, ergebnisse)
    ergebnis["fehler"] = fehler
    ergebnis["tage"] = tage
    return ergebnis


def scan_status() -> dict:
    with _lock:
        return dict(_status)


def starte_scan(tage: int = 7) -> dict:
    from storage.db import get_connection  # lokal, um Importzyklen zu vermeiden
    with _lock:
        if _status["laeuft"]:
            return {"ok": False, "fehler": "Ein Scan läuft bereits"}
        _status.update(laeuft=True, start=datetime.now().isoformat(timespec="seconds"), ende=None,
                       schritt="Start …", ergebnis=None, fehler=None)

    def arbeit():
        try:
            with get_connection() as conn:
                ergebnis = scanne(conn, tage, schritt=lambda s: _status.update(schritt=s))
            with _lock:
                _status.update(ergebnis=ergebnis)
        except Exception as e:  # noqa: BLE001
            with _lock:
                _status.update(fehler=str(e))
        finally:
            with _lock:
                _status.update(laeuft=False, ende=datetime.now().isoformat(timespec="seconds"), schritt="")

    threading.Thread(target=arbeit, daemon=True).start()
    return {"ok": True}


# ------------------------------------------------------------
# Vorgänge (Gruppierung für die Tabelle)
# ------------------------------------------------------------

def vorgaenge(conn) -> dict:
    init(conn)
    ereignisse = [dict(z) for z in conn.execute("SELECT * FROM verlauf ORDER BY datum")]
    eltern = list(range(len(ereignisse)))

    def finde(i):
        while eltern[i] != i:
            eltern[i] = eltern[eltern[i]]
            i = eltern[i]
        return i

    schluessel: dict[str, int] = {}
    for i, e in enumerate(ereignisse):
        keys = [e["gruppe"]] if e["gruppe"] else []
        if _norm_adresse(e["adresse"] or ""):
            keys.append("adr:" + _norm_adresse(e["adresse"]))
        if not keys and e["quelle"] == "datei":
            keys.append("ordner:" + (e["gegenueber"] or "-"))
        for k in keys:
            if k in schluessel:
                eltern[finde(i)] = finde(schluessel[k])
            else:
                schluessel[k] = i
    gruppen: dict[int, list[dict]] = {}
    for i, e in enumerate(ereignisse):
        gruppen.setdefault(finde(i), []).append(e)

    termine = [dict(z) for z in conn.execute("SELECT * FROM termine WHERE quelle_ref IS NOT NULL")]
    karte = _listing_karte(conn)
    jetzt = datetime.now().isoformat(timespec="minutes")
    ergebnis = []
    for evs in gruppen.values():
        def erstes(feld, evs=evs):
            return next((e[feld] for e in evs if e[feld]), "")
        adresse = max((e["adresse"] for e in evs if e["adresse"]), key=len, default="")
        allgemein = not adresse and all(e["quelle"] == "datei" for e in evs)
        if allgemein:
            adresse = f"Allgemein – {evs[0]['gegenueber'] or 'Hauptordner'}"
        phasen = {e["phase"] for e in evs}
        stand = "absage" if "absage" in phasen else max(phasen, key=lambda p: PHASE_RANG[p] if p != "sonstiges" else -1)
        row = karte.get(_norm_adresse(adresse))
        miete, zimmer, flaeche, wbs = erstes("miete"), erstes("zimmer"), erstes("flaeche"), erstes("wbs")
        if row:
            miete = miete or (f"{row['warmmiete']:.0f}" if row["warmmiete"] else f"{row['kaltmiete']:.0f} (kalt)" if row["kaltmiete"] else "")
            zimmer = zimmer or (str(row["zimmer"]).replace(".", ",") if row["zimmer"] else "")
            flaeche = flaeche or (f"{row['groesse_m2']:.0f}" if row["groesse_m2"] else "")
            wbs = wbs or ("ja" if row["wbs_pflicht"] else "")
        refs = {e["ref"] for e in evs}
        offen = [t for t in termine if followup.ist_kommend(t, jetzt)
                 and t["quelle_ref"].split("|")[0] in refs]
        absage = next((e for e in reversed(evs) if e["phase"] == "absage"), None)
        aufgaben = [e["aufgabe"] for e in evs if e["aufgabe"]][-1:]
        ergebnis.append({
            "adresse": adresse, "miete": miete, "wbs": wbs, "zimmer": zimmer, "flaeche": flaeche,
            "vermieter": next((e["vermieter"] for e in evs if e["vermieter"] and "Vermietungsportal" not in e["vermieter"]),
                              erstes("vermieter")), "stand": stand,
            "absagegrund": absage["absagegrund"] if absage else "",
            "sonstiges": aufgaben + [f"{t['titel']} am {t['start'].replace('T', ' ')}" for t in offen],
            "allgemein": allgemein, "letzte_aktivitaet": evs[-1]["datum"], "listing_id": row["id"] if row else None,
            "ereignisse": evs,
        })
    ergebnis.sort(key=lambda v: v["letzte_aktivitaet"], reverse=True)
    return {"vorgaenge": ergebnis, "anzahl_ereignisse": len(ereignisse)}
