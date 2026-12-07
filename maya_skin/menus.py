"""Maya-style Topbar menus built from config/menusets.json."""
import json
import re
import bpy
from mathutils import Matrix
from bpy.props import EnumProperty, FloatVectorProperty, StringProperty
from .util import load_config

_PROP = "mayaskin_menu_set"
_classes = []        # every class we registered
_orig_draw = None
_orig_bar = None
_cfg = {}


def _cls_name(*parts):
    return "MAYASKIN_MT_" + re.sub(r"\W+", "_", "_".join(parts)).strip("_")


def _set_props(op, props):
    for k, v in props.items():
        try:
            setattr(op, k, v)
        except (AttributeError, TypeError):
            pass


# Maya runs component ops from object mode on the selection: ops of these modules get routed through
# mayaskin.menu_run, which switches to the needed mode first (mode, object types).
_MODE_OF = {"mesh": ("EDIT", {"MESH"}), "uv": ("EDIT", {"MESH"}), "curve": ("EDIT", {"CURVE", "SURFACE"}),
            "armature": ("EDIT", {"ARMATURE"}), "pose": ("POSE", {"ARMATURE"})}


def _needs_mode(idname):
    mod, name = idname.split(".")
    if idname in ("mayaskin.poly_extrude", "mayaskin.poly_bevel", "mayaskin.poly_bridge"):  # Maya polygon ops: component mode on demand
        return _MODE_OF["mesh"]
    return None if name.startswith("primitive_") else _MODE_OF.get(mod)


def _view3d(context):
    """The 3D view the menu acts on: the one under the menu (hotbox/popup) or the first one in the screen (Topbar)."""
    sp = context.space_data
    if getattr(sp, "type", None) == 'VIEW_3D':
        return sp
    return next((a.spaces.active for a in context.screen.areas if a.type == 'VIEW_3D'), None)


def _draw_prop(layout, context, it):
    """Checkbox row for a property: "prop": "view3d|wm|scene|object.<path>"; the Topbar has no 3D space_data, so view3d is looked up."""
    root, *path = it["prop"].split(".")
    owner = {"view3d": _view3d, "wm": lambda c: c.window_manager, "scene": lambda c: c.scene,
             "object": lambda c: c.object}[root](context)
    for part in path[:-1]:
        owner = getattr(owner, part, None)
    if owner is not None:
        layout.prop(owner, path[-1], text=it["label"])


def _draw_item(layout, context, it):
    need = _needs_mode(it["op"])
    props = it.get("props", {})
    if need is None:
        _set_props(layout.operator(it["op"], text=it["label"]), props)
        return
    mode, types = need
    ob = context.active_object
    ok = ob is not None and ob.type in types
    if ok and (context.mode.startswith("EDIT") if mode == "EDIT" else context.mode == "POSE"):
        try:  # already in the mode: grey the item when the op's own poll fails
            mod, name = it["op"].split(".")
            ok = getattr(getattr(bpy.ops, mod), name).poll()
        except Exception:
            ok = True
    row = layout.row()
    row.enabled = ok
    op = row.operator("mayaskin.menu_run", text=it["label"])
    op.idname, op.props, op.mode = it["op"], json.dumps(props), mode


def _make_menu(idname_parts, label, items):
    opts = [it for it in items if it.get("options") and "op" in it]
    opt_name = _cls_name(*idname_parts, "opt")

    def draw(self, context):
        layout = self.layout
        for n, it in enumerate(items):
            if it.get("separator"):
                layout.separator()
            elif "heading" in it:  # Maya's labelled separator ("Combine", "Remesh"...)
                layout.separator()
                row = layout.row()
                row.enabled = False  # dimmed, like Maya's section labels
                row.label(text=it["heading"])
            elif "submenu" in it:
                layout.menu(_cls_name(*idname_parts, str(n)), text=it["label"])
            elif "prop" in it:
                _draw_prop(layout, context, it)
            else:
                _draw_item(layout, context, it)
        if opts:
            layout.separator()
            layout.menu(opt_name, text="Option Box", icon='MESH_PLANE')

    def draw_opts(self, context):
        # Blender menus can't host two buttons per entry without the popup blowing up to window
        # width, so Maya's option-box squares live in a trailing submenu instead.
        for it in opts:
            box = self.layout.operator("mayaskin.option_box", text=it["label"] + "  \u25a1")
            box.idname, box.props = it["op"], json.dumps(it.get("props", {}))

    name = _cls_name(*idname_parts)
    _classes.append(type(name, (bpy.types.Menu,), {
        "bl_idname": name, "bl_label": label, "draw": draw}))
    if opts:
        _classes.append(type(opt_name, (bpy.types.Menu,), {
            "bl_idname": opt_name, "bl_label": "Option Box", "draw": draw_opts}))
    for n, it in enumerate(items):
        if "submenu" in it:
            _make_menu(idname_parts + [str(n)], it["label"], it["submenu"])


