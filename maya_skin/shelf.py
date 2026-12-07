"""Maya-style shelf: a flat tab strip + a row of large icon buttons, drawn with gpu/blf in a thin
dedicated area (a text editor with no text, at the top of the "Maya Classic" workspace, see layout.py).

Why not a header/panel: Blender's UI can't draw built-in icons bigger than 16px and header height is fixed,
so the shelf area's main region is painted by a POST_PIXEL handler (bitmaps baked from Blender's own icons
by tests/gen_shelf_icons.py into maya_skin/icons/) and clicks go through a keymap operator.
The same area's header shows the Status Line (statusline.draw_status); other 3D views are untouched."""
import json
import bpy
from .util import op_exists
import blf
import gpu
from gpu_extras.batch import batch_for_shader
from bpy.props import EnumProperty
from .util import CONFIG_DIR, safe_draw

SHELF_PATH = CONFIG_DIR / "shelves.json"  # tests override this to a temp copy
ICON_DIR = CONFIG_DIR.parent / "icons"
WS = "Maya Classic"

# layout in UI units (1 unit = 1 px at ui_scale 1 / 1x display)
TAB_H, ICON_PX, CELL_W, ROW_H, PAD, GROUP_GAP = 24, 30, 36, 44, 6, 10
SHELF_H = TAB_H + ROW_H
C_TABROW, C_ROW, C_ACTIVE, C_HOVER = (0.19, 0.19, 0.19, 1), (0.27, 0.27, 0.27, 1), (0.29, 0.29, 0.29, 1), (0.36, 0.36, 0.36, 1)
C_LINE, C_TEXT, C_TEXT_DIM = (0.12, 0.12, 0.12, 1), (0.92, 0.92, 0.92, 1), (0.70, 0.70, 0.70, 1)

_ITEMS = []  # must stay referenced at module level or Blender reads freed strings
_TEX = {}  # icon name -> GPUTexture | None
_HIT = {}  # area pointer -> [(x0, y0, x1, y1, kind, payload)]
_state = {"ctx": ("", -1), "hover": None, "handle": None, "kmi": [], "orig_text_header": None,
          "tok": 0, "tip": False, "mouse": (0, 0), "drag": None}
TIP_DELAY = 0.6
C_ICONTEXT = (0.49, 0.78, 0.89, 1)


_cache = {}


def _load():
    """shelves.json, re-read only when the file changes (called from draw)."""
    key = (SHELF_PATH, SHELF_PATH.stat().st_mtime_ns)
    if _cache.get("key") != key:
        _cache.update(key=key, data=json.loads(SHELF_PATH.read_text()))
    return _cache["data"]


def _save(data):
    """Write shelves.json (user-editable config) and drop caches; keeps the tab enum in sync."""
    SHELF_PATH.write_text(json.dumps(data, indent=2))
    _cache.clear()
    _ITEMS[:] = [(t, t, "") for t in data]


def _index(tab, b):
    lst = _load().get(tab, [])
    for i, x in enumerate(lst):
        if x is b:
            return i
    return lst.index(b) if b in lst else -1


def move_button(tab, i, j):
    """Move button i so it ends at index j (0..len)."""
    data = _load()
    lst = data[tab]
    if not (0 <= i < len(lst)) or j == i or j == i + 1:
        return False
    j = min(max(j, 0), len(lst))
    item = lst.pop(i)
    lst.insert(j - 1 if j > i else j, item)
    _save(data)
    return True


def delete_button(tab, i):
    data = _load()
    data[tab].pop(i)
    _save(data)


def new_shelf(name):
    data = _load()
    if not name or name in data:
        return False
    data[name] = []
    _save(data)
    return True


def rename_shelf(old, new):
    data = _load()
    if not new or old not in data or (new != old and new in data):
        return False
    _save({(new if k == old else k): v for k, v in data.items()})
    return True


def delete_shelf(name):
    data = _load()
    if name not in data or len(data) < 2:
        return False
    del data[name]
    _save(data)
    return True


def _desc(b):
    """Second tooltip line (Maya shows the button's annotation): explicit "tip", else the command."""
    if b.get("tip"):
        return b["tip"]
    if "op" in b:
        return b["op"]
    return (b.get("python", "").strip().splitlines() or [""])[0][:60]


def _items(self, context):
    return _ITEMS


def is_shelf(area, screen=None):
    """The shelf area = a text editor without a text at the top edge of the Maya Classic workspace."""
    if area is None or area.type != 'TEXT_EDITOR' or area.spaces.active.text is not None:
        return False
    screen = screen or bpy.context.screen
    return screen is not None and area.y + area.height >= max(a.y + a.height for a in screen.areas)


def has_shelf(screen):
    return screen is not None and any(is_shelf(a, screen) for a in screen.areas)


def _tex(name):
    if name not in _TEX:
        tex = None
        p = ICON_DIR / f"{name}.png"
        if p.exists():
            img = bpy.data.images.load(str(p))
            try:
                w, h = img.size
                buf = gpu.types.Buffer('FLOAT', w * h * 4, img.pixels[:])
                tex = gpu.types.GPUTexture((w, h), format='RGBA32F', data=buf)
            finally:
                bpy.data.images.remove(img)
        _TEX[name] = tex
    return _TEX[name]


