"""Maya-style rigging on Blender armatures: Joint Tool, Mirror Joint, IK Handle, Bind/Unbind Skin, Paint Skin Weights."""
import bpy
from bpy.props import StringProperty, BoolProperty, EnumProperty, FloatProperty, IntProperty
from mathutils import Matrix, Vector

_HIT_PX = 14  # click within this many pixels of an existing joint = branch from it


# ---------------------------------------------------------------- helpers (no modal state; used by tests)
def next_joint_name(bones):
    """joint<N> with N one past the highest existing jointN."""
    n = max([int(b.name[5:]) for b in bones if b.name.startswith("joint") and b.name[5:].isdigit()] or [0])
    return "joint%d" % (n + 1)


def new_skeleton(context, location=(0, 0, 0)):
    """Armature object 'skeleton1..' with no bones, Maya-like display, made active; leaves it in Edit Mode."""
    data = bpy.data.armatures.new("skeleton")
    obj = bpy.data.objects.new("skeleton1", data)
    obj.location = location
    context.collection.objects.link(obj)
    data.display_type = 'OCTAHEDRAL'
    data.show_axes = False
    obj.show_in_front = True  # joints visible through the mesh, like Maya
    _activate(context, obj)
    bpy.ops.object.mode_set(mode='EDIT')
    return obj


def _activate(context, obj):
    for o in context.selected_objects:
        o.select_set(False)
    obj.select_set(True)
    context.view_layer.objects.active = obj


def add_joint(obj, world_pos, parent=None):
    """Add joint (bone) at world_pos under bone name `parent` (Edit Mode). The parent's tail snaps to the new joint when
    this is its first child (connected), else the new bone is just parented. The new bone is a short stub (the end joint)."""
    eb = obj.data.edit_bones
    p = eb.get(parent) if parent else None
    pos = obj.matrix_world.inverted() @ Vector(world_pos)
    b = eb.new(next_joint_name(eb))
    b.head = pos
    d = (pos - p.head) if p else Vector((0, 0, 1))
    stub = d.normalized() * (max(d.length, 0.2) * 0.4 if p else 0.3) if d.length > 1e-6 else Vector((0, 0, 0.3))
    b.tail = pos + stub
    if p:
        b.parent = p
        if not any(c.parent == p for c in eb if c != b):
            p.tail = pos
            b.use_connect = True
            b.tail = pos + stub  # connect moves head only; keep the stub tail
    return b.name


def remove_joint(obj, name):
    """Remove bone `name` (Edit Mode); its parent's tail returns to a stub if it had only this child."""
    eb = obj.data.edit_bones
    b = eb.get(name)
    if b is None or any(c.parent == b for c in eb):
        return False
    p, conn = b.parent, b.use_connect
    eb.remove(b)
    if p and conn and not any(c.parent == p for c in eb):
        d = p.tail - p.head
        p.tail = p.head + d.normalized() * d.length * 0.4 if d.length > 1e-6 else p.tail
    return True


def build_chain(context, points, obj=None, parent=None):
    """Non-modal Joint Tool: one joint per point, each child of the previous. Returns the armature object (Object Mode)."""
    if obj is None:
        obj = new_skeleton(context)
    else:
        _activate(context, obj)
        bpy.ops.object.mode_set(mode='EDIT')
    for p in points:
        parent = add_joint(obj, p, parent)
    bpy.ops.object.mode_set(mode='OBJECT')
    return obj


def mirror_joints(obj, search="_L", replace="_R", axis=0, names=None):
    """Mirror joints across the plane normal to `axis` (0=X: the YZ plane), renaming search->replace. Edit Mode.
    Mirrored parent is used when it was mirrored too, otherwise the original parent. Returns the new bone names."""
    eb = obj.data.edit_bones
    src = [b for b in eb if (b.name in names if names is not None else b.select)]
    done = {}
    sgn = Vector((1, 1, 1))
    sgn[axis] = -1
    for b in sorted(src, key=lambda b: len(b.parent_recursive)):
        nm = b.name.replace(search, replace) if search and search in b.name else b.name + "_mirror"
        nb = eb.new(nm)
        nb.head = Vector((b.head[i] * sgn[i] for i in range(3)))
        nb.tail = Vector((b.tail[i] * sgn[i] for i in range(3)))
        nb.roll = -b.roll
        nb.parent = done.get(b.parent.name, b.parent) if b.parent else None
        nb.use_connect = bool(b.use_connect and b.parent and b.parent.name in done)
        done[b.name] = nb
    return [nb.name for nb in done.values()]


def make_ik(obj, start, end):
    """IK constraint on bone `end` reaching up to bone `start` (chain_count = bones from end up to start inclusive),
    with an Empty 'ikHandleN' at the end bone's tail as target. Returns the empty."""
    chain = 1
    b = obj.pose.bones[end]
    while b.name != start:
        b = b.parent
        if b is None:
            raise ValueError("%s is not a descendant of %s" % (end, start))
        chain += 1
    e = bpy.data.objects.new(_unique_obj("ikHandle"), None)
    e.empty_display_type = 'SPHERE'
    e.empty_display_size = 0.3
    e.show_in_front = True
    (obj.users_collection[0] if obj.users_collection else bpy.context.scene.collection).objects.link(e)
    e.matrix_world.translation = obj.matrix_world @ obj.pose.bones[end].tail
    c = obj.pose.bones[end].constraints.new('IK')
    c.target = e
    c.chain_count = chain
    return e


def _unique_obj(base):
    n = 1
    while "%s%d" % (base, n) in bpy.data.objects:
        n += 1
    return "%s%d" % (base, n)


def skin_targets(context):
    """(armature, meshes) from the selection in either order; armature = active armature else first selected."""
    sel = list(context.selected_objects)
    arms = [o for o in sel if o.type == 'ARMATURE']
    ao = context.active_object
    arm = ao if ao in arms else (arms[0] if arms else None)
    return arm, [o for o in sel if o.type == 'MESH']


def bind_skin(context, arm, meshes, method='HEAT'):
    _mode_object()
    for o in context.selected_objects:
        o.select_set(False)
    for m in meshes:
        m.select_set(True)
    arm.select_set(True)
    context.view_layer.objects.active = arm
    bpy.ops.object.parent_set(type='ARMATURE_AUTO' if method == 'HEAT' else 'ARMATURE_ENVELOPE')


def unbind_skin(meshes, remove_groups=True):
    for m in meshes:
        mods = [x for x in m.modifiers if x.type == 'ARMATURE']
        arm = (mods[0].object if mods else None) or m.parent
        for x in mods:
            m.modifiers.remove(x)
        if remove_groups and arm and arm.type == 'ARMATURE':
            for g in [g for g in m.vertex_groups if g.name in arm.data.bones]:
                m.vertex_groups.remove(g)
        if m.parent and m.parent.type == 'ARMATURE':
            mw = m.matrix_world.copy()
            m.parent = None
            m.matrix_world = mw


def bind_pose(arm):
    for pb in arm.pose.bones:
        pb.location = (0, 0, 0)
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.rotation_euler = (0, 0, 0)
        pb.scale = (1, 1, 1)


def _mode_object():
    ob = bpy.context.object
    if ob is not None and ob.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')


# ---------------------------------------------------------------- Joint Tool (modal)
class MAYASKIN_OT_joint_tool(bpy.types.Operator):
    """Click in the viewport to place joints (each a child of the previous); click a joint to branch; Backspace undoes; Enter finishes"""
    bl_idname = "mayaskin.joint_tool"
    bl_label = "Joint Tool"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.area is not None and context.area.type == 'VIEW_3D'

    def _hit(self, context, event):
        from bpy_extras.view3d_utils import location_3d_to_region_2d
        best, bd = None, _HIT_PX
        m = self.obj.matrix_world
        for b in self.obj.data.edit_bones:
            p = location_3d_to_region_2d(context.region, context.region_data, m @ b.head)
            if p is not None and (p - Vector((event.mouse_region_x, event.mouse_region_y))).length < bd:
                best, bd = b.name, (p - Vector((event.mouse_region_x, event.mouse_region_y))).length
        return best

    def invoke(self, context, event):
        _mode_object()
        ao = context.active_object
        if ao is not None and ao.type == 'ARMATURE' and ao.select_get():
            self.obj = ao
            _activate(context, ao)
            bpy.ops.object.mode_set(mode='EDIT')
            ab = ao.data.edit_bones.active
            self.parent = ab.name if ab else None
        else:
            self.obj = new_skeleton(context, tuple(context.scene.cursor.location))
            self.parent = None
        self.stack = []  # names added this session, for Backspace
        self.depth = Vector(context.scene.cursor.location)
        if self.parent:
            self.depth = self.obj.matrix_world @ self.obj.data.edit_bones[self.parent].head
        context.window_manager.modal_handler_add(self)
        context.workspace.status_text_set("Joint Tool: LMB place joint | LMB on joint branch | Backspace undo | Enter/Esc finish")
        return {'RUNNING_MODAL'}

    def _finish(self, context):
        context.workspace.status_text_set(None)
        if context.object is not None and context.object.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        _activate(context, self.obj)
        return {'FINISHED'}

    def modal(self, context, event):
        if event.type in {'RET', 'NUMPAD_ENTER', 'ESC', 'RIGHTMOUSE'} and event.value == 'PRESS':
            return self._finish(context)
        if event.type == 'BACK_SPACE' and event.value == 'PRESS':
            if self.stack:
                name = self.stack.pop()
                par = self.obj.data.edit_bones[name].parent
                remove_joint(self.obj, name)
                self.parent = par.name if par else None
                if self.parent:
                    self.depth = self.obj.matrix_world @ self.obj.data.edit_bones[self.parent].head
            return {'RUNNING_MODAL'}
        if event.type == 'LEFTMOUSE' and event.value == 'PRESS' and context.region and context.region.type == 'WINDOW':
            hit = self._hit(context, event)
            if hit:
                self.parent = hit
                self.depth = self.obj.matrix_world @ self.obj.data.edit_bones[hit].head
                return {'RUNNING_MODAL'}
            from bpy_extras.view3d_utils import region_2d_to_location_3d
            pos = region_2d_to_location_3d(context.region, context.region_data,
                                           (event.mouse_region_x, event.mouse_region_y), self.depth)
            self.parent = add_joint(self.obj, pos, self.parent)
            self.stack.append(self.parent)
            self.depth = Vector(pos)
            context.area.tag_redraw()
            return {'RUNNING_MODAL'}
        if event.type in {'LEFTMOUSE', 'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE'}:
            return {'RUNNING_MODAL'} if event.type == 'LEFTMOUSE' else {'PASS_THROUGH'}
        return {'PASS_THROUGH'}  # navigation (alt/MMB/wheel) works while placing

    def cancel(self, context):
        self._finish(context)


