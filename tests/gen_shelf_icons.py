# Dev tool (not a test): bakes Blender's built-in icons used by shelves.json into maya_skin/icons/<NAME>.png
# (white/black-background captures -> alpha), because the UI can't draw built-in icons larger than 16px.
# Run in a real window:  /Applications/Blender.app/Contents/MacOS/Blender --factory-startup --python tests/gen_shelf_icons.py
import sys, os, json, time, pathlib, bpy
import numpy as np
ROOT = pathlib.Path(__file__).resolve().parent.parent / "maya_skin"
SCALE = 3.0
EXTRA = ["DOT", "PLUGIN", "PREFERENCES", "COLLAPSEMENU", "ADD"]
BASE = (0.49, 0.78, 0.89)  # #7ec8e3 Maya-ish light blue
TINTS = {"Poly Modeling": (0.25, 0.90, 0.95), "Curves/Surfaces": (0.45, 0.88, 0.62), "Sculpting": BASE, "UV Editing": BASE,
         "Rigging": (1.0, 0.62, 0.25), "Animation": (1.0, 0.82, 0.35), "Rendering": BASE, "FX": (1.0, 0.62, 0.25), "Custom": BASE}
TINT_OF = {}
for _tab, _bs in json.loads((ROOT / "config/shelves.json").read_text()).items():
    for _b in _bs:
        if "icon" in _b:
            TINT_OF.setdefault(_b["icon"], TINTS.get(_tab, BASE))
for _n in ("DOT", "PLUGIN", "PREFERENCES", "COLLAPSEMENU", "ADD"):
    TINT_OF.setdefault(_n, BASE)


def tint(name, rgba):
    """Luminance -> category colour (shadows darker, highlights mixed toward white = accent). Idempotent enough to re-run."""
    t = np.array(TINT_OF.get(name, BASE), dtype=np.float32)
    a = rgba[..., 3]
    lum = rgba[..., :3] @ np.array([0.299, 0.587, 0.114], dtype=np.float32)
    ref = np.percentile(lum[a > 0.3], 95) if (a > 0.3).any() else 1.0
    l = np.clip(lum / max(ref, 1e-3), 0, 1)[..., None]
    rgb = t * (0.55 + 0.45 * l)
    rgb = rgb + (1 - rgb) * (0.55 * l ** 4)
    out = rgba.copy()
    out[..., :3] = np.clip(rgb, 0, 1)
    return out


def tint_all():
    for n in sorted(TINT_OF):
        img = bpy.data.images.load(str(ROOT / "icons" / f"{n}.png"))
        w, h = img.size
        px = np.asarray(img.pixels[:], dtype=np.float32).reshape(h, w, 4)  # straight alpha on load? premultiplied -> unpremultiply
        a = px[..., 3:4]
        px = np.concatenate([np.where(a > 0.01, px[..., :3] / np.maximum(a, 0.01), 0), a], axis=2)
        out = tint(n, px)
        out[..., :3] *= out[..., 3:4]  # back to premultiplied storage for the pixel buffer
        img.pixels.foreach_set(out.ravel())
        img.filepath_raw = str(ROOT / "icons" / f"{n}.png"); img.file_format = 'PNG'; img.save()
        bpy.data.images.remove(img)
    print("TINTED", len(TINT_OF), flush=True)


names = sorted({b["icon"] for v in json.loads((ROOT / "config/shelves.json").read_text()).values() for b in v if "icon" in b} | set(EXTRA))
PER = 6
chunks = [names[i:i + PER] for i in range(0, len(names), PER)]
cur = {"names": []}


class MAYASKIN_PT_gen(bpy.types.Panel):
    bl_label = "g"; bl_space_type = 'PROPERTIES'; bl_region_type = 'WINDOW'; bl_context = 'render'
    bl_options = {'HIDE_HEADER'}; bl_order = -100

    def draw(self, context):
        for n in cur["names"]:
            self.layout.label(text="", icon=n)
            self.layout.separator(factor=1.0)


bpy.utils.register_class(MAYASKIN_PT_gen)
st = {"i": 0, "phase": -1}
shots = {}
import tempfile; tmp = os.path.join(tempfile.gettempdir(), "gen_icons_")


