from datetime import datetime

from models import Listing
from run import run
from storage.db import get_connection, set_listing_status


class FakeAdapter:
    def fetch_listings(self):
        return [
            Listing(
                source="fake", external_id="1", title="Test-Wohnung",
                address="Teststr. 1", stadtteil="Connewitz", kaltmiete=400.0,
                warmmiete=550.0,
                link="https://example.com/1", vermietertyp="genossenschaft",
                groesse_m2=35, zimmer=2, gefunden_am=datetime(2026, 9, 22, 9, 0, 0),
            )
        ]


class KaputterAdapter:
    def fetch_listings(self):
        raise ConnectionError("Portal nicht erreichbar")


class TeurerAdapter:
    """Liefert dasselbe Listing mit einer Warmmiete über der Obergrenze (650)."""

    def fetch_listings(self):
        return [
            Listing(
                source="fake", external_id="1", title="Teure Wohnung",
                address="Teststr. 1", stadtteil="Connewitz", kaltmiete=650.0,
                warmmiete=800.0,
                link="https://example.com/1", vermietertyp="genossenschaft",
                groesse_m2=35, zimmer=2, gefunden_am=datetime(2026, 9, 22, 9, 0, 0),
            )
        ]


class GuenstigerAdapter:
    """Liefert dasselbe Listing (gleiche external_id) mit gesenkter Warmmiete."""

    def fetch_listings(self):
        return [
            Listing(
                source="fake", external_id="1", title="Teure Wohnung",
                address="Teststr. 1", stadtteil="Connewitz", kaltmiete=400.0,
                warmmiete=550.0,
                link="https://example.com/1", vermietertyp="genossenschaft",
                groesse_m2=35, zimmer=2, gefunden_am=datetime(2026, 9, 22, 9, 0, 0),
            )
        ]


class TeilweiseKaputterAdapter:
    """Liefert ein gutes Listing und ein zweites, dessen Speichern (upsert_listing)
    fehlschlägt (external_id=None verletzt die NOT-NULL-Spalte in der DB)."""

    def fetch_listings(self):
        return [
            Listing(
                source="fake", external_id="ok-1", title="Gute Wohnung",
                address="Teststr. 1", stadtteil="Connewitz", kaltmiete=400.0,
                warmmiete=550.0,
                link="https://example.com/1", vermietertyp="genossenschaft",
                groesse_m2=35, zimmer=2, gefunden_am=datetime(2026, 9, 22, 9, 0, 0),
            ),
            Listing(
                source="fake", external_id=None, title="Kaputte Wohnung",
                address="Teststr. 2", stadtteil="Connewitz", kaltmiete=400.0,
                warmmiete=550.0,
                link="https://example.com/2", vermietertyp="genossenschaft",
                groesse_m2=35, zimmer=2, gefunden_am=datetime(2026, 9, 22, 9, 0, 0),
            ),
        ]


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


def test_run_ueberschreibt_manuell_gesetzten_status_nicht(tmp_path):
    """Ein zwischen zwei Suchläufen manuell gesetzter Status (z.B. 'beworben')
    darf durch einen erneuten run() nicht wieder auf 'neu' zurückgesetzt werden."""
    db_path = tmp_path / "test.db"
    dashboard_path = tmp_path / "index.html"

    # Erster Lauf: Listing wird neu angelegt.
    ergebnis_1 = run(
        adapters=[("fake", FakeAdapter())],
        db_path=db_path,
        dashboard_output=dashboard_path,
    )
    assert ergebnis_1["neue_treffer"] == 1

    # Status manuell auf "beworben" setzen, wie es die Dashboard-Nutzung vorsieht.
    with get_connection(db_path) as conn:
        conn.execute(
            "UPDATE listings SET status = 'beworben' WHERE source = ? AND external_id = ?",
            ("fake", "1"),
        )

    # Zweiter Lauf: derselbe Adapter liefert dasselbe Listing erneut (Re-Scan).
    ergebnis_2 = run(
        adapters=[("fake", FakeAdapter())],
        db_path=db_path,
        dashboard_output=dashboard_path,
    )
    assert ergebnis_2["neue_treffer"] == 0  # kein neuer Treffer, nur Update

    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT status FROM listings WHERE source = ? AND external_id = ?",
            ("fake", "1"),
        ).fetchone()

    assert row["status"] == "beworben"


