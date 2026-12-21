#!/bin/bash
# Builds OpenLauncher.app for macOS: one app with everything inside.
#   - this OpenLauncher (Open CAFD Map) checkout
#   - Azul Zulu 11 JRE with JavaFX (open source, GPLv2+CE): E-Sys needs Java 11-14 (Nashorn) and JavaFX;
#     the Windows jre\ inside an E-Sys folder can't run on a Mac and is not used
#   - a standalone CPython (python-build-standalone, open source) for the work behind the window
#   - 7-Zip (7zz, LGPL) to unpack imported E-Sys archives and installers
#   - OpenLauncher's window, built here from macos/OpenLauncherApp (SwiftUI, needs Xcode or the Swift toolchain)
# Run: macos/build_app.sh [output folder] [version]   (defaults: dist/, the latest git tag)
# E-Sys itself is NOT included: in the app you pick your (Windows) E-Sys folder, e.g. "E-Sys 22.06".
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
SRC="$(dirname "$HERE")"
OUT="${1:-$SRC/dist}"
VER="${2:-$(git -C "$SRC" describe --tags --abbrev=0 2>/dev/null || echo 1.0.0)}"
VER="${VER#v}"
ARCH="$(uname -m)"                       # arm64 or x86_64
case "$ARCH" in arm64) ZARCH=aarch64; PARCH=aarch64 ;; x86_64) ZARCH=x64; PARCH=x86_64 ;; *) echo "unsupported $ARCH"; exit 1 ;; esac
CACHE="$SRC/macos/.cache"; mkdir -p "$CACHE" "$OUT"

fetch() {   # url file sha256
  local url="$1" f="$2" sum="$3"
  if [ ! -f "$f" ] || [ "$(shasum -a 256 "$f" | cut -d' ' -f1)" != "$sum" ]; then
    echo "Downloading $url"
    curl -fL --retry 3 -o "$f.part" "$url"
    mv "$f.part" "$f"
  fi
  local got; got="$(shasum -a 256 "$f" | cut -d' ' -f1)"
  [ "$got" = "$sum" ] || { echo "CHECKSUM MISMATCH for $f ($got != $sum)"; rm -f "$f"; exit 1; }
}

json() { /usr/bin/python3 -c "import json,sys; d=json.load(sys.stdin); print(eval(sys.argv[1]))" "$1"; }

# --- Zulu 11 JRE + JavaFX
echo "Looking up Azul Zulu 11 JRE with JavaFX ($ZARCH)..."
Q="https://api.azul.com/metadata/v1/zulu/packages/?java_version=11&os=macos&arch=$ZARCH&java_package_type=jre&javafx_bundled=true&archive_type=tar.gz&release_status=ga&latest=true&page_size=1"
ZID="$(curl -fsSL "$Q" | json 'd[0]["package_uuid"]')"
ZMETA="$(curl -fsSL "https://api.azul.com/metadata/v1/zulu/packages/$ZID")"
ZURL="$(printf "%s\n" "$ZMETA" | json 'd["download_url"]')"
ZSUM="$(printf "%s\n" "$ZMETA" | json 'd["sha256_hash"]')"
ZTAR="$CACHE/$(basename "$ZURL")"
fetch "$ZURL" "$ZTAR" "$ZSUM"

# --- standalone Python with tkinter
echo "Looking up python-build-standalone (CPython 3.12, $PARCH)..."
AUTH=(); [ -n "${GH_TOKEN:-}" ] && AUTH=(-H "Authorization: Bearer $GH_TOKEN")   # CI: avoids API rate limits
REL="$(curl -fsSL ${AUTH[@]+"${AUTH[@]}"} https://api.github.com/repos/astral-sh/python-build-standalone/releases/latest)" \
  || { echo "GitHub API request for python-build-standalone failed (rate limit? set GH_TOKEN)"; exit 1; }
PURL="$(printf "%s\n" "$REL" | /usr/bin/python3 -c "
import json,sys,re
d=json.load(sys.stdin)
if 'assets' not in d: sys.exit('GitHub API: ' + str(d.get('message', d))[:200])
for a in d['assets']:
    n=a['name']
    if re.match(r'cpython-3\.12\.\d+\+\d+-$PARCH-apple-darwin-install_only\.tar\.gz$', n):
        print(a['browser_download_url']); break")"
[ -n "$PURL" ] || { echo "no python-build-standalone asset found"; exit 1; }
PSUMS="$(curl -fsSL "$(dirname "$PURL")/SHA256SUMS")"
PNAME="$(basename "$PURL" | sed 's/%2B/+/g')"        # the URL has '+' encoded, SHA256SUMS doesn't
PSUM="$(printf "%s\n" "$PSUMS" | grep -F " $PNAME" | awk 'NR==1{print $1}')"
[ -n "$PSUM" ] || { echo "no SHA-256 for $PNAME in SHA256SUMS"; exit 1; }
PTAR="$CACHE/$PNAME"
fetch "$PURL" "$PTAR" "$PSUM"

echo "Looking up 7-Zip for macOS (7zz, LGPL)..."
SREL="$(curl -fsSL ${AUTH[@]+"${AUTH[@]}"} https://api.github.com/repos/ip7z/7zip/releases/latest)" \
  || { echo "GitHub API request for 7-Zip failed"; exit 1; }
read -r SURL SSUM <<<"$(printf "%s\n" "$SREL" | /usr/bin/python3 -c "
import json, re, sys
for a in json.load(sys.stdin)['assets']:
    if re.match(r'7z\d+-mac\.tar\.xz$', a['name']):
        print(a['browser_download_url'], (a.get('digest') or '').replace('sha256:', '') or '-'); break")"
