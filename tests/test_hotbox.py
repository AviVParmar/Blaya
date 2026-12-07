import bpy
from maya_skin import hotbox
assert hasattr(bpy.ops.mayaskin, 'hotbox')
L = hotbox.build_layout(500, 400, 1.0)
assert len(L) > 20, len(L)
for r in L:
    it = r[4]
    if 'menu' in it:
        assert hasattr(bpy.types, it['menu']), it['menu']

# Test that the hotbox controls menu exists
assert hasattr(bpy.types, 'MAYASKIN_MT_hotbox_controls')
_c = [r for r in L if r[4].get('center')][0]
assert abs((_c[1] + _c[3]) / 2 - 400) < 1e-6
_y = lambda lab: [r for r in L if r[4]['label'] == lab][0][1]
assert _y('File') > _c[1] > _y('Mesh'), (_y('File'), _y('Mesh'))
_rc = [r for r in L if r[4]['label'] == 'Recent Commands']
assert len(_rc) == 1 and abs(_rc[0][2] - 410) < 1e-6
_n = len(L)
bpy.ops.mayaskin.hotbox_toggle_row(name='Modeling')
assert len(hotbox.build_layout(500, 400, 1.0)) < _n
bpy.ops.mayaskin.hotbox_toggle_row(name='')
assert len(hotbox.build_layout(500, 400, 1.0)) == _n

# Maya rows: common menus, panel menus (View/Shading/Lighting/Show/Renderer/Panels), center, menu sets, Help last
_lab = [r[4]['label'] for r in L]
assert all(n in _lab for n in ('Shading', 'Lighting', 'Show', 'Renderer', 'Panels', 'Recent Commands', 'Hotbox Controls'))
assert _y('Help') < _y('Mesh') < _c[1] < _y('Shading') < _y('File')
bpy.ops.mayaskin.hotbox_toggle_row(name='Panel Menus')
assert 'Shading' not in [r[4]['label'] for r in hotbox.build_layout(500, 400, 1.0)]
bpy.ops.mayaskin.hotbox_toggle_row(name='Recent Commands')
assert 'Recent Commands' not in [r[4]['label'] for r in hotbox.build_layout(500, 400, 1.0)]
bpy.ops.mayaskin.hotbox_toggle_row(name='')
bpy.ops.mayaskin.hotbox_style(style='center')
assert [r[4]['label'] for r in hotbox.build_layout(500, 400, 1.0) if not r[4].get('blank')] == ['Hotbox']
bpy.ops.mayaskin.hotbox_style(style='zones')
assert 'File' not in [r[4]['label'] for r in hotbox.build_layout(500, 400, 1.0)]
bpy.ops.mayaskin.hotbox_style(style='rows')
assert len(hotbox.build_layout(500, 400, 1.0)) == _n
assert hasattr(bpy.ops.screen, 'repeat_history')  # Recent Commands = Blender's operator history list
