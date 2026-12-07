import os
import bpy
from maya_skin.util import load_config
from maya_skin import menus

cfg = load_config("menusets.json")
bad = []
n_menus = 0

def walk(items, path):
    global n_menus
    for it in items:
        if "submenu" in it:
            walk(it["submenu"], path)
        elif "op" in it:
            assert it.get("label"), it
            mod, name = it["op"].split(".")
            if mod == "mayaskin" and os.environ.get("MAYASKIN_ONLY") and not hasattr(bpy.types, "MAYASKIN_OT_" + name):
                continue  # op from another module, not loaded in a single-module run
            try:
                getattr(getattr(bpy.ops, mod), name).get_rna_type()
            except Exception:
                bad.append(it["op"])
            for k, v in it.get("props", {}).items():
                try:
                    p = getattr(getattr(bpy.ops, mod), name).get_rna_type().properties[k]
                    if p.type == 'ENUM' and not p.is_enum_flag and len(p.enum_items):  # dynamic enums list nothing outside a UI context
                        assert v in {e.identifier for e in p.enum_items}, (k, v)  # enum value must be valid
                    elif p.type == 'BOOLEAN':
                        assert isinstance(v, bool)
                except Exception:
                    bad.append(f'{it["op"]}:{k}')

for n, items in cfg["common"].items():
    n_menus += 1; walk(items, n)
assert set(cfg["sets"]) == {"Modeling", "Rigging", "Animation", "FX", "Rendering"}
for s, ms in cfg["sets"].items():
    for n, items in ms.items():
        n_menus += 1; walk(items, n)
assert not bad, f"missing ops/props: {sorted(set(bad))}"

for s, ms in cfg["sets"].items():
    for n in ms:
        assert hasattr(bpy.types, menus._cls_name(s, n)), (s, n)
assert hasattr(bpy.types, menus._cls_name("common", "File"))
assert bpy.types.TOPBAR_MT_editor_menus.draw is menus._draw_menus

wm = bpy.context.window_manager
assert wm.mayaskin_menu_set == "Modeling"
bpy.ops.mayaskin.menu_set(name="Rigging")
assert wm.mayaskin_menu_set == "Rigging"
bpy.ops.mayaskin.menu_set(name="Modeling")
print("menus test ok:", n_menus, "menus")

# option boxes: every "options" item has a valid op, and the wrapper op is registered
n_opt = 0
def _opts(items):
    global n_opt
    for it in items:
        if "submenu" in it:
            _opts(it["submenu"])
        elif it.get("options"):
            n_opt += 1
            assert it["op"].split(".")[0] != "wm", it
for _m in cfg["common"].values():
    _opts(_m)
for _s in cfg["sets"].values():
    for _m in _s.values():
        _opts(_m)
assert n_opt >= 20, n_opt
assert hasattr(bpy.ops.mayaskin, "option_box")

# labelled separators in the Mesh menu, and mode-routed items
_mesh = cfg["sets"]["Modeling"]["Mesh"]
assert {"Combine / Separate", "Remesh / Reduce", "Symmetry"} <= {i["heading"] for i in _mesh if "heading" in i}
assert menus._needs_mode("mesh.subdivide") == ("EDIT", {"MESH"}) and menus._needs_mode("mesh.primitive_cube_add") is None
assert menus._needs_mode("object.join") is None
assert "Cache" in cfg["common"]

# menu_run: object mode -> switches to edit mode, runs, stays in component mode
bpy.ops.object.select_all(action='DESELECT')
_me = bpy.data.meshes.new("mr_m")
_me.from_pydata([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], [], [(0, 1, 2, 3)])
_ob = bpy.data.objects.new("mr", _me)
bpy.context.collection.objects.link(_ob)
bpy.context.view_layer.objects.active = _ob
_ob.select_set(True)
assert bpy.context.mode == 'OBJECT'
bpy.ops.mayaskin.menu_run(idname="mesh.subdivide", props="{}", mode="EDIT")
assert _ob.mode == 'EDIT'
bpy.ops.object.mode_set(mode='OBJECT')
assert len(_ob.data.vertices) > 4
# wrong object type is refused, not an exception
_cam = bpy.data.objects.new("mr_c", bpy.data.cameras.new("mr_cam"))
bpy.context.collection.objects.link(_cam)
bpy.context.view_layer.objects.active = _cam
assert bpy.ops.mayaskin.menu_run(idname="mesh.subdivide", props="{}", mode="EDIT") == {'CANCELLED'}

# --- Display / Modify commands ---
def _rna_path_ok(root, path):
    t = {"view3d": bpy.types.SpaceView3D, "wm": bpy.types.WindowManager, "scene": bpy.types.Scene, "object": bpy.types.Object}[root].bl_rna
    for i, part in enumerate(path):
        p = t.properties[part]
        if i < len(path) - 1:
            t = p.fixed_type
    return True

