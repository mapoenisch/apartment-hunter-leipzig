from dataclasses import dataclass, field
from datetime import date, datetime


@dataclass
class Listing:
    source: str
    external_id: str
    title: str
    address: str
    stadtteil: str
    kaltmiete: float
    link: str
    vermietertyp: str  # "privat" | "gesellschaft" | "genossenschaft"
    nebenkosten: float | None = None
    warmmiete: float | None = None
    kaution: float | None = None
    groesse_m2: float | None = None
    zimmer: float | None = None
    ausstattung: list[str] = field(default_factory=list)
    genossenschaftsanteil_eur: float | None = None
    wbs_pflicht: bool = False
    erstinserat_datum: date | None = None
    verfuegbar_ab: date | None = None
    kontakt_email: str | None = None
    gefunden_am: datetime | None = None
    status: str = "neu"
    score: float | None = None
    score_details: dict | None = None