def _draw_menus(self, context):
    layout = self.layout
    if getattr(context.area, "show_menus", False):
        layout.menu("TOPBAR_MT_blender", text="", icon='BLENDER')
    cur = getattr(context.window_manager, _PROP, "Modeling")
    layout.menu("MAYASKIN_MT_menu_sets", text=cur, icon='COLLAPSEMENU')
    common = _cfg["common"]
    for name in ("File", "Edit", "Create", "Select", "Modify", "Display", "Windows"):
        if name in common:
            layout.menu(_cls_name("common", name), text=name)
    for name in _cfg["sets"].get(cur, {}):
        layout.menu(_cls_name(cur, name), text=name)
    for name in ("Cache", "Help"):
        if name in common:
            layout.menu(_cls_name("common", name), text=name)


def _draw_left(self, context):
    layout = self.layout
    bpy.types.TOPBAR_MT_editor_menus.draw_collapsible(context, layout)
    layout.separator_spacer()


def _draw_right(self, context):
    layout = self.layout
    if not context.screen.show_statusbar:
        layout.template_reports_banner()
        layout.template_running_jobs()
    layout.label(text="Workspace:")
    row = layout.row(align=True)
    row.scale_x = 1.1
    idx = next((n for n, it in enumerate(_cfg["common"]["Windows"]) if it.get("label") == "Workspaces"), None)
    ws = context.window.workspace.name
    row.menu(_cls_name("common", "Windows", str(idx)), text=ws, icon='WORKSPACE') if idx is not None else row.template_ID(context.window, "workspace")


class MAYASKIN_OT_menu_set(bpy.types.Operator):
    """Switch the active Maya menu set"""
    bl_idname = "mayaskin.menu_set"
    bl_label = "Menu Set"
    name: StringProperty(default="Modeling")

    def execute(self, context):
        if self.name not in _cfg.get("sets", {}):
            self.report({'ERROR'}, f"Unknown menu set: {self.name}")
            return {'CANCELLED'}
        setattr(context.window_manager, _PROP, self.name)
        for w in context.window_manager.windows:
            for a in w.screen.areas:
                a.tag_redraw()
        return {'FINISHED'}


class MAYASKIN_OT_menu_run(bpy.types.Operator):
    """Run an operator on the selected object, switching to the mode it needs first (Maya auto-converts)"""
    bl_idname = "mayaskin.menu_run"
    bl_label = "Run Menu Item"
    bl_options = {'REGISTER', 'UNDO'}
    idname: StringProperty()
    props: StringProperty(default="{}")
    mode: StringProperty(default="EDIT")

    def execute(self, context):
        mod, name = self.idname.split(".")
        ob = context.active_object
        need = _MODE_OF.get(mod)
        if ob is None or (need and ob.type not in need[1]):
            self.report({'WARNING'}, "Select a suitable object first")
            return {'CANCELLED'}
        kw = {}
        win = context.window
        for a in (win.screen.areas if win else ()):
            if a.type == 'VIEW_3D':  # transform/modal ops need a 3D view even when called from the Topbar
                kw = {"area": a, "region": next(r for r in a.regions if r.type == 'WINDOW')}
                break
        with context.temp_override(**kw):
            try:
                if (context.mode.startswith("EDIT") if self.mode == "EDIT" else context.mode == "POSE") is False:
                    bpy.ops.object.mode_set(mode=self.mode)
                getattr(getattr(bpy.ops, mod), name)('INVOKE_DEFAULT', **json.loads(self.props))
            except (RuntimeError, TypeError) as e:
                self.report({'ERROR'}, str(e).strip().splitlines()[-1] if str(e).strip() else "failed")
                return {'CANCELLED'}
        return {'FINISHED'}


