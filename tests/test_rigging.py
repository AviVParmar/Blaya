import bpy
from maya_skin import rigging as rg
ctx = bpy.context
# joint chain: naming, parenting, connection
arm = rg.build_chain(ctx, [(0, 0, 0), (0, 0, 2), (0, 0, 4), (0, 1, 5)])
bn = arm.data.bones
assert [b.name for b in bn] == ["joint1", "joint2", "joint3", "joint4"], [b.name for b in bn]
assert bn["joint3"].parent.name == "joint2" and bn["joint1"].parent is None and bn["joint2"].use_connect
assert abs(bn["joint1"].tail_local.z - 2) < 1e-4 and arm.show_in_front and arm.mode == 'OBJECT'
# branch + remove + mirror
ctx.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode='EDIT')
n = rg.add_joint(arm, (2, 0, 2), "joint2")
assert n == "joint5" and arm.data.edit_bones["joint5"].parent.name == "joint2" and not arm.data.edit_bones["joint5"].use_connect
assert rg.remove_joint(arm, "joint5") and "joint5" not in arm.data.edit_bones
assert not rg.remove_joint(arm, "joint2")  # has children
arm.data.edit_bones["joint3"].name = "arm_L"
new = rg.mirror_joints(arm, "_L", "_R", 0, names=["arm_L"])
assert new == ["arm_R"]
bpy.ops.object.mode_set(mode='OBJECT')
# IK
bpy.ops.object.mode_set(mode='POSE')
e = rg.make_ik(arm, "joint1", "joint2")
c = arm.pose.bones["joint2"].constraints[0]
assert c.type == 'IK' and c.chain_count == 2 and c.target is e and e.name == "ikHandle1"
bpy.ops.object.mode_set(mode='OBJECT')
# bind / unbind
bpy.ops.mesh.primitive_cylinder_add(vertices=12, depth=4, location=(0, 0, 2), end_fill_type='NOTHING')
cyl = ctx.object
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.subdivide(number_cuts=5); bpy.ops.object.mode_set(mode='OBJECT')
for o in ctx.selected_objects: o.select_set(False)
cyl.select_set(True); arm.select_set(True); ctx.view_layer.objects.active = arm
assert bpy.ops.mayaskin.bind_skin() == {'FINISHED'}
assert any(m.type == 'ARMATURE' and m.object == arm for m in cyl.modifiers) and cyl.parent == arm
assert {"joint1", "joint2"} <= {g.name for g in cyl.vertex_groups}
rg.bind_pose(arm)
arm.pose.bones["joint2"].rotation_mode = 'XYZ'
arm.pose.bones["joint2"].rotation_euler.x = 0.5
assert bpy.ops.mayaskin.go_to_bind_pose() == {'FINISHED'} and arm.pose.bones["joint2"].rotation_euler.x == 0
for o in ctx.selected_objects: o.select_set(False)
cyl.select_set(True); ctx.view_layer.objects.active = cyl
assert bpy.ops.mayaskin.unbind_skin() == {'FINISHED'}
assert cyl.parent is None and not cyl.modifiers and not len(cyl.vertex_groups)
for o in (cyl, arm, e):
    bpy.data.objects.remove(o)
for a in [a for a in bpy.data.armatures if not a.users]:
    bpy.data.armatures.remove(a)


# ---------------------------------------------------------------- Constrain (maintain offset = no jump, follows the driver)
from mathutils import Matrix as _M, Euler as _E


def _ew(o, sub=""):
    dg = bpy.context.evaluated_depsgraph_get()
    e = o.evaluated_get(dg)
    return (e.matrix_world @ e.pose.bones[sub].matrix) if sub else e.matrix_world.copy()


def _same(a, b, tol=1e-4):
    return all(abs(a[i][j] - b[i][j]) < tol for i in range(4) for j in range(4))


def _mk(name, loc, rot=(0, 0, 0), scale=(1, 1, 1)):
    o = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(o)
    o.location, o.rotation_euler, o.scale = loc, rot, scale
    return o