def _rect(x0, y0, x1, y1, col):
    sh = gpu.shader.from_builtin('UNIFORM_COLOR')
    b = batch_for_shader(sh, 'TRI_FAN', {"pos": [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]})
    sh.uniform_float("color", col)
    b.draw(sh)


def _icon(name, x, y, size, alpha=1.0):
    tex = _tex(name)
    if tex is None:
        return False
    sh = gpu.shader.from_builtin('IMAGE')
    b = batch_for_shader(sh, 'TRI_FAN', {"pos": [(x, y), (x + size, y), (x + size, y + size), (x, y + size)],
                                         "texCoord": [(0, 0), (1, 0), (1, 1), (0, 1)]})
    sh.uniform_sampler("image", tex)
    gpu.state.blend_set('ALPHA_PREMULT')  # pixels from bpy images are premultiplied
    b.draw(sh)
    gpu.state.blend_set('ALPHA')
    return True


def _text(s, x, y, size, col):
    blf.size(0, size)
    blf.color(0, *col)
    blf.position(0, x, y, 0)
    blf.draw(0, s)


def _icon_text(s, x, y, cell, u):
    fs = 12 * u
    blf.size(0, fs)
    while blf.dimensions(0, s)[0] > cell - 4 * u and fs > 7 * u:
        fs -= u
        blf.size(0, fs)
    _text(s, x + (cell - blf.dimensions(0, s)[0]) / 2, y, fs, C_ICONTEXT)


def _tooltip(target, W, H, u):
    kind, payload = target
    if kind == "btn":
        lines = [payload.get("label", ""), _desc(payload)]
    elif kind == "menu":
        lines = ["Shelf options"]
    else:
        lines = [payload]
    lines = [l for l in lines if l]
    fs = 11 * u
    blf.size(0, fs)
    lh = blf.dimensions(0, "Ag")[1] + 4 * u
    w = max(blf.dimensions(0, l)[0] for l in lines) + 12 * u
    h = lh * len(lines) + 6 * u
    mx, my = _state["mouse"]
    x = min(mx + 14 * u, W - w - 2)
    y = min(max(my - h / 2, 2), H - h - 2)
    _rect(x - 1, y - 1, x + w + 1, y + h + 1, (0.55, 0.55, 0.55, 1))
    _rect(x, y, x + w, y + h, (0.11, 0.11, 0.11, 1))
    for i, l in enumerate(lines):
        _text(l, x + 6 * u, y + h - (i + 1) * lh, fs, C_TEXT if i == 0 else C_TEXT_DIM)


@safe_draw
def _draw():
    ctx = bpy.context
    area, region = ctx.area, ctx.region
    if region is None or not is_shelf(area, ctx.screen):
        return
    wm, prefs = ctx.window_manager, ctx.preferences.system
    u = prefs.ui_scale  # device pixels per UI unit (includes retina and user scale)
    W, H = region.width, region.height
    hits = []
    hover = _state["hover"] if _state["hover"] and _state["hover"][0] == area.as_pointer() else None
    gpu.state.blend_set('ALPHA')
    _rect(0, 0, W, H, C_ROW)
    tab_y1, tab_y0 = H, H - TAB_H * u
    _rect(0, tab_y0, W, tab_y1, C_TABROW)
    _rect(0, tab_y0 - 1, W, tab_y0, C_LINE)

    # --- tab strip: options button, then flat text tabs with thin separators
    x = 0
    gx1 = TAB_H * u
    hit_gear = (x, tab_y0, gx1, tab_y1, "menu", None)
    hits.append(hit_gear)
    if hover and hover[1] == hit_gear[4:]:
        _rect(*hit_gear[:4], C_HOVER)
    _icon("PREFERENCES", x + 4 * u, tab_y0 + 4 * u, 16 * u, 0.85)
    x = gx1
    _rect(x, tab_y0, x + 1, tab_y1, C_LINE)
    shelves = _load()
    active = wm.mayaskin_shelf_tab
    fs = 11 * u
    for name in shelves:
        blf.size(0, fs)
        tw = blf.dimensions(0, name)[0]
        x1 = x + tw + 2 * 12 * u
        r = (x, tab_y0, x1, tab_y1, "tab", name)
        hits.append(r)
        if name == active:
            _rect(x, tab_y0, x1, tab_y1, C_ROW)  # active tab merges into the icon row, slightly lighter than the strip
        elif hover and hover[1] == ("tab", name):
            _rect(x, tab_y0, x1, tab_y1, C_ACTIVE)
        blf.size(0, fs)
        th = blf.dimensions(0, "Ag")[1]
        _text(name, x + 12 * u, tab_y0 + (TAB_H * u - th) / 2, fs, C_TEXT if name == active else C_TEXT_DIM)
        _rect(x1, tab_y0, x1 + 1, tab_y1, C_LINE)
        x = x1 + 1
        if x > W:
            break

    # --- icon row: big frameless icons, thin separators between groups
    cell, isz = CELL_W * u, ICON_PX * u
    iy0 = tab_y0 - ROW_H * u
    x = PAD * u
    for bi, b in enumerate(shelves.get(active, [])):
        if b.get("separator"):
            x += (GROUP_GAP * u) / 2
            _rect(x, iy0 + 6 * u, x + max(1, u * 0.75), iy0 + (ROW_H - 6) * u, C_LINE)
            x += (GROUP_GAP * u) / 2
            continue
        if x + cell > W:
            break
        r = (x, iy0, x + cell, iy0 + ROW_H * u, "btn", b, bi)
        hits.append(r)
        if hover and hover[1] and hover[1][0] == "btn" and hover[1][1] == b:  # == : _load() re-reads the dicts every draw
            _rect(x, iy0 + 2 * u, x + cell, iy0 + (ROW_H - 2) * u, C_HOVER)
        if b.get("icon_text") and "icon" not in b:  # text-only button (Maya shows e.g. "MEL" in the cell)
            _icon_text(b["icon_text"], x, iy0 + (ROW_H * u - 12 * u) / 2, cell, u)
        elif not _icon(b.get("icon", "DOT"), x + (cell - isz) / 2, iy0 + (ROW_H * u - isz) / 2, isz):
            _text(b.get("label", "?")[:2], x + 6 * u, iy0 + 14 * u, 14 * u, C_TEXT)
        x += cell
    drag = _state["drag"]
    if drag and drag["ptr"] == area.as_pointer():
        _rect(drag["ins_x"] - u, iy0 + 2 * u, drag["ins_x"] + u, iy0 + (ROW_H - 2) * u, C_ICONTEXT)
        db = shelves.get(active, [])[drag["idx"]]
        if "icon" in db:
            _icon(db["icon"], drag["mx"] - isz / 2, iy0 + (ROW_H * u - isz) / 2, isz)
    if _state["tip"] and hover and hover[1] and hover[1][0] in ("btn", "menu", "tab") and not drag:
        _tooltip(hover[1], W, H, u)
    gpu.state.blend_set('NONE')
    _HIT[area.as_pointer()] = hits


