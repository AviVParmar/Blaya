import math
import bpy

_SKIP = {"rna_type", "name", "type", "is_override_data", "persistent_uid", "use_pin_to_last",
         "show_viewport", "show_render", "show_in_editmode", "show_on_cage", "show_expanded",
         "is_active", "is_override_data", "execution_time"}


def _channels(ob):
    rot = {"QUATERNION": "rotation_quaternion", "AXIS_ANGLE": "rotation_axis_angle"}.get(
        ob.rotation_mode, "rotation_euler")
    return [("location", "Translate"), (rot, "Rotate"), ("scale", "Scale")]


def _mod_props(mod, limit=8):
    out = []
    for p in mod.bl_rna.properties:
        if p.identifier in _SKIP or p.is_hidden or p.is_readonly or p.type in {"POINTER", "COLLECTION"}:
            continue
        out.append(p.identifier)
        if len(out) >= limit:
            break
    return out


# ---- channel selection / lock / hide state -------------------------------------------------
GROUPS = (("location", "Translate"), ("rotation", "Rotate"), ("scale", "Scale"))
_MOD_KEY = {  # curated INPUTS properties (Maya shows the construction node's main attributes)
    "SUBSURF": ("levels", "render_levels"), "BEVEL": ("width", "segments", "limit_method"),
    "ARRAY": ("count", "relative_offset_displace"), "MIRROR": ("use_axis", "use_clip"),
    "SOLIDIFY": ("thickness", "offset"), "DECIMATE": ("ratio",), "SCREW": ("angle", "steps"),
    "WIREFRAME": ("thickness",), "DISPLACE": ("strength", "mid_level"), "SMOOTH": ("factor", "iterations"),
    "SIMPLE_DEFORM": ("deform_method", "angle", "deform_axis", "limits"), "LATTICE": ("object", "strength"),
    "HOOK": ("object", "strength"), "WAVE": ("height", "width", "narrowness"),
    "CORRECTIVE_SMOOTH": ("factor", "iterations"), "SURFACE_DEFORM": ("target", "strength"),
    "SHRINKWRAP": ("target", "wrap_method", "offset"),
}
_DATA_KEY = {"CAMERA": ("lens", "clip_start", "clip_end"), "LIGHT": ("energy", "color"),
             "CURVE": ("resolution_u", "bevel_depth"), "EMPTY": ()}


def _sel(wm):
    return set(wm.mayaskin_chan_sel.split())


def _rot_prop(ob):
    return {"QUATERNION": "rotation_quaternion", "AXIS_ANGLE": "rotation_axis_angle"}.get(ob.rotation_mode, "rotation_euler")


def _prop(ob, grp):
    return _rot_prop(ob) if grp == "rotation" else grp


def _hidden(ob):
    return set(ob.get("_mayaskin_hidden", "").split())


def _get_lock(ob, grp, i):
    if grp == "rotation" and len(getattr(ob, _prop(ob, grp))) == 4:
        return ob.lock_rotation_w if i == 0 else ob.lock_rotation[i - 1]
    return getattr(ob, "lock_" + grp)[i]


def _set_lock(ob, grp, i, v):
    if grp == "rotation" and len(getattr(ob, _prop(ob, grp))) == 4:
        if i == 0:
            ob.lock_rotation_w = v
            ob.lock_rotations_4d = True
        else:
            ob.lock_rotation[i - 1] = v
    else:
        getattr(ob, "lock_" + grp)[i] = v


def _chan_list(ob, keys=None, skip_locked=False):
    """[(data_path, index, 'grp:i')] for the given channel keys (None = every T/R/S channel)."""
    out = []
    for grp, _ in GROUPS:
        p = _prop(ob, grp)
        for i in range(len(getattr(ob, p))):
            k = f"{grp}:{i}"
            if (keys is None or k in keys) and not (skip_locked and _get_lock(ob, grp, i)):
                out.append((p, i, k))
    return out


def _objects(context):
    obs = list(context.selected_objects)
    if context.active_object and context.active_object not in obs:
        obs.append(context.active_object)
    return obs


def _fcurves(ob):
    ad = ob.animation_data
    if not (ad and ad.action and ad.action_slot):
        return []
    from bpy_extras import anim_utils
    cb = anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot)
    return list(cb.fcurves) if cb else []


class MAYASKIN_OT_channel_select(bpy.types.Operator):
    """Click a channel name to select it (Ctrl/Shift-click to extend); empty key clears"""
    bl_idname = "mayaskin.channel_select"
    bl_label = "Select Channel"
    key: bpy.props.StringProperty()
    extend: bpy.props.BoolProperty(options={"SKIP_SAVE"})

    def invoke(self, context, event):
        self.extend = event.ctrl or event.shift
        return self.execute(context)

    def execute(self, context):
        wm = context.window_manager
        cur = _sel(wm)
        if not self.key:
            cur = set()
        elif self.extend:
            cur ^= {self.key}
        else:
            cur = set() if cur == {self.key} else {self.key}
        wm.mayaskin_chan_sel = " ".join(sorted(cur))
        return {"FINISHED"}


