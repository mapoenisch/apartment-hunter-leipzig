import argparse
import sys
from datetime import datetime
from pathlib import Path

from calendar_integration import create_event
from dashboard.generator import build_dashboard
from storage.db import get_active_listings, get_connection, get_listing_by_id, set_listing_status

ALLOWED_STATUS = {"beworben", "besichtigung", "abgesagt", "zugesagt"}
TERMIN_FORMAT = "%d.%m.%Y %H:%M"


def track_listing(
    listing_id: int,
    status: str,
    termin: datetime | None = None,
    db_path: Path | None = None,
    calendar_creator=create_event,
    dashboard_output: Path | None = None,
) -> dict:
    if status not in ALLOWED_STATUS:
        return {
            "ok": False,
            "fehler": f"Unbekannter Status '{status}'. Erlaubt: {', '.join(sorted(ALLOWED_STATUS))}",
        }

    if termin is not None and status != "besichtigung":
        return {
            "ok": False,
            "fehler": "--termin ist nur zusammen mit Status 'besichtigung' erlaubt.",
        }

    connection_kwargs = {"db_path": db_path} if db_path else {}
    with get_connection(**connection_kwargs) as conn:
        listing = get_listing_by_id(conn, listing_id)
        if listing is None:
            return {"ok": False, "fehler": f"Kein Listing mit id={listing_id} gefunden."}

        calendar_event_created = False
        if status == "besichtigung" and termin is not None:
            try:
                calendar_creator(
                    title=f"Besichtigung: {listing['title']}",
                    start=termin,
                    location=listing["address"] or "",
                    notes=listing["link"] or "",
                )
            except Exception as exc:
                return {
                    "ok": False,
                    "fehler": f"Kalendertermin konnte nicht angelegt werden, Status wurde nicht geändert: {exc}",
                }
            calendar_event_created = True

        set_listing_status(conn, listing_id, status)
        listing_title = listing["title"]
        aktive_zeilen = [dict(r) for r in get_active_listings(conn)]

    dashboard_kwargs = {"output_path": dashboard_output} if dashboard_output else {}
    build_dashboard(aktive_zeilen, **dashboard_kwargs)

    return {
        "ok": True,
        "listing_title": listing_title,
        "calendar_event_created": calendar_event_created,
    }


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Setzt den Bewerbungsstatus eines Wohnungs-Inserats und legt bei Bedarf einen Besichtigungstermin im Apple Calendar an."
    )
    parser.add_argument("listing_id", type=int)
    parser.add_argument("status", choices=sorted(ALLOWED_STATUS))
    parser.add_argument("--termin", help='Besichtigungstermin im Format "DD.MM.YYYY HH:MM"')
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)

    termin = None
    if args.termin:
        try:
            termin = datetime.strptime(args.termin, TERMIN_FORMAT)
        except ValueError:
            print('Fehler: --termin muss im Format "DD.MM.YYYY HH:MM" angegeben werden.')
            return 1

    ergebnis = track_listing(args.listing_id, args.status, termin=termin)

    if not ergebnis["ok"]:
        print(f"Fehler: {ergebnis['fehler']}")
        return 1

    print(f"Status von Listing {args.listing_id} (\"{ergebnis['listing_title']}\") auf '{args.status}' gesetzt.")
    if ergebnis["calendar_event_created"]:
        print("Termin im Apple Calendar (iCloud) angelegt.")
    print("Dashboard aktualisiert.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
