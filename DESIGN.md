---
name: ApartmentHunter
description: Lokales Cockpit für die eigene Wohnungssuche in Leipzig – ruhig, dicht, verlässlich.
world: haus-und-hof
colors:
  kalk: "#f3eee6"
  papier: "#faf7f1"
  kalk-tief: "#ede6da"
  fuge: "#e2d9cb"
  fuge-kraeftig: "#cbbfa9"
  feldrand: "#958771"
  tinte: "#2a2420"
  grauton: "#6a6156"
  waldgruen: "#1f3d33"
  waldgruen-hell: "#e3eae4"
  hero-gruen: "#1b362d"
  messing: "#b08a4a"
  messing-schrift: "#7d5f2a"
  moos: "#3e6b4f"
  moos-hell: "#e1ede3"
  eiche: "#8c5b22"
  eiche-hell: "#f3e7d3"
  terrakotta: "#a2452f"
  terrakotta-hell: "#f3e1db"
  patina: "#4a6b7a"
  patina-hell: "#e2ebee"
  nacht: "#121713"
  nacht-flaeche: "#1a201b"
  salbei: "#7fa893"
  messing-nacht: "#d2ae6b"
typography:
  display:
    fontFamily: "Source Serif 4, Georgia, Iowan Old Style, serif"
    fontSize: "30px"
    fontWeight: 500
    lineHeight: 1.1
    letterSpacing: "-0.02em"
  headline:
    fontFamily: "Source Serif 4, Georgia, serif"
    fontSize: "24px"
    fontWeight: 500
    letterSpacing: "-0.015em"
  title:
    fontFamily: "Source Serif 4, Georgia, serif"
    fontSize: "18px"
    fontWeight: 500
    letterSpacing: "-0.015em"
  body:
    fontFamily: "Hanken Grotesk, ui-sans-serif, -apple-system, system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 400
    lineHeight: 1.5
  label:
    fontFamily: "Hanken Grotesk, ui-sans-serif, system-ui, sans-serif"
    fontSize: "11px"
    fontWeight: 650
    letterSpacing: "0.12em"
  mono:
    fontFamily: "JetBrains Mono, ui-monospace, Menlo, monospace"
    fontSize: "12px"
    lineHeight: 1.5
rounded:
  klein: "8px"
  feld: "9px"
  zeile: "12px"
  karte: "16px"
  hero: "18px"
  pille: "99px"
spacing:
  eng: "8px"
  standard: "14px"
  karte: "20px"
  abschnitt: "24px"
components:
  button-primary:
    backgroundColor: "{colors.waldgruen}"
    textColor: "{colors.kalk}"
    rounded: "{rounded.feld}"
    padding: "8px 14px"
  button-secondary:
    backgroundColor: "{colors.papier}"
    textColor: "{colors.tinte}"
    rounded: "{rounded.feld}"
    padding: "8px 14px"
  button-soft:
    backgroundColor: "{colors.waldgruen-hell}"
    textColor: "{colors.waldgruen}"
    rounded: "{rounded.feld}"
    padding: "8px 14px"
  button-danger:
    backgroundColor: "{colors.terrakotta}"
    textColor: "{colors.kalk}"
    rounded: "{rounded.feld}"
    padding: "8px 14px"
  input:
    backgroundColor: "{colors.papier}"
    textColor: "{colors.tinte}"
    rounded: "{rounded.feld}"
    padding: "8px 11px"
  card:
    backgroundColor: "{colors.papier}"
    rounded: "{rounded.karte}"
    padding: "20px"
  hero:
    backgroundColor: "{colors.hero-gruen}"
    textColor: "{colors.kalk}"
    rounded: "{rounded.hero}"
    padding: "20px"
  chip:
    backgroundColor: "{colors.kalk-tief}"
    textColor: "{colors.grauton}"
    rounded: "{rounded.pille}"
    padding: "3px 10px"
  nav-item-active:
    backgroundColor: "{colors.waldgruen-hell}"
    textColor: "{colors.waldgruen}"
    rounded: "{rounded.zeile}"
    padding: "8px 10px"
  score-mini:
    backgroundColor: "{colors.moos-hell}"
    textColor: "{colors.moos}"
    rounded: "{rounded.klein}"
    height: "26px"
---

# Design System: ApartmentHunter

## Overview

**Creative North Star: "Der Leipziger Altbau"**

