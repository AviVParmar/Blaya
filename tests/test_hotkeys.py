import bpy
from maya_skin import hotkeys as hk

# --- view history (pure) ---
A, B, C = ("a",), ("b",), ("c",)
hk._hist.clear()
hk.hist_sample(1, A); hk.hist_sample(1, B); hk.hist_sample(1, B)  # B settled
hk.hist_sample(1, C); hk.hist_sample(1, C)                         # C settled
assert hk.hist_step(1, C, -1) == B and hk.hist_step(1, B, -1) == A
assert hk.hist_step(1, A, -1) is None
assert hk.hist_step(1, A, 1) == B and hk.hist_step(1, B, 1) == C and hk.hist_step(1, C, 1) is None
hk.hist_step(1, C, -1)  # at B; new view discards redo
hk.hist_sample(1, ("d",)); hk.hist_sample(1, ("d",))
assert hk._hist[1]["items"] == [A, B, ("d",)]
assert hk.hist_step(1, ("e",), -1) == ("d",)  # unsettled current view is flushed first
hk._hist.clear()

# --- smooth preview ---
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete()
bpy.ops.mesh.primitive_cube_add()
o = bpy.context.object
bpy.ops.mayaskin.smooth_preview(level=1)
assert hk.PREVIEW not in o.modifiers  # 1 on a plain mesh adds nothing
bpy.ops.mayaskin.smooth_preview(level=3)
m = o.modifiers[hk.PREVIEW]
assert m.type == 'SUBSURF' and m.show_viewport and not m.show_in_editmode
bpy.ops.mayaskin.smooth_preview(level=2); assert m.show_viewport and m.show_in_editmode
bpy.ops.mayaskin.smooth_preview(delta=1); assert m.levels == 3
bpy.ops.mayaskin.smooth_preview(level=1); assert not m.show_viewport
assert len(o.modifiers) == 1

# --- group ---
o.location = (1, 2, 3)
bpy.ops.mayaskin.group()
g = bpy.context.object
assert g.type == 'EMPTY' and o.parent is g and tuple(o.matrix_world.translation) == (1, 2, 3)

# --- hold state stack (snap restore) ---
ts = bpy.context.scene.tool_settings
ts.use_snap, ts.snap_elements = False, {'FACE'}
hk._held.append("GRID"); hk._apply(ts)
assert ts.use_snap and ts.snap_elements == {'GRID'}
hk._held.append("POINT"); hk._apply(ts)
assert ts.snap_elements == {'VERTEX'}
hk._held.remove("POINT"); hk._apply(ts)
assert ts.snap_elements == {'GRID'}
hk._held.remove("GRID"); hk._apply(ts)
assert not ts.use_snap and ts.snap_elements == {'FACE'} and not hk._orig
hk._held.append("PIVOT"); hk._apply(ts); assert ts.use_transform_data_origin
hk._held.clear(); hk._apply(ts); assert not ts.use_transform_data_origin
hk._held[:] = ["PIVOT", "POINT"]; hk._apply(ts)  # D then V: pivot edit AND vertex snap
assert ts.use_transform_data_origin and ts.use_snap and ts.snap_elements == {'VERTEX'}
hk._held.remove("PIVOT"); hk._apply(ts); assert not ts.use_transform_data_origin and ts.snap_elements == {'VERTEX'}
hk._held.clear(); hk._apply(ts); assert not ts.use_snap and ts.snap_elements == {'FACE'} and not hk._orig

# --- keymap wiring (only when the keymap module is loaded too) ---
import maya_skin
if any(m.__name__.endswith("keymap") for m in maya_skin._loaded) and bpy.context.window_manager.keyconfigs.addon:
    from maya_skin import keymap
    ids = {(i.idname, i.type) for _, i in keymap._items}
    assert ("mayaskin.hold", "X") in ids and ("mayaskin.view_history", "LEFT_BRACKET") in ids
    hold = next(i for _, i in keymap._items if i.idname == "mayaskin.hold" and i.type == "V")
    assert hold.properties.mode == "POINT"

