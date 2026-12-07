"""Maya-style pre-selection highlight in mesh Edit Mode (red = unselected, green = selected)."""
import time
import bpy
from bpy.app.handlers import persistent
from .util import load_config, safe_draw

_cfg = {}
_on = False          # module live flag; modals cancel when False
_running = {}        # window pointer -> token of the live watcher
_token = [0]
_hit = {}            # current highlight: kind, sel, pts (world space), region (pointer), key
_cache = {"obj": None, "counts": None, "bvh": None, "t": 0.0, "dirty": True}
_last = {"t": 0.0, "pos": None}
_draw_handle = None
_shaders = {}
_classes = []


# ---------------------------------------------------------------- pure helpers
def nearest_index_2d(cursor, points):
    """Index of the 2D point closest to cursor (None entries skipped); -1 if none."""
    best, bi = None, -1
    for i, p in enumerate(points):
        if p is None:
            continue
        d = (p[0] - cursor[0]) ** 2 + (p[1] - cursor[1]) ** 2
        if best is None or d < best:
            best, bi = d, i
    return bi


def seg_dist_2d(p, a, b):
    """Distance from 2D point p to segment a-b."""
    abx, aby = b[0] - a[0], b[1] - a[1]
    l2 = abx * abx + aby * aby
    t = 0.0 if l2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * abx + (p[1] - a[1]) * aby) / l2))
    return ((p[0] - a[0] - t * abx) ** 2 + (p[1] - a[1] - t * aby) ** 2) ** 0.5


def pick(bm, bvh, origin, direction, mode, project_fn, cursor):
    """Object-space ray -> (kind, index) of the element to highlight, or None.
    mode 'VERT'|'EDGE'|'FACE'; project_fn(co)->(x, y) or None."""
    hit = bvh.ray_cast(origin, direction)
    if hit is None or hit[2] is None:
        return None
    bm.faces.ensure_lookup_table()
    f = bm.faces[hit[2]]
    if f.hide:
        return None
    if mode == 'FACE':
        return ('FACE', f.index)
    if mode == 'VERT':
        i = nearest_index_2d(cursor, [project_fn(v.co) for v in f.verts])
        return ('VERT', f.verts[i].index) if i >= 0 else None
    best, be = None, None
    for e in f.edges:
        a, b = project_fn(e.verts[0].co), project_fn(e.verts[1].co)
        if a is None or b is None:
            continue
        d = seg_dist_2d(cursor, a, b)
        if best is None or d < best:
            best, be = d, e
    return ('EDGE', be.index) if be is not None else None


# ---------------------------------------------------------------- hit test
def _bvh_for(obj, bm):
    from mathutils.bvhtree import BVHTree
    c = _cache
    counts = (len(bm.verts), len(bm.edges), len(bm.faces))
    now = time.time()
    stale = (c["obj"] != obj.name or c["counts"] != counts or
             (c["dirty"] and now - c["t"] > _cfg.get("bvh_rebuild_s", 0.25)))
    if stale:
        if counts[2] > _cfg.get("max_faces", 200000):
            return None
        c.update(obj=obj.name, counts=counts, bvh=BVHTree.FromBMesh(bm), t=now, dirty=False)
    return c["bvh"]


def _mode():
    m = bpy.context.tool_settings.mesh_select_mode
    return 'VERT' if m[0] else 'EDGE' if m[1] else 'FACE'


