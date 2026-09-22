# Apartment Hunter Leipzig – MVP Implementation Plan (Plan 1 von 3)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ein funktionierender End-to-End-Durchlauf der Wohnungssuche mit genau einer Quelle (VLW eG): Adapter holt Inserate, Scoring-Engine bewertet sie, SQLite speichert den Zustand, ein manueller CLI-Befehl (`run.py`) orchestriert alles und baut ein lokales HTML-Dashboard.

**Architecture:** Adapter (VLW eG) → normalisiertes `Listing`-Datenmodell → SQLite-Storage (Dedup + Persistenz) → Scoring-Engine (Config/Logik getrennt) → Dashboard-Generator (statisches HTML) → CLI-Trigger (`run.py`), der alle Schritte verkettet und Fehler pro Adapter isoliert behandelt.

**Tech Stack:** Python 3.11+, `requests`, `beautifulsoup4`, `PyYAML`, `sqlite3` (Standardbibliothek), `pytest`.

**Spec:** [docs/superpowers/specs/2026-09-22-apartment-hunter-design.md](../specs/2026-09-22-apartment-hunter-design.md)

## Global Constraints

- Python 3.11+ (Nutzung von `list[str]`-Typannotationen und `X | None`).
- Keine externen Cloud-Dienste außer den Anfragen an die gescrapte Website selbst.
- Jeder HTTP-Request setzt einen realistischen `User-Agent`-Header.
- Mindestens 1 Sekunde Pause zwischen aufeinanderfolgenden HTTP-Requests an dieselbe Quelle (Rate-Limiting).
- SQLite-Datenbank liegt unter `data/apartment_hunter.db` und ist in `.gitignore` bereits ausgeschlossen.
- Hartes Ausschlusskriterium ist ausschließlich die Kaltmiete (Obergrenze 500 €), siehe Spec Abschnitt 2.
- Alle Zeitstempel sind lokale Zeit (Europe/Berlin), keine UTC-Konvertierung im MVP nötig.
- Kein Server, kein Hintergrundprozess – alles läuft synchron innerhalb von `run.py`.

---

## Task 1: Projekt-Grundgerüst und Listing-Datenmodell

**Files:**
- Create: `requirements.txt`
- Create: `models.py`
- Test: `tests/test_models.py`

**Interfaces:**
- Produces: `Listing` Dataclass mit den Feldern `source: str`, `external_id: str`, `title: str`, `address: str`, `stadtteil: str`, `kaltmiete: float`, `link: str`, `vermietertyp: str`, `nebenkosten: float | None = None`, `warmmiete: float | None = None`, `kaution: float | None = None`, `groesse_m2: float | None = None`, `zimmer: float | None = None`, `ausstattung: list[str] = field(default_factory=list)`, `genossenschaftsanteil_eur: float | None = None`, `wbs_pflicht: bool = False`, `erstinserat_datum: date | None = None`, `gefunden_am: datetime | None = None`, `status: str = "neu"`, `score: float | None = None`, `score_details: dict | None = None`.

- [ ] **Step 1: requirements.txt anlegen**

```
requests==2.32.3
beautifulsoup4==4.12.3
PyYAML==6.0.2
pytest==8.3.3
```

- [ ] **Step 2: Failing Test schreiben**

`tests/test_models.py`:

```python
from datetime import datetime

from models import Listing


def test_listing_minimal_creation_hat_defaults():
    listing = Listing(
        source="vlw_eg",
        external_id="123",
        title="Schöne 2-Raumwohnung",
        address="Musterstr. 1, 04103 Leipzig",
        stadtteil="Zentrum",
        kaltmiete=450.0,
        link="https://example.com/123",
        vermietertyp="genossenschaft",
    )

    assert listing.status == "neu"
    assert listing.ausstattung == []
    assert listing.score is None
    assert listing.wbs_pflicht is False


def test_listing_mit_allen_feldern():
    now = datetime(2026, 9, 22, 12, 0, 0)
    listing = Listing(
        source="vlw_eg",
        external_id="1/212/3/10",
        title="Ihre neue 2-Raumwohnung",
        address="Blücherstr. 15b, 04159 Möckern",
        stadtteil="Möckern",
        kaltmiete=356.0,
        link="https://vlw-eg.de/x",
        vermietertyp="genossenschaft",
        nebenkosten=100.0,
        warmmiete=547.0,
        groesse_m2=47.0,
        zimmer=2.0,
        ausstattung=["Balkon"],
        genossenschaftsanteil_eur=1085.0,
        wbs_pflicht=False,
        gefunden_am=now,
    )

    assert listing.groesse_m2 == 47.0
    assert listing.genossenschaftsanteil_eur == 1085.0
    assert listing.gefunden_am == now
```

- [ ] **Step 3: Test ausführen, muss fehlschlagen**

Run: `pytest tests/test_models.py -v`
Expected: FAIL mit `ModuleNotFoundError: No module named 'models'`

- [ ] **Step 4: Implementierung**

`models.py`:

```python
from dataclasses import dataclass, field
from datetime import date, datetime


@dataclass
class Listing:
    source: str
    external_id: str
    title: str
    address: str
    stadtteil: str
    kaltmiete: float
    link: str
    vermietertyp: str  # "privat" | "gesellschaft" | "genossenschaft"
    nebenkosten: float | None = None
    warmmiete: float | None = None
    kaution: float | None = None
    groesse_m2: float | None = None
    zimmer: float | None = None
    ausstattung: list[str] = field(default_factory=list)
    genossenschaftsanteil_eur: float | None = None
    wbs_pflicht: bool = False
    erstinserat_datum: date | None = None
    gefunden_am: datetime | None = None
    status: str = "neu"
    score: float | None = None
    score_details: dict | None = None
```

- [ ] **Step 5: Test ausführen, muss bestehen**

Run: `pytest tests/test_models.py -v`
Expected: PASS (2 Tests)

- [ ] **Step 6: Commit**

```bash
git add requirements.txt models.py tests/test_models.py
git commit -m "feat: Listing-Datenmodell für Apartment Hunter"
```

---

## Task 2: SQLite-Storage

**Files:**
- Create: `storage/__init__.py` (leer)
- Create: `storage/db.py`
- Test: `tests/test_db.py`

**Interfaces:**
- Consumes: `Listing` aus `models.py` (Task 1)
- Produces: `get_connection(db_path: Path) -> ContextManager[sqlite3.Connection]`, `upsert_listing(conn, listing: Listing) -> bool` (True = neu eingefügt), `get_active_listings(conn) -> list[sqlite3.Row]` (alle Zeilen mit `status != 'aussortiert'`, sortiert nach `score DESC`).

- [ ] **Step 1: Failing Test schreiben**

`tests/test_db.py`:

```python
from datetime import datetime

from models import Listing
from storage.db import get_connection, upsert_listing, get_active_listings


def _sample_listing(external_id="1", kaltmiete=400.0):
    return Listing(
        source="vlw_eg",
        external_id=external_id,
        title="Test-Wohnung",
        address="Teststr. 1",
        stadtteil="Zentrum",
        kaltmiete=kaltmiete,
        link="https://example.com/1",
        vermietertyp="genossenschaft",
        gefunden_am=datetime(2026, 9, 22, 10, 0, 0),
    )


def test_upsert_fuegt_neues_listing_ein(tmp_path):
    db_path = tmp_path / "test.db"
    with get_connection(db_path) as conn:
        ist_neu = upsert_listing(conn, _sample_listing())
    assert ist_neu is True


def test_upsert_erkennt_duplikat(tmp_path):
    db_path = tmp_path / "test.db"
    with get_connection(db_path) as conn:
        upsert_listing(conn, _sample_listing())
        ist_neu = upsert_listing(conn, _sample_listing())
    assert ist_neu is False


def test_get_active_listings_filtert_aussortierte(tmp_path):
    db_path = tmp_path / "test.db"
    with get_connection(db_path) as conn:
        upsert_listing(conn, _sample_listing(external_id="1"))
        upsert_listing(conn, _sample_listing(external_id="2"))
        conn.execute("UPDATE listings SET status = 'aussortiert' WHERE external_id = '2'")

    with get_connection(db_path) as conn:
        aktive = get_active_listings(conn)

    assert len(aktive) == 1
    assert aktive[0]["external_id"] == "1"
```

- [ ] **Step 2: Test ausführen, muss fehlschlagen**

Run: `pytest tests/test_db.py -v`
Expected: FAIL mit `ModuleNotFoundError: No module named 'storage'`

- [ ] **Step 3: Implementierung**

`storage/__init__.py`: (leere Datei)

`storage/db.py`:

```python
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from models import Listing

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "apartment_hunter.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS listings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source TEXT NOT NULL,
    external_id TEXT NOT NULL,
    title TEXT NOT NULL,
    address TEXT,
    stadtteil TEXT,
    kaltmiete REAL,
    nebenkosten REAL,
    warmmiete REAL,
    kaution REAL,
    groesse_m2 REAL,
    zimmer REAL,
    ausstattung TEXT,
    vermietertyp TEXT,
    genossenschaftsanteil_eur REAL,
    wbs_pflicht INTEGER,
    link TEXT,
    gefunden_am TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'neu',
    score REAL,
    score_details TEXT,
    UNIQUE(source, external_id)
);
"""


@contextmanager
def get_connection(db_path: Path = DEFAULT_DB_PATH):
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute(SCHEMA)
        yield conn
        conn.commit()
    finally:
        conn.close()


def upsert_listing(conn: sqlite3.Connection, listing: Listing) -> bool:
    existing = conn.execute(
        "SELECT id FROM listings WHERE source = ? AND external_id = ?",
        (listing.source, listing.external_id),
    ).fetchone()

    ausstattung_json = json.dumps(listing.ausstattung)
    gefunden_am = (listing.gefunden_am or datetime.now()).isoformat()

    if existing is None:
        conn.execute(
            """INSERT INTO listings
               (source, external_id, title, address, stadtteil, kaltmiete, nebenkosten,
                warmmiete, kaution, groesse_m2, zimmer, ausstattung, vermietertyp,
                genossenschaftsanteil_eur, wbs_pflicht, link, gefunden_am, status)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                listing.source, listing.external_id, listing.title, listing.address,
                listing.stadtteil, listing.kaltmiete, listing.nebenkosten, listing.warmmiete,
                listing.kaution, listing.groesse_m2, listing.zimmer, ausstattung_json,
                listing.vermietertyp, listing.genossenschaftsanteil_eur,
                int(listing.wbs_pflicht), listing.link, gefunden_am, listing.status,
            ),
        )
        return True

    conn.execute(
        """UPDATE listings SET title=?, address=?, kaltmiete=?, nebenkosten=?, warmmiete=?,
           kaution=?, groesse_m2=?, zimmer=?, ausstattung=?, genossenschaftsanteil_eur=?,
           wbs_pflicht=? WHERE id=?""",
        (
            listing.title, listing.address, listing.kaltmiete, listing.nebenkosten,
            listing.warmmiete, listing.kaution, listing.groesse_m2, listing.zimmer,
            ausstattung_json, listing.genossenschaftsanteil_eur, int(listing.wbs_pflicht),
            existing["id"],
        ),
    )
    return False


def get_active_listings(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM listings WHERE status != 'aussortiert' ORDER BY score DESC"
    ).fetchall()
```

- [ ] **Step 4: Test ausführen, muss bestehen**

Run: `pytest tests/test_db.py -v`
Expected: PASS (3 Tests)

- [ ] **Step 5: Commit**

```bash
git add storage/ tests/test_db.py
git commit -m "feat: SQLite-Storage mit Dedup für Listings"
```

---

## Task 3: VLW eG Source-Adapter

**Files:**
- Create: `adapters/__init__.py` (leer)
- Create: `adapters/base.py`
- Create: `adapters/vlw_eg.py`
- Create: `tests/fixtures/vlw_search_sample.html`
- Create: `tests/fixtures/vlw_detail_sample.html`
- Test: `tests/test_vlw_eg_adapter.py`

**Interfaces:**
- Consumes: `Listing` aus `models.py` (Task 1)
- Produces: `SourceAdapter` ABC mit `fetch_listings(self) -> list[Listing]`; `VlwEgAdapter(SourceAdapter)` mit `fetch_listings()`, sowie den intern genutzten Methoden `_parse_search_page(html: str) -> list[dict]` (Felder `external_id`, `stadtteil`, `link`, `art`) und `_parse_detail_page(html: str, external_id: str, stadtteil: str, link: str) -> Listing`.

Hinweis zur realen Website-Struktur (verifiziert am 2026-09-22): Die Suchseite unter `https://www.vlw-eg.de/ueber-uns/wohnungsangebote/` rendert jedes Angebot als `<article data-id="..." data-stadtteil="..." data-art="WOHNEN|GEWERBE|ANLAGE">` mit einem `<a href="...">`-Link zur Detailseite. Die Detailseite enthält alle relevanten Felder als wiederkehrende `<div class="wohnung-detail-item"><div>Label</div><div>Wert</div></div>`-Paare (u. a. `Kaltmiete`, `Nebenkosten`, `Gesamtmiete`, `Genossenschaftsanteile`, `Zimmeranzahl`, `Wohnfläche`), sowie `<h1>` (Titel) und `<address>` (Adresse).

- [ ] **Step 1: Fixture-Dateien anlegen**

`tests/fixtures/vlw_search_sample.html`:

```html
<html><body>
<section class="grid gap-8 md:gap-6 md:grid-cols-2 lg:grid-cols-3 py-8 md:py-9">
    <article class="relative border-2 border-gray rounded-xl" data-id="1%2F169%2F2%2F1" data-stadtteil="Zentrum-Nord" data-art="GEWERBE">
        <a class="absolute inset-0" href="https://vlw-eg.de/ueber-uns/wohnungsangebote/wohnung?id=1%2F169%2F2%2F1">
            <span class="sr-only">Details zu: Attraktive und zentrumsnahe Gewerbefläche</span>
        </a>
        <h2 class="text-xl mb-1.5">Attraktive und zentrumsnahe Gewerbefläche</h2>
    </article>
    <article class="relative border-2 border-gray rounded-xl" data-id="1%2F212%2F3%2F10" data-stadtteil="Möckern" data-art="WOHNEN">
        <a class="absolute inset-0" href="https://vlw-eg.de/ueber-uns/wohnungsangebote/wohnung?id=1%2F212%2F3%2F10">
            <span class="sr-only">Details zu: Ihre neue 2-Raumwohnung in moderner Ausstattung! - Leipzig-Möckern</span>
        </a>
        <h2 class="text-xl mb-1.5">Ihre neue 2-Raumwohnung in moderner Ausstattung! - Leipzig-Möckern</h2>
    </article>
    <article class="relative border-2 border-gray rounded-xl" data-id="1%2F300%2F1%2F5" data-stadtteil="Connewitz" data-art="WOHNEN">
        <a class="absolute inset-0" href="https://vlw-eg.de/ueber-uns/wohnungsangebote/wohnung?id=1%2F300%2F1%2F5">
            <span class="sr-only">Details zu: Schöne 3 Raumwohnung mit Balkon!</span>
        </a>
        <h2 class="text-xl mb-1.5">Schöne 3 Raumwohnung mit Balkon!</h2>
    </article>
</section>
</body></html>
```