def _hit_at(area, mx, my):
    for r in _HIT.get(area.as_pointer(), ()):
        if r[0] <= mx < r[2] and r[1] <= my < r[3]:
            return r
    return None


def _view_override(context):
    win = context.window
    for a in win.screen.areas:
        if a.type == 'VIEW_3D':
            return context.temp_override(window=win, area=a, region=next(r for r in a.regions if r.type == 'WINDOW'))
    return context.temp_override()


def run_button(context, b):
    """Run one shelf button from config (ops get a 3D view context, like Maya's viewport-centric shelf)."""
    with _view_override(context):
        if "op" in b:
            mod, name = b["op"].split(".", 1)
            op = getattr(getattr(bpy.ops, mod, None), name, None)
            if op is None:
                return False
            op('INVOKE_DEFAULT', True, **b.get("props", {}))  # undo=True registers it for the redo (In-View) panel
        else:
            exec(b["python"], {"bpy": bpy, "C": bpy.context})  # shelf scripts are user-authored config
    return True


class MAYASKIN_OT_shelf_run(bpy.types.Operator):
    """Run a shelf Python button"""
    bl_idname = "mayaskin.shelf_run"
    bl_label = "Shelf Button"
    bl_options = {'REGISTER', 'UNDO'}
    code: bpy.props.StringProperty()
    tip: bpy.props.StringProperty()

    @classmethod
    def description(cls, context, props):
        return props.tip or "Run shelf script"

    def execute(self, context):
        exec(self.code, {"bpy": bpy, "C": context})  # shelf scripts are user-authored config
        return {'FINISHED'}


class MAYASKIN_OT_shelf_click(bpy.types.Operator):
    """Click on the shelf (tabs, options, buttons)"""
    bl_idname = "mayaskin.shelf_click"
    bl_label = "Shelf Click"

    @classmethod
    def poll(cls, context):
        return is_shelf(context.area, context.screen)

    def invoke(self, context, event):
        r = _hit_at(context.area, event.mouse_region_x, event.mouse_region_y)
        if r is None:
            return {'PASS_THROUGH'}
        kind, data = r[4], r[5]
        _state["tip"] = False
        _state["tok"] += 1
        if kind == "tab":
            context.window_manager.mayaskin_shelf_tab = data
        elif kind == "menu":
            bpy.ops.wm.call_menu(name="MAYASKIN_MT_shelf_menu")
        else:
            try:
                run_button(context, data)
            except Exception as e:  # a bad shelf entry must not break the UI
                self.report({'WARNING'}, f"Shelf: {e}")
        context.area.tag_redraw()
        return {'FINISHED'}


def _tip_fire(tok):
    """Timer: pointer rested on the same target for TIP_DELAY -> show the tooltip."""
    if tok != _state["tok"] or _state["hover"] is None:
        return None
    ptr = _state["hover"][0]
    for win in bpy.context.window_manager.windows:
        for a in win.screen.areas:
            if a.as_pointer() == ptr:
                _state["tip"] = True
                with bpy.context.temp_override(window=win, area=a):
                    a.tag_redraw()
    return None


class MAYASKIN_OT_shelf_hover(bpy.types.Operator):
    """Hover highlight + label in the status bar"""
    bl_idname = "mayaskin.shelf_hover"
    bl_label = "Shelf Hover"

    @classmethod
    def poll(cls, context):
        return _state["hover"] is not None or is_shelf(context.area, context.screen)

    def invoke(self, context, event):
        win, area = context.window, context.area
        if not is_shelf(area, context.screen):  # mouse left the shelf: clear label, restore the area cursor
            if _state["hover"] is not None:
                _state["hover"] = None
                _state["tip"] = False
                _state["tok"] += 1
                win.cursor_modal_restore()
                context.workspace.status_text_set(None)
                for a in win.screen.areas:
                    a.tag_redraw()
            return {'PASS_THROUGH'}
        r = _hit_at(area, event.mouse_region_x, event.mouse_region_y)
        if _state["hover"] is None:
            win.cursor_modal_set('DEFAULT')  # the text editor would show an I-beam
        _state["mouse"] = (event.mouse_region_x, event.mouse_region_y)
        new = (area.as_pointer(), r[4:6] if r else None)
        if new != _state["hover"]:
            _state["hover"] = new
            _state["tip"] = False
            _state["tok"] += 1
            if r:
                bpy.app.timers.register(lambda t=_state["tok"]: _tip_fire(t), first_interval=TIP_DELAY)
            label = ""
            if r and r[4] == "btn":
                label = r[5].get("label", "")
            elif r and r[4] == "menu":
                label = "Shelf options"
            context.workspace.status_text_set(label or None)
            area.tag_redraw()
        return {'PASS_THROUGH'}


class MAYASKIN_MT_shelf_menu(bpy.types.Menu):
    bl_label = "Shelf Options"

    def draw(self, context):
        layout = self.layout
        for t in _load():
            layout.prop_enum(context.window_manager, "mayaskin_shelf_tab", t)
        layout.separator()
        o = layout.operator("mayaskin.shelf_item", text="New Shelf", icon='ADD')
        o.action = 'NEW_SHELF'
        layout.operator("mayaskin.shelf_add_last", text="Add Last Command to Custom", icon='ADD')
        layout.operator("mayaskin.shelf_editor", text="Shelf Editor...", icon='PREFERENCES')


class MAYASKIN_MT_shelf_ctx(bpy.types.Menu):
    bl_label = "Shelf Item"

    def draw(self, context):
        layout = self.layout
        tab, i = _state["ctx"]
        n = len(_load().get(tab, []))

        def item(text, action, icon='NONE', enabled=True):
            row = layout.row()
            row.enabled = enabled
            o = row.operator("mayaskin.shelf_item", text=text, icon=icon)
            o.action, o.tab, o.idx = action, tab, i

        if i >= 0:
            item("Open", 'OPEN', 'PLAY')
            item("Edit", 'EDIT', 'GREASEPENCIL')
            item("Delete", 'DELETE', 'X')
            layout.separator()
            item("Move Left", 'LEFT', 'TRIA_LEFT', i > 0)
            item("Move Right", 'RIGHT', 'TRIA_RIGHT', i < n - 1)
        else:
            item("New Shelf", 'NEW_SHELF', 'ADD')
            item("Rename Shelf", 'RENAME_SHELF', 'GREASEPENCIL')
            item("Delete Shelf", 'DELETE_SHELF', 'X', len(_load()) > 1)


class MAYASKIN_OT_shelf_item(bpy.types.Operator):
    """Shelf button / tab edit actions (writes shelves.json)"""
    bl_idname = "mayaskin.shelf_item"
    bl_label = "Shelf Item"
    action: EnumProperty(items=[(k, k, "") for k in ('OPEN', 'EDIT', 'DELETE', 'LEFT', 'RIGHT', 'NEW_SHELF', 'RENAME_SHELF', 'DELETE_SHELF')])
    tab: bpy.props.StringProperty()
    idx: bpy.props.IntProperty(default=-1)
    name: bpy.props.StringProperty(name="Name")
    label: bpy.props.StringProperty(name="Label")
    tip: bpy.props.StringProperty(name="Annotation")
    command: bpy.props.StringProperty(name="Command")
    icon_text: bpy.props.StringProperty(name="Icon Text")

    def _btn(self):
        return _load()[self.tab][self.idx]

    def invoke(self, context, event):
        if self.action == 'EDIT':
            b = self._btn()
            self.label, self.tip, self.icon_text = b.get("label", ""), b.get("tip", ""), b.get("icon_text", "")
            self.command = b.get("op") or b.get("python", "")
            return context.window_manager.invoke_props_dialog(self, width=360)
        if self.action in ('NEW_SHELF', 'RENAME_SHELF'):
            self.name = "" if self.action == 'NEW_SHELF' else self.tab
            return context.window_manager.invoke_props_dialog(self)
        return self.execute(context)

    def draw(self, context):
        col = self.layout.column()
        for p in (("label", "tip", "command", "icon_text") if self.action == 'EDIT' else ("name",)):
            col.prop(self, p)

    def execute(self, context):
        a, wm = self.action, context.window_manager
        if a == 'OPEN':
            try:
                run_button(context, self._btn())
            except Exception as e:
                self.report({'WARNING'}, f"Shelf: {e}")
        elif a == 'EDIT':
            data = _load()
            b = data[self.tab][self.idx]
            b["label"] = self.label
            for k, v in (("tip", self.tip), ("icon_text", self.icon_text)):
                if v:
                    b[k] = v
                else:
                    b.pop(k, None)
            if self.command:
                b["op" if "op" in b else "python"] = self.command
            _save(data)
        elif a == 'DELETE':
            delete_button(self.tab, self.idx)
        elif a in ('LEFT', 'RIGHT'):
            move_button(self.tab, self.idx, self.idx - 1 if a == 'LEFT' else self.idx + 2)
        elif a == 'NEW_SHELF':
            if new_shelf(self.name):
                wm.mayaskin_shelf_tab = self.name
        elif a == 'RENAME_SHELF':
            if rename_shelf(self.tab, self.name):
                wm.mayaskin_shelf_tab = self.name
        elif a == 'DELETE_SHELF':
            if delete_shelf(self.tab):
                wm.mayaskin_shelf_tab = next(iter(_load()))
        for ar in context.window.screen.areas:
            ar.tag_redraw()
        return {'FINISHED'}


