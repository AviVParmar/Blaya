"""Maya menu bars for the Graph Editor, Dope Sheet, UV Editor and Hypershade (config/animmenus.json) + tangent / node-view operators."""
import math
import bpy
from bpy.props import BoolProperty, EnumProperty, IntProperty, StringProperty
from .util import load_config, safe_draw
from .menus import _cls_name
from . import panelmenus

_classes = []
_orig = {}  # menu class name -> original draw
# kind -> (interpolation, handle type)
_TANGENTS = {"AUTO": ("BEZIER", "AUTO_CLAMPED"), "SPLINE": ("BEZIER", "AUTO"), "CLAMPED": ("BEZIER", "AUTO_CLAMPED"),
             "PLATEAU": ("BEZIER", "AUTO_CLAMPED"), "LINEAR": ("LINEAR", None), "FLAT": ("BEZIER", "ALIGNED"),
             "STEP": ("CONSTANT", None), "UNIFY": (None, "ALIGNED"), "BREAK": (None, "FREE"), "VECTOR": (None, "VECTOR")}


class MAYASKIN_OT_anim_tangent(bpy.types.Operator):
    """Set selected keys' tangent type (Maya Tangents menu)"""
    bl_idname = "mayaskin.anim_tangent"
    bl_label = "Set Tangent"
    bl_options = {'REGISTER', 'UNDO'}
    kind: EnumProperty(items=[(k, k.title(), "") for k in _TANGENTS])

    def execute(self, context):
        ed = bpy.ops.action if context.area and context.area.type == 'DOPESHEET_EDITOR' else bpy.ops.graph
        interp, handle = _TANGENTS[self.kind]
        if interp:
            ed.interpolation_type(type=interp)
        if handle:
            ed.handle_type(type=handle)
        if self.kind == "FLAT" and ed is bpy.ops.graph:
            bpy.ops.graph.snap(type='HORIZONTAL')
        return {'FINISHED'}


class MAYASKIN_OT_node_view(bpy.types.Operator):
    """Maya Node Editor view modes on the selected nodes: 1 simple (collapsed), 2 connected, 3 full (with options)"""
    bl_idname = "mayaskin.node_view"
    bl_label = "Node View"
    bl_options = {'REGISTER', 'UNDO'}
    mode: EnumProperty(items=[("1", "Simple", ""), ("2", "Connected", ""), ("3", "Full", "")])

    @classmethod
    def poll(cls, context):
        return context.space_data is not None and context.space_data.type == 'NODE_EDITOR' and context.space_data.edit_tree is not None

    def execute(self, context):
        for n in context.space_data.edit_tree.nodes:
            if n.select:
                n.hide = self.mode == "1"
                if self.mode != "1":
                    n.show_options = self.mode == "3"
        return {'FINISHED'}


# ---- Visualize: motion trails (object motion paths) + lightweight ghosts ---------------------------------------
class MAYASKIN_OT_motion_trail(bpy.types.Operator):
    """Maya Motion Trail on the selected objects: Create / Update / Delete (Blender motion paths)"""
    bl_idname = "mayaskin.motion_trail"
    bl_label = "Motion Trail"
    bl_options = {'REGISTER', 'UNDO'}
    action: EnumProperty(items=[('CREATE', "Create", ""), ('UPDATE', "Update", ""), ('DELETE', "Delete", "")], options={'HIDDEN'})
    frames_around: IntProperty(name="Frames Around Current", description="Show only this many frames each side of the current frame (0 = the whole trail)",
                               default=0, min=0, max=1000)

    @classmethod
    def poll(cls, context):
        return bool(context.selected_objects)

    def execute(self, context):
        if self.action == 'DELETE':
            bpy.ops.object.paths_clear(only_selected=True)
            return {'FINISHED'}
        if self.action == 'UPDATE':
            bpy.ops.object.paths_update()
            return {'FINISHED'}
        around = self.frames_around
        bpy.ops.object.paths_calculate(display_type='CURRENT_FRAME' if around else 'RANGE', range='SCENE')
        for ob in context.selected_objects:
            mp = ob.animation_visualization.motion_path
            mp.show_keyframe_numbers = mp.show_keyframe_highlight = True
            if around:
                mp.frame_before = mp.frame_after = around
        return {'FINISHED'}


GHOST_MAX_VERTS = 50000
_ghosts = {}  # object name -> [(frame, batch, offset)]
_ghost_handle = []


