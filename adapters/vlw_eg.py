import re
import time
from datetime import date
from urllib.parse import unquote, urljoin

import requests
from bs4 import BeautifulSoup

from adapters.base import SourceAdapter, ist_stoerung
from adapters.browser_utils import USER_AGENT
from adapters.felder import finde_feld, parse_datum
from models import Listing

SEARCH_URL = "https://www.vlw-eg.de/ueber-uns/wohnungsangebote/"
RATE_LIMIT_SECONDS = 1.5
AUSSTATTUNGS_KEYWORDS = ("Balkon", "Aufzug", "Keller")


class VlwEgAdapter(SourceAdapter):
    def fetch_listings(self) -> list[Listing]:
        self.unvollstaendig = False
        self.unlesbar = set()
        response = requests.get(SEARCH_URL, headers={"User-Agent": USER_AGENT}, timeout=15)
        response.raise_for_status()

        overview = self._parse_search_page(response.text)
        listings = []
        for item in overview:
            time.sleep(RATE_LIMIT_SECONDS)
            try:
                detail_response = requests.get(item["link"], headers={"User-Agent": USER_AGENT}, timeout=15)
                detail_response.raise_for_status()
                listing = self._parse_detail_page(
                    detail_response.text,
                    external_id=item["external_id"],
                    stadtteil=item["stadtteil"],
                    link=item["link"],
                )
            except Exception as exc:
                print(f"VLW eG: Inserat {item['external_id']} übersprungen: {exc}")
                self.unvollstaendig = self.unvollstaendig or ist_stoerung(exc)
                if not isinstance(exc, requests.RequestException):
                    self.unlesbar.add(item["external_id"])
                continue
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
            href = link_tag["href"] if link_tag else None
            if not href:
                print(f"VLW eG: Inserat {article.get('data-id')} übersprungen: kein Link gefunden")
                continue
            overview.append(
                {
                    "external_id": unquote(article["data-id"]),
                    "stadtteil": article.get("data-stadtteil", "").strip(),
                    "link": urljoin(SEARCH_URL, href),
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

        if "Kaltmiete" not in details:
            raise ValueError(f"Kaltmiete fehlt im Inserat {external_id}")
        kaltmiete = self._parse_euro(details["Kaltmiete"])
        if "Gesamtmiete" not in details:
            raise ValueError(f"Gesamtmiete (Warmmiete) fehlt im Inserat {external_id}")
        warmmiete = self._parse_euro(details["Gesamtmiete"])
        nebenkosten = self._parse_euro(details["Nebenkosten"]) if "Nebenkosten" in details else None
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
            verfuegbar_ab=parse_datum(finde_feld(details, "Bezugsfrei ab"), date.today()),
            kontakt_email=self._mailadresse(soup),
        )

    @staticmethod
    def _mailadresse(soup: BeautifulSoup) -> str | None:
        link = soup.select_one('a[href^="mailto:"]')
        adresse = unquote(link["href"].removeprefix("mailto:").split("?")[0]).strip() if link else ""
        return adresse if re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", adresse) else None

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
        if not match:
            raise ValueError(f"Konnte Euro-Betrag nicht aus '{value}' parsen")
        return float(match.group())

    @staticmethod
    def _parse_zahl(value: str | None) -> float | None:
        if not value:
            return None
        match = re.search(r"[\d.,]+", value)
        return float(match.group().replace(",", ".")) if match else None
