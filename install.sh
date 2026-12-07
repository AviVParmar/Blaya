#!/bin/sh
# Developer install: symlink this checkout's add-on into Blender 5.2 and enable it.
# (Most people should use the release zip instead — see README.)
# Override the Blender binary with BLENDER=/path/to/blender ./install.sh
set -e
ROOT="$(cd "$(dirname "$0")" && pwd)"
case "$(uname)" in
  Darwin) CFG="$HOME/Library/Application Support/Blender/5.2"
          BLENDER="${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}" ;;
  Linux)  CFG="${XDG_CONFIG_HOME:-$HOME/.config}/blender/5.2"
          BLENDER="${BLENDER:-blender}" ;;
  *) echo "On Windows use the release zip (see README)."; exit 1 ;;
esac
D="$CFG/scripts/addons"
mkdir -p "$D" && ln -sfn "$ROOT/maya_skin" "$D/maya_skin"
"$BLENDER" -b --python-expr "import bpy; bpy.ops.preferences.addon_enable(module='maya_skin'); bpy.ops.wm.save_userpref()"
echo "Maya Skin installed. Restart Blender."
