import copy
import itertools
import json
import os
import bpy
from .util import op_exists
from .util import load_config

# Module-level storage for registered keymaps and classes
_keymap_items = []
_classes = []
_cfg = None

_hit = {'valid': False, 'obj': None}  # object under the cursor at the last RMB press (set by mm_probe)


def _under_cursor(context, event):
    """Mesh object (or None) under the cursor, by ray cast."""
    from bpy_extras import view3d_utils
    r, rv = context.region, context.region_data
    if r is None or rv is None:
        return None
    co = (event.mouse_region_x, event.mouse_region_y)
    o = view3d_utils.region_2d_to_origin_3d(r, rv, co)
    d = view3d_utils.region_2d_to_vector_3d(r, rv, co)
    hit, _loc, _n, _i, ob, _m = context.scene.ray_cast(context.view_layer.depsgraph, o, d)
    return ob if hit else None


def context_key(trigger, context):
    """Menu variant for a trigger. rmb: over an object / empty space, object or component mode (Maya's hit-test;
    without a probe event, falls back to 'is the active object selected')."""
    ob = context.active_object
    if trigger == 'rmb':
        if _hit['valid']:
            over = _hit['obj'] is not None
        else:
            over = ob is not None and ob.select_get()
        if context.mode == 'EDIT_MESH':
            return 'edit' if over else 'empty_edit'
        return 'object' if over else 'empty'
    if trigger == 'shift_rmb':
        if not context.selected_objects:
            return 'create'
        if ob is not None and ob.type in {'CURVE', 'SURFACE'}:
            return 'curve'
        if context.mode != 'EDIT_MESH':
            return 'object'
        m = context.tool_settings.mesh_select_mode
        if sum(m) > 1:
            return 'multi'
        return 'vert' if m[0] else 'edge' if m[1] else 'face'
    return 'default'


_COMP = {'VERT': (True, False, False), 'EDGE': (False, True, False), 'FACE': (False, False, True),
         'UV': (False, False, True), 'VERTFACE': (True, False, True), 'MULTI': (True, True, True)}


class MAYASKIN_OT_mm_probe(bpy.types.Operator):
    """Record what is under the cursor for the RMB marking menu, then let the event through"""
    bl_idname = "mayaskin.mm_probe"
    bl_label = "Marking Menu Probe"

    def invoke(self, context, event):
        _hit['obj'] = _under_cursor(context, event)
        _hit['valid'] = True
        return {'FINISHED', 'PASS_THROUGH'}


class MAYASKIN_OT_component_mode(bpy.types.Operator):
    """Maya component mode on the object under the cursor: enters Edit Mode with the select mode, optionally a tool"""
    bl_idname = "mayaskin.component_mode"
    bl_label = "Component Mode"
    bl_options = {'REGISTER', 'UNDO'}
    type: bpy.props.EnumProperty(default='VERT', items=[
        (i, i.title(), '') for i in ('OBJECT', 'EDIT', 'VERT', 'EDGE', 'FACE', 'UV', 'VERTFACE', 'MULTI')])
    tool: bpy.props.StringProperty(default='')

    def execute(self, context):
        ob = _hit['obj'] or context.active_object
        if ob is None:
            return {'CANCELLED'}
        if ob is not context.active_object:
            if context.mode != 'OBJECT':
                bpy.ops.object.mode_set(mode='OBJECT')
            bpy.ops.object.select_all(action='DESELECT')
            ob.select_set(True)
            context.view_layer.objects.active = ob
        if self.type == 'OBJECT':
            if context.mode != 'OBJECT':
                bpy.ops.object.mode_set(mode='OBJECT')
            return {'FINISHED'}
        if context.mode == 'OBJECT':
            bpy.ops.object.mode_set(mode='EDIT')
        if ob.type == 'MESH' and self.type in _COMP:
            context.tool_settings.mesh_select_mode = _COMP[self.type]
        if self.tool:
            bpy.ops.wm.tool_set_by_id(name=self.tool)
        return {'FINISHED'}


def _draw_item(layout, item, context):
    """Draw a single item in the pie menu."""
    if 'op' in item:
        # Operator item
        try:
            op = layout.operator(item['op'], text=item['label'], icon=item.get('icon', 'NONE'))
        except Exception:
            return layout.label(text=item['label'])  # unknown operator idname (user edit)
        for k, v in item.get('props', {}).items():
            try:
                setattr(op, k, v)
            except Exception:
                pass  # user-edited props may not fit the operator
    elif 'prop' in item:
        # Property item
        # Resolve data path from context
        path = item['prop']
        owner_path, attr = path.rsplit('.', 1)
        owner = context
        for part in owner_path.split('.'):
            owner = getattr(owner, part, None)
            if owner is None:
                return
        layout.prop(owner, attr, text=item['label'])
    elif 'menu' in item:
        # Submenu item
        layout.menu(item['menu'], text=item['label'])
    else:
        # Fallback - separator or text
        layout.separator()

