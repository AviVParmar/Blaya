# Runs last (destructive): the stock Cube/Light/Camera scene becomes Maya's empty scene.
import bpy
from maya_skin import layout, animeditors
from maya_skin.util import load_config

sc = bpy.context.scene
if {o.name for o in bpy.data.objects} == {"Cube", "Light", "Camera"}:
    extra = bpy.data.objects.new("Extra", None)
    sc.collection.objects.link(extra)
    assert not layout.clear_default_scene(sc) and len(bpy.data.objects) == 4  # touched scene: never delete
    bpy.data.objects.remove(extra)
    layout.apply_scene_defaults(sc)
    assert len(bpy.data.objects) == 0 and not bpy.data.meshes and not bpy.data.lights and not bpy.data.cameras
    assert sc.camera is None
assert not layout.clear_default_scene(sc)  # empty scene is a no-op

# Graph Editor / Dope Sheet Maya menus
cfg = load_config("animmenus.json")
assert list(cfg["graph"]) == ["Edit", "View", "Select", "Curves", "Keys", "Tangents", "List", "Show"]
assert list(cfg["dopesheet"]) == ["Edit", "View", "Select", "Keys", "Tangents", "List", "Show"]
bad = []


def walk(items, space):
    for it in items:
        if "submenu" in it:
            walk(it["submenu"], space)
        elif "op" in it:
            mod, name = it["op"].split(".")
            try:
                rna = getattr(getattr(bpy.ops, mod), name).get_rna_type()
                bad.extend(f"{it['op']}:{k}" for k in it.get("props", {}) if k not in rna.properties)
            except Exception:
                bad.append(it["op"])
        elif it.get("prop", "").startswith("window_manager."):
            assert it["prop"].split(".")[1] in bpy.types.WindowManager.bl_rna.properties, it
        elif "prop" in it:
            r = space.bl_rna
            *path, attr = it["prop"].split(".")[1:]
            for p in path:
                r = r.properties[p].fixed_type
            assert attr in r.properties, it


walk([i for m in cfg["graph"].values() for i in m], bpy.types.SpaceGraphEditor)
walk([i for m in cfg["dopesheet"].values() for i in m], bpy.types.SpaceDopeSheetEditor)
assert not bad, bad
assert hasattr(bpy.types, "MAYASKIN_MT_anim_graph_Tangents") and hasattr(bpy.types, "MAYASKIN_MT_anim_dopesheet_Keys")
assert bpy.types.GRAPH_MT_editor_menus.draw is not animeditors._orig["GRAPH_MT_editor_menus"]
bpy.ops.mayaskin.anim_tangent.get_rna_type()
kc = bpy.context.window_manager.keyconfigs.addon
if kc is not None:
    for name, sp in (("Graph Editor", "GRAPH_EDITOR"), ("Dopesheet", "DOPESHEET_EDITOR"), ("Node Editor", "NODE_EDITOR")):
        km = kc.keymaps[name]
        assert km.space_type == sp and any(i.type == "F" for i in km.keymap_items), name