def _draw_props(layout, ptr, rna, depth=0):
    for p in rna.properties:
        if p.identifier == "rna_type" or p.is_hidden:
            continue
        if p.type != 'POINTER':
            layout.prop(ptr, p.identifier)
        elif depth < 1:  # nested operator props, e.g. extrude's translate
            sub = getattr(ptr, p.identifier, None)
            if sub is not None:
                _draw_props(layout, sub, p.fixed_type, depth + 1)


class MAYASKIN_OT_option_box(bpy.types.Operator):
    """Maya option box: popup with the command's settings and an Apply button"""
    # Python-called ops never become the "last operation", so Adjust Last Operation
    # can't be opened; instead draw the target's properties straight from a layout.operator pointer.
    bl_idname = "mayaskin.option_box"
    bl_label = "Options"
    idname: StringProperty()
    props: StringProperty(default="{}")

    def invoke(self, context, event):
        mod, name = self.idname.split(".")
        rna = getattr(getattr(bpy.ops, mod), name).get_rna_type()
        if "optbox" in rna.properties:  # our op with a custom draw(): it opens its own properties dialog (only relevant settings)
            try:
                getattr(getattr(bpy.ops, mod), name)('INVOKE_DEFAULT', optbox=True, **json.loads(self.props))
            except (RuntimeError, TypeError) as e:
                self.report({'ERROR'}, str(e).strip().splitlines()[-1] if str(e).strip() else "failed")
                return {'CANCELLED'}
            return {'FINISHED'}
        return context.window_manager.invoke_popup(self, width=300)

    def execute(self, context):
        return {'FINISHED'}

    def draw(self, context):
        layout = self.layout
        mod, name = self.idname.split(".")
        rna = getattr(getattr(bpy.ops, mod), name).get_rna_type()
        layout.label(text=rna.name + " Options")
        body = layout.column()  # filled after the Apply button exists (its props are what we edit)
        layout.separator()
        op = layout.operator(self.idname, text="Apply")
        _set_props(op, json.loads(self.props))
        _draw_props(body, op, rna)


# ---- Display / Modify commands that have no single Blender operator ----
_TYPES = {'GEOMETRY': {'MESH', 'CURVE', 'SURFACE', 'META', 'FONT', 'CURVES', 'POINTCLOUD', 'VOLUME', 'GREASEPENCIL', 'LATTICE'},
          'LIGHTS': {'LIGHT', 'LIGHT_PROBE'}, 'CAMERAS': {'CAMERA'}, 'JOINTS': {'ARMATURE'}}
_KINDS = [(k, k.title(), "") for k in _TYPES]
_last_hidden = []  # names hidden by the last Hide command (Show Last Hidden)
_TEMPLATED = "mayaskin_prev_display"  # custom property marking a templated object (value = its old display_type)


class MAYASKIN_OT_visibility(bpy.types.Operator):
    """Maya Display > Hide / Show: selection, unselected, by object type, last hidden"""
    bl_idname = "mayaskin.visibility"
    bl_label = "Hide / Show"
    bl_options = {'REGISTER', 'UNDO'}
    action: EnumProperty(items=[(a, a.title(), "") for a in ('HIDE_SEL', 'HIDE_UNSEL', 'HIDE_TYPE', 'SHOW_TYPE', 'SHOW_LAST')])
    kind: EnumProperty(items=_KINDS)

    def execute(self, context):
        vl = context.view_layer
        a, types = self.action, _TYPES[self.kind]
        if a == 'SHOW_LAST':
            todo = [o for n in _last_hidden if (o := bpy.data.objects.get(n)) and o.name in vl.objects and o.hide_get()]
        elif a == 'SHOW_TYPE':
            todo = [o for o in vl.objects if o.type in types and o.hide_get()]
        else:
            vis = [o for o in vl.objects if o.visible_get()]
            todo = [o for o in vis if o.select_get() == (a == 'HIDE_SEL')] if a != 'HIDE_TYPE' else [o for o in vis if o.type in types]
        if not todo:
            self.report({'WARNING'}, "Nothing to " + ("show" if a.startswith('SHOW') else "hide"))
            return {'CANCELLED'}
        hide = a.startswith('HIDE')
        for o in todo:
            o.hide_set(hide)
        if hide:
            _last_hidden[:] = [o.name for o in todo]
        return {'FINISHED'}


