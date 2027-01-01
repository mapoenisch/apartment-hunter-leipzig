"""Schreibtisch-App und Startskript. Browser und echtes Cockpit bleiben außen vor."""
import os
import shutil
import socket
import subprocess
import sys
from pathlib import Path

import pytest

PROJEKT = Path(__file__).resolve().parent.parent
pytestmark = pytest.mark.skipif(sys.platform != "darwin", reason="nur auf dem Mac")


def _skript(pfad: Path, text: str) -> None:
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(text, encoding="utf-8")
    pfad.chmod(0o755)


@pytest.fixture
def projekt(tmp_path):
    """Kopie der Startskripte in einem Ordner mit Leerzeichen und Umlaut."""
    ordner = tmp_path / "Mein Ordner für Tests"
    shutil.copytree(PROJEKT / "starter", ordner / "starter")
    return ordner


@pytest.fixture
def start(projekt, tmp_path):
    """Führt start_cockpit.sh mit freiem Port und einem Ersatz für `open` aus."""
    geoeffnet = tmp_path / "geoeffnet.txt"
    _skript(tmp_path / "bin" / "open", f'#!/bin/bash\necho "$1" >> "{geoeffnet}"\n')
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]

    def ausfuehren():
        ergebnis = subprocess.run(
            ["/bin/bash", str(projekt / "starter" / "start_cockpit.sh")], capture_output=True, text=True, timeout=30,
            env={**os.environ, "PATH": f"{tmp_path / 'bin'}:{os.environ['PATH']}", "APARTMENTHUNTER_PORT": str(port)})
        urls = geoeffnet.read_text().split() if geoeffnet.exists() else []
        return ergebnis, urls, port

    return ausfuehren


def _baue(projekt: Path, ziel: Path) -> subprocess.CompletedProcess:
    return subprocess.run(["/bin/bash", str(projekt / "starter" / "baue_app.sh")], capture_output=True, text=True,
                          timeout=60, env={**os.environ, "APP_ZIEL": str(ziel), "OHNE_ICON": "1"})


def test_app_enthaelt_projektpfad(projekt, tmp_path):
    ziel = tmp_path / "Test.app"
    ergebnis = _baue(projekt, ziel)
    assert ergebnis.returncode == 0, ergebnis.stderr
    quelle = subprocess.run(["osadecompile", str(ziel)], capture_output=True, text=True, check=True).stdout
    assert str(projekt) in quelle
    assert "choose folder" not in quelle
    assert "__PROJEKT__" not in quelle


def test_fehlgeschlagener_bau_laesst_alte_app_stehen(projekt, tmp_path):
    ziel = tmp_path / "Test.app"
    ziel.mkdir()
    (ziel / "alt.txt").write_text("alt")
    (projekt / "starter" / "ApartmentHunter.applescript").write_text("das ist kein (AppleScript")
    assert _baue(projekt, ziel).returncode != 0
    assert (ziel / "alt.txt").exists()


def test_start_ohne_umgebung_nennt_einrichtung(start):
    ergebnis, urls, _ = start()
    assert ergebnis.returncode == 1
    assert "starter/einrichten.sh" in ergebnis.stderr
    assert urls == []


def test_start_mit_abgestuerztem_cockpit_nennt_log(projekt, start):
    _skript(projekt / ".venv" / "bin" / "python", '#!/bin/bash\n[ "$1" = "-c" ] && exit 0\necho kaputt\nexit 1\n')
    ergebnis, urls, _ = start()
    assert ergebnis.returncode == 1
    assert "data/cockpit.log" in ergebnis.stderr
    assert urls == []
    assert "kaputt" in (projekt / "data" / "cockpit.log").read_text()


def test_start_oeffnet_browser(projekt, start):
    _skript(projekt / ".venv" / "bin" / "python", f'#!/bin/bash\nexec "{sys.executable}" "$@"\n')
    # Kleiner Ersatz-Server, der sich nach wenigen Sekunden selbst beendet.
    (projekt / "cockpit.py").write_text(
        "import os, threading\n"
        "from http.server import HTTPServer, SimpleHTTPRequestHandler\n"
        "threading.Timer(4, lambda: os._exit(0)).start()\n"
        "HTTPServer(('127.0.0.1', int(os.environ['APARTMENTHUNTER_PORT'])), SimpleHTTPRequestHandler).serve_forever()\n")
    ergebnis, urls, port = start()
    assert ergebnis.returncode == 0, ergebnis.stderr
    assert urls == [f"http://127.0.0.1:{port}"]
