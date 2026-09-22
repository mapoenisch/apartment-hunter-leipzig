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