bpy.context.view_layer.update()
for kind in ('PARENT', 'POINT', 'ORIENT', 'SCALE'):
    drv = _mk("drv_" + kind, (3, -2, 1), (0.3, 0.5, -0.7), (2, 2, 2) if kind == 'SCALE' else (1, 1, 1))
    owned = _mk("own_" + kind, (-1, 4, 2), (0.2, -0.4, 0.9), (1, 1.5, 1))
    bpy.context.view_layer.update()
    w0, d0 = _ew(owned), _ew(drv)
    cs = rg.add_constraint(owned, "", kind, [(drv, "")], maintain=True)
    bpy.context.view_layer.update()
    assert _same(_ew(owned), w0), (kind, "jumped", _ew(owned), w0)
    # move the driver: driven follows with a constant offset
    drv.location = (5, 1, 4)
    drv.rotation_euler = (0.9, -0.2, 0.4)
    drv.scale = (3, 3, 3) if kind == 'SCALE' else (1, 1, 1)
    bpy.context.view_layer.update()
    w1 = _ew(owned)
    assert not _same(w1, w0), (kind, "did not follow")
    d1 = _ew(drv)
    if kind == 'PARENT':
        assert _same(w1, d1 @ d0.inverted() @ w0), "parent offset"
    elif kind == 'POINT':
        assert (w1.translation - (w0.translation + d1.translation - d0.translation)).length < 1e-4
    elif kind == 'SCALE':
        assert (w1.to_scale() - w0.to_scale() * 1.5).length < 1e-4, w1.to_scale()
    elif kind == 'ORIENT':
        assert _same(_M.LocRotScale(None, w1.to_quaternion(), None),
                     _M.LocRotScale(None, d1.to_quaternion() @ d0.to_quaternion().inverted() @ w0.to_quaternion(), None)), "orient offset"
        assert (w1.translation - w0.translation).length < 1e-4
    # without maintain: snaps to the driver
    for c in cs:
        owned.constraints.remove(c)
    rg.add_constraint(owned, "", kind, [(drv, "")], maintain=False)
    bpy.context.view_layer.update()
    w2, d2 = _ew(owned), _ew(drv)
    if kind == 'POINT':
        assert (w2.translation - d2.translation).length < 1e-4, "point snap"
    elif kind == 'PARENT':
        assert (w2.translation - d2.translation).length < 1e-4, "parent snap"

# parent with a parented driven + axis subset still does not jump
par = _mk("par", (1, 2, 3), (0.1, 0.2, 0.3))
drv = _mk("drv2", (3, -2, 1), (0.3, 0.5, -0.7))
ch = _mk("ch", (0.5, 0.5, 0.5), (0.2, 0.1, 0.0))
ch.parent = par
bpy.context.view_layer.update()
w0 = _ew(ch)
for ax in ((True, True, True), (True, False, True), (False, True, True)):
    for c in list(ch.constraints):
        ch.constraints.remove(c)
    rg.add_constraint(ch, "", 'PARENT', [(drv, "")], maintain=True, axes=ax)
    bpy.context.view_layer.update()
    assert _same(_ew(ch), w0), ("parent jumped", ax)

# bones driven: Parent/Point/Orient maintain offset on a pose bone (target object)
barm = rg.build_chain(ctx, [(0, 0, 0), (0, 0, 2), (0, 0, 4)])
barm.matrix_world = _M.Translation((2, 1, 0)) @ _E((0, 0, 0.5)).to_matrix().to_4x4()
bdrv = _mk("bdrv", (4, 4, 4), (0.2, 0.3, 0.4))
bpy.context.view_layer.update()
for kind in ('PARENT', 'POINT', 'ORIENT'):
    pb = barm.pose.bones["joint1"]  # root bone: connected children ignore location constraints
    w0 = _ew(barm, "joint1")
    cs = rg.add_constraint(barm, "joint1", kind, [(bdrv, "")], maintain=True)
    bpy.context.view_layer.update()
    assert _same(_ew(barm, "joint1"), w0, 1e-3), (kind, "bone jumped")
    bdrv.location = (4, 4, 7) if kind == 'POINT' else (6, 1, 4)
    bdrv.rotation_euler = (0.9, 0.1, 0.2) if kind == 'ORIENT' else (0.2, 0.3, 0.4)
    bpy.context.view_layer.update()
    assert not _same(_ew(barm, "joint1"), w0, 1e-3), (kind, "bone did not follow")
    for c in cs:
        pb.constraints.remove(c)
    bdrv.location, bdrv.rotation_euler = (4, 4, 4), (0.2, 0.3, 0.4)
    bpy.context.view_layer.update()

