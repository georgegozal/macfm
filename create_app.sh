#!/usr/bin/env bash
# create_app.sh — build macfm.app so Finder can use "Open With" / set as default
# Usage:  bash create_app.sh
# Output: macfm.app  (in this directory)
# Then drag macfm.app to /Applications for system-wide registration.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
APP_NAME="macfm"
APP_BUNDLE="$SCRIPT_DIR/${APP_NAME}.app"
BUNDLE_ID="com.macfm.app"

# Path to the venv python (adjust if you use a different interpreter)
PYTHON="$SCRIPT_DIR/.venv/bin/python3"
if [[ ! -x "$PYTHON" ]]; then
  PYTHON="$(command -v python3)"
fi

echo "Building ${APP_NAME}.app ..."
echo "  Python:  $PYTHON"
echo "  Source:  $SCRIPT_DIR"

# ── Icon ─────────────────────────────────────────────────────────────────────
if [[ -f "$SCRIPT_DIR/build/icon.icns" ]]; then
  ICON_FILE="$SCRIPT_DIR/build/icon.icns"
elif [[ -f "$SCRIPT_DIR/build/icon.png" ]]; then
  bash "$SCRIPT_DIR/scripts/build_icon.sh"
  ICON_FILE="$SCRIPT_DIR/build/icon.icns"
else
  ICON_FILE=""
fi

# ── Create bundle structure ──────────────────────────────────────────────────
rm -rf "$APP_BUNDLE"
mkdir -p "$APP_BUNDLE/Contents/MacOS"
mkdir -p "$APP_BUNDLE/Contents/Resources"

# ── Launcher script ──────────────────────────────────────────────────────────
LAUNCHER="$APP_BUNDLE/Contents/MacOS/${APP_NAME}"
cat > "$LAUNCHER" <<LAUNCHER
#!/usr/bin/env bash
# macfm launcher — started by Finder or double-click
# cd to source dir so Python can resolve 'from ui.xxx import ...'
cd "$SCRIPT_DIR"
export PYTHONPATH="$SCRIPT_DIR:\${PYTHONPATH:-}"
exec "$PYTHON" "$SCRIPT_DIR/main.py" "\$@"
LAUNCHER
chmod +x "$LAUNCHER"

if [[ -n "$ICON_FILE" && -f "$ICON_FILE" ]]; then
  cp "$ICON_FILE" "$APP_BUNDLE/Contents/Resources/icon.icns"
fi

# ── Info.plist ───────────────────────────────────────────────────────────────
# CFBundleDocumentTypes with public.folder makes macfm appear in
# "Open With" context menus for any folder in Finder.
cat > "$APP_BUNDLE/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key>              <string>${APP_NAME}</string>
  <key>CFBundleDisplayName</key>      <string>macfm</string>
  <key>CFBundleIdentifier</key>       <string>${BUNDLE_ID}</string>
  <key>CFBundleVersion</key>          <string>1.0</string>
  <key>CFBundleShortVersionString</key><string>1.0</string>
  <key>CFBundlePackageType</key>      <string>APPL</string>
  <key>CFBundleSignature</key>        <string>????</string>
  <key>CFBundleExecutable</key>       <string>${APP_NAME}</string>
  <key>CFBundleIconFile</key>         <string>icon</string>
  <key>LSMinimumSystemVersion</key>   <string>12.0</string>
  <key>NSHighResolutionCapable</key>  <true/>

  <!-- Accept folders from Finder (Open With / default app) -->
  <key>CFBundleDocumentTypes</key>
  <array>
    <dict>
      <key>CFBundleTypeName</key>    <string>Folder</string>
      <key>LSHandlerRank</key>       <string>Alternate</string>
      <key>LSItemContentTypes</key>
      <array>
        <string>public.folder</string>
        <string>public.directory</string>
      </array>
    </dict>
  </array>

  <!-- Allow Finder to send NSOpenFiles events after launch -->
  <key>NSAppleEventsUsageDescription</key>
  <string>macfm uses Apple Events to receive folder paths from Finder.</string>
</dict>
</plist>
PLIST

# ── Strip quarantine flag (macOS adds it to moved/copied items) ──────────────
xattr -cr "$APP_BUNDLE" 2>/dev/null || true

# ── Re-register with Launch Services ────────────────────────────────────────
# lsregister teaches Finder about the new bundle so "Open With" appears immediately.
LSREGISTER="/System/Library/Frameworks/CoreServices.framework/Versions/A/Frameworks/LaunchServices.framework/Versions/A/Support/lsregister"
if [[ -x "$LSREGISTER" ]]; then
  "$LSREGISTER" -f "$APP_BUNDLE" 2>/dev/null || true
fi

echo ""
echo "Done!  Created: $APP_BUNDLE"
echo ""
echo "Next steps:"
echo "  1. Right-click any folder in Finder → Open With → macfm   (works now)"
echo ""
echo "  To set macfm as the DEFAULT app for all folders:"
echo "    a) Install duti:  brew install duti"
echo "    b) Run:           duti -s ${BUNDLE_ID} public.folder all"
echo "       (or right-click a folder → Get Info → Open with: → macfm → Change All)"
echo ""
echo "  For system-wide 'Open With' registration, move the bundle:"
echo "    mv \"$APP_BUNDLE\" /Applications/"
echo "  then re-run:  \"$LSREGISTER\" -f /Applications/${APP_NAME}.app"