def ghost_frames(cur, before, after, step, start, end):
    """Frames to ghost around `cur`: up to `before`/`after` (<= 4) multiples of `step`, clipped to [start, end]."""
    step = max(1, step)
    out = [cur + k * step for k in range(-min(before, 4), min(after, 4) + 1) if k]
    return [f for f in out if start <= f <= end]


def _ghost_batch(ob, dg):
    if bpy.app.background:  # no GPU context (tests)
        return None
    import numpy as np
    import gpu
    from gpu_extras.batch import batch_for_shader
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    try:
        nv, ne = len(me.vertices), len(me.edges)
        v = np.empty(nv * 3, np.float32)
        e = np.empty(ne * 2, np.int32)
        me.vertices.foreach_get("co", v)
        me.edges.foreach_get("vertices", e)
        v = v.reshape(-1, 3)
        m = np.array(ev.matrix_world, np.float32)
        v = v @ m[:3, :3].T + m[:3, 3]  # world space, so later parent/transform edits don't move a ghost
        return batch_for_shader(gpu.shader.from_builtin('UNIFORM_COLOR'), 'LINES', {"pos": v}, indices=e.reshape(-1, 2))
    finally:
        ev.to_mesh_clear()


@safe_draw
def _draw_ghosts():
    import gpu
    cur = bpy.context.scene.frame_current
    sh = gpu.shader.from_builtin('UNIFORM_COLOR')
    gpu.state.blend_set('ALPHA')
    gpu.state.depth_test_set('LESS_EQUAL')
    sh.bind()
    for lst in _ghosts.values():
        for f, bt in lst:
            if f == cur or bt is None:
                continue
            sh.uniform_float("color", (0.35, 0.6, 1.0, 0.45) if f < cur else (1.0, 0.55, 0.3, 0.45))  # past blue, future orange
            bt.draw(sh)
    gpu.state.blend_set('NONE')
    gpu.state.depth_test_set('NONE')


def _redraw_3d():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == 'VIEW_3D':
                a.tag_redraw()


class MAYASKIN_OT_ghost(bpy.types.Operator):
    """Maya Ghost / Unghost on the selected meshes: wireframe copies at nearby frames (no Grease Pencil needed)"""
    bl_idname = "mayaskin.ghost"
    bl_label = "Ghost"
    bl_options = {'REGISTER'}
    action: EnumProperty(items=[('GHOST', "Ghost", ""), ('UNGHOST', "Unghost", ""), ('UNGHOST_ALL', "Unghost All", "")], options={'HIDDEN'})
    before: IntProperty(name="Ghosts Before", default=3, min=0, max=4)
    after: IntProperty(name="Ghosts After", default=3, min=0, max=4)
    step: IntProperty(name="Frame Step", default=5, min=1, max=100)

    def execute(self, context):
        a = self.action
        sel = [o for o in context.selected_objects if o.type == 'MESH']
        if a == 'UNGHOST_ALL':
            _ghosts.clear()
        elif a == 'UNGHOST':
            for o in sel:
                _ghosts.pop(o.name, None)
        else:
            if not sel:
                self.report({'WARNING'}, "Select a mesh to ghost")
                return {'CANCELLED'}
            scn = context.scene
            cur = scn.frame_current
            frames = ghost_frames(cur, self.before, self.after, self.step, scn.frame_start, scn.frame_end)
            if any(len(o.data.vertices) > GHOST_MAX_VERTS for o in sel):
                self.report({'WARNING'}, "Mesh too heavy to ghost (> %d vertices)" % GHOST_MAX_VERTS)
                sel = [o for o in sel if len(o.data.vertices) <= GHOST_MAX_VERTS]
            for o in sel:  # re-ghosting replaces the old set
                _ghosts[o.name] = []
            try:
                for f in frames:  # evaluate each ghost frame once; the cache is rebuilt only by running Ghost again
                    scn.frame_set(f)
                    dg = context.evaluated_depsgraph_get()
                    for o in sel:
                        _ghosts[o.name].append((f, _ghost_batch(o, dg)))
            finally:
                scn.frame_set(cur)
        if _ghosts and not _ghost_handle:
            _ghost_handle.append(bpy.types.SpaceView3D.draw_handler_add(_draw_ghosts, (), 'WINDOW', 'POST_VIEW'))
        elif not _ghosts and _ghost_handle:
            bpy.types.SpaceView3D.draw_handler_remove(_ghost_handle.pop(), 'WINDOW')
        _redraw_3d()
        return {'FINISHED'}


