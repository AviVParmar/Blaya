"""Maya-style Command Line row (header of a thin text-editor area made by layout.py, marked timeslider.CMD),
Help Line (status bar, left) + Script Editor window."""
import contextlib
import io
import traceback

import bpy

from .util import load_config

_ns = {}  # persisted across calls
_busy = False
_help = {}


def _execute(wm, cmd):
    """Run cmd in the persistent namespace; store result/error on wm. Returns (text, is_error)."""
    _ns.update(bpy=bpy, C=bpy.context, D=bpy.data)
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            try:
                res = eval(compile(cmd, "<mayaskin>", "eval"), _ns)
            except SyntaxError:
                exec(compile(cmd, "<mayaskin>", "exec"), _ns)
                res = None
        text = str(res) if res is not None else out.getvalue().strip()  # like Maya, print output shows in the result field
        err = False
    except Exception as e:
        text, err = f"{type(e).__name__}: {e}", True
        traceback.print_exc()
    wm.mayaskin_command_result, wm.mayaskin_command_error = text, err
    return text, err


def _on_enter(self, context):
    global _busy
    if _busy or not self.mayaskin_command.strip():
        return
    _busy = True
    try:
        bpy.ops.mayaskin.run_command()
        self.mayaskin_command = ""  # Maya clears the input field after running
    finally:
        _busy = False


class MAYASKIN_OT_run_command(bpy.types.Operator):
    bl_idname = "mayaskin.run_command"
    bl_label = "Run Command"
    bl_options = {'REGISTER'}

    command: bpy.props.StringProperty(name="Command", default="")

    def execute(self, context):
        wm = context.window_manager
        cmd = (self.command or wm.mayaskin_command).strip()
        if not cmd:
            return {'CANCELLED'}
        text, err = _execute(wm, cmd)
        self.report({'WARNING' if err else 'INFO'}, f"{cmd}  # {text}" if text else cmd)
        return {'FINISHED'}


def _selection(txt):
    """Selected text of a Text datablock, or '' (compares cursor and selection-end)."""
    a = (txt.current_line_index, txt.current_character)
    b = (txt.select_end_line_index, txt.select_end_character)
    if a == b:
        return ""
    a, b = sorted((a, b))
    lines = [l.body for l in txt.lines]
    if a[0] == b[0]:
        return lines[a[0]][a[1]:b[1]]
    return "\n".join([lines[a[0]][a[1]:]] + lines[a[0] + 1:b[0]] + [lines[b[0]][:b[1]]])


class MAYASKIN_OT_script_execute(bpy.types.Operator):
    """Run the selection (or the whole text) like Maya's Ctrl+Enter; results go to the History (Info)"""
    bl_idname = "mayaskin.script_execute"
    bl_label = "Execute Script"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        return getattr(context.space_data, "type", "") == 'TEXT_EDITOR' and context.space_data.text

    def execute(self, context):
        txt = context.space_data.text
        src = _selection(txt) or txt.as_string()
        if not src.strip():
            return {'CANCELLED'}
        _ns.update(bpy=bpy, C=bpy.context, D=bpy.data)
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf):
                exec(compile(src, "<mayaskin script>", "exec"), _ns)
        except Exception as e:
            self.report({'ERROR'}, f"{type(e).__name__}: {e}")
            traceback.print_exc()
            return {'CANCELLED'}
        out = buf.getvalue().rstrip()
        if out:
            self.report({'INFO'}, out)
        return {'FINISHED'}


class MAYASKIN_OT_script_editor(bpy.types.Operator):
    """Maya Script Editor: floating window, History (Info) on top, Input (Text) below"""
    bl_idname = "mayaskin.script_editor"
    bl_label = "Script Editor"

    def execute(self, context):
        wm = context.window_manager
        before = {w.as_pointer() for w in wm.windows}
        bpy.ops.wm.window_new()
        win = next((w for w in wm.windows if w.as_pointer() not in before), None)
        if win is None:
            return {'CANCELLED'}
        with context.temp_override(window=win, screen=win.screen, area=win.screen.areas[0]):
            win.screen.areas[0].ui_type = 'INFO'
            bpy.ops.screen.area_split(direction='HORIZONTAL', factor=0.5)
            areas = sorted(win.screen.areas, key=lambda a: -a.y)  # top first
            areas[0].ui_type = 'INFO'
            areas[-1].ui_type = 'TEXT_EDITOR'
            areas[-1].spaces.active.text = bpy.data.texts.get("Python") or bpy.data.texts.new("Python")
        return {'FINISHED'}


