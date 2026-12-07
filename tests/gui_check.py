# Visual QA: opens real Blender with the whole add-on, screenshots, quits.
# Run: /Applications/Blender.app/Contents/MacOS/Blender --factory-startup --python tests/gui_check.py -- <out.png>
import sys, pathlib, bpy
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import maya_skin

OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "/tmp/maya_skin_gui.png"
maya_skin.register()
print("LOADED:", [m.__name__ for m in maya_skin._loaded])


def shoot():
    w = bpy.context.window_manager.windows[0]
    with bpy.context.temp_override(window=w, area=w.screen.areas[0]):
        bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=3)  # force a real redraw first
        bpy.ops.screen.screenshot(filepath=OUT)
    print("SCREENSHOT", OUT)
    bpy.ops.wm.quit_blender()


_t = {"ready": None}


def wait():
    # wait until the Maya Classic workspace is active (+2s settle), max ~25s
    import time
    w = bpy.context.window_manager.windows
    if w and w[0].workspace.name == "Maya Classic":
        _t["ready"] = _t["ready"] or time.time()
        if time.time() - _t["ready"] > 7.0:
            return shoot()
    elif time.time() - _t.setdefault("t0", time.time()) > 25:
        return shoot()
    return 0.5


bpy.app.timers.register(wait, first_interval=4.0)
