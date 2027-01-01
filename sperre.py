"""Sperre, damit nie zwei Suchläufe gleichzeitig laufen (Cockpit, Automatik, Terminal).

macOS gibt die Sperre von selbst frei, sobald der Prozess endet, auch nach einem Absturz.
"""
import fcntl
from contextlib import contextmanager
from pathlib import Path

SPERRDATEI = Path(__file__).resolve().parent / "data" / "suchlauf.lock"


@contextmanager
def suchlauf_sperre():
    """Liefert True, wenn die Sperre frei war und jetzt gehalten wird, sonst False."""
    SPERRDATEI.parent.mkdir(parents=True, exist_ok=True)
    with open(SPERRDATEI, "w", encoding="utf-8") as datei:
        try:
            fcntl.flock(datei, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            yield False
            return
        yield True