def _draw(self, context):
    """Draw the menu for the given trigger."""
    # Get the menu data for this trigger
    menu = _cfg['menus'][self.trigger].get(context_key(self.trigger, context))
    if menu is None:
        return

    # Create the pie menu
    pie = self.layout.menu_pie()

    # Draw items in compass order: W, E, S, N, NW, NE, SW, SE
    # Process each slot in compass order
    for slot in ('W','E','S','N','NW','NE','SW','SE'):
        if slot == 'S' and menu.get('list'):
            # Special handling for list items in the south slot
            col = pie.column()
            if menu.get('S'):  # compass item stays a normal pie button; overflow list boxed below (Maya)
                _draw_item(col, menu['S'], context)
            box = col.box()
            # Draw all list items
            for it in menu['list']:
                _draw_item(box, it, context)
        elif menu.get(slot):
            _draw_item(pie, menu[slot], context)
        else:
            pie.separator()

def _sub_draw(items):
    def draw(self, context):
        for i in items:
            _draw_item(self.layout, i, context)
    return draw


_SLOTS = ('N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW')
_src = {}      # effective menus (shipped + user overrides), 'sub' lists intact: what the editor edits and saves
_shipped = {}  # pristine shipped menus (Reset to default)
_subs = {}     # (trigger, ctx) -> submenu classes built for that menu
_ids = itertools.count()


def user_path():
    """User override file (env MAYASKIN_MM_USER wins, for tests)."""
    p = os.environ.get("MAYASKIN_MM_USER")
    if p:
        return p
    try:
        return os.path.join(bpy.utils.user_resource('CONFIG', create=True), "marking_menus_user.json")
    except Exception:
        return ""


def _valid_item(it):
    return isinstance(it, dict) and isinstance(it.get('label'), str) and all(_valid_item(x) for x in it.get('sub', []))


def _valid_menu(m):
    return (isinstance(m, dict) and all(k in _SLOTS or k == 'list' for k in m)
            and all(_valid_item(v) for k, v in m.items() if k != 'list')
            and isinstance(m.get('list', []), list) and all(_valid_item(i) for i in m.get('list', [])))


def load_user(path=None):
    """{trigger: {ctx: menu}} from the user file; missing / corrupt / unknown entries are ignored."""
    try:
        with open(path or user_path()) as f:
            raw = json.load(f)['menus']
        out = {t: {c: m for c, m in cs.items() if c in _shipped.get(t, {}) and _valid_menu(m)}
               for t, cs in raw.items() if t in _shipped}
        return {t: cs for t, cs in out.items() if cs}
    except Exception:
        return {}


def _build_menu(t, c):
    """Live menu = deep copy of _src with 'sub' items turned into registered submenu classes."""
    classes = _subs.pop((t, c), [])
    for cls in classes:
        try:
            bpy.utils.unregister_class(cls)
        except Exception:
            pass
        if cls in _classes:
            _classes.remove(cls)
    classes = _subs[(t, c)] = []

    def walk(it):
        if 'sub' in it:
            name = 'MAYASKIN_MT_mmsub_%d' % next(_ids)
            items = [walk(i) for i in it.pop('sub')]
            cls = type(name, (bpy.types.Menu,), {'bl_idname': name, 'bl_label': it['label'], 'draw': _sub_draw(items)})
            bpy.utils.register_class(cls)
            _classes.append(cls)
            classes.append(cls)
            it['menu'] = name
        return it
    m = copy.deepcopy(_src[t][c])
    for k, v in m.items():
        for it in (v if k == 'list' else [v]):
            walk(it)
    _cfg['menus'][t][c] = m


def get_menu(t, c):
    """Editable deep copy of the effective menu."""
    return copy.deepcopy(_src[t][c])


def is_modified(t, c):
    return _src[t][c] != _shipped[t][c]


