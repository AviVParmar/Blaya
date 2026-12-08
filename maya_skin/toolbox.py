"""Maya Tool Box Quick Layout buttons: small icons painted at the bottom of the 3D view's toolbar (TOOLS region)
by a POST_PIXEL handler; clicks arrive through a Window keymap operator (same pattern as shelf.py)."""
import bpy
from .util import safe_draw
import gpu
from gpu_extras.batch import batch_for_shader

BTN, GAP, PAD = 28, 4, 6  # UI units
TOOL_CELL = 36  # height of one toolbar tool in UI units (measured: ~72 px at ui_scale 2)
BUTTONS = [("single", "Single Perspective View"), ("four", "Four View"), ("persp_outliner", "Persp / Outliner"),
           ("outliner", "Outliner")]
C_BG, C_ON, C_FG, C_FILL = (0.27, 0.27, 0.27, 1), (0.36, 0.36, 0.36, 1), (0.85, 0.85, 0.85, 1), (0.55, 0.55, 0.55, 1)
_HIT = {}  # region pointer -> [(x0, y0, x1, y1, kind)]
_state = {"handle": None, "kmi": []}


def _quad(x0, y0, x1, y1, col, mode='TRI_FAN'):
    sh = gpu.shader.from_builtin('UNIFORM_COLOR')
    b = batch_for_shader(sh, mode, {"pos": [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]})
    sh.uniform_float("color", col)
    b.draw(sh)


def _frame(x0, y0, x1, y1, col, t):
    _quad(x0, y0, x1, y0 + t, col); _quad(x0, y1 - t, x1, y1, col)
    _quad(x0, y0, x0 + t, y1, col); _quad(x1 - t, y0, x1, y1, col)


def _active(context, kind):
    win = context.window
    areas = win.screen.areas if win else []
    quad = any(r.type == "WINDOW" and r.alignment == "QUAD_SPLIT" for a in areas if a.type == "VIEW_3D" for r in a.regions)
    out = any(a.type == "OUTLINER" for a in areas)
    return {"single": not quad and not out, "four": quad, "persp_outliner": out and not quad, "outliner": out}[kind]


def _draw_icon(kind, x0, y0, s, u):
    m, t = 6 * u, max(1, u)
    a, b, c, d = x0 + m, y0 + m, x0 + s - m, y0 + s - m
    _frame(a, b, c, d, C_FG, t)
    mx, my = (a + c) / 2, (b + d) / 2
    if kind == "four":
        _quad(mx - t / 2, b, mx + t / 2, d, C_FG); _quad(a, my - t / 2, c, my + t / 2, C_FG)
    elif kind == "persp_outliner":
        _quad(a + (c - a) * 0.35, b, a + (c - a) * 0.35 + t, d, C_FG)
        _quad(a, b, a + (c - a) * 0.35, d, C_FILL)
    elif kind == "outliner":
        for i in range(3):
            yy = d - (i + 1) * (d - b) / 4
            _quad(a + 2 * u * (i > 0) + 3 * u, yy - t, c - 3 * u, yy + t, C_FG)


@safe_draw
def _draw():
    ctx = bpy.context
    region = ctx.region
    if region is None or region.type != 'TOOLS':
        return
    u = ctx.preferences.system.ui_scale
    s = BTN * u
    need = len(BUTTONS) * (s + GAP * u) + PAD * u
    # toolbar content height ~ one cell per tool (groups count once; separators are small)
    from bl_ui.space_toolsystem_common import ToolSelectPanelHelper as H
    n = sum(1 for t in H._tool_class_from_space_type('VIEW_3D').tools_from_context(ctx) if t is not None)
    if region.height < need + n * TOOL_CELL * u + PAD * u or region.width < s:  # no room: the toolbar's own tools win
        _HIT.pop(region.as_pointer(), None)
        return
    x0 = (region.width - s) / 2
    hits = []
    gpu.state.blend_set('ALPHA')
    for n, (kind, _) in enumerate(BUTTONS):
        y0 = PAD * u + (len(BUTTONS) - 1 - n) * (s + GAP * u)
        _quad(x0, y0, x0 + s, y0 + s, C_ON if _active(ctx, kind) else C_BG)
        _draw_icon(kind, x0, y0, s, u)
        hits.append((x0, y0, x0 + s, y0 + s, kind))
    gpu.state.blend_set('NONE')
    _HIT[region.as_pointer()] = hits


def run(context, kind):
    if kind == "outliner":
        return bpy.ops.mayaskin.toggle_outliner()
    return bpy.ops.mayaskin.quick_layout(kind=kind)


class MAYASKIN_OT_toolbox_click(bpy.types.Operator):
    """Quick Layout buttons under the toolbar"""
    bl_idname = "mayaskin.toolbox_click"
    bl_label = "Quick Layout"

    @classmethod
    def poll(cls, context):
        return context.region is not None and context.region.type == 'TOOLS'

    def invoke(self, context, event):
        for x0, y0, x1, y1, kind in _HIT.get(context.region.as_pointer(), ()):
            if x0 <= event.mouse_region_x < x1 and y0 <= event.mouse_region_y < y1:
                run(context, kind)
                for a in context.window.screen.areas:
                    a.tag_redraw()
                return {'FINISHED'}
        return {'PASS_THROUGH'}


def register():
    bpy.utils.register_class(MAYASKIN_OT_toolbox_click)
    if not bpy.app.background:
        _state["handle"] = bpy.types.SpaceView3D.draw_handler_add(_draw, (), 'TOOLS', 'POST_PIXEL')
    kc = bpy.context.window_manager.keyconfigs.addon
    if kc:
        km = kc.keymaps.new(name="Window", space_type='EMPTY', region_type='WINDOW')
        _state["kmi"].append((km, km.keymap_items.new("mayaskin.toolbox_click", 'LEFTMOUSE', 'PRESS')))


def unregister():
    for km, kmi in _state["kmi"]:
        km.keymap_items.remove(kmi)
    _state["kmi"].clear()
    if _state["handle"]:
        bpy.types.SpaceView3D.draw_handler_remove(_state["handle"], 'TOOLS')
        _state["handle"] = None
    bpy.utils.unregister_class(MAYASKIN_OT_toolbox_click)
    _HIT.clear()
