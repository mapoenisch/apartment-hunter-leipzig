# Apartment Hunter Leipzig – Design-Spec

Datum: 2026-09-22
Status: Vom Nutzer freigegeben, bereit für Implementierungsplanung

## 1. Ziel

Automatisierung der Wohnungssuche in und um Leipzig für Marc Poenisch. Drei Kernbausteine:

1. Anbindung an Such-Portale, Wohnungsgenossenschaften/-gesellschaften und weitere Quellen
2. Scoring-Engine zur Bewertung/Ranking gefundener Inserate
3. Automatisierte Suchläufe mit manuellem Trigger

Ergänzt um einen vierten Baustein, der sich während der Klärung als notwendig herausgestellt hat:

4. Follow-up-Tracking (Bewerbungsstatus je Inserat) inkl. Kalender-Eintrag für Besichtigungstermine

## 2. Getroffene Entscheidungen

| Thema | Entscheidung |
|---|---|
| Technische Umsetzung | Eigenständiges Python-Skript, lokal auf dem Mac. Kein Server, kein dauerhaft laufender Prozess. |
| Trigger | Manueller CLI-Aufruf (`python run.py`), kein automatischer Scheduler. |
| Ausgabe/Ansicht | Lokale, statisch generierte HTML-Seite (Dashboard), nach jedem Lauf neu gebaut. Kein Push, keine Benachrichtigung. |
| Hartes Ausschlusskriterium | Nur die Warmmiete-Obergrenze (650 €, Stand 2026-09-22 — ursprünglich Kaltmiete/500 €, siehe §4.4). Alles andere fließt gewichtet ins Scoring. |
| Genossenschaften | Uneingeschränkt einbezogen (inkl. Pflicht-Genossenschaftsanteile). |
| WBS-Status | Marc besitzt bereits einen gültigen WBS → WBS-pflichtige Wohnungen bekommen einen Score-Bonus (weniger Konkurrenz). |
| Entfernungsberechnung | Nicht relevant, kein fester Referenzort. |
| Follow-up-Tracking | Separater CLI-Befehl (`track.py`), kein Webserver, kein Klick-Interface. |
| Kalender-Integration | Apple Calendar (iCloud), lokal über AppleScript – kein Cloud-Login/OAuth nötig. |
| Repository | Privates GitHub-Repo `mapoenisch/apartment-hunter-leipzig`. |

## 3. Recherche: Anbindungsmöglichkeiten (Baustein 1)

