import json
import os
import sys
import bpy
from bpy.app.handlers import persistent
from .util import load_config

_SPACES = {"Graph Editor": "GRAPH_EDITOR", "Dopesheet": "DOPESHEET_EDITOR", "Node Editor": "NODE_EDITOR", "Image": "IMAGE_EDITOR", "UV Editor": "IMAGE_EDITOR"}
_items = []  # (keymap, item) added to the addon keyconfig
_entries = []  # {"km","kmi","uid","default","cat","label"} per registered item (Hotkey Editor)
_mirrors = []  # Cmd twins of Ctrl keyboard items
_last = {"tool": None}
# macOS owns these Cmd combos (quit/hide/minimize/app switch/Spotlight/window cycle): never mirror them
_MAC_RESERVED = {"Q", "H", "M", "TAB", "SPACE", "ACCENT_GRAVE"}
# Maya's Y skips Q/W/E/R tools
_QWER = ("builtin.select", "builtin.move", "builtin.rotate", "builtin.scale")


def _active_tool_id():
    ctx = bpy.context
    ws = ctx.workspace
    if ws is None:
        return None
    t = ws.tools.from_space_view3d_mode(ctx.mode, create=False)
    return t.idname if t else None


def _poll():
    try:
        tid = _active_tool_id()
        if tid and not tid.startswith(_QWER):
            _last["tool"] = tid
    except Exception:
        pass
    return 0.5


_MAYA_TOOLS = ("builtin.select_box", "builtin.move", "builtin.rotate", "builtin.scale")
_mode = {"prev": None}
_owner = object()


def _carry_tool():
    """Maya keeps the current Q/W/E/R tool across object/component mode switches."""
    ctx = bpy.context
    prev, cur = _mode["prev"], ctx.mode
    _mode["prev"] = cur
    try:
        ws = ctx.workspace
        if prev is None or prev == cur or ws is None or not cur.startswith(('OBJECT', 'EDIT', 'POSE')):  # paint/sculpt modes have no Maya tools
            return None
        old = ws.tools.from_space_view3d_mode(prev, create=False)
        new = ws.tools.from_space_view3d_mode(cur, create=False)
        if old is None or old.idname not in _MAYA_TOOLS or (new and new.idname == old.idname):
            return None
        for w in ctx.window_manager.windows:
            for a in w.screen.areas:
                if a.type == 'VIEW_3D':
                    with ctx.temp_override(window=w, area=a, region=next(r for r in a.regions if r.type == 'WINDOW')):
                        bpy.ops.wm.tool_set_by_id(name=old.idname)
                    return None
    except Exception:
        pass
    return None


def _on_mode():
    if not bpy.app.timers.is_registered(_carry_tool):
        bpy.app.timers.register(_carry_tool, first_interval=0.0)


@persistent
def _subscribe(*_):
    bpy.msgbus.subscribe_rna(key=(bpy.types.Object, "mode"), owner=_owner, args=(), notify=_on_mode)
    _mode["prev"] = getattr(bpy.context, "mode", None)  # restricted context at startup


class MAYASKIN_OT_last_tool(bpy.types.Operator):
    """Re-activate the last tool that was not Select/Move/Rotate/Scale"""
    bl_idname = "mayaskin.last_tool"
    bl_label = "Last Tool"

    def execute(self, context):
        if not _last["tool"]:
            self.report({'INFO'}, "No previous tool")
            return {'CANCELLED'}
        return bpy.ops.wm.tool_set_by_id(name=_last["tool"])


_FIELDS = ("type", "value", "ctrl", "shift", "alt", "oskey")


def user_path():
    """User hotkey override file (env MAYASKIN_HOTKEYS_USER wins, for tests)."""
    p = os.environ.get("MAYASKIN_HOTKEYS_USER")
    if p:
        return p
    try:
        return os.path.join(bpy.utils.user_resource('CONFIG', create=True), "maya_skin_hotkeys_user.json")
    except Exception:
        return ""


def load_overrides(path=None):
    """{uid: {field: value}} from the user file; {} if missing/corrupt (never raises)."""
    try:
        d = json.loads(open(path or user_path()).read())["items"]
        return {u: v for u, v in d.items() if isinstance(v, dict)}
    except Exception:
        return {}


def save_overrides(entries, path=None):
    """Write only items whose combo differs from the shipped default. Returns count written."""
    out = {e["uid"]: dict(zip(_FIELDS, combo(e["kmi"]))) for e in entries if combo(e["kmi"]) != e["default"]}
    path = path or user_path()
    if not out:
        if os.path.exists(path):
            os.remove(path)
        return 0
    with open(path, "w") as f:
        json.dump({"version": 1, "items": out}, f, indent=1)
    return len(out)


def combo(kmi):
    return (kmi.type, kmi.value, bool(kmi.ctrl), bool(kmi.shift), bool(kmi.alt), bool(kmi.oskey))


