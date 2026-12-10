# Sicherheitsrichtlinie

## Unterstützte Versionen

Dies ist ein persönliches Projekt ohne versionierte Releases. Sicherheitsupdates gibt es nur für den aktuellen Stand des `main`-Branches.

| Version | Unterstützt |
| ------- | ----------- |
| `main`  | ✅          |
| Ältere Commits | ❌   |

## Sicherheitslücke melden

Bitte melde Sicherheitslücken **nicht** über öffentliche Issues.

Nutze stattdessen die private Meldefunktion von GitHub:
**Security → Advisories → Report a vulnerability**
(`https://github.com/mapoenisch/apartment-hunter-leipzig/security/advisories/new`)

Bitte gib an:
- eine kurze Beschreibung der Lücke,
- die betroffene Datei oder Komponente (z. B. ein Adapter in `adapters/`),
- Schritte zur Reproduktion,
- mögliche Auswirkungen.

### Was dich erwartet
- Eine erste Rückmeldung erfolgt in der Regel innerhalb von **7 Tagen**.
- Wird die Meldung angenommen, arbeite ich an einem Fix und informiere dich über den Fortschritt.
- Wird sie abgelehnt, erhältst du eine kurze Begründung.
- Bitte veröffentliche Details erst, nachdem ein Fix verfügbar ist.

## Hinweise zu Zugangsdaten

Zugangsdaten (z. B. das Gmail-App-Passwort für den Kleinanzeigen-Adapter) gehören ausschließlich in `config/local_kleinanzeigen.yaml` und werden nicht committet. Falls du ein Secret im Repository entdeckst, melde es auf dem oben genannten Weg.

## Abhängigkeiten

Abhängigkeiten in `requirements.txt` werden über Dependabot überwacht.
declined, etc.
