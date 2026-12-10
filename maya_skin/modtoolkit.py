"""Maya Modeling Toolkit: sidebar tab "Modeling Toolkit" (selection modes, selection/soft/symmetry settings, transform constraint,
component tool buttons, active-tool settings). All state is plain Blender tool settings; buttons run mayaskin.mtk."""
import bmesh
import bpy
from mathutils import Vector

# kind -> (mode, tool idname | None, operator idname | None)
_TOOLS = {
    "BEVEL": (None, "mayaskin.poly_bevel"), "EXTRUDE": (None, "mayaskin.poly_extrude"), "MULTICUT": (None, "mayaskin.multicut"), "INSERTLOOP": (None, "mayaskin.insert_loop"),
    "QUADDRAW": (None, "mayaskin.quad_draw"), "BRIDGE": (None, "mayaskin.poly_bridge"),
    "CONNECT": (None, "mesh.vert_connect_path"), "WELD": (None, "mayaskin.target_weld"),
    "PICK": ("builtin.select", None), "MARQUEE": ("builtin.select_box", None), "DRAG": ("builtin.select_circle", None),
    "EDGESLIDE": (None, "transform.edge_slide"),
}
_SELMODE = {"VERTEX": (True, False, False), "EDGE": (False, True, False), "FACE": (False, False, True), "MULTI": (True, True, True)}


def _view(context):
    for a in (context.window.screen.areas if context.window else ()):
        if a.type == 'VIEW_3D':
            return {"area": a, "region": next(r for r in a.regions if r.type == 'WINDOW')}
    return {}


def _ensure_edit(context):
    ob = context.active_object
    if ob is None or ob.type != 'MESH':
        return False
    if context.mode != 'EDIT_MESH':
        bpy.ops.object.mode_set(mode='EDIT')
    return True


def _reapply(win, tool):
    """keymap._carry_tool restores the Q/W/E/R tool on a 0 s timer after a mode switch; set ours again after it."""
    try:
        a = next(a for a in win.screen.areas if a.type == 'VIEW_3D')
        with bpy.context.temp_override(window=win, area=a, region=next(r for r in a.regions if r.type == 'WINDOW')):
            bpy.ops.wm.tool_set_by_id(name=tool)
    except Exception:
        pass


class MAYASKIN_OT_mtk(bpy.types.Operator):
    """Modeling Toolkit button"""
    bl_idname = "mayaskin.mtk"
    bl_label = "Modeling Toolkit"
    bl_options = {'REGISTER', 'UNDO'}
    kind: bpy.props.StringProperty()

    def execute(self, context):
        k, ts = self.kind, context.scene.tool_settings
        with context.temp_override(**_view(context)):
            if k == "OBJECT":
                if context.mode != 'OBJECT' and context.active_object:
                    bpy.ops.object.mode_set(mode='OBJECT')
                return {'FINISHED'}
            if k in ("CON_OFF", "CON_SURF"):  # Surface = snap to face, projected; Off = snapping off
                ts.use_snap = k == "CON_SURF"
                if ts.use_snap:
                    ts.snap_elements = {'FACE_PROJECT'}
                return {'FINISHED'}
            if k != "QUADDRAW" and not _ensure_edit(context):  # Quad Draw makes its own retopo mesh from the live surface
                self.report({'WARNING'}, "Select a mesh object first")
                return {'CANCELLED'}
            if k in _SELMODE or k == "UV":
                ts.mesh_select_mode = _SELMODE.get(k, (False, False, True))
                return {'FINISHED'}
            tool, op = _TOOLS[k]
            if tool:
                bpy.ops.wm.tool_set_by_id(name=tool)
                bpy.app.timers.register(lambda w=context.window, t=tool: _reapply(w, t), first_interval=0.1)
            if op:
                mod, name = op.split(".")
                try:
                    getattr(getattr(bpy.ops, mod), name)('INVOKE_DEFAULT')
                except RuntimeError as e:
                    self.report({'WARNING'}, str(e).strip().splitlines()[-1])
                    return {'CANCELLED'}
        return {'FINISHED'}


# ---- Maya Multi-Cut / Insert Edge Loop / Target Weld ------------------------------------------------------------------
YELLOW = (1.0, 0.85, 0.1, 1.0)  # Maya's preview / drag-line yellow


def pick_edge(segs, mouse, radius=12.0, depths=None, ok=None):
    """(index, t) of the 2D segment nearest mouse within radius px (t = 0..1 from first to second end); None if none.
    depths (optional, smaller = nearer the camera) break ties closer than 1 px, so the visible edge wins over one behind it.
    ok(i) -> bool (optional) rejects candidates (e.g. occluded); only called for segments inside the radius."""
    m, best = Vector(mouse), None
    for i, (a, b) in enumerate(segs):
        a, b = Vector(a), Vector(b)
        ab = b - a
        t = 0.0 if ab.length_squared < 1e-12 else max(0.0, min(1.0, (m - a).dot(ab) / ab.length_squared))
        d = (m - (a + ab * t)).length
        if d <= radius and (best is None or d < best[0] + 1) and (ok is None or ok(i)):
            if best is None or d < best[0] - 1 or (depths and depths[i] < depths[best[1]]):
                best = (d, i, t)
    return best and (best[1], best[2])


def pick_vert(pts, mouse, radius=12.0, skip=None, ok=None):
    """Index of the 2D point nearest mouse within radius px, ignoring index skip; None if none. ok(i) rejects (occluded)."""
    best = None
    for i, p in enumerate(pts):
        if p is None or i == skip:
            continue
        d = (Vector(p) - Vector(mouse)).length
        if d <= radius and (best is None or d < best[0]) and (ok is None or ok(i)):
            best = (d, i)
    return best and best[1]


def slide_factor(t, snap=False):
    """Edge-slide factor (-1..1, 0 = centre) for a click at fraction t along the edge; snap rounds t to 10 % steps."""
    if snap:
        t = round(t * 10) / 10
    return 2 * t - 1


def weld(bm, a, b):
    """Maya Target Weld: merge vertex a into b, keeping b's position."""
    bmesh.ops.pointmerge(bm, verts=[a, b], merge_co=b.co.copy())


def edge_weld_pairs(src, dst):
    """Pair the two vertex positions of a dragged edge with the target edge's (by proximity): [(i, j), (i, j)], i into src, j into dst."""
    d = lambda i, j: (Vector(src[i]) - Vector(dst[j])).length
    return [(0, 0), (1, 1)] if d(0, 0) + d(1, 1) <= d(0, 1) + d(1, 0) else [(0, 1), (1, 0)]


def occluded(bvh, origin, target, eps=1e-3):
    """True if a face of bvh lies between origin and target (something hides the point from the viewer)."""
    d = Vector(target) - Vector(origin)
    dist = d.length
    if dist < 1e-9:
        return False
    hit = bvh.ray_cast(Vector(origin), d / dist, dist)
    return hit[0] is not None and hit[3] < dist * (1 - eps) - 1e-5


def ring_edges(edge):
    """Quad ring through edge: ([(edge, start_vert)] in ring order, closed, index of the clicked edge). Every start_vert lines up with edge.verts[0]."""
    def walk(e, s, f):
        out, seen = [], {e.index}
        while f is not None and len(f.verts) == 4:
            e2 = next((x for x in f.edges if not (set(x.verts) & set(e.verts))), None)
            if e2 is None or e2.index in seen:
                return out, e2 is not None and e2.index == edge.index
            s = next(x.other_vert(s) for x in f.edges if s in x.verts and x is not e)
            seen.add(e2.index)
            out.append((e2, s))
            e = e2
            f = next((x for x in e2.link_faces if x is not f), None)
        return out, False
    s0 = edge.verts[0]
    fs = list(edge.link_faces)
    first, c1 = walk(edge, s0, fs[0]) if fs else ([], False)
    back, c2 = walk(edge, s0, fs[1]) if len(fs) > 1 and not c1 else ([], False)
    return back[::-1] + [(edge, s0)] + first, c1 or c2, len(back)


def ring_facs(lst, k, t, mode='RELATIVE'):
    """Cut fraction (measured from each edge's start_vert) per ring edge. RELATIVE: t everywhere. EQUAL: the clicked edge's distance
    from its nearer end, kept constant (world length) across the ring, so the loop hugs that side of the ring."""
    if mode != 'EQUAL':
        return [t] * len(lst)
    d = min(t, 1 - t) * lst[k][0].calc_length()
    out = []
    for e, _ in lst:
        f = min(1.0, d / max(e.calc_length(), 1e-9))
        out.append(f if t <= 0.5 else 1 - f)
    return out


def ring_points(edge, t, mode='RELATIVE', span=None):
    """Points (local space) of the loop Insert Edge Loop would add through edge at fraction t (0 = edge.verts[0]) along it,
    as (points, closed). span = (first, last) ring-edge indices limits the walk (partial loop)."""
    lst, closed, k = ring_edges(edge)
    facs = ring_facs(lst, k, t, mode)
    pts = [s.co.lerp(e.other_vert(s).co, f) for (e, s), f in zip(lst, facs)]
    if span:
        return pts[span[0]:span[1] + 1], False
    return pts, closed


