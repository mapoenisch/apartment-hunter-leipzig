import re

from adapters.base import SourceAdapter
from adapters.browser_utils import launch_page
from models import Listing

SEARCH_URL = (
    "https://portal1s.easysquare.com/meinelwb/index.html"
    "?deeplink=%2FESQ_IA_REOBJ%2FESQ_VM_REOBJ_ALL"
)
MAX_WARMMIETE = 650
AUSSTATTUNGS_KEYWORDS = ("Balkon", "Aufzug", "Keller")

_DETAIL_EXTRACTION_JS = """
() => {
    const headings = Array.from(document.querySelectorAll('h6'));
    const result = {};
    for (const h of headings) {
        const label = h.textContent.trim();
        const full = h.parentElement.textContent.trim();
        const value = full.startsWith(label) ? full.slice(label.length).trim() : full;
        result[label] = value;
    }
    const title = document.querySelector('h2')?.textContent.trim() || '';
    return { felder: result, title, volltext: document.body.innerText };
}
"""


class LwbAdapter(SourceAdapter):
    def fetch_listings(self) -> list[Listing]:
        listings = []
        with launch_page() as page:
            page.goto(SEARCH_URL, timeout=30000)
            page.get_by_text("Ich suche eine Wohnung", exact=True).click()
            page.locator("text=Gesamtmiete bis").locator("xpath=following::input[1]").fill(str(MAX_WARMMIETE))
            page.get_by_role("button", name="Suchen").click()
            page.wait_for_selector(".formitem-generic", timeout=30000)

            anzahl = page.locator(".formitem-generic").count()
            for index in range(anzahl):
                try:
                    page.locator(".formitem-generic").nth(index).click()
                    page.wait_for_selector("h6", timeout=15000)
                    rohdaten = page.evaluate(_DETAIL_EXTRACTION_JS)
                    listings.append(_build_listing(rohdaten))
                    page.go_back()
                    page.wait_for_selector(".formitem-generic", timeout=30000)
                except Exception as exc:
                    print(f"LWB: Inserat Nr. {index + 1} übersprungen: {exc}")
                    continue
        return listings


def _parse_euro(value: str) -> float:
    cleaned = value.replace(".", "").replace(",", ".").replace("EUR", "").strip()
    match = re.search(r"[\d.]+", cleaned)
    if not match:
        raise ValueError(f"Konnte Euro-Betrag nicht aus '{value}' parsen")
    return float(match.group())


def _build_listing(rohdaten: dict) -> Listing:
    felder = rohdaten["felder"]

    if "Gesamtmiete" not in felder:
        raise ValueError("Gesamtmiete fehlt im LWB-Inserat")
    warmmiete = _parse_euro(felder["Gesamtmiete"])
    if "Kaltmiete" not in felder:
        raise ValueError("Kaltmiete fehlt im LWB-Inserat")
    kaltmiete = _parse_euro(felder["Kaltmiete"])
    nebenkosten = _parse_euro(felder["Betriebskosten"]) if "Betriebskosten" in felder else None
    kaution = _parse_euro(felder["Kaution"]) if "Kaution" in felder else None

    external_id_match = re.search(r"\((\d+)\)", felder.get("Mietobjektnummer (Angebotsobjekt)", ""))
    external_id = (
        external_id_match.group(1)
        if external_id_match
        else felder.get("Mietobjektnummer (Angebotsobjekt)", rohdaten["title"])
    )

    volltext = rohdaten.get("volltext", "").lower()
    ausstattung = [merkmal for merkmal in AUSSTATTUNGS_KEYWORDS if merkmal.lower() in volltext]

    wbs_wert = felder.get("WBS erforderlich", "nein").strip().lower()
    wbs_pflicht = wbs_wert == "ja"

    return Listing(
        source="lwb",
        external_id=external_id,
        title=rohdaten["title"],
        address="",
        stadtteil=felder.get("Stadtteil", ""),
        kaltmiete=kaltmiete,
        link=SEARCH_URL,
        vermietertyp="gesellschaft",
        nebenkosten=nebenkosten,
        warmmiete=warmmiete,
        kaution=kaution,
        ausstattung=ausstattung,
        wbs_pflicht=wbs_pflicht,
    )