# ---------------------------------------------------------------- skeleton operators
class MAYASKIN_OT_mirror_joint(bpy.types.Operator):
    """Mirror the selected joints across a plane, renaming with Search/Replace (Maya Mirror Joint)"""
    bl_idname = "mayaskin.mirror_joint"
    bl_label = "Mirror Joint"
    bl_options = {'REGISTER', 'UNDO'}
    axis: EnumProperty(name="Mirror Across", items=[('0', "YZ", ""), ('1', "XZ", ""), ('2', "XY", "")], default='0')
    search: StringProperty(name="Search for", default="_L")
    replace: StringProperty(name="Replace with", default="_R")

    @classmethod
    def poll(cls, context):
        o = context.active_object
        return o is not None and o.type == 'ARMATURE' and o.mode == 'EDIT'

    def execute(self, context):
        o = context.active_object
        n = mirror_joints(o, self.search, self.replace, int(self.axis))
        self.report({'INFO'}, "Mirrored %d joints" % len(n))
        return {'FINISHED'} if n else {'CANCELLED'}


class MAYASKIN_OT_ik_handle(bpy.types.Operator):
    """IK Handle: in Pose Mode select the start bone, then the end bone last (active); adds an IK constraint and an ikHandle empty"""
    bl_idname = "mayaskin.ik_handle"
    bl_label = "IK Handle"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        o = context.active_object
        return o is not None and o.type == 'ARMATURE' and o.mode == 'POSE'

    def execute(self, context):
        o = context.active_object
        end = context.active_pose_bone
        sel = [b for b in (context.selected_pose_bones or []) if b != end]
        if end is None or not sel:
            self.report({'ERROR'}, "Select the start joint, then the end joint (active)")
            return {'CANCELLED'}
        for s in sel:  # the selected bone that is an ancestor of end (farthest up)
            if s in end.parent_recursive:
                start = s
                break
        else:
            self.report({'ERROR'}, "Start joint must be above the end joint in the hierarchy")
            return {'CANCELLED'}
        make_ik(o, start.name, end.name)
        return {'FINISHED'}


# ---------------------------------------------------------------- skinning operators
class MAYASKIN_OT_bind_skin(bpy.types.Operator):
    """Bind the selected mesh(es) to the selected skeleton (select either first)"""
    bl_idname = "mayaskin.bind_skin"
    bl_label = "Bind Skin"
    bl_options = {'REGISTER', 'UNDO'}
    method: EnumProperty(name="Bind Method", items=[('HEAT', "Heat Map (automatic weights)", ""),
                                                    ('CLOSEST', "Closest Distance (envelope)", "")], default='HEAT')

    @classmethod
    def poll(cls, context):
        arm, meshes = skin_targets(context)
        return arm is not None and bool(meshes)

    def execute(self, context):
        arm, meshes = skin_targets(context)
        try:
            bind_skin(context, arm, meshes, self.method)
        except RuntimeError as e:
            self.report({'ERROR'}, str(e).strip())
            return {'CANCELLED'}
        return {'FINISHED'}


class MAYASKIN_OT_unbind_skin(bpy.types.Operator):
    """Detach the selected mesh(es) from their skeleton"""
    bl_idname = "mayaskin.unbind_skin"
    bl_label = "Unbind Skin"
    bl_options = {'REGISTER', 'UNDO'}
    remove_groups: BoolProperty(name="Remove Weights", default=True, description="Delete the joint vertex groups")

    @classmethod
    def poll(cls, context):
        return any(o.type == 'MESH' for o in context.selected_objects)

    def execute(self, context):
        unbind_skin([o for o in context.selected_objects if o.type == 'MESH'], self.remove_groups)
        return {'FINISHED'}


class MAYASKIN_OT_go_to_bind_pose(bpy.types.Operator):
    """Reset every joint of the selected (or bound) skeleton to its rest transform"""
    bl_idname = "mayaskin.go_to_bind_pose"
    bl_label = "Go to Bind Pose"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        arm, meshes = skin_targets(context)
        if arm is None:
            for m in meshes:
                mod = next((x for x in m.modifiers if x.type == 'ARMATURE' and x.object), None)
                arm = mod.object if mod else arm
        if arm is None and context.active_object and context.active_object.type == 'ARMATURE':
            arm = context.active_object
        if arm is None:
            return {'CANCELLED'}
        bind_pose(arm)
        return {'FINISHED'}


# ---------------------------------------------------------------- Paint Skin Weights
def paint_ops():
    return [('REPLACE', "Replace", 'MIX'), ('ADD', "Add", 'ADD'), ('SCALE', "Scale", 'MUL'), ('SMOOTH', "Smooth", 'MIX')]


class MAYASKIN_OT_paint_weights(bpy.types.Operator):
    """Paint Skin Weights: weight paint the active bound mesh with its skeleton in Pose Mode so bones can be picked"""
    bl_idname = "mayaskin.paint_weights"
    bl_label = "Paint Skin Weights Tool"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        o = context.active_object
        return o is not None and o.type == 'MESH'

    def execute(self, context):
        mesh = context.active_object
        _mode_object()
        mod = next((m for m in mesh.modifiers if m.type == 'ARMATURE' and m.object), None)
        arm = mod.object if mod else None
        for o in context.selected_objects:
            o.select_set(False)
        mesh.select_set(True)
        if arm is not None and arm.name in context.view_layer.objects:
            arm.select_set(True)
        context.view_layer.objects.active = mesh
        bpy.ops.object.mode_set(mode='WEIGHT_PAINT')
        if arm is not None and arm.mode != 'POSE' and context.area:
            with context.temp_override(object=arm, active_object=arm):
                bpy.ops.object.mode_set(mode='POSE')  # armature joins in Pose Mode: click bones to pick the influence
        from .util import focus_sidebar_tab
        focus_sidebar_tab('VIEW_3D', MAYASKIN_PT_paint_skin_weights.bl_category)
        return {'FINISHED'}


class MAYASKIN_OT_paint_op(bpy.types.Operator):
    """Choose the paint operation: Replace / Add / Scale / Smooth"""
    bl_idname = "mayaskin.paint_op"
    bl_label = "Paint Operation"
    op: EnumProperty(items=[(k, l, "") for k, l, _ in paint_ops()], default='REPLACE')

    def execute(self, context):
        blend = {k: b for k, _, b in paint_ops()}[self.op]
        from .util import activate_brush
        try:
            activate_brush("Blur" if self.op == 'SMOOTH' else "Paint", 'PAINT_WEIGHT')
        except RuntimeError:
            pass
        br = context.tool_settings.weight_paint.brush
        if br is not None and self.op != 'SMOOTH':
            br.blend = blend
        context.scene.mayaskin_paint_op = self.op
        return {'FINISHED'}


class MAYASKIN_OT_paint_influence(bpy.types.Operator):
    """Make this joint's vertex group the one being painted"""
    bl_idname = "mayaskin.paint_influence"
    bl_label = "Select Influence"
    index: IntProperty()

    def execute(self, context):
        context.object.vertex_groups.active_index = self.index
        pb = context.object.parent.pose.bones.get(context.object.vertex_groups[self.index].name) if context.object.parent else None
        if pb is not None:
            for b in pb.id_data.pose.bones:  # 5.2: selection lives on PoseBone (Bone.select is gone)
                b.select = False
            pb.select = True
            pb.id_data.data.bones.active = pb.bone
        return {'FINISHED'}


