"""Profil & Unterlagen: persönliche Daten als zentrale Quelle, hochgeladene
Nachweise (PDF/PNG/JPG) je Kategorie und die Bewerbungsmappe (Deckblatt +
Dokumente als ein PDF, zusammengeführt mit pdfunite aus Poppler).
"""

from __future__ import annotations

import html as htmlmod
import json
import os
import re
import shutil
import subprocess
import tempfile
from datetime import date, datetime
from pathlib import Path
from urllib.parse import quote

from pfade import innerhalb

BASIS = Path(__file__).resolve().parent
PROFIL_PFAD = BASIS / "data" / "profil.json"
UNTERLAGEN_DIR = BASIS / "data" / "unterlagen"
MAPPEN_DIR = BASIS / "data" / "mappen"

KATEGORIEN = {
    "vormieter": "Vormieterbescheinigung",
    "einkommen": "Einkommensnachweise",
    "buergschaft": "Bürgschaften",
    "mietschuldenfreiheit": "Mietschuldenfreiheitsbescheinigung",
    "schufa": "Schufa-Auskunft",
    "ausweis": "Ausweiskopie / -foto",
    "lebenslauf": "Lebenslauf",
    "wbs": "Wohnberechtigungsschein (WBS)",
    "jobcenter": "Jobcenter: Zusicherung / Mietangebotsbescheinigung",
    "nachweise": "Sonstige Nachweise",
}
ENDUNGEN = {".pdf", ".png", ".jpg", ".jpeg"}

STANDARD_VORLAGE = (
    "Sehr geehrte Damen und Herren,\n\n"
    "mit großem Interesse habe ich Ihr Wohnungsangebot „{titel}“ ({adresse}) gesehen und "
    "möchte mich hiermit als Mieter bewerben.\n\n"
    "{ueber_mich}\n\n"
    "Über die Möglichkeit einer Besichtigung würde ich mich sehr freuen. Vollständige "
    "Bewerbungsunterlagen (Selbstauskunft, Einkommensnachweise, Schufa-Auskunft) kann ich "
    "Ihnen gern sofort zusenden.\n\n"
    "Mit freundlichen Grüßen\n{vorname} {nachname}\n{telefon}"
)

PROFIL_STANDARD = {
    "vorname": "", "nachname": "", "geburtsdatum": "", "familienstand": "",
    "strasse": "", "plz": "", "ort": "", "telefon": "", "email": "",
    "beruf": "", "arbeitgeber": "", "beschaeftigt_seit": "", "netto_einkommen": "",
    "personen": "1", "haustiere": "nein", "raucher": "nein",
    "einzug_ab": "", "wbs_vorhanden": "ja", "wbs_gueltig_bis": "", "wbs_raeume": "",
    "aktueller_vermieter": "", "ueber_mich": "", "mail_vorlage": STANDARD_VORLAGE,
    # Einkommen ohne Annahme einer Anstellung; Jobcenter-Angaben bleiben leer, bis man sie setzt.
    "einkommensart": "", "kdu_warm": "", "mietuebernahme": "nein",
}


