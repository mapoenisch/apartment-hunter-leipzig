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


def test_xss_title_mit_script_tag_wird_escaped(tmp_path):
    """Ensure <script> tags in titles are escaped to prevent XSS."""
    rows = [
        {
            "score": 50.0, "score_details": '{}',
            "title": "Wohnung <script>alert('xss')</script>",
            "stadtteil": "Test", "kaltmiete": 500.0, "groesse_m2": 40.0,
            "source": "test", "status": "neu", "link": "https://example.com",
        }
    ]
    output_path = tmp_path / "index.html"
    build_dashboard(rows, output_path=output_path)
    inhalt = output_path.read_text(encoding="utf-8")

    # Escaped form should be present in table body
    assert "&lt;script&gt;alert" in inhalt
    # XSS payload should NOT execute (not present as raw tag)
    assert "<script>alert" not in inhalt


def test_xss_ampersand_wird_escaped(tmp_path):
    """Ensure & characters in data are escaped."""
    rows = [
        {
            "score": 50.0, "score_details": '{}',
            "title": "Wohnung & Nebenkosten", "stadtteil": "Test & Center",
            "kaltmiete": 500.0, "groesse_m2": 40.0,
            "source": "test", "status": "neu", "link": "https://example.com",
        }
    ]
    output_path = tmp_path / "index.html"
    build_dashboard(rows, output_path=output_path)
    inhalt = output_path.read_text(encoding="utf-8")

    # Escaped form should be present
    assert "&amp;" in inhalt


def test_javascript_url_scheme_wird_blockiert(tmp_path):
    """Ensure javascript: URLs are replaced with # to prevent URL injection."""
    rows = [
        {
            "score": 50.0, "score_details": '{}',
            "title": "Fake Listing", "stadtteil": "Test",
            "kaltmiete": 500.0, "groesse_m2": 40.0,
            "source": "test", "status": "neu",
            "link": "javascript:alert('xss')",
        }
    ]
    output_path = tmp_path / "index.html"
    build_dashboard(rows, output_path=output_path)
    inhalt = output_path.read_text(encoding="utf-8")

    # javascript: scheme should NOT appear in href
    assert 'href="javascript:' not in inhalt
    # Safe fallback should be used
    assert 'href="#"' in inhalt


def test_malformed_score_details_json_wird_gehandhabt(tmp_path):
    """Ensure malformed JSON in score_details doesn't crash the whole dashboard."""
    rows = [
        {
            "score": 50.0, "score_details": "not valid json at all",
            "title": "Valid Title", "stadtteil": "Test",
            "kaltmiete": 500.0, "groesse_m2": 40.0,
            "source": "test", "status": "neu", "link": "https://example.com",
        }
    ]
    output_path = tmp_path / "index.html"

    # Should not raise JSONDecodeError, should complete successfully
    result_path = build_dashboard(rows, output_path=output_path)
    assert result_path.exists()

    inhalt = output_path.read_text(encoding="utf-8")
    # Should have fallback tier value
    assert "Valid Title" in inhalt


def test_none_values_fuer_score_groesse_kaltmiete_werden_gehandhabt(tmp_path):
    """Ensure None values for numeric fields render as '-' instead of crashing."""
    rows = [
        {
            "score": None, "score_details": '{}',
            "title": "Test Wohnung", "stadtteil": "Test",
            "kaltmiete": None, "groesse_m2": None,
            "source": "test", "status": "neu", "link": "https://example.com",
        }
    ]
    output_path = tmp_path / "index.html"

    # Should not raise TypeError
    build_dashboard(rows, output_path=output_path)
    inhalt = output_path.read_text(encoding="utf-8")

    # Verify file was created and contains table
    assert "<table" in inhalt
    assert "Test Wohnung" in inhalt


def test_rel_noopener_noreferrer_fuer_externe_links(tmp_path):
    """Ensure external links have rel=noopener noreferrer to prevent reverse tabnabbing."""
    rows = [
        {
            "score": 50.0, "score_details": '{}',
            "title": "Listing", "stadtteil": "Test",
            "kaltmiete": 500.0, "groesse_m2": 40.0,
            "source": "test", "status": "neu",
            "link": "https://example.com/property",
        }
    ]
    output_path = tmp_path / "index.html"
    build_dashboard(rows, output_path=output_path)
    inhalt = output_path.read_text(encoding="utf-8")

    # Should have proper rel attribute
    assert 'rel="noopener noreferrer"' in inhalt
    assert 'target="_blank"' in inhalt
