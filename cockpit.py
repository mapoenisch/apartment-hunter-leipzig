#!/usr/bin/env python3
"""
ApartmentHunter Cockpit – lokale Weboberfläche für die Wohnungssuche.

Seiten: Dashboard, Wohnungen finden (Suchlauf + Sucheinstellungen),
Suchergebnisse, Follow-up (Termine, Kalender „Wohnungssuche“, Import),
Verlauf (Gmail- und Ordner-Scan der letzten Tage, Historie je Wohnung),
Profil & Unterlagen (inkl. Bewerbungsmappe).

Start:  venv/bin/python cockpit.py      (oder Desktop-App „ApartmentHunter“)
Dann:   http://127.0.0.1:8766

Nur Standardbibliothek. Der Server lauscht ausschließlich auf 127.0.0.1 und
nimmt schreibende Aufrufe nur mit dem Header "X-ApartmentHunter: 1" an
(Schutz gegen Fremd-Webseiten).
"""

from __future__ import annotations

import base64
import json
import os
import plistlib
import shlex
import subprocess
import sys
import threading
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import followup
import historie
import profil
import sperre
import suche
from dashboard.generator import build_dashboard
from pfade import innerhalb
from storage.db import (NEU_ABER_OFFLINE, OFFLINE_AB_LAEUFEN, get_active_listings, get_connection, get_listing_by_id,
                        set_listing_status)

BASIS = Path(__file__).resolve().parent
APP_DIR = BASIS / "app"
LAUF_LOG = BASIS / "data" / "letzter_lauf.log"
LAUF_INFO = BASIS / "data" / "letzter_lauf.json"
# Kooperative Abbruch-Marke: run.py liest sie zwischen den Schritten und speichert den Zwischenstand.
LAUF_STOP = BASIS / "data" / "suchlauf_abbrechen"
# Zeitplan der täglichen Suche, verwaltet von starter/automatik.sh.
LAUNCH_ORDNER = Path.home() / "Library" / "LaunchAgents"
PORT = int(os.environ.get("APARTMENTHUNTER_PORT", "8766"))
# Bevorzugt .venv, dann venv; ohne beides läuft der Suchlauf mit dem Python des Cockpits.
PYTHON = next((BASIS / d / "bin" / "python" for d in (".venv", "venv") if (BASIS / d / "bin" / "python").exists()),
              BASIS / ".venv" / "bin" / "python")

STATUSWERTE = ["neu", "beworben", "besichtigung", "zugesagt", "abgesagt", "aussortiert"]
TYPEN = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".js": "application/javascript; charset=utf-8", ".svg": "image/svg+xml", ".png": "image/png",
         ".woff2": "font/woff2"}

_lauf = {"prozess": None, "start": None}
_lauf_lock = threading.Lock()


# ------------------------------------------------------------
# Suchlauf
# ------------------------------------------------------------

def lauf_status() -> dict:
    with _lauf_lock:
        proc = _lauf["prozess"]
        laeuft = proc is not None and proc.poll() is None
        code = None if proc is None or laeuft else proc.returncode
    info = json.loads(LAUF_INFO.read_text(encoding="utf-8")) if LAUF_INFO.exists() else None
    if info is None and LAUF_LOG.exists():  # Läufe vor dem Cockpit: Zeit aus dem Log
        zeit = datetime.fromtimestamp(LAUF_LOG.stat().st_mtime).isoformat(timespec="seconds")
        info = {"zeit": zeit, "neue_treffer": None, "fehler": []}
    log = LAUF_LOG.read_text(encoding="utf-8", errors="replace")[-4000:] if LAUF_LOG.exists() else ""
    return {"laeuft": laeuft, "gestartet": _lauf["start"], "exitcode": code, "letzter": info, "log": log}


def starte_suchlauf() -> dict:
    with _lauf_lock:
        if _lauf["prozess"] is not None and _lauf["prozess"].poll() is None:
            return {"ok": False, "fehler": "Ein Suchlauf läuft bereits"}
        # Nur prüfen und wieder freigeben: Die Sperre selbst hält gleich run.py.
        with sperre.suchlauf_sperre() as frei:
            pass
        if not frei:  # z. B. die tägliche Suche
            return {"ok": False, "fehler": "Ein Suchlauf läuft bereits"}
        LAUF_LOG.parent.mkdir(parents=True, exist_ok=True)
        LAUF_STOP.unlink(missing_ok=True)  # Marke eines früheren Abbruchs aufräumen
        log = open(LAUF_LOG, "w", encoding="utf-8")  # noqa: SIM115 – bleibt für den Prozess offen
        python = str(PYTHON) if PYTHON.exists() else sys.executable
        _lauf["prozess"] = subprocess.Popen(
            [python, "run.py"], cwd=BASIS, stdout=log, stderr=subprocess.STDOUT,
            env={**os.environ, "LANG": "de_DE.UTF-8", "PYTHONUNBUFFERED": "1"})
        _lauf["start"] = datetime.now().isoformat(timespec="seconds")
    return {"ok": True}


