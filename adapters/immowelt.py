import re
import time

from adapters.base import SourceAdapter
from adapters.browser_utils import launch_page
from models import Listing

SEARCH_URL = "https://www.immowelt.de/suche/mieten/wohnung/sachsen/leipzig-04103/ad08de10168"
RATE_LIMIT_SECONDS = 1.5
AUSSTATTUNGS_KEYWORDS = ("Balkon", "Aufzug", "Keller")
FIRMEN_SCHLUESSELWOERTER = (
    "gmbh", "immobilien", "verwaltung", "vermietung", " ag", "kg", "e.k.", "hausverwaltung", "firma",
)
PREIS_LABELS = ("Warmmiete", "Kaltmiete", "Nebenkosten", "Kaution")

_KARTEN_EXTRACTION_JS = """
() => {
    const cards = Array.from(document.querySelectorAll('[data-testid="serp-core-classified-card-testid"]'));
    return cards.map(card => {
        const link = card.querySelector('a[href*="/expose/"]');
        const keyfactsEl = card.querySelector('[data-testid="cardmfe-keyfacts-testid"]');
        const addressEl = card.querySelector('[data-testid="cardmfe-description-box-address"]');
        const publisherEl = card.querySelector('[data-testid="cardmfe-agency-publisher-xl-test-id"]');
        return {
            link: link ? link.href.split('?')[0] : null,
            keyfactsText: keyfactsEl ? keyfactsEl.innerText : '',
            addressText: addressEl ? addressEl.innerText : '',
            publisherText: publisherEl ? publisherEl.innerText : '',
        };
    }).filter(k => k.link);
}
"""

_DETAIL_EXTRACTION_JS = """
() => {
    const priceSection = document.querySelector('[data-testid="cdp-price"]');
    const featuresSection = document.querySelector('[data-testid="cdp-features"]');
    return {
        priceText: priceSection ? priceSection.innerText : '',
        featuresText: featuresSection ? featuresSection.innerText : '',
        titleText: document.title,
    };
}
"""


class ImmoweltAdapter(SourceAdapter):
    def fetch_listings(self) -> list[Listing]:
        listings = []
        with launch_page() as page:
            page.goto(SEARCH_URL, timeout=30000)
            page.wait_for_selector('[data-testid="serp-core-classified-card-testid"]', timeout=30000)
            karten = page.evaluate(_KARTEN_EXTRACTION_JS)

            for karte in karten:
                time.sleep(RATE_LIMIT_SECONDS)
                detail_page = page.context.new_page()
                try:
                    detail_page.goto(karte["link"], timeout=30000)
                    detail_page.wait_for_selector('[data-testid="cdp-price"]', timeout=20000)
                    detailrohdaten = detail_page.evaluate(_DETAIL_EXTRACTION_JS)
                    listings.append(_build_listing(karte, detailrohdaten))
                except Exception as exc:
                    print(f"Immowelt: Inserat {karte.get('link')} übersprungen: {exc}")
                finally:
                    detail_page.close()
        return listings


def _parse_euro(value: str) -> float:
    cleaned = value.replace(".", "").replace("€", "").replace(",", ".").strip()
    match = re.search(r"[\d.]+", cleaned)
    if not match:
        raise ValueError(f"Konnte Euro-Betrag nicht aus '{value}' parsen")
    return float(match.group())


def _parse_preise(text: str) -> dict:
    zeilen = [zeile.strip() for zeile in text.split("\n") if zeile.strip()]
    werte = {}
    for i, zeile in enumerate(zeilen):
        if zeile in PREIS_LABELS:
            for folge_zeile in zeilen[i + 1:]:
                if re.fullmatch(r"[\d.,]+\s*€", folge_zeile):
                    werte[zeile] = _parse_euro(folge_zeile)
                    break
                if folge_zeile in PREIS_LABELS:
                    break
    return werte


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
    return teile[1] if len(teile) >= 2 else ""


def _ist_gewerblicher_anbieter(publisher_text: str) -> bool:
    text = publisher_text.lower()
    return any(schluesselwort in text for schluesselwort in FIRMEN_SCHLUESSELWOERTER)


def _external_id_aus_link(link: str) -> str:
    match = re.search(r"/expose/([a-f0-9-]+)", link)
    return match.group(1) if match else link


def _build_listing(karte: dict, detailrohdaten: dict) -> Listing:
    preise = _parse_preise(detailrohdaten["priceText"])
    if "Warmmiete" not in preise:
        raise ValueError(f"Warmmiete fehlt im Inserat {karte['link']}")
    if "Kaltmiete" not in preise:
        raise ValueError(f"Kaltmiete fehlt im Inserat {karte['link']}")

    keyfacts = _parse_keyfacts(karte["keyfactsText"])
    volltext = f"{karte['keyfactsText']} {detailrohdaten['featuresText']}".lower()
    ausstattung = [merkmal for merkmal in AUSSTATTUNGS_KEYWORDS if merkmal.lower() in volltext]

    return Listing(
        source="immowelt",
        external_id=_external_id_aus_link(karte["link"]),
        title=detailrohdaten.get("titleText", ""),
        address=karte["addressText"],
        stadtteil=_parse_stadtteil(karte["addressText"]),
        kaltmiete=preise["Kaltmiete"],
        link=karte["link"],
        vermietertyp="gesellschaft" if _ist_gewerblicher_anbieter(karte["publisherText"]) else "privat",
        nebenkosten=preise.get("Nebenkosten"),
        warmmiete=preise["Warmmiete"],
        kaution=preise.get("Kaution"),
        groesse_m2=keyfacts["groesse_m2"],
        zimmer=keyfacts["zimmer"],
        ausstattung=ausstattung,
    )
