# Maya Skin for Blender — build spec

Goal: a Blender 5.2 add-on (`maya_skin/`) that makes Blender look and behave like Maya.
Reference for how everything should look/behave: `Maya_GUI_Reference.md` (cited below by line range — read only the lines you need).

## Rules for every module
- Blender 5.2 Python API only (`bpy`, `blf`, `gpu`). No third-party packages. No C changes.
- One module = one file `maya_skin/<name>.py` exposing `register()` and `unregister()`. Importing the module must have no side effects.
  `unregister()` must undo everything `register()` did (classes, keymap items, draw functions, handlers).
- Anything a user would want to tweak (colours, hotkeys, shelf buttons, menu contents) lives in `maya_skin/config/*.json`, loaded with
  `from .util import load_config` → `load_config("name.json")`. The Python reads config; it does not hard-code those lists.
- Class names: `MAYASKIN_OT_*`, `MAYASKIN_MT_*`, `MAYASKIN_PT_*`. Operator idnames: `mayaskin.*`.
- Do NOT edit `maya_skin/__init__.py`, `maya_skin/util.py`, `tests/smoke.py`, or another module's files. `__init__.py` already imports your module by name.
- Do not use Autodesk logos, icons or the word "Autodesk". Use Blender's built-in icons (`icon='...'`).
- Other agents work in this folder at the same time. Test only your module: `./run_tests.sh <name>`.
- Done = `./run_tests.sh <name>` prints `SMOKE OK` and your module appears in `LOADED:`. Add `tests/test_<name>.py` with a few `assert`s
  proving your module registered what it should (it runs inside Blender headless after register()).
- Headless note: in `-b` mode there is no window/screen; guard UI-only code (`if bpy.context.window is None: ...`) or defer it with
  `bpy.app.timers.register(...)`. Never crash in background mode.
- Explore Blender's own scripts when unsure of an API: `/Applications/Blender.app/Contents/Resources/5.2/scripts/` (e.g. `startup/bl_ui/space_topbar.py`, `presets/keyconfig/Industry_Compatible.py`, `presets/interface_theme/Blender_Dark.xml`).

## Modules