# ---- Graph Editor: buffer curves + isolate curve display ---------------------------------------------------------
_buffer = {}  # (object name, data_path, index) -> [(co, handle_left, handle_right, interpolation, left type, right type)]
_buf_handle = []
_isolated = {}  # (object name, data_path, index) -> fcurve.hide before Isolate


def _graph_curves(context):
    """[(key, fcurve)] of every object's active-action curve (what the Graph Editor lists)."""
    from .channelbox import _fcurves
    return [((ob.name, fc.data_path, fc.array_index), fc) for ob in context.scene.objects for fc in _fcurves(ob)]


def _pts(fc):
    return [(tuple(k.co), tuple(k.handle_left), tuple(k.handle_right), k.interpolation, k.handle_left_type, k.handle_right_type)
            for k in fc.keyframe_points]


def _set_pts(fc, pts):
    kps = fc.keyframe_points
    kps.clear()
    kps.add(len(pts))
    for k, (co, hl, hr, interp, tl, tr) in zip(kps, pts):
        k.co = co
        k.interpolation = interp
        k.handle_left_type, k.handle_right_type = tl, tr
        k.handle_left, k.handle_right = hl, hr
    fc.update()


def buffer_polyline(pts, steps=16):
    """Sample a stored curve (list from _pts) into (x, y) points: Bezier segments sampled, other interpolations straight/stepped."""
    out = []
    for a, b in zip(pts, pts[1:]):
        (p0, p1, p2, p3), interp = (a[0], a[2], b[1], b[0]), a[3]
        if interp == 'BEZIER':
            for i in range(steps):
                t = i / steps
                u = 1 - t
                out.append(tuple(u ** 3 * p0[j] + 3 * u * u * t * p1[j] + 3 * u * t * t * p2[j] + t ** 3 * p3[j] for j in (0, 1)))
        elif interp == 'CONSTANT':
            out += [p0, (p3[0], p0[1])]
        else:  # ponytail: easing / back / bounce etc. drawn as linear
            out.append(p0)
    if pts:
        out.append(pts[-1][0])
    return out


@safe_draw
def _draw_buffer():
    import gpu
    from gpu_extras.batch import batch_for_shader
    ctx = bpy.context
    sd = ctx.space_data
    if not (ctx.window_manager.mayaskin_show_buffer and sd and sd.type == 'GRAPH_EDITOR') or sd.use_normalization:
        return  # ponytail: not drawn in Normalized view (would need per-curve scale)
    deg = ctx.scene.unit_settings.system_rotation == 'DEGREES'
    sh = gpu.shader.from_builtin('UNIFORM_COLOR')
    sh.bind()
    sh.uniform_float("color", (0.75, 0.75, 0.75, 1.0))
    gpu.state.blend_set('ALPHA')
    gpu.state.line_width_set(2.0)
    for (on, path, _), pts in _buffer.items():
        if on not in ctx.scene.objects:
            continue
        line = buffer_polyline(pts)
        if deg and "rotation" in path and "quaternion" not in path:
            line = [(x, math.degrees(y)) for x, y in line]
        if len(line) > 1:
            batch_for_shader(sh, 'LINE_STRIP', {"pos": line}).draw(sh)
    gpu.state.line_width_set(1.0)
    gpu.state.blend_set('NONE')


def _redraw_graph(context):
    for a in context.screen.areas if context.screen else ():
        if a.type == 'GRAPH_EDITOR':
            a.tag_redraw()


