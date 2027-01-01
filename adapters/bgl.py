import re
import time
from datetime import date
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from adapters.base import SourceAdapter, ist_stoerung
from adapters.browser_utils import USER_AGENT
from adapters.felder import finde_feld, parse_datum
from models import Listing
from stadtteile import bestimme_stadtteil

SEARCH_URL = "https://www.bgl.de/vermietung/wohnungsangebot"
BASE_URL = "https://www.bgl.de"
RATE_LIMIT_SECONDS = 1.5
AUSSTATTUNGS_KEYWORDS = ("Balkon", "Aufzug", "Keller")
UEBERSCHRIFT_TAGS = {"h1", "h2", "h3", "h4", "h5", "h6"}


class BglAdapter(SourceAdapter):
    def fetch_listings(self) -> list[Listing]:
        self.unvollstaendig = False
        self.unlesbar = set()
        response = requests.get(SEARCH_URL, headers={"User-Agent": USER_AGENT}, timeout=15)
        response.raise_for_status()

        items = self._parse_search_page(response.text)
        listings = []
        for item in items:
            time.sleep(RATE_LIMIT_SECONDS)
            try:
                detail_response = requests.get(item["link"], headers={"User-Agent": USER_AGENT}, timeout=15)
                detail_response.raise_for_status()
                listing = self._parse_detail_page(
                    detail_response.text, link=item["link"], address=item["address"]
                )
            except Exception as exc:
                print(f"BGL: Inserat {item['link']} übersprungen: {exc}")
                self.unvollstaendig = self.unvollstaendig or ist_stoerung(exc)
                if not isinstance(exc, requests.RequestException):
                    self.unlesbar.add(item["link"])
                continue
            listings.append(listing)
        return listings

    def _parse_search_page(self, html: str) -> list[dict]:
        soup = BeautifulSoup(html, "html.parser")
        items = []
        for card in soup.select(".property-card"):
            title_link = card.select_one("h2.card-title a[href]")
            if not title_link:
                continue
            address_el = card.select_one("p.property-address")
            address = address_el.get_text(strip=True) if address_el else ""
            items.append({"link": urljoin(BASE_URL, title_link["href"]), "address": address})
        return items

    def _parse_detail_page(self, html: str, link: str, address: str = "") -> Listing:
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

        # Nie die ganze Seite durchsuchen: Navigation und Seitenfuß enthalten
        # fremde Stadtteilnamen und Wörter wie "aufzugeben", Objekt- und
        # Lagebeschreibung beschreiben die ganze Wohnanlage ("viele mit Balkon",
        # "Auerbachs Keller"). Die Merkmale DIESER Wohnung stehen nur im
        # Titel und im Abschnitt "Ausstattung".
        beschreibung = self._abschnitt_text(soup, {"Objektbeschreibung", "Lagebeschreibung"})
        stadtteil = bestimme_stadtteil(address, beschreibung)

        ausstattungs_text = f"{title} {self._abschnitt_text(soup, {'Ausstattung'})}"
        ausstattung = [
            merkmal for merkmal in AUSSTATTUNGS_KEYWORDS
            if re.search(rf"\b{merkmal}\b", ausstattungs_text, re.IGNORECASE)
        ]
        wbs_text = f"{ausstattungs_text} {self._abschnitt_text(soup, {'Objektbeschreibung'})}"
        wbs_pflicht = bool(re.search(r"\bWBS\b|Wohnberechtigungsschein", wbs_text, re.IGNORECASE))

        return Listing(
            source="bgl",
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
            wbs_pflicht=wbs_pflicht,
            verfuegbar_ab=parse_datum(finde_feld(details, "verfügbar ab"), date.today()),
        )

    @staticmethod
    def _abschnitt_text(soup: BeautifulSoup, ueberschriften: set[str]) -> str:
        """Text der Abschnitte mit den genannten <h3>-Überschriften, jeweils
        bis zur nächsten Überschrift."""
        teile = []
        for h3 in soup.find_all("h3"):
            if h3.get_text(strip=True) not in ueberschriften:
                continue
            sibling = h3.next_sibling
            while sibling is not None and getattr(sibling, "name", None) not in UEBERSCHRIFT_TAGS:
                if hasattr(sibling, "get_text"):
                    teile.append(sibling.get_text(" ", strip=True))
                elif isinstance(sibling, str):
                    teile.append(sibling.strip())
                sibling = sibling.next_sibling
        return " ".join(teil for teil in teile if teil)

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
