"""Maya Outliner habits: MMB drag = parent, Display menu in the header (shapes / hierarchy / type filters)."""
import bpy

_km = []  # (keymap, item) added to the addon keyconfig


def _draw_header(self, context):
    sp = context.space_data
    if sp.display_mode == 'VIEW_LAYER':
        self.layout.menu("MAYASKIN_MT_outliner_display", text="Display")


def _is_descendant(ob, anc):
    while ob is not None:
        if ob is anc:
            return True
        ob = ob.parent
    return False


class MAYASKIN_OT_outliner_mmb_parent(bpy.types.Operator):
    """Maya: middle-drag an Outliner item onto another to parent it; onto empty space to unparent"""
    bl_idname = "mayaskin.outliner_mmb_parent"
    bl_label = "Outliner MMB Parent"
    bl_options = {'REGISTER', 'UNDO'}

    def invoke(self, context, event):
        # Python can't ask the Outliner what is under the cursor, so a click-select does it: the press picks the dragged item(s)
        bpy.ops.outliner.item_activate('INVOKE_DEFAULT', extend=False, deselect_all=True)
        self.src = list(context.selected_objects)
        self.start = (event.mouse_x, event.mouse_y)
        if not self.src:
            return {'CANCELLED'}
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        if event.type == 'ESC':
            return {'CANCELLED'}
        if event.type != 'MIDDLEMOUSE' or event.value != 'RELEASE':
            return {'RUNNING_MODAL'}
        if abs(event.mouse_x - self.start[0]) + abs(event.mouse_y - self.start[1]) < 6:
            return {'FINISHED'}  # plain click: just selects
        for o in context.selected_objects:
            o.select_set(False)
        bpy.ops.outliner.item_activate('INVOKE_DEFAULT', extend=False, deselect_all=True)
        hit = list(context.selected_objects)
        target = hit[0] if hit else None
        reparent(self.src, target)
        for o in context.selected_objects:
            o.select_set(False)
        for o in self.src:
            o.select_set(True)
        context.view_layer.objects.active = self.src[-1]
        return {'FINISHED'}


def reparent(objs, target):
    """Parent objs to target keeping world transforms (target None = unparent / parent to world)."""
    for o in objs:
        if o is target or (target is not None and _is_descendant(target, o)):
            continue
        mw = o.matrix_world.copy()
        o.parent = target
        if target is not None:
            o.matrix_parent_inverse = target.matrix_world.inverted()
        o.matrix_world = mw  # also when o already had a parent (its local basis was relative to the old one)


class MAYASKIN_MT_outliner_display(bpy.types.Menu):
    bl_label = "Display"

    def draw(self, context):
        sp, lay = context.space_data, self.layout
        lay.prop(sp, "use_filter_object_content", text="Shapes")
        lay.prop(sp, "use_filter_children", text="Hierarchy (DAG)")
        lay.prop(sp, "use_filter_collection", text="Show Collections")
        lay.separator()
        lay.label(text="Show Objects")
        lay.prop(sp, "use_filter_object", text="All Objects")
        for key, text in (("mesh", "Meshes"), ("armature", "Armatures"), ("empty", "Empties / Locators"),
                          ("light", "Lights"), ("camera", "Cameras"), ("others", "Others")):
            lay.prop(sp, "use_filter_object_" + key, text=text)


_classes = (MAYASKIN_MT_outliner_display, MAYASKIN_OT_outliner_mmb_parent)


def register():
    for c in _classes:
        bpy.utils.register_class(c)
    bpy.types.OUTLINER_HT_header.prepend(_draw_header)  # left end: visible at narrow widths
    kc = bpy.context.window_manager.keyconfigs.addon
    if kc:
        km = kc.keymaps.new("Outliner", space_type='OUTLINER', region_type='WINDOW')
        _km.append((km, km.keymap_items.new("mayaskin.outliner_mmb_parent", 'MIDDLEMOUSE', 'PRESS')))


def unregister():
    for km, kmi in _km:
        try:
            km.keymap_items.remove(kmi)
        except (RuntimeError, ReferenceError):
            pass
    _km.clear()
    bpy.types.OUTLINER_HT_header.remove(_draw_header)
    for c in reversed(_classes):
        bpy.utils.unregister_class(c)
