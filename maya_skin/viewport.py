"""Maya viewport HUD (POST_PIXEL, per 3D view region): camera name bottom-centre, axis tripod bottom-left, plus
Maya's optional Heads Up Display items (Poly Count top-left; Object Details top-right; Focal Length / Current Frame /
Frame Rate bottom-right), each toggled by a WindowManager bool (Show > Heads Up Display)."""
import math
from itertools import chain
import numpy as np
import bpy
from bpy.app.handlers import persistent
from .util import safe_draw
import bmesh
import blf
import gpu
from mathutils import Vector
from gpu_extras.batch import batch_for_shader

_handle = None
_soft_handle = [None]
_AXES = (("X", Vector((1, 0, 0)), (0.9, 0.2, 0.2)), ("Y", Vector((0, 1, 0)), (0.3, 0.8, 0.25)), ("Z", Vector((0, 0, 1)), (0.25, 0.45, 0.95)))
# direction the view looks along (world) -> Maya panel name; Blender Right view = Maya "side"
_VIEWS = ((Vector((0, 0, -1)), "top"), (Vector((0, 0, 1)), "bottom"), (Vector((0, 1, 0)), "front"),
          (Vector((0, -1, 0)), "back"), (Vector((-1, 0, 0)), "side"), (Vector((1, 0, 0)), "left"))


def view_name(perspective, look_dir, camera_name=None):
    """Maya panel name: 'persp', 'top'... for axis-aligned ortho, camera name through a camera."""
    if perspective == "CAMERA":
        return camera_name or "persp"
    if perspective == "PERSP":
        return "persp"
    for d, name in _VIEWS:
        if look_dir.dot(d) > 0.9999:
            return name
    return "ortho"


def _name_for(space, rv3d, scene):
    cam = space.camera if space.use_local_camera else scene.camera
    look = rv3d.view_rotation @ Vector((0, 0, -1))
    return view_name(rv3d.view_perspective, look, cam.name if cam else None)


_HUD = {  # wm property -> (default, label)
    "mayaskin_hud_camera": (True, "Camera Names"), "mayaskin_hud_axis": (True, "View Axis"),
    "mayaskin_hud_poly": (False, "Poly Count"), "mayaskin_hud_object": (False, "Object Details"),
    "mayaskin_hud_focal": (False, "Focal Length"), "mayaskin_hud_frame": (False, "Current Frame"),
    "mayaskin_hud_fps": (False, "Frame Rate")}
_GREY = (0.82, 0.82, 0.82, 1.0)
_stats = {"dirty": True, "scene": None, "objs": None, "tris_sel": 0}


def _mesh_counts(me):
    uv = me.uv_layers.active
    return [len(me.vertices), len(me.edges), len(me.polygons), len(me.loop_triangles), len(uv.data) if uv else 0]


def _recount(ctx):
    """Whole-scene / selected-object counts from evaluated meshes (what Maya counts); only run after a depsgraph update.
    ponytail: recount is O(objects) per update; for huge scenes switch to depsgraph.id_type_updated('OBJECT') deltas."""
    dg, vl = ctx.evaluated_depsgraph_get(), ctx.view_layer
    tot, sel = [0] * 5, [0] * 5
    for o in vl.objects:
        if o.type != 'MESH' or not o.visible_get():
            continue
        try:
            c = _mesh_counts(o.evaluated_get(dg).data)
        except RuntimeError:
            continue
        tot = [a + b for a, b in zip(tot, c)]
        if o.select_get():
            sel = [a + b for a, b in zip(sel, c)]
    ts = 0
    for o in ctx.objects_in_mode if ctx.mode == 'EDIT_MESH' else ():
        bm = bmesh.from_edit_mesh(o.data)
        ts += sum(len(f.verts) - 2 for f in bm.faces if f.select)
    _stats.update(dirty=False, scene=tot, objs=sel, tris_sel=ts)


