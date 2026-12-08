import bpy
wm = bpy.context.window_manager
assert all(hasattr(bpy.ops.mayaskin, n) for n in ("run_command", "script_editor", "script_execute"))
bpy.ops.mayaskin.run_command(command="1+1")
assert wm.mayaskin_command_result == "2" and not wm.mayaskin_command_error
bpy.ops.mayaskin.run_command(command="x = 5")
bpy.ops.mayaskin.run_command(command="x*2")
assert wm.mayaskin_command_result == "10"
bpy.ops.mayaskin.run_command(command="1/0")
assert wm.mayaskin_command_error
from maya_skin import commandline
txt = commandline.help_text(bpy.context)
assert txt.startswith("Object | ") and len(txt) > 20, txt
assert all(k.startswith("builtin.") for k in commandline._help["tools"])
from maya_skin import commandline as _cl
_t = bpy.data.texts.new("Python")
_t.write("y = 21*2\nprint(y)")
_t.current_line_index, _t.current_character = 0, 0
_t.select_end_line_index, _t.select_end_character = 0, 6
assert _cl._selection(_t) == "y = 21", _cl._selection(_t)
_t.select_end_line_index, _t.select_end_character = 1, 5
assert _cl._selection(_t) == "y = 21*2\nprint", _cl._selection(_t)
_w = bpy.context.window_manager.keyconfigs.addon.keymaps.get("Text")
assert _w and any(i.idname == "mayaskin.script_execute" for i in _w.keymap_items)
bpy.ops.mayaskin.run_command(command="print(2+3)")                 # print output shows in the result field, like Maya
assert wm.mayaskin_command_result == "5" and not wm.mayaskin_command_error, wm.mayaskin_command_result
assert hasattr(bpy.types, "MAYASKIN_MT_cmd_lang")
