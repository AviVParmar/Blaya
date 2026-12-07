"""Maya-style hotbox for Blender 3D View."""

import bpy
import time
from . import menus
from .util import load_config, safe_draw
from gpu_extras.batch import batch_for_shader
import gpu
import blf

_cfg = None
_shader = None
_keymap_items = []
_visible_sets = []

_state = {'style': 'rows'}  # 'rows' = Zones and Menu Rows, 'zones' = Zones Only, 'center' = Center Zone Only
_TOGGLES = ("Recent Commands", "Panel Menus")


def _rows():
    """Rows (top to bottom): common menus, panel menus, center row (Recent Commands / Hotbox / Hotbox Controls),
    one row per visible menu set, Help."""
    center = [dict(_cfg['recent'][0])] if "Recent Commands" in _visible_sets else [{'label': ' ', 'blank': True}]
    center += [{'label': 'Hotbox', 'center': True}, {'label': 'Hotbox Controls', 'menu': 'MAYASKIN_MT_hotbox_controls'}]
    if _state['style'] != 'rows':
        blank = {'label': ' ', 'blank': True}
        return [[blank, center[1], center[2] if _state['style'] == 'zones' else blank]]
    common = menus._cfg['common']
    cname = lambda n: {'label': n, 'menu': menus._cls_name('common', n)}
    rows = [[cname(n) for n in ("File", "Edit", "Create", "Select", "Modify", "Display", "Windows") if n in common]]
    if "Panel Menus" in _visible_sets:
        rows.append(_cfg['panel'])
    rows.append(center)
    for set_name in _cfg['show_menu_sets']:
        if set_name in menus._cfg['sets'] and set_name in _visible_sets:
            rows.append([{'label': n, 'menu': menus._cls_name(set_name, n)} for n in menus._cfg['sets'][set_name]])
    if "Help" in common:
        rows.append([cname("Help")])
    return rows

def build_layout(cx, cy, scale, text_width=None):
    """Layout [(x0, y0, x1, y1, item)]; y grows up, first row is on top, center row is centred on cy."""
    tw = text_width or (lambda s: len(s) * 7 * scale)
    rows = _rows()
    h = _cfg['row_height'] * scale
    pad = _cfg['pad'] * scale
    step = h + _cfg['row_gap'] * scale
    ci = next(i for i, r in enumerate(rows) if any('center' in it for it in r))
    out = []
    for i, row in enumerate(rows):
        y0 = cy - h / 2 + (ci - i) * step
        ws = [tw(it['label']) + 2 * pad for it in row]
        if i == ci:
            xs = [cx - 90 * scale - ws[0], cx - ws[1] / 2, cx + 90 * scale]
        else:
            x, xs = cx - sum(ws) / 2, []
            for w in ws:
                xs.append(x)
                x += w
        out += [(x, y0, x + w, y0 + h, it) for x, w, it in zip(xs, ws, row)]
    return out

def zone_at(x, y, layout):
    """Determine which zone (n, s, e, w, c) a point is in."""
    # Get block bounds
    if not layout:
        return None

    x0 = min(r[0] for r in layout)
    y0 = min(r[1] for r in layout)
    x1 = max(r[2] for r in layout)
    y1 = max(r[3] for r in layout)

    # Check if inside the block
    if x0 <= x <= x1 and y0 <= y <= y1:
        # Check if inside any item
        for item_rect in layout:
            rx0, ry0, rx1, ry1, item = item_rect
            if rx0 <= x <= rx1 and ry0 <= y <= ry1:
                # Inside an item, return None (no zone)
                return None
        # Inside block but not inside any item
        return 'c'

    # Outside block - determine zone
    dx = min(x - x0, x1 - x, 0)
    dy = min(y - y0, y1 - y, 0)

    # Check if in corner regions
    if x < x0 and y < y0:
        # Bottom-left corner
        dist_x = x0 - x
        dist_y = y0 - y
        return 'w' if dist_x > dist_y else 's'
    elif x > x1 and y < y0:
        # Bottom-right corner
        dist_x = x - x1
        dist_y = y0 - y
        return 'e' if dist_x > dist_y else 's'
    elif x < x0 and y > y1:
        # Top-left corner
        dist_x = x0 - x
        dist_y = y - y1
        return 'w' if dist_x > dist_y else 'n'
    elif x > x1 and y > y1:
        # Top-right corner
        dist_x = x - x1
        dist_y = y - y1
        return 'e' if dist_x > dist_y else 'n'
    elif y > y1:
        # Above block
        return 'n'
    elif y < y0:
        # Below block
        return 's'
    elif x < x0:
        # Left of block
        return 'w'
    elif x > x1:
        # Right of block
        return 'e'

    # Should not happen
    return None

