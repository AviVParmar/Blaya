import bpy
assert hasattr(bpy.types, "MAYASKIN_PT_attreditor") and hasattr(bpy.ops.mayaskin, "toggle_attr_editor")
bpy.ops.mesh.primitive_cube_add()
ob = bpy.context.active_object
ob.modifiers.new("Sub", "SUBSURF")
mat = bpy.data.materials.new("m1")
mat.use_nodes = True
ob.data.materials.append(mat)
wm = bpy.context.window_manager
from maya_skin import attreditor
assert [n[0] for n in attreditor._nodes(ob)] == ["TRANSFORM", "SHAPE", "MAT:0", "MOD:0"]
assert attreditor._nodes(None) == [("TRANSFORM", "transform", "", "OBJECT_DATA", 0)]
wm.mayaskin_ae_node = "MAT:0"
assert wm.mayaskin_ae_node == "MAT:0"

# ---- Maya material assignment
for m in list(bpy.data.materials):
    bpy.data.materials.remove(m)
names = []
for k in ("LAMBERT", "LAMBERT", "STANDARD", "BLINN", "BLINN", "PHONG", "SURFACE"):
    names.append(attreditor.new_material(k).name)
assert names == ["lambert2", "lambert3", "standardSurface2", "blinn1", "blinn2", "phong1", "surfaceShader1"], names
assert {n.type for n in bpy.data.materials["lambert2"].node_tree.nodes} == {"BSDF_DIFFUSE", "OUTPUT_MATERIAL"}
assert {n.type for n in bpy.data.materials["surfaceShader1"].node_tree.nodes} == {"EMISSION", "OUTPUT_MATERIAL"}
# object mode: replaces the whole assignment of every selected object
bpy.ops.object.select_all(action="DESELECT")
bpy.ops.mesh.primitive_cube_add()
a = bpy.context.active_object
bpy.ops.mesh.primitive_cube_add()
b = bpy.context.active_object
a.data.materials.append(bpy.data.materials["blinn1"]); a.data.materials.append(bpy.data.materials["blinn2"])
a.select_set(True)
bpy.ops.mayaskin.assign_material(kind="LAMBERT")
assert [s.material.name for s in a.material_slots] == ["lambert4"] == [s.material.name for s in b.material_slots]
bpy.ops.mayaskin.assign_material(kind="EXISTING", name="phong1")
assert [s.material.name for s in b.material_slots] == ["phong1"]
# face mode: only the selected faces get a new slot
bpy.ops.object.select_all(action="DESELECT")
b.select_set(True); bpy.context.view_layer.objects.active = b
bpy.ops.object.mode_set(mode="EDIT")
import bmesh
bm = bmesh.from_edit_mesh(b.data)
bpy.ops.mesh.select_all(action="DESELECT")
bm.faces.ensure_lookup_table()
for f in bm.faces[:2]:
    f.select_set(True)
bm.select_flush(True)
bpy.ops.mayaskin.assign_material(kind="STANDARD")
bpy.ops.object.mode_set(mode="OBJECT")
sn = b.material_slots[1].material.name
idx = [p.material_index for p in b.data.polygons]
assert sn == "standardSurface3" and idx.count(1) == 2 and idx.count(0) == 4, (sn, idx)
# attribute editor opens on the material node
b.active_material_index = 1
r = bpy.ops.mayaskin.material_attributes()
assert wm.mayaskin_ae_node == "MAT:1"
for n in ("MAYASKIN_MT_mat_new", "MAYASKIN_MT_mat_existing"):
    assert hasattr(bpy.types, n)
from maya_skin import marking_menus
labels = [i["label"] for i in marking_menus._cfg["menus"]["rmb"]["object"]["list"]]
assert "Assign New Material" in labels and "Assign Existing Material" in labels and "Material Attributes..." in labels