[ -n "$SURL" ] || { echo "no 7-Zip macOS asset found"; exit 1; }
STAR="$CACHE/$(basename "$SURL")"
if [ "$SSUM" = "-" ]; then curl -fsSL "$SURL" -o "$STAR"; else fetch "$SURL" "$STAR" "$SSUM"; fi

# --- OpenLauncher's window (SwiftUI)
echo "Building the OpenLauncher window (Swift)..."
swift build -c release --package-path "$HERE/OpenLauncherApp" --arch "$ARCH"
BIN="$(swift build -c release --package-path "$HERE/OpenLauncherApp" --arch "$ARCH" --show-bin-path)/OpenLauncher"

# --- assemble
APP="$OUT/OpenLauncher.app"
echo "Building $APP"
rm -rf "$APP"
R="$APP/Contents/Resources"
mkdir -p "$APP/Contents/MacOS" "$R/jre" "$R/python" "$R/app"

tar -xzf "$ZTAR" -C "$CACHE" && ZDIR="$(tar -tzf "$ZTAR" | awk -F/ 'NR==1{print $1}')"
JHOME="$CACHE/$ZDIR"; [ -d "$JHOME/zulu-11.jre/Contents/Home" ] && JHOME="$JHOME/zulu-11.jre/Contents/Home"
[ -d "$JHOME/Contents/Home" ] && JHOME="$JHOME/Contents/Home"
cp -R "$JHOME/" "$R/jre/"
rm -rf "$CACHE/$ZDIR"
tar -xzf "$PTAR" -C "$R"          # -> $R/python
mkdir -p "$R/tools/7zip" && tar -xJf "$STAR" -C "$R/tools/7zip" && chmod +x "$R/tools/7zip/7zz"
"$R/tools/7zip/7zz" i | head -3
# innoextract (zlib license) unpacks Inno Setup installers such as E-Sys's setup .exe, which 7-Zip can't open.
# Taken from Homebrew with its libraries (brew install innoextract dylibbundler); without it, .exe imports fall back
# to 7-Zip.
if command -v innoextract >/dev/null && command -v dylibbundler >/dev/null; then
  mkdir -p "$R/tools/innoextract/libs"
  cp "$(command -v innoextract)" "$R/tools/innoextract/innoextract" && chmod u+w "$R/tools/innoextract/innoextract"
  dylibbundler -of -cd -b -x "$R/tools/innoextract/innoextract" -d "$R/tools/innoextract/libs" \
    -p @executable_path/libs/ >/dev/null
  "$R/tools/innoextract/innoextract" --version | head -1
else
  echo "(innoextract or dylibbundler not found: E-Sys installers (.exe) are opened with 7-Zip only)"
fi
"$R/jre/bin/java" -version 2>&1 | head -1
"$R/python/bin/python3" -c "import tkinter, sqlite3, ssl; print('python', tkinter.TkVersion)"

# OpenLauncher itself (no git history, caches, workspace or local config)
rsync -a --exclude .git --exclude .github --exclude tests --exclude workspace --exclude config.json --exclude dist \
      --exclude 'macos/.cache' --exclude 'macos/OpenLauncherApp/.build' \
      --exclude '__pycache__' --exclude '*.pyc' "$SRC/" "$R/app/"
# FlatLaf (Apache 2.0): the modern look for E-Sys (esys/macos.js, Settings > Modern look)
FLATLAF_VER=3.5.4
fetch "https://repo1.maven.org/maven2/com/formdev/flatlaf/$FLATLAF_VER/flatlaf-$FLATLAF_VER.jar" "$CACHE/flatlaf-$FLATLAF_VER.jar" \
      3c34b6aeb2f170a954c4358647eb43b68b447a2c351ff311072f7157a5d4e2fe
mkdir -p "$R/app/esys/lib" && cp "$CACHE/flatlaf-$FLATLAF_VER.jar" "$R/app/esys/lib/flatlaf.jar"
date -u +%Y%m%d%H%M%S > "$R/app/.app_build"
echo "$VER" > "$R/app/VERSION"

# icon
ICONSET="$CACHE/OpenLauncher.iconset"; rm -rf "$ICONSET"; mkdir -p "$ICONSET"
for s in 16 32 128 256 512; do
  sips -z $s $s "$SRC/assets/openlauncher.png" --out "$ICONSET/icon_${s}x${s}.png" >/dev/null
  sips -z $((s*2)) $((s*2)) "$SRC/assets/openlauncher.png" --out "$ICONSET/icon_${s}x${s}@2x.png" >/dev/null
done
iconutil -c icns "$ICONSET" -o "$R/OpenLauncher.icns"

cp "$BIN" "$APP/Contents/MacOS/OpenLauncher"; chmod +x "$APP/Contents/MacOS/OpenLauncher"
cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleName</key><string>OpenLauncher</string>
  <key>CFBundleDisplayName</key><string>OpenLauncher</string>
  <key>CFBundleIdentifier</key><string>nu.opencafdmap.openlauncher</string>
  <key>CFBundleExecutable</key><string>OpenLauncher</string>
  <key>CFBundleIconFile</key><string>OpenLauncher</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>$VER</string>
  <key>CFBundleVersion</key><string>$(cat "$R/app/.app_build")</string>
  <key>LSMinimumSystemVersion</key><string>14.0</string>
  <key>NSHighResolutionCapable</key><true/>
</dict></plist>
PLIST
codesign --force --deep -s - "$APP" 2>/dev/null || echo "(ad-hoc signing skipped)"
echo "Done: $APP"
