import re

# Quelle: "apartment_hunter Stadtteile+PLZ.md" (von die nutzende Person, 2026-09-23). Viele
# PLZ gehören zu mehreren Stadtteilen, daher Stadtteil -> PLZ-Liste.
STADTTEILE_PLZ: dict[str, tuple[str, ...]] = {
    # 1 Mitte
    "Zentrum": ("04109", "04107", "04103", "04105"),
    "Zentrum-Ost": ("04103", "04317"),
    "Zentrum-Südost": ("04103",),
    "Zentrum-Süd": ("04107",),
    "Zentrum-West": ("04109", "04105"),
    "Zentrum-Nordwest": ("04105",),
    "Zentrum-Nord": ("04105", "04109"),
    # 2 Nordost
    "Schönefeld-Abtnaundorf": ("04347",),
    "Schönefeld-Ost": ("04347",),
    "Mockau-Süd": ("04357",),
    "Mockau-Nord": ("04357",),
    "Thekla": ("04347", "04349"),
    "Plaußig-Portitz": ("04349",),
    # 3 Ost
    "Neustadt-Neuschönefeld": ("04315", "04317"),
    "Volkmarsdorf": ("04315",),
    "Anger-Crottendorf": ("04318", "04317"),
    "Sellerhausen-Stünz": ("04318", "04315", "04328"),
    "Paunsdorf": ("04328", "04329"),
    "Heiterblick": ("04329", "04347"),
    "Mölkau": ("04316",),
    "Engelsdorf": ("04319", "04329"),
    "Baalsdorf": ("04316", "04319"),
    "Althen-Kleinpösna": ("04319",),
    # 4 Südost
    "Reudnitz-Thonberg": ("04317", "04103"),
    "Stötteritz": ("04299",),
    "Probstheida": ("04289", "04299"),
    "Meusdorf": ("04289",),
    "Liebertwolkwitz": ("04288",),
    "Holzhausen": ("04288",),
    # 5 Süd
    "Südvorstadt": ("04275",),
    "Connewitz": ("04277", "04275"),
    "Marienbrunn": ("04277", "04299"),
    "Lößnig": ("04279",),
    "Dölitz-Dösen": ("04279",),
    # 6 Südwest
    "Schleußig": ("04229",),
    "Plagwitz": ("04229",),
    "Kleinzschocher": ("04229", "04207"),
    "Großzschocher": ("04207", "04229", "04249"),
    "Knautkleeberg-Knauthain": ("04249",),
    "Hartmannsdorf-Knautnaundorf": ("04249",),
    # 7 West
    "Schönau": ("04179", "04205", "04209"),
    "Grünau-Ost": ("04209",),
    "Grünau-Mitte": ("04209", "04205"),
    "Grünau-Siedlung": ("04205", "04207"),
    "Lausen-Grünau": ("04207", "04249"),
    "Grünau-Nord": ("04205", "04209"),
    "Miltitz": ("04205",),
    # 8 Alt-West
    "Lindenau": ("04177",),
    "Altlindenau": ("04177", "04179"),
    "Neulindenau": ("04179",),
    "Leutzsch": ("04179",),
    "Böhlitz-Ehrenberg": ("04178", "04179"),
    "Burghausen-Rückmarsdorf": ("04178",),
    # 9 Nordwest
    "Möckern": ("04157", "04159"),
    "Wahren": ("04159",),
    "Lützschena-Stahmeln": ("04159", "04158"),
    "Lindenthal": ("04158",),
    # 10 Nord
    "Gohlis-Süd": ("04155",),
    "Gohlis-Mitte": ("04157", "04103"),
    "Gohlis-Nord": ("04157",),
    "Eutritzsch": ("04129",),
    "Seehausen": ("04356", "04158"),
    "Wiederitzsch": ("04356", "04158"),
}

LEIPZIG_STADTTEILE: list[str] = list(STADTTEILE_PLZ)

# Die zehn Leipziger Stadtbezirke mit ihrem jeweils ersten Ortsteil in STADTTEILE_PLZ
# (Reihenfolge wie dort). Daraus entsteht die Gruppierung für die Ortsteil-Auswahl.
_BEZIRK_START = (
    ("Mitte", "Zentrum"), ("Nordost", "Schönefeld-Abtnaundorf"), ("Ost", "Neustadt-Neuschönefeld"),
    ("Südost", "Reudnitz-Thonberg"), ("Süd", "Südvorstadt"), ("Südwest", "Schleußig"),
    ("West", "Schönau"), ("Alt-West", "Lindenau"), ("Nordwest", "Möckern"), ("Nord", "Gohlis-Süd"),
)


def _bezirke() -> dict[str, list[str]]:
    starts = {ortsteil: bezirk for bezirk, ortsteil in _BEZIRK_START}
    gruppen: dict[str, list[str]] = {}
    aktuell = _BEZIRK_START[0][0]
    for name in LEIPZIG_STADTTEILE:
        aktuell = starts.get(name, aktuell)
        gruppen.setdefault(aktuell, []).append(name)
    return gruppen


STADTBEZIRKE: dict[str, list[str]] = _bezirke()


def finde_stadtteil(text: str) -> str:
    """Sucht den am besten passenden (längsten, also spezifischsten) bekannten
    Leipziger Stadtteil, der als Teilstring im übergebenen Text vorkommt
    (z.B. in einer Adresse oder Objektbeschreibung). Längere Namen zuerst
    prüfen, damit z.B. 'Zentrum-Ost' vor 'Zentrum' gefunden wird - nicht der
    erste Treffer in Listenreihenfolge gewinnt, sondern der längste Match.
    Match läuft an Wortgrenzen (\\b), damit z.B. "Zentrum" nicht fälschlich
    in "Zentrumsnahe" gefunden wird. Gibt "" zurück, wenn kein bekannter
    Stadtteil gefunden wird."""
    for name in sorted(LEIPZIG_STADTTEILE, key=len, reverse=True):
        if re.search(rf"\b{re.escape(name)}\b", text):
            return name
    return ""


def stadtteile_zur_plz(text: str) -> list[str]:
    match = re.search(r"\b(04\d{3})\b", text)
    if not match:
        return []
    return [name for name, plz_liste in STADTTEILE_PLZ.items() if match.group(1) in plz_liste]


def bestimme_stadtteil(adresse: str, beschreibung: str = "") -> str:
    """Reihenfolge: Stadtteilname in der Adresse, sonst die PLZ der Adresse.
    Ein Name aus der Beschreibung zählt nur, wenn er zur PLZ passt, weil
    Beschreibungen oft Nachbarviertel nennen. Gehört die PLZ zu mehreren
    Stadtteilen, entsteht ein Sammel-Label wie "Schönau/Grünau-Ost"; die
    Scoring-Engine bewertet es nur, wenn alle Teile gleich gewichtet sind."""
    name = finde_stadtteil(adresse)
    if name:
        return name
    aus_beschreibung = finde_stadtteil(beschreibung) if beschreibung else ""
    kandidaten = stadtteile_zur_plz(adresse)
    if not kandidaten:
        return aus_beschreibung
    if aus_beschreibung in kandidaten:
        return aus_beschreibung
    return "/".join(kandidaten)