def save_user(path=None):
    """Write every menu that differs from the shipped one (file removed when none do). Returns the count."""
    path = path or user_path()
    out = {t: {c: m for c, m in cs.items() if m != _shipped[t][c]} for t, cs in _src.items()}
    out = {t: cs for t, cs in out.items() if cs}
    if not out:
        if path and os.path.exists(path):
            os.remove(path)
        return 0
    with open(path, 'w') as f:
        json.dump({'menus': out}, f, indent=1)
    return sum(len(cs) for cs in out.values())


def apply_menu(t, c, menu, path=None):
    """Replace menu (t, c) live and persist the override file."""
    if not _valid_menu(menu):
        raise ValueError("invalid marking menu")
    _src[t][c] = copy.deepcopy(menu)
    _build_menu(t, c)
    return save_user(path)


def reset_menu(t, c, path=None):
    """Back to the shipped menu, live, and drop its override."""
    return apply_menu(t, c, _shipped[t][c], path)


def register():
    """Register the marking menus."""
    global _cfg
    _cfg = load_config('marking_menus.json')
    _hit.update(valid=False, obj=None)
    for c in (MAYASKIN_OT_mm_probe, MAYASKIN_OT_component_mode, MAYASKIN_OT_mm_editor):
        bpy.utils.register_class(c)
        _classes.append(c)
    _shipped.clear()
    _shipped.update(copy.deepcopy(_cfg['menus']))
    for t, cs in load_user().items():
        _cfg['menus'][t].update(cs)
    _src.clear()
    _src.update(copy.deepcopy(_cfg['menus']))
    _subs.clear()
    for t, cs in _src.items():
        for c in cs:
            _build_menu(t, c)

    # Process triggers
    for trigger_name in _cfg['triggers']:
        # Create the menu class dynamically
        cls = type('MAYASKIN_MT_mm_' + trigger_name, (bpy.types.Menu,), {
            'bl_idname': 'MAYASKIN_MT_mm_' + trigger_name,
            'bl_label': _cfg['triggers'][trigger_name].get('title', ' '),  # Maya marking menus have no title
            'trigger': trigger_name,
            'draw': _draw
        })

        # Register the class
        bpy.utils.register_class(cls)
        _classes.append(cls)

        # Set up keymaps
        kc = bpy.context.window_manager.keyconfigs.addon
        if kc is None:
            continue

        trigger_data = _cfg['triggers'][trigger_name]
        for keymap_data in trigger_data['keymaps']:
            km = kc.keymaps.new(name=keymap_data['name'], space_type=keymap_data['space_type'])
            # Build the arguments for keymap_items.new
            args = {
                'type': trigger_data['type'],
                'value': 'PRESS',
                'shift': trigger_data.get('shift', False),
                'ctrl': trigger_data.get('ctrl', False),
            }
            # Only add key_modifier if it's set
            if trigger_data.get('key_modifier'):
                args['key_modifier'] = trigger_data['key_modifier']

            kmi = km.keymap_items.new('wm.call_menu_pie', **args)
            kmi.properties.name = 'MAYASKIN_MT_mm_' + trigger_name
            _keymap_items.append((km, kmi))
            if trigger_name == 'rmb':
                # hit-test before the pie opens; PASS_THROUGH lets the pie item see the same event.
                # Added AFTER the pie item: the user keyconfig merge reverses addon item order (verified in 5.2).
                _keymap_items.append((km, km.keymap_items.new('mayaskin.mm_probe', **args)))

def unregister():
    """Unregister the marking menus."""
    # Unregister keymap items
    for km, kmi in _keymap_items:
        try:
            km.keymap_items.remove(kmi)
        except Exception:
            pass  # Item might already be removed
    _keymap_items.clear()

    # Unregister classes
    for cls in _classes:
        try:
            bpy.utils.unregister_class(cls)
        except Exception:
            pass  # Class might not be registered
    _classes.clear()
    _subs.clear()


# ---- Marking Menu Editor (Windows > Settings/Preferences > Marking Menu Editor) ----
_TRIG = {'rmb': 'RMB', 'shift_rmb': 'Shift+RMB', 'ctrl_rmb': 'Ctrl+RMB', 'ctrl_shift_rmb': 'Ctrl+Shift+RMB',
         'w_lmb': 'W+LMB', 'e_lmb': 'E+LMB', 'r_lmb': 'R+LMB', 'q_lmb': 'Q+LMB', 'a_lmb': 'A+LMB', 'h_lmb': 'H+LMB',
         'u_lmb': 'U+LMB', 'hb_c': 'Hotbox Center', 'hb_n': 'Hotbox North', 'hb_e': 'Hotbox East',
         'hb_s': 'Hotbox South', 'hb_w': 'Hotbox West'}