class MAYASKIN_OT_object_display(bpy.types.Operator):
    """Maya Display > Object Display / Transform Display on the selection"""
    bl_idname = "mayaskin.object_display"
    bl_label = "Object Display"
    bl_options = {'REGISTER', 'UNDO'}
    action: EnumProperty(items=[(a, a.title(), "") for a in ('TEMPLATE', 'UNTEMPLATE', 'BOUNDS', 'NO_BOUNDS', 'AXES')])

    def execute(self, context):
        sel = list(context.selected_objects)
        a = self.action
        if a == 'UNTEMPLATE':  # templated objects are unselectable (like Maya): act on selected ones, else all of them
            allt = [o for o in context.view_layer.objects if _TEMPLATED in o]
            sel = [o for o in sel if _TEMPLATED in o] or allt
            for o in sel:
                o.display_type, o.hide_select = o[_TEMPLATED], False
                del o[_TEMPLATED]
        elif not sel:
            self.report({'WARNING'}, "Nothing selected")
            return {'CANCELLED'}
        elif a == 'TEMPLATE':
            for o in sel:
                if _TEMPLATED not in o:
                    o[_TEMPLATED] = o.display_type
                o.select_set(False)
                o.display_type, o.hide_select = 'WIRE', True
        elif a in ('BOUNDS', 'NO_BOUNDS'):
            for o in sel:
                o.display_type = 'BOUNDS' if a == 'BOUNDS' else 'TEXTURED'
        else:  # local rotation axes
            on = not all(o.show_axis for o in sel)
            for o in sel:
                o.show_axis = on
                if o.type == 'ARMATURE':
                    o.data.show_axes = on
        return {'FINISHED'}


class MAYASKIN_OT_wire_color(bpy.types.Operator):
    """Maya Display > Wireframe Color: colour the selected objects' wireframe (viewport shows object colours)"""
    bl_idname = "mayaskin.wire_color"
    bl_label = "Wireframe Color"
    bl_options = {'REGISTER', 'UNDO'}
    color: FloatVectorProperty(subtype='COLOR', size=4, min=0.0, max=1.0, default=(0.1, 0.8, 1.0, 1.0))

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        for o in context.selected_objects:
            o.color = self.color
        for a in context.screen.areas:
            if a.type == 'VIEW_3D':
                a.spaces.active.shading.wireframe_color_type = 'OBJECT'
        return {'FINISHED'}


class MAYASKIN_OT_frame_views(bpy.types.Operator):
    """Frame All / Selection in every 3D view"""
    bl_idname = "mayaskin.frame_views"
    bl_label = "Frame in All Views"
    selected: bpy.props.BoolProperty(default=False)

    def execute(self, context):
        for a in context.screen.areas:
            if a.type == 'VIEW_3D':
                with context.temp_override(area=a, region=next(r for r in a.regions if r.type == 'WINDOW')):
                    (bpy.ops.view3d.view_selected if self.selected else bpy.ops.view3d.view_all)()
        return {'FINISHED'}


class MAYASKIN_OT_match_transform(bpy.types.Operator):
    """Maya Modify > Match Transformations: copy the active object's world transform to the other selected objects"""
    bl_idname = "mayaskin.match_transform"
    bl_label = "Match Transformations"
    bl_options = {'REGISTER', 'UNDO'}
    part: EnumProperty(items=[('ALL', "All", ""), ('TRANSLATION', "Translation", ""), ('ROTATION', "Rotation", ""), ('SCALE', "Scale", "")])

    def execute(self, context):
        src = context.active_object
        targets = [o for o in context.selected_objects if o is not src]
        if src is None or not targets:
            self.report({'WARNING'}, "Select the objects to move, then the target object last")
            return {'CANCELLED'}
        sl, sr, ss = src.matrix_world.decompose()
        for o in targets:
            l, r, sc = o.matrix_world.decompose()
            o.matrix_world = Matrix.LocRotScale(sl if self.part in ('ALL', 'TRANSLATION') else l,
                                                sr if self.part in ('ALL', 'ROTATION') else r,
                                                ss if self.part in ('ALL', 'SCALE') else sc)
        return {'FINISHED'}