def dashes(pts, length, closed=False):
    """Split polyline pts into [p, q, p, q ...] dash segments (dash and gap both `length` long) for a LINES batch."""
    if closed:
        pts = list(pts) + [pts[0]]
    out, phase = [], 0.0
    for p, q in zip(pts, pts[1:]):
        seg = (q - p).length
        u = 0.0
        while u < seg - 1e-9:
            pos = phase % (2 * length)
            e = min(seg, u + max((length - pos) if pos < length else (2 * length - pos), length * 1e-3))  # min step: float rounding must not stall
            if pos < length:
                out += [p.lerp(q, u / seg), p.lerp(q, e / seg)]
            phase += e - u
            u = e
    return out


def _proj(context):
    from bpy_extras.view3d_utils import location_3d_to_region_2d as l2d
    mw, rg, rv = context.edit_object.matrix_world, context.region, context.region_data
    return lambda p: l2d(rg, rv, mw @ p)


def _mouse(event):
    return event.mouse_region_x, event.mouse_region_y


def _occ_test(context, bm, ob=None, bvh=None):
    """ok(world_point) -> True if visible; always True with X-ray / wireframe on. Builds a BVH of bm once (or uses bvh of object ob)."""
    sh = context.space_data.shading if context.space_data and context.space_data.type == 'VIEW_3D' else None
    if sh is None or sh.type == 'WIREFRAME' or sh.show_xray:
        return lambda p: True
    from mathutils.bvhtree import BVHTree
    rv, inv = context.region_data, (ob or context.edit_object).matrix_world.inverted_safe()
    bvh = bvh or BVHTree.FromBMesh(bm)
    if rv.is_perspective:
        eye = rv.view_matrix.inverted().translation
        return lambda p: not occluded(bvh, inv @ eye, p)
    fwd = rv.view_matrix.inverted().to_3x3() @ Vector((0, 0, -1))
    return lambda p: not occluded(bvh, inv @ (inv.inverted() @ p - fwd * 1000.0), p)


def _edge_at(context, event, bvh=None):
    """(edge, t) under the cursor or None. Edges hidden behind faces are skipped unless X-ray is on."""
    bm = bmesh.from_edit_mesh(context.edit_object.data)
    bm.edges.ensure_lookup_table()
    pr, segs, es, dep = _proj(context), [], [], []
    vm, mw = context.region_data.view_matrix, context.edit_object.matrix_world
    for e in bm.edges:
        if not e.hide:
            a, b = pr(e.verts[0].co), pr(e.verts[1].co)
            if a is not None and b is not None:
                segs.append((a, b))
                es.append(e)
                dep.append(-(vm @ (mw @ ((e.verts[0].co + e.verts[1].co) / 2))).z)
    vis = None
    def ok(i):
        nonlocal vis
        vis = vis or _occ_test(context, bm, bvh=bvh)
        return vis(mw @ ((es[i].verts[0].co + es[i].verts[1].co) / 2))
    r = pick_edge(segs, _mouse(event), depths=dep, ok=ok)
    return r and (es[r[0]], r[1], segs[r[0]])


def _mark_sharp(bm, angle):
    """Maya smoothing angle: new loop edges (both ends selected) are hard when the face angle exceeds angle (degrees), else soft."""
    import math
    if angle >= 180.0:
        return
    for e in bm.edges:
        if all(v.select for v in e.verts) and len(e.link_faces) == 2:
            e.smooth = e.calc_face_angle(0.0) <= math.radians(angle)


def _cut(edge, cuts):
    """Blender's loop cut through edge (new loop selected, centred); needs a 3D viewport, so tests replace it."""
    bpy.ops.mesh.loopcut_slide(MESH_OT_loopcut={"number_cuts": cuts, "edge_index": edge.index, "object_index": 0, "smoothness": 0.0},
                               TRANSFORM_OT_edge_slide={"value": 0.0})


def insert_loop(context, edge, t, cuts=1, snap=False, mode='RELATIVE', angle=180.0):
    """Edge loop through edge at fraction t (0 = edge.verts[0]) along it; cuts > 1: evenly spaced loops, no slide.
    mode EQUAL: the loop sits at one constant world distance from the nearer side of the clicked edge along the whole ring.
    edge_slide's sign depends on the ring's orientation, so probe the direction with a test slide and restore."""
    me = context.edit_object.data
    a = edge.verts[0].co.copy()
    d = edge.verts[1].co - a
    if snap:
        t = round(t * 10) / 10
    equal = mode == 'EQUAL' and cuts == 1 and abs(t - 0.5) > 1e-3
    if equal:  # positions computed before the cut; matched to the new verts through the ring-edge midpoints
        lst, _, k = ring_edges(edge)
        goal = [(s.co.lerp(e.other_vert(s).co, 0.5), s.co.lerp(e.other_vert(s).co, f)) for (e, s), f in zip(lst, ring_facs(lst, k, t, 'EQUAL'))]
    _cut(edge, cuts)
    bm = bmesh.from_edit_mesh(me)
    sel = [v for v in bm.verts if v.select]
    if equal:
        for mid, co in goal:
            v = min(sel, key=lambda v: (v.co - mid).length_squared)
            if (v.co - mid).length < 1e-4 * max(1.0, d.length):
                v.co = co
    elif cuts == 1 and abs(slide_factor(t)) >= 1e-3:
        f = slide_factor(t)
        on_edge = min(sel, key=lambda v: (v.co - a).cross(d).length)
        saved = [(v, v.co.copy()) for v in sel]
        bpy.ops.transform.edge_slide(value=0.5)
        up = (on_edge.co - a).dot(d) > 0.5 * d.length_squared  # positive value moved towards edge.verts[1]
        for v, co in saved:
            v.co = co
        bpy.ops.transform.edge_slide(value=max(-0.95, min(0.95, f if up else -f)))
        bm = bmesh.from_edit_mesh(me)
    _mark_sharp(bm, angle)
    bmesh.update_edit_mesh(me)


def insert_partial(context, e0, e1, t, mode='RELATIVE', angle=180.0):
    """Maya Auto complete off: one loop only across the ring edges from e0 to e1 (the shorter way round a closed ring).
    False if e1 is not on e0's ring. The two outer faces next to the end edges become n-gons."""
    me = context.edit_object.data
    bm = bmesh.from_edit_mesh(me)
    lst, closed, k = ring_edges(e0)
    j = next((i for i, (e, _) in enumerate(lst) if e.index == e1.index), None)
    if j is None:
        return False
    idx = _span(len(lst), k, j, closed)
    facs = ring_facs(lst, k, t, mode)
    faces = [next(f for f in lst[a][0].link_faces if f in lst[b][0].link_faces) for a, b in zip(idx, idx[1:])]
    new = [bmesh.utils.edge_split(lst[i][0], lst[i][1], facs[i])[1] for i in idx]
    for f, a, b in zip(faces, new, new[1:]):
        bmesh.utils.face_split(f, a, b)
    bpy.ops.mesh.select_all(action='DESELECT')
    for v in new:
        v.select_set(True)
    bm.select_flush_mode()
    _mark_sharp(bm, angle)
    bmesh.update_edit_mesh(me, loop_triangles=True, destructive=True)
    return True


def _span(n, k, j, closed):
    """Ring indices walked from k to j (inclusive); on a closed ring the shorter way."""
    if not closed:
        return list(range(k, j + 1)) if j >= k else list(range(k, j - 1, -1))
    fwd = (j - k) % n
    return [(k + i) % n for i in range(fwd + 1)] if fwd <= n - fwd else [(k - i) % n for i in range(n - fwd + 1)]


def _polyline(pts, space, width=3.0, color=YELLOW):
    """Draw a polyline with the thick-line shader (pts 3D; space POST_VIEW world coords or POST_PIXEL x, y, 0)."""
    import gpu
    from gpu_extras.batch import batch_for_shader
    if len(pts) < 2:
        return
    sh = gpu.shader.from_builtin('POLYLINE_UNIFORM_COLOR')
    sh.uniform_float("viewportSize", gpu.state.viewport_get()[2:])
    sh.uniform_float("lineWidth", width)
    sh.uniform_float("color", color)
    gpu.state.blend_set('ALPHA')
    if space == 'POST_VIEW':
        gpu.state.depth_test_set('NONE')
    batch_for_shader(sh, 'LINE_STRIP', {"pos": [tuple(p) for p in pts]}).draw(sh)
    gpu.state.blend_set('NONE')