class MAYASKIN_PT_paint_skin_weights(bpy.types.Panel):
    bl_label = "Paint Skin Weights"
    bl_idname = "MAYASKIN_PT_paint_skin_weights"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Paint Skin Weights"

    @classmethod
    def poll(cls, context):
        return context.mode == 'PAINT_WEIGHT'

    def draw(self, context):
        lay = self.layout
        ob = context.object
        ts = context.tool_settings
        lay.label(text="Influences", icon='GROUP_BONE')
        arm = next((m.object for m in ob.modifiers if m.type == 'ARMATURE' and m.object), None)
        col = lay.box().column(align=True)
        for i, g in enumerate(ob.vertex_groups):
            if arm is None or g.name in arm.data.bones:
                r = col.row(align=True)
                r.operator("mayaskin.paint_influence", text=g.name, icon='BONE_DATA',
                           depress=(i == ob.vertex_groups.active_index)).index = i
        lay.label(text="Paint Operations")
        row = lay.row(align=True)
        for k, l, _ in paint_ops():
            row.operator("mayaskin.paint_op", text=l, depress=(context.scene.mayaskin_paint_op == k)).op = k
        br = ts.weight_paint.brush
        if br is not None:
            ups = ts.weight_paint.unified_paint_settings
            lay.prop(ups if ups.use_unified_weight else br, "weight", text="Value", slider=True)  # the one the brush really uses
            lay.prop(br, "strength", text="Opacity", slider=True)
            lay.prop(ts.weight_paint.unified_paint_settings, "size", text="Radius")
        lay.separator()
        lay.operator("object.vertex_group_normalize_all", text="Normalize All")
        lay.operator("object.vertex_group_clean", text="Prune Small Weights")


# ---------------------------------------------------------------- Skin weight tools (Mirror / Copy / Prune / Normalize / Hammer / Remove Unused)
def _skin_arm(ob):
    mod = next((m for m in ob.modifiers if m.type == 'ARMATURE' and m.object), None)
    return mod.object if mod else None


def _bone_groups(ob):
    arm = _skin_arm(ob)
    return [g for g in ob.vertex_groups if arm is None or g.name in arm.data.bones]


def _to_object_mode():
    """Leave edit mode so mesh data is current; returns the mode to restore."""
    ob = bpy.context.object
    m = ob.mode if ob else 'OBJECT'
    if m == 'EDIT':
        bpy.ops.object.mode_set(mode='OBJECT')
    return m


def _restore_mode(m):
    if m == 'EDIT' and bpy.context.object and bpy.context.object.mode != 'EDIT':
        bpy.ops.object.mode_set(mode='EDIT')


def mirror_joint_name(name, search="L_", replace="R_"):
    """Counterpart joint name: user search/replace first, then L_/R_, _L/_R, .L/.R (either direction)."""
    for a, b in ((search, replace), ("L_", "R_"), ("_L", "_R"), (".L", ".R"), ("Left", "Right")):
        if not a or not b:
            continue
        for x, y in ((a, b), (b, a)):
            if x in name:
                return name.replace(x, y, 1)
    return name


def mirror_skin_weights(ob, axis=0, positive_to_negative=True, search="L_", replace="R_", tol=0.001):
    """Copy weights from the +axis (or -axis) side of `ob` onto the mirrored vertices of the other side (object local space).
    axis 0/1/2 = mirror across YZ/XZ/XY. Returns the number of vertices written."""
    from mathutils.kdtree import KDTree
    m = _to_object_mode()
    me = ob.data
    kd = KDTree(len(me.vertices))
    for v in me.vertices:
        kd.insert(v.co, v.index)
    kd.balance()
    sgn = 1.0 if positive_to_negative else -1.0
    bone_names = {g.index: g.name for g in _bone_groups(ob)}
    plan = []
    for v in me.vertices:
        if v.co[axis] * sgn >= -tol:  # source side or on the mirror plane: leave untouched
            continue
        mp = v.co.copy(); mp[axis] = -mp[axis]
        _, si, d = kd.find(mp)
        if d > tol:
            continue
        plan.append((v.index, [(bone_names[g.group], g.weight) for g in me.vertices[si].groups if g.group in bone_names]))
    for vi, ws in plan:
        for g in _bone_groups(ob):
            try:
                g.remove([vi])
            except RuntimeError:
                pass
        for name, w in ws:
            mn = mirror_joint_name(name, search, replace)
            g = ob.vertex_groups.get(mn) or ob.vertex_groups.new(name=mn)
            g.add([vi], w, 'REPLACE')
    _restore_mode(m)
    return len(plan)


def normalize_weights(ob):
    with bpy.context.temp_override(object=ob, active_object=ob):
        bpy.ops.object.vertex_group_normalize_all(group_select_mode='BONE_DEFORM' if _skin_arm(ob) else 'ALL', lock_active=False)


def prune_weights(ob, threshold=0.01):
    m = _to_object_mode()
    groups = _bone_groups(ob)
    ids = {g.index for g in groups}
    for v in ob.data.vertices:
        for g in [g for g in v.groups if g.group in ids and g.weight < threshold]:
            ob.vertex_groups[g.group].remove([v.index])
    normalize_weights(ob)
    _restore_mode(m)


def hammer_weights(ob):
    """Selected vertices take the average weights of their neighbours. Returns vertices changed."""
    m = _to_object_mode()
    me = ob.data
    ids = [g.index for g in _bone_groups(ob)]
    nb = {v.index: set() for v in me.vertices}
    for e in me.edges:
        a, b = e.vertices
        nb[a].add(b); nb[b].add(a)
    W = [{g.group: g.weight for g in v.groups} for v in me.vertices]
    sel = [v.index for v in me.vertices if v.select and nb[v.index]]
    for vi in sel:
        for gi in ids:
            w = sum(W[n].get(gi, 0.0) for n in nb[vi]) / len(nb[vi])
            if w > 0:
                ob.vertex_groups[gi].add([vi], w, 'REPLACE')
            elif gi in W[vi]:
                ob.vertex_groups[gi].remove([vi])
    normalize_weights(ob)
    _restore_mode(m)
    return len(sel)


def remove_unused_influences(ob):
    """Delete vertex groups that no vertex uses or that match no bone. Returns the removed names."""
    m = _to_object_mode()
    arm = _skin_arm(ob)
    used = {g.group for v in ob.data.vertices for g in v.groups if g.weight > 0}
    bad = [g.name for g in ob.vertex_groups if g.index not in used or (arm is not None and g.name not in arm.data.bones)]
    for n in bad:
        ob.vertex_groups.remove(ob.vertex_groups[n])
    _restore_mode(m)
    return bad


def copy_skin_weights(context, src, dst):
    """Closest-point weight copy (Data Transfer, nearest face interpolated, groups by name); binds dst to src's skeleton first."""
    _mode_object()
    arm = _skin_arm(src)
    if arm is not None and _skin_arm(dst) is not arm:
        for o in context.selected_objects:
            o.select_set(False)
        dst.select_set(True); arm.select_set(True)
        context.view_layer.objects.active = arm
        bpy.ops.object.parent_set(type='ARMATURE_NAME')  # empty groups; Data Transfer fills them
    for g in src.vertex_groups:
        if g.name not in dst.vertex_groups:
            dst.vertex_groups.new(name=g.name)
    mod = dst.modifiers.new("WeightCopy", 'DATA_TRANSFER')
    mod.object = src
    mod.use_vert_data = True
    mod.data_types_verts = {'VGROUP_WEIGHTS'}
    mod.vert_mapping = 'POLYINTERP_NEAREST'
    mod.layers_vgroup_select_src = 'ALL'
    mod.layers_vgroup_select_dst = 'NAME'
    mod.mix_mode = 'REPLACE'
    with context.temp_override(object=dst, active_object=dst):
        bpy.ops.object.modifier_move_to_index(modifier=mod.name, index=0)
        bpy.ops.object.modifier_apply(modifier=mod.name)


class _SkinOp:
    optbox: BoolProperty(options={'HIDDEN', 'SKIP_SAVE'})  # set by Option Box: show the settings dialog first
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.active_object is not None and context.active_object.type == 'MESH'

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self) if self.optbox else self.execute(context)

    def meshes(self, context):
        return [o for o in context.selected_objects if o.type == 'MESH'] or [context.active_object]


class MAYASKIN_OT_mirror_skin_weights(_SkinOp, bpy.types.Operator):
    """Mirror skin weights across a plane, renaming joints (L_/R_, _L/_R, .L/.R)"""
    bl_idname = "mayaskin.mirror_skin_weights"
    bl_label = "Mirror Skin Weights"
    axis: EnumProperty(name="Mirror Across", default='YZ', items=[('YZ', "YZ", ""), ('XZ', "XZ", ""), ('XY', "XY", "")])
    direction: EnumProperty(name="Direction", default='POS_NEG', items=[('POS_NEG', "Positive to Negative", ""), ('NEG_POS', "Negative to Positive", "")])
    search: StringProperty(name="Search", default="L_")
    replace: StringProperty(name="Replace", default="R_")
    tolerance: FloatProperty(name="Tolerance", default=0.001, min=1e-6, precision=4)

    def execute(self, context):
        n = sum(mirror_skin_weights(o, ('YZ', 'XZ', 'XY').index(self.axis), self.direction == 'POS_NEG', self.search,
                                    self.replace, self.tolerance) for o in self.meshes(context))
        self.report({'INFO'}, "Mirrored %d vertices" % n)
        return {'FINISHED'}


class MAYASKIN_OT_copy_skin_weights(_SkinOp, bpy.types.Operator):
    """Copy skin weights: select the source mesh, then the destination (active)"""
    bl_idname = "mayaskin.copy_skin_weights"
    bl_label = "Copy Skin Weights"

    @classmethod
    def poll(cls, context):
        a = context.active_object
        return a is not None and a.type == 'MESH' and any(o.type == 'MESH' and o is not a for o in context.selected_objects)

    def execute(self, context):
        dst = context.active_object
        srcs = [o for o in context.selected_objects if o.type == 'MESH' and o is not dst]
        try:
            copy_skin_weights(context, srcs[0], dst)
        except RuntimeError as e:
            self.report({'ERROR'}, str(e).strip())
            return {'CANCELLED'}
        for o in srcs:
            o.select_set(True)
        context.view_layer.objects.active = dst
        return {'FINISHED'}


