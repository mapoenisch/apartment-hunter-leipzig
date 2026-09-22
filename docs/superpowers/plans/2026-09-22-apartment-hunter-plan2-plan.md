# Apartment Hunter Leipzig – Plan 2 Implementation Plan (Plan 2 von 3)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Vier weitere Datenquellen anbinden – BGL (Genossenschaft), LWB (Gesellschaft, JS-Portal), Immowelt (Portal, JS-App) und Kleinanzeigen (nativer E-Mail-Suchauftrag statt Scraping) – und alle vier in den bestehenden `run.py`-Suchlauf einhängen.

**Architecture:** Vier neue, unabhängige Source-Adapter nach dem etablierten Muster aus Plan 1 (`fetch_listings() -> list[Listing]`). BGL nutzt wie VLW eG einfaches HTTP+BeautifulSoup. LWB und Immowelt sind clientseitig gerenderte Apps (SAPUI5 bzw. React) und brauchen einen Headless-Browser (Playwright) – dafür ein gemeinsames `adapters/browser_utils.py`. Kleinanzeigen wird nicht gescraped, sondern per IMAP über den bereits eingerichteten nativen Suchauftrag ausgelesen. Ein neues `stadtteile.py`-Modul liefert eine gemeinsame Stadtteil-Erkennung per Textsuche für Quellen ohne strukturiertes Stadtteil-Feld (BGL).

**Tech Stack:** Python 3.11+, `requests`, `beautifulsoup4`, `PyYAML` (bereits vorhanden), neu: `playwright` (mit `chromium`-Browser), Standardbibliothek `imaplib`/`email` für IMAP.

**Spec:** [docs/superpowers/specs/2026-09-22-apartment-hunter-design.md](../specs/2026-09-22-apartment-hunter-design.md) (Abschnitt 4.1 – Source-Adapter)

## Recherche-Ergebnisse (2026-09-22, alle live verifiziert)

- **BGL** (`bgl.de/vermietung/wohnungsangebot`): Sauberes, serverseitig gerendertes HTML (Joomla + osproperty). Suchseite listet `.property-card`-Elemente mit Link zur Detailseite. Detailseite hat zwei `<ul class="facts">`-Blöcke (Steckbrief + Kosten) mit `<li><span>Label</span><strong>Wert</strong></li>`-Paaren. Kein strukturiertes Stadtteil-Feld – wird per Textsuche in Objekt-/Lagebeschreibung erkannt. Kein veröffentlichter Genossenschaftsanteil-Betrag (bleibt `None`, Scoring-Engine behandelt das bereits neutral).
- **LWB** (`portal1s.easysquare.com/meinelwb`): SAPUI5-Single-Page-App. Über den Button "Ich suche eine Wohnung" per Playwright erreichbar, ohne Login. Nach Setzen des Filters "Gesamtmiete bis" und Klick auf "Suchen" erscheinen Ergebniskarten (`.formitem-generic`). Klick auf eine Karte öffnet ein Detail-Panel mit generischem `<h6>Label</h6>Wert`-Muster (Stadtteil, Mietobjektnummer, **WBS erforderlich: ja/nein – strukturiert!**, Kaltmiete, Betriebskosten, Heizkosten, Gesamtmiete, Kaution). IDs sind pro Sitzung dynamisch generiert – Selektoren dürfen sich NICHT auf `id="__xyz"` verlassen, nur auf Tag-Struktur (h6) und Text.
- **Immowelt** (`immowelt.de/suche/...`): React-Micro-Frontend-App, Daten werden erst im Browser nachgeladen (kein Inhalt im initialen HTML). Suchergebniskarten haben stabile `data-testid`-Attribute (`serp-core-classified-card-testid`, `cardmfe-keyfacts-testid`, `cardmfe-description-box-address`). Detailseite (`/expose/<uuid>`) hat `[data-testid="cdp-price"]` mit Zeilen-für-Zeile-Text "Warmmiete\n785 €\nKaltmiete\n18,62 €/m²\n676 €\nNebenkosten\n109 €\n...\nKaution\n2.028 €" und `[data-testid="cdp-features"]` mit einer Freitext-Merkmalsliste.
- **ImmoScout24**: Blockiert bereits auf CDN-Ebene (CloudFront HTTP 401, auch mit realistischen Browser-Headern) – laut Nutzerentscheidung bewusst **nicht** Teil dieses Plans.
- **WG Kontakt eG**: Eigene Wohnungssuche aktuell wegen technischer Störung offline (verweisen selbst auf ImmoScout24) – laut Nutzerentscheidung bewusst **nicht** Teil dieses Plans.
- **Kleinanzeigen**: Nutzer hat bereits einen Suchauftrag mit E-Mail-Benachrichtigung sowie ein Gmail-App-Passwort eingerichtet. **Bekannte Einschränkung:** Der genaue HTML-Aufbau der Benachrichtigungsmail wurde NICHT an einer echten Mail verifiziert (noch keine erhalten) – die Parsing-Logik ist ein dokumentierter Best-Effort-Ansatz basierend auf dem bekannten Link-Muster `/s-anzeige/<slug>/<id>` und muss beim Eintreffen der ersten echten Mail geprüft/angepasst werden.

## Global Constraints

- Python 3.11+, keine Platzhalter/TBD im Code.
- Jeder HTTP-Request setzt einen realistischen `User-Agent`-Header; mindestens 1,5 Sekunden Pause zwischen aufeinanderfolgenden Requests an dieselbe Quelle.
- Playwright-Browser läuft `headless=True`.
- Jeder Adapter isoliert Fehler pro Einzelinserat (try/except + `continue`) – ein defektes Inserat darf nicht den gesamten Adapter-Lauf abbrechen (siehe Plan-1-Fix 3).
- Fehlt ein für das Hard Gate nötiges Feld (Warmmiete) oder ist es nicht parsbar, muss eine Exception geworfen werden – NIEMALS ein stiller Default-Wert wie `0.0` (siehe Plan-1-Fix 1).
- `vermietertyp` ist eines von `"privat"`, `"gesellschaft"`, `"genossenschaft"` (siehe `models.py`).
- Lokale Zugangsdaten (Kleinanzeigen-IMAP) liegen ausschließlich in `config/local_kleinanzeigen.yaml`, die per `.gitignore`-Regel `config/local_*.yaml` bereits ausgeschlossen ist – niemals Zugangsdaten in committeten Dateien.

---

## Task 1: Gemeinsame Infrastruktur (Stadtteil-Erkennung, Playwright-Setup)

**Files:**
- Create: `stadtteile.py`
- Create: `adapters/browser_utils.py`
- Modify: `requirements.txt`
- Test: `tests/test_stadtteile.py`

