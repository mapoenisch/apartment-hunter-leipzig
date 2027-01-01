import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from models import Listing

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "apartment_hunter.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS listings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source TEXT NOT NULL,
    external_id TEXT NOT NULL,
    title TEXT NOT NULL,
    address TEXT,
    stadtteil TEXT,
    kaltmiete REAL,
    nebenkosten REAL,
    warmmiete REAL,
    kaution REAL,
    groesse_m2 REAL,
    zimmer REAL,
    ausstattung TEXT,
    vermietertyp TEXT,
    genossenschaftsanteil_eur REAL,
    wbs_pflicht INTEGER,
    link TEXT,
    gefunden_am TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'neu',
    status_quelle TEXT,
    score REAL,
    score_details TEXT,
    verfuegbar_ab TEXT,
    zuletzt_gesehen TEXT,
    fehlt_laeufe INTEGER NOT NULL DEFAULT 0,
    kontakt_email TEXT,
    UNIQUE(source, external_id)
);
"""

# Später dazugekommene Spalten. Ältere Datenbanken bekommen sie beim Öffnen ergänzt.
NEUE_SPALTEN = {
    "verfuegbar_ab": "TEXT",
    "zuletzt_gesehen": "TEXT",
    "fehlt_laeufe": "INTEGER NOT NULL DEFAULT 0",
    "kontakt_email": "TEXT",
}

# So viele Läufe hintereinander muss eine Wohnung fehlen, bis sie als „nicht mehr online“ gilt.
OFFLINE_AB_LAEUFEN = 2
NEU_ABER_OFFLINE = f"(status = 'neu' AND fehlt_laeufe >= {OFFLINE_AB_LAEUFEN})"


@contextmanager
def get_connection(db_path: Path = DEFAULT_DB_PATH):
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute(SCHEMA)
        spalten = {row[1] for row in conn.execute("PRAGMA table_info(listings)")}
        if "status_quelle" not in spalten:
            conn.execute("ALTER TABLE listings ADD COLUMN status_quelle TEXT")
            conn.execute(
                "UPDATE listings SET status_quelle = 'manuell' "
                "WHERE status IN ('beworben', 'besichtigung', 'zugesagt', 'abgesagt')"
            )
        for name, typ in NEUE_SPALTEN.items():
            if name not in spalten:
                conn.execute(f"ALTER TABLE listings ADD COLUMN {name} {typ}")
        yield conn
        conn.commit()
    finally:
        conn.close()


def upsert_listing(conn: sqlite3.Connection, listing: Listing) -> bool:
    existing = conn.execute(
        "SELECT id FROM listings WHERE source = ? AND external_id = ?",
        (listing.source, listing.external_id),
    ).fetchone()

    jetzt = datetime.now().isoformat()
    ausstattung_json = json.dumps(listing.ausstattung)
    gefunden_am = (listing.gefunden_am or datetime.now()).isoformat()
    verfuegbar_ab = listing.verfuegbar_ab.isoformat() if listing.verfuegbar_ab else None

    if existing is None:
        conn.execute(
            """INSERT INTO listings
               (source, external_id, title, address, stadtteil, kaltmiete, nebenkosten,
                warmmiete, kaution, groesse_m2, zimmer, ausstattung, vermietertyp,
                genossenschaftsanteil_eur, wbs_pflicht, link, gefunden_am, status,
                verfuegbar_ab, zuletzt_gesehen, kontakt_email)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                listing.source, listing.external_id, listing.title, listing.address,
                listing.stadtteil, listing.kaltmiete, listing.nebenkosten, listing.warmmiete,
                listing.kaution, listing.groesse_m2, listing.zimmer, ausstattung_json,
                listing.vermietertyp, listing.genossenschaftsanteil_eur,
                int(listing.wbs_pflicht), listing.link, gefunden_am, listing.status,
                verfuegbar_ab, jetzt, listing.kontakt_email,
            ),
        )
        return True

    conn.execute(
        """UPDATE listings SET title=?, address=?, stadtteil=?, kaltmiete=?, nebenkosten=?,
           warmmiete=?, kaution=?, groesse_m2=?, zimmer=?, ausstattung=?, vermietertyp=?,
           genossenschaftsanteil_eur=?, wbs_pflicht=?, link=?, verfuegbar_ab=?,
           zuletzt_gesehen=?, kontakt_email=?, fehlt_laeufe=0 WHERE id=?""",
        (
            listing.title, listing.address, listing.stadtteil, listing.kaltmiete,
            listing.nebenkosten, listing.warmmiete, listing.kaution, listing.groesse_m2,
            listing.zimmer, ausstattung_json, listing.vermietertyp,
            listing.genossenschaftsanteil_eur, int(listing.wbs_pflicht), listing.link,
            verfuegbar_ab, jetzt, listing.kontakt_email, existing["id"],
        ),
    )
    return False


def gleiche_bestand_ab(
    conn: sqlite3.Connection, source: str, gesehen: set[str], warm_max: float | None
) -> int:
    """Zählt Wohnungen hoch, die die Quelle nicht mehr liefert, und gibt deren Anzahl zurück.

    Teurere Wohnungen als die Suchgrenze bleiben außen vor: Sie fehlen, weil
    nicht nach ihnen gesucht wurde. `gesehen` enthält Kennungen oder Links.
    """
    zeilen = conn.execute("SELECT id, external_id, link, warmmiete FROM listings WHERE source = ?", (source,)).fetchall()
    online = [row for row in zeilen if row["external_id"] in gesehen or row["link"] in gesehen]
    conn.executemany("UPDATE listings SET fehlt_laeufe = 0 WHERE id = ?", [(row["id"],) for row in online])
    fehlend = [
        (row["id"],)
        for row in zeilen
        if row not in online
        and not (warm_max is not None and row["warmmiete"] is not None and row["warmmiete"] > warm_max)
    ]
    conn.executemany("UPDATE listings SET fehlt_laeufe = fehlt_laeufe + 1 WHERE id = ?", fehlend)
    return len(fehlend)


def get_active_listings(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(
        f"SELECT * FROM listings WHERE status != 'aussortiert' AND NOT {NEU_ABER_OFFLINE} ORDER BY score DESC"
    ).fetchall()


def get_all_listings(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    """Liefert alle Listings ohne Status-Filter, inkl. 'aussortiert'.

    Wird beim Re-Scoring benötigt, damit ausgeschlossene Listings (z.B. wegen
    zu hoher Kaltmiete) bei einer späteren Preissenkung wieder berücksichtigt
    werden können, statt dauerhaft ausgeschlossen zu bleiben.
    """
    return conn.execute("SELECT * FROM listings ORDER BY score DESC").fetchall()


def get_listing_by_id(conn: sqlite3.Connection, listing_id: int) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM listings WHERE id = ?", (listing_id,)).fetchone()


def set_listing_status(
    conn: sqlite3.Connection, listing_id: int, status: str, status_quelle: str = "manuell"
) -> bool:
    cursor = conn.execute(
        "UPDATE listings SET status = ?, status_quelle = ? WHERE id = ?",
        (status, status_quelle, listing_id),
    )
    return cursor.rowcount > 0
