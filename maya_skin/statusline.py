"""Maya-style Status Line: icon groups + input box, appended to the 3D View tool header
(replaces VIEW3D_HT_header's draw: row 2 under the menu bar)."""
import math
import fnmatch
import bpy
from bpy.props import EnumProperty, StringProperty

# (icon, snap_elements flag, label) -- grid / curve / point / view plane
_SNAPS = (("SNAP_GRID", 'GRID', "Snap to Grids"), ("CURVE_DATA", 'EDGE', "Snap to Curves"),
          ("SNAP_VERTEX", 'VERTEX', "Snap to Points"), ("SNAP_FACE", 'FACE_PROJECT', "Snap to View Planes"))
_MODES = (('ABSOLUTE', "Absolute", "Type X Y Z; set with the active tool"),
          ('RELATIVE', "Relative", "Type X Y Z; add to current values"),
          ('RENAME', "Rename", "Rename selection (numbered if several)"),
          ('SELECT', "Select by name", "Select objects by name, * and ? allowed"))


def _active_tool(context):
    try:
        tool = context.workspace.tools.from_space_view3d_mode(context.mode, create=False)
        idn = tool.idname.lower()
    except Exception:
        return 'move'
    return next((t for t in ("rotate", "scale") if t in idn), 'move')


class MAYASKIN_OT_input_box(bpy.types.Operator):
    """Apply the Status Line input box to the selection"""
    bl_idname = "mayaskin.input_box"
    bl_label = "Input Box"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        wm = context.window_manager
        mode, text = wm.mayaskin_input_mode, wm.mayaskin_input_text.strip()
        if not text:
            return {'CANCELLED'}
        sel = list(context.selected_objects)
        if mode == 'SELECT':
            hits = [o for o in context.view_layer.objects if fnmatch.fnmatchcase(o.name, text)]
            for o in context.view_layer.objects:
                o.select_set(o in hits)
            if hits:
                context.view_layer.objects.active = hits[0]
            return {'FINISHED'}
        if not sel:
            self.report({'WARNING'}, "Nothing selected")
            return {'CANCELLED'}
        if mode == 'RENAME':
            ordered = sorted(sel, key=lambda o: o.name)
            for i, o in enumerate(ordered, 1):
                o.name = text if len(ordered) == 1 else f"{text}{i}"
            return {'FINISHED'}
        try:
            vals = [float(v) for v in text.replace(",", " ").split()]
        except ValueError:
            self.report({'ERROR'}, "Expected numbers: x y z")
            return {'CANCELLED'}
        if len(vals) == 1:
            vals *= 3
        if len(vals) != 3:
            self.report({'ERROR'}, "Expected 3 values: x y z")
            return {'CANCELLED'}
        tool, rel = _active_tool(context), mode == 'RELATIVE'
        for o in sel:
            if tool == 'move':
                o.location = [a + b for a, b in zip(o.location, vals)] if rel else vals
            elif tool == 'rotate':
                r = [math.radians(v) for v in vals]
                o.rotation_euler = [a + b for a, b in zip(o.rotation_euler, r)] if rel else r
            else:
                o.scale = [a * b for a, b in zip(o.scale, vals)] if rel else vals
        return {'FINISHED'}


# Selection mask: per-object-type selectability of the 3D view (View3D.show_object_select_<type>)
_MASKS = (("mesh", 'OUTLINER_OB_MESH'), ("curve", 'OUTLINER_OB_CURVE'), ("armature", 'OUTLINER_OB_ARMATURE'),
          ("lattice", 'OUTLINER_OB_LATTICE'), ("empty", 'OUTLINER_OB_EMPTY'), ("light", 'OUTLINER_OB_LIGHT'),
          ("camera", 'OUTLINER_OB_CAMERA'))


def _view3d(context):
    sp = context.space_data
    if getattr(sp, "type", None) == 'VIEW_3D':
        return sp
    return next((a.spaces.active for a in context.screen.areas if a.type == 'VIEW_3D'), None)