**Interfaces:**
- Produces: `LEIPZIG_STADTTEILE: list[str]` (alle Stadtteil-Namen, identisch zu den Keys in `wohnung-scoring-engine/kriterien.yaml`'s `stadtteile_modifier`), `finde_stadtteil(text: str) -> str` (gibt den ersten gefundenen Stadtteil-Namen zurück, `""` wenn keiner gefunden wird). `launch_page()` – Context-Manager, liefert eine Playwright `Page` mit gesetztem User-Agent, schließt den Browser beim Verlassen.

- [ ] **Step 1: requirements.txt erweitern**

Füge `playwright==1.47.0` als neue Zeile zu `requirements.txt` hinzu (nach den bestehenden Einträgen).

- [ ] **Step 2: Failing Test schreiben**

`tests/test_stadtteile.py`:

```python
from stadtteile import LEIPZIG_STADTTEILE, finde_stadtteil


def test_findet_stadtteil_in_objektbeschreibung():
    text = (
        "Der WK 2 in unmittelbarer Nachbarschaft zu Leipzig-Lindenau profitiert "
        "von den zahlreichen Grünflächen und Parks."
    )
    assert finde_stadtteil(text) == "Lindenau"


def test_bevorzugt_laengeren_namen_bei_teilstring_ueberschneidung():
    assert finde_stadtteil("Wohnung in Zentrum-Ost, Leipzig") == "Zentrum-Ost"


def test_gibt_leerstring_zurueck_wenn_nichts_gefunden():
    assert finde_stadtteil("Wohnung in einer anderen Stadt") == ""


def test_liste_enthaelt_alle_63_stadtteile():
    assert len(LEIPZIG_STADTTEILE) == 63
    assert "Connewitz" in LEIPZIG_STADTTEILE
    assert "Knautkleeberg-Knauthain" in LEIPZIG_STADTTEILE
```

- [ ] **Step 3: Test ausführen, muss fehlschlagen**

Run: `python -m pytest tests/test_stadtteile.py -v`
Expected: FAIL mit `ModuleNotFoundError: No module named 'stadtteile'`

- [ ] **Step 4: Implementierung**

`stadtteile.py`:

```python
LEIPZIG_STADTTEILE: list[str] = [
    "Zentrum", "Zentrum-Ost", "Zentrum-Südost", "Zentrum-Süd", "Zentrum-West",
    "Zentrum-Nordwest", "Zentrum-Nord",
    "Schönefeld-Abtnaundorf", "Schönefeld-Ost", "Mockau-Süd", "Mockau-Nord",
    "Thekla", "Plaußig-Portitz",
    "Neustadt-Neuschönefeld", "Volkmarsdorf", "Anger-Crottendorf",
    "Sellerhausen-Stünz", "Paunsdorf", "Heiterblick", "Mölkau", "Engelsdorf",
    "Baalsdorf", "Althen-Kleinpösna",
    "Reudnitz-Thonberg", "Stötteritz", "Probstheida", "Meusdorf",
    "Liebertwolkwitz", "Holzhausen",
    "Südvorstadt", "Connewitz", "Marienbrunn", "Lößnig", "Dölitz-Dösen",
    "Schleußig", "Plagwitz", "Kleinzschocher", "Großzschocher",
    "Knautkleeberg-Knauthain", "Hartmannsdorf-Knautnaundorf",
    "Schönau", "Grünau-Ost", "Grünau-Mitte", "Grünau-Siedlung",
    "Lausen-Grünau", "Grünau-Nord", "Miltitz",
    "Lindenau", "Altlindenau", "Neulindenau", "Leutzsch", "Böhlitz-Ehrenberg",
    "Burghausen-Rückmarsdorf",
    "Möckern", "Wahren", "Lützschena-Stahmeln", "Lindenthal",
    "Gohlis-Süd", "Gohlis-Mitte", "Gohlis-Nord", "Eutritzsch", "Seehausen",
    "Wiederitzsch",
]


def finde_stadtteil(text: str) -> str:
    """Sucht den ersten bekannten Leipziger Stadtteil, der als Teilstring im
    übergebenen Text vorkommt (z.B. in einer Adresse oder Objektbeschreibung).
    Längere Namen zuerst prüfen, damit z.B. 'Zentrum-Ost' vor 'Zentrum'
    gefunden wird. Gibt "" zurück, wenn kein bekannter Stadtteil gefunden wird."""
    for name in sorted(LEIPZIG_STADTTEILE, key=len, reverse=True):
        if name in text:
            return name
    return ""
```

`adapters/browser_utils.py`:

```python
from contextlib import contextmanager

from playwright.sync_api import sync_playwright

USER_AGENT = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"


@contextmanager
def launch_page():
    """Startet einen headless Chromium-Browser und liefert eine einzelne Page.
    Wird von Adaptern genutzt, die JavaScript-Single-Page-Apps rendern müssen
    (LWB, Immowelt) - im Gegensatz zu den einfachen requests-basierten Adaptern
    (VLW eG, BGL), deren HTML bereits serverseitig gerendert ist."""
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page(user_agent=USER_AGENT)
        try:
            yield page
        finally:
            browser.close()
```

- [ ] **Step 5: Playwright installieren und Test ausführen**

Run: `pip install -r requirements.txt && playwright install chromium && python -m pytest tests/test_stadtteile.py -v`
Expected: PASS (4 Tests). `browser_utils.py` wird hier nicht direkt getestet (kein Unit-Test ohne echten Browser/Netzwerk sinnvoll) – es wird implizit durch die manuelle Erprobung in Task 3/4 genutzt. Das ist eine bekannte Testlücke, siehe README.

- [ ] **Step 6: Commit**

```bash
git add stadtteile.py adapters/browser_utils.py requirements.txt tests/test_stadtteile.py
git commit -m "feat: Stadtteil-Erkennung und Playwright-Infrastruktur für Plan 2"
```

---

## Task 2: BGL Source-Adapter

**Files:**
- Create: `adapters/bgl.py`
- Create: `tests/fixtures/bgl_search_sample.html`
- Create: `tests/fixtures/bgl_detail_sample.html`
- Test: `tests/test_bgl_adapter.py`

**Interfaces:**
- Consumes: `Listing` (`models.py`), `SourceAdapter` (`adapters/base.py`), `finde_stadtteil` (`stadtteile.py`, Task 1)
- Produces: `BglAdapter(SourceAdapter)` mit `fetch_listings() -> list[Listing]`

Hinweis zur realen Website-Struktur (verifiziert am 2026-09-22): Suchseite `https://www.bgl.de/vermietung/wohnungsangebot` rendert jedes Angebot als `<div class="property-card ...">` mit `<h2 class="... card-title"><a href="/mietwohnungen/...">Titel</a></h2>`. Die Detailseite enthält zwei `<ul class="facts">`-Blöcke mit `<li><span>Label</span><strong>Wert</strong></li>`-Paaren – ein Sonderfall: die "Gesamtmiete"-Zeile hat ein verschachteltes `<span><strong>Gesamtmiete</strong><br><small>zzgl. Genossenschaftsanteile</small></span>` als Label, das Label-Parsing muss das berücksichtigen (nur den Text im verschachtelten `<strong>` nehmen, nicht den `<small>`-Zusatz).

- [ ] **Step 1: Fixture-Dateien anlegen**

`tests/fixtures/bgl_search_sample.html`:

```html
<html><body>
<div id="propertyContainer" class="grid-view">
    <div class="property-card card">
        <div class="card-body">
            <h2 class="h4 mb-3 card-title"><a href="/mietwohnungen/1-8903-6-56-schoene-2rwe-mit-balkon-und-badewanne" title="Schöne 2RWE mit Balkon und Badewanne" class="stretched-link">Schöne 2RWE mit Balkon und Badewanne</a></h2>
            <p class="property-address">Rosenweg 44, 04209 Leipzig</p>
        </div>
    </div>
    <div class="property-card card">
        <div class="card-body">
            <h2 class="h4 mb-3 card-title"><a href="/mietwohnungen/1-9002-3-34-schicke-2-raum-wohnung" title="schicke 2 Raum Wohnung" class="stretched-link">schicke 2 Raum Wohnung</a></h2>
            <p class="property-address">Mannheimer Straße 112, 04209 Leipzig</p>
        </div>
    </div>
</div>
</body></html>
```

`tests/fixtures/bgl_detail_sample.html`:

```html
<html><body>
<h1 class="headline h2">Schöne 2RWE mit Balkon und Badewanne</h1>
<div class="col-lg-4">
    <div class="infoblock px-3 pt-2 mb-3">
        <h2 class="">Steckbrief</h2>
        <ul class="facts">
            <li><span>Zimmer</span><strong>2</strong></li>
            <li><span>Wohnfläche</span><strong>47 m<sup>2</sup></strong></li>
            <li><span>Etage</span><strong>2. OG</strong></li>
            <li><span>verfügbar ab</span><strong>sofort</strong></li>
            <li><span>Objektnummer</span><strong>1/8903/6/56</strong></li>
        </ul>
        <h3 class="h4">Kosten</h3>
        <ul class="facts">
            <li><span>Kaltmiete</span><strong>379 €</strong></li>
            <li><span>Betriebkosten</span><strong>86 €</strong></li>
            <li><span>Heizkosten</span><strong>72 €</strong></li>
            <li><span><strong>Gesamtmiete</strong><br><small>zzgl. Genossenschaftsanteile</small></span><strong>537 €</strong></li>
        </ul>
        <h3 class="h4">Ausstattung</h3>
        <p class="ausstattung">Fußboden: Vinyl</p>
        <p class="">Balkon<br></p>
    </div>
</div>
<h3>Objektbeschreibung</h3>
<p>Objektreferenz: 1/8903/6/56

Der WK 2 in unmittelbarer Nachbarschaft zu Leipzig-Lindenau profitiert von den zahlreichen Grünflächen und Parks. Die sanierten 1-4 Zimmerwohnungen, viele mit Balkon bieten Wohnmöglichkeiten für verschiedenste Lebenslagen.</p>
<h3>Lagebeschreibung</h3>
<p>Durch den Stadtumbau wurde dieses Neubaugebiet aufgelockert. Der Stadtteil Grünau am südwestlichen Stadtrand Leipzigs ist umgeben von Natur.</p>
</body></html>
```

- [ ] **Step 2: Failing Test schreiben**

`tests/test_bgl_adapter.py`:

```python
from pathlib import Path

from adapters.bgl import BglAdapter

FIXTURES = Path(__file__).parent / "fixtures"


def test_parse_search_page_findet_alle_links():
    html = (FIXTURES / "bgl_search_sample.html").read_text(encoding="utf-8")
    adapter = BglAdapter()

    links = adapter._parse_search_page(html)

    assert len(links) == 2
    assert links[0].endswith("/mietwohnungen/1-8903-6-56-schoene-2rwe-mit-balkon-und-badewanne")
    assert links[0].startswith("https://www.bgl.de")


def test_parse_detail_page_extrahiert_alle_felder():
    html = (FIXTURES / "bgl_detail_sample.html").read_text(encoding="utf-8")
    adapter = BglAdapter()

    listing = adapter._parse_detail_page(html, link="https://www.bgl.de/mietwohnungen/1-8903-6-56")

    assert listing.title == "Schöne 2RWE mit Balkon und Badewanne"
    assert listing.kaltmiete == 379.0
    assert listing.warmmiete == 537.0
    assert listing.nebenkosten == 86.0
    assert listing.groesse_m2 == 47.0
    assert listing.zimmer == 2.0
    assert listing.vermietertyp == "genossenschaft"
    assert listing.external_id == "1/8903/6/56"
    assert "Balkon" in listing.ausstattung
    assert listing.stadtteil == "Lindenau"


def test_parse_detail_page_wirft_bei_fehlender_kaltmiete():
    html = """<html><body><h1>Test</h1>
    <ul class="facts"><li><span>Zimmer</span><strong>2</strong></li></ul>
    </body></html>"""
    adapter = BglAdapter()

    import pytest
    with pytest.raises(ValueError):
        adapter._parse_detail_page(html, link="https://www.bgl.de/test")
```

- [ ] **Step 3: Test ausführen, muss fehlschlagen**

Run: `python -m pytest tests/test_bgl_adapter.py -v`
Expected: FAIL mit `ModuleNotFoundError: No module named 'adapters.bgl'`

- [ ] **Step 4: Implementierung**

`adapters/bgl.py`:

```python
import re
import time
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from adapters.base import SourceAdapter
from models import Listing
from stadtteile import finde_stadtteil

SEARCH_URL = "https://www.bgl.de/vermietung/wohnungsangebot"
BASE_URL = "https://www.bgl.de"
USER_AGENT = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
RATE_LIMIT_SECONDS = 1.5
AUSSTATTUNGS_KEYWORDS = ("Balkon", "Aufzug", "Keller")


class BglAdapter(SourceAdapter):
    def fetch_listings(self) -> list[Listing]:
        response = requests.get(SEARCH_URL, headers={"User-Agent": USER_AGENT}, timeout=15)
        response.raise_for_status()

        links = self._parse_search_page(response.text)
        listings = []
        for link in links:
            time.sleep(RATE_LIMIT_SECONDS)
            try:
                detail_response = requests.get(link, headers={"User-Agent": USER_AGENT}, timeout=15)
                detail_response.raise_for_status()
                listing = self._parse_detail_page(detail_response.text, link=link)
            except Exception as exc:
                print(f"BGL: Inserat {link} übersprungen: {exc}")
                continue
            listings.append(listing)
        return listings

    def _parse_search_page(self, html: str) -> list[str]:
        soup = BeautifulSoup(html, "html.parser")
        links = []
        for card in soup.select(".property-card"):
            title_link = card.select_one("h2.card-title a[href]")
            if not title_link:
                continue
            links.append(urljoin(BASE_URL, title_link["href"]))
        return links

    def _parse_detail_page(self, html: str, link: str) -> Listing:
        soup = BeautifulSoup(html, "html.parser")

        h1 = soup.select_one("h1")
        title = h1.get_text(strip=True) if h1 else ""
        details = self._parse_facts(soup)

        if "Kaltmiete" not in details:
            raise ValueError(f"Kaltmiete fehlt im Inserat {link}")
        kaltmiete = self._parse_euro(details["Kaltmiete"])
        if "Gesamtmiete" not in details:
            raise ValueError(f"Gesamtmiete (Warmmiete) fehlt im Inserat {link}")
        warmmiete = self._parse_euro(details["Gesamtmiete"])
        nebenkosten = self._parse_euro(details["Betriebkosten"]) if "Betriebkosten" in details else None
        groesse_m2 = self._parse_zahl(details.get("Wohnfläche"))
        zimmer = self._parse_zahl(details.get("Zimmer"))
        external_id = details.get("Objektnummer", link)

        volltext = soup.get_text(" ", strip=True)
        stadtteil = finde_stadtteil(volltext)
        volltext_klein = volltext.lower()
        ausstattung = [merkmal for merkmal in AUSSTATTUNGS_KEYWORDS if merkmal.lower() in volltext_klein]
        wbs_pflicht = "wbs" in volltext_klein or "wohnberechtigungsschein" in volltext_klein

        return Listing(
            source="bgl",
            external_id=external_id,
            title=title,
            address="",
            stadtteil=stadtteil,
            kaltmiete=kaltmiete,
            link=link,
            vermietertyp="genossenschaft",
            nebenkosten=nebenkosten,
            warmmiete=warmmiete,
            groesse_m2=groesse_m2,
            zimmer=zimmer,
            ausstattung=ausstattung,
            wbs_pflicht=wbs_pflicht,
        )

    @staticmethod
    def _parse_facts(soup: BeautifulSoup) -> dict:
        details = {}
        for ul in soup.select("ul.facts"):
            for li in ul.find_all("li", recursive=False):
                children = li.find_all(["span", "strong"], recursive=False)
                if len(children) < 2:
                    continue
                label_el = children[0]
                nested_strong = label_el.find("strong")
                label = nested_strong.get_text(strip=True) if nested_strong else label_el.get_text(strip=True)
                value = children[1].get_text(strip=True)
                details[label] = value
        return details

    @staticmethod
    def _parse_euro(value: str) -> float:
        cleaned = value.replace(".", "").replace("€", "").replace(",", ".").strip()
        match = re.search(r"[\d.]+", cleaned)
        if not match:
            raise ValueError(f"Konnte Euro-Betrag nicht aus '{value}' parsen")
        return float(match.group())

    @staticmethod
    def _parse_zahl(value: str | None) -> float | None:
        if not value:
            return None
        match = re.search(r"[\d.,]+", value)
        return float(match.group().replace(",", ".")) if match else None
```

- [ ] **Step 5: Test ausführen, muss bestehen**

Run: `python -m pytest tests/test_bgl_adapter.py -v`
Expected: PASS (3 Tests)

- [ ] **Step 6: Commit**

```bash
git add adapters/bgl.py tests/test_bgl_adapter.py tests/fixtures/bgl_search_sample.html tests/fixtures/bgl_detail_sample.html
git commit -m "feat: BGL Source-Adapter"
```

---

## Task 3: LWB Source-Adapter (Playwright)

**Files:**
- Create: `adapters/lwb.py`
- Test: `tests/test_lwb_adapter.py`

**Interfaces:**
- Consumes: `Listing` (`models.py`), `SourceAdapter` (`adapters/base.py`), `launch_page` (`adapters/browser_utils.py`, Task 1)
- Produces: `LwbAdapter(SourceAdapter)` mit `fetch_listings() -> list[Listing]`. Intern: reine Funktion `_build_listing(rohdaten: dict) -> Listing`, die Playwright-Rohdaten (bereits als Python-Dict, siehe unten) in ein `Listing` umwandelt – wird von den Tests direkt aufgerufen, ohne einen echten Browser zu starten.

Hinweis zur realen Struktur (verifiziert am 2026-09-22 per Playwright-Interaktion): Die Such-App ist SAPUI5-basiert mit pro Sitzung dynamisch generierten Element-IDs (`id="__input13-inner"` etc.) – diese dürfen NICHT als Selektoren verwendet werden, da sie bei jedem Seitenaufruf neu vergeben werden. Stabil sind: Text-Inhalte ("Ich suche eine Wohnung", "Gesamtmiete bis", "Suchen") und die CSS-Klasse `.formitem-generic` für Ergebniskarten. Im Detail-Panel folgt auf jedes `<h6>Label</h6>` der Wert als Text im selben Elternelement – dieses Muster ist stabil und wurde live mit einem echten Inserat verifiziert:
```json
{"Nutzungsart": "Wohnung", "Stadtteil": "Zentrum-Süd", "Mietobjektnummer (Angebotsobjekt)": "1000/3401/1188 (163549)", "WBS erforderlich": "nein", "Baujahr": "1968", "Kaltmiete": "392,81 EUR (7,89 EUR/m²)", "Betriebskosten": "84,63 EUR", "Heizkosten": "87,15 EUR", "Gesamtmiete": "564,59 EUR", "Kaution": "1.178,43 EUR"}
```

- [ ] **Step 1: Failing Test schreiben**

`tests/test_lwb_adapter.py`:

```python
import pytest

from adapters.lwb import _build_listing


def _beispiel_rohdaten(**overrides) -> dict:
    rohdaten = {
        "title": "Betreutes Wohnen am Bayerischen Bahnhof",
        "felder": {
            "Nutzungsart": "Wohnung",
            "Stadtteil": "Zentrum-Süd",
            "Mietobjektnummer (Angebotsobjekt)": "1000/3401/1188 (163549)",
            "WBS erforderlich": "nein",
            "Baujahr": "1968",
            "Kaltmiete": "392,81 EUR (7,89 EUR/m²)",
            "Betriebskosten": "84,63 EUR",
            "Heizkosten": "87,15 EUR",
            "Gesamtmiete": "564,59 EUR",
            "Kaution": "1.178,43 EUR",
        },
        "volltext": "Aufzug Dusche Loggia betreutes Wohnen",
    }
    rohdaten.update(overrides)
    return rohdaten


def test_build_listing_aus_echten_lwb_rohdaten():
    listing = _build_listing(_beispiel_rohdaten())

    assert listing.title == "Betreutes Wohnen am Bayerischen Bahnhof"
    assert listing.stadtteil == "Zentrum-Süd"
    assert listing.kaltmiete == 392.81
    assert listing.warmmiete == 564.59
    assert listing.nebenkosten == 84.63
    assert listing.kaution == 1178.43
    assert listing.external_id == "163549"
    assert listing.vermietertyp == "gesellschaft"
    assert listing.wbs_pflicht is False
    assert "Aufzug" in listing.ausstattung


def test_build_listing_erkennt_wbs_pflicht():
    rohdaten = _beispiel_rohdaten()
    rohdaten["felder"]["WBS erforderlich"] = "ja"

    listing = _build_listing(rohdaten)

    assert listing.wbs_pflicht is True


def test_build_listing_wirft_bei_fehlender_gesamtmiete():
    rohdaten = _beispiel_rohdaten()
    del rohdaten["felder"]["Gesamtmiete"]

    with pytest.raises(ValueError):
        _build_listing(rohdaten)


def test_build_listing_wirft_bei_fehlender_kaltmiete():
    rohdaten = _beispiel_rohdaten()
    del rohdaten["felder"]["Kaltmiete"]

    with pytest.raises(ValueError):
        _build_listing(rohdaten)
```

- [ ] **Step 2: Test ausführen, muss fehlschlagen**

Run: `python -m pytest tests/test_lwb_adapter.py -v`
Expected: FAIL mit `ModuleNotFoundError: No module named 'adapters.lwb'`

- [ ] **Step 3: Implementierung**

`adapters/lwb.py`:

```python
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
```

- [ ] **Step 4: Test ausführen, muss bestehen**

Run: `python -m pytest tests/test_lwb_adapter.py -v`
Expected: PASS (4 Tests)

**Bekannte Testlücke:** `fetch_listings()` selbst (die Playwright-Interaktion: Button-Klick, Filter setzen, Karten durchklicken) wird hier NICHT automatisiert getestet – das würde einen echten oder aufgezeichneten Browser-Lauf erfordern, was den Rahmen dieses Plans sprengt. Nur die reine Datenverarbeitung (`_build_listing`) ist testbar und getestet. Die Playwright-Interaktion selbst wurde manuell interaktiv verifiziert (siehe Recherche-Abschnitt oben), kann aber bei einem Website-Update brechen.

- [ ] **Step 5: Commit**

```bash
git add adapters/lwb.py tests/test_lwb_adapter.py
git commit -m "feat: LWB Source-Adapter (Playwright)"
```

---

## Task 4: Immowelt Source-Adapter (Playwright)

**Files:**
- Create: `adapters/immowelt.py`
- Test: `tests/test_immowelt_adapter.py`

**Interfaces:**
- Consumes: `Listing` (`models.py`), `SourceAdapter` (`adapters/base.py`), `launch_page` (`adapters/browser_utils.py`, Task 1)
- Produces: `ImmoweltAdapter(SourceAdapter)` mit `fetch_listings() -> list[Listing]`. Reine Funktionen `_parse_preise`, `_parse_keyfacts`, `_parse_stadtteil`, `_ist_gewerblicher_anbieter`, `_external_id_aus_link`, `_build_listing` – alle ohne Browser testbar.

Hinweis zur realen Struktur (verifiziert am 2026-09-22): Suchergebnisseite (`https://www.immowelt.de/suche/mieten/wohnung/sachsen/leipzig-04103/ad08de10168`) ist eine React-App; Karten haben `[data-testid="serp-core-classified-card-testid"]` mit Link `a[href*="/expose/"]`, `[data-testid="cardmfe-keyfacts-testid"]` (Text z.B. `"1 Zimmer · 36,3 m² · 4. Geschoss · frei ab 01.01.2027"`), `[data-testid="cardmfe-description-box-address"]` (Text z.B. `"Kohlenstraße, Zentrum-Süd, Leipzig (04107)"` – Stadtteil ist das zweite Komma-getrennte Element) und optional `[data-testid="cardmfe-agency-publisher-xl-test-id"]` (Anbietername, z.B. `"Firma Stadtbau Wohnprojekte Vermietungsteam"`). Die Detailseite (`/expose/<uuid>`) hat `[data-testid="cdp-price"]`, dessen `innerText` live verifiziert genau diese Zeilenstruktur hat:
```
Mietkosten
Warmmiete
785 €
Kaltmiete
18,62 €/m²
676 €
Nebenkosten
109 €
Heizkosten
in Warmmiete enthalten
Kaution
2.028 €
```
sowie `[data-testid="cdp-features"]` mit einer Zeilen-Liste von Merkmalen (z.B. enthält `"Personenaufzug"` – Substring-Suche nach `"aufzug"` erkennt das korrekt).

- [ ] **Step 1: Failing Test schreiben**

`tests/test_immowelt_adapter.py`:

```python
import pytest

from adapters.immowelt import (
    _build_listing,
    _external_id_aus_link,
    _ist_gewerblicher_anbieter,
    _parse_keyfacts,
    _parse_preise,
    _parse_stadtteil,
)

ECHTER_PREISTEXT = (
    "Mietkosten\nWarmmiete\n785 €\nKaltmiete\n18,62 €/m²\n676 €\n"
    "Nebenkosten\n109 €\nHeizkosten\nin Warmmiete enthalten\nKaution\n2.028 €"
)
ECHTER_FEATURES_TEXT = (
    "Merkmale\nfrei ab 01.01.2027\n4. Geschoss\nEinbauküche\nPersonenaufzug\n"
    "Keller\nBalkon\nBarrierefrei\nBad mit Dusche\nAlle 9 Merkmale anzeigen"
)


def test_parse_preise_extrahiert_alle_betraege_aus_echtem_text():
    preise = _parse_preise(ECHTER_PREISTEXT)

    assert preise["Warmmiete"] == 785.0
    assert preise["Kaltmiete"] == 676.0
    assert preise["Nebenkosten"] == 109.0
    assert preise["Kaution"] == 2028.0
    assert "Heizkosten" not in preise


def test_parse_keyfacts_extrahiert_zimmer_und_groesse():
    keyfacts = _parse_keyfacts("1 Zimmer · 36,3 m² · 4. Geschoss · frei ab 01.01.2027")

    assert keyfacts["zimmer"] == 1.0
    assert keyfacts["groesse_m2"] == 36.3


def test_parse_stadtteil_aus_adresstext():
    assert _parse_stadtteil("Kohlenstraße, Zentrum-Süd, Leipzig (04107)") == "Zentrum-Süd"


def test_ist_gewerblicher_anbieter_erkennt_firma():
    assert _ist_gewerblicher_anbieter("Firma Stadtbau Wohnprojekte Vermietungsteam") is True
    assert _ist_gewerblicher_anbieter("") is False
    assert _ist_gewerblicher_anbieter("Max Mustermann") is False


def test_external_id_aus_expose_link():
    link = "https://www.immowelt.de/expose/71d4048a-932f-43a5-8ce9-9ae0570ae270"
    assert _external_id_aus_link(link) == "71d4048a-932f-43a5-8ce9-9ae0570ae270"


def test_build_listing_aus_echten_rohdaten():
    karte = {
        "link": "https://www.immowelt.de/expose/71d4048a-932f-43a5-8ce9-9ae0570ae270",
        "keyfactsText": "1 Zimmer · 36,3 m² · 4. Geschoss · frei ab 01.01.2027",
        "addressText": "Kohlenstraße, Zentrum-Süd, Leipzig (04107)",
        "publisherText": "Firma Stadtbau Wohnprojekte Vermietungsteam",
    }
    detailrohdaten = {
        "priceText": ECHTER_PREISTEXT,
        "featuresText": ECHTER_FEATURES_TEXT,
        "titleText": "Wohnung 36.3 m² 676 € zur Miete Kohlenstraße 23,Zentrum-Süd,Leipzig (04107)",
    }

    listing = _build_listing(karte, detailrohdaten)

    assert listing.warmmiete == 785.0
    assert listing.kaltmiete == 676.0
    assert listing.nebenkosten == 109.0
    assert listing.kaution == 2028.0
    assert listing.stadtteil == "Zentrum-Süd"
    assert listing.zimmer == 1.0
    assert listing.groesse_m2 == 36.3
    assert listing.vermietertyp == "gesellschaft"
    assert listing.external_id == "71d4048a-932f-43a5-8ce9-9ae0570ae270"
    assert "Aufzug" in listing.ausstattung
    assert "Keller" in listing.ausstattung
    assert "Balkon" in listing.ausstattung


def test_build_listing_wirft_bei_fehlender_warmmiete():
    karte = {
        "link": "https://www.immowelt.de/expose/x",
        "keyfactsText": "1 Zimmer · 30 m²",
        "addressText": "Musterstr., Zentrum, Leipzig (04103)",
        "publisherText": "",
    }
    detailrohdaten = {"priceText": "Mietkosten\nKaltmiete\n400 €", "featuresText": "", "titleText": ""}

    with pytest.raises(ValueError):
        _build_listing(karte, detailrohdaten)
```

- [ ] **Step 2: Test ausführen, muss fehlschlagen**

Run: `python -m pytest tests/test_immowelt_adapter.py -v`
Expected: FAIL mit `ModuleNotFoundError: No module named 'adapters.immowelt'`

- [ ] **Step 3: Implementierung**

`adapters/immowelt.py`:

```python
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
```

- [ ] **Step 4: Test ausführen, muss bestehen**

Run: `python -m pytest tests/test_immowelt_adapter.py -v`
Expected: PASS (7 Tests)

**Bekannte Testlücke:** Wie bei LWB wird `fetch_listings()` selbst nicht automatisiert getestet (echte Browser-Interaktion). Nur die reinen Parsing-Funktionen sind getestet, mit Werten die 1:1 aus einer echten Live-Prüfung stammen.

- [ ] **Step 5: Commit**

```bash
git add adapters/immowelt.py tests/test_immowelt_adapter.py
git commit -m "feat: Immowelt Source-Adapter (Playwright)"
```

---

## Task 5: Kleinanzeigen-Mail-Adapter (IMAP)

**Files:**
- Create: `adapters/kleinanzeigen_mail.py`
- Create: `config/local_kleinanzeigen.yaml.example`
- Create: `tests/fixtures/kleinanzeigen_alert_sample.html`
- Test: `tests/test_kleinanzeigen_mail_adapter.py`

**Interfaces:**
- Consumes: `Listing` (`models.py`), `SourceAdapter` (`adapters/base.py`)
- Produces: `KleinanzeigenMailAdapter(SourceAdapter)` mit `fetch_listings() -> list[Listing]`. Reine Funktionen `_parse_alert_mail(html: str) -> list[dict]` und `_build_listing(eintrag: dict) -> Listing` – beide ohne echte IMAP-Verbindung testbar.

**WICHTIGE BEKANNTE EINSCHRÄNKUNG:** Der exakte HTML-Aufbau einer echten Kleinanzeigen-Suchauftrag-Benachrichtigungsmail wurde NICHT verifiziert (Marc hat noch keine erhalten). Die Fixture-Datei und das Parsing basieren auf dem bekannten, stabilen URL-Muster `kleinanzeigen.de/s-anzeige/<titel-slug>/<id>-<region>` für Anzeigen-Links – das ist die verlässlichste Konstante über verschiedene Kleinanzeigen-Seitenvorlagen hinweg. Sobald die erste echte Mail eintrifft: Rohtext speichern (z.B. "Original anzeigen" im Mail-Client), mit dieser Fixture vergleichen und `_parse_alert_mail` bei Abweichungen anpassen.

- [ ] **Step 1: Fixture-Datei anlegen (Best-Effort-Rekonstruktion, siehe Hinweis oben)**

`tests/fixtures/kleinanzeigen_alert_sample.html`:

```html
<html><body>
<table>
<tr><td>
    <a href="https://www.kleinanzeigen.de/s-anzeige/schoene-2-zimmer-wohnung-in-connewitz/2987654321-208-1234">
        <img src="https://img.kleinanzeigen.de/api/v1/prod-ads/images/thumb.jpg" alt="Schöne 2-Zimmer-Wohnung in Connewitz">
        <div>Schöne 2-Zimmer-Wohnung in Connewitz</div>
        <div>580 €</div>
    </a>
</td></tr>
<tr><td>
    <a href="https://www.kleinanzeigen.de/s-anzeige/helle-1-raum-wohnung-gohlis/2987654322-208-1234">
        <img src="https://img.kleinanzeigen.de/api/v1/prod-ads/images/thumb2.jpg" alt="Helle 1-Raum-Wohnung Gohlis">
        <div>Helle 1-Raum-Wohnung Gohlis</div>
        <div>430 €</div>
    </a>
</td></tr>
</table>
</body></html>
```

- [ ] **Step 2: Failing Test schreiben**

`tests/test_kleinanzeigen_mail_adapter.py`:

```python
from pathlib import Path

import pytest

from adapters.kleinanzeigen_mail import _build_listing, _parse_alert_mail

FIXTURES = Path(__file__).parent / "fixtures"


def test_parse_alert_mail_findet_alle_eintraege():
    html = (FIXTURES / "kleinanzeigen_alert_sample.html").read_text(encoding="utf-8")

    eintraege = _parse_alert_mail(html)

    assert len(eintraege) == 2
    assert eintraege[0]["titel"] == "Schöne 2-Zimmer-Wohnung in Connewitz"
    assert eintraege[0]["preis_text"] == "580 €"
    assert "2987654321" in eintraege[0]["link"]


def test_parse_alert_mail_ignoriert_duplikate():
    html = """<html><body>
    <a href="https://www.kleinanzeigen.de/s-anzeige/test/123-208-1">Test-Wohnung 500 €</a>
    <a href="https://www.kleinanzeigen.de/s-anzeige/test/123-208-1?utm=abc">Test-Wohnung 500 €</a>
    </body></html>"""

    eintraege = _parse_alert_mail(html)

    assert len(eintraege) == 1


def test_build_listing_aus_eintrag():
    eintrag = {
        "link": "https://www.kleinanzeigen.de/s-anzeige/schoene-2-zimmer-wohnung-in-connewitz/2987654321-208-1234",
        "titel": "Schöne 2-Zimmer-Wohnung in Connewitz",
        "preis_text": "580 €",
    }

    listing = _build_listing(eintrag)

    assert listing.title == "Schöne 2-Zimmer-Wohnung in Connewitz"
    assert listing.warmmiete == 580.0
    assert listing.kaltmiete == 580.0
    assert listing.source == "kleinanzeigen"
    assert listing.vermietertyp == "privat"
    assert listing.external_id == "2987654321"


def test_build_listing_wirft_ohne_preis():
    eintrag = {"link": "https://www.kleinanzeigen.de/s-anzeige/x/1234567-1", "titel": "X", "preis_text": None}

    with pytest.raises(ValueError):
        _build_listing(eintrag)
```

- [ ] **Step 3: Test ausführen, muss fehlschlagen**

Run: `python -m pytest tests/test_kleinanzeigen_mail_adapter.py -v`
Expected: FAIL mit `ModuleNotFoundError: No module named 'adapters.kleinanzeigen_mail'`

- [ ] **Step 4: Implementierung**

`config/local_kleinanzeigen.yaml.example`:

```yaml
imap_host: imap.gmail.com
imap_port: 993
email: "deine-adresse@gmail.com"
app_password: "xxxxxxxxxxxxxxxx"
```

`adapters/kleinanzeigen_mail.py`:

```python
import email as email_module
import imaplib
import re
from pathlib import Path

import yaml
from bs4 import BeautifulSoup

from adapters.base import SourceAdapter
from models import Listing

CONFIG_PATH = Path(__file__).resolve().parent.parent / "config" / "local_kleinanzeigen.yaml"
ABSENDER_FILTER = "kleinanzeigen.de"
BETREFF_FILTER = "Suchauftrag"


class KleinanzeigenMailAdapter(SourceAdapter):
    def fetch_listings(self) -> list[Listing]:
        konfiguration = self._lade_konfiguration()
        rohnachrichten = self._hole_alert_mails(konfiguration)

        listings = []
        for nachricht_html in rohnachrichten:
            for eintrag in _parse_alert_mail(nachricht_html):
                try:
                    listings.append(_build_listing(eintrag))
                except Exception as exc:
                    print(f"Kleinanzeigen-Mail: Eintrag übersprungen: {exc}")
                    continue
        return listings

    @staticmethod
    def _lade_konfiguration() -> dict:
        if not CONFIG_PATH.exists():
            raise FileNotFoundError(
                f"{CONFIG_PATH} fehlt. Kopiere config/local_kleinanzeigen.yaml.example "
                "nach config/local_kleinanzeigen.yaml und trage dort deine Gmail-Adresse "
                "und dein App-Passwort ein."
            )
        with open(CONFIG_PATH, encoding="utf-8") as f:
            return yaml.safe_load(f)

    @staticmethod
    def _hole_alert_mails(konfiguration: dict) -> list[str]:
        verbindung = imaplib.IMAP4_SSL(konfiguration["imap_host"], konfiguration["imap_port"])
        verbindung.login(konfiguration["email"], konfiguration["app_password"])
        try:
            verbindung.select("INBOX")
            status, message_ids = verbindung.search(
                None, f'(FROM "{ABSENDER_FILTER}" SUBJECT "{BETREFF_FILTER}")'
            )
            if status != "OK":
                return []

            html_bodies = []
            for message_id in message_ids[0].split():
                status, daten = verbindung.fetch(message_id, "(RFC822)")
                if status != "OK":
                    continue
                nachricht = email_module.message_from_bytes(daten[0][1])
                body = _html_body_extrahieren(nachricht)
                if body:
                    html_bodies.append(body)
            return html_bodies
        finally:
            verbindung.logout()


def _html_body_extrahieren(nachricht) -> str:
    if nachricht.is_multipart():
        for teil in nachricht.walk():
            if teil.get_content_type() == "text/html":
                payload = teil.get_payload(decode=True)
                return payload.decode(teil.get_content_charset() or "utf-8", errors="replace")
        return ""
    if nachricht.get_content_type() == "text/html":
        payload = nachricht.get_payload(decode=True)
        return payload.decode(nachricht.get_content_charset() or "utf-8", errors="replace")
    return ""


def _parse_alert_mail(html: str) -> list[dict]:
    """Extrahiert einzelne Angebots-Einträge aus einer Kleinanzeigen-
    Suchauftrag-Benachrichtigungsmail. BEKANNTE EINSCHRÄNKUNG: siehe
    Kommentar am Anfang von Task 5 im Plan - nicht an einer echten Mail
    verifiziert, basiert auf dem bekannten /s-anzeige/-Link-Muster."""
    soup = BeautifulSoup(html, "html.parser")
    eintraege = []
    gesehene_links = set()

    for link in soup.select('a[href*="/s-anzeige/"]'):
        href = link["href"].split("?")[0]
        if href in gesehene_links:
            continue
        gesehene_links.add(href)

        block_text = link.get_text(" ", strip=True)
        preis_match = re.search(r"([\d.,]+)\s*€", block_text)
        titel_ohne_preis = re.sub(r"[\d.,]+\s*€", "", block_text).strip()

        eintraege.append({
            "link": href,
            "titel": titel_ohne_preis or block_text,
            "preis_text": preis_match.group(0) if preis_match else None,
        })
    return eintraege


def _parse_euro(value: str) -> float:
    cleaned = value.replace(".", "").replace("€", "").replace(",", ".").strip()
    match = re.search(r"[\d.]+", cleaned)
    if not match:
        raise ValueError(f"Konnte Euro-Betrag nicht aus '{value}' parsen")
    return float(match.group())


def _external_id_aus_link(link: str) -> str:
    matches = re.findall(r"(\d{6,})", link)
    return matches[-1] if matches else link


def _build_listing(eintrag: dict) -> Listing:
    if not eintrag.get("preis_text"):
        raise ValueError(f"Kein Preis gefunden für {eintrag['link']}")
    warmmiete = _parse_euro(eintrag["preis_text"])
    link = eintrag["link"] if eintrag["link"].startswith("http") else f"https://www.kleinanzeigen.de{eintrag['link']}"

    return Listing(
        source="kleinanzeigen",
        external_id=_external_id_aus_link(eintrag["link"]),
        title=eintrag["titel"],
        address="",
        stadtteil="",
        kaltmiete=warmmiete,
        warmmiete=warmmiete,
        link=link,
        vermietertyp="privat",
    )
```

- [ ] **Step 5: Test ausführen, muss bestehen**

Run: `python -m pytest tests/test_kleinanzeigen_mail_adapter.py -v`
Expected: PASS (4 Tests)

- [ ] **Step 6: Commit**

```bash
git add adapters/kleinanzeigen_mail.py config/local_kleinanzeigen.yaml.example tests/test_kleinanzeigen_mail_adapter.py tests/fixtures/kleinanzeigen_alert_sample.html
git commit -m "feat: Kleinanzeigen-Mail-Adapter (IMAP, Best-Effort-Parsing)"
```

---

## Task 6: Integration in run.py und Dokumentation

**Files:**
- Modify: `run.py`
- Modify: `README.md`
- Modify: `wohnung-scoring-engine/README.md`

**Interfaces:**
- Consumes: `BglAdapter` (Task 2), `LwbAdapter` (Task 3), `ImmoweltAdapter` (Task 4), `KleinanzeigenMailAdapter` (Task 5)

- [ ] **Step 1: run.py erweitern**

In `run.py`, ergänze die Imports und `STANDARD_ADAPTER`:

```python
from adapters.bgl import BglAdapter
from adapters.immowelt import ImmoweltAdapter
from adapters.kleinanzeigen_mail import KleinanzeigenMailAdapter
from adapters.lwb import LwbAdapter
from adapters.vlw_eg import VlwEgAdapter
```

Ersetze die bestehende Zeile

```python
STANDARD_ADAPTER = [("vlw_eg", VlwEgAdapter())]
```

durch:

```python
STANDARD_ADAPTER = [
    ("vlw_eg", VlwEgAdapter()),
    ("bgl", BglAdapter()),
    ("lwb", LwbAdapter()),
    ("immowelt", ImmoweltAdapter()),
    ("kleinanzeigen", KleinanzeigenMailAdapter()),
]
```

- [ ] **Step 2: Vollständigen Testlauf durchführen**

Run: `python -m pytest -v`
Expected: Alle Tests aus Plan 1 und Plan 2 PASS (Task 1: 4, Task 2: 3, Task 3: 4, Task 4: 7, Task 5: 4 neue Tests = 22 neue Tests zusätzlich zu den 31 aus Plan 1).

- [ ] **Step 3: README.md aktualisieren**

Ergänze in `README.md` im Abschnitt "Aktueller Stand" nach der VLW-eG-Zeile:

```markdown
- ✅ Quellen: VLW eG, BGL (Genossenschaften), LWB (Gesellschaft), Immowelt (Portal), Kleinanzeigen (E-Mail-Suchauftrag)
- ⏳ Bewusst ausgelassen: ImmoScout24 (CDN-Bot-Sperre), WG Kontakt eG (eigene Wohnungssuche aktuell offline)
```

Ergänze einen neuen Abschnitt "Setup: Playwright" nach dem bestehenden Setup-Abschnitt:

```markdown
## Setup: Playwright (für LWB- und Immowelt-Adapter)

\`\`\`bash
playwright install chromium
\`\`\`

Einmalig nach `pip install -r requirements.txt` nötig – lädt einen headless Chromium-Browser herunter.

## Setup: Kleinanzeigen-Mail-Adapter

1. `cp config/local_kleinanzeigen.yaml.example config/local_kleinanzeigen.yaml`
2. Trage deine Gmail-Adresse und dein Gmail-App-Passwort ein (siehe Anleitung im Chat-Verlauf: [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords)).
3. **Bekannte Einschränkung:** Der Mail-Parser (`adapters/kleinanzeigen_mail.py`, Funktion `_parse_alert_mail`) basiert auf einer nicht an einer echten Mail verifizierten Struktur. Sobald die erste echte Suchauftrag-Benachrichtigung eintrifft, prüfe den tatsächlichen HTML-Aufbau (z.B. "Nachricht als Quelltext anzeigen" im Mail-Client) und passe die Funktion bei Bedarf an.
```

- [ ] **Step 4: wohnung-scoring-engine/README.md ergänzen**

Füge einen Hinweis zur erweiterten Stadtteil-Abdeckung hinzu (am Ende des Abschnitts "Bekannte Grenzen"):

```markdown
- Ab Plan 2 wird bei Quellen ohne strukturiertes Stadtteil-Feld (BGL) der Stadtteil per Textsuche
  (`stadtteile.finde_stadtteil`) aus der Objekt-/Lagebeschreibung erkannt. Das ist ein Best-Effort-
  Ansatz: Erwähnt eine Beschreibung keinen der 63 bekannten Stadtteil-Namen wörtlich, bleibt das
  Feld leer und der Stadtteil-Modifier neutral (0).
```

- [ ] **Step 5: Commit und Push**

```bash
git add run.py README.md wohnung-scoring-engine/README.md
git commit -m "feat: BGL/LWB/Immowelt/Kleinanzeigen-Adapter in run.py einhängen"
git push
```
