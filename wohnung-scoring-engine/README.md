# Wohnung-Scoring-Engine

`kriterien.yaml` enthält neutrale Beispielwerte. Persönliche Kriterien gehören in
`config/local_kriterien.yaml` (vom Git ausgeschlossen).

Die Warmmiete bildet die Ausschlussgrenze. Größe, Zimmer, Ausstattung und weitere
Faktoren ergeben den Score. Stadtteil-Gewichte sind standardmäßig neutral;
ein WBS-Bonus ist standardmäßig deaktiviert. Die Tests verwenden synthetische
Kriterien unabhängig von persönlichen Einstellungen.