def _hit_test(region, rv3d, coord, obj):
    import bmesh
    from bpy_extras import view3d_utils as vu
    from mathutils import geometry
    bm = bmesh.from_edit_mesh(obj.data)
    bvh = _bvh_for(obj, bm)
    if bvh is None:
        return None
    mw = obj.matrix_world
    inv = mw.inverted_safe()
    o = inv @ vu.region_2d_to_origin_3d(region, rv3d, coord)
    d = (inv.to_3x3() @ vu.region_2d_to_vector_3d(region, rv3d, coord)).normalized()
    proj = lambda co: vu.location_3d_to_region_2d(region, rv3d, mw @ co)
    r = pick(bm, bvh, o, d, _mode(), proj, coord)
    if r is None:
        return None
    kind, i = r
    bm.verts.ensure_lookup_table(); bm.edges.ensure_lookup_table()
    if kind == 'VERT':
        el = bm.verts[i]
        pts = [mw @ el.co]
    elif kind == 'EDGE':
        el = bm.edges[i]
        pts = [mw @ v.co for v in el.verts]
    else:
        el = bm.faces[i]
        pts = [mw @ v.co for v in el.verts]
    tris = []
    if kind == 'FACE':
        for t in geometry.tessellate_polygon([[p for p in pts]]):
            tris += [pts[k] for k in t]
    return {"kind": kind, "sel": el.select, "pts": [tuple(p) for p in pts],
            "tris": [tuple(p) for p in tris], "key": (kind, i, el.select)}


def _find_region(window, mx, my):
    for area in window.screen.areas:
        if area.type != 'VIEW_3D':
            continue
        for r in area.regions:
            if r.type == 'WINDOW' and r.x <= mx < r.x + r.width and r.y <= my < r.y + r.height:
                if r.data is not None:
                    return area, r
    return None, None


def _tag(window):
    for a in window.screen.areas:
        if a.type == 'VIEW_3D':
            a.tag_redraw()


def _update(window, mx, my):
    ctx = bpy.context
    new = None
    obj = ctx.active_object
    if (getattr(ctx.window_manager, "mayaskin_preselect", False) and obj is not None
            and obj.type == 'MESH' and obj.mode == 'EDIT' and len(window.modal_operators) <= 1):
        area, region = _find_region(window, mx, my)
        if region is not None:
            new = _hit_test(region, region.data, (mx - region.x, my - region.y), obj)
            if new:
                new["region"] = region.as_pointer()
    if (new and new["key"]) != (_hit.get("key") if _hit else None) or \
            (new or {}).get("region") != _hit.get("region"):
        _hit.clear()
        if new:
            _hit.update(new)
        _tag(window)


# ---------------------------------------------------------------- drawing
def _sh(name):
    if name not in _shaders:
        import gpu
        _shaders[name] = gpu.shader.from_builtin(name)
    return _shaders[name]