`tests/fixtures/vlw_detail_sample.html`:

```html
<html><body>
<h1 class="text-black text-2xl md:text-6xl">Ihre neue 2-Raumwohnung in moderner Ausstattung! - Leipzig-Möckern</h1>
<p class="pb-7">Die großzügig geschnittene 2-Raumwohnung befindet sich im 4. Obergeschoss. Ein Balkon lädt zum Entspannen ein.</p>
<address class="not-italic text-primary text-lg md:text-xl">
    <span>Blücherstr. 15b,</span>
    <span class="whitespace-nowrap">04159 Möckern</span>
</address>
<div class="wohnung-detail-item border-t-0">
    <div>Zimmeranzahl</div>
    <div>2 Zimmer</div>
</div>
<div class="wohnung-detail-item">
    <div>Wohnfläche</div>
    <div>47 m2</div>
</div>
<div class="wohnung-detail-item">
    <div>Geschoss</div>
    <div>5. Geschoss</div>
</div>
<div class="wohnung-detail-item border-t-0">
    <div>Kaltmiete</div>
    <div>356 €</div>
</div>
<div class="wohnung-detail-item">
    <div>Nebenkosten</div>
    <div>100 €</div>
</div>
<div class="wohnung-detail-item">
    <div>Heizkosten</div>
    <div>90 €</div>
</div>
<div class="wohnung-detail-item">
    <div>Gesamtmiete</div>
    <div>547 €</div>
</div>
<div class="wohnung-detail-item">
    <div>Genossenschaftsanteile</div>
    <div>1.085 €</div>
</div>
<div class="wohnung-detail-item border-t-0">
    <div>Bad</div>
    <div>Wanne, Fenster</div>
</div>
</body></html>
```

- [ ] **Step 2: Failing Test schreiben**

`tests/test_vlw_eg_adapter.py`:

```python
from pathlib import Path

from adapters.vlw_eg import VlwEgAdapter

FIXTURES = Path(__file__).parent / "fixtures"


def test_parse_search_page_filtert_nur_wohnen():
    html = (FIXTURES / "vlw_search_sample.html").read_text(encoding="utf-8")
    adapter = VlwEgAdapter()

    overview = adapter._parse_search_page(html)

    assert len(overview) == 2
    assert all(item["art"] == "WOHNEN" for item in overview)
    assert overview[0]["external_id"] == "1/212/3/10"
    assert overview[0]["stadtteil"] == "Möckern"
    assert overview[0]["link"].startswith("https://vlw-eg.de/")


def test_parse_detail_page_extrahiert_alle_felder():
    html = (FIXTURES / "vlw_detail_sample.html").read_text(encoding="utf-8")
    adapter = VlwEgAdapter()

    listing = adapter._parse_detail_page(
        html, external_id="1/212/3/10", stadtteil="Möckern",
        link="https://vlw-eg.de/ueber-uns/wohnungsangebote/wohnung?id=1/212/3/10",
    )

    assert listing.title == "Ihre neue 2-Raumwohnung in moderner Ausstattung! - Leipzig-Möckern"
    assert listing.stadtteil == "Möckern"
    assert listing.kaltmiete == 356.0
    assert listing.nebenkosten == 100.0
    assert listing.warmmiete == 547.0
    assert listing.genossenschaftsanteil_eur == 1085.0
    assert listing.groesse_m2 == 47.0
    assert listing.zimmer == 2.0
    assert listing.vermietertyp == "genossenschaft"
    assert "Balkon" in listing.ausstattung
    assert listing.wbs_pflicht is False
```

- [ ] **Step 3: Test ausführen, muss fehlschlagen**

Run: `pytest tests/test_vlw_eg_adapter.py -v`
Expected: FAIL mit `ModuleNotFoundError: No module named 'adapters'`

- [ ] **Step 4: Implementierung**

`adapters/__init__.py`: (leere Datei)

`adapters/base.py`:

```python
from abc import ABC, abstractmethod

from models import Listing


class SourceAdapter(ABC):
    @abstractmethod
    def fetch_listings(self) -> list[Listing]:
        ...
```

`adapters/vlw_eg.py`:

```python
import re
import time
from urllib.parse import unquote

import requests
from bs4 import BeautifulSoup

from adapters.base import SourceAdapter
from models import Listing

SEARCH_URL = "https://www.vlw-eg.de/ueber-uns/wohnungsangebote/"
USER_AGENT = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
RATE_LIMIT_SECONDS = 1.5
AUSSTATTUNGS_KEYWORDS = ("Balkon", "Aufzug", "Keller")


class VlwEgAdapter(SourceAdapter):
    def fetch_listings(self) -> list[Listing]:
        response = requests.get(SEARCH_URL, headers={"User-Agent": USER_AGENT}, timeout=15)
        response.raise_for_status()

        overview = self._parse_search_page(response.text)
        listings = []
        for item in overview:
            time.sleep(RATE_LIMIT_SECONDS)
            detail_response = requests.get(item["link"], headers={"User-Agent": USER_AGENT}, timeout=15)
            detail_response.raise_for_status()
            listing = self._parse_detail_page(
                detail_response.text,
                external_id=item["external_id"],
                stadtteil=item["stadtteil"],
                link=item["link"],
            )
            listings.append(listing)
        return listings

    def _parse_search_page(self, html: str) -> list[dict]:
        soup = BeautifulSoup(html, "html.parser")
        overview = []
        for article in soup.select("article[data-id]"):
            art = article.get("data-art", "")
            if art != "WOHNEN":
                continue
            link_tag = article.select_one("a[href]")
            overview.append(
                {
                    "external_id": unquote(article["data-id"]),
                    "stadtteil": article.get("data-stadtteil", "").strip(),
                    "link": link_tag["href"] if link_tag else "",
                    "art": art,
                }
            )
        return overview

    def _parse_detail_page(self, html: str, external_id: str, stadtteil: str, link: str) -> Listing:
        soup = BeautifulSoup(html, "html.parser")

        title = soup.select_one("h1").get_text(strip=True)
        address = " ".join(
            span.get_text(strip=True) for span in soup.select_one("address").find_all("span")
        ) or soup.select_one("address").get_text(strip=True)
        description = soup.select_one("p").get_text(strip=True) if soup.select_one("p") else ""

        details = self._parse_detail_items(soup)

        kaltmiete = self._parse_euro(details.get("Kaltmiete", "0"))
        nebenkosten = self._parse_euro(details["Nebenkosten"]) if "Nebenkosten" in details else None
        warmmiete = self._parse_euro(details["Gesamtmiete"]) if "Gesamtmiete" in details else None
        genossenschaftsanteil = (
            self._parse_euro(details["Genossenschaftsanteile"]) if "Genossenschaftsanteile" in details else None
        )
        groesse_m2 = self._parse_zahl(details.get("Wohnfläche"))
        zimmer = self._parse_zahl(details.get("Zimmeranzahl"))

        volltext = f"{description} {details.get('Bad', '')} {title}".lower()
        ausstattung = [merkmal for merkmal in AUSSTATTUNGS_KEYWORDS if merkmal.lower() in volltext]
        wbs_pflicht = "wbs" in volltext or "wohnberechtigungsschein" in volltext

        return Listing(
            source="vlw_eg",
            external_id=external_id,
            title=title,
            address=address,
            stadtteil=stadtteil,
            kaltmiete=kaltmiete,
            link=link,
            vermietertyp="genossenschaft",
            nebenkosten=nebenkosten,
            warmmiete=warmmiete,
            groesse_m2=groesse_m2,
            zimmer=zimmer,
            ausstattung=ausstattung,
            genossenschaftsanteil_eur=genossenschaftsanteil,
            wbs_pflicht=wbs_pflicht,
        )

    @staticmethod
    def _parse_detail_items(soup: BeautifulSoup) -> dict:
        details = {}
        for item in soup.select(".wohnung-detail-item"):
            cells = item.find_all("div", recursive=False)
            if len(cells) >= 2:
                label = cells[0].get_text(strip=True)
                value = cells[1].get_text(strip=True)
                details[label] = value
        return details

    @staticmethod
    def _parse_euro(value: str) -> float:
        cleaned = value.replace(".", "").replace("€", "").replace(",", ".").strip()
        match = re.search(r"[\d.]+", cleaned)
        return float(match.group()) if match else 0.0

    @staticmethod
    def _parse_zahl(value: str | None) -> float | None:
        if not value:
            return None
        match = re.search(r"[\d.,]+", value)
        return float(match.group().replace(",", ".")) if match else None
```

