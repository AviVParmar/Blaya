"""Maya hotkey behaviours that need code: smooth preview (1/2/3), hold-to-snap (X/C/V/J), pivot edit (D),
soft select + radius drag (B), virtual time slider (K), view history ([ / ]), group (Ctrl+G), background cycle (Alt+B).
Bindings live in config/keymap.json."""
import math
import bmesh
import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty
from mathutils import Matrix, Quaternion, Vector

PREVIEW = "SmoothPreview"
_BG = (  # Alt+B: gradient, black, dark grey, light grey
    ('LINEAR', (0.54, 0.6, 0.66), (0.2, 0.22, 0.25)),
    ('SINGLE_COLOR', (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)),
    ('SINGLE_COLOR', (0.24, 0.24, 0.24), (0.24, 0.24, 0.24)),
    ('SINGLE_COLOR', (0.6, 0.6, 0.6), (0.6, 0.6, 0.6)),
)
_bg = [0]
PX_PER_FRAME = 5
# --- view history (pure functions on plain tuples so they test headless) ---------------------------
_hist = {}  # area pointer -> {"items": [state], "i": index, "prev": last sample}
MAX_HIST = 100


def _state(rv3d):
    return (tuple(round(v, 4) for v in rv3d.view_location), tuple(round(v, 4) for v in rv3d.view_rotation),
            round(rv3d.view_distance, 4), rv3d.view_perspective)


def hist_sample(key, st):
    """Record st once the view has settled (same as the previous sample)."""
    h = _hist.setdefault(key, {"items": [st], "i": 0, "prev": st})
    if st == h["prev"] and st != h["items"][h["i"]]:
        del h["items"][h["i"] + 1:]
        h["items"].append(st)
        h["i"] += 1
        if len(h["items"]) > MAX_HIST:
            del h["items"][0]
            h["i"] -= 1
    h["prev"] = st


def hist_step(key, st, n):
    """Flush the current view, move n entries; return the state to apply or None."""
    h = _hist.setdefault(key, {"items": [st], "i": 0, "prev": st})
    h["prev"] = st
    hist_sample(key, st)
    j = h["i"] + n
    if not 0 <= j < len(h["items"]):
        return None
    h["i"], h["prev"] = j, h["items"][j]
    return h["items"][j]


def _sampler():
    try:
        for w in bpy.context.window_manager.windows:
            for a in w.screen.areas:
                if a.type == 'VIEW_3D' and a.spaces.active.region_3d.view_perspective != 'CAMERA':
                    hist_sample(a.as_pointer(), _state(a.spaces.active.region_3d))
    except Exception:
        pass
    return 0.25


class MAYASKIN_OT_view_history(bpy.types.Operator):
    """Undo / redo the last view (camera) change"""
    bl_idname = "mayaskin.view_history"
    bl_label = "View History"

    step: IntProperty(default=-1)

    @classmethod
    def poll(cls, context):
        return context.area is not None and context.area.type == 'VIEW_3D' and context.space_data.region_3d is not None

    def execute(self, context):
        rv = context.space_data.region_3d
        st = hist_step(context.area.as_pointer(), _state(rv), self.step)
        if st is None:
            self.report({'INFO'}, "No more view history")
            return {'CANCELLED'}
        rv.view_location, rv.view_rotation, rv.view_distance = Vector(st[0]), Quaternion(st[1]), st[2]
        if st[3] != 'CAMERA':
            rv.view_perspective = st[3]
        return {'FINISHED'}


# --- hold-to-X modal --------------------------------------------------------------------------------
_SET = {
    "GRID": {"use_snap": True, "snap_elements": {'GRID'}},
    "STEP": {"use_snap": True, "snap_elements": {'INCREMENT'}},
    "CURVE": {"use_snap": True, "snap_elements": {'EDGE'}},
    "POINT": {"use_snap": True, "snap_elements": {'VERTEX'}},
    "PIVOT": {"use_transform_data_origin": True},
}
# paint/sculpt drag kinds: (unified flag, setting, lo, hi, units per px). B size / M strength / N weight value
_PAINT = {"SIZE": ("size", "size", 1, 500, 0.5), "STRENGTH": ("strength", "strength", 0, 10, 0.003),
          "VALUE": ("weight", "weight", 0, 1, 0.003)}
