import json
from pathlib import Path

CONFIG_DIR = Path(__file__).parent / "config"


def load_config(name):
    """Load maya_skin/config/<name> (JSON)."""
    return json.loads((CONFIG_DIR / name).read_text())


def safe_draw(fn):
    """Wrap a gpu/blf draw callback: report an exception once, then keep swallowing it (no per-redraw spam)."""
    import functools
    seen = []

    @functools.wraps(fn)
    def wrapper(*a, **k):
        try:
            return fn(*a, **k)
        except Exception:
            if not seen:
                import traceback
                seen.append(1)
                print(f"maya_skin: draw callback {fn.__module__}.{fn.__name__} failed (reported once):")
                traceback.print_exc()
    return wrapper


def focus_sidebar_tab(area_type, category, show=True, tries=20):
    """Make sidebar tab `category` active in every `area_type` area of the current window. Blender only accepts it once
    the region has drawn, so retry from a timer (temp_override for the RNA write)."""
    import bpy
    n = [0]

    def step():
        win = bpy.context.window or next(iter(bpy.context.window_manager.windows), None)
        if win is None:
            return None
        ok = True
        for a in win.screen.areas:
            if a.type != area_type:
                continue
            ui = next((r for r in a.regions if r.type == 'UI'), None)
            if ui is None:
                continue
            with bpy.context.temp_override(window=win, screen=win.screen, area=a, region=ui):
                if show and not a.spaces.active.show_region_ui:
                    a.spaces.active.show_region_ui = True
                try:
                    ui.active_panel_category = category
                except (AttributeError, TypeError):
                    ok = False
                ui.tag_redraw()
            ok = ok and ui.active_panel_category == category
        n[0] += 1
        return None if ok or n[0] >= tries else 0.3

    bpy.app.timers.register(step, first_interval=0.2)


_BRUSH_FILE = {"SCULPT": "mesh_sculpt", "PAINT_WEIGHT": "mesh_weight", "PAINT_VERTEX": "mesh_vertex", "PAINT_TEXTURE": "mesh_texture"}


def activate_brush(name, mode):
    """Activate an Essentials-library brush asset for a paint mode (5.x brushes are assets, not builtin_brush.* tools)."""
    import bpy
    return bpy.ops.brush.asset_activate(asset_library_type='ESSENTIALS', asset_library_identifier="",
                                        relative_asset_identifier=f"brushes/essentials_brushes-{_BRUSH_FILE[mode]}.blend/Brush/{name}")


def op_exists(idname):
    """True when "module.name" is a registered operator (hasattr on bpy.ops is always True)."""
    mod, _, name = idname.partition(".")
    try:
        getattr(getattr(bpy.ops, mod), name).get_rna_type()
        return True
    except Exception:
        return False