def _retweak(obs):
    """A channel keyed for the first time inside NLA tweak mode is not evaluated until the mode is re-entered (Blender relations)."""
    for ob in obs:
        ad = ob.animation_data
        if ad and ad.use_tweak_mode:
            ad.use_tweak_mode = False
            ad.use_tweak_mode = True


class MAYASKIN_OT_key_selected(bpy.types.Operator):
    """Key the selected channels (all translate/rotate/scale when none are selected)"""
    bl_idname = "mayaskin.key_selected"
    bl_label = "Key Selected"
    bl_options = {"REGISTER", "UNDO"}
    all: bpy.props.BoolProperty(name="All Keyable", default=False)
    breakdown: bpy.props.BoolProperty(name="Breakdown", default=False)

    def execute(self, context):
        sel = None if self.all else (_sel(context.window_manager) or None)
        obs = _objects(context)
        for ob in obs:
            for p, i, _ in _chan_list(ob, sel, skip_locked=True):
                ob.keyframe_insert(p, index=i, keytype="BREAKDOWN" if self.breakdown else "KEYFRAME")
        _retweak(obs)
        self.report({"INFO"}, f"Keyed {len(obs)} object(s)")
        return {"FINISHED"}


class MAYASKIN_OT_channel_lock(bpy.types.Operator):
    """Lock / unlock / hide the selected channels"""
    bl_idname = "mayaskin.channel_lock"
    bl_label = "Channel State"
    bl_options = {"REGISTER", "UNDO"}
    mode: bpy.props.EnumProperty(items=[("LOCK", "Lock Selected", ""), ("UNLOCK", "Unlock Selected", ""),
                                        ("HIDE", "Hide Selected", ""), ("LOCKHIDE", "Lock and Hide Selected", ""),
                                        ("SHOWALL", "Show All", "")])

    def execute(self, context):
        sel = _sel(context.window_manager)
        if not sel and self.mode != "SHOWALL":
            self.report({"WARNING"}, "No channels selected (click a channel name)")
            return {"CANCELLED"}
        for ob in _objects(context):
            hid = _hidden(ob)
            for grp, i in ((k.split(":")[0], int(k.split(":")[1])) for k in sel):
                if i >= len(getattr(ob, _prop(ob, grp))):
                    continue
                if self.mode in {"LOCK", "LOCKHIDE"}:
                    _set_lock(ob, grp, i, True)
                elif self.mode == "UNLOCK":
                    _set_lock(ob, grp, i, False)
                if self.mode in {"HIDE", "LOCKHIDE"}:
                    hid.add(f"{grp}:{i}")
            if self.mode == "SHOWALL":
                hid = set()
            ob["_mayaskin_hidden"] = " ".join(sorted(hid))
        return {"FINISHED"}


class MAYASKIN_OT_channel_mute(bpy.types.Operator):
    """Mute / unmute the animation on the selected channels (all when none selected)"""
    bl_idname = "mayaskin.channel_mute"
    bl_label = "Mute"
    bl_options = {"REGISTER", "UNDO"}
    mute: bpy.props.BoolProperty(default=True)
    all: bpy.props.BoolProperty(name="All", default=False)

    def execute(self, context):
        sel = None if self.all else (_sel(context.window_manager) or None)
        for ob in _objects(context):
            for p, i, _ in _chan_list(ob, sel):
                for fc in _fcurves(ob):
                    if fc.data_path == p and fc.array_index == i:
                        fc.mute = self.mute
        return {"FINISHED"}


class MAYASKIN_OT_channel_delete_keys(bpy.types.Operator):
    """Delete the keys of the selected channels at the current frame"""
    bl_idname = "mayaskin.channel_delete_keys"
    bl_label = "Delete Selected Keys"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        sel = _sel(context.window_manager) or None
        for ob in _objects(context):
            for p, i, _ in _chan_list(ob, sel):
                try:
                    ob.keyframe_delete(p, index=i)
                except RuntimeError:
                    pass  # channel had no key
        return {"FINISHED"}


_cbclip = {}  # Cut/Copy/Paste Selected: (data_path, index) -> value at the copy frame