def poly_rows(ctx):
    """[(label, scene, selected objects, selected components)] for Verts/Edges/Faces/Tris/UVs."""
    if _stats["dirty"] or _stats["scene"] is None:
        _recount(ctx)
    comp = [0] * 5
    if ctx.mode == 'EDIT_MESH':
        for o in ctx.objects_in_mode:
            d = o.data
            comp[0] += d.total_vert_sel
            comp[1] += d.total_edge_sel
            comp[2] += d.total_face_sel
        comp[3] = _stats["tris_sel"]
    return [(n, _stats["scene"][i], _stats["objs"][i], comp[i]) for i, n in enumerate(("Verts", "Edges", "Faces", "Tris", "UVs"))]


# ---------------------------------------------------------------- soft-select colour feedback (Maya: white/yellow -> orange -> red -> black)
_RAMP = ((0.0, (0.12, 0.0, 0.0)), (0.2, (0.8, 0.1, 0.0)), (0.45, (1.0, 0.45, 0.0)), (0.75, (1.0, 0.85, 0.1)), (1.0, (1.0, 1.0, 0.8)))
SOFT_MAX_VERTS = 200000
_soft = {"key": None, "batch": None, "dirty": True}


def falloff(t, kind):
    """Blender proportional falloff weight for t = 1 - dist/radius in [0, 1] (scalar or numpy array)."""
    t = np.clip(t, 0.0, 1.0)
    f = {"SMOOTH": lambda: 3 * t * t - 2 * t ** 3, "SPHERE": lambda: np.sqrt(2 * t - t * t), "ROOT": lambda: np.sqrt(t),
         "SHARP": lambda: t * t, "CONSTANT": lambda: t * 0 + 1.0, "INVERSE_SQUARE": lambda: t * (2 - t)}.get(kind)
    return f() if f else t  # LINEAR / RANDOM -> t


def soft_colour(w):
    """Maya soft-select ramp: weight 1 pale yellow, orange, red, 0 near black."""
    w = max(0.0, min(1.0, w))
    for (a, ca), (b, cb) in zip(_RAMP, _RAMP[1:]):
        if w <= b:
            f = (w - a) / (b - a)
            return tuple(x + (y - x) * f for x, y in zip(ca, cb)) + (1.0,)
    return _RAMP[-1][1] + (1.0,)


def soft_distances(coords, selected, radius, edges=None):
    """{vert index: distance to nearest selected vert} for dist < radius. edges (index pairs) -> connected-only
    (Dijkstra along edges), else straight-line via KDTree."""
    out = {}
    if edges is not None:
        import heapq
        adj = {}
        for a, b in edges:
            d = (coords[a] - coords[b]).length
            adj.setdefault(a, []).append((b, d))
            adj.setdefault(b, []).append((a, d))
        heap = [(0.0, i) for i in selected]
        while heap:
            d, i = heapq.heappop(heap)
            if i in out:
                continue
            out[i] = d
            for j, w in adj.get(i, ()):
                if j not in out and d + w < radius:
                    heapq.heappush(heap, (d + w, j))
        return out
    from mathutils.kdtree import KDTree
    kd = KDTree(len(selected))
    for n, i in enumerate(selected):
        kd.insert(coords[i], i)
    kd.balance()
    for i, co in enumerate(coords):
        d = kd.find(co)[2]
        if d < radius:
            out[i] = d
    return out


_geo = {"name": None, "gen": 0, "co": None, "nrm": None, "sel": None, "kd": None, "edges": None}
_wt = {"key": None, "idx": None, "q": None}   # weighted vertices (weight > SOFT_MIN), quantised to 12 levels
_world = {"key": None, "p": None, "n": None}
_view = {"key": None, "batches": None}
SOFT_MIN = 0.02


def _geometry(obj):
    """Edit-mesh coords/normals/selection as numpy (rebuilt only when the mesh changed, not while the radius is dragged)."""
    g = _geo
    if _soft["dirty"] or g["name"] != obj.name or g["co"] is None:
        bm = bmesh.from_edit_mesh(obj.data)
        n = len(bm.verts)
        g.update(name=obj.name, gen=g["gen"] + 1, kd=None, edges=None,
                 co=np.fromiter(chain.from_iterable(v.co for v in bm.verts), np.float32, n * 3).reshape(n, 3),
                 nrm=np.fromiter(chain.from_iterable(v.normal for v in bm.verts), np.float32, n * 3).reshape(n, 3),
                 sel=np.fromiter((v.select and not v.hide for v in bm.verts), bool, n),
                 hide=np.fromiter((v.hide for v in bm.verts), bool, n))
        _soft["dirty"] = False
    return g


