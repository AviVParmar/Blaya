"""Maya camera tools: View > Camera Tools (persistent LMB-drag tools), Bookmarks (per scene), 2D Pan/Zoom, Default/Home view, Look at Selection.
Menu entries live in config/panelmenus.json (View menu)."""
import math
import time
import bpy
from bpy.props import BoolProperty, CollectionProperty, EnumProperty, FloatProperty, FloatVectorProperty, IntProperty, StringProperty
from mathutils import Euler, Quaternion, Vector

# kind -> native modal view operator that a plain LMB drag is turned into (ZOOM / YAW_PITCH are done by hand below)
NATIVE = {'TUMBLE': 'rotate', 'ORBIT': 'rotate', 'AZ_EL': 'rotate', 'TRACK': 'move', 'DOLLY': 'dolly', 'ROLL': 'view_roll'}
KINDS = [(k, k.title(), '') for k in (*NATIVE, 'ZOOM', 'YAW_PITCH')]
LABEL = {'AZ_EL': 'Azimuth Elevation', 'YAW_PITCH': 'Yaw-Pitch'}
ANIM_TIME = 0.3
_anim = {}
_pz = {"on": False, "stop": False}


def _view3d(context):
    """(area, space, region_3d, window region) of the 3D View the operator was started from (menus run in the header region)."""
    a = context.area
    if a is None or a.type != 'VIEW_3D':
        a = next((x for x in context.screen.areas if x.type == 'VIEW_3D'), None) if context.screen else None
    if a is None:
        return None, None, None, None
    sp = a.spaces.active
    return a, sp, sp.region_3d, next((r for r in a.regions if r.type == 'WINDOW'), None)


def _inside(r, ev):
    return r.x <= ev.mouse_x < r.x + r.width and r.y <= ev.mouse_y < r.y + r.height


def lerp_view(a, b, t):
    """a, b = (loc Vector, rot Quaternion, dist, lens) -> state at t in 0..1 (smoothstep)."""
    t = t * t * (3 - 2 * t)
    return a[0].lerp(b[0], t), a[1].slerp(b[1], t), a[2] + (b[2] - a[2]) * t, a[3] + (b[3] - a[3]) * t


class MAYASKIN_OT_camera_tool(bpy.types.Operator):
    """Pick a camera tool, then drag with LMB (Maya style). Q / Esc / RMB leaves the tool"""
    bl_idname = "mayaskin.camera_tool"
    bl_label = "Camera Tool"

    kind: EnumProperty(items=KINDS, default='TUMBLE')

    @classmethod
    def poll(cls, context):
        return context.area is not None and context.area.type == 'VIEW_3D'

    def invoke(self, context, event):
        self._area, self._sp, self._rv, self._reg = _view3d(context)
        if self._reg is None:
            return {'CANCELLED'}
        self._drag = None
        context.workspace.status_text_set(f"{LABEL.get(self.kind, self.kind.title())} tool: drag LMB   |   Q / Esc / RMB: exit")
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def _end(self, context):
        context.workspace.status_text_set(None)
        return {'FINISHED'}

    def modal(self, context, event):
        if event.value == 'PRESS' and event.type in {'ESC', 'Q', 'RIGHTMOUSE'}:
            if event.type == 'Q':
                bpy.ops.wm.tool_set_by_id(name='builtin.select_box')
            return self._end(context)
        if event.type == 'LEFTMOUSE' and event.value == 'PRESS' and not event.alt and _inside(self._reg, event):
            if self.kind in NATIVE:
                with context.temp_override(window=context.window, area=self._area, region=self._reg):
                    getattr(bpy.ops.view3d, NATIVE[self.kind])('INVOKE_DEFAULT')
            else:
                self._drag = (event.mouse_x, event.mouse_y)
            return {'RUNNING_MODAL'}
        if self._drag is not None:
            if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
                self._drag = None
            elif event.type == 'MOUSEMOVE':
                dx, dy = event.mouse_x - self._drag[0], event.mouse_y - self._drag[1]
                self._drag = (event.mouse_x, event.mouse_y)
                self._apply(context, dx, dy)
            return {'RUNNING_MODAL'}
        return {'PASS_THROUGH'}

    def _apply(self, context, dx, dy):
        rv = self._rv
        if self.kind == 'ZOOM':  # Maya zoom = focal length, camera does not move
            cam = context.scene.camera
            owner = cam.data if rv.view_perspective == 'CAMERA' and cam and cam.type == 'CAMERA' else self._sp
            owner.lens = min(max(owner.lens * math.exp(dx * 0.005), 1.0), 5000.0)
        else:  # YAW_PITCH: look around with the eye fixed
            q, d = rv.view_rotation, rv.view_distance
            eye = rv.view_location + q @ Vector((0, 0, d))
            q = Quaternion((0, 0, 1), -dx * 0.005) @ q @ Quaternion((1, 0, 0), dy * 0.005)
            rv.view_rotation = q
            rv.view_location = eye - q @ Vector((0, 0, d))