def help_text(context):
    """Maya Help Line text for the active tool (config/helpline.json), prefixed with the mode."""
    try:
        idn = context.workspace.tools.from_space_view3d_mode(context.mode, create=False).idname
    except Exception:
        idn = ""
    mt = _help.get("mode_tools", {}).get(context.mode)
    txt = (mt.get(idn) or mt["default"]) if mt else _help["tools"].get(idn) or _help["default"]
    return f"{_help['modes'].get(context.mode, 'Object')} | {txt}"


def _draw(self, context):
    """Help Line: left end of the status bar (Blender's input hints follow, if room)."""
    self.layout.label(text=help_text(context))


class MAYASKIN_MT_cmd_lang(bpy.types.Menu):
    bl_label = "Command Language"

    def draw(self, context):
        self.layout.label(text="Python", icon='CHECKMARK')
        r = self.layout.row()
        r.enabled = False
        r.label(text="MEL (not available)")


_orig_text_header = None


def _text_header(self, context):
    """Command Line row = header of the area marked timeslider.CMD; other text editors unchanged."""
    from .timeslider import area_kind
    if area_kind(context.area) != "cmd":
        return _orig_text_header(self, context)
    wm, lay = context.window_manager, self.layout
    u = max(context.region.width / context.preferences.system.ui_scale - 150, 200) / 40  # half the width left for the two fields, in UI units (20 pt)
    lay.menu("MAYASKIN_MT_cmd_lang", text="Python")
    r = lay.row()
    r.ui_units_x = u
    r.prop(wm, "mayaskin_command", text="")
    r = lay.row()
    r.ui_units_x = u
    r.alert = wm.mayaskin_command_error
    r.enabled = False  # read-only grey result field
    r.prop(wm, "mayaskin_command_result", text="")
    lay.operator("mayaskin.script_editor", text="", icon='TEXT')


_classes = (MAYASKIN_OT_run_command, MAYASKIN_OT_script_execute, MAYASKIN_OT_script_editor, MAYASKIN_MT_cmd_lang)
_keymaps = []


def register():
    _help.update(load_config("helpline.json"))
    for c in _classes:
        bpy.utils.register_class(c)
    WM = bpy.types.WindowManager
    WM.mayaskin_command = bpy.props.StringProperty(name="Command", update=_on_enter)
    WM.mayaskin_command_result = bpy.props.StringProperty()
    WM.mayaskin_command_error = bpy.props.BoolProperty()
    bpy.types.STATUSBAR_HT_header.prepend(_draw)
    global _orig_text_header
    _orig_text_header = bpy.types.TEXT_HT_header.draw
    bpy.types.TEXT_HT_header.draw = _text_header
    kc = bpy.context.window_manager.keyconfigs.addon
    if kc:
        km = kc.keymaps.new("Text", space_type='TEXT_EDITOR')
        for key in ('RET', 'NUMPAD_ENTER'):
            _keymaps.append((km, km.keymap_items.new("mayaskin.script_execute", key, 'PRESS', ctrl=True)))


def unregister():
    for km, kmi in _keymaps:
        km.keymap_items.remove(kmi)
    _keymaps.clear()
    bpy.types.STATUSBAR_HT_header.remove(_draw)
    bpy.types.TEXT_HT_header.draw = _orig_text_header
    WM = bpy.types.WindowManager
    del WM.mayaskin_command, WM.mayaskin_command_result, WM.mayaskin_command_error
    for c in reversed(_classes):
        bpy.utils.unregister_class(c)
    _ns.clear()
    _help.clear()
