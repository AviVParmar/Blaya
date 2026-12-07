import bpy
assert hasattr(bpy.types, "MAYASKIN_MT_outliner_display")
from maya_skin import outliner
assert outliner._km and outliner._km[0][1].idname == "mayaskin.outliner_mmb_parent" and outliner._km[0][1].type == 'MIDDLEMOUSE' and outliner._km[0][1].value == 'PRESS'
# parenting keeps the world transform (what the MMB drop does)
a = bpy.data.objects.new("olA", None); b = bpy.data.objects.new("olB", None)
for o in (a, b): bpy.context.scene.collection.objects.link(o)
b.location = (3, 0, 0)
bpy.context.view_layer.update()
for o in bpy.context.selected_objects: o.select_set(False)
for o in (a, b): o.select_set(True)
bpy.context.view_layer.objects.active = a
outliner.reparent([b], a)
assert b.parent is a and abs(b.matrix_world.translation.x - 3) < 1e-6
a.location = (0, 5, 0)
outliner.reparent([a], b)  # cycle refused
assert a.parent is None
outliner.reparent([b], None)
assert b.parent is None and abs(b.matrix_world.translation.x - 3) < 1e-6
for o in (b, a):
    bpy.data.objects.remove(o)