class MAYASKIN_OT_prune_weights(_SkinOp, bpy.types.Operator):
    """Remove influences weighted below the threshold, then normalize"""
    bl_idname = "mayaskin.prune_weights"
    bl_label = "Prune Small Weights"
    threshold: FloatProperty(name="Prune Below", default=0.01, min=0.0, max=1.0, precision=4)

    def execute(self, context):
        for o in self.meshes(context):
            prune_weights(o, self.threshold)
        return {'FINISHED'}


class MAYASKIN_OT_normalize_weights(_SkinOp, bpy.types.Operator):
    """Make every vertex's joint weights sum to 1"""
    bl_idname = "mayaskin.normalize_weights"
    bl_label = "Normalize Weights"

    def execute(self, context):
        m = _to_object_mode()
        for o in self.meshes(context):
            normalize_weights(o)
        _restore_mode(m)
        return {'FINISHED'}


class MAYASKIN_OT_hammer_weights(_SkinOp, bpy.types.Operator):
    """Hammer Skin Weights: selected vertices take the average of their neighbours"""
    bl_idname = "mayaskin.hammer_weights"
    bl_label = "Hammer Skin Weights"

    def execute(self, context):
        self.report({'INFO'}, "Hammered %d vertices" % hammer_weights(context.active_object))
        return {'FINISHED'}


class MAYASKIN_OT_remove_unused_influences(_SkinOp, bpy.types.Operator):
    """Delete vertex groups that are empty or match no bone"""
    bl_idname = "mayaskin.remove_unused_influences"
    bl_label = "Remove Unused Influences"

    def execute(self, context):
        n = sum(len(remove_unused_influences(o)) for o in self.meshes(context))
        self.report({'INFO'}, "Removed %d influences" % n)
        return {'FINISHED'}


# ---------------------------------------------------------------- Component Editor (Skin Clusters / Polygons tables)
CE_ROWS, CE_COLS = 24, 8
CE_PAGE = 3  # joint columns shown at once (the sidebar is too narrow for more)
_CE = {"vals": [0.0] * (CE_ROWS * CE_COLS), "rows": [], "cols": [], "mode": 'POS', "obj": None}