# Aim / Geometry / operator selection / pole vector / removal
tgt = _mk("aimT", (5, 0, 0))
own = _mk("aimO", (0, 0, 0))
for o in ctx.selected_objects: o.select_set(False)
tgt.select_set(True); own.select_set(True); ctx.view_layer.objects.active = own
assert bpy.ops.mayaskin.constrain(kind='AIM', aim_axis='TRACK_X') == {'FINISHED'}
assert [c.type for c in own.constraints] == ['DAMPED_TRACK'] and own.constraints[0].target == tgt
def _fails(fn, **kw):
    try:
        return fn(**kw) == {'CANCELLED'}
    except RuntimeError:  # operator reported an error
        return True


assert _fails(bpy.ops.mayaskin.constrain, kind='GEOMETRY')          # driver is not a mesh
assert bpy.ops.mayaskin.constrain_remove(mode='TARGET') == {'FINISHED'} and not own.constraints
assert bpy.ops.mayaskin.constrain(kind='POINT', maintain_offset=True, use_y=False) == {'FINISHED'}
assert not own.constraints[0].use_y and own.constraints[0].use_offset and own.constraints[0].name.startswith("pointConstraint")
assert bpy.ops.mayaskin.constrain_remove(mode='ALL') == {'FINISHED'} and not own.constraints
own.select_set(False); ctx.view_layer.objects.active = tgt; tgt.select_set(True)
assert _fails(bpy.ops.mayaskin.constrain, kind='POINT')              # nothing else selected: error, no crash

pa = rg.build_chain(ctx, [(0, 0, 0), (0, 0, 2), (0, 1, 4)])
ik = rg.make_ik(pa, "joint1", "joint3")
pole = _mk("poleT", (0, 3, 2))
assert rg.ik_constraint(ik).type == 'IK' and rg.ik_constraint(pa, "joint3").target == ik   # via ikHandle empty or bone
for o in ctx.selected_objects: o.select_set(False)
pole.select_set(True); ik.select_set(True); ctx.view_layer.objects.active = ik
assert bpy.ops.mayaskin.constrain(kind='POLE', pole_angle=1.0) == {'FINISHED'}
c = pa.pose.bones["joint3"].constraints[0]
assert c.pole_target == pole and abs(c.pole_angle - 1.0) < 1e-6

# ---- Deform menu
import math
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
def _sel(*objs):
    for o in ctx.selected_objects: o.select_set(False)
    for o in objs: o.select_set(True)
    ctx.view_layer.objects.active = objs[-1]
def _cyl(loc=(0, 0, 0)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, depth=4, location=loc)
    o = ctx.object
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.subdivide(number_cuts=8)
    bpy.ops.object.mode_set(mode='OBJECT')
    return o
def _zrange(o):
    zs = [v.co.z for v in o.evaluated_get(ctx.evaluated_depsgraph_get()).data.vertices]
    return min(zs), max(zs)
def _bb(o):
    me = o.evaluated_get(ctx.evaluated_depsgraph_get()).data
    return [max(v.co[i] for v in me.vertices) - min(v.co[i] for v in me.vertices) for i in range(3)]

cy = _cyl(); _sel(cy)
d0 = _bb(cy)
assert bpy.ops.mayaskin.deformer(kind='LATTICE') == {'FINISHED'}
lat = bpy.data.objects["ffd1Lattice"]
assert (lat.data.points_u, lat.data.points_v, lat.data.points_w) == (2, 2, 5) and cy.modifiers["ffd1"].object == lat
assert all(abs(a - b) < 1e-3 for a, b in zip(_bb(cy), d0)), "lattice must not deform at creation"
pw = [lat.matrix_world @ lat.data.points[i].co_deform for i in range(len(lat.data.points))]
assert all(abs((max(p[i] for p in pw) - min(p[i] for p in pw)) - d0[i]) < 1e-3 for i in range(3))
cy.modifiers.clear()
assert bpy.ops.mayaskin.deformer(kind='BEND', angle=math.radians(60), axis='Z') == {'FINISHED'}
m = cy.modifiers["bend1"]
assert m.type == 'SIMPLE_DEFORM' and m.deform_method == 'BEND' and m.origin == bpy.data.objects["bend1Handle"]
assert abs(m.angle - math.radians(60)) < 1e-5 and _bb(cy)[1] > d0[1] + 0.1, _bb(cy)  # visibly bent (y extent grows)
for k, meth in (('FLARE', 'TAPER'), ('SQUASH', 'STRETCH'), ('TWIST', 'TWIST')):
    assert bpy.ops.mayaskin.deformer(kind=k) == {'FINISHED'}
    assert cy.modifiers[k.lower() + "1"].deform_method == meth and k.lower() + "1Handle" in bpy.data.objects
