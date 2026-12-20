#!/bin/bash
# macOS: starts E-Sys with Open CAFD Map labels, using the paths saved in OpenLauncher (config.json).
cd "$(dirname "$0")"
python3 ocm/esys.py launch || read -p "Press Enter to close"