def ce_build(ob, page=0):
    """Read the table for the selected vertices of `ob` (edit mode) into the cache the cell properties show.
    Skin Clusters when bound (rows = selected verts, cols = joints with weight in the selection); else Polygons (X/Y/Z)."""
    import bmesh
    bm = bmesh.from_edit_mesh(ob.data)
    rows = [v for v in bm.verts if v.select][:CE_ROWS]
    vals = [0.0] * (CE_ROWS * CE_COLS)
    c = _CE
    c.update(rows=[v.index for v in rows], obj=ob.name, total=sum(1 for v in bm.verts if v.select), pages=1, page=0, all_cols=[])
    if _skin_arm(ob) is None:
        c.update(mode='POS', cols=["X", "Y", "Z"])
        for r, v in enumerate(rows):
            for k in range(3):
                vals[r * CE_COLS + k] = v.co[k]
    else:
        dl = bm.verts.layers.deform.active
        names = {g.index: g.name for g in _bone_groups(ob)}
        used = sorted({gi for v in rows if dl for gi, w in v[dl].items() if gi in names and w > 0})
        c["all_cols"] = [names[i] for i in used]
        c["pages"] = max(1, -(-len(used) // CE_PAGE))
        page = max(0, min(page, c["pages"] - 1))
        c["page"] = page
        sub = used[page * CE_PAGE:(page + 1) * CE_PAGE]
        c.update(mode='SKIN', cols=[names[i] for i in sub], gids=sub)
        c["tot"] = [sum(v[dl].get(gi, 0.0) for gi in used) if dl else 0.0 for v in rows]
        for r, v in enumerate(rows):
            for k, gi in enumerate(sub):
                vals[r * CE_COLS + k] = v[dl].get(gi, 0.0) if dl else 0.0
    c["vals"] = vals
    return c


def _ce_get(r):
    return lambda self: _CE["vals"][r * CE_COLS:(r + 1) * CE_COLS]


def _ce_set(r):
    return lambda self, value: _ce_write(r, value)


def _ce_write(row, value):
    import bmesh
    c = _CE
    ob = bpy.data.objects.get(c["obj"])
    if ob is None or ob.mode != 'EDIT':
        return
    bm = bmesh.from_edit_mesh(ob.data)
    bm.verts.ensure_lookup_table()
    norm = bpy.context.window_manager.mayaskin_ce_norm
    r = row
    for col, new in enumerate(value):
        old = c["vals"][r * CE_COLS + col]
        if abs(old - new) < 1e-9 or r >= len(c["rows"]) or col >= len(c["cols"]):
            continue
        v = bm.verts[c["rows"][r]]
        if c["mode"] == 'POS':
            v.co[col] = new
            continue
        new = min(1.0, max(0.0, new))
        dl = bm.verts.layers.deform.verify()
        gi = c["gids"][col]
        others = [i for i in (g.index for g in _bone_groups(ob)) if i != gi and v[dl].get(i, 0.0) > 0]
        v[dl][gi] = new
        tot = sum(v[dl][i] for i in others)
        if norm and tot > 0:
            f = (1.0 - new) / tot
            for i in others:
                v[dl][i] *= f
    bmesh.update_edit_mesh(ob.data)
    ce_build(ob, c["page"])


class MAYASKIN_OT_ce_page(bpy.types.Operator):
    bl_idname = "mayaskin.ce_page"
    bl_label = "Page Joints"
    delta: IntProperty()

    def execute(self, context):
        wm = context.window_manager
        wm.mayaskin_ce_page = max(0, wm.mayaskin_ce_page + self.delta)
        return {'FINISHED'}


class MAYASKIN_OT_component_editor(bpy.types.Operator):
    """Show the Component Editor sidebar tab"""
    bl_idname = "mayaskin.component_editor"
    bl_label = "Component Editor"

    def execute(self, context):
        from .util import focus_sidebar_tab
        focus_sidebar_tab('VIEW_3D', MAYASKIN_PT_component_editor.bl_category)
        return {'FINISHED'}


class MAYASKIN_PT_component_editor(bpy.types.Panel):
    bl_label = "Component Editor"
    bl_idname = "MAYASKIN_PT_component_editor"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Component Editor"

    @classmethod
    def poll(cls, context):
        return context.object is not None and context.object.type == 'MESH'

    def draw(self, context):
        lay = self.layout
        wm = context.window_manager
        ob = context.object
        if ob.mode != 'EDIT':
            lay.label(text="Select vertices in Edit Mode", icon='INFO')
            return
        c = ce_build(ob, wm.mayaskin_ce_page)
        skin = c["mode"] == 'SKIN'
        lay.label(text="Skin Clusters" if skin else "Polygons", icon='GROUP_VERTEX' if skin else 'VERTEXSEL')
        if not c["rows"]:
            lay.label(text="No vertices selected")
            return
        if skin:
            r = lay.row(align=True)
            r.prop(wm, "mayaskin_ce_norm", text="Normalize")
            r.operator("mayaskin.ce_page", text="", icon='TRIA_LEFT').delta = -1
            r.operator("mayaskin.ce_page", text="", icon='TRIA_RIGHT').delta = 1
            lay.label(text="Joints %d-%d of %d" % (c["page"] * CE_PAGE + min(1, len(c["cols"])),
                                                   c["page"] * CE_PAGE + len(c["cols"]), len(c["all_cols"])))
        head = lay.row(align=True)
        head.label(text="")
        for n in c["cols"]:
            head.label(text=n[:10])
        if skin:
            head.label(text="Total")
        for r, vi in enumerate(c["rows"]):
            row = lay.row(align=True)
            row.label(text="vtx[%d]" % vi)
            for k in range(len(c["cols"])):
                row.prop(wm, "mayaskin_ce%d" % r, index=k, text="")
            if skin:
                row.label(text="%.3f" % c["tot"][r])
        if c["total"] > CE_ROWS:
            lay.label(text="Showing first %d of %d vertices" % (CE_ROWS, c["total"]))


# ---------------------------------------------------------------- Constrain (Maya semantics: drivers first, driven LAST/active)
CONSTRAINT_KINDS = {'PARENT': ('CHILD_OF', "parentConstraint"), 'POINT': ('COPY_LOCATION', "pointConstraint"),
                    'ORIENT': ('COPY_ROTATION', "orientConstraint"), 'SCALE': ('COPY_SCALE', "scaleConstraint"),
                    'AIM': ('DAMPED_TRACK', "aimConstraint"), 'GEOMETRY': ('SHRINKWRAP', "geometryConstraint"),
                    'POLE': ('IK', "poleVectorConstraint")}


def world_matrix(owner, sub=""):
    """World matrix of an object, or of bone `sub` of armature object `owner`."""
    return (owner.matrix_world @ owner.pose.bones[sub].matrix) if sub else owner.matrix_world.copy()


def _set_world(owner, sub, m):
    if sub:
        owner.pose.bones[sub].matrix = owner.matrix_world.inverted() @ m
    else:
        owner.matrix_world = m


def _rot_inv(Wt, W0):
    """World matrix W0 with its rotation replaced by (target rotation)^-1 @ rotation, so that adding the target rotation
    on top gives back W0."""
    loc, rot, scl = W0.decompose()
    return Matrix.LocRotScale(loc, Wt.to_quaternion().inverted() @ rot, scl)


def add_constraint(owner, sub, kind, targets, maintain=False, axes=(True, True, True), weight=1.0, aim_axis='TRACK_X'):
    """Constrain object `owner` (or its bone `sub`) to `targets` [(obj, bone_name)]. Returns the constraints.
    maintain=True keeps the driven's current world pose: Parent via the Child Of inverse (exact for any number of
    targets); Point/Orient/Scale via the constraint's offset mode with the driven pre-compensated (exact for one target,
    all axes enabled for Orient). maintain=False snaps the driven to the target (as Maya does)."""
    ctype, base = CONSTRAINT_KINDS[kind]
    holder = owner.pose.bones[sub] if sub else owner
    out = []
    for i, (t, ts) in enumerate(targets):
        Wt = world_matrix(t, ts)
        W0 = world_matrix(owner, sub)
        if kind == 'PARENT' and not maintain and i == 0:
            _set_world(owner, sub, Matrix.Identity(4))  # Child Of with an identity inverse puts the driven at the target
        elif kind == 'POINT' and maintain and i == 0:
            X = W0.copy()
            for a in range(3):
                if axes[a]:
                    X[a][3] -= Wt[a][3]
            _set_world(owner, sub, X)
        elif kind == 'ORIENT' and maintain and i == 0:
            _set_world(owner, sub, _rot_inv(Wt, W0))
        elif kind == 'SCALE' and maintain and i == 0:
            hs = holder.scale
            ts_ = Wt.to_scale()
            for a in range(3):
                if axes[a] and abs(ts_[a]) > 1e-9:
                    hs[a] /= ts_[a]
            holder.scale = hs
        c = holder.constraints.new(ctype)
        c.name = base
        c.target = t
        if ts and hasattr(c, "subtarget"):
            c.subtarget = ts
        c.influence = weight / (i + 1)  # sequential blend = equal share of every target at weight 1
        if kind == 'PARENT':
            for a, ax in enumerate("xyz"):
                setattr(c, "use_location_" + ax, axes[a])
                setattr(c, "use_rotation_" + ax, axes[a])
                setattr(c, "use_scale_" + ax, False)  # Maya's parentConstraint does not scale the driven
            # Blender computes the inverse of exactly the enabled channels on the next evaluation = no jump
            c.set_inverse_pending = maintain
        elif kind in ('POINT', 'ORIENT', 'SCALE'):
            c.use_x, c.use_y, c.use_z = axes
            if kind == 'POINT':
                c.use_offset = maintain
            elif kind == 'ORIENT':
                c.mix_mode = 'BEFORE' if maintain else 'REPLACE'
            else:
                c.use_offset = maintain
        elif kind == 'AIM':
            c.track_axis = aim_axis
        elif kind == 'GEOMETRY':
            c.shrinkwrap_type = 'NEAREST_SURFACE'
        out.append(c)
    return out


def ik_constraint(owner, sub=""):
    """The IK constraint to give a pole: on bone `sub`, or - when `owner` is an ikHandle empty - the one targeting it."""
    if sub:
        return next((c for c in owner.pose.bones[sub].constraints if c.type == 'IK'), None)
    for o in bpy.data.objects:
        for pb in (o.pose.bones if o.pose else ()):
            for c in pb.constraints:
                if c.type == 'IK' and c.target == owner:
                    return c
    return None


def set_pole(c, target, sub="", angle=0.0):
    c.pole_target, c.pole_subtarget, c.pole_angle = target, sub, angle


def _drivers(context):
    """(owner object, bone name or '', [(obj, bone)] drivers) from the selection: active = driven."""
    obj = context.active_object
    if obj is None:
        return None, "", []
    if context.mode == 'POSE' and context.active_pose_bone is not None:
        pb = context.active_pose_bone
        t = [(obj, b.name) for b in (context.selected_pose_bones or []) if b != pb]
        return obj, pb.name, t + [(o, "") for o in context.selected_objects if o != obj]
    return obj, "", [(o, "") for o in context.selected_objects if o != obj]


class MAYASKIN_OT_constrain(bpy.types.Operator):
    """Constrain: select the driver(s), then the driven object (or bone) last; adds the constraint to the driven"""
    bl_idname = "mayaskin.constrain"
    bl_label = "Constrain"
    bl_options = {'REGISTER', 'UNDO'}
    kind: EnumProperty(items=[(k, k.title(), "") for k in CONSTRAINT_KINDS], options={'HIDDEN'})
    maintain_offset: BoolProperty(name="Maintain Offset", default=False, description="Keep the driven where it is")
    use_x: BoolProperty(name="X", default=True)
    use_y: BoolProperty(name="Y", default=True)
    use_z: BoolProperty(name="Z", default=True)
    weight: FloatProperty(name="Weight", default=1.0, min=0.0, max=1.0)
    aim_axis: EnumProperty(name="Aim Vector", default='TRACK_X', items=[
        ('TRACK_X', "X", ""), ('TRACK_Y', "Y", ""), ('TRACK_Z', "Z", ""), ('TRACK_NEGATIVE_X', "-X", ""),
        ('TRACK_NEGATIVE_Y', "-Y", ""), ('TRACK_NEGATIVE_Z', "-Z", "")])
    pole_angle: FloatProperty(name="Pole Angle", subtype='ANGLE', default=0.0)

    optbox: BoolProperty(options={'HIDDEN', 'SKIP_SAVE'})  # set by Option Box: show the settings dialog first

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self) if self.optbox else self.execute(context)

    def draw(self, context):
        c = self.layout.column()
        k = self.kind
        c.label(text=k.title().replace("Pole", "Pole Vector") + " Constraint Options")
        if k in ('PARENT', 'POINT', 'ORIENT', 'SCALE'):
            c.prop(self, "maintain_offset")
            c.label(text="Translate / Rotate" if k == 'PARENT' else "Constraint Axes")
            r = c.row(align=True)
            r.prop(self, "use_x", toggle=True)
            r.prop(self, "use_y", toggle=True)
            r.prop(self, "use_z", toggle=True)
        if k == 'AIM':
            c.prop(self, "aim_axis")
        if k == 'POLE':
            c.prop(self, "pole_angle")
        if k != 'POLE':
            c.prop(self, "weight")

    def execute(self, context):
        owner, sub, targets = _drivers(context)
        if owner is None or not targets:
            self.report({'ERROR'}, "Select the driver object(s) first, then the driven object last")
            return {'CANCELLED'}
        if self.kind == 'POLE':
            c = ik_constraint(owner, sub)
            if c is None:
                self.report({'ERROR'}, "The driven needs an IK constraint (select the pole target, then the IK bone or ikHandle)")
                return {'CANCELLED'}
            set_pole(c, *targets[0], angle=self.pole_angle)
            return {'FINISHED'}
        if self.kind == 'GEOMETRY' and targets[0][0].type != 'MESH':
            self.report({'ERROR'}, "Geometry constraint needs a mesh driver")
            return {'CANCELLED'}
        add_constraint(owner, sub, self.kind, targets, self.maintain_offset, (self.use_x, self.use_y, self.use_z),
                       self.weight, self.aim_axis)
        return {'FINISHED'}


class MAYASKIN_OT_constrain_remove(bpy.types.Operator):
    """Remove Target: drop the constraints of the driven (active) that point at the other selected objects.
    Delete Constraints: clear every constraint on the selected objects / bones"""
    bl_idname = "mayaskin.constrain_remove"
    bl_label = "Delete Constraints"
    bl_options = {'REGISTER', 'UNDO'}
    mode: EnumProperty(items=[('TARGET', "Remove Target", ""), ('ALL', "Delete Constraints", "")], default='ALL',
                       options={'HIDDEN'})

    def execute(self, context):
        owner, sub, targets = _drivers(context)
        if owner is None:
            self.report({'ERROR'}, "Nothing selected")
            return {'CANCELLED'}
        n = 0
        if self.mode == 'ALL':
            holders = list(context.selected_pose_bones or []) if sub else list(context.selected_objects)
            for h in holders:
                n += len(h.constraints)
                h.constraints.clear()
        else:
            h = owner.pose.bones[sub] if sub else owner
            for c in list(h.constraints):
                if any(getattr(c, "target", None) == t and (not s or getattr(c, "subtarget", s) == s) for t, s in targets):
                    h.constraints.remove(c)
                    n += 1
        self.report({'INFO'}, "Removed %d constraint(s)" % n)
        return {'FINISHED'} if n else {'CANCELLED'}


# ---------------------------------------------------------------- Deform menu (Maya deformers on Blender modifiers)
# kind -> (Maya node prefix, modifier type, Simple Deform method)
NONLINEAR = {'BEND': ("bend", 'SIMPLE_DEFORM', 'BEND'), 'FLARE': ("flare", 'SIMPLE_DEFORM', 'TAPER'),
             'SQUASH': ("squash", 'SIMPLE_DEFORM', 'STRETCH'), 'TWIST': ("twist", 'SIMPLE_DEFORM', 'TWIST'),
             'SINE': ("sine", 'WAVE', None), 'WAVE': ("wave", 'WAVE', None)}
DEFORMERS = ['LATTICE', 'CLUSTER', 'BLENDSHAPE', 'DELTAMUSH', 'WRAP', 'SHRINKWRAP', 'TEXTURE'] + list(NONLINEAR)
_GEO = {'MESH', 'CURVE', 'SURFACE'}


def _deform_name(base):
    """Maya-style numbering: first N such that no modifier / object already uses <base>N (so bend1, bend2, ...)."""
    mods = {m.name for o in bpy.data.objects for m in o.modifiers}
    n = 1
    while "%s%d" % (base, n) in mods or any(("%s%d%s" % (base, n, x)) in bpy.data.objects for x in ("Handle", "Lattice")):
        n += 1
    return "%s%d" % (base, n)


def _bounds(objs):
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    return Vector(map(min, zip(*pts))), Vector(map(max, zip(*pts)))


def _new_empty(context, name, loc, display, size):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type, e.empty_display_size, e.location = display, max(size, 0.05), loc
    context.collection.objects.link(e)
    return e


def make_lattice(context, objs, div=(2, 2, 5)):
    """ffd<N>: lattice object 'ffdNLattice' fitted to the bounding box of `objs` + Lattice modifier 'ffdN' on each.
    div = points along X, Y, Z (Maya's 2,5,2 with Y up = 2,2,5 with Z up)."""
    n = _deform_name("ffd")
    lo, hi = _bounds(objs)
    dims = hi - lo
    data = bpy.data.lattices.new(n + "Lattice")
    data.points_u, data.points_v, data.points_w = div
    lat = bpy.data.objects.new(n + "Lattice", data)
    lat.location = (lo + hi) / 2
    ext = [max(p.co_deform[i] for p in data.points) - min(p.co_deform[i] for p in data.points) for i in range(3)]
    lat.scale = [max(d, 1e-3) / max(e, 1e-6) for d, e in zip(dims, ext)]  # points are unit-spaced: normalise to the bbox
    context.collection.objects.link(lat)
    for o in objs:
        m = o.modifiers.new(n, 'LATTICE')
        m.object = lat
    return lat


def make_nonlinear(context, objs, kind, axis='Z', angle=1.0471975512, factor=0.5):
    """bend/flare/squash/twist: Simple Deform (origin = '<name>Handle' empty); sine/wave: Wave modifier started at the
    handle. Returns the handle."""
    base, mtype, method = NONLINEAR[kind]
    n = _deform_name(base)
    lo, hi = _bounds(objs)
    size = max(hi - lo)
    h = _new_empty(context, n + "Handle", (lo + hi) / 2, 'ARROWS', size * 0.5)
    for o in objs:
        m = o.modifiers.new(n, mtype)
        if mtype == 'SIMPLE_DEFORM':
            # Blender's Bend axis is the axis it bends AROUND; `axis` is the length axis (Maya's handle Y = our Z)
            m.deform_method, m.deform_axis, m.origin = method, ({'X': 'Y', 'Y': 'Z', 'Z': 'X'}[axis] if kind == 'BEND' else axis), h
            if method in ('BEND', 'TWIST'):  # angle and factor are the same DNA field: set only the one that applies
                m.angle = angle
            else:
                m.factor = factor
        else:
            m.start_position_object = h
            m.use_x, m.use_y = True, kind == 'WAVE'  # sine = planar ripple, wave = circular ripple from the handle
            m.speed, m.height, m.width = 0.0, size * 0.05, size * 0.4
    return h


def make_cluster(context, obj):
    """cluster<N>: Hook modifier driven by empty 'clusterNHandle' at the centre of the selected vertices (Edit Mode) or of
    the whole object; the selected vertices become the cluster's membership via a vertex group named after it."""
    if obj.mode == 'EDIT':
        bpy.ops.object.mode_set(mode='OBJECT')
    n = _deform_name("cluster")
    vs = obj.data.vertices if obj.type == 'MESH' else []
    idx = [v.index for v in vs if v.select]
    sub = bool(idx) and len(idx) < len(vs)
    pts = [obj.matrix_world @ vs[i].co for i in idx] if idx else [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    h = _new_empty(context, n + "Handle", sum(pts, Vector()) / len(pts), 'SPHERE', max(max(obj.dimensions) * 0.05, 0.1))
    m = obj.modifiers.new(n, 'HOOK')
    m.object = h
    m.matrix_inverse = (obj.matrix_world.inverted() @ h.matrix_world).inverted()  # no jump on creation
    if sub:
        obj.vertex_groups.new(name=n).add(idx, 1.0, 'REPLACE')
        m.vertex_group = n
    return h


def blend_shape(base, targets):
    """Shape keys on `base` (Basis first) named after each target mesh (same vertex count, object-space shape). Returns keys."""
    out = []
    for t in targets:
        if len(t.data.vertices) != len(base.data.vertices):
            raise ValueError("%s has a different vertex count than %s" % (t.name, base.name))
    if base.data.shape_keys is None:
        base.shape_key_add(name="Basis", from_mix=False)
    for t in targets:
        k = base.shape_key_add(name=t.name, from_mix=False)
        for kp, v in zip(k.data, t.data.vertices):
            kp.co = v.co
        k.value = 0.0
        out.append(k)
    return out


def _mod_on(context, objs, mtype, label, **attrs):
    n = _deform_name(label)
    out = []
    for o in objs:
        m = o.modifiers.new(n, mtype)
        for k, v in attrs.items():
            setattr(m, k, v)
        out.append(m)
    return out


def paint_deformer_weights(context, obj):
    """Weight paint the active deformer's vertex group (created = name of the deformer, weight 1 everywhere, if missing)."""
    mod = obj.modifiers.active if obj.modifiers.active and hasattr(obj.modifiers.active, "vertex_group") else None
    mod = mod or next((m for m in reversed(obj.modifiers) if hasattr(m, "vertex_group")), None)
    if mod is None or obj.type != 'MESH':
        return None
    if obj.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    vg = obj.vertex_groups.get(mod.vertex_group) if mod.vertex_group else None
    if vg is None:
        vg = obj.vertex_groups.get(mod.name) or obj.vertex_groups.new(name=mod.name)
        vg.add(range(len(obj.data.vertices)), 1.0, 'REPLACE')
        mod.vertex_group = vg.name
    obj.vertex_groups.active_index = vg.index
    for o in context.selected_objects:
        o.select_set(False)
    obj.select_set(True)
    context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode='WEIGHT_PAINT')
    return mod


class MAYASKIN_OT_deformer(bpy.types.Operator):
    """Maya Deform menu: create the deformer (modifier) and its handle on the selected geometry"""
    bl_idname = "mayaskin.deformer"
    bl_label = "Deformer"
    bl_options = {'REGISTER', 'UNDO'}
    kind: EnumProperty(items=[(k, k.title(), "") for k in DEFORMERS], options={'HIDDEN'})
    div_x: IntProperty(name="Divisions X", default=2, min=2, max=64)
    div_y: IntProperty(name="Divisions Y", default=2, min=2, max=64)
    div_z: IntProperty(name="Divisions Z", default=5, min=2, max=64)
    axis: EnumProperty(name="Axis", default='Z', items=[('X', "X", ""), ('Y', "Y", ""), ('Z', "Z", "")])
    angle: FloatProperty(name="Curvature", subtype='ANGLE', default=1.0471975512)
    factor: FloatProperty(name="Amount", default=0.5, min=-10.0, max=10.0)
    optbox: BoolProperty(options={'HIDDEN', 'SKIP_SAVE'})  # set by Option Box: show the settings dialog first

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self) if self.optbox else self.execute(context)

    def draw(self, context):
        c, k = self.layout.column(), self.kind
        c.label(text=k.title().replace("Blendshape", "Blend Shape") + " Options")
        if k == 'LATTICE':
            c.prop(self, "div_x")
            c.prop(self, "div_y")
            c.prop(self, "div_z")
        elif k in NONLINEAR:
            if NONLINEAR[k][1] == 'SIMPLE_DEFORM':
                c.prop(self, "axis", text="Handle Axis")
                if k in ('BEND', 'TWIST'):
                    c.prop(self, "angle", text="Curvature" if k == 'BEND' else "Angle")
                else:
                    c.prop(self, "factor", text="Flare" if k == 'FLARE' else "Factor")
        else:
            c.label(text="No options")

    def execute(self, context):
        k = self.kind
        sel = list(context.selected_objects)
        act = context.active_object
        geo = [o for o in sel if o.type in _GEO]
        try:
            if k == 'BLENDSHAPE':
                if act is None or act.type != 'MESH' or len(sel) < 2:
                    raise ValueError("Select the target shapes, then the base mesh last")
                blend_shape(act, [o for o in sel if o != act and o.type == 'MESH'])
            elif k in ('WRAP', 'SHRINKWRAP'):
                if act is None or act.type != 'MESH' or len(sel) < 2:
                    raise ValueError("Select the object(s) to deform, then the %s last" % ("wrapper" if k == 'WRAP' else "target"))
                for o in [o for o in geo if o != act]:
                    if k == 'WRAP':
                        m = _mod_on(context, [o], 'SURFACE_DEFORM', "wrap", target=act)[0]
                        with context.temp_override(object=o, active_object=o):
                            bpy.ops.object.surfacedeform_bind(modifier=m.name)
                        if not m.is_bound:
                            raise ValueError("Wrap could not bind %s to %s (wrapper needs clean, non-concave faces)" % (o.name, act.name))
                    else:
                        _mod_on(context, [o], 'SHRINKWRAP', "shrinkWrap", target=act)
            elif not geo:
                raise ValueError("Select geometry first")
            elif k == 'LATTICE':
                make_lattice(context, geo, (self.div_x, self.div_y, self.div_z))
            elif k == 'CLUSTER':
                make_cluster(context, act if act in geo else geo[0])
            elif k == 'DELTAMUSH':
                _mod_on(context, geo, 'CORRECTIVE_SMOOTH', "deltaMush", iterations=10, factor=1.0)
            elif k == 'TEXTURE':
                tex = bpy.data.textures.new(_deform_name("textureDeformer"), 'CLOUDS')
                _mod_on(context, geo, 'DISPLACE', "textureDeformer", texture=tex, strength=0.2, mid_level=0.5)
            else:
                make_nonlinear(context, geo, k, self.axis, self.angle, self.factor)
        except ValueError as e:
            self.report({'ERROR'}, str(e))
            return {'CANCELLED'}
        return {'FINISHED'}