def _rect(x0, y0, x1, y1, color):
    """Draw a rectangle with the given color."""
    global _shader
    if _shader is None:
        _shader = gpu.shader.from_builtin('UNIFORM_COLOR')

    batch = batch_for_shader(_shader, 'TRIS', {'pos': [(x0,y0),(x1,y0),(x1,y1),(x0,y1)]}, indices=[(0,1,2),(0,2,3)])
    _shader.uniform_float('color', color)
    batch.draw(_shader)

_maxed = {}  # area pointer -> (corner of the maximised panel, saved persp view)


def _get_view(d):
    return (d.view_perspective, d.view_rotation.copy(), d.view_location.copy(), d.view_distance, d.is_orthographic_side_view)


def _set_view(d, v):
    d.view_perspective, d.view_rotation, d.view_location, d.view_distance = v[:4]
    d.is_orthographic_side_view = v[4]


def _quads(area):
    """Four-view panels keyed by corner: Blender's quad layout is Maya's (TL top, TR persp, BL front, BR side)."""
    q = [r for r in area.regions if r.type == 'WINDOW' and r.alignment == 'QUAD_SPLIT']
    if len(q) != 4:
        return {}
    xs, ys = [r.x for r in q], [r.y for r in q]
    mx, my = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    return {("T" if r.y >= my else "B") + ("R" if r.x >= mx else "L"): r for r in q}


def _tap_panel(context, event):
    """Maya Space tap: in four-view, maximise the panel under the mouse keeping its view; tap again restores
    the same four views in the same places (panels are never shuffled)."""
    area = context.area
    key = area.as_pointer()
    quads = _quads(area)
    if quads:  # four-view -> maximise hovered panel
        corner, hit = next(((c, r) for c, r in quads.items()
                            if r.x <= event.mouse_x < r.x + r.width and r.y <= event.mouse_y < r.y + r.height),
                           ("TR", quads["TR"]))
        view, persp = _get_view(hit.data), _get_view(quads["TR"].data)
        with context.temp_override(area=area, region=hit):
            bpy.ops.screen.region_quadview()
        _set_view(area.spaces.active.region_3d, view)
        _maxed[key] = (corner, persp)
    else:  # single view -> back to the same four-view
        corner, persp = _maxed.pop(key, ("TR", None))
        main = area.spaces.active.region_3d
        current = _get_view(main)
        if corner != "TR" and persp:
            _set_view(main, persp)  # Blender rebuilds the persp (TR) panel from the main view
        bpy.ops.screen.region_quadview()
        if corner != "TR":
            tries = [0]

            def restore():
                # the four panels only get their layout after a redraw; retry until they exist
                try:
                    q = _quads(area)
                except ReferenceError:
                    return None
                if len(q) < 4:
                    tries[0] += 1
                    return 0.05 if tries[0] < 40 else None
                d = q[corner].data  # keep pans/zooms made while that ortho panel was maximised
                d.view_location, d.view_distance = current[2], current[3]
                if persp:
                    _set_view(q["TR"].data, persp)
                area.tag_redraw()
                return None
            bpy.app.timers.register(restore, first_interval=0.0)
    area.tag_redraw()


