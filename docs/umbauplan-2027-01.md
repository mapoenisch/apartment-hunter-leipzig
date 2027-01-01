# Umbauplan Apartment-Hunter, Januar 2027

> **Für Agenten:** Pflicht-Skill für die Umsetzung: `superpowers:executing-plans` oder `superpowers:subagent-driven-development`. Jeder Agent liest „Regeln für alle“ und seinen eigenen Teilauftrag. Schritte mit `- [ ]` abhaken.

**Ziel:** Das Cockpit startet per Doppelklick, verliert keinen Bewerbungsstand mehr, filtert LWB-Wohnungen richtig und meldet neue Treffer von selbst.

**Vorgehen:** Sechs Teilaufträge in fester Reihenfolge. Jeder endet mit grünen Tests und einem eigenen Commit. Der Umbau bleibt bei Python-Standardbibliothek, SQLite und der vorhandenen Oberfläche.

**Technik:** Python 3, SQLite, Playwright, pytest, HTML/CSS/JS ohne Framework, AppleScript, launchd (der Zeitplaner von macOS).

**Grundlage:** Produkt-Audit vom 01.01.2027, geprüfter Stand `aa3e6fa`. Die Befunde A1–A7 stehen vollständig in den Teilaufträgen.

## Übersicht

| Nr. | Teilauftrag | Befunde | Priorität | Aufwand | Braucht |
|---|---|---|---|---|---|
| 1 | App startet wieder | A1 | Jetzt | S | – |
| 2 | Bewerbungsstand schützen | A2 | Jetzt | S | 1 (Testumgebung) |
| 3 | LWB-Angaben, Mietgrenze, Einzugsdatum | A3, A4, A5 | Als Nächstes | M | 2 |
| 4 | Verschwundene Inserate erkennen | A6 | Als Nächstes | M | 3 |
| 5 | Tägliche Suche mit Mac-Mitteilung | Suche nur von Hand | Als Nächstes | M | 2, 4 |
| 6 | Anfrage und Profil ohne Umwege | A7, ungespeicherte Eingaben | Als Nächstes | S | 3 |

Der Statusschutz ist fachlich am wichtigsten. Teilauftrag 1 steht trotzdem davor, weil ohne Python-Umgebung keine Tests laufen.

## Regeln für alle

- Texte, Kommentare und Commits auf Deutsch mit echten Umlauten, Anrede „du“.
- Nie `config/local_*.yaml` oder Inhalte aus `data/` ausgeben oder committen. Dort liegen Zugangsdaten und persönliche Angaben.
- Tests nutzen `tmp_path` als Datenbankordner, nie `data/apartment_hunter.db`. Kein Test ruft echte Webseiten, Apple Mail, den Kalender oder launchd auf.
- Neue Datenbankspalten kommen wie `status_quelle` über `ALTER TABLE` in `get_connection()` dazu. Bestehende Zeilen bleiben erhalten.
- Ein Filter sortiert nur aus, was nachweislich nicht passt. Fehlende Angaben lassen eine Wohnung durch (bestehende Regel in `suche.py`).
- Erst der fehlschlagende Test, dann die Änderung.
- Alle Tests: `.venv/bin/python -m pytest -q`

## Fälle, auf die wir besonders achten

1. Eine Quelle liefert wegen einer Störung 0 Inserate: Der Bestand darf nicht als „nicht mehr online“ gelten. → Teilauftrag 4
2. Du verschärfst die Mietgrenze, nachdem du dich beworben hast: Status bleibt, die Wohnung gilt nicht als verschwunden. → Teilaufträge 2 und 4
3. LWB schreibt „sofort“ oder lässt das Datum weg: „sofort“ zählt als heute, kein Datum lässt die Wohnung durch. → Teilauftrag 3
4. Der tägliche Lauf startet, während im Cockpit gerade gesucht wird: Der zweite Lauf endet ohne Schaden. → Teilauftrag 5
5. Der Projektordner wird später wieder umbenannt: Die Schreibtisch-App sagt, was zu tun ist. → Teilauftrag 1

---

## Teilauftrag 1: App startet wieder

**Befund A1:** `~/Desktop/ApartmentHunter.app` ruft einen Ordner auf, den es nicht mehr gibt. Die Python-Umgebung `.venv` fehlt ebenfalls. Zusätzlich fragt die aktuelle Vorlage `starter/ApartmentHunter.applescript` bei **jedem** Start nach dem Projektordner. Ein Neubau allein genügt deshalb nicht.