def _distances(g, r, connected):
    """Distance from each vertex to the nearest selected vertex (inf beyond r)."""
    co, sel = g["co"], np.flatnonzero(g["sel"])
    if connected:
        if g["edges"] is None:
            g["edges"] = [(e.verts[0].index, e.verts[1].index) for e in bmesh.from_edit_mesh(bpy.data.objects[g["name"]].data).edges if not e.hide]
        d = np.full(len(co), np.inf, np.float32)
        for i, v in soft_distances([Vector(c) for c in co], sel.tolist(), r, g["edges"]).items():
            d[i] = v
        return d
    d = np.full(len(co), np.inf, np.float32)
    if len(sel) <= 16:
        for s in sel:
            np.minimum(d, np.linalg.norm(co - co[s], axis=1), out=d)
        return d
    if g["kd"] is None:  # ponytail: many selected verts -> KDTree range queries, python loop per selected vertex
        from mathutils.kdtree import KDTree
        g["kd"] = KDTree(len(co))
        for i, c in enumerate(co.tolist()):
            g["kd"].insert(c, i)
        g["kd"].balance()
    for s in sel:
        for _c, i, dist in g["kd"].find_range(co[s].tolist(), r):
            if dist < d[i]:
                d[i] = dist
    return d


def soft_points(obj, ts):
    """(object-space coords Nx3, weight bucket 0..12 per vertex) for unhidden vertices with weight > SOFT_MIN."""
    g = _geometry(obj)
    mw = obj.matrix_world
    scale = (mw.to_scale().x + mw.to_scale().y + mw.to_scale().z) / 3 or 1.0
    r = ts.proportional_size / abs(scale)  # radius in object space
    if not g["sel"].any():
        return None
    key = (g["gen"], r, ts.proportional_edit_falloff, ts.use_proportional_connected)
    if _wt["key"] != key:
        d = _distances(g, r, ts.use_proportional_connected)
        w = falloff(1 - d / r, ts.proportional_edit_falloff)
        keep = np.flatnonzero((w > SOFT_MIN) & ~g["hide"])
        _wt.update(key=key, idx=keep, q=np.rint(w[keep] * 12).astype(np.int8))
    return _wt


def _soft_batch(ctx):
    obj, ts = ctx.edit_object, ctx.scene.tool_settings
    if obj is None or obj.type != 'MESH' or not ts.use_proportional_edit or ctx.mode != 'EDIT_MESH':
        return None
    me = obj.data
    if len(me.vertices) > SOFT_MAX_VERTS or not me.total_vert_sel:
        return None
    wt = soft_points(obj, ts)
    if wt is None or not len(wt["idx"]):
        return None
    g, mw = _geo, np.array(obj.matrix_world, np.float32)
    wkey = (_wt["key"], mw.tobytes())
    if _world["key"] != wkey:
        _world.update(key=wkey, p=g["co"][wt["idx"]] @ mw[:3, :3].T + mw[:3, 3], n=g["nrm"][wt["idx"]] @ mw[:3, :3].T)
        _view["key"] = None
    rv = ctx.region_data
    xray = ctx.space_data.shading.show_xray
    vkey = (wkey, tuple(map(tuple, rv.view_matrix)), xray)
    if _view["key"] != vkey:
        inv = np.array(rv.view_matrix.inverted(), np.float32)
        ok = np.ones(len(wt["idx"]), bool)
        if not xray:  # drop back-facing vertices: they would otherwise show through / spill past the silhouette
            to_cam = (inv[:3, 3] - _world["p"]) if rv.is_perspective else inv[:3, 2]
            ok = np.einsum('ij,ij->i', _world["n"], to_cam if to_cam.ndim == 2 else np.broadcast_to(to_cam, _world["n"].shape)) > 0
        sh = gpu.shader.from_builtin("POINT_UNIFORM_COLOR")
        out = []
        for q in np.unique(wt["q"][ok]):
            m = ok & (wt["q"] == q)
            out.append((batch_for_shader(sh, 'POINTS', {"pos": _world["p"][m]}), soft_colour(q / 12)))
        _view.update(key=vkey, batches=out)
    return _view["batches"]


