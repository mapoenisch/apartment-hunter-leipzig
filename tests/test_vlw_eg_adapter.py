from pathlib import Path

import pytest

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


def test_parse_detail_page_wirft_bei_fehlender_kaltmiete():
    """Regression für Fix 1: Fehlt das Kaltmiete-Feld auf der Detailseite (z.B.
    weil VLW das Label umbenennt), darf NICHT stillschweigend 0.0 verwendet
    werden - das würde das einzige Hard-Gate (Mietobergrenze) aushebeln.
    Stattdessen muss ein ValueError geworfen werden, damit der Aufrufer
    (fetch_listings) dieses eine Inserat überspringen kann."""
    html = (FIXTURES / "vlw_detail_sample_ohne_kaltmiete.html").read_text(encoding="utf-8")
    adapter = VlwEgAdapter()

    with pytest.raises(ValueError):
        adapter._parse_detail_page(
            html, external_id="1/212/3/10", stadtteil="Möckern",
            link="https://vlw-eg.de/ueber-uns/wohnungsangebote/wohnung?id=1/212/3/10",
        )


def test_parse_detail_page_wirft_bei_fehlender_warmmiete():
    """Regression: Fehlt das Gesamtmiete-Feld (Warmmiete) auf der Detailseite,
    darf NICHT stillschweigend None verwendet werden - Warmmiete ist seit
    2026-09-22 das harte Ausschlusskriterium (Mietobergrenze), ein fehlender
    Wert würde den Hard-Gate-Vergleich mit einem TypeError statt einer
    kontrollierten Fehlermeldung crashen lassen."""
    html = (FIXTURES / "vlw_detail_sample_ohne_warmmiete.html").read_text(encoding="utf-8")
    adapter = VlwEgAdapter()

    with pytest.raises(ValueError):
        adapter._parse_detail_page(
            html, external_id="1/212/3/10", stadtteil="Möckern",
            link="https://vlw-eg.de/ueber-uns/wohnungsangebote/wohnung?id=1/212/3/10",
        )


def test_parse_euro_wirft_bei_nicht_parsbarem_wert():
    """Regression für Fix 1: _parse_euro darf bei nicht-parsbarem Text nicht
    still 0.0 zurückgeben, sondern muss einen ValueError werfen."""
    with pytest.raises(ValueError):
        VlwEgAdapter._parse_euro("auf Anfrage")


def test_parse_search_page_ueberspringt_artikel_ohne_href():
    """Regression für Fix 5: Ein Artikel ohne (oder mit leerem) href-Attribut
    darf nicht ins Overview-Ergebnis aufgenommen werden - ein leerer Link würde
    später bei requests.get() eine MissingSchema-Exception auslösen."""
    html = """<html><body>
    <article data-id="1%2F999%2F1%2F1" data-stadtteil="Zentrum" data-art="WOHNEN">
        <h2>Wohnung ohne Link</h2>
    </article>
    <article data-id="1%2F999%2F1%2F2" data-stadtteil="Zentrum" data-art="WOHNEN">
        <a href="https://vlw-eg.de/ueber-uns/wohnungsangebote/wohnung?id=1%2F999%2F1%2F2">Details</a>
    </article>
    </body></html>"""
    adapter = VlwEgAdapter()

    overview = adapter._parse_search_page(html)

    assert len(overview) == 1
    assert overview[0]["external_id"] == "1/999/1/2"
