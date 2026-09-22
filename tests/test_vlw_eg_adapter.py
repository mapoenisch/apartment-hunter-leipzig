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
