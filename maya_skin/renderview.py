"""Maya Playblast, Render View window (Render/Snapshot/Keep/Remove/Region/IPR) and Render Settings window."""
import glob
import os
import subprocess
import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty, StringProperty
from . import project

_rv = {"win": None, "shading": {}, "pref": None, "snap": 0}  # Render View window pointer, IPR prior shading, user pref
_items = []  # keymap items


def _win_area(context, kind):
    wm = context.window_manager
    wins = ([context.window] if context.window else []) + list(wm.windows)
    for w in wins:
        for a in w.screen.areas:
            if a.type == kind:
                return w, a
    return None, None


def _new_window(ui_type):
    """Open a floating window (like layout's open_editor) and return (window, area)."""
    wm = bpy.context.window_manager
    old = {w.as_pointer() for w in wm.windows}
    bpy.ops.wm.window_new()
    new = next((w for w in wm.windows if w.as_pointer() not in old), None)
    if new is None:
        return None, None
    a = new.screen.areas[0]
    with bpy.context.temp_override(window=new, area=a):
        a.ui_type = ui_type
    return new, a


def _rv_area():
    """(window, image-editor area) of our Render View, if still open."""
    for w in bpy.context.window_manager.windows:
        if w.as_pointer() == _rv["win"] and w.screen.areas:
            return w, w.screen.areas[0]
    return None, None


def _show_result():
    w, a = _rv_area()
    img = bpy.data.images.get("Render Result")
    if a is None or img is None:
        return None
    a.spaces.active.image = img  # plain space data: no context override needed
    a.tag_redraw()
    return 1


# ---------------------------------------------------------------- Playblast
class MAYASKIN_OT_playblast(bpy.types.Operator):
    """Render the 3D viewport animation to a movie (Maya Playblast)"""
    bl_idname = "mayaskin.playblast"
    bl_label = "Playblast"
    scale: FloatProperty(name="Scale", default=0.5, min=0.05, max=1.0)
    frame_range: EnumProperty(name="Time Range", default="TIMESLIDER", items=[
        ("TIMESLIDER", "Time Slider", "Playback range"), ("START_END", "Start/End", "Scene start/end")])
    fmt: EnumProperty(name="Format", default="MP4", items=[
        ("MP4", "Movie (mp4 H.264)", ""), ("PNG", "Image sequence (png)", "")])
    ornaments: BoolProperty(name="Show Ornaments", description="Keep viewport overlays", default=True)
    filepath: StringProperty(name="Save to File", description="Empty = temp folder", subtype='FILE_PATH')
    view: BoolProperty(name="View", description="Open the result when done", default=True)

    def execute(self, context):
        w, area = _win_area(context, "VIEW_3D")
        if area is None or bpy.app.background:
            self.report({'ERROR'}, "No 3D view to playblast")
            return {'CANCELLED'}
        scn = context.scene
        r, ims, ff = scn.render, scn.render.image_settings, scn.render.ffmpeg
        sp = area.spaces.active
        saved = (r.filepath, r.resolution_percentage, r.resolution_x, r.resolution_y, ims.media_type, ims.file_format, ff.format, ff.codec,
                 ff.constant_rate_factor, scn.frame_start, scn.frame_end, sp.overlay.show_overlays)
        rng = (scn.frame_preview_start, scn.frame_preview_end) if self.frame_range == "TIMESLIDER" and scn.use_preview_range \
            else (scn.frame_start, scn.frame_end)
        mov = project.rule_dir("movies")  # current Maya project's movies folder, else temp
        if mov:
            os.makedirs(mov, exist_ok=True)
        base = bpy.path.abspath(self.filepath) if self.filepath else os.path.join(mov or bpy.app.tempdir, f"playblast_{scn.name}")
        out = None
        try:
            k = r.resolution_percentage / 100 * self.scale  # H.264 needs even sizes, so scale the resolution itself
            r.resolution_x, r.resolution_y = (max(2, round(v * k / 2) * 2) for v in (r.resolution_x, r.resolution_y))
            r.resolution_percentage = 100
            scn.frame_start, scn.frame_end = rng
            sp.overlay.show_overlays = self.ornaments
            if self.fmt == "MP4":
                ims.media_type = 'VIDEO'
                ims.file_format = 'FFMPEG'
                ff.format, ff.codec, ff.constant_rate_factor = 'MPEG4', 'H264', 'MEDIUM'
                r.filepath = base
                out = r.frame_path(frame=rng[0])
                if os.path.exists(out):
                    os.remove(out)
            else:
                ims.media_type = 'IMAGE'
                ims.file_format = 'PNG'
                os.makedirs(base, exist_ok=True)
                r.filepath = os.path.join(base, "frame_")
                out = r.frame_path(frame=rng[0])
            with bpy.context.temp_override(window=w, area=area, region=next(g for g in area.regions if g.type == 'WINDOW')):
                bpy.ops.render.opengl(animation=True)
        finally:
            (r.filepath, r.resolution_percentage, r.resolution_x, r.resolution_y, ims.media_type, ims.file_format, ff.format, ff.codec,
             ff.constant_rate_factor, scn.frame_start, scn.frame_end, sp.overlay.show_overlays) = saved
        if not out or not os.path.exists(out):
            self.report({'ERROR'}, "Playblast produced no file")
            return {'CANCELLED'}
        self.report({'INFO'}, f"Playblast: {out}")
        if self.view and not bpy.app.background:
            subprocess.Popen(["open", out])  # ponytail: macOS default player; other OSes use xdg-open/startfile
        return {'FINISHED'}