class _ModelTool:
    """Shared modal skeleton: Q / Esc leaves, everything unhandled passes through to the viewport."""
    label = ""
    _h = None

    @classmethod
    def poll(cls, context):
        ob = context.active_object
        return context.region_data is not None and ob is not None and ob.type == 'MESH'

    def _start_draw(self, space, fn):
        self._stop_draw()
        from .util import safe_draw
        self._h = bpy.types.SpaceView3D.draw_handler_add(safe_draw(fn), (), 'WINDOW', space)

    def _stop_draw(self):
        if self._h:
            bpy.types.SpaceView3D.draw_handler_remove(self._h, 'WINDOW')
            self._h = None

    def _end(self, context):
        self._stop_draw()
        context.workspace.status_text_set(None)
        return {'FINISHED'}

    def invoke(self, context, event):
        if context.mode != 'EDIT_MESH':  # from Object Mode (marking menu): enter component mode first
            bpy.ops.object.mode_set(mode='EDIT')
        context.window_manager.modal_handler_add(self)
        context.workspace.status_text_set(self.label)
        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        if context.mode != 'EDIT_MESH' or (event.type in {'Q', 'ESC'} and event.value == 'PRESS'):
            r = self._end(context)
            return {'FINISHED', 'PASS_THROUGH'} if event.type == 'Q' else r  # Q also falls through to the keymap: Maya's Select tool
        return self.event(context, event) or {'PASS_THROUGH'}


class _LoopDrag:
    """Press on an edge, drag to slide the prospective loop (yellow preview), release to insert it. Needs _insert(context, edge, t, snap)."""
    _drag = None  # [edge index, 2D start, 2D end, t, snap]
    _pts = ()

    def _pt(self, m):
        a, b = self._drag[1], self._drag[2]
        ab = b - a
        return 0.5 if ab.length_squared < 1e-9 else max(0.0, min(1.0, (Vector(m) - a).dot(ab) / ab.length_squared))

    def _preview(self, context):
        bm = bmesh.from_edit_mesh(context.edit_object.data)
        bm.edges.ensure_lookup_table()
        t = self._drag[3]
        if self._drag[4]:
            t = round(t * 10) / 10
        pts, closed = ring_points(bm.edges[self._drag[0]], t)
        mw = context.edit_object.matrix_world
        self._pts = [mw @ p for p in pts] + ([mw @ pts[0]] if closed else [])
        context.area.tag_redraw()

    def _draw_loop(self):
        _polyline(self._pts, 'POST_VIEW', 3.0)

    def loop_event(self, context, event, cuts=1):
        """Handles LMB press / drag / release; returns a modal result or None when not ours."""
        if event.type == 'LEFTMOUSE' and event.value == 'PRESS' and not event.alt:
            hit = _edge_at(context, event)
            if not hit:
                return {'RUNNING_MODAL'}
            if cuts > 1:  # even spacing, nothing to drag
                self._insert(context, hit[0], hit[1], event.shift)
                return {'RUNNING_MODAL'}
            self._drag = [hit[0].index, Vector(hit[2][0]), Vector(hit[2][1]), hit[1], event.shift]
            self._start_draw('POST_VIEW', self._draw_loop)
            self._preview(context)
            return {'RUNNING_MODAL'}
        if self._drag is None:
            return None
        if event.type == 'MOUSEMOVE':
            self._drag[3], self._drag[4] = self._pt(_mouse(event)), event.shift
            self._preview(context)
            return {'RUNNING_MODAL'}
        if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
            idx, t, snap = self._drag[0], self._pt(_mouse(event)), event.shift
            self._drag = None
            self._stop_draw()
            bm = bmesh.from_edit_mesh(context.edit_object.data)
            bm.edges.ensure_lookup_table()
            self._insert(context, bm.edges[idx], t, snap)
            context.area.tag_redraw()
            return {'RUNNING_MODAL'}


class MAYASKIN_OT_multicut(_LoopDrag, _ModelTool, bpy.types.Operator):
    """Maya Multi-Cut: click to cut (Enter to finish), Ctrl+click (drag to slide) = edge loop, Ctrl+MMB = centred loop, Shift snaps to 10%"""
    bl_idname = "mayaskin.multicut"
    bl_label = "Multi-Cut"
    bl_options = {'REGISTER', 'UNDO'}
    label = "Multi-Cut: click to cut, Enter to finish; Ctrl+click / Ctrl+drag edge loop, Ctrl+MMB centred (Shift snaps); Q / Esc to exit"

    def _insert(self, context, edge, t, snap):
        insert_loop(context, edge, t, snap=snap)

    def event(self, context, event):
        if self._drag is not None:
            return self.loop_event(context, event)
        if event.value != 'PRESS' or event.alt:
            return None
        if event.ctrl and event.type == 'LEFTMOUSE':
            return self.loop_event(context, event)
        if event.ctrl and event.type == 'MIDDLEMOUSE':
            hit = _edge_at(context, event)
            if hit:
                insert_loop(context, hit[0], 0.5, snap=event.shift)
            return {'RUNNING_MODAL'}
        if event.type == 'LEFTMOUSE' and not event.ctrl:
            bpy.ops.mesh.knife_tool('INVOKE_DEFAULT', use_occlude_geometry=True, only_selected=False, wait_for_input=False)
            return {'RUNNING_MODAL'}
        return None


HOVER_RED = (1.0, 0.1, 0.1, 1.0)  # Maya's pre-selection highlight
IL_LABEL = "Insert Edge Loop Tool: Click and drag on an edge to insert a loop. Hover to preview."


def scroll_loops(mode, n, up, prev='RELATIVE'):
    """Wheel on Insert Edge Loop: loop count +-1 clamped to 1..32; more than one loop means Multiple (equal spacing),
    back at 1 returns to `prev`. Returns (mode, count)."""
    n = max(1, min(32, n + (1 if up else -1)))
    return ('MULTIPLE' if n > 1 else prev if mode == 'MULTIPLE' else mode), n


def draw_il_settings(lay, wm):
    """Maya Insert Edge Loop Tool settings (Modeling Toolkit and the option box)."""
    lay.label(text="Insert Edge Loop")
    lay.prop(wm, "mayaskin_il_mode", text="Maintain position")
    if wm.mayaskin_il_mode == 'MULTIPLE':
        lay.prop(wm, "mayaskin_loops", text="Number of edge loops")
    lay.prop(wm, "mayaskin_il_auto")
    lay.prop(wm, "mayaskin_il_angle")


