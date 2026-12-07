import bpy
from mathutils import Vector
from maya_skin import viewport
assert viewport._handle is not None
assert viewport.view_name("PERSP", Vector((0, 0, -1))) == "persp"
assert viewport.view_name("ORTHO", Vector((0, 0, -1))) == "top"
assert viewport.view_name("ORTHO", Vector((0, 0, 1))) == "bottom"
assert viewport.view_name("ORTHO", Vector((0, 1, 0))) == "front"
assert viewport.view_name("ORTHO", Vector((0, -1, 0))) == "back"
assert viewport.view_name("ORTHO", Vector((-1, 0, 0))) == "side"
assert viewport.view_name("ORTHO", Vector((1, 0, 0))) == "left"
assert viewport.view_name("ORTHO", Vector((1, 1, 0)).normalized()) == "ortho"
assert viewport.view_name("CAMERA", Vector((0, 1, 0)), "camera1") == "camera1"
wm = bpy.context.window_manager
assert wm.mayaskin_hud_camera and wm.mayaskin_hud_axis and not wm.mayaskin_hud_poly
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
bpy.ops.mesh.primitive_cube_add()
viewport._dirty()
rows = viewport.poly_rows(bpy.context)
assert rows[0][:3] == ("Verts", 8, 8) and rows[1][1] == 12 and rows[2][1] == 6 and rows[3][1] == 12 and rows[0][3] == 0, rows
bpy.ops.mesh.primitive_cube_add(location=(3, 0, 0))
viewport._dirty()
rows = viewport.poly_rows(bpy.context)
assert rows[0][1:3] == (16, 8), rows  # scene 16 verts, only the new cube selected
# soft-select falloff / colour ramp
assert viewport.falloff(1, "SMOOTH") == 1 and viewport.falloff(0, "SMOOTH") == 0 and abs(viewport.falloff(.5, "SMOOTH") - .5) < 1e-9
assert viewport.falloff(.5, "CONSTANT") == 1 and viewport.falloff(.5, "SHARP") == .25 and viewport.falloff(.25, "ROOT") == .5
assert all(abs(a - b) < 1e-6 for a, b in zip(viewport.soft_colour(1)[:3], (1.0, 1.0, 0.8))) and viewport.soft_colour(0)[0] < .2 and abs(viewport.soft_colour(.45)[1] - .45) < 1e-6
_c = [Vector((i, 0, 0)) for i in range(5)]
assert viewport.soft_distances(_c, [0], 2.5) == {0: 0, 1: 1, 2: 2}
assert sorted(viewport.soft_distances(_c, [0], 2.5, edges=[(0, 1), (2, 3), (3, 4)])) == [0, 1]  # 2 not connected
