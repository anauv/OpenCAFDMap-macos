#!/bin/bash
# Builds OpenLauncher.app for macOS: one app with everything inside.
#   - this OpenLauncher (Open CAFD Map) checkout
#   - Azul Zulu 11 and 17 JRE with JavaFX (open source, GPLv2+CE): 11 for E-Sys 3.30-25.x, 17 for E-Sys 26;
#     the Windows jre\ inside an E-Sys folder can't run on a Mac and is not used
#   - what those Javas no longer have: the JavaScript runner (OpenJDK Nashorn, GPLv2+CE, with ASM, BSD) for Java 17, and
#     for E-Sys 3.30-3.38 javax.activation (Jakarta Activation, BSD) and the classes in esys/java, compiled here
#   - a standalone CPython (python-build-standalone, open source) for the work behind the window
#   - 7-Zip (7zz, LGPL) to unpack imported E-Sys archives and installers
#   - OpenLauncher's window, built here from macos/OpenLauncherApp (SwiftUI, needs Xcode or the Swift toolchain)
#   - innoextract (zlib license) for E-Sys's Windows installer, built here (macos/build_innoextract.sh; needs cmake)
# Run: macos/build_app.sh [output folder] [version] [arm64|x86_64]   (defaults: dist/, the latest git tag, this Mac's)
# arm64 is for Apple silicon, x86_64 for Intel. An Apple silicon Mac builds both (Rosetta runs the Intel checks).
# E-Sys itself is NOT included: in the app you pick your (Windows) E-Sys folder, e.g. "E-Sys 22.06".
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
SRC="$(dirname "$HERE")"
OUT="${1:-$SRC/dist}"
VER="${2:-$(git -C "$SRC" describe --tags --abbrev=0 2>/dev/null || echo 1.0.0)}"
VER="${VER#v}"
ARCH="${3:-$(uname -m)}"
case "$ARCH" in arm64) ZARCH=aarch64; PARCH=aarch64; SEVEN='7z\d+-mac(-arm64)?\.tar\.xz$' ;;
  x86_64) ZARCH=x64; PARCH=x86_64; SEVEN='7z\d+-mac-x64\.tar\.xz$' ;; *) echo "unsupported $ARCH"; exit 1 ;; esac
CACHE="$SRC/macos/.cache"; mkdir -p "$CACHE" "$OUT"

check() {   # run a program for $ARCH; without Rosetta an Apple silicon Mac can't run Intel ones
  if arch "-$ARCH" /usr/bin/true 2>/dev/null; then "$@"; else echo "(not run on this Mac: $(basename "$1"))"; fi
}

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

# --- Zulu JRE + JavaFX
zulu() {   # Java version -> ZTAR, its archive
  echo "Looking up Azul Zulu $1 JRE with JavaFX ($ZARCH)..."
  local q id meta url
  q="https://api.azul.com/metadata/v1/zulu/packages/?java_version=$1&os=macos&arch=$ZARCH&java_package_type=jre&javafx_bundled=true&archive_type=tar.gz&release_status=ga&latest=true&page_size=1"
  id="$(curl -fsSL "$q" | json 'd[0]["package_uuid"]')"
  meta="$(curl -fsSL "https://api.azul.com/metadata/v1/zulu/packages/$id")"
  url="$(printf "%s\n" "$meta" | json 'd["download_url"]')"
  ZTAR="$CACHE/$(basename "$url")"
  fetch "$url" "$ZTAR" "$(printf "%s\n" "$meta" | json 'd["sha256_hash"]')"
}
unpack_zulu() {   # archive, folder: the Java home in it
  local d h; d="$(mktemp -d "$CACHE/zulu.XXXXXX")"
  tar -xzf "$1" -C "$d"
  h="$(find "$d" -type f -path '*/bin/java' | head -1)"; [ -n "$h" ] || { echo "no Java in $1"; exit 1; }
  mkdir -p "$2"; cp -R "$(dirname "$(dirname "$h")")/" "$2/"
  rm -rf "$d"
}
zulu 11; ZTAR11="$ZTAR"
zulu 17; ZTAR17="$ZTAR"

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

echo "Looking up 7-Zip for macOS (7zz, LGPL, $ARCH)..."
SREL="$(curl -fsSL ${AUTH[@]+"${AUTH[@]}"} https://api.github.com/repos/ip7z/7zip/releases/latest)" \
  || { echo "GitHub API request for 7-Zip failed"; exit 1; }
read -r SURL SSUM <<<"$(printf "%s\n" "$SREL" | /usr/bin/python3 -c "
import json, re, sys
for a in json.load(sys.stdin)['assets']:
    if re.match(r'$SEVEN', a['name']):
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
mkdir -p "$APP/Contents/MacOS" "$R/python" "$R/app"

unpack_zulu "$ZTAR11" "$R/jre"
unpack_zulu "$ZTAR17" "$R/jre17"
tar -xzf "$PTAR" -C "$R"          # -> $R/python
mkdir -p "$R/tools/7zip" && tar -xJf "$STAR" -C "$R/tools/7zip" && chmod +x "$R/tools/7zip/7zz"
check "$R/tools/7zip/7zz" i | head -3
# innoextract unpacks Inno Setup installers such as E-Sys's setup .exe, which 7-Zip can't open
INNO="$CACHE/innoextract-$ARCH-$(shasum -a 256 "$HERE/build_innoextract.sh" | cut -c1-12)"
[ -x "$INNO" ] || "$HERE/build_innoextract.sh" "$ARCH" "$INNO"
mkdir -p "$R/tools/innoextract" && cp "$INNO" "$R/tools/innoextract/innoextract"
check "$R/tools/innoextract/innoextract" --version | head -1
check "$R/jre/bin/java" -version 2>&1 | head -1
check "$R/jre17/bin/java" -version 2>&1 | head -1
check "$R/python/bin/python3" -c "import tkinter, sqlite3, ssl; print('python', tkinter.TkVersion)"