class MAYASKIN_OT_channel_clip(bpy.types.Operator):
    """Cut / copy / paste the selected channels' keys at the current frame (all channels when none selected)"""
    bl_idname = "mayaskin.channel_clip"
    bl_label = "Channel Clipboard"
    bl_options = {"REGISTER", "UNDO"}
    mode: bpy.props.EnumProperty(items=[("CUT", "Cut", ""), ("COPY", "Copy", ""), ("PASTE", "Paste", "")])

    def execute(self, context):
        sel, f = _sel(context.window_manager) or None, context.scene.frame_current
        ob = context.active_object
        if ob is None:
            return {"CANCELLED"}
        if self.mode == "PASTE":
            for o in _objects(context):
                for p, i, _ in _chan_list(o, sel, skip_locked=True):
                    if (p, i) in _cbclip:
                        getattr(o, p)[i] = _cbclip[p, i]
                        o.keyframe_insert(p, index=i, frame=f)
            _retweak(_objects(context))
            return {"FINISHED"}
        _cbclip.clear()
        for p, i, _ in _chan_list(ob, sel):
            fc = next((c for c in _fcurves(ob) if c.data_path == p and c.array_index == i), None)
            if fc and any(abs(k.co.x - f) < 1e-4 for k in fc.keyframe_points):
                _cbclip[p, i] = fc.evaluate(f)
                if self.mode == "CUT":
                    ob.keyframe_delete(p, index=i, frame=f)
        return {"FINISHED"}


class MAYASKIN_OT_channel_break(bpy.types.Operator):
    """Break Connections: remove the animation curves and drivers of the selected channels"""
    bl_idname = "mayaskin.channel_break"
    bl_label = "Break Connections"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        sel = _sel(context.window_manager)
        if not sel:
            self.report({"WARNING"}, "No channels selected (click a channel name)")
            return {"CANCELLED"}
        for ob in _objects(context):
            for p, i, _ in _chan_list(ob, sel):
                for fc in _fcurves(ob):
                    if fc.data_path == p and fc.array_index == i:
                        _channelbag(ob).fcurves.remove(fc)
                        break
                try:
                    ob.driver_remove(p, i)
                except TypeError:
                    pass
        return {"FINISHED"}


def _channelbag(ob):
    from bpy_extras import anim_utils
    ad = ob.animation_data
    return anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot)


class MAYASKIN_OT_channel_freeze(bpy.types.Operator):
    """Freeze Transformations: apply translate / rotate / scale of the selected objects"""
    bl_idname = "mayaskin.channel_freeze"
    bl_label = "Freeze Transformations"
    bl_options = {"REGISTER", "UNDO"}
    what: bpy.props.EnumProperty(items=[("location", "Translate", ""), ("rotation", "Rotate", ""),
                                        ("scale", "Scale", ""), ("ALL", "All", "")])

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and bool(context.selected_objects)

    def execute(self, context):
        a = self.what == "ALL"
        return bpy.ops.object.transform_apply(location=a or self.what == "location",
                                              rotation=a or self.what == "rotation", scale=a or self.what == "scale")


class MAYASKIN_OT_delete_history(bpy.types.Operator):
    """Remove all modifiers (construction history) from the selected objects"""
    bl_idname = "mayaskin.delete_history"
    bl_label = "Delete History"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        for ob in _objects(context):
            ob.modifiers.clear()
        return {"FINISHED"}


class MAYASKIN_OT_pick_object(bpy.types.Operator):
    """Show this object in the Channel Box"""
    bl_idname = "mayaskin.pick_object"
    bl_label = "Pick Object"
    name: bpy.props.StringProperty()

    def execute(self, context):
        ob = bpy.data.objects.get(self.name)
        if ob is None:
            return {"CANCELLED"}
        context.view_layer.objects.active = ob
        return {"FINISHED"}


# Maya virtual slider: MMB-drag in the viewport scrubs the selected channels
_SPEED = {"location": 0.01, "rotation": 0.5, "scale": 0.005}  # per pixel (rotation in degrees)


class MAYASKIN_OT_channel_drag(bpy.types.Operator):
    """Virtual slider: middle-drag in the viewport edits the selected channels"""
    bl_idname = "mayaskin.channel_drag"
    bl_label = "Channel Virtual Slider"
    bl_options = {"REGISTER", "UNDO", "BLOCKING"}

    @classmethod
    def poll(cls, context):
        return (context.area and context.area.type == "VIEW_3D" and context.active_object is not None
                and bool(context.window_manager.mayaskin_chan_sel))

    def invoke(self, context, event):
        sel = _sel(context.window_manager)
        self._x0 = event.mouse_x
        self._items = []  # (ob, data_path, index, grp, start value)
        for ob in _objects(context):
            for p, i, k in _chan_list(ob, sel, skip_locked=True):
                self._items.append((ob, p, i, k.split(":")[0], getattr(ob, p)[i]))
        if not self._items:
            return {"PASS_THROUGH"}
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def _apply(self, event):
        # ctrl = slow, shift = fast (Maya modifiers)
        mult = 0.1 if event.ctrl else 10.0 if event.shift else 1.0
        d = (event.mouse_x - self._x0) * mult
        for ob, p, i, grp, v0 in self._items:
            getattr(ob, p)[i] = v0 + (math.radians(d * _SPEED[grp]) if grp == "rotation" else d * _SPEED[grp])

    def modal(self, context, event):
        if event.type == "MOUSEMOVE":
            self._apply(event)
        elif event.type == "MIDDLEMOUSE" and event.value == "RELEASE":
            return {"FINISHED"}
        elif event.type in {"ESC", "RIGHTMOUSE"}:
            for ob, p, i, _, v0 in self._items:
                getattr(ob, p)[i] = v0
            return {"CANCELLED"}
        return {"RUNNING_MODAL"}