@safe_draw
def _draw_soft():
    ctx = bpy.context
    if ctx.region_data is None or not ctx.space_data.overlay.show_overlays:
        return
    b = _soft_batch(ctx)
    if b is None:
        return
    gpu.state.depth_test_set('LESS_EQUAL')
    gpu.state.point_size_set(5.0 * ctx.preferences.system.ui_scale)
    inv = ctx.region_data.view_matrix.inverted()  # nudge toward the viewer so dots on the surface win the depth test
    eps = max(1e-4, (inv.translation - ctx.region_data.view_location).length * 0.0015) if ctx.region_data.is_perspective else ctx.region_data.view_distance * 0.0015
    sh = gpu.shader.from_builtin("POINT_UNIFORM_COLOR")
    with gpu.matrix.push_pop():
        gpu.matrix.translate(inv.col[2].xyz.normalized() * eps)
        for batch, c in b:
            sh.uniform_float("color", c)
            batch.draw(sh)
    gpu.state.depth_test_set('NONE')


def redraw_views():
    """Called while B+drag resizes the radius (RNA update may not redraw every view)."""
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == 'VIEW_3D':
                a.tag_redraw()


@persistent
def _dirty(*_a):
    _stats["dirty"] = True
    _soft["dirty"] = True


def _text(font, s, x, y, right=False):
    if right:
        x -= blf.dimensions(font, s)[0]
    blf.position(font, x, y, 0)
    blf.draw(font, s)


def _draw_hud(ctx, space, region, rv3d, wm, s):
    font, lh = 0, 17 * s
    blf.size(font, 13 * s)
    blf.color(font, *_GREY)
    # keep clear of the toolbar (left) and the N panel / navigation gizmo (right)
    lx, rx = 12 * s, region.width - 12 * s - 110 * s
    for r in ctx.area.regions:
        if r.type == 'TOOLS' and r.width > 1 and r.alignment != 'NONE':
            lx += r.width
        if r.type == 'UI' and r.width > 1:
            rx -= r.width
    top = region.height - 26 * s
    for r in ctx.area.regions:  # tool header overlaps the top of the window region
        if r.type == 'TOOL_HEADER' and r.height > 1:
            top -= r.height
    if wm.mayaskin_hud_poly:
        rows = poly_rows(ctx)
        cols = [lx + 62 * s, lx + 62 * s + 66 * s, lx + 62 * s + 132 * s]  # right edges of the 3 number columns
        for i, (n, *vals) in enumerate(rows):
            y = top - i * lh
            _text(font, n + ":", lx, y)
            for x, v in zip(cols, vals):
                _text(font, f"{v:,}", x + 40 * s, y, right=True)
    if wm.mayaskin_hud_object:
        obj = ctx.active_object
        lines = []
        if obj is not None:
            dist = (rv3d.view_matrix.inverted().translation - obj.matrix_world.translation).length
            lines = [f"Object: {obj.name}", f"Distance From Camera: {dist:.3f}"]
            lines += [f"{n}: {a[0]:.3f}  {a[1]:.3f}  {a[2]:.3f}" for n, a in
                      (("Translate", obj.location), ("Rotate", [math.degrees(v) for v in obj.rotation_euler]), ("Scale", obj.scale))]
        for i, ln in enumerate(lines):
            _text(font, ln, rx, top - i * lh, right=True)
    br = []  # bottom-right stack, bottom up
    if wm.mayaskin_hud_focal:
        cam = space.camera if rv3d.view_perspective == 'CAMERA' and space.use_local_camera else ctx.scene.camera
        lens = cam.data.lens if rv3d.view_perspective == 'CAMERA' and cam and cam.type == 'CAMERA' else space.lens
        br.append(f"Focal Length: {lens:.3f}")
    if wm.mayaskin_hud_frame:
        br.append(f"Current Frame: {ctx.scene.frame_current}")
    if wm.mayaskin_hud_fps:
        rd = ctx.scene.render
        br.append(f"Frame Rate: {rd.fps / rd.fps_base:.2f} fps")
    bx = rx + 110 * s
    for i, ln in enumerate(br):
        _text(font, ln, bx, 10 * s + i * lh, right=True)


