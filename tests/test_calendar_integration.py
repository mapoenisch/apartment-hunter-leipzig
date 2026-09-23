from datetime import datetime

from calendar_integration import build_applescript, create_event


class _FakeResult:
    def __init__(self, returncode=0, stderr=""):
        self.returncode = returncode
        self.stderr = stderr


def test_build_applescript_enthaelt_titel_ort_notizen_kalendername():
    script = build_applescript(
        title="Besichtigung: Schöne Wohnung",
        start=datetime(2026, 9, 28, 17, 0),
        end=datetime(2026, 9, 28, 18, 0),
        location="Musterstraße 1, Leipzig",
        notes="https://example.com/inserat/1",
        calendar_name="Wohnungssuche",
    )

    assert "Besichtigung: Schöne Wohnung" in script
    assert "Musterstraße 1, Leipzig" in script
    assert "https://example.com/inserat/1" in script
    assert "Wohnungssuche" in script
    assert "Calendar" in script


def test_build_applescript_escaped_anfuehrungszeichen():
    script = build_applescript(
        title='Wohnung mit "Altbau-Charme"',
        start=datetime(2026, 9, 28, 17, 0),
        end=datetime(2026, 9, 28, 18, 0),
    )

    assert '\\"Altbau-Charme\\"' in script


def test_build_applescript_setzt_datumsfelder_statt_textformat():
    script = build_applescript(
        title="Test",
        start=datetime(2026, 9, 28, 17, 0),
        end=datetime(2026, 9, 28, 18, 0),
    )

    assert "set year of startDate to 2026" in script
    assert "set month of startDate to 9" in script
    assert "set day of startDate to 28" in script
    assert "set time of startDate to 61200" in script  # 17*3600
    assert "set year of endDate to 2026" in script
    assert "set month of endDate to 9" in script
    assert "set day of endDate to 28" in script
    assert "set time of endDate to 64800" in script  # 18*3600
    assert 'date "' not in script  # keine locale-abhängigen Text-Datumsliterale mehr


def test_create_event_ruft_osascript_mit_erwartetem_kommando_auf():
    aufrufe = {}

    def fake_runner(cmd, **kwargs):
        aufrufe["cmd"] = cmd
        return _FakeResult(returncode=0)

    create_event(
        title="Besichtigung: Testwohnung",
        start=datetime(2026, 9, 28, 17, 0),
        location="Teststr. 1",
        notes="https://example.com/1",
        runner=fake_runner,
    )

    assert aufrufe["cmd"][0] == "osascript"
    assert aufrufe["cmd"][1] == "-e"
    assert "Besichtigung: Testwohnung" in aufrufe["cmd"][2]
    assert "Teststr. 1" in aufrufe["cmd"][2]


def test_create_event_wirft_fehler_bei_nichtnull_returncode():
    def fake_runner(cmd, **kwargs):
        return _FakeResult(returncode=1, stderr="Calendar-App nicht erreichbar")

    try:
        create_event(
            title="Besichtigung: Testwohnung",
            start=datetime(2026, 9, 28, 17, 0),
            runner=fake_runner,
        )
        assert False, "erwartete RuntimeError wurde nicht ausgelöst"
    except RuntimeError as exc:
        assert "Calendar-App nicht erreichbar" in str(exc)
