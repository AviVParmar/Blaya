import bpy
assert hasattr(bpy.types, "MAYASKIN_PT_modtoolkit") and hasattr(bpy.ops.mayaskin, "toggle_modtoolkit")
bpy.ops.mesh.primitive_cube_add()
ts = bpy.context.scene.tool_settings
bpy.ops.mayaskin.mtk(kind="EDGE")
assert bpy.context.mode == 'EDIT_MESH' and tuple(ts.mesh_select_mode) == (False, True, False)
bpy.ops.mayaskin.mtk(kind="MULTI")
assert tuple(ts.mesh_select_mode) == (True, True, True)
bpy.ops.mayaskin.mtk(kind="UV")
assert tuple(ts.mesh_select_mode) == (False, False, True)
bpy.ops.mayaskin.mtk(kind="CON_SURF")
assert ts.use_snap and ts.snap_elements == {'FACE_PROJECT'}
bpy.ops.mayaskin.mtk(kind="CON_OFF")
assert not ts.use_snap
bpy.ops.mayaskin.mtk(kind="OBJECT")
assert bpy.context.mode == 'OBJECT'
if not bpy.app.background:
    bpy.ops.mayaskin.mtk(kind="WELD")
    assert ts.use_mesh_automerge and ts.snap_elements == {'VERTEX'}

# Multi-Cut / Insert Edge Loop / Target Weld helpers
import bmesh
from mathutils import Vector
from maya_skin import modtoolkit as mt
segs = [((0, 0), (100, 0)), ((0, 50), (100, 50))]
assert mt.pick_edge(segs, (25, 5)) == (0, 0.25) and mt.pick_edge(segs, (25, 40)) == (1, 0.25)
assert mt.pick_edge(segs, (25, 25)) is None and mt.pick_edge(segs, (-5, 0)) == (0, 0.0)
assert mt.slide_factor(0.5) == 0 and abs(mt.slide_factor(0.0)) == 1 and abs(mt.slide_factor(0.64, snap=True) - 0.2) < 1e-9
assert abs(abs(mt.slide_factor(0.27, snap=True)) - 0.4) < 1e-9
assert mt.pick_vert([(0, 0), (10, 0), None], (9, 1), skip=1) == 0 and mt.pick_vert([(0, 0)], (50, 50)) is None
bm = bmesh.new()
bmesh.ops.create_grid(bm, x_segments=3, y_segments=3, size=1.5)
bm.verts.ensure_lookup_table(); n = len(bm.verts); a = bm.verts[0]; b = bm.verts[1]; bc = b.co.copy()
mt.weld(bm, a, b)
assert len(bm.verts) == n - 1 and any((v.co - bc).length < 1e-6 for v in bm.verts)
bm.free()
for c in ("multicut", "insert_loop", "target_weld"):
    getattr(bpy.ops.mayaskin, c).get_rna_type()

# ring points, edge-weld pairing, occlusion
bm = bmesh.new()
bmesh.ops.create_grid(bm, x_segments=4, y_segments=4, size=2.0)  # 4x4 quads over [-2,2]^2
bm.edges.ensure_lookup_table()
ymin = min(v.co.y for v in bm.verts)
e = next(e for e in bm.edges if all(abs(v.co.y - ymin) < 1e-6 for v in e.verts) and sum(v.co.x for v in e.verts) < -0.1)
x0 = e.verts[0].co.x
pts, closed = mt.ring_points(e, 0.25)
assert not closed and len(pts) == 5 and all(abs(p.x - (x0 + (e.verts[1].co.x - x0) * 0.25)) < 1e-6 for p in pts), pts
assert len({round(p.y, 3) for p in pts}) == 5 and abs(abs(pts[0].y - pts[-1].y) - 2 * abs(ymin)) < 1e-6
bm.free()
assert mt.edge_weld_pairs([(0, 0, 0), (1, 0, 0)], [(1.1, 1, 0), (0.1, 1, 0)]) == [(0, 1), (1, 0)]
assert mt.edge_weld_pairs([(0, 0, 0), (1, 0, 0)], [(0, 1, 0), (1, 1, 0)]) == [(0, 0), (1, 1)]
from mathutils import Vector as V
class _Fake:
    def __init__(s, d): s.d = d
    def ray_cast(s, o, dr, dist): return (V((0, 0, 0)), V((0, 0, 1)), 0, s.d) if s.d is not None and s.d <= dist else (None, None, None, None)