class MAYASKIN_OT_deformer_weights(bpy.types.Operator):
    """Paint Deformer Weights: weight paint the active deformer's vertex group on the active mesh"""
    bl_idname = "mayaskin.deformer_weights"
    bl_label = "Paint Deformer Weights Tool"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        o = context.active_object
        if o is None or paint_deformer_weights(context, o) is None:
            self.report({'ERROR'}, "Select a mesh with a deformer that supports weights")
            return {'CANCELLED'}
        from .util import focus_sidebar_tab
        focus_sidebar_tab('VIEW_3D', MAYASKIN_PT_paint_skin_weights.bl_category)
        return {'FINISHED'}


class MAYASKIN_OT_shape_op(bpy.types.Operator):
    """Shape Editor: Add Target / Edit (pin + edit the target) / Delete"""
    bl_idname = "mayaskin.shape_op"
    bl_label = "Shape Editor"
    bl_options = {'REGISTER', 'UNDO'}
    op: EnumProperty(items=[('ADD', "Add Target", ""), ('EDIT', "Edit", ""), ('DELETE', "Delete", "")], options={'HIDDEN'})
    index: IntProperty(default=1, options={'HIDDEN'})

    @classmethod
    def poll(cls, context):
        return context.active_object is not None and context.active_object.type == 'MESH'

    def execute(self, context):
        ob = context.active_object
        if ob.mode == 'EDIT':
            bpy.ops.object.mode_set(mode='OBJECT')
        if self.op == 'ADD':
            if ob.data.shape_keys is None:
                ob.shape_key_add(name="Basis", from_mix=False)
            ob.shape_key_add(name="target%d" % len(ob.data.shape_keys.key_blocks), from_mix=False)
            ob.active_shape_key_index = len(ob.data.shape_keys.key_blocks) - 1
            return {'FINISHED'}
        keys = ob.data.shape_keys.key_blocks if ob.data.shape_keys else []
        if not 0 < self.index < len(keys):
            return {'CANCELLED'}
        if self.op == 'EDIT':
            on = ob.show_only_shape_key and ob.active_shape_key_index == self.index
            ob.active_shape_key_index = self.index
            ob.show_only_shape_key = ob.use_shape_key_edit_mode = not on
        else:
            ob.shape_key_remove(keys[self.index])
            if ob.data.shape_keys and len(ob.data.shape_keys.key_blocks) == 1:
                ob.shape_key_clear()
                ob.shape_key_remove(ob.data.shape_keys.key_blocks[0])
        return {'FINISHED'}


