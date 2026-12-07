bl_info = {
    "name": "Maya Skin",
    "description": "Maya-style GUI, keymap and theme for Blender",
    "version": (1, 0, 0),
    "blender": (5, 2, 0),
    "location": "Opens the 'Maya Classic' workspace automatically",
    "warning": "Switches the keymap to Industry Compatible",
    "category": "Interface",
}

import importlib

# Order matters: panelmenus after statusline (it overrides the 3D header statusline installs); menus before keymap (keymap binds mayaskin.menu_set / hotkeys props), layout last. Each module exposes register()/unregister().
MODULES = ["theme", "menus", "hotkeys", "selection", "keymap", "marking_menus", "hotbox", "preselect", "statusline", "panelmenus", "animeditors", "shelf", "channelbox", "toolbox", "attreditor", "modtoolkit", "cameratools", "renderview", "outliner", "selsets", "uvtoolkit", "rigging", "hotkeyeditor", "project", "commandline", "viewport", "timeslider", "layout"]

_loaded = []


def register():
    for name in MODULES:
        try:
            mod = importlib.import_module(f".{name}", __package__)
        except ModuleNotFoundError as e:
            if e.name == f"{__package__}.{name}":
                continue  # module not built yet
            raise
        mod.register()
        _loaded.append(mod)


def unregister():
    for mod in reversed(_loaded):
        try:
            mod.unregister()
        except Exception:
            import traceback
            traceback.print_exc()  # keep tearing down the rest
    _loaded.clear()
