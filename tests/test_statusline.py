import bpy
from maya_skin import statusline

wm = bpy.context.window_manager
assert hasattr(bpy.types.WindowManager, "mayaskin_input_mode")
assert statusline._header_draw is not None and bpy.types.VIEW3D_HT_header.draw.__name__ in ('_header_draw',)  # panelmenus wraps it when loaded
from maya_skin import panelmenus
assert panelmenus._orig_header is statusline._header_draw or bpy.types.VIEW3D_HT_header.draw is statusline._header_draw
ts = bpy.context.scene.tool_settings
for _i, _f, _t in statusline._SNAPS:
    ts.snap_elements = {_f}
    assert _f in ts.snap_elements

bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete()
objs = []
for n in ("Ball_a", "Ball_b", "Box"):
    bpy.ops.mesh.primitive_cube_add()
    bpy.context.object.name = n
    objs.append(bpy.context.object)
a, b, box = objs

def sel(*os):
    bpy.ops.object.select_all(action='DESELECT')
    for o in os:
        o.select_set(True)
    bpy.context.view_layer.objects.active = os[0]

def run(mode, text):
    wm.mayaskin_input_mode, wm.mayaskin_input_text = mode, text
    return bpy.ops.mayaskin.input_box()

sel(box); run('ABSOLUTE', "1 2 3"); assert tuple(box.location) == (1, 2, 3)
run('RELATIVE', "1 1 1"); assert tuple(box.location) == (2, 3, 4)
sel(a, b); run('RENAME', "Thing")
assert {a.name, b.name} == {"Thing1", "Thing2"}, (a.name, b.name)
run('SELECT', "Thing?")
assert a.select_get() and b.select_get() and not box.select_get()
run('SELECT', "Box"); assert box.select_get() and not a.select_get()
try:
    run('ABSOLUTE', "x"); assert False
except RuntimeError:
    pass
print("statusline test ok")

for _t, _ic in statusline._MASKS:
    assert "show_object_select_" + _t in bpy.types.SpaceView3D.bl_rna.properties, _t
