"""Maya Time Slider + Range Slider.

Maya Classic (layout.py): the Timeline's header is hidden; the playback controls (right end of the Time Slider row) and the
Range Slider row are thin text-editor areas painted here with gpu/blf (same pattern as shelf.py), identified by
SpaceTextEditor.tab_width (PLAYBACK/RANGE/CMD, see area_kind). Clicks run through the keymap operator mayaskin.bb_click.
Other workspaces keep the Timeline header, which still shows the same widgets (_draw_timeline)."""
import blf
import bpy
import gpu
from bl_ui import space_dopesheet
from gpu_extras.batch import batch_for_shader
from .util import load_config, safe_draw

_Buttons = space_dopesheet.DOPESHEET_HT_editor_buttons
_orig = None


class MAYASKIN_OT_set_fps(bpy.types.Operator):
    bl_idname = "mayaskin.set_fps"
    bl_label = "Set Frame Rate"
    bl_options = {"UNDO"}
    fps: bpy.props.IntProperty(default=24)

    def execute(self, context):
        context.scene.render.fps = self.fps
        context.scene.render.fps_base = 1.0
        return {"FINISHED"}


class MAYASKIN_MT_fps(bpy.types.Menu):
    bl_idname = "MAYASKIN_MT_fps"
    bl_label = "Frame Rate"

    def draw(self, context):
        for f in load_config("timeslider.json")["fps"]:
            self.layout.operator("mayaskin.set_fps", text=f"{f} fps").fps = f


def _playback(layout, screen):
    row = layout.row(align=True)
    row.operator("screen.frame_jump", text="", icon="REW").end = False
    row.operator("screen.keyframe_jump", text="", icon="PREV_KEYFRAME").next = False
    row.operator("screen.frame_offset", text="", icon="FRAME_PREV").delta = -1
    if screen.is_animation_playing:
        row.operator("screen.animation_play", text="", icon="PAUSE")
    else:
        row.operator("screen.animation_play", text="", icon="PLAY_REVERSE").reverse = True
        row.operator("screen.animation_play", text="", icon="PLAY")
    row.operator("screen.frame_offset", text="", icon="FRAME_NEXT").delta = 1
    row.operator("screen.keyframe_jump", text="", icon="NEXT_KEYFRAME").next = True
    row.operator("screen.frame_jump", text="", icon="FF").end = True


def _draw_timeline(layout, context):
    scene, ts = context.scene, context.tool_settings
    # Range Slider: anim start | playback start | [range bar = preview range toggle] | playback end | anim end
    row = layout.row(align=True)
    row.prop(scene, "frame_start", text="")
    inner = scene.use_preview_range  # Maya: playback range = anim range until narrowed
    row.prop(scene, "frame_preview_start" if inner else "frame_start", text="")
    row.prop(scene, "use_preview_range", text="Range", toggle=True, icon="PREVIEW_RANGE")
    row.prop(scene, "frame_preview_end" if inner else "frame_end", text="")
    row.prop(scene, "frame_end", text="")
    layout.separator_spacer()
    # Time Slider side: current time field + playback buttons
    layout.prop(scene, "frame_current", text="")
    _playback(layout, context.screen)
    layout.separator_spacer()
    layout.menu("MAYASKIN_MT_fps", text=f"{scene.render.fps} fps")
    layout.prop(ts, "use_keyframe_insert_auto", text="", toggle=True, icon="KEY_HLT")
    layout.popover(panel="TIME_PT_playback", text="", icon="PREFERENCES")


@classmethod
def _draw_header(cls, context, layout):
    if context.space_data.mode == "TIMELINE":
        _draw_timeline(layout, context)
        layout.separator()
        cls._draw_overlay_selector(context, layout)
    else:
        _orig.__func__(cls, context, layout)


# ---- Time Slider range selection + right-click Animation Controls menu (Maya sec. 18.1) ------------
_clip = []        # copied keys: (data_path, index, [(frame offset, value, interp, ltype, rtype, (lx, ly), (rx, ry))])
_last = [None]    # previous frame, for the Playback Looping "Once" handler
_kmi = []
_handle = []
_EPS = 1e-4


def _is_timeline(context):
    sd = context.space_data
    return sd is not None and sd.type == "DOPESHEET_EDITOR" and sd.mode == "TIMELINE"


def _range(context):
    """(start, end) of the Time Slider range selection, else the current frame (Maya acts on the current time)."""
    wm = context.window_manager
    if wm.mayaskin_ts_range_on:
        a, b = wm.mayaskin_ts_range
        return min(a, b), max(a, b)
    f = context.scene.frame_current
    return f, f


def _curves(context):
    from . import channelbox
    return [(ob, fc) for ob in channelbox._objects(context) for fc in channelbox._fcurves(ob)]


def _in(kp, a, b):
    return a - _EPS <= kp.co.x <= b + _EPS


def _tag(context):
    for w in context.window_manager.windows:
        for ar in w.screen.areas:
            ar.tag_redraw()


