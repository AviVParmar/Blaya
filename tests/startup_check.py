import bpy, sys, os
def chk():
    m = sys.modules.get("maya_skin")
    print("MS_LOADED", len(m._loaded) if m else None, [x.__name__.split(".")[-1] for x in m._loaded] if m else None,
          "WS", bpy.context.window.workspace.name if bpy.context.window else None, flush=True)
    os._exit(0)
bpy.app.timers.register(chk, first_interval=15)