def automatik_status() -> dict:
    """Uhrzeit der täglichen Suche oder None, wenn sie aus ist oder auf einen alten Projektordner zeigt."""
    uhrzeit = None
    try:
        plan = plistlib.loads((LAUNCH_ORDNER / "de.apartmenthunter.suche.plist").read_bytes())
        if str(BASIS / "run.py") in plan["ProgramArguments"]:
            zeit = plan["StartCalendarInterval"]
            uhrzeit = f"{zeit['Hour']:02d}:{zeit['Minute']:02d}"
    except (OSError, KeyError, plistlib.InvalidFileException):
        pass
    return {"uhrzeit": uhrzeit, "befehl": f"{shlex.quote(str(BASIS / 'starter' / 'automatik.sh'))} an"}


def stoppe_suchlauf() -> dict:
    with _lauf_lock:
        proc = _lauf["prozess"]
        if proc is None or proc.poll() is not None:
            return {"ok": False, "fehler": "Es läuft gerade kein Suchlauf"}
        # Zuerst kooperativ: run.py beendet sich nach dem aktuellen Schritt und
        # committet den Zwischenstand, statt eine offene Transaktion zu verlieren.
        LAUF_STOP.parent.mkdir(parents=True, exist_ok=True)
        LAUF_STOP.touch()
    try:
        proc.wait(timeout=8)
    except subprocess.TimeoutExpired:
        # Letzter Ausweg, falls run.py z. B. in einem Netzaufruf hängt: fertige
        # Quellen sind bereits committet, nur die laufende geht verloren.
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
    return {"ok": True}


# Höchstpunkte je Score-Baustein (wie wohnung-scoring-engine/scoring_config.yaml), damit das
# Cockpit den Score erklären kann. Wird aus der YAML gelesen, wenn PyYAML verfügbar ist.
SCORE_MAX_STANDARD = {"groesse_zimmer": 20, "ausstattung": 10, "genossenschaftsanteil": 10,
                      "privater_vermieter_bonus": 5, "wbs_bonus": 8, "inserat_frische": 15, "nebenkosten": 12}


def score_max() -> dict:
    try:
        import yaml
        with open(BASIS / "wohnung-scoring-engine" / "scoring_config.yaml", encoding="utf-8") as f:
            return {k: float(v) for k, v in (yaml.safe_load(f).get("max_points") or {}).items()}
    except Exception:  # noqa: BLE001 – ohne PyYAML oder bei kaputter YAML die Standardwerte
        return dict(SCORE_MAX_STANDARD)


# ------------------------------------------------------------
# Daten
# ------------------------------------------------------------

def _listing_dict(row) -> dict:
    d = dict(row)
    try:
        d["score_details"] = json.loads(d.get("score_details") or "{}")
    except json.JSONDecodeError:
        d["score_details"] = {}
    try:
        d["ausstattung"] = json.loads(d.get("ausstattung") or "[]")
    except json.JSONDecodeError:
        d["ausstattung"] = []
    d["nicht_mehr_online"] = d["fehlt_laeufe"] >= OFFLINE_AB_LAEUFEN
    return d


def listings_api() -> dict:
    p = profil.lade_profil()
    with get_connection() as conn:
        zeilen = conn.execute("SELECT * FROM listings ORDER BY score DESC").fetchall()
    return {"listings": [_listing_dict(z) for z in zeilen], "statuswerte": STATUSWERTE, "score_max": score_max(),
            "profil": {k: p[k] for k in ("kdu_warm", "mietuebernahme")}}


def _dashboard_neu_bauen(conn) -> None:
    build_dashboard([dict(r) for r in get_active_listings(conn)])


def status_setzen(daten: dict) -> dict:
    status = daten.get("status")
    if status not in STATUSWERTE:
        raise ValueError("Unbekannter Status")
    # Optional: Quelle des Status (manuell/auto). „Rückgängig“ stellt damit auch
    # die ursprüngliche Herkunft wieder her, statt einen automatischen Ausschluss
    # dauerhaft in einen manuellen zu verwandeln.
    quelle = daten.get("quelle", "manuell")
    if quelle not in ("manuell", "auto", None):
        raise ValueError("Unbekannte Statusquelle")
    with get_connection() as conn:
        row = get_listing_by_id(conn, int(daten["id"]))
        if row is None:
            raise ValueError("Wohnung nicht gefunden")
        vorher = {"status": row["status"], "status_quelle": row["status_quelle"]}
        set_listing_status(conn, row["id"], status, quelle)
        _dashboard_neu_bauen(conn)
    return {"ok": True, "vorher": vorher}


