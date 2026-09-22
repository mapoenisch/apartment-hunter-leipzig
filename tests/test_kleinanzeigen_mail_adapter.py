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