# OpenLauncher itself (no git history, caches, workspace or local config)
rsync -a --exclude .git --exclude .github --exclude tests --exclude workspace --exclude config.json --exclude dist \
      --exclude 'macos/.cache' --exclude 'macos/OpenLauncherApp/.build' \
      --exclude '__pycache__' --exclude '*.pyc' "$SRC/" "$R/app/"
# FlatLaf (Apache 2.0): the modern look for E-Sys (esys/macos.js, Settings > Modern look)
FLATLAF_VER=3.5.4
fetch "https://repo1.maven.org/maven2/com/formdev/flatlaf/$FLATLAF_VER/flatlaf-$FLATLAF_VER.jar" "$CACHE/flatlaf-$FLATLAF_VER.jar" \
      3c34b6aeb2f170a954c4358647eb43b68b447a2c351ff311072f7157a5d4e2fe
mkdir -p "$R/app/esys/lib" && cp "$CACHE/flatlaf-$FLATLAF_VER.jar" "$R/app/esys/lib/flatlaf.jar"

maven() { fetch "https://repo1.maven.org/maven2/$1/$2/$3/$2-$3.jar" "$CACHE/$2-$3.jar" "$4"; }   # group/path name version sha256
# The JavaScript runner for Java 17 (E-Sys 26)
mkdir -p "$R/app/esys/lib/nashorn" "$R/app/esys/lib/java8"
maven org/openjdk/nashorn nashorn-core 15.7 3f2b62e55b5458ba2e8a0cc4599aa3abe81b1422e31c38bb8294a7096ceee6f2
maven org/ow2/asm asm          9.7.1 8cadd43ac5eb6d09de05faecca38b917a040bb9139c7edeb4cc81c740b713281
maven org/ow2/asm asm-commons  9.7.1 9a579b54d292ad9be171d4313fd4739c635592c2b5ac3a459bbd1049cddec6a0
maven org/ow2/asm asm-tree     9.7.1 9929881f59eb6b840e86d54570c77b59ce721d104e6dfd7a40978991c2d3b41f
maven org/ow2/asm asm-util     9.7.1 f885be71b5c90556f5f1ad1c4f9276b29b96057c497d46666fe4ddbec3cb43c6
maven org/ow2/asm asm-analysis 9.7.1 85b29371884ba31bb76edf22323c2c24e172c3267a67152eba3d1ccc2e041ef2
cp "$CACHE/nashorn-core-15.7.jar" "$CACHE"/asm-{9,commons,tree,util,analysis}*.jar "$R/app/esys/lib/nashorn/"
# What E-Sys 3.30-3.38 (made for Java 8) misses in Java 11, and E-Sys 23.04 and newer on a Mac. Any Java can run the compiler (ecj): this Mac's kind of app or not
maven com/sun/activation jakarta.activation 1.2.2 02156773e4ae9d048d14a56ad35d644bee9f1052a791d072df3ded3c656e6e1a
cp "$CACHE/jakarta.activation-1.2.2.jar" "$R/app/esys/lib/java8/"
maven org/eclipse/jdt ecj 3.33.0 f7686c4960cf70c2ebc5c500a73a8cfc04541b730c18f1c5c21329889b137f45
JAVAC=("$R/jre/bin/java"); "${JAVAC[0]}" -version >/dev/null 2>&1 || JAVAC=(java)
W="$(mktemp -d "$CACHE/classes.XXXXXX")"
(cd "$SRC/esys/java" && find com -name '*.java' -print0 | xargs -0 "${JAVAC[@]}" -jar "$CACHE/ecj-3.33.0.jar" -nowarn --release 11 -d "$W/look")
(cd "$SRC/esys/java" && "${JAVAC[@]}" -jar "$CACHE/ecj-3.33.0.jar" -nowarn -source 11 -target 11 --limit-modules java.base -d "$W/misc" sun/misc/*.java)
(cd "$W/look" && zip -qrX "$R/app/esys/lib/java8/windows-look.jar" com/sun && zip -qrX "$R/app/esys/lib/execution-script.jar" com/bmw)
(cd "$W/misc" && zip -qrX "$R/app/esys/lib/sun-misc.jar" sun)
rm -rf "$W"
# All of it is the macOS E-Sys Patches: one file, unpacked per E-Sys version when it's imported (ocm/patches.py)
/usr/bin/python3 "$R/app/ocm/patches.py" pack "$R/app/macOS E-Sys Patches.zip" "$R/app/esys"
rm -rf "$R/app/ocm/__pycache__" "$R/app/esys/java" "$R/app/esys/test_agent.js"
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
# Every program in the app must be for this kind of Mac and macOS 14: a wrong one only shows when it's used.
find "$APP" -type f \( -perm -u+x -o -name '*.dylib' -o -name '*.so' \) -print0 | xargs -0 file | grep Mach-O | sed 's/:  *Mach-O.*//; s/ (for architecture .*//' \
  | sort -u | while IFS= read -r f; do
  case " $(lipo -archs "$f") " in *" $ARCH "*) ;; *) echo "Not for $ARCH: $f"; exit 1 ;; esac
  need="$(vtool -arch "$ARCH" -show-build "$f" 2>/dev/null | awk '/minos|^ *version /{print $2; exit}')"
  [ "${need%%.*}" -le 14 ] || { echo "Needs macOS $need: $f"; exit 1; }
done
codesign --force --deep -s - "$APP" 2>/dev/null || echo "(ad-hoc signing skipped)"
echo "Done: $APP ($ARCH)"
