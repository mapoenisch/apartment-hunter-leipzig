import pytest

from adapters.immowelt import (
    _build_listing,
    _external_id_aus_link,
    _ist_gewerblicher_anbieter,
    _parse_karten_preis,
    _parse_keyfacts,
    _parse_stadtteil,
)


def test_parse_karten_preis_extrahiert_betrag():
    assert _parse_karten_preis("1.507 €\nKaltmiete") == 1507.0
    assert _parse_karten_preis("676 €\nKaltmiete") == 676.0


def test_parse_karten_preis_ohne_text_gibt_none():
    assert _parse_karten_preis("") is None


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


def test_build_listing_aus_echten_kartendaten():
    karte = {
        "link": "https://www.immowelt.de/expose/71d4048a-932f-43a5-8ce9-9ae0570ae270",
        "keyfactsText": "1 Zimmer · 36,3 m² · 4. Geschoss · frei ab 01.01.2027",
        "addressText": "Kohlenstraße, Zentrum-Süd, Leipzig (04107)",
        "publisherText": "Firma Stadtbau Wohnprojekte Vermietungsteam",
        "priceText": "676 €\nKaltmiete",
        "titleText": "Maisonette zur Miete - Erstbezug",
        "descriptionText": "Diese hochwertige Maisonettewohnung verfügt über Balkon, Personenaufzug und Keller.",
    }

    listing = _build_listing(karte)

    assert listing.kaltmiete == 676.0
    assert listing.warmmiete == 676.0
    assert listing.stadtteil == "Zentrum-Süd"
    assert listing.zimmer == 1.0
    assert listing.groesse_m2 == 36.3
    assert listing.vermietertyp == "gesellschaft"
    assert listing.external_id == "71d4048a-932f-43a5-8ce9-9ae0570ae270"
    assert listing.title == "Maisonette zur Miete - Erstbezug"
    assert "Aufzug" in listing.ausstattung
    assert "Keller" in listing.ausstattung
    assert "Balkon" in listing.ausstattung


def test_build_listing_wirft_bei_fehlendem_preis():
    karte = {
        "link": "https://www.immowelt.de/expose/x",
        "keyfactsText": "1 Zimmer · 30 m²",
        "addressText": "Musterstr., Zentrum, Leipzig (04103)",
        "publisherText": "",
        "priceText": "",
        "titleText": "",
        "descriptionText": "",
    }

    with pytest.raises(ValueError):
        _build_listing(karte)