def apply_combo(kmi, vals):
    """Set kmi fields from a dict or tuple; invalid values are skipped."""
    if not isinstance(vals, dict):
        vals = dict(zip(_FIELDS, vals))
    for f in _FIELDS:
        if f in vals:
            try:
                setattr(kmi, f, vals[f])
            except Exception:
                pass


def find_conflict(entries, entry):
    """First other enabled entry in the same keymap with the same key combo, else None."""
    c = combo(entry["kmi"])
    for e in entries:
        k = e["kmi"]
        if e is not entry and e["km"].name == entry["km"].name and k.active and combo(k) == c:
            return e
    return None


def restore(entry):
    apply_combo(entry["kmi"], entry["default"])


def _is_mouse(t):
    return t.endswith("MOUSE") or t.startswith("WHEEL") or t.startswith("TRACKPAD")


def _sync_mirrors():
    """(Re)build Cmd twins of Ctrl keyboard items according to the add-on preference."""
    for km, kmi in _mirrors:
        km.keymap_items.remove(kmi)
    _mirrors.clear()
    if not MAYASKIN_AP.mirror_on():
        return
    for km, kmi in _items:
        if kmi.ctrl and not kmi.oskey and not _is_mouse(kmi.type) and kmi.type not in _MAC_RESERVED:
            twin = km.keymap_items.new(kmi.idname, kmi.type, kmi.value, ctrl=False, oskey=True, shift=kmi.shift, alt=kmi.alt)
            for k in kmi.properties.keys():
                try:
                    setattr(twin.properties, k, getattr(kmi.properties, k))
                except Exception:
                    pass
            _mirrors.append((km, twin))


class MAYASKIN_AP(bpy.types.AddonPreferences):
    bl_idname = __package__.split(".")[0]
    mac_cmd_mirror: bpy.props.BoolProperty(
        name="Mirror Ctrl hotkeys to Cmd", default=sys.platform == "darwin",
        description="Maya on macOS uses Cmd where Windows uses Ctrl for keyboard shortcuts (mouse gestures keep Ctrl)",
        update=lambda self, ctx: _sync_mirrors())

    @staticmethod
    def mirror_on():
        try:
            return bpy.context.preferences.addons[MAYASKIN_AP.bl_idname].preferences.mac_cmd_mirror
        except Exception:  # add-on not enabled via preferences (tests, --python): use the platform default
            return sys.platform == "darwin"

    def draw(self, context):
        self.layout.prop(self, "mac_cmd_mirror")


def register():
    bpy.utils.register_class(MAYASKIN_OT_last_tool)
    bpy.utils.register_class(MAYASKIN_AP)
    if not bpy.app.background:
        bpy.app.timers.register(_poll, persistent=True)
        _subscribe()
        bpy.app.handlers.load_post.append(_subscribe)
        for p in bpy.utils.preset_paths("keyconfig") + [os.path.join(
                bpy.utils.resource_path('LOCAL'), "scripts", "presets", "keyconfig")]:
            f = os.path.join(p, "Industry_Compatible.py")
            if os.path.exists(f):
                bpy.ops.preferences.keyconfig_activate(filepath=f)
                break
    kc = bpy.context.window_manager.keyconfigs.addon
    if kc is None:  # background mode
        return
    user = load_overrides()
    for d in load_config("keymap.json"):
        for name in ([d["keymap"]] if isinstance(d["keymap"], str) else d["keymap"]):  # one entry may bind several keymaps
            km = kc.keymaps.new(name, space_type="VIEW_3D" if name.startswith("3D View") else _SPACES.get(name, "EMPTY"), region_type="WINDOW")
            kmi = km.keymap_items.new(d["idname"], d["type"], d.get("value", "PRESS"),
                                      ctrl=d.get("ctrl", False), shift=d.get("shift", False), alt=d.get("alt", False))
            for k, v in d.get("properties", {}).items():
                try:
                    setattr(kmi.properties, k, set(v) if isinstance(v, list) else v)  # JSON list -> enum-flag set
                except AttributeError:  # operator from another module not registered (yet)
                    pass
            _items.append((km, kmi))
            try:
                uid = f'{name}|{d["idname"]}|{json.dumps(d.get("properties", {}), sort_keys=True)}|{combo(kmi)}'
                _entries.append({"km": km, "kmi": kmi, "uid": uid, "default": combo(kmi), "cat": d.get("category"), "label": d.get("label")})
                if uid in user:
                    apply_combo(kmi, user[uid])
            except Exception:
                pass
    _sync_mirrors()


def unregister():
    bpy.msgbus.clear_by_owner(_owner)
    if _subscribe in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_subscribe)
    if bpy.app.timers.is_registered(_carry_tool):
        bpy.app.timers.unregister(_carry_tool)
    if bpy.app.timers.is_registered(_poll):
        bpy.app.timers.unregister(_poll)
    for km, kmi in _mirrors + _items:
        km.keymap_items.remove(kmi)
    _mirrors.clear()
    _items.clear()
    _entries.clear()
    bpy.utils.unregister_class(MAYASKIN_AP)
    bpy.utils.unregister_class(MAYASKIN_OT_last_tool)
