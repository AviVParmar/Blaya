import bpy
from maya_skin import animeditors as ae, attreditor

# option box: our ops with a custom draw() expose optbox; native ops do not
for op in (bpy.ops.mayaskin.constrain, bpy.ops.mayaskin.create_primitive):
    assert "optbox" in op.get_rna_type().properties
assert "optbox" not in bpy.ops.mesh.bevel.get_rna_type().properties

# ghost frame list
assert ae.ghost_frames(50, 3, 3, 5, 1, 100) == [35, 40, 45, 55, 60, 65]
assert ae.ghost_frames(2, 9, 1, 1, 1, 100) == [1, 3]  # clipped to range, <=4 each side
assert len(ae.ghost_frames(50, 9, 9, 1, 1, 100)) == 8

# browser helpers
for k in ("LAMBERT", "BLINN", "PHONG"):
    attreditor.new_material(k)
assert len(attreditor.hs_materials()) >= 3
bpy.ops.mayaskin.hs_create(kind="STANDARD")
assert bpy.context.window_manager["mayaskin_hs_sel"].startswith("standardSurface")
bpy.data.materials.new("orphan")
n = len(bpy.data.materials)
bpy.data.materials["orphan"].use_fake_user = False
bpy.ops.mayaskin.hs_delete_unused('EXEC_DEFAULT')
assert "orphan" not in bpy.data.materials

# motion trail + ghost on an animated cube
bpy.ops.mesh.primitive_cube_add()
ob = bpy.context.object
for f, x in ((1, 0), (20, 5)):
    ob.location.x = x
    ob.keyframe_insert("location", frame=f)
bpy.context.scene.frame_end = 20
bpy.ops.mayaskin.motion_trail(action='CREATE')
assert ob.motion_path is not None and len(ob.motion_path.points) == 20
bpy.ops.mayaskin.motion_trail(action='DELETE')
assert ob.motion_path is None
bpy.context.scene.frame_set(10)
bpy.ops.mayaskin.ghost(action='GHOST', step=3)
assert len(ae._ghosts[ob.name]) == 6 and bpy.context.scene.frame_current == 10
assert ae._ghost_handle
bpy.ops.mayaskin.ghost(action='UNGHOST_ALL')
assert not ae._ghosts and not ae._ghost_handle
bpy.data.objects.remove(ob)
print("test_hsghost OK")
