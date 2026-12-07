import bpy
from maya_skin import animeditors as ae
from maya_skin.channelbox import _fcurves

bpy.ops.mesh.primitive_cube_add()
ob = bpy.context.active_object
for f, v in ((1, 0.0), (10, 5.0), (20, 2.0)):
    ob.location = (v, v * 2, 0)
    ob.keyframe_insert("location", frame=f)
fcs = _fcurves(ob)
fx, fy = [c for c in fcs if c.data_path == "location" and c.array_index in (0, 1)]
for c in fcs:
    c.select = c is fx
orig = [tuple(k.co) for k in fx.keyframe_points]

# buffer curve snapshot -> edit -> swap -> swap round trip
bpy.ops.mayaskin.anim_buffer(action="SNAPSHOT")
assert set(ae._buffer) == {(ob.name, "location", 0)}
fx.keyframe_points[1].co.y = 9.0
fx.update()
edited = [tuple(k.co) for k in fx.keyframe_points]
assert edited != orig
bpy.ops.mayaskin.anim_buffer(action="SWAP")
assert [tuple(k.co) for k in fx.keyframe_points] == orig
assert [p[0] for p in ae._buffer[(ob.name, "location", 0)]] == edited
bpy.ops.mayaskin.anim_buffer(action="SWAP")
assert [tuple(k.co) for k in fx.keyframe_points] == edited
assert len(ae._buf_handle) == 1
line = ae.buffer_polyline(ae._pts(fx))
assert len(line) > len(orig) and line[0] == orig[0] and line[-1] == orig[-1]
bpy.ops.mayaskin.anim_buffer(action="CLEAR")
assert not ae._buffer and not ae._buf_handle

# isolate curve display hides unselected curves; second run restores
bpy.ops.mayaskin.anim_isolate()
assert not fx.hide and fy.hide
bpy.ops.mayaskin.anim_isolate()
assert not fx.hide and not fy.hide and not ae._isolated

# Graph Editor stats fields / insert keys / breakdowns
assert ae.stat_value("12.5", 3) == 12.5 and ae.stat_value("+=5", 3) == 8 and ae.stat_value("-= 5", 3) == -2
assert ae.stat_value("*=2", 3) == 6 and ae.stat_value("abc", 3) is None and ae.stat_value("", 3) is None
wm = bpy.context.window_manager
for c in fcs:
    for k in c.keyframe_points:
        k.select_control_point = False
fx.keyframe_points[1].select_control_point = True
assert wm.mayaskin_ge_frame == "10" and wm.mayaskin_ge_value == "9", (wm.mayaskin_ge_frame, wm.mayaskin_ge_value)
wm.mayaskin_ge_frame = "+=5"
assert fx.keyframe_points[1].co.x == 15 and fx.keyframe_points[1].handle_left.x < 15 and wm.mayaskin_ge_frame == "15"
wm.mayaskin_ge_value = "12.5"
assert fx.keyframe_points[1].co.y == 12.5 and wm.mayaskin_ge_value == "12.5"
fx.keyframe_points[0].select_control_point = True
assert wm.mayaskin_ge_frame == "" and wm.mayaskin_ge_value == ""  # keys differ -> blank
wm.mayaskin_ge_value = "4"
assert all(k.co.y == 4 for k in list(fx.keyframe_points)[:2])
wm.mayaskin_ge_value = "junk"
assert fx.keyframe_points[0].co.y == 4
bpy.ops.mayaskin.anim_keytype(type="BREAKDOWN")
assert [k.type for k in fx.keyframe_points] == ["BREAKDOWN", "BREAKDOWN", "KEYFRAME"]
bpy.ops.mayaskin.anim_keytype(type="KEYFRAME")
assert all(k.type == "KEYFRAME" for k in fx.keyframe_points)
fx.select = True
before = fx.evaluate(17)
n = len(fx.keyframe_points)
r = ae.insert_keys(bpy.context, 17)
assert r >= 1 and len(fx.keyframe_points) == n + 1
assert abs(fx.evaluate(17) - before) < 1e-4 and any(k.co.x == 17 and abs(k.co.y - before) < 1e-4 for k in fx.keyframe_points)