class MAYASKIN_OT_shelf_rmb(bpy.types.Operator):
    """Right-click on the shelf: button / tab context menu"""
    bl_idname = "mayaskin.shelf_rmb"
    bl_label = "Shelf Context Menu"

    @classmethod
    def poll(cls, context):
        return is_shelf(context.area, context.screen)

    def invoke(self, context, event):
        r = _hit_at(context.area, event.mouse_region_x, event.mouse_region_y)
        if r and r[4] in ("btn", "tab"):
            tab = context.window_manager.mayaskin_shelf_tab
            _state["ctx"] = (tab, r[6]) if r[4] == "btn" else (r[5], -1)
            _state["tip"] = False
            _state["tok"] += 1
            bpy.ops.wm.call_menu(name="MAYASKIN_MT_shelf_ctx")
        return {'FINISHED'}  # swallow RMB over the whole shelf (no text-editor context menu)


class MAYASKIN_OT_shelf_drag(bpy.types.Operator):
    """MMB-drag a shelf button to reorder it"""
    bl_idname = "mayaskin.shelf_drag"
    bl_label = "Shelf Reorder"

    @classmethod
    def poll(cls, context):
        return is_shelf(context.area, context.screen)

    def _drop(self, area, mx):
        btns = sorted((h for h in _HIT.get(area.as_pointer(), ()) if h[4] == "btn"), key=lambda h: h[0])
        for h in btns:
            if mx < (h[0] + h[2]) / 2:
                return h[6], h[0]
        return (btns[-1][6] + 1, btns[-1][2]) if btns else (0, 0)

    def invoke(self, context, event):
        r = _hit_at(context.area, event.mouse_region_x, event.mouse_region_y)
        if not r or r[4] != "btn":
            return {'PASS_THROUGH'}
        self.tab, self.frm = context.window_manager.mayaskin_shelf_tab, r[6]
        self.ptr = context.area.as_pointer()
        _state["tip"] = False
        _state["tok"] += 1
        _state["drag"] = {"ptr": self.ptr, "idx": self.frm, "mx": event.mouse_region_x, "ins_x": r[0]}
        context.window_manager.modal_handler_add(self)
        context.area.tag_redraw()
        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        d = _state["drag"]
        if event.type == 'MOUSEMOVE':
            d["mx"] = event.mouse_region_x
            self.to, d["ins_x"] = self._drop(context.area, event.mouse_region_x)
            context.area.tag_redraw()
            return {'RUNNING_MODAL'}
        if event.type == 'MIDDLEMOUSE' and event.value == 'RELEASE':
            to, _x = self._drop(context.area, event.mouse_region_x)
            _state["drag"] = None
            move_button(self.tab, self.frm, to)
            context.area.tag_redraw()
            return {'FINISHED'}
        if event.type in ('ESC', 'RIGHTMOUSE'):
            _state["drag"] = None
            context.area.tag_redraw()
            return {'CANCELLED'}
        return {'RUNNING_MODAL'}


def add_to_custom(bl_idname, label, properties):
    mod, name = bl_idname.lower().split("_ot_", 1) if "_OT_" in bl_idname else bl_idname.split(".", 1)
    props = {}
    for k in properties.keys():
        try:
            v = getattr(properties, k)
            json.dumps(v)
            props[k] = v
        except Exception:
            pass
    data = _load()
    data.setdefault("Custom", []).append({"label": label or name, "icon": "PLUGIN", "op": f"{mod}.{name}", "props": props})
    _save(data)


class MAYASKIN_OT_shelf_add_last(bpy.types.Operator):
    """Add the last executed operator to the Custom shelf"""
    bl_idname = "mayaskin.shelf_add_last"
    bl_label = "Add Last Operator to Custom Shelf"

    def execute(self, context):
        ops = [o for o in context.window_manager.operators if not o.bl_idname.startswith("MAYASKIN_OT_shelf")]
        if not ops:
            self.report({'WARNING'}, "No operator to add")
            return {'CANCELLED'}
        last = ops[-1]
        add_to_custom(last.bl_idname, last.bl_label, last.properties)
        return {'FINISHED'}


def entry_from_op(idname, label, props):
    """Shelf entry for an operator button; icon reused from an existing shelf button with the same op, else text cells."""
    mod, name = idname.split(".", 1)
    icon = next((b.get("icon") for t in _load().values() for b in t if b.get("op") == idname and b.get("icon") and b.get("props", {}).get("kind") == props.get("kind")), None)
    e = {"label": label or name, "op": idname, "props": props}
    if icon:
        e["icon"] = icon
    else:
        e["icon_text"] = "".join(w[0] for w in (label or name).replace("_", " ").split())[:3].upper() or "?"
    return e


