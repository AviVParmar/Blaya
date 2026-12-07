"""Maya Quick Select Sets: named object selections stored per scene (saved with the .blend)."""
import bpy
from bpy.props import StringProperty, BoolProperty, CollectionProperty, IntProperty


class MayaSelSetObj(bpy.types.PropertyGroup):
    obj: bpy.props.PointerProperty(type=bpy.types.Object)  # pointer: survives renames, null when deleted


class MayaSelSet(bpy.types.PropertyGroup):
    name: StringProperty()
    objects: CollectionProperty(type=MayaSelSetObj)


def members(sset):
    return [n.obj for n in sset.objects if n.obj is not None]


class MAYASKIN_OT_selset_create(bpy.types.Operator):
    """Store the current selection as a Quick Select Set"""
    bl_idname = "mayaskin.selset_create"
    bl_label = "Quick Select Set"
    name: StringProperty(name="Name", default="quickSelectSet1")

    @classmethod
    def poll(cls, context):
        return bool(context.selected_objects)

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        sets = context.scene.mayaskin_selsets
        s = sets.get(self.name) or sets.add()  # same name = overwrite
        s.name = self.name
        s.objects.clear()
        for o in context.selected_objects:
            s.objects.add().obj = o
        return {'FINISHED'}


class MAYASKIN_OT_selset_select(bpy.types.Operator):
    """Select the members of a Quick Select Set"""
    bl_idname = "mayaskin.selset_select"
    bl_label = "Select Quick Select Set"
    bl_options = {'REGISTER', 'UNDO'}
    name: StringProperty()
    add: BoolProperty(default=False, description="Add to the current selection")

    def execute(self, context):
        s = context.scene.mayaskin_selsets.get(self.name)
        if s is None:
            return {'CANCELLED'}
        if not self.add:
            for o in context.selected_objects:
                o.select_set(False)
        vl = context.view_layer
        last = None
        for o in members(s):
            if o.name in vl.objects:  # skips deleted objects and ones outside the view layer
                o.select_set(True)
                last = o
        if last:
            vl.objects.active = last
        return {'FINISHED'}


class MAYASKIN_OT_selset_delete(bpy.types.Operator):
    """Delete a Quick Select Set (not its objects)"""
    bl_idname = "mayaskin.selset_delete"
    bl_label = "Delete Quick Select Set"
    name: StringProperty()

    def execute(self, context):
        sets = context.scene.mayaskin_selsets
        i = sets.find(self.name)
        if i < 0:
            return {'CANCELLED'}
        sets.remove(i)
        return {'FINISHED'}


class MAYASKIN_MT_selsets(bpy.types.Menu):
    bl_label = "Quick Select Sets"

    def draw(self, context):
        sets = context.scene.mayaskin_selsets
        if not len(sets):
            self.layout.label(text="No Quick Select Sets")
        for s in sets:
            self.layout.operator("mayaskin.selset_select", text=s.name).name = s.name
        if len(sets):
            self.layout.separator()
            for s in sets:
                self.layout.operator("mayaskin.selset_delete", text="Delete " + s.name, icon='X').name = s.name


class MAYASKIN_OT_selset_menu(bpy.types.Operator):
    """Pop up the list of Quick Select Sets"""
    bl_idname = "mayaskin.selset_menu"
    bl_label = "Quick Select Sets"

    def execute(self, context):
        bpy.ops.wm.call_menu(name="MAYASKIN_MT_selsets")
        return {'FINISHED'}


_classes = (MayaSelSetObj, MayaSelSet, MAYASKIN_OT_selset_create, MAYASKIN_OT_selset_select,
            MAYASKIN_OT_selset_delete, MAYASKIN_MT_selsets, MAYASKIN_OT_selset_menu)


def register():
    for c in _classes:
        bpy.utils.register_class(c)
    bpy.types.Scene.mayaskin_selsets = CollectionProperty(type=MayaSelSet)


def unregister():
    del bpy.types.Scene.mayaskin_selsets
    for c in reversed(_classes):
        bpy.utils.unregister_class(c)