_PAINT_SETTINGS = {'SCULPT': "sculpt", 'PAINT_WEIGHT': "weight_paint", 'PAINT_VERTEX': "vertex_paint",
                   'PAINT_TEXTURE': "image_paint", 'PAINT_IMAGE': "image_paint"}


def drag_value(kind, v0, dx):
    """Value after dragging dx pixels from v0 (clamped; size stays an int)."""
    _, _, lo, hi, k = _PAINT[kind]
    v = min(hi, max(lo, v0 + dx * k))
    return int(round(v)) if kind == "SIZE" else v


def paint_target(context, kind):
    """(object, attr) holding the kind's value: unified paint settings when enabled, else the active brush; None if no brush."""
    ps = getattr(context.tool_settings, _PAINT_SETTINGS.get(context.mode, ""), None)
    if ps is None:
        return None
    flag, attr = _PAINT[kind][:2]
    ups = ps.unified_paint_settings
    if getattr(ups, "use_unified_" + flag, False):
        return ups, attr
    return (ps.brush, attr) if ps.brush else None


_held = []  # stack of active hold modes
_orig = {}  # tool setting -> value before the first hold


def _apply(ts):
    for k, v in _orig.items():
        setattr(ts, k, v)
    if _held:
        for m in _held:  # merged in press order: D (pivot) keeps working under X/C/V; the latest snap key wins its own keys
            for k, v in _SET[m].items():
                _orig.setdefault(k, getattr(ts, k))
                setattr(ts, k, v)
    else:
        _orig.clear()


class MAYASKIN_OT_hold(bpy.types.Operator):
    """Momentary Maya key: snap (X/C/V/J), pivot edit (D), soft select (B), virtual time slider (K), brush size/strength/value (B/M/N in paint modes) while held"""
    bl_idname = "mayaskin.hold"
    bl_label = "Hold Key"

    mode: EnumProperty(items=[(m, m.title(), "") for m in (*_SET, "SOFT", "TIME", *_PAINT)], default='GRID')

    def invoke(self, context, event):
        self.key, self.drag, self.moved = event.type, None, False
        if self.mode in _SET:
            _held.append(self.mode)
            _apply(context.scene.tool_settings)
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def _end(self, context):
        if self.mode in _SET and self.mode in _held:
            _held.remove(self.mode)
            _apply(context.scene.tool_settings)

    def cancel(self, context):
        self._end(context)

    def modal(self, context, event):
        ts = context.scene.tool_settings
        if event.type == self.key and event.value == 'RELEASE' or event.type in {'ESC', 'WINDOW_DEACTIVATE'}:
            self._end(context)
            if self.mode == "SOFT" and not self.moved and event.type == self.key:
                attr = "use_proportional_edit_objects" if context.mode == 'OBJECT' else "use_proportional_edit"
                setattr(ts, attr, not getattr(ts, attr))
            return {'FINISHED', 'PASS_THROUGH'}
        if self.mode in _PAINT:
            if event.type == 'LEFTMOUSE':
                tg = paint_target(context, self.mode) if event.value == 'PRESS' else None
                self.drag = (event.mouse_x, tg, getattr(tg[0], tg[1])) if tg else None
                return {'RUNNING_MODAL'}  # swallow LMB so the key never paints a stroke
            if event.type == 'MOUSEMOVE' and self.drag:
                x0, (obj, attr), v0 = self.drag
                setattr(obj, attr, drag_value(self.mode, v0, event.mouse_x - x0))
                return {'RUNNING_MODAL'}
            return {'PASS_THROUGH'}
        if self.mode in ("SOFT", "TIME"):
            if event.type in {'LEFTMOUSE', 'MIDDLEMOUSE'}:
                self.drag = (event.type, event.mouse_x, context.scene.frame_current, ts.proportional_size) if event.value == 'PRESS' else None
                return {'RUNNING_MODAL'}
            if event.type == 'MOUSEMOVE' and self.drag:
                btn, x0, f0, s0 = self.drag
                dx = event.mouse_x - x0
                if self.mode == "TIME":
                    context.scene.frame_set(f0 + int(dx / PX_PER_FRAME))
                else:  # LMB: relative to last size; MMB: from zero
                    self.moved = True
                    ts.proportional_size = max(0.001, s0 * math.exp(dx / 150) if btn == 'LEFTMOUSE' else abs(dx) / 50)
                    from . import viewport
                    viewport.redraw_views()
                return {'RUNNING_MODAL'}
        return {'PASS_THROUGH'}


