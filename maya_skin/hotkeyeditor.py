import bpy
from . import keymap as km_mod

CATS = ["Edit", "Display", "Selection", "Modify", "Animation", "Windows", "Tools", "Other"]
PAGE = 14
_cache = {"rows": [], "items": []}  # keep enum item strings alive


def category(e):
    """Maya-style category: JSON "category" if present, else heuristics on keymap name + operator idname."""
    if e.get("cat") in CATS:
        return e["cat"]
    i, km = e["kmi"].idname, e["km"].name
    if km in ("Graph Editor", "Dopesheet", "Frames") or any(s in i for s in ("frame_", "keyframe", "animation_play", "anim_")):
        return "Animation"
    if "select" in i and "tool" not in i and "hide" not in i:
        return "Selection"
    if any(s in i for s in ("toggle_shading", "view_", "smooth_preview", "localview", "background", "zoom", "pan_zoom", "walk", "node_view", "view3d.")):
        return "Display"
    if any(s in i for s in ("menu_set", "screen_full_area", "editor", "search_single_menu")):
        return "Windows"
    if any(s in i for s in ("tool", "hold", "transform", "mode_set", "context_toggle")):
        return "Tools"
    if any(s in i for s in ("parent", "group", "duplicate")):
        return "Modify"
    if any(s in i for s in ("undo", "redo", "repeat", "hide", "reveal")):
        return "Edit"
    return "Other"


def label(e):
    if e.get("label"):
        return e["label"]
    k = e["kmi"]
    try:
        mod, name = k.idname.split(".")
        n = getattr(getattr(bpy.ops, mod), name).get_rna_type().name
    except Exception:
        n = k.idname
    try:
        props = {p: getattr(k.properties, p) for p in k.properties.keys()}
    except Exception:
        props = {}
    if k.idname == "wm.tool_set_by_id":
        return "Tool: " + str(props.get("name", "")).split(".")[-1].replace("_", " ").title()
    vals = [str(set(v)) if not isinstance(v, (str, int, float, bool)) else str(v) for v in props.values()]
    return f"{n} ({', '.join(vals)})" if vals else n


def key_text(kmi):
    try:
        key = kmi.bl_rna.properties["type"].enum_items[kmi.type].name
    except Exception:
        key = kmi.type
    mods = [m for m, on in (("Ctrl", kmi.ctrl), ("Shift", kmi.shift), ("Alt", kmi.alt), ("Cmd", kmi.oskey)) if on]
    return "+".join(mods + [key])


def hotkey_text(e):
    t = key_text(e["kmi"])
    k = e["kmi"]
    if any(m is k or (m.type == k.type and m.idname == k.idname and m.oskey and m.shift == k.shift and m.alt == k.alt
                      and m.properties.keys() == k.properties.keys()) for _, m in km_mod._mirrors if m.idname == k.idname and m.type == k.type):
        t += f"  (⌘{key_text(k).split('+')[-1]})"
    return t


def filtered(search="", cat="ALL"):
    s = search.lower().strip()
    out = []
    for e in km_mod._entries:
        if cat != "ALL" and category(e) != cat:
            continue
        if s and not any(s in x.lower() for x in (label(e), key_text(e["kmi"]), e["km"].name, e["kmi"].idname)):
            continue
        out.append(e)
    return out


def _sel_items(self, ctx):
    rows = filtered(self.search, self.category)
    pg = rows[(self.page - 1) * PAGE:self.page * PAGE]
    _cache["rows"] = rows
    _cache["items"] = [(str(km_mod._entries.index(e)), label(e), "") for e in pg] or [("-1", "(none)", "")]
    return _cache["items"]


def _reset_sel(self, ctx):
    self.page = 1


def _restore_one(self, ctx):
    if self.restore_sel:
        self.restore_sel = False
        try:
            km_mod.restore(km_mod._entries[int(self.sel)])
            km_mod._sync_mirrors()
        except Exception:
            pass


def _restore_all(self, ctx):
    if self.restore_all:
        self.restore_all = False
        for e in km_mod._entries:
            km_mod.restore(e)
        km_mod._sync_mirrors()


