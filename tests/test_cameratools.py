import bpy
from mathutils import Quaternion, Vector
from maya_skin import cameratools as ct

for n in ("camera_tool", "view_home", "look_at_selection", "bookmark_add", "bookmark_goto", "bookmark_remove", "bookmark_editor",
          "pan_zoom_2d", "pan_zoom_2d_reset"):
    assert hasattr(bpy.ops.mayaskin, n), n
assert hasattr(bpy.types, "MAYASKIN_MT_bookmarks")
a = (Vector((0, 0, 0)), Quaternion((1, 0, 0, 0)), 10.0, 50.0)
b = (Vector((2, 0, 0)), Quaternion((0, 0, 0, 1)), 20.0, 100.0)
assert ct.lerp_view(a, b, 0)[2] == 10.0 and ct.lerp_view(a, b, 1)[0] == b[0]
m = ct.lerp_view(a, b, 0.5)
assert abs(m[0].x - 1) < 1e-6 and abs(m[2] - 15) < 1e-6 and abs(m[3] - 75) < 1e-6
bm = bpy.context.scene.mayaskin_bookmarks.add()
bm.name = "t"
assert len(bpy.context.scene.mayaskin_bookmarks) == 1
bpy.context.scene.mayaskin_bookmarks.clear()
