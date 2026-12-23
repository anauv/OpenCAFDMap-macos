#!/bin/bash
# Builds innoextract (zlib license), which unpacks Inno Setup installers such as E-Sys's setup .exe. Homebrew's only runs
# on the macOS it was made for and no longer comes for Intel, so OpenLauncher.app gets its own: one file for macOS 14 and
# newer, with xz (0BSD) and Boost (BSL-1.0) inside. Same sources and patches as Homebrew's.
# Run: macos/build_innoextract.sh arm64|x86_64 <file to make>    needs cmake; downloads are kept in macos/.cache
set -euo pipefail

ARCH="$1"; TO="$2"; MIN=14.0
HERE="$(cd "$(dirname "$0")" && pwd)"; CACHE="$HERE/.cache"; mkdir -p "$CACHE"
XZ=5.8.4; BOOST=1.92.0
J="$(sysctl -n hw.ncpu)"

get() {   # url file sha256
  local f="$CACHE/$2"
  [ -f "$f" ] && [ "$(shasum -a 256 "$f" | cut -d' ' -f1)" = "$3" ] && return
  echo "Downloading $1"
  curl -fsSL --retry 3 -o "$f.part" "$1"
  [ "$(shasum -a 256 "$f.part" | cut -d' ' -f1)" = "$3" ] || { echo "CHECKSUM MISMATCH for $1"; rm -f "$f.part"; exit 1; }
  mv "$f.part" "$f"
}
get "https://constexpr.org/innoextract/files/innoextract-1.9.tar.gz" innoextract-1.9.tar.gz \
    6344a69fc1ed847d4ed3e272e0da5998948c6b828cb7af39c6321aba6cf88126
get "https://github.com/tukaani-project/xz/releases/download/v$XZ/xz-$XZ.tar.gz" "xz-$XZ.tar.gz" \
    0014c7886930454fe8bd4228665b51af55eeae560ea135c9c4cd33f55b2591d9
get "https://github.com/boostorg/boost/releases/download/boost-$BOOST/boost-$BOOST-b2-nodocs.tar.xz" "boost-$BOOST.tar.xz" \
    ea7b982002cc9dfbe59b0b217b206f470dc75f3de0bb2973d844118934d82411
P="https://github.com/dscharrer/innoextract/commit"
get "$P/83d0bf4365b09ddd17dddb400ba5d262ddf16fb8.patch?full_index=1" inno-1.patch fe5299d1fdea5c66287aef2f70fee41d86aedc460c5b165da621d699353db07d
get "$P/264c2fe6b84f90f6290c670e5f676660ec7b2387.patch?full_index=1" inno-2.patch f968a9c0521083dd4076ce5eed56127099a9c9888113fc50f476b914396045cc
get "$P/882796e0e9b134b02deeaae4bbfe92920adb6fe2.patch?full_index=1" inno-3.patch d5af3e86eb2b74bff559885440d330678e5dbb028ce165bb836ddb14224af201

W="$(mktemp -d "${TMPDIR:-/tmp}/innoextract.XXXXXX")"; trap 'rm -rf "$W"' EXIT      # no spaces in it: Boost needs that
cd "$W"
tar -xf "$CACHE/innoextract-1.9.tar.gz"; tar -xf "$CACHE/xz-$XZ.tar.gz"; tar -xf "$CACHE/boost-$BOOST.tar.xz"
for i in 1 2 3; do patch -s -d innoextract-1.9 -p1 < "$CACHE/inno-$i.patch"; done
CM=(-DCMAKE_BUILD_TYPE=Release "-DCMAKE_OSX_ARCHITECTURES=$ARCH" "-DCMAKE_OSX_DEPLOYMENT_TARGET=$MIN" -DBUILD_SHARED_LIBS=OFF
    -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -Wno-dev)

echo "xz ($ARCH)..."
cmake -S "xz-$XZ" -B xz-build "${CM[@]}" -DCMAKE_INSTALL_PREFIX="$W/out" -DXZ_NLS=OFF \
      -DXZ_TOOL_XZ=OFF -DXZ_TOOL_XZDEC=OFF -DXZ_TOOL_LZMADEC=OFF -DXZ_TOOL_LZMAINFO=OFF -DXZ_TOOL_SCRIPTS=OFF > xz.log 2>&1
cmake --build xz-build -j "$J" >> xz.log 2>&1 || { tail -20 xz.log; exit 1; }
cmake --install xz-build >> xz.log 2>&1 || { tail -20 xz.log; exit 1; }

echo "Boost ($ARCH)..."
cd boost-*; ./bootstrap.sh --with-toolset=clang > ../boost.log 2>&1 || { tail -20 ../boost.log; exit 1; }
F="-arch $ARCH -mmacosx-version-min=$MIN"
./b2 -q -j "$J" --prefix="$W/out" --with-iostreams --with-filesystem --with-date_time --with-program_options \
     toolset=clang link=static runtime-link=shared variant=release threading=multi cxxflags="$F" cflags="$F" linkflags="$F" \
     "$([ "$ARCH" = arm64 ] && echo architecture=arm || echo architecture=x86)" address-model=64 \
     -sNO_LZMA=1 -sNO_ZSTD=1 install >> ../boost.log 2>&1 || { tail -30 ../boost.log; exit 1; }
cd ..

echo "innoextract ($ARCH)..."
cmake -S innoextract-1.9 -B build "${CM[@]}" -DCMAKE_PREFIX_PATH="$W/out" -DBoost_USE_STATIC_LIBS=ON -DLZMA_USE_STATIC_LIBS=ON \
      -DCMAKE_IGNORE_PREFIX_PATH="/opt/homebrew;/usr/local" -DUSE_LTO=OFF > inno.log 2>&1 || { tail -30 inno.log; exit 1; }
cmake --build build -j "$J" >> inno.log 2>&1 || { tail -30 inno.log; exit 1; }
strip build/innoextract
if otool -L build/innoextract | tail -n +2 | grep -vE "^\s+/usr/lib/"; then echo "innoextract needs libraries that aren't part of macOS"; exit 1; fi
mkdir -p "$(dirname "$TO")"; cp build/innoextract "$TO"
echo "made $TO"
