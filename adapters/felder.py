"""Gemeinsame Umwandlung von Textangaben der Quellen."""
import re
from datetime import date


def parse_datum(text: str | None, heute: date) -> date | None:
    """„sofort“ zählt als heute, Unklares wie „nach Vereinbarung“ als unbekannt."""
    if not text:
        return None
    if re.search(r"\bsofort\b", text, re.IGNORECASE):
        return heute
    treffer = re.search(r"\b(\d{1,2})\.(\d{1,2})\.(\d{4})\b", text)
    if not treffer:
        return None
    tag, monat, jahr = map(int, treffer.groups())
    try:
        return date(jahr, monat, tag)
    except ValueError:
        return None


def parse_zahl(text: str | None) -> float | None:
    treffer = re.search(r"\d+(?:,\d+)?", text or "")
    return float(treffer.group().replace(",", ".")) if treffer else None


def finde_feld(details: dict, bezeichnung: str) -> str | None:
    """Wert zu einer Bezeichnung, unabhängig von Groß- und Kleinschreibung."""
    return next((wert for name, wert in details.items() if name.lower() == bezeichnung.lower()), None)
