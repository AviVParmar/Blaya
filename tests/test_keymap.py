import os
import bpy
from maya_skin.util import load_config
from maya_skin import keymap as _km

data = load_config("keymap.json")
for d in data:
    if d["idname"] == "mayaskin.menu_set":
        continue
    mod, name = d["idname"].split(".")
    try:
        getattr(getattr(bpy.ops, mod), name).get_rna_type()
    except KeyError:
        assert mod == "mayaskin" and os.environ.get("MAYASKIN_ONLY"), d["idname"]  # other module not loaded in a single-module run
assert {"Q", "W", "E", "R", "T", "Y", "G", "F8", "F9", "F2", "F6"} <= {d["type"] for d in data}
bpy.ops.mayaskin.last_tool.get_rna_type()
kc = bpy.context.window_manager.keyconfigs.addon
if kc is not None:
    assert len(_km._items) == sum(1 if isinstance(d["keymap"], str) else len(d["keymap"]) for d in data)
    assert any(i.idname == "mayaskin.last_tool" for _, i in _km._items)

    ctrl_kb = [(km, i) for km, i in _km._items if i.ctrl and not _km._is_mouse(i.type)]
    assert ctrl_kb
    mirror_on = _km.MAYASKIN_AP.mirror_on()
    twins = {(km.name, i.idname, i.type, i.shift, i.alt) for km, i in _km._mirrors}
    for km, i in ctrl_kb:
        key = (km.name, i.idname, i.type, i.shift, i.alt)
        assert (key in twins) == (mirror_on and i.type not in _km._MAC_RESERVED), key
    assert not any(i.type in _km._MAC_RESERVED for _, i in _km._mirrors)
    assert not any(i.type in ("LEFTMOUSE", "RIGHTMOUSE", "MIDDLEMOUSE") for _, i in _km._mirrors)
    assert all(i.oskey and not i.ctrl for _, i in _km._mirrors)
    if mirror_on:
        assert any(i.type == "D" and i.idname == "mayaskin.duplicate_with_transform" for _, i in _km._mirrors)
        assert not any(i.type == "Q" and i.oskey for _, i in _km._items + _km._mirrors)
