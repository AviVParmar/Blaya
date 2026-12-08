import bpy
from bl_ui import space_dopesheet
from maya_skin import timeslider
assert space_dopesheet.DOPESHEET_HT_editor_buttons.__dict__["draw_header"] is not timeslider._orig
assert hasattr(bpy.ops.mayaskin, "set_fps") and hasattr(bpy.types, "MAYASKIN_MT_fps")
bpy.ops.mayaskin.set_fps(fps=30)
assert bpy.context.scene.render.fps == 30
bpy.ops.mayaskin.set_fps(fps=24)

# ---- time slider range / key ops / menu
from maya_skin import channelbox
wm, sc = bpy.context.window_manager, bpy.context.scene
for n in ("MAYASKIN_MT_timeslider", "MAYASKIN_MT_ts_tangents", "MAYASKIN_MT_ts_speed", "MAYASKIN_MT_ts_loop"):
    assert hasattr(bpy.types, n), n
bpy.ops.mesh.primitive_cube_add()
ob = bpy.context.active_object
for f in (1, 5, 10, 15):
    sc.frame_set(f)
    ob.location.x = f
    ob.keyframe_insert("location", index=0)
fc = channelbox._fcurves(ob)[0]
frames = lambda: [round(k.co.x) for k in fc.keyframe_points]
assert frames() == [1, 5, 10, 15]
sc.frame_set(5)
bpy.ops.mayaskin.ts_keys(action="DELETE")          # no range: key at the current frame
assert frames() == [1, 10, 15]
wm.mayaskin_ts_range, wm.mayaskin_ts_range_on = (10, 15), True
bpy.ops.mayaskin.ts_keys(action="CUT")
assert frames() == [1]
sc.frame_set(20)
bpy.ops.mayaskin.ts_keys(action="PASTE")
assert frames() == [1, 20, 25], frames()
wm.mayaskin_ts_range = (20, 25)
bpy.ops.mayaskin.ts_keys(action="TANGENT", kind="LINEAR")
assert fc.keyframe_points[1].interpolation == "LINEAR"
wm.mayaskin_ts_range_on = False
bpy.ops.mayaskin.ts_keys(action="SET_RANGE")
assert sc.use_preview_range and (sc.frame_preview_start, sc.frame_preview_end) == (1, 25)
sc.use_preview_range = False
bpy.ops.mayaskin.ts_speed(sync="FRAME_DROP", fps=30)
assert sc.sync_mode == "FRAME_DROP" and sc.render.fps == 30
bpy.ops.mayaskin.ts_speed(sync="NONE", fps=24)
# Playback Looping "Once" handler stops playback at the end
wm.mayaskin_ts_loop = "ONCE"
timeslider._last[0] = None
timeslider._loop_once(sc)
wm.mayaskin_ts_loop = "CONTINUOUS"

# ---- Maya bottom rows: range-bar drag math (clamped to the animation range), field parsing, range/field setters
rd = timeslider.range_drag
assert rd('L', 10, 100, 20, 1, 120) == (30, 100) and rd('L', 10, 100, -50, 1, 120) == (1, 100)
assert rd('L', 10, 100, 500, 1, 120) == (100, 100)               # start cannot pass the end
assert rd('R', 10, 100, -20, 1, 120) == (10, 80) and rd('R', 10, 100, 500, 1, 120) == (10, 120)
assert rd('R', 10, 100, -500, 1, 120) == (10, 10)                # end cannot pass the start
assert rd('M', 10, 100, 5, 1, 120) == (15, 105) and rd('M', 10, 100, 500, 1, 120) == (30, 120)
assert rd('M', 10, 100, -500, 1, 120) == (1, 91) and rd('A', 10, 100, 7, 1, 120) == (10, 100)
assert timeslider.parse_frame(" 42 ") == 42 and timeslider.parse_frame("12.6") == 13 and timeslider.parse_frame("-3") == -3
assert timeslider.parse_frame("") is None and timeslider.parse_frame("abc") is None
assert timeslider.area_kind(None) is None
sc.use_preview_range = False
sc.frame_start, sc.frame_end = 1, 120
assert timeslider.playback_range(sc) == (1, 120)
timeslider.set_field(sc, "pe", 80)                                # right handle 120 -> 80
assert sc.use_preview_range and timeslider.playback_range(sc) == (1, 80)
timeslider.set_field(sc, "ps", 30)
assert timeslider.playback_range(sc) == (30, 80)
timeslider.set_field(sc, "ps", 500)                               # clamped into the animation range, end follows
assert timeslider.playback_range(sc) == (120, 120)
timeslider.set_playback_range(sc, 10, 90)
timeslider.set_field(sc, "ae", 60)                                # shrinking the animation range pulls the playback range in
assert timeslider.playback_range(sc) == (10, 60)
timeslider.toggle_full_range(sc)                                  # double-click: full range ...
assert not sc.use_preview_range and timeslider.playback_range(sc) == (1, 60)
timeslider.toggle_full_range(sc)                                  # ... and back to the previous playback range
assert sc.use_preview_range and timeslider.playback_range(sc) == (10, 60)
sc.use_preview_range = False
sc.frame_start, sc.frame_end = 1, 120
timeslider.set_field(sc, "frame", 33)
assert sc.frame_current == 33
assert hasattr(bpy.types, "MAYASKIN_MT_ts_layers") and hasattr(bpy.types, "MAYASKIN_PT_animprefs") and hasattr(bpy.ops.mayaskin, "bb_click")