class MAYASKIN_OT_layer_from_selection(bpy.types.Operator):
    """Create a display layer (collection); with objects selected, puts them in it"""
    bl_idname = "mayaskin.layer_from_selection"
    bl_label = "New Layer from Selection"
    bl_options = {"REGISTER", "UNDO"}
    empty: bpy.props.BoolProperty(name="Empty Layer", default=False)

    def execute(self, context):
        coll = bpy.data.collections.new("layer1")  # Blender uniquifies: layer2...
        context.scene.collection.children.link(coll)
        for ob in ([] if self.empty else context.selected_objects):
            for c in ob.users_collection:
                c.objects.unlink(ob)
            coll.objects.link(ob)
        return {"FINISHED"}


# ---- UI -------------------------------------------------------------------------------------
class MAYASKIN_MT_cb_channels(bpy.types.Menu):
    bl_label = "Channels"

    def draw(self, context):
        l = self.layout
        l.operator("mayaskin.key_selected", text="Key Selected").all = False
        l.operator("mayaskin.key_selected", text="Key All Keyable").all = True
        op = l.operator("mayaskin.key_selected", text="Breakdown Selected")
        op.breakdown = True
        l.separator()
        l.operator("mayaskin.channel_mute", text="Mute Selected").mute = True
        l.operator("mayaskin.channel_mute", text="Unmute Selected").mute = False
        l.separator()
        for m, t in (("LOCK", "Lock Selected"), ("UNLOCK", "Unlock Selected"), ("HIDE", "Hide Selected"),
                     ("LOCKHIDE", "Lock and Hide Selected")):
            l.operator("mayaskin.channel_lock", text=t).mode = m
        l.separator()
        l.operator("mayaskin.channel_delete_keys", text="Delete Selected Keys")
        l.operator("mayaskin.channel_select", text="Deselect All Channels").key = ""


class MAYASKIN_MT_cb_edit(bpy.types.Menu):
    bl_label = "Edit"

    def draw(self, context):
        l = self.layout
        l.operator("mayaskin.channel_delete_keys", text="Delete Keys on Selected Channels")
        l.menu("MAYASKIN_MT_cb_names", text="Channel Names")
        l.operator("mayaskin.delete_history", text="Delete History")
        l.separator()
        l.operator("screen.animation_play", text="Play")


class MAYASKIN_MT_cb_object(bpy.types.Menu):
    bl_label = "Object"

    def draw(self, context):
        for ob in _objects(context):
            self.layout.operator("mayaskin.pick_object", text=ob.name, icon="OBJECT_DATA").name = ob.name


class MAYASKIN_MT_cb_show(bpy.types.Menu):
    bl_label = "Show"

    def draw(self, context):
        wm = context.window_manager
        self.layout.operator("mayaskin.channel_lock", text="Show All").mode = "SHOWALL"
        self.layout.separator()
        for p in ("translate", "rotate", "scale", "custom", "shapes", "inputs"):
            self.layout.prop(wm, f"mayaskin_cb_show_{p}", text=p.capitalize())


def _name(grp, label, i, n, mode):
    ax = "XYZW"[i] if n == 4 else "XYZ"[i]
    return {"LONG": f"{ {'location': 'translate'}.get(grp, grp) }{ax}",
            "SHORT": f"{grp[0]}{ax.lower()}"}.get(mode, f"{label} {ax}")


class MAYASKIN_MT_cb_names(bpy.types.Menu):
    bl_label = "Channel Names"

    def draw(self, context):
        self.layout.prop(context.window_manager, "mayaskin_cb_names", expand=True)


class MAYASKIN_MT_cb_freeze(bpy.types.Menu):
    bl_label = "Freeze"

    def draw(self, context):
        for w, t in (("location", "Translate"), ("rotation", "Rotate"), ("scale", "Scale"), ("ALL", "All")):
            self.layout.operator("mayaskin.channel_freeze", text=t).what = w


class MAYASKIN_MT_cb_editors(bpy.types.Menu):
    bl_label = "Editors"

    def draw(self, context):
        for ui, t in (("FCURVES", "Graph Editor"), ("DOPESHEET", "Dope Sheet")):
            op = self.layout.operator("mayaskin.open_editor", text=t)
            op.ui_type, op.mode = ui, "window"