def lade_profil() -> dict:
    daten = dict(PROFIL_STANDARD)
    if PROFIL_PFAD.exists():
        try:
            gespeichert = json.loads(PROFIL_PFAD.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            gespeichert = {}
        daten.update({k: str(v) for k, v in gespeichert.items() if k in PROFIL_STANDARD})
    return daten


def _email_gueltig(email: str) -> bool:
    """Grobe Prüfung auf name@domain.endung, ohne Regex und damit immer schnell."""
    if email.count("@") != 1 or any(zeichen.isspace() for zeichen in email):
        return False
    name, domain = email.split("@")
    teile = domain.split(".")
    return bool(name) and len(teile) >= 2 and all(teile)


def speichere_profil(roh: dict) -> dict:
    daten = {k: str(roh.get(k, PROFIL_STANDARD[k]) or "").strip() for k in PROFIL_STANDARD}
    if not daten["mail_vorlage"]:
        daten["mail_vorlage"] = STANDARD_VORLAGE
    if daten["email"] and not _email_gueltig(daten["email"]):
        raise ValueError("E-Mail-Adresse sieht ungültig aus")
    PROFIL_PFAD.parent.mkdir(parents=True, exist_ok=True)
    PROFIL_PFAD.write_text(json.dumps(daten, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "profil": daten}


# ------------------------------------------------------------
# Unterlagen
# ------------------------------------------------------------

def _sicherer_name(name: str) -> str:
    return re.sub(r"[^\w.\- äöüÄÖÜß]", "_", Path(name).stem).strip()[:80] or "Dokument"


def unterlagen() -> dict:
    liste = []
    for kat, label in KATEGORIEN.items():
        ordner = UNTERLAGEN_DIR / kat
        dateien = sorted(ordner.glob("*")) if ordner.exists() else []
        liste.append({
            "kategorie": kat, "label": label,
            "dateien": [
                {"name": p.name, "pfad": str(p.relative_to(BASIS)), "groesse": p.stat().st_size,
                 "datum": datetime.fromtimestamp(p.stat().st_mtime).isoformat(timespec="minutes")}
                for p in dateien if p.suffix.lower() in ENDUNGEN
            ],
        })
    return {"kategorien": liste}


def lade_hoch(kategorie: str, name: str, inhalt: bytes) -> dict:
    if kategorie not in KATEGORIEN:
        raise ValueError("Unbekannte Kategorie")
    endung = Path(name).suffix.lower()
    if endung not in ENDUNGEN:
        raise ValueError("Erlaubt sind PDF, PNG und JPG")
    ordner = innerhalb(UNTERLAGEN_DIR, kategorie)
    ordner.mkdir(parents=True, exist_ok=True)
    stamm = _sicherer_name(name)
    ziel = innerhalb(ordner, f"{stamm}{endung}")
    i = 2
    while ziel.exists():
        ziel = innerhalb(ordner, f"{stamm}_{i}{endung}")
        i += 1
    ziel.write_bytes(inhalt)
    return {"ok": True, "pfad": str((UNTERLAGEN_DIR / kategorie / ziel.name).relative_to(BASIS))}


def sicherer_pfad(rel: str) -> Path:
    """Löst einen relativen Pfad auf und erlaubt nur Dateien unter data/."""
    try:
        pfad = innerhalb(BASIS / "data", os.path.join(BASIS, rel))
    except ValueError:
        raise ValueError("Datei nicht gefunden") from None
    if not pfad.is_file():
        raise ValueError("Datei nicht gefunden")
    return pfad


def loesche(rel: str) -> dict:
    pfad = sicherer_pfad(rel)
    if not pfad.is_relative_to(UNTERLAGEN_DIR.resolve()):
        raise ValueError("Nur Unterlagen können entfernt werden")
    # in den Papierkorb statt endgültig löschen
    skript = 'on run argv\ntell application "Finder" to delete (POSIX file (item 1 of argv))\nend run'
    subprocess.run(["osascript", "-e", skript, str(pfad)], capture_output=True, timeout=30, check=True)
    return {"ok": True}


# ------------------------------------------------------------
# Bewerbungsmappe
# ------------------------------------------------------------

def _chrome() -> str | None:
    for p in ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
              "/Applications/Chromium.app/Contents/MacOS/Chromium",
              "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"):
        if Path(p).exists():
            return p
    return None


def _werkzeug(name: str) -> str | None:
    return shutil.which(name) or next(
        (p for p in (f"/opt/homebrew/bin/{name}", f"/usr/local/bin/{name}") if Path(p).exists()), None)


def _html_zu_pdf(html: str, ziel: Path) -> None:
    chrome = _chrome()
    if not chrome:
        raise RuntimeError("Für das Deckblatt wird Google Chrome gebraucht")
    with tempfile.TemporaryDirectory() as tmp:
        quelle = Path(tmp) / "deckblatt.html"
        quelle.write_text(html, encoding="utf-8")
        r = subprocess.run(
            [chrome, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
             f"--user-data-dir={tmp}/profil", "--no-pdf-header-footer", f"--print-to-pdf={ziel}",
             quelle.as_uri()],
            capture_output=True, timeout=90)
    if r.returncode != 0 or not ziel.exists():
        raise RuntimeError("Deckblatt-PDF fehlgeschlagen: " + r.stderr.decode("utf-8", "replace")[-300:])


def _bild_zu_pdf(bild: Path, ziel: Path) -> None:
    r = subprocess.run(["sips", "-s", "format", "pdf", str(bild), "--out", str(ziel)],
                       capture_output=True, timeout=60)
    if r.returncode != 0 or not ziel.exists():
        raise RuntimeError(f"{bild.name} konnte nicht umgewandelt werden")


def deckblatt_html(p: dict, inhalt: list[str], wohnung: str) -> str:
    e = htmlmod.escape
    name = " ".join(x for x in (p["vorname"], p["nachname"]) if x) or "Mietinteressent"
    ort = " ".join(x for x in (p["plz"], p["ort"]) if x)
    kontakt = [x for x in (", ".join(y for y in (p["strasse"], ort) if y), p["telefon"], p["email"]) if x]
    fakten = [
        ("Geburtsdatum", p["geburtsdatum"]), ("Familienstand", p["familienstand"]),
        ("Tätigkeit", p["beruf"]), ("Arbeitgeber / Träger", p["arbeitgeber"]),
        ("Seit", p["beschaeftigt_seit"]), ("Einkommensart", p["einkommensart"]),
        ("Nettoeinkommen", p["netto_einkommen"] and f"{p['netto_einkommen']} € / Monat"),
        ("Personen im Haushalt", p["personen"]), ("Haustiere", p["haustiere"]), ("Raucher", p["raucher"]),
        ("WBS", p["wbs_vorhanden"] == "ja" and " ".join(
            x for x in ("vorhanden", p["wbs_raeume"] and f"({p['wbs_raeume']} Räume)",
                        p["wbs_gueltig_bis"] and f"gültig bis {p['wbs_gueltig_bis']}") if x)),
        ("Einzug ab", p["einzug_ab"]),
        ("Mietzahlung", p["mietuebernahme"] == "ja" and "Übernahme durch das Jobcenter, Direktzahlung an Vermietung möglich"),
    ]
    zeilen = "".join(f"<tr><th>{e(k)}</th><td>{e(v)}</td></tr>" for k, v in fakten if v)
    ueber = f'<p class="u">{e(p["ueber_mich"])}</p>' if p["ueber_mich"] else ""
    return f"""<!doctype html><html lang="de"><head><meta charset="utf-8"><style>
@page {{ size: A4; margin: 0; }} html, body {{ margin: 0; }}
body {{ font-family: Helvetica, Arial, sans-serif; color: #1d2130; }}
.s {{ width: 210mm; height: 296mm; padding: 34mm 24mm 22mm; box-sizing: border-box; display: flex; flex-direction: column; }}
.bar {{ width: 22mm; height: 3px; background: #0f8a7e; margin-bottom: 12mm; }}
.k {{ font-size: 10.5pt; letter-spacing: .18em; text-transform: uppercase; color: #0f8a7e; font-weight: 700; }}
h1 {{ font-size: 27pt; margin: 5mm 0 2mm; line-height: 1.15; }}
.w {{ font-size: 13pt; color: #4a4f63; }}
.u {{ font-size: 11pt; line-height: 1.55; margin: 10mm 0 0; color: #33384a; }}
h2 {{ font-size: 9.5pt; letter-spacing: .12em; text-transform: uppercase; color: #0f8a7e; margin: 11mm 0 3mm; }}
table {{ border-collapse: collapse; font-size: 10.5pt; }}
th {{ text-align: left; font-weight: 400; color: #6b7088; padding: 1.4mm 10mm 1.4mm 0; }}
td {{ padding: 1.4mm 0; }}
ol {{ margin: 0; padding-left: 5mm; font-size: 10.5pt; line-height: 1.75; }}
.n {{ margin-top: auto; font-size: 10.5pt; line-height: 1.6; }}
.n b {{ font-size: 14pt; display: block; margin-bottom: 1.5mm; }}
</style></head><body><div class="s">
<div class="bar"></div><div class="k">Mietbewerbung</div>
<h1>{e(name)}</h1>{f'<div class="w">für {e(wohnung)}</div>' if wohnung else ''}
{ueber}
{f'<h2>Selbstauskunft (Kurzfassung)</h2><table>{zeilen}</table>' if zeilen else ''}
<h2>Inhalt</h2><ol>{"".join(f"<li>{e(x)}</li>" for x in inhalt)}</ol>
<div class="n"><b>{e(name)}</b>{"<br>".join(e(z) for z in kontakt)}<br>Stand: {date.today():%d.%m.%Y}</div>
</div></body></html>"""


def baue_mappe(daten: dict) -> dict:
    unite = _werkzeug("pdfunite")
    if not unite:
        raise RuntimeError("pdfunite fehlt – installieren mit: brew install poppler")
    dateien = [sicherer_pfad(rel) for rel in daten.get("dateien") or []]
    if not dateien:
        raise ValueError("Mindestens ein Dokument auswählen")
    p = lade_profil()
    wohnung = (daten.get("wohnung") or "").strip()
    inhalt = []
    for d in dateien:
        kat = d.parent.name
        inhalt.append(f"{KATEGORIEN.get(kat, 'Dokument')} – {d.stem}")
    MAPPEN_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        teile = [tmp / "00_deckblatt.pdf"]
        _html_zu_pdf(deckblatt_html(p, inhalt, wohnung), teile[0])
        for i, d in enumerate(dateien, 1):
            if d.suffix.lower() == ".pdf":
                teile.append(d)
            else:
                ziel = tmp / f"{i:02d}.pdf"
                _bild_zu_pdf(d, ziel)
                teile.append(ziel)
        zusatz = re.sub(r"[^\wäöüÄÖÜß-]+", "_", wohnung)[:40].strip("_")
        name = f"Bewerbungsmappe_{p['nachname'] or 'Mieter'}{'_' + zusatz if zusatz else ''}_{date.today():%Y-%m-%d}.pdf"
        ausgabe = MAPPEN_DIR / name
        r = subprocess.run([unite, *map(str, teile), str(ausgabe)], capture_output=True, timeout=120)
        if r.returncode != 0:
            raise RuntimeError("Zusammenführen fehlgeschlagen: " + r.stderr.decode("utf-8", "replace")[-300:])
    return {"ok": True, "pfad": str(ausgabe.relative_to(BASIS)), "seiten_dokumente": len(dateien)}


# ------------------------------------------------------------
# Anfrage per Apple Mail
# ------------------------------------------------------------

JOBCENTER_SATZ = (
    "Die Miete wird vom Jobcenter übernommen und kann auf Wunsch direkt an Sie überwiesen werden. "
    "Eine Mietangebotsbescheinigung reiche ich nach Ihrer Zusage gern sofort beim Jobcenter ein."
)


def mail_link(listing: dict, empfaenger: str = "", jobcenter_hinweis: bool = False) -> str:
    p = lade_profil()
    satz = JOBCENTER_SATZ if jobcenter_hinweis else ""
    werte = {**{k: v for k, v in p.items()}, "titel": listing.get("title") or "",
             "adresse": listing.get("address") or listing.get("stadtteil") or "", "link": listing.get("link") or "",
             "jobcenter_satz": satz}
    try:
        text = (p["mail_vorlage"] or STANDARD_VORLAGE).format(**werte)
    except (KeyError, IndexError, ValueError):
        text = STANDARD_VORLAGE.format(**werte)
    if satz and satz not in text:
        # Vorlage ohne {jobcenter_satz}: Hinweis vor die Grußformel setzen.
        teile = text.rsplit("Mit freundlichen Grüßen", 1)
        text = f"{teile[0].rstrip()}\n\n{satz}\n\nMit freundlichen Grüßen{teile[1]}" if len(teile) == 2 else f"{text}\n\n{satz}"
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if listing.get("link"):
        text += f"\n\nInserat: {listing['link']}"
    betreff = f"Mietanfrage: {listing.get('title') or 'Wohnung'}"
    return f"mailto:{quote(empfaenger)}?subject={quote(betreff)}&body={quote(text)}"


def oeffne_mail(listing: dict, empfaenger: str = "", jobcenter_hinweis: bool = False) -> dict:
    subprocess.run(["open", "-a", "Mail", mail_link(listing, empfaenger, jobcenter_hinweis)], check=True, capture_output=True, timeout=30)
    return {"ok": True}