class MAYASKIN_OT_reset_transform(bpy.types.Operator):
    """Maya Modify > Reset Transformations: translate 0, rotate 0, scale 1 on the selection"""
    bl_idname = "mayaskin.reset_transform"
    bl_label = "Reset Transformations"
    bl_options = {'REGISTER', 'UNDO'}
    part: EnumProperty(items=[('ALL', "All", ""), ('TRANSLATION', "Translation", ""), ('ROTATION', "Rotation", ""), ('SCALE', "Scale", "")])

    def execute(self, context):
        sel = context.selected_objects
        if not sel:
            self.report({'WARNING'}, "Nothing selected")
            return {'CANCELLED'}
        for o in sel:
            if self.part in ('ALL', 'TRANSLATION'):
                o.location = (0, 0, 0)
            if self.part in ('ALL', 'ROTATION'):
                o.rotation_euler, o.rotation_quaternion, o.rotation_axis_angle = (0, 0, 0), (1, 0, 0, 0), (0, 0, 1, 0)
            if self.part in ('ALL', 'SCALE'):
                o.scale = (1, 1, 1)
        return {'FINISHED'}


class MAYASKIN_OT_report_issue(bpy.types.Operator):
    """Open a pre-filled GitHub feature request or bug report for Maya Skin in your browser"""
    bl_idname = "mayaskin.report_issue"
    bl_label = "Request a Feature / Report a Bug"
    kind: EnumProperty(items=[('FEATURE', "Feature", ""), ('BUG', "Bug", "")], default='FEATURE')

    def execute(self, context):
        import platform
        from urllib.parse import urlencode
        from . import bl_info
        repo = load_config("links.json").get("repo", "").rstrip("/")
        if not repo:
            self.report({'WARNING'}, "Set your GitHub repo URL in maya_skin/config/links.json")
            return {'CANCELLED'}
        ver = "Blender %s, Maya Skin %s, %s" % (bpy.app.version_string, ".".join(map(str, bl_info["version"])),
                                                platform.platform(terse=True))
        q = {"template": "feature_request.yml" if self.kind == 'FEATURE' else "bug_report.yml"}
        if self.kind == 'BUG':
            q["versions"] = ver  # issue forms pre-fill fields from query params by field id
        bpy.ops.wm.url_open(url=repo + "/issues/new?" + urlencode(q))
        return {'FINISHED'}


class MAYASKIN_MT_menu_sets(bpy.types.Menu):
    bl_label = "Menu Set"

    def draw(self, context):
        for n, s in enumerate(_cfg["sets"]):
            self.layout.operator("mayaskin.menu_set", text=f"{s}  (F{n + 2})").name = s


def register():
    global _orig_draw, _orig_bar
    _cfg.update(load_config("menusets.json"))
    for name, items in _cfg["common"].items():
        _make_menu(["common", name], name, items)
    for sname, menus in _cfg["sets"].items():
        for name, items in menus.items():
            _make_menu([sname, name], name, items)
    _classes.extend([MAYASKIN_OT_menu_set, MAYASKIN_OT_menu_run, MAYASKIN_OT_option_box, MAYASKIN_MT_menu_sets,
                     MAYASKIN_OT_visibility, MAYASKIN_OT_object_display, MAYASKIN_OT_wire_color, MAYASKIN_OT_frame_views,
                     MAYASKIN_OT_match_transform, MAYASKIN_OT_reset_transform, MAYASKIN_OT_report_issue])
    for c in _classes:
        bpy.utils.register_class(c)
    bpy.types.WindowManager.mayaskin_menu_set = StringProperty(default="Modeling")
    _orig_draw = bpy.types.TOPBAR_MT_editor_menus.draw
    bpy.types.TOPBAR_MT_editor_menus.draw = _draw_menus
    bar = bpy.types.TOPBAR_HT_upper_bar
    _orig_bar = (bar.draw_left, bar.draw_right)
    bar.draw_left, bar.draw_right = _draw_left, _draw_right


def unregister():
    if _orig_bar:
        bpy.types.TOPBAR_HT_upper_bar.draw_left, bpy.types.TOPBAR_HT_upper_bar.draw_right = _orig_bar
    if _orig_draw:
        bpy.types.TOPBAR_MT_editor_menus.draw = _orig_draw
    if hasattr(bpy.types.WindowManager, _PROP):
        del bpy.types.WindowManager.mayaskin_menu_set
    for c in reversed(_classes):
        bpy.utils.unregister_class(c)
    _classes.clear()
    _cfg.clear()