class MAYASKIN_OT_anim_buffer(bpy.types.Operator):
    """Maya Buffer Curve Snapshot / Swap Buffer Curve on the selected Graph Editor curves"""
    bl_idname = "mayaskin.anim_buffer"
    bl_label = "Buffer Curve"
    bl_options = {'REGISTER', 'UNDO'}
    action: EnumProperty(items=[('SNAPSHOT', "Buffer Curve Snapshot", "Store the selected curves' current shape as a grey buffer curve"),
                                ('SWAP', "Swap Buffer Curve", "Exchange the selected curves with their buffer curves"),
                                ('CLEAR', "Clear Buffer Curves", "")], options={'HIDDEN'})

    def execute(self, context):
        sel = [(k, fc) for k, fc in _graph_curves(context) if fc.select and not fc.hide]
        if self.action == 'CLEAR':
            _buffer.clear()
        elif not sel:
            self.report({'WARNING'}, "Select curves in the Graph Editor")
            return {'CANCELLED'}
        elif self.action == 'SNAPSHOT':
            for k, fc in sel:
                _buffer[k] = _pts(fc)
        else:
            for k, fc in sel:
                if k in _buffer:
                    cur = _pts(fc)
                    _set_pts(fc, _buffer[k])
                    _buffer[k] = cur
        if _buffer and not _buf_handle:
            _buf_handle.append(bpy.types.SpaceGraphEditor.draw_handler_add(_draw_buffer, (), 'WINDOW', 'POST_VIEW'))
        elif not _buffer and _buf_handle:
            bpy.types.SpaceGraphEditor.draw_handler_remove(_buf_handle.pop(), 'WINDOW')
        _redraw_graph(context)
        return {'FINISHED'}


class MAYASKIN_OT_anim_isolate(bpy.types.Operator):
    """Maya Isolate Curve Display: show only the selected curves (run again to restore)"""
    bl_idname = "mayaskin.anim_isolate"
    bl_label = "Isolate Curve Display"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        curves = _graph_curves(context)
        if _isolated:
            for k, fc in curves:
                if k in _isolated:
                    fc.hide = _isolated[k]
            _isolated.clear()
        elif any(fc.select for _, fc in curves):
            for k, fc in curves:
                if not fc.select:
                    _isolated[k] = fc.hide
                    fc.hide = True
        else:
            self.report({'WARNING'}, "Select curves to isolate")
            return {'CANCELLED'}
        _redraw_graph(context)
        return {'FINISHED'}


# ---- Graph Editor: key stats fields, MMB move, Insert Keys tool, breakdowns, toolbar ----------------------------
def stat_value(text, cur):
    """New value for a stats field entry: "12.5" absolute, "+=5" / "-=5" / "*=2" / "/=2" relative to `cur`; None if unparsable."""
    t = text.strip().replace(" ", "")
    try:
        if t[:2] in ("+=", "-=", "*=", "/="):
            v = float(t[2:])
            return {"+": cur + v, "-": cur - v, "*": cur * v, "/": cur / v if v else cur}[t[0]]
        return float(t)
    except (ValueError, IndexError):
        return None


def _sel_keys(context):
    """[(fcurve, keyframe)] selected in the visible Graph Editor curves."""
    sd = context.space_data
    only = sd.dopesheet.show_only_selected if sd and sd.type == 'GRAPH_EDITOR' else False
    out = []
    for ob in context.scene.objects:
        if only and not ob.select_get():
            continue
        from .channelbox import _fcurves
        out += [(fc, k) for fc in _fcurves(ob) if not fc.hide for k in fc.keyframe_points if k.select_control_point]
    return out


def _unit(fc, axis):
    """Display scale for a stats field: Euler rotation values in degrees, like Maya."""
    return math.degrees(1) if axis == 1 and fc.data_path.endswith("rotation_euler") else 1.0


def _stat_get(axis):
    def get(self):
        vals = {round(k.co[axis] * _unit(fc, axis), 4) for fc, k in _sel_keys(bpy.context)}
        return ("%.4f" % vals.pop()).rstrip("0").rstrip(".") if len(vals) == 1 else ""
    return get


def _stat_set(axis):
    def set_(self, text):
        touched = set()
        for fc, k in _sel_keys(bpy.context):
            u = _unit(fc, axis)
            new = stat_value(text, k.co[axis] * u)
            if new is None:
                return
            new /= u
            d = new - k.co[axis]
            k.co[axis] = new  # handles move with the key
            k.handle_left[axis] += d
            k.handle_right[axis] += d
            touched.add(fc)
        for fc in touched:
            fc.update()
        _redraw_graph(bpy.context)
    return set_


class MAYASKIN_OT_anim_keytype(bpy.types.Operator):
    """Convert the selected keys to breakdowns / normal keys (Maya Keys > Convert to Breakdown)"""
    bl_idname = "mayaskin.anim_keytype"
    bl_label = "Key Type"
    bl_options = {'REGISTER', 'UNDO'}
    type: EnumProperty(items=[('KEYFRAME', "Key", ""), ('BREAKDOWN', "Breakdown", "")])

    def execute(self, context):
        keys = _sel_keys(context)
        for _, k in keys:
            k.type = self.type
        return {'FINISHED'} if keys else {'CANCELLED'}