class MAYASKIN_OT_insert_loop(_ModelTool, bpy.types.Operator):
    """Maya Insert Edge Loop: hover an edge to preview the loop (dashed yellow), press and drag to slide it, release to insert"""
    bl_idname = "mayaskin.insert_loop"
    bl_label = "Insert Edge Loop"
    bl_options = {'REGISTER', 'UNDO'}
    number_of_loops: bpy.props.IntProperty(name="Number of edge loops", default=1, min=1, max=64)  # > 1 from a script = Multiple mode
    optbox: bpy.props.BoolProperty(options={'HIDDEN', 'SKIP_SAVE'})  # set by Option Box: show the settings dialog first
    label = IL_LABEL
    _drag = None   # [edge index, 2D start, 2D end, t, snap] while LMB is down
    _key = None    # what the preview was built for; MOUSEMOVE only rebuilds when it changes
    _lines = ()    # [(world points, closed)] preview loops
    _hl = None     # world endpoints of the hovered edge
    _start = None  # Auto complete off: (edge index, t) of the first click
    _bvh = None
    _prev = 'RELATIVE'  # mode to return to when scrolled back to one loop

    def draw(self, context):
        draw_il_settings(self.layout, context.window_manager)

    def execute(self, context):  # confirm button of the option-box dialog: start the tool
        with context.temp_override(**_view(context)):
            bpy.ops.mayaskin.insert_loop('INVOKE_DEFAULT')
        return {'FINISHED'}

    def invoke(self, context, event):
        wm = context.window_manager
        if self.optbox:
            return wm.invoke_props_dialog(self, width=300)
        if self.number_of_loops > 1:
            wm.mayaskin_il_mode, wm.mayaskin_loops = 'MULTIPLE', self.number_of_loops
        self._drag = self._key = self._hl = self._start = self._bvh = None
        self._lines = ()
        r = super().invoke(context, event)
        self._start_draw('POST_VIEW', self._draw)
        return r

    # -- geometry ---------------------------------------------------------------------------------------------------
    def _settings(self, context):
        wm = context.window_manager
        return wm.mayaskin_il_mode, wm.mayaskin_loops, wm.mayaskin_il_auto, wm.mayaskin_il_angle

    def _pick(self, context, event):
        bm = bmesh.from_edit_mesh(context.edit_object.data)
        n = (len(bm.verts), len(bm.edges))
        if self._bvh is None or self._bvh[0] != n:
            from mathutils.bvhtree import BVHTree
            self._bvh = (n, BVHTree.FromBMesh(bm))
        hit = _edge_at(context, event, self._bvh[1])
        return hit and (hit[0].index, hit[1], hit[2])  # index while bm (whose wrapper owns the element handles) is alive

    def _refresh(self, context, idx, t, snap):
        """Rebuild the hover highlight and the dashed preview for edge idx at fraction t (only when something changed)."""
        mode, n, auto, _ = self._settings(context)
        if snap:
            t = round(t * 10) / 10
        key = (idx, round(t, 3), mode, n, auto, self._start)
        if key == self._key:
            return
        self._key = key
        bm = bmesh.from_edit_mesh(context.edit_object.data)
        bm.edges.ensure_lookup_table()
        if idx is None or idx >= len(bm.edges):
            self._lines, self._hl = (), None
        else:
            e, mw = bm.edges[idx], context.edit_object.matrix_world
            self._hl = (mw @ e.verts[0].co, mw @ e.verts[1].co)
            if mode == 'MULTIPLE':
                loops = [ring_points(e, i / (n + 1)) for i in range(1, n + 1)]
            elif not auto:  # partial: nothing until the first edge is set, then the span between it and the hovered edge
                loops = []
                if self._start is not None:
                    e0 = bm.edges[self._start[0]]
                    lst, closed, k = ring_edges(e0)
                    j = next((i for i, (x, _) in enumerate(lst) if x.index == idx), None)
                    if j is not None:
                        ids = _span(len(lst), k, j, closed)
                        pts, _ = ring_points(e0, self._start[1], mode)
                        loops = [([pts[i] for i in ids], False)]
            else:
                loops = [ring_points(e, t, mode)]
            self._lines = [([mw @ p for p in pts] + ([mw @ pts[0]] if closed else []), closed) for pts, closed in loops]
        context.area.tag_redraw()

    def _hover(self, context, event):
        region = context.region
        x, y = _mouse(event)
        hit = self._pick(context, event) if 0 <= x < region.width and 0 <= y < region.height else None
        self._refresh(context, hit and hit[0], hit[1] if hit else 0.5, event.shift)

    def _commit(self, context, idx, t, snap):
        mode, n, auto, angle = self._settings(context)
        bm = bmesh.from_edit_mesh(context.edit_object.data)
        bm.edges.ensure_lookup_table()
        edge = bm.edges[idx]
        if mode == 'MULTIPLE':
            insert_loop(context, edge, 0.5, n, angle=angle)
        elif auto:
            insert_loop(context, edge, t, 1, snap, mode, angle)
        elif self._start is None:  # first click of a partial loop: remember edge and position
            self._start = (idx, round(t * 10) / 10 if snap else t)
            self._key = None
            return
        else:
            ok = insert_partial(context, bm.edges[self._start[0]], edge, self._start[1], mode, angle)
            if not ok:
                return
            self._start = None
        self._bvh = self._key = None

    # -- events -----------------------------------------------------------------------------------------------------
    def _pt(self, m):
        a, b = self._drag[1], self._drag[2]
        ab = b - a
        return 0.5 if ab.length_squared < 1e-9 else max(0.0, min(1.0, (Vector(m) - a).dot(ab) / ab.length_squared))

    def event(self, context, event):
        if event.ctrl and self._drag is None:
            return None
        if event.type in {'WHEELUPMOUSE', 'WHEELDOWNMOUSE'} and self._drag is None:  # plain wheel: loop count; Ctrl+wheel zooms
            wm = context.window_manager
            if wm.mayaskin_il_mode != 'MULTIPLE':
                self._prev = wm.mayaskin_il_mode
            wm.mayaskin_il_mode, wm.mayaskin_loops = scroll_loops(wm.mayaskin_il_mode, wm.mayaskin_loops, event.type == 'WHEELUPMOUSE', self._prev)
            n = wm.mayaskin_loops
            context.workspace.status_text_set(f"Insert Edge Loop: {n} loop{'s' if n > 1 else ''} \u2014 scroll to change")
            self._hover(context, event)
            return {'RUNNING_MODAL'}
        if event.type == 'LEFTMOUSE' and event.value == 'PRESS' and not event.alt:
            hit = self._pick(context, event)
            if not hit:
                return {'RUNNING_MODAL'}
            if self._settings(context)[0] == 'MULTIPLE':  # even spacing, nothing to drag
                self._commit(context, hit[0], hit[1], event.shift)
                self._hover(context, event)
                return {'RUNNING_MODAL'}
            self._drag = [hit[0], Vector(hit[2][0]), Vector(hit[2][1]), hit[1], event.shift]
            self._refresh(context, *self._drag[:1], self._drag[3], event.shift)
            return {'RUNNING_MODAL'}
        if self._drag is not None:
            if event.type == 'MOUSEMOVE':
                self._drag[3], self._drag[4] = self._pt(_mouse(event)), event.shift
                self._refresh(context, self._drag[0], self._drag[3], event.shift)
                return {'RUNNING_MODAL'}
            if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
                idx, t, snap = self._drag[0], self._pt(_mouse(event)), event.shift
                self._drag = None
                self._commit(context, idx, t, snap)
                self._hover(context, event)
                return {'RUNNING_MODAL'}
            return None
        if event.type == 'MOUSEMOVE':
            self._hover(context, event)
        return None

    # -- drawing ----------------------------------------------------------------------------------------------------
    def _draw(self):
        import gpu
        from gpu_extras.batch import batch_for_shader
        ctx = bpy.context
        rv, rg = ctx.region_data, ctx.region
        if rv is None or not (self._lines or self._hl):
            return
        eye = rv.view_matrix.inverted().translation
        fwd = rv.view_matrix.inverted().to_3x3() @ Vector((0, 0, -1))
        def lift(p):  # a little towards the viewer so the lines don't z-fight with the surface they lie on
            if rv.is_perspective:
                d = eye - p
                return p + d * 0.004
            return p - fwd * rv.view_distance * 0.004
        px = 2.0 / (rv.window_matrix[1][1] * max(rg.height, 1))
        sh = gpu.shader.from_builtin('POLYLINE_UNIFORM_COLOR')
        sh.uniform_float("viewportSize", gpu.state.viewport_get()[2:])
        gpu.state.blend_set('ALPHA')
        gpu.state.depth_test_set('LESS_EQUAL')
        gpu.state.depth_mask_set(False)
        def draw(pts, kind, color, width):
            sh.uniform_float("lineWidth", width)
            sh.uniform_float("color", color)
            batch_for_shader(sh, kind, {"pos": [tuple(lift(p)) for p in pts]}).draw(sh)
        if self._hl:
            draw(self._hl, 'LINES', HOVER_RED, 4.0)
        for pts, closed in self._lines:
            if len(pts) > 1:
                scale = (pts[0] - eye).length if rv.is_perspective else 1.0
                d = dashes(pts, max(px * scale * 9.0, 1e-5))
                if d:
                    draw(d, 'LINES', YELLOW, 3.0)
        gpu.state.depth_test_set('NONE')
        gpu.state.depth_mask_set(True)
        gpu.state.blend_set('NONE')


class MAYASKIN_OT_target_weld(_ModelTool, bpy.types.Operator):
    """Maya Target Weld: drag a vertex onto another vertex (or, in edge mode, an edge onto another edge) to merge it there"""
    bl_idname = "mayaskin.target_weld"
    bl_label = "Target Weld"
    bl_options = {'REGISTER', 'UNDO'}
    label = "Target Weld: drag a vertex onto a vertex (edge mode: an edge onto an edge); Q / Esc to exit"
    _src = None
    _pos = None
    _edges = False

    def _elems(self, context):
        """bm, 2D candidates (vertex points, or edge segments in edge mode) and an occlusion-aware ok(i)."""
        bm = bmesh.from_edit_mesh(context.edit_object.data)
        bm.verts.ensure_lookup_table()
        bm.edges.ensure_lookup_table()
        pr, mw, vis = _proj(context), context.edit_object.matrix_world, None

        def seen(co):
            nonlocal vis
            vis = vis or _occ_test(context, bm, bvh=bvh)
            return vis(mw @ co)
        if self._edges:
            segs = []
            for e in bm.edges:
                a, b = (None, None) if e.hide else (pr(e.verts[0].co), pr(e.verts[1].co))
                segs.append((a, b) if a is not None and b is not None else ((1e9, 1e9), (1e9, 1e9)))
            return bm, segs, lambda i: seen((bm.edges[i].verts[0].co + bm.edges[i].verts[1].co) / 2)
        return bm, [None if v.hide else pr(v.co) for v in bm.verts], lambda i: seen(bm.verts[i].co)

    def _pick(self, context, m, skip=None):
        bm, items, ok = self._elems(context)
        if self._edges:
            r = pick_edge(items, m, ok=lambda i: i != skip and ok(i))
            return bm, items, r and r[0]
        return bm, items, pick_vert(items, m, skip=skip, ok=ok)

    def _end(self, context):
        self._src = None
        return super()._end(context)

    def invoke(self, context, event):
        self._edges = tuple(context.tool_settings.mesh_select_mode) == (False, True, False)
        if not self._edges:
            context.tool_settings.mesh_select_mode = (True, False, False)
        return super().invoke(context, event)

    def event(self, context, event):
        if event.type == 'LEFTMOUSE' and not event.alt:
            m = _mouse(event)
            if event.value == 'PRESS':
                bm, items, self._src = self._pick(context, m)
                if self._src is None:
                    return None
                it = items[self._src]
                self._start = Vector(it) if not self._edges else (Vector(it[0]) + Vector(it[1])) / 2
                self._pos = m
                self._start_draw('POST_PIXEL', self._draw)
                context.area.tag_redraw()
                return {'RUNNING_MODAL'}
            if event.value == 'RELEASE' and self._src is not None:
                bm, items, dst = self._pick(context, m, skip=self._src)
                if dst is not None:
                    if self._edges:
                        sv, dv = bm.edges[self._src].verts, bm.edges[dst].verts
                        for i, j in edge_weld_pairs([v.co for v in sv], [v.co for v in dv]):
                            if sv[i].is_valid and dv[j].is_valid and sv[i] is not dv[j]:
                                weld(bm, sv[i], dv[j])
                        # drop faces/edges collapsed by the weld (Maya leaves clean topology)
                        bmesh.ops.dissolve_degenerate(bm, dist=1e-6, edges=bm.edges[:])
                    else:
                        weld(bm, bm.verts[self._src], bm.verts[dst])
                    bmesh.update_edit_mesh(context.edit_object.data)
                self._src = None
                self._stop_draw()
                context.area.tag_redraw()
                return {'RUNNING_MODAL'}
        elif event.type == 'MOUSEMOVE' and self._src is not None:
            self._pos = _mouse(event)
            context.area.tag_redraw()
            return {'RUNNING_MODAL'}

    def _draw(self):
        if self._pos is not None:
            _polyline([(*self._start, 0.0), (*self._pos, 0.0)], 'POST_PIXEL', 4.0)