**Dateien:**
- Neu: `starter/einrichten.sh`, `tests/conftest.py`, `tests/test_starter.py`
- Ändern: `starter/baue_app.sh`, `starter/ApartmentHunter.applescript`, `starter/start_cockpit.sh`, `README.md`

**Schnittstelle:**
- `starter/einrichten.sh`: legt `.venv` an, installiert `requirements.txt`, führt `playwright install chromium` aus. Mehrfach ausführbar.
- `starter/baue_app.sh`: baut nach `${APP_ZIEL:-$HOME/Desktop/ApartmentHunter.app}` und setzt den Projektpfad anstelle des Platzhalters `__PROJEKT__` ein.
- `tests/conftest.py`: nimmt den Projektordner in `sys.path` auf, damit `import run` in Tests klappt.

- [x] `einrichten.sh` schreiben und ausführen. Erwartet: `.venv/bin/python -c "import yaml, bs4, requests, playwright"` endet ohne Fehler.
- [x] Test `test_app_enthaelt_projektpfad`: baut mit `APP_ZIEL=tmp_path/"Test.app"` und prüft per `osadecompile`, dass der echte Projektpfad enthalten ist und `choose folder` sowie `__PROJEKT__` fehlen.
- [x] AppleScript umstellen: Der Pfad steht fest in der App. Fehlt `starter/start_cockpit.sh` dort, erscheint der Dialog „Der Projektordner wurde verschoben. Führe im neuen Ordner starter/baue_app.sh aus.“
- [x] `baue_app.sh` baut zuerst im Temp-Ordner und ersetzt die alte App erst nach erfolgreichem Bau. Heute löscht das Skript sie vorher.
- [x] `start_cockpit.sh`: Fehlt `.venv`, Abbruch mit Code 1 und der Meldung „Bitte zuerst starter/einrichten.sh ausführen“. Antwortet das Cockpit nach 25 Versuchen nicht, kein Browser, sondern Hinweis auf `data/cockpit.log`. Die App zeigt beide Meldungen als Dialog.
- [x] README: Einrichtung auf die zwei Befehle `starter/einrichten.sh` und `starter/baue_app.sh` kürzen.
- [x] App bauen, doppelklicken, Suchlauf nur mit BGL starten.
- [x] Commit: `fix(starter): Einrichtung und Schreibtisch-App reparieren`

**Fertig, wenn:** Ein Doppelklick ohne Rückfrage das Cockpit öffnet und ein BGL-Suchlauf ohne Fehler endet.

---

## Teilauftrag 2: Bewerbungsstand schützen

**Befund A2:** „Ein automatischer Ausschluss gewinnt immer“ (`run.py:129-146`). Nachgestellt: „beworben“ und „besichtigung“ wurden nach einer strengeren Mietgrenze „aussortiert“ und nach dem Zurücksetzen „neu“. Der Stand war dauerhaft weg.

**Dateien:** `run.py`, `app/app.js` (Ergebniszeile bei `ausschlussgrund`, ca. Zeile 523), neu `tests/test_statusschutz.py`

**Schnittstelle:**

```python
GESCHUETZT = {"beworben", "besichtigung", "zugesagt", "abgesagt"}

def bestimme_status(alt: str, quelle: str | None, ausschlussgrund: str | None) -> tuple[str, str | None]:
    """Neuer Status und neue Statusquelle nach einem Suchlauf."""
```

**Regel:** Ein geschützter Status oder die Quelle „manuell“ bleibt immer unverändert. Nur „neu“ und „aussortiert/auto“ wechseln automatisch. Passt eine geschützte Wohnung nicht mehr, bleibt auch ihr letzter Score stehen, und der Grund kommt als `score_details["hinweis"]` dazu.

- [x] Test `test_bestimme_status` mit diesen Fällen:

```python
@pytest.mark.parametrize("alt,quelle,grund,erwartet", [
    ("beworben", "manuell", "Warmmiete über Maximum", ("beworben", "manuell")),
    ("besichtigung", None, "Warmmiete über Maximum", ("besichtigung", "manuell")),
    ("neu", "manuell", "Warmmiete über Maximum", ("neu", "manuell")),
    ("aussortiert", "manuell", None, ("aussortiert", "manuell")),
    ("neu", None, "Warmmiete über Maximum", ("aussortiert", "auto")),
    ("aussortiert", "auto", None, ("neu", None)),
])
```