class MAYASKIN_OT_anim_mmb_move(bpy.types.Operator):
    """Maya MMB drag: move the selected keys (Shift: constrain to time or value by the initial drag direction)"""
    bl_idname = "mayaskin.anim_mmb_move"
    bl_label = "Move Keys (MMB)"
    constrain: BoolProperty(default=False, options={'HIDDEN'})

    @classmethod
    def poll(cls, context):
        return context.space_data is not None and context.space_data.type == 'GRAPH_EDITOR' and bool(_sel_keys(context))

    def invoke(self, context, event):
        dx, dy = event.mouse_x - event.mouse_prev_press_x, event.mouse_y - event.mouse_prev_press_y
        kw = {"constraint_axis": (abs(dx) >= abs(dy), abs(dx) < abs(dy), False)} if self.constrain else {}
        bpy.ops.transform.transform('INVOKE_DEFAULT', mode='TRANSLATION', release_confirm=True, **kw)
        return {'FINISHED'}


class MAYASKIN_OT_anim_insert_tool(bpy.types.Operator):
    """Maya Insert Keys Tool: LMB inserts a key on the selected curves at the clicked frame, keeping the curve shape (Enter/Esc/RMB ends)"""
    bl_idname = "mayaskin.anim_insert_tool"
    bl_label = "Insert Keys Tool"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.space_data is not None and context.space_data.type == 'GRAPH_EDITOR'

    def invoke(self, context, event):
        context.window_manager.modal_handler_add(self)
        context.window.cursor_modal_set('CROSSHAIR')
        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        if event.type in {'ESC', 'RIGHTMOUSE', 'RET', 'NUMPAD_ENTER'}:
            context.window.cursor_modal_restore()
            return {'FINISHED'}
        if event.type == 'LEFTMOUSE' and event.value == 'PRESS':
            reg = context.region
            if reg and reg.type == 'WINDOW':
                insert_keys(context, round(reg.view2d.region_to_view(event.mouse_region_x, event.mouse_region_y)[0]))
            return {'RUNNING_MODAL'}
        return {'PASS_THROUGH'}


def insert_keys(context, frame):
    """Insert a key at `frame` on each selected visible curve, at the curve's current value (shape kept). Returns count."""
    from .channelbox import _fcurves
    n = 0
    for ob in context.scene.objects:
        for fc in _fcurves(ob):
            if fc.select and not fc.hide and not fc.lock:
                fc.keyframe_points.insert(frame, fc.evaluate(frame))
                fc.update()
                n += 1
    return n


_TOOLBAR = [("mayaskin.anim_insert_tool", {}, 'KEY_HLT'),
            None,
            ("mayaskin.anim_tangent", {"kind": "AUTO"}, 'IPO_BEZIER'), ("mayaskin.anim_tangent", {"kind": "SPLINE"}, 'HANDLE_AUTO'),
            ("mayaskin.anim_tangent", {"kind": "CLAMPED"}, 'HANDLE_AUTOCLAMPED'), ("mayaskin.anim_tangent", {"kind": "LINEAR"}, 'IPO_LINEAR'),
            ("mayaskin.anim_tangent", {"kind": "FLAT"}, 'HANDLE_ALIGNED'), ("mayaskin.anim_tangent", {"kind": "STEP"}, 'IPO_CONSTANT'),
            ("mayaskin.anim_tangent", {"kind": "PLATEAU"}, 'IPO_EASE_IN_OUT'),
            None,
            ("mayaskin.anim_tangent", {"kind": "UNIFY"}, 'LINKED'), ("mayaskin.anim_tangent", {"kind": "BREAK"}, 'UNLINKED'),
            None,
            ("mayaskin.anim_buffer", {"action": "SNAPSHOT"}, 'DUPLICATE'), ("mayaskin.anim_buffer", {"action": "SWAP"}, 'ARROW_LEFTRIGHT'),
            None,
            ("graph.view_all", {}, 'VIEWZOOM'), ("graph.view_selected", {}, 'ZOOM_SELECTED')]


def _draw_toolbar(layout, context):
    """Maya Graph Editor toolbar: key stats fields, tool / tangent / buffer / frame buttons (Blender's own header already has the Normalize toggle)."""
    wm = context.window_manager
    r = layout.row(align=True)
    r.ui_units_x = 11
    r.prop(wm, "mayaskin_ge_frame", text="")
    r.prop(wm, "mayaskin_ge_value", text="")
    r = layout.row(align=True)
    for it in _TOOLBAR:
        if it is None:
            r = layout.row(align=True)
            continue
        op, props, icon = it
        o = r.operator(op, text="", icon=icon)
        for k, v in props.items():
            setattr(o, k, v)