# ---- Maya Make Live + Quad Draw (retopology) --------------------------------------------------------------------------
GREEN = (0.2, 1.0, 0.2, 1.0)


def surface_hit(bvh, live_mw, origin, direction):
    """World-space point where the world ray (origin, direction) meets the live surface (bvh is in the live object's local space); None if it misses."""
    inv = live_mw.inverted_safe()
    d = inv.to_3x3() @ Vector(direction)
    if d.length < 1e-12:
        return None
    hit = bvh.ray_cast(inv @ Vector(origin), d.normalized())
    return None if hit[0] is None else live_mw @ hit[0]


def make_snap(bvh, live_mw, ob_mw):
    """f(local co of the retopo object) -> the closest point on the live surface, in the retopo object's local space."""
    li, oi = live_mw.inverted_safe(), ob_mw.inverted_safe()
    def snap(co):
        loc = bvh.find_nearest(li @ (ob_mw @ Vector(co)))[0]
        return co if loc is None else oi @ (live_mw @ loc)
    return snap


def point_in_poly(p, poly):
    x, y = p
    inside = False
    for i in range(len(poly)):
        (x1, y1), (x2, y2) = poly[i - 1], poly[i]
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            inside = not inside
    return inside


def quad_candidates(pts, cursor, max_px=300.0):
    """Maya Quad Draw Shift+click: pts = [(id, (x, y))]. The 4 (else 3) nearest points whose polygon, sorted by angle around the cursor,
    contains the cursor -> ids in counter-clockwise screen order (so the face looks at the viewer); None if no area is bounded."""
    import math
    c = Vector(cursor)
    near = sorted(((Vector(p) - c).length, i, p) for i, p in pts if (Vector(p) - c).length <= max_px)
    for n in (4, 3):
        if len(near) < n:
            continue
        grp = sorted(near[:n], key=lambda t: math.atan2(t[2][1] - c.y, t[2][0] - c.x))
        if point_in_poly(cursor, [t[2] for t in grp]):
            return [t[1] for t in grp]
    return None


def relax_verts(verts, snap, strength=0.3):
    """Laplacian relax (boundary vertices only along the boundary), each result projected back with snap(co)."""
    new = {}
    for v in verts:
        nb = [e.other_vert(v).co for e in v.link_edges if e.is_boundary or e.is_wire or not v.is_boundary]
        if nb:
            new[v] = snap(v.co.lerp(sum(nb, Vector()) / len(nb), strength))
    for v, co in new.items():
        v.co = co


def delete_elem(bm, e):
    """Quad Draw delete: a vertex (with its edges/faces), an edge (merging the two faces it separates) or a face (its edges stay)."""
    if isinstance(e, bmesh.types.BMVert):
        bmesh.ops.delete(bm, geom=[e], context='VERTS')
    elif isinstance(e, bmesh.types.BMEdge):
        if len(e.link_faces) == 2:
            bmesh.ops.dissolve_edges(bm, edges=[e], use_verts=False)
        else:
            bmesh.ops.delete(bm, geom=[e], context='EDGES')
    else:
        bmesh.ops.delete(bm, geom=[e], context='FACES_ONLY')


class MAYASKIN_OT_make_live(bpy.types.Operator):
    """Maya Make Live: the selected mesh becomes the live surface Quad Draw snaps to (unselectable); with nothing selected, clears it"""
    bl_idname = "mayaskin.make_live"
    bl_label = "Make Live"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        sc = context.scene
        old = sc.objects.get(sc.mayaskin_live)
        ob = context.active_object if context.active_object and context.active_object.select_get() else None
        ob = ob if ob and ob.type == 'MESH' and ob is not old else None
        if old:
            old.hide_select = False
            sc.mayaskin_live = ""
        if ob is None:
            self.report({'INFO'}, "Live surface cleared" if old else "Select a mesh to make live")
            return {'FINISHED'}
        if context.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        ob.select_set(False)
        ob.hide_select = True
        context.view_layer.objects.active = None
        sc.mayaskin_live = ob.name
        self.report({'INFO'}, f"{ob.name} is live")
        return {'FINISHED'}