def add_entry(tab, entry):
    data = _load()
    data.setdefault(tab, []).append(entry)
    _save(data)


def _set_props(op):
    out = {}
    for p in op.bl_rna.properties:
        if p.identifier != "rna_type" and op.is_property_set(p.identifier):
            v = getattr(op, p.identifier)
            if hasattr(v, "__len__") and not isinstance(v, str):
                v = list(v)
            try:
                json.dumps(v)
                out[p.identifier] = v
            except TypeError:
                pass
    return out


class MAYASKIN_OT_shelf_add_button(bpy.types.Operator):
    """Add the right-clicked operator button / selected script text to the current shelf"""
    bl_idname = "mayaskin.shelf_add_button"
    bl_label = "Add to Shelf"
    kind: bpy.props.EnumProperty(items=[('OP', "Operator", ""), ('SCRIPT', "Script", "")])

    def execute(self, context):
        tab = context.window_manager.mayaskin_shelf_tab
        if self.kind == 'OP':
            op = getattr(context, "button_operator", None)
            if op is None:
                return {'CANCELLED'}
            e = entry_from_op(_idname(op), op.bl_rna.name.removeprefix("Add "), _set_props(op))
        else:
            t = context.space_data.text
            if t is None:
                return {'CANCELLED'}
            code = selected_text(t) or t.as_string()
            e = {"label": code.strip().splitlines()[0][:24] if code.strip() else "Script", "icon_text": "PY", "python": code}
        add_entry(tab, e)
        self.report({'INFO'}, f"Added '{e['label']}' to shelf {tab}")
        return {'FINISHED'}


def _idname(op):
    """'MESH_OT_primitive_cube_add' -> 'mesh.primitive_cube_add'"""
    m, n = op.bl_rna.identifier.split("_OT_", 1)
    return f"{m.lower()}.{n}"


def selected_text(t):
    a, b = (t.current_line_index, t.current_character), (t.select_end_line_index, t.select_end_character)
    a, b = sorted((a, b))
    ls = [l.body for l in t.lines]
    if a == b:
        return ""
    if a[0] == b[0]:
        return ls[a[0]][a[1]:b[1]]
    return "\n".join([ls[a[0]][a[1]:]] + ls[a[0] + 1:b[0]] + [ls[b[0]][:b[1]]])


def _btn_menu(self, context):
    if getattr(context, "button_operator", None) is not None:
        self.layout.separator()
        self.layout.operator("mayaskin.shelf_add_button", text=f"Add to Shelf ({context.window_manager.mayaskin_shelf_tab})", icon='ADD').kind = 'OP'


def _text_menu(self, context):
    self.layout.separator()
    self.layout.operator("mayaskin.shelf_add_button", text="Add Selection to Shelf", icon='ADD').kind = 'SCRIPT'


def _text_header(self, context):
    """Header of the shelf area = Status Line (row above the shelf, as in Maya); other text editors unchanged."""
    if not is_shelf(context.area, context.screen):
        return _state["orig_text_header"](self, context)
    from .statusline import draw_status
    self.layout.row(align=True).template_header()
    draw_status(self.layout, context)


# ---- Shelf Editor (Windows > Settings/Preferences > Shelf Editor, shelf menu). Edits write shelves.json live. ----
_ed = {"btns": [], "icons": [], "loading": False, "msg": ""}


def _ed_btn(self):
    lst = _load().get(self.tab, [])
    i = int(self.sel) if self.sel.isdigit() else -1
    return (lst, i) if 0 <= i < len(lst) else (lst, -1)


def _tab_items(self, ctx):
    return _ITEMS


def _btn_items(self, ctx):
    lst = _load().get(self.tab, [])
    _ed["btns"] = [(str(i), ("---- separator ----" if b.get("separator") else b.get("label", "?")), "") for i, b in enumerate(lst)] or [("-", "(empty)", "")]
    return _ed["btns"]


def _icon_items(self, ctx):
    if not _ed["icons"]:
        _ed["icons"] = [("NONE", "(text label)", "")] + [(p.stem, p.stem, "") for p in sorted(ICON_DIR.glob("*.png"))]
    return _ed["icons"]


def _ed_load(self, ctx=None):
    lst, i = _ed_btn(self)
    b = lst[i] if i >= 0 else {}
    _ed["loading"] = True
    try:
        self.f_label, self.f_tip, self.f_icon_text = b.get("label", ""), b.get("tip", ""), b.get("icon_text", "")
        self.f_icon = b["icon"] if b.get("icon") and (ICON_DIR / (b["icon"] + ".png")).exists() else "NONE"
        self.f_kind = 'PYTHON' if "python" in b else 'OP'
        self.f_op, self.f_python = b.get("op", ""), b.get("python", "")
        self.f_props = json.dumps(b["props"]) if b.get("props") else ""
        _ed["msg"] = ""
    finally:
        _ed["loading"] = False


def _ed_tab(self, ctx):
    self.sel = "0"
    _ed_load(self)
    self.shelf_name = self.tab


