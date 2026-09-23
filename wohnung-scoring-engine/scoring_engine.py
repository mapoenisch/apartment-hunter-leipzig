from datetime import date, datetime


def _naehe_score(ist: float, wunsch: float, max_punkte: float) -> float:
    """Symmetrischer Näherungs-Score: volle Punktzahl exakt am Wunschwert,
    linear abfallend in BEIDE Richtungen (zu klein UND zu groß werden
    gleichermaßen abgewertet), geklemmt auf [0, max_punkte]."""
    if not wunsch:
        return 0.0
    naehe = max(0.0, 1 - abs(ist - wunsch) / wunsch)
    return max(0.0, min(max_punkte, max_punkte * naehe))


def _score_groesse_zimmer(listing: dict, kriterien: dict, config: dict) -> float:
    wunschgroesse = kriterien["wunschgroesse_m2"]
    wunschzimmer = kriterien["wunschzimmer"]

    groesse_m2 = listing.get("groesse_m2") or 0
    zimmer = listing.get("zimmer") or 0

    max_per_dimension = config["max_points"]["groesse_zimmer"] / 2
    groesse_score = _naehe_score(groesse_m2, wunschgroesse, max_per_dimension)
    zimmer_score = _naehe_score(zimmer, wunschzimmer, max_per_dimension)
    return groesse_score + zimmer_score


def _score_ausstattung(listing: dict, config: dict) -> float:
    ausstattung = listing.get("ausstattung") or []
    keywords = config["ausstattung_keywords"]
    punkte = sum(keywords.get(merkmal, 0) for merkmal in ausstattung)
    return min(float(config["max_points"]["ausstattung"]), float(punkte))


def _score_gestaffelt(wert: float, schwellen: list[dict]) -> float:
    for schwelle in schwellen:
        if schwelle["bis_eur"] is None or wert <= schwelle["bis_eur"]:
            return float(schwelle["punkte"])
    return 0.0


def _score_genossenschaftsanteil(listing: dict, config: dict) -> float:
    if listing.get("vermietertyp") != "genossenschaft":
        return config["max_points"]["genossenschaftsanteil"] / 2
    anteil = listing.get("genossenschaftsanteil_eur")
    if anteil is None:
        return config["max_points"]["genossenschaftsanteil"] / 2
    return _score_gestaffelt(anteil, config["genossenschaftsanteil_schwellen"])


def _score_nebenkosten(listing: dict, config: dict) -> float:
    nebenkosten = listing.get("nebenkosten")
    if nebenkosten is None:
        return config["max_points"]["nebenkosten"] / 2
    return _score_gestaffelt(nebenkosten, config["nebenkosten_schwellen"])


def _als_datum(wert) -> date:
    if isinstance(wert, date):
        return wert
    if isinstance(wert, datetime):
        return wert.date()
    return datetime.fromisoformat(str(wert)).date()


def _score_inserat_frische(listing: dict, config: dict, heute: date) -> float:
    gefunden_am = _als_datum(listing["gefunden_am"])
    tage = (heute - gefunden_am).days
    for schwelle in config["inserat_frische_schwellen"]:
        if schwelle["bis_tage"] is None or tage <= schwelle["bis_tage"]:
            return float(schwelle["punkte"])
    return 0.0


def _stadtteil_modifier(listing: dict, kriterien: dict) -> float:
    modifier = kriterien["stadtteile_modifier"]
    stadtteil = listing.get("stadtteil") or ""
    if stadtteil in modifier:
        return float(modifier[stadtteil])
    # Sammel-Label aus einer mehrdeutigen PLZ ("Schönau/Grünau-Ost"): nur
    # bewerten, wenn alle Kandidaten gleich gewichtet sind, sonst neutral.
    werte = {modifier.get(teil, 0) for teil in stadtteil.split("/")}
    return float(werte.pop()) if len(werte) == 1 else 0.0


def _tier_fuer_score(score: float, config: dict) -> str:
    for tier in config["tiers"]:
        if score >= tier["ab_score"]:
            return tier["name"]
    return config["tiers"][-1]["name"]


def score_listing(
    listing: dict, kriterien: dict, config: dict, heute: date | None = None
) -> tuple[float, dict, str]:
    heute = heute or date.today()

    if listing["warmmiete"] > kriterien["mietobergrenze_warm"]:
        return 0.0, {"ausschlussgrund": "Warmmiete über Obergrenze"}, "aussortiert"

    max_points = config["max_points"]
    breakdown = {
        "groesse_zimmer": _score_groesse_zimmer(listing, kriterien, config),
        "ausstattung": _score_ausstattung(listing, config),
        "genossenschaftsanteil": _score_genossenschaftsanteil(listing, config),
        "privater_vermieter_bonus": (
            max_points["privater_vermieter_bonus"] if listing.get("vermietertyp") == "privat" else 0.0
        ),
        "wbs_bonus": (
            max_points["wbs_bonus"]
            if (listing.get("wbs_pflicht") and kriterien["hat_wbs"])
            else 0.0
        ),
        "inserat_frische": _score_inserat_frische(listing, config, heute),
        "nebenkosten": _score_nebenkosten(listing, config),
    }

    max_raw = sum(max_points.values())
    raw_sum = sum(breakdown.values())
    normalized = (raw_sum / max_raw) * 100 if max_raw else 0.0

    stadtteil_mod = _stadtteil_modifier(listing, kriterien)
    breakdown["stadtteil_modifier"] = stadtteil_mod

    final_score = max(0.0, min(100.0, normalized + stadtteil_mod))
    breakdown["tier"] = _tier_fuer_score(final_score, config)

    return round(final_score, 1), breakdown, "neu"
