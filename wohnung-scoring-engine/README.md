# Wohnung-Scoring-Engine

## Entscheidungen

- **Hard Gate:** Nur die Kaltmiete-Obergrenze (500 €) schließt sofort aus. Alle anderen
  Kriterien fließen gewichtet ins Scoring ein (von Marc am 2026-09-22 explizit so festgelegt).
- **Formel:** Alle Dimensionen außer dem Stadtteil-Modifier werden auf eine Skala von
  0-100 normalisiert (raw_sum / max_raw * 100). Der Stadtteil-Modifier (-5 bis +8) wird
  danach additiv angewendet und auf [0, 100] geklemmt. So bleibt der Stadtteil-Einfluss
  klein und "nicht zu extrem", wie von Marc gefordert.
- **Gewichte (max_points in scoring_config.yaml):** Claude-Vorschlag, da Marc nur die
  Stadtteil-Regel und die Auswahl der Faktoren selbst vorgegeben hat. Größe/Zimmerzahl
  wiegt am schwersten (20 Punkte), da es das einzige explizit genannte Kernkriterium
  neben der Miete ist. Alle Gewichte sind über `scoring_config.yaml` ohne Code-Änderung
  anpassbar.
- **Inserat-Frische:** Da die VLW-Website kein Erstinserat-Datum veröffentlicht, wird
  ersatzweise das Datum verwendet, an dem *wir* das Inserat zuerst gesehen haben
  (`gefunden_am`). Bekannte Einschränkung: Wenn ein Inserat schon vor dem ersten
  Suchlauf online war, wird es fälschlich als "frisch" bewertet.
- **Genossenschaftsanteil bei Nicht-Genossenschaften:** Da diese Dimension für
  Gesellschafts-/Privatinserate nicht anwendbar ist, wird ein neutraler Mittelwert
  (halbe Punktzahl) vergeben, statt die Dimension zu benachteiligen oder zu bevorzugen.
- **Ausstattung:** Wird per Keyword-Suche im Freitext (Beschreibung + "Bad"-Feld)
  erkannt, da die VLW-Website keine strukturierten Ausstattungs-Flags pro Inserat
  liefert (nur als Filter-UI-Optionen, nicht als Datenfeld je Angebot). Bekannte
  Einschränkung: Erkennt nur, was explizit im Text erwähnt wird.

## Bekannte Grenzen

- Stadtteil-Modifier deckt nur die Stadt Leipzig ab (aus `appartment_hunter Stadtteile.md`).
  Umland-Gemeinden (z. B. Schkeuditz, Taucha) bekommen aktuell den Neutralwert 0, da
  Marc dafür keine Präferenz genannt hat.
- WBS-Bonus wird nur vergeben, wenn `wbs_pflicht` per Keyword-Suche im Text erkannt
  wurde – nicht jede Quelle kennzeichnet das strukturiert.

## Integration

`score_listing()` wird aus `run.py` für jedes aktive Listing aus der Datenbank
aufgerufen (siehe Task 6 im Implementierungsplan).
