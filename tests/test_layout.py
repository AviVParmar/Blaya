import bpy
from maya_skin import layout
assert hasattr(bpy.ops.mayaskin, "toggle_outliner") and hasattr(bpy.ops.mayaskin, "quick_layout")
sc = bpy.data.scenes.new("t")
layout.apply_scene_defaults(sc)
assert sc.render.fps == 24 and sc.unit_settings.system == "NONE"
assert abs(sc.unit_settings.scale_length - 1.0) < 1e-6 and (sc.frame_start, sc.frame_end) == (1, 120)
bpy.data.scenes.remove(sc)
assert hasattr(bpy.ops.mayaskin, "open_editor") and hasattr(bpy.ops.mayaskin, "workspace")
