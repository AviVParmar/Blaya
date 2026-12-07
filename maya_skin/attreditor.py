"""Maya-style Attribute Editor: sidebar tab with node tabs (transform/shape/materials/modifiers) and collapsible sections."""
import bpy
from bpy.props import EnumProperty, BoolProperty

_items = []  # keep enum item strings alive
_SKIP = {"rna_type", "name", "type", "is_override_data", "persistent_uid", "use_pin_to_last",
         "show_viewport", "show_render", "show_in_editmode", "show_on_cage", "show_expanded",
         "is_active", "execution_time"}
_SHAPE_ICON = {"MESH": "MESH_DATA", "CURVE": "CURVE_DATA", "CAMERA": "CAMERA_DATA", "LIGHT": "LIGHT_DATA"}


def _nodes(ob):
    out = [("TRANSFORM", "transform", "", "OBJECT_DATA", 0)]
    if ob is not None and ob.data is not None:
        out.append(("SHAPE", f"{ob.type.lower()}Shape", ob.data.name, _SHAPE_ICON.get(ob.type, "OBJECT_DATA"), 1))
    if ob is not None:
        for i, s in enumerate(ob.material_slots):
            if s.material:
                out.append((f"MAT:{i}", s.material.name[:14], "Material node", "MATERIAL", 100 + i))
        for i, m in enumerate(ob.modifiers):
            out.append((f"MOD:{i}", m.name[:14], "History node", "MODIFIER", 200 + i))
    return out


def _enum_items(self, context):
    _items[:] = _nodes(context.active_object)
    return _items


def _sec(lay, idname, label, closed=False):
    """Collapsible section; returns body layout or None when collapsed."""
    head, body = lay.panel(f"mayaskin_ae_{idname}", default_closed=closed)
    head.label(text=label)
    return body


def _props(lay, owner, names, **kw):
    for n in names:
        if hasattr(owner, n):
            lay.prop(owner, n, **kw)


def _generic(lay, owner, limit=15):
    n = 0
    for p in owner.bl_rna.properties:
        if p.identifier in _SKIP or p.is_hidden or p.is_readonly or p.type in {"POINTER", "COLLECTION"}:
            continue
        lay.prop(owner, p.identifier)
        n += 1
        if n >= limit:
            break


def _transform(lay, ob):
    if b := _sec(lay, "xform", "Transform Attributes"):
        col = b.column()
        col.prop(ob, "location", text="Translate")
        rot = {"QUATERNION": "rotation_quaternion", "AXIS_ANGLE": "rotation_axis_angle"}.get(ob.rotation_mode, "rotation_euler")
        col.prop(ob, rot, text="Rotate")
        col.prop(ob, "scale", text="Scale")
        col.prop(ob, "rotation_mode", text="Rotate Order")
        col.prop(ob, "delta_location", text="Delta Translate")
    if b := _sec(lay, "pivots", "Pivots", True):
        b.prop(ob, "parent")
        b.label(text="3D Cursor: %.2f %.2f %.2f" % tuple(bpy.context.scene.cursor.location))
    if b := _sec(lay, "limits", "Limit Information", True):
        b.label(text=f"Constraints: {len(ob.constraints)}")
        for c in ob.constraints:
            b.label(text=c.name, icon="CONSTRAINT")
    if b := _sec(lay, "display", "Display"):
        _props(b, ob, ("display_type", "show_name", "show_axis", "show_wire", "show_in_front"))
        _props(b, ob, ("hide_viewport", "hide_render", "hide_select"))
    if b := _sec(lay, "behavior", "Node Behavior", True):
        b.label(text=f"Type: {ob.type.title()}   Users: {ob.users}")
    if b := _sec(lay, "extra", "Extra Attributes", True):
        for k in ob.keys():
            if not k.startswith("_") and isinstance(ob[k], (int, float, str, bool)):
                b.prop(ob, f'["{k}"]', text=k)


