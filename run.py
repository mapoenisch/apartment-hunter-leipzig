import json
import sys
from datetime import date, datetime
from pathlib import Path

import yaml

from adapters.bgl import BglAdapter
from adapters.immowelt import ImmoweltAdapter
from adapters.kleinanzeigen_mail import KleinanzeigenMailAdapter
from adapters.lwb import LwbAdapter
from adapters.vlw_eg import VlwEgAdapter
from dashboard.generator import build_dashboard
from storage.db import get_active_listings, get_all_listings, get_connection, upsert_listing

PROJEKT_ROOT = Path(__file__).resolve().parent
SCORING_DIR = PROJEKT_ROOT / "wohnung-scoring-engine"
sys.path.insert(0, str(SCORING_DIR))
from scoring_engine import score_listing  # noqa: E402

STANDARD_ADAPTER = [
    ("vlw_eg", VlwEgAdapter()),
    ("bgl", BglAdapter()),
    ("lwb", LwbAdapter()),
    ("immowelt", ImmoweltAdapter()),
    ("kleinanzeigen", KleinanzeigenMailAdapter()),
]


def _lade_yaml(name: str) -> dict:
    pfad = SCORING_DIR / name
    lokal = PROJEKT_ROOT / "config" / "local_kriterien.yaml"
    if name == "kriterien.yaml" and lokal.exists():
        pfad = lokal
    with open(pfad, encoding="utf-8") as f:
        return yaml.safe_load(f)


def run(
    adapters: list[tuple[str, object]] | None = None,
    db_path: Path | None = None,
    dashboard_output: Path | None = None,
) -> dict:
    adapters = adapters if adapters is not None else STANDARD_ADAPTER
    kriterien = _lade_yaml("kriterien.yaml")
    config = _lade_yaml("scoring_config.yaml")

    neue_treffer = 0
    fehler: list[str] = []

    connection_kwargs = {"db_path": db_path} if db_path else {}

    with get_connection(**connection_kwargs) as conn:
        for name, adapter in adapters:
            try:
                listings = adapter.fetch_listings()
            except Exception as exc:
                fehler.append(f"{name}: {exc}")
                continue

            for listing in listings:
                try:
                    listing.gefunden_am = listing.gefunden_am or datetime.now()
                    if upsert_listing(conn, listing):
                        neue_treffer += 1
                except Exception as exc:
                    fehler.append(f"Speichern von Listing {listing.external_id} ({listing.source}): {exc}")
                    continue

        # Re-Scoring läuft über ALLE Listings (nicht nur die aktiven), damit ein
        # zuvor wegen zu hoher Miete aussortiertes Listing bei einer späteren
        # Preissenkung wieder berücksichtigt wird, statt dauerhaft ausgeschlossen
        # zu bleiben.
        for row in get_all_listings(conn):
            try:
                row_dict = dict(row)
                row_dict["ausstattung"] = json.loads(row_dict["ausstattung"] or "[]")
                score, details, status = score_listing(row_dict, kriterien, config, heute=date.today())
                # Ein Hard-Gate-Ausschluss gewinnt immer. Greift das Gate nicht
                # mehr, wird ein zuvor "aussortiert"-es Listing auf "neu"
                # zurückgesetzt (es hat der Nutzer nie aktiv einen Status dafür
                # vergeben); ein Listing mit einem echten, vom Nutzer gesetzten
                # Status behält diesen, sofern es weiterhin nicht ausgeschlossen ist.
                neuer_status = (
                    "aussortiert"
                    if status == "aussortiert"
                    else ("neu" if row_dict["status"] == "aussortiert" else row_dict["status"])
                )
                conn.execute(
                    "UPDATE listings SET score = ?, score_details = ?, status = ? WHERE id = ?",
                    (score, json.dumps(details), neuer_status, row["id"]),
                )
            except Exception as exc:
                fehler.append(f"Scoring für Listing {row['id']} ({row['title']}): {exc}")
                continue

        alle_zeilen = [dict(r) for r in get_active_listings(conn)]

    dashboard_kwargs = {"output_path": dashboard_output} if dashboard_output else {}
    dashboard_path = build_dashboard(alle_zeilen, **dashboard_kwargs)

    print(f"Suchlauf abgeschlossen: {neue_treffer} neue Treffer.")
    if fehler:
        print("Fehler bei folgenden Quellen:")
        for eintrag in fehler:
            print(f"  - {eintrag}")
    print(f"Dashboard aktualisiert: {dashboard_path}")
    if alle_zeilen:
        print("\nTop-Treffer:")
        for row in alle_zeilen[:5]:
            score_anzeige = f"{row['score']:.0f}" if row["score"] is not None else "-"
            print(f"  [{score_anzeige}] {row['title']} ({row['stadtteil']}, {row['warmmiete']:.0f} € warm)")

    return {"neue_treffer": neue_treffer, "fehler": fehler, "dashboard_path": dashboard_path}


if __name__ == "__main__":
    run()
