import bpy, json, tempfile, pathlib
from maya_skin import shelf, util

data = json.loads((util.CONFIG_DIR / "shelves.json").read_text())
icons = set(bpy.types.UILayout.bl_rna.functions['prop'].parameters['icon'].enum_items.keys())
assert len(data) == 9
for tab, btns in data.items():
    for b in btns:
        if b.get("separator"):
            continue
        if "icon" not in b:
            assert b.get("icon_text"), (tab, b)  # text-label button
        else:
            assert b["icon"] in icons, (tab, b["icon"])
            assert (shelf.ICON_DIR / (b["icon"] + ".png")).exists(), b["icon"]  # baked by tests/gen_shelf_icons.py
        if "op" in b:
            mod, name = b["op"].split(".", 1)
            assert hasattr(getattr(bpy.ops, mod), name), b["op"]
        else:
            assert "python" in b

assert bpy.context.window_manager.mayaskin_shelf_tab == "Poly Modeling"
assert hasattr(bpy.ops.mayaskin, "shelf_click") and hasattr(bpy.types, "MAYASKIN_MT_shelf_menu")
assert not shelf.has_shelf(None)
bpy.ops.mayaskin.shelf_run(code="bpy.context.scene['shelf_ran'] = 1")
assert bpy.context.scene["shelf_ran"] == 1

# add_last writes to a temp copy only
real = shelf.SHELF_PATH
shelf.SHELF_PATH = pathlib.Path(tempfile.mkdtemp()) / "shelves.json"
shelf.SHELF_PATH.write_text(real.read_text())
try:
    shelf.add_to_custom('MESH_OT_primitive_cube_add', 'Cube', {})  # wm.operators is empty headless
    assert json.loads(shelf.SHELF_PATH.read_text())["Custom"][-1]["op"] == "mesh.primitive_cube_add"
    # add-from-menu entries (icon reused / text fallback / script button)
    shelf._cache.clear()
    e = shelf.entry_from_op("mayaskin.create_primitive", "Cube", {"kind": "CUBE", "size": 3.0})
    assert e["icon"] == "MESH_CUBE" and e["props"]["size"] == 3.0, e
    assert shelf.entry_from_op("mayaskin.create_primitive", "S", {"kind": "SPHERE"})["icon"] == "MESH_UVSPHERE"
    e2 = shelf.entry_from_op("foo.bar_baz", "Bar Baz", {})
    assert e2["icon_text"] == "BB" and "icon" not in e2
    shelf.add_entry("Custom", {"label": "S", "icon_text": "PY", "python": "bpy.context.scene['x']=1"})
    assert shelf.run_button(bpy.context, shelf._load()["Custom"][-1]) and bpy.context.scene["x"] == 1
    assert shelf._idname(type("O", (), {"bl_rna": type("R", (), {"identifier": "MESH_OT_primitive_cube_add"})})) == "mesh.primitive_cube_add"
    assert hasattr(bpy.types, "MAYASKIN_OT_shelf_add_button")
    # edit helpers (reorder / delete / shelves) on the temp copy
    shelf.SHELF_PATH.write_text(real.read_text())
    shelf._cache.clear()
    lab = lambda t: [b.get("label") for b in json.loads(shelf.SHELF_PATH.read_text())[t]]
    l0 = lab("Poly Modeling")
    assert shelf.move_button("Poly Modeling", 0, 2)  # Right: i -> i+2
    assert lab("Poly Modeling")[:3] == [l0[1], l0[0], l0[2]]
    assert shelf.move_button("Poly Modeling", 1, 0)  # Left
    assert lab("Poly Modeling") == l0
    assert not shelf.move_button("Poly Modeling", 0, 1)
    shelf.delete_button("Poly Modeling", 0)
    assert lab("Poly Modeling") == l0[1:]
    assert shelf.new_shelf("T") and not shelf.new_shelf("T")
    assert shelf.rename_shelf("T", "T2") and list(json.loads(shelf.SHELF_PATH.read_text()))[-1] == "T2"
    assert shelf.delete_shelf("T2") and "T2" not in shelf._load()
finally:
    shelf.SHELF_PATH = real
    shelf._cache.clear()
    shelf._ITEMS[:] = [(t, t, "") for t in shelf._load()]

# ---- Shelf Editor operations on a temp shelves file ----
real = shelf.SHELF_PATH
shelf.SHELF_PATH = pathlib.Path(tempfile.mkdtemp()) / "shelves.json"
shelf.SHELF_PATH.write_text(real.read_text())
shelf._cache.clear()
try:
    shelf._ITEMS[:] = [(t, t, "") for t in shelf._load()]
    assert hasattr(bpy.ops.mayaskin, "shelf_editor")
    n0 = len(shelf._load()["Custom"])
    shelf.new_shelf("Mine"); shelf.add_entry("Mine", {"label": "A", "icon_text": "A", "op": "mesh.primitive_cube_add"})
    shelf.add_entry("Mine", {"label": "B", "icon_text": "B", "python": "pass"})
    shelf.move_button("Mine", 1, 0)
    assert [b["label"] for b in shelf._load()["Mine"]] == ["B", "A"]
    shelf.rename_shelf("Mine", "Mine2"); assert "Mine2" in shelf._load() and "Mine" not in shelf._load()
    shelf.delete_button("Mine2", 0); assert len(shelf._load()["Mine2"]) == 1
    assert shelf.delete_shelf("Mine2") and "Mine2" not in json.loads(shelf.SHELF_PATH.read_text())
    ids = [i[0] for i in shelf._icon_items(None, None)]
    assert ids[0] == "NONE" and "MESH_CUBE" in ids
finally:
    shelf.SHELF_PATH = real
    shelf._cache.clear()
    shelf._ITEMS[:] = [(t, t, "") for t in shelf._load()]
