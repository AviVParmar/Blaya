"""Maya 2016+ flat dark-grey theme. Colours live in config/theme.xml."""
import bpy
from .util import CONFIG_DIR


def _theme():
    return bpy.context.preferences.themes[0]


_saved = {}


def register():
    v = bpy.context.preferences.view
    _saved["gizmo_size"] = v.gizmo_size
    v.gizmo_size = 100  # Maya's manipulator is large (Blender default 75)
    bpy.ops.script.execute_preset(
        filepath=str(CONFIG_DIR / "theme.xml"),
        menu_idname="USERPREF_MT_interface_theme_presets",
    )
    # viewport grey gradient (also set in the XML; explicit so it survives preset quirks)
    g = _theme().view_3d.space.gradients
    g.background_type = 'LINEAR'


def unregister():
    if "gizmo_size" in _saved:
        bpy.context.preferences.view.gizmo_size = _saved.pop("gizmo_size")
    bpy.ops.preferences.reset_default_theme()