_CTX = {'object': 'over object', 'edit': 'over object (component mode)', 'empty': 'empty space',
        'empty_edit': 'empty space (component mode)', 'create': 'nothing selected', 'curve': 'curve',
        'vert': 'vertex', 'edge': 'edge', 'face': 'face', 'multi': 'multi component', 'default': ''}
_ed = {"drafts": {}, "items": [], "slots": [], "loading": False, "msg": ""}  # drafts: (t, c) -> menu being edited


def menu_name(t, c):
    return (_TRIG.get(t, t) + " " + _CTX.get(c, c)).strip()


def _key(self):
    t, _, c = self.menu.partition("/")
    return t, c


def _draft(self):
    k = _key(self)
    if k not in _ed["drafts"]:
        _ed["drafts"][k] = get_menu(*k)
    return _ed["drafts"][k]


def _menu_items(self, ctx):
    _ed["items"] = [("%s/%s" % (t, c), menu_name(t, c) + (" *" if is_modified(t, c) else ""), "")
                    for t, cs in _src.items() for c in cs] or [("-", "(none)", "")]
    return _ed["items"]


def _slot_items(self, ctx):
    n = len(_draft(self).get('list', [])) if "/" in self.menu else 0
    _ed["slots"] = [(s, s, "") for s in _SLOTS] + [("L%d" % i, "List %d" % (i + 1), "") for i in range(n)]
    return _ed["slots"]


def _cur(self):
    """(container, key) of the selected slot inside the draft menu."""
    m = _draft(self)
    if self.slot.startswith("L"):
        i = int(self.slot[1:])
        return (m['list'], i) if i < len(m.get('list', [])) else (None, None)
    return m, self.slot


def _load_fields(self, ctx=None):
    _ed["loading"] = True
    try:
        box, k = _cur(self)
        it = box[k] if box is not None and (not isinstance(box, dict) or k in box) else None
        self.f_label = it.get('label', '') if it else ''
        self.f_op = it.get('op', '') if it else ''
        self.f_props = json.dumps(it['props']) if it and it.get('props') else ''
        _ed["msg"] = ""
    finally:
        _ed["loading"] = False


def _fields_changed(self, ctx=None):
    if _ed["loading"]:
        return
    box, k = _cur(self)
    if box is None:
        return
    msg = ""
    if not self.f_op and not self.f_label:
        if isinstance(box, dict):
            box.pop(k, None)  # empty slot
        _ed["msg"] = ""
        return
    it = (box.get(k) if isinstance(box, dict) else box[k]) or {}
    if self.f_op != it.get('op', ''):  # typing an operator turns submenu / property items into operator items
        for x in ('sub', 'menu', 'prop'):
            it.pop(x, None)
    it['label'] = self.f_label or self.f_op
    if self.f_op:
        if not op_exists(self.f_op):
            msg = "Unknown operator: " + self.f_op
        else:
            it['op'] = self.f_op
    if self.f_props.strip():
        try:
            pr = json.loads(self.f_props)
            assert isinstance(pr, dict)
            it['props'] = pr
        except Exception:
            msg = msg or "Props must be a JSON object, e.g. {\"type\": \"EDGE\"}"
    else:
        it.pop('props', None)
    if 'op' not in it and not any(x in it for x in ('sub', 'menu', 'prop')):
        it['op'] = 'screen.repeat_last'
    box[k] = it
    _ed["msg"] = msg


def _menu_changed(self, ctx):
    self.slot = 'N'
    _load_fields(self)


def _flag(fn):
    """BoolProperty update that runs fn(self) once and untoggles itself."""
    def upd(self, ctx):
        for name in [k for k in ("add", "remove", "reset") if getattr(self, k)]:
            setattr(self, name, False)
            fn(self, name)
    return upd


def _do(self, name):
    m = _draft(self)
    if name == "add":
        m.setdefault('list', []).append({'label': 'New Item', 'op': 'screen.repeat_last'})
        self.slot = "L%d" % (len(m['list']) - 1)
    elif name == "remove" and self.slot.startswith("L"):
        i = int(self.slot[1:])
        if i < len(m.get('list', [])):
            m['list'].pop(i)
        self.slot = 'N'
    elif name == "reset":
        t, c = _key(self)
        _ed["drafts"].pop((t, c), None)
        reset_menu(t, c)
        self.slot = 'N'
    _load_fields(self)