def _shape(lay, ob):
    d = ob.data
    if ob.type == "MESH":
        if b := _sec(lay, "meshdisp", "Mesh Component Display"):
            b.label(text=f"Vertices: {len(d.vertices)}")
            b.label(text=f"Edges: {len(d.edges)}")
            b.label(text=f"Faces: {len(d.polygons)}")
        if b := _sec(lay, "smooth", "Smooth Mesh"):
            sub = next((m for m in ob.modifiers if m.type == "SUBSURF"), None)
            if sub:
                _props(b, sub, ("levels", "render_levels"))
            else:
                b.label(text="No Subdivision Surface modifier")
    elif ob.type == "CAMERA":
        if b := _sec(lay, "lens", "Lens"):
            _props(b, d, ("type", "lens", "angle", "ortho_scale"))
        if b := _sec(lay, "film", "Film Back"):
            _props(b, d, ("sensor_fit", "sensor_width", "sensor_height", "shift_x", "shift_y"))
        if b := _sec(lay, "clip", "Clipping"):
            _props(b, d, ("clip_start", "clip_end"))
        if b := _sec(lay, "dof", "Depth of Field", True):
            b.prop(d.dof, "use_dof")
            _props(b, d.dof, ("focus_object", "focus_distance", "aperture_fstop"))
    elif ob.type == "LIGHT":
        if b := _sec(lay, "light", "Light Attributes"):
            _props(b, d, ("type", "color", "energy", "shadow_soft_size"))
        if b := _sec(lay, "shadows", "Shadows"):
            _props(b, d, ("use_shadow", "use_contact_shadow"))
    elif ob.type in {"CURVE", "SURFACE", "FONT"}:
        if b := _sec(lay, "curve", "Curve Attributes"):
            _props(b, d, ("dimensions", "resolution_u", "bevel_depth", "extrude"))
    if b := _sec(lay, "render", "Render Stats", True):
        _props(b, ob, ("visible_camera", "visible_shadow", "visible_glossy", "visible_diffuse", "visible_transmission"))
    if b := _sec(lay, "objdisp", "Object Display", True):
        _props(b, ob, ("display_type", "show_wire", "show_in_front", "show_bounds"))


def _socket(lay, node, name):
    s = node.inputs.get(name)
    if s is None:
        return
    if s.is_linked:
        lay.label(text=f"{name}: {s.links[0].from_node.name}", icon="NODE")
    else:
        lay.prop(s, "default_value", text=name)


def _material(lay, mat):
    lay.prop(mat, "name", text="")
    node = mat.node_tree and next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if node is None:
        node = mat.node_tree and next((n for n in mat.node_tree.nodes if n.type in {"BSDF_DIFFUSE", "EMISSION"}), None)
        if node is None:
            _generic(lay, mat)
        elif b := _sec(lay, "matcommon", "Common Material Attributes"):
            _socket(b, node, "Color")
            _socket(b, node, "Strength")
        return
    if b := _sec(lay, "matcommon", "Common Material Attributes"):
        for name in ("Base Color", "Metallic", "Roughness", "IOR", "Alpha"):
            _socket(b, node, name)
    if b := _sec(lay, "mattrans", "Transparency", True):
        _socket(b, node, "Transmission Weight")
    if b := _sec(lay, "matemit", "Incandescence", True):
        _socket(b, node, "Emission Color")
        _socket(b, node, "Emission Strength")
    if b := _sec(lay, "matopts", "Material Options", True):
        _props(b, mat, ("diffuse_color", "use_backface_culling"))


def _modifier(lay, mod):
    lay.prop(mod, "name", text="")
    if b := _sec(lay, "modattrs", mod.type.replace("_", " ").title() + " Attributes"):
        _generic(b, mod)
    if b := _sec(lay, "modbeh", "Node Behavior", True):
        _props(b, mod, ("show_viewport", "show_render", "show_in_editmode"))


class MAYASKIN_PT_attreditor(bpy.types.Panel):
    bl_label = "Attribute Editor"
    bl_idname = "MAYASKIN_PT_attreditor"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Attribute Editor"

    def draw(self, context):
        lay = self.layout
        ob = context.active_object
        if ob is None:
            lay.label(text="Nothing selected")
            return
        wm = context.window_manager
        lay.prop(wm, "mayaskin_ae_node", expand=True)
        kind, _, idx = wm.mayaskin_ae_node.partition(":")
        lay.separator()
        if kind == "TRANSFORM":
            lay.label(text="transform:", icon="OBJECT_DATA")
            lay.prop(ob, "name", text="")
            _transform(lay, ob)
        elif kind == "SHAPE":
            lay.label(text=f"{ob.type.lower()}Shape:", icon=_SHAPE_ICON.get(ob.type, "OBJECT_DATA"))
            lay.prop(ob.data, "name", text="")
            _shape(lay, ob)
        elif kind == "MAT":
            lay.label(text="material:", icon="MATERIAL")
            _material(lay, ob.material_slots[int(idx)].material)
        elif kind == "MOD":
            lay.label(text="history:", icon="MODIFIER")
            _modifier(lay, ob.modifiers[int(idx)])