class MAYASKIN_OT_hotkey_editor(bpy.types.Operator):
    """Maya-style Hotkey Editor: browse, rebind and save the Maya hotkeys"""
    bl_idname = "mayaskin.hotkey_editor"
    bl_label = "Hotkey Editor"
    bl_options = {'INTERNAL'}

    search: bpy.props.StringProperty(name="Search", options={'TEXTEDIT_UPDATE'}, update=_reset_sel)
    category: bpy.props.EnumProperty(name="Category", items=[("ALL", "All", "")] + [(c, c, "") for c in CATS], update=_reset_sel)
    page: bpy.props.IntProperty(name="Page", default=1, min=1)
    sel: bpy.props.EnumProperty(name="Selected", items=_sel_items)
    restore_sel: bpy.props.BoolProperty(name="Restore Default", update=_restore_one)
    restore_all: bpy.props.BoolProperty(name="Restore All", update=_restore_all)

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self, width=900, title="Hotkey Editor", confirm_text="Save")

    def execute(self, context):
        km_mod._sync_mirrors()
        n = km_mod.save_overrides(km_mod._entries)
        self.report({'INFO'}, f"Hotkeys saved ({n} custom)")
        return {'FINISHED'}

    def cancel(self, context):
        km_mod._sync_mirrors()  # live edits stay until restart unless saved; keep Cmd twins in step

    def draw(self, context):
        lay = self.layout
        r = lay.row(align=True)
        r.prop(self, "search", icon='VIEWZOOM', text="")
        r.prop(self, "category", text="")
        if not km_mod._entries:
            lay.label(text="No hotkeys registered (add-on keymap unavailable)")
            return
        # enum items are built lazily by Blender; touch them so _cache is fresh
        _sel_items(self, context)
        rows = _cache["rows"]
        pages = max(1, -(-len(rows) // PAGE))
        self.page = min(self.page, pages)
        r.prop(self, "page", text=f"Page (of {pages})")
        lay.separator()
        h = lay.split(factor=0.5)
        h.label(text="Command")
        h = h.split(factor=0.5)
        h.label(text="Hotkey")
        h.label(text="Keymap")
        col = lay.column(align=True)
        for ident, name, _ in _cache["items"]:
            if ident == "-1":
                col.label(text="No matching hotkeys")
                continue
            e = km_mod._entries[int(ident)]
            s = col.split(factor=0.5, align=True)
            s.prop_enum(self, "sel", ident, text=name)
            s = s.split(factor=0.5, align=True)
            s.label(text=hotkey_text(e) + ("  *" if km_mod.combo(e["kmi"]) != e["default"] else ""))
            s.label(text=e["km"].name)
        lay.separator()
        try:
            e = km_mod._entries[int(self.sel)]
        except Exception:
            return
        k = e["kmi"]
        box = lay.box()
        box.label(text=f"{label(e)}   [{e['km'].name}]   default: {key_text_of(e)}")
        r = box.row(align=True)
        r.prop(k, "type", full_event=True, text="Press a key")
        r.prop(k, "value", text="")
        r = box.row(align=True)
        for p in ("ctrl", "shift", "alt", "oskey"):
            r.prop(k, p, toggle=True, text={"oskey": "Cmd"}.get(p, p.title()))
        c = km_mod.find_conflict(km_mod._entries, e)
        if c:
            box.label(text=f"Conflict: {key_text(k)} is already assigned to \"{label(c)}\" in {c['km'].name}", icon='ERROR')
        r = box.row()
        r.prop(self, "restore_sel", toggle=True, text="Restore Default")
        r.prop(self, "restore_all", toggle=True, text="Restore All")


def key_text_of(e):
    class _K:  # default combo rendered like a live item
        pass
    k = _K()
    k.type, k.value, k.ctrl, k.shift, k.alt, k.oskey = e["default"]
    k.bl_rna = e["kmi"].bl_rna
    return key_text(k)


def register():
    bpy.utils.register_class(MAYASKIN_OT_hotkey_editor)


def unregister():
    bpy.utils.unregister_class(MAYASKIN_OT_hotkey_editor)