- [ ] **Step 5: Test ausführen, muss bestehen**

Run: `pytest tests/test_vlw_eg_adapter.py -v`
Expected: PASS (2 Tests)

- [ ] **Step 6: Commit**

```bash
git add adapters/ tests/test_vlw_eg_adapter.py tests/fixtures/
git commit -m "feat: VLW eG Source-Adapter mit Such- und Detailseiten-Parsing"
```

---

## Task 4: Scoring-Engine

**Files:**
- Create: `wohnung-scoring-engine/README.md`
- Create: `wohnung-scoring-engine/kriterien.yaml`
- Create: `wohnung-scoring-engine/scoring_config.yaml`
- Create: `wohnung-scoring-engine/scoring_engine.py`
- Create: `wohnung-scoring-engine/test_listings.json`
- Test: `wohnung-scoring-engine/test_scoring_engine.py`

**Interfaces:**
- Produces: `score_listing(listing: dict, kriterien: dict, config: dict, heute: date | None = None) -> tuple[float, dict, str]` — gibt `(score, score_details, status)` zurück; `status` ist `"aussortiert"` bei Überschreitung der Mietobergrenze, sonst `"neu"`. `listing` ist ein Dict mit denselben Feldnamen wie `Listing` aus `models.py` (u. a. `kaltmiete`, `groesse_m2`, `zimmer`, `ausstattung` als Liste, `vermietertyp`, `genossenschaftsanteil_eur`, `nebenkosten`, `wbs_pflicht`, `gefunden_am` als ISO-String oder `datetime`, `stadtteil`).

- [ ] **Step 1: kriterien.yaml anlegen**

`wohnung-scoring-engine/kriterien.yaml`:

```yaml
# Persönliche Zielwerte von Marc (Stand 2026-09-22)
mietobergrenze_kalt: 500
wunschgroesse_m2: 30
wunschzimmer: 2
hat_wbs: true

# Stadtteil-Modifier: additiv auf den normalisierten 0-100-Score angewendet.
# Regel (von Marc vorgegeben): Stadtbezirke 2/3/4 leicht abwerten (-5),
# Stadtbezirke 5-10 leicht aufwerten (+5), davon 5/6/8 stärker (+8).
# Einzelne Stadtteile aus sonst aufgewerteten Bezirken werden trotzdem
# abgewertet (Ausnahmen in Bezirk 6 und 8), wie von Marc explizit genannt.
stadtteile_modifier:
  # Stadtbezirk 1 – Mitte (neutral, keine Angabe von Marc)
  Zentrum: 0
  Zentrum-Ost: 0
  Zentrum-Südost: 0
  Zentrum-Süd: 0
  Zentrum-West: 0
  Zentrum-Nordwest: 0
  Zentrum-Nord: 0
  # Stadtbezirk 2 – Nordost (leicht abgewertet)
  Schönefeld-Abtnaundorf: -5
  Schönefeld-Ost: -5
  Mockau-Süd: -5
  Mockau-Nord: -5
  Thekla: -5
  Plaußig-Portitz: -5
  # Stadtbezirk 3 – Ost (leicht abgewertet)
  Neustadt-Neuschönefeld: -5
  Volkmarsdorf: -5
  Anger-Crottendorf: -5
  Sellerhausen-Stünz: -5
  Paunsdorf: -5
  Heiterblick: -5
  Mölkau: -5
  Engelsdorf: -5
  Baalsdorf: -5
  Althen-Kleinpösna: -5
  # Stadtbezirk 4 – Südost (leicht abgewertet)
  Reudnitz-Thonberg: -5
  Stötteritz: -5
  Probstheida: -5
  Meusdorf: -5
  Liebertwolkwitz: -5
  Holzhausen: -5
  # Stadtbezirk 5 – Süd (stärker aufgewertet)
  Südvorstadt: 8
  Connewitz: 8
  Marienbrunn: 8
  Lößnig: 8
  Dölitz-Dösen: 8
  # Stadtbezirk 6 – Südwest (stärker aufgewertet, 2 Ausnahmen)
  Schleußig: 8
  Plagwitz: 8
  Kleinzschocher: 8
  Großzschocher: 8
  Knautkleeberg-Knauthain: -5
  Hartmannsdorf-Knautnaundorf: -5
  # Stadtbezirk 7 – West (normal aufgewertet)
  Schönau: 5
  Grünau-Ost: 5
  Grünau-Mitte: 5
  Grünau-Siedlung: 5
  Lausen-Grünau: 5
  Grünau-Nord: 5
  Miltitz: 5
  # Stadtbezirk 8 – Alt-West (stärker aufgewertet, 1 Ausnahme)
  Lindenau: 8
  Altlindenau: 8
  Neulindenau: 8
  Leutzsch: 8
  Böhlitz-Ehrenberg: 8
  Burghausen-Rückmarsdorf: -5
  # Stadtbezirk 9 – Nordwest (normal aufgewertet)
  Möckern: 5
  Wahren: 5
  Lützschena-Stahmeln: 5
  Lindenthal: 5
  # Stadtbezirk 10 – Nord (normal aufgewertet)
  Gohlis-Süd: 5
  Gohlis-Mitte: 5
  Gohlis-Nord: 5
  Eutritzsch: 5
  Seehausen: 5
  Wiederitzsch: 5
```

- [ ] **Step 2: scoring_config.yaml anlegen**

`wohnung-scoring-engine/scoring_config.yaml`:

```yaml
# Gewichte sind Claude-Vorschläge (dokumentierte Begründung in README.md),
# über diese Datei jederzeit anpassbar, ohne scoring_engine.py zu ändern.
max_points:
  groesse_zimmer: 20
  ausstattung: 10
  genossenschaftsanteil: 10
  privater_vermieter_bonus: 5
  wbs_bonus: 8
  inserat_frische: 15
  nebenkosten: 12

ausstattung_keywords:
  Balkon: 4
  Aufzug: 3
  Keller: 3

genossenschaftsanteil_schwellen:
  - {bis_eur: 1000, punkte: 10}
  - {bis_eur: 2000, punkte: 7}
  - {bis_eur: 3500, punkte: 4}
  - {bis_eur: null, punkte: 1}

nebenkosten_schwellen:
  - {bis_eur: 100, punkte: 12}
  - {bis_eur: 150, punkte: 8}
  - {bis_eur: 200, punkte: 4}
  - {bis_eur: null, punkte: 0}

inserat_frische_schwellen:
  - {bis_tage: 1, punkte: 15}
  - {bis_tage: 3, punkte: 10}
  - {bis_tage: 7, punkte: 5}
  - {bis_tage: null, punkte: 0}

tiers:
  - {ab_score: 80, name: "Top-Match"}
  - {ab_score: 60, name: "Gut"}
  - {ab_score: 40, name: "Mittel"}
  - {ab_score: 0, name: "Niedrig"}
```

- [ ] **Step 3: Failing Test schreiben**

`wohnung-scoring-engine/test_scoring_engine.py`:

```python
import json
from datetime import date
from pathlib import Path

import yaml

from scoring_engine import score_listing

BASE = Path(__file__).parent


def _laden():
    kriterien = yaml.safe_load((BASE / "kriterien.yaml").read_text(encoding="utf-8"))
    config = yaml.safe_load((BASE / "scoring_config.yaml").read_text(encoding="utf-8"))
    testfaelle = json.loads((BASE / "test_listings.json").read_text(encoding="utf-8"))
    return kriterien, config, testfaelle


def test_ausschluss_bei_ueberschrittener_mietobergrenze():
    kriterien, config, _ = _laden()
    listing = {
        "kaltmiete": 650.0, "groesse_m2": 40, "zimmer": 2, "ausstattung": [],
        "vermietertyp": "genossenschaft", "genossenschaftsanteil_eur": 1000,
        "nebenkosten": 100, "wbs_pflicht": False, "stadtteil": "Zentrum",
        "gefunden_am": "2026-09-22",
    }
    score, details, status = score_listing(listing, kriterien, config, heute=date(2026, 9, 22))
    assert status == "aussortiert"
    assert score == 0.0
    assert "ausschlussgrund" in details


def test_alle_testfaelle_liefern_score_zwischen_0_und_100():
    kriterien, config, testfaelle = _laden()
    for fall in testfaelle:
        score, details, status = score_listing(
            fall["listing"], kriterien, config, heute=date(2026, 9, 22)
        )
        assert 0.0 <= score <= 100.0
        assert status in ("neu", "aussortiert")


def test_top_match_hat_hoeheren_score_als_niedrig_match():
    kriterien, config, testfaelle = _laden()
    nach_name = {fall["name"]: fall["listing"] for fall in testfaelle}

    top_score, _, _ = score_listing(
        nach_name["top_match_connewitz"], kriterien, config, heute=date(2026, 9, 22)
    )
    niedrig_score, _, _ = score_listing(
        nach_name["niedrig_match_paunsdorf"], kriterien, config, heute=date(2026, 9, 22)
    )
    assert top_score > niedrig_score


def test_stadtteil_ausnahme_wird_abgewertet_trotz_guenstigem_bezirk():
    kriterien, config, testfaelle = _laden()
    nach_name = {fall["name"]: fall["listing"] for fall in testfaelle}

    ausnahme_score, _, _ = score_listing(
        nach_name["ausnahme_knautkleeberg"], kriterien, config, heute=date(2026, 9, 22)
    )
    nachbar_score, _, _ = score_listing(
        nach_name["nachbar_schleussig"], kriterien, config, heute=date(2026, 9, 22)
    )
    assert ausnahme_score < nachbar_score


def test_wbs_bonus_erhoeht_score():
    kriterien, config, testfaelle = _laden()
    nach_name = {fall["name"]: fall["listing"] for fall in testfaelle}

    mit_wbs_score, _, _ = score_listing(
        nach_name["mit_wbs_pflicht"], kriterien, config, heute=date(2026, 9, 22)
    )
    ohne_wbs = dict(nach_name["mit_wbs_pflicht"])
    ohne_wbs["wbs_pflicht"] = False
    ohne_wbs_score, _, _ = score_listing(ohne_wbs, kriterien, config, heute=date(2026, 9, 22))

    assert mit_wbs_score > ohne_wbs_score
```

- [ ] **Step 4: Test ausführen, muss fehlschlagen**

Run: `cd wohnung-scoring-engine && pytest test_scoring_engine.py -v`
Expected: FAIL mit `ModuleNotFoundError: No module named 'scoring_engine'` (und fehlender `test_listings.json`)

- [ ] **Step 5: test_listings.json anlegen (Pflicht-Testlauf mit 6 Beispielen)**

`wohnung-scoring-engine/test_listings.json`:

```json
[
  {
    "name": "top_match_connewitz",
    "listing": {
      "kaltmiete": 480.0,
      "groesse_m2": 35,
      "zimmer": 2,
      "ausstattung": ["Balkon", "Aufzug"],
      "vermietertyp": "genossenschaft",
      "genossenschaftsanteil_eur": 900,
      "nebenkosten": 90,
      "wbs_pflicht": true,
      "stadtteil": "Connewitz",
      "gefunden_am": "2026-09-21"
    }
  },
  {
    "name": "niedrig_match_paunsdorf",
    "listing": {
      "kaltmiete": 490.0,
      "groesse_m2": 25,
      "zimmer": 1,
      "ausstattung": [],
      "vermietertyp": "gesellschaft",
      "genossenschaftsanteil_eur": null,
      "nebenkosten": 220,
      "wbs_pflicht": false,
      "stadtteil": "Paunsdorf",
      "gefunden_am": "2026-08-01"
    }
  },
  {
    "name": "ausnahme_knautkleeberg",
    "listing": {
      "kaltmiete": 420.0,
      "groesse_m2": 32,
      "zimmer": 2,
      "ausstattung": ["Balkon"],
      "vermietertyp": "genossenschaft",
      "genossenschaftsanteil_eur": 1200,
      "nebenkosten": 110,
      "wbs_pflicht": false,
      "stadtteil": "Knautkleeberg-Knauthain",
      "gefunden_am": "2026-09-20"
    }
  },
  {
    "name": "nachbar_schleussig",
    "listing": {
      "kaltmiete": 420.0,
      "groesse_m2": 32,
      "zimmer": 2,
      "ausstattung": ["Balkon"],
      "vermietertyp": "genossenschaft",
      "genossenschaftsanteil_eur": 1200,
      "nebenkosten": 110,
      "wbs_pflicht": false,
      "stadtteil": "Schleußig",
      "gefunden_am": "2026-09-20"
    }
  },
  {
    "name": "mit_wbs_pflicht",
    "listing": {
      "kaltmiete": 350.0,
      "groesse_m2": 30,
      "zimmer": 2,
      "ausstattung": ["Keller"],
      "vermietertyp": "gesellschaft",
      "genossenschaftsanteil_eur": null,
      "nebenkosten": 130,
      "wbs_pflicht": true,
      "stadtteil": "Gohlis-Nord",
      "gefunden_am": "2026-09-19"
    }
  },
  {
    "name": "ueber_mietobergrenze_ausschluss",
    "listing": {
      "kaltmiete": 550.0,
      "groesse_m2": 60,
      "zimmer": 3,
      "ausstattung": ["Balkon", "Aufzug", "Keller"],
      "vermietertyp": "privat",
      "genossenschaftsanteil_eur": null,
      "nebenkosten": 80,
      "wbs_pflicht": false,
      "stadtteil": "Südvorstadt",
      "gefunden_am": "2026-09-22"
    }
  }
]
```