class MAYASKIN_OT_hotbox(bpy.types.Operator):
    """Maya-style hotbox operator."""
    bl_idname = "mayaskin.hotbox"
    bl_label = "Maya Hotbox"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        return context.area and context.area.type == "VIEW_3D"

    def invoke(self, context, event):
        self.t0 = time.time()
        self.cx, self.cy = event.mouse_region_x, event.mouse_region_y
        self.mx, self.my = self.cx, self.cy
        self.shown = False
        self.scale = context.preferences.system.ui_scale
        self.region = context.region

        # Build layout
        self.layout_rects = build_layout(self.cx, self.cy, self.scale, lambda s: (blf.size(0, 12*self.scale), blf.dimensions(0, s)[0])[1])

        # Add draw handler
        self._handle = bpy.types.SpaceView3D.draw_handler_add(safe_draw(self._draw), (), 'WINDOW', 'POST_PIXEL')

        # Add timer
        self._timer = context.window_manager.event_timer_add(0.05, window=context.window)

        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def _draw(self):
        """Draw the hotbox."""
        context = bpy.context  # the invoke-time context is stale inside draw callbacks
        if not self.shown:
            return

        # Only draw if we're in the correct region
        if context.region is None or context.region.as_pointer() != self.region.as_pointer():
            return

        # Get layout rectangles
        layout_rects = self.layout_rects

        # Draw dim background (only if dim_alpha > 0)
        region = context.region
        gpu.state.blend_set('ALPHA')
        if _cfg['dim_alpha'] > 0:
            _rect(0, 0, region.width, region.height, (0, 0, 0, _cfg['dim_alpha']))

        # one strip per row; the center row has one strip per item
        rows = {}
        for r in layout_rects:
            rows.setdefault(round(r[1], 3), []).append(r)
        for rects in rows.values():
            groups = [[r] for r in rects] if any('center' in r[4] for r in rects) else [rects]
            for g in groups:
                if g[0][4].get('blank'):
                    continue
                _rect(min(r[0] for r in g), g[0][1], max(r[2] for r in g), g[0][3], (0.23, 0.23, 0.23, 0.78))

        # Draw each item
        # Compute hovered item inside _draw method
        hovered = None
        for rect in layout_rects:
            x0, y0, x1, y1, item = rect
            # Only check hover for non-center items
            if 'center' not in item and x0 <= self.mx <= x1 and y0 <= self.my <= y1:
                hovered = item
                break

        # Draw each item with new styling
        for rect in layout_rects:
            x0, y0, x1, y1, item = rect
            if item.get('blank'):
                continue

            # Skip header items (which don't exist anymore)
            if 'header' in item and item['header']:
                pass
            else:
                # Draw item rectangle if it's the hovered item
                if hovered is item and not item.get('center'):
                    # Draw hovered item rectangle
                    _rect(x0, y0, x1, y1, (0.40, 0.40, 0.40, 0.95))
                # Normal items are drawn as part of the row strip, so we don't draw them individually

            # Draw text
            blf.size(0, 14 * self.scale)

            # Set text color
            if 'center' in item and item['center']:
                # Center items have special text color
                if item['label'] == 'Hotbox':
                    blf.color(0, 0.55, 0.55, 0.55, 1)  # Gray text for 'Hotbox'
                else:
                    blf.color(0, 1, 1, 1, 1)  # White text for other center items
            else:
                # Normal text color
                c = 1.0 if hovered is item else 0.80
                blf.color(0, c, c, c, 1)

            # Calculate vertical text position (centered in row)
            row_height = _cfg['row_height'] * self.scale
            text_y = y0 + (row_height - 14 * self.scale * 0.7) / 2

            blf.position(0, x0 + _cfg['pad'] * self.scale, text_y, 0)
            blf.draw(0, item['label'])

        gpu.state.blend_set('NONE')

    def modal(self, context, event):
        # Timer event
        if event.type == 'TIMER':
            if not self.shown and time.time() - self.t0 > _cfg['tap_seconds']:
                self.shown = True
                context.area.tag_redraw()
            return {'RUNNING_MODAL'}

        # Mouse move event
        elif event.type == 'MOUSEMOVE':
            self.mx = event.mouse_region_x
            self.my = event.mouse_region_y
            context.area.tag_redraw()
            return {'RUNNING_MODAL'}

        # Space key release
        elif event.type == 'SPACE' and event.value == 'RELEASE':
            self._end(context)
            if not self.shown:
                _tap_panel(context, event)
            return {'FINISHED'}

        # Escape key
        elif event.type == 'ESC':
            self._end(context)
            return {'CANCELLED'}

        # Mouse button press while shown
        elif event.type in ('LEFTMOUSE', 'MIDDLEMOUSE', 'RIGHTMOUSE') and event.value == 'PRESS' and self.shown:
            # Find item under cursor
            hit = None
            for rect in self.layout_rects:
                x0, y0, x1, y1, item = rect
                if x0 <= self.mx <= x1 and y0 <= self.my <= y1:
                    # Skip header items
                    if 'header' not in item and 'blank' not in item:
                        hit = item
                        break

            self._end(context)

            if hit is None:
                zone = 'c' if _state['style'] == 'center' else zone_at(self.mx, self.my, self.layout_rects)
                if zone and hasattr(bpy.types, 'MAYASKIN_MT_mm_hb_' + zone):
                    bpy.ops.wm.call_menu_pie(name='MAYASKIN_MT_mm_hb_' + zone)
            else:
                if hit.get('center'):
                    if hasattr(bpy.types, 'MAYASKIN_MT_mm_hb_c'):
                        bpy.ops.wm.call_menu_pie(name='MAYASKIN_MT_mm_hb_c')
                elif 'menu' in hit:
                    bpy.ops.wm.call_menu(name=hit['menu'])
                elif 'op' in hit:
                    # Run operator
                    try:
                        mod, name = hit['op'].split('.')
                        getattr(getattr(bpy.ops, mod), name)('INVOKE_DEFAULT')
                    except Exception:
                        pass
            return {'FINISHED'}

        # Other events
        return {'RUNNING_MODAL'}

    def _end(self, context):
        """Clean up the hotbox."""
        # Remove draw handler
        bpy.types.SpaceView3D.draw_handler_remove(self._handle, 'WINDOW')

        # Remove timer
        context.window_manager.event_timer_remove(self._timer)

        context.area.tag_redraw()

