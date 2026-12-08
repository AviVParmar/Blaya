"""Maya Classic workspace, outliner toggle, quick layouts, Maya scene defaults."""
import bpy
from bpy.app.handlers import persistent
from . import timeslider, viewport
from .util import focus_sidebar_tab

WS = "Maya Classic"
CATEGORY = "Channel Box"  # sidebar tab provided by channelbox.py


def clear_default_scene(scene):
    """Maya starts empty: drop Blender's stock Cube/Light/Camera, only if that is exactly what an unsaved file holds."""
    obs = bpy.data.objects
    cube = obs.get("Cube")
    if (bpy.data.filepath or {o.name for o in obs} != {"Cube", "Light", "Camera"} or len(obs) != 3
            or {o.name for o in scene.objects} != {"Cube", "Light", "Camera"}
            or cube.type != 'MESH' or len(cube.data.vertices) != 8):
        return False
    datas = [o.data for o in obs]
    bpy.data.batch_remove(list(obs) + datas)
    return True


def apply_scene_defaults(scene):
    clear_default_scene(scene)
    scene.render.fps = 24
    scene.render.fps_base = 1.0
    us = scene.unit_settings
    # Maya shows unitless numbers (1 unit = 1 cm). Unit system NONE gives the same readout;
    # METRIC+CENTIMETERS would show 1 unit as "100 cm", and scale_length 0.01 hides the floor grid.
    us.system = "NONE"
    us.scale_length = 1.0
    scene.frame_start, scene.frame_end = 1, 120
    scene.frame_current = 1


def _areas(win, t):
    return [a for a in win.screen.areas if a.type == t]


def _region(area, t):
    return next((r for r in area.regions if r.type == t), None)


def _ov(win, area):
    return bpy.context.temp_override(window=win, area=area, region=_region(area, "WINDOW"))


def _find_win():
    wm = bpy.context.window_manager
    return wm.windows[0] if wm.windows else None


def _create(win):
    """Step 1: duplicate the active workspace and switch to it (switch applies on next tick)."""
    before = set(bpy.data.workspaces.keys())
    with bpy.context.temp_override(window=win):
        bpy.ops.workspace.duplicate()
    new = (set(bpy.data.workspaces.keys()) - before).pop()
    bpy.data.workspaces[new].name = WS
    win.workspace = bpy.data.workspaces[WS]


def _configure(win):
    """Step 2: rearrange the (now active) screen."""
    for t in ("OUTLINER", "PROPERTIES"):
        for a in _areas(win, t):
            with _ov(win, a):
                bpy.ops.screen.area_close()
    for a in _areas(win, "VIEW_3D"):
        with _ov(win, a):
            sp = a.spaces.active
            sh = sp.shading  # Maya "Default Lighting": soft camera-following light, material colour, no outline/cavity extras, lambert = no specular
            sh.type, sh.light, sh.color_type = "SOLID", "STUDIO", "MATERIAL"
            sh.use_world_space_lighting = False
            sh.show_cavity = sh.show_object_outline = sh.show_specular_highlight = False
            sp.overlay.show_floor = True
            sp.overlay.grid_scale, sp.overlay.grid_subdivisions = 1.0, 5
            sp.overlay.show_axis_x = sp.overlay.show_axis_y = True
            sp.show_gizmo_navigate = True
            sp.show_region_toolbar = True
            sp.show_region_ui = True
            sp.show_region_tool_header = True
            sp.show_region_hud = True  # Adjust Last Operation = Maya's In-View Editor
            sp.region_3d.view_perspective = "PERSP"
            viewport.hide_blender_text(sp)
    for a in _areas(win, "DOPESHEET_EDITOR"):
        with _ov(win, a):
            timeslider.configure(a.spaces.active)


def _timeline(win):
    """The Time Slider ruler: the lowest Timeline-mode Dope Sheet."""
    tls = [a for a in _areas(win, "DOPESHEET_EDITOR") if a.spaces.active.mode == "TIMELINE"]
    return min(tls, key=lambda a: a.y, default=None)


def _split(win, area, direction, factor):
    with _ov(win, area):
        bpy.ops.screen.area_split(direction=direction, factor=factor)


def _mark(area, kind):
    """Turn a (split-off) area into a Maya bottom row: text editor + tab_width marker (no region changes: those wait a tick)."""
    if area.type != "TEXT_EDITOR":
        area.type = "TEXT_EDITOR"
    area.spaces.active.tab_width = kind


