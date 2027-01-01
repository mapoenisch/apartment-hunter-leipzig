import email as email_module
import imaplib
import re
from pathlib import Path

import yaml
from bs4 import BeautifulSoup

from adapters.base import SourceAdapter
from models import Listing
from stadtteile import finde_stadtteil

CONFIG_PATH = Path(__file__).resolve().parent.parent / "config" / "local_kleinanzeigen.yaml"
ABSENDER_FILTER = "kleinanzeigen.de"
BETREFF_FILTER = "Suchauftrag"


class KleinanzeigenMailAdapter(SourceAdapter):
    liefert_bestand = False  # Mails nennen nur neue Angebote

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
            # readonly=True + BODY.PEEK[] statt select("INBOX")/fetch(..., "(RFC822)"):
            # ein normales RFC822-Fetch auf einem read-write geöffneten Postfach
            # setzt implizit das \Seen-Flag und markiert des eigenen echte
            # Kleinanzeigen-Alert-Mails bei jedem Lauf als gelesen. BODY.PEEK[]
            # liefert dieselben Rohbytes, ohne das Flag zu setzen.
            verbindung.select("INBOX", readonly=True)
            status, message_ids = verbindung.search(
                None, f'(FROM "{ABSENDER_FILTER}" SUBJECT "{BETREFF_FILTER}")'
            )
            if status != "OK":
                return []

            html_bodies = []
            for message_id in message_ids[0].split():
                try:
                    status, daten = verbindung.fetch(message_id, "(BODY.PEEK[])")
                    if status != "OK":
                        continue
                    nachricht = email_module.message_from_bytes(daten[0][1])
                    body = _html_body_extrahieren(nachricht)
                    if body:
                        html_bodies.append(body)
                except Exception as exc:
                    print(f"Kleinanzeigen-Mail: Nachricht {message_id} übersprungen: {exc}")
                    continue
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


# Kleinanzeigen zeigt nur einen einzigen Preis ohne Trennung nach kalt/warm.
# Wir behandeln ihn als Warmmiete (konservativere Annahme fürs harte
# Kriterium) - das kann bei Anzeigen, die tatsächlich nur die Kaltmiete
# nennen, zu falsch ausgeschlossenen Treffern führen. Keine zuverlässige
# Unterscheidung ohne die Original-Anzeige zu öffnen.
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
        stadtteil=finde_stadtteil(eintrag["titel"]),
        kaltmiete=warmmiete,
        warmmiete=warmmiete,
        link=link,
        vermietertyp="privat",
    )