def _draw_context(l):
    """Maya Channel Box right-click menu."""
    l.operator("mayaskin.key_selected", text="Key Selected").all = False
    l.operator("mayaskin.key_selected", text="Key All Keyable").all = True
    l.operator("mayaskin.key_selected", text="Breakdown Selected").breakdown = True
    op = l.operator("mayaskin.key_selected", text="Breakdown All")
    op.breakdown, op.all = True, True
    l.separator()
    l.operator("mayaskin.channel_mute", text="Mute Selected").mute = True
    op = l.operator("mayaskin.channel_mute", text="Mute All")
    op.mute, op.all = True, True
    op = l.operator("mayaskin.channel_mute", text="Unmute Selected")
    op.mute = False
    op = l.operator("mayaskin.channel_mute", text="Unmute All")
    op.mute, op.all = False, True
    l.separator()
    for m, t in (("CUT", "Cut Selected"), ("COPY", "Copy Selected"), ("PASTE", "Paste Selected")):
        l.operator("mayaskin.channel_clip", text=t).mode = m
    l.operator("mayaskin.channel_delete_keys", text="Delete Selected")
    l.separator()
    l.menu("MAYASKIN_MT_cb_freeze", text="Freeze")
    l.operator("mayaskin.channel_break", text="Break Connections")
    l.separator()
    for m, t in (("LOCK", "Lock Selected"), ("UNLOCK", "Unlock Selected"), ("HIDE", "Hide Selected"),
                 ("LOCKHIDE", "Lock and Hide Selected")):
        l.operator("mayaskin.channel_lock", text=t).mode = m
    l.separator()
    l.menu("MAYASKIN_MT_cb_editors", text="Editors")
    l.menu("MAYASKIN_MT_cb_names", text="Channel Names")


_XFORM = {"location", "rotation_euler", "rotation_quaternion", "rotation_axis_angle", "scale"}


def _button_menu(self, context):
    """Appended to Blender's RMB-on-button menu: Maya's Channel Box menu on the sidebar's Channel Box tab."""
    bp, bo = getattr(context, "button_pointer", None), getattr(context, "button_operator", None)
    if not (context.region and context.region.type == "UI" and context.area.type == "VIEW_3D"):
        return
    if (bo is not None and bo.bl_rna.identifier == "MAYASKIN_OT_channel_select") or (
            isinstance(bp, bpy.types.Object) and getattr(context, "button_prop", None) is not None
            and context.button_prop.identifier in _XFORM):
        self.layout.separator()
        _draw_context(self.layout)


class MAYASKIN_PT_channelbox(bpy.types.Panel):
    bl_label = "Channel Box"
    bl_idname = "MAYASKIN_PT_channelbox"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Channel Box"

    def draw(self, context):
        lay = self.layout
        wm = context.window_manager
        ob = context.active_object
        row = lay.row(align=True)
        for m in ("channels", "edit", "object", "show"):
            row.menu(f"MAYASKIN_MT_cb_{m}")
        if ob is None:
            lay.label(text="Nothing selected")
            return
        # ponytail: multi-edit relies on Blender's native Alt+edit (applies to all selected)
        lay.prop(ob, "name", text="")
        sel, hid = _sel(wm), _hidden(ob)
        col = lay.column(align=True)
        for grp, label in GROUPS:
            if not getattr(wm, f"mayaskin_cb_show_{ {'location': 'translate', 'rotation': 'rotate'}.get(grp, grp) }"):
                continue
            p = _prop(ob, grp)
            n = len(getattr(ob, p))
            for i in range(n):
                k = f"{grp}:{i}"
                if k in hid:
                    continue
                split = col.split(factor=0.45, align=True)
                on = k in sel
                split.operator("mayaskin.channel_select", text=_name(grp, label, i, n, wm.mayaskin_cb_names),
                               emboss=on, depress=on).key = k
                f = split.row(align=True)
                f.enabled = not _get_lock(ob, grp, i)  # locked = greyed, not editable (Maya grey field)
                f.prop(ob, p, index=i, text="")
        col.prop(ob, "hide_viewport", text="Visibility", invert_checkbox=True, toggle=True)

        keys = [k for k in ob.keys() if not k.startswith("_")]
        if keys and wm.mayaskin_cb_show_custom:
            col = lay.column(align=True)
            for k in keys:
                if isinstance(ob[k], (int, float, str, bool)):
                    col.prop(ob, f'["{k}"]', text=k)

        if ob.data is not None and wm.mayaskin_cb_show_shapes:
            lay.label(text="SHAPES")
            box = lay.box()
            box.prop(ob.data, "name", text="", icon=f"{'MESH' if ob.type == 'MESH' else 'OBJECT'}_DATA")
            for p in _DATA_KEY.get(ob.type, ()):
                if hasattr(ob.data, p):
                    box.prop(ob.data, p)
        if ob.modifiers and wm.mayaskin_cb_show_inputs:
            lay.label(text="INPUTS")
            for mod in ob.modifiers:
                box = lay.box()
                row = box.row()
                row.prop(mod, "show_expanded", text="", emboss=False)
                row.label(text=mod.name, icon="MODIFIER")
                if mod.show_expanded:
                    for p in _MOD_KEY.get(mod.type) or _mod_props(mod):
                        box.prop(mod, p)