assert mt.occluded(_Fake(2.0), (0, 0, 0), (0, 0, 5)) and not mt.occluded(_Fake(None), (0, 0, 0), (0, 0, 5))
assert not mt.occluded(_Fake(4.999), (0, 0, 0), (0, 0, 5))  # the element's own face
assert mt.pick_vert([(0, 0), (1, 0)], (0, 0), ok=lambda i: i == 1) == 1 and mt.pick_edge(segs, (25, 5), ok=lambda i: i == 1) is None

# ---- Maya poly Extrude / Bevel / Bridge ----
import bmesh as _bm
def _cube_edit(select):
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='DESELECT')
    bpy.ops.mesh.primitive_cube_add(size=2)
    bpy.ops.object.mode_set(mode='EDIT')
    b = _bm.from_edit_mesh(bpy.context.object.data)
    for g in (*b.faces, *b.edges, *b.verts):
        g.select_set(False)
    select(b)
    _bm.update_edit_mesh(bpy.context.object.data)
    return b
def _top(b):
    [f for f in b.faces if f.normal.z > .5][0].select_set(True)
ts = bpy.context.scene.tool_settings
ts.mesh_select_mode = (False, False, True)
b = _cube_edit(_top)
bpy.ops.mayaskin.poly_extrude()  # in place by default
b = _bm.from_edit_mesh(bpy.context.object.data)
assert len(b.faces) == 10 and len(b.verts) == 12 and sum(f.select for f in b.faces) == 1
assert all(abs(f.calc_center_median().z - 1) < 1e-6 for f in b.faces if f.select)
bpy.ops.object.mode_set(mode='OBJECT'); bpy.ops.object.mode_set(mode='EDIT')
b = _cube_edit(_top)
bpy.ops.mayaskin.poly_extrude(thickness=0.5)
b = _bm.from_edit_mesh(bpy.context.object.data)
cap = [f for f in b.faces if f.select][0]
assert abs(cap.calc_center_median().z - 1.5) < 1e-6 and cap.normal.z > .99 and len(b.faces) == 10
assert abs(max(v.co.z for v in b.verts) - 1.5) < 1e-6 and len(b.verts) == 12
b = _cube_edit(_top)
bpy.ops.mayaskin.poly_extrude(thickness=0.5, offset=0.25, divisions=3)
b = _bm.from_edit_mesh(bpy.context.object.data)
assert len(b.faces) == 6 + 3 * 4 + 4 and abs(max(v.co.z for v in b.verts) - 1.5) < 1e-6  # 3 rings + the offset ring
cap = [f for f in b.faces if f.select][0]
assert abs(cap.calc_area() - 1.5 ** 2) < 1e-6  # inset 0.25 each side of the 2x2 cap
# individual faces: two adjacent faces separate
def _two(b):
    for f in b.faces:
        if f.normal.z > .5 or f.normal.x > .5:
            f.select_set(True)
b = _cube_edit(_two)
bpy.ops.mayaskin.poly_extrude(thickness=0.5, together=False)
b = _bm.from_edit_mesh(bpy.context.object.data)
assert len(b.faces) == 4 + 2 * 5 and len([f for f in b.faces if f.select]) == 2  # 2 separate prisms
b = _cube_edit(_two)
bpy.ops.mayaskin.poly_extrude(thickness=0.5, together=True)
b = _bm.from_edit_mesh(bpy.context.object.data)
assert len(b.faces) == 4 + 2 + 6 and len([f for f in b.faces if f.select]) == 2  # one region: 6 sides + 2 caps
# edges / verts
ts.mesh_select_mode = (False, True, False)
def _tedge(b):
    next(e for e in b.edges if all(v.co.z > 0 and v.co.x > 0 for v in e.verts)).select_set(True)
