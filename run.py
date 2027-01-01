import json
import socket
import sys
import time
import traceback
from datetime import date, datetime
from pathlib import Path

import yaml

import benachrichtigung
import profil
import sperre
import suche

from adapters.bgl import BglAdapter
from adapters.immowelt import ImmoweltAdapter
from adapters.kleinanzeigen_mail import KleinanzeigenMailAdapter
from adapters.lwb import LwbAdapter
from adapters.vlw_eg import VlwEgAdapter
from dashboard.generator import build_dashboard
from storage.db import get_active_listings, get_all_listings, get_connection, gleiche_bestand_ab, upsert_listing

PROJEKT_ROOT = Path(__file__).resolve().parent
SCORING_DIR = PROJEKT_ROOT / "wohnung-scoring-engine"
# Setzt das Cockpit beim Abbrechen. Der Lauf liest die Marke zwischen den
# Schritten und beendet sich sauber, damit die Transaktion committet wird.
STOP_DATEI = PROJEKT_ROOT / "data" / "suchlauf_abbrechen"
sys.path.insert(0, str(SCORING_DIR))
from scoring_engine import score_listing  # noqa: E402

STANDARD_ADAPTER = [
    ("vlw_eg", VlwEgAdapter()),
    ("bgl", BglAdapter()),
    ("lwb", LwbAdapter()),
    ("immowelt", ImmoweltAdapter()),
    ("kleinanzeigen", KleinanzeigenMailAdapter()),
]


# Diese Stände setzt nur die suchende Person. Kein Suchlauf darf sie ändern.
GESCHUETZT = {"beworben", "besichtigung", "zugesagt", "abgesagt"}


def bestimme_status(alt: str, quelle: str | None, ausschlussgrund: str | None) -> tuple[str, str | None]:
    """Neuer Status und neue Statusquelle nach einem Suchlauf.

    Von Hand gesetzte Stände bleiben immer stehen. Automatisch wechseln nur
    „neu“ und ein automatisches „aussortiert“.
    """
    if alt in GESCHUETZT or quelle == "manuell":
        return alt, "manuell"
    return ("aussortiert", "auto") if ausschlussgrund else ("neu", None)


def _lade_yaml(name: str) -> dict:
    pfad = SCORING_DIR / name
    lokal = PROJEKT_ROOT / "config" / "local_kriterien.yaml"
    if name == "kriterien.yaml" and lokal.exists():
        pfad = lokal
    with open(pfad, encoding="utf-8") as f:
        return yaml.safe_load(f)


def _speichere_laufinfo(neue_treffer: int, fehler: list[str], hinweise: list[str], abgebrochen: bool = False) -> None:
    info = {"zeit": datetime.now().isoformat(timespec="seconds"), "neue_treffer": neue_treffer,
            "fehler": fehler, "hinweise": hinweise, "abgebrochen": abgebrochen}
    pfad = PROJEKT_ROOT / "data" / "letzter_lauf.json"
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")