- [x] Test `test_filterwechsel_behaelt_bewerbung`: Fake-Adapter mit einer Wohnung für 600 € warm, Status „beworben“; `run()` mit `warm_max` 800, 500, 800. Nach jedem Lauf: Status „beworben“. Nach dem zweiten: `hinweis` ist gesetzt und der Score unverändert. Nach dem dritten: kein `hinweis`.
- [x] `bestimme_status` einbauen und die alte Verzweigung ersetzen. Der Text „Manuell aussortiert“ bleibt erhalten.
- [x] Oberfläche: Bei `hinweis` unter dem Status „Passt nicht mehr zu deinen Filtern: …“ zeigen.
- [x] Im Cockpit nachstellen: zwei Wohnungen markieren, Grenze senken, suchen. Beide behalten ihren Status, und das Dashboard zählt die Anfrage weiter mit.
- [x] Commit: `fix(suche): manuell gesetzten Status nie automatisch ändern`

**Fertig, wenn:** „beworben“, „besichtigung“, „zugesagt“ und „abgesagt“ jeden Filterwechsel überstehen.

---

## Teilauftrag 3: LWB-Angaben, Mietgrenze, Einzugsdatum

**Befunde:**
- **A3:** Bei allen 36 LWB-Wohnungen fehlen Zimmer, Größe und Adresse. Dadurch bleiben bei „mindestens 3 Zimmer“ 1-Raum-Wohnungen stehen, und LWB verliert bis zu 20 Punkte im Score.
- **A4:** `adapters/lwb.py:12` sucht fest bis 650 €, egal was eingestellt ist.
- **A5:** Der Filter „Verfügbar spätestens ab“ wirkt nie, weil `verfuegbar_ab` weder im Modell noch in der Datenbank existiert. Der Hinweis in `app/app.js:357`, die Quellen lieferten kein Datum, stimmt nicht: BGL nennt „verfügbar ab“, VLW „Bezugsfrei ab“, LWB „Verfügbar ab“ (geprüft am 01.01.2027).

**Dateien:** `models.py`, `storage/db.py`, `adapters/base.py`, `adapters/lwb.py`, `adapters/bgl.py`, `adapters/vlw_eg.py`, `run.py`, `app/app.js`, neu `adapters/felder.py`, `tests/test_lwb.py`, `tests/test_verfuegbar.py`

**Schnittstelle:**
- `Listing.verfuegbar_ab: date | None = None`, Datenbankspalte `verfuegbar_ab TEXT` (ISO-Datum)
- `adapters/felder.py`: `parse_datum(text: str | None, heute: date) -> date | None`
- `SourceAdapter.warm_max: float | None = None`; `run()` setzt den Wert vor dem Abruf auf `kriterien["mietobergrenze_warm"]`. Darin steckt bereits die Einstellung aus dem Cockpit oder der YAML-Standard.
- `_volltext_feld(volltext: str, label: str) -> str | None` in `lwb.py`: liefert die nächste nicht leere Zeile nach der Zeile, die genau `label` lautet.

- [x] Test `test_lwb_liest_volltext` mit diesem echten Aufbau:

```python
VOLLTEXT = ("Perfekt für Senioren\nSiegfriedstr. 8, 04279 Leipzig, OG02/RE\nWohnfläche\n50,00 m²\n"
            "Gesamtmiete\n505,21 EUR\nZimmer\n2\nVerfügbar ab\nsofort\nAngaben zum Objekt")
# erwartet: groesse_m2 == 50.0, zimmer == 2.0, verfuegbar_ab == heute,
#           address == "Siegfriedstr. 8, 04279 Leipzig"
```

- [x] Test `test_parse_datum`: „sofort“ → heute, „01.02.2027“ → 2027-02-01, „nach Vereinbarung“, leer und `None` → `None`.
- [x] Test `test_filter_verfuegbar`: Grenze 2027-02-01; Wohnung ab 2027-03-01 wird aussortiert, ab 2027-01-15 und ohne Datum bleiben.
- [x] Test `test_lwb_nutzt_mietgrenze`: Die Zahl im Suchfeld „Gesamtmiete bis“ entspricht `warm_max`. Dazu den Suchwert in `_suchgrenze(self) -> str` auslagern.
- [x] Modell, Spalte, `INSERT` und `UPDATE` in `upsert_listing` ergänzen. Test: Eine alte Datenbank ohne Spalte öffnet sich, und alle Zeilen bleiben.
- [x] LWB umsetzen. Adresse und Wohnfläche zusätzlich in die Stabilitätsprüfung (`_stabilitaets_werte`) aufnehmen, sonst landen Angaben der vorigen Wohnung bei der nächsten.
- [x] BGL und VLW: Datum aus den schon ausgelesenen `details` übernehmen, Groß-/Kleinschreibung der Bezeichnung ignorieren.
- [x] Hinweistext im Suchformular: „BGL, VLW und LWB nennen ein Einzugsdatum. Wohnungen ohne Angabe bleiben in der Liste.“ In den Ergebnissen „frei ab TT.MM.JJJJ“ zeigen.
- [x] Echter Suchlauf mit BGL, VLW und LWB bei „mindestens 3 Zimmer“.
- [x] Commit: `fix(lwb): Zimmer, Größe, Adresse und Einzugsdatum auslesen, Mietgrenze übernehmen`

