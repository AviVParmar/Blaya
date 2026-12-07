"""Maya Time Slider + Range Slider controls in the Timeline header (single row; Blender headers cannot stack two)."""
import bpy
import gpu
from bl_ui import space_dopesheet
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


def configure(space):
    """Maya-like timeline defaults (frame numbers, not seconds). Call inside a temp_override."""
    space.show_seconds = load_config("timeslider.json")["show_seconds"]
    space.dopesheet.show_only_selected = True  # Maya's Time Slider shows the keys of the selection
    space.show_region_channels = False
    # Maya's keys are thin red ticks: stretch the diamonds so they read at Time Slider size
    bpy.context.preferences.themes[0].dopesheet_editor.keyframe_scale_factor = 2.0


_classes = (MAYASKIN_OT_set_fps, MAYASKIN_MT_fps, MAYASKIN_OT_ts_range, MAYASKIN_OT_ts_keys, MAYASKIN_OT_ts_speed,
            MAYASKIN_OT_ts_menu, MAYASKIN_MT_ts_tangents, MAYASKIN_MT_ts_range, MAYASKIN_MT_ts_loop,
            MAYASKIN_MT_ts_speed, MAYASKIN_MT_timeslider)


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
    _handle.append(bpy.types.SpaceDopeSheetEditor.draw_handler_add(_draw_range, (), "WINDOW", "POST_PIXEL"))
    kc = bpy.context.window_manager.keyconfigs.addon
    if kc:  # polls fail outside Timeline mode, so Dope Sheet keeps Blender's own bindings
        km = kc.keymaps.new("Dopesheet", space_type="DOPESHEET_EDITOR", region_type="WINDOW")
        _kmi.append((km, km.keymap_items.new("mayaskin.ts_menu", "RIGHTMOUSE", "PRESS")))
        _kmi.append((km, km.keymap_items.new("mayaskin.ts_range", "LEFTMOUSE", "PRESS", shift=True)))
        kmi = km.keymap_items.new("mayaskin.ts_range", "LEFTMOUSE", "DOUBLE_CLICK")
        kmi.properties.select_all = True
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
    if _loop_once in bpy.app.handlers.frame_change_post:
        bpy.app.handlers.frame_change_post.remove(_loop_once)
    wm = bpy.types.WindowManager
    del wm.mayaskin_ts_range, wm.mayaskin_ts_range_on, wm.mayaskin_ts_loop
    _Buttons.draw_header = _orig
    for c in reversed(_classes):
        bpy.utils.unregister_class(c)
