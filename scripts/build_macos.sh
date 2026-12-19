#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

APP_NAME="Raildesk"
BUILD_DIR="$ROOT/build"
DIST_DIR="$ROOT/dist"
APP_BUNDLE="$DIST_DIR/$APP_NAME.app"
DMG_STAGING="$BUILD_DIR/dmg-staging"
DMG_PATH="$DIST_DIR/$APP_NAME.dmg"
REF_PDF="$ROOT/reference/strathclyde.pdf"

echo "==> [1/6] Compiling starters & running test suites…"
python3 build_starter.py
python3 build_tyne_wear_tees.py
python3 build_tyne_wear_tees_2050.py
python3 build_greater_manchester.py
python3 build_okc_norman_past.py
python3 build_okc_norman.py
python3 build_okc_norman_2060.py
python3 -m unittest test_railmap.py
if command -v node >/dev/null 2>&1; then
  node test_web.js
fi

echo "==> [2/6] Preparing app bundle structure & custom Beck icon…"
rm -rf "$BUILD_DIR" "$APP_BUNDLE" "$DMG_PATH"
mkdir -p "$BUILD_DIR" "$DIST_DIR"
mkdir -p "$APP_BUNDLE/Contents/MacOS" "$APP_BUNDLE/Contents/Resources"

ICONSET="$BUILD_DIR/AppIcon.iconset"
swiftc -O "$ROOT/macos/make_icon.swift" -o "$BUILD_DIR/make_icon"
"$BUILD_DIR/make_icon" "$ICONSET"
iconutil -c icns "$ICONSET" -o "$APP_BUNDLE/Contents/Resources/AppIcon.icns"

echo "==> [3/6] Compiling native macOS app ($APP_NAME.app)…"
swiftc -O \
  -framework AppKit \
  -framework WebKit \
  -framework UniformTypeIdentifiers \
  "$ROOT/macos/RaildeskApp.swift" \
  -o "$APP_BUNDLE/Contents/MacOS/$APP_NAME"

cp "$ROOT/macos/Info.plist" "$APP_BUNDLE/Contents/Info.plist"
cp -R "$ROOT/web" "$APP_BUNDLE/Contents/Resources/web"
xattr -cr "$APP_BUNDLE" 2>/dev/null || true
codesign --force --deep --sign - "$APP_BUNDLE"

echo "==> [4/6] Installing $APP_NAME.app to Applications…"
INSTALLED_TARGET=""
if [ -w "/Applications" ]; then
  rm -rf "/Applications/$APP_NAME.app"
  cp -R "$APP_BUNDLE" "/Applications/$APP_NAME.app"
  INSTALLED_TARGET="/Applications/$APP_NAME.app"
else
  mkdir -p "$HOME/Applications"
  rm -rf "$HOME/Applications/$APP_NAME.app"
  cp -R "$APP_BUNDLE" "$HOME/Applications/$APP_NAME.app"
  INSTALLED_TARGET="$HOME/Applications/$APP_NAME.app"
fi
echo "    Installed to: $INSTALLED_TARGET"

echo "==> [5/6] Building shareable disk image ($DMG_PATH)…"
mkdir -p "$DMG_STAGING"
cp -R "$APP_BUNDLE" "$DMG_STAGING/$APP_NAME.app"
ln -s /Applications "$DMG_STAGING/Applications"
hdiutil create \
  -volname "$APP_NAME" \
  -srcfolder "$DMG_STAGING" \
  -ov \
  -format UDZO \
  "$DMG_PATH" >/dev/null
echo "    Built DMG:    $DMG_PATH"

echo "==> [6/6] Rendering single-sheet A3 reference PDFs…"
mkdir -p "$(dirname "$REF_PDF")"
python3 "$ROOT/railmap.py" render "$ROOT/web/strathclyde.json" "$REF_PDF"
python3 "$ROOT/railmap.py" render "$ROOT/web/tyne-wear-tees.json" "$ROOT/reference/tyne-wear-tees.pdf"
python3 "$ROOT/railmap.py" render "$ROOT/web/tyne-wear-tees-2050.json" "$ROOT/reference/tyne-wear-tees-2050.pdf"
python3 "$ROOT/railmap.py" render "$ROOT/web/greater-manchester.json" "$ROOT/reference/greater-manchester.pdf"
python3 "$ROOT/railmap.py" render "$ROOT/web/okc-norman-past.json" "$ROOT/reference/okc-norman-past.pdf"
python3 "$ROOT/railmap.py" render "$ROOT/web/okc-norman.json" "$ROOT/reference/okc-norman.pdf"
python3 "$ROOT/railmap.py" render "$ROOT/web/okc-norman-2060.json" "$ROOT/reference/okc-norman-2060.pdf"
echo "    Reference PDFs: $REF_PDF, $ROOT/reference/tyne-wear-tees.pdf, $ROOT/reference/tyne-wear-tees-2050.pdf, $ROOT/reference/greater-manchester.pdf, $ROOT/reference/okc-norman-past.pdf, $ROOT/reference/okc-norman.pdf, $ROOT/reference/okc-norman-2060.pdf"
echo "==> Build complete!"