_STYLES = [('rows', 'Zones and Menu Rows'), ('zones', 'Zones Only'), ('center', 'Center Zone Only')]


class MAYASKIN_MT_hotbox_controls(bpy.types.Menu):
    """Menu for hotbox controls (Maya's Hotbox Controls marking menu)."""
    bl_label = "Hotbox Controls"

    def draw(self, context):
        layout = self.layout
        for name in _TOGGLES + tuple(_cfg['show_menu_sets']):
            layout.operator('mayaskin.hotbox_toggle_row', text=name, icon='CHECKBOX_HLT' if name in _visible_sets else 'CHECKBOX_DEHLT').name = name
        layout.operator('mayaskin.hotbox_toggle_row', text='Show All Rows').name = ''
        layout.separator()
        for key, label in _STYLES:
            layout.operator('mayaskin.hotbox_style', text=label, icon='RADIOBUT_ON' if _state['style'] == key else 'RADIOBUT_OFF').style = key


class MAYASKIN_OT_hotbox_style(bpy.types.Operator):
    """Set the Hotbox style (Alt+M restores Zones and Menu Rows)"""
    bl_idname = "mayaskin.hotbox_style"
    bl_label = "Hotbox Style"
    style: bpy.props.EnumProperty(items=[(k, l, '') for k, l in _STYLES], default='rows')

    def execute(self, context):
        _state['style'] = self.style
        return {'FINISHED'}


class MAYASKIN_OT_hotbox_toggle_row(bpy.types.Operator):
    """Toggle visibility of a hotbox row."""
    bl_idname = "mayaskin.hotbox_toggle_row"
    bl_label = "Toggle Hotbox Row"
    name: bpy.props.StringProperty()

    def execute(self, context):
        global _visible_sets
        if self.name == '':
            # Show all rows
            _visible_sets = _cfg['show_menu_sets'] + list(_TOGGLES)
        else:
            if self.name in _visible_sets:
                _visible_sets.remove(self.name)
            else:
                _visible_sets.append(self.name)
        return {'FINISHED'}

def register():
    """Register the hotbox operator."""
    global _cfg
    _cfg = load_config("hotbox.json")
    global _visible_sets
    _visible_sets = _cfg['show_menu_sets'] + list(_TOGGLES)
    _state['style'] = 'rows'
    bpy.utils.register_class(MAYASKIN_OT_hotbox)
    bpy.utils.register_class(MAYASKIN_MT_hotbox_controls)
    bpy.utils.register_class(MAYASKIN_OT_hotbox_toggle_row)
    bpy.utils.register_class(MAYASKIN_OT_hotbox_style)

    # Add keymap
    kc = bpy.context.window_manager.keyconfigs.addon
    if kc is not None:
        # 'Frames' is added to every region's handlers BEFORE the editor keymap ('3D View'), so a Space item
        # in '3D View' never fires (Frames Space -> screen.animation_play wins). Bind in Frames itself;
        # poll() restricts it to the 3D View so other editors still fall through to animation_play.
        km2 = kc.keymaps.new(name='Frames', space_type='EMPTY')
        kmi = km2.keymap_items.new('mayaskin.hotbox', type='SPACE', value='PRESS')
        _keymap_items.append((km2, kmi))
        _keymap_items.append((km2, km2.keymap_items.new('mayaskin.hotbox_style', type='M', value='PRESS', alt=True)))
        kmi2 = km2.keymap_items.new('screen.animation_play', type='V', value='PRESS', alt=True)
        _keymap_items.append((km2, kmi2))

def unregister():
    """Unregister the hotbox operator."""
    bpy.utils.unregister_class(MAYASKIN_OT_hotbox)
    bpy.utils.unregister_class(MAYASKIN_MT_hotbox_controls)
    bpy.utils.unregister_class(MAYASKIN_OT_hotbox_toggle_row)
    bpy.utils.unregister_class(MAYASKIN_OT_hotbox_style)

    # Remove keymap
    for km, kmi in _keymap_items:
        km.keymap_items.remove(kmi)
    _keymap_items.clear()
    _keymap_items.clear()