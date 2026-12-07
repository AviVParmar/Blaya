# Run: scripts/run_tests.sh   (Blender headless, factory settings, add-on enabled from this repo)
import sys, pathlib, traceback
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import os
import maya_skin
ONLY = os.environ.get("MAYASKIN_ONLY")
if ONLY:
    maya_skin.MODULES = {"hotbox": ["menus"]}.get(ONLY, []) + [ONLY]  # modules the tested one needs at runtime
try:
    maya_skin.register()
    print("LOADED:", [m.__name__ for m in maya_skin._loaded])
    for t in sorted(pathlib.Path(__file__).parent.glob(f"test_{ONLY or '*'}.py")):
        print("RUN", t.name)
        exec(compile(t.read_text(), str(t), "exec"), {"__name__": "__test__"})
    maya_skin.unregister()
    print("SMOKE OK")
except Exception:
    traceback.print_exc()
    sys.exit(1)