def _ed_write(self, ctx=None):
    if _ed["loading"]:
        return
    lst, i = _ed_btn(self)
    if i < 0 or lst[i].get("separator"):
        return
    data = _load()
    b = data[self.tab][i]
    msg = ""
    b["label"] = self.f_label
    for k, v in (("tip", self.f_tip), ("icon_text", self.f_icon_text)):
        if v:
            b[k] = v
        else:
            b.pop(k, None)
    if self.f_icon != "NONE":
        b["icon"] = self.f_icon
    else:
        b.pop("icon", None)
        if not b.get("icon_text"):
            b["icon_text"] = (self.f_label[:2] or "?").upper()  # text-label buttons need some text
    if self.f_kind == 'OP':
        b.pop("python", None)
        if self.f_op and not op_exists(self.f_op):
            msg = "Unknown operator: " + self.f_op
        elif self.f_op:
            b["op"] = self.f_op
        if self.f_props.strip():
            try:
                pr = json.loads(self.f_props)
                assert isinstance(pr, dict)
                b["props"] = pr
            except Exception:
                msg = msg or "Props must be a JSON object"
        else:
            b["props"] = {}
    else:
        b.pop("op", None)
        b.pop("props", None)
        b["python"] = self.f_python
    _ed["msg"] = msg
    _save(data)
    _redraw_all()


def _redraw_all():
    wm = bpy.context.window_manager
    for w in wm.windows:
        for a in w.screen.areas:
            a.tag_redraw()


def _ed_act(self, ctx):
    for name in [k for k in ("new", "rename", "delete", "tab_up", "tab_down", "b_new", "b_up", "b_down", "b_del") if getattr(self, k)]:
        setattr(self, name, False)
        data = _load()
        lst, i = _ed_btn(self)
        if name == "new":
            if new_shelf(self.shelf_name):
                self.tab = self.shelf_name
        elif name == "rename":
            if rename_shelf(self.tab, self.shelf_name):
                self.tab = self.shelf_name
        elif name == "delete":
            if delete_shelf(self.tab):
                self.tab = next(iter(_load()))
        elif name in ("tab_up", "tab_down"):
            keys = list(data)
            j = keys.index(self.tab) + (-1 if name == "tab_up" else 1)
            if 0 <= j < len(keys):
                keys.insert(j, keys.pop(keys.index(self.tab)))
                _save({k: data[k] for k in keys})
        elif name == "b_new":
            data[self.tab].append({"label": "New Button", "icon_text": "NB", "op": "screen.repeat_last"})
            _save(data)
            self.sel = str(len(data[self.tab]) - 1)
        elif i >= 0 and name == "b_del":
            delete_button(self.tab, i)
            self.sel = str(max(i - 1, 0))
        elif i >= 0 and name in ("b_up", "b_down"):
            if move_button(self.tab, i, i - 1 if name == "b_up" else i + 2):
                self.sel = str(i + (-1 if name == "b_up" else 1))
        wm = bpy.context.window_manager
        if self.tab in _load():
            wm.mayaskin_shelf_tab = self.tab
        _ed_tab(self, ctx) if name in ("new", "rename", "delete") else _ed_load(self)
    _redraw_all()