# --- default view / look at selection -----------------------------------------------------------------
class MAYASKIN_OT_view_home(bpy.types.Operator):
    """Reset to Maya's default perspective view (45 deg azimuth, ~28 deg elevation)"""
    bl_idname = "mayaskin.view_home"
    bl_label = "Default View"

    @classmethod
    def poll(cls, context):
        return _view3d(context)[2] is not None

    def execute(self, context):
        rv = _view3d(context)[2]
        rv.view_perspective = 'PERSP'
        rv.view_location = (0, 0, 0)
        rv.view_rotation = Euler((math.radians(62.1), 0, math.radians(45))).to_quaternion()
        rv.view_distance = 25.0
        return {'FINISHED'}


class MAYASKIN_OT_look_at_selection(bpy.types.Operator):
    """Turn the view towards the selection without dollying (the eye stays put)"""
    bl_idname = "mayaskin.look_at_selection"
    bl_label = "Look at Selection"

    @classmethod
    def poll(cls, context):
        return _view3d(context)[2] is not None and bool(context.selected_objects)

    def execute(self, context):
        rv = _view3d(context)[2]
        d = rv.view_distance
        eye = rv.view_location + rv.view_rotation @ Vector((0, 0, d))
        pts = [o.matrix_world.translation for o in context.selected_objects]
        target = sum(pts, Vector()) / len(pts)
        if (target - eye).length < 1e-6:
            return {'CANCELLED'}
        q = (target - eye).to_track_quat('-Z', 'Y')
        rv.view_rotation = q
        rv.view_location = eye - q @ Vector((0, 0, d))
        return {'FINISHED'}


# --- bookmarks (stored on the Scene) ------------------------------------------------------------------
class MAYASKIN_PG_bookmark(bpy.types.PropertyGroup):
    name: StringProperty(name="Name")
    loc: FloatVectorProperty(size=3)
    rot: FloatVectorProperty(size=4, default=(1, 0, 0, 0))
    dist: FloatProperty()
    persp: StringProperty(default='PERSP')
    lens: FloatProperty(default=50.0)


def _tick():
    a = _anim
    for w in bpy.context.window_manager.windows:
        for ar in w.screen.areas:
            if ar.as_pointer() == a["area"]:
                reg = next(r for r in ar.regions if r.type == 'WINDOW')
                t = min((time.perf_counter() - a["t0"]) / ANIM_TIME, 1.0)
                with bpy.context.temp_override(window=w, area=ar, region=reg):
                    sp = ar.spaces.active
                    rv = sp.region_3d
                    rv.view_location, rv.view_rotation, rv.view_distance, sp.lens = lerp_view(a["from"], a["to"], t)
                    ar.tag_redraw()
                return None if t >= 1.0 else 0.016
    return None


class MAYASKIN_OT_bookmark_add(bpy.types.Operator):
    """Save the current view as a bookmark in this scene"""
    bl_idname = "mayaskin.bookmark_add"
    bl_label = "Create Bookmark"

    name: StringProperty(name="Name")

    @classmethod
    def poll(cls, context):
        return _view3d(context)[2] is not None

    def invoke(self, context, event):
        self.name = f"bookmark{len(context.scene.mayaskin_bookmarks) + 1}"
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        _, sp, rv, _r = _view3d(context)
        b = context.scene.mayaskin_bookmarks.add()
        b.name, b.loc, b.rot, b.dist, b.persp, b.lens = self.name or "bookmark", rv.view_location, rv.view_rotation, rv.view_distance, rv.view_perspective, sp.lens
        return {'FINISHED'}


