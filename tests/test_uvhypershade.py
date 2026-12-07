import bpy
from maya_skin import animeditors
from maya_skin.util import load_config

cfg = load_config("animmenus.json")
assert list(cfg["uv"]) == ["Edit", "Create", "Select", "Modify", "Tools", "View", "Image", "Textures", "UV Sets", "Help"]
assert list(cfg["hypershade"]) == ["Edit", "Select", "View", "Create", "Graph", "Window", "Options", "Help"]
bad = []


def walk(items, root):
    for it in items:
        if "submenu" in it:
            walk(it["submenu"], root)
        elif "op" in it:
            mod, name = it["op"].split(".")
            try:
                rna = getattr(getattr(bpy.ops, mod), name).get_rna_type()
                bad.extend(f"{it['op']}:{k}" for k in it.get("props", {}) if k not in rna.properties)
            except Exception:
                bad.append(it["op"])
            if it["op"] == "node.add_node":
                bad.extend([it["props"]["type"]] if not hasattr(bpy.types, it["props"]["type"]) else [])
        elif "prop" in it:
            r = root.bl_rna
            *path, attr = it["prop"].split(".")[1:]
            for p in path:
                r = r.properties[p].fixed_type
            if attr not in r.properties:
                bad.append(it["prop"])


walk([i for m in cfg["uv"].values() for i in m], bpy.types.SpaceImageEditor)
walk([i for m in cfg["hypershade"].values() for i in m], bpy.types.SpaceNodeEditor)
assert not bad, bad
assert hasattr(bpy.types, "MAYASKIN_MT_anim_uv_Create") and hasattr(bpy.types, "MAYASKIN_MT_anim_hypershade_Create")
for n in ("IMAGE_MT_editor_menus", "NODE_MT_editor_menus"):
    assert getattr(bpy.types, n).draw is not animeditors._orig[n]
bpy.ops.mayaskin.node_view.get_rna_type()
kc = bpy.context.window_manager.keyconfigs.addon
if kc is not None:
    assert any(i.type == "W" for i in kc.keymaps["UV Editor"].keymap_items)
    assert sum(i.idname == "mayaskin.node_view" for i in kc.keymaps["Node Editor"].keymap_items) == 3