@safe_draw
def _draw():
    ctx = bpy.context
    space, region, rv3d = ctx.space_data, ctx.region, ctx.region_data
    if rv3d is None or region is None or not space.overlay.show_overlays:
        return
    s = ctx.preferences.system.ui_scale
    font = 0
    wm = ctx.window_manager
    _draw_hud(ctx, space, region, rv3d, wm, s)
    # view name, bottom centre
    if wm.mayaskin_hud_camera:
        blf.size(font, 14 * s)
        blf.color(font, 0.92, 0.92, 0.92, 1.0)
        name = _name_for(space, rv3d, ctx.scene)
        w, _h = blf.dimensions(font, name)
        blf.position(font, region.width / 2 - w / 2, 10 * s, 0)
        blf.draw(font, name)
    if not wm.mayaskin_hud_axis:
        return
    # axis tripod, bottom left (clear of the toolbar)
    ox, oy, ln = 80 * s, 55 * s, 36 * s
    hud = next((r for r in ctx.area.regions if r.type == 'HUD' and r.width > 1 and r.height > 1), None)  # redo panel
    if hud is not None:
        oy = max(oy, hud.height + 30 * s + ln * 0.5)
    rot = rv3d.view_matrix.to_3x3()
    axes = sorted(((rot @ v, n, c) for n, v, c in _AXES), key=lambda a: a[0].z)  # far first
    shader = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
    shader.bind()
    shader.uniform_float("viewportSize", (region.width, region.height))
    shader.uniform_float("lineWidth", 2.0 * s)
    gpu.state.blend_set("ALPHA")
    blf.size(font, 13 * s)
    labels = []
    for v, n, c in axes:
        tip = (ox + v.x * ln, oy + v.y * ln)
        shader.uniform_float("color", (*c, 1.0))
        batch_for_shader(shader, "LINES", {"pos": [(ox, oy), tip]}).draw(shader)
        labels.append((n, c, tip, v))
    for n, c, tip, v in labels:
        lw, lh = blf.dimensions(font, n)
        d = Vector((v.x, v.y)).normalized() if (v.x or v.y) else Vector((0, 1))
        blf.color(font, *c, 1.0)
        blf.position(font, tip[0] + d.x * 8 * s - lw / 2, tip[1] + d.y * 8 * s - lh / 2, 0)
        blf.draw(font, n)
    gpu.state.blend_set("NONE")


def hide_blender_text(space):
    """Called by layout for the Maya Classic views: Blender's own top-left info clashes with the HUD."""
    space.overlay.show_text = False


def register():
    global _handle
    for k, (d, label) in _HUD.items():
        setattr(bpy.types.WindowManager, k, bpy.props.BoolProperty(name=label, default=d))
    bpy.app.handlers.depsgraph_update_post.append(_dirty)
    bpy.app.handlers.load_post.append(_dirty)
    _handle = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_PIXEL")
    _soft_handle[0] = bpy.types.SpaceView3D.draw_handler_add(_draw_soft, (), "WINDOW", "POST_VIEW")


def unregister():
    global _handle
    if _handle is not None:
        bpy.types.SpaceView3D.draw_handler_remove(_handle, "WINDOW")
        _handle = None
    if _soft_handle[0] is not None:
        bpy.types.SpaceView3D.draw_handler_remove(_soft_handle[0], "WINDOW")
        _soft_handle[0] = None
    for h in (bpy.app.handlers.depsgraph_update_post, bpy.app.handlers.load_post):
        if _dirty in h:
            h.remove(_dirty)
    for k in _HUD:
        delattr(bpy.types.WindowManager, k)