def _add_bottom(win):
    """One idempotent step of Maya's bottom layout (top to bottom): Time Slider ruler | playback controls, Range Slider,
    Command Line. Returns True if it changed something (call again next tick), False when complete.
    A split leaves two Timelines whose geometry is only valid a tick later, so the next step converts the right one."""
    from . import timeslider as ts
    tl = _timeline(win)
    if tl is None:
        return False
    s = bpy.context.preferences.system.ui_scale
    row, ruler = int(ts.ROW_PT * s), int(ts.TL_PT * s)
    have = {ts.area_kind(a) for a in _areas(win, "TEXT_EDITOR")}
    need = [k for k in (ts.CMD, ts.RANGE, ts.PLAYBACK) if ts._KIND[k] not in have]
    if not need:
        return False
    kind = need[0]
    tls = [a for a in _areas(win, "DOPESHEET_EDITOR") if a.spaces.active.mode == "TIMELINE"]
    if len(tls) > 1:  # freshly split: the new row is the lowest (or, for the playback controls, the right-most) Timeline
        _mark(max(tls, key=lambda a: a.x) if kind == ts.PLAYBACK else min(tls, key=lambda a: a.y), kind)
        return True
    if kind == ts.PLAYBACK:
        _split(win, tl, "VERTICAL", 1 - ts.PLAY_W_PT * s / tl.width)
        return True
    want = ruler + (2 if kind == ts.CMD else 1) * row
    if abs(tl.height - want) > 3:  # make room (or shrink the over-tall/old Timeline) to ruler + the rows still to add
        view = next((v for v in _areas(win, "VIEW_3D") if v.y >= tl.y + tl.height - 2), None)
        if view is None:
            return False
        with _ov(win, view):
            bpy.ops.screen.area_move(x=tl.x + tl.width // 2, y=tl.y + tl.height, delta=want - tl.height)
        return True
    _split(win, tl, "HORIZONTAL", row / tl.height)
    return True


def _tidy_bottom(win):
    """Hide editor chrome of the bottom rows (a tick after the areas exist; region toggles need an area context)."""
    from . import timeslider as ts
    for a in win.screen.areas:
        kind = ts.area_kind(a)
        sp = a.spaces.active
        if kind:
            props = ("show_region_ui", "show_region_footer", "show_line_numbers") + (() if kind == "cmd" else ("show_region_header",))
        elif a.type == "DOPESHEET_EDITOR" and sp.mode == "TIMELINE":
            props = ("show_region_header",)  # Maya's Time Slider has no header: the controls moved to the playback area
        else:
            continue
        with _ov(win, a):
            for prop in props:
                if getattr(sp, prop):
                    setattr(sp, prop, False)


def _add_shelf(win):
    """Idempotent: thin text-editor area on top of the 3D view that shelf.py paints (header = Status Line)."""
    from . import shelf
    if shelf.has_shelf(win.screen):
        return
    views = _areas(win, "VIEW_3D")
    if not views:
        return
    view = max(views, key=lambda a: a.y + a.height)
    ps = bpy.context.preferences.system
    px = (24 + shelf.SHELF_H + 4) * ps.ui_scale  # header + tab row + icon row
    before = set(a.as_pointer() for a in win.screen.areas)
    with _ov(win, view):
        bpy.ops.screen.area_split(direction="HORIZONTAL", factor=max(0.5, 1 - px / view.height))
    new = next((a for a in win.screen.areas if a.as_pointer() not in before), None)
    if new is None:
        return
    new.type = "TEXT_EDITOR"


def _tidy_shelf(win):
    """Hide text-editor chrome; must run a tick after the area exists (changing regions on a fresh area crashes)."""
    from . import shelf
    for a in _areas(win, "TEXT_EDITOR"):
        if shelf.is_shelf(a, win.screen):
            sp = a.spaces.active
            # region toggles call ED_area_init, which crashes without a window in context (timer)
            with _ov(win, a):
                for prop in ("show_region_ui", "show_region_footer", "show_line_numbers"):
                    if getattr(sp, prop):
                        setattr(sp, prop, False)


def _timer():
    win = _find_win()
    if win is None:
        return 0.5  # window not ready yet
    if WS not in bpy.data.workspaces:
        _create(win)
        return 0.3
    if win.workspace.name != WS:
        win.workspace = bpy.data.workspaces[WS]
        return 0.3
    if not _state.get("done"):
        _configure(win)
        _add_shelf(win)
        _state["done"] = True
        return 1.5  # the sidebar region only accepts its category once it has been drawn
    if not _state.get("shelf_tidy"):
        _tidy_shelf(win)
        _state["shelf_tidy"] = True
        return 0.5
    if not _state.get("bottom_done"):
        _state["bottom_tries"] = _state.get("bottom_tries", 0) + 1
        try:
            more = _add_bottom(win)
        except RuntimeError:  # screen operators refuse while the window is inactive/mid-redraw: try again
            more = True
        if more and _state["bottom_tries"] < 40:
            return 0.4  # one step per tick
        _state["bottom_done"] = True
        return 0.5
    if not _state.get("bottom_tidy"):
        _tidy_bottom(win)
        _state["bottom_tidy"] = True
        return 0.5
    if not _state.get("sidebar_set"):
        success = set_sidebar_category(win)
        if success:
            _state["sidebar_set"] = True
            return None
        _state["sidebar_tries"] = _state.get("sidebar_tries", 0) + 1
        return 0.5 if _state["sidebar_tries"] < 20 else None  # retry, max ~10 s
    return None


def set_sidebar_category(win, name=CATEGORY):
    success = True
    for a in _areas(win, "VIEW_3D"):
        ui = _region(a, "UI")
        if ui:
            try:
                ui.active_panel_category = name
            except AttributeError:
                success = False
                ui.tag_redraw()
                continue
            ui.tag_redraw()
    return success


_state = {}
_msg_owner = object()


def _ws_changed():
    win = bpy.context.window
    if win and win.workspace.name == "UV Editing":
        focus_sidebar_tab('IMAGE_EDITOR', "UV Toolkit")


def _subscribe_ws():
    bpy.msgbus.clear_by_owner(_msg_owner)
    bpy.msgbus.subscribe_rna(key=(bpy.types.Window, "workspace"), owner=_msg_owner, args=(), notify=_ws_changed)


@persistent
def _load_post(_):
    if bpy.app.background:
        return
    if not bpy.data.filepath:
        apply_scene_defaults(bpy.context.scene)
    _state.clear()
    _subscribe_ws()
    bpy.app.timers.register(_timer, first_interval=0.5)


def _maya_outliner(area):
    """Maya outliner: flat DAG of objects, shapes (object data/modifiers) hidden, only the visibility column."""
    sp = area.spaces.active
    sp.display_mode = "VIEW_LAYER"
    sp.use_filter_object_content = False  # Maya Display > Shapes off
    sp.use_filter_children = True
    sp.use_filter_collection = False
    for p in ("select", "render", "viewport", "enable", "holdout", "indirect_only"):
        setattr(sp, "show_restrict_column_" + p, False)
    sp.show_restrict_column_hide = True


class MAYASKIN_OT_toggle_outliner(bpy.types.Operator):
    bl_idname = "mayaskin.toggle_outliner"
    bl_label = "Toggle Outliner"
    bl_description = "Show or hide an Outliner on the left of the view"

    def execute(self, context):
        win = context.window
        if win is None:
            return {"CANCELLED"}
        outs = _areas(win, "OUTLINER")
        if outs:
            with _ov(win, outs[0]):
                bpy.ops.screen.area_close()
            return {"FINISHED"}
        views = _areas(win, "VIEW_3D")
        if not views:
            return {"CANCELLED"}
        view = min(views, key=lambda a: a.x)
        before = set(a.as_pointer() for a in win.screen.areas)
        with _ov(win, view):
            bpy.ops.screen.area_split(direction="VERTICAL", factor=min(0.4, 250 * bpy.context.preferences.system.ui_scale / view.width))
        for a in win.screen.areas:
            if a.as_pointer() not in before:
                a.ui_type = "OUTLINER"
                _maya_outliner(a)
                break
        # the new area appears on the right of the split; swap so Outliner is left
        new = _areas(win, "OUTLINER")[0]
        if new.x > view.x:
            with bpy.context.temp_override(window=win, area=new):
                bpy.ops.screen.area_swap()
        return {"FINISHED"}


class MAYASKIN_OT_quick_layout(bpy.types.Operator):
    bl_idname = "mayaskin.quick_layout"
    bl_label = "Quick Layout"
    kind: bpy.props.EnumProperty(items=[("single", "Single", ""), ("four", "Four View", ""),
                                        ("persp_outliner", "Persp / Outliner", "")], default="single")

    def execute(self, context):
        win = context.window
        views = _areas(win, "VIEW_3D") if win else []
        if not views:
            return {"CANCELLED"}
        view = views[0]
        quad = len(view.spaces.active.region_quadview) if False else any(r.type == "WINDOW" and r.alignment == "QUAD_SPLIT" for r in view.regions)
        with _ov(win, view):
            if self.kind == "four" and not quad:
                bpy.ops.screen.region_quadview()
            elif self.kind != "four" and quad:
                bpy.ops.screen.region_quadview()
        if self.kind in ("single", "four") and _areas(win, "OUTLINER"):
            bpy.ops.mayaskin.toggle_outliner()
        elif self.kind == "persp_outliner" and not _areas(win, "OUTLINER"):
            bpy.ops.mayaskin.toggle_outliner()
        return {"FINISHED"}


# Maya workspace name -> Blender workspace it maps to
MAYA_WS = {"Maya Classic": None, "Modeling - Standard": None, "Modeling - Expert": None,
           "Sculpting": "Sculpting", "UV Editing": "UV Editing", "Animation": "Animation",
           "Rendering": "Shading"}


class MAYASKIN_OT_workspace(bpy.types.Operator):
    bl_idname = "mayaskin.workspace"
    bl_label = "Maya Workspace"
    name: bpy.props.StringProperty(default="Maya Classic")

    def execute(self, context):
        win, name = context.window, self.name
        if win is None or name not in MAYA_WS:
            return {"CANCELLED"}
        src = MAYA_WS[name]
        if src is None:  # Maya Classic variants share the Maya Classic workspace
            if WS not in bpy.data.workspaces:
                return {"CANCELLED"}
            win.workspace = bpy.data.workspaces[WS]
            want = name == "Modeling - Standard"
            if want != bool(_areas(win, "OUTLINER")) and name != "Maya Classic":
                bpy.ops.mayaskin.toggle_outliner()
            return {"FINISHED"}
        if name not in bpy.data.workspaces:
            if src not in bpy.data.workspaces:
                return {"CANCELLED"}
            bpy.data.workspaces[src].name = name  # ponytail: renames Blender's own workspace, no copy
        win.workspace = bpy.data.workspaces[name]
        if name == "UV Editing":
            focus_sidebar_tab('IMAGE_EDITOR', "UV Toolkit")
        return {"FINISHED"}


class MAYASKIN_OT_open_editor(bpy.types.Operator):
    bl_idname = "mayaskin.open_editor"
    bl_label = "Open Editor"
    ui_type: bpy.props.StringProperty(default="FCURVES")
    mode: bpy.props.EnumProperty(items=[("window", "Window", ""), ("panel", "Panel", "")], default="window")

    def execute(self, context):
        win = context.window
        if self.mode == "panel":
            context.area.ui_type = self.ui_type
            return {"FINISHED"}
        old = set(w.as_pointer() for w in context.window_manager.windows)
        bpy.ops.wm.window_new()
        new = next((w for w in context.window_manager.windows if w.as_pointer() not in old), None)
        if new is None:
            return {"CANCELLED"}
        for a in new.screen.areas:
            with bpy.context.temp_override(window=new, area=a):
                a.ui_type = self.ui_type
        return {"FINISHED"}


_classes = (MAYASKIN_OT_toggle_outliner, MAYASKIN_OT_quick_layout, MAYASKIN_OT_workspace, MAYASKIN_OT_open_editor)


def register():
    for c in _classes:
        bpy.utils.register_class(c)
    bpy.app.handlers.load_post.append(_load_post)
    _subscribe_ws()
    if not bpy.app.background:
        # At Blender startup bpy.data is restricted; _load_post applies defaults then.
        if isinstance(bpy.data, bpy.types.BlendData) and not bpy.data.filepath:
            apply_scene_defaults(bpy.context.scene)
        _state.clear()
        bpy.app.timers.register(_timer, first_interval=0.5)


def unregister():
    bpy.msgbus.clear_by_owner(_msg_owner)
    if bpy.app.timers.is_registered(_timer):
        bpy.app.timers.unregister(_timer)
    if _load_post in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_load_post)
    for c in reversed(_classes):
        bpy.utils.unregister_class(c)
