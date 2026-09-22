from abc import ABC, abstractmethod

from models import Listing


class SourceAdapter(ABC):
    @abstractmethod
    def fetch_listings(self) -> list[Listing]:
        ...
