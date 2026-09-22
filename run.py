import json
import sys
from datetime import date, datetime
from pathlib import Path

import yaml

from adapters.vlw_eg import VlwEgAdapter
from dashboard.generator import build_dashboard
from storage.db import get_active_listings, get_connection, upsert_listing

PROJEKT_ROOT = Path(__file__).resolve().parent
SCORING_DIR = PROJEKT_ROOT / "wohnung-scoring-engine"
sys.path.insert(0, str(SCORING_DIR))
from scoring_engine import score_listing  # noqa: E402

STANDARD_ADAPTER = [("vlw_eg", VlwEgAdapter())]


def _lade_yaml(name: str) -> dict:
    with open(SCORING_DIR / name, encoding="utf-8") as f:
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
                listing.gefunden_am = listing.gefunden_am or datetime.now()
                if upsert_listing(conn, listing):
                    neue_treffer += 1

        for row in get_active_listings(conn):
            try:
                row_dict = dict(row)
                row_dict["ausstattung"] = json.loads(row_dict["ausstattung"] or "[]")
                score, details, status = score_listing(row_dict, kriterien, config, heute=date.today())
                neuer_status = status if status == "aussortiert" else row_dict["status"]
                conn.execute(
                    "UPDATE listings SET score = ?, score_details = ?, status = ? WHERE id = ?",
                    (score, json.dumps(details), neuer_status, row["id"]),
                )
            except Exception as exc:
                fehler.append(f"Scoring für Listing {row['id']} ({row['title']}): {exc}")
                continue

        alle_zeilen = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM listings WHERE status != 'aussortiert' ORDER BY score DESC"
            ).fetchall()
        ]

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
            print(f"  [{score_anzeige}] {row['title']} ({row['stadtteil']}, {row['kaltmiete']:.0f} €)")

    return {"neue_treffer": neue_treffer, "fehler": fehler, "dashboard_path": dashboard_path}


if __name__ == "__main__":
    run()
