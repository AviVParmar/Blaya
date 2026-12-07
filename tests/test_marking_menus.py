import os
import bpy
from maya_skin import marking_menus

# Load the configuration
cfg = marking_menus.load_config('marking_menus.json')

# Test 1: For every trigger name T in the JSON 'triggers', hasattr(bpy.types, 'MAYASKIN_MT_mm_' + T)
for trigger_name in cfg['triggers']:
    assert hasattr(bpy.types, 'MAYASKIN_MT_mm_' + trigger_name), f"Menu class MAYASKIN_MT_mm_{trigger_name} should be registered"

# Test 2: Walk EVERY item (slots, S list, nested subs) in EVERY menu; ops exist, props valid, enum values valid
def walk(it, where):
    for sub in it.get('sub', []):
        walk(sub, where)
    if 'op' in it:
        mod, name = it['op'].split('.')
        if mod == 'mayaskin' and os.environ.get('MAYASKIN_ONLY') and not hasattr(bpy.types, 'MAYASKIN_OT_' + name):
            return
        rna = getattr(getattr(bpy.ops, mod), name).get_rna_type()
        for k, v in it.get('props', {}).items():
            assert k in rna.properties.keys(), f"{where}: property {k} not in {it['op']}"
            pr = rna.properties[k]
            ids = [e.identifier for e in pr.enum_items] if pr.type == 'ENUM' else []
            assert not ids or v in ids, f"{where}: {k}={v!r} invalid"
    assert 'label' in it, where

for trigger_name, menu_data in cfg['menus'].items():
    for context_key, items in menu_data.items():
        for slot, item in items.items():
            assert slot in ('N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW', 'list'), slot
            for it in (item if slot == 'list' else [item]):
                walk(it, f"{trigger_name}/{context_key}/{slot}")

# Test 3: Add a cube, select it, make it active, assert marking_menus.context_key('rmb', bpy.context) == 'object'
bpy.ops.mesh.primitive_cube_add()
obj = bpy.context.active_object
bpy.context.view_layer.objects.active = obj
bpy.ops.object.mode_set(mode='OBJECT')

# Make sure the object is selected
obj.select_set(True)
bpy.context.view_layer.objects.active = obj

result = marking_menus.context_key('rmb', bpy.context)
assert result == 'object', f"Expected 'object', got {result}"
# hotbox zone pies
for z in ('n', 's', 'e', 'w', 'c'):
    assert hasattr(bpy.types, 'MAYASKIN_MT_mm_hb_' + z), z
    assert cfg['triggers']['hb_' + z]['keymaps'] == []

# Maya RMB layout: component modes in the upper half, Select list in the south column
r = cfg['menus']['rmb']
assert r['object']['N']['props']['type'] == 'EDGE' and r['object']['W']['props']['type'] == 'VERT' and r['object']['S']['props']['type'] == 'FACE' and r['object']['list']
assert set(r) == {'object', 'edit', 'empty', 'empty_edit'}
# context_key: probe says empty space -> 'empty' even though the cube is selected; over object -> 'object'
marking_menus._hit.update(valid=True, obj=None)
assert marking_menus.context_key('rmb', bpy.context) == 'empty'
marking_menus._hit.update(valid=True, obj=obj)
assert marking_menus.context_key('rmb', bpy.context) == 'object'
bpy.ops.mayaskin.component_mode(type='FACE')
assert bpy.context.mode == 'EDIT_MESH' and tuple(bpy.context.tool_settings.mesh_select_mode) == (False, False, True)
assert marking_menus.context_key('rmb', bpy.context) == 'edit' and marking_menus.context_key('shift_rmb', bpy.context) == 'face'
marking_menus._hit.update(valid=True, obj=None)
assert marking_menus.context_key('rmb', bpy.context) == 'empty_edit'
bpy.ops.mayaskin.component_mode(type='MULTI')
assert marking_menus.context_key('shift_rmb', bpy.context) == 'multi'
bpy.ops.mayaskin.component_mode(type='OBJECT')
assert bpy.context.mode == 'OBJECT' and marking_menus.context_key('shift_rmb', bpy.context) == 'object'
marking_menus._hit.update(valid=False, obj=None)
assert hasattr(bpy.types, 'MAYASKIN_MT_mmsub_0') or any(n.startswith('MAYASKIN_MT_mmsub_') for n in dir(bpy.types))

# ---- user override file: merge, live apply, reset, corrupt file ignored ----
import json, tempfile
mm = marking_menus
up = os.path.join(tempfile.mkdtemp(), "mm_user.json")
os.environ["MAYASKIN_MM_USER"] = up
assert mm.user_path() == up and mm.load_user() == {}
orig = mm.get_menu('rmb', 'object')
assert not mm.is_modified('rmb', 'object')
m = mm.get_menu('rmb', 'object')
m['N']['label'] = 'ZedNorth'
assert mm.apply_menu('rmb', 'object', m) == 1 and mm.is_modified('rmb', 'object')
assert mm._cfg['menus']['rmb']['object']['N']['label'] == 'ZedNorth'  # live
assert mm._cfg['menus']['rmb']['object']['list'][5].get('menu')  # 'sub' item rebuilt as a registered submenu
assert hasattr(bpy.types, mm._cfg['menus']['rmb']['object']['list'][5]['menu'])
assert json.load(open(up))['menus']['rmb']['object']['N']['label'] == 'ZedNorth'
assert mm.load_user()['rmb']['object']['N']['label'] == 'ZedNorth'
m['list'].append({'label': 'Extra', 'op': 'object.select_all', 'props': {'action': 'SELECT'}})
mm.apply_menu('rmb', 'object', m)
assert mm._cfg['menus']['rmb']['object']['list'][-1]['label'] == 'Extra'
try:
    mm.apply_menu('rmb', 'object', {'Q': {'label': 'x'}}); assert False
except ValueError:
    pass
assert mm.reset_menu('rmb', 'object') == 0 and not os.path.exists(up)
assert mm.get_menu('rmb', 'object') == orig and mm._cfg['menus']['rmb']['object']['N']['label'] == orig['N']['label']
for bad in ("{not json", '{"menus": [1]}', '{"menus": {"rmb": {"object": {"N": 5}}, "nope": {}}}'):
    open(up, "w").write(bad)
    assert mm.load_user() == {}, bad
assert hasattr(bpy.ops.mayaskin, "marking_menu_editor")
# editor field callbacks (no dialog): change a slot label via the operator props path
os.remove(up)
os.environ.pop("MAYASKIN_MM_USER")