def mail_oeffnen(daten: dict) -> dict:
    with get_connection() as conn:
        row = get_listing_by_id(conn, int(daten["id"]))
        if row is None:
            raise ValueError("Wohnung nicht gefunden")
        ergebnis = profil.oeffne_mail(dict(row), (daten.get("empfaenger") or "").strip(),
                                      jobcenter_hinweis=bool(daten.get("jobcenter_hinweis")))
        if daten.get("als_beworben") and row["status"] == "neu":
            set_listing_status(conn, row["id"], "beworben")
            _dashboard_neu_bauen(conn)
    return ergebnis


def uebersicht_api() -> dict:
    jetzt = datetime.now().isoformat(timespec="minutes")
    with get_connection() as conn:
        zaehler = {s: 0 for s in STATUSWERTE}
        for row in conn.execute("SELECT status, COUNT(*) AS n FROM listings GROUP BY status"):
            zaehler[row["status"]] = row["n"]
        # Neue Wohnungen, die es nicht mehr gibt, sollen nicht auf eine Anfrage warten.
        offline = conn.execute(f"SELECT COUNT(*) FROM listings WHERE {NEU_ABER_OFFLINE}").fetchone()[0]
        zaehler["neu"] -= offline
        termine = followup.termine(conn)
        top = [_listing_dict(r) for r in conn.execute(
            f"SELECT * FROM listings WHERE status = 'neu' AND NOT {NEU_ABER_OFFLINE} ORDER BY score DESC LIMIT 5")]
    kommend = [t for t in termine if followup.ist_kommend(t, jetzt)]
    kalender = followup.kalender_kopie()
    kal_kommend = [e for e in kalender["events"] if e["start"] >= jetzt]
    return {
        "profil": {"vorname": profil.lade_profil()["vorname"]},
        "lauf": lauf_status(),
        "automatik": automatik_status(),
        "status": zaehler,
        "nicht_mehr_online": offline,
        "anfragen": sum(zaehler[s] for s in ("beworben", "besichtigung", "zugesagt", "abgesagt")),
        "termine_kommend": kommend[:6],
        "besichtigungen_kommend": len([t for t in kommend if t["art"] == "besichtigung"]),
        "kalender_kommend": kal_kommend[:6],
        "top": top,
    }


def followup_api() -> dict:
    with get_connection() as conn:
        termine = followup.termine(conn)
        wohnungen = [{"id": r["id"], "title": r["title"], "address": r["address"]} for r in conn.execute(
            "SELECT id, title, address FROM listings WHERE status != 'aussortiert' ORDER BY id DESC")]
    return {"termine": termine, "kalender": followup.kalender_kopie(), "wohnungen": wohnungen,
            "arten": list(followup.ARTEN)}


def historie_api() -> dict:
    with get_connection() as conn:
        daten = historie.vorgaenge(conn)
    return {**daten, "scan": historie.scan_status()}


def _bytes_aus(daten: dict) -> bytes:
    inhalt = daten.get("inhalt") or ""
    if "," in inhalt[:100]:
        inhalt = inhalt.split(",", 1)[1]
    return base64.b64decode(inhalt)


def oeffne_datei(rel: str) -> dict:
    pfad = profil.sicherer_pfad(rel)
    subprocess.run(["open", str(pfad)], check=True, capture_output=True, timeout=30)
    return {"ok": True}


# ------------------------------------------------------------
# HTTP
# ------------------------------------------------------------