b = _cube_edit(_tedge)
bpy.ops.mayaskin.poly_extrude(thickness=1.0)
b = _bm.from_edit_mesh(bpy.context.object.data)
assert len(b.verts) == 10 and len(b.faces) == 7 and sum(e.select for e in b.edges) == 1
ne = [e for e in b.edges if e.select][0]
assert all(v.co.z > 1.4 or v.co.x > 1.4 for v in ne.verts)  # moved ~ along the (1,0,1)/sqrt2 corner normal
ts.mesh_select_mode = (True, False, False)
b = _cube_edit(lambda b: next(iter(b.verts)).select_set(True))
bpy.ops.mayaskin.poly_extrude(thickness=1.0)
b = _bm.from_edit_mesh(bpy.context.object.data)
assert len(b.verts) == 9 and len(b.edges) == 13
assert {p.identifier for p in bpy.ops.mayaskin.poly_extrude.get_rna_type().properties} >= {"thickness", "offset", "divisions", "together", "optbox"}

# bevel
ts.mesh_select_mode = (False, True, False)
b = _cube_edit(_tedge)
bpy.ops.mayaskin.poly_bevel(fraction=0.25, segments=3)
b = _bm.from_edit_mesh(bpy.context.object.data)
sel = [v for v in b.verts if v.select]
assert len(sel) == 8 and len(b.faces) == 6 + 3, (len(sel), len(b.faces))  # 3 segments -> 3 strip faces
ts.mesh_select_mode = (False, False, True)
b = _cube_edit(_top)
bpy.ops.mayaskin.poly_bevel(fraction=0.1)
b = _bm.from_edit_mesh(bpy.context.object.data)
assert len(b.faces) == 6 + 4  # the top face's 4 edges beveled: 4 chamfer strips
ts.mesh_select_mode = (True, False, False)
b = _cube_edit(lambda b: next(iter(b.verts)).select_set(True))
bpy.ops.mayaskin.poly_bevel(fraction=0.2)
b = _bm.from_edit_mesh(bpy.context.object.data)
assert len(b.verts) == 8 - 1 + 3
# bridge: two separate square loops 2 apart -> (divisions + 1) rings of 4 quads
for d in (0, 2):
    bpy.ops.object.mode_set(mode='OBJECT'); bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete()
    bpy.ops.mesh.primitive_plane_add(size=2); bpy.ops.mesh.primitive_plane_add(size=2, location=(0, 0, 2))
    bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.join()
    bpy.ops.object.mode_set(mode='EDIT'); ts.mesh_select_mode = (False, True, False)
    bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.delete(type='ONLY_FACE'); bpy.ops.mesh.select_all(action='SELECT')
    assert 'FINISHED' in bpy.ops.mayaskin.poly_bridge(divisions=d, curve='PATH', twist=0)
    b = _bm.from_edit_mesh(bpy.context.object.data)
    assert len(b.faces) == 4 * (d + 1), (d, len(b.faces))
    assert len({round(v.co.z, 3) for v in b.verts}) == d + 2
# bridge on a single closed loop fills it with one face
bpy.ops.object.mode_set(mode='OBJECT'); bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete()
bpy.ops.mesh.primitive_circle_add(vertices=8)
bpy.ops.object.mode_set(mode='EDIT'); ts.mesh_select_mode = (False, True, False); bpy.ops.mesh.select_all(action='SELECT')
assert 'FINISHED' in bpy.ops.mayaskin.poly_bridge()
assert len(_bm.from_edit_mesh(bpy.context.object.data).faces) == 1
assert {p.identifier for p in bpy.ops.mayaskin.poly_bevel.get_rna_type().properties} >= {"fraction", "segments", "depth", "chamfer"}
# wheel loop count: clamps 1..32, >1 -> MULTIPLE, back to 1 -> previous mode
assert mt.scroll_loops('RELATIVE', 1, True) == ('MULTIPLE', 2)
assert mt.scroll_loops('MULTIPLE', 2, False, 'EQUAL') == ('EQUAL', 1)
assert mt.scroll_loops('RELATIVE', 1, False) == ('RELATIVE', 1)
assert mt.scroll_loops('MULTIPLE', 32, True) == ('MULTIPLE', 32)
bpy.ops.object.mode_set(mode='OBJECT')