for k in ('SINE', 'WAVE'):
    assert bpy.ops.mayaskin.deformer(kind=k) == {'FINISHED'}
    assert cy.modifiers[k.lower() + "1"].type == 'WAVE' and cy.modifiers[k.lower() + "1"].start_position_object.name == k.lower() + "1Handle"
assert bpy.ops.mayaskin.deformer(kind='BEND') == {'FINISHED'} and "bend2" in cy.modifiers and "bend2Handle" in bpy.data.objects
cy.modifiers.clear()
# cluster on the top vertices
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='DESELECT'); bpy.ops.object.mode_set(mode='OBJECT')
top = [v.index for v in cy.data.vertices if v.co.z > 1.9]
for v in cy.data.vertices: v.select = v.index in top
assert bpy.ops.mayaskin.deformer(kind='CLUSTER') == {'FINISHED'}
ch = bpy.data.objects["cluster1Handle"]
assert cy.modifiers["cluster1"].type == 'HOOK' and cy.modifiers["cluster1"].vertex_group == "cluster1" and abs(ch.location.z - 2) < 1e-4
z0 = _zrange(cy)
ch.location.z += 1.0
assert abs(_zrange(cy)[1] - (z0[1] + 1)) < 1e-3 and abs(_zrange(cy)[0] - z0[0]) < 1e-3, "cluster moves only its vertices"
assert rg.paint_deformer_weights(ctx, cy).name == "cluster1" and cy.mode == 'WEIGHT_PAINT'
bpy.ops.object.mode_set(mode='OBJECT')
assert {cy.vertex_groups[i].name for i in range(len(cy.vertex_groups))} == {"cluster1"}
cy.modifiers.clear()
# lattice weights: group created with all 1.0
bpy.ops.mayaskin.deformer(kind='LATTICE'); rg.paint_deformer_weights(ctx, cy); bpy.ops.object.mode_set(mode='OBJECT')
assert cy.modifiers["ffd2"].vertex_group == "ffd2" and "ffd2" in cy.vertex_groups
cy.modifiers.clear()
# blend shape: targets then base last
base = _cyl((5, 0, 0)); t1 = _cyl((10, 0, 0)); t2 = _cyl((15, 0, 0))
t1.name, t2.name = "smile", "frown"
for v in t1.data.vertices: v.co.z *= 2
_sel(t1, t2, base)
assert bpy.ops.mayaskin.deformer(kind='BLENDSHAPE') == {'FINISHED'}
kb = base.data.shape_keys.key_blocks
assert [k.name for k in kb] == ["Basis", "smile", "frown"] and kb["smile"].value == 0
assert abs(kb["smile"].data[0].co.z - t1.data.vertices[0].co.z) < 1e-6
kb["smile"].value = 0.5
assert abs(_zrange(base)[1] - 3.0) < 1e-3
assert bpy.ops.mayaskin.shape_op(op='ADD') == {'FINISHED'} and len(kb) == 4
assert bpy.ops.mayaskin.shape_op(op='EDIT', index=1) == {'FINISHED'} and base.show_only_shape_key and base.active_shape_key_index == 1
assert bpy.ops.mayaskin.shape_op(op='EDIT', index=1) == {'FINISHED'} and not base.show_only_shape_key
assert bpy.ops.mayaskin.shape_op(op='DELETE', index=3) == {'FINISHED'} and len(kb) == 3
assert hasattr(bpy.types, "MAYASKIN_PT_shape_editor")
# delta mush, wrap, shrinkwrap, texture
cy2 = _cyl((0, 20, 0)); _sel(cy2)
for k in ('DELTAMUSH', 'TEXTURE'): assert bpy.ops.mayaskin.deformer(kind=k) == {'FINISHED'}
assert cy2.modifiers["deltaMush1"].type == 'CORRECTIVE_SMOOTH' and cy2.modifiers["textureDeformer1"].texture is not None
bpy.ops.mesh.primitive_uv_sphere_add(radius=3, location=(0, 20, 0)); sp = ctx.object
_sel(cy2, sp)
assert bpy.ops.mayaskin.deformer(kind='SHRINKWRAP') == {'FINISHED'} and cy2.modifiers["shrinkWrap1"].target == sp
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 40, 0)); wr = ctx.object
sp2 = bpy.data.objects.new("wrapper", sp.data.copy()); sp2.location = (0, 40, 0); ctx.collection.objects.link(sp2)
_sel(wr, sp2)
assert bpy.ops.mayaskin.deformer(kind='WRAP') == {'FINISHED'} and wr.modifiers["wrap1"].target == sp2 and wr.modifiers["wrap1"].is_bound
_sel(wr)
assert _fails(bpy.ops.mayaskin.deformer, kind='BLENDSHAPE')
# ---- Set Driven Key
import math
wm = ctx.window_manager
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
sa = bpy.data.objects.new("sdkA", None); sb = bpy.data.objects.new("sdkB", None)
for o in (sa, sb): ctx.collection.objects.link(o)
sa["amount"] = 0.0
assert ("location:1", "Translate Y") in rg.sdk_channels(sa) and ('["amount"]:-1', "amount") in rg.sdk_channels(sa)
sb.rotation_euler.z = 0.0
assert rg.sdk_key("sdkA", "location:1", ["sdkB"], ["rotation:2"]) == 1          # A.y=0 -> B.rz=0
sa.location.y = 1.0; ctx.view_layer.update()
sb.rotation_euler.z = math.radians(90)
assert rg.sdk_key("sdkA", "location:1", ["sdkB"], ["rotation:2"]) == 1          # A.y=1 -> B.rz=90
fc = sb.animation_data.drivers.find("rotation_euler", index=2)
d = fc.driver
assert len(fc.keyframe_points) == 2 and not fc.modifiers and d.type == 'SCRIPTED' and d.expression == "var"
assert d.variables[0].type == 'TRANSFORMS' and d.variables[0].targets[0].transform_type == 'LOC_Y'
assert fc.mute  # muted after Key so the next driven pose is not overwritten
sa.location.y = 1.0; ctx.view_layer.update(); sb.rotation_euler.z = 0.3; ctx.view_layer.update()
assert abs(sb.rotation_euler.z - 0.3) < 1e-6  # edit sticks while muted
rg.sdk_live(["sdkB"], ["rotation:2"], True); sb.rotation_euler.z = math.radians(90)
sa.location.y = 0.5; ctx.view_layer.update()
ev = sb.evaluated_get(ctx.evaluated_depsgraph_get()).rotation_euler.z
assert abs(ev - math.radians(45)) < 1e-3, math.degrees(ev)
sa.location.y = 0.0; ctx.view_layer.update()
assert abs(sb.evaluated_get(ctx.evaluated_depsgraph_get()).rotation_euler.z) < 1e-3
# custom-prop driver, UI operator path, delete
sa.location.y = 0.0; ctx.view_layer.update()
sa["amount"] = 2.0; sb.location.x = 5.0
assert rg.sdk_key("sdkA", '["amount"]:-1', ["sdkB"], ["location:0"]) == 1
v = sb.animation_data.drivers.find("location", index=0).driver.variables[0]
assert v.type == 'SINGLE_PROP' and v.targets[0].data_path == '["amount"]'
for o in ctx.selected_objects: o.select_set(False)
ctx.view_layer.objects.active = sa
assert bpy.ops.mayaskin.sdk(op='LOAD_DRIVER') == {'FINISHED'} and wm.mayaskin_sdk_driver == "sdkA"
sb.select_set(True)
assert bpy.ops.mayaskin.sdk(op='LOAD_DRIVEN') == {'FINISHED'} and "sdkB" in wm.mayaskin_sdk_driven
assert bpy.ops.mayaskin.sdk(op='PICK_DRIVER', key="location:1") == {'FINISHED'}
assert bpy.ops.mayaskin.sdk(op='PICK_DRIVEN', key="scale:0") == {'FINISHED'}
assert bpy.ops.mayaskin.sdk(op='KEY') == {'FINISHED'} and sb.animation_data.drivers.find("scale", index=0)
assert bpy.ops.mayaskin.sdk(op='DELETE') == {'FINISHED'} and not sb.animation_data.drivers.find("scale", index=0)
assert hasattr(bpy.types, "MAYASKIN_PT_sdk")
# pose bone driven by a bone channel
bar = rg.build_chain(ctx, [(10, 0, 0), (10, 0, 2), (10, 0, 4)])
bpy.ops.object.mode_set(mode='POSE')
pbs = bar.pose.bones; pbs["joint1"].location.y = 0.0
bar.pose.bones["joint2"].rotation_mode = 'XYZ'
assert rg.sdk_key("%s|joint1" % bar.name, "location:1", ["%s|joint2" % bar.name], ["rotation:0"]) == 1
pbs["joint1"].location.y = 1.0; ctx.view_layer.update(); pbs["joint2"].rotation_euler.x = 1.0
assert rg.sdk_key("%s|joint1" % bar.name, "location:1", ["%s|joint2" % bar.name], ["rotation:0"]) == 1
dp = 'pose.bones["joint2"].rotation_euler'
fcb = bar.animation_data.drivers.find(dp, index=0)
assert len(fcb.keyframe_points) == 2 and fcb.driver.variables[0].targets[0].bone_target == "joint1"
bpy.ops.object.mode_set(mode='OBJECT')

