import re

LEIPZIG_STADTTEILE: list[str] = [
    "Zentrum", "Zentrum-Ost", "Zentrum-Südost", "Zentrum-Süd", "Zentrum-West",
    "Zentrum-Nordwest", "Zentrum-Nord",
    "Schönefeld-Abtnaundorf", "Schönefeld-Ost", "Mockau-Süd", "Mockau-Nord",
    "Thekla", "Plaußig-Portitz",
    "Neustadt-Neuschönefeld", "Volkmarsdorf", "Anger-Crottendorf",
    "Sellerhausen-Stünz", "Paunsdorf", "Heiterblick", "Mölkau", "Engelsdorf",
    "Baalsdorf", "Althen-Kleinpösna",
    "Reudnitz-Thonberg", "Stötteritz", "Probstheida", "Meusdorf",
    "Liebertwolkwitz", "Holzhausen",
    "Südvorstadt", "Connewitz", "Marienbrunn", "Lößnig", "Dölitz-Dösen",
    "Schleußig", "Plagwitz", "Kleinzschocher", "Großzschocher",
    "Knautkleeberg-Knauthain", "Hartmannsdorf-Knautnaundorf",
    "Schönau", "Grünau-Ost", "Grünau-Mitte", "Grünau-Siedlung",
    "Lausen-Grünau", "Grünau-Nord", "Miltitz",
    "Lindenau", "Altlindenau", "Neulindenau", "Leutzsch", "Böhlitz-Ehrenberg",
    "Burghausen-Rückmarsdorf",
    "Möckern", "Wahren", "Lützschena-Stahmeln", "Lindenthal",
    "Gohlis-Süd", "Gohlis-Mitte", "Gohlis-Nord", "Eutritzsch", "Seehausen",
    "Wiederitzsch",
]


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