# ---------------------------------------------------------------- Render View
def _restore_pref(*_):
    if _rv["pref"] is not None:
        bpy.context.preferences.view.render_display_type = _rv["pref"]
        _rv["pref"] = None


def _after_render(*_):
    _show_result()
    _restore_pref()


class MAYASKIN_OT_render_view(bpy.types.Operator):
    """Open the Render View window (Image Editor on Render Result)"""
    bl_idname = "mayaskin.render_view"
    bl_label = "Render View"

    def execute(self, context):
        w, a = _rv_area()
        if w is None:
            w, a = _new_window("IMAGE_EDITOR")
            if w is None:
                return {'CANCELLED'}
            _rv["win"] = w.as_pointer()
        _show_result()
        return {'FINISHED'}


_HIDDEN = "persp (hidden)"


def _persp_camera(context):
    """Maya always renders through its hidden "persp" camera; with no scene camera, build/refresh one from the 3D view."""
    scn = context.scene
    if scn.camera is not None and scn.camera.name != "persp":
        return
    w, a = _win_area(context, "VIEW_3D")
    if a is None:
        return
    sp = a.spaces.active
    rv3d = sp.region_3d
    cam = bpy.data.objects.get("persp")
    if cam is None:
        cam = bpy.data.objects.new("persp", bpy.data.cameras.new("persp"))
        cam.hide_viewport = cam.hide_select = True
    # Maya hides persp/top/front/side: park it in a view-layer-excluded collection (still renders, not listed in the Outliner)
    hid = bpy.data.collections.get(_HIDDEN) or bpy.data.collections.new(_HIDDEN)
    if hid.name not in scn.collection.children:
        scn.collection.children.link(hid)
    if cam.name not in hid.objects:
        hid.objects.link(cam)
    for c in cam.users_collection:
        if c is not hid:
            c.objects.unlink(cam)
    lc = context.view_layer.layer_collection.children.get(hid.name)
    if lc is not None:
        lc.exclude = True
    cam.matrix_world = rv3d.view_matrix.inverted()
    cam.data.lens, cam.data.clip_start, cam.data.clip_end = sp.lens, sp.clip_start, sp.clip_end
    scn.camera = cam


class MAYASKIN_OT_render(bpy.types.Operator):
    """Render the current frame into the Render View window"""
    bl_idname = "mayaskin.render"
    bl_label = "Render the current frame"

    def execute(self, context):
        bpy.ops.mayaskin.render_view()
        _persp_camera(context)
        pv = context.preferences.view
        if _rv["pref"] is None:
            _rv["pref"] = pv.render_display_type
        pv.render_display_type = 'NONE'  # no extra Blender render window; the result shows in ours
        try:
            bpy.ops.render.render('INVOKE_DEFAULT', use_viewport=False)
        except RuntimeError:  # e.g. no camera: don't leave the user pref changed
            _restore_pref()
            raise
        bpy.app.timers.register(self._poll, first_interval=0.3)
        return {'FINISHED'}

    @staticmethod
    def _poll():
        _show_result()
        return None if not bpy.app.is_job_running('RENDER') else 0.5  # follow progress until done


def _slots(context):
    img = bpy.data.images.get("Render Result")
    return img, (img.render_slots if img else None)


class MAYASKIN_OT_rv_keep(bpy.types.Operator):
    """Keep Image: the current render stays in its slot, the next render goes to a new one"""
    bl_idname = "mayaskin.rv_keep"
    bl_label = "Keep Image"

    def execute(self, context):
        img, slots = _slots(context)
        if img is None:
            return {'CANCELLED'}
        if slots.active_index + 1 >= len(slots):  # Blender pre-allocates 8 slots; grow only past the last
            slots.new()
        slots.active_index += 1
        return {'FINISHED'}


class MAYASKIN_OT_rv_remove(bpy.types.Operator):
    """Remove Image: delete the active kept image (clears the last one)"""
    bl_idname = "mayaskin.rv_remove"
    bl_label = "Remove Image"

    def execute(self, context):
        img, slots = _slots(context)
        w, a = _rv_area()
        if img is None:
            return {'CANCELLED'}
        ctx = {"window": w, "area": a, "space_data": a.spaces.active} if a else {}
        with bpy.context.temp_override(**ctx):
            if len(slots) > 1:
                bpy.ops.image.remove_render_slot()
            else:
                bpy.ops.image.clear_render_slot()
        return {'FINISHED'}


