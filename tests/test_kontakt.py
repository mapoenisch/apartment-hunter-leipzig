"""Mailadresse des Vermieters aus der VLW-Detailseite übernehmen."""
import pytest

from adapters.vlw_eg import VlwEgAdapter
from storage.db import get_connection, upsert_listing


def lies(kontakt_html):
    html = ("<h1>VLW</h1><address><span>Weg 1</span></address>"
            "<div class='wohnung-detail-item'><div>Kaltmiete</div><div>300,00 €</div></div>"
            "<div class='wohnung-detail-item'><div>Gesamtmiete</div><div>450,00 €</div></div>" + kontakt_html)
    return VlwEgAdapter()._parse_detail_page(html, "1", "Mitte", "https://example.org")


@pytest.mark.parametrize("html,erwartet", [
    ('<section><a href="mailto:info@vlw-eg.de">Mail</a></section>', "info@vlw-eg.de"),
    ('<a href="mailto:info@vlw-eg.de?subject=Wohnung%201">Mail</a>', "info@vlw-eg.de"),
    ('<a href="mailto:">Mail</a>', None),
    ('<a href="tel:0341">Anruf</a>', None),
])
def test_vlw_liest_mailadresse(html, erwartet):
    assert lies(html).kontakt_email == erwartet


def test_mailadresse_wird_gespeichert_und_aktualisiert(tmp_path):
    with get_connection(tmp_path / "t.db") as conn:
        for html, erwartet in (('<a href="mailto:a@vlw-eg.de">M</a>', "a@vlw-eg.de"), ("", None),
                               ('<a href="mailto:b@vlw-eg.de">M</a>', "b@vlw-eg.de")):
            upsert_listing(conn, lies(html))
            assert conn.execute("SELECT kontakt_email FROM listings").fetchone()[0] == erwartet
