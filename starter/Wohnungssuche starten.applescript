-- Startet einen Suchlauf ohne Terminal und öffnet danach das Dashboard.
-- Kompilieren: osacompile -o ~/Desktop/"Wohnungssuche starten.app" "starter/Wohnungssuche starten.applescript"

set projektPfad to POSIX path of (choose folder with prompt "ApartmentHunter-Projektordner auswählen")
set logPfad to projektPfad & "/data/letzter_lauf.log"

display notification "Das dauert ein paar Minuten. Das Dashboard öffnet sich danach von selbst." with title "Wohnungssuche läuft"

try
	set ausgabe to do shell script "export LANG=de_DE.UTF-8; cd " & quoted form of projektPfad & " && venv/bin/python run.py > data/letzter_lauf.log 2>&1; status=$?; cat data/letzter_lauf.log; exit $status"
on error
	display dialog "Der Suchlauf ist abgebrochen. Details stehen in:" & return & logPfad buttons {"Log öffnen", "OK"} default button "OK" with icon stop with title "Wohnungssuche"
	if button returned of result is "Log öffnen" then do shell script "open " & quoted form of logPfad
	return
end try

do shell script "open " & quoted form of (projektPfad & "/dashboard/index.html")

if ausgabe contains "Fehler bei folgenden Quellen" then
	set AppleScript's text item delimiters to "Fehler bei folgenden Quellen:"
	set fehlerTeil to text item 2 of ausgabe
	set AppleScript's text item delimiters to "Dashboard aktualisiert"
	set fehlerTeil to text item 1 of fehlerTeil
	set AppleScript's text item delimiters to ""
	display dialog "Suchlauf fertig, aber einzelne Quellen hatten Fehler:" & return & fehlerTeil buttons {"OK"} default button "OK" with icon caution with title "Wohnungssuche"
else
	display notification (paragraph 1 of ausgabe) with title "Wohnungssuche fertig"
end if