def run(
    adapters: list[tuple[str, object]] | None = None,
    db_path: Path | None = None,
    dashboard_output: Path | None = None,
    einstellungen: dict | None = None,
) -> dict:
    # Echte Läufe (ohne übergebene Adapter) nutzen die im Cockpit gespeicherten
    # Sucheinstellungen; Tests mit eigenen Adaptern die neutralen Standardwerte.
    if einstellungen is None:
        einstellungen = suche.lade() if adapters is None else suche.STANDARD
    if adapters is None:
        adapters = [(n, a) for n, a in STANDARD_ADAPTER if einstellungen["quellen"].get(n, True)]
    kriterien = _lade_yaml("kriterien.yaml")
    if einstellungen.get("warm_max") is not None:
        kriterien["mietobergrenze_warm"] = einstellungen["warm_max"]
    # Das gespeicherte Profil entscheidet über den WBS-Bonus, nicht der
    # YAML-Standard – sonst bliebe „WBS vorhanden“ im Profil wirkungslos.
    wbs_profil = profil.lade_profil().get("wbs_vorhanden")
    if wbs_profil in ("ja", "nein"):
        kriterien["hat_wbs"] = wbs_profil == "ja"
    config = _lade_yaml("scoring_config.yaml")

    neue_treffer = 0
    neue_ids: set[tuple[str, str]] = set()
    gescheiterte_quellen = 0
    fehler: list[str] = []
    hinweise: list[str] = []
    abgebrochen = False

    connection_kwargs = {"db_path": db_path} if db_path else {}
    STOP_DATEI.unlink(missing_ok=True)

    with get_connection(**connection_kwargs) as conn:
        for name, adapter in adapters:
            if STOP_DATEI.exists():
                abgebrochen = True
                break
            try:
                adapter.warm_max = kriterien.get("mietobergrenze_warm")
                listings = adapter.fetch_listings()
                if not listings and (adapter.unvollstaendig or adapter.unlesbar):
                    raise RuntimeError("Inserate gefunden, aber keines lesbar")
            except Exception as exc:
                fehler.append(f"{name}: {exc}")
                gescheiterte_quellen += 1
                continue

            for listing in listings:
                if STOP_DATEI.exists():
                    abgebrochen = True
                    break
                try:
                    listing.gefunden_am = listing.gefunden_am or datetime.now()
                    if upsert_listing(conn, listing):
                        neue_treffer += 1
                        neue_ids.add((listing.source, listing.external_id))
                except Exception as exc:
                    fehler.append(f"Speichern von Listing {listing.external_id} ({listing.source}): {exc}")
                    continue
            # Zwischenstand je Quelle sichern: selbst wenn der Prozess hart
            # beendet wird, bleiben die bereits gefundenen Wohnungen erhalten.
            conn.commit()
            if abgebrochen:
                break
            if not adapter.liefert_bestand:
                continue
            if not listings:
                hinweise.append(f"{name}: keine Inserate geliefert, Bestand nicht abgeglichen")
            elif adapter.unvollstaendig:
                hinweise.append(f"{name}: nicht alle Inserate lesbar, Bestand nicht abgeglichen")
            else:
                gesehen = {listing.external_id for listing in listings} | adapter.unlesbar
                gleiche_bestand_ab(conn, name, gesehen, adapter.warm_max)
                conn.commit()

        # Re-Scoring läuft über ALLE Listings (nicht nur die aktiven), damit ein
        # zuvor wegen zu hoher Miete aussortiertes Listing bei einer späteren
        # Preissenkung wieder berücksichtigt wird, statt dauerhaft ausgeschlossen
        # zu bleiben. Nach einem Abbruch entfällt es: der Zwischenstand genügt.
        rescoring = [] if abgebrochen else get_all_listings(conn)
        for row in rescoring:
            try:
                row_dict = dict(row)
                row_dict["ausstattung"] = json.loads(row_dict["ausstattung"] or "[]")
                score, details, scoring_status = score_listing(row_dict, kriterien, config, heute=date.today())
                if scoring_status == "aussortiert":
                    grund = details["ausschlussgrund"]
                else:
                    filtergrund = suche.ausschlussgrund(row_dict, einstellungen)
                    grund = f"Sucheinstellung: {filtergrund}" if filtergrund else None
                neuer_status, status_quelle = bestimme_status(row_dict["status"], row_dict.get("status_quelle"), grund)
                if neuer_status != "aussortiert" and grund:
                    # Geschützte Wohnung passt nicht mehr: letzte Bewertung behalten, nur darauf hinweisen.
                    alt = json.loads(row_dict["score_details"] or "{}")
                    alt.pop("ausschlussgrund", None)
                    score, details = row_dict["score"], {**alt, "hinweis": grund}
                elif grund:
                    details = {**details, "ausschlussgrund": grund}
                elif neuer_status == "aussortiert":
                    details = {**details, "ausschlussgrund": "Manuell aussortiert"}
                conn.execute(
                    "UPDATE listings SET score = ?, score_details = ?, status = ?, status_quelle = ? WHERE id = ?",
                    (score, json.dumps(details), neuer_status, status_quelle, row["id"]),
                )
            except Exception as exc:
                fehler.append(f"Scoring für Listing {row['id']} ({row['title']}): {exc}")
                continue

        alle_zeilen = [dict(r) for r in get_active_listings(conn)]
    neue_passende = sum((z["source"], z["external_id"]) in neue_ids for z in alle_zeilen)

    dashboard_kwargs = {"output_path": dashboard_output} if dashboard_output else {}
    dashboard_path = build_dashboard(alle_zeilen, **dashboard_kwargs)
    if db_path is None:
        _speichere_laufinfo(neue_treffer, fehler, hinweise, abgebrochen)

    if abgebrochen:
        print("Suchlauf abgebrochen – bereits gefundene Wohnungen wurden gespeichert.")
    else:
        print(f"Suchlauf abgeschlossen: {neue_treffer} neue Treffer.")
    if fehler:
        print("Fehler bei folgenden Quellen:")
        for eintrag in fehler:
            print(f"  - {eintrag}")
    for eintrag in hinweise:
        print(f"Hinweis: {eintrag}")
    print(f"Dashboard aktualisiert: {dashboard_path}")
    if alle_zeilen:
        print("\nTop-Treffer:")
        for row in alle_zeilen[:5]:
            score_anzeige = f"{row['score']:.0f}" if row["score"] is not None else "-"
            miete = f"{row['warmmiete']:.0f} € warm" if row["warmmiete"] is not None else "Miete unbekannt"
            print(f"  [{score_anzeige}] {row['title']} ({row['stadtteil']}, {miete})")

    STOP_DATEI.unlink(missing_ok=True)
    return {"neue_treffer": neue_treffer, "neue_passende": neue_passende, "fehler": fehler, "hinweise": hinweise,
            "alle_gescheitert": bool(adapters) and gescheiterte_quellen == len(adapters),
            "dashboard_path": dashboard_path}


def _warte_auf_netz() -> None:
    """Nach dem Aufwachen ist das WLAN oft noch nicht verbunden. Gibt nach rund zwei Minuten auf."""
    for _ in range(24):
        try:
            with socket.create_connection(("www.bgl.de", 443), timeout=5):
                return
        except OSError:
            time.sleep(5)


def main(argumente: list[str]) -> int:
    automatisch = "--automatisch" in argumente
    with sperre.suchlauf_sperre() as frei:
        if not frei:
            print("Ein Suchlauf läuft bereits.")
            return 0
        if not automatisch:
            run()
            return 0
        print(f"\nAutomatischer Suchlauf am {datetime.now():%d.%m.%Y um %H:%M} Uhr")
        _warte_auf_netz()
        try:
            ergebnis = run()
        except Exception:
            traceback.print_exc()
            benachrichtigung.melde("ApartmentHunter", "Suche fehlgeschlagen, bitte Cockpit öffnen")
            return 1
        anzahl = ergebnis["neue_passende"]
        if ergebnis["alle_gescheitert"]:
            benachrichtigung.melde("ApartmentHunter", "Suche fehlgeschlagen, bitte Cockpit öffnen")
        elif anzahl:
            benachrichtigung.melde("ApartmentHunter", f"{anzahl} neue passende Wohnung{'' if anzahl == 1 else 'en'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