- [ ] **Step 6: scoring_engine.py implementieren**

`wohnung-scoring-engine/scoring_engine.py`:

```python
from datetime import date, datetime


def _score_groesse_zimmer(listing: dict, kriterien: dict) -> float:
    wunschgroesse = kriterien["wunschgroesse_m2"]
    wunschzimmer = kriterien["wunschzimmer"]

    groesse_m2 = listing.get("groesse_m2") or 0
    zimmer = listing.get("zimmer") or 0

    groesse_score = min(10.0, 10.0 * (groesse_m2 / wunschgroesse)) if wunschgroesse else 0.0
    zimmer_score = min(10.0, 10.0 * (zimmer / wunschzimmer)) if wunschzimmer else 0.0
    return groesse_score + zimmer_score


def _score_ausstattung(listing: dict, config: dict) -> float:
    ausstattung = listing.get("ausstattung") or []
    keywords = config["ausstattung_keywords"]
    punkte = sum(keywords.get(merkmal, 0) for merkmal in ausstattung)
    return min(float(config["max_points"]["ausstattung"]), float(punkte))


def _score_gestaffelt(wert: float, schwellen: list[dict]) -> float:
    for schwelle in schwellen:
        if schwelle["bis_eur"] is None or wert <= schwelle["bis_eur"]:
            return float(schwelle["punkte"])
    return 0.0


def _score_genossenschaftsanteil(listing: dict, config: dict) -> float:
    if listing.get("vermietertyp") != "genossenschaft":
        return config["max_points"]["genossenschaftsanteil"] / 2
    anteil = listing.get("genossenschaftsanteil_eur") or 0
    return _score_gestaffelt(anteil, config["genossenschaftsanteil_schwellen"])


def _score_nebenkosten(listing: dict, config: dict) -> float:
    nebenkosten = listing.get("nebenkosten")
    if nebenkosten is None:
        return config["max_points"]["nebenkosten"] / 2
    return _score_gestaffelt(nebenkosten, config["nebenkosten_schwellen"])


def _als_datum(wert) -> date:
    if isinstance(wert, date):
        return wert
    if isinstance(wert, datetime):
        return wert.date()
    return datetime.fromisoformat(str(wert)).date()


def _score_inserat_frische(listing: dict, config: dict, heute: date) -> float:
    gefunden_am = _als_datum(listing["gefunden_am"])
    tage = (heute - gefunden_am).days
    for schwelle in config["inserat_frische_schwellen"]:
        if schwelle["bis_tage"] is None or tage <= schwelle["bis_tage"]:
            return float(schwelle["punkte"])
    return 0.0


def _stadtteil_modifier(listing: dict, kriterien: dict) -> float:
    return float(kriterien["stadtteile_modifier"].get(listing.get("stadtteil", ""), 0))


def _tier_fuer_score(score: float, config: dict) -> str:
    for tier in config["tiers"]:
        if score >= tier["ab_score"]:
            return tier["name"]
    return config["tiers"][-1]["name"]


def score_listing(
    listing: dict, kriterien: dict, config: dict, heute: date | None = None
) -> tuple[float, dict, str]:
    heute = heute or date.today()

    if listing["kaltmiete"] > kriterien["mietobergrenze_kalt"]:
        return 0.0, {"ausschlussgrund": "Kaltmiete über Obergrenze"}, "aussortiert"

    max_points = config["max_points"]
    breakdown = {
        "groesse_zimmer": _score_groesse_zimmer(listing, kriterien),
        "ausstattung": _score_ausstattung(listing, config),
        "genossenschaftsanteil": _score_genossenschaftsanteil(listing, config),
        "privater_vermieter_bonus": (
            max_points["privater_vermieter_bonus"] if listing.get("vermietertyp") == "privat" else 0.0
        ),
        "wbs_bonus": (
            max_points["wbs_bonus"]
            if (listing.get("wbs_pflicht") and kriterien["hat_wbs"])
            else 0.0
        ),
        "inserat_frische": _score_inserat_frische(listing, config, heute),
        "nebenkosten": _score_nebenkosten(listing, config),
    }

    max_raw = sum(max_points.values())
    raw_sum = sum(breakdown.values())
    normalized = (raw_sum / max_raw) * 100 if max_raw else 0.0

    stadtteil_mod = _stadtteil_modifier(listing, kriterien)
    breakdown["stadtteil_modifier"] = stadtteil_mod

    final_score = max(0.0, min(100.0, normalized + stadtteil_mod))
    breakdown["tier"] = _tier_fuer_score(final_score, config)

    return round(final_score, 1), breakdown, "neu"
```

- [ ] **Step 7: Test ausführen, muss bestehen**

Run: `cd wohnung-scoring-engine && pytest test_scoring_engine.py -v`
Expected: PASS (5 Tests)

- [ ] **Step 8: README.md mit Begründungen schreiben**

`wohnung-scoring-engine/README.md`:

```markdown
# Wohnung-Scoring-Engine

## Entscheidungen

- **Hard Gate:** Nur die Kaltmiete-Obergrenze (500 €) schließt sofort aus. Alle anderen
  Kriterien fließen gewichtet ins Scoring ein (von Marc am 2026-09-22 explizit so festgelegt).
- **Formel:** Alle Dimensionen außer dem Stadtteil-Modifier werden auf eine Skala von
  0-100 normalisiert (raw_sum / max_raw * 100). Der Stadtteil-Modifier (-5 bis +8) wird
  danach additiv angewendet und auf [0, 100] geklemmt. So bleibt der Stadtteil-Einfluss
  klein und "nicht zu extrem", wie von Marc gefordert.
- **Gewichte (max_points in scoring_config.yaml):** Claude-Vorschlag, da Marc nur die
  Stadtteil-Regel und die Auswahl der Faktoren selbst vorgegeben hat. Größe/Zimmerzahl
  wiegt am schwersten (20 Punkte), da es das einzige explizit genannte Kernkriterium
  neben der Miete ist. Alle Gewichte sind über `scoring_config.yaml` ohne Code-Änderung
  anpassbar.
- **Inserat-Frische:** Da die VLW-Website kein Erstinserat-Datum veröffentlicht, wird
  ersatzweise das Datum verwendet, an dem *wir* das Inserat zuerst gesehen haben
  (`gefunden_am`). Bekannte Einschränkung: Wenn ein Inserat schon vor dem ersten
  Suchlauf online war, wird es fälschlich als "frisch" bewertet.
- **Genossenschaftsanteil bei Nicht-Genossenschaften:** Da diese Dimension für
  Gesellschafts-/Privatinserate nicht anwendbar ist, wird ein neutraler Mittelwert
  (halbe Punktzahl) vergeben, statt die Dimension zu benachteiligen oder zu bevorzugen.
- **Ausstattung:** Wird per Keyword-Suche im Freitext (Beschreibung + "Bad"-Feld)
  erkannt, da die VLW-Website keine strukturierten Ausstattungs-Flags pro Inserat
  liefert (nur als Filter-UI-Optionen, nicht als Datenfeld je Angebot). Bekannte
  Einschränkung: Erkennt nur, was explizit im Text erwähnt wird.

## Bekannte Grenzen

- Stadtteil-Modifier deckt nur die Stadt Leipzig ab (aus `appartment_hunter Stadtteile.md`).
  Umland-Gemeinden (z. B. Schkeuditz, Taucha) bekommen aktuell den Neutralwert 0, da
  Marc dafür keine Präferenz genannt hat.
- WBS-Bonus wird nur vergeben, wenn `wbs_pflicht` per Keyword-Suche im Text erkannt
  wurde – nicht jede Quelle kennzeichnet das strukturiert.

## Integration

`score_listing()` wird aus `run.py` für jedes aktive Listing aus der Datenbank
aufgerufen (siehe Task 6 im Implementierungsplan).
```

