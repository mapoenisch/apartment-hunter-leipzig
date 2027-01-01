from abc import ABC, abstractmethod

from models import Listing


class SourceAdapter(ABC):
    # Obergrenze der Warmmiete für diesen Lauf. run() setzt sie vor dem Abruf.
    warm_max: float | None = None

    @abstractmethod
    def fetch_listings(self) -> list[Listing]:
        ...
