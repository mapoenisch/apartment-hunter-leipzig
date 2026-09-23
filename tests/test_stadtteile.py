from stadtteile import LEIPZIG_STADTTEILE, bestimme_stadtteil, finde_stadtteil, stadtteile_zur_plz


def test_plz_liefert_alle_passenden_stadtteile():
    assert stadtteile_zur_plz("Ulmer Straße 24, 04209 Leipzig") == [
        "Schönau", "Grünau-Ost", "Grünau-Mitte", "Grünau-Nord",
    ]


def test_plz_ohne_leipziger_plz_liefert_leere_liste():
    assert stadtteile_zur_plz("Virchowstr. 1, 04435 Schkeuditz") == []
    assert stadtteile_zur_plz("Keine Postleitzahl") == []


def test_bestimme_stadtteil_nimmt_namen_aus_der_adresse_zuerst():
    assert bestimme_stadtteil("Viertelsweg 2, 04157 Gohlis-Nord", "nahe Möckern") == "Gohlis-Nord"


def test_bestimme_stadtteil_nimmt_eindeutige_plz():
    assert bestimme_stadtteil("Cöthner Straße 2, 04155 Leipzig") == "Gohlis-Süd"


def test_bestimme_stadtteil_nimmt_beschreibung_wenn_sie_zur_plz_passt():
    assert bestimme_stadtteil("Heimteichstraße 27, 04179 Leipzig", "ruhige Lage in Leutzsch") == "Leutzsch"


def test_bestimme_stadtteil_ignoriert_beschreibung_die_der_plz_widerspricht():
    """Live-Daten 2026-09-23: BGL-Beschreibungen nennen oft Nachbarviertel
    ("Nachbarschaft zu Leipzig-Lindenau" bei einer Wohnung in 04209 Grünau)."""
    ergebnis = bestimme_stadtteil("Rosenweg 44, 04209 Leipzig", "Nachbarschaft zu Leipzig-Lindenau")
    assert ergebnis == "Schönau/Grünau-Ost/Grünau-Mitte/Grünau-Nord"


def test_bestimme_stadtteil_ohne_plz_nimmt_beschreibung():
    assert bestimme_stadtteil("Rosenweg 44, Leipzig", "Nachbarschaft zu Leipzig-Lindenau") == "Lindenau"


def test_findet_stadtteil_in_objektbeschreibung():
    text = (
        "Der WK 2 in unmittelbarer Nachbarschaft zu Leipzig-Lindenau profitiert "
        "von den zahlreichen Grünflächen und Parks."
    )
    assert finde_stadtteil(text) == "Lindenau"


def test_bevorzugt_laengeren_namen_bei_teilstring_ueberschneidung():
    assert finde_stadtteil("Wohnung in Zentrum-Ost, Leipzig") == "Zentrum-Ost"


def test_gibt_leerstring_zurueck_wenn_nichts_gefunden():
    assert finde_stadtteil("Wohnung in einer anderen Stadt") == ""


def test_matcht_nicht_als_teilstring_in_laengerem_wort():
    """Regressionstest: "Zentrum" darf nicht in "Zentrumsnahe" gefunden werden
    (z.B. Kleinanzeigen-Titel wie "Zentrumsnahe 2-Zimmer-Wohnung")."""
    assert finde_stadtteil("Zentrumsnahe 2-Zimmer-Wohnung mit Balkon") == ""


def test_liste_enthaelt_alle_63_stadtteile():
    assert len(LEIPZIG_STADTTEILE) == 63
    assert "Connewitz" in LEIPZIG_STADTTEILE
    assert "Knautkleeberg-Knauthain" in LEIPZIG_STADTTEILE
