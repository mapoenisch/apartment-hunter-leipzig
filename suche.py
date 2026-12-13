"""Sucheinstellungen des Cockpits (Stadt/PLZ/Ortsteile, Zimmer, Miete,
Verfügbarkeit, WBS, aktive Quellen) und der passende Filter für run.py.

Gespeichert in data/sucheinstellungen.json. Die Stadt ist aktuell auf Leipzig
festgelegt. Unbekannte Werte eines Inserats (z.B. keine Zimmerzahl) lassen es
immer durch – ein Filter sortiert nur aus, was nachweislich nicht passt.
"""

from __future__ import annotations

import json
import re
from copy import deepcopy
from datetime import date
from pathlib import Path

from stadtteile import LEIPZIG_STADTTEILE, STADTBEZIRKE  # noqa: F401 – STADTBEZIRKE für das Cockpit

PFAD = Path(__file__).resolve().parent / "data" / "sucheinstellungen.json"

QUELLEN = {
    "vlw_eg": "VLW eG (Genossenschaft)",
    "bgl": "BGL (Genossenschaft)",
    "lwb": "LWB (Gesellschaft)",
    "immowelt": "Immowelt (Portal)",
    "kleinanzeigen": "Kleinanzeigen (E-Mail-Suchauftrag)",
}

UNTERSTUETZTE_STADT = "Leipzig"

STANDARD = {
    "stadt": UNTERSTUETZTE_STADT,
    "plz": [],
    "ortsteile": [],
    "zimmer_min": None,
    "zimmer_max": None,
    "kalt_min": None,
    "kalt_max": None,
    "warm_min": None,
    "warm_max": None,
    "verfuegbar_ab": "",
    "wbs": "egal",  # "egal" | "ja" (nur WBS-Wohnungen) | "nein" (keine WBS-Wohnungen)
    # Kleinanzeigen ist aus, solange das Mail-Format des Suchauftrags unbestätigt ist.
    "quellen": {name: name != "kleinanzeigen" for name in QUELLEN},
}

ZAHLFELDER = ("zimmer_min", "zimmer_max", "kalt_min", "kalt_max", "warm_min", "warm_max")


def lade(pfad: Path = PFAD) -> dict:
    daten = deepcopy(STANDARD)
    if pfad.exists():
        try:
            gespeichert = json.loads(pfad.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            gespeichert = {}
        for key in STANDARD:
            if key in gespeichert:
                daten[key] = gespeichert[key]
        daten["quellen"] = {**STANDARD["quellen"], **(gespeichert.get("quellen") or {})}
    daten["stadt"] = UNTERSTUETZTE_STADT
    return daten


def _zahl(wert):
    if wert in (None, ""):
        return None
    zahl = float(str(wert).replace(",", "."))
    if zahl < 0:
        raise ValueError("Werte dürfen nicht negativ sein")
    return zahl


def pruefe(roh: dict) -> dict:
    daten = deepcopy(STANDARD)
    stadt = str(roh.get("stadt") or "").strip() or UNTERSTUETZTE_STADT
    if stadt.lower() != UNTERSTUETZTE_STADT.lower():
        raise ValueError(f"Aktuell wird nur {UNTERSTUETZTE_STADT} als Stadt unterstützt")
    daten["stadt"] = UNTERSTUETZTE_STADT
    plz = roh.get("plz") or []
    if isinstance(plz, str):
        plz = re.split(r"[\s,;]+", plz)
    daten["plz"] = sorted({p.strip() for p in plz if p and p.strip()})
    for p in daten["plz"]:
        if not re.fullmatch(r"\d{5}", p):
            raise ValueError(f"Ungültige PLZ: {p}")
    ortsteile = roh.get("ortsteile") or []
    unbekannt = [o for o in ortsteile if o not in LEIPZIG_STADTTEILE]
    if unbekannt:
        raise ValueError(f"Unbekannte Ortsteile: {', '.join(unbekannt)}")
    daten["ortsteile"] = list(ortsteile)
    for feld in ZAHLFELDER:
        daten[feld] = _zahl(roh.get(feld))
    for von, bis in (("zimmer_min", "zimmer_max"), ("kalt_min", "kalt_max"), ("warm_min", "warm_max")):
        if daten[von] is not None and daten[bis] is not None and daten[von] > daten[bis]:
            raise ValueError(f"„von“ ist größer als „bis“ ({von.split('_')[0]})")
    verfuegbar = str(roh.get("verfuegbar_ab") or "").strip()
    if verfuegbar:
        date.fromisoformat(verfuegbar)
    daten["verfuegbar_ab"] = verfuegbar
    if roh.get("wbs") not in ("egal", "ja", "nein"):
        raise ValueError("WBS muss egal, ja oder nein sein")
    daten["wbs"] = roh["wbs"]
    quellen = roh.get("quellen") or {}
    daten["quellen"] = {name: bool(quellen.get(name, True)) for name in QUELLEN}
    return daten


def speichere(roh: dict, pfad: Path = PFAD) -> dict:
    daten = pruefe(roh)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(json.dumps(daten, ensure_ascii=False, indent=2), encoding="utf-8")
    return daten


def _plz_aus(adresse: str) -> str | None:
    treffer = re.search(r"\b(\d{5})\b", adresse or "")
    return treffer.group(1) if treffer else None


def ausschlussgrund(row: dict, e: dict) -> str | None:
    """Gibt den Grund zurück, warum ein Inserat nicht zu den Sucheinstellungen
    passt, oder None, wenn es passt."""
    plz = _plz_aus(row.get("address") or "")
    if e["plz"] and plz and plz not in e["plz"]:
        return f"PLZ {plz} nicht in der Auswahl"
    stadtteil = row.get("stadtteil") or ""
    if e["ortsteile"] and stadtteil:
        teile = stadtteil.split("/")
        if not any(t in e["ortsteile"] for t in teile):
            return f"Ortsteil {stadtteil} nicht in der Auswahl"
    for feld, spalte, name in (
        ("zimmer", "zimmer", "Zimmer"),
        ("kalt", "kaltmiete", "Kaltmiete"),
        ("warm", "warmmiete", "Warmmiete"),
    ):
        wert = row.get(spalte)
        if wert is None:
            continue
        if e[f"{feld}_min"] is not None and wert < e[f"{feld}_min"]:
            return f"{name} unter Minimum"
        if e[f"{feld}_max"] is not None and wert > e[f"{feld}_max"]:
            return f"{name} über Maximum"
    if e["wbs"] == "ja" and not row.get("wbs_pflicht"):
        return "kein WBS-Inserat"
    if e["wbs"] == "nein" and row.get("wbs_pflicht"):
        return "WBS erforderlich"
    verfuegbar = row.get("verfuegbar_ab")
    if e["verfuegbar_ab"] and verfuegbar and str(verfuegbar)[:10] > e["verfuegbar_ab"]:
        return "erst später verfügbar"
    return None
