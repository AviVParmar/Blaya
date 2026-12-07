import os, shutil, bpy
from maya_skin import project

import tempfile
SP = os.path.join(tempfile.gettempdir(), "mayaskin_prj_test")
shutil.rmtree(SP, ignore_errors=True); os.makedirs(SP)
os.environ["MAYASKIN_PROJECT_CONFIG"] = os.path.join(SP, "cfg.json")

assert project.current() == "" and project.recent() == []          # missing config is fine
open(os.environ["MAYASKIN_PROJECT_CONFIG"], "w").write("{corrupt")
assert project.current() == ""                                      # corrupt config is fine

prj = os.path.join(SP, "myproj")
os.makedirs(prj)
assert not project.is_project(prj)
assert bpy.ops.mayaskin.project_set(directory=prj, create_default=False) == {'CANCELLED'}
assert bpy.ops.mayaskin.project_set(directory=prj, create_default=True) == {'FINISHED'}
for k in project.FOLDERS:
    assert os.path.isdir(os.path.join(prj, k)), k
assert project.is_project(prj) and project.current() == os.path.abspath(prj)
assert project.rule_dir("scenes") == os.path.join(os.path.abspath(prj), "scenes")
assert bpy.context.scene.render.filepath == os.path.join(os.path.abspath(prj), "images") + os.sep

# rules edit round trip
r = project.rules(); r["movies"] = "mov"; project.write_rules(prj, r)
assert project.rule_dir("movies").endswith("mov")

# recent cap + order + persistence
for i in range(12):
    d = os.path.join(SP, f"p{i}"); project.create_workspace(d); project.set_project(d)
rec = project.recent()
assert len(rec) == project.MAX_RECENT and rec[0].endswith("p11") and prj not in rec, rec
assert project.current().endswith("p11")
shutil.rmtree(SP)

# ---------------------------------------------------------------- Import / Export dispatch, references
from mathutils import Matrix
SP2 = SP + "_io"
shutil.rmtree(SP2, ignore_errors=True); os.makedirs(SP2)
for ext in (".fbx", ".obj", ".abc", ".usd", ".stl", ".ply", ".glb", ".gltf"):
    assert ext in project.IMPORTERS and ext in project.EXPORTERS, ext
for bad in ("x.xyz", "noext"):
    for fn in (project.import_file, project.export_file):
        try:
            fn(os.path.join(SP2, bad)); assert False, bad
        except ValueError:
            pass
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
bpy.ops.mesh.primitive_cube_add(location=(1, 2, 3)); cube = bpy.context.object
bpy.ops.mesh.primitive_uv_sphere_add(location=(-4, 0, 0)); sph = bpy.context.object
cube.select_set(True); sph.select_set(False)
for ext in (".obj", ".stl", ".fbx"):                       # export selection then import: one object comes back
    p = os.path.join(SP2, "sel" + ext)
    assert project.export_file(p, selection=True) == {'FINISHED'} and os.path.getsize(p) > 0, ext
    n0 = len(bpy.data.objects)
    assert project.import_file(p) == {'FINISHED'} and len(bpy.data.objects) == n0 + 1, ext
p = os.path.join(SP2, "all.obj"); project.export_file(p, selection=False)
assert "UVSphere" in open(p).read() or "Sphere" in open(p).read()
# operator picks the format from the extension, falls back to the Format dropdown
assert bpy.ops.mayaskin.export_selection(filepath=os.path.join(SP2, "viaop"), format=".obj") == {'FINISHED'} and os.path.isfile(os.path.join(SP2, "viaop.obj"))
assert bpy.ops.mayaskin.import_file(filepath=os.path.join(SP2, "sel.obj")) == {'FINISHED'}

# .blend export (selection / all) -> Create Reference -> Reference Editor actions
blend = os.path.join(SP2, "chair.blend")
for o in bpy.context.selected_objects: o.select_set(False)
cube.select_set(True)
bpy.data.collections.new("keep")                           # unrelated collection must not leak into the file
assert project.export_file(blend, selection=True) == {'FINISHED'} and os.path.isfile(blend)
assert not [c for c in bpy.data.collections if c.name == "chair"]   # temp collection is gone
assert not bpy.data.libraries
assert bpy.ops.mayaskin.create_reference(filepath=blend) == {'FINISHED'}
lib = bpy.data.libraries[0]
inst = project.instances_of(lib)
assert len(inst) == 1 and inst[0].name.startswith("chairRN") and inst[0].instance_type == 'COLLECTION'
inst[0].location = (10, 0, 0)
assert bpy.ops.mayaskin.reference_op(name=lib.name, action='RELOAD') == {'FINISHED'}
n0 = len(bpy.data.objects)
assert bpy.ops.mayaskin.reference_op(name=lib.name, action='IMPORT') == {'FINISHED'}   # local copies, reference gone
assert not bpy.data.libraries and not [o for o in bpy.data.objects if o.instance_type == 'COLLECTION']
loc = [o for o in bpy.data.objects if o.type == 'MESH' and abs(o.matrix_world.translation.x - 11) < 1e-4]
assert loc and all(not o.library for o in loc), [o.matrix_world.translation for o in bpy.data.objects]
bpy.ops.mayaskin.create_reference(filepath=blend)
lib = bpy.data.libraries[0]
assert bpy.ops.mayaskin.reference_op(name=lib.name, action='REMOVE') == {'FINISHED'}
assert not bpy.data.libraries and not [o for o in bpy.data.objects if o.instance_type == 'COLLECTION']
# replace: point the reference at another file
blend2 = os.path.join(SP2, "table.blend")
project.export_file(blend2, selection=False)
project.create_reference(blend)
lib = bpy.data.libraries[0]
assert bpy.ops.mayaskin.reference_op(name=lib.name, action='REPLACE', filepath=blend2) == {'FINISHED'}
assert bpy.data.libraries[0].filepath == blend2
shutil.rmtree(SP2)
