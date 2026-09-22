import json
from datetime import date
from pathlib import Path

import yaml

from scoring_engine import score_listing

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
    kriterien, config, _ = _laden()
    listing = {
        "kaltmiete": 650.0, "groesse_m2": 40, "zimmer": 2, "ausstattung": [],
        "vermietertyp": "genossenschaft", "genossenschaftsanteil_eur": 1000,
        "nebenkosten": 100, "wbs_pflicht": False, "stadtteil": "Zentrum",
        "gefunden_am": "2026-09-22",
    }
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
