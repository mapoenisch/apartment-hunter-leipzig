# ApartmentHunter – Product Truth

## What it is
Lokales Cockpit für eine persönliche Wohnungssuche in Leipzig. Eine einzelne Person
(Marc) betreibt es auf dem eigenen Mac; es läuft ohne Cloud und ohne Login unter
`http://127.0.0.1:8766`.

## Who uses it
Eine Person, die aktiv eine Mietwohnung sucht: Inserate von mehreren Portalen
erfassen, filtern, bewerten, Vermieter anschreiben, Termine organisieren,
Unterlagen bereithalten.

## Core jobs
1. **Finden** – Quellen an/aus, Suchkriterien (Ortsteile, Zimmer, Kalt-/Warmmiete,
   Verfügbarkeit, WBS) setzen, Suchlauf starten und live verfolgen.
2. **Sortieren** – Suchergebnisse als sortier-/filterbare Tabelle, Score je Inserat,
   Status setzen (neu, angefragt, Besichtigung, zugesagt, abgesagt, aussortiert).
3. **Bewerben** – Anfrage-Entwurf in Apple Mail öffnen, Follow-up-Termine pflegen,
   den Verlauf je Wohnung nachvollziehen.
4. **Organisieren** – Besichtigungstermine im Apple-Kalender „Wohnungssuche“,
   Import von PDF/PNG/JPG/EML mit Texterkennung über Apples Vision-Framework.
5. **Unterlagen** – Profil, Uploads je Kategorie, Bewerbungsmappe als ein PDF.

## Data & sources
- Portale: LWB, vonovia (VLW), BGL, Immowelt, Kleinanzeigen (Mail-Alert), weitere
  über `suche.py`/`adapters/`.
- Lokale SQLite-DB unter `data/apartment_hunter.db`, Einstellungen in
  `data/sucheinstellungen.json`, Profil/Unterlagen im Profilordner.
- Kalender-Integration lokal via AppleScript (kein Cloud-Login).

## Technical constraints
- Cockpit: Python-Standardbibliothek (`cockpit.py`, `http.server`), UI als
  statisches HTML/CSS/JS unter `app/`.
- Kein Build-Schritt, keine externen UI-Abhängigkeiten; Schriften werden lokal
  ausgeliefert.
- Läuft offline-fähig auf macOS; Apple Mail und Kalender sind Teil des Workflows.

## Success
Ein Suchlauf in wenigen Minuten: neue passende Wohnungen sehen, die richtigen
anschreiben, keinen Termin verpassen – und die Unterlagen sind griffbereit.
