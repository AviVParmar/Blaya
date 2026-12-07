import bpy
import os, tempfile
SP = os.path.join(tempfile.gettempdir(), "")
sc = bpy.context.scene
objs = [bpy.data.objects.new("ssA", None), bpy.data.objects.new("ssB", None), bpy.data.objects.new("ssC", None)]
for o in objs:
    sc.collection.objects.link(o)
bpy.context.view_layer.update()
def sel():
    return {o.name for o in bpy.context.selected_objects}
for o in bpy.context.selected_objects:
    o.select_set(False)
for o in objs[:2]:
    o.select_set(True)
bpy.ops.mayaskin.selset_create(name="grp")
assert [s.name for s in sc.mayaskin_selsets] == ["grp"]
for o in objs:
    o.select_set(False)
objs[2].select_set(True)
bpy.ops.mayaskin.selset_select(name="grp")  # replaces selection
assert sel() == {"ssA", "ssB"}
bpy.ops.mayaskin.selset_select(name="grp", add=True)
# save / load round trip, checked in a separate headless Blender (reloading in-process would disturb later tests)
import subprocess, sys
f = SP + "ol_selsets.blend"
bpy.ops.wm.save_as_mainfile(filepath=f, copy=True)
code = ("import bpy,sys; sys.path.insert(0, %r); import maya_skin.selsets as m; m.register(); sc=bpy.context.scene; "
        "assert len(sc.mayaskin_selsets['grp'].objects)==2; bpy.ops.mayaskin.selset_select(name='grp'); "
        "assert {o.name for o in bpy.context.selected_objects}=={'ssA','ssB'}; print('SELSET_RELOAD_OK')") % str(__import__("pathlib").Path(m_dir := __import__("maya_skin").__path__[0]).parent)
out = subprocess.run([bpy.app.binary_path, "-b", "--factory-startup", f, "--python-expr", code], capture_output=True, text=True).stdout
assert "SELSET_RELOAD_OK" in out, out[-500:]
sc = bpy.context.scene
# deleted member is skipped, rename is followed
bpy.data.objects.remove(bpy.data.objects["ssA"])
bpy.data.objects["ssB"].name = "ssB2"
bpy.ops.mayaskin.selset_select(name="grp")
assert sel() == {"ssB2"}
bpy.ops.mayaskin.selset_delete(name="grp")
assert len(sc.mayaskin_selsets) == 0
for n in ("ssB2", "ssC"):
    bpy.data.objects.remove(bpy.data.objects[n])