class MAYASKIN_OT_quad_draw(_LoopDrag, _ModelTool, bpy.types.Operator):
    """Maya Quad Draw: click the live surface = dot, drag a vertex = move, Shift+click = quad, Shift+drag = relax, Tab+drag a border edge = strip, Ctrl+click an edge = loop, Ctrl+Shift+click = delete"""
    bl_idname = "mayaskin.quad_draw"
    bl_label = "Quad Draw"
    bl_options = {'REGISTER', 'UNDO'}
    label = ("Quad Draw: click = dot, drag vertex = move, Shift+click = quad, Shift+drag = relax, Tab+drag border edge = extend, "
             "Ctrl+click edge = loop, Ctrl+Shift+click = delete; Q / Esc to exit")
    _prev = ()
    _pts = ()
    _mode = None  # None | 'move' | 'relax' | 'strip'

    @classmethod
    def poll(cls, context):
        return context.region_data is not None and (context.scene.mayaskin_live != "" or super().poll(context))

    # -- setup / teardown
    def invoke(self, context, event):
        sc = context.scene
        live = sc.objects.get(sc.mayaskin_live)
        if live is None or live.type != 'MESH':
            self.report({'WARNING'}, "Quad Draw needs a live surface: select a mesh and use Modify > Make Live")
            return {'CANCELLED'}
        if context.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        ob = context.active_object
        if ob is None or ob.type != 'MESH' or ob is live:
            ob = bpy.data.objects.get("polySurface1")
            if ob is None or ob.type != 'MESH' or ob.name not in sc.objects:
                ob = bpy.data.objects.new("polySurface1", bpy.data.meshes.new("polySurface1"))
                sc.collection.objects.link(ob)
            for o in context.selected_objects:
                o.select_set(False)
            ob.select_set(True)
            context.view_layer.objects.active = ob
        ob.show_in_front = True
        from mathutils.bvhtree import BVHTree
        self._live, self._bvh = live, BVHTree.FromObject(live, context.evaluated_depsgraph_get())
        self._snap0 = None
        self._tab = False
        sd = context.space_data
        self._ov = (sd.overlay.show_retopology, sd.overlay.retopology_offset) if sd and sd.type == 'VIEW_3D' else None
        if self._ov:
            sd.overlay.show_retopology = True
        bpy.ops.object.mode_set(mode='EDIT')
        context.tool_settings.mesh_select_mode = (True, False, False)
        r = super().invoke(context, event)
        self._start_draw('POST_VIEW', self._draw_loop)
        return r

    def _end(self, context):
        sd = context.space_data
        if self._ov and sd and sd.type == 'VIEW_3D':
            sd.overlay.show_retopology = self._ov[0]
        self._mode = None
        return super()._end(context)

    # -- helpers
    def _draw_loop(self):  # one handler draws the Shift quad preview and the Ctrl loop preview
        if len(self._prev) >= 3:
            import gpu
            from gpu_extras.batch import batch_for_shader
            sh = gpu.shader.from_builtin('UNIFORM_COLOR')
            sh.uniform_float("color", (0.2, 1.0, 0.2, 0.35))
            gpu.state.blend_set('ALPHA')
            gpu.state.depth_test_set('NONE')
            batch_for_shader(sh, 'TRI_FAN', {"pos": [tuple(p) for p in self._prev]}).draw(sh)
            _polyline(list(self._prev) + [self._prev[0]], 'POST_VIEW', 3.0, GREEN)
        _polyline(self._pts, 'POST_VIEW', 3.0)

    def _insert(self, context, edge, t, snap):
        insert_loop(context, edge, t, snap=snap)
        self._pts = ()
        bm = bmesh.from_edit_mesh(context.edit_object.data)
        sn = self._snapper(context)
        for v in bm.verts:
            if v.select:
                v.co = sn(v.co)
        bmesh.update_edit_mesh(context.edit_object.data)

    def _snapper(self, context):
        return make_snap(self._bvh, self._live.matrix_world, context.edit_object.matrix_world)

    def _ray(self, context, m):
        """Local (retopo-object space) point of the live surface under region coords m, or None."""
        from bpy_extras.view3d_utils import region_2d_to_origin_3d as o3, region_2d_to_vector_3d as v3
        rg, rv = context.region, context.region_data
        p = surface_hit(self._bvh, self._live.matrix_world, o3(rg, rv, m), v3(rg, rv, m))
        return p and context.edit_object.matrix_world.inverted_safe() @ p

    def _scene(self, context):
        """bm, projected vertex points, visibility test of a local point."""
        ob = context.edit_object
        bm = bmesh.from_edit_mesh(ob.data)
        bm.verts.ensure_lookup_table()
        bm.edges.ensure_lookup_table()
        bm.faces.ensure_lookup_table()
        occ, sn = _occ_test(context, bm, self._live, self._bvh), self._snapper(context)
        pr, mw = _proj(context), ob.matrix_world
        # edge midpoints / face centres sag below the live surface: test the nearest surface point instead
        return bm, [None if v.hide else pr(v.co) for v in bm.verts], (lambda co: occ(mw @ sn(co))), pr

    def _face_at(self, bm, pr, vis, m):
        for f in bm.faces:
            if not f.hide and vis(f.calc_center_median()):
                poly = [pr(v.co) for v in f.verts]
                if None not in poly and point_in_poly(m, poly):
                    return f

    def _cands(self, bm, pts, vis, pr, m):
        if self._face_at(bm, pr, vis, m):
            return None
        return quad_candidates([(i, p) for i, p in enumerate(pts) if p is not None and vis(bm.verts[i].co)], m)

    def _pick_elem(self, bm, pts, vis, pr, m):
        i = pick_vert(pts, m, ok=lambda i: vis(bm.verts[i].co))
        if i is not None:
            return bm.verts[i]
        segs = [(pr(e.verts[0].co), pr(e.verts[1].co)) if not e.hide else (None, None) for e in bm.edges]
        segs = [s if None not in s else ((1e9, 1e9), (1e9, 1e9)) for s in segs]
        r = pick_edge(segs, m, ok=lambda i: vis((bm.edges[i].verts[0].co + bm.edges[i].verts[1].co) / 2))
        return bm.edges[r[0]] if r else self._face_at(bm, pr, vis, m)

    def _quad_preview(self, context, event):
        self._prev = ()
        if event.shift and not event.ctrl and self._mode is None:
            bm, pts, vis, pr = self._scene(context)
            c = self._cands(bm, pts, vis, pr, _mouse(event))
            mw = context.edit_object.matrix_world
            self._prev = [mw @ bm.verts[i].co for i in c] if c else ()
        context.area.tag_redraw()

    def _done(self, context, topo=False):
        bmesh.update_edit_mesh(context.edit_object.data, loop_triangles=True, destructive=topo)
        context.area.tag_redraw()
        return {'RUNNING_MODAL'}

    # -- events
    def event(self, context, event):
        t, m = event.type, _mouse(event)
        if t == 'TAB':
            self._tab = event.value == 'PRESS'
            return {'RUNNING_MODAL'}
        if t in {'LEFT_SHIFT', 'RIGHT_SHIFT', 'MOUSEMOVE'} and self._drag is None and self._mode is None:
            self._quad_preview(context, event)
            return None
        r = None
        if self._drag is not None or (t == 'LEFTMOUSE' and event.value == 'PRESS' and event.ctrl and not event.shift and not event.alt):
            r = self.loop_event(context, event)
            if self._drag is None:
                self._pts = ()
            if not self._h:
                self._start_draw('POST_VIEW', self._draw_loop)
            context.area.tag_redraw()
            return r
        if t == 'LEFTMOUSE' and event.value == 'PRESS' and not event.alt:
            return self._press(context, event, m)
        if self._mode is not None and t == 'MOUSEMOVE':
            return self._move(context, m)
        if self._mode is not None and t == 'LEFTMOUSE' and event.value == 'RELEASE':
            self._mode, self._st = None, None
            return self._done(context, True)
        return None

    def _press(self, context, event, m):
        bm, pts, vis, pr = self._scene(context)
        self._m0 = m
        if event.ctrl and event.shift:  # delete
            e = self._pick_elem(bm, pts, vis, pr, m)
            if e is not None:
                delete_elem(bm, e)
            return self._done(context, True)
        if event.shift:  # quad / triangle, else relax brush
            c = self._cands(bm, pts, vis, pr, m)
            self._prev = ()
            if c:
                try:
                    f = bm.faces.new([bm.verts[i] for i in c])
                    f.select_set(True)
                except ValueError:  # that face already exists
                    pass
                return self._done(context, True)
            self._mode = 'relax'
            return self._move(context, m)
        if self._tab:  # extend a strip from a border edge, created once the drag starts
            e = self._pick_elem(bm, pts, vis, pr, m)
            if isinstance(e, bmesh.types.BMEdge) and len(e.link_faces) <= 1:
                self._mode, self._st = 'strip', [e.index, None]
            return {'RUNNING_MODAL'}
        i = pick_vert(pts, m, ok=lambda i: vis(bm.verts[i].co))
        if i is not None:
            self._mode, self._st = 'move', i
            return {'RUNNING_MODAL'}
        hit = self._ray(context, m)
        if hit is not None:
            bm.verts.new(hit).select_set(True)
            return self._done(context, True)
        return {'RUNNING_MODAL'}

    def _move(self, context, m):
        bm, pts, vis, pr = self._scene(context)
        sn = self._snapper(context)
        if self._mode == 'relax':
            near = [bm.verts[i] for i, p in enumerate(pts) if p is not None and (Vector(p) - Vector(m)).length < 90 and vis(bm.verts[i].co)]
            relax_verts(near, sn)
            return self._done(context)
        hit = self._ray(context, m)
        if hit is None:
            return {'RUNNING_MODAL'}
        if self._mode == 'move':
            bm.verts[self._st].co = hit
            return self._done(context)
        # strip: the first real drag creates the new edge + quad, then its midpoint follows the surface under the cursor
        if self._st[1] is None:
            if (Vector(m) - Vector(self._m0)).length < 5:
                return {'RUNNING_MODAL'}
            e = bm.edges[self._st[0]]
            old = [v.co.copy() for v in e.verts]
            g = bmesh.ops.extrude_edge_only(bm, edges=[e])["geom"]
            nv = [x for x in g if isinstance(x, bmesh.types.BMVert)]
            bmesh.ops.recalc_face_normals(bm, faces=list({f for f in (*g, *e.link_faces) if isinstance(f, bmesh.types.BMFace)}))
            bm.verts.index_update()
            # each new vertex starts on the old one it was extruded from
            self._st[1] = ([v.index for v in nv], [min(old, key=lambda o: (o - v.co).length) for v in nv])
            bm.verts.ensure_lookup_table()
        idx, base = self._st[1]
        mid = (base[0] + base[1]) / 2
        for i, b in zip(idx, base):
            bm.verts[i].co = sn(b + (hit - mid))
        return self._done(context, True)


# ---- Maya polygon Extrude / Bevel / Bridge: apply at once, tweak in the In-View (redo) panel ----------------------------
def _poly_poll(context):
    return context.mode == 'EDIT_MESH' and context.edit_object is not None


def _normals(verts, dirs):
    for v in verts:
        n = v.normal.copy()
        dirs[v] = n if n.length > 1e-9 else Vector((0, 0, 1))


def _in_view(context):
    """Maya's In-View Editor: Blender's Adjust Last Operation HUD starts collapsed, so pop the redo panel open by the cursor
    (screen.redo_last; editing a value redoes the op live)."""
    v, win = _view(context), context.window
    def go():
        try:
            with bpy.context.temp_override(window=win, **v):
                if bpy.context.window_manager.operators and bpy.context.window_manager.operators[-1].bl_idname.startswith("MAYASKIN_OT_poly_"):
                    bpy.ops.screen.redo_last('INVOKE_DEFAULT')
        except Exception:
            pass
    if v and win:
        bpy.app.timers.register(go, first_interval=0.15)