def finish():
    unit = None
    for k, chunk in enumerate(chunks):
        B = np.asarray(bpy.data.images.load(f"{tmp}{k}_0.png").pixels[:], dtype=np.float32)
        Wt = np.asarray(bpy.data.images.load(f"{tmp}{k}_1.png").pixels[:], dtype=np.float32)
        im = bpy.data.images[f"{os.path.basename(tmp)}{k}_0.png"]
        w, h = im.size
        B = B.reshape(h, w, 4)[::-1]  # top-down
        Wt = Wt.reshape(h, w, 4)[::-1]
        diff = np.abs(Wt[..., :3] - B[..., :3]).max(axis=2)
        mask = diff < 0.6
        col = mask[:, : int(w * 0.12)]
        rows = np.where(col.any(axis=1))[0]
        bands, start = [], rows[0]
        for a, b in zip(rows[:-1], rows[1:]):
            if b - a > 6:
                bands.append((start, a)); start = b
        bands.append((start, rows[-1]))
        bands = [bd for bd in bands if bd[1] - bd[0] > 10][1:1 + len(chunk)]  # first band = breadcrumb
        assert len(bands) == len(chunk), (k, len(bands), len(chunk))
        for (y0, y1), name in zip(bands, chunk):
            xs = np.where(mask[y0:y1 + 1, : int(w * 0.12)].any(axis=0))[0]
            cx, cy = (xs[0] + xs[-1]) // 2, (y0 + y1) // 2
            half = int(16 * SCALE * 2 / 2)  # 16px icon * ui_scale * retina
            sl = (slice(cy - half, cy + half), slice(cx - half, cx + half))
            b, wt = B[sl][..., :3], Wt[sl][..., :3]
            a = np.clip(1.0 - (wt - b).max(axis=2), 0, 1)
            rgb = np.where(a[..., None] > 0.01, b / np.maximum(a[..., None], 0.01), 0)
            out = tint(name, np.concatenate([np.clip(rgb, 0, 1), a[..., None]], axis=2))[::-1]
            img = bpy.data.images.new(name, out.shape[1], out.shape[0], alpha=True)
            img.pixels.foreach_set(out.astype(np.float32).ravel())
            img.filepath_raw = str(ROOT / "icons" / f"{name}.png"); img.file_format = 'PNG'; img.save()
    print("DONE", len(names), flush=True)


def step():
    w = bpy.context.window_manager.windows[0]
    if "area" not in st:
        a = next(a for a in w.screen.areas if a.type == "VIEW_3D")
        a.type = "PROPERTIES"; a.spaces.active.context = 'RENDER'
        st["area"] = a
        bpy.context.preferences.view.ui_scale = SCALE
        with bpy.context.temp_override(window=w, area=a):
            bpy.ops.screen.screen_full_area(use_hide_panels=True)
        return 1.5
    if st["i"] >= len(chunks):
        try: finish()
        except Exception:
            import traceback; traceback.print_exc(); sys.stdout.flush()
        finally: os._exit(0)
    th = bpy.context.preferences.themes[0]
    if st["phase"] == -1:  # set up, then shoot on the next tick
        cur["names"] = chunks[st["i"]]; st["phase"] = 0
    if not st.get("armed"):
        col = (0, 0, 0) if st["phase"] == 0 else (1, 1, 1)
        th.properties.space.back = col
        ui = th.user_interface
        ui.panel_back = (*col, 1.0); ui.panel_sub_back = (*col, 1.0); ui.panel_outline = (*col, 0.0)
        for a in w.screen.areas:
            a.tag_redraw()
        st["armed"] = True
        return 1.0
    st["armed"] = False
    with bpy.context.temp_override(window=w, area=w.screen.areas[0]):
        bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=3)
        bpy.ops.screen.screenshot(filepath=f"{tmp}{st['i']}_{st['phase']}.png")
    if st["phase"] == 0:
        st["phase"] = 1
    else:
        st["phase"] = -1; st["i"] += 1
    return 0.3


if "--tint" in sys.argv:  # background re-tint of the existing PNGs:  Blender -b --python tests/gen_shelf_icons.py -- --tint
    tint_all()
elif "--finish" in sys.argv:
    finish()
else:
    bpy.app.timers.register(step, first_interval=1.0)