def test_run_behaelt_manuell_aussortiertes_listing(tmp_path):
    db_path = tmp_path / "test.db"
    dashboard_path = tmp_path / "index.html"

    run(adapters=[("fake", FakeAdapter())], db_path=db_path, dashboard_output=dashboard_path)
    with get_connection(db_path) as conn:
        listing_id = conn.execute("SELECT id FROM listings").fetchone()["id"]
        set_listing_status(conn, listing_id, "aussortiert")

    run(adapters=[("fake", FakeAdapter())], db_path=db_path, dashboard_output=dashboard_path)

    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT status, status_quelle, score_details FROM listings WHERE id = ?",
            (listing_id,),
        ).fetchone()

    assert row["status"] == "aussortiert"
    assert row["status_quelle"] == "manuell"
    assert "Manuell aussortiert" in row["score_details"]


def test_run_aussortierte_listing_wird_bei_preissenkung_neu_bewertet(tmp_path):
    """Regression für Fix 2: Ein Listing, das in Lauf 1 wegen Überschreitung
    der Mietobergrenze aussortiert wurde, muss re-gescort werden, sobald die
    Quelle einen niedrigeren Preis unter der Obergrenze meldet - es darf nicht
    dauerhaft in status='aussortiert' hängen bleiben."""
    db_path = tmp_path / "test.db"
    dashboard_path = tmp_path / "index.html"

    ergebnis_1 = run(
        adapters=[("fake", TeurerAdapter())],
        db_path=db_path,
        dashboard_output=dashboard_path,
    )
    assert ergebnis_1["neue_treffer"] == 1

    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT status, score FROM listings WHERE source = ? AND external_id = ?",
            ("fake", "1"),
        ).fetchone()
    assert row["status"] == "aussortiert"
    assert row["score"] == 0.0

    # Zweiter Lauf: dieselbe Quelle liefert dasselbe Listing jetzt mit
    # gesenktem Preis (unter der Obergrenze).
    ergebnis_2 = run(
        adapters=[("fake", GuenstigerAdapter())],
        db_path=db_path,
        dashboard_output=dashboard_path,
    )
    assert ergebnis_2["fehler"] == []

    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT status, score, warmmiete FROM listings WHERE source = ? AND external_id = ?",
            ("fake", "1"),
        ).fetchone()

    assert row["warmmiete"] == 550.0
    assert row["status"] != "aussortiert"
    assert row["score"] is not None
    assert row["score"] > 0.0


def test_run_isoliert_fehler_beim_speichern_einzelner_listings(tmp_path):
    """Regression für Fix 3b: Ein Listing, das beim Speichern einen DB-Fehler
    auslöst (hier: NOT-NULL-Verletzung durch external_id=None), darf weder den
    gesamten Lauf abbrechen noch den commit der zuvor erfolgreich gespeicherten
    Listings verhindern."""
    db_path = tmp_path / "test.db"
    dashboard_path = tmp_path / "index.html"

    ergebnis = run(
        adapters=[("fake", TeilweiseKaputterAdapter())],
        db_path=db_path,
        dashboard_output=dashboard_path,
    )

    assert ergebnis["neue_treffer"] == 1
    assert len(ergebnis["fehler"]) == 1
    assert "fake" in ergebnis["fehler"][0]

    with get_connection(db_path) as conn:
        rows = conn.execute("SELECT external_id FROM listings").fetchall()

    assert len(rows) == 1
    assert rows[0]["external_id"] == "ok-1"