class MAYASKIN_OT_toggle_attr_editor(bpy.types.Operator):
    """Toggle the sidebar between Channel Box and Attribute Editor (Ctrl+A)"""
    bl_idname = "mayaskin.toggle_attr_editor"
    bl_label = "Attribute Editor"

    force: BoolProperty(name="Force Attribute Editor", default=False)

    @classmethod
    def poll(cls, context):
        return context.area is not None and context.area.type == "VIEW_3D"

    def execute(self, context):
        space = context.space_data
        region = next((r for r in context.area.regions if r.type == "UI"), None)
        if region is None:
            return {"CANCELLED"}
        shown = space.show_region_ui
        space.show_region_ui = True
        flip = region.active_panel_category == "Attribute Editor" and shown and not self.force
        region.active_panel_category = "Channel Box" if flip else "Attribute Editor"
        context.area.tag_redraw()
        return {"FINISHED"}


# ---- Maya-style material assignment ------------------------------------------------------------------------------
# kind -> (Maya node name, first number: the scene's default lambert1/standardSurface1 already exist in Maya)
_NEW = {"STANDARD": ("standardSurface", 2), "LAMBERT": ("lambert", 2), "BLINN": ("blinn", 1), "PHONG": ("phong", 1),
        "SURFACE": ("surfaceShader", 1)}


def _next_name(base, first):
    """Maya increments past the highest existing number: lambert2, lambert3 ..."""
    top = first - 1
    for m in bpy.data.materials:
        tail = m.name[len(base):]
        if m.name.startswith(base) and tail.isdigit():
            top = max(top, int(tail))
    return f"{base}{top + 1}"


def new_material(kind):
    base, first = _NEW[kind]
    mat = bpy.data.materials.new(_next_name(base, first))
    nt = mat.node_tree  # the default Principled + Material Output tree (use_nodes is deprecated in 5.x)
    pri = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    if kind in {"LAMBERT", "SURFACE"}:
        out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
        nt.nodes.remove(pri)
        n = nt.nodes.new("ShaderNodeBsdfDiffuse" if kind == "LAMBERT" else "ShaderNodeEmission")
        n.location = (-200, 300)
        nt.links.new(n.outputs[0], out.inputs["Surface"])
    elif kind in {"BLINN", "PHONG"}:  # glossy specular: tighter highlight for Phong
        pri.inputs["Roughness"].default_value = 0.25 if kind == "BLINN" else 0.15
        pri.inputs["Specular IOR Level"].default_value = 0.8
    return mat


def _slot(ob, mat):
    for i, s in enumerate(ob.material_slots):
        if s.material is mat:
            return i
    ob.data.materials.append(mat)
    return len(ob.material_slots) - 1


def assign_material(context, mat):
    """Maya Assign Material: selected faces in component mode, else replace the whole-object assignment of every
    selected object. Returns the number of objects/meshes touched."""
    if context.mode == "EDIT_MESH":
        obs = list(context.objects_in_mode_unique_data)
        for ob in obs:
            ob.active_material_index = _slot(ob, mat)
        bpy.ops.object.material_slot_assign()
        return len(obs)
    obs = [o for o in context.selected_objects if o.data is not None and hasattr(o.data, "materials")]
    for ob in obs:
        ob.data.materials.clear()
        ob.data.materials.append(mat)
        for s in ob.material_slots:
            s.link = "DATA"
    return len(obs)


class MAYASKIN_OT_assign_material(bpy.types.Operator):
    """Assign a new or existing material to the selection (faces in component mode)"""
    bl_idname = "mayaskin.assign_material"
    bl_label = "Assign Material"
    bl_options = {"REGISTER", "UNDO"}
    kind: EnumProperty(items=[(k, k.title(), "") for k in (*_NEW, "EXISTING")], default="LAMBERT")
    name: bpy.props.StringProperty(name="Material", description="Existing material (empty: the one open in the Hypershade)")

    @classmethod
    def poll(cls, context):
        return context.mode in {"OBJECT", "EDIT_MESH"}

    def execute(self, context):
        if self.kind == "EXISTING":
            mat = bpy.data.materials.get(self.name)
            sd = context.space_data
            if mat is None and sd is not None and sd.type == "NODE_EDITOR" and isinstance(sd.id, bpy.types.Material):
                mat = sd.id
            if mat is None:
                self.report({"WARNING"}, "No material")
                return {"CANCELLED"}
        else:
            mat = new_material(self.kind)
        if not assign_material(context, mat):
            if self.kind != "EXISTING" and mat.users == 0:
                bpy.data.materials.remove(mat)
            self.report({"WARNING"}, "Nothing selected")
            return {"CANCELLED"}
        self.report({"INFO"}, f"Assigned {mat.name}")
        return {"FINISHED"}