def extrude_selection(bm, mode, thickness, offset, divisions, together):
    """Maya extrude of the selected faces/edges/verts, in place then `thickness` along the normals in `divisions` steps.
    mode = (vert, edge, face) select flags; leaves the new faces/edges/verts selected. Returns the kind extruded."""
    faces, edges, verts = [f for f in bm.faces if f.select], [e for e in bm.edges if e.select], [v for v in bm.verts if v.select]
    kind = next((k for k, ok in (("F", faces and mode[2]), ("E", edges and mode[1]), ("V", verts and mode[0])) if ok),
                "F" if faces else "E" if edges else "V" if verts else None)
    if kind is None:
        return None
    step = thickness / max(divisions, 1)
    cur = faces if kind == "F" else edges if kind == "E" else verts
    bm.normal_update()
    dirs = {}
    if kind != "F":
        _normals({v for x in cur for v in (x.verts if kind == "E" else (x,))}, dirs)
    for _ in range(max(divisions, 1)):
        if kind == "F":
            if together:
                new = bmesh.ops.extrude_face_region(bm, geom=cur)["geom"]
                bmesh.ops.delete(bm, geom=cur, context='FACES')
                nv = {g for g in new if isinstance(g, bmesh.types.BMVert)}
                caps = [g for g in new if isinstance(g, bmesh.types.BMFace) and all(v in nv for v in g.verts)]
            else:
                caps = bmesh.ops.extrude_discrete_faces(bm, faces=cur)["faces"]
                nv = {v for f in caps for v in f.verts}
            bm.normal_update()
            cs = set(caps)
            for v in nv:
                d = sum((f.normal for f in v.link_faces if f in cs), Vector())
                if d.length > 1e-9:
                    v.co += d.normalized() * step
            cur = caps
        else:
            old = {tuple(v.co): d for v, d in dirs.items()}
            if kind == "E":
                new = bmesh.ops.extrude_edge_only(bm, edges=cur)["geom"]
                nv = [g for g in new if isinstance(g, bmesh.types.BMVert)]
                cur = [g for g in new if isinstance(g, bmesh.types.BMEdge) and all(v in nv for v in g.verts)]
            else:
                r = bmesh.ops.extrude_vert_indiv(bm, verts=cur)
                nv, cur = r["verts"], r["verts"]
            dirs = {}
            for v in nv:
                d = old.get(tuple(v.co), Vector((0, 0, 1)))
                dirs[v] = d
                v.co += d * step
    if kind == "F" and abs(offset) > 1e-9:
        if together:
            bmesh.ops.inset_region(bm, faces=cur, thickness=abs(offset), use_even_offset=True, use_outset=offset < 0, use_boundary=True)
        else:
            bmesh.ops.inset_individual(bm, faces=cur, thickness=abs(offset), use_even_offset=True)
    for g in (*bm.faces, *bm.edges, *bm.verts):
        g.select_set(False)
    for g in cur:
        g.select_set(True)
    bm.select_flush_mode()
    return kind


class MAYASKIN_OT_poly_extrude(bpy.types.Operator):
    """Maya Extrude: extrude the selected faces, edges or vertices in place; adjust Thickness, Offset, Divisions in the panel"""
    bl_idname = "mayaskin.poly_extrude"
    bl_label = "Extrude"
    bl_options = {'REGISTER', 'UNDO'}
    thickness: bpy.props.FloatProperty(name="Thickness", default=0.0, unit='LENGTH', step=10)
    offset: bpy.props.FloatProperty(name="Offset", description="Inset (+) / outset (-) of the new faces", default=0.0, unit='LENGTH', step=10)
    divisions: bpy.props.IntProperty(name="Divisions", default=1, min=1, max=64)
    together: bpy.props.BoolProperty(name="Keep Faces Together", default=True)
    optbox: bpy.props.BoolProperty(options={'HIDDEN', 'SKIP_SAVE'})  # set by Option Box: show the settings dialog first

    @classmethod
    def poll(cls, context):
        return _poly_poll(context)

    def invoke(self, context, event):
        if self.optbox:
            return context.window_manager.invoke_props_dialog(self)
        r = self.execute(context)
        if 'FINISHED' in r:
            _in_view(context)
        return r

    def execute(self, context):
        me = context.edit_object.data
        bm = bmesh.from_edit_mesh(me)
        kind = extrude_selection(bm, tuple(context.scene.tool_settings.mesh_select_mode), self.thickness, self.offset, self.divisions, self.together)
        if kind is None:
            self.report({'WARNING'}, "Select faces, edges or vertices to extrude")
            return {'CANCELLED'}
        bmesh.update_edit_mesh(me)
        context.scene.transform_orientation_slots[0].type = 'NORMAL'  # Maya's extrude manipulator works along the normal
        v = _view(context)
        if v and context.window:  # the manipulator: Move tool, set again after the mode-carry timer
            with context.temp_override(**v):
                bpy.ops.wm.tool_set_by_id(name="builtin.move")
            bpy.app.timers.register(lambda w=context.window: _reapply(w, "builtin.move"), first_interval=0.1)
        return {'FINISHED'}

    def draw(self, context):
        col = self.layout.column()
        col.prop(self, "thickness")
        col.prop(self, "offset")
        col.prop(self, "divisions")
        col.prop(self, "together")


