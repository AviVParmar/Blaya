import bmesh
import bpy
from maya_skin import selection as sel

# pure: screen-space choice
assert sel.best_neighbour((0, 0), [(1, 0.2), (0, 1), (-1, 0), (0, -1)], "RIGHT") == 0
assert sel.best_neighbour((0, 0), [(1, 0.2), (0, 1), (-1, 0), (0, -1)], "UP") == 1
assert sel.best_neighbour((0, 0), [(1, 0), (0, 1)], "LEFT") is None

# bmesh walk on a 3x3 grid seen from the top (fake projection = x, y)
bm = bmesh.new()
bmesh.ops.create_grid(bm, x_segments=3, y_segments=3, size=1.5)
proj = lambda p: (p.x, p.y)
v = min(bm.verts, key=lambda v: (v.co.x + 1.5) ** 2 + (v.co.y + 1.5) ** 2)  # bottom-left corner
r = sel.walk(v, "RIGHT", proj); assert abs(r.co.x - v.co.x - 1) < 1e-5 and abs(r.co.y - v.co.y) < 1e-5
u = sel.walk(v, "UP", proj); assert abs(u.co.y - v.co.y - 1) < 1e-5 and abs(u.co.x - v.co.x) < 1e-5
assert sel.walk(v, "LEFT", proj) is None
e = next(e for e in bm.edges if all(abs(x.co.y + 0.5) < 1e-5 and x.co.x < -0.4 for x in e.verts))  # horizontal edge, left column
nx = sel.walk(e, "RIGHT", proj)
assert all(abs(x.co.y + 0.5) < 1e-5 for x in nx.verts) and min(x.co.x for x in nx.verts) > min(x.co.x for x in e.verts), "walks along the loop"
up = sel.walk(e, "UP", proj)
assert all(abs(x.co.y - 0.5) < 1e-5 for x in up.verts) and min(x.co.x for x in up.verts) < -1.4, "ring neighbour"
f = min(bm.faces, key=lambda f: (f.calc_center_median().x + 1) ** 2 + (f.calc_center_median().y + 1) ** 2)
fr = sel.walk(f, "RIGHT", proj); assert abs(fr.calc_center_median().x - f.calc_center_median().x - 1) < 1e-6
bm.free()

for k in ("LOOP", "RING", "BORDER", "PATH"):
    assert k in sel._KINDS
bpy.ops.mayaskin.pickwalk_component.get_rna_type(); bpy.ops.mayaskin.select_loop_tool.get_rna_type()
assert not bpy.ops.mayaskin.select_loop_tool.poll()  # object mode