class MAYASKIN_OT_mm_editor(bpy.types.Operator):
    """Maya-style Marking Menu Editor: edit the compass slots of every marking menu"""
    bl_idname = "mayaskin.marking_menu_editor"
    bl_label = "Marking Menu Editor"
    bl_options = {'INTERNAL'}

    menu: bpy.props.EnumProperty(name="Menu", items=_menu_items, update=_menu_changed)
    slot: bpy.props.EnumProperty(name="Slot", items=_slot_items, update=lambda s, c: _load_fields(s))
    f_label: bpy.props.StringProperty(name="Label", update=_fields_changed)
    f_op: bpy.props.StringProperty(name="Operator", update=_fields_changed)
    f_props: bpy.props.StringProperty(name="Props (JSON)", update=_fields_changed)
    add: bpy.props.BoolProperty(name="Add Overflow Item", update=_flag(_do))
    remove: bpy.props.BoolProperty(name="Remove Overflow Item", update=_flag(_do))
    reset: bpy.props.BoolProperty(name="Reset to Default", update=_flag(_do))
    pick: bpy.props.BoolProperty(name="Pick from Last Command", update=lambda s, c: _pick(s))

    def invoke(self, context, event):
        _ed["drafts"].clear()
        self.menu = "rmb/object"
        _load_fields(self)
        return context.window_manager.invoke_props_dialog(self, width=680, title="Marking Menu Editor", confirm_text="Save")

    def execute(self, context):
        n = 0
        for (t, c), m in list(_ed["drafts"].items()):
            if m != _src[t][c]:
                n += 1
                apply_menu(t, c, m)
        _ed["drafts"].clear()
        self.report({'INFO'}, f"Marking menus saved ({n} changed)")
        return {'FINISHED'}

    def cancel(self, context):
        _ed["drafts"].clear()

    def draw(self, context):
        lay = self.layout
        t, c = _key(self)
        m = _draft(self)
        lay.prop(self, "menu", text="Menu")
        lay.separator()
        grid = lay.column(align=True)
        for rowslots in (('NW', 'N', 'NE'), ('W', None, 'E'), ('SW', 'S', 'SE')):
            r = grid.row(align=True)
            r.scale_y = 1.6
            for s in rowslots:
                if s is None:
                    r.label(text="(" + _TRIG.get(t, t) + ")", icon='DOT')
                    continue
                it = m.get(s)
                r.prop_enum(self, "slot", s, text=(it['label'] if it else "-") + "  [" + s + "]")
        lay.separator()
        lst = m.get('list', [])
        box = lay.box()
        box.label(text="Overflow list")
        col = box.column(align=True)
        for i, it in enumerate(lst):
            col.prop_enum(self, "slot", "L%d" % i, text=it['label'])
        if not lst:
            col.label(text="(empty)")
        r = box.row(align=True)
        r.prop(self, "add", toggle=True, icon='ADD', text="Add Item")
        r.prop(self, "remove", toggle=True, icon='REMOVE', text="Remove Item")
        lay.separator()
        box = lay.box()
        box.label(text="Slot " + self.slot)
        box.prop(self, "f_label")
        r = box.row(align=True)
        r.prop(self, "f_op")
        r.prop(self, "pick", toggle=True, text="Pick from Last Command", icon='EYEDROPPER')
        box.prop(self, "f_props")
        b, k = _cur(self)
        it = (b.get(k) if isinstance(b, dict) else b[k]) if b is not None else None
        if it and ('sub' in it or 'menu' in it):
            box.label(text="Submenu item: typing an operator replaces it", icon='INFO')
        if _ed["msg"]:
            box.label(text=_ed["msg"], icon='ERROR')
        r = lay.row()
        r.enabled = is_modified(t, c) or (t, c) in _ed["drafts"]
        r.prop(self, "reset", toggle=True, icon='LOOP_BACK', text="Reset to Default")


def _pick(self):
    if not self.pick:
        return
    self.pick = False
    ops = [o for o in bpy.context.window_manager.operators if not o.bl_idname.startswith("MAYASKIN_OT_mm_")]
    if not ops:
        _ed["msg"] = "No command has been run yet"
        return
    from .shelf import _set_props
    o = ops[-1]
    mod, _, name = o.bl_rna.identifier.partition("_OT_")
    _ed["loading"] = True
    self.f_op = f"{mod.lower()}.{name}"
    self.f_props = json.dumps(_set_props(o)) if _set_props(o) else ""
    if not self.f_label:
        self.f_label = o.bl_label or name
    _ed["loading"] = False
    _fields_changed(self)
