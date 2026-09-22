from dashboard.generator import build_dashboard


def test_build_dashboard_schreibt_datei_mit_zeilen(tmp_path):
    rows = [
        {
            "score": 85.5, "score_details": '{"tier": "Top-Match"}',
            "title": "Schöne 2-Raumwohnung", "stadtteil": "Connewitz",
            "kaltmiete": 480.0, "groesse_m2": 35.0, "source": "vlw_eg",
            "status": "neu", "link": "https://vlw-eg.de/x",
        }
    ]
    output_path = tmp_path / "index.html"

    result_path = build_dashboard(rows, output_path=output_path)

    assert result_path == output_path
    inhalt = output_path.read_text(encoding="utf-8")
    assert "Schöne 2-Raumwohnung" in inhalt
    assert "Top-Match" in inhalt
    assert "Connewitz" in inhalt


def test_build_dashboard_funktioniert_mit_leerer_liste(tmp_path):
    output_path = tmp_path / "index.html"
    build_dashboard([], output_path=output_path)
    inhalt = output_path.read_text(encoding="utf-8")
    assert "<table" in inhalt