# Maya Sculpting-shelf tool -> Blender Essentials sculpt brush (Freeze = mask)
SCULPT_BRUSHES = {"Sculpt": "Draw", "Smooth": "Smooth", "Relax": "Relax Slide", "Grab": "Grab", "Pinch": "Pinch/Magnify",
                  "Flatten": "Flatten/Contrast", "Foamy": "Blob", "Spray": "Clay", "Repeat": "Layer", "Imprint": "Draw Sharp",
                  "Wax": "Clay Strips", "Scrape": "Scrape/Fill", "Fill": "Fill/Deepen", "Knife": "Crease Sharp",
                  "Smear": "Smear", "Bulge": "Inflate/Deflate", "Amplify": "Sharpen", "Freeze": "Mask"}


class MAYASKIN_OT_sculpt_brush(bpy.types.Operator):
    """Maya sculpt tool: enters Sculpt Mode from Object Mode, then activates the matching brush"""
    bl_idname = "mayaskin.sculpt_brush"
    bl_label = "Sculpt Tool"

    tool: EnumProperty(items=[(k, k, "") for k in SCULPT_BRUSHES], default='Sculpt')

    @classmethod
    def poll(cls, context):
        o = context.active_object
        return o is not None and o.type == 'MESH'

    def execute(self, context):
        if context.mode != 'SCULPT':
            if context.mode != 'OBJECT':
                bpy.ops.object.mode_set(mode='OBJECT')
            bpy.ops.object.mode_set(mode='SCULPT')
        from .util import activate_brush
        activate_brush(SCULPT_BRUSHES[self.tool], 'SCULPT')
        return {'FINISHED'}


# --- small operators -------------------------------------------------------------------------------
class MAYASKIN_OT_smooth_preview(bpy.types.Operator):
    """Maya smooth mesh preview on selected meshes (1 = off, 2 = cage + smooth, 3 = smooth); delta steps divisions"""
    bl_idname = "mayaskin.smooth_preview"
    bl_label = "Smooth Mesh Preview"
    bl_options = {'REGISTER', 'UNDO'}

    level: IntProperty(default=0, min=0, max=3)
    delta: IntProperty(default=0)

    def execute(self, context):
        meshes = [o for o in {*context.selected_objects, context.object} if o and o.type == 'MESH']
        for o in meshes:
            m = o.modifiers.get(PREVIEW)
            if m is None and (self.level < 2 and not self.delta):
                continue
            if m is None:
                m = o.modifiers.new(PREVIEW, 'SUBSURF')
                m.levels = 2
            if self.delta:
                m.levels = min(6, max(0, m.levels + self.delta))
            elif self.level:
                m.show_viewport = self.level > 1
                m.show_in_editmode = self.level == 2
                m.show_on_cage = False
        return {'FINISHED'} if meshes else {'CANCELLED'}


class MAYASKIN_OT_group(bpy.types.Operator):
    """Group: parent the selection under a new empty at the world origin"""
    bl_idname = "mayaskin.group"
    bl_label = "Group"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        sel = list(context.selected_objects)
        if not sel:
            return {'CANCELLED'}
        grp = bpy.data.objects.new("group1", None)
        context.collection.objects.link(grp)
        for o in sel:
            mw = o.matrix_world.copy()
            o.parent = grp
            o.matrix_world = mw
            o.select_set(False)
        grp.select_set(True)
        context.view_layer.objects.active = grp
        return {'FINISHED'}


_dup_of = {}  # duplicate object name -> source object name, from the last duplicate(s)


class MAYASKIN_OT_duplicate_with_transform(bpy.types.Operator):
    """Duplicate the selection (Ctrl+D); with repeat (Shift+D) also re-apply the move/rotate/scale done to the last duplicate"""
    bl_idname = "mayaskin.duplicate_with_transform"
    bl_label = "Duplicate with Transform"
    bl_options = {'REGISTER', 'UNDO'}

    repeat: BoolProperty(default=False)

    @classmethod
    def poll(cls, context):
        return bool(context.selected_objects)

    def execute(self, context):
        # delta = dup @ src^-1 measured now, so it includes whatever move followed the last duplicate
        new, made = [], {}
        sel = list(context.selected_objects)

        def dup(o, src):
            c = o.copy()
            if o.data:
                c.data = o.data.copy()
            for col in o.users_collection:
                col.objects.link(c)
            made[o] = c
            return c

        for o in sel:
            src = bpy.data.objects.get(_dup_of.get(o.name, ""))
            delta = o.matrix_world @ src.matrix_world.inverted_safe() if self.repeat and src else None
            c = dup(o, src)
            if delta:
                c.matrix_world = delta @ o.matrix_world
            new.append((o, c))
            for ch in o.children_recursive:  # Maya duplicates the whole hierarchy under a group
                if ch not in made and ch not in sel:
                    cc = dup(ch, None)
                    cc.parent = made.get(ch.parent, cc.parent)
                    cc.matrix_parent_inverse = ch.matrix_parent_inverse.copy()
        for o in sel:  # selected child of a selected parent: keep it under the parent's copy
            if o.parent in made:
                made[o].parent = made[o.parent]
        for o, c in new:
            o.select_set(False)
            c.select_set(True)
            _dup_of[c.name] = o.name
        context.view_layer.objects.active = new[-1][1]
        return {'FINISHED'}


class MAYASKIN_OT_cycle_background(bpy.types.Operator):
    """Cycle the viewport background: gradient, black, dark grey, light grey"""
    bl_idname = "mayaskin.cycle_background"
    bl_label = "Cycle Background"

    def execute(self, context):
        _bg[0] = (_bg[0] + 1) % len(_BG)
        kind, hi, lo = _BG[_bg[0]]
        g = context.preferences.themes[0].view_3d.space.gradients
        g.background_type, g.high_gradient, g.gradient = kind, hi, lo
        return {'FINISHED'}


# Maya primitive defaults (cube 1, sphere r1, cylinder r1 h2...) + smooth-by-angle normals. A wrapper op, because Blender
# primitives come flat-shaded; being the REGISTER op itself it owns the In-View (redo) panel, so it exposes the main props.
_PRIM = {  # kind: (label, bpy.ops.mesh op, props shown, mapping wrapper prop -> native prop)
    'CUBE': ("Cube", "primitive_cube_add", ("size",), {"size": "size"}),
    'SPHERE': ("Sphere", "primitive_uv_sphere_add", ("radius", "segments", "rings"), {"radius": "radius", "segments": "segments", "rings": "ring_count"}),
    'CYLINDER': ("Cylinder", "primitive_cylinder_add", ("radius", "depth", "segments"), {"radius": "radius", "depth": "depth", "segments": "vertices"}),
    'CONE': ("Cone", "primitive_cone_add", ("radius", "depth", "segments"), {"radius": "radius1", "depth": "depth", "segments": "vertices"}),
    'PLANE': ("Plane", "primitive_plane_add", ("size",), {"size": "size"}),
    'TORUS': ("Torus", "primitive_torus_add", ("radius", "section_radius", "segments", "rings"),
              {"radius": "major_radius", "section_radius": "minor_radius", "segments": "major_segments", "rings": "minor_segments"}),
    'ICOSPHERE': ("Icosphere", "primitive_ico_sphere_add", ("radius", "subdivisions"), {"radius": "radius", "subdivisions": "subdivisions"}),
}

class MAYASKIN_OT_create_primitive(bpy.types.Operator):
    """Create a Maya-style polygon primitive (Maya default size, smooth-by-angle normals)"""
    bl_idname = "mayaskin.create_primitive"
    bl_label = "Create Primitive"
    bl_options = {'REGISTER', 'UNDO'}
    kind: EnumProperty(items=[(k, v[0], "") for k, v in _PRIM.items()], default='CUBE', options={'HIDDEN'})
    size: FloatProperty(name="Width", default=1.0, min=0.0001, unit='LENGTH')
    radius: FloatProperty(name="Radius", default=1.0, min=0.0001, unit='LENGTH')
    depth: FloatProperty(name="Height", default=2.0, min=0.0001, unit='LENGTH')
    section_radius: FloatProperty(name="Section Radius", default=0.5, min=0.0001, unit='LENGTH')
    segments: IntProperty(name="Subdivisions Axis", default=20, min=3, max=512)
    rings: IntProperty(name="Subdivisions Height", default=20, min=2, max=512)
    subdivisions: IntProperty(name="Subdivisions", default=2, min=1, max=8)
    angle: FloatProperty(name="Soft Edge Angle", default=math.radians(30), min=0, max=math.pi, subtype='ANGLE')
    align: EnumProperty(items=[('WORLD', "World", ""), ('VIEW', "View", ""), ('CURSOR', "3D Cursor", "")], default='WORLD', options={'HIDDEN'})

    optbox: BoolProperty(options={'HIDDEN', 'SKIP_SAVE'})  # set by Option Box: show the settings dialog first

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self) if self.optbox else self.execute(context)

    def execute(self, context):
        _, opname, _, mapping = _PRIM[self.kind]
        kw = {native: getattr(self, mine) for mine, native in mapping.items()}
        if self.kind == 'CONE':
            kw["radius2"] = 0.0
        getattr(bpy.ops.mesh, opname)(align=self.align, **kw)
        if context.mode == 'OBJECT':  # in Edit Mode the primitive joins the edited mesh: leave its shading alone
            bpy.ops.object.shade_smooth_by_angle(angle=self.angle)
        return {'FINISHED'}

    def draw(self, context):
        col = self.layout.column()
        for p in _PRIM[self.kind][2]:
            col.prop(self, p)
        col.prop(self, "angle")


# --- Maya manipulator: MMB-drag anywhere, Ctrl+MMB plane, +/- size --------------------------------------
_TOOL_OP = {"builtin.move": "translate", "builtin.rotate": "rotate", "builtin.scale": "resize"}
_plane = {}  # kind -> plane constraint we last sent for Ctrl+MMB
_axis = {}  # "translate"/"rotate"/"resize" -> (x, y, z) bools of the last handle used (all False = screen plane / view / uniform)


def store_axis(op_idname, axis):
    """Remember the handle of a finished transform.* operator (bl_idname like 'transform.translate')."""
    mod, _, kind = op_idname.lower().replace("_ot_", ".").partition(".")  # wm.operators reports 'TRANSFORM_OT_translate'
    if mod == "transform" and kind in _TOOL_OP.values():
        ax = tuple(bool(a) for a in axis)
        if ax != _plane.get(kind):  # our own Ctrl+MMB plane drag leaves the active handle alone
            _axis[kind] = ax
            _plane.pop(kind, None)


def _sync_axis(wm):
    """Maya's 'active handle' = the last gizmo drag: read it from the most recent operator record."""
    try:
        op = wm.operators[-1]
        store_axis(op.bl_idname, op.properties.constraint_axis)
    except Exception:
        pass


def plane_axis(axis):
    """Ctrl: the plane perpendicular to a single axis (XYZ minus that axis); anything else unchanged."""
    return tuple(not a for a in axis) if sum(axis) == 1 else tuple(axis)


def _tool_kind(context):
    ws = context.workspace
    t = ws.tools.from_space_view3d_mode(context.mode, create=False) if ws else None
    return _TOOL_OP.get(t.idname) if t else None


class MAYASKIN_OT_mmb_manipulate(bpy.types.Operator):
    """Maya: middle-drag anywhere moves/rotates/scales along the active manipulator handle (Ctrl = perpendicular plane)"""
    bl_idname = "mayaskin.mmb_manipulate"
    bl_label = "Manipulate (MMB)"

    plane: BoolProperty(default=False)

    @classmethod
    def poll(cls, context):
        if any(m.bl_idname.startswith("MAYASKIN_OT_") and "preselect" not in m.bl_idname for m in context.window.modal_operators):
            return False  # Quad Draw / Multi-Cut / ... own the viewport; their passed-through MMB must not start a transform
        return (context.area is not None and context.area.type == 'VIEW_3D' and context.mode[:4] in ('OBJE', 'EDIT', 'POSE')
                and _tool_kind(context) is not None and not getattr(context.window_manager, "mayaskin_chan_sel", ""))  # channel_drag owns MMB then

    def invoke(self, context, event):
        _sync_axis(context.window_manager)
        kind = _tool_kind(context)
        ax = _axis.get(kind, (False, False, False))
        if self.plane and kind != "rotate":
            ax = _plane[kind] = plane_axis(ax)
        r = getattr(bpy.ops.transform, kind)('INVOKE_DEFAULT', constraint_axis=ax,
                                             orient_type=context.scene.transform_orientation_slots[0].type)
        return {'FINISHED'} if 'RUNNING_MODAL' in r else {'CANCELLED'}


# --- Maya Shift+drag on a manipulator handle: extrude in place, then carry on as a normal handle drag ------
# Blender's gizmo can't be hit-tested from Python, so the handle layout is recomputed here (fractions of the gizmo radius,
# calibrated against the drawn gizmo). The CLICK_DRAG arrives through the "Generic Gizmo Maybe Drag" keymap (the xform gizmo group's), which only runs while a gizmo part
# is highlighted; on a miss we PASS_THROUGH so the gizmo / Shift box-select behave as before.
_G = {"centre": 0.2, "move_arrow": 1.24, "scale_arrow": 1.05, "plane": (0.42, 0.72), "ring": 1.0, "view_ring": 1.2}


def _seg_dist(p, a, b):
    ab = b - a
    t = 0.0 if ab.length_squared < 1e-9 else max(0.0, min(1.0, (p - a).dot(ab) / ab.length_squared))
    return (p - (a + ab * t)).length


def _in_quad(p, q):
    s = [((q[(i + 1) % 4] - q[i]).cross(p - q[i])) for i in range(4)]  # Vector2.cross -> float
    return all(x >= 0 for x in s) or all(x <= 0 for x in s)


def manip_hit(kind, p, origin, axes, proj, unit, tol, upx=None):
    """Which handle of the Move/Rotate/Scale gizmo is under screen point p?  kind: translate/rotate/resize.
    origin + axes (3 unit vectors) are world space, proj maps world -> screen Vector2, unit = world length of the gizmo radius.
    Returns ('axis', i) | ('plane', i) (i = the plane's normal axis) | ('view',) (centre / view ring) | ('ball',) (rotate trackball) | None."""
    o = proj(origin)
    upx = upx or max((proj(origin + a * unit) - o).length for a in axes) or 1.0  # screen px of the gizmo radius
    px = (p - o).length
    g = _G
    if kind == "rotate":
        best = None
        for i in range(3):
            u, v = axes[(i + 1) % 3], axes[(i + 2) % 3]
            pts = [proj(origin + (u * math.cos(a * math.tau / 48) + v * math.sin(a * math.tau / 48)) * unit * g["ring"]) for a in range(49)]
            d = min(_seg_dist(p, pts[k], pts[k + 1]) for k in range(48))
            if d <= tol and (best is None or d < best[0]):
                best = (d, ('axis', i))
        if best:
            return best[1]
        # the view ring is a screen-space circle; the trackball fills the inside
        r = upx
        if abs(px - r * g["view_ring"]) <= tol:
            return ('view',)
        return ('ball',) if px <= r * g["ring"] else None
    if px <= g["centre"] * upx + tol * 0.5 or (kind == "resize" and abs(px - upx * g["view_ring"]) <= tol):  # scale: outer ring = uniform too
        return ('view',)
    lo, hi = g["plane"]
    for i in range(3):
        u, v = axes[(i + 1) % 3], axes[(i + 2) % 3]
        q = [proj(origin + (u * a + v * b) * unit) for a, b in ((lo, lo), (hi, lo), (hi, hi), (lo, hi))]
        if _in_quad(p, q) or min(_seg_dist(p, q[k], q[(k + 1) % 4]) for k in range(4)) <= tol * 0.5:
            return ('plane', i)
    L = g["move_arrow"] if kind == "translate" else g["scale_arrow"]
    best = min(((_seg_dist(p, o, proj(origin + axes[i] * unit * L)), i) for i in range(3)))
    return ('axis', best[1]) if best[0] <= tol else None


def _frame(context):
    """Gizmo centre (world) and the three orientation axes, from pivot point + transform orientation slot 0."""
    ob = context.edit_object
    mw = ob.matrix_world
    sc = context.scene
    bm = bmesh.from_edit_mesh(ob.data)
    vs = [v.co for v in bm.verts if v.select]
    pivot = sc.tool_settings.transform_pivot_point
    if pivot == 'CURSOR':
        o = sc.cursor.location.copy()
    else:
        if pivot == 'ACTIVE_ELEMENT' and bm.select_history.active is not None:
            a = bm.select_history.active
            vs = [v.co for v in a.verts] if hasattr(a, "verts") else [a.co]
        if pivot == 'BOUNDING_BOX_CENTER':
            c = (Vector(map(min, zip(*vs))) + Vector(map(max, zip(*vs)))) / 2
        else:
            c = sum(vs, Vector()) / len(vs)
        o = mw @ c
    t = sc.transform_orientation_slots[0].type
    rv3d = context.region_data
    if t == 'VIEW':
        m = rv3d.view_matrix.to_3x3().inverted()
    elif t == 'CURSOR':
        m = sc.cursor.matrix.to_3x3()
    elif t == 'NORMAL':  # Blender's own matrix (tangent choice included): a throwaway custom orientation made from the selection
        slot = sc.transform_orientation_slots[0]
        try:
            bpy.ops.transform.create_orientation(name="_mayaskin_tmp", use=True, overwrite=True)
            m = slot.custom_orientation.matrix.copy()
            bpy.ops.transform.delete_orientation()
            slot.type = 'NORMAL'
        except Exception:  # fallback: exact Z, arbitrary tangent
            n = sum((f.normal for f in bm.faces if f.select), Vector()) or sum((v.normal for v in bm.verts if v.select), Vector())
            n = (mw.to_3x3() @ n).normalized()
            x = n.cross(Vector((0, 0, 1)) if abs(n.z) < 0.99 else Vector((0, 1, 0))).normalized()
            m = Matrix((x, n.cross(x), n)).transposed()
    elif t in ('LOCAL', 'GIMBAL', 'PARENT'):
        m = mw.to_3x3()
    else:
        m = Matrix.Identity(3)
    return o, [(m.col[i]).normalized() for i in range(3)]


def _extrude_kind(context):
    """'faces' / 'edges' when the selection can be extruded (Maya extrudes nothing on vertices), else None."""
    me = context.edit_object.data
    if context.tool_settings.mesh_select_mode[2]:
        return "faces" if me.total_face_sel else None
    return "edges" if context.tool_settings.mesh_select_mode[1] and me.total_edge_sel else None


def pick_handle(context, xy):
    from bpy_extras.view3d_utils import location_3d_to_region_2d as l2d
    o, axes = _frame(context)
    r, rv = context.region, context.region_data
    proj = lambda w: l2d(r, rv, w)
    q = proj(o)
    if q is None:
        return None
    fac = context.preferences.system.dpi / 72
    unit_px = context.preferences.view.gizmo_size * fac
    right = rv.view_matrix.to_3x3().inverted().col[0]
    d = (proj(o + right) - q).length  # px per world unit at the gizmo centre
    return manip_hit(_tool_kind(context), Vector(xy), o, axes, proj, unit_px / d if d > 1e-9 else 1.0, 10 * fac, unit_px)