def _draw_layers(lay, lc, depth=0):
    for child in lc.children:
        c = child.collection
        if c.name == "persp (hidden)":  # renderview's parked Maya persp camera: not a user layer
            continue
        row = lay.row(align=True)
        row.prop(child, "hide_viewport", text="V", toggle=True, invert_checkbox=True)  # visible
        row.prop(c, "hide_viewport", text="P", toggle=True, invert_checkbox=True)      # playback/viewport
        row.prop(c, "hide_select", text="R", toggle=True)                              # template/reference = unselectable
        row.prop(c, "color_tag", text="", icon_only=True)                              # colour swatch
        sub = row.row(align=True)
        sub.alignment = "EXPAND"
        sub.label(text="", icon="BLANK1") if depth else None
        sub.prop(c, "name", text="")
        _draw_layers(lay, child, depth + 1)


# ---- Animation layers (Layer Editor > Anim) -----------------------------------------------------------------------
# Blender 5.2's layered Action (Action.layers) evaluates only one layer/strip, so layers are NLA tracks instead: one
# ADD-blend track + strip per member object, track name == layer name, strip influence (animated, 1 key) == weight.
# The per-scene registry (scene.mayaskin_animlayers) holds the shared name/weight/mute/solo/lock; members are found by name.
BASE = "BaseAnimation"


def _members(scene, name):
    return [(ob, tr) for ob in scene.objects if ob.animation_data for tr in ob.animation_data.nla_tracks if tr.name == name]


def _set_weight(st, w):
    if not st.use_animated_influence:
        st.use_animated_influence = True
    fc = st.fcurves[0] if st.fcurves else None
    if fc and len(fc.keyframe_points) == 1 and abs(fc.keyframe_points[0].co.y - w) > 1e-6:  # >1 key = user keyed the weight: leave it
        kp = fc.keyframe_points[0]
        kp.co = (kp.co.x, w)
        kp.handle_left.y = kp.handle_right.y = w
        fc.update()


def _apply(scene):
    """Push registry state (weight / mute / solo / lock) onto every member track."""
    L = scene.mayaskin_animlayers
    solo = any(l.solo for l in L)
    for l in L:
        for ob, tr in _members(scene, l.name):
            tr.mute = l.mute or (solo and not l.solo)
            tr.lock = l.lock
            ad = ob.animation_data
            if tr.strips and not (ad.use_tweak_mode and ad.nla_tracks.active == tr):  # Blender cannot key into a weighted strip
                _set_weight(tr.strips[0], l.weight)
    for ob, tr in _members(scene, BASE):
        tr.mute = solo


def _upd(self, context):
    _apply(context.scene)


class MAYASKIN_AnimLayer(bpy.types.PropertyGroup):
    weight: bpy.props.FloatProperty(name="Weight", default=1.0, min=0.0, max=1.0, update=_upd)
    mute: bpy.props.BoolProperty(name="Mute", description="Mute layer (M)", update=_upd)
    solo: bpy.props.BoolProperty(name="Solo", description="Solo layer: only it (and no base) plays (S)", update=_upd)
    lock: bpy.props.BoolProperty(name="Lock", description="Lock layer against edits (L)", update=_upd)


def _exit_tweak(scene):
    for ob in scene.objects:
        if ob.animation_data and ob.animation_data.use_tweak_mode:
            ob.animation_data.use_tweak_mode = False


def _select_layer(scene, idx):
    """Make a layer (or Base, idx < 0) current: member objects enter NLA tweak mode on its strip so new keys land in it."""
    L = scene.mayaskin_animlayers
    scene.mayaskin_animlayer_active = idx if idx < len(L) else -1
    _exit_tweak(scene)
    _apply(scene)
    for ob, tr in _members(scene, BASE if idx < 0 else L[idx].name):
        if tr.strips and not tr.lock:
            ad = ob.animation_data
            tr.strips[0].use_animated_influence = False  # NLA key remapping refuses animated influence; weight applies again once deselected
            ad.nla_tracks.active = tr
            tr.strips[0].select = True
            ad.use_tweak_mode = True


def _add_member(scene, ob, name):
    ad = ob.animation_data or ob.animation_data_create()
    if ad.use_tweak_mode:
        ad.use_tweak_mode = False
    if any(t.name == name for t in ad.nla_tracks):
        return
    if ad.action and not any(t.name == BASE for t in ad.nla_tracks):  # push the object's own keys down as BaseAnimation
        b = ad.nla_tracks.new()
        b.name = BASE
        b.strips.new(BASE, int(ad.action.frame_range[0]), ad.action)
        ad.action = None
    tr = ad.nla_tracks.new()
    tr.name = name
    s, e = scene.frame_start, scene.frame_end + 1000  # ponytail: fixed strip range; keys outside it are ignored
    st = tr.strips.new(name, s, bpy.data.actions.new(f"{ob.name}_{name}"))
    st.use_sync_length = False
    st.action_frame_start, st.action_frame_end = s, e
    st.frame_end = e
    st.blend_type, st.extrapolation = 'ADD', 'HOLD'
    st.use_animated_influence = True