class MAYASKIN_OT_poly_bevel(bpy.types.Operator):
    """Maya Bevel: bevel the selected edges (or the edges of selected faces / vertices); adjust in the panel"""
    bl_idname = "mayaskin.poly_bevel"
    bl_label = "Bevel"
    bl_options = {'REGISTER', 'UNDO'}
    fraction: bpy.props.FloatProperty(name="Fraction", description="Bevel width as a fraction of the adjacent edge length", default=0.5, min=0.0, max=1.0, step=5)
    segments: bpy.props.IntProperty(name="Segments", default=1, min=1, max=64)
    depth: bpy.props.FloatProperty(name="Depth", description="Profile shape: 1 round, 0 flat", default=1.0, min=0.0, max=2.0, step=10)
    chamfer: bpy.props.BoolProperty(name="Chamfer", description="Straight chamfer instead of the rounded profile", default=True)
    optbox: bpy.props.BoolProperty(options={'HIDDEN', 'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        return _poly_poll(context)

    def invoke(self, context, event):
        if self.optbox:
            return context.window_manager.invoke_props_dialog(self)
        r = self.execute(context)
        if 'FINISHED' in r:
            _in_view(context)
        return r

    def execute(self, context):
        m = context.scene.tool_settings.mesh_select_mode
        verts = m[0] and not m[1] and not m[2]
        r = bpy.ops.mesh.bevel(offset_type='PERCENT', offset_pct=self.fraction * 100, segments=self.segments, affect='VERTICES' if verts else 'EDGES',
                               profile=0.25 if self.chamfer else 0.25 + 0.25 * self.depth, clamp_overlap=True)
        return {'FINISHED'} if 'FINISHED' in r else {'CANCELLED'}

    def draw(self, context):
        col = self.layout.column()
        col.prop(self, "fraction")
        col.prop(self, "segments")
        col.prop(self, "chamfer")
        col.prop(self, "depth")


class MAYASKIN_OT_poly_bridge(bpy.types.Operator):
    """Maya Bridge: connect two selected edge loops (or faces); adjust in the panel"""
    bl_idname = "mayaskin.poly_bridge"
    bl_label = "Bridge"
    bl_options = {'REGISTER', 'UNDO'}
    divisions: bpy.props.IntProperty(name="Divisions", default=0, min=0, max=64)
    twist: bpy.props.IntProperty(name="Twist", description="Rotate the connection by this many edges", default=0, min=-64, max=64)
    taper: bpy.props.FloatProperty(name="Taper", description="1 keeps the bridge's width; below 1 narrows its middle", default=1.0, min=0.0, max=2.0, step=5)
    curve: bpy.props.EnumProperty(name="Curve Type", default='LINEAR', items=[('LINEAR', "Linear", ""), ('PATH', "Blend", ""), ('SURFACE', "Smooth", "")])
    optbox: bpy.props.BoolProperty(options={'HIDDEN', 'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        return _poly_poll(context)

    def invoke(self, context, event):
        if self.optbox:
            return context.window_manager.invoke_props_dialog(self)
        r = self.execute(context)
        if 'FINISHED' in r:
            _in_view(context)
        return r

    def execute(self, context):
        me = context.edit_object.data
        n0 = len(bmesh.from_edit_mesh(me).faces)
        try:
            r = bpy.ops.mesh.bridge_edge_loops(type='SINGLE', number_cuts=self.divisions, twist_offset=self.twist, interpolation=self.curve,
                                               profile_shape_factor=self.taper - 1.0)
            if 'FINISHED' in r and len(bmesh.from_edit_mesh(me).faces) > n0:  # one loop: Blender reports FINISHED but adds nothing
                return {'FINISHED'}
            err = "Select two edge loops to bridge"
        except RuntimeError as e:
            err = str(e).strip().splitlines()[-1]
        try:  # one closed loop / single border: Maya needs Fill Hole, so cap it with one n-gon
            if 'FINISHED' in bpy.ops.mesh.edge_face_add():
                self.report({'INFO'}, "Bridge needs two borders, filled the hole instead")
                return {'FINISHED'}
        except RuntimeError:
            pass
        self.report({'WARNING'}, err)
        return {'CANCELLED'}

    def draw(self, context):
        col = self.layout.column()
        col.prop(self, "divisions")
        col.prop(self, "twist")
        col.prop(self, "taper")
        col.prop(self, "curve")


def _draw_tool_settings(lay, context):
    t = context.workspace.tools.from_space_view3d_mode(context.mode, create=False)
    ts = context.scene.tool_settings
    if t is None:
        return
    names = {"builtin.poly_build": "Quad Draw", "builtin.knife": "Multi-Cut", "builtin.loop_cut": "Insert Edge Loop",
             "builtin.extrude_region": "Extrude", "builtin.bevel": "Bevel", "builtin.move": "Move / Target Weld",
             "builtin.select_box": "Select", "builtin.select_circle": "Drag Select"}
    lay.label(text=names.get(t.idname, t.idname.split(".")[-1].replace("_", " ").title()))
    if t.idname == "builtin.loop_cut":
        return draw_il_settings(lay, context.window_manager)
    if t.idname == "builtin.poly_build":
        lay.prop(ts, "use_mesh_automerge", text="Merge Vertices")
        lay.prop(ts, "use_snap", text="Snap")
        lay.prop(ts, "snap_elements_individual", text="")
    elif t.idname == "builtin.move":
        lay.prop(ts, "use_mesh_automerge", text="Auto Merge (Target Weld)")
        lay.prop(ts, "use_snap", text="Snap")
        lay.prop(ts, "snap_elements_base", text="")
    for op in ("mesh.extrude_region_move", "mesh.bevel", "mesh.knife_tool", "mesh.loopcut_slide", "mesh.poly_build"):
        try:
            p = t.operator_properties(op)
        except Exception:
            continue
        for pr in p.bl_rna.properties:
            if pr.identifier != "rna_type" and not pr.is_hidden and not pr.is_readonly and pr.type != 'POINTER':
                lay.prop(p, pr.identifier)
        break


class MAYASKIN_PT_modtoolkit(bpy.types.Panel):
    bl_label = "Modeling Toolkit"
    bl_idname = "MAYASKIN_PT_modtoolkit"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Modeling Toolkit"

    def draw(self, context):
        lay, ts = self.layout, context.scene.tool_settings
        ob = context.active_object
        mesh = ob is not None and ob.type == 'MESH'
        edit = context.mode == 'EDIT_MESH'
        m = ts.mesh_select_mode
        row = lay.row(align=True)
        for k, label, on in (("OBJECT", "Object", not edit), ("VERTEX", "Vertex", edit and tuple(m) == _SELMODE["VERTEX"]),
                             ("EDGE", "Edge", edit and tuple(m) == _SELMODE["EDGE"]), ("FACE", "Face", edit and tuple(m) == _SELMODE["FACE"]),
                             ("UV", "UV", False)):
            row.operator("mayaskin.mtk", text=label, depress=on).kind = k
        lay.operator("mayaskin.mtk", text="Multi-Component", depress=edit and all(m)).kind = "MULTI"

        if b := _sec(lay, "sel", "Selection"):
            r = b.row(align=True)
            for k, label in (("PICK", "Pick"), ("MARQUEE", "Marquee"), ("DRAG", "Drag")):
                r.operator("mayaskin.mtk", text=label).kind = k
            sd = context.space_data
            if sd is not None and hasattr(sd, "shading"):
                b.prop(sd.shading, "show_xray", text="Camera-Based Selection (X-Ray)", invert_checkbox=True)
            attr = "use_proportional_edit" if edit or context.mode != 'OBJECT' else "use_proportional_edit_objects"
            b.prop(ts, attr, text="Soft Selection")
            c = b.column()
            c.active = getattr(ts, attr)
            c.prop(ts, "proportional_edit_falloff", text="Falloff")
            c.prop(ts, "proportional_size", text="Radius")
            c.prop(ts, "use_proportional_connected", text="Connected")
            if mesh:
                b.label(text="Symmetry")
                r = b.row(align=True)
                r.prop(ob.data, "use_mirror_x", text="X", toggle=True)
                r.prop(ob.data, "use_mirror_y", text="Y", toggle=True)
                r.prop(ob.data, "use_mirror_z", text="Z", toggle=True)
        if b := _sec(lay, "con", "Transform Constraint"):
            surf = ts.use_snap and ts.snap_elements == {'FACE_PROJECT'}
            r = b.row(align=True)
            r.operator("mayaskin.mtk", text="Off", depress=not surf).kind = "CON_OFF"
            r.operator("mayaskin.mtk", text="Edge").kind = "EDGESLIDE"
            r.operator("mayaskin.mtk", text="Surface", depress=surf).kind = "CON_SURF"
        if b := _sec(lay, "comp", "Components"):
            g = b.grid_flow(columns=2, align=True)
            for k, label, ic in (("BEVEL", "Bevel", "MOD_BEVEL"), ("BRIDGE", "Bridge", "MOD_BUILD"), ("CONNECT", "Connect", "PARTICLE_POINT"),
                                 ("EXTRUDE", "Extrude", "ORIENTATION_NORMAL"), ("MULTICUT", "Multi-Cut", "SNAP_EDGE"), ("INSERTLOOP", "Insert Edge Loop", "MOD_MULTIRES"),
                                 ("QUADDRAW", "Quad Draw", "MESH_GRID"), ("WELD", "Target Weld", "AUTOMERGE_ON")):
                g.operator("mayaskin.mtk", text=label, icon=ic).kind = k
            draw_il_settings(b, context.window_manager)
        if b := _sec(lay, "tool", "Tool Settings"):
            _draw_tool_settings(b, context)


def _sec(lay, idname, label):
    head, body = lay.panel(f"mayaskin_mtk_{idname}", default_closed=False)
    head.label(text=label)
    return body


class MAYASKIN_OT_toggle_modtoolkit(bpy.types.Operator):
    """Show / hide the Modeling Toolkit sidebar tab"""
    bl_idname = "mayaskin.toggle_modtoolkit"
    bl_label = "Modeling Toolkit"

    @classmethod
    def poll(cls, context):
        return context.area is not None and context.area.type == "VIEW_3D"

    def execute(self, context):
        region = next((r for r in context.area.regions if r.type == "UI"), None)
        if region is None:
            return {'CANCELLED'}
        shown = context.space_data.show_region_ui
        context.space_data.show_region_ui = True
        region.active_panel_category = "Channel Box" if shown and region.active_panel_category == "Modeling Toolkit" else "Modeling Toolkit"
        context.area.tag_redraw()
        return {'FINISHED'}


_classes = (MAYASKIN_OT_poly_extrude, MAYASKIN_OT_poly_bevel, MAYASKIN_OT_poly_bridge, MAYASKIN_OT_multicut, MAYASKIN_OT_insert_loop, MAYASKIN_OT_target_weld, MAYASKIN_OT_make_live, MAYASKIN_OT_quad_draw, MAYASKIN_OT_mtk, MAYASKIN_PT_modtoolkit, MAYASKIN_OT_toggle_modtoolkit)


def register():
    bpy.types.WindowManager.mayaskin_loops = bpy.props.IntProperty(name="Edge loops", description="Number of edge loops for Insert Edge Loop",
                                                                   default=1, min=1, max=64)
    wm = bpy.types.WindowManager
    wm.mayaskin_il_mode = bpy.props.EnumProperty(name="Maintain position", description="Where Insert Edge Loop puts the loop", default='RELATIVE', items=[
        ('RELATIVE', "Relative distance from edge", "Keep the clicked fraction along every ring edge"),
        ('EQUAL', "Equal distance from edge", "Keep the clicked world distance from the nearer side along the whole ring"),
        ('MULTIPLE', "Multiple edge loops", "Insert Number of edge loops evenly spaced loops")])
    wm.mayaskin_il_auto = bpy.props.BoolProperty(name="Auto complete", default=True,
                                                 description="On: loop around the whole ring. Off: click a start edge, then an end edge, to loop only between them")
    wm.mayaskin_il_angle = bpy.props.FloatProperty(name="Smoothing angle", default=180.0, min=0.0, max=180.0,
                                                   description="New edges whose faces meet at a sharper angle than this are marked sharp (180 = all soft)")
    bpy.types.Scene.mayaskin_live = bpy.props.StringProperty(name="Live surface", description="Object Quad Draw snaps to (Modify > Make Live)")
    for c in _classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(_classes):
        bpy.utils.unregister_class(c)
    del bpy.types.WindowManager.mayaskin_loops, bpy.types.WindowManager.mayaskin_il_mode, bpy.types.WindowManager.mayaskin_il_auto, bpy.types.WindowManager.mayaskin_il_angle, bpy.types.Scene.mayaskin_live