**Fertig, wenn:** „mindestens 3 Zimmer“ keine 1-Raum-Wohnung zeigt, mindestens 90 % der LWB-Treffer Zimmer, Größe und Adresse haben und eine Grenze von 800 € auch LWB-Angebote über 650 € liefert, sofern es welche gibt.

---

## Teilauftrag 4: Verschwundene Inserate erkennen

**Befund A6:** Liefert eine Quelle eine Wohnung nicht mehr, bleibt sie „neu“. Du meldest dich dann womöglich auf vergebene Wohnungen.

**Dateien:** `storage/db.py`, `adapters/base.py`, `adapters/immowelt.py`, `adapters/kleinanzeigen_mail.py`, `run.py`, `app/app.js`, `app/app.css`, neu `tests/test_verschwunden.py`

**Schnittstelle:**
- Spalten `zuletzt_gesehen TEXT`, `fehlt_laeufe INTEGER NOT NULL DEFAULT 0`
- `SourceAdapter.liefert_bestand: bool = True`; bei Immowelt und Kleinanzeigen `False`, weil dort nicht gesichert ist, dass jeder Lauf alle Angebote enthält
- `gleiche_bestand_ab(conn, source: str, gesehene_ids: set[str], warm_max: float | None) -> int` zählt fehlende Wohnungen hoch und liefert deren Anzahl

**Regel:** Erst wenn eine Wohnung in **zwei** Läufen hintereinander fehlt, gilt sie als „nicht mehr online“. Der Status bleibt dabei unverändert. Taucht sie wieder auf, springt der Zähler auf 0. Nicht abgeglichen wird bei Abbruch, Fehler, 0 gelieferten Inseraten oder wenn die Wohnung teurer ist als die aktuelle Suchgrenze.

- [x] Tests: ein Lauf ohne die Wohnung → Zähler 1, noch online; zwei Läufe → nicht mehr online; wieder da → 0; 0 Inserate → keine Änderung und Hinweis „lwb: keine Inserate geliefert, Bestand nicht abgeglichen“; beworbene Wohnung für 700 € bei Grenze 600 € → keine Änderung; Immowelt → keine Änderung.
- [x] Spalten, Funktion und Aufruf nach jeder erfolgreich gelesenen Quelle einbauen.
- [x] Oberfläche: Marke „nicht mehr online“ mit „zuletzt gesehen am …“. Wohnungen mit Status „neu“ und dieser Marke erscheinen nur unter „alle inkl. aussortiert“. Beworbene bleiben sichtbar.
- [x] Commit: `feat(suche): nicht mehr angebotene Wohnungen kennzeichnen`

**Fertig, wenn:** Ein verschwundenes Inserat nach zwei Läufen erkennbar ist und eine gestörte Quelle nichts falsch markiert.

---

## Teilauftrag 5: Tägliche Suche mit Mac-Mitteilung

**Befund:** Die App sucht nur auf Knopfdruck. Bei schnell vergebenen Wohnungen kostet das Chancen.

**Dateien:** `run.py`, `cockpit.py`, `app/app.js`, `README.md`, neu `benachrichtigung.py`, `starter/automatik.sh`, `tests/test_automatik.py`

**Schnittstelle:**
- `run()` liefert zusätzlich `neue_passende: int` (neu in diesem Lauf und nicht aussortiert).
- `benachrichtigung.py`: `melde(titel: str, text: str) -> None` über `osascript`. Texte gehen als Argumente hinein, nie in den Skripttext, damit Anführungszeichen nichts auslösen.
- `python run.py --automatisch`: wie ein normaler Lauf, danach Mitteilung.
- `starter/automatik.sh an [HH:MM] | aus | status`: verwaltet `~/Library/LaunchAgents/de.apartmenthunter.suche.plist`, Standard 08:00 Uhr.
- Sperrdatei `data/suchlauf.lock` über `fcntl.flock`. Sie gilt für Cockpit und Automatik.

