# Apartment Hunter Leipzig

Automatisierte lokale Wohnungssuche in und um Leipzig.

## Cockpit (ApartmentHunter-App)

Doppelklick auf **ApartmentHunter.app** auf dem Schreibtisch startet die lokale
Weboberfläche (http://127.0.0.1:8766, nur Python-Standardbibliothek) und öffnet sie
im Browser. Ohne App: `.venv/bin/python cockpit.py`. App neu bauen: `starter/baue_app.sh`.

Seiten:

- **Dashboard** – Begrüßung mit Vornamen aus dem Profil, Stand des letzten Suchlaufs,
  Kennzahlen (neue Wohnungen, Anfragen, bevorstehende Besichtigungen), Status-Übersicht,
  Schnellstart der Wohnungssuche
- **Wohnungen finden** – Quellen an/aus, Sucheinstellungen (Stadt aktuell Leipzig,
  PLZ/Ortsteile, Zimmer, Kalt-/Warmmiete von–bis, Verfügbarkeit, WBS ja/nein/egal),
  Suchlauf mit Live-Protokoll.
  Die Einstellungen (`data/sucheinstellungen.json`) wirken in `run.py`: unpassende Inserate
  werden aussortiert, „Warmmiete bis“ ersetzt die Obergrenze aus `kriterien.yaml`.
- **Suchergebnisse** – sortier-/filterbare Tabelle, Status ändern, „Anfrage“ öffnet einen
  Entwurf in Apple Mail (Text aus der Mail-Vorlage im Profil)
- **Follow-up** – eigene Termine, Kopie des Apple-Kalenders „Wohnungssuche“, Import von
  PDF/PNG/JPG/EML (Texterkennung über Apples Vision-Framework) mit Auslesen von Adresse,
  Datum, Uhrzeit, Kontakt, Telefon, E-Mail und Wohnungsdetails → Termin in DB + Kalender
- **Verlauf** – liest Gmail (IMAP, nur lesend) und den Ordner „Wohnungssuche 2026“ nach
  Spuren der Wohnungssuche, ordnet sie Vorgängen (Wohnung/Vermieter) zu und übernimmt
  zukünftige Termine und Fristen in die Follow-up-Termine
- **Profil & Unterlagen** – persönliche Daten, Uploads je Kategorie, Bewerbungsmappe
  (Deckblatt + Dokumente als ein PDF, braucht Chrome und `brew install poppler`)

### Screenshots

![Dashboard](docs/screenshots/dashboard.png)

![Wohnungen finden](docs/screenshots/finden.png)

![Suchergebnisse](docs/screenshots/ergebnisse.png)

![Follow-up](docs/screenshots/followup.png)

![Verlauf](docs/screenshots/verlauf.png)

![Profil & Unterlagen](docs/screenshots/profil.png)

## Setup

```bash
starter/einrichten.sh
```

Legt die Python-Umgebung `.venv` an und lädt den Browser, den die Quellen LWB und
Immowelt brauchen. Nach einem Python-Update einfach erneut ausführen.

```bash
starter/baue_app.sh
```

Legt `ApartmentHunter.app` auf den Schreibtisch. Ein Doppelklick startet das Cockpit.
Hast du den Projektordner verschoben oder umbenannt, führe beide Befehle dort noch einmal aus.

Für Befehle im Terminal (`python run.py`, `python track.py`) vorher die Umgebung
einschalten: `source .venv/bin/activate`

## Setup: Kleinanzeigen-Mail-Adapter

1. `cp config/local_kleinanzeigen.yaml.example config/local_kleinanzeigen.yaml`
2. Trage deine Gmail-Adresse und dein Gmail-App-Passwort ein: Google-Konto → Sicherheit → 2-Schritt-Verifizierung aktivieren, dann unter [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords) ein App-Passwort für "Mail" erzeugen.
3. **Bekannte Einschränkung:** Der Mail-Parser (`adapters/kleinanzeigen_mail.py`, Funktion `_parse_alert_mail`) basiert auf einer nicht an einer echten Mail verifizierten Struktur. Sobald die erste echte Suchauftrag-Benachrichtigung eintrifft, prüfe den tatsächlichen HTML-Aufbau (z.B. "Nachricht als Quelltext anzeigen" im Mail-Client) und passe die Funktion bei Bedarf an.
4. **Bekannte Einschränkung:** Kleinanzeigen-Inserate zeigen nur einen einzigen Preis ohne Trennung nach kalt/warm – der Adapter behandelt diesen Preis konservativ als Warmmiete (siehe Kommentar in `adapters/kleinanzeigen_mail.py`), was bei Anzeigen mit reiner Kaltmiete-Angabe zu fälschlich ausgeschlossenen Treffern führen kann.

## Setup: Follow-up-Tracking & Kalender-Integration

`track.py` legt Besichtigungstermine automatisch in Apple Calendar (iCloud) an,
lokal über AppleScript – kein Cloud-Login nötig. Beim ersten Aufruf mit `--termin`
fragt macOS einmalig nach Zugriff auf die Calendar-App (Systemeinstellungen →
Datenschutz & Sicherheit → Kalender); diese Berechtigung muss erteilt werden,
sonst schlägt die Terminerstellung fehl. Termine landen in einem eigenen
Kalender namens „Wohnungssuche", der beim ersten Termin automatisch angelegt wird.

Status setzen (ohne Termin):

```bash
python track.py <listing_id> beworben
```

Status setzen und Besichtigungstermin anlegen:

```bash
python track.py <listing_id> besichtigung --termin "28.09.2026 17:00"
```

Wird derselbe Befehl mit demselben `--termin`-Wert erneut ausgeführt, legt das
Skript einen weiteren, doppelten Kalendertermin an – es gibt keine
Duplikatserkennung, daher denselben `--termin` nicht mehrfach ausführen, außer
absichtlich.

Erlaubte Statuswerte: `beworben`, `besichtigung`, `abgesagt`, `zugesagt`.
Die `<listing_id>` steht in der ersten Spalte des Dashboards bzw. lässt sich
über die SQLite-DB (`data/apartment_hunter.db`, Tabelle `listings`) nachschlagen.
Nach jedem Statuswechsel baut `track.py` das Dashboard sofort neu (ohne neuen
Suchlauf), die Seite im Browser also einfach neu laden.

## Bekannte Einschränkung: Immowelt

Immowelts Detailseiten (`/expose/...`) sind durch einen DataDome-Bot-Schutz gesperrt (HTTP 403, live verifiziert am 2026-09-23 – gleiche Kategorie Sperre wie ImmoScout24). Der Adapter liest deshalb nur Daten aus der Trefferliste: Nebenkosten/Kaution stehen nicht zur Verfügung, und die angezeigte Kaltmiete wird konservativ als Warmmiete-Proxy fürs Hard-Gate verwendet (siehe Kommentar in `adapters/immowelt.py`). Dadurch geht kein echter Treffer verloren, aber Inserate mit hohen Nebenkosten können knapp über der 650€-Grenze liegen und müssen manuell aussortiert werden.

## Suchlauf starten

```bash
python run.py
```

Ergebnis: `dashboard/index.html` (im Browser öffnen), plus Terminal-Zusammenfassung
der neuen Treffer und etwaiger Fehler pro Quelle.

## Tägliche Suche mit Mitteilung

Einschalten, ohne Uhrzeit um 08:00 Uhr:

```bash
starter/automatik.sh an 08:00
```

Findet der Lauf neue passende Wohnungen, zeigt macOS eine Mitteilung. Ausschalten:

```bash
starter/automatik.sh aus
```

Ob die Suche eingeschaltet ist, steht im Dashboard und hier:

```bash
starter/automatik.sh status
```

- Schläft der Mac zur eingestellten Zeit, holt macOS den Lauf nach dem Aufwachen nach.
  Ist der Mac ausgeschaltet, fällt der Lauf aus.
- Das Protokoll steht in `data/automatik.log`.
- Kommt keine Mitteilung an: Systemeinstellungen → Mitteilungen → „Skripteditor“ erlauben.
- Hast du den Projektordner verschoben oder umbenannt, schalte die Suche dort neu ein.

## Aktueller Stand

- ✅ Quellen: VLW eG, BGL (Genossenschaften), LWB (Gesellschaft), Immowelt (Portal), Kleinanzeigen (E-Mail-Suchauftrag)
- ⏳ Bewusst ausgelassen: ImmoScout24 (CDN-Bot-Sperre), WG Kontakt eG (eigene Wohnungssuche aktuell offline)
- ✅ Tägliche Suche mit Mac-Mitteilung, erkennt nicht mehr angebotene Wohnungen (VLW, BGL, LWB)
- ✅ Follow-up-Tracking (`track.py`) + Apple-Calendar-Integration
- ✅ Cockpit-App mit Dashboard, Suche, Suchergebnissen, Follow-up, Verlauf und Profil & Unterlagen
- ✅ Scoring über `wohnung-scoring-engine/` (Kriterien und Gewichtung konfigurierbar)

## Datenschutz und eigene Konfiguration

Persönliche Daten bleiben lokal: `data/`, `.env` und lokale Konfigurationen
werden nicht versioniert. Die Scoring-Kriterien sind neutrale Beispielwerte und
liegen in `wohnung-scoring-engine/kriterien.yaml` (Kriterien) und
`wohnung-scoring-engine/scoring_config.yaml` (Gewichtung und Schwellen).

Für den optionalen Gmail-Verlauf vor dem Start setzen:

```bash
export APARTMENT_HUNTER_EMAIL="suchende@example.com"
export APARTMENT_HUNTER_GMAIL_SERVER="mcp__gmail"
export APARTMENT_HUNTER_ORDNER="$HOME/Wohnungssuche"
```

Der Servername muss zur eigenen Gmail-Connector-Konfiguration passen.
Der macOS-Starter fragt nach dem lokalen Projektordner.