class MAYASKIN_OT_shape_editor(bpy.types.Operator):
    """Open the Shape Editor sidebar tab"""
    bl_idname = "mayaskin.shape_editor"
    bl_label = "Shape Editor"

    def execute(self, context):
        from .util import focus_sidebar_tab
        focus_sidebar_tab('VIEW_3D', MAYASKIN_PT_shape_editor.bl_category)
        return {'FINISHED'}


class MAYASKIN_PT_shape_editor(bpy.types.Panel):
    bl_label = "Shape Editor"
    bl_idname = "MAYASKIN_PT_shape_editor"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Shape Editor"

    @classmethod
    def poll(cls, context):
        return context.active_object is not None and context.active_object.type == 'MESH'

    def draw(self, context):
        lay, ob = self.layout, context.active_object
        keys = ob.data.shape_keys.key_blocks if ob.data.shape_keys else []
        lay.operator("mayaskin.shape_op", text="Add Target", icon='ADD').op = 'ADD'
        if len(keys) < 2:
            lay.label(text="No blend shape targets: Deform > Blend Shape", icon='INFO')
        for i, k in enumerate(keys):
            if i == 0:
                continue
            box = lay.box()
            r = box.row(align=True)
            r.prop(k, "name", text="")
            for op, icon in (('EDIT', 'GREASEPENCIL'), ('DELETE', 'X')):
                b = r.operator("mayaskin.shape_op", text="", icon=icon,
                               depress=(op == 'EDIT' and ob.show_only_shape_key and ob.active_shape_key_index == i))
                b.op, b.index = op, i
            box.prop(k, "value", text="Weight", slider=True)

# ---------------------------------------------------------------- Set Driven Key
# Blender stores a driven key as a driver F-curve with keys (driver value -> driven value); no Generator modifier.
# Targets are "Object" or "Object|Bone" strings; channel keys are "location:1", "rotation:2" or '["prop"]:-1'.
_SDK_TF = {"location": "LOC_", "rotation_euler": "ROT_", "scale": "SCALE_"}


def _sdk_target(t):
    """'Obj' / 'Obj|Bone' -> (object, pose bone or None, holder) or None if gone."""
    name, _, bone = t.partition("|")
    ob = bpy.data.objects.get(name)
    pb = ob.pose.bones.get(bone) if ob and bone and ob.pose else None
    return None if ob is None or (bone and pb is None) else (ob, pb, pb or ob)


def sdk_channels(holder):
    """Keyable channels of an Object/PoseBone: [(key, label)]."""
    out = [("%s:%d" % (g, i), "%s %s" % (lab, a)) for g, lab in (("location", "Translate"), ("rotation", "Rotate"),
           ("scale", "Scale")) for i, a in enumerate("XYZ")]
    out += [('["%s"]:-1' % k, k) for k in holder.keys()
            if not k.startswith("_") and isinstance(holder[k], (int, float)) and not isinstance(holder[k], bool)]
    return out


def _sdk_path(holder, key):
    g, i = key.rsplit(":", 1)
    i = int(i)
    if g.startswith("["):
        return g, -1
    if g == "rotation":
        m = holder.rotation_mode
        return ("rotation_quaternion", i + 1) if m == 'QUATERNION' else (
            "rotation_axis_angle", i + 1) if m == 'AXIS_ANGLE' else ("rotation_euler", i)
    return g, i


def _sdk_get(holder, key):
    p, i = _sdk_path(holder, key)
    return holder[p[2:-2]] if i < 0 else getattr(holder, p)[i]


def _sdk_prefix(pb):
    return 'pose.bones["%s"].' % pb.name if pb else ""


def sdk_key(driver, dchan, driven, chans):
    """Set one driven key per (driven target, channel): driver value -> current driven value. Returns keys set."""
    d = _sdk_target(driver)
    if d is None:
        return 0
    dob, dpb, dh = d
    x = _sdk_get(dh, dchan)
    dp, di = _sdk_path(dh, dchan)
    n = 0
    for t in driven:
        r = _sdk_target(t)
        if r is None or r[2] is dh:
            continue
        ob, pb, h = r
        for key in chans:
            p, i = _sdk_path(h, key)
            y = _sdk_get(h, key)  # read first: a fresh driver would overwrite the pose with the raw driver value
            path = _sdk_prefix(pb) + p
            ad = ob.animation_data
            fc = ad.drivers.find(path, index=max(i, 0)) if ad else None
            if fc is None:
                fc = ob.driver_add(path, i) if i >= 0 else ob.driver_add(path)
                for m in list(fc.modifiers):
                    fc.modifiers.remove(m)
            drv = fc.driver
            drv.type, drv.expression = 'SCRIPTED', "var"
            while drv.variables:
                drv.variables.remove(drv.variables[0])
            v = drv.variables.new()
            v.name = "var"
            tg = v.targets[0]
            if dp in _SDK_TF:
                v.type = 'TRANSFORMS'
                tg.id, tg.bone_target = dob, dpb.name if dpb else ""
                tg.transform_type, tg.transform_space = _SDK_TF[dp] + "XYZ"[di], 'LOCAL_SPACE'
            else:
                v.type = 'SINGLE_PROP'
                tg.id_type, tg.id = 'OBJECT', dob
                tg.data_path = _sdk_prefix(dpb) + dp + ("" if di < 0 else "[%d]" % di)
            fc.keyframe_points.insert(frame=x, value=y)
            fc.mute = True  # Blender re-evaluates a driven property right after an edit; stay muted so the next pose sticks
            n += 1
    return n


def sdk_live(driven, chans, on):
    """Unmute (on) / mute the driver curves of the driven channels: test the driven key / pose the next one."""
    for t in driven:
        r = _sdk_target(t)
        for key in chans if r else ():
            p, i = _sdk_path(r[2], key)
            fc = r[0].animation_data.drivers.find(_sdk_prefix(r[1]) + p, index=max(i, 0)) if r[0].animation_data else None
            if fc:
                fc.mute = not on


