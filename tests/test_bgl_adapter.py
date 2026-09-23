from pathlib import Path

from adapters.bgl import BglAdapter

FIXTURES = Path(__file__).parent / "fixtures"


def test_parse_search_page_findet_alle_links():
    html = (FIXTURES / "bgl_search_sample.html").read_text(encoding="utf-8")
    adapter = BglAdapter()

    links = adapter._parse_search_page(html)

    assert len(links) == 2
    assert links[0]["link"].endswith("/mietwohnungen/1-8903-6-56-schoene-2rwe-mit-balkon-und-badewanne")
    assert links[0]["link"].startswith("https://www.bgl.de")
    assert links[0]["address"] == "Rosenweg 44, 04209 Leipzig"


def test_parse_detail_page_extrahiert_alle_felder():
    html = (FIXTURES / "bgl_detail_sample.html").read_text(encoding="utf-8")
    adapter = BglAdapter()

    listing = adapter._parse_detail_page(
        html,
        link="https://www.bgl.de/mietwohnungen/1-8903-6-56",
        address="Rosenweg 44, 04209 Leipzig",
    )

    assert listing.title == "Schöne 2RWE mit Balkon und Badewanne"
    assert listing.kaltmiete == 379.0
    assert listing.warmmiete == 537.0
    assert listing.nebenkosten == 86.0
    assert listing.groesse_m2 == 47.0
    assert listing.zimmer == 2.0
    assert listing.vermietertyp == "genossenschaft"
    assert listing.external_id == "1/8903/6/56"
    assert "Balkon" in listing.ausstattung
    assert listing.stadtteil == "Schönau/Grünau-Ost/Grünau-Mitte/Grünau-Nord"
    assert listing.address == "Rosenweg 44, 04209 Leipzig"


def test_parse_detail_page_ignoriert_stadtteile_ausserhalb_beschreibung():
    """Regressionstest für I3: Stadtteilnamen außerhalb von Objektbeschreibung
    und Lagebeschreibung (z.B. in Nav/Footer/Querverweisen auf andere
    Objekte) dürfen nicht als Stadtteil DIESES Inserats erkannt werden."""
    html = """<html><body>
    <nav>Servicelinks</nav>
    <footer>Weitere Angebote in Schönau und Plagwitz</footer>
    <h1 class="headline h2">Schöne 2RWE mit Balkon und Badewanne</h1>
    <div class="infoblock">
        <ul class="facts">
            <li><span>Kaltmiete</span><strong>379 €</strong></li>
            <li><span>Gesamtmiete</span><strong>537 €</strong></li>
        </ul>
    </div>
    <h3>Objektbeschreibung</h3>
    <p>Der WK 2 in unmittelbarer Nachbarschaft zu Leipzig-Lindenau profitiert
    von den zahlreichen Grünflächen und Parks.</p>
    <h3>Lagebeschreibung</h3>
    <p>Durch den Stadtumbau wurde dieses Neubaugebiet aufgelockert.</p>
    </body></html>"""
    adapter = BglAdapter()

    listing = adapter._parse_detail_page(
        html,
        link="https://www.bgl.de/test",
        address="Rosenweg 44, Leipzig",
    )

    assert listing.stadtteil == "Lindenau"


def test_parse_detail_page_liest_ausstattung_nur_aus_titel_und_ausstattungsabschnitt():
    """Live-Daten 2026-09-23: "Aufzug" wurde aus "Wohnungsanfrage aufzugeben"
    im Seitenfuß erkannt, "Balkon" aus der Objektbeschreibung des ganzen
    Hauses und "Keller" aus "Auerbachs Keller" in der Lagebeschreibung."""
    html = """<html><body>
    <h1>schicke 2 Raum Wohnung</h1>
    <ul class="facts">
        <li><span>Kaltmiete</span><strong>379 €</strong></li>
        <li><span>Gesamtmiete</span><strong>537 €</strong></li>
    </ul>
    <h3>Objektbeschreibung</h3>
    <p>Die sanierten 1-4 Zimmerwohnungen, fast alle mit Balkon.</p>
    <h3>Lagebeschreibung</h3>
    <p>Bis zu Auerbachs Keller ist es nicht weit.</p>
    <h3>Ausstattung</h3>
    <p class="ausstattung">Fußboden: PVC</p>
    <ul class="features"><li>Aufzug</li></ul>
    <h4>Interesse an einer Wohnung?</h4>
    <p>Nutzen Sie das Formular, um eine Wohnungsanfrage aufzugeben.</p>
    </body></html>"""

    listing = BglAdapter()._parse_detail_page(html, link="https://www.bgl.de/test")

    assert listing.ausstattung == ["Aufzug"]
    assert listing.wbs_pflicht is False


def test_parse_detail_page_erkennt_wbs_im_titel():
    html = """<html><body>
    <h1>3 Zimmer mit Balkon - Ausschließlich mit weißem WBS für 3 Personen!</h1>
    <ul class="facts">
        <li><span>Kaltmiete</span><strong>379 €</strong></li>
        <li><span>Gesamtmiete</span><strong>537 €</strong></li>
    </ul>
    </body></html>"""

    listing = BglAdapter()._parse_detail_page(html, link="https://www.bgl.de/test")

    assert listing.wbs_pflicht is True
    assert listing.ausstattung == ["Balkon"]


def test_parse_detail_page_wirft_bei_fehlender_kaltmiete():
    html = """<html><body><h1>Test</h1>
    <ul class="facts"><li><span>Zimmer</span><strong>2</strong></li></ul>
    </body></html>"""
    adapter = BglAdapter()

    import pytest
    with pytest.raises(ValueError):
        adapter._parse_detail_page(html, link="https://www.bgl.de/test")