Das Cockpit fühlt sich an wie eine sanierte Gründerzeitwohnung: Kalkputz als Grund, Eichendielen-Wärme, dunkelgrüne Fensterläden, Messingbeschläge. Die Wohnungssuche ist anstrengend genug. Die Oberfläche bleibt deshalb ruhig, warm und verlässlich und ist trotzdem für dichte Arbeit gebaut: Tabellen, Formulare, Fristen.

Es ist ein Werkzeug (Operate), keine Bühne. Ausdruck entsteht über Material und Typografie: Serifen-Überschriften auf Papiergrund, ein einziges tiefgrünes Feld als Begrüßung, Messing nur als feine Linie und Beschriftung. Bewegung ist knapp und zweckgebunden. Sie bestätigt Druck, zeigt Ein- und Ausgänge und bleibt bei häufigen Aktionen weg.

Hell und Dunkel sind gleichwertig. Dunkel heißt „Nachtgrün“ und wird nicht invertiert: Waldgrün wird zu Salbei, Messing wird heller, der Hero bleibt ein tiefgrünes Feld.

**Key Characteristics:**
- Warmer Kalk- und Papiergrund, Waldgrün als einzige Hauptfarbe, Messing als Akzent
- Serif (Source Serif 4) für Überschriften und wichtige Zahlen, Grotesk (Hanken Grotesk) für die Bedienung
- Weiche Rundungen, feine Linien, Schatten mit Versatz und Unschärfe
- Alle Texte ≥ 4,5:1, Eingaberahmen und Fokusring ≥ 3:1, in beiden Modi
- Deutsche, direkte Sprache: Knöpfe benennen ihre Aktion („Suchlauf starten“)

## Colors

Erdige, gedämpfte Altbau-Palette: ein dunkles Grün führt, Messing begleitet, Statusfarben sind Naturtöne statt Signalfarben.

### Primary
- **Waldgrün** (`--accent`): Primärknöpfe, aktive Navigation, Links, Auswahl, Fortschritt in der Score-Aufschlüsselung. Im Dunkelmodus wird es zu **Salbei**.
- **Hero-Grün** (`--hero-bg`): nur für das Begrüßungsfeld im Dashboard. Es ist ein eigenes Token, damit der helle Text dort in beiden Modi lesbar bleibt.

### Secondary
- **Messing** (`--accent-2`): Haarlinie am Hero, Badge „Termine“, erledigte Schritte. Nie als Schrift auf hellem Grund.
- **Messing-Schrift** (`--accent-2-text`): die abgedunkelte Variante für Text (Navigationsgruppen) und den Fokusring.

### Tertiary (Status)
- **Moos** (`--ok`), **Eiche** (`--warn`), **Terrakotta** (`--bad`), **Patina** (`--info`): je mit heller Fläche (`*-soft`) für Chips, Score-Marken und Hinweise. Statusbalken und Legende im Dashboard nutzen dieselben Tokens, damit sie im Dunkelmodus mitziehen.

### Neutral
- **Kalk** (`--bg`): Seitengrund, darüber ein sehr leichter Messing-Schimmer oben rechts.
- **Papier** (`--surface`): Karten, Dialoge, Eingabefelder.
- **Kalk tief** (`--surface-2`): Tabellenköpfe, Chips, Log-Flächen.
- **Fuge** (`--line`) und **Fuge kräftig** (`--line-strong`): Trennlinien und Knopfrahmen.
- **Feldrand** (`--line-input`): Rahmen von Eingabefeldern (≥ 3:1).
- **Tinte** (`--text`) und **Grauton** (`--muted`): Fließtext und Nebentext.

### Named Rules
**The Messing-ist-Beschlag Rule.** Messing schmückt Kanten und kleine Marken. Flächen und Fließtext bekommen es nie. Wo Messing Text trägt, nimm `--accent-2-text`.

**The Token-statt-Hex Rule.** Farben in JavaScript (Statusbalken, Legende) sind `var(--…)`, nie feste Hex-Werte. Nur so funktioniert der Dunkelmodus.

## Typography

**Display Font:** Source Serif 4 (mit Georgia, Iowan Old Style)
**Body Font:** Hanken Grotesk (mit dem System-Sans)
**Label/Mono Font:** JetBrains Mono bzw. `ui-monospace` für Protokolle und Platzhalter

**Character:** Eine ruhige Buchserife für Überschriften und Zahlen trifft auf eine freundliche, klare Grotesk für alles Bedienbare. Beide sind variabel und liegen lokal in `app/fonts/`.

