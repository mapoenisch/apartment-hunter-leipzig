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
