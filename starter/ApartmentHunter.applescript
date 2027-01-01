-- Startet das ApartmentHunter-Cockpit. Bauen: starter/baue_app.sh
-- baue_app.sh setzt den Projektordner anstelle des Platzhalters ein.
set projektOrdner to "__PROJEKT__"
set startSkript to projektOrdner & "/starter/start_cockpit.sh"
try
	do shell script "/bin/test -f " & quoted form of startSkript
on error
	display dialog "Der Projektordner wurde verschoben. Führe im neuen Ordner starter/baue_app.sh aus." with title "ApartmentHunter" buttons {"OK"} default button "OK" with icon caution
	return
end try
try
	do shell script "/bin/bash " & quoted form of startSkript
on error meldung
	display dialog meldung with title "ApartmentHunter" buttons {"OK"} default button "OK" with icon caution
end try
