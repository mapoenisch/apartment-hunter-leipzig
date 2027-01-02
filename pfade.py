"""Schutz für Dateizugriffe: ein Pfad aus einer Anfrage darf seinen Ordner nicht verlassen."""

from __future__ import annotations

import os
from pathlib import Path


def innerhalb(ordner: Path, rel: str) -> Path:
    """Löst `rel` unterhalb von `ordner` auf (auch `..` und Verknüpfungen).

    Bewusst mit os.path.realpath + startswith statt Path.is_relative_to:
    Dieses Muster erkennt die Code-Prüfung von GitHub (CodeQL) als Schutz.
    """
    wurzel = os.path.realpath(ordner)
    voll = os.path.realpath(os.path.join(wurzel, rel))
    if not voll.startswith(wurzel + os.sep):
        raise ValueError("Pfad nicht erlaubt")
    return Path(voll)
