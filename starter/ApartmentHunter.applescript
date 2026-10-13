-- Startet das ApartmentHunter-Cockpit. Bauen: starter/baue_app.sh
set projectPath to POSIX path of (choose folder with prompt "ApartmentHunter-Projektordner auswählen")
do shell script "/bin/bash " & quoted form of (projectPath & "starter/start_cockpit.sh")
