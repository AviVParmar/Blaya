import bpy
t = bpy.context.preferences.themes[0]
hx = lambda c: "#%02x%02x%02x" % tuple(round(v * 255) for v in c[:3])
assert t.view_3d.space.gradients.background_type == 'LINEAR'
assert hx(t.view_3d.space.gradients.high_gradient) == "#8a99a8"
assert hx(t.view_3d.object_active) == "#40ff40"
assert hx(t.user_interface.axis_x) == "#ff3030"
assert hx(t.user_interface.wcol_text.inner) == "#2b2b2b"
assert hx(t.user_interface.wcol_regular.inner_sel) == "#5285a6"
assert hx(t.outliner.space.text) == "#dcdcdc"
assert hx(t.user_interface.gizmo_hi) == "#ffff00"
assert hx(t.user_interface.wcol_state.inner_key) == "#dd2c2c"
assert hx(t.view_3d.vertex_select) == "#ffd000"
print("theme test ok")
