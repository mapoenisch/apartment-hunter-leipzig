from datetime import datetime

from models import Listing
from run import run


class FakeAdapter:
    def fetch_listings(self):
        return [
            Listing(
                source="fake", external_id="1", title="Test-Wohnung",
                address="Teststr. 1", stadtteil="Connewitz", kaltmiete=400.0,
                link="https://example.com/1", vermietertyp="genossenschaft",
                groesse_m2=35, zimmer=2, gefunden_am=datetime(2026, 9, 22, 9, 0, 0),
            )
        ]


class KaputterAdapter:
    def fetch_listings(self):
        raise ConnectionError("Portal nicht erreichbar")


def test_run_verarbeitet_neue_listings_und_baut_dashboard(tmp_path):
    db_path = tmp_path / "test.db"
    dashboard_path = tmp_path / "index.html"

    ergebnis = run(
        adapters=[("fake", FakeAdapter())],
        db_path=db_path,
        dashboard_output=dashboard_path,
    )

    assert ergebnis["neue_treffer"] == 1
    assert ergebnis["fehler"] == []
    assert dashboard_path.exists()
    assert "Test-Wohnung" in dashboard_path.read_text(encoding="utf-8")


def test_run_isoliert_fehler_einzelner_adapter(tmp_path):
    db_path = tmp_path / "test.db"
    dashboard_path = tmp_path / "index.html"

    ergebnis = run(
        adapters=[("fake", FakeAdapter()), ("kaputt", KaputterAdapter())],
        db_path=db_path,
        dashboard_output=dashboard_path,
    )

    assert ergebnis["neue_treffer"] == 1
    assert len(ergebnis["fehler"]) == 1
    assert "kaputt" in ergebnis["fehler"][0]
