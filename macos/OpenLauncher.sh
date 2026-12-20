#!/bin/bash
# OpenLauncher.app's start script. The program files are copied to a writable folder on first start (and after the
# app is replaced by a newer build), so Definition updates, config.json and workspace/ work as on Windows.
# Bundled Java 11 + JavaFX (E-Sys) and Python (OpenLauncher) stay inside the app.
R="$(cd "$(dirname "$0")/../Resources" && pwd)"
HOME_DIR="$HOME/Library/Application Support/OpenLauncher"
APPDIR="$HOME_DIR/app"
mkdir -p "$HOME_DIR"
if [ ! -f "$APPDIR/openlauncher.py" ] || ! cmp -s "$R/app/.app_build" "$APPDIR/.app_build"; then
  # keep the user's workspace/, config.json, and names/definitions/data from Definition updates if they're newer
  if [ -f "$APPDIR/definitions.json" ] && [ "$APPDIR/definitions.json" -nt "$R/app/definitions.json" ]; then
    KEEP=(--exclude names --exclude definitions --exclude data --exclude definitions.json)
  else
    KEEP=()
  fi
  rsync -a --exclude workspace --exclude config.json "${KEEP[@]}" "$R/app/" "$APPDIR/"
fi
export OCM_JAVA_HOME="$R/jre"
export OCM_7ZZ="$R/tools/7zip/7zz"       # unpacks E-Sys archives and Windows installers (Import...)
export PYTHONDONTWRITEBYTECODE=1
cd "$APPDIR"
exec "$R/python/bin/python3" "$APPDIR/openlauncher.py" "$@" >>"$HOME_DIR/openlauncher.log" 2>&1
