#!/bin/bash
# Baut ~/Desktop/ApartmentHunter.app inkl. Icon neu.
set -e
cd "$(dirname "$0")"
TMP=$(mktemp -d)
CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
"$CHROME" --headless=new --disable-gpu --user-data-dir="$TMP/p" --default-background-color=00000000 \
  --window-size=1024,1024 --hide-scrollbars --screenshot="$TMP/icon.png" "file://$PWD/icon.html" >/dev/null 2>&1
mkdir "$TMP/icon.iconset"
for s in 16 32 128 256 512; do
  sips -z $s $s "$TMP/icon.png" --out "$TMP/icon.iconset/icon_${s}x${s}.png" >/dev/null
  sips -z $((s*2)) $((s*2)) "$TMP/icon.png" --out "$TMP/icon.iconset/icon_${s}x${s}@2x.png" >/dev/null
done
iconutil -c icns "$TMP/icon.iconset" -o "$TMP/applet.icns"
APP="$HOME/Desktop/ApartmentHunter.app"
rm -rf "$APP"
osacompile -o "$APP" ApartmentHunter.applescript
cp "$TMP/applet.icns" "$APP/Contents/Resources/applet.icns"
rm -f "$APP/Contents/Resources/Assets.car"
/usr/libexec/PlistBuddy -c "Delete :CFBundleIconName" "$APP/Contents/Info.plist" 2>/dev/null || true
codesign --force --deep -s - "$APP" >/dev/null 2>&1 || true
touch "$APP"
rm -rf "$TMP"
echo "Gebaut: $APP"