### Hierarchy
- **Display** (500, 30px, 1.1, −0,02em): Seitentitel in der Kopfzeile; mobil 24px.
- **Headline** (500, 24px): Begrüßung im Hero.
- **Title** (500, 18px): Kartenüberschriften, Dialogtitel.
- **Body** (400, 14px, 1.5): Fließtext und Bedienung; Eingaben 13,5px.
- **Label** (650, 11px, 0,12–0,14em, Versalien): Tabellenköpfe und Navigationsgruppen. Feldbeschriftungen nutzen 12px/600 ohne Versalien.
- **Zahlen**: Kennzahlen und Score in der Serife mit `tabular-nums`; Tabellen grundsätzlich tabellarische Ziffern.

### Named Rules
**The Serife-für-Gewicht Rule.** Was Bedeutung trägt (Titel, Kennzahl, Score), steht in der Serife. Alles, was man anklickt, steht in der Grotesk.

## Layout

Zweispaltig: Seitenleiste mit 252px (`--sidebar-breite`), daneben die Hauptspalte mit 34px Rand. Die Kopfzeile klebt oben (sticky) und hält Titel und Seitenaktionen wie „Profil speichern“ immer erreichbar. Einstellungsseiten teilen sich 1,5 : 1, und die rechte Spalte klebt unter der Kopfzeile.

Rhythmus: 8px innerhalb von Gruppen, 14px zwischen Feldern, 18px zwischen Karten, 20px Innenabstand in Karten.

Umbrüche:
- **1150px**: Raster und Einstellungsspalten werden einspaltig, nichts klebt mehr.
- **820px**: Die Seitenleiste wird zur Schublade (270px) mit Schleier, die Kopfzeile bricht um, Formulare werden einspaltig, Kennzahlen stehen als drei schmale Zellen nebeneinander, Wohnungszeilen brechen um.

## Elevation & Depth

Hybrid aus Tonstufen und weichen Schatten. Karten liegen mit einem flachen Doppelschatten auf dem Kalkgrund. Was über der Seite schwebt (Dialoge, Toasts, Auswahlleiste, mobile Schublade), bekommt den hohen Schatten.

### Shadow Vocabulary
- **Aufliegen** (`--shadow`: `0 1px 2px rgba(42,36,32,.05), 0 10px 30px rgba(42,36,32,.07)`): Karten.
- **Schweben** (`--shadow-hoch`: `0 2px 6px rgba(42,36,32,.08), 0 24px 60px rgba(42,36,32,.22)`): Dialoge, Toasts, Auswahlleiste, Schublade.

### Named Rules
**The Keine-Karte-in-der-Karte Rule.** Innerhalb einer Karte sind Zeilen keine Kästen. Sie werden durch Haarlinien getrennt.

## Shapes

Weich, aber nicht verspielt. Karten haben 16px Radius, der Hero 18px, Dialoge ebenfalls 18px. Zeilen und Tabellenrahmen haben 12px, Knöpfe und Felder 9px, Score-Marken 8px. Chips, Badges und Schalter sind Pillen. Rahmen sind immer vollständig und 1px stark. Akzente kommen über Flächen oder Haarlinien, nie über einseitige Balken.

## Components

### Buttons
- **Shape:** sanft gerundet (9px), 8px × 14px, klein 5px × 10px.
- **Primary:** Waldgrün mit Kalk-Schrift. Eine Primäraktion pro Bereich.
- **Secondary:** Papier mit kräftiger Fuge als Rahmen. **Soft:** Waldgrün-hell ohne Rahmen (Seitenleiste). **Gefahr:** Terrakotta, nur in Bestätigungsdialogen.
- **Hover / Active:** Rahmen wird Waldgrün, der Primärknopf hellt leicht auf (nur bei Maus). Beim Drücken `scale(.97)` in 140ms mit `--ease-out`.
- **Icon-Knöpfe:** 36px; klein 32px mit unsichtbarer Trefferfläche von 44px. Immer mit `aria-label`.

### Chips
- **Style:** Pille, 11px/600, helle Statusfläche mit Statusschrift. Neutral: Kalk tief mit Grauton.
- **Verwendung:** Status, WBS, Quelle des Termins, „+… € über KdU“ (Terrakotta).

### Cards / Containers
- **Corner Style:** 16px.
- **Background:** Papier mit 1px Fuge und dem Schatten „Aufliegen“, 20px Innenabstand.
- **Hero:** Hero-Grün, Kalk-Schrift, Messing-Haarlinie innen. Beim ersten Start zeigt er drei nummerierte Schritte statt Zahlen.
- **Kennzahlen:** eine Leiste mit drei Zellen, getrennt durch Linien. Keine Einzelkarten.

