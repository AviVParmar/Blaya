#!/bin/sh
# Usage: scripts/run_tests.sh [module]   (module = test only that one)
# Headless check: register every module, run tests/test_*.py, unregister.
# Set BLENDER to your Blender binary if it isn't the default macOS location.
BLENDER="${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
MAYASKIN_ONLY="$1" exec "$BLENDER" -b --factory-startup --python-exit-code 1 --python "$ROOT/tests/smoke.py"