@safe_draw
def _draw():
    import gpu
    from gpu_extras.batch import batch_for_shader
    if not _hit or not getattr(bpy.context.window_manager, "mayaskin_preselect", False):
        return
    if bpy.context.region.as_pointer() != _hit["region"]:
        return
    col = list(_cfg["selected"] if _hit["sel"] else _cfg["unselected"])
    pts, kind = _hit["pts"], _hit["kind"]
    vp = gpu.state.viewport_get()
    gpu.state.depth_test_set('NONE')
    gpu.state.blend_set('ALPHA')

    def lines(seg):
        sh = _sh('POLYLINE_UNIFORM_COLOR')
        sh.uniform_float("viewportSize", (vp[2], vp[3]))
        sh.uniform_float("lineWidth", float(_cfg["line_width"]))
        sh.uniform_float("color", col)
        batch_for_shader(sh, 'LINES', {"pos": seg}).draw(sh)

    if kind == 'VERT':
        sh = _sh('POINT_UNIFORM_COLOR')
        gpu.state.point_size_set(float(_cfg["point_size"]))
        sh.uniform_float("color", col)
        batch_for_shader(sh, 'POINTS', {"pos": pts}).draw(sh)
    elif kind == 'EDGE':
        lines(pts)
    else:
        sh = _sh('UNIFORM_COLOR')
        sh.uniform_float("color", col[:3] + [_cfg["face_alpha"]])
        batch_for_shader(sh, 'TRIS', {"pos": _hit["tris"]}).draw(sh)
        n = len(pts)
        lines([pts[i // 2 % n] if i % 2 == 0 else pts[(i // 2 + 1) % n] for i in range(2 * n)])
    gpu.state.blend_set('NONE')


# ---------------------------------------------------------------- watcher
class MAYASKIN_OT_preselect_watch(bpy.types.Operator):
    bl_idname = "mayaskin.preselect_watch"
    bl_label = "Pre-selection Watcher"
    bl_options = {'INTERNAL'}

    def invoke(self, context, event):
        w = context.window
        _token[0] += 1
        self._tok, self._ptr = _token[0], w.as_pointer()
        _running[self._ptr] = self._tok
        self._timer = context.window_manager.event_timer_add(0.1, window=w)
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def _stop(self, context):
        try:
            context.window_manager.event_timer_remove(self._timer)
        except Exception:
            pass
        if _running.get(self._ptr) == self._tok:
            del _running[self._ptr]
        return {'CANCELLED', 'PASS_THROUGH'}

    def modal(self, context, event):
        try:
            if not _on or _running.get(self._ptr) != self._tok:
                return self._stop(context)
            now = time.time()
            if event.type == 'MOUSEMOVE':
                _last["pos"] = (event.mouse_x, event.mouse_y)
                if now - _last["t"] < 1.0 / _cfg.get("max_hz", 60):
                    return {'PASS_THROUGH'}   # trailing position is caught by the timer
            elif event.type != 'TIMER' or _last["pos"] is None:
                return {'PASS_THROUGH'}
            _last["t"] = now
            _update(context.window, *_last["pos"])
        except Exception:
            pass  # never break input
        return {'PASS_THROUGH'}


def _ensure():
    """Timer: make sure every window has exactly one watcher."""
    if not _on:
        return None
    wm = bpy.context.window_manager
    for w in wm.windows:
        if w.as_pointer() not in _running:
            try:
                with bpy.context.temp_override(window=w, screen=w.screen):
                    bpy.ops.mayaskin.preselect_watch('INVOKE_DEFAULT')
            except Exception:
                pass
    return 2.0


@persistent
def _dirty(scene, depsgraph=None):
    _cache["dirty"] = True


@persistent
def _on_load(_=None):
    _running.clear()
    _hit.clear()
    _cache.update(obj=None, counts=None, bvh=None, dirty=True)
    if not bpy.app.timers.is_registered(_ensure):
        bpy.app.timers.register(_ensure, first_interval=0.2, persistent=True)


def _toggle(self, context):
    _hit.clear()
    for w in self.windows:
        _tag(w)


def register():
    global _on, _cfg, _draw_handle
    _cfg = load_config("preselect.json")
    for c in (MAYASKIN_OT_preselect_watch,):
        bpy.utils.register_class(c)
        _classes.append(c)
    bpy.types.WindowManager.mayaskin_preselect = bpy.props.BoolProperty(
        name="Preselection Highlight", default=_cfg.get("enabled", True), update=_toggle)
    _on = True
    if bpy.app.background:
        return  # no GPU / windows: nothing to watch or draw
    _draw_handle = bpy.types.SpaceView3D.draw_handler_add(_draw, (), 'WINDOW', 'POST_VIEW')
    bpy.app.handlers.load_post.append(_on_load)
    bpy.app.handlers.depsgraph_update_post.append(_dirty)
    bpy.app.timers.register(_ensure, first_interval=1.0, persistent=True)


def unregister():
    global _on, _draw_handle
    _on = False
    if bpy.app.timers.is_registered(_ensure):
        bpy.app.timers.unregister(_ensure)
    for lst, fn in ((bpy.app.handlers.load_post, _on_load), (bpy.app.handlers.depsgraph_update_post, _dirty)):
        if fn in lst:
            lst.remove(fn)
    if _draw_handle is not None:
        bpy.types.SpaceView3D.draw_handler_remove(_draw_handle, 'WINDOW')
        _draw_handle = None
    if hasattr(bpy.types.WindowManager, "mayaskin_preselect"):
        del bpy.types.WindowManager.mayaskin_preselect
    for c in reversed(_classes):
        bpy.utils.unregister_class(c)
    _classes.clear()
    _running.clear()
    _hit.clear()
    _shaders.clear()