class MAYASKIN_OT_material_attributes(bpy.types.Operator):
    """Open the Attribute Editor on the material node of the active object"""
    bl_idname = "mayaskin.material_attributes"
    bl_label = "Material Attributes..."

    @classmethod
    def poll(cls, context):
        ob = context.active_object
        return ob is not None and any(s.material for s in ob.material_slots)

    def execute(self, context):
        ob = context.active_object
        i = ob.active_material_index
        if not (i < len(ob.material_slots) and ob.material_slots[i].material):
            i = next(j for j, s in enumerate(ob.material_slots) if s.material)
        context.window_manager.mayaskin_ae_node = f"MAT:{i}"
        if context.area is not None and context.area.type == "VIEW_3D":
            bpy.ops.mayaskin.toggle_attr_editor(force=True)
        return {"FINISHED"}


class MAYASKIN_MT_mat_new(bpy.types.Menu):
    bl_label = "Assign New Material"

    def draw(self, context):
        for k, label in (("STANDARD", "Standard Surface"), ("LAMBERT", "Lambert"), ("BLINN", "Blinn"),
                         ("PHONG", "Phong"), ("SURFACE", "Surface Shader")):
            self.layout.operator("mayaskin.assign_material", text=label).kind = k


class MAYASKIN_MT_mat_existing(bpy.types.Menu):
    bl_label = "Assign Existing Material"

    def draw(self, context):
        for m in bpy.data.materials:
            op = self.layout.operator("mayaskin.assign_material", text=m.name, icon="MATERIAL")
            op.kind, op.name = "EXISTING", m.name


def _node_menu(self, context):
    sd = context.space_data
    if sd.tree_type == "ShaderNodeTree" and isinstance(sd.id, bpy.types.Material):
        self.layout.separator()
        self.layout.operator("mayaskin.assign_material", text="Assign Material to Viewport Selection").kind = "EXISTING"


# ---- Hypershade Browser (Shader Editor sidebar, Maya's Create / Browser bin) --------------------------------------
_HS_SEL = "mayaskin_hs_sel"  # WindowManager string: material picked in the browser


def hs_materials():
    return sorted(bpy.data.materials, key=lambda m: m.name.lower())


def hs_images():
    return sorted((i for i in bpy.data.images if i.source != "VIEWER"), key=lambda i: i.name.lower())


def _hs_previews():
    """Timer: generate swatch previews lazily (never from draw), a few per tick, only while a Shader Editor is open."""
    wm = bpy.context.window_manager
    if not any(a.type == "NODE_EDITOR" for w in wm.windows for a in w.screen.areas):
        return 1.0
    n = 0
    for ids in (bpy.data.materials, bpy.data.images):
        for i in ids:
            if i.preview is None and n < 3 and getattr(i, "source", "") != "VIEWER":
                i.preview_ensure()
                n += 1
    if n:
        for w in wm.windows:
            for a in w.screen.areas:
                if a.type == "NODE_EDITOR":
                    a.tag_redraw()
    return 0.3 if n else 1.0


class MAYASKIN_OT_hs_pick(bpy.types.Operator):
    """Select this material in the Hypershade browser (shows it in the editor when the active object uses it)"""
    bl_idname = "mayaskin.hs_pick"
    bl_label = "Select Material"
    name: bpy.props.StringProperty()

    def execute(self, context):
        context.window_manager[_HS_SEL] = self.name
        ob = context.active_object
        if ob is not None and hasattr(ob, "material_slots"):
            for i, s in enumerate(ob.material_slots):
                if s.material and s.material.name == self.name:
                    ob.active_material_index = i
        return {"FINISHED"}


class MAYASKIN_OT_hs_create(bpy.types.Operator):
    """Create a new material node (not assigned) and select it in the browser"""
    bl_idname = "mayaskin.hs_create"
    bl_label = "Create Material"
    bl_options = {"REGISTER", "UNDO"}
    kind: EnumProperty(items=[(k, k.title(), "") for k in _NEW], default="LAMBERT")

    def execute(self, context):
        mat = new_material(self.kind)
        mat.use_fake_user = True  # an unassigned material would be purged on save
        context.window_manager[_HS_SEL] = mat.name
        return {"FINISHED"}


class MAYASKIN_OT_hs_graph(bpy.types.Operator):
    """Graph Network: show the picked material's node network in the editor and frame it"""
    bl_idname = "mayaskin.hs_graph"
    bl_label = "Graph Network"

    @classmethod
    def poll(cls, context):
        return context.space_data is not None and context.space_data.type == "NODE_EDITOR"

    def execute(self, context):
        sd = context.space_data
        mat = bpy.data.materials.get(context.window_manager.get(_HS_SEL, ""))
        if mat is not None and mat.node_tree is not None and sd.edit_tree is not mat.node_tree:
            sd.pin = True  # shows a material the active object doesn't use
            sd.node_tree = mat.node_tree
        bpy.ops.node.view_all()
        return {"FINISHED"}