### Inputs / Fields
- **Style:** Papier, 1px Feldrand, 9px Radius, 13,5px Text. Platzhalter im Grauton. Schreibgeschützte Felder haben Kalk tief als Grund.
- **Focus:** Rahmen Waldgrün plus 3px Waldgrün-Schein mit 18 %.
- **Gruppen:** Von–bis-Paare sind `fieldset` mit `legend`. Jedes Feld hat ein eigenes `aria-label`.
- **Fehlt / ungespeichert:** Fehlende Felder bekommen Eiche-hell als Fläche. Ungespeicherte Formulare zeigen „Nicht gespeichert“ in Eiche.
- **Schalter:** 42 × 24px, Knopf gleitet in 180ms mit `--ease-out`.

### Navigation
- **Style:** Gruppenlabel in Messing-Schrift (11px, Versalien), Einträge 13,5px mit Linien-Icons (1,9px Strich).
- **Aktiv:** `aria-current="page"` mit Waldgrün-hell als Fläche und Waldgrün als Schrift.
- **Mobil:** Schublade von links in 300ms mit `--ease-drawer`. Schließt per Escape, Schleier oder Navigation. Geschlossen ist sie nicht fokussierbar.

### Tabelle (Signature)
Tabellenköpfe sind Knöpfe mit `aria-sort` und einem kleinen Dreieck als Pfeil. Die erste Spalte ist eine Mehrfachauswahl. Ausgewählte Zeilen bekommen Waldgrün-hell, und unten erscheint eine dunkle Auswahlleiste für Sammelaktionen. Aussortierte Zeilen sind auf 60 % abgeblendet und nennen ihren Grund.

### Score-Erklärung (Signature)
Die Score-Marke ist ein Knopf. Er öffnet einen Dialog mit einer Zeile pro Baustein: Name, Erklärung, Balken (`scaleX`) und „erreicht / möglich“. Darunter steht die Rechnung inklusive Stadtteil-Bonus.

### Dialoge & Toasts
- **Dialog:** natives `<dialog>`, Papier, 18px. Er erscheint mit Opacity und `scale(.96 → 1)` in 200ms und verschwindet schneller (140ms). Der Ursprung bleibt mittig.
- **Bestätigen:** eigener schmaler Dialog (440px) statt `window.confirm`. Der Fokus liegt auf „Abbrechen“.
- **Toast:** Waldgrün (Fehler: Terrakotta), unten rechts, optional mit Aktion („Rückgängig“) und Schließen-Knopf. Bei Hover und im Hintergrund-Tab pausiert er. Fehler stehen 10s und werden zusätzlich als Alert vorgelesen.

## Do's and Don'ts

### Do:
- **Do** Farben nur über Tokens setzen, auch in JavaScript (`var(--ok)` statt Hex).
- **Do** Bewegung nur über `transform`/`opacity`, mit `--ease-out` (`cubic-bezier(.23,1,.32,1)`) bei Ein- und Ausgängen und `--ease-drawer` (`cubic-bezier(.32,.72,0,1)`) bei der Schublade. UI bleibt unter 300ms.
- **Do** Hover-Effekte in `@media (hover: hover) and (pointer: fine)` kapseln.
- **Do** bei `prefers-reduced-motion` die Positionsbewegung entfernen und Fades behalten.
- **Do** eine Aktion überall gleich benennen („Suchlauf starten“) und änderbare Aktionen mit „Rückgängig“ anbieten.
- **Do** Dokument-Vorschauen (Bewerbungsmappe) weiß lassen, sie stehen für Papier.

### Don't:
- **Don't** Verlaufstext, dekorativen Glow oder einseitige Akzentbalken an gerundeten Boxen.
- **Don't** Karten in Karten. Zeilen in Karten trennen sich durch Linien.
- **Don't** Messing (`--accent-2`) als Textfarbe auf hellem Grund, denn das sind nur 2,8:1.
- **Don't** Tastaturaktionen animieren oder Hover ohne Medienabfrage.
- **Don't** Emoji oder Unicode-Zeichen als Icons; Icons sind Linien-SVGs mit 1,9px Strich.
- **Don't** `window.confirm()` oder `alert()`. Nutze den eigenen Bestätigungsdialog.
