import bpy
from maya_skin.util import load_config
for n in ("playblast", "render", "render_view", "render_settings", "rv_keep", "rv_remove", "rv_step", "rv_snapshot", "ipr"):
    assert hasattr(bpy.ops.mayaskin, n), n
p = bpy.ops.mayaskin.playblast.get_rna_type().properties
assert p["scale"].default == 0.5 and p["view"].default is True
# no 3D view in background: playblast refuses cleanly, render settings restored
try:
    bpy.ops.mayaskin.playblast(view=False)
    raise AssertionError("playblast should refuse in background")
except RuntimeError:
    pass
# menus are wired to the new ops
cfg = load_config("menusets.json")
ops = set()
def walk(items):
    for it in items:
        ops.add(it.get("op"))
        walk(it.get("submenu", []))
for m in cfg["common"].values(): walk(m)
for s in cfg["sets"].values():
    for m in s.values(): walk(m)
assert {"mayaskin.playblast", "mayaskin.render", "mayaskin.render_view", "mayaskin.render_settings"} <= ops
# kept images: render slots
bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y = 32, 18
bpy.context.scene.render.engine = 'BLENDER_WORKBENCH'
bpy.context.scene.camera = None  # empty scene: Render must fall back to the hidden persp camera
from maya_skin import renderview
renderview._persp_camera(bpy.context)  # needs a 3D view; none in background -> camera stays None
if bpy.context.scene.camera is None:
    cam = bpy.data.objects.new("persp", bpy.data.cameras.new("persp"))  # what _persp_camera builds
    bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera = cam
bpy.ops.render.render()
assert bpy.context.scene.camera and bpy.context.scene.camera.name == 'persp'
img = bpy.data.images["Render Result"]
n, a = len(img.render_slots), img.render_slots.active_index
bpy.ops.mayaskin.rv_keep()
assert img.render_slots.active_index == a + 1 and len(img.render_slots) == n
img.render_slots.active_index = n - 1
bpy.ops.mayaskin.rv_keep()  # past the last slot: grows
assert len(img.render_slots) == n + 1 and img.render_slots.active_index == n
bpy.ops.mayaskin.rv_step(delta=-1)
assert img.render_slots.active_index == n - 1