- [ ] **Step 9: Commit**

```bash
git add wohnung-scoring-engine/
git commit -m "feat: Scoring-Engine mit Stadtteil-Modifier, WBS-Bonus und Pflicht-Testlauf"
```

---

## Task 5: Dashboard-Generator

**Files:**
- Create: `dashboard/__init__.py` (leer)
- Create: `dashboard/generator.py`
- Create: `dashboard/template.html`
- Test: `tests/test_dashboard_generator.py`

**Interfaces:**
- Consumes: Liste von Dicts mit den Spalten der `listings`-Tabelle (Task 2), insbesondere `score`, `score_details` (JSON-String), `title`, `stadtteil`, `kaltmiete`, `groesse_m2`, `source`, `status`, `link`.
- Produces: `build_dashboard(rows: list[dict], output_path: Path | None = None) -> Path`

- [ ] **Step 1: template.html anlegen**

`dashboard/template.html`:

```html
<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="UTF-8">
<title>Apartment Hunter Leipzig – Dashboard</title>
<style>
  body { font-family: -apple-system, sans-serif; margin: 2rem; background: #fafafa; }
  h1 { font-size: 1.4rem; }
  table { border-collapse: collapse; width: 100%; background: white; }
  th, td { border: 1px solid #ddd; padding: 0.5rem 0.75rem; text-align: left; }
  th { background: #222; color: white; cursor: pointer; }
  tr:nth-child(even) { background: #f5f5f5; }
</style>
</head>
<body>
<h1>Apartment Hunter Leipzig – aktuelle Treffer</h1>
<p id="meta"></p>
<table id="dashboard-table">
<thead>
<tr>
  <th data-key="score">Score</th>
  <th data-key="tier">Tier</th>
  <th data-key="title">Titel</th>
  <th data-key="stadtteil">Stadtteil</th>
  <th data-key="kaltmiete">Kaltmiete</th>
  <th data-key="groesse">Größe</th>
  <th data-key="source">Quelle</th>
  <th data-key="status">Status</th>
  <th>Link</th>
</tr>
</thead>
<tbody>
{{ROWS}}
</tbody>
</table>
<script>
document.querySelectorAll("th[data-key]").forEach((th, colIndex) => {
  th.addEventListener("click", () => {
    const table = document.getElementById("dashboard-table");
    const rows = Array.from(table.querySelectorAll("tbody tr"));
    const aufsteigend = th.dataset.sortDir !== "asc";
    rows.sort((a, b) => {
      const av = a.children[colIndex].innerText;
      const bv = b.children[colIndex].innerText;
      const an = parseFloat(av), bn = parseFloat(bv);
      const vergleich = (!isNaN(an) && !isNaN(bn)) ? an - bn : av.localeCompare(bv);
      return aufsteigend ? vergleich : -vergleich;
    });
    th.dataset.sortDir = aufsteigend ? "asc" : "desc";
    rows.forEach(row => table.querySelector("tbody").appendChild(row));
  });
});
</script>
</body>
</html>
```

- [ ] **Step 2: Failing Test schreiben**

`tests/test_dashboard_generator.py`:

```python
from dashboard.generator import build_dashboard


def test_build_dashboard_schreibt_datei_mit_zeilen(tmp_path):
    rows = [
        {
            "score": 85.5, "score_details": '{"tier": "Top-Match"}',
            "title": "Schöne 2-Raumwohnung", "stadtteil": "Connewitz",
            "kaltmiete": 480.0, "groesse_m2": 35.0, "source": "vlw_eg",
            "status": "neu", "link": "https://vlw-eg.de/x",
        }
    ]
    output_path = tmp_path / "index.html"

    result_path = build_dashboard(rows, output_path=output_path)

    assert result_path == output_path
    inhalt = output_path.read_text(encoding="utf-8")
    assert "Schöne 2-Raumwohnung" in inhalt
    assert "Top-Match" in inhalt
    assert "Connewitz" in inhalt


def test_build_dashboard_funktioniert_mit_leerer_liste(tmp_path):
    output_path = tmp_path / "index.html"
    build_dashboard([], output_path=output_path)
    inhalt = output_path.read_text(encoding="utf-8")
    assert "<table" in inhalt
```

- [ ] **Step 3: Test ausführen, muss fehlschlagen**

Run: `pytest tests/test_dashboard_generator.py -v`
Expected: FAIL mit `ModuleNotFoundError: No module named 'dashboard'`

- [ ] **Step 4: Implementierung**

`dashboard/__init__.py`: (leere Datei)

`dashboard/generator.py`:

```python
import json
from pathlib import Path

TEMPLATE_PATH = Path(__file__).resolve().parent / "template.html"
DEFAULT_OUTPUT_PATH = Path(__file__).resolve().parent / "index.html"


def _row_to_html(row: dict) -> str:
    score_details = json.loads(row["score_details"]) if row.get("score_details") else {}
    tier = score_details.get("tier", "-")
    score = row.get("score")
    groesse = row.get("groesse_m2")

    return f"""<tr>
  <td>{score if score is not None else '-'}</td>
  <td>{tier}</td>
  <td>{row.get('title', '')}</td>
  <td>{row.get('stadtteil', '')}</td>
  <td>{row.get('kaltmiete', 0):.0f} €</td>
  <td>{f"{groesse:.0f} m²" if groesse else '-'}</td>
  <td>{row.get('source', '')}</td>
  <td>{row.get('status', '')}</td>
  <td><a href="{row.get('link', '#')}" target="_blank">Inserat öffnen</a></td>
</tr>"""


def build_dashboard(rows: list[dict], output_path: Path | None = None) -> Path:
    output_path = output_path or DEFAULT_OUTPUT_PATH
    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    rows_html = "\n".join(_row_to_html(row) for row in rows)
    html = template.replace("{{ROWS}}", rows_html)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html, encoding="utf-8")
    return output_path
```

- [ ] **Step 5: Test ausführen, muss bestehen**

Run: `pytest tests/test_dashboard_generator.py -v`
Expected: PASS (2 Tests)

- [ ] **Step 6: Commit**

```bash
git add dashboard/ tests/test_dashboard_generator.py
git commit -m "feat: Dashboard-Generator für statisches, sortierbares HTML"
```

---

## Task 6: CLI-Trigger (run.py) mit Fehlerbehandlung

**Files:**
- Create: `run.py`
- Test: `tests/test_run.py`

**Interfaces:**
- Consumes: `VlwEgAdapter` (Task 3), `get_connection`/`upsert_listing`/`get_active_listings` (Task 2), `score_listing` (Task 4, importiert aus `wohnung-scoring-engine/`), `build_dashboard` (Task 5).
- Produces: `run(adapters: list[tuple[str, object]] | None = None, db_path: Path | None = None, dashboard_output: Path | None = None) -> dict` — gibt `{"neue_treffer": int, "fehler": list[str], "dashboard_path": Path}` zurück, druckt zusätzlich eine Terminal-Zusammenfassung.