### theme — `theme.py`, `config/theme.xml`  (ref 1086-1097, 784-791)
Maya 2016+ flat dark-grey look. Start from a copy of Blender_Dark.xml and change colours: panels/backgrounds ~#444444, fields darker ~#2b2b2b,
headers lighter ~#5d5d5d, text #dcdcdc, selection/active highlight blue ~#5285a6, viewport gradient background (top #a3b1bf → bottom #3a3a3a style grey gradient),
grid mid-grey, axis X red/Y green/Z blue, active manipulator yellow, selected object light green (#40ff40-ish lead object), keyframes red.
`register()` applies the theme via `bpy.ops.script.execute_preset(filepath=..., menu_idname="USERPREF_MT_interface_theme_presets")`; also set viewport background to gradient.
Visuals: axes #ff3030/#30e030/#3030ff, gizmo hover yellow; verts purple/yellow, edges light-blue/orange, faces orange tint (UV editor green); channel states keyed red #dd2c2c, keyed-elsewhere pink, driven purple. `register()` also sets `preferences.view.gizmo_size=100` (restored on unregister).

### keymap — `keymap.py`, `config/keymap.json`  (ref 302-396, 543-737, 1104-1131)
Activate Blender's built-in **Industry Compatible** keyconfig (it is already Maya-like), then add overrides from `keymap.json` into an add-on keyconfig
(`wm.keyconfigs.addon`). JSON format: list of `{ "keymap": "3D View", "space_type": "VIEW_3D", "idname": "...", "type": "Q", "value": "PRESS", "ctrl": false, "shift": false, "alt": false, "properties": {...} }`.
Must cover: Q/W/E/R tools, T, Y (= `mayaskin.last_tool`, an operator in this module that remembers last non-QWER tool), G repeat last (`screen.repeat_last`),
F frame selected, A frame all, 4/5/6 wireframe/shaded/textured, F8 toggle object/edit, F9/F10/F11 vertex/edge/face, F2–F6 menu sets (call `mayaskin.menu_set` with `name` — operator is defined in `menus`, so just bind the idname),
Shift+Space maximise area, Ctrl+D duplicate, Ctrl+G group (collection), P parent / Shift+P unparent, arrow-key pick walking.

### menus — `menus.py`, `config/menusets.json`  (ref 162-205)
Replace the Topbar's menus with Maya's: File, Edit, Create, Select, Modify, Display, Windows, then the active menu set's menus, then Help.
`menusets.json`: `{ "common": {menuName: [items]}, "sets": {"Modeling": {menuName: [items]}, "Rigging": {...}, "Animation": {...}, "FX": {...}, "Rendering": {...}} }`,
item = `{"label": "...", "op": "mesh.primitive_cube_add", "props": {...}}` or `{"separator": true}` or `{"label": "...", "submenu": [items]}`.
Map each Maya item to the closest Blender operator. Operator `mayaskin.menu_set(name)` switches set (store in `bpy.context.window_manager`). Prepend a menu-set dropdown
on the left. Build menu classes dynamically from JSON. Override `TOPBAR_MT_editor_menus.draw` (save original, restore in unregister).

Option boxes: an item with `"options": true` stays a plain entry; the menu gets a trailing "Option Box" submenu (icon `MESH_PLANE`) listing "<Item> □" entries that call
`mayaskin.option_box(idname, props)` (a menu row with two buttons makes Blender inflate the popup to window width, so no in-row square).
The operator opens a popup (`invoke_popup`) listing the target's properties (drawn from a `layout.operator` pointer, one nesting level) with an Apply button.
(`screen.redo_last` can't be used: Python-called ops never become the "last operation".) Only mark items whose operator has real properties (not `object.modifier_add`).

### statusline — `statusline.py`  (ref 207-234)
A row under the menu bar (draw appended to `TOPBAR_HT_upper_bar` right side or a VIEW_3D header) with: New/Open/Save buttons, object/component mode toggle,
selection-mode buttons (vert/edge/face), snapping toggles (grid/curve/point/view plane → `tool_settings.snap_elements`), symmetry X toggle,
render buttons (render image, render settings), and the **input box**: mode enum (Absolute / Relative / Rename / Select by name) + text field + operator
`mayaskin.input_box` that applies it to the selection (absolute/relative = "x y z" move of active tool; rename numbered; select-by-name supports `*` `?` via fnmatch).

### shelf — `shelf.py`, `config/shelves.json`  (ref 236-253)
Tabbed shelf: a header/panel strip showing tabs (Poly Modeling, Curves/Surfaces, Sculpting, UV Editing, Rigging, Animation, Rendering, FX, Custom) and icon buttons for the active tab.
Put it in the VIEW_3D header region or a dedicated TOOL_HEADER — whichever renders as a horizontal strip above the viewport. Buttons from JSON:
`{"label": "Cube", "icon": "MESH_CUBE", "op": "mesh.primitive_cube_add", "props": {}}` or `{"label": "...", "icon": "...", "python": "code string"}` (run via operator `mayaskin.shelf_run`).
Active tab stored on window_manager. Include an operator to add the last-run operator to the Custom shelf (writes `shelves.json`).

### channelbox — `channelbox.py`  (ref 802-875)
A panel in the 3D View sidebar (N panel), tab "Channel Box": object name, then keyable channels Translate X/Y/Z, Rotate X/Y/Z, Scale X/Y/Z, Visibility, then custom properties;
section SHAPES (mesh data name), INPUTS (modifier stack names, each expandable to its main props). Animated fields show keyed state (Blender already tints animated props).
Right-click/"Key Selected" button keys the visible channels. Below: Layer Editor = collections list with V (visible), P (playback/viewport hide), T (template = unselectable), R (render) toggles,
plus "New layer from selection".

### attreditor — `attreditor.py`  (ref 876-908, Ctrl+A)
Sidebar tab "Attribute Editor" (VIEW_3D UI). Node tabs (`WindowManager.mayaskin_ae_node` dynamic enum): transform, shape (object data), one per material slot, one per modifier ("history"). Each node draws collapsible `layout.panel` sections (Transform Attributes, Pivots, Limit Information, Display, Node Behavior, Extra Attributes; mesh/camera/light/curve shape sections; Principled BSDF sockets; generic modifier props, capped at 15).
`mayaskin.toggle_attr_editor(force=False)` switches the sidebar category Channel Box <-> Attribute Editor (opens the sidebar); bound to Ctrl+A in keymap.json (Object Mode + 3D View) and listed in Windows menu.

### commandline — `commandline.py`  (ref 1028-1062)
Bottom-of-window **Command Line** row: the header of a thin text-editor area (marker `timeslider.CMD`, see layout) drawn by a `TEXT_HT_header` override (other text editors unchanged):
"Python" language menu (MEL listed but disabled), input field (`wm.mayaskin_command`; Enter runs it and clears it), grey read-only result field (red when the command failed), Script Editor button.
Operator `mayaskin.run_command` executes the string with `bpy` in scope; the result is the expression value, else what the command printed (`print(2+3)` -> 5). Errors set `mayaskin_command_error`.
Add `mayaskin.script_editor` that opens a new window with Info editor (history) on top and Text editor (input) below.

### layout — `layout.py`  (ref 84-160, 255-300, 909-943, 944-974)
Builds a workspace named "Maya Classic" when a window exists (timer after load + `load_post` handler; skip in background): left narrow Toolbar (tool box: select/lasso/move/rotate/scale),
centre 3D View (perspective, gradient bg, grid, view-axis gizmo bottom-left), right sidebar showing Channel Box tab, bottom block (top to bottom): Time Slider = Timeline ruler with key ticks (header hidden) + a playback-controls area at its right end, Range Slider row, Command Line row; Blender's status bar below = Help Line.
Outliner hidden by default, toggled by operator `mayaskin.toggle_outliner` (opens it as a left split). Quick Layout operators `mayaskin.quick_layout(kind)`: `single` (one persp view), `four` (quad view: `screen.region_quadview`), `persp_outliner`.
Scene defaults matching Maya: 24 fps, unit system metric with centimetres, playback range 1–120.

### marking_menus — `marking_menus.py`, `config/marking_menus.json`  (ref 467-509)
Maya marking menus as native Blender pie menus (hold-drag-release and click-to-open already behave like Maya).
- One pie Menu class per trigger: `MAYASKIN_MT_mm_rmb`, `_shift_rmb`, `_ctrl_rmb`, `_ctrl_shift_rmb`, `_a_lmb`, `_h_lmb`. Its `draw()` picks a
  context key (see JSON) and draws that menu: `pie = self.layout.menu_pie()`; Blender fills slots in the order W, E, S, N, NW, NE, SW, SE, so
  emit the 8 compass items in that order (empty slot → `pie.separator()`); the optional linear `list` goes into a `pie.column()` placed in the S slot
  (so S holds the list box instead of a single item when `list` is present).
- JSON: `{"triggers": {"rmb": {"keymaps": [...], "type": "RIGHTMOUSE", "shift": false, "ctrl": false, "key_modifier": null}, ...},
  "menus": {"rmb": {"object": {...}, "empty": {...}, "edit": {...}}, "shift_rmb": {"create": {...}, "object": {...}, "vert": {...}, "edge": {...}, "face": {...}}, ...}}`.
  A menu = `{"N": item, "NE": item, ..., "list": [items]}`; item = `{"label","op","props","icon"}` | `{"label","menu": "<menu idname to open as submenu>"}` | `{"label","prop": "tool_settings.use_snap"}` (data path from context).
- Context keys: rmb → `edit` if in edit mode, else `object` if an object is under/selected (use `context.active_object` selected), else `empty`;
  shift_rmb → `create` if nothing selected, `object` in object mode, else `vert`/`edge`/`face` from `tool_settings.mesh_select_mode`;
  others → `default`.
- Keymap items are added by this module into `wm.keyconfigs.addon` (keymaps "3D View" VIEW_3D and "Mesh"/"Object Mode" as needed) calling
  `wm.call_menu_pie` with `name`; hold-key triggers use KeyMapItem `key_modifier` (e.g. LEFTMOUSE with key_modifier 'W'). Removed in unregister.

### hotbox — `hotbox.py`, `config/hotbox.json`  (ref 510-542)
Maya's Hotbox as a modal operator `mayaskin.hotbox` bound to Space PRESS in the "3D View" keymap (and Alt+V → `screen.animation_play` in the "Frames" keymap, since Space no longer plays).
- invoke: remember press time and cursor position (region coords); add a POST_PIXEL draw handler on `bpy.types.SpaceView3D` and a 0.05 s event timer; RUNNING_MODAL.
- Overlay is drawn only once Space has been held longer than `tap_seconds` (config, default 0.2). Tap (released sooner, no click) → `screen.region_quadview` (Maya: single ↔ multi-pane).
- Overlay: whole region dimmed (black, alpha from config); centred on the press point, rows of labelled boxes:
  Recent Commands row, common menus row, panel menus row, then one row per menu set (row starts with a dim set-name label, e.g. "Modeling").
  Row items come from `hotbox.json` and `menusets.json`: common/menu-set menus are the classes built by menus.py (`menus._cls_name("common", name)`,
  `menus._cls_name(set, name)`); panel row items name Blender menus (e.g. `VIEW3D_MT_view`); an item may instead be an operator (`{"label","op"}`).
  Hovered box is highlighted (selection blue #5285a6); text drawn with `blf`, sized by `preferences.system.ui_scale`.
- Zones: the rectangle around all rows is Center; above it North, below South, left West, right East.
- Mouse press (any button) on a row item → end overlay, then `wm.call_menu(name=…)` (or run the op). Press in a zone → end overlay, then
  `wm.call_menu_pie(name="MAYASKIN_MT_mm_hb_<n|s|e|w|c>")` — these pies are defined as triggers with `"keymaps": []` in `marking_menus.json`.
- Space release or Esc → end. Ending always removes draw handler + timer and redraws.
- Pure helpers (testable headless): `build_layout(cx, cy, scale) -> list of (x0, y0, x1, y1, item)`, `zone_at(x, y, layout) -> 'n'|'s'|'e'|'w'|'c'|None` (None = over an item).

### preselect — `preselect.py`, `config/preselect.json`  (ref 379-383, 1131)
Maya pre-selection highlight in mesh Edit Mode: the vertex / edge / face under the cursor (per active select mode) highlights before clicking —
red if unselected, green if already selected. Blender has no API for this, so:
- **Watcher**: modal operator `mayaskin.preselect_watch` started once per window (timer after register + `load_post`; skip in background), returns
  `{'PASS_THROUGH'}` for every event so it never blocks input. On MOUSEMOVE (throttled to ≤ 60 Hz) while `context.mode == 'EDIT_MESH'`: find the
  VIEW_3D area + WINDOW region under `event.mouse_x/mouse_y` (window coords), compute the hit, store it in a module-level dict, tag that area for redraw.
  When the hit changes to nothing, clear and redraw. Stops itself (CANCELLED) when the module is unregistered (module flag).
- **Hit test**: `bmesh.from_edit_mesh(obj.data)`; `mathutils.bvhtree.BVHTree.FromBMesh(bm)` (rebuild when face/vert counts change or every
  0.25 s, for meshes under `max_faces` in config); ray from `bpy_extras.view3d_utils.region_2d_to_origin_3d / region_2d_to_vector_3d`, transformed to
  object space with `matrix_world.inverted()`. Face mode → hit face. Vertex mode → the hit face's vertex nearest the cursor in screen space
  (`location_3d_to_region_2d`). Edge mode → the hit face's edge nearest the cursor (2D point-to-segment distance). Store world-space geometry
  (points / segments / triangles via `face.calc_...` or loop triangles) + `selected` flag.
- **Draw**: `SpaceView3D.draw_handler_add(..., 'WINDOW', 'POST_VIEW')`; `gpu.state.depth_test_set('NONE')`, blend ALPHA. Vertex: `POINT_UNIFORM_COLOR`
  shader with `gpu.state.point_size_set`; edge: `POLYLINE_UNIFORM_COLOR` (uniforms `viewportSize`, `lineWidth`); face: `UNIFORM_COLOR` triangles at
  alpha 0.3 plus polyline outline. Colours/sizes from `preselect.json`: `{"enabled": true, "unselected": [1,0.25,0.25,1], "selected": [0.3,1,0.3,1],
  "point_size": 10, "line_width": 3, "face_alpha": 0.3, "max_faces": 200000}`.
- Toggle: WindowManager bool `mayaskin_preselect` (default from config) — draw/watch do nothing when off.
- Pure helper for tests: `nearest_index_2d(cursor, points) -> int` and `seg_dist_2d(p, a, b) -> float`.

### panelmenus — `panelmenus.py`, `config/panelmenus.json`  (ref 740, 760-770)
Maya's per-panel menu bar (View, Shading, Lighting, Show, Renderer, Panels) + Panel Toolbar in every 3D View header (replaces `VIEW3D_HT_header.draw`, original kept and restored;
must register AFTER `statusline`, which installs its own header draw; Sculpt/Paint etc. modes fall through to the previous draw). Header = editor type, mode selector, six menus,
Status Line only when there is no shelf area (`shelf.has_shelf`), then the toolbar icon row. JSON: `{"menus": {Name: [items]}, "toolbar": [[items], ...]}` (one inner list per button group);
item = `{"label", "op", "props", "icon"}` | `{"label", "prop": "<dotted path from context, e.g. space_data.shading.type>", "value": <enum value, optional>, "icon"}` | `{"label", "submenu": [...]}` |
`{"label", "popover": "<panel idname>"}` | `{"cameras": true}` (scene camera list via `mayaskin.panel_camera`) | `{"separator": true}`. Menu classes `MAYASKIN_MT_panel_<Name>` (submenus `..._<Name>_<index>`).
Toolbar buttons are drawn icon-only, props as toggles so state shows.

### Maya bottom rows — `layout.py` (`_add_bottom`, `_tidy_bottom`), `timeslider.py` (painting/ops), `commandline.py`
Built from the Timeline by repeated `area_split`, one step per timer tick (a split leaves two Timelines whose geometry is valid only a tick later, so the next step converts the right one: lowest = Command Line / Range Slider, right-most = playback controls).
Rows are text editors without a text, identified by `SpaceTextEditor.tab_width` (5 playback, 6 range, 7 cmd; `timeslider.area_kind`), so they survive dragging, file load and restarts; `_add_bottom` only creates what is missing (idempotent; upgrade from the old layout adds each once).
`_tidy_bottom` (a tick later, inside `temp_override`) hides header/footer/UI/line numbers of those areas and the Timeline header. Heights: ruler 56 pt, rows 26 pt (pt = `ui_scale` px); the old over-tall Timeline is resized once, only when rows are missing.
- **Playback controls** (painted, gpu/blf): current-frame field (drag = scrub, click = type popup) + 8 buttons (go to start, prev key, prev frame, play backwards, play/pause, next frame, next key, go to end). Clicks: keymap op `mayaskin.bb_click` (Text keymap, poll = area_kind).
- **Range Slider** (painted): [anim start][playback start][range bar][playback end][anim end] [fps menu][Character (disabled, Blender has no character sets)][Anim Layer menu = `channelbox` registry][Auto Key (red when on)][Animation Preferences popover `MAYASKIN_PT_animprefs`].
  Anim range = `frame_start/end`, playback range = preview range (`use_preview_range`). Range bar: track = anim range, lighter inner bar = playback range, grips at both ends (drag = resize), middle drag = slide, double-click = toggle full range / previous range.
  Pure helpers (tested): `range_drag(mode, s, e, d, lo, hi)`, `parse_frame`, `playback_range`, `set_playback_range`, `set_field`, `toggle_full_range`. Typed values: `mayaskin.bb_field` props dialog.
- Painted areas redraw from `frame_change_post` and a 0.3 s watcher timer (pause via Space, fps, ranges, Auto Key, layer changes).
- The Timeline header widgets (`_draw_timeline`) remain for Timelines outside Maya Classic.

### viewport HUD (Heads Up Display) — `viewport.py` + Show > Heads Up Display in `panelmenus.json`  (ref 14.8)
WindowManager bools `mayaskin_hud_{camera,axis,poly,object,focal,frame,fps}` (camera names and view axis default on like Maya, the rest off). POST_PIXEL draw per 3D view, light grey text,
offset clear of the tool header / toolbar / N panel / navigation gizmo. Poly Count top-left: rows Verts/Edges/Faces/Tris/UVs, columns scene | selected objects | selected components (components only in mesh Edit Mode);
counts come from evaluated meshes, cached and recomputed only after a `depsgraph_update_post`/`load_post` (`_stats["dirty"]`); selected-component verts/edges/faces read live from `total_*_sel`. Object Details top-right (name, distance from camera, translate/rotate/scale);
Focal Length / Current Frame / Frame Rate bottom-right (frame rate = scene fps, not measured playback). `poly_rows(ctx)` is the testable helper. UVs = loop count of the active UV layer (Maya counts unique UVs).

### Help Line — `commandline.py` (`help_text`), `config/helpline.json`
Status-bar label at the left of the status bar (the Command Line moved to its own row): "<Mode> | <tool help>", tool help looked up by the active tool idname (`tools`), else `default`; Blender's own input hints follow if room. Not hover-based (Blender exposes no hovered-button description).

### Modeling Toolkit — `modtoolkit.py`  (ref 10.5-10.9, 19.2)
Sidebar tab "Modeling Toolkit" (VIEW_3D UI) next to Channel Box / Attribute Editor; `mayaskin.toggle_modtoolkit` shows/hides it (not yet wired into a menu). All buttons are `mayaskin.mtk(kind=…)`; state is plain Blender tool settings.
- Header: Object / Vertex / Edge / Face / UV (UV = face mode) + Multi-Component (all three `mesh_select_mode` flags). Each enters Edit Mode on the active mesh first.
- Selection: Pick / Marquee / Drag = `builtin.select` / `select_box` / `select_circle`; Camera-Based Selection = inverse of shading X-Ray; Soft Selection (`use_proportional_edit[_objects]`, same flag as the B hotkey), Falloff, Radius (`proportional_size`), Connected; Symmetry X/Y/Z = `mesh.use_mirror_x/y/z`.
- Transform Constraint: Off (snap off) / Edge (invokes `transform.edge_slide`, Blender has no edge constraint) / Surface (`use_snap` + `FACE_PROJECT`).
- Components: Bevel `builtin.bevel`, Bridge `mesh.bridge_edge_loops`, Connect `mesh.vert_connect_path`, Extrude `builtin.extrude_region`, Multi-Cut `builtin.knife`, Quad Draw `mayaskin.quad_draw` (modal retopo on the Modify > Make Live surface, `mayaskin.make_live`, scene prop `mayaskin_live`), Target Weld = `builtin.move` with vertex snap + auto-merge on. Tool is re-applied 0.1 s later because `keymap._carry_tool` otherwise restores the Move/Select tool after the mode switch.
- Insert Edge Loop (`mayaskin.insert_loop`, ref 19.2): hover an edge = red pre-selection highlight + dashed yellow preview of the loop through the quad ring (`ring_edges`/`ring_points`, `dashes`; depth-tested LESS_EQUAL, nudged 0.4 % towards the viewer; rebuilt on MOUSEMOVE only when edge/fraction/settings change, BVH cached per mesh size). Press+drag slides, release inserts; Shift = 10 % steps; Q / Esc exit; status text "Insert Edge Loop Tool: Click and drag on an edge to insert a loop. Hover to preview." Settings are WindowManager props read on every event (so sidebar edits apply live), drawn by `draw_il_settings` in Components and Tool Settings, and shown by the Mesh Tools option box (`optbox` dialog, OK starts the tool): `mayaskin_il_mode` RELATIVE | EQUAL (loop kept at the clicked world distance from the nearer end of the clicked edge across the whole ring; vertices placed directly, `ring_facs`) | MULTIPLE (`mayaskin_loops` evenly spaced loops, on press, no slide); `mayaskin_il_auto` (off = click start edge/drag position, then click an end edge on the same ring: `insert_partial` splits only those ring edges, shorter way round a closed ring, the two outer neighbour faces become n-gons; Multiple always uses the full ring); `mayaskin_il_angle` (new loop edges marked sharp when the face angle exceeds it, 180 = untouched). Maya "Use equal multiplier" has no Blender counterpart (Multiple is always evenly spaced) and is omitted. `insert_loop(..., mode, angle)` keeps its old signature defaults for Multi-Cut / Quad Draw.
- Tool Settings: active tool name, plus snap/merge toggles for Quad Draw / Target Weld and the tool's operator properties for Extrude/Bevel/Knife/Loop Cut.

### cameratools — `cameratools.py`, View menu in `config/panelmenus.json`  (ref 8.3, 8.4, 8.6, 14.1)
`mayaskin.camera_tool(kind)`: persistent modal, plain LMB drag runs the native view op (TUMBLE/ORBIT/AZ_EL=`view3d.rotate`, TRACK=`move`, DOLLY=`dolly`, ROLL=`view_roll`); ZOOM (focal length) and YAW_PITCH (eye fixed) are done by hand. Q (also selects Select tool) / Esc / RMB exits; Alt-drag and other events pass through.
Bookmarks: `Scene.mayaskin_bookmarks` (name, loc, rot, dist, persp, lens), ops `bookmark_add/goto/remove/editor` (goto = 0.3 s timer lerp inside `temp_override`, `lerp_view` is the pure helper), menu `MAYASKIN_MT_bookmarks` (panelmenus item `{"label", "menu": "<Menu idname>"}`).
`pan_zoom_2d(sticky)`: camera view only (switches to it); MMB pans `view_camera_offset`, LMB/RMB zooms `view_camera_zoom`. `\` (BACK_SLASH) = held modal; menu/toolbar = sticky toggle (click again or Esc/Q ends). `pan_zoom_2d_reset`. Also `view_home` (Default View, Perspective bookmark), `look_at_selection`. View menu also has Previous/Next View (`mayaskin.view_history`) and Camera Settings (lens, clip planes).

### renderview — `renderview.py`  (ref 13.11, 18, 19.4)
- `mayaskin.playblast` (Windows > Playblast, Animation/Render sets; menu items have `options` so the Option Box shows its props, last-used values are remembered by Blender): runs `render.opengl(animation=True)` in the first VIEW_3D area found.
  Props: `scale` 0.5, `frame_range` TIMESLIDER (preview range if on) | START_END, `fmt` MP4 (FFMPEG H.264, name from `render.frame_path`, e.g. `playblast_Scene0001-0010.mp4` in `bpy.app.tempdir`) | PNG sequence, `ornaments` (overlays), `filepath` (empty = temp), `view` (opens with `open`; tests pass False).
  Scale is applied to resolution_x/y rounded to even numbers (H.264 rejects odd sizes), percentage forced to 100; all render settings, frame range and overlay state are restored in `finally`. Refuses in background mode.
- `mayaskin.render_view` opens a floating Image Editor window (pointer kept in `_rv`) showing "Render Result"; `mayaskin.render` (Status Line clapperboard, Render set) opens it, sets `preferences.view.render_display_type='NONE'` (no Blender render window), runs `render.render(INVOKE_DEFAULT)`, and the pref is restored by `render_complete/cancel` handlers, on error and on unregister.
  Assigning `space.image` must NOT use `temp_override` inside render handlers/timers (crashes Blender); plain RNA assignment is used.
- Render View header extras (any Image Editor on Render Result): Render, Snapshot (`rv_snapshot`: saves the result to a PNG, packs it as image "Snapshot n" with fake user), Keep Image (`rv_keep`: next render slot, grows past the 8 pre-allocated), Remove Image (`rv_remove`: remove slot, or clear if last), prev/next (`rv_step`, Ctrl+Left/Right in the Image keymap = Maya 13.11), Region render (`render.use_border`), IPR (`mayaskin.ipr`: toggle Rendered shading in the 3D view, previous shading restored).
- `mayaskin.render_settings`: floating Properties editor with `space.context='RENDER'` (window title cannot be changed).
- Not done: time slider right-click Playblast; Maya's Render View keeps images by name, here by Blender render slot.

### outliner / selsets — `outliner.py`, `selsets.py`
Outliner: header "Display" menu (Shapes, Hierarchy, Show Collections, object-type filters) appended to `OUTLINER_HT_header`; MMB-drag an item onto another parents it keeping the world transform, onto empty space unparents (`mayaskin.outliner_mmb_parent`, addon keymap "Outliner"). Double-click rename and F = show active come from Industry Compatible. The hidden "persp" camera lives in the view-layer-excluded collection "persp (hidden)" (renders, not listed).
Quick Select Sets: `scene.mayaskin_selsets` (name + object pointers), ops `mayaskin.selset_create/select/delete`, menu `MAYASKIN_MT_selsets` (Create > Sets > Quick Select Set..., Edit > Quick Select Sets).

### UV Toolkit — `uvtoolkit.py`  (ref 19.2)
Sidebar tab "UV Toolkit" in the UV Editor UI region (poll: `show_uvedit`). All buttons are `mayaskin.uvt(kind=…)`; each enters Edit Mode on the active mesh first. Settings are `Scene.mayaskin_uvt_{map,td,method,margin,iter,rotate}`.
- Top: Vertex/Edge/Face/UV Shell (`uv_select_mode`, or `mesh_select_mode` when UV Sync is on; Blender 5.2 has no shell mode so UV Shell = Face), Pick/Box/Drag (`builtin.select[_box|_circle]` for IMAGE_EDITOR), Sync toggle.
- Pin (`uv.pin`, invert, `select_pinned`, Pin UV Shell = `select_linked` + pin); Select (shell, grow/shrink, overlapping, similar-by-area).
- Transform: Rotate ±90 = `transform.rotate`, Flip U/V = `transform.resize` (-1); Align Left/Right/Top/Bottom/Center U/V and Straighten = `uv.align`; Orient Shells = `uv.align_rotation`; Snap to Pixels; Normalize = `uv.average_islands_scale`. Texel Density Get/Set (Map Size): pure helpers `texel_density`/`set_texel_density` (px per unit = sqrt(UV area / 3D area incl. object scale) * map size; Set scales each shell about its centre).
- Create: Automatic (`smart_project`), Camera-Based (`project_from_view`, needs a 3D View in the window), Cylindrical, Spherical, Planar X/Y/Z/Best (own Python projection, fitted to 0..1).
- Cut and Sew: Cut `uv.rip`, Sew/Move and Sew `uv.stitch`, Split `select_split`, Stitch Together `uv.weld`, Create Shell (seam around selected faces + unwrap).
- Unfold (`uv.unwrap` method/margin), Optimize (`minimize_stretch`); Layout (`pack_islands` with margin/rotate), Unstack, Stack Similar (`stack_shells`: shell bbox centres moved onto the first shell), Orient to Edges, Distribute U/V (`arrange_islands`).
- Texel density, Stack and Planar work on mesh-selected faces (UV selection state is not exposed to bmesh in 5.2). Not implemented: Select Shell Border, Tile Padding, Contour Stretch.

### Hotkey Editor — `hotkeyeditor.py`, user file via `keymap.py`  (ref 21.4)
`mayaskin.hotkey_editor` (wide 900px props dialog "Hotkey Editor"; menu: Windows > Settings/Preferences > Hotkey Editor) lists every item `keymap.py` registered from `keymap.json` (`keymap._entries`), 14 per page, with search (command / key / keymap / idname) and a Maya category filter (Edit/Display/Selection/Modify/Animation/Windows/Tools/Other; optional `"category"` and `"label"` fields in a JSON entry win over the heuristics). Click a row to edit the live addon KeyMapItem: native "Press a key" capture (`prop(kmi, "type", full_event=True)`), Ctrl/Shift/Alt/Cmd, value; conflict warning (`keymap.find_conflict`: same keymap, enabled, same combo); Restore Default / Restore All. Edits are live; **Save** writes only changed items to `maya_skin_hotkeys_user.json` (`bpy.utils.user_resource('CONFIG')`, env `MAYASKIN_HOTKEYS_USER` overrides) which `keymap.register()` applies over `keymap.json`. Missing/corrupt file = ignored. Cancel keeps live edits for the session but does not save. Cmd twins are rebuilt on Save/Cancel/Restore.

### rigging — `rigging.py`  (ref 3.2 Rigging set, 19.3)
Maya joints mapped onto Blender armatures (a joint = a bone's head; the last joint is a short stub bone). Pure helpers (used by tests): `add_joint/remove_joint/build_chain/mirror_joints/make_ik/bind_skin/unbind_skin/bind_pose`.
- `mayaskin.joint_tool` (Skeleton > Joint Tool, shelf): modal; creates armature "skeleton1" (Octahedral, show_in_front, no axes) or extends the selected armature (from its active bone). LMB places `jointN` on the view plane through the previous joint (3D cursor for the first), each a child of the previous (first child connects the parent's tail); LMB within 14 px of a joint branches from it; Backspace removes the last; Enter/Esc/RMB finish into Object Mode with the armature selected. Navigation passes through.
- `mayaskin.mirror_joint` (Edit Mode, option box: plane YZ/XZ/XY, search/replace names; no match appends `_mirror`; parent mirrored when also mirrored else original parent). Insert Joint = `armature.subdivide`, Remove = `armature.delete`, Orient = `armature.calculate_roll` (option boxes).
- `mayaskin.ik_handle` (Pose Mode: select start bone, then end bone active): IK constraint on the end bone, `chain_count` = bones from end up to start, Empty `ikHandleN` at the end bone's tail as target. No pole, no two-click modal.
- `mayaskin.bind_skin` (mesh + skeleton selected in either order; method Heat Map = automatic weights / Closest Distance = envelope), `unbind_skin` (removes Armature modifier, joint vertex groups optionally, unparents keeping transform), `go_to_bind_pose` (clears all pose transforms of the selected/bound skeleton).
- `mayaskin.paint_weights` (Skin menu, shelf): bound mesh -> Weight Paint with its armature in Pose Mode (click bones to pick the influence) and sidebar tab "Paint Skin Weights": influence list (vertex groups of joints), Replace/Add/Scale/Smooth (`mayaskin.paint_op`: Draw brush blend MIX/ADD/MUL, Smooth = Blur brush), Value (weight), Opacity (strength), Radius, Normalize/Prune.
- Not done: Bind to selected joints only, skin-weight max-influences/dropoff options, Reroot, pole vector.

### project — `project.py`  (ref 3.3 File menu)
Maya projects. Current project + last 10 (`recent`) persist in `maya_skin_project.json` (`bpy.utils.user_resource('CONFIG')`, env `MAYASKIN_PROJECT_CONFIG` overrides), read lazily on use (never in `register()`); missing/corrupt = no project. A folder is a project if it has `workspace.mel` or the marker `maya_skin_project.json` (holds the editable folder `rules`).
- File > Set Project... (`mayaskin.project_set`): directory file browser; option "Create default workspace" (default on) creates scenes, sourceimages, images, renderData, movies, cache, assets, data, scripts, sound, clips + marker when the folder is not a project (off = refuses). Also sets `scene.render.filepath` to `<project>/images/` when it is "" or "/tmp/" (and on every file load via `load_post`).
- File > Project Window... (`mayaskin.project_window`): dialog with project name/path, editable rule per folder, Accept saves to the marker, "New / Set Project..." button. File > Recent Projects = `MAYASKIN_MT_recent_projects`.
- File > Open... / Save As... = `mayaskin.project_open` / `project_save_as`: file browser starts in `<project>/scenes` (Save As filename = current file name or untitled.blend); no project = plain Blender ops.
- File menu top shows disabled label "Project: <name>" (prepended to `MAYASKIN_MT_common_File`).
- Playblast (`renderview.py`) writes to `<project>/movies/` when a project is set and no filepath is given.
- Not done: image texture browse defaulting to sourceimages; workspace.mel is only detected, never parsed or written; no per-project file rules beyond folder names; Maya's Edit Project "Current Project" combo not replicated.

### Marking Menu / Shelf editors (Windows > Settings/Preferences)
`mayaskin.marking_menu_editor` (in `marking_menus.py`): pick a menu (e.g. "RMB over object"), edit the 3x3 compass slots and overflow list (label, operator, props JSON, "Pick from Last Command"), Save / Reset to Default. Saved menus go to `marking_menus_user.json` in the user CONFIG dir (env `MAYASKIN_MM_USER` overrides); at register the file is merged over `marking_menus.json` per menu (corrupt/unknown entries ignored). Saving applies live (`apply_menu` rebuilds that menu's `_cfg` entry and submenu classes).
`mayaskin.shelf_editor` (in `shelf.py`, also in the shelf options menu): shelves (new/rename/delete/reorder) and buttons (reorder/add/delete, label, annotation, icon, icon text, operator+props JSON or one-line Python). Edits write `config/shelves.json` immediately (same file Add to Shelf uses).

Shift+drag manipulator extrude (`hotkeys.py`, `mayaskin.shift_extrude`): Edit Mode mesh, Move/Rotate/Scale tool, face or edge component mode with a selection. Shift+LMB drag starting on a gizmo handle runs `mesh.extrude_region` in place, then invokes `transform.translate/rotate/resize` (or `trackball` for the rotate centre) with that handle's `constraint_axis`, `orient_type` = transform orientation slot 0 and `release_confirm`; one Ctrl+Z undoes both. Keymap item: "Generic Gizmo Maybe Drag" LEFTMOUSE CLICK_DRAG shift (the xform gizmo group's keymap: plain drag = `gizmogroup.gizmo_tweak` there, Shift+click passes through to the normal selection toggle, and that keymap only runs while a gizmo part is highlighted, so Shift+drag elsewhere is untouched Shift box-select). Blender cannot hit-test its gizmo from Python, so `manip_hit` recomputes the handle layout (`_G` fractions of `gizmo_size * dpi/72`, calibrated against screenshots: Move arrow 1.24, Scale arrow 1.05, plane squares 0.42..0.72, centre ring 0.2, rotate rings 1.0, outer view ring 1.2) from the pivot-point centre and orientation axes; a miss returns PASS_THROUGH (Blender then does its normal gizmo drag). Press point = `event.mouse_prev_press_x/y`. Vertices: no special behaviour. Limits: Normal orientation's X/Y tangents are approximated (Z exact); a handle Blender highlights but `_G` misses falls back to a plain gizmo drag.
