#!/bin/sh
# Build the installable add-on zip: dist/maya_skin.zip
# Install it with Blender > Edit > Preferences > Add-ons > (v) menu > Install from Disk.
cd "$(dirname "$0")/.." && mkdir -p dist && rm -f dist/maya_skin.zip
zip -rq dist/maya_skin.zip maya_skin -x '*/__pycache__/*' '*.pyc' '*/.DS_Store' && ls -lh dist/maya_skin.zip
