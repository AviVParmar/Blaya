import os, tempfile
from types import SimpleNamespace as NS
import bpy
from maya_skin import keymap as km, hotkeyeditor as he

bpy.ops.mayaskin.hotkey_editor.get_rna_type()
mk = lambda **k: NS(**{"type": "D", "value": "PRESS", "ctrl": False, "shift": False, "alt": False, "oskey": False, "active": True, "idname": "x.y", **k})
a = {"km": NS(name="3D View"), "kmi": mk(), "uid": "a", "default": ("D", "PRESS", False, False, False, False)}
b = {"km": NS(name="3D View"), "kmi": mk(type="E"), "uid": "b", "default": ("E", "PRESS", False, False, False, False)}
c = {"km": NS(name="Mesh"), "kmi": mk(), "uid": "c", "default": ("D", "PRESS", False, False, False, False)}
es = [a, b, c]
assert km.find_conflict(es, a) is None  # same combo only in another keymap
b["kmi"].type = "D"
assert km.find_conflict(es, a) is b
b["kmi"].active = False
assert km.find_conflict(es, a) is None
b["kmi"].active = True; b["kmi"].ctrl = True
assert km.find_conflict(es, a) is None
# override file round trip
p = os.path.join(tempfile.mkdtemp(), "u.json")
assert km.save_overrides(es, p) == 1 and km.load_overrides(p) == {"b": {"type": "D", "value": "PRESS", "ctrl": True, "shift": False, "alt": False, "oskey": False}}
b["kmi"].type, b["kmi"].ctrl = "X", False
km.apply_combo(b["kmi"], km.load_overrides(p)["b"])
assert km.combo(b["kmi"]) == ("D", "PRESS", True, False, False, False)
km.restore(b); assert km.combo(b["kmi"]) == b["default"]
assert km.save_overrides(es, p) == 0 and not os.path.exists(p)
# missing / corrupt file never raises
assert km.load_overrides(p) == {}
open(p, "w").write("{not json"); assert km.load_overrides(p) == {}
open(p, "w").write('{"items": [1]}'); assert km.load_overrides(p) == {}
assert he.key_text(NS(type="D", ctrl=True, shift=False, alt=False, oskey=False, bl_rna=None)) == "Ctrl+D"
# live entries (when an add-on keyconfig exists)
if km._entries:
    assert {he.category(e) for e in km._entries} <= set(he.CATS)
    assert all(he.label(e) for e in km._entries)
    assert he.filtered("ctrl+d") and len(he.filtered("", "Animation")) < len(km._entries)