class MAYASKIN_OT_rv_step(bpy.types.Operator):
    """Show the next / previous kept image"""
    bl_idname = "mayaskin.rv_step"
    bl_label = "Step Kept Image"
    delta: IntProperty(default=1)

    def execute(self, context):
        img, slots = _slots(context)
        if img is None:
            return {'CANCELLED'}
        slots.active_index = (slots.active_index + self.delta) % len(slots)
        return {'FINISHED'}


class MAYASKIN_OT_rv_snapshot(bpy.types.Operator):
    """Snapshot: copy the current Render Result into a packed image 'Snapshot <n>'"""
    bl_idname = "mayaskin.rv_snapshot"
    bl_label = "Snapshot"

    def execute(self, context):
        img = bpy.data.images.get("Render Result")
        if img is None:
            self.report({'ERROR'}, "Nothing rendered yet")
            return {'CANCELLED'}
        _rv["snap"] += 1
        path = os.path.join(bpy.app.tempdir, f"snapshot_{_rv['snap']}.png")
        try:
            img.save_render(path, scene=context.scene)
        except RuntimeError as e:
            self.report({'ERROR'}, str(e))
            return {'CANCELLED'}
        snap = bpy.data.images.load(path)
        snap.pack()
        snap.name = f"Snapshot {_rv['snap']}"
        snap.use_fake_user = True
        return {'FINISHED'}


class MAYASKIN_OT_ipr(bpy.types.Operator):
    """IPR: toggle Rendered shading in the 3D view"""
    bl_idname = "mayaskin.ipr"
    bl_label = "IPR"

    def execute(self, context):
        w, a = _win_area(context, "VIEW_3D")
        if a is None:
            return {'CANCELLED'}
        sh = a.spaces.active.shading
        key = a.as_pointer()
        if sh.type == 'RENDERED':
            sh.type = _rv["shading"].pop(key, 'SOLID')
        else:
            _rv["shading"][key] = sh.type
            sh.type = 'RENDERED'
        return {'FINISHED'}


class MAYASKIN_OT_render_settings(bpy.types.Operator):
    """Open the Render Settings window (Properties editor on the Render tab)"""
    bl_idname = "mayaskin.render_settings"
    bl_label = "Render Settings"

    def execute(self, context):
        w, a = _new_window("PROPERTIES")
        if w is None:
            return {'CANCELLED'}
        with bpy.context.temp_override(window=w, area=a):
            a.spaces.active.context = 'RENDER'
        return {'FINISHED'}


def _header(self, context):
    sd = context.space_data
    if sd.mode != 'VIEW' or not (sd.image is None or sd.image.type == 'RENDER_RESULT'):
        return
    L = self.layout
    L.separator()
    r = L.row(align=True)
    r.operator("mayaskin.render", text="", icon='RENDER_STILL')
    r.operator("mayaskin.rv_snapshot", text="", icon='CAMERA_DATA')
    r.operator("mayaskin.rv_keep", text="", icon='DUPLICATE')
    r.operator("mayaskin.rv_remove", text="", icon='TRASH')
    r.operator("mayaskin.rv_step", text="", icon='TRIA_LEFT').delta = -1
    r.operator("mayaskin.rv_step", text="", icon='TRIA_RIGHT').delta = 1
    r = L.row(align=True)
    r.prop(context.scene.render, "use_border", text="", icon='SELECT_SET')
    r.operator("mayaskin.ipr", text="IPR", icon='SHADING_RENDERED')


_classes = (MAYASKIN_OT_playblast, MAYASKIN_OT_render_view, MAYASKIN_OT_render, MAYASKIN_OT_rv_keep,
            MAYASKIN_OT_rv_remove, MAYASKIN_OT_rv_step, MAYASKIN_OT_rv_snapshot, MAYASKIN_OT_ipr,
            MAYASKIN_OT_render_settings)


def register():
    for c in _classes:
        bpy.utils.register_class(c)
    bpy.types.IMAGE_HT_header.append(_header)
    for h in (bpy.app.handlers.render_complete, bpy.app.handlers.render_cancel):
        h.append(_after_render)
    kc = bpy.context.window_manager.keyconfigs.addon
    if kc is not None:  # None in background mode
        km = kc.keymaps.new("Image", space_type="IMAGE_EDITOR")
        for key, d in (("LEFT_ARROW", -1), ("RIGHT_ARROW", 1)):  # Maya: Ctrl+arrows = previous / next stored image
            kmi = km.keymap_items.new("mayaskin.rv_step", key, "PRESS", ctrl=True)
            kmi.properties.delta = d
            _items.append((km, kmi))


def unregister():
    for km, kmi in _items:
        km.keymap_items.remove(kmi)
    _items.clear()
    for h in (bpy.app.handlers.render_complete, bpy.app.handlers.render_cancel):
        if _after_render in h:
            h.remove(_after_render)
    _restore_pref()
    bpy.types.IMAGE_HT_header.remove(_header)
    for c in reversed(_classes):
        bpy.utils.unregister_class(c)