# ---- skin weight tools: mirror / copy / prune / normalize / hammer / unused / component editor
import math
for o in list(ctx.scene.objects):
    o.select_set(False)
sarm = rg.build_chain(ctx, [(-1, 0, 0), (-1, 0, 4)]); sarm.name = "skA"
ctx.view_layer.objects.active = sarm
bpy.ops.object.mode_set(mode='EDIT')
sarm.data.edit_bones["joint1"].name = "arm_L"
rg.mirror_joints(sarm, "_L", "_R", 0, names=["arm_L"])
sarm.data.edit_bones.new("root").head = (0, 0, 0); sarm.data.edit_bones["root"].tail = (0, 0, 1)
bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.mesh.primitive_cylinder_add(vertices=12, depth=4, location=(0, 0, 2), end_fill_type='NOTHING', radius=2)
sc = ctx.object; sc.name = "skinCyl"
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.subdivide(number_cuts=5); bpy.ops.object.mode_set(mode='OBJECT')
for n in ("arm_L", "arm_R", "root"):
    sc.vertex_groups.new(name=n)
for v in sc.data.vertices:  # left (x>0 side): L=0.6 root=0.4; centre verts untouched by mirror
    if v.co.x > 1e-3:
        sc.vertex_groups["arm_L"].add([v.index], 0.6, 'REPLACE'); sc.vertex_groups["root"].add([v.index], 0.4, 'REPLACE')
    else:
        sc.vertex_groups["root"].add([v.index], 1.0, 'REPLACE')
