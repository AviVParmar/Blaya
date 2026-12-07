"""Maya panel menu bar + panel toolbar in the 3D View header, built from config/panelmenus.json."""
import bpy
from bpy.props import StringProperty
from .util import load_config
from .menus import _cls_name

_cfg = {}
_classes = []
_orig_header = None


def _draw_item(layout, item, context, icon_only=False, parts=(), n=0):
    """Draw a menu item based on its type."""
    if item.get('separator'):
        layout.separator()
    elif 'submenu' in item:
        layout.menu(_cls_name(*parts, str(n)), text=item['label'])
    elif 'popover' in item:
        layout.popover(item['popover'], text=item['label'])
    elif 'menu' in item:
        layout.menu(item['menu'], text=item['label'])
    elif 'cameras' in item:
        for obj in bpy.data.objects:
            if obj.type == 'CAMERA':
                op = layout.operator('mayaskin.panel_camera', text=obj.name, icon='OUTLINER_OB_CAMERA')
                op.name = obj.name
    elif 'op' in item:
        op = layout.operator(item['op'], text='' if icon_only else item['label'], icon=item.get('icon', 'NONE'))
        for k, v in item.get('props', {}).items():
            try:
                setattr(op, k, v)
            except (AttributeError, TypeError):
                pass
    elif 'prop' in item:
        # Resolve owner by walking the dotted path
        path_parts = item['prop'].split('.')
        owner = context
        for part in path_parts[:-1]:
            owner = getattr(owner, part, None)
            if owner is None:
                return

        attr = path_parts[-1]
        try:
            if 'value' in item:
                layout.prop_enum(owner, attr, item['value'], text='' if icon_only else item['label'], icon=item.get('icon', 'NONE'))
            else:
                layout.prop(owner, attr, text='' if icon_only else item['label'], icon=item.get('icon', 'NONE'), toggle=icon_only)
        except (TypeError, ValueError, AttributeError):
            # Ignore invalid enum values or properties
            pass


def _make_menu(parts, label, items, out=None):
    """Menu class MAYASKIN_MT_panel_<Name>[_<index>...]; parts starts with 'panel'. Classes go to `out` (default: this module's list)."""
    def draw(self, context):
        for n, item in enumerate(items):
            _draw_item(self.layout, item, context, parts=parts, n=n)

    name = _cls_name(*parts)
    (_classes if out is None else out).append(type(name, (bpy.types.Menu,), {"bl_idname": name, "bl_label": label, "draw": draw}))
    for n, item in enumerate(items):
        if 'submenu' in item:
            _make_menu(parts + [str(n)], item['label'], item['submenu'], out)


class MAYASKIN_OT_panel_camera(bpy.types.Operator):
    """Look Through Camera operator."""
    bl_idname = 'mayaskin.panel_camera'
    bl_label = 'Look Through Camera'
    name: StringProperty()

    def execute(self, context):
        context.scene.camera = bpy.data.objects[self.name]
        if context.space_data is not None and context.space_data.region_3d is not None:
            if context.space_data.region_3d.view_perspective != 'CAMERA':
                bpy.ops.view3d.view_camera()
        return {'FINISHED'}


# Maya adds context menus to its main menu bar per mode; Blender's mode menus follow the Maya panel menus.
_MODE_MENUS = {'POSE': ('VIEW3D_MT_select_pose', 'VIEW3D_MT_pose'), 'PAINT_WEIGHT': ('VIEW3D_MT_paint_weight',),
               'PAINT_VERTEX': ('VIEW3D_MT_paint_vertex',), 'SCULPT': ('VIEW3D_MT_sculpt', 'VIEW3D_MT_mask', 'VIEW3D_MT_face_sets'),
               'PARTICLE': ('VIEW3D_MT_particle',), 'SCULPT_CURVES': ('VIEW3D_MT_sculpt_curves',)}
_MODE_POPOVERS = {'PAINT_WEIGHT': ('VIEW3D_PT_slots_vertex_groups', 'GROUP_VERTEX'), 'PAINT_VERTEX': ('VIEW3D_PT_slots_color_attributes', 'GROUP_VCOL'),
                  'PAINT_TEXTURE': ('VIEW3D_PT_slots_projectpaint', 'IMAGE_DATA')}


def _mode_menus(L, context):
    for name in _MODE_MENUS.get(context.mode, ()):
        if hasattr(bpy.types, name):
            L.menu(name)
    pop = _MODE_POPOVERS.get(context.mode)
    if pop and hasattr(bpy.types, pop[0]):
        L.popover(pop[0], icon=pop[1])


def _header_draw(self, context):
    """Draw the custom header with menus and toolbar."""
    L = self.layout
    L.row(align=True).template_header()

    # Object mode selector from statusline._header_draw
    obj = context.active_object
    mode = 'OBJECT' if obj is None else obj.mode
    item = bpy.types.Object.bl_rna.properties['mode'].enum_items[mode]
    L.operator_menu_enum('object.mode_set', 'mode', text=item.name, icon=item.icon)
    del item

    L.template_header_3D_mode()

    # Draw each menu
    for name in _cfg['menus']:
        L.menu(_cls_name('panel', name), text=name)

    _mode_menus(L, context)

    # Status Line lives in the shelf's header when there is a shelf
    try:
        from .shelf import has_shelf
        moved = has_shelf(context.screen)
    except ImportError:
        moved = False

    if not moved:
        from .statusline import draw_status
        draw_status(L, context)

    L.separator(type='LINE')

    # Draw toolbar groups
    for group in _cfg['toolbar']:
        r = L.row(align=True)
        for item in group:
            _draw_item(r, item, context, icon_only=True)
        L.separator(type='LINE')


def register():
    global _orig_header
    _cfg.update(load_config('panelmenus.json'))
    for name, items in _cfg['menus'].items():
        _make_menu(['panel', name], name, items)

    # Register all classes
    _classes.extend([MAYASKIN_OT_panel_camera])
    for c in _classes:
        bpy.utils.register_class(c)

    # Override header
    _orig_header = bpy.types.VIEW3D_HT_header.draw
    bpy.types.VIEW3D_HT_header.draw = _header_draw


def unregister():
    global _orig_header
    if _orig_header:
        bpy.types.VIEW3D_HT_header.draw = _orig_header

    # Unregister classes in reverse order
    for c in reversed(_classes):
        bpy.utils.unregister_class(c)

    _classes.clear()
    _cfg.clear()