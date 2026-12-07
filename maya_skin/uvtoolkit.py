"""Maya UV Toolkit: sidebar tab "UV Toolkit" in the UV Editor (selection modes, pin, select, transform/align, texel density,
projections, cut & sew, unfold, layout). Buttons run mayaskin.uvt(kind=...); settings are Scene properties mayaskin_uvt_*."""
import math
import bpy
import bmesh
from bpy.props import EnumProperty, FloatProperty, IntProperty, BoolProperty

_UVMODE = {"VERTEX": "VERTEX", "EDGE": "EDGE", "FACE": "FACE", "SHELL": "FACE"}  # Blender 5.2 has no UV shell select mode
_SYNC_MODE = {"VERTEX": (True, False, False), "EDGE": (False, True, False), "FACE": (False, False, True)}
_TOOL = {"PICK": "builtin.select", "BOX": "builtin.select_box", "DRAG": "builtin.select_circle"}
_ALIGN = {"ALIGN_L": ("ALIGN_X", "MIN"), "ALIGN_R": ("ALIGN_X", "MAX"), "ALIGN_CU": ("ALIGN_X", "MEAN"),
          "ALIGN_T": ("ALIGN_Y", "MAX"), "ALIGN_B": ("ALIGN_Y", "MIN"), "ALIGN_CV": ("ALIGN_Y", "MEAN"),
          "STRAIGHTEN": ("ALIGN_S", "MEAN")}


# ---- pure helpers (bmesh faces + uv layer; no operators) ----
def _area2d(f, uv):
    p = [l[uv].uv for l in f.loops]
    return abs(sum(a.x * b.y - b.x * a.y for a, b in zip(p, p[1:] + p[:1]))) / 2


def shells(faces, uv):
    """Group faces into UV shells: faces sharing a vertex at the same UV position are joined."""
    parent = {f: f for f in faces}

    def find(f):
        while parent[f] is not f:
            parent[f] = parent[parent[f]]
            f = parent[f]
        return f
    seen = {}
    for f in faces:
        for l in f.loops:
            k = (l.vert.index, round(l[uv].uv.x, 5), round(l[uv].uv.y, 5))
            g = seen.setdefault(k, f)
            parent[find(f)] = find(g)
    out = {}
    for f in faces:
        out.setdefault(find(f), []).append(f)
    return list(out.values())


def _loops(faces):
    return [l for f in faces for l in f.loops]


def center(faces, uv):
    us = [l[uv].uv for l in _loops(faces)]
    return (min(p.x for p in us) + max(p.x for p in us)) / 2, (min(p.y for p in us) + max(p.y for p in us)) / 2


def texel_density(faces, uv, map_size, world_scale=1.0):
    """Pixels per unit: sqrt(uv area / 3D area) * map size."""
    a3 = sum(f.calc_area() for f in faces) * world_scale ** 2
    a2 = sum(_area2d(f, uv) for f in faces)
    return math.sqrt(a2 / a3) * map_size if a3 > 0 and a2 > 0 else 0.0


def set_texel_density(faces, uv, map_size, target, world_scale=1.0):
    """Scale every shell about its centre so its texel density equals target."""
    for sh in shells(faces, uv):
        td = texel_density(sh, uv, map_size, world_scale)
        if td <= 0:
            continue
        k, (cx, cy) = target / td, center(sh, uv)
        for l in _loops(sh):
            u = l[uv].uv
            u.x, u.y = cx + (u.x - cx) * k, cy + (u.y - cy) * k


def stack_shells(faces, uv):
    """Move each shell's bounding-box centre onto the first shell's centre."""
    sh = shells(faces, uv)
    if len(sh) < 2:
        return
    tx, ty = center(sh[0], uv)
    for s in sh[1:]:
        cx, cy = center(s, uv)
        for l in _loops(s):
            l[uv].uv.x += tx - cx
            l[uv].uv.y += ty - cy


def planar(faces, uv, axis):
    """Project faces along a local axis (X/Y/Z, or BEST = axis of the average normal), fitted into 0..1."""
    if axis == "BEST":
        n = sum((f.normal * f.calc_area() for f in faces), type(faces[0].normal)())
        axis = "XYZ"[max(range(3), key=lambda i: abs(n[i]))]
    a, b = {"X": (1, 2), "Y": (0, 2), "Z": (0, 1)}[axis]
    ls = _loops(faces)
    lo = (min(l.vert.co[a] for l in ls), min(l.vert.co[b] for l in ls))
    size = max(max(l.vert.co[a] for l in ls) - lo[0], max(l.vert.co[b] for l in ls) - lo[1], 1e-9)
    for l in ls:
        l[uv].uv = ((l.vert.co[a] - lo[0]) / size, (l.vert.co[b] - lo[1]) / size)


# ---- operator ----
def _view3d(context):
    for a in (context.window.screen.areas if context.window else ()):
        if a.type == 'VIEW_3D':
            return {"area": a, "region": next(r for r in a.regions if r.type == 'WINDOW')}
    return {}


def _scale(ob):
    return abs(ob.matrix_world.determinant()) ** (1 / 3)


class MAYASKIN_OT_uvt(bpy.types.Operator):
    """UV Toolkit button"""
    bl_idname = "mayaskin.uvt"
    bl_label = "UV Toolkit"
    bl_options = {'REGISTER', 'UNDO'}
    kind: bpy.props.StringProperty()

    def _bm(self, context):
        ob = context.edit_object
        bm = bmesh.from_edit_mesh(ob.data)
        faces = [f for f in bm.faces if f.select]
        return ob, bm, bm.loops.layers.uv.verify(), faces

    def _py(self, context, k):
        """Operations done in Python on the mesh-selected faces."""
        ob, bm, uv, faces = self._bm(context)
        if not faces:
            self.report({'WARNING'}, "Select faces first")
            return {'CANCELLED'}
        s, sc = context.scene, _scale(ob)
        if k == "TD_GET":
            s.mayaskin_uvt_td = texel_density(faces, uv, s.mayaskin_uvt_map, sc)
        elif k == "TD_SET":
            set_texel_density(faces, uv, s.mayaskin_uvt_map, s.mayaskin_uvt_td, sc)
        elif k == "STACK":
            stack_shells(faces, uv)
        elif k.startswith("PLANAR_"):
            planar(faces, uv, k[7:])
        bmesh.update_edit_mesh(ob.data, loop_triangles=False, destructive=False)
        return {'FINISHED'}

    def _run(self, context, k):
        s, uvo = context.scene, bpy.ops.uv
        if k in _ALIGN:
            return uvo.align(axis=_ALIGN[k][0], position_mode=_ALIGN[k][1])
        if k in ("ROT_CW", "ROT_CCW"):
            return bpy.ops.transform.rotate(value=math.pi / 2 * (-1 if k == "ROT_CW" else 1), orient_axis='Z')
        if k in ("FLIP_U", "FLIP_V"):
            return bpy.ops.transform.resize(value=(-1, 1, 1) if k == "FLIP_U" else (1, -1, 1), constraint_axis=(False, False, False))
        pad = s.mayaskin_uvt_margin
        table = {
            "PIN": lambda: uvo.pin(), "UNPIN": lambda: uvo.pin(clear=True), "PIN_INV": lambda: uvo.pin(invert=True),
            "PIN_SEL": lambda: uvo.select_pinned(), "PIN_SHELL": lambda: (uvo.select_linked(), uvo.pin()),
            "SEL_SHELL": lambda: uvo.select_linked(), "GROW": lambda: uvo.select_more(), "SHRINK": lambda: uvo.select_less(),
            "SEL_OVERLAP": lambda: uvo.select_overlap(), "SEL_SIMILAR": lambda: uvo.select_similar(type='AREA'),
            "SNAP_PIXELS": lambda: uvo.snap_selected(target='PIXELS'), "NORMALIZE": lambda: uvo.average_islands_scale(),
            "ORIENT": lambda: uvo.align_rotation(method='AUTO'), "ORIENT_EDGES": lambda: uvo.align_rotation(method='EDGE'),
            "DIST_U": lambda: uvo.arrange_islands(axis='X', margin=pad), "DIST_V": lambda: uvo.arrange_islands(axis='Y', margin=pad),
            "AUTO": lambda: uvo.smart_project(), "CYL": lambda: uvo.cylinder_project(), "SPH": lambda: uvo.sphere_project(),
            "CUT": lambda: uvo.rip(location=self._mid(context)), "SEW": lambda: uvo.stitch(snap_islands=False),
            "MOVE_SEW": lambda: uvo.stitch(snap_islands=True, midpoint_snap=True), "SPLIT": lambda: uvo.select_split(),
            "STITCH": lambda: uvo.weld(),
            "UNFOLD": lambda: uvo.unwrap(method=s.mayaskin_uvt_method, margin=pad),
            "OPTIMIZE": lambda: uvo.minimize_stretch(iterations=s.mayaskin_uvt_iter),
            "LAYOUT": lambda: uvo.pack_islands(rotate=s.mayaskin_uvt_rotate, margin=pad),
            "UNSTACK": lambda: uvo.pack_islands(rotate=False, margin=pad, merge_overlap=False),
        }
        if k == "SHELL_CREATE":  # seam around the selected faces, then unfold them
            bpy.ops.mesh.region_to_loop()
            bpy.ops.mesh.mark_seam()
            bpy.ops.mesh.loop_to_region()
            return uvo.unwrap(method=s.mayaskin_uvt_method, margin=pad)
        return table[k]()

    def _mid(self, context):
        bm = bmesh.from_edit_mesh(context.edit_object.data)
        uv = bm.loops.layers.uv.verify()
        f = [f for f in bm.faces if f.select]
        return center(f, uv) if f else (0.5, 0.5)

    def execute(self, context):
        k = self.kind
        ob = context.active_object
        if ob is None or ob.type != 'MESH':
            self.report({'WARNING'}, "Select a mesh object first")
            return {'CANCELLED'}
        if context.mode != 'EDIT_MESH':
            bpy.ops.object.mode_set(mode='EDIT')
        ts = context.scene.tool_settings
        if k in _UVMODE:
            if ts.use_uv_select_sync:
                ts.mesh_select_mode = _SYNC_MODE[_UVMODE[k]]
            else:
                ts.uv_select_mode = _UVMODE[k]
            return {'FINISHED'}
        if k in _TOOL:
            bpy.ops.wm.tool_set_by_id(name=_TOOL[k], space_type='IMAGE_EDITOR')
            return {'FINISHED'}
        if k in ("TD_GET", "TD_SET", "STACK") or k.startswith("PLANAR_"):
            return self._py(context, k)
        try:
            if k == "CAMERA":
                with context.temp_override(**_view3d(context)):
                    bpy.ops.uv.project_from_view()
            else:
                self._run(context, k)
        except (RuntimeError, KeyError) as e:
            self.report({'WARNING'}, str(e).strip().splitlines()[-1])
            return {'CANCELLED'}
        return {'FINISHED'}


def _sec(lay, idname, label):
    head, body = lay.panel(f"mayaskin_uvt_{idname}", default_closed=False)
    head.label(text=label)
    return body


def _btns(lay, items, cols=2):
    g = lay.grid_flow(columns=cols, align=True)
    for k, label in items:
        g.operator("mayaskin.uvt", text=label).kind = k


class MAYASKIN_PT_uvtoolkit(bpy.types.Panel):
    bl_label = "UV Toolkit"
    bl_idname = "MAYASKIN_PT_uvtoolkit"
    bl_space_type = "IMAGE_EDITOR"
    bl_region_type = "UI"
    bl_category = "UV Toolkit"

    @classmethod
    def poll(cls, context):
        return context.space_data is not None and context.space_data.show_uvedit

    def draw(self, context):
        lay, s, ts = self.layout, context.scene, context.scene.tool_settings
        cur = tuple(ts.mesh_select_mode) if ts.use_uv_select_sync else ts.uv_select_mode
        row = lay.row(align=True)
        for k, label in (("VERTEX", "Vertex"), ("EDGE", "Edge"), ("FACE", "Face"), ("SHELL", "UV Shell")):
            on = cur == (_SYNC_MODE[k] if ts.use_uv_select_sync else k) if k != "SHELL" else False
            row.operator("mayaskin.uvt", text=label, depress=on).kind = k
        _btns(lay, (("PICK", "Pick"), ("BOX", "Box"), ("DRAG", "Drag")), 3)
        lay.prop(ts, "use_uv_select_sync", text="UV Sync Selection")

        if b := _sec(lay, "pin", "Pin"):
            _btns(b, (("PIN", "Pin"), ("UNPIN", "Unpin"), ("PIN_INV", "Invert Pin"), ("PIN_SEL", "Select Pinned"), ("PIN_SHELL", "Pin UV Shell")))
        if b := _sec(lay, "sel", "Select"):
            _btns(b, (("SEL_SHELL", "Select Shell"), ("GROW", "Grow"), ("SHRINK", "Shrink"), ("SEL_OVERLAP", "Overlapping"), ("SEL_SIMILAR", "Similar")))
        if b := _sec(lay, "xf", "Transform"):
            _btns(b, (("ROT_CCW", "Rotate +90"), ("ROT_CW", "Rotate -90"), ("FLIP_U", "Flip U"), ("FLIP_V", "Flip V")))
            b.label(text="Align")
            _btns(b, (("ALIGN_L", "Left"), ("ALIGN_R", "Right"), ("ALIGN_T", "Top"), ("ALIGN_B", "Bottom"),
                      ("ALIGN_CU", "Center U"), ("ALIGN_CV", "Center V"), ("STRAIGHTEN", "Straighten"), ("ORIENT", "Orient Shells")))
            _btns(b, (("SNAP_PIXELS", "Snap to Pixels"), ("NORMALIZE", "Normalize")))
            b.label(text="Texel Density")
            b.prop(s, "mayaskin_uvt_map", text="Map Size")
            b.prop(s, "mayaskin_uvt_td", text="Texel Density")
            _btns(b, (("TD_GET", "Get"), ("TD_SET", "Set")))
        if b := _sec(lay, "create", "Create"):
            _btns(b, (("AUTO", "Automatic"), ("CAMERA", "Camera-Based"), ("CYL", "Cylindrical"), ("SPH", "Spherical")))
            b.label(text="Planar")
            _btns(b, (("PLANAR_X", "X"), ("PLANAR_Y", "Y"), ("PLANAR_Z", "Z"), ("PLANAR_BEST", "Best Plane")))
        if b := _sec(lay, "cut", "Cut and Sew"):
            _btns(b, (("CUT", "Cut"), ("SEW", "Sew"), ("SPLIT", "Split"), ("MOVE_SEW", "Move and Sew"),
                      ("SHELL_CREATE", "Create Shell"), ("STITCH", "Stitch Together")))
        if b := _sec(lay, "unfold", "Unfold"):
            _btns(b, (("UNFOLD", "Unfold"), ("OPTIMIZE", "Optimize"), ("STRAIGHTEN", "Straighten UVs")))
            b.prop(s, "mayaskin_uvt_method", text="Method")
            b.prop(s, "mayaskin_uvt_margin", text="Margin")
            b.prop(s, "mayaskin_uvt_iter", text="Iterations")
        if b := _sec(lay, "layout", "Arrange and Layout"):
            _btns(b, (("LAYOUT", "Layout"), ("UNSTACK", "Unstack"), ("STACK", "Stack Similar"), ("ORIENT_EDGES", "Orient to Edges"),
                      ("DIST_U", "Distribute U"), ("DIST_V", "Distribute V")))
            b.prop(s, "mayaskin_uvt_margin", text="Shell Padding")
            b.prop(s, "mayaskin_uvt_rotate", text="Rotate Shells")


_classes = (MAYASKIN_OT_uvt, MAYASKIN_PT_uvtoolkit)
_props = {
    "mayaskin_uvt_map": IntProperty(name="Map Size", default=2048, min=1, soft_max=16384),
    "mayaskin_uvt_td": FloatProperty(name="Texel Density", default=10.24, min=0.0, precision=3),
    "mayaskin_uvt_method": EnumProperty(name="Method", items=[("ANGLE_BASED", "Angle Based", ""), ("CONFORMAL", "Conformal", ""),
                                                              ("MINIMUM_STRETCH", "Minimum Stretch", "")]),
    "mayaskin_uvt_margin": FloatProperty(name="Margin", default=0.005, min=0.0, max=1.0, precision=4),
    "mayaskin_uvt_iter": IntProperty(name="Iterations", default=10, min=1, max=1000),
    "mayaskin_uvt_rotate": BoolProperty(name="Rotate Shells", default=True),
}


def register():
    for c in _classes:
        bpy.utils.register_class(c)
    for n, p in _props.items():
        setattr(bpy.types.Scene, n, p)


def unregister():
    for n in _props:
        delattr(bpy.types.Scene, n)
    for c in reversed(_classes):
        bpy.utils.unregister_class(c)