- **ImmoScout24 / Immowelt**: Offizielle APIs existieren nur als B2B-Partner-API für Makler/Wohnungsunternehmen, für private Einzelsuche nicht zugänglich. Einziger praktikabler Weg: Scraping der öffentlichen Ergebnisseiten. Verstößt gegen die AGB, ist aber für private, nicht-kommerzielle Nutzung in moderater Frequenz eine zivilrechtliche Grauzone mit geringem praktischen Risiko (schlimmstenfalls IP-Sperre). Genau dieser Ansatz wird seit Jahren vom aktiv gepflegten Open-Source-Projekt [flathunter](https://github.com/flathunters/flathunter) gefahren.
- **WG-Gesucht**: robots.txt blockiert nur Konto-/API-Unterseiten, nicht die Suchergebnisseiten selbst – Scraping technisch unauffällig.
- **Kleinanzeigen**: Kein RSS/API mehr (bewusst abgeschafft, aktive Scraper-Abwehr), aber nativer **E-Mail-Suchauftrag** vorhanden. Wird über IMAP ausgelesen statt gescraped → kein rechtliches Risiko für diese Quelle.
- **Genossenschaften/Wohnungsgesellschaften** (LWB, VLW eG, WBG Kontakt, BGL, WOGETRA, …): eigene, meist simple Angebotsseiten ohne Anti-Bot-Schutz. Risikoarmes Scraping. Manche nutzen dieselbe Software (z. B. „ImmoMio"), was Adapter teilweise wiederverwendbar macht.

**Gewählter Ansatz: Hybrid-Adapter-Architektur** (siehe Abschnitt 4.1).

## 4. Architektur

Ein lokales Python-Projekt mit klar getrennten Bausteinen: Adapter holen Rohdaten je Quelle, ein Normalizer bringt sie in ein einheitliches Format, die Scoring-Engine bewertet, eine SQLite-Datenbank hält den Zustand, ein Dashboard-Generator baut daraus eine statische HTML-Seite. Alles wird durch einen manuellen CLI-Befehl ausgelöst.

```
Trigger (CLI: run.py)
  → je Quelle: Adapter.fetch_listings()
  → Normalizer (Rohdaten → einheitliches Listing-Objekt)
  → Deduplizierung gegen SQLite-DB (nach externer ID/Link)
  → Scoring-Engine.score() für neue/aktualisierte Listings
  → DB-Schreibvorgang (Status="neu" für neue Treffer)
  → Dashboard-Generator liest DB → schreibt dashboard/index.html
  → Terminal-Kurzzusammenfassung (Anzahl neuer Treffer, Top 5, Fehler je Quelle)
```

### 4.1 Source-Adapter (`adapters/`)

Gemeinsames Interface: `fetch_listings() -> List[RawListing]`

- `immoscout24.py`, `immowelt.py`, `wggesucht.py` – HTML-Scraping der Ergebnisseiten, moderates Intervall, Rate-Limiting, realistische User-Agents
- `kleinanzeigen_mail.py` – IMAP-Abruf des nativen Kleinanzeigen-Suchauftrags, Parsing der Alert-Mails
- `genossenschaften/` – ein Adapter-Modul je Gesellschaft. Start: `lwb.py`, `vlw_eg.py`, `wg_kontakt.py`, `bgl.py`. Weitere aus der bestehenden Liste (`appartment_hunter Liste Wohnungsgesellschaften.md`) iterativ ergänzbar.

### 4.2 Normalisiertes Datenmodell

`Listing`: id, quelle, titel, adresse, stadtteil, kaltmiete, nebenkosten, warmmiete, kaution, groesse_m2, zimmer, ausstattung (Tags), vermietertyp (privat/gesellschaft/genossenschaft), genossenschaftsanteil_eur (optional), wbs_pflicht (bool), erstinserat_datum, link, gefunden_am, status, score, score_details.

### 4.3 Speicherung

Lokale SQLite-Datenbank (`data/apartment_hunter.db`, nicht versioniert). Begründung gegenüber CSV/JSON: sauberere Deduplizierung über mehrere Läufe hinweg und persistenter Status je Inserat.

### 4.4 Scoring-Engine (`wohnung-scoring-engine/`)

Struktur nach etabliertem Muster (Config und Logik getrennt, siehe `agora-scoring-engine/` als Vorlagenkonzept):

```
wohnung-scoring-engine/
├── README.md            ← Entscheidungen, Begründungen, bekannte Grenzen
├── kriterien.yaml        ← Zielwerte (Wunschgröße, Zimmerzahl, bevorzugte Stadtteile, Mietobergrenze)
├── scoring_config.yaml   ← Gewichte, Schwellen, Tiers
├── scoring_engine.py     ← Logik
└── test_listings.json    ← 5–8 Beispiel-Inserate für Pflicht-Testlauf, inkl. 1 Ausschlussfall
```

**Hard Gate:** Warmmiete über Obergrenze (650 €) → sofortiger Ausschluss (Status „aussortiert"), kein weiteres Scoring. **Nachtrag 2026-09-22:** Diese Zeile war ursprünglich mehrdeutig ("Kaltmiete/Warmmiete") und widersprach der Entscheidungstabelle in §2, die nur die Kaltmiete (500 €) nannte. Marc hat sich nach Abschluss der MVP-Implementierung explizit für Warmmiete als hartes Kriterium entschieden und die Obergrenze auf 650 € angehoben (Warmmiete schließt Nebenkosten/Heizkosten ein, die bei Kaltmiete-Vergleich sonst unberücksichtigt blieben).

**Weiche Faktoren (Gewichte werden im Implementierungsplan konkretisiert und sind über `scoring_config.yaml` änderbar):**

- Stadtteil-Präferenz (aus `appartment_hunter Stadtteile.md`)
- Größe/Zimmerzahl-Nähe zum Wunschwert
- Ausstattung (Balkon, Aufzug, Einbauküche, Keller, …)
- Genossenschaftsanteil-Höhe (niedriger = besser)
- Vermietertyp: privater Vermieter = Bonus
- WBS-Pflicht = Bonus (Marc hat WBS → weniger Konkurrenz)
- Inserat-Frische (jünger = besser, abfallende Kurve nach Tagen online)
- Nebenkosten-Höhe (niedriger = besser)

Jedes Inserat erhält einen Score 0–100 sowie eine nachvollziehbare Score-Breakdown, die im Dashboard angezeigt wird.

### 4.5 Trigger & Follow-up-Tracking

- `python run.py` – kompletter Suchlauf wie in 4.0 beschrieben.
- `python track.py <listing_id> <status> [--termin "DD.MM.YYYY HH:MM"]` – setzt den Status eines Inserats (z. B. `beworben`, `besichtigung`, `abgesagt`, `zugesagt`). Bei `besichtigung` mit `--termin` wird automatisch ein Termin im Apple Calendar (iCloud) angelegt, lokal über AppleScript (`calendar_integration.py`) – kein Cloud-Login nötig.

### 4.6 Dashboard

Statische HTML-Seite (`dashboard/index.html`), nach jedem Lauf aus der DB neu generiert. Sortiert nach Score absteigend, client-seitig filter-/sortierbar (reines JS, kein Server). Spalten: Score, Titel/Adresse, Stadtteil, Miete, Größe, Quelle, Status, Link zum Originalinserat, Fund-Datum.

## 5. Fehlerbehandlung

Jeder Adapter läuft isoliert in try/except – schlägt eine Quelle fehl (Layout geändert, blockiert, Timeout), läuft der Rest des Suchlaufs normal weiter. Fehler werden im Terminal und als Warnhinweis im Dashboard angezeigt, statt den gesamten Lauf abzubrechen.

## 6. Testing

- Unit-Tests für die Scoring-Engine mit den festen Beispiel-Inseraten aus `test_listings.json` (Pflicht-Testlauf vor Live-Betrieb, wie im etablierten Scoring-Engine-Muster gefordert).
- Für Adapter ergänzend gespeicherte HTML-Snapshots als Regressionstest der Parser-Logik, da sich echte Portalstrukturen ändern können.

## 7. Vorhandene Grundlagen (bereits im Projektordner vorhanden, Basis für Implementierung)

- `appartment_hunter Portal-Übersicht.md` / `appartment_hunter Portal-Liste.xlsx` – Portal-Vergleich
- `appartment_hunter Liste Wohnungsgesellschaften.md` – Genossenschaften/Gesellschaften Leipzig + Umland
- `appartment_hunter Stadtteile.md` – vollständige Stadtteilliste Leipzig für die Stadtteil-Präferenz-Dimension

## 8. Offene Punkte für die Implementierungsplanung

- Konkrete Gewichte der Scoring-Faktoren (Startwerte + Begründung)
- Konkrete Zielwerte (Mietobergrenze, Wunschgröße/Zimmerzahl, bevorzugte Stadtteile) für `kriterien.yaml`
- Reihenfolge, in der die Genossenschaften-Adapter über die ersten vier hinaus ergänzt werden
- Zugangsdaten/Einrichtung des Kleinanzeigen-E-Mail-Suchauftrags und des IMAP-Postfachzugriffs
