import math
import re
import time
from datetime import date

from adapters.base import SourceAdapter
from adapters.browser_utils import launch_page
from adapters.felder import parse_datum, parse_zahl
from models import Listing

SEARCH_URL = (
    "https://portal1s.easysquare.com/meinelwb/index.html"
    "?deeplink=%2FESQ_IA_REOBJ%2FESQ_VM_REOBJ_ALL"
)
AUSSTATTUNGS_KEYWORDS = ("Balkon", "Aufzug", "Keller")
MIETOBJEKTNUMMER_LABEL = "Mietobjektnummer (Angebotsobjekt)"
# Diese Felder aktualisieren sich live gegen die echte Seite verifiziert
# nicht synchron - Mietobjektnummer wechselt oft, bevor Gesamtmiete/Kaltmiete/
# Stadtteil nachziehen. Die Stabilitätsprüfung muss daher auf ALLE hier
# gelisteten Felder warten, nicht nur auf die Mietobjektnummer, sonst kann sie
# eine neue Nummer mit noch alten Preis-/Stadtteil-Werten kombinieren.
STABILITAETS_FELDER = (MIETOBJEKTNUMMER_LABEL, "Gesamtmiete", "Kaltmiete", "Stadtteil")
# Diese Angaben stehen nur im Kopf des Detail-Panels, ohne eigene Überschrift.
VOLLTEXT_FELDER = ("Wohnfläche", "Zimmer", "Verfügbar ab")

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
        self.unvollstaendig = False
        self.unlesbar = set()
        listings = []
        with launch_page() as page:
            page.goto(SEARCH_URL, timeout=30000)
            page.get_by_role("button", name="Ich suche eine Wohnung", exact=False).first.click()
            page.locator("text=Gesamtmiete bis").locator("xpath=following::input[1]").fill(self._suchgrenze())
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
                    try:
                        listings.append(_build_listing(rohdaten))
                    except ValueError as exc:  # Pflichtangabe fehlt im Inserat
                        print(f"LWB: Inserat Nr. {index + 1} übersprungen: {exc}")
                        self.unlesbar.add(_external_id(rohdaten))
                except Exception as exc:
                    print(f"LWB: Inserat Nr. {index + 1} übersprungen: {exc}")
                    self.unvollstaendig = True
        return listings

    def _suchgrenze(self) -> str:
        """Wert für „Gesamtmiete bis“: auf volle Euro aufgerundet, ohne Grenze leer."""
        return "" if self.warm_max is None else str(math.ceil(self.warm_max))


def _volltext_feld(volltext: str, label: str) -> str | None:
    """Nächste nicht leere Zeile nach der Zeile, die genau `label` lautet."""
    zeilen = [zeile.strip() for zeile in volltext.splitlines() if zeile.strip()]
    return next((wert for name, wert in zip(zeilen, zeilen[1:]) if name == label), None)


def _adresse(volltext: str) -> str:
    """„Siegfriedstr. 8, 04279 Leipzig“ aus der Kopfzeile, ohne die Lage im Haus."""
    treffer = re.search(r"^[^\n,]+, *\d{5} [^\n,]+", volltext, re.MULTILINE)
    return treffer.group().strip() if treffer else ""


def _stabilitaets_werte(rohdaten: dict) -> tuple:
    volltext = rohdaten.get("volltext", "")
    return (
        *(rohdaten["felder"].get(feld) for feld in STABILITAETS_FELDER),
        _adresse(volltext),
        *(_volltext_feld(volltext, feld) for feld in VOLLTEXT_FELDER),
    )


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


def _external_id(rohdaten: dict) -> str:
    nummer = rohdaten["felder"].get(MIETOBJEKTNUMMER_LABEL, "")
    treffer = re.search(r"\((\d+)\)", nummer)
    return treffer.group(1) if treffer else nummer or rohdaten["title"]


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

    detailtext = rohdaten.get("volltext", "")
    volltext = f"{rohdaten['title']} {detailtext}"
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
        external_id=_external_id(rohdaten),
        title=rohdaten["title"],
        address=_adresse(detailtext),
        stadtteil=felder.get("Stadtteil", ""),
        kaltmiete=kaltmiete,
        link=rohdaten["link"],
        vermietertyp="gesellschaft",
        nebenkosten=nebenkosten,
        warmmiete=warmmiete,
        kaution=kaution,
        groesse_m2=parse_zahl(_volltext_feld(detailtext, "Wohnfläche")),
        zimmer=parse_zahl(_volltext_feld(detailtext, "Zimmer")),
        ausstattung=ausstattung,
        wbs_pflicht=wbs_pflicht,
        verfuegbar_ab=parse_datum(_volltext_feld(detailtext, "Verfügbar ab"), date.today()),
    )