def _merge(scene, obs):
    """Bake the evaluated stack of each object into a fresh BaseAnimation and drop its layer tracks."""
    from bpy_extras import anim_utils
    opts = anim_utils.BakeOptions(only_selected=False, do_pose=False, do_object=True, do_visual_keying=False, do_constraint_clear=False,
                                  do_parents_clear=False, do_clean=False, do_location=True, do_rotation=True, do_scale=True,
                                  do_bbone=False, do_custom_props=False)
    names = {l.name for l in scene.mayaskin_animlayers} | {BASE}
    for ob in obs:
        ad = ob.animation_data
        if ad.use_tweak_mode:
            ad.use_tweak_mode = False
        act = anim_utils.bake_action(ob, action=None, frames=range(scene.frame_start, scene.frame_end + 1), bake_options=opts)
        ad.action = None
        for t in [t for t in ad.nla_tracks if t.name in names]:
            ad.nla_tracks.remove(t)
        b = ad.nla_tracks.new()
        b.name = BASE
        b.strips.new(BASE, scene.frame_start, act)
    L = scene.mayaskin_animlayers
    for i in reversed(range(len(L))):
        if not _members(scene, L[i].name):
            L.remove(i)


class MAYASKIN_OT_animlayer(bpy.types.Operator):
    """Animation layer actions (Layer Editor > Anim)"""
    bl_idname = "mayaskin.animlayer"
    bl_label = "Anim Layer"
    bl_options = {'REGISTER', 'UNDO'}
    action: bpy.props.EnumProperty(options={'HIDDEN'}, items=[
        ("CREATE_EMPTY", "Create Empty Layer", "New layer with no objects (use Add Selected to fill it)"),
        ("CREATE_SEL", "Create Layer from Selected", "New additive layer containing the selected objects"),
        ("ADD_SEL", "Add Selected Objects to Layer", "Add the selected objects to the current layer"),
        ("SELECT", "Select Layer", "Make the layer current: keys go into it"),
        ("MERGE", "Merge Layers", "Bake the selected objects' layers down into BaseAnimation"),
        ("DELETE", "Delete Layer", "Delete the current layer")])
    index: bpy.props.IntProperty(default=-1, options={'HIDDEN'})

    def execute(self, context):
        sc, a = context.scene, self.action
        L = sc.mayaskin_animlayers
        act = sc.mayaskin_animlayer_active
        sel = _objects(context)
        if a == "SELECT":
            _select_layer(sc, self.index)
            return {'FINISHED'}
        if a in {"CREATE_EMPTY", "CREATE_SEL"}:
            n = 1
            while any(l.name == f"AnimLayer{n}" for l in L):
                n += 1
            if a == "CREATE_SEL" and not sel:
                self.report({'WARNING'}, "Select objects first")
                return {'CANCELLED'}
            l = L.add()
            l.name = f"AnimLayer{n}"
            if a == "CREATE_SEL":
                for ob in sel:
                    _add_member(sc, ob, l.name)
            _apply(sc)
            _select_layer(sc, len(L) - 1)
        elif a == "ADD_SEL":
            if not (0 <= act < len(L)):
                self.report({'WARNING'}, "Select an animation layer first")
                return {'CANCELLED'}
            for ob in sel:
                _add_member(sc, ob, L[act].name)
            _apply(sc)
            _select_layer(sc, act)
        elif a == "DELETE":
            if not (0 <= act < len(L)):
                return {'CANCELLED'}
            _exit_tweak(sc)
            for ob, tr in _members(sc, L[act].name):
                ob.animation_data.nla_tracks.remove(tr)
            L.remove(act)
            _apply(sc)
            _select_layer(sc, -1)
        elif a == "MERGE":
            obs = [ob for ob in sel if ob.animation_data and any(l.name == t.name for t in ob.animation_data.nla_tracks for l in L)]
            if not obs:
                self.report({'WARNING'}, "Selected objects have no animation layers")
                return {'CANCELLED'}
            _merge(sc, obs)
            _select_layer(sc, -1)
        return {'FINISHED'}