sm = sc.modifiers.new("Armature", 'ARMATURE'); sm.object = sarm
ctx.view_layer.objects.active = sc; sc.select_set(True)
assert bpy.ops.mayaskin.mirror_skin_weights(axis='YZ', direction='POS_NEG') == {'FINISHED'}
nm = 0
for v in sc.data.vertices:
    if v.co.x < -1e-3:
        w = {sc.vertex_groups[g.group].name: g.weight for g in v.groups}
        assert abs(w.get("arm_R", 0) - 0.6) < 1e-4 and abs(w.get("root", 0) - 0.4) < 1e-4 and w.get("arm_L", 0) < 1e-6, w
        nm += 1
assert nm >= 20, nm
# copy onto a duplicate
dup = sc.copy(); dup.data = sc.data.copy(); dup.name = "dupCyl"; ctx.collection.objects.link(dup)
for g in list(dup.vertex_groups): dup.vertex_groups.remove(g)
for md in list(dup.modifiers): dup.modifiers.remove(md)
dup.location.x = 0  # closest point is world space: coincident copy
for o in ctx.scene.objects: o.select_set(False)
sc.select_set(True); dup.select_set(True); ctx.view_layer.objects.active = dup
assert bpy.ops.mayaskin.copy_skin_weights() == {'FINISHED'}
assert any(m.type == 'ARMATURE' and m.object is sarm for m in dup.modifiers) and not any(m.type == 'DATA_TRANSFER' for m in dup.modifiers)
for v0, v1 in zip(sc.data.vertices, dup.data.vertices):
    a = {sc.vertex_groups[g.group].name: g.weight for g in v0.groups}
    b = {dup.vertex_groups[g.group].name: g.weight for g in v1.groups}
    assert all(abs(a.get(k, 0) - b.get(k, 0)) < 1e-4 for k in set(a) | set(b)), (a, b)