class MAYASKIN_OT_bookmark_goto(bpy.types.Operator):
    """Jump to a bookmark (short smooth transition)"""
    bl_idname = "mayaskin.bookmark_goto"
    bl_label = "Go to Bookmark"
    bl_options = {'INTERNAL'}

    index: IntProperty()

    @classmethod
    def poll(cls, context):
        return _view3d(context)[2] is not None

    def execute(self, context):
        bms = context.scene.mayaskin_bookmarks
        if not 0 <= self.index < len(bms):
            return {'CANCELLED'}
        b = bms[self.index]
        area, sp, rv, _r = _view3d(context)
        if b.persp == 'CAMERA':
            rv.view_perspective = 'CAMERA'
            return {'FINISHED'}
        rv.view_perspective = b.persp
        end = (Vector(b.loc), Quaternion(b.rot), b.dist, b.lens)
        if bpy.app.background or area is None or area.as_pointer() == 0:
            rv.view_location, rv.view_rotation, rv.view_distance, sp.lens = end
            return {'FINISHED'}
        _anim.update(area=area.as_pointer(), t0=time.perf_counter(), to=end,
                     **{"from": (rv.view_location.copy(), rv.view_rotation.copy(), rv.view_distance, sp.lens)})
        if not bpy.app.timers.is_registered(_tick):
            bpy.app.timers.register(_tick)
        return {'FINISHED'}


class MAYASKIN_OT_bookmark_remove(bpy.types.Operator):
    bl_idname = "mayaskin.bookmark_remove"
    bl_label = "Delete Bookmark"
    bl_options = {'INTERNAL'}

    index: IntProperty()

    def execute(self, context):
        bms = context.scene.mayaskin_bookmarks
        if not 0 <= self.index < len(bms):
            return {'CANCELLED'}
        bms.remove(self.index)
        return {'FINISHED'}


class MAYASKIN_OT_bookmark_editor(bpy.types.Operator):
    """Bookmark editor: rename (edit the name), go to, delete"""
    bl_idname = "mayaskin.bookmark_editor"
    bl_label = "Edit Bookmarks..."

    def invoke(self, context, event):
        return context.window_manager.invoke_popup(self, width=300)

    def execute(self, context):
        return {'FINISHED'}

    def draw(self, context):
        col = self.layout.column()
        for i, b in enumerate(context.scene.mayaskin_bookmarks):
            r = col.row(align=True)
            r.prop(b, "name", text="")
            r.operator("mayaskin.bookmark_goto", text="", icon='VIEW_CAMERA').index = i
            r.operator("mayaskin.bookmark_remove", text="", icon='X').index = i
        self.layout.operator("mayaskin.bookmark_add", icon='ADD')


class MAYASKIN_MT_bookmarks(bpy.types.Menu):
    bl_label = "Bookmarks"

    def draw(self, context):
        L = self.layout
        L.operator("mayaskin.bookmark_add", text="Create Bookmark...", icon='ADD')
        L.operator("mayaskin.bookmark_editor", text="Edit Bookmarks...", icon='OUTLINER_COLLECTION')
        bms = context.scene.mayaskin_bookmarks
        if len(bms):
            L.separator()
        for i, b in enumerate(bms):
            L.operator("mayaskin.bookmark_goto", text=b.name, icon='BOOKMARKS').index = i


