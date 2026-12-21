#!/usr/bin/env bash
# Build "Tidy Mosaics.app" and a .dmg to install it. Runs on a Mac (Apple Silicon or Intel);
# the app is built for the same kind of Mac as the one building it.
#
#   packaging/macos/build.sh            -> dist/TidyMosaics-<version>-<arch>.dmg
#
# Optional: TIDY_CODESIGN_IDENTITY="Developer ID Application: ..." to sign with an Apple
# Developer ID. Without it the app gets the free "ad-hoc" signature, which runs fine on the
# Mac that built it; other Macs need right-click > Open the first time.
set -euo pipefail

if [[ "$(uname)" != "Darwin" ]]; then
  echo "This builds the Mac app, so it has to run on a Mac." >&2
  exit 1
fi

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"
PY="${PYTHON:-python3}"
VERSION="$("$PY" -c 'import tomllib; print(tomllib.load(open("pyproject.toml","rb"))["project"]["version"])')"
ARCH="$(uname -m)"
BUILD="$ROOT/build/macos"
export TIDY_VERSION="$VERSION" TIDY_ICON="$BUILD/TidyMosaics.icns"

echo "==> Building Tidy Mosaics $VERSION for $ARCH"
rm -rf "$BUILD/venv" "$ROOT/dist/Tidy Mosaics.app" "$ROOT/dist/Tidy Mosaics"
"$PY" -m venv "$BUILD/venv"
# shellcheck disable=SC1091
source "$BUILD/venv/bin/activate"
python -m pip install --quiet --upgrade pip
python -m pip install --quiet ".[desktop,dev]" "pyinstaller>=6.11"

echo "==> Running the tests"
python -m pytest -q

echo "==> Making the icon"
python packaging/macos/make_icon.py "$TIDY_ICON"

echo "==> Freezing the app"
python -m PyInstaller --noconfirm --clean --distpath "$ROOT/dist" --workpath "$BUILD/work" \
  packaging/macos/TidyMosaics.spec

APP="$ROOT/dist/Tidy Mosaics.app"
codesign --verify --deep "$APP" && echo "    signature OK ($(codesign -dv "$APP" 2>&1 | grep -E '^Signature' || echo ad-hoc))"

echo "==> Checking the built app starts"
"$APP/Contents/MacOS/Tidy Mosaics" --self-test

echo "==> Making the disk image"
STAGE="$BUILD/dmg"
rm -rf "$STAGE" && mkdir -p "$STAGE"
cp -R "$APP" "$STAGE/"
ln -s /Applications "$STAGE/Applications"
DMG="$ROOT/dist/TidyMosaics-$VERSION-$ARCH.dmg"
rm -f "$DMG"
hdiutil create -quiet -volname "Tidy Mosaics" -srcfolder "$STAGE" -ov -format UDZO "$DMG"
shasum -a 256 "$DMG" | tee "$DMG.sha256"
echo "==> Done: $DMG"
