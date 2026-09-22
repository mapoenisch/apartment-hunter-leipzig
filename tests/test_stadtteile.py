from stadtteile import LEIPZIG_STADTTEILE, finde_stadtteil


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


def test_liste_enthaelt_alle_63_stadtteile():
    assert len(LEIPZIG_STADTTEILE) == 63
    assert "Connewitz" in LEIPZIG_STADTTEILE
    assert "Knautkleeberg-Knauthain" in LEIPZIG_STADTTEILE