# prune / normalize / hammer / unused
for o in ctx.scene.objects: o.select_set(False)
sc.select_set(True); ctx.view_layer.objects.active = sc
sc.vertex_groups["arm_L"].add([0], 0.005, 'REPLACE'); sc.vertex_groups["root"].add([0], 0.5, 'REPLACE')
for g in sc.data.vertices[0].groups: pass
rg.prune_weights(sc, 0.01)
w0 = {sc.vertex_groups[g.group].name: g.weight for g in sc.data.vertices[0].groups}
assert "arm_L" not in w0 or w0["arm_L"] == 0
assert abs(sum(w0.values()) - 1.0) < 1e-4, w0
sc.vertex_groups["root"].add([1], 0.2, 'REPLACE'); sc.vertex_groups["arm_R"].add([1], 0.2, 'REPLACE')
assert bpy.ops.mayaskin.normalize_weights() == {'FINISHED'}
w1 = {g.group: g.weight for g in sc.data.vertices[1].groups}
assert abs(sum(w1.values()) - 1.0) < 1e-4
# hammer: vertex 3 gets neighbour average (neighbours all root=1 -> root 1)
me = sc.data
nbr = {e.vertices[1] for e in me.edges if e.vertices[0] == 3} | {e.vertices[0] for e in me.edges if e.vertices[1] == 3}
sc.vertex_groups["arm_R"].add([3], 1.0, 'REPLACE'); sc.vertex_groups["root"].remove([3])
for v in me.vertices: v.select = (v.index == 3)
rg.hammer_weights(sc)
exp = {}
for n in nbr:
    for g in me.vertices[n].groups: exp[g.group] = exp.get(g.group, 0) + g.weight / len(nbr)
got = {g.group: g.weight for g in me.vertices[3].groups}
tot = sum(exp.values()); assert abs(sum(got.values()) - 1) < 1e-4
assert all(abs(got.get(k, 0) - exp[k] / tot) < 0.05 for k in exp), (got, exp)
sc.vertex_groups.new(name="junk")
sc.vertex_groups.new(name="skin_only_nonbone"); sc.vertex_groups["skin_only_nonbone"].add([0], 1.0, 'REPLACE')
removed = rg.remove_unused_influences(sc)
assert "junk" in removed and "skin_only_nonbone" in removed and "root" not in removed, removed
# component editor: 3 selected verts
wm_ = bpy.context.window_manager
bpy.ops.object.mode_set(mode='EDIT')
import bmesh
bm = bmesh.from_edit_mesh(sc.data)
for v in bm.verts: v.select = False
bm.verts.ensure_lookup_table()
pick = [i for i, v in enumerate(bm.verts) if v.co.x > 1e-3][:3]
for i in pick: bm.verts[i].select = True
bm.select_flush_mode(); bmesh.update_edit_mesh(sc.data)
t = rg.ce_build(sc)
assert t["mode"] == 'SKIN' and len(t["rows"]) == 3 and set(t["cols"]) >= {"arm_L", "root"}, t
ci = t["cols"].index("arm_L")
wm_.mayaskin_ce_norm = True
wm_.mayaskin_ce0[ci] = 0.9
t = rg.ce_build(sc)
r0 = [t["vals"][k] for k in range(len(t["cols"]))]
assert abs(r0[ci] - 0.9) < 1e-4 and abs(sum(r0) - 1.0) < 1e-4, r0
bpy.ops.object.mode_set(mode='OBJECT')
# polygons table on an unbound mesh
bpy.ops.mesh.primitive_cube_add(location=(30, 0, 0)); cu = ctx.object
bpy.ops.object.mode_set(mode='EDIT')
t = rg.ce_build(cu); assert t["mode"] == 'POS' and len(t["rows"]) == 8
wm_.mayaskin_ce0[0] = 7.0
assert abs(bmesh.from_edit_mesh(cu.data).verts[t["rows"][0]].co.x - 7.0) < 1e-5
bpy.ops.object.mode_set(mode='OBJECT')
