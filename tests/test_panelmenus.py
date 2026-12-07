import os
import bpy
from maya_skin import panelmenus
from maya_skin.util import load_config

cfg = load_config("panelmenus.json")
assert list(cfg["menus"]) == ["View", "Shading", "Lighting", "Show", "Renderer", "Panels"]
icons = set(bpy.types.UILayout.bl_rna.functions['prop'].parameters['icon'].enum_items.keys())
bad = []


def walk(items, path):
    for n, it in enumerate(items):
        if "submenu" in it:
            assert hasattr(bpy.types, panelmenus._cls_name(*path, str(n))), (path, n)
            walk(it["submenu"], path + [str(n)])
        elif "op" in it:
            mod, name = it["op"].split(".")
            if mod == "mayaskin" and os.environ.get("MAYASKIN_ONLY") and not hasattr(bpy.types, "MAYASKIN_OT_" + name):
                continue  # op from another module, not loaded in a single-module run
            try:
                rna = getattr(getattr(bpy.ops, mod), name).get_rna_type()
                bad.extend([f"{it['op']}:{k}" for k in it.get("props", {}) if k not in rna.properties])
            except Exception:
                bad.append(it["op"])
        elif "prop" in it:
            root, _, rest = it["prop"].partition(".")
            assert root in ("space_data", "scene", "window_manager"), it
        if it.get("icon"):
            assert it["icon"] in icons, it["icon"]


for name, items in cfg["menus"].items():
    assert hasattr(bpy.types, panelmenus._cls_name("panel", name)), name
    walk(items, ["panel", name])
for group in cfg["toolbar"]:
    walk(group, ["panel", "toolbar"])
assert not bad, sorted(set(bad))
assert hasattr(bpy.types, "MAYASKIN_MT_panel_Shading") and hasattr(bpy.ops.mayaskin, "panel_camera")
assert bpy.types.VIEW3D_HT_header.draw is panelmenus._header_draw
assert panelmenus._orig_header is not panelmenus._header_draw
# Maya header draws in every mode; Blender's mode menus/popovers it appends must exist
_names = [n for v in panelmenus._MODE_MENUS.values() for n in v] + [v[0] for v in panelmenus._MODE_POPOVERS.values()]
assert not [n for n in _names if not hasattr(bpy.types, n)], _names
assert {"POSE", "PAINT_WEIGHT", "SCULPT", "PAINT_VERTEX"} <= set(panelmenus._MODE_MENUS) | set(panelmenus._MODE_POPOVERS)