# --- 2D Pan/Zoom --------------------------------------------------------------------------------------
class MAYASKIN_OT_pan_zoom_2d(bpy.types.Operator):
    """2D Pan/Zoom in camera view (film back moves, camera does not): MMB pans, LMB/RMB zooms.
    Bound to \\ (held); from the menu (sticky) it stays on until Esc / Q or until invoked again"""
    bl_idname = "mayaskin.pan_zoom_2d"
    bl_label = "2D Pan/Zoom"

    sticky: BoolProperty(default=False)

    @classmethod
    def poll(cls, context):
        return context.area is not None and context.area.type == 'VIEW_3D'

    def invoke(self, context, event):
        if self.sticky and _pz["on"]:  # second click = toggle off
            _pz["stop"] = True
            return {'FINISHED'}
        self._area, self._sp, rv, self._reg = _view3d(context)
        if rv is None or self._reg is None:
            return {'CANCELLED'}
        if rv.view_perspective != 'CAMERA':
            if context.scene.camera is None:
                self.report({'WARNING'}, "2D Pan/Zoom needs a scene camera")
                return {'CANCELLED'}
            rv.view_perspective = 'CAMERA'
        self._drag = None
        _pz.update(on=self.sticky, stop=False)
        if self.sticky:
            context.workspace.status_text_set("2D Pan/Zoom: MMB pan, LMB/RMB zoom   |   Q / Esc: exit")
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def _end(self, context):
        _pz.update(on=False, stop=False)
        context.workspace.status_text_set(None)
        return {'FINISHED'}

    def modal(self, context, event):
        if _pz["stop"] or (self.sticky and event.value == 'PRESS' and event.type in {'ESC', 'Q'}) \
                or (not self.sticky and event.type == 'BACK_SLASH' and event.value == 'RELEASE'):
            return self._end(context)
        if event.type in {'MIDDLEMOUSE', 'LEFTMOUSE', 'RIGHTMOUSE'} and event.value == 'PRESS' and not event.alt and _inside(self._reg, event):
            self._drag = (event.type, event.mouse_x, event.mouse_y)
            return {'RUNNING_MODAL'}
        if self._drag:
            if event.type == self._drag[0] and event.value == 'RELEASE':
                self._drag = None
            elif event.type == 'MOUSEMOVE':
                self._move(event.mouse_x - self._drag[1], event.mouse_y - self._drag[2])
                self._drag = (self._drag[0], event.mouse_x, event.mouse_y)
            return {'RUNNING_MODAL'}
        return {'PASS_THROUGH'}

    def _move(self, dx, dy):
        rv = self._sp.region_3d
        if rv.view_perspective != 'CAMERA':
            return
        if self._drag[0] == 'MIDDLEMOUSE':  # offset is in half-region units, scaled by the current 2D zoom
            f = (math.sqrt(2) + rv.view_camera_zoom / 50) ** 2 / 4
            ox, oy = rv.view_camera_offset
            rv.view_camera_offset = (ox - dx / (self._reg.width / 2) / (2 * f), oy - dy / (self._reg.width / 2) / (2 * f))
        else:
            rv.view_camera_zoom = min(max(rv.view_camera_zoom + dx * 0.5, -30), 600)
        self._area.tag_redraw()


class MAYASKIN_OT_pan_zoom_2d_reset(bpy.types.Operator):
    """Reset the 2D pan/zoom of the camera view"""
    bl_idname = "mayaskin.pan_zoom_2d_reset"
    bl_label = "Reset 2D Pan/Zoom"

    @classmethod
    def poll(cls, context):
        return _view3d(context)[2] is not None

    def execute(self, context):
        rv = _view3d(context)[2]
        rv.view_camera_offset = (0, 0)
        rv.view_camera_zoom = 0
        return {'FINISHED'}


_classes = (MAYASKIN_OT_camera_tool, MAYASKIN_OT_view_home, MAYASKIN_OT_look_at_selection, MAYASKIN_PG_bookmark,
            MAYASKIN_OT_bookmark_add, MAYASKIN_OT_bookmark_goto, MAYASKIN_OT_bookmark_remove, MAYASKIN_OT_bookmark_editor,
            MAYASKIN_MT_bookmarks, MAYASKIN_OT_pan_zoom_2d, MAYASKIN_OT_pan_zoom_2d_reset)


def register():
    for c in _classes:
        bpy.utils.register_class(c)
    bpy.types.Scene.mayaskin_bookmarks = CollectionProperty(type=MAYASKIN_PG_bookmark)


def unregister():
    if bpy.app.timers.is_registered(_tick):
        bpy.app.timers.unregister(_tick)
    _anim.clear()
    _pz.update(on=False, stop=False)
    del bpy.types.Scene.mayaskin_bookmarks
    for c in reversed(_classes):
        bpy.utils.unregister_class(c)
