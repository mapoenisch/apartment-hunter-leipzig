"""Mitteilungen von macOS, oben rechts am Bildschirm."""
import subprocess

SKRIPT = ("on run argv", "display notification (item 2 of argv) with title (item 1 of argv)", "end run")


def melde(titel: str, text: str) -> None:
    """Zeigt eine Mitteilung. Titel und Text gehen als Argumente hinein, nie in den
    Skripttext: So können Anführungszeichen im Text keinen Befehl auslösen."""
    befehl = ["osascript"]
    for zeile in SKRIPT:
        befehl += ["-e", zeile]
    try:
        subprocess.run([*befehl, titel, text], capture_output=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired) as exc:  # Der Suchlauf selbst war erfolgreich
        print(f"Mitteilung nicht möglich: {exc}")