class MAYASKIN_OT_ts_range(bpy.types.Operator):
    """Shift+drag selects a time range (red band); double-click selects the whole playback range"""
    bl_idname = "mayaskin.ts_range"
    bl_label = "Select Time Range"
    select_all: bpy.props.BoolProperty(options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return _is_timeline(context) and context.region and context.region.type == "WINDOW"

    def _frame(self, context, event):
        return round(context.region.view2d.region_to_view(event.mouse_region_x, 0)[0])

    def _set(self, context, a, b):
        wm = context.window_manager
        wm.mayaskin_ts_range = (a, b)
        wm.mayaskin_ts_range_on = a != b
        _tag(context)

    def invoke(self, context, event):
        sc = context.scene
        if self.select_all:
            a, b = ((sc.frame_preview_start, sc.frame_preview_end) if sc.use_preview_range
                    else (sc.frame_start, sc.frame_end))
            self._set(context, a, b)
            return {"FINISHED"}
        self._f0 = self._frame(context, event)
        self._set(context, self._f0, self._f0)
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        if event.type == "MOUSEMOVE":
            self._set(context, self._f0, self._frame(context, event))
        elif event.type == "LEFTMOUSE" and event.value == "RELEASE":
            return {"FINISHED"}
        elif event.type in {"ESC", "RIGHTMOUSE"}:
            self._set(context, 0, 0)
            return {"CANCELLED"}
        return {"RUNNING_MODAL"}


class MAYASKIN_OT_ts_keys(bpy.types.Operator):
    """Time Slider key operations on the range selection (or the current frame) for the selected objects"""
    bl_idname = "mayaskin.ts_keys"
    bl_label = "Time Slider Keys"
    bl_options = {"REGISTER", "UNDO"}
    action: bpy.props.EnumProperty(items=[(k, k.title(), "") for k in (
        "SET_KEY", "DELETE", "CUT", "COPY", "PASTE", "SNAP", "SELECT_ALL", "TANGENT", "SET_RANGE", "CLEAR_RANGE")])
    kind: bpy.props.StringProperty(default="AUTO")  # TANGENT: key of animeditors._TANGENTS

    def execute(self, context):
        a, b = _range(context)
        wm, sc = context.window_manager, context.scene
        act = self.action
        if act == "SET_KEY":
            return bpy.ops.mayaskin.key_selected(all=False)
        if act == "CLEAR_RANGE":
            wm.mayaskin_ts_range_on = False
            _tag(context)
            return {"FINISHED"}
        curves = _curves(context)
        if act == "SELECT_ALL":
            for _, fc in curves:
                for kp in fc.keyframe_points:
                    kp.select_control_point = kp.select_left_handle = kp.select_right_handle = True
        elif act in {"COPY", "CUT"}:
            _clip.clear()
            for _, fc in curves:
                ks = [(kp.co.x - a, kp.co.y, kp.interpolation, kp.handle_left_type, kp.handle_right_type,
                       (kp.handle_left.x - kp.co.x, kp.handle_left.y - kp.co.y),
                       (kp.handle_right.x - kp.co.x, kp.handle_right.y - kp.co.y))
                      for kp in fc.keyframe_points if _in(kp, a, b)]
                if ks:
                    _clip.append((fc.data_path, fc.array_index, ks))
            if act == "CUT":
                self._delete(curves, a, b)
        elif act == "DELETE":
            self._delete(curves, a, b)
        elif act == "PASTE":
            return self._paste(context)
        elif act == "SNAP":
            for _, fc in curves:
                for kp in fc.keyframe_points:
                    if _in(kp, a, b):
                        d = round(kp.co.x) - kp.co.x
                        kp.co.x += d
                        kp.handle_left.x += d
                        kp.handle_right.x += d
                fc.update()
        elif act == "TANGENT":
            from .animeditors import _TANGENTS
            interp, handle = _TANGENTS[self.kind]
            for _, fc in curves:
                for kp in fc.keyframe_points:
                    if _in(kp, a, b):
                        if interp:
                            kp.interpolation = interp
                        if handle:
                            kp.handle_left_type = kp.handle_right_type = handle
                        if self.kind == "FLAT":
                            kp.handle_left.y = kp.handle_right.y = kp.co.y
                fc.update()
        elif act == "SET_RANGE":  # Maya "Set Range To > Selected"
            xs = [kp.co.x for _, fc in curves for kp in fc.keyframe_points
                  if (_in(kp, a, b) if wm.mayaskin_ts_range_on else True)]
            if not xs:
                self.report({"WARNING"}, "No keys")
                return {"CANCELLED"}
            sc.use_preview_range = True
            sc.frame_preview_start, sc.frame_preview_end = round(min(xs)), round(max(xs))
        _tag(context)
        return {"FINISHED"}

    def _delete(self, curves, a, b):
        for _, fc in curves:
            for kp in reversed(list(fc.keyframe_points)):
                if _in(kp, a, b):
                    fc.keyframe_points.remove(kp)
            fc.update()

    def _paste(self, context):
        if not _clip:
            self.report({"WARNING"}, "Nothing copied")
            return {"CANCELLED"}
        from . import channelbox
        cur = context.scene.frame_current
        for ob in channelbox._objects(context):
            for path, idx, ks in _clip:
                try:
                    ob.path_resolve(path)
                except ValueError:
                    continue
                fc = next((c for c in channelbox._fcurves(ob) if c.data_path == path and c.array_index == idx), None)
                if fc is None:
                    ob.keyframe_insert(path, index=idx, frame=cur)  # creates the channel
                    fc = next(c for c in channelbox._fcurves(ob) if c.data_path == path and c.array_index == idx)
                for dt, v, interp, lt, rt, lh, rh in ks:
                    f = cur + dt
                    for kp in reversed(list(fc.keyframe_points)):
                        if abs(kp.co.x - f) < _EPS:
                            fc.keyframe_points.remove(kp)
                    kp = fc.keyframe_points.insert(f, v)
                    kp.interpolation, kp.handle_left_type, kp.handle_right_type = interp, lt, rt
                    kp.handle_left = (f + lh[0], v + lh[1])
                    kp.handle_right = (f + rh[0], v + rh[1])
                fc.update()
        _tag(context)
        return {"FINISHED"}


class MAYASKIN_OT_ts_speed(bpy.types.Operator):
    """Playback Speed: real-time (frames dropped to keep up) at the scene or a given fps, or every frame"""
    bl_idname = "mayaskin.ts_speed"
    bl_label = "Playback Speed"
    bl_options = {"UNDO"}
    sync: bpy.props.EnumProperty(items=[("NONE", "Play Every Frame", ""), ("FRAME_DROP", "Real-time", "")])
    fps: bpy.props.IntProperty(default=0)  # 0 = keep the scene fps

    def execute(self, context):
        sc = context.scene
        sc.sync_mode = self.sync
        if self.fps:
            sc.render.fps, sc.render.fps_base = self.fps, 1.0
        return {"FINISHED"}


class MAYASKIN_OT_ts_menu(bpy.types.Operator):
    """Maya Animation Controls menu (RMB in the Time Slider)"""
    bl_idname = "mayaskin.ts_menu"
    bl_label = "Time Slider Menu"

    @classmethod
    def poll(cls, context):
        return _is_timeline(context) and context.region and context.region.type == "WINDOW"

    def invoke(self, context, event):
        return bpy.ops.wm.call_menu(name="MAYASKIN_MT_timeslider")


class MAYASKIN_MT_ts_tangents(bpy.types.Menu):
    bl_label = "Tangents"

    def draw(self, context):
        for k in ("AUTO", "SPLINE", "CLAMPED", "LINEAR", "FLAT", "STEP", "PLATEAU"):
            op = self.layout.operator("mayaskin.ts_keys", text=k.title())
            op.action, op.kind = "TANGENT", k


class MAYASKIN_MT_ts_range(bpy.types.Menu):
    bl_label = "Set Range To"

    def draw(self, context):
        l = self.layout
        l.operator("mayaskin.ts_keys", text="Selected").action = "SET_RANGE"
        l.prop(context.scene, "use_preview_range", text="Playback Range (preview) On")
        l.operator("action.view_all", text="Frame Time Range")


class MAYASKIN_MT_ts_loop(bpy.types.Menu):
    bl_label = "Playback Looping"

    def draw(self, context):
        self.layout.prop(context.window_manager, "mayaskin_ts_loop", expand=True)


class MAYASKIN_MT_ts_speed(bpy.types.Menu):
    bl_label = "Playback Speed"

    def draw(self, context):
        l = self.layout
        l.operator("mayaskin.ts_speed", text="Play Every Frame").sync = "NONE"
        l.operator("mayaskin.ts_speed", text="Real-time (scene fps)").sync = "FRAME_DROP"
        for f in (24, 30, 60):
            op = l.operator("mayaskin.ts_speed", text=f"Real-time [{f} fps]")
            op.sync, op.fps = "FRAME_DROP", f
        l.label(text=f"Current: {context.scene.sync_mode.replace('_', ' ').title()}")


class MAYASKIN_MT_timeslider(bpy.types.Menu):
    bl_label = "Time Slider"

    def draw(self, context):
        l = self.layout
        l.operator_context = "EXEC_DEFAULT"
        l.operator("mayaskin.ts_keys", text="Set Key").action = "SET_KEY"
        l.operator("mayaskin.ts_keys", text="Delete").action = "DELETE"
        l.separator()
        l.operator("mayaskin.ts_keys", text="Cut").action = "CUT"
        l.operator("mayaskin.ts_keys", text="Copy").action = "COPY"
        l.operator("mayaskin.ts_keys", text="Paste").action = "PASTE"
        l.operator("mayaskin.ts_keys", text="Snap").action = "SNAP"
        l.operator("mayaskin.ts_keys", text="Select All Keys").action = "SELECT_ALL"
        l.operator("mayaskin.ts_keys", text="Clear Range Selection").action = "CLEAR_RANGE"
        l.separator()
        l.menu("MAYASKIN_MT_ts_tangents", text="Tangents")
        l.menu("MAYASKIN_MT_ts_range", text="Set Range To")
        l.separator()
        l.menu("MAYASKIN_MT_ts_speed", text="Playback Speed")
        l.menu("MAYASKIN_MT_ts_loop", text="Playback Looping")
        l.separator()
        l.operator_context = "INVOKE_DEFAULT"
        l.operator("mayaskin.playblast", text="Playblast...")


@safe_draw
def _draw_range():
    ctx = bpy.context
    if not _is_timeline(ctx):
        return
    wm, rg = ctx.window_manager, ctx.region
    if not wm.mayaskin_ts_range_on:
        return
    a, b = sorted(wm.mayaskin_ts_range)
    x0 = rg.view2d.view_to_region(a, 0, clip=False)[0]
    x1 = rg.view2d.view_to_region(b + 1, 0, clip=False)[0]  # the band covers whole frames, like Maya
    sh = gpu.shader.from_builtin("UNIFORM_COLOR")
    from gpu_extras.batch import batch_for_shader
    bt = batch_for_shader(sh, "TRI_FAN", {"pos": ((x0, 0), (x1, 0), (x1, rg.height), (x0, rg.height))})
    gpu.state.blend_set("ALPHA")
    sh.bind()
    sh.uniform_float("color", (0.88, 0.2, 0.18, 0.35))
    bt.draw(sh)
    gpu.state.blend_set("NONE")


@bpy.app.handlers.persistent
def _loop_once(scene, *_):
    """Playback Looping 'Once': stop when playback wraps around instead of looping (Blender only loops)."""
    prev, _last[0] = _last[0], scene.frame_current
    wm = bpy.context.window_manager
    if wm.mayaskin_ts_loop != "ONCE" or prev is None or not bpy.context.screen or not bpy.context.screen.is_animation_playing:
        return
    s, e = ((scene.frame_preview_start, scene.frame_preview_end) if scene.use_preview_range
            else (scene.frame_start, scene.frame_end))
    f = scene.frame_current
    if (f == s and prev > f) or (f == e and prev < f):  # wrapped (or arrived) at an end
        bpy.ops.screen.animation_cancel(restore_frame=False)


# ---- painted rows: playback controls (Time Slider row, right end) + Range Slider ---------------------------
PLAYBACK, RANGE, CMD = 5, 6, 7  # SpaceTextEditor.tab_width (range 2..8) is the marker that identifies the painted areas
_KIND = {PLAYBACK: "playback", RANGE: "range", CMD: "cmd"}
ROW_PT, TL_PT, PLAY_W_PT = 26, 56, 292  # Range Slider / Command Line height, Time Slider ruler height, playback-controls width (pt = ui_scale px)
C_BG, C_FIELD, C_LINE, C_BTN = (0.27, 0.27, 0.27, 1), (0.17, 0.17, 0.17, 1), (0.11, 0.11, 0.11, 1), (0.33, 0.33, 0.33, 1)
C_TRACK, C_INNER, C_GRIP, C_TEXT, C_DIM = (0.2, 0.2, 0.2, 1), (0.5, 0.5, 0.5, 1), (0.28, 0.28, 0.28, 1), (0.92, 0.92, 0.92, 1), (0.55, 0.55, 0.55, 1)
C_RED = (0.9, 0.22, 0.2, 1)
_PLAY = [("|<<", "start"), ("<<", "prevkey"), ("<|", "prevframe"), ("<", "playrev"), (">", "play"),
         ("|>", "nextframe"), (">>", "nextkey"), (">>|", "end")]  # glyph string (| bar, < > triangle, ! pause) -> action
_LABEL = {"frame": "Current Frame", "as": "Animation Start", "ps": "Playback Start", "pe": "Playback End", "ae": "Animation End"}
_HIT = {}  # area pointer -> [(x0, y0, x1, y1, kind, payload)]
_bb = {"kmi": [], "handle": None, "sig": None, "prev": None}


def area_kind(area):
    """'playback' | 'range' | 'cmd' for the Maya bottom-row areas (text editors without a text, marked by tab_width), else None."""
    if area is None or area.type != 'TEXT_EDITOR':
        return None
    sp = area.spaces.active
    return _KIND.get(sp.tab_width) if sp.text is None else None


def parse_frame(s):
    """Typed field text -> int frame (decimals round), or None."""
    try:
        return int(round(float(s.strip())))
    except ValueError:
        return None


def range_drag(mode, s, e, d, lo, hi):
    """Range-bar drag by d frames: 'L' moves the start, 'R' the end, 'M' slides both; result stays inside [lo, hi] with s <= e."""
    if mode == 'L':
        s = min(max(s + d, lo), e)
    elif mode == 'R':
        e = max(min(e + d, hi), s)
    elif mode == 'M':
        d = max(lo - s, min(hi - e, d))
        s, e = s + d, e + d
    return s, e


def playback_range(sc):
    """Maya playback range = Blender preview range when it is on, else the animation range."""
    return (sc.frame_preview_start, sc.frame_preview_end) if sc.use_preview_range else (sc.frame_start, sc.frame_end)


def set_playback_range(sc, s, e):
    lo, hi = sc.frame_start, sc.frame_end
    s = max(lo, min(s, hi))
    e = max(s, min(e, hi))
    sc.use_preview_range = True
    sc.frame_preview_start = s  # start first: Blender pushes the end up when start passes it
    sc.frame_preview_end = e


def get_field(sc, which):
    return {"frame": sc.frame_current, "as": sc.frame_start, "ae": sc.frame_end,
            "ps": playback_range(sc)[0], "pe": playback_range(sc)[1]}[which]


def set_field(sc, which, v):
    if which == "frame":
        sc.frame_current = v
    elif which in ("as", "ae"):
        pb = sc.use_preview_range and playback_range(sc)
        setattr(sc, "frame_start" if which == "as" else "frame_end", v)
        if pb:
            set_playback_range(sc, *pb)  # playback range stays inside the animation range
    else:
        s, e = playback_range(sc)
        set_playback_range(sc, v if which == "ps" else s, v if which == "pe" else e)


def toggle_full_range(sc):
    """Maya: double-click on the range bar switches between the full range and the previous playback range."""
    if sc.use_preview_range:
        _bb["prev"] = playback_range(sc)
        sc.use_preview_range = False
    else:
        set_playback_range(sc, *(_bb["prev"] or (sc.frame_start, sc.frame_end)))


def _rect(*a):
    from .shelf import _rect as r
    r(*a)


def _text(s, x, y, size, col):
    from .shelf import _text as t
    t(s, x, y, size, col)


def _tris(pts, col):
    sh = gpu.shader.from_builtin('UNIFORM_COLOR')
    sh.uniform_float("color", col)
    batch_for_shader(sh, 'TRIS', {"pos": pts}).draw(sh)


def _glyph(spec, cx, cy, h, col):
    th, tw, bw = 0.38 * h, 0.3 * h, 0.1 * h
    wid = {'|': bw, '!': bw * 3}
    x = cx - (sum(wid.get(c, tw) for c in spec) + 0.04 * h * (len(spec) - 1)) / 2
    for c in spec:
        if c in "|!":
            for k in range(1 if c == '|' else 2):
                _rect(x + 2 * bw * k, cy - th / 2, x + 2 * bw * k + bw, cy + th / 2, col)
        else:
            _tris([(x, cy - th / 2), (x + tw, cy), (x, cy + th / 2)] if c == '>' else
                  [(x + tw, cy - th / 2), (x, cy), (x + tw, cy + th / 2)], col)
        x += wid.get(c, tw) + 0.04 * h


def _label(s, x0, y0, x1, y1, u, col=C_TEXT, left=False):
    blf.size(0, 11 * u)
    w, h = blf.dimensions(0, s)[0], blf.dimensions(0, "Ag")[1]
    _text(s, x0 + 5 * u if left else x0 + (x1 - x0 - w) / 2, y0 + (y1 - y0 - h) / 2, 11 * u, col)


def _box(x0, y0, x1, y1, col, u):
    _rect(x0, y0, x1, y1, C_LINE)
    _rect(x0 + 1, y0 + 1, x1 - 1, y1 - 1, col)


def _layer_name(sc):
    L = getattr(sc, "mayaskin_animlayers", ())
    act = getattr(sc, "mayaskin_animlayer_active", -1)
    return L[act].name if 0 <= act < len(L) else ("BaseAnimation" if len(L) else "No Anim Layer")


def _paint_playback(W, H, u, sc, playing):
    hits = []
    bh = 20 * u
    y0 = (H - bh) / 2
    y1 = y0 + bh
    x = 6 * u
    _box(x, y0, x + 56 * u, y1, C_FIELD, u)
    _label(str(sc.frame_current), x, y0, x + 56 * u, y1, u)
    hits.append((x, y0, x + 56 * u, y1, "field", "frame"))
    x += 64 * u
    cw = 26 * u
    for spec, act in _PLAY:
        if act == "play" and playing:
            spec = "!"
        _rect(x + u, y0, x + cw - u, y1, C_INNER if (act == "play" and playing) else C_BTN)
        _glyph(spec, x + cw / 2, (y0 + y1) / 2, bh, C_TEXT)
        hits.append((x, y0, x + cw, y1, "btn", act))
        x += cw
    return hits


def _paint_range(W, H, u, sc, ts):
    hits = []
    bh = 20 * u
    y0 = (H - bh) / 2
    y1 = y0 + bh
    g, fw = 4 * u, 52 * u
    x = g
    for which in ("as", "ps"):
        _box(x, y0, x + fw, y1, C_FIELD, u)
        _label(str(get_field(sc, which)), x, y0, x + fw, y1, u)
        hits.append((x, y0, x + fw, y1, "field", which))
        x += fw + g
    bx0 = x
    # right end, built from the right edge: Animation Prefs, Auto Key, Anim Layer, Character, fps, then the two end fields
    xr = W - g
    xr -= 26 * u
    hits.append((xr, y0, xr + 26 * u, y1, "prefs", None))
    _rect(xr, y0, xr + 26 * u, y1, C_BTN)
    from .shelf import _icon
    if not _icon("PREFERENCES", xr + 5 * u, y0 + 2 * u, 16 * u, 0.9):
        _label("...", xr, y0, xr + 26 * u, y1, u)
    xr -= 26 * u + g
    on = ts.use_keyframe_insert_auto
    _rect(xr, y0, xr + 26 * u, y1, C_BTN)
    kx, ky, r = xr + 8 * u, (y0 + y1) / 2, 4 * u  # key glyph: ring + shaft + two teeth
    col = C_RED if on else C_DIM
    _rect(kx - r, ky - r, kx + r, ky + r, col)
    _rect(kx - r + 2 * u, ky - r + 2 * u, kx + r - 2 * u, ky + r - 2 * u, C_BTN)
    _rect(kx + r, ky - u, kx + r + 9 * u, ky + u, col)
    _rect(kx + r + 6 * u, ky - 4 * u, kx + r + 8 * u, ky - u, col)
    hits.append((xr, y0, xr + 26 * u, y1, "toggle", "autokey"))
    for w, text, kind, payload in ((124, _layer_name(sc), "menu", "MAYASKIN_MT_ts_layers"), (104, "No Character", None, None),
                                   (64, f"{sc.render.fps} fps", "menu", "MAYASKIN_MT_fps")):
        xr -= w * u + g
        _box(xr, y0, xr + w * u, y1, C_BTN if kind else C_BG, u)
        _label(text, xr, y0, xr + w * u, y1, u, C_TEXT if kind else C_DIM, left=True)
        if kind:
            _tris([(xr + w * u - 14 * u, ky + 2 * u), (xr + w * u - 6 * u, ky + 2 * u), (xr + w * u - 10 * u, ky - 3 * u)], C_TEXT)
            hits.append((xr, y0, xr + w * u, y1, kind, payload))
    xr -= fw + g
    _box(xr, y0, xr + fw, y1, C_FIELD, u)
    _label(str(get_field(sc, "ae")), xr, y0, xr + fw, y1, u)
    hits.append((xr, y0, xr + fw, y1, "field", "ae"))
    xr -= fw + g
    _box(xr, y0, xr + fw, y1, C_FIELD, u)
    _label(str(get_field(sc, "pe")), xr, y0, xr + fw, y1, u)
    hits.append((xr, y0, xr + fw, y1, "field", "pe"))
    bx1 = xr - g
    if bx1 - bx0 > 20 * u:  # range bar: track = animation range, lighter inner bar = playback range
        lo, hi = sc.frame_start, sc.frame_end
        s, e = playback_range(sc)
        span = max(hi - lo, 1)
        px = lambda f: bx0 + (f - lo) / span * (bx1 - bx0)
        ty0, ty1 = y0 + 2 * u, y1 - 2 * u
        _box(bx0, ty0, bx1, ty1, C_TRACK, u)
        x0, x1 = px(s), max(px(e), px(s) + 16 * u)
        hw = 8 * u
        _rect(x0, ty0 + u, min(x1, bx1), ty1 - u, C_INNER)
        for gx in (x0, x1 - hw):
            _rect(gx, ty0 + u, gx + hw, ty1 - u, C_GRIP)
            _rect(gx + 3 * u, ty0 + 4 * u, gx + 4 * u, ty1 - 4 * u, C_INNER)
            _rect(gx + hw - 4 * u, ty0 + 4 * u, gx + hw - 3 * u, ty1 - 4 * u, C_INNER)
        blf.size(0, 10 * u)
        ws, we = blf.dimensions(0, str(s))[0], blf.dimensions(0, str(e))[0]
        if x1 - x0 > 2 * hw + ws + we + 12 * u:
            _label(str(s), x0 + hw + 2 * u, ty0, x0 + hw + 2 * u + ws, ty1, u, C_TEXT)
            _label(str(e), x1 - hw - 2 * u - we, ty0, x1 - hw - 2 * u, ty1, u, C_TEXT)
        hits += [(x0, ty0, x0 + hw, ty1, "bar", ("L", bx0, bx1)), (x1 - hw, ty0, x1, ty1, "bar", ("R", bx0, bx1)),
                 (x0, ty0, x1, ty1, "bar", ("M", bx0, bx1)), (bx0, ty0, bx1, ty1, "bar", ("A", bx0, bx1))]
    return hits


@safe_draw
def _draw_bb():
    ctx = bpy.context
    area, region = ctx.area, ctx.region
    kind = area_kind(area)
    if region is None or kind not in ("playback", "range"):
        return
    u = ctx.preferences.system.ui_scale
    W, H = region.width, region.height
    gpu.state.blend_set('ALPHA')
    _rect(0, 0, W, H, C_BG)
    _rect(0, H - 1, W, H, C_LINE)
    sc = ctx.scene
    hits = (_paint_playback(W, H, u, sc, ctx.screen.is_animation_playing) if kind == "playback"
            else _paint_range(W, H, u, sc, ctx.tool_settings))
    gpu.state.blend_set('NONE')
    _HIT[area.as_pointer()] = hits


def _hit_at(area, mx, my):
    for r in _HIT.get(area.as_pointer(), ()):
        if r[0] <= mx < r[2] and r[1] <= my < r[3]:
            return r
    return None


def tag_bb():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if area_kind(a) in ("playback", "range"):
                a.tag_redraw()


def _do(action, context):
    s = bpy.ops.screen
    if action == "start":
        s.frame_jump(end=False)
    elif action == "end":
        s.frame_jump(end=True)
    elif action in ("prevkey", "nextkey"):
        s.keyframe_jump(next=action == "nextkey")
    elif action in ("prevframe", "nextframe"):
        s.frame_offset(delta=1 if action == "nextframe" else -1)
    else:
        s.animation_play(reverse=action == "playrev")


class MAYASKIN_OT_bb_click(bpy.types.Operator):
    """Click / drag on the Time Slider playback controls or the Range Slider"""
    bl_idname = "mayaskin.bb_click"
    bl_label = "Time Slider Click"
    dbl: bpy.props.BoolProperty(options={'SKIP_SAVE', 'HIDDEN'})

    @classmethod
    def poll(cls, context):
        return area_kind(context.area) in ("playback", "range")

    def invoke(self, context, event):
        hit = _hit_at(context.area, event.mouse_region_x, event.mouse_region_y)
        if hit is None:
            return {'PASS_THROUGH'}
        kind, payload = hit[4], hit[5]
        sc = context.scene
        if kind == "btn":
            _do(payload, context)
        elif kind == "menu":
            bpy.ops.wm.call_menu(name=payload)
        elif kind == "toggle":
            context.tool_settings.use_keyframe_insert_auto ^= True
        elif kind == "prefs":
            bpy.ops.wm.call_panel(name="MAYASKIN_PT_animprefs", keep_open=True)
        elif kind == "bar" and self.dbl:
            toggle_full_range(sc)
        elif kind in ("field", "bar") and payload[0] != "A":
            self._hit, self._x0, self._moved = hit, event.mouse_region_x, False
            self._base = get_field(sc, payload) if kind == "field" else playback_range(sc)
            context.window_manager.modal_handler_add(self)
            return {'RUNNING_MODAL'}
        context.area.tag_redraw()
        return {'FINISHED'}

    def modal(self, context, event):
        kind, payload = self._hit[4], self._hit[5]
        sc, u = context.scene, context.preferences.system.ui_scale
        if event.type == 'MOUSEMOVE':
            dx = event.mouse_region_x - self._x0
            self._moved = self._moved or abs(dx) > 3 * u
            if kind == "field":
                set_field(sc, payload, self._base + round(dx / (3 * u)))
            elif self._moved:
                mode, bx0, bx1 = payload
                d = round(dx / (bx1 - bx0) * max(sc.frame_end - sc.frame_start, 1))
                set_playback_range(sc, *range_drag(mode, *self._base, d, sc.frame_start, sc.frame_end))
            tag_bb()
        elif event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
            if kind == "field" and not self._moved:
                bpy.ops.mayaskin.bb_field('INVOKE_DEFAULT', which=payload)
            return {'FINISHED'}
        elif event.type in {'ESC', 'RIGHTMOUSE'}:
            if kind == "field":
                set_field(sc, payload, self._base)
            else:
                set_playback_range(sc, *self._base)
            tag_bb()
            return {'CANCELLED'}
        return {'RUNNING_MODAL'}


class MAYASKIN_OT_bb_field(bpy.types.Operator):
    """Type a frame number"""
    bl_idname = "mayaskin.bb_field"
    bl_label = "Set Frame"
    bl_options = {'UNDO'}
    which: bpy.props.StringProperty(options={'HIDDEN'})
    text: bpy.props.StringProperty(name="Frame")

    def invoke(self, context, event):
        self.text = str(get_field(context.scene, self.which))
        return context.window_manager.invoke_props_dialog(self, title=_LABEL.get(self.which, "Frame"), confirm_text="Set")

    def draw(self, context):
        self.layout.prop(self, "text", text="")

    def execute(self, context):
        v = parse_frame(self.text)
        if v is None:
            self.report({'WARNING'}, f"Not a frame number: {self.text!r}")
            return {'CANCELLED'}
        set_field(context.scene, self.which, v)
        tag_bb()
        return {'FINISHED'}


class MAYASKIN_MT_ts_layers(bpy.types.Menu):
    bl_label = "Anim Layer"

    def draw(self, context):
        l, sc = self.layout, context.scene
        L = getattr(sc, "mayaskin_animlayers", ())
        if not L:
            l.label(text="No Anim Layer")
        else:
            for i, name in [(-1, "BaseAnimation")] + [(i, x.name) for i, x in enumerate(L)]:
                op = l.operator("mayaskin.animlayer", text=name, depress=sc.mayaskin_animlayer_active == i)
                op.action, op.index = "SELECT", i
        l.separator()
        l.operator("mayaskin.animlayer", text="Create Empty Layer").action = "CREATE_EMPTY"


class MAYASKIN_PT_animprefs(bpy.types.Panel):
    bl_label = "Animation Preferences"
    bl_space_type = 'TEXT_EDITOR'
    bl_region_type = 'HEADER'

    def draw(self, context):
        l, sc, wm = self.layout, context.scene, context.window_manager
        l.label(text="Playback")
        l.prop(sc, "sync_mode", text="Speed")
        l.prop(wm, "mayaskin_ts_loop", text="Looping", expand=True)
        l.prop(context.screen, "use_play_top_left_3d_editor", text="Update View: Active Only")
        l.prop(context.screen, "use_play_3d_editors", text="Update View: All 3D Views")
        l.separator()
        l.prop(sc, "use_preview_range", text="Playback Range Active")
        l.prop(context.tool_settings, "use_keyframe_insert_auto", text="Auto Key")


@bpy.app.handlers.persistent
def _bb_frame(scene, *_):
    tag_bb()


def _watch():
    """Redraw the painted rows when something they show changed outside them (pause with Space, fps, ranges, Auto Key, layer)."""
    ctx = bpy.context
    sc = ctx.scene
    if sc is not None:
        sig = (sc.frame_start, sc.frame_end, sc.frame_preview_start, sc.frame_preview_end, sc.use_preview_range, sc.render.fps,
               ctx.tool_settings.use_keyframe_insert_auto, _layer_name(sc), sc.frame_current,
               tuple(w.screen.is_animation_playing for w in ctx.window_manager.windows))
        if sig != _bb["sig"]:
            _bb["sig"] = sig
            tag_bb()
    return 0.3


def configure(space):
    """Maya-like timeline defaults (frame numbers, not seconds). Call inside a temp_override."""
    space.show_seconds = load_config("timeslider.json")["show_seconds"]
    space.dopesheet.show_only_selected = True  # Maya's Time Slider shows the keys of the selection
    space.show_region_channels = False
    # Maya's keys are thin red ticks: stretch the diamonds so they read at Time Slider size
    bpy.context.preferences.themes[0].dopesheet_editor.keyframe_scale_factor = 2.0


_classes = (MAYASKIN_OT_set_fps, MAYASKIN_MT_fps, MAYASKIN_OT_ts_range, MAYASKIN_OT_ts_keys, MAYASKIN_OT_ts_speed,
            MAYASKIN_OT_ts_menu, MAYASKIN_MT_ts_tangents, MAYASKIN_MT_ts_range, MAYASKIN_MT_ts_loop,
            MAYASKIN_MT_ts_speed, MAYASKIN_MT_timeslider, MAYASKIN_OT_bb_click, MAYASKIN_OT_bb_field, MAYASKIN_MT_ts_layers,
            MAYASKIN_PT_animprefs)


def register():
    global _orig
    wm = bpy.types.WindowManager
    wm.mayaskin_ts_range = bpy.props.IntVectorProperty(size=2)
    wm.mayaskin_ts_range_on = bpy.props.BoolProperty()
    wm.mayaskin_ts_loop = bpy.props.EnumProperty(name="Playback Looping", default="CONTINUOUS", items=[
        ("ONCE", "Once", "Stop at the end of the range"), ("CONTINUOUS", "Continuous", "Loop")])
    for c in _classes:
        bpy.utils.register_class(c)
    bpy.app.handlers.frame_change_post.append(_loop_once)
    bpy.app.handlers.frame_change_post.append(_bb_frame)
    if not bpy.app.background:
        _bb["handle"] = bpy.types.SpaceTextEditor.draw_handler_add(_draw_bb, (), 'WINDOW', 'POST_PIXEL')
        bpy.app.timers.register(_watch, first_interval=1.0, persistent=True)
    _handle.append(bpy.types.SpaceDopeSheetEditor.draw_handler_add(_draw_range, (), "WINDOW", "POST_PIXEL"))
    kc = bpy.context.window_manager.keyconfigs.addon
    if kc:  # polls fail outside Timeline mode, so Dope Sheet keeps Blender's own bindings
        km = kc.keymaps.new("Dopesheet", space_type="DOPESHEET_EDITOR", region_type="WINDOW")
        _kmi.append((km, km.keymap_items.new("mayaskin.ts_menu", "RIGHTMOUSE", "PRESS")))
        _kmi.append((km, km.keymap_items.new("mayaskin.ts_range", "LEFTMOUSE", "PRESS", shift=True)))
        kmi = km.keymap_items.new("mayaskin.ts_range", "LEFTMOUSE", "DOUBLE_CLICK")
        kmi.properties.select_all = True
        _kmi.append((km, kmi))
        km = kc.keymaps.new("Text", space_type='TEXT_EDITOR')  # painted rows; polls fail in real text editors
        _kmi.append((km, km.keymap_items.new("mayaskin.bb_click", 'LEFTMOUSE', 'PRESS')))
        kmi = km.keymap_items.new("mayaskin.bb_click", 'LEFTMOUSE', 'DOUBLE_CLICK')
        kmi.properties.dbl = True
        _kmi.append((km, kmi))
    _orig = _Buttons.__dict__["draw_header"]
    _Buttons.draw_header = _draw_header


def unregister():
    for km, kmi in _kmi:
        km.keymap_items.remove(kmi)
    _kmi.clear()
    for h in _handle:
        bpy.types.SpaceDopeSheetEditor.draw_handler_remove(h, "WINDOW")
    _handle.clear()
    for h in (_loop_once, _bb_frame):
        if h in bpy.app.handlers.frame_change_post:
            bpy.app.handlers.frame_change_post.remove(h)
    if _bb["handle"]:
        bpy.types.SpaceTextEditor.draw_handler_remove(_bb["handle"], 'WINDOW')
        _bb["handle"] = None
    if bpy.app.timers.is_registered(_watch):
        bpy.app.timers.unregister(_watch)
    _HIT.clear()
    wm = bpy.types.WindowManager
    del wm.mayaskin_ts_range, wm.mayaskin_ts_range_on, wm.mayaskin_ts_loop
    _Buttons.draw_header = _orig
    for c in reversed(_classes):
        bpy.utils.unregister_class(c)