def _props(items):
    for it in items:
        if "submenu" in it:
            _props(it["submenu"])
        elif "prop" in it:
            root, *path = it["prop"].split(".")
            if root == "wm" and path[0] not in bpy.types.WindowManager.bl_rna.properties:
                assert os.environ.get("MAYASKIN_ONLY"), it  # property from another module (viewport)
                continue
            assert _rna_path_ok(root, path), it
            assert it.get("label"), it
for _m in cfg["common"].values():
    _props(_m)
for _s in cfg["sets"].values():
    for _m in _s.values():
        _props(_m)
_disp = {i.get("label") for i in cfg["common"]["Display"]}
assert {"Grid", "Heads Up Display", "Hide", "Show", "Wireframe Color...", "Object Display", "Transform Display", "Polygons",
        "Frame Selection in All Views"} <= _disp
assert {"Match Transformations", "Reset Transformations", "Center Pivot", "Snap Align Objects"} <= {i.get("label") for i in cfg["common"]["Modify"]}

import mathutils
def _cube(name, loc=(0, 0, 0)):
    me = bpy.data.meshes.new(name)
    me.from_pydata([(-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1), (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)], [],
                   [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    ob.location = loc
    return ob
def _select(*obs):
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[-1]

# Match Transformations: active is the target
_a, _b = _cube("mt_a", (1, 2, 3)), _cube("mt_b")
_b.rotation_euler, _a.rotation_euler, _a.scale = (0.5, 0, 0), (0, 0, 1.0), (2, 2, 2)
bpy.context.view_layer.update()
_select(_b, _a)
bpy.ops.mayaskin.match_transform(part='TRANSLATION')
assert (_b.matrix_world.translation - _a.matrix_world.translation).length < 1e-5 and abs(_b.scale.x - 1) < 1e-5
bpy.ops.mayaskin.match_transform(part='SCALE')
assert abs(_b.scale.x - 2) < 1e-5 and abs(_b.rotation_euler.x - 0.5) < 1e-5
bpy.ops.mayaskin.match_transform(part='ROTATION')
assert abs(_b.rotation_euler.x) < 1e-5 and abs(_b.rotation_euler.z - 1.0) < 1e-5
_select(_b)
assert bpy.ops.mayaskin.match_transform(part='ALL') == {'CANCELLED'}  # no second object
# Reset Transformations
_select(_b)
bpy.ops.mayaskin.reset_transform(part='ALL')
assert _b.location.length == 0 and tuple(_b.scale) == (1, 1, 1) and _b.rotation_euler.z == 0
# Template / Untemplate
_select(_a)
bpy.ops.mayaskin.object_display(action='TEMPLATE')
assert _a.display_type == 'WIRE' and _a.hide_select and not _a.select_get()
bpy.ops.mayaskin.object_display(action='UNTEMPLATE')  # nothing selected: untemplates all templated
assert _a.display_type == 'TEXTURED' and not _a.hide_select and "mayaskin_prev_display" not in _a
_select(_a)
bpy.ops.mayaskin.object_display(action='BOUNDS')
assert _a.display_type == 'BOUNDS'
_select(_a)
bpy.ops.mayaskin.object_display(action='NO_BOUNDS')
assert _a.display_type == 'TEXTURED'
bpy.ops.mayaskin.object_display(action='AXES')
assert _a.show_axis
# Hide / Show (+ last hidden, by type)
_select(_a)
bpy.ops.mayaskin.visibility(action='HIDE_SEL')
assert _a.hide_get() and not _b.hide_get()
bpy.ops.mayaskin.visibility(action='SHOW_LAST')
assert not _a.hide_get()
bpy.ops.mayaskin.visibility(action='HIDE_TYPE', kind='GEOMETRY')
assert _a.hide_get() and _b.hide_get()
assert bpy.ops.mayaskin.visibility(action='HIDE_TYPE', kind='JOINTS') == {'CANCELLED'}
bpy.ops.mayaskin.visibility(action='SHOW_TYPE', kind='GEOMETRY')
assert not _a.hide_get() and not _b.hide_get()
# Center Pivot: origin moves to the bounding-box centre
_c = _cube("cp_c")
for _v in _c.data.vertices:
    if _v.co.x > 0:
        _v.co.x += 5  # bbox x range -1..6, centre 2.5
_select(_c)
_it = next(i for i in cfg["common"]["Modify"] if i.get("label") == "Center Pivot")
bpy.ops.object.origin_set(**_it["props"])
assert abs(_c.matrix_world.translation.x - 2.5) < 1e-5, _c.matrix_world.translation
print("display/modify tests ok")
