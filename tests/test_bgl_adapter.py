from pathlib import Path

from adapters.bgl import BglAdapter

FIXTURES = Path(__file__).parent / "fixtures"


def test_parse_search_page_findet_alle_links():
    html = (FIXTURES / "bgl_search_sample.html").read_text(encoding="utf-8")
    adapter = BglAdapter()

    links = adapter._parse_search_page(html)

    assert len(links) == 2
    assert links[0].endswith("/mietwohnungen/1-8903-6-56-schoene-2rwe-mit-balkon-und-badewanne")
    assert links[0].startswith("https://www.bgl.de")


def test_parse_detail_page_extrahiert_alle_felder():
    html = (FIXTURES / "bgl_detail_sample.html").read_text(encoding="utf-8")
    adapter = BglAdapter()

    listing = adapter._parse_detail_page(html, link="https://www.bgl.de/mietwohnungen/1-8903-6-56")

    assert listing.title == "Schöne 2RWE mit Balkon und Badewanne"
    assert listing.kaltmiete == 379.0
    assert listing.warmmiete == 537.0
    assert listing.nebenkosten == 86.0
    assert listing.groesse_m2 == 47.0
    assert listing.zimmer == 2.0
    assert listing.vermietertyp == "genossenschaft"
    assert listing.external_id == "1/8903/6/56"
    assert "Balkon" in listing.ausstattung
    assert listing.stadtteil == "Lindenau"


def test_parse_detail_page_wirft_bei_fehlender_kaltmiete():
    html = """<html><body><h1>Test</h1>
    <ul class="facts"><li><span>Zimmer</span><strong>2</strong></li></ul>
    </body></html>"""
    adapter = BglAdapter()

    import pytest
    with pytest.raises(ValueError):
        adapter._parse_detail_page(html, link="https://www.bgl.de/test")
