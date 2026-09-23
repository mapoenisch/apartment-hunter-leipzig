import pytest

from adapters.lwb import _build_listing


def _beispiel_rohdaten(**overrides) -> dict:
    rohdaten = {
        "title": "Betreutes Wohnen am Bayerischen Bahnhof",
        "link": "https://portal1s.easysquare.com/meinelwb/index.html#form/163549",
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


def test_build_listing_erkennt_wbs_pflicht_im_echten_feldformat():
    """Live-Daten 2026-09-23: Bei WBS-Pflicht liefert das Feld nicht "ja",
    sondern den Text "WBS erforderlich"; nur ohne Pflicht steht "nein"."""
    rohdaten = _beispiel_rohdaten()
    rohdaten["felder"]["WBS erforderlich"] = "WBS erforderlich"

    assert _build_listing(rohdaten).wbs_pflicht is True


def test_build_listing_erkennt_wbs_pflicht_im_titel():
    rohdaten = _beispiel_rohdaten(title="Mit weißem Wohnberechtigungsschein ins neue Zuhause")
    del rohdaten["felder"]["WBS erforderlich"]

    assert _build_listing(rohdaten).wbs_pflicht is True


def test_build_listing_ohne_wbs_angabe_ist_nicht_wbs_pflichtig():
    rohdaten = _beispiel_rohdaten()
    del rohdaten["felder"]["WBS erforderlich"]

    assert _build_listing(rohdaten).wbs_pflicht is False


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
