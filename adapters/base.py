from abc import ABC, abstractmethod

import requests

from models import Listing


class SourceAdapter(ABC):
    # Obergrenze der Warmmiete für diesen Lauf. run() setzt sie vor dem Abruf.
    warm_max: float | None = None
    # Enthält jeder Lauf alle Angebote der Quelle? Nur dann ist ein fehlendes
    # Inserat ein Hinweis darauf, dass die Wohnung vergeben ist.
    liefert_bestand: bool = True
    # Setzt fetch_listings(), wenn einzelne Inserate wegen einer Störung fehlen.
    unvollstaendig: bool = False
    # Setzt fetch_listings(): Kennungen (external_id oder Link) von Inseraten, die
    # online sind, deren Angaben sich aber nicht auswerten lassen.
    unlesbar: set[str] | frozenset[str] = frozenset()

    @abstractmethod
    def fetch_listings(self) -> list[Listing]:
        ...


def ist_stoerung(exc: Exception) -> bool:
    """Netz- oder Serverproblem? Eine gelöschte Detailseite (404, 410) zählt nicht dazu."""
    antwort = getattr(exc, "response", None)
    return isinstance(exc, requests.RequestException) and (antwort is None or antwort.status_code not in (404, 410))