# Make Live / Quad Draw helpers
import math
from mathutils import Matrix
assert hasattr(bpy.types.Scene, "mayaskin_live") and hasattr(bpy.ops.mayaskin, "quad_draw") and hasattr(bpy.ops.mayaskin, "make_live")
bpy.ops.object.select_all(action='DESELECT')
bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=1.0, location=(2, 0, 0))
sph = bpy.context.active_object
sph.scale = (2, 2, 2)
bpy.context.view_layer.update()
bpy.ops.mayaskin.make_live()
assert bpy.context.scene.mayaskin_live == sph.name and sph.hide_select and not sph.select_get()
from mathutils.bvhtree import BVHTree
bvh = BVHTree.FromObject(sph, bpy.context.evaluated_depsgraph_get())
hit = mt.surface_hit(bvh, sph.matrix_world, (2, -10, 0), (0, 1, 0))  # fake view: straight at the sphere (centre x=2, radius 2)
assert hit is not None and abs(hit.y + 2) < 0.02 and abs(hit.x - 2) < 1e-3, hit
assert mt.surface_hit(bvh, sph.matrix_world, (20, -10, 0), (0, 1, 0)) is None
rmw = Matrix.Translation((0, 0, 5))  # retopo object elsewhere: the local point maps back to the same world point
assert (rmw @ (rmw.inverted() @ hit) - hit).length < 1e-6
# quad-from-4-dots ordering (counter-clockwise on screen) / triangle / unbounded
dots = [(0, (100, 0)), (1, (0, 100)), (2, (0, 0)), (3, (100, 100))]
assert mt.quad_candidates(dots, (50, 50)) == [2, 0, 3, 1]
assert mt.quad_candidates(dots, (150, 50)) is None and mt.quad_candidates(dots, (50, 50), max_px=10) is None
assert mt.quad_candidates(dots[:3], (20, 20)) == [2, 0, 1] and mt.quad_candidates(dots[:2], (50, 50)) is None
# delete
bm = bmesh.new()
bmesh.ops.create_grid(bm, x_segments=2, y_segments=1, size=1.0)  # 2x1 quads... 2 faces share the middle edge
bm.edges.ensure_lookup_table(); bm.faces.ensure_lookup_table()
mid = next(e for e in bm.edges if len(e.link_faces) == 2)
mt.delete_elem(bm, mid); bm.faces.ensure_lookup_table(); bm.verts.ensure_lookup_table()
assert len(bm.faces) == 1
mt.delete_elem(bm, bm.faces[0]); assert len(bm.faces) == 0 and len(bm.edges) == 6
bm.verts.ensure_lookup_table(); v = bm.verts[0]; n = len(bm.verts); mt.delete_elem(bm, v); assert len(bm.verts) == n - 1
bm.free()
# relax keeps verts on the surface and smooths
snap = mt.make_snap(bvh, sph.matrix_world, Matrix.Identity(4))
c = Vector((2, 0, 0))
def onsph(a, b): return snap(c + Vector((math.sin(a) * math.cos(b), math.sin(a) * math.sin(b), math.cos(a))) * 2)
bm = bmesh.new()
grid = [[bm.verts.new(onsph(1.2 + 0.1 * i, 0.1 * j)) for j in range(5)] for i in range(5)]
for i in range(4):
    for j in range(4):
        bm.faces.new((grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j]))
