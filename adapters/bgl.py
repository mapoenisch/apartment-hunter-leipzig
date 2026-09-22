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
