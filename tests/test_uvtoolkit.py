import bpy, bmesh
from maya_skin import uvtoolkit as U
assert hasattr(bpy.types, "MAYASKIN_PT_uvtoolkit") and hasattr(bpy.ops.mayaskin, "uvt")
# texel density on a 2x2 quad whose UVs span 0..1: sqrt(1/4)*1024 = 512
bm = bmesh.new()
vs = [bm.verts.new(c) for c in ((0, 0, 0), (2, 0, 0), (2, 2, 0), (0, 2, 0))]
f = bm.faces.new(vs)
uv = bm.loops.layers.uv.verify()
for l, p in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
    l[uv].uv = p
assert abs(U.texel_density([f], uv, 1024) - 512) < 1e-3
U.set_texel_density([f], uv, 1024, 1024)
assert abs(U.texel_density([f], uv, 1024) - 1024) < 1e-3 and abs(U.center([f], uv)[0] - 0.5) < 1e-6
# stack: two disjoint quads, centres end up equal
vs2 = [bm.verts.new((x + 5, y, 0)) for x, y in ((0, 0), (1, 0), (1, 1), (0, 1))]
g = bm.faces.new(vs2)
for l, p in zip(g.loops, ((3, 3), (4, 3), (4, 4), (3, 4))):
    l[uv].uv = p
assert len(U.shells([f, g], uv)) == 2
U.stack_shells([f, g], uv)
c1, c2 = U.center([f], uv), U.center([g], uv)
assert abs(c1[0] - c2[0]) < 1e-6 and abs(c1[1] - c2[1]) < 1e-6
U.planar([f], uv, "BEST")
assert abs(U.center([f], uv)[0] - 0.5) < 1e-6
bm.free()
# operator end to end on a cube in edit mode (selection kinds, planar, texel density, unfold)
bpy.ops.mesh.primitive_cube_add()
s = bpy.context.scene
assert bpy.ops.mayaskin.uvt(kind="FACE") == {'FINISHED'} and bpy.context.mode == 'EDIT_MESH'
bpy.ops.mesh.select_all(action='SELECT')
s.mayaskin_uvt_map = 1024
assert bpy.ops.mayaskin.uvt(kind="TD_GET") == {'FINISHED'} and s.mayaskin_uvt_td > 0
s.mayaskin_uvt_td = 100
bpy.ops.mayaskin.uvt(kind="TD_SET"); bpy.ops.mayaskin.uvt(kind="TD_GET")
assert abs(s.mayaskin_uvt_td - 100) < 0.5, s.mayaskin_uvt_td
assert bpy.ops.mayaskin.uvt(kind="PLANAR_Z") == {'FINISHED'}
assert bpy.ops.mayaskin.uvt(kind="STACK") == {'FINISHED'}
bpy.ops.mayaskin.uvt(kind="UNFOLD")
bpy.ops.object.mode_set(mode='OBJECT')
