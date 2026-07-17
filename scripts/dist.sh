#!/usr/bin/env bash
# dist.sh — build a self-contained macfm.app (and optional .dmg)
#
# Usage:
#   bash scripts/dist.sh --dir     # dist/mac/macfm.app only  (like linbar dist:dir)
#   bash scripts/dist.sh           # app + dist/macfm-<version>.dmg
#
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
APP_NAME="macfm"
BUNDLE_ID="com.macfm.app"
VERSION="1.0.0"
DIST_DIR="$ROOT/dist"
STAGE_APP="$DIST_DIR/mac/${APP_NAME}.app"
RESOURCES_APP="$STAGE_APP/Contents/Resources/macfm"
MAKE_DMG=true

for arg in "$@"; do
  case "$arg" in
    --dir) MAKE_DMG=false ;;
  esac
done

# ── Python for build-time venv ───────────────────────────────────────────────
PYTHON=""
for py in python3.13 python3.12 python3.11 python3.10 python3; do
  if command -v "$py" &>/dev/null; then
    if "$py" -c 'import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)' 2>/dev/null; then
      PYTHON="$py"
      break
    fi
  fi
done
[[ -n "$PYTHON" ]] || { echo "Python 3.10+ required." >&2; exit 1; }

echo "Building ${APP_NAME}.app (v${VERSION}) ..."
echo "  Python: $("$PYTHON" --version)"

# ── Icon ─────────────────────────────────────────────────────────────────────
bash "$SCRIPT_DIR/build_icon.sh"

# ── Stage app bundle ───────────────────────────────────────────────────────────
rm -rf "$STAGE_APP"
mkdir -p "$STAGE_APP/Contents/MacOS" "$STAGE_APP/Contents/Resources" "$RESOURCES_APP"

rsync -a \
  --exclude='.git' \
  --exclude='.venv' \
  --exclude='dist' \
  --exclude='build/icon.iconset' \
  --exclude='__pycache__' \
  --exclude='*.pyc' \
  --exclude='*.app' \
  --exclude='.DS_Store' \
  "$ROOT/" "$RESOURCES_APP/"

# Fresh venv inside the bundle
rm -rf "$RESOURCES_APP/.venv"
"$PYTHON" -m venv "$RESOURCES_APP/.venv"
"$RESOURCES_APP/.venv/bin/pip" install --quiet --upgrade pip
"$RESOURCES_APP/.venv/bin/pip" install --quiet -r "$RESOURCES_APP/requirements.txt"

cp "$ROOT/build/icon.icns" "$STAGE_APP/Contents/Resources/icon.icns"

# ── Launcher ─────────────────────────────────────────────────────────────────
cat > "$STAGE_APP/Contents/MacOS/${APP_NAME}" <<'LAUNCHER'
#!/usr/bin/env bash
BUNDLE_DIR="$(cd "$(dirname "$0")/../Resources/macfm" && pwd)"
export PYTHONPATH="$BUNDLE_DIR:${PYTHONPATH:-}"
exec "$BUNDLE_DIR/.venv/bin/python3" "$BUNDLE_DIR/main.py" "$@"
LAUNCHER
chmod +x "$STAGE_APP/Contents/MacOS/${APP_NAME}"

# ── Info.plist ─────────────────────────────────────────────────────────────────
cat > "$STAGE_APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key>               <string>${APP_NAME}</string>
  <key>CFBundleDisplayName</key>       <string>macfm</string>
  <key>CFBundleIdentifier</key>        <string>${BUNDLE_ID}</string>
  <key>CFBundleVersion</key>           <string>${VERSION}</string>
  <key>CFBundleShortVersionString</key> <string>${VERSION}</string>
  <key>CFBundlePackageType</key>       <string>APPL</string>
  <key>CFBundleSignature</key>         <string>????</string>
  <key>CFBundleExecutable</key>        <string>${APP_NAME}</string>
  <key>CFBundleIconFile</key>          <string>icon</string>
  <key>LSMinimumSystemVersion</key>    <string>12.0</string>
  <key>NSHighResolutionCapable</key>   <true/>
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
  <key>NSAppleEventsUsageDescription</key>
  <string>macfm uses Apple Events to receive folder paths from Finder.</string>
</dict>
</plist>
PLIST

xattr -cr "$STAGE_APP" 2>/dev/null || true

LSREGISTER="/System/Library/Frameworks/CoreServices.framework/Versions/A/Frameworks/LaunchServices.framework/Versions/A/Support/lsregister"
if [[ -x "$LSREGISTER" ]]; then
  "$LSREGISTER" -f "$STAGE_APP" 2>/dev/null || true
fi

echo ""
echo "App bundle: $STAGE_APP"
echo "Install:    cp -R \"$STAGE_APP\" /Applications/"

# ── DMG (optional) ───────────────────────────────────────────────────────────
if [[ "$MAKE_DMG" == true ]]; then
  DMG_STAGING="$DIST_DIR/dmg-staging"
  DMG_OUT="$DIST_DIR/${APP_NAME}-${VERSION}.dmg"
  rm -rf "$DMG_STAGING" "$DMG_OUT"
  mkdir -p "$DMG_STAGING"
  cp -R "$STAGE_APP" "$DMG_STAGING/"
  ln -s /Applications "$DMG_STAGING/Applications"
  hdiutil create \
    -volname "macfm" \
    -srcfolder "$DMG_STAGING" \
    -ov -format UDZO \
    "$DMG_OUT" >/dev/null
  rm -rf "$DMG_STAGING"
  echo "DMG:        $DMG_OUT"
fi

echo ""
echo "Done."
