#!/bin/sh
# One Voice Royale: macOS arm64 DMG (ajetaan Juhan Macilla bt-remote run build-one-voice-royale-mac macbook).
# Resepti: .github/workflows/release.yml build-macos-arm64 (GitHub Actions ei enaa kaytossa). Tulos: dmg_out/
set -eu
cd "$(dirname "$0")/.."
export BT_BUILD=1 MACOSX_DEPLOYMENT_TARGET="${MACOSX_DEPLOYMENT_TARGET:-12.0}"
VERSION=$(sed -n 's/^APP_VERSION = "\(.*\)"/\1/p' ai_voice_app.py | head -1)
[ -n "$VERSION" ] || { echo "APP_VERSION puuttuu"; exit 1; }
APP="One Voice Royale"
echo "== One Voice Royale $VERSION macOS build =="

python3 -m venv .venv-mac
. .venv-mac/bin/activate
python -m pip install --quiet --upgrade pip
pip install --quiet pyinstaller Pillow
pip install --quiet PyQt6 requests python-dotenv sounddevice numpy openai pyttsx3 edge-tts scipy deep-translator duckduckgo-search soco xmltodict
pip install --quiet pvporcupine || true
pip install --quiet faster-whisper || true

echo "== icns =="
rm -rf iconimage.iconset; mkdir -p iconimage.iconset
python - <<'PY'
from PIL import Image
img = Image.open('iconimage.ico')
for n, s in [('icon_16x16',16),('icon_16x16@2x',32),('icon_32x32',32),('icon_32x32@2x',64),('icon_128x128',128),('icon_128x128@2x',256),('icon_256x256',256),('icon_256x256@2x',512),('icon_512x512',512),('icon_512x512@2x',1024)]:
    img.resize((s, s), Image.LANCZOS).save(f'iconimage.iconset/{n}.png')
PY
iconutil -c icns iconimage.iconset -o iconimage.icns

echo "== PyInstaller =="
python -m PyInstaller --windowed --onedir --name "$APP" \
  --osx-bundle-identifier "com.onevoiceroyale.app" \
  --add-data "BluexDEV_logo.png:." --add-data "iconimage.ico:." --add-data "qt.conf:." \
  --runtime-hook rthook_macos.py \
  --hidden-import scipy.signal --hidden-import pyttsx3.drivers --hidden-import pyttsx3.drivers.nsss \
  --hidden-import PyQt6.sip --hidden-import xmltodict \
  --collect-all edge_tts --collect-all sounddevice --collect-all _sounddevice_data --collect-all certifi \
  --collect-all pyttsx3 --collect-all duckduckgo_search --collect-all faster_whisper --collect-all ctranslate2 \
  --collect-all soco --collect-all ifaddr \
  --icon iconimage.icns --noconfirm ai_voice_app.py

echo "== Info.plist + allekirjoitus =="
PLIST="dist/$APP.app/Contents/Info.plist"
/usr/libexec/PlistBuddy -c "Add :NSMicrophoneUsageDescription string 'One Voice Royale needs microphone access for voice recognition.'" "$PLIST" || true
/usr/libexec/PlistBuddy -c "Add :NSInputMonitoringUsageDescription string 'One Voice Royale needs input monitoring for global hotkeys.'" "$PLIST" || true
/usr/libexec/PlistBuddy -c "Set :CFBundleShortVersionString $VERSION" "$PLIST" || /usr/libexec/PlistBuddy -c "Add :CFBundleShortVersionString string $VERSION" "$PLIST" || true
/usr/libexec/PlistBuddy -c "Set :CFBundleVersion $VERSION" "$PLIST" || /usr/libexec/PlistBuddy -c "Add :CFBundleVersion string $VERSION" "$PLIST" || true
/usr/libexec/PlistBuddy -c "Add :NSPrincipalClass string 'NSApplication'" "$PLIST" || true
cat > entitlements.plist <<'ENT'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>com.apple.security.device.audio-input</key><true/>
  <key>com.apple.security.cs.allow-unsigned-executable-memory</key><true/>
  <key>com.apple.security.cs.disable-library-validation</key><true/>
</dict></plist>
ENT
codesign --deep --force -s - --entitlements entitlements.plist "dist/$APP.app" || true

echo "== Stream Deck plugin + DMG =="
(cd streamdeck-plugin && rm -f com.onevoiceroyale.streamDeckPlugin && zip -qr com.onevoiceroyale.streamDeckPlugin com.onevoiceroyale.sdPlugin)
rm -rf dmg_stage dmg_out; mkdir -p dmg_stage "dmg_stage/Stream Deck Plugin" dmg_out
cp -R "dist/$APP.app" dmg_stage/
ln -s /Applications dmg_stage/Applications
cp streamdeck-plugin/com.onevoiceroyale.streamDeckPlugin "dmg_stage/Stream Deck Plugin/"
OUT="dmg_out/One_Voice_Royale_${VERSION}_macOS_arm64.dmg"
for i in 1 2 3 4 5; do
  hdiutil create -volname "$APP" -srcfolder dmg_stage -ov -format UDZO "$OUT" && break
  echo "hdiutil epaonnistui (yritys $i)"; sleep 5
done
[ -f "$OUT" ] || { echo "DMG puuttuu"; exit 1; }
echo "Valmis: $OUT"
