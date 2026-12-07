import bpy, bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from maya_skin import preselect as ps

assert hasattr(bpy.ops.mayaskin, "preselect_watch")
assert hasattr(bpy.types.WindowManager, "mayaskin_preselect")
assert ps.nearest_index_2d((0, 0), [(5, 5), None, (1, 1), (-3, 0)]) == 2
assert ps.nearest_index_2d((0, 0), [None]) == -1
assert abs(ps.seg_dist_2d((1, 1), (0, 0), (2, 0)) - 1) < 1e-6
assert abs(ps.seg_dist_2d((5, 0), (0, 0), (2, 0)) - 3) < 1e-6
assert abs(ps.seg_dist_2d((1, 1), (0, 0), (0, 0)) - 2 ** 0.5) < 1e-6

_bm = bmesh.new()
bmesh.ops.create_cube(_bm, size=2.0)
_bm.faces.ensure_lookup_table()
_bm.verts.ensure_lookup_table()
_bm.edges.ensure_lookup_table()
_bvh = BVHTree.FromBMesh(_bm)
_proj = lambda co: (co.x, co.y)   # orthographic along -Z
_o, _d = Vector((0.9, 0.8, 5)), Vector((0, 0, -1))
_f = ps.pick(_bm, _bvh, _o, _d, 'FACE', _proj, (0.9, 0.8))
assert _f[0] == 'FACE' and _bm.faces[_f[1]].normal.z > 0.9
_v = _bm.verts[ps.pick(_bm, _bvh, _o, _d, 'VERT', _proj, (0.9, 0.8))[1]]
assert (_v.co.x, _v.co.y, _v.co.z) == (1, 1, 1)
_e = _bm.edges[ps.pick(_bm, _bvh, _o, _d, 'EDGE', _proj, (0.9, 0.0))[1]]
assert sorted((v.co.x, v.co.y, v.co.z) for v in _e.verts) == [(1, -1, 1), (1, 1, 1)]
assert ps.pick(_bm, _bvh, Vector((5, 5, 5)), _d, 'FACE', _proj, (5, 5)) is None
_bm.free()