mid = grid[2][2]; mid.co = snap(mid.co + Vector((0.12, 0.08, 0)))
d0 = (mid.co - sum((v.co for v in (grid[1][2], grid[3][2], grid[2][1], grid[2][3])), Vector()) / 4).length
mt.relax_verts(list(bm.verts), snap)
d1 = (mid.co - sum((v.co for v in (grid[1][2], grid[3][2], grid[2][1], grid[2][3])), Vector()) / 4).length
assert d1 < d0 * 0.7, (d0, d1)
assert all(abs((v.co - c).length - 2) < 0.02 for v in bm.verts), [(v.co - c).length for v in bm.verts]
bm.free()
bpy.ops.object.select_all(action='DESELECT')
bpy.ops.mayaskin.make_live()  # nothing selected: clears
assert bpy.context.scene.mayaskin_live == "" and not sph.hide_select

# ---- Insert Edge Loop: equal distance, multiple, smoothing angle, partial, dashes ----
import math
wm = bpy.context.window_manager
assert wm.mayaskin_il_mode == 'RELATIVE' and wm.mayaskin_il_auto and wm.mayaskin_il_angle == 180.0
d = mt.dashes([V((0, 0, 0)), V((10, 0, 0))], 1.0)
assert len(d) == 10 and abs(d[0].x) < 1e-5 and abs(d[1].x - 1) < 1e-5 and abs(d[2].x - 2) < 1e-5 and abs(d[-1].x - 9) < 1e-5, d

def _taper():
    """8-sided cylinder, 2 high, with the top ring scaled / lifted unevenly so the vertical ring edges all differ in length."""
    if bpy.context.object:
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='DESELECT')
    bpy.ops.mesh.primitive_cylinder_add(vertices=8, depth=2.0, radius=1.0)
    bpy.ops.object.mode_set(mode='EDIT')
    b = _bm.from_edit_mesh(bpy.context.object.data)
    b.verts.ensure_lookup_table()
    for v in b.verts:
        if v.co.z > 0:
            ang = math.atan2(v.co.y, v.co.x)
            v.co.x *= 0.5 + 0.1 * math.cos(ang)
            v.co.y *= 0.5 + 0.1 * math.cos(ang)
            v.co.z += 0.3 * math.sin(2 * ang)
    _bm.update_edit_mesh(bpy.context.object.data)
    b.edges.ensure_lookup_table()
    for g in (*b.faces, *b.edges, *b.verts):
        g.select_set(False)
    return b
def _vert_edge(b):
    return next(e for e in b.edges if abs(e.verts[0].co.x - e.verts[1].co.x) < 0.3 and abs(e.verts[0].co.z - e.verts[1].co.z) > 1.0)
def _ctx():
    return bpy.context
def _cut_stub(edge, cuts):  # headless stand-in for the viewport-only loopcut_slide: split every ring edge at its middle, join across the faces
    lst, closed, k = mt.ring_edges(edge)
    faces = [next(f for f in lst[a][0].link_faces if f in lst[(a + 1) % len(lst)][0].link_faces) for a in range(len(lst) if closed else len(lst) - 1)]
    new = [_bm.utils.edge_split(e, s, 0.5)[1] for e, s in lst]
    for i, f in enumerate(faces):
        _bm.utils.face_split(f, new[i], new[(i + 1) % len(new)])
    bpy.ops.mesh.select_all(action='DESELECT')
    for v in new:
        v.select_set(True)