class MAYASKIN_OT_shift_extrude(bpy.types.Operator):
    """Maya: Shift+drag a manipulator handle extrudes the selected faces/edges, then moves/rotates/scales the new geometry"""
    bl_idname = "mayaskin.shift_extrude"
    bl_label = "Extrude (Shift+drag manipulator)"

    @classmethod
    def poll(cls, context):
        return (context.area is not None and context.area.type == 'VIEW_3D' and context.mode == 'EDIT_MESH' and context.region_data is not None
                and _tool_kind(context) is not None and _extrude_kind(context) is not None)

    def invoke(self, context, event):
        r = context.region  # CLICK_DRAG fires after the drag threshold: the press point is where the handle was grabbed
        h = pick_handle(context, (event.mouse_prev_press_x - r.x, event.mouse_prev_press_y - r.y))
        if h is None:
            return {'PASS_THROUGH'}
        ax = [False] * 3
        if h[0] == 'axis':
            ax[h[1]] = True
        elif h[0] == 'plane':
            ax = [i != h[1] for i in range(3)]
        bpy.ops.mesh.extrude_region()  # faces: region (Keep Faces Together); edges: new quads. Result stays selected, in place
        op = bpy.ops.transform.trackball if h == ('ball',) else getattr(bpy.ops.transform, _tool_kind(context))
        kw = dict(release_confirm=True)
        if h != ('ball',):
            kw["orient_type"] = context.scene.transform_orientation_slots[0].type
        if any(ax):
            kw["constraint_axis"] = tuple(ax)
        op('INVOKE_DEFAULT', **kw)
        return {'FINISHED'}


_TOOL_MMB = (("3D View Tool: Move", "transform.translate"), ("3D View Tool: Rotate", "transform.rotate"),
             ("3D View Tool: Scale", "transform.resize"))
_freed = []  # Blender's own tool-keymap MMB items we switched off (restored on unregister)


def _set_mmb(active):
    """Flip Industry Compatible's tool MMB items by lookup (kmi handles go stale once the user keymap rebuilds, and a
    saved-prefs session may start with them already off, so restore always re-enables)."""
    try:
        kc = bpy.context.window_manager.keyconfigs.user
        for name, op in _TOOL_MMB:
            for kmi in kc.keymaps[name].keymap_items:
                if kmi.idname == op and kmi.type == 'MIDDLEMOUSE' and kmi.active != active:
                    kmi.active = active
                    if not active:
                        _freed.append(name)
    except Exception:
        return False
    return True


def _free_mmb():
    """Industry Compatible's Move/Rotate/Scale tool keymaps already take MMB press (unconstrained transform) before any
    add-on keymap; switch those items off so mayaskin.mmb_manipulate (active handle, Ctrl = plane) gets the press."""
    if not _set_mmb(False):
        _tries.append(1)
        return 1.0 if len(_tries) < 10 else None
    return None


_tries = []


class MAYASKIN_OT_gizmo_size(bpy.types.Operator):
    """Maya +/-: change the manipulator size"""
    bl_idname = "mayaskin.gizmo_size"
    bl_label = "Manipulator Size"

    delta: IntProperty(default=10)

    @classmethod
    def poll(cls, context):
        return context.area is not None and context.area.type == 'VIEW_3D'

    def execute(self, context):
        v = context.preferences.view
        v.gizmo_size = min(200, max(10, v.gizmo_size + self.delta))
        return {'FINISHED'}


_classes = (MAYASKIN_OT_mmb_manipulate, MAYASKIN_OT_shift_extrude, MAYASKIN_OT_gizmo_size, MAYASKIN_OT_create_primitive, MAYASKIN_OT_view_history, MAYASKIN_OT_hold, MAYASKIN_OT_sculpt_brush, MAYASKIN_OT_smooth_preview, MAYASKIN_OT_group,
            MAYASKIN_OT_duplicate_with_transform, MAYASKIN_OT_cycle_background)


def register():
    for c in _classes:
        bpy.utils.register_class(c)
    if not bpy.app.background:
        bpy.app.timers.register(_sampler, persistent=True)
        bpy.app.timers.register(_free_mmb, first_interval=1.0, persistent=True)


def unregister():
    if bpy.app.timers.is_registered(_free_mmb):
        bpy.app.timers.unregister(_free_mmb)
    if bpy.app.timers.is_registered(_sampler):
        bpy.app.timers.unregister(_sampler)
    if not bpy.app.background:
        _set_mmb(True)
    _freed.clear()
    _tries.clear()
    _hist.clear()
    _dup_of.clear()
    _held.clear()
    _orig.clear()
    _axis.clear()
    _plane.clear()
    for c in reversed(_classes):
        bpy.utils.unregister_class(c)
