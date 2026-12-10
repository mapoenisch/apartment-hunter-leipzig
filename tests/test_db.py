from datetime import datetime

from models import Listing
from storage.db import get_connection, upsert_listing, get_active_listings, get_all_listings, get_listing_by_id, set_listing_status


def _sample_listing(external_id="1", kaltmiete=400.0):
    return Listing(
        source="vlw_eg",
        external_id=external_id,
        title="Test-Wohnung",
        address="Teststr. 1",
        stadtteil="Zentrum",
        kaltmiete=kaltmiete,
        link="https://example.com/1",
        vermietertyp="genossenschaft",
        gefunden_am=datetime(2026, 9, 22, 10, 0, 0),
    )


def test_upsert_fuegt_neues_listing_ein(tmp_path):
    db_path = tmp_path / "test.db"
    with get_connection(db_path) as conn:
        ist_neu = upsert_listing(conn, _sample_listing())
    assert ist_neu is True


def test_upsert_erkennt_duplikat(tmp_path):
    db_path = tmp_path / "test.db"
    with get_connection(db_path) as conn:
        upsert_listing(conn, _sample_listing())
        ist_neu = upsert_listing(conn, _sample_listing())
    assert ist_neu is False


def test_upsert_aktualisiert_alle_quelldaten(tmp_path):
    """Prüft, dass UPDATE alle Quelldaten-Felder aktualisiert, nicht nur kaltmiete."""
    db_path = tmp_path / "test.db"
    listing_v1 = _sample_listing(external_id="1", kaltmiete=400.0)
    listing_v1.stadtteil = "Zentrum"
    listing_v1.vermietertyp = "genossenschaft"
    listing_v1.link = "https://example.com/old"

    # First insert
    with get_connection(db_path) as conn:
        upsert_listing(conn, listing_v1)

    # Create updated version with changed fields
    listing_v2 = _sample_listing(external_id="1", kaltmiete=450.0)
    listing_v2.stadtteil = "Südvorstadt"  # changed
    listing_v2.vermietertyp = "privat"  # changed
    listing_v2.link = "https://example.com/new"  # changed

    # Second upsert (should update, not insert)
    with get_connection(db_path) as conn:
        ist_neu = upsert_listing(conn, listing_v2)
        # Read the row to verify all fields were updated
        row = conn.execute(
            "SELECT * FROM listings WHERE source = ? AND external_id = ?",
            (listing_v2.source, listing_v2.external_id),
        ).fetchone()

    assert ist_neu is False
    assert row["kaltmiete"] == 450.0
    assert row["stadtteil"] == "Südvorstadt"
    assert row["vermietertyp"] == "privat"
    assert row["link"] == "https://example.com/new"


def test_get_active_listings_filtert_aussortierte(tmp_path):
    db_path = tmp_path / "test.db"
    with get_connection(db_path) as conn:
        upsert_listing(conn, _sample_listing(external_id="1"))
        upsert_listing(conn, _sample_listing(external_id="2"))
        conn.execute("UPDATE listings SET status = 'aussortiert' WHERE external_id = '2'")

    with get_connection(db_path) as conn:
        aktive = get_active_listings(conn)

    assert len(aktive) == 1
    assert aktive[0]["external_id"] == "1"


def test_get_all_listings_liefert_auch_aussortierte(tmp_path):
    """get_all_listings() muss ALLE Listings liefern, inkl. status='aussortiert'
    (im Gegensatz zu get_active_listings), damit ein Re-Scoring aussortierte
    Listings bei einer Preissenkung wieder berücksichtigen kann."""
    db_path = tmp_path / "test.db"
    with get_connection(db_path) as conn:
        upsert_listing(conn, _sample_listing(external_id="1"))
        upsert_listing(conn, _sample_listing(external_id="2"))
        conn.execute("UPDATE listings SET status = 'aussortiert' WHERE external_id = '2'")

    with get_connection(db_path) as conn:
        alle = get_all_listings(conn)

    assert len(alle) == 2
    assert {row["external_id"] for row in alle} == {"1", "2"}


def test_get_listing_by_id_findet_vorhandenes_listing(tmp_path):
    db_path = tmp_path / "test.db"
    with get_connection(db_path) as conn:
        upsert_listing(conn, _sample_listing(external_id="1"))
        inserted = conn.execute("SELECT id FROM listings").fetchone()

    with get_connection(db_path) as conn:
        row = get_listing_by_id(conn, inserted["id"])

    assert row is not None
    assert row["external_id"] == "1"


def test_get_listing_by_id_liefert_none_bei_unbekannter_id(tmp_path):
    db_path = tmp_path / "test.db"
    with get_connection(db_path) as conn:
        row = get_listing_by_id(conn, 999)

    assert row is None


def test_set_listing_status_aktualisiert_status(tmp_path):
    db_path = tmp_path / "test.db"
    with get_connection(db_path) as conn:
        upsert_listing(conn, _sample_listing(external_id="1"))
        listing_id = conn.execute("SELECT id FROM listings").fetchone()["id"]

    with get_connection(db_path) as conn:
        aktualisiert = set_listing_status(conn, listing_id, "beworben")

    assert aktualisiert is True
    with get_connection(db_path) as conn:
        row = get_listing_by_id(conn, listing_id)
    assert row["status"] == "beworben"
    assert row["status_quelle"] == "manuell"


def test_set_listing_status_liefert_false_bei_unbekannter_id(tmp_path):
    db_path = tmp_path / "test.db"
    with get_connection(db_path) as conn:
        aktualisiert = set_listing_status(conn, 999, "beworben")

    assert aktualisiert is False