def _hook(cls_name, key, ok, extra=None):
    """Replace editor-menus class `cls_name` header menus with cfg[key] when ok(space_data), else Blender's own."""
    cfg = load_config("animmenus.json")[key]
    for name, items in cfg.items():
        panelmenus._make_menu(["anim", key, name], name, items, _classes)

    def draw(self, context):
        if not ok(context.space_data):  # drivers/timeline/grease pencil/masks/geometry nodes etc. keep Blender's menus
            return _orig[cls_name](self, context)
        for name in cfg:
            self.layout.menu(_cls_name("anim", key, name), text=name)
        if extra:
            extra(self.layout, context)
    _orig[cls_name] = getattr(bpy.types, cls_name).draw
    getattr(bpy.types, cls_name).draw = draw


def register():
    bpy.utils.register_class(MAYASKIN_OT_anim_tangent)
    bpy.utils.register_class(MAYASKIN_OT_node_view)
    bpy.utils.register_class(MAYASKIN_OT_motion_trail)
    bpy.utils.register_class(MAYASKIN_OT_ghost)
    bpy.utils.register_class(MAYASKIN_OT_anim_buffer)
    bpy.utils.register_class(MAYASKIN_OT_anim_isolate)
    for c in (MAYASKIN_OT_anim_keytype, MAYASKIN_OT_anim_mmb_move, MAYASKIN_OT_anim_insert_tool):
        bpy.utils.register_class(c)
    bpy.types.WindowManager.mayaskin_show_buffer = BoolProperty(name="Show Buffer Curves", default=True)
    for n, ax, d in (("frame", 0, "Selected key frame (blank when keys differ). Type a value, or +=5 / -=5 / *=2 / /=2"),
                     ("value", 1, "Selected key value (blank when keys differ). Type a value, or +=5 / -=5 / *=2 / /=2")):
        setattr(bpy.types.WindowManager, "mayaskin_ge_" + n,
                StringProperty(name="Key " + n.title(), description=d, get=_stat_get(ax), set=_stat_set(ax), options={'SKIP_SAVE'}))
    _hook("GRAPH_MT_editor_menus", "graph", lambda sd: sd.mode == 'FCURVES', _draw_toolbar)
    _hook("DOPESHEET_MT_editor_menus", "dopesheet", lambda sd: sd.mode in {'DOPESHEET', 'ACTION', 'SHAPEKEY'})
    _hook("IMAGE_MT_editor_menus", "uv", lambda sd: sd.show_uvedit)
    _hook("NODE_MT_editor_menus", "hypershade", lambda sd: sd.tree_type == 'ShaderNodeTree')
    for c in _classes:
        bpy.utils.register_class(c)


def unregister():
    for n, f in _orig.items():
        getattr(bpy.types, n).draw = f
    _orig.clear()
    for c in reversed(_classes):
        bpy.utils.unregister_class(c)
    _classes.clear()
    if _ghost_handle:
        bpy.types.SpaceView3D.draw_handler_remove(_ghost_handle.pop(), 'WINDOW')
    _ghosts.clear()
    if _buf_handle:
        bpy.types.SpaceGraphEditor.draw_handler_remove(_buf_handle.pop(), 'WINDOW')
    _buffer.clear()
    _isolated.clear()
    del bpy.types.WindowManager.mayaskin_show_buffer, bpy.types.WindowManager.mayaskin_ge_frame, bpy.types.WindowManager.mayaskin_ge_value
    for c in (MAYASKIN_OT_anim_insert_tool, MAYASKIN_OT_anim_mmb_move, MAYASKIN_OT_anim_keytype):
        bpy.utils.unregister_class(c)
    bpy.utils.unregister_class(MAYASKIN_OT_anim_isolate)
    bpy.utils.unregister_class(MAYASKIN_OT_anim_buffer)
    bpy.utils.unregister_class(MAYASKIN_OT_ghost)
    bpy.utils.unregister_class(MAYASKIN_OT_motion_trail)
    bpy.utils.unregister_class(MAYASKIN_OT_node_view)
    bpy.utils.unregister_class(MAYASKIN_OT_anim_tangent)
