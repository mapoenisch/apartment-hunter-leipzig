import re
import time

from adapters.base import SourceAdapter
from adapters.browser_utils import launch_page
from models import Listing

SEARCH_URL = (
    "https://portal1s.easysquare.com/meinelwb/index.html"
    "?deeplink=%2FESQ_IA_REOBJ%2FESQ_VM_REOBJ_ALL"
)
MAX_WARMMIETE = 650
AUSSTATTUNGS_KEYWORDS = ("Balkon", "Aufzug", "Keller")
MIETOBJEKTNUMMER_LABEL = "Mietobjektnummer (Angebotsobjekt)"
# Diese Felder aktualisieren sich live gegen die echte Seite verifiziert
# nicht synchron - Mietobjektnummer wechselt oft, bevor Gesamtmiete/Kaltmiete/
# Stadtteil nachziehen. Die Stabilitätsprüfung muss daher auf ALLE hier
# gelisteten Felder warten, nicht nur auf die Mietobjektnummer, sonst kann sie
# eine neue Nummer mit noch alten Preis-/Stadtteil-Werten kombinieren.
STABILITAETS_FELDER = (MIETOBJEKTNUMMER_LABEL, "Gesamtmiete", "Kaltmiete", "Stadtteil")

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
    // Nur das Detail-Panel (kleinster gemeinsamer Vorfahre aller h6-Felder),
    // nicht document.body: daneben steht die Trefferliste, deren Karten
    // "Balkon" nennen und sonst jeder Wohnung einen Balkon geben würden.
    let panel = headings.length ? headings[0].parentElement : null;
    while (panel && !headings.every(h => panel.contains(h))) panel = panel.parentElement;
    return { felder: result, title, volltext: panel ? panel.innerText : '' };
}
"""


class LwbAdapter(SourceAdapter):
    def fetch_listings(self) -> list[Listing]:
        listings = []
        with launch_page() as page:
            page.goto(SEARCH_URL, timeout=30000)
            page.get_by_role("button", name="Ich suche eine Wohnung", exact=False).first.click()
            page.locator("text=Gesamtmiete bis").locator("xpath=following::input[1]").fill(str(MAX_WARMMIETE))
            page.get_by_role("button", name="Suchen").click()
            page.wait_for_selector(".formitem-generic", timeout=30000)

            # Die Ergebnisliste ist eine Master-Detail-Ansicht: ein Klick auf
            # eine Karte aktualisiert das Detail-Panel in-place, es findet
            # keine Navigation statt (kein go_back() nötig/möglich).
            anzahl = page.locator(".formitem-generic").count()
            vorherige_werte = None
            for index in range(anzahl):
                try:
                    page.locator(".formitem-generic").nth(index).click()
                    rohdaten = _warte_auf_stabiles_detail(page, vorherige_werte)
                    vorherige_werte = _stabilitaets_werte(rohdaten)
                    rohdaten["link"] = page.url
                    listings.append(_build_listing(rohdaten))
                except Exception as exc:
                    print(f"LWB: Inserat Nr. {index + 1} übersprungen: {exc}")
                    continue
        return listings


def _stabilitaets_werte(rohdaten: dict) -> tuple:
    return tuple(rohdaten["felder"].get(feld) for feld in STABILITAETS_FELDER)


def _warte_auf_stabiles_detail(page, vorherige_werte: tuple | None, timeout_s: float = 20.0, poll_s: float = 0.25) -> dict:
    """Wartet nach einem Klick, bis das Detail-Panel eingeschwungen ist. Ein
    einzelner Textwechsel bei nur einem Feld reicht als Signal nicht: das
    Panel aktualisiert seine Felder asynchron und nacheinander (Mietobjekt-
    nummer oft vor Stadtteil/Miete) - live gegen die echte Seite verifiziert
    lieferte ein Check nur auf die Mietobjektnummer bei jedem zweiten Klick
    eine neue Nummer kombiniert mit noch altem Stadtteil/Preis. Deshalb müssen
    ALLE Felder aus STABILITAETS_FELDER gemeinsam als Tupel stabil UND neu
    sein (zwei aufeinanderfolgende Abfragen liefern dasselbe Tupel), bevor das
    Panel als eingeschwungen gilt."""
    deadline = time.monotonic() + timeout_s
    letzte_werte = None
    while time.monotonic() < deadline:
        page.wait_for_timeout(int(poll_s * 1000))
        rohdaten = page.evaluate(_DETAIL_EXTRACTION_JS)
        werte = _stabilitaets_werte(rohdaten)
        mon = rohdaten["felder"].get(MIETOBJEKTNUMMER_LABEL)
        if mon and werte != vorherige_werte and werte == letzte_werte:
            return rohdaten
        letzte_werte = werte
    raise TimeoutError(f"LWB-Detailpanel wurde nicht stabil (letzte Werte: {letzte_werte!r})")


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

    volltext = f"{rohdaten['title']} {rohdaten.get('volltext', '')}"
    ausstattung = [
        merkmal for merkmal in AUSSTATTUNGS_KEYWORDS
        if re.search(rf"\b{merkmal}\b", volltext, re.IGNORECASE)
    ]

    # Live verifiziert: ohne Pflicht steht "nein", mit Pflicht NICHT "ja",
    # sondern der Text "WBS erforderlich". Deshalb alles außer "nein" als
    # Pflicht werten, dazu der Titel ("Mit weißem Wohnberechtigungsschein").
    wbs_wert = felder.get("WBS erforderlich", "").strip().lower()
    wbs_pflicht = wbs_wert not in ("", "nein") or bool(
        re.search(r"\bWBS\b|Wohnberechtigungsschein", rohdaten["title"], re.IGNORECASE)
    )

    return Listing(
        source="lwb",
        external_id=external_id,
        title=rohdaten["title"],
        address="",
        stadtteil=felder.get("Stadtteil", ""),
        kaltmiete=kaltmiete,
        link=rohdaten["link"],
        vermietertyp="gesellschaft",
        nebenkosten=nebenkosten,
        warmmiete=warmmiete,
        kaution=kaution,
        ausstattung=ausstattung,
        wbs_pflicht=wbs_pflicht,
    )
