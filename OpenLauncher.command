#!/bin/bash
# macOS (source checkout): OpenLauncher with your own Python 3.10+ (with tkinter). For one app with Java and Python
# inside, build OpenLauncher.app instead: macos/build_app.sh
cd "$(dirname "$0")"
exec python3 openlauncher.py "$@"