def draw_status(L, context):
    wm = context.window_manager
    ts = context.scene.tool_settings
    L.separator(type='LINE')
    r = L.row(align=True)
    r.operator("wm.read_homefile", text="", icon='FILE_NEW')
    r.operator("wm.open_mainfile", text="", icon='FILE_FOLDER')
    r.operator("wm.save_mainfile", text="", icon='FILE_TICK')
    L.separator(type='LINE')
    r = L.row(align=True)
    ob = context.active_object
    r.enabled = ob is not None and ob.type not in {'EMPTY', 'CAMERA', 'LIGHT', 'SPEAKER', 'LIGHT_PROBE', 'FORCE_FIELD'}  # mode_set's EDIT enum item is missing for those
    if r.enabled:
        r.operator("object.mode_set", text="", icon='OBJECT_DATA').mode = 'OBJECT'
        r.operator("object.mode_set", text="", icon='EDITMODE_HLT').mode = 'EDIT'
    else:
        r.label(text="", icon='OBJECT_DATA')
        r.label(text="", icon='EDITMODE_HLT')
    if context.mode == 'EDIT_MESH':
        r = L.row(align=True)
        for i, ic in enumerate(('VERTEXSEL', 'EDGESEL', 'FACESEL')):
            r.operator("mesh.select_mode", text="", icon=ic, depress=ts.mesh_select_mode[i]).type = ('VERT', 'EDGE', 'FACE')[i]
    view3d = _view3d(context)
    if view3d:
        L.separator(type='LINE')
        r = L.row(align=True)
        for t, ic in _MASKS:
            r.prop(view3d, "show_object_select_" + t, text="", icon=ic)
    L.separator(type='LINE')
    r = L.row(align=True)
    r.prop(ts, "use_snap", text="", icon='SNAP_ON')
    for ic, flag, tip in _SNAPS:
        r.prop_enum(ts, "snap_elements", flag, text="", icon=ic)
    L.separator(type='LINE')
    me = getattr(context.object, "data", None)
    if hasattr(me, "use_mirror_x"):
        L.prop(me, "use_mirror_x", text="", icon='MOD_MIRROR')
    L.separator(type='LINE')
    r = L.row(align=True)
    r.operator("mayaskin.render", text="", icon='RENDER_STILL')
    r.operator("mayaskin.render_view", text="", icon='IMAGE_DATA')
    r.popover("RENDER_PT_format", text="", icon='PREFERENCES')
    r.operator("mayaskin.open_editor", text="", icon='NODE_MATERIAL').ui_type = 'ShaderNodeTree'
    L.separator(type='LINE')
    r = L.row(align=True)
    sub = r.row(align=True)
    sub.scale_x = 0.9
    sub.prop(wm, "mayaskin_input_mode", text="")
    sub = r.row(align=True)
    sub.scale_x = 1.2
    sub.prop(wm, "mayaskin_input_text", text="")
    r.operator("mayaskin.input_box", text="", icon='CHECKMARK')


def _header_draw(self, context):
    """Row 2: editor type, mode, View menu, Status Line, viewport buttons."""
    if not context.mode.startswith(("OBJECT", "EDIT")):
        return _orig_header(self, context)  # sculpt/paint/etc keep Blender's header
    L, view = self.layout, context.space_data
    L.row(align=True).template_header()
    obj = context.active_object
    mode = 'OBJECT' if obj is None else obj.mode
    item = bpy.types.Object.bl_rna.properties["mode"].enum_items[mode]
    L.operator_menu_enum("object.mode_set", "mode", text=item.name, icon=item.icon)
    del item
    L.template_header_3D_mode()
    L.menu("VIEW3D_MT_view")
    try:
        from .shelf import has_shelf  # the shelf area (layout.py) carries the Status Line in its own header
        moved = has_shelf(context.screen)
    except ImportError:
        moved = False
    if not moved:
        draw_status(L, context)
    L.separator_spacer()
    r = L.row(align=True)
    r.prop(view, "show_gizmo", text="", toggle=True, icon='GIZMO')
    r.popover(panel="VIEW3D_PT_gizmo_display", text="")
    r = L.row(align=True)
    r.prop(view.overlay, "show_overlays", icon='OVERLAY', text="")
    r.popover(panel="VIEW3D_PT_overlay", text="")
    r = L.row()
    r.active = (mode == 'EDIT') or view.shading.type in {'WIREFRAME', 'SOLID'}
    from bl_ui.space_view3d import _toggle_xray_operator
    _toggle_xray_operator(r, context, text="")
    r = L.row(align=True)
    r.prop(view.shading, "type", text="", expand=True)
    r.popover(panel="VIEW3D_PT_shading", text="")


_orig_header = None


def register():
    bpy.utils.register_class(MAYASKIN_OT_input_box)
    bpy.types.WindowManager.mayaskin_input_mode = EnumProperty(items=_MODES, default='ABSOLUTE')
    bpy.types.WindowManager.mayaskin_input_text = StringProperty(name="Input", description="Input box value")
    global _orig_header
    _orig_header = bpy.types.VIEW3D_HT_header.draw
    bpy.types.VIEW3D_HT_header.draw = _header_draw


def unregister():
    bpy.types.VIEW3D_HT_header.draw = _orig_header
    del bpy.types.WindowManager.mayaskin_input_text
    del bpy.types.WindowManager.mayaskin_input_mode
    bpy.utils.unregister_class(MAYASKIN_OT_input_box)