- [x] Tests: 2 neue passende → eine Mitteilung „2 neue passende Wohnungen“; 0 → keine; alle Quellen fehlgeschlagen → „Suche fehlgeschlagen, bitte Cockpit öffnen“; Sperre belegt → Ende mit Code 0, ohne Abruf und ohne Mitteilung.
- [x] Test für `automatik.sh` mit `LAUNCH_ORDNER=tmp_path` und `TROCKEN=1`: Die erzeugte Datei besteht `plutil -lint`, enthält den Projektpfad und die gewählte Uhrzeit.
- [x] Umsetzen. Der Cockpit-Knopf meldet bei belegter Sperre „Ein Suchlauf läuft bereits“.
- [x] Dashboard: „Automatische Suche: täglich 08:00“ oder „aus“ samt Befehl zum Einschalten anzeigen.
- [x] README: einschalten, ausschalten, Hinweis, dass macOS einen verpassten Lauf nach dem Aufwachen nachholt, bei ausgeschaltetem Mac aber nicht.
- [x] Commit: `feat(suche): täglicher Suchlauf mit Mitteilung`

Die Automatik schaltet Marc selbst ein. Der Umbau legt keinen Zeitplan ungefragt an.

**Fertig, wenn:** Nach `starter/automatik.sh an` ein Lauf ohne Klick stattfindet und neue passende Wohnungen als Mitteilung erscheinen.

---

## Teilauftrag 6: Anfrage und Profil ohne Umwege

**Befunde:**
- **A7:** Der Mail-Entwurf öffnet sich immer ohne Empfänger. VLW nennt auf der Detailseite aber eine Mailadresse, BGL nicht (geprüft am 01.01.2027).
- Ungespeicherte Eingaben im Profil gehen beim Seitenwechsel ohne Warnung verloren.

**Dateien:** `models.py`, `storage/db.py`, `adapters/vlw_eg.py`, `app/app.js`, neu `tests/test_kontakt.py`

**Schnittstelle:** `Listing.kontakt_email: str | None = None`, Spalte `kontakt_email TEXT`. In `app.js` ein `state.ungespeichert: () => boolean`, das `route()` vor dem Wechsel prüft.

- [x] Test: VLW-Detailseite mit `mailto:info@vlw-eg.de` → Adresse gespeichert; ohne `mailto:` → `None`.
- [x] Anfrage-Dialog: bekannte Adresse eintragen, änderbar lassen. Ohne Adresse: „Diese Quelle nennt keine Mailadresse. Nutze das Kontaktformular im Inserat.“ mit Knopf „Inserat öffnen“.
- [x] Profil: Bei ungespeicherten Änderungen vor dem Wechsel „Speichern“, „Verwerfen“ oder „Hier bleiben“ anbieten. Beim Schließen des Tabs die Warnung des Browsers (`beforeunload`) nutzen.
- [x] Im Browser prüfen: Wechsel per Klick, per Zurück-Taste und per Tastatur. „Hier bleiben“ erhält Adresse und Eingaben.
- [x] Commit: `feat(cockpit): Empfänger vorbelegen und vor Datenverlust warnen`

**Fertig, wenn:** Eine VLW-Anfrage mit Empfänger öffnet und keine Profileingabe ohne Rückfrage verloren geht.

---

## Bewusst nicht enthalten

- **ImmoScout24 auslesen:** Bot-Sperre und hoher Wartungsaufwand.
- **Handy-Version:** Das Cockpit ist für den Mac gedacht.

**Nebenbefunde für später:** VLW liefert viele gleichlautende Inserate, darunter Schkeuditz trotz „nur Leipzig“. Inserate ohne Warmmiete erzeugen eine Scoring-Fehlermeldung. Die README nennt für den Verlauf IMAP, tatsächlich läuft er über Claude Code und damit über einen Cloud-Dienst. Die Ergebnistabelle ist bei 1360 px Breite rechts abgeschnitten.

## Abschluss

- [x] Alle Tests grün, ein echter Suchlauf mit BGL, VLW und LWB ohne Fehler.
- [x] README-Status und Screenshots nur dort erneuern, wo sich die Ansicht geändert hat.
- [ ] Push, Pull Request und Merge entscheidet Marc.