mt._cut = _cut_stub
for t in (0.25, 0.8):
    b = _taper()
    e = _vert_edge(b)
    lst, closed, k = mt.ring_edges(e)
    assert closed and len(lst) == 8
    lens = sorted(round(x.calc_length(), 3) for x, _ in lst)
    assert lens[-1] - lens[0] > 0.3, lens  # the ring edges really differ
    ref = min(t, 1 - t) * e.calc_length()
    pts, _ = mt.ring_points(e, t, 'EQUAL')
    for (x, s), p in zip(lst, pts):  # preview: constant distance from the nearer end
        near = s.co if t <= 0.5 else x.other_vert(s).co
        assert abs((p - near).length - ref) < 1e-3
    idx = e.index
    mt.insert_loop(bpy.context, e, t, 1, False, 'EQUAL', 180.0)
    b = _bm.from_edit_mesh(bpy.context.object.data)
    new = [v for v in b.verts if v.select]
    assert len(new) == 8 and len(b.verts) == 24, (len(new), len(b.verts))
    # every new vertex: same distance from the nearer side's vertex on its ring edge
    for v in new:
        nb = [o.other_vert(v) for o in v.link_edges if o.other_vert(v) not in new]
        da = min(nb, key=lambda w: w.co.z)  # (bottom neighbours are the aligned start side only for t <= .5)
        dist = (v.co - (min(nb, key=lambda w: w.co.z) if t <= 0.5 else max(nb, key=lambda w: w.co.z)).co).length
        assert abs(dist - ref) < 1e-3, (t, dist, ref)
# multiple: preview loops evenly spaced along every ring edge
b = _taper()
e = _vert_edge(b)
for n in (2, 3):
    ps = [mt.ring_points(e, i / (n + 1))[0] for i in range(1, n + 1)]
    for r in range(8):
        zs = [(p[r] - e.verts[0].co if False else p[r]) for p in ps]
        gaps = [(zs[i + 1] - zs[i]).length for i in range(n - 1)]
        assert max(gaps) - min(gaps) < 1e-5
# smoothing angle: a cube's loop sits on 90 degree faces -> hard below 90, soft above
for ang, hard in ((45.0, True), (120.0, False)):
    b = _cube_edit(lambda b: None)
    b.edges.ensure_lookup_table()
    mt.insert_loop(bpy.context, b.edges[0], 0.5, 1, False, 'RELATIVE', ang)
    b = _bm.from_edit_mesh(bpy.context.object.data)
    loop = [e for e in b.edges if all(v.select for v in e.verts)]
    assert len(loop) == 4
    assert all((not e.smooth) == hard for e in loop if len(e.link_faces) == 2 and abs(e.calc_face_angle(0) - math.pi / 2) < 1e-3), ang
# partial: only between two edges of a 6x1 strip
bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='DESELECT')
bpy.ops.mesh.primitive_grid_add(x_subdivisions=6, y_subdivisions=7, size=2.0)  # 6 x 7 quads
bpy.ops.object.mode_set(mode='EDIT')
b = _bm.from_edit_mesh(bpy.context.object.data)
b.edges.ensure_lookup_table()
ys = sorted({round(v.co.y, 4) for v in b.verts})
col = lambda x: [e for e in b.edges if all(abs(v.co.x - x) < 1e-4 for v in e.verts)]
xs = sorted({round(v.co.x, 4) for v in b.verts})
rowedge = lambda yv, i: next(e for e in b.edges if all(abs(v.co.y - yv) < 1e-4 for v in e.verts) and abs(sum(v.co.x for v in e.verts) / 2 - (xs[i] + xs[i + 1]) / 2) < 1e-4)
e0, e1 = rowedge(ys[1], 0), rowedge(ys[4], 0)  # horizontal edges of column 0: one ring of 7 edges
n0 = len(b.verts)
assert mt.insert_partial(bpy.context, e0, e1, 0.5)
b = _bm.from_edit_mesh(bpy.context.object.data)
assert len(b.verts) == n0 + 4, len(b.verts) - n0  # edges 1..4 of the ring (4 cuts), not all 7
assert sorted(round(v.co.y, 3) for v in b.verts if v.select) == sorted(round(ys[i], 3) for i in range(1, 5))
assert all(abs(v.co.x - (xs[0] + xs[1]) / 2) < 1e-4 for v in b.verts if v.select)
b.faces.ensure_lookup_table()
assert sorted(len(f.verts) for f in b.faces if len(f.verts) != 4) == [5, 5]
bpy.ops.object.mode_set(mode='OBJECT')