def sdk_delete(driven, chans):
    n = 0
    for t in driven:
        r = _sdk_target(t)
        for key in chans if r else ():
            p, i = _sdk_path(r[2], key)
            ad = r[0].animation_data
            fc = ad.drivers.find(_sdk_prefix(r[1]) + p, index=max(i, 0)) if ad else None
            if fc:
                ad.drivers.remove(fc)
                n += 1
    return n


def _sdk_select(targets):
    objs = [r for r in map(_sdk_target, targets) if r]
    if not objs:
        return
    for o in bpy.context.selected_objects:
        o.select_set(False)
    for ob, pb, _ in objs:
        ob.select_set(True)
        if pb:
            pb.bone.select = True
    bpy.context.view_layer.objects.active = objs[-1][0]


def _sdk_list(s):
    return [x for x in s.split("\n") if x]


class MAYASKIN_OT_sdk(bpy.types.Operator):
    """Set Driven Key actions"""
    bl_idname = "mayaskin.sdk"
    bl_label = "Set Driven Key"
    bl_options = {'REGISTER', 'UNDO'}
    op: EnumProperty(items=[(k, k, "") for k in ("OPEN", "LOAD_DRIVER", "LOAD_DRIVEN", "KEY", "SEL_DRIVER", "SEL_DRIVEN",
                                                  "DELETE", "LIVE", "PICK_DRIVER", "PICK_DRIVEN")], options={'SKIP_SAVE'})
    key: StringProperty(options={'SKIP_SAVE'})

    def execute(self, context):
        wm, op = context.window_manager, self.op
        driven, chans = _sdk_list(wm.mayaskin_sdk_driven), _sdk_list(wm.mayaskin_sdk_driven_ch)
        if op == 'OPEN':
            from .util import focus_sidebar_tab
            focus_sidebar_tab('VIEW_3D', MAYASKIN_PT_sdk.bl_category)
        elif op == 'LOAD_DRIVER':
            ob = context.active_object
            pb = context.active_pose_bone if ob and ob.mode == 'POSE' else None
            if ob is None:
                return self._fail("Select the driver object")
            wm.mayaskin_sdk_driver = ob.name + ("|" + pb.name if pb else "")
            wm.mayaskin_sdk_driver_ch = ""
        elif op == 'LOAD_DRIVEN':
            ob = context.active_object
            if ob and ob.mode == 'POSE' and context.selected_pose_bones:
                ts = [ob.name + "|" + b.name for b in context.selected_pose_bones]
            else:
                ts = [o.name for o in context.selected_objects] or ([ob.name] if ob else [])
            if not ts:
                return self._fail("Select the driven object(s)")
            wm.mayaskin_sdk_driven = "\n".join(ts)
            wm.mayaskin_sdk_driven_ch = ""
        elif op == 'PICK_DRIVER':
            wm.mayaskin_sdk_driver_ch = self.key
        elif op == 'PICK_DRIVEN':
            cur = chans[:]
            cur.remove(self.key) if self.key in cur else cur.append(self.key)
            wm.mayaskin_sdk_driven_ch = "\n".join(cur)
        elif op == 'KEY':
            if not (wm.mayaskin_sdk_driver and wm.mayaskin_sdk_driver_ch and driven and chans):
                return self._fail("Load driver and driven, and pick a driver channel and driven channel(s)")
            n = sdk_key(wm.mayaskin_sdk_driver, wm.mayaskin_sdk_driver_ch, driven, chans)
            wm.mayaskin_sdk_live = False
            self.report({'INFO'}, "Set %d driven key(s); driver muted so you can pose the next key (use Test to evaluate)" % n)
        elif op == 'LIVE':
            wm.mayaskin_sdk_live = not wm.mayaskin_sdk_live
            sdk_live(driven, chans, wm.mayaskin_sdk_live)
        elif op == 'DELETE':
            self.report({'INFO'}, "Deleted %d driven channel(s)" % sdk_delete(driven, chans))
        elif op == 'SEL_DRIVER':
            _sdk_select([wm.mayaskin_sdk_driver])
        elif op == 'SEL_DRIVEN':
            _sdk_select(driven)
        return {'FINISHED'}

    def _fail(self, msg):
        self.report({'WARNING'}, msg)
        return {'CANCELLED'}


class MAYASKIN_PT_sdk(bpy.types.Panel):
    bl_label = "Set Driven Key"
    bl_idname = "MAYASKIN_PT_sdk"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Set Driven Key"

    def draw(self, context):
        lay, wm = self.layout, context.window_manager
        driven, chans = _sdk_list(wm.mayaskin_sdk_driven), set(_sdk_list(wm.mayaskin_sdk_driven_ch))
        for title, load, targets, pick in (("Driver", "LOAD_DRIVER", [wm.mayaskin_sdk_driver] if wm.mayaskin_sdk_driver else [],
                                            'PICK_DRIVER'), ("Driven", "LOAD_DRIVEN", driven, 'PICK_DRIVEN')):
            box = lay.box()
            box.operator("mayaskin.sdk", text="Load " + title).op = load
            box.label(text=", ".join(t.replace("|", ":") for t in targets) or "(none loaded)", icon='OBJECT_DATA')
            r = _sdk_target(targets[0]) if targets else None
            col = box.column(align=True)
            sel = {wm.mayaskin_sdk_driver_ch} if title == "Driver" else chans
            for key, label in sdk_channels(r[2]) if r else ():
                b = col.operator("mayaskin.sdk", text=label, depress=key in sel)
                b.op, b.key = pick, key
        col = lay.column()
        col.scale_y = 2.0
        col.operator("mayaskin.sdk", text="Key").op = 'KEY'
        r = lay.row(align=True)
        r.operator("mayaskin.sdk", text="Select Driver").op = 'SEL_DRIVER'
        r.operator("mayaskin.sdk", text="Select Driven").op = 'SEL_DRIVEN'
        lay.operator("mayaskin.sdk", text="Test (evaluate drivers)", icon='PLAY', depress=wm.mayaskin_sdk_live).op = 'LIVE'
        lay.operator("mayaskin.sdk", text="Delete Driven Key").op = 'DELETE'
        lay.operator("mayaskin.open_editor", text="Graph Editor (Drivers)", icon='DRIVER').ui_type = 'DRIVERS'


CLASSES = [MAYASKIN_OT_joint_tool, MAYASKIN_OT_mirror_joint, MAYASKIN_OT_ik_handle, MAYASKIN_OT_bind_skin,
           MAYASKIN_OT_unbind_skin, MAYASKIN_OT_go_to_bind_pose, MAYASKIN_OT_paint_weights, MAYASKIN_OT_paint_op,
           MAYASKIN_OT_paint_influence, MAYASKIN_PT_paint_skin_weights, MAYASKIN_OT_constrain, MAYASKIN_OT_constrain_remove,
           MAYASKIN_OT_deformer, MAYASKIN_OT_deformer_weights, MAYASKIN_OT_shape_op, MAYASKIN_OT_shape_editor,
           MAYASKIN_PT_shape_editor, MAYASKIN_OT_sdk, MAYASKIN_PT_sdk,
           MAYASKIN_OT_mirror_skin_weights, MAYASKIN_OT_copy_skin_weights, MAYASKIN_OT_prune_weights,
           MAYASKIN_OT_normalize_weights, MAYASKIN_OT_hammer_weights, MAYASKIN_OT_remove_unused_influences,
           MAYASKIN_OT_ce_page, MAYASKIN_OT_component_editor, MAYASKIN_PT_component_editor]


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)
    for k in ("driver", "driver_ch", "driven", "driven_ch"):
        setattr(bpy.types.WindowManager, "mayaskin_sdk_" + k, StringProperty(options={'SKIP_SAVE'}))
    bpy.types.WindowManager.mayaskin_sdk_live = BoolProperty(options={'SKIP_SAVE'})
    for r in range(CE_ROWS):  # one 8-wide row property each (Blender caps vector props at 32 floats)
        setattr(bpy.types.WindowManager, "mayaskin_ce%d" % r, bpy.props.FloatVectorProperty(
            size=CE_COLS, get=_ce_get(r), set=_ce_set(r), precision=2, step=1, soft_min=-1.0, soft_max=1.0, options={'SKIP_SAVE'}))
    bpy.types.WindowManager.mayaskin_ce_norm = BoolProperty(name="Normalize", default=True, options={'SKIP_SAVE'})
    bpy.types.WindowManager.mayaskin_ce_page = IntProperty(options={'SKIP_SAVE'})
    bpy.types.Scene.mayaskin_paint_op = EnumProperty(items=[(k, l, "") for k, l, _ in paint_ops()], default='REPLACE')


def unregister():
    for r in range(CE_ROWS):
        delattr(bpy.types.WindowManager, "mayaskin_ce%d" % r)
    del bpy.types.WindowManager.mayaskin_ce_norm, bpy.types.WindowManager.mayaskin_ce_page
    del bpy.types.WindowManager.mayaskin_sdk_live
    for k in ("driver", "driver_ch", "driven", "driven_ch"):
        delattr(bpy.types.WindowManager, "mayaskin_sdk_" + k)
    del bpy.types.Scene.mayaskin_paint_op
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