class MAYASKIN_OT_hs_delete_unused(bpy.types.Operator):
    """Delete Unused Nodes: remove materials nothing uses"""
    bl_idname = "mayaskin.hs_delete_unused"
    bl_label = "Delete Unused Materials"
    bl_options = {"REGISTER", "UNDO"}

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(self, event)

    def execute(self, context):
        dead = [m for m in bpy.data.materials if m.users == 0]
        for m in dead:
            bpy.data.materials.remove(m)
        self.report({"INFO"}, f"Deleted {len(dead)} unused material(s)")
        return {"FINISHED"}


class MAYASKIN_MT_hs_create(bpy.types.Menu):
    bl_label = "Create"

    def draw(self, context):
        for k, label in (("STANDARD", "Standard Surface"), ("LAMBERT", "Lambert"), ("BLINN", "Blinn"),
                         ("PHONG", "Phong"), ("SURFACE", "Surface Shader")):
            self.layout.operator("mayaskin.hs_create", text=label).kind = k


class MAYASKIN_PT_hs_browser(bpy.types.Panel):
    bl_label = "Hypershade Browser"
    bl_idname = "MAYASKIN_PT_hs_browser"
    bl_space_type = "NODE_EDITOR"
    bl_region_type = "UI"
    bl_category = "Browser"

    @classmethod
    def poll(cls, context):
        return context.space_data.tree_type == "ShaderNodeTree"

    def draw(self, context):
        lay, wm = self.layout, context.window_manager
        lay.prop(wm, "mayaskin_hs_tab", expand=True)
        sel = wm.get(_HS_SEL, "")
        if wm.mayaskin_hs_tab == "TEXTURES":
            grid = lay.grid_flow(row_major=True, columns=2, even_columns=True, even_rows=False, align=False)
            for im in hs_images():
                cell = grid.column(align=True)
                if im.preview:
                    cell.template_icon(icon_value=im.preview.icon_id, scale=4.5)
                cell.label(text=im.name)
            return
        row = lay.row(align=True)
        row.menu("MAYASKIN_MT_hs_create", text="Create", icon="ADD")
        row.operator("mayaskin.hs_delete_unused", text="Delete Unused", icon="TRASH")
        row = lay.row(align=True)
        op = row.operator("mayaskin.assign_material", text="Assign to Selection", icon="MATERIAL")
        op.kind, op.name = "EXISTING", sel
        row.operator("mayaskin.hs_graph", text="Graph Network", icon="NODETREE")
        lay.separator()
        grid = lay.grid_flow(row_major=True, columns=2, even_columns=True, even_rows=False, align=False)
        for m in hs_materials():
            cell = grid.column(align=True)
            if m.preview:
                cell.template_icon(icon_value=m.preview.icon_id, scale=4.5)
            cell.operator("mayaskin.hs_pick", text=m.name, depress=(m.name == sel)).name = m.name


_classes = (MAYASKIN_PT_attreditor, MAYASKIN_OT_toggle_attr_editor, MAYASKIN_OT_assign_material,
            MAYASKIN_OT_material_attributes, MAYASKIN_MT_mat_new, MAYASKIN_MT_mat_existing,
            MAYASKIN_OT_hs_pick, MAYASKIN_OT_hs_create, MAYASKIN_OT_hs_graph, MAYASKIN_OT_hs_delete_unused,
            MAYASKIN_MT_hs_create, MAYASKIN_PT_hs_browser)


def register():
    bpy.types.WindowManager.mayaskin_ae_node = EnumProperty(name="Node", items=_enum_items)
    bpy.types.WindowManager.mayaskin_hs_tab = EnumProperty(items=[("MATERIALS", "Materials", ""), ("TEXTURES", "Textures", "")])
    for c in _classes:
        bpy.utils.register_class(c)
    bpy.types.NODE_MT_context_menu.append(_node_menu)
    if not bpy.app.background:
        bpy.app.timers.register(_hs_previews, first_interval=1.0, persistent=True)


def unregister():
    if bpy.app.timers.is_registered(_hs_previews):
        bpy.app.timers.unregister(_hs_previews)
    del bpy.types.WindowManager.mayaskin_hs_tab
    bpy.types.NODE_MT_context_menu.remove(_node_menu)
    for c in reversed(_classes):
        bpy.utils.unregister_class(c)
    del bpy.types.WindowManager.mayaskin_ae_node
