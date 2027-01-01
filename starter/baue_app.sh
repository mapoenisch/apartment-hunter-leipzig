#!/bin/bash
# Baut ~/Desktop/ApartmentHunter.app inkl. Icon neu. Anderes Ziel: APP_ZIEL=/pfad/Name.app
set -e
cd "$(dirname "$0")"
PROJEKT="$(cd .. && pwd)"
ZIEL="${APP_ZIEL:-$HOME/Desktop/ApartmentHunter.app}"
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
APP="$TMP/ApartmentHunter.app"

# Projektordner fest eintragen (Backslash und Anführungszeichen für AppleScript maskiert).
PROJEKT="$PROJEKT" perl -pe 'BEGIN { $p = $ENV{PROJEKT}; $p =~ s/(["\\])/\\$1/g } s/__PROJEKT__/$p/g' \
  ApartmentHunter.applescript > "$TMP/app.applescript"
osacompile -o "$APP" "$TMP/app.applescript"

CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
if [ -z "$OHNE_ICON" ] && [ -x "$CHROME" ]; then
  "$CHROME" --headless=new --disable-gpu --user-data-dir="$TMP/p" --default-background-color=00000000 \
    --window-size=1024,1024 --hide-scrollbars --screenshot="$TMP/icon.png" "file://$PWD/icon.html" >/dev/null 2>&1
  mkdir "$TMP/icon.iconset"
  for s in 16 32 128 256 512; do
    sips -z $s $s "$TMP/icon.png" --out "$TMP/icon.iconset/icon_${s}x${s}.png" >/dev/null
    sips -z $((s*2)) $((s*2)) "$TMP/icon.png" --out "$TMP/icon.iconset/icon_${s}x${s}@2x.png" >/dev/null
  done
  iconutil -c icns "$TMP/icon.iconset" -o "$APP/Contents/Resources/applet.icns"
  rm -f "$APP/Contents/Resources/Assets.car"
  /usr/libexec/PlistBuddy -c "Delete :CFBundleIconName" "$APP/Contents/Info.plist" 2>/dev/null || true
fi
codesign --force --deep -s - "$APP" >/dev/null 2>&1 || true

# Erst jetzt die alte App ersetzen: Schlägt der Bau fehl, bleibt sie erhalten.
rm -rf "$ZIEL"
mv "$APP" "$ZIEL"
touch "$ZIEL"
echo "Gebaut: $ZIEL"