# --- Duplicate with Transform: Ctrl+D, move, Shift+D twice -> equal steps
bpy.ops.object.select_all(action='DESELECT')
_src = bpy.data.objects.new("dwt_src", bpy.data.meshes.new("dwt_m"))
bpy.context.collection.objects.link(_src)
_src.select_set(True); bpy.context.view_layer.objects.active = _src
bpy.ops.mayaskin.duplicate_with_transform(repeat=False)
_d1 = bpy.context.active_object
assert _d1 is not _src and _d1.select_get() and not _src.select_get()
_d1.location = (2, 1, 0); _d1.rotation_euler = (0, 0, 0.5); bpy.context.view_layer.update()
bpy.ops.mayaskin.duplicate_with_transform(repeat=True)
_d2 = bpy.context.active_object
bpy.ops.mayaskin.duplicate_with_transform(repeat=True)
_d3 = bpy.context.active_object
_delta = _d1.matrix_world @ _src.matrix_world.inverted()
for _a, _b in ((_d1, _d2), (_d2, _d3)):
    _m = _b.matrix_world @ _a.matrix_world.inverted()
    assert all(abs(_m[i][j] - _delta[i][j]) < 1e-5 for i in range(4) for j in range(4)), (_m, _delta)
assert len({_src, _d1, _d2, _d3}) == 4

# --- Maya primitives: default size + smooth-by-angle normals ---
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete()
bpy.ops.mayaskin.create_primitive(kind='SPHERE')
sph = bpy.context.object
assert abs(max(sph.dimensions) - 2) < 1e-4 and all(p.use_smooth for p in sph.data.polygons)
bpy.ops.mayaskin.create_primitive(kind='CUBE')
cu = bpy.context.object
assert all(abs(d - 1) < 1e-5 for d in cu.dimensions), tuple(cu.dimensions)
assert all(e.use_edge_sharp for e in cu.data.edges)  # 90 degree edges stay hard
bpy.ops.mayaskin.create_primitive(kind='PLANE')
assert abs(bpy.context.object.dimensions.x - 1) < 1e-5
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete()

# --- Duplicate a group copies its children (Maya duplicates the hierarchy) ---
bpy.ops.mayaskin.create_primitive(kind='CUBE'); bpy.ops.mayaskin.group()
_g = bpy.context.object
bpy.ops.mayaskin.duplicate_with_transform()
_gd = bpy.context.object
assert _gd is not _g and len(_gd.children) == 1 and _gd.children[0] is not _g.children[0] and len(_g.children) == 1
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete()

# --- paint/sculpt hold kinds (B size / M strength / N value) ---
assert hk.drag_value("SIZE", 50, 20) == 60 and hk.drag_value("SIZE", 50, -1000) == 1 and hk.drag_value("SIZE", 50, 10**6) == 500
assert abs(hk.drag_value("STRENGTH", 0.5, 100) - 0.8) < 1e-6 and hk.drag_value("STRENGTH", 0.5, -10**4) == 0
assert hk.drag_value("VALUE", 0.5, 10**4) == 1.0 and hk.drag_value("VALUE", 0.5, -10**4) == 0
for k in hk._PAINT:
    assert k in bpy.ops.mayaskin.hold.get_rna_type().properties["mode"].enum_items.keys()
# every Maya sculpt tool maps to a real Essentials brush asset; the shelf has a button per tool
import glob, json, os
_f = glob.glob(os.path.join(bpy.utils.resource_path('LOCAL'), "datafiles/assets/brushes/essentials_brushes-mesh_sculpt.blend"))
if _f:
    with bpy.data.libraries.load(_f[0], assets_only=True) as (_a, _b):
        _names = set(_a.brushes)
    assert set(hk.SCULPT_BRUSHES.values()) <= _names, set(hk.SCULPT_BRUSHES.values()) - _names
_shelf = json.load(open(os.path.join(os.path.dirname(hk.__file__), "config/shelves.json")))
assert {b["props"]["tool"] for b in _shelf["Sculpting"] if b.get("op") == "mayaskin.sculpt_brush"} == set(hk.SCULPT_BRUSHES)
assert "Freeze" in hk.SCULPT_BRUSHES and hk.SCULPT_BRUSHES["Freeze"] == "Mask"
# keymap wiring: B/M/N only in paint keymaps
from maya_skin import keymap
if any(m.__name__.endswith("keymap") for m in maya_skin._loaded) and bpy.context.window_manager.keyconfigs.addon:
    for _km in ("Sculpt", "Weight Paint", "Vertex Paint", "Image Paint"):
        _got = {i.type: i.properties.mode for k, i in keymap._items if k.name == _km and i.idname == "mayaskin.hold"}
        assert _got == {"B": "SIZE", "M": "STRENGTH", "N": "VALUE"}, (_km, _got)

