import json
from datetime import date
from pathlib import Path

import yaml

from scoring_engine import _score_groesse_zimmer, _stadtteil_modifier, score_listing

BASE = Path(__file__).parent


def _laden():
    kriterien = yaml.safe_load((BASE / "kriterien.yaml").read_text(encoding="utf-8"))
    config = yaml.safe_load((BASE / "scoring_config.yaml").read_text(encoding="utf-8"))
    testfaelle = json.loads((BASE / "test_listings.json").read_text(encoding="utf-8"))
    # Synthetische Kriterien für isolierte Scoring-Tests.
    kriterien = {"mietobergrenze_warm": 650, "wunschgroesse_m2": 30,
                 "wunschzimmer": 2, "hat_wbs": True, "stadtteile_modifier": {
        "Connewitz": 8, "Paunsdorf": -5, "Knautkleeberg-Knauthain": -5,
        "Schleußig": 8, "Schönau": 5, "Grünau-Ost": 5,
        "Grünau-Mitte": 5, "Grünau-Nord": 5, "Großzschocher": 8,
        "Hartmannsdorf-Knautnaundorf": -5, "Lausen-Grünau": 5}}
    return kriterien, config, testfaelle


def test_ausschluss_bei_ueberschrittener_mietobergrenze():
    kriterien, config, testfaelle = _laden()
    nach_name = {fall["name"]: fall["listing"] for fall in testfaelle}

    # Test fixture from test_listings.json
    listing = nach_name["ueber_mietobergrenze_ausschluss"]
    score, details, status = score_listing(listing, kriterien, config, heute=date(2026, 9, 22))
    assert status == "aussortiert"
    assert score == 0.0
    assert "ausschlussgrund" in details


def test_alle_testfaelle_liefern_score_zwischen_0_und_100():
    kriterien, config, testfaelle = _laden()
    for fall in testfaelle:
        score, details, status = score_listing(
            fall["listing"], kriterien, config, heute=date(2026, 9, 22)
        )
        assert 0.0 <= score <= 100.0
        assert status in ("neu", "aussortiert")


def test_top_match_hat_hoeheren_score_als_niedrig_match():
    kriterien, config, testfaelle = _laden()
    nach_name = {fall["name"]: fall["listing"] for fall in testfaelle}

    top_score, _, _ = score_listing(
        nach_name["top_match_connewitz"], kriterien, config, heute=date(2026, 9, 22)
    )
    niedrig_score, _, _ = score_listing(
        nach_name["niedrig_match_paunsdorf"], kriterien, config, heute=date(2026, 9, 22)
    )
    assert top_score > niedrig_score


def test_stadtteil_ausnahme_wird_abgewertet_trotz_guenstigem_bezirk():
    kriterien, config, testfaelle = _laden()
    nach_name = {fall["name"]: fall["listing"] for fall in testfaelle}

    ausnahme_score, _, _ = score_listing(
        nach_name["ausnahme_knautkleeberg"], kriterien, config, heute=date(2026, 9, 22)
    )
    nachbar_score, _, _ = score_listing(
        nach_name["nachbar_schleussig"], kriterien, config, heute=date(2026, 9, 22)
    )
    assert ausnahme_score < nachbar_score


def test_wbs_bonus_erhoeht_score():
    kriterien, config, testfaelle = _laden()
    nach_name = {fall["name"]: fall["listing"] for fall in testfaelle}

    mit_wbs_score, _, _ = score_listing(
        nach_name["mit_wbs_pflicht"], kriterien, config, heute=date(2026, 9, 22)
    )
    ohne_wbs = dict(nach_name["mit_wbs_pflicht"])
    ohne_wbs["wbs_pflicht"] = False
    ohne_wbs_score, _, _ = score_listing(ohne_wbs, kriterien, config, heute=date(2026, 9, 22))

    assert mit_wbs_score > ohne_wbs_score


def test_deutlich_zu_grosse_wohnung_scort_niedriger_als_exakter_treffer():
    """Regression für Fix 4: Die Größe/Zimmer-Dimension muss die Nähe zum
    Wunschwert belohnen, nicht 'je größer desto besser'. Eine 120m²/5-Zimmer-
    Wohnung darf bei wunschgroesse=30/wunschzimmer=2 nicht denselben oder einen
    höheren groesse_zimmer-Score erreichen wie eine Wohnung, die exakt trifft."""
    kriterien, config, _ = _laden()

    exakter_treffer = {"groesse_m2": 30, "zimmer": 2}
    viel_zu_gross = {"groesse_m2": 120, "zimmer": 5}

    score_exakt = _score_groesse_zimmer(exakter_treffer, kriterien, config)
    score_zu_gross = _score_groesse_zimmer(viel_zu_gross, kriterien, config)

    assert score_zu_gross < score_exakt
    assert score_exakt == config["max_points"]["groesse_zimmer"]


def test_stadtteil_modifier_fuer_plz_label_mit_gleichem_bonus():
    kriterien, _, _ = _laden()
    listing = {"stadtteil": "Schönau/Grünau-Ost/Grünau-Mitte/Grünau-Nord"}
    assert _stadtteil_modifier(listing, kriterien) == 5.0


def test_stadtteil_modifier_fuer_plz_label_mit_widerspruechlichem_bonus_ist_neutral():
    kriterien, _, _ = _laden()
    listing = {"stadtteil": "Großzschocher/Knautkleeberg-Knauthain/Hartmannsdorf-Knautnaundorf/Lausen-Grünau"}
    assert _stadtteil_modifier(listing, kriterien) == 0.0
