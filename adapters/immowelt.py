import re

from adapters.base import SourceAdapter
from adapters.browser_utils import launch_page
from models import Listing
from stadtteile import bestimme_stadtteil

SEARCH_URL = "https://www.immowelt.de/suche/mieten/wohnung/sachsen/leipzig-04103/ad08de10168"
AUSSTATTUNGS_KEYWORDS = ("Balkon", "Aufzug", "Keller")
FIRMEN_SCHLUESSELWOERTER = (
    "gmbh", "immobilien", "verwaltung", "vermietung", "e.k.", "hausverwaltung", "firma",
)
# Kurze, mehrdeutige Rechtsform-Kürzel, die als bloßer Teilstring in Namen
# false-positiven würden (z.B. "ag" in "Frau Agnes Müller") - werden separat
# per Wortgrenzen-Regex geprüft statt per einfachem `in`-Check.
FIRMEN_SCHLUESSELWOERTER_WORTGRENZE = ("ag", "kg")

# Live gegen die echte Seite verifiziert (2026-09-23): jeder Aufruf einer
# /expose/-Detailseite wird von Immowelts DataDome-Bot-Schutz mit HTTP 403
# geblockt (bestätigt auch mit korrektem Referer und akzeptiertem Cookie-
# Consent) - dieselbe Kategorie Sperre wie bei ImmoScout24. Der Adapter
# liest daher ausschließlich Daten aus der Trefferliste selbst, die nicht
# gesperrt ist; siehe _build_listing für die Konsequenz beim Warmmiete-Feld.
_KARTEN_EXTRACTION_JS = """
() => {
    const cards = Array.from(document.querySelectorAll('[data-testid="serp-core-classified-card-testid"]'));
    return cards.map(card => {
        const link = card.querySelector('a[href*="/expose/"]');
        const keyfactsEl = card.querySelector('[data-testid="cardmfe-keyfacts-testid"]');
        const addressEl = card.querySelector('[data-testid="cardmfe-description-box-address"]');
        const publisherEl = card.querySelector('[data-testid="cardmfe-agency-publisher-xl-test-id"]');
        const priceEl = card.querySelector('[data-testid="cardmfe-price-testid"]');
        const descriptionEl = card.querySelector('[data-testid="cardmfe-description-text-test-id"]');
        // Der Titel hat kein eigenes data-testid, aber die Keyfacts-Zeile
        // folgt strukturell immer direkt darauf - robuster als sich auf
        // generierte CSS-Klassennamen zu verlassen.
        const titleEl = keyfactsEl ? keyfactsEl.previousElementSibling : null;
        return {
            link: link ? link.href.split('?')[0] : null,
            keyfactsText: keyfactsEl ? keyfactsEl.innerText : '',
            addressText: addressEl ? addressEl.innerText : '',
            publisherText: publisherEl ? publisherEl.innerText : '',
            priceText: priceEl ? priceEl.innerText : '',
            titleText: titleEl ? titleEl.innerText : '',
            descriptionText: descriptionEl ? descriptionEl.innerText : '',
        };
    }).filter(k => k.link);
}
"""


class ImmoweltAdapter(SourceAdapter):
    liefert_bestand = False  # nur die erste Trefferseite

    def fetch_listings(self) -> list[Listing]:
        listings = []
        with launch_page() as page:
            page.goto(SEARCH_URL, timeout=30000)
            page.wait_for_selector('[data-testid="serp-core-classified-card-testid"]', timeout=30000)
            karten = page.evaluate(_KARTEN_EXTRACTION_JS)

            for karte in karten:
                try:
                    listings.append(_build_listing(karte))
                except Exception as exc:
                    print(f"Immowelt: Inserat {karte.get('link')} übersprungen: {exc}")
        return listings


def _parse_euro(value: str) -> float:
    cleaned = value.replace(".", "").replace("€", "").replace(",", ".").strip()
    match = re.search(r"[\d.]+", cleaned)
    if not match:
        raise ValueError(f"Konnte Euro-Betrag nicht aus '{value}' parsen")
    return float(match.group())


def _parse_karten_preis(text: str) -> float | None:
    """Parst den Preisblock der Trefferkarte (z.B. "1.507 €\\nKaltmiete").
    Anders als die (gesperrte) Detailseite zeigt die Karte nur einen einzigen
    Betrag ohne Aufschlüsselung."""
    zeilen = [zeile.strip() for zeile in text.split("\n") if zeile.strip()]
    if not zeilen:
        return None
    try:
        return _parse_euro(zeilen[0])
    except ValueError:
        return None


def _parse_keyfacts(text: str) -> dict:
    teile = [teil.strip() for teil in text.split("·")]
    zimmer = None
    groesse_m2 = None
    for teil in teile:
        if "Zimmer" in teil:
            match = re.search(r"[\d.,]+", teil)
            zimmer = float(match.group().replace(",", ".")) if match else None
        elif "m²" in teil:
            match = re.search(r"[\d.,]+", teil)
            groesse_m2 = float(match.group().replace(",", ".")) if match else None
    return {"zimmer": zimmer, "groesse_m2": groesse_m2}


def _parse_stadtteil(address_text: str) -> str:
    teile = [teil.strip() for teil in address_text.split(",")]
    if len(teile) >= 2:
        return teile[1]
    return bestimme_stadtteil(address_text)


def _ist_gewerblicher_anbieter(publisher_text: str) -> bool:
    text = publisher_text.lower()
    if any(schluesselwort in text for schluesselwort in FIRMEN_SCHLUESSELWOERTER):
        return True
    return any(
        re.search(rf"\b{re.escape(schluesselwort)}\b", text)
        for schluesselwort in FIRMEN_SCHLUESSELWOERTER_WORTGRENZE
    )


def _external_id_aus_link(link: str) -> str:
    match = re.search(r"/expose/([a-f0-9-]+)", link)
    return match.group(1) if match else link


def _build_listing(karte: dict) -> Listing:
    kaltmiete = _parse_karten_preis(karte["priceText"])
    if kaltmiete is None:
        raise ValueError(f"Kein Preis gefunden für {karte['link']}")

    keyfacts = _parse_keyfacts(karte["keyfactsText"])
    volltext = f"{karte['keyfactsText']} {karte.get('descriptionText', '')}".lower()
    ausstattung = [merkmal for merkmal in AUSSTATTUNGS_KEYWORDS if merkmal.lower() in volltext]

    return Listing(
        source="immowelt",
        external_id=_external_id_aus_link(karte["link"]),
        title=karte.get("titleText", ""),
        address=karte["addressText"],
        stadtteil=_parse_stadtteil(karte["addressText"]),
        kaltmiete=kaltmiete,
        link=karte["link"],
        vermietertyp="gesellschaft" if _ist_gewerblicher_anbieter(karte["publisherText"]) else "privat",
        # Die Trefferkarte zeigt nur die Kaltmiete, keine Nebenkosten (die
        # Aufschlüsselung steckt auf der gesperrten Detailseite, siehe oben).
        # Kaltmiete <= Warmmiete gilt immer, daher als konservativer Proxy
        # fürs Warmmiete-Hard-Gate verwendet: kein echter Treffer geht
        # dadurch verloren, aber Inserate mit hohen Nebenkosten können die
        # 650€-Grenze in Wirklichkeit überschreiten und müssen manuell
        # aussortiert werden.
        warmmiete=kaltmiete,
        groesse_m2=keyfacts["groesse_m2"],
        zimmer=keyfacts["zimmer"],
        ausstattung=ausstattung,
    )