class MAYASKIN_OT_shelf_editor(bpy.types.Operator):
    """Maya-style Shelf Editor: add, rename, reorder shelves and edit their buttons (changes are saved to shelves.json)"""
    bl_idname = "mayaskin.shelf_editor"
    bl_label = "Shelf Editor"
    bl_options = {'INTERNAL'}

    tab: EnumProperty(name="Shelf", items=_tab_items, update=_ed_tab)
    sel: bpy.props.EnumProperty(name="Button", items=_btn_items, update=lambda s, c: _ed_load(s))
    shelf_name: bpy.props.StringProperty(name="Name")
    f_label: bpy.props.StringProperty(name="Label", update=_ed_write)
    f_tip: bpy.props.StringProperty(name="Annotation", update=_ed_write)
    f_icon: bpy.props.EnumProperty(name="Icon", items=_icon_items, update=_ed_write)
    f_icon_text: bpy.props.StringProperty(name="Icon Text", update=_ed_write)
    f_kind: bpy.props.EnumProperty(name="Command Type", items=[('OP', "Operator", ""), ('PYTHON', "Python", "")], update=_ed_write)
    f_op: bpy.props.StringProperty(name="Operator", update=_ed_write)
    f_props: bpy.props.StringProperty(name="Props (JSON)", update=_ed_write)
    f_python: bpy.props.StringProperty(name="Python", update=_ed_write)
    new: bpy.props.BoolProperty(update=_ed_act)
    rename: bpy.props.BoolProperty(update=_ed_act)
    delete: bpy.props.BoolProperty(update=_ed_act)
    tab_up: bpy.props.BoolProperty(update=_ed_act)
    tab_down: bpy.props.BoolProperty(update=_ed_act)
    b_new: bpy.props.BoolProperty(update=_ed_act)
    b_up: bpy.props.BoolProperty(update=_ed_act)
    b_down: bpy.props.BoolProperty(update=_ed_act)
    b_del: bpy.props.BoolProperty(update=_ed_act)

    def invoke(self, context, event):
        self.tab = context.window_manager.mayaskin_shelf_tab
        self.sel = "0"
        self.shelf_name = self.tab
        _ed_load(self)
        return context.window_manager.invoke_props_dialog(self, width=640, title="Shelf Editor", confirm_text="Close")

    def execute(self, context):
        return {'FINISHED'}

    def draw(self, context):
        lay = self.layout
        r = lay.row(align=True)
        r.prop(self, "tab", text="Shelf")
        r.prop(self, "tab_up", toggle=True, icon='TRIA_UP', text="")
        r.prop(self, "tab_down", toggle=True, icon='TRIA_DOWN', text="")
        r.prop(self, "delete", toggle=True, icon='X', text="")
        r = lay.row(align=True)
        r.prop(self, "shelf_name", text="Name")
        r.prop(self, "new", toggle=True, text="New")
        r.prop(self, "rename", toggle=True, text="Rename")
        lay.separator()
        split = lay.split(factor=0.4)
        col = split.column()
        bx = col.box().column(align=True)
        for ident, name, _ in _btn_items(self, context):
            if ident == "-":
                bx.label(text=name)
            else:
                bx.prop_enum(self, "sel", ident, text=name)
        r = col.row(align=True)
        r.prop(self, "b_new", toggle=True, icon='ADD', text="")
        r.prop(self, "b_up", toggle=True, icon='TRIA_UP', text="")
        r.prop(self, "b_down", toggle=True, icon='TRIA_DOWN', text="")
        r.prop(self, "b_del", toggle=True, icon='X', text="")
        col = split.column()
        lst, i = _ed_btn(self)
        if i < 0 or lst[i].get("separator"):
            col.label(text="Select a button" if i < 0 else "Separator")
            return
        for p in ("f_label", "f_tip", "f_icon", "f_icon_text"):
            col.prop(self, p)
        col.row().prop(self, "f_kind", expand=True)
        if self.f_kind == 'OP':
            col.prop(self, "f_op")
            col.prop(self, "f_props")
        elif "\n" in self.f_python.strip():
            col.label(text="Multi-line script: edit it in the Text Editor", icon='INFO')
        else:
            col.prop(self, "f_python")
        if _ed["msg"]:
            col.label(text=_ed["msg"], icon='ERROR')


_classes = (MAYASKIN_OT_shelf_editor, MAYASKIN_OT_shelf_run, MAYASKIN_OT_shelf_click, MAYASKIN_OT_shelf_hover, MAYASKIN_MT_shelf_menu, MAYASKIN_OT_shelf_add_last, MAYASKIN_OT_shelf_add_button,
            MAYASKIN_MT_shelf_ctx, MAYASKIN_OT_shelf_item, MAYASKIN_OT_shelf_rmb, MAYASKIN_OT_shelf_drag)


def register():
    for c in _classes:
        bpy.utils.register_class(c)
    _ITEMS[:] = [(t, t, "") for t in _load().keys()]
    bpy.types.UI_MT_button_context_menu.append(_btn_menu)
    bpy.types.TEXT_MT_context_menu.append(_text_menu)
    bpy.types.WindowManager.mayaskin_shelf_tab = EnumProperty(name="Shelf", items=_items)
    _state["orig_text_header"] = bpy.types.TEXT_HT_header.draw
    bpy.types.TEXT_HT_header.draw = _text_header
    if not bpy.app.background:
        _state["handle"] = bpy.types.SpaceTextEditor.draw_handler_add(_draw, (), 'WINDOW', 'POST_PIXEL')
    kc = bpy.context.window_manager.keyconfigs.addon
    if kc:
        km = kc.keymaps.new(name="Text", space_type='TEXT_EDITOR')
        _state["kmi"].append((km, km.keymap_items.new("mayaskin.shelf_click", 'LEFTMOUSE', 'PRESS')))
        _state["kmi"].append((km, km.keymap_items.new("mayaskin.shelf_hover", 'MOUSEMOVE', 'ANY')))
        _state["kmi"].append((km, km.keymap_items.new("mayaskin.shelf_rmb", 'RIGHTMOUSE', 'PRESS')))
        _state["kmi"].append((km, km.keymap_items.new("mayaskin.shelf_drag", 'MIDDLEMOUSE', 'PRESS')))
        km = kc.keymaps.new(name="Window", space_type='EMPTY', region_type='WINDOW')  # sees moves in every area: clears hover on leave
        _state["kmi"].append((km, km.keymap_items.new("mayaskin.shelf_hover", 'MOUSEMOVE', 'ANY')))


def unregister():
    bpy.types.UI_MT_button_context_menu.remove(_btn_menu)
    bpy.types.TEXT_MT_context_menu.remove(_text_menu)
    for km, kmi in _state["kmi"]:
        km.keymap_items.remove(kmi)
    _state["kmi"].clear()
    if _state["handle"]:
        bpy.types.SpaceTextEditor.draw_handler_remove(_state["handle"], 'WINDOW')
        _state["handle"] = None
    bpy.types.TEXT_HT_header.draw = _state["orig_text_header"]
    del bpy.types.WindowManager.mayaskin_shelf_tab
    for c in reversed(_classes):
        bpy.utils.unregister_class(c)
    _TEX.clear()
    _cache.clear()
    _HIT.clear()