- [ ] **Step 1: Failing Test schreiben**

`tests/test_run.py`:

```python
from datetime import datetime

from models import Listing
from run import run


class FakeAdapter:
    def fetch_listings(self):
        return [
            Listing(
                source="fake", external_id="1", title="Test-Wohnung",
                address="Teststr. 1", stadtteil="Connewitz", kaltmiete=400.0,
                link="https://example.com/1", vermietertyp="genossenschaft",
                groesse_m2=35, zimmer=2, gefunden_am=datetime(2026, 9, 22, 9, 0, 0),
            )
        ]


class KaputterAdapter:
    def fetch_listings(self):
        raise ConnectionError("Portal nicht erreichbar")


def test_run_verarbeitet_neue_listings_und_baut_dashboard(tmp_path):
    db_path = tmp_path / "test.db"
    dashboard_path = tmp_path / "index.html"

    ergebnis = run(
        adapters=[("fake", FakeAdapter())],
        db_path=db_path,
        dashboard_output=dashboard_path,
    )

    assert ergebnis["neue_treffer"] == 1
    assert ergebnis["fehler"] == []
    assert dashboard_path.exists()
    assert "Test-Wohnung" in dashboard_path.read_text(encoding="utf-8")


def test_run_isoliert_fehler_einzelner_adapter(tmp_path):
    db_path = tmp_path / "test.db"
    dashboard_path = tmp_path / "index.html"

    ergebnis = run(
        adapters=[("fake", FakeAdapter()), ("kaputt", KaputterAdapter())],
        db_path=db_path,
        dashboard_output=dashboard_path,
    )

    assert ergebnis["neue_treffer"] == 1
    assert len(ergebnis["fehler"]) == 1
    assert "kaputt" in ergebnis["fehler"][0]
```

- [ ] **Step 2: Test ausführen, muss fehlschlagen**

Run: `pytest tests/test_run.py -v`
Expected: FAIL mit `ModuleNotFoundError: No module named 'run'`

- [ ] **Step 3: Implementierung**

`run.py`:

```python
import json
import sys
from datetime import date, datetime
from pathlib import Path

import yaml

from adapters.vlw_eg import VlwEgAdapter
from dashboard.generator import build_dashboard
from storage.db import get_active_listings, get_connection, upsert_listing

PROJEKT_ROOT = Path(__file__).resolve().parent
SCORING_DIR = PROJEKT_ROOT / "wohnung-scoring-engine"
sys.path.insert(0, str(SCORING_DIR))
from scoring_engine import score_listing  # noqa: E402

STANDARD_ADAPTER = [("vlw_eg", VlwEgAdapter())]


def _lade_yaml(name: str) -> dict:
    with open(SCORING_DIR / name, encoding="utf-8") as f:
        return yaml.safe_load(f)


def run(
    adapters: list[tuple[str, object]] | None = None,
    db_path: Path | None = None,
    dashboard_output: Path | None = None,
) -> dict:
    adapters = adapters if adapters is not None else STANDARD_ADAPTER
    kriterien = _lade_yaml("kriterien.yaml")
    config = _lade_yaml("scoring_config.yaml")

    neue_treffer = 0
    fehler: list[str] = []

    connection_kwargs = {"db_path": db_path} if db_path else {}

    with get_connection(**connection_kwargs) as conn:
        for name, adapter in adapters:
            try:
                listings = adapter.fetch_listings()
            except Exception as exc:
                fehler.append(f"{name}: {exc}")
                continue

            for listing in listings:
                listing.gefunden_am = listing.gefunden_am or datetime.now()
                if upsert_listing(conn, listing):
                    neue_treffer += 1

        for row in get_active_listings(conn):
            row_dict = dict(row)
            row_dict["ausstattung"] = json.loads(row_dict["ausstattung"] or "[]")
            score, details, status = score_listing(row_dict, kriterien, config, heute=date.today())
            neuer_status = status if status == "aussortiert" else row_dict["status"]
            conn.execute(
                "UPDATE listings SET score = ?, score_details = ?, status = ? WHERE id = ?",
                (score, json.dumps(details), neuer_status, row["id"]),
            )

        alle_zeilen = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM listings WHERE status != 'aussortiert' ORDER BY score DESC"
            ).fetchall()
        ]

    dashboard_kwargs = {"output_path": dashboard_output} if dashboard_output else {}
    dashboard_path = build_dashboard(alle_zeilen, **dashboard_kwargs)

    print(f"Suchlauf abgeschlossen: {neue_treffer} neue Treffer.")
    if fehler:
        print("Fehler bei folgenden Quellen:")
        for eintrag in fehler:
            print(f"  - {eintrag}")
    print(f"Dashboard aktualisiert: {dashboard_path}")
    if alle_zeilen:
        print("\nTop-Treffer:")
        for row in alle_zeilen[:5]:
            score_anzeige = f"{row['score']:.0f}" if row["score"] is not None else "-"
            print(f"  [{score_anzeige}] {row['title']} ({row['stadtteil']}, {row['kaltmiete']:.0f} €)")

    return {"neue_treffer": neue_treffer, "fehler": fehler, "dashboard_path": dashboard_path}


if __name__ == "__main__":
    run()
```

- [ ] **Step 4: Test ausführen, muss bestehen**

Run: `pytest tests/test_run.py -v`
Expected: PASS (2 Tests)

- [ ] **Step 5: Commit**

```bash
git add run.py tests/test_run.py
git commit -m "feat: CLI-Trigger run.py mit Adapter-Fehlerisolierung"
```

---

## Task 7: Projekt-README und Abschluss

**Files:**
- Create: `README.md`
- Modify: keine

**Interfaces:** Keine (Dokumentation).

- [ ] **Step 1: README.md schreiben**

`README.md`:

```markdown
# Apartment Hunter Leipzig

Automatisierte Wohnungssuche in und um Leipzig. Siehe
[docs/superpowers/specs/2026-09-22-apartment-hunter-design.md](docs/superpowers/specs/2026-09-22-apartment-hunter-design.md)
für die vollständige Architektur-Entscheidung.

## Setup

\`\`\`bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
\`\`\`

## Suchlauf starten

\`\`\`bash
python run.py
\`\`\`

Ergebnis: `dashboard/index.html` (im Browser öffnen), plus Terminal-Zusammenfassung
der neuen Treffer und etwaiger Fehler pro Quelle.

## Tests ausführen

\`\`\`bash
pytest
cd wohnung-scoring-engine && pytest
\`\`\`

## Aktueller Stand (Plan 1 von 3 – MVP)

- ✅ Quelle: VLW eG (Genossenschaft)
- ⏳ Plan 2: weitere Genossenschaften, ImmoScout24, Immowelt, WG-Gesucht, Kleinanzeigen (E-Mail)
- ⏳ Plan 3: Follow-up-Tracking (`track.py`) + Apple-Calendar-Integration
```

- [ ] **Step 2: Alle Tests einmal komplett laufen lassen**

Run: `pytest -v && cd wohnung-scoring-engine && pytest -v`
Expected: Alle Tests PASS (insgesamt 14 Tests über beide Verzeichnisse)

- [ ] **Step 3: Commit und Push**

```bash
git add README.md
git commit -m "docs: Projekt-README mit Setup- und Ausführungsanleitung"
git push
```