# --- MMB manipulate: active handle capture, plane, gizmo size ---
hk._axis.clear()
from types import SimpleNamespace as NS
def _wm(idname, axis): return NS(operators=[NS(bl_idname="mesh.select_all", properties=NS()), NS(bl_idname=idname, properties=NS(constraint_axis=axis))])
hk._sync_axis(_wm("transform.translate", (True, False, False)))  # fake gizmo X drag record (wm.operators is empty headless)
assert hk._axis["translate"] == (True, False, False), hk._axis
hk._sync_axis(_wm("TRANSFORM_OT_resize", (False, False, False)))  # runtime bl_idname spelling
assert hk._axis["resize"] == (False, False, False) and hk._axis["translate"] == (True, False, False)
hk._sync_axis(_wm("mesh.select_all", (True, True, True))); hk._sync_axis(NS(operators=[]))  # ignored / no crash
hk.store_axis("object.select_all", (True, True, True)); assert "object" not in hk._axis and len(hk._axis) == 2
assert hk.plane_axis((True, False, False)) == (False, True, True) and hk.plane_axis((False,) * 3) == (False,) * 3
assert hk.plane_axis((True, True, False)) == (True, True, False)
if not bpy.app.background:
    pass
else:
    from maya_skin import keymap as _km
    ids = {(k.idname, k.type, k.shift, k.ctrl) for _, k in _km._items}
    assert ("mayaskin.mmb_manipulate", "MIDDLEMOUSE", False, False) in ids and ("mayaskin.mmb_manipulate", "MIDDLEMOUSE", False, True) in ids
    for t in ("EQUAL", "MINUS", "NUMPAD_PLUS", "NUMPAD_MINUS"):
        assert any(i[:2] == ("mayaskin.gizmo_size", t) for i in ids), t
v = bpy.context.preferences.view
g0 = v.gizmo_size
v.gizmo_size = 195
class _A: type = 'VIEW_3D'
hk.MAYASKIN_OT_gizmo_size.execute(type("S", (), {"delta": 10})(), bpy.context); assert v.gizmo_size == 200
hk.MAYASKIN_OT_gizmo_size.execute(type("S", (), {"delta": -500})(), bpy.context); assert v.gizmo_size == 10
v.gizmo_size = g0
hk._axis.clear(); hk.store_axis("transform.translate", (True, False, False))
hk._plane["translate"] = hk.plane_axis((True, False, False))
hk.store_axis("TRANSFORM_OT_translate", (False, True, True)); assert hk._axis["translate"] == (True, False, False)  # own plane drag ignored
hk.store_axis("transform.translate", (False, False, True)); assert hk._axis["translate"] == (False, False, True) and not hk._plane
hk._axis.clear(); hk._plane.clear()

# --- Shift+drag manipulator extrude: handle hit-test with a fake orthographic projection (100 px per unit, gizmo radius = 1 unit) ---
import json, os
from mathutils import Vector as _V
_proj = lambda w: _V((500 + w.x * 100 + w.z * 35, 500 + w.y * 100 + w.z * 35))  # oblique so no axis is degenerate
_ax = [_V((1, 0, 0)), _V((0, 1, 0)), _V((0, 0, 1))]
_O = _V((0, 0, 0))
def _hit(kind, x, y): return hk.manip_hit(kind, _V((500 + x, 500 + y)), _O, _ax, _proj, 1.0, 10, 100)
assert _hit("translate", 0, 0) == ('view',) and _hit("translate", 5, -5) == ('view',)            # centre
assert _hit("translate", 60, 0) == ('axis', 0) and _hit("translate", 0, 60) == ('axis', 1)        # arrows
assert _hit("translate", 110, 3) == ('axis', 0)
assert _hit("translate", 140, 0) is None and _hit("translate", 77, 77) is None and _hit("translate", -80, 0) is None  # past tip / off handles / backwards
assert _hit("translate", 57, 57) == ('plane', 2) and _hit("translate", 20, 80) == ('plane', 0)   # plane squares (u,v = 0.42..0.72), i = normal axis
assert _hit("resize", 100, 0) == ('axis', 0) and _hit("resize", 140, 0) is None                    # scale arrow is shorter
assert _hit("resize", 120, 0) == ('view',)                                                         # scale outer ring = uniform
assert _hit("rotate", 100, 0)[0] == 'axis'                                                         # ring = circle in the plane normal to an axis
assert _hit("rotate", 0, 0) == ('ball',) and _hit("rotate", 120, 0) == ('view',) and _hit("rotate", 200, 0) is None
assert any(d.get("idname") == "mayaskin.shift_extrude" and d["keymap"] == "Generic Gizmo Maybe Drag" and d["shift"] and d["value"] == "CLICK_DRAG"
           for d in json.load(open(os.path.join(os.path.dirname(hk.__file__), "config", "keymap.json"))))