class Handler(BaseHTTPRequestHandler):
    server_version = "ApartmentHunter/1.0"

    def log_message(self, fmt, *args):
        if "/api/" in (args[0] if args else ""):
            return
        sys.stderr.write("[cockpit] " + fmt % args + "\n")

    def _host_ok(self) -> bool:
        return (self.headers.get("Host") or "").split(":")[0] in ("127.0.0.1", "localhost")

    def _json(self, daten, code: int = 200):
        body = json.dumps(daten, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _datei(self, pfad: Path):
        if not pfad.is_file():
            return self._json({"fehler": "Nicht gefunden"}, 404)
        body = pfad.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", TYPEN.get(pfad.suffix, "application/octet-stream"))
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if not self._host_ok():
            return self._json({"fehler": "Host nicht erlaubt"}, 403)
        pfad = urlparse(self.path).path
        try:
            if pfad == "/api/status":
                return self._json(lauf_status())
            if pfad == "/api/uebersicht":
                return self._json(uebersicht_api())
            if pfad == "/api/listings":
                return self._json(listings_api())
            if pfad == "/api/suche":
                return self._json({"einstellungen": suche.lade(), "quellen": suche.QUELLEN,
                                   "ortsteile": suche.LEIPZIG_STADTTEILE, "bezirke": suche.STADTBEZIRKE})
            if pfad == "/api/followup":
                return self._json(followup_api())
            if pfad == "/api/historie":
                return self._json(historie_api())
            if pfad == "/api/profil":
                return self._json({"profil": profil.lade_profil(), **profil.unterlagen(),
                                   "mappen": sorted((str(p.relative_to(BASIS)) for p in profil.MAPPEN_DIR.glob("*.pdf")),
                                                    reverse=True) if profil.MAPPEN_DIR.exists() else []})
        except Exception as e:  # noqa: BLE001
            return self._json({"fehler": str(e)}, 500)
        if pfad in ("/", ""):
            pfad = "/index.html"
        try:
            ziel = innerhalb(APP_DIR, pfad.lstrip("/"))
        except ValueError:
            return self._json({"fehler": "Nicht erlaubt"}, 403)
        self._datei(ziel)

    def do_POST(self):
        if not self._host_ok() or self.headers.get("X-ApartmentHunter") != "1":
            return self._json({"fehler": "Nicht erlaubt"}, 403)
        laenge = int(self.headers.get("Content-Length") or 0)
        if laenge > 60 * 1024 * 1024:
            return self._json({"fehler": "Datei zu groß (max. 40 MB)"}, 413)
        try:
            daten = json.loads(self.rfile.read(laenge) or b"{}")
        except json.JSONDecodeError:
            return self._json({"fehler": "Ungültiges JSON"}, 400)
        pfad = urlparse(self.path).path
        try:
            if pfad == "/api/suchlauf":
                return self._json(starte_suchlauf())
            if pfad == "/api/suchlauf/abbrechen":
                return self._json(stoppe_suchlauf())
            if pfad == "/api/suche":
                return self._json({"ok": True, "einstellungen": suche.speichere(daten)})
            if pfad == "/api/status":
                return self._json(status_setzen(daten))
            if pfad == "/api/mail":
                return self._json(mail_oeffnen(daten))
            if pfad == "/api/kalender/aktualisieren":
                return self._json(followup.kalender_aktualisieren())
            if pfad == "/api/import":
                with get_connection() as conn:
                    return self._json(followup.importiere(conn, daten.get("name", ""), _bytes_aus(daten)))
            if pfad == "/api/termin":
                with get_connection() as conn:
                    ergebnis = followup.termin_anlegen(conn, daten)
                    _dashboard_neu_bauen(conn)
                try:
                    followup.kalender_aktualisieren()
                except Exception:  # noqa: BLE001 – Kopie ist nur eine Ansicht
                    pass
                return self._json(ergebnis)
            if pfad == "/api/termin/aendern":
                with get_connection() as conn:
                    return self._json(followup.termin_aendern(conn, daten))
            if pfad == "/api/historie/scan":
                return self._json(historie.starte_scan(max(1, min(int(daten.get("tage") or 7), 90))))
            if pfad == "/api/profil":
                return self._json(profil.speichere_profil(daten))
            if pfad == "/api/unterlagen/upload":
                return self._json(profil.lade_hoch(daten.get("kategorie", ""), daten.get("name", ""),
                                                   _bytes_aus(daten)))
            if pfad == "/api/unterlagen/loeschen":
                return self._json(profil.loesche(daten.get("pfad", "")))
            if pfad == "/api/mappe":
                ergebnis = profil.baue_mappe(daten)
                oeffne_datei(ergebnis["pfad"])
                return self._json(ergebnis)
            if pfad == "/api/oeffnen":
                return self._json(oeffne_datei(daten.get("pfad", "")))
            self._json({"fehler": "Nicht gefunden"}, 404)
        except Exception as e:  # noqa: BLE001
            self._json({"fehler": str(e)}, 400)


def main():
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    url = f"http://127.0.0.1:{PORT}"
    print(f"ApartmentHunter Cockpit läuft auf {url}  (Strg+C beendet)")
    if "--kein-browser" not in sys.argv:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nBeendet.")


if __name__ == "__main__":
    main()