class MAYASKIN_PT_layer_editor(bpy.types.Panel):
    bl_label = "Layer Editor"
    bl_idname = "MAYASKIN_PT_layer_editor"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Channel Box"

    def draw(self, context):
        lay, wm = self.layout, context.window_manager
        lay.row().prop(wm, "mayaskin_layer_tab", expand=True)
        tab = wm.mayaskin_layer_tab
        if tab == "DISPLAY":
            row = lay.row(align=True)
            row.operator("mayaskin.layer_from_selection", text="Empty", icon="ADD").empty = True
            row.operator("mayaskin.layer_from_selection", text="From Selection", icon="RESTRICT_SELECT_OFF")
            _draw_layers(lay.column(align=True), context.view_layer.layer_collection)
        elif tab == "RENDER":  # Maya render layers ~ Blender view layers
            col = lay.column(align=True)
            for vl in context.scene.view_layers:
                row = col.row(align=True)
                row.prop(vl, "use", text="")
                row.prop(vl, "name", text="")
        else:  # ANIM: Maya anim layers = additive NLA tracks (one per member object), BaseAnimation at the bottom
            sc = context.scene
            row = lay.row(align=True)
            for a, txt, ic in (("CREATE_EMPTY", "Empty", "ADD"), ("CREATE_SEL", "From Selected", "RESTRICT_SELECT_OFF"),
                               ("ADD_SEL", "", "PLUS"), ("MERGE", "", "AUTOMERGE_ON"), ("DELETE", "", "TRASH")):
                row.operator("mayaskin.animlayer", text=txt, icon=ic).action = a
            col = lay.column(align=True)
            for i in reversed(range(len(sc.mayaskin_animlayers))):
                l = sc.mayaskin_animlayers[i]
                box = col.box().column(align=True)
                sp = box.split(factor=0.5, align=True)
                op = sp.operator("mayaskin.animlayer", text=f"{l.name} ({len(_members(sc, l.name))})", depress=sc.mayaskin_animlayer_active == i)
                op.action, op.index = "SELECT", i
                row = sp.row(align=True)
                row.prop(l, "mute", text="M", toggle=True)
                row.prop(l, "solo", text="S", toggle=True)
                row.prop(l, "lock", text="L", toggle=True)
                box.prop(l, "weight", slider=True)
            row = col.box().row(align=True)
            op = row.operator("mayaskin.animlayer", text=BASE, depress=sc.mayaskin_animlayer_active < 0)
            op.action, op.index = "SELECT", -1


_classes = (MAYASKIN_OT_channel_select, MAYASKIN_OT_key_selected, MAYASKIN_OT_channel_lock, MAYASKIN_OT_channel_mute,
            MAYASKIN_OT_channel_delete_keys, MAYASKIN_OT_channel_clip, MAYASKIN_OT_channel_break,
            MAYASKIN_OT_channel_freeze, MAYASKIN_OT_delete_history, MAYASKIN_OT_pick_object,
            MAYASKIN_OT_channel_drag, MAYASKIN_OT_layer_from_selection, MAYASKIN_AnimLayer, MAYASKIN_OT_animlayer,
            MAYASKIN_MT_cb_names, MAYASKIN_MT_cb_freeze, MAYASKIN_MT_cb_editors, MAYASKIN_MT_cb_channels, MAYASKIN_MT_cb_edit, MAYASKIN_MT_cb_object, MAYASKIN_MT_cb_show,
            MAYASKIN_PT_channelbox, MAYASKIN_PT_layer_editor)
_SHOW = ("translate", "rotate", "scale", "custom", "shapes", "inputs")
_kmi = []


def register():
    wm = bpy.types.WindowManager
    wm.mayaskin_chan_sel = bpy.props.StringProperty()
    wm.mayaskin_cb_names = bpy.props.EnumProperty(name="Channel Names", default="NICE", items=[
        ("NICE", "Nice", "Translate X"), ("LONG", "Long", "translateX"), ("SHORT", "Short", "tx")])
    wm.mayaskin_layer_tab = bpy.props.EnumProperty(items=[("DISPLAY", "Display", ""), ("RENDER", "Render", ""), ("ANIM", "Anim", "")])
    for p in _SHOW:
        setattr(wm, f"mayaskin_cb_show_{p}", bpy.props.BoolProperty(name=p, default=True))
    for c in _classes:
        bpy.utils.register_class(c)
    bpy.types.Scene.mayaskin_animlayers = bpy.props.CollectionProperty(type=MAYASKIN_AnimLayer)
    bpy.types.Scene.mayaskin_animlayer_active = bpy.props.IntProperty(default=-1)
    bpy.types.UI_MT_button_context_menu.append(_button_menu)
    kc = bpy.context.window_manager.keyconfigs.addon
    if kc:  # poll fails (no channel selected) -> MMB falls through to the navigation bindings
        km = kc.keymaps.new("3D View", space_type="VIEW_3D", region_type="WINDOW")
        _kmi.append((km, km.keymap_items.new("mayaskin.channel_drag", "MIDDLEMOUSE", "PRESS")))


def unregister():
    for km, kmi in _kmi:
        km.keymap_items.remove(kmi)
    _kmi.clear()
    bpy.types.UI_MT_button_context_menu.remove(_button_menu)
    del bpy.types.Scene.mayaskin_animlayers, bpy.types.Scene.mayaskin_animlayer_active
    for c in reversed(_classes):
        bpy.utils.unregister_class(c)
    wm = bpy.types.WindowManager
    for p in _SHOW:
        delattr(wm, f"mayaskin_cb_show_{p}")
    del wm.mayaskin_chan_sel, wm.mayaskin_layer_tab, wm.mayaskin_cb_names
