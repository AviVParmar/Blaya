# What Makes Maya *Maya*
***A complete field guide to the Autodesk Maya user interface***

> **Scope.** This document catalogues the Maya GUI as of the 2026–2027 releases (Maya 2027 shipped in March 2026; 2027.x point releases followed). Where behaviour changed recently, the older behaviour is noted, because many long-time users' muscle memory comes from earlier versions. Everything here is described in my own words from Autodesk's documentation and other sources listed at the end.
>
> **Purpose.** It is written as a reference for anyone who wants to *recreate the Maya experience* elsewhere (for example, as a "Maya skin" for Blender). So, besides listing what exists, it tries to explain *why each piece feels the way it does*. Section 22 maps every major element to a Blender equivalent and rates how hard it is to replicate.

---

## Table of contents

1. [The Maya philosophy: the ideas underneath the interface](#1-the-maya-philosophy)
2. [Anatomy of the main window](#2-anatomy-of-the-main-window)
3. [Main menu bar and menu sets](#3-main-menu-bar-and-menu-sets)
4. [The Status Line](#4-the-status-line)
5. [Shelves](#5-shelves)
6. [Tool Box and Quick Layout buttons](#6-tool-box-and-quick-layout-buttons)
7. [Workspaces, docking, panels and layouts](#7-workspaces-docking-panels-and-layouts)
8. [Camera navigation](#8-camera-navigation)
9. [Selection](#9-selection)
10. [Tools, manipulators, pivots, snapping, soft selection and symmetry](#10-tools-manipulators-pivots-snapping-soft-selection-and-symmetry)
11. [Marking menus](#11-marking-menus)
12. [The Hotbox](#12-the-hotbox)
13. [Default hotkeys (complete reference)](#13-default-hotkeys)
14. [The view panel (viewport) in depth](#14-the-view-panel-in-depth)
15. [Channel Box and Layer Editor](#15-channel-box-and-layer-editor)
16. [Attribute Editor](#16-attribute-editor)
17. [Outliner](#17-outliner)
18. [Time Slider, Range Slider and playback controls](#18-time-slider-range-slider-and-playback-controls)
19. [Every other editor](#19-every-other-editor)
20. [Command Line, Script Editor, Help Line: the scripting surface](#20-the-scripting-surface)
21. [Customisation, preferences and visual design language](#21-customisation-preferences-and-visual-design-language)
22. [Recreating Maya in Blender: element-by-element map](#22-recreating-maya-in-blender)
23. [Version timeline of notable UI changes](#23-version-timeline)
24. [Sources](#24-sources)

---

## 1. The Maya philosophy

Before cataloguing widgets, it helps to name the ideas that make Maya *feel* like Maya. If you copy every button but miss these, the result will not feel right.

### 1.1 Everything is a command
Every menu item, shelf button, hotkey, marking-menu entry and manipulator drag ultimately runs a MEL (or Python) command. The Script Editor can echo every command as it happens, and the Command Line accepts the same commands. Menus, shelves, hotkeys and marking menus are just different *entry points* into one shared library of "runtime commands". This is why a user can Ctrl+Shift-click any menu item to turn it into a shelf button, or drag script text onto a shelf, or bind any menu item to a hotkey.

### 1.2 Many roads to every action
Maya deliberately offers 4–6 ways to do the same thing:
- main menu (with a **□ option box** for settings),
- shelf button,
- hotkey,
- marking menu (radial, gesture-driven),
- the **Hotbox** (all menus, under the cursor, on the spacebar),
- the Command Line / Script Editor.

Beginners use menus; experts hide nearly all UI and work from hotkeys, marking menus and the Hotbox. Maya's documentation openly recommends this progression, noting you can hide every interface element and rely on the hotbox, hotkeys and marking menus instead.

### 1.3 Cursor-centric, gestural interaction
Marking menus appear *under the mouse*, are chosen by *direction* rather than precise targeting, and can be "flicked" without waiting for the menu to draw. Holding a key and clicking (e.g. hold **W** + left-click) opens a context marking menu for that tool. The muscle memory becomes a gesture vocabulary.

### 1.4 The QWERTY tool model
The left hand rests on Q/W/E/R/T/Y: Select, Move, Rotate, Scale, Show Manipulator, Last Tool. Tools are *modal* (you are "in" the Move tool), and each draws a colour-coded manipulator (X red, Y green, Z blue, active handle yellow).

### 1.5 The node/attribute model is visible everywhere
Maya's scene is a dependency graph of nodes with attributes. The UI exposes this directly:
- the **Channel Box** shows keyable attributes plus the INPUTS (construction history) and OUTPUTS nodes;
- the **Attribute Editor** shows one *tab per connected node*;
- the **Outliner**, **Hypergraph** and **Node Editor** show the hierarchy and connections.
Construction history (e.g. `polyCube1` feeding `pCubeShape1`) stays editable after the fact, which is a core part of how modelling "feels" in Maya.

### 1.6 Options boxes, tear-offs and repeatability
Almost every action menu item has a small **option box (□)** to the right that opens its settings window; the settings persist and are reused next time. Any menu can be **torn off** into a floating palette via the dashed line at its top. **G** repeats the last command; **Shift+G** repeats it at the mouse position; **Y** re-activates the last tool.

### 1.7 Context sensitivity
Right-click does different things depending on what's under the cursor (object, component, empty space, editor), and modifiers (Shift, Ctrl, Ctrl+Shift) change the right-click menu's whole purpose (create/edit, convert selection, tool settings).

### 1.8 Menu sets instead of one giant menu bar
Seven menus are permanent; the rest swap based on the active *menu set* (Modeling, Rigging, Animation, FX, Rendering), switched with F2–F6.

### 1.9 Everything is customisable and scriptable
Shelves, hotkeys, marking menus, the Hotbox, menu sets, workspaces, colours, and even the UI itself (built on Qt and scriptable via MEL/Python/PySide) are user-editable.

---

## 2. Anatomy of the main window

### 2.1 Layout diagram (default "Maya Classic"/General workspace)

```
┌──────────────────────────────────────────────────────────────────────────────────────────┐
│ [Menu set ▼] File Edit Create Select Modify Display Windows │ <menu-set menus> … Help    │ Workspace: [Maya Classic ▼] 🔒
├──────────────────────────────────────────────────────────────────────────────────────────┤
│ STATUS LINE: [Modeling▼] ┊ New Open Save ┊ [Objects▼] ◫◫◫ masks… 🔒 ✦ ┊ snaps ⊞ ⌒ • ⊙ ▭ ◎ ┊ │
│              history ┊ render buttons ┊ [⇥ input box] ┊ 👤 account ┊ MTK HIK AE TS CB      │
├──────────────────────────────────────────────────────────────────────────────────────────┤
│ SHELF TABS:  Curves/Surfaces | Poly Modeling | Sculpting | UV Editing | Rigging | Animation…│
│ [⚙▼] [icon][icon][icon][icon][icon][icon][icon]…                                         │
├────┬──────────────────────────────────────────────────────────────────┬────────────────────┤
│TOOL│ View  Shading  Lighting  Show  Renderer  Panels         (panel menu bar)│ Channel Box / │
│BOX │ [panel toolbar icons ......................................] │ Layer Editor     │
│ ↖  │                                                              ⬚ ViewCube│ (tabbed sidebar: │
│ ◌  │                                                                  │  Channel Box,    │
│ ✎  │                     V I E W   P A N E L                           │  Attribute Ed.,  │
│ ✥  │                    (persp camera, gradient bg, grid)              │  Modeling        │
│ ⟳  │                                                                  │  Toolkit, …)     │
│ ⤢  │                                                                  │                   │
│────│ ⊥ view axis                persp                           HUD   │ ───────────────── │
│ ▣  │                                                                  │ Display | Anim    │
│ ⊞  │                                                                  │ (Layer Editor)    │
│ ◧  │                                                                  │                   │
│ ☰  │                                                                  │                   │
├────┴──────────────────────────────────────────────────────────────────┴────────────────────┤
│ TIME SLIDER: |1  |5  |10 … keys (red ticks) … bookmarks above … cache stripe ……| [cur frame]│ ⏮⏪◀▶⏩⏭│
│ RANGE SLIDER: [anim start][play start][=====range bar=====][play end][anim end] 🔖 │ No Character ▼ │ No Anim Layer ▼ │ 24fps ▼ ↻ 🗄 🔊 🔑 ⚙ │
├──────────────────────────────────────────────────────────────────────────────────────────┤
│ MEL ▸ [command line input …………………………………] [result field ……………………]  [Script Editor btn] │
│ Help Line: "Select Tool: select an object"                                               │
└──────────────────────────────────────────────────────────────────────────────────────────┘
```

### 2.2 Numbered elements (Autodesk's own breakdown, in my words)
Autodesk's interface overview numbers 19 main elements. In order:

| # | Element | What it is |
|---|---|---|
| 1 | **Menu Sets** | Drop-down that switches the right-hand half of the menu bar between Modeling, Rigging, Animation, FX, Rendering. |
| 2 | **Menus** | Main menu bar; also panel menus inside each view and menus in option windows. The **Application Home** (house icon) sits in the top-left corner and lists recent files, learning content and What's New. |
| 3 | **Status Line** | Icon toolbar for file ops, selection modes/masks, snapping, history, rendering, the quick input field, and sidebar toggles. Vertical dividers collapse/expand icon groups. |
| 4 | **User Account menu** | Sign-in, licence management; trials show days remaining. |
| 5 | **Shelf** | Tabbed icon toolbars per workflow, fully customisable. |
| 6 | **Workspace selector** | Far right of the menu bar; switches saved window arrangements. |
| 7 | **Sidebar icons** | Right end of the Status Line: Modeling Toolkit, HumanIK, Attribute Editor, Tool Settings, Channel Box/Layer Editor (open by default). Tools open as tabs in the sidebar; click the current tab to collapse the pane; drag tabs to reorder; right-click tabs for more. |
| 8 | **Channel Box** | Fast attribute/keyframe editing for the selection. |
| 9 | **Layer Editor** | Display Layers and Animation Layers. |
| 10 | **View panel** | Camera views (one or several) or any editor; each has a Panel Toolbar. |
| 11 | **Tool Box** | Select/Lasso/Paint Select/Move/Rotate/Scale (Q/W/E/R, T for manipulators, Y last tool). |
| 12 | **Quick Layout / Outliner buttons** | Three one-click layout buttons plus an Outliner button. |
| 13 | **Time Slider** | Time ruler, key ticks, current time indicator, Cached Playback status line, Time Slider Bookmarks; playback controls on the right. |
| 14 | **Range Slider** | Animation start/end and playback start/end. |
| 15 | **Playback controls** | Transport buttons. |
| 16 | **Anim/Character menus** | Current Animation Layer and Character Set. |
| 17 | **Playback options** | Frame rate, looping, Cached Playback, audio, Auto Key, Time Slider preferences. |
| 18 | **Help Line** | Short description of whatever you hover; step-by-step prompts for active tools. |
| 19 | **Command Line** | Single-line MEL/Python input on the left, result on the right. |

### 2.3 Showing, hiding and maximising
- **Windows > UI Elements** toggles: Status Line, Shelf, Time Slider, Cut Slider, Range Slider, Command Line, Help Line, Tool Box, plus *Hide All UI Elements*, *Show All UI Elements* and *Restore UI Elements*.
- **Shift+Space** maximises the pane under the pointer (collapsing other docked panes); press again to restore.
- **Ctrl+Space** goes further: a full-screen pane that also hides the Status Line, Shelf, Time Slider etc.
- **Tap Space** (no hold) over a view toggles between single-pane and multi-pane layouts.
- **Ctrl+M** toggles the main menu bar; **Shift+M** the panel menu bar; **Ctrl+Shift+M** the panel toolbar.
- Panels resize by dragging their edges where the double-headed arrow cursor appears.

### 2.4 Defaults the user sees on first launch
- Y-up world, centimetres as the working unit, a perspective camera called `persp` plus ortho cameras `top`, `front`, `side`.
- Viewport with a grey gradient background and a ground grid; the view axis triad in the bottom-left; the camera name ("persp") bottom-centre; a ViewCube top-right (it returned in 2022.1).
- The Modeling menu set, the Channel Box/Layer Editor docked right, Time and Range Sliders at the bottom, Command Line and Help Line at the very bottom.
- The Application Home hub opens first on launch (recent files, learning, What's New); Alt+Home toggles it in recent versions.
- 24 fps time units in current Maya (Maya LT documentation still lists 30).

---

## 3. Main menu bar and menu sets

### 3.1 Structure
- **Seven permanent menus** on the left: **File, Edit, Create, Select, Modify, Display, Windows**. These never change.
- **Menu-set menus** follow; they swap with the active menu set.
- **Trailing menus** that appear in every set: **Cache**, plug-in menus when loaded (e.g. **Arnold**, Bifrost/MASH depending on set and plug-ins), and **Help**.
- A **menu set drop-down** at the far left of the Status Line (and the **H + left-click** marking menu) switches sets. Hotkeys: **F2 Modeling, F3 Rigging, F4 Animation, F5 FX, F6 Rendering**.
- Users can build **custom menu sets** (Windows > Settings/Preferences > Menu Set Editor).
- **Ctrl+M** hides the whole menu bar; the Hotbox still gives access to every menu.

### 3.2 Menu-set contents

| Menu set | Hotkey | Menus (after the 7 common menus) |
|---|---|---|
| **Modeling** | F2 | Mesh, Edit Mesh, Mesh Tools, Mesh Display, Curves, Surfaces, Deform, UV, Generate |
| **Rigging** | F3 | Skeleton, Skin, Deform, Constrain, Control |
| **Animation** | F4 | Key, Playback, Audio, Visualize, Deform, Constrain |
| **FX** | F5 | nParticles, Fluids, nCloth, nHair, nConstraint, nCache, Fields/Solvers, Effects (+ Bifrost, Bullet etc. when those plug-ins are loaded) |
| **Rendering** | F6 | Lighting/Shading, Texturing, Render, Stereo (older versions also had Toon) |

Maya 2016 reorganised these: Animation was split into Animation and Rigging, Skeleton/Skin moved to Rigging, Set Key items went to the Key menu, and Ghost/Snapshot/Turntable/Motion Trail went to Visualize.

**Logic of the Modeling menus (as Autodesk explains it):** *Mesh* and *Edit Mesh* contain **actions** (select something, run the command), while *Mesh Tools* contains **tools** (enter an interactive mode, work, then commit).

### 3.3 Common menu contents (summary)
- **File** – New/Open/Save/Save As (Ctrl+N/O/S, Ctrl+Shift+S), Increment & Save, Archive Scene, Save Preferences, Optimize Scene Size, Import, Export All/Selection, game/FBX export, Create Reference (Ctrl+R), Reference Editor, Project Window, Set Project, Recent Files, Recent Projects, ATOM import/export, Exit.
- **Edit** – Undo/Redo/Repeat, Recent Commands List, Cut/Copy/Paste, Keys submenu, Delete, Delete by Type (History, Non-Deformer History, Channels, Static Channels, Motion Paths, Constraints, Expressions…), Delete All by Type, Duplicate (Ctrl+D), Duplicate Special (Ctrl+Shift+D), Duplicate with Transform (Shift+D), Transfer Attribute Values, Group (Ctrl+G), Ungroup, Level of Detail, Parent (P), Unparent (Shift+P).
- **Create** – Polygon/NURBS/Volume Primitives, Lights, Cameras, curve tools (CV, EP, Bezier, Pencil, Arc), Type, SVG, Construction Plane, Free Image Plane, Locator, Annotation, Measure Tools, Scene Assembly, Sets (incl. Quick Select Set), Empty Group, Asset.
- **Select** – All (Ctrl+Shift+A), All by Type, Deselect All (Alt+D), Hierarchy, Inverse (Ctrl+Shift+I), Similar, Grow (Shift+.) / Shrink (Shift+,), loop/ring/border/shortest-path selection, Convert Selection, Use Constraints, Quick Select Sets, Object/Component and component type items.
- **Modify** – Transformation Tools (Move/Rotate/Scale, Move/Rotate/Scale combined, Universal Manipulator, Proportional Modification), Reset/Freeze/Match Transformations, Center Pivot, Bake Pivot, Snap Align Objects, Align/Snap Together tools, Add/Edit/Delete Attribute, Convert, Replace Objects, Search and Replace Names, Prefix Hierarchy Names, Make Live.
- **Display** – Grid, Heads Up Display, Hide/Show submenus, Wireframe Color, Object Display (template, bounding box…), Transform Display (local rotation axes, pivots…), Polygons/NURBS/Animation display options, Frame All/Selection in All Views.
- **Windows** – Home, Workspaces, General/Modeling/Animation/Rendering/Relationship Editors, UI Elements, Settings/Preferences (Preferences, Plug-in Manager, Hotkey Editor, Marking Menu Editor, Shelf Editor, Color Settings, Menu Set Editor…), Outliner, Node Editor, Content Browser, Bifrost Graph Editor/Browser, Playblast, Output Window, Minimize/Raise windows.
- **Help** – Maya Help (F1), **Find Menu** (type a name; it tells you which menu and menu set holds the item), What's New and *Highlight What's New*, scripting and node references, tutorials, About.

### 3.4 Menu behaviours that define the feel
- **Option boxes (□).** Clicking the square opens the command's options window (Apply / Apply and Close / Close; Edit > Reset Settings, Save Settings). The main item runs with the last-used settings.
- **Tear-off menus.** Click the dashed line at the top of any menu to float it as an always-on-top palette. (Torn-off menus may not refresh check-marks until reopened.)
- **Icons in menus.** Since 2016, menu items show the same icon as the matching shelf button (toggle: *Show icons in menus* in Interface preferences).
- **Ctrl+Shift+click** any menu item to add it to the current shelf, with its current option settings baked in.
- **Repeat.** G repeats the last command; Shift+G repeats it at the cursor; Edit > Recent Commands List keeps history.
- **What's-new highlighting.** New features can be highlighted in the UI (toggle in Help).
- **Pressing Ctrl while choosing** in some long checkbox menus (e.g. Display > Heads Up Display, Outliner Show > Objects) keeps the menu open for multiple toggles.

---

## 4. The Status Line

The Status Line sits directly under the menu bar. Despite looking like a toolbar, it is named for the fact that it *shows the state* of interaction modes (selection, snapping, history). Groups are separated by small vertical dividers; clicking a divider collapses or expands that group (several are collapsed by default).

Left to right:

1. **Menu set drop-down** – Modeling / Rigging / Animation / FX / Rendering (and custom sets).
2. **File buttons** – New scene, Open scene, Save scene.
3. **Selection mode drop-down** – presets for the selection mask (e.g. *Objects*, *All Objects*, *Rigging*, *Animation*, *Modeling*…).
4. **Selection mode buttons** – *Select by hierarchy and combinations*, *Select by object type* (Object mode), *Select by component type* (Component mode).
5. **Selection mask buttons** – a row of small icons; each makes a type selectable or not. The set shown changes depending on whether you are in Object or Component mode (objects: handles, joints, curves, surfaces, deformations, dynamics, rendering, misc; components: points, parm points, lines, faces, hulls, pivots, handles, misc…). A pop-up to the left offers *All objects on/off*.
6. **Lock/unlock current selection** – while locked, left-dragging anywhere operates the manipulator rather than changing selection.
7. **Highlight Selection mode** – when on, clicking in component mode stays in component mode; when off, clicking a non-component area of an object reselects the whole object.
8. **Snapping buttons** – Snap to Grids (X), Snap to Curves (C), Snap to Points (V, includes face centres), Snap to Projected Center (puts joints/locators inside meshes; overrides other snaps), Snap to View Planes, and **Make Live** (turns a surface into a construction surface; drop-down remembers previous live objects; middle-click restores the last one).
9. **Symmetry** – the global symmetry setting shared by all tools (Off / Object X/Y/Z / World X/Y/Z / Topology).
10. **Construction history group** – *Inputs/Outputs* pop-up to select, enable, disable or list construction inputs/outputs; *Construction History toggle* (global on/off for new history).
11. **Render buttons** – Open Render View, Render current frame, IPR render, Render Settings; plus Hypershade, and in recent versions buttons for Render Setup, Light Editor and pausing Viewport updates.
12. **Input box (quick field)** – a mode drop-down and a text field:
    - *Absolute transform* (default): type X Y Z values; applied relative to the origin with the current tool (move/rotate/scale);
    - *Relative transform*: values added to the current position;
    - *Rename*: renames the selection (numbered when multiple);
    - *Select by name*: wildcards `*` and `?` supported.
13. **User account / sign-in**.
14. **Sidebar buttons** – Modeling Toolkit, HumanIK (Character Controls), Attribute Editor, Tool Settings, Channel Box/Layer Editor.

The **Workspace selector** (with a lock icon) is at the far right of the *menu bar* row, above the Status Line.

---

## 5. Shelves

### 5.1 What they are
A tabbed strip of icon buttons below the Status Line. Each tab corresponds to a workflow and holds the most-used commands for it. Typical default tabs in recent versions include **Curves/Surfaces, Poly Modeling, Sculpting, UV Editing, Rigging, Animation, Rendering, FX, FX Caching, Custom**, plus plug-in shelves such as **Arnold, Bifrost, MASH, Motion Graphics, XGen** (the exact list depends on version and loaded plug-ins).

### 5.2 Behaviours
- Click a tab to switch shelves; a ⚙/▼ menu at the left lists all shelves, shows/hides tabs, and opens shelf options (New Shelf, Delete Shelf, Load Shelf, Save All Shelves, Shelf Editor…).
- **Middle-drag** a Tool Box icon onto the shelf to add a tool (you can add several copies of the same tool with different settings).
- **Ctrl+Shift+click** a menu item to add it as a button, including its current options.
- Select text in the Script Editor and middle-drag it onto a shelf (or use *Save Script to Shelf*) to make a script button.
- **Right-click** a button: Edit, Edit Popup, Delete, plus any custom pop-up menu items.
- **Middle-drag** buttons to reorder; drag to the trash icon to delete.
- Panel layouts can be added to a shelf from the Panel Editor's Layouts tab.

### 5.3 Shelf Editor
Two-pane editor: list of shelves (rename, reorder, create/delete) and shelf contents. For each item you can set: icon image (from file or Maya's built-in icons), icon label and label colour/background colour, tooltip/annotation, **Command** (MEL/Python, run on click), **Double Click Command**, **Popup Menu Items** (custom right-click entries), and *Repeatable* (whether Edit > Repeat/G repeats it). Display style options: icon only, icon with text below, icon with text beside, text only. Save behaviour: *Save Automatically* (default) or *Save Only on Request*. Shelves are stored as `shelf_<Name>.mel` files.

---

## 6. Tool Box and Quick Layout buttons

A narrow vertical strip on the left edge.

**Top section — tools** (double-click any icon to open its Tool Settings):

| Icon | Tool | Hotkey |
|---|---|---|
| Arrow | Select Tool | **Q** (hold Q + LMB = selection-mask marking menu) |
| Lasso | Lasso Tool | none by default |
| Brush | Paint Selection Tool | none by default |
| Four arrows | Move Tool | **W** |
| Circular arrows | Rotate Tool | **E** |
| Box with handles | Scale Tool | **R** |

Related: **T** Show Manipulator Tool, **Y** last-used tool (excluding Q/W/E/R), **Ctrl+T** Universal Manipulator. Older versions also showed Show Manipulator and a "last tool" slot directly in the Tool Box.

**Bottom section — Quick Layout buttons**: three buttons that switch the view-panel layout with one click (by default a single perspective view, the four-view layout, and a perspective/editor split), and below them an **Outliner** button. Right-click a layout button to reassign it to another saved layout, or to change which editor appears in each pane.

---

## 7. Workspaces, docking, panels and layouts

### 7.1 Workspaces
- **What**: saved arrangements of docked/floating windows and UI elements, stored as separate files in the user prefs directory (not in scenes).
- **Factory workspaces**: the default **Maya Classic** (recent docs also call the default *General*), plus task-oriented ones such as Modeling – Standard, Modeling – Expert (which strips most menus and assumes hotkeys), Sculpting, Pose Sculpting, UV Editing, XGen, Rigging, Animation and Rendering. The exact list varies by version.
- **Selector**: far right of the main menu bar, or *Windows > Workspaces*.
- **Auto-save**: changes save automatically when you switch workspace or quit. Changes to a factory workspace are stored as an override; *Reset "<name>" to Factory Default* restores it.
- **Other commands**: Save Current Workspace As, Import Workspace Files, Delete Current Workspace, **Disable Docking/Undocking**.
- **Lock icon** next to the selector prevents closing or moving panels (you can still resize/collapse tabs).

### 7.2 Docking (Qt-based, since 2017)
- Any panel or editor (Attribute Editor, Channel Box, Outliner, Graph Editor, Time Slider, Shelf…) can be docked or floated.
- Drag a floating window over the interface; valid drop zones highlight blue and the window turns translucent; release to dock.
- Drop onto the upper-left corner of another panel (a blue triangle appears) to create a **tab deck**.
- Several panels can be docked together into one floating multi-panel window.
- Closed panels reopen in their last position. If you accidentally close an undocked viewport, *Windows > General Editors > Viewport* restores it.
- Older (pre-2017) Maya used a "double-dotted edge" grip at the top of docked panels for dragging; some editors (Hypershade panels) still use it.

### 7.3 Panels vs. layouts vs. workspaces
- A **panel** is a region that can display a camera view *or* any editor (Outliner, Graph Editor, Hypershade, Script Editor, etc.) — chosen from the **Panels** menu inside that region.
- A **panel layout** (single, two side-by-side, two stacked, three-pane, four-view…) arranges panels inside the central view area. Layouts are stored in the scene file. Choose from Panels > Layouts / Saved Layouts or the Quick Layout buttons; **Shift+{ / Shift+}** steps through previous/next layout; the **Panel Editor** creates, renames and configures layouts.
- A **workspace** controls the whole window (docked editors around the view area), stored in prefs.
- **Tear Off** moves the current panel to its own window; **Tear Off Copy** opens a copy.

---

## 8. Camera navigation

### 8.1 The Alt-mouse trinity
| Input | Action |
|---|---|
| **Alt + LMB drag** | Tumble (orbit) — perspective views only by default |
| **Alt + MMB drag** | Track (pan) |
| **Alt + RMB drag** (or Alt + LMB + MMB) | Dolly (zoom in/out by moving the camera) |
| **Mouse wheel** | Dolly |
| **Ctrl + Alt + LMB drag** | **Box dolly**: drag a marquee; left-to-right zooms into it, right-to-left zooms out |
| **Shift** while tumbling/tracking | Constrains the move to horizontal or vertical |
| **Alt + X** | Walk mode (WASD-style navigation with HUD prompt) |

These are *press-and-release* camera tools: you never "enter" a navigation mode, so the current tool stays active.

### 8.2 Framing and view history
| Key | Action |
|---|---|
| **F** | Frame selection in the active panel (with nothing selected, frames all) |
| **Shift+F** | Frame selection in all views |
| **Ctrl+F** | Frame selection including children |
| **A** | Frame all in active panel (A + LMB opens the History Operations marking menu) |
| **Shift+A** | Frame all in all views |
| **[ / ]** | Undo / redo view change (camera history) |
| **F** in the Outliner | Scroll the Outliner to the selected object |

*Alt+Home* used to return a camera to its default view; in current versions it toggles the Application Home screen (View > Default View remains in the panel menu).

### 8.3 Camera tools menu (View > Camera Tools)
Tumble, Track, Dolly, Zoom (changes focal length rather than moving), 2D Pan/Zoom, Roll, Azimuth Elevation, Yaw-Pitch, Fly, Walk, plus Blue Pencil (formerly Grease Pencil). Every tool has an option box with settings such as:
- **Tumble**: tumble scale; tumble about *Center of Interest* or *Tumble Pivot*; orthographic views *Locked* (default) or *Stepped* with a step angle.
- **Track**: track scale; *Track Geometry* (keeps the object under the cursor moving at cursor speed).
- **Dolly**: scale; local vs. centre-of-interest; *Snap box dolly to* surface or bounding box.

### 8.4 2D Pan/Zoom
Pans/zooms the *film back* without moving the camera (great for matchmoving and animation review). Toggle with **\\**; **\\ + MMB** pans, **\\ + RMB** zooms. Panel toolbar button with right-click 2D bookmarks.

### 8.5 ViewCube
An on-screen cube (top-right) whose faces, edges and corners snap the camera to standard views; drag it to tumble; a Home button resets; orthographic views show arrows to adjacent views and roll arrows. It was absent from Viewport 2.0 between roughly 2017/2018 and 2022 and came back in Maya 2022.1, on by default and hideable by right-click. Preferences control position (any corner), size, inactive opacity, snapping, animated transitions and an optional compass.

### 8.6 Bookmarks
- **Camera bookmarks**: View > Bookmarks (or panel toolbar button); predefined bookmarks Perspective, Front, Top, Side.
- **2D bookmarks** for 2D pan/zoom.
- Bookmarks are stored per camera, not per panel.

---

## 9. Selection

### 9.1 Modes
- **Object mode** vs **Component mode**: F8 toggles.
- Component types: **F9 Vertex, F10 Edge, F11 Face, F12 UV, Alt+F9 Vertex Face**, and **multi-component** mode (all three types at once; F7 in the Modeling Toolkit era).
- **Right-click** an object to pick component modes from the top half of the marking menu (Vertex, Edge, Face, Object Mode, UV, Vertex Face, Multi, plus type-specific modes such as Control Vertex, Isoparm, Hull, Surface Patch for NURBS).
- Status Line buttons: hierarchy / object / component.

### 9.2 Mouse and modifier conventions (Maya's distinctive ones)
| Action | Result |
|---|---|
| Click | Replace selection |
| **Shift + click** | **Toggle** item in/out of selection |
| **Ctrl + click** | **Deselect** |
| **Ctrl + Shift + click** | **Add** to selection |
| Drag on empty space | Marquee (rectangle) |
| Click empty space | Deselect all |

These differ from most apps (where Shift adds); they are deeply ingrained in Maya users.

### 9.3 Selection styles (Select Tool settings / Modeling Toolkit)
- **Marquee** (default). Hold **Tab** after a marquee to temporarily switch to drag-select to add/remove. Alt-drag repositions an in-progress marquee.
- **Drag**: like painting with no brush size; highlights the nearest component.
- **Tweak/Marquee**: drag on a component to move it immediately (tweak), drag in empty space to marquee. Hold **`** (backtick) for temporary tweak mode, tap to latch.
- **Lasso** and **Paint Selection** tools.
- **Camera Based Selection** (only unobstructed components; *Auto* turns it on in shaded mode and off in wireframe/X-Ray).
- **Highlight Backfaces**, **Highlight Nearest Component** (default on — the component nearest the cursor highlights even when not directly under it).
- **Preview Loop/Ring** with Shift held.
- **Selection Constraints** (angle, border, etc.).

### 9.4 Visual feedback
- **Pre-selection highlight**: the component under (or nearest) the cursor highlights before you click — red for unselected components, green when hovering an already-selected one. Symmetry mirrors the pre-highlight.
- **Lead object**: when several objects are selected, the *last selected* (lead/key object) draws in light green; others draw white. The lead matters: constraints target it, and multi-object transforms use its pivot.
- **Component colours (defaults)**: unselected vertices are small purple dots, selected vertices yellow-orange; unselected edges light blue, selected edges orange; faces show a blue centre dot when unselected and an orange tint when selected; UVs purple boxes unselected, bright green selected.
- **Templated** objects draw greyed and are unselectable in the viewport; referenced display-layer objects draw normally but cannot be selected.

### 9.5 Pick walking and growth
- **Arrow keys** "pick-walk": with objects selected, up/down walk the hierarchy and left/right walk siblings; with components selected, they walk to neighbouring vertices or along edge loops/rings.
- **> / <** (Shift+. and Shift+,) grow/shrink polygon selection.
- **Ctrl+F9/F10/F11/F12** convert selection to vertices/edges/faces/UVs; **Ctrl + right-click** opens the convert-selection marking menu (To Vertices, To Edges, To Faces, To UVs, To Edge Loop/Ring, To Border, To Shell, Contiguous Edges…).
- Select > Similar, Select > Hierarchy, quick select sets.
- **Ctrl+I** selects next intermediate object.

### 9.6 Selection masks
Restrict what can be picked, via the Status Line icons, the preset drop-down, or the **Q + left-click** marking menu.

---

## 10. Tools, manipulators, pivots, snapping, soft selection and symmetry

### 10.1 Manipulator appearance
- **Axis colours**: X red, Y green, Z blue; the active handle turns **yellow**.
- **Move**: three arrow handles, plane handles between pairs of axes, a centre square that moves in the view plane. Ctrl+click an arrow to turn the centre handle into a plane-move perpendicular to that axis; Ctrl+click the centre to restore view-plane movement.
- **Rotate**: three axis rings, an outer view-axis ring (light blue/grey), and a virtual-trackball interior (drag inside the rings to tumble freely).
- **Scale**: three cube-tipped handles, plane handles, and a centre cube for uniform scale.
- **Universal Manipulator** (Ctrl+T): a bounding box with move arrows, rotate arcs and scale corners; shows live numeric readouts that you can click and type into.
- **Combined Move/Rotate/Scale** tool (Modify > Transformation Tools).
- **Size**: **+ / −** (also = ) grow and shrink the manipulator.
- Many nodes (lights, deformers, construction history) have custom manipulators shown with **T** (Show Manipulator).

### 10.2 Using manipulators
- Drag a handle to constrain to that axis/plane.
- With a handle active, **middle-drag anywhere** in the view to move along that handle (no need to hit the handle).
- **Shift + drag** the manipulator on objects duplicates (smart duplicate); on components it **extrudes**.
- **Ctrl + Shift + drag** (or Ctrl+Shift+MMB anywhere) slides components along edges.
- **Ctrl + MMB drag** with Move = along normals; Rotate = around local X; Scale = in local YZ.
- **Alt + arrow keys** nudge the selection one pixel.
- **Enter** completes the current tool; **Insert** enters tool edit mode.

### 10.3 Axis orientation / tool settings (Move/Rotate/Scale)
Accessed by double-clicking the tool icon, from the Tool Settings sidebar, or from the **hold-W/E/R + LMB** marking menu:
- **Move**: World, Object, Component, Parent, Normal, Along Rotation Axis, Live Object Axis, Custom (Set to Point / Edge / Face); Keep Spacing; discrete/step snapping; relative mode; Preserve Children; Preserve UVs; Tweak Mode; Smart Duplicate; Smart Extrude.
- **Rotate**: Object, World, Component, **Gimbal** (shows the actual Euler axes), Custom; Free Rotate; Relative; Step Size/Discrete Rotate; rotate around object centre vs. pivot; virtual trackball toggle.
- **Scale**: Object, World, Component, Custom…; Snap Scale; Relative; Scale Object Center; Prevent Negative Scale.
- Each tool page also carries **Soft Selection**, **Symmetry** and selection options, and a **Reset Tool** button.

### 10.4 Pivots
- **D** (hold) or **Insert** (toggle) enters **custom pivot editing mode**; also *Edit Pivot* in Tool Settings.
- In pivot mode: click a component to snap and align the pivot to it; Ctrl+click to orient only; Shift+click to place at cursor; hold C or V and middle-drag to snap the pivot to edges or vertices of other objects.
- Modifier convention: Ctrl = orientation, Shift = position, Ctrl+Shift = both.
- **Pin Component Pivot** keeps a custom pivot as the component selection changes.
- Right-click in pivot mode for *Reset Pivot* options. *Modify > Bake Pivot* commits it; *Modify > Center Pivot* recentres.
- Exact pivot values are editable in the Attribute Editor transform tab.

### 10.5 Snapping
- **Hold X** grid, **hold C** curve/edge, **hold V** vertex/point, *Snap to Projected Center* from the Status Line.
- Snapping keys are **press-and-release (momentary)**: snapping is active only while the key is held. This is a very Maya-specific feel.
- **J** (hold + drag) enables discrete move/rotate/scale step snapping; **Shift+J** relative snapping.
- Snapping also works when placing pivots.

### 10.6 Soft Selection
- **B** toggles soft selection; **B + LMB drag** left/right resizes the falloff relative to its last size; **B + MMB drag** resizes from zero. The cursor shows a circle.
- Falloff is shown as a colour gradient on the mesh (yellow/orange core through to dark); hovering with nothing selected previews it.
- Falloff modes: **Volume**, **Surface**, **Global**, **Object** (soft-transform whole objects).
- Editable falloff curve with presets; Viewport colour toggle; custom falloff colour ramp.
- Soft selection does not create history nodes (unlike the Soft Modification deformer).

### 10.7 Symmetry
- Global setting on the Status Line and in every transform tool: **Off, Object X/Y/Z, World X/Y/Z, Topology**.
- Middle-clicking the symmetry button toggles between the last mode and Off.
- Topological symmetry requires picking a seam edge.
- Pre-selection highlight shows both the component and its mirror; a HUD readout shows symmetry status at the top-middle of the view.
- Seam tolerance and seam falloff settings smooth transforms near the seam.

### 10.8 In-View Editor
After creating a primitive or running many modelling operations (extrude, bevel, bridge…), a small floating panel appears in the viewport listing that node's key attributes.
- Select an attribute name, then **middle-drag** in the panel *or anywhere in the viewport* to scrub it.
- Ctrl, Shift and Ctrl+Shift slow down or speed up the drag; speed is shared with the Channel Box setting.
- **Ctrl+Tab / Ctrl+Shift+Tab** cycle the active attribute; the Ctrl+Shift+right-click marking menu can pick the active attribute.
- Right-click an attribute to reset, remove or reorder; drag the panel anywhere; resize from its corner; toggle with Display > Heads Up Display > In-View Editors.

### 10.9 Smart operations
- **Shift + drag** with a transform tool on faces/edges = extrude ("smart extruding").
- **Smart Extrude** (Edit Mesh, recent versions): interactively extrudes and automatically stitches/cleans overlapping faces; its orientation can be changed via the Ctrl+Shift+RMB marking menu; G repeats it.
- **Smart Bevel** (Maya 2027): bevels that follow the shape rather than the topology.

---

## 11. Marking menus

### 11.1 What a marking menu is
A radial menu that appears under the cursor. Items sit at compass positions (N, NE, E, SE, S, SW, W, NW) with an optional linear list below. You can:
- **press, hold, drag toward an item and release** (the item highlights; distance doesn't matter, only direction), or
- **click and release** to leave the menu open, then click an item, or
- **flick**: drag quickly in the remembered direction and release before the menu even draws. With practice this becomes a *mark*, a gesture rather than a menu.

Submenus open by dragging over an item with an arrow. Marking menus can also be bound to a hotkey: hold the key and press a mouse button.

### 11.2 Default marking menus (where and how to invoke)

| Invocation | Context | Contents (summary) |
|---|---|---|
| **RMB** on a polygon/NURBS object | Viewport | Upper half: component modes (Vertex, Edge, Face, UV, Vertex Face, Multi, Object Mode; CV/Isoparm/Hull/Surface Patch for NURBS). Plus: shape node, Select, Select All, Deselect All, Select Hierarchy, Invert Selection, Select Similar, Make Live, DG Traversal, Inputs, Outputs, Paint (Paint Select, 3D Paint, Sculpt, Vertex Color), Metadata, Actions (Template, Unparent, Bounding Box), UV Sets, Color Sets, Scene Assembly, material commands (Material Attributes, Assign New/Favorite/Existing Material, Remove Material Override). |
| **RMB** in empty space | Viewport | A reduced menu with selection items such as Select All. |
| **RMB** on a joint chain | Viewport | Joint/skeleton items such as Assume Preferred Angle. |
| **Shift + RMB**, nothing selected | Viewport | **Create Polygon** menu: primitives and creation tools. |
| **Shift + RMB**, polygon object selected | Viewport | **Polygon Tools**: Target Weld, Sculpt, Fill Hole, Multi-Cut, Insert Edge Loop, Append to Polygon, Soften/Harden Edge, Extrude, Offset Edge Loop, Smooth, Subdiv Proxy, Crease, Project Curve, Mirror, Mapping, Triangulate, Quadrangulate, Separate, Combine, Booleans, Reduce, Cleanup, Connect, Quad Draw, Polygon Display. |
| **Shift + RMB**, components selected | Viewport | **Component menus**: common items (Merge, Paint Select, Multi-Cut, Delete, Normals, Extrude, Crease, Connect/Detach Components, Transform Component, Connect Tool, Polygon Display) plus type-specific ones: Vertex (Average, Chamfer, Apply Color), Edge (Flip/Spin, Bevel, Bridge, Edge Loop utilities…), Face (Extrude, Poke, Wedge, Duplicate, Extract…). |
| **Shift + RMB**, UV / UV Shell mode | Viewport | Mapping, 3D Cut and Sew, 3D Grab, Cut/Sew/Delete/Merge UVs, Create UV Shell, Auto Seams, Texture Borders, Unfold, Optimize, Layout, Flip, UV Editor, UV Set Editor. |
| **Shift + RMB** on a NURBS curve | Viewport | Add Points, Open/Close, Reverse, Convert NURBS to Bezier, Bezier Curve Tool. |
| **Ctrl + RMB** | Viewport | **Convert Selection** menu (mirrors Select > Convert Selection, plus Contiguous Edges). |
| **Ctrl + Shift + RMB**, or **hold Q/W/E/R + LMB** | Viewport | **Transform tool settings** menu. Common: Selection Constraints, Transform Constraints, Smart Duplicate, Smart Extrude, Preserve UVs/Children, Tweak Mode, Symmetry submenu, Select submenu (Marquee, Preselection Highlight, Highlight Nearest Component, Highlight Backfaces, Asset Centric, Soft Select, Camera Based Selection), Soft Select submenu (falloff modes, colour feedback). Per tool: Q adds Paint Select/Lasso; W adds axis modes, Keep Spacing, Snap submenu; E adds Object/World/Component/Gimbal/Custom, Free Rotate, Relative; R adds axis modes, Snap Scale, Prevent Negative Scale. For extrude/bevel, it sets the active In-View Editor attribute. |
| **Hold A + LMB** | Viewport | **History/Input–Output**: Enable/Disable All Outputs, Delete History, Delete Non-Deformer History, Select All Inputs/Outputs, Freeze Transformations. |
| **Hold H + LMB** | Anywhere | **Menu Set** marking menu. |
| **Hold S + LMB** / **S + MMB** (or Shift+S) | Viewport / Graph Editor | **Keyframe** marking menu (swipe left) / **Tangent** marking menu (swipe right). |
| **Hold U + LMB** | Artisan paint tools | Artisan Paint operations. |
| **Hold O + LMB / MMB** | Modeling | Poly Brush tools / Poly UV tools. |
| **RMB** with Blue Pencil active | Viewport | Transform; Draw (Pencil, Brush, Eraser, Text, Line, Arrow, Ellipse, Rectangle); Frame (Insert, Duplicate, Step, Cut/Copy/Paste, Delete, Clear); Ghost Previous/Next; Cleanup. |
| **RMB** / **Shift+RMB** | UV Editor | Component modes and UV Editor menus / component-specific UV operations (Snap, Measure Pixel Distance, Unstack Shells, Cut, Sew…). |
| **RMB** | Node Editor / Hypershade work area | Graph, display, pin, create and connection options. |
| **RMB** | Channel Box, Attribute Editor attribute, Outliner node, Time Slider, shelf button, workspace tab | Context menus (key/lock/break connection; Animation Controls menu on the Time Slider; etc.). |

### 11.3 Marking Menu Editor
*Windows > Settings/Preferences > Marking Menu Editor*:
- create and edit menus by dragging items onto compass slots (MEL/Python commands, menu items, shelf buttons);
- each item has a label, icon, command, optional option-box command, and submenu flag;
- assign the finished menu either to a **hotkey** (via the Hotkey Editor) or to a **Hotbox region** (North/South/East/West/Center) and **mouse button(s)** (Left/Middle/Right, any combination);
- test the menu in place.

---

## 12. The Hotbox

### 12.1 What it is
Hold **Space** with the cursor over a panel and a full-screen, semi-transparent overlay appears centred on the cursor, containing:
- **Menu rows** (centred on the cursor): the *Recent Commands* row, the **common menus** (File, Edit, Create, Select, Modify, Display, Windows), the **current panel's menus** (View, Shading, Lighting, Show, Renderer, Panels), the **menu-set menus** for *all* menu sets (Modeling, Rigging, Animation, FX, Rendering rows), and Help.
- **Hotbox Controls**: a small region (the Maya logo/label area) that opens a marking menu for configuring the hotbox.
- **Five marking-menu zones**: North (above), South (below), East (right), West (left) and Center (the middle of the rows). Each zone can hold a different marking menu for each of LMB, MMB and RMB, giving up to 15 marking menus.

Release Space to dismiss. Because it is centred on the cursor, every menu in Maya is at most a short mouse movement away, even with the menu bar hidden.

### 12.2 Default zone contents (left mouse button; long-standing defaults, check your version)
- **Center**: switch the panel to Persp / Top / Front / Side (and other cameras).
- **North**: choose a panel layout (single, two-pane, four-pane…).
- **East**: toggle visibility of UI elements.
- **South**: change the current panel to another editor (Outliner, Graph Editor, Hypershade…).
- **West**: selection masks.

All are customisable in the Marking Menu Editor.

### 12.3 Hotbox Controls
Right-click (or click) the Hotbox Controls area for a marking menu that:
- shows or hides individual menu-set rows (*show only this* / *hide this*),
- shows/hides Recent Commands and panel menus,
- sets **Hotbox Style**: *Zones and Menu Rows* (default), *Zones Only*, *Center Zone Only* (the hotbox becomes a single marking menu), and *Center Zone RMB Popups* (menu sets become right-click pop-ups in the centre),
- sets transparency.

**Alt+M** restores the default style. The MEL command `hotBox -ncc ""` disables the tap-Space panel toggle so Space only shows the hotbox.

### 12.4 Tap vs. hold
**Tap** Space (press and release quickly) toggles the panel under the cursor between single-pane and the multi-pane layout. **Hold** Space shows the hotbox.

---

## 13. Default hotkeys

All hotkeys can be reassigned in the Hotkey Editor (see 21.4). Mac uses Cmd for most Ctrl shortcuts. F9–F12 may conflict with macOS Mission Control. Some keys (`~`, `` ` ``) are missing on non-US keyboards.

### 13.1 Tools
| Key | Action |
|---|---|
| Q | Select Tool (hold + LMB: selection-mask marking menu) |
| W | Move Tool (hold + LMB: Move marking menu) |
| E | Rotate Tool (hold + LMB: Rotate marking menu) |
| R | Scale Tool (hold + LMB: Scale marking menu) |
| T | Show Manipulator Tool |
| Ctrl+T | Universal Manipulator |
| Y | Last tool used (excluding Q/W/E/R) |
| Enter | Complete current tool |
| Insert | Tool edit mode / toggle pivot editing (Move tool) |
| D (hold/drag) | Custom pivot editing |
| J (hold + drag) | Discrete move/rotate/scale snapping |
| Shift+J | Relative snapping |
| = or + / − | Increase / decrease manipulator size |
| Tab / Shift+Tab | Cycle In-View Editor values (older); Ctrl+Tab / Ctrl+Shift+Tab cycle In-View Editor attributes (2023+) |
| Ctrl+MMB drag | Move along normals / rotate local X / scale local YZ (component mode) |
| Ctrl+Shift+Q | Quad Draw Tool |
| Ctrl+Shift+X | Multi-Cut Tool |
| Ctrl+E | Extrude |
| B | Toggle Soft Selection (B+LMB/MMB drag: resize falloff) |
| ` (backtick) | Tweak mode (hold for momentary) |

### 13.2 Edit / actions
| Key | Action |
|---|---|
| Ctrl+Z / Ctrl+Y | Undo / Redo (Z and Shift+Z also undo/redo in the default set) |
| G | Repeat last command |
| Shift+G | Repeat command at mouse position |
| Ctrl+D | Duplicate |
| Shift+D | Duplicate with Transform |
| Ctrl+Shift+D | Duplicate Special |
| Shift + drag manipulator | Duplicate (objects) / extrude (components) |
| Ctrl+G | Group |
| P / Shift+P | Parent / Unparent |
| Ctrl+X / C / V | Cut / Copy / Paste |
| Delete / Backspace | Delete |

### 13.3 Files
| Key | Action |
|---|---|
| Ctrl+N / Ctrl+O / Ctrl+S | New / Open / Save scene |
| Ctrl+Shift+S | Save Scene As |
| Ctrl+R | Create Reference |
| Ctrl+Q | Exit |
| F1 | Maya Help |

### 13.4 Selection
| Key | Action |
|---|---|
| F8 | Object/Component toggle |
| F9 / F10 / F11 / F12 | Vertex / Edge / Face / UV |
| Alt+F9 | Vertex Face |
| F7 | Multi-component (Modeling Toolkit) |
| Ctrl+F9 … Ctrl+F12 | Convert selection to vertices / edges / faces / UVs |
| > / < | Grow / shrink polygon selection |
| Arrow keys | Pick-walk |
| Ctrl+I | Select next intermediate object |
| Ctrl+Shift+A | Select All |
| Alt+D | Deselect All |
| Ctrl+Shift+I | Invert selection |

### 13.5 Display
| Key | Action |
|---|---|
| 0 / 1 / 2 / 3 | Display quality: default / rough / medium / smooth (NURBS); for polygons 1 = no smoothing, 2 = cage + smooth, 3 = Smooth Mesh Preview |
| Page Up / Page Down | Increase / decrease smooth preview divisions |
| 4 | Wireframe |
| 5 | Smooth shaded |
| 6 | Shaded + textured |
| 7 | Use All Lights |
| ` / ~ | Subdiv proxy: toggle original/smoothed / show both |
| Ctrl+` / Ctrl+Shift+` | Subdiv Proxy / its options |
| Alt+` / Alt+Shift+~ | Convert to Subdiv / options |
| Ctrl+H | Hide selection |
| Shift+H | Show selection |
| Ctrl+Shift+H | Show last hidden |
| Alt+H | Hide unselected |
| Ctrl+Alt+H | Show all hidden components on selected objects |
| H | Toggle visibility of the selected (e.g. in the Outliner) |
| Ctrl+1 | Isolate Select: View Selected |
| Alt+1 / Alt+2 / Alt+4 / Alt+5 | Toggle NURBS curves / polygon meshes / image planes / wireframe-shaded |
| Alt+A | Cycle rig display (mesh only; mesh+rig+joints with X-Ray; without X-Ray). In Artisan paint context: toggle wireframe |
| Alt+B | Cycle background: gradient, black, dark grey, light grey |
| Alt+J | Multicolor feedback |

### 13.6 Windows and views
| Key | Action |
|---|---|
| Space (tap) | Toggle single/multi-pane |
| Space (hold) | Hotbox |
| Shift+Space | Maximise pane under cursor |
| Ctrl+Space | Full-screen pane (hide UI) |
| Ctrl+A | Toggle Attribute Editor / Channel Box |
| A / Shift+A | Frame all / in all views (A+LMB: history marking menu) |
| F / Shift+F / Ctrl+F | Frame selected / in all views / with children |
| [ / ] | Undo / redo view change |
| Shift+{ / Shift+} | Previous / next panel layout |
| Ctrl+M / Shift+M / Ctrl+Shift+M | Toggle main menu bar / panel menu bar / panel toolbar |
| H + LMB | Menu-set marking menu |
| F2–F6 | Modeling / Rigging / Animation / FX / Rendering menu set |
| Alt+M | Default hotbox style |
| Alt+Home | Toggle Application Home (recent versions) |
| Alt+MMB / Ctrl+Alt+MMB | Pan / fast-pan the Outliner and Attribute Editor |
| Ctrl+P | Modal Color Chooser |
| Alt+arrow keys | Nudge selection one pixel |

### 13.7 Camera
| Input | Action |
|---|---|
| Alt+LMB / Alt+MMB / Alt+RMB | Tumble / Track / Dolly |
| Ctrl+Alt+LMB drag | Box dolly |
| \\ ; \\+MMB ; \\+RMB | Toggle 2D Pan/Zoom ; 2D pan ; 2D zoom |
| Alt+X | Walk tool |

### 13.8 Snapping (momentary: active while held)
| Key | Action |
|---|---|
| X | Snap to grid |
| C | Snap to curves/edges |
| V | Snap to points/vertices |
| J / Shift+J | Step snapping / relative step snapping |

### 13.9 Animation and playback
| Key | Action |
|---|---|
| S | Set key (on all keyable, or on channels selected in the Channel Box when Sync is on) |
| Shift+W / Shift+E / Shift+R | Key translate / rotate / scale |
| Ctrl+Shift+W / E / R | Insert key on translate / rotate / scale channels at current time |
| Alt+I | Insert keys at current time (all curves outside the Graph Editor, selected curve inside it) |
| I (+ MMB drag) | Insert Keys tool in the Graph Editor |
| S + LMB / S + MMB (Shift+S) | Keyframe / tangent marking menus |
| . / , | Next / previous key |
| Alt+. / Alt+, | Forward / back one frame |
| Ctrl+Alt+. / Ctrl+Alt+, | Select next / previous key in the Graph Editor without opening it |
| Alt+V | Toggle playback |
| Alt+Shift+V | Go to minimum frame |
| Esc | Stop playback |
| K + MMB drag (hold K) | Virtual Time Slider: scrub anywhere in the viewport |
| Alt+T | Create Time Slider Bookmark (for selected range) |
| \| (vertical bar) | Frame bookmark (set playback range to bookmark) |
| : / " | Frame previous / next bookmark |
| ' / ; | Bookmark selection step forward / backward |
| Alt+\\ | Unframe bookmark (restore playback range) |
| D (Graph Editor) | Auto tangent |
| F / A (in editors) | Frame selected / all in Graph Editor, Dope Sheet, Node Editor… |

### 13.10 Painting / sculpting (Artisan & sculpt tools)
| Key | Action |
|---|---|
| B (drag) | Upper brush radius (also Blue Pencil stroke size) |
| Shift+B | Lower brush radius |
| M (drag) | Max displacement / Blue Pencil opacity |
| N (drag) | Paint value |
| / | Pick colour/value mode |
| Alt+F | Flood with current value |
| Alt+C | Toggle colour feedback |
| Alt+R | Toggle reflection |
| Ctrl+B | Edit Paint Effects template brush |
| U + LMB | Artisan marking menu |

### 13.11 Rendering
| Key | Action |
|---|---|
| Ctrl+← / Ctrl+→ | Render View: next / previous stored image |

### 13.12 Node Editor (and Hypershade work area)
| Key | Action |
|---|---|
| 1 / 2 / 3 / 4 | Node view: simple / connected / full / custom |
| Tab | Create node by typing its type |
| P | Pin / unpin selected nodes |
| A / F | Frame all / selected |
| = / − | Zoom in / out |
| [ / ] | Previous / next graph (classic Hypershade) |
| Shift+MMB drag node onto node | Open Connection Editor / connect |
| Ctrl+MMB drag node onto node | Default connection |

### 13.13 Script Editor
| Key | Action |
|---|---|
| Ctrl+Enter | Execute selected text (or all) |
| Numeric-keypad Enter | Execute (keeps text) |
| Ctrl+T | New tab |
| Ctrl+Tab / Ctrl+Shift+Tab | Next / previous tab |
| Ctrl + mouse wheel | Text size |
| Ctrl+Space | Show command help / completion tooltip |

---

## 14. The view panel in depth

Each view panel has, top to bottom: a **panel menu bar** (View, Shading, Lighting, Show, Renderer, Panels), a **panel toolbar** of icon toggles, and the **viewport**, with HUD overlays and the ViewCube. Settings are per panel; *Shading > Apply Current to All* copies shading settings to every panel.

### 14.1 Panel menu: View
Select Camera; Lock Camera; Create Camera From View; Cycle Through Cameras; Undo/Redo View Change; Default View; View Along Axis (±X/Y/Z); Look at Selection (pan/tilt without dolly); Center View of Selection; Frame All (A); Frame Selection (F); Frame Selection with Children (Ctrl+F); Align Camera to Polygon; Predefined Bookmarks (Perspective, Front, Top, Side…); Bookmarks (create, Bookmark Editor); Camera Settings (Resolution Gate, Film Gate, Gate Mask, Field Chart, Safe Action, Safe Title, Film Origin, Film Pivot, Fill/Horizontal/Vertical/Overscan fit…); Camera Attribute Editor; Camera Tools; Image Plane (import, attributes); View Sequence Time (Camera Sequencer).

### 14.2 Panel menu: Shading
Wireframe (4); Smooth Shade All (5); Smooth Shade Selected Items; Flat Shade All; Flat Shade Selected Items; Bounding Box; Use Default Material; Wireframe on Shaded; X-Ray; X-Ray Joints; X-Ray Active Components; Cycle rig display mode (Alt+A); Color Index Mode (Linux); Backface Culling; Smooth Wireframe; Hardware Texturing (6); Hardware Fog; Depth of Field; Apply Current to All. Viewport 2.0 option boxes expose Screen Space Ambient Occlusion, motion blur, anti-aliasing, transparency algorithm and similar settings (Renderer > Viewport 2.0 □).

### 14.3 Panel menu: Lighting
Use Default Lighting; Use All Lights (7); Use Selected Lights; Use Flat Lighting; Use No Lights; Two Sided Lighting; Shadows.

### 14.4 Panel menu: Show
- Category toggles organised into groups (Curves & Surfaces, FX, Rigging & Animation, Lighting/Shading & Rendering, Viewport Utilities): NURBS curves, surfaces, CVs, hulls, polygons, subdivs, planes, lights, cameras, image planes, joints, IK handles, deformers, dynamics, fluids, hair, nParticles, nRigids, dynamic constraints, locators, dimensions, pivots, handles, textures, strokes, motion trails, plug-in shapes, **Grid**, **Manipulators**, **HUD**, Selection Highlighting, and more. *All* / *None* at the top.
- **Presets**: save and recall named show-filter sets.
- **Isolate Select** (per panel): View Selected (Ctrl+1; the word "Isolate" appears in the panel), Auto Load New Objects, Auto Load Selected Objects, Load/Add/Remove Selected Objects, Bookmarks (saved as sets in the scene). Works on components as well as objects, and affects display only, not rendering.
- **Playblast Display**: hide elements from playblasts only.
- **Selection Highlighting** toggle.

### 14.5 Panel menu: Renderer
Viewport 2.0 (default, with an option box for its settings); Arnold-based viewport rendering in recent versions; the legacy viewports appear only if re-enabled.

### 14.6 Panel menu: Panels
- **Perspective**, **Stereo**, **Orthographic** (front, side, top, *New* Front/Back/Right/Left/Top/Bottom), **Look Through Selected** (look through any camera or light).
- **Panel ▸** turns the panel into any editor: Camera Sequencer/Sequencer, Component Editor, Content Browser, Create Node, Dope Sheet, Dynamic Relationships, Graph Editor, Hypershade, Node Editor, Outliner, Pose Editor, Paint Effects, Profiler, Reference Editor, Relationship Editor, Render View, Script Editor, Shape Editor, Stereo, Time Editor, Trax Editor, UV Editor.
- **Hypergraph Panel ▸** (Hierarchy, existing Hypergraphs, New Scene Hierarchy, New Input and Output Connections).
- **Layouts ▸**, **Saved Layouts ▸**, **Tear Off**, **Tear Off Copy**, **Panel Editor**.

### 14.7 Panel toolbar (left to right)
| Group | Buttons |
|---|---|
| View | Select Camera (RMB: switch/create cameras); Lock Camera; Camera Attributes; Bookmarks (RMB: list/Editor); Image Plane (RMB: import, display mode, delete); 2D Pan/Zoom (RMB: 2D bookmarks, Ignore 2D Pan/Zoom); Blue Pencil |
| Camera settings | Grid (RMB: all panels / Grid Options); Film Gate; Resolution Gate; Gate Mask; Field Chart; Safe Action; Safe Title |
| Shading | Wireframe; Smooth Shade All; Use Default Material; Wireframe on Shaded; Textured |
| Lighting | Use All Lights; Shadows |
| Isolate | Isolate Select |
| X-Ray | X-Ray; X-Ray Active Components; X-Ray Joints |
| Viewport 2.0 effects | Screen Space Ambient Occlusion; Motion Blur; Multisample Anti-Aliasing; Depth of Field |
| Colour management | Exposure (click toggles default/modified); Gamma; View Transform toggle + drop-down (display-only, not saved to renders) |

The set of buttons varies slightly with the chosen renderer.

### 14.8 Heads-Up Display (Display > Heads Up Display)
Hold Ctrl while toggling to keep the menu open. Default on: Camera Names (bottom centre), View Axis (bottom left), In-View Messages, In-View Editors, Caps Lock warning, Symmetry (top middle, when active). Available and off by default: Animation Details, Current Frame, Focal Length, Frame Rate, HIK Details, Object Details (top right), Origin Axis, Poly Count (cage or smooth-preview stats: vertices, edges, faces, triangles, UVs — in rows for scene, selection, selected components), Scene Timecode, Select Details, Viewport Renderer name (top centre), Cache, Evaluation / EM State / Manipulation / GPU Override, Memory Limit, Game Vertex Count (plug-in), Material Loading Details, Particle Count, XGen Info. HUD colours are set in Color Settings; Show > HUD hides all HUD items for one panel; custom readouts can be added with the `headsUpDisplay` command.

### 14.9 Visual defaults of the viewport
- Background: grey gradient by default (Alt+B cycles gradient, black, dark grey, light grey).
- Grid: ground plane grid with darker axis lines; size/spacing/colour in Display > Grid □.
- Selected objects: lead object light green wireframe, other selected white; unselected wireframes dark blue/black by default and colour-coded per object or per display layer (Display > Wireframe Color).
- Wireframe on shaded overlays a thin dark wireframe; selected objects get a highlight wireframe.
- Joints draw as spheres with cones ("bones"); IK handles as lines; NURBS curves as thin lines with CVs as small purple marks in component mode.
- In-view messages fade in at the bottom/centre (e.g. "Isolate", tool messages).

### 14.10 Smooth Mesh Preview & proxies
- **1/2/3** switch a polygon object between no smoothing, cage + smooth preview, and smooth preview.
- **Page Up/Down** change preview divisions.
- `` ` `` / `~` toggle subdiv-proxy original vs. smoothed / both.

### 14.11 Blue Pencil
2D annotation layer per camera: pencil, brush, eraser, text, line, arrow, ellipse, rectangle; frames appear as blue rectangles on the Time Slider; ghosting of previous/next frames; RMB marking menu; B/M drag for size/opacity.

---

## 15. Channel Box and Layer Editor

### 15.1 Role and placement
Docked on the right by default (sidebar tab), toggled with **Ctrl+A** (which alternates with the Attribute Editor) or the Status Line icon. Autodesk calls it the primary, fastest tool for editing attributes. Compared to the Attribute Editor it shows only keyable (and "displayed non-keyable") attributes, edits many selected objects at once, is narrow and resizable, and exposes construction history.

### 15.2 Sections (for a geometric object)
```
pCube1                          ← transform node name (editable by double-click)
  Translate X   0               ← keyable attributes, right-aligned numeric fields
  Translate Y   0
  Translate Z   0
  Rotate X      0
  …
  Scale Z       1
  Visibility    on
SHAPES
  pCubeShape1                   ← shape node(s); click name to expand attributes
INPUTS
  polyCube1                     ← construction history; click to expand
    Width 1, Height 1, Depth 1, Subdivisions Width 1…
OUTPUTS
  initialShadingGroup           ← nodes receiving data
```
- With several objects selected, only the last-selected shows, but edits apply to all selected objects of the same type; the **Object** menu lets you view another.
- In component mode, a single shape section shows component attributes; NURBS CVs can be displayed and edited via "CVs (click to show)".
- Clicking a node name in INPUTS (e.g. `polyExtrudeFace1`) and pressing **T** shows that node's manipulator.

### 15.3 Editing values
- Click a field and type; Enter applies to all selected objects.
- Drag-select a column of attribute *names* to edit several at once (type once, applies to all highlighted).
- **Virtual slider**: select one or more attribute names, then **middle-drag left/right in the viewport** to scrub values. Speed (slow/medium/fast/hyperbolic) is set under Edit > Settings; modifier keys temporarily slow or speed the drag.
- Numeric fields accept relative operators (e.g. `+=10`, `*=2`) and simple expressions.
- Booleans and enums show on/off and drop-downs.
- Right-click an attribute name for the Channels menu (key, lock, mute, break connection…).

### 15.4 Colour states (field background colours)
| Colour | Meaning |
|---|---|
| Grey | Locked |
| Light grey | Non-keyable (displayed) |
| Brown | Muted |
| Light green | Blended (pairBlend) |
| **Red** | **Keyed on this frame** |
| Dark pink | Keyed, but not on this frame |
| Light pink | Key altered (value changed since keying) |
| Purple | Driven by expression |
| Light blue | Constrained |
| Yellow | Connected (other connection) |
| Green | Animation layer |
| Blue | Set Driven Key |
| Light orange | Animation clip |

(Older Maya used light orange for "keyed"; red/pink states came later.)

### 15.5 Channel Box menus
- **Channels**: Key Selected, Key All Keyable, Breakdown Selected, Breakdown All, Mute/Unmute Selected/All, Sync Selection in Graph Editor, **Sync Timeline Display** (Time Slider shows/keys only selected channels), Cut/Copy/Paste/Delete Selected (animation), Copy/Paste Selected Attribute Values, Duplicate Values, Freeze (translate/rotate/scale/all), Break Connections, Select Connection, Lock/Unlock Selected, Hide Selected, Lock and Hide Selected, Make Selected Nonkeyable/Keyable.
- **Edit**: Expressions…, Set Driven Key…, Graph Editor, Channel Control (keyable/hidden/non-keyable lists), Connection Editor, Attribute Editor, Material Attributes, Add/Edit/Delete Attribute, Publish/Unpublish to Asset, Lock Unpublished Attributes, Select Node, Delete Node, Delete History; **Settings**: attribute adjustment speed, Hyperbolic, Show Namespace, No/Invisible/Standard Manips, Change Precision, Reset to Default, Channel Names (Nice/Long/Short).
- **Object**: switch which selected object is displayed.
- **Show**: Assets (published attribute display), Attributes filter (by type: Translate, Rotate, Scale, user-defined…; Clear Below; Invert Shown; Show All; Show Selected Type(s); Create Entry; Delete Entry).
- A small toolbar above the Channel Box (in the sidebar) toggles Channel Box only / Layer Editor only / both, and switches between Channel Box and Attribute Editor.

### 15.6 Layer Editor (below the Channel Box)
Two tabs: **Display** and **Anim** (render layers moved to the separate Render Setup editor).

**Display layers**
- Each row: **V** (visibility), **P** (playback visibility), a three-state type toggle (*blank* normal / **T** template / **R** reference = visible but unselectable), a colour swatch, and the layer name. Double-click to edit name, colour, and display options.
- Menus: *Layers* (Create Empty Layer, Create Layer from Selected, Select Objects in Selected Layers, Remove Selected Objects, Membership, Attributes, Delete, Set All Layers…, Sort), *Options* (Make New Layers Current, Add New Objects to Current Layer, Auto Overwrite, Show Namespace…).
- Toolbar buttons: move layer up/down, create empty layer, create layer from selection.

**Animation layers**
- Base Animation plus stacked layers, each with **weight** slider (keyable), **Mute**, **Solo**, **Lock**, ghost colour, override/additive mode. Selected/active layers drive which keys the Time Slider and Graph Editor show; the Range Slider has an anim-layer menu.

---

## 16. Attribute Editor

### 16.1 Role
Shows *every* attribute of the selected node and the nodes connected to it, with full graphical controls (sliders, colour swatches, ramps, graphs, texture map buttons). Opens docked in the sidebar by default (can be set to a separate window in Interface preferences). **Ctrl+A** toggles it with the Channel Box.

### 16.2 Layout (top to bottom)
1. **Menu bar**: List, Selected, Focus, Attributes, Show, Help.
2. **Tab row**: one tab per related node (e.g. `pCube1` transform | `pCubeShape1` shape | `polyCube1` history | `lambert1`/`standardSurface1` material). Arrows at the right end scroll; right-click them to pick a node. Nodes of filtered types are hidden from tabs (Show > By Node Type).
3. **Node header**: node type label, **node name field** (editable — rename here), **Focus** button, **input connection** and **output connection** arrow buttons (click: go to first connected node; right-click: list all), **Presets** button (save/load/blend attribute presets, plus shipped presets), **Show / Hide** buttons.
4. **Body**: collapsible **frames** (dark grey header bar with a triangle) such as *Transform Attributes* (Translate/Rotate/Scale/Shear, Rotate Order, Rotate Axis, Inherits Transform), *Pivots*, *Limit Information*, *Display*, *Node Behavior* (caching, frozen, node state), *UUID*, *Extra Attributes* (user-added). Each attribute row: label, field(s), slider, and often a **map button** (checkerboard icon) that creates/opens a texture connection.
5. **Notes** section (optional, Show > Show Notes).
6. **Bottom buttons**: **Select**, **Load Attributes**, **Copy Tab** (opens the current node in a new floating Attribute Editor).

### 16.3 Menus
- **List**: Auto Load Selected Attributes (default on), Load Selected Attributes, **Pin Tab** (also an icon — keeps the tab loaded when selection changes).
- **Selected**: lists currently selected objects. **Object**: lists all scene objects of a chosen type.
- **Focus**: nodes you have selected while the editor was open, most recent at top.
- **Attributes**: Add, Delete, Edit Attributes.
- **Show**: By Node Type filters (Enable/Toggle/Disable All, Add New Filter Type, Add Filter Types for Selected/Related, Remove Filter Type, Save/Load Show Preset), Set Current View / Set Global View (custom Attribute Editor templates), Show default if no global view, Show View Labels, Show Notes, Show Color Managed Pots.
- **Display** (in some versions) / Help.

### 16.4 Attribute right-click menu
Create New Expression; Set Key; Set Breakdown; Set Driven Key; Lock/Unlock Attribute; Ignore/Don't Ignore when Rendering (for connected attrs); Break Connection; the name of the connected node (click to jump there); Color Chooser for colour attributes.

### 16.5 Graphical controls
- **Colour swatch** → Color Chooser (wheel/HSV/RGB, eyedropper, palettes and history; colour-managed).
- **Ramps** (gradient with circular handles above and square colour icons below; click to add, X to delete; interpolation types).
- **Graphs** (falloff/profile curves; click to add points; active point drawn with a white border); can be expanded into a larger window.
- Sliders paired with numeric fields; sliders often allow typing beyond their soft range.
- Colours of fields follow the Channel Box colour states.

---

## 17. Outliner

### 17.1 Role
A hierarchical, indented list of every node in the scene (one of the two main scene-management editors; the other is the Hypergraph). It also shows things invisible in viewports, such as the default cameras, sets and shaders.

### 17.2 Parts
1. **Menu bar**: Edit (rename, select, etc.), **Display**, **Show**, Help — and **Panels** when the Outliner is in a panel.
2. **Render Setup filter** bar (optional): filter by render layer.
3. **Search field**: find any node; supports wildcards and filtering options.
4. The tree: groups and hierarchies, shapes (if shown), assigned materials (optional), sets, assets, reference nodes, scene assemblies.

### 17.3 Interaction
- Click to select (syncs with viewport). **Shift+click** adds; **Ctrl+click** toggles.
- Click **+/−** to expand one level; **Shift+click +/−** to expand/collapse the whole subtree.
- **Middle-drag** a node onto another to **parent** it; middle-drag between nodes to **reorder**; middle-drag to empty space to **unparent**. (P / Shift+P also work.)
- **Double-click** a name (or select + Enter) to rename; only `_` and `#` are legal punctuation in names.
- **Double-click the node icon** to open it in the Attribute Editor.
- **H** toggles visibility; hidden objects' names draw greyed out.
- **Alt+MMB** to pan; **Ctrl+Alt+MMB** fast pan.
- **F** with the cursor over the Outliner jumps to the selected node.
- Right-click for context menus (Display/Show items plus node-specific menus: Reference, Asset, Scene Assembly, Render Setup, materials, *Hide in Outliner*).
- Name colours can be set per node (Attribute Editor > Display > Use Outliner Color).
- Panels > Tear Off Copy opens an independent second Outliner.

### 17.4 Display menu
DAG Objects Only; Shapes; Assigned Materials; Time Editor; Reference Nodes; Reference Members; Attributes (Channels) (round +/- buttons expand attributes; double-click opens Expression Editor); Set Members; Connected; Show Namespace; Ignore "Hidden in Outliner"; Ignore "Use Outliner Color"; Show Mute Information; Organize by Layer; Organize by Clip; Auto-expand Layers; Window Layout (split horizontally/vertically); Advanced Asset Contents; Channel Names (Nice/Long/Short); Sort Order (Scene Hierarchy / Alphabetical Within Type); Attribute Order; Animation Layers Filter; Render Setup Filter.

### 17.5 Show menu
Objects (type filters; Ctrl keeps the menu open; Clear Below), Attributes (filter by Hidden, Driven by Anim Curve/Expression/Driven Key, Keyable, Scale/Rotate/Translate, User Defined, Published), Invert Shown, Show All, Show Selected Type(s), Select Attributes…, Create Entry, Delete Entry, Show Auxiliary Nodes, Auxiliary Nodes… editor.

### 17.6 Embedded outliners
The Graph Editor, Dope Sheet and others embed their own outliners with the same look and many of the same features (search, filters, horizontal split), plus editor-specific features such as pins.

---

## 18. Time Slider, Range Slider and playback controls

### 18.1 Time Slider
- A ruler of frame numbers; time units default to 24 fps (film).
- **Current Time Indicator**: a grey block you drag to scrub; **current time field** at the right shows/accepts the current frame.
- **Key ticks**: red marks for keys on the selected object(s); **breakdowns** are green; selected keys turn white over a muted blue selection range (since 2024; previously the range was bright red).
- **Shift + drag** selects a time range (with its keys); drag the middle arrows to move, the end arrows to scale; **Ctrl+drag** copies; Shift+Alt drag avoids viewport updates; middle-click-drag moves the selection range.
- **Color Coded Keys** option: coloured "beads" above ticks show which channel type was keyed (translate/rotate/scale/other).
- **Time Slider Bookmarks**: coloured tags in a margin above the ruler with solid "legs" marking a range; hover for the name; drag to move, drag edges to resize, double-click to select its frames; created with the Range Slider bookmark icon or Alt+T; Bookmark Manager lists them.
- **Cached Playback status lines**: a blue stripe for the animation cache and a pink stripe for dynamics; turns yellow in Safe Mode; right-click to toggle, flush or change caching mode.
- **Audio waveform**: grey waveform after importing sound (since 2024 it no longer obscures numbers).
- **Blue Pencil frames**: blue rectangles; Shift-click to select and retime.
- **Resizable height**: drag its top edge.
- **Right-click** anywhere → **Animation Controls menu**: Cut/Copy/Paste/Paste Connect/Delete keys, Snap, Delete Keys submenu (Unsnapped, Before/After Current Frame, Outside Current Range, Redundant Keys), Tangents, Blue Pencil display, Bookmarks (Create, Frame, Delete, Show, Delete All, Bookmark Manager), Color Coded Keys, Cached Playback (on/off, modes, flush, preferences), Playback Speed, Playback Looping, Set Range To (Selected, Sound Length, Preferences…), Time Display, Sound, Key display by animation layer.
- **K + MMB drag** in the viewport scrubs time anywhere (virtual time slider).

### 18.2 Playback controls (right of the Time Slider)
Go to Start, Step Back Key, Step Back Frame, Play Backwards, Play Forwards (Alt+V), Step Forward Frame, Step Forward Key, Go to End. Esc stops playback.

### 18.3 Range Slider (below the Time Slider)
Left to right: **Animation Start**, **Playback Start**, the **range bar** (drag ends to resize; drag middle to slide; double-click to toggle between playback range and full range), **Playback End**, **Animation End**, a **Time Slider Bookmark** icon. Changes are undoable.

### 18.4 Character / Anim Layer menus and Playback options
- **Character Set** drop-down ("No Character") and **Animation Layer** drop-down ("No Anim Layer").
- **Playback options** (right end): **Framerate** drop-down (24 fps etc.), **Loop** button (Continuous / Once / Oscillate), **Cached Playback** toggle (RMB: modes, flush, prefs, colours), **Cut Slider / Context view** toggle (Animate in Context, 2026), **Volume** (click for a slider, double-click to mute, RMB for the Audio menu), **Auto Key** toggle (icon highlights when active), **Animation/Time Slider Preferences** button.

### 18.5 Related preferences
Time Slider prefs: playback speed (real-time, every frame, half, twice…), max playback speed, update view (active/all), key tick size/colour, show playback fields, Auto Snap Keys, loop behaviour when stepping, cached playback stripe position and width. Frame-rate choices run from 2 fps to 48,000 fps.

---

## 19. Every other editor

All of these can float, dock, or live inside a view panel (Panels > Panel). Most share conventions: a menu bar, an icon toolbar, an embedded outliner on the left, Alt+mouse navigation inside 2D views (Alt+MMB pan, Alt+RMB / wheel zoom), **F** and **A** to frame, and right-click marking menus.

### 19.1 Animation editors

**Graph Editor** (Windows > Animation Editors)
- Three parts: **toolbar** on top, **outliner** on the left (channels, search, pins, horizontal split), **graph view** on the right (time horizontally, value vertically).
- Curve colours: X red, Y green, Z blue; other attributes in other colours; **grey curve with black keys = locked**; faded/dotted = muted; purple = time-warp/speed; faded = referenced. Buffer curves show the pre-edit shape.
- Key shapes: dots for normal keys; diamond outlines for non-weighted; black keys are locked; selected keys and tangent handles highlight.
- **Toolbar** (default or "simple" version): Move Nearest Picked Key, Insert Keys, Lattice Deform Keys, Region and Retime tools; numeric Stats fields for selected keys (time/value, and since recent versions in/out tangent angle and weight); Frame All, Frame Playback Range, Center Current Time; **tangent buttons**: Auto (Auto Span/Auto Ease/Auto Mix/Auto Custom — grouped and collapsed by default in 2027), Spline, Clamped, Linear, Flat, Step, Step Next, Plateau; Break/Unify tangents; Free/Lock tangent weight; Weighted tangents; Snap/Lock options; Absolute / Stacked / Normalized views; Buffer curve snapshot/swap; Pre/post infinity; Isolate curve display, Channel box sync, etc.
- **Tangent types**: Auto (the default for new keys; flattens at extremes and avoids overshoot), Spline, Clamped, Linear, Flat, Stepped, Stepped Next, Plateau, plus Fixed/Fast/Slow in commands.
- **Menus**: Edit, View (Show Results, Show Buffer Curves, Play Range Shades, Pins, Keys/Tangents visibility: Always/Active Only/On Active Keys/Never, Infinity, Curve Names, **Stacked View**, **Normalized/Absolute**, Themes/colour schemes, Simple Toolbar), Select, Curves (Pre/Post Infinity, Bake Channel, Simplify, Euler Filter, Smooth/Butterworth filter, Change Rotation Interp, Spreadsheet…), Keys, Tangents, List (Auto Load Selected, Load Selected, Add Selected…), Show.
- **Shift+S + click** in the graph: keyframe marking menu (swipe left) / tangent marking menu (swipe right).
- Middle-drag moves selected keys/tangents freely; Shift-middle-drag constrains to time or value.

**Dope Sheet**
- Same layout: menu bar, toolbar, outliner, view area (time horizontally, items vertically). Keys are rectangles/ticks.
- Summary rows: **Dope Sheet Summary**, **Scene Summary**, **Hierarchy Below** (a parent row summarises its children); colour-coded blocks by hierarchy level and selection.
- Tools: Select, Move Keys, Scale Keys, Insert Keys; Dope Sheet manipulator for scaling ranges; sound waveform; time ruler with play-range shading.

**Time Editor** (non-linear clip editor, 2017+), **Trax Editor** (legacy clip editor), **Sequencer** (shot editor; rebuilt in 2027 with a modern high-DPI timeline, trimming/scaling by dragging shot edges, labels, grouping and OpenTimelineIO interchange in 2027.1; formerly *Camera Sequencer*).

**Other animation tools**: Set Driven Key window (Load Driver / Load Driven / Key), Expression Editor, Animation Layer Editor (in the Layer Editor), Character Sets, **HumanIK Character Controls** (sidebar panel with a clickable body picker, Definition/Skeleton/Controls tabs, source drop-down for retargeting), Quick Rig, **MotionMaker** editor (AI-generated locomotion; editor with hotkeys, character keys and paths; horse archetype added 2027), Ghost Editor and Motion Trails (Visualize menu), Turntable, Playblast (Windows > Playblast; Ctrl… options for viewer, format incl. WebM since 2026), Bookmark Manager, Blend Shape / **Shape Editor** (blend shape targets with weight sliders, in-betweens, sculpt edit buttons, groups), **Pose Editor** (pose interpolators), Animated Sculpting (Pose Sculpting workspace), Cached Playback & **Evaluation Toolkit** (parallel/serial/DG evaluation, GPU override, debugging), Profiler.

### 19.2 Modelling editors
- **Modeling Toolkit** (sidebar tab): selection-mode buttons (multi, vertex, edge, face, UV); Pick/Marquee, Drag, Tweak/Marquee styles; Camera Based Selection; Highlight Backfaces; Preview Loop/Ring; Symmetry; Selection Constraints; soft selection; transform constraints; **Mesh** section (Combine, Separate, Smooth, Booleans…), **Components** section (Extrude, Bevel, Bridge, Add Divisions…), **Tools** section (Multi-Cut, Target Weld, Connect, Quad Draw…). Ctrl-click a mode icon converts the selection.
- **Quad Draw** retopology tool (Ctrl+Shift+Q), **Multi-Cut** (Ctrl+Shift+X), Target Weld, Connect, Crease Tool, Sculpt Tool, Smart Extrude, Smart Bevel.
- **Sculpting tools** (Mudbox-derived, 2016+): Sculpt, Smooth, Relax, Grab, Pinch, Flatten, Foamy, Spray, Repeat, Imprint, Wax, Scrape, Fill, Knife, Smear, Bulge, Amplify, Freeze, Mask; brush settings in Tool Settings; Sculpting shelf; B/M/N drag to change size/strength.
- **UV Editor**: 2D UV view with grid (0–1 tile, UDIMs), textured background with checker shader, shaded UVs (semi-transparent, overlap and winding colours), distortion shader, texture-border display, colour-coded shell borders, isolate select, exposure/gamma controls; the **UV Toolkit** panel on its right (collapsible sections: selection masks and constraints, Soft Selection, Transform, Create — planar/cylindrical/spherical/automatic/camera-based projection, Cut & Sew, Unfold, Align & Snap, Arrange & Layout, UV Sets); tools: Cut UV, Sew UV, Unfold, Optimize, Grab, Pin, Pinch, Smear, Lattice; RMB and Shift+RMB marking menus; UV Set Editor.
- **Component Editor** (spreadsheet of per-component values such as skin weights), **Attribute Spread Sheet**, **Mesh Display** menu (normals, soften/harden, vertex colours), **Paint Vertex Color** tool, **Transfer Attributes**, **Retopology** (Flow Retopology, cloud-assisted, 2025+).

### 19.3 Rigging editors
- **Paint Skin Weights** tool (Artisan brush with influence list, Paint/Replace/Add/Scale/Smooth operations, colour ramp feedback, flood, mirror), **Skin Tools** (2027: layer-based skinning based on ngSkinTools, masking and mirroring), Component Editor for numeric weights, Interactive Bind Skin, Copy/Mirror Skin Weights.
- **Joint Tool**, Insert Joint, Mirror Joints, Orient Joint, IK Handle/IK Spline tools; joint display toggles (Display > Transform Display > Local Rotation Axes, joint size).
- Constraints (Parent, Point, Orient, Scale, Aim, Pole Vector, Geometry, Normal, Tangent, Point on Poly, Closest Point, Motion Path).
- Deformers (Blend Shape, Cluster, Lattice, Wrap, Proximity Wrap, Delta Mush, Tension, Morph, Nonlinear (Bend/Flare/Sine/Squash/Twist/Wave), Soft Mod, Sculpt, Wire, Wrinkle, Shrink Wrap, Texture deformer, Jiggle, ML Deformer) with Deformer Weights painting.
- **Node Editor** for rig wiring; **Connection Editor**; **Channel Control**; **Namespace Editor**; controller tagging (Control > Tag as Controller); Character Sets.

### 19.4 Shading, lighting and rendering editors
- **Hypershade** (2016 redesign): dockable panels **Browser** (tabs: Materials, Textures, Utilities, Rendering, Lights, Cameras, Shading Groups, Bake Sets, Projects, Asset nodes…; swatch/list views), **Material Viewer** (live preview on sphere/cloth/teapot etc. using Arnold or Hardware), **Create** panel (searchable node library: Favorites, Maya, Arnold, OpenPBR/MaterialX…), **Bins** (sorting bins), **Work Area** (Node Editor tabs to build networks; Tab to create nodes), **Property Editor** (Attribute Editor or "Lookdev" template view). Other editors (Viewport, Render View, Outliner, UV Editor, Graph Editor, Attribute Spread Sheet, Connection Editor) can be docked inside it.
- **Node Editor**: dependency-graph schematic. Node view modes **Simple (1)**, **Connected (2)**, **Full (3)**, **Custom (4)**; ports drawn as small circles on node edges; click-drag (left or middle) between ports to connect; drag a connection to re-route; Tab to create nodes; tabs (create, rename, close, tear off, restore last closed); bookmarks; **pin** nodes (P) so they keep their place; additive graphing mode; Lock graph; show input/output/both connections; connection line styles; frame (A/F); zoom (=/−); RMB marking menus; render swatches; Sync selection with viewport.
- **Hypergraph**: older schematic with two modes — Hierarchy (DAG boxes) and Input/Output Connections.
- **Render View**: render current frame/region, IPR, snapshot, keep/remove images (slider to compare stored images; Ctrl+←/→), real size, frame image, display channels, colour management.
- **Arnold RenderView** (interactive progressive render window with AOVs, crop region, snapshots, debug shading).
- **Render Settings** window (renderer selector; Common tab with output paths, frame range, resolution presets; renderer-specific tabs).
- **Render Setup** (layers → collections → overrides, with a property editor), **Light Editor** (spreadsheet of lights with solo/mute, intensity, colour, exposure, light groups), **LookdevX** graph editor (USD/MaterialX materials), **Relationship Editors** (light linking, shading groups, sets), **Content Browser** (presets, example scenes, assets), Texture/Lighting baking editors, **Color Management** preferences (OCIO).

### 19.5 Scene management editors
**Reference Editor** (load/unload/reload, proxies, file path, namespace), **Namespace Editor**, **File Path Editor**, **Plug-in Manager** (Loaded / Auto load checkboxes per plug-in), **Project Window / Set Project**, **Asset editors**, **USD Layer Editor** and USD Composition Editor (Maya USD plug-in), **Bifrost Graph Editor** and **Bifrost Browser**, **MASH Editor/Outliner**, **XGen** windows, **Golaem** (crowds, 2026+), **Output Window**, **Autodesk Assistant** (2027: in-app AI help panel; in 2027.3 it can also modify the scene).

---

## 20. The scripting surface

### 20.1 Command Line (bottom of the window)
- A **MEL/Python toggle label** on the left (click to switch language).
- An **input field** for single commands; **Up/Down** arrows scroll command history; **Enter** executes and returns focus to the viewport; **numeric-keypad Enter** executes and keeps focus in the field.
- A **result field** on the right whose background colour changes for warnings and errors showing the last result/message; the divider between input and result is draggable.
- A **Script Editor button** at the far right.

### 20.2 Help Line
Single line beneath the Command Line showing the description of whatever menu item or icon the mouse is over, and step-by-step prompts for the active tool (e.g. "Select a face to extrude"). ToolClips (rich tooltips) can be enabled in Help preferences.

### 20.3 Script Editor
- **Top pane: history**, a running log of commands Maya executes and their results (`// Result: pCube1 polyCube1 //`), warnings (`// Warning: … //`) and errors (`// Error: … //`).
- **Bottom pane: input tabs**, each a MEL or Python tab marked with a language icon; add tabs with **+** or Ctrl+T; rename, reorder, delete; tabs persist between sessions.
- **Toolbar**: Open/Load script, Source script, Save script, Save script to Shelf, Clear history / input / all, show history / input / both, **Echo All Commands**, Show line numbers, Execute all, Execute selected, search up/down, go to line.
- **Execution**: Ctrl+Enter (selected text or all), numeric-keypad Enter, Command > Execute; executed text is cleared from the tab unless selected first.
- **Menus**: File, Edit (undo/redo, indent/unindent, clear, Go to Line…), History (Batch render messages, **Echo All Commands**, Line numbers in errors, Show stack trace, Suppress results/info/warnings/errors…), Command (Show line numbers, Use tabs for indent, Auto-close braces, Command Completion, Object Path Completion, Show Tooltip Help, Command Documentation…), Tabs, Help.
- **Echo All Commands** shows every underlying call, including UI scripts — the classic way users learn which command a button runs and copy it into a shelf.
- Ctrl+mouse wheel resizes text; syntax highlighting; auto-completion with Ctrl+Space.

### 20.4 Why this matters for the feel
Because the UI is a thin layer over commands, every Maya user eventually:
1. watches the Script Editor while clicking menus,
2. middle-drags the echoed commands to the shelf,
3. binds them to hotkeys or marking menus.

A clone that lacks command echoing and drag-to-shelf loses an important part of the Maya experience.

### 20.5 How the UI itself is built
- The interface is Qt (Qt 6 since Maya 2025), customised by Autodesk; custom UI can be built with MEL UI commands (`window`, `columnLayout`, `frameLayout`, `button`, `floatSliderGrp`, `attrFieldSliderGrp`…), **PySide**, or **Qt Designer** `.ui` files, and docked via `workspaceControl`.
- The main menus, shelves, marking menus, hotbox contents, Attribute Editor templates (`AE<nodeType>Template.mel` / Python templates) and many editors are MEL scripts in Maya's `scripts/startup` and `scripts/others` folders, which is why they are so customisable.
- User state lives in the prefs folder: `userPrefs.mel` (optionVars), `windowPrefs.mel`, shelves, hotkey sets (`.mhk`), marking menus, workspaces, and colour settings.

---

## 21. Customisation, preferences and visual design language

### 21.1 Preferences window (Windows > Settings/Preferences > Preferences)
Left-hand category tree, right-hand pane, *Save* at the bottom; *Edit > Restore Default Settings* resets all categories. Categories include:
- **Interface**: Interface (menu set at startup, Show icons in menus, Show menu sets in Hotbox…, where the Attribute Editor/Tool Settings/Layer Editor open: main window or separate window, Remember size and position), **UI Elements** (which bars are visible, Show Layer Editor within Channel Box), **Interface Scaling** (match OS DPI or custom 100–200%), ViewCube, Help (popup/tool tips, ToolClips, Help Line).
- **Display**: Viewport 2.0, Kinematics (joint size), Animation, **Manipulators** (size, handle size, line size, pick size, previous-state size, default manipulator for Show Manipulator, smart hide with Ctrl/Shift, pivot manipulator handles), NURBS, Polygons, Subdivs, Fonts.
- **Settings**: World Coordinate System (Y-up or Z-up), Working Units (linear, angular, time), Tolerance, **Animation** (Auto Key, default in/out tangents, weighted tangents, rotation interpolation, Graph Editor settings, evaluation mode), Assets, Cameras, Color Management, Dynamics, Files/Projects, File References, **Modeling** (Keep faces together, construction history defaults…), **Modeling Toolkit**, **Node Editor**, Rendering, **Selection** (click-drag select, single marquee select, affects active, pick chooser, preselection highlight, track selection order, select dead space and tweak dead space pixel ranges, child highlighting, face selection by centre or whole face, priority), **Snapping**, Sound, **Time Slider** (playback speed, key ticks, cached playback stripes…), **Undo** (infinite or queue size, consolidate time changes), GPU Cache, Save Actions, Applications (external image editors).

### 21.2 Color Settings window
Tabbed (General, **Active**, **Inactive**) colour lists: background, grid, HUD, viewport elements; Active tab includes **Lead Object** (default light green) and selected Objects (white), active components; Inactive tab includes default wireframe colours for every object type, deformers, joints, components. Also Time Slider colours (key ticks, range, cached playback stripes), Graph Editor colours and themes, Smooth Mesh Preview, UV Editor colours. Changes can be saved to prefs.

### 21.3 Shelf Editor, Marking Menu Editor, Menu Set Editor
Covered in sections 5.3, 11.3 and 3.1.

### 21.4 Hotkey Editor
- **Hotkey Set** drop-down (Maya_Default is locked; duplicate it to edit), with Duplicate, Rename, Import/Export `.mhk`, Delete.
- **Edit Hotkeys For** categories: Menu Items (mirrors the menu structure), Editors (context-specific hotkeys for Graph Editor, Node Editor, UV Editor, Hypershade, Script Editor…), Other Items (non-menu commands such as viewport menus, tools, tangents), Custom Scripts (user runtime commands).
- **Hotkey Lister** columns: Application Command, Runtime Command, Hotkey; double-click a hotkey cell and press keys; choose **On Press** or **On Release** (important for momentary keys like snapping); *Add Additional Hotkey*; *Add to Recent Commands*.
- **Search By** Application Command / Runtime Command / Hotkey.
- An **on-screen keyboard graphic** colour-codes assigned and free keys for any modifier combination.
- **Runtime Command Editor** to create named MEL/Python commands bindable to keys.
- Reserved keys cannot be assigned. Context-sensitive hotkeys mean the same key can do different things in the viewport and in editors.

### 21.5 Visual design language
- **Colour scheme**: since Maya 2016, a flat **dark-grey** theme (main panels roughly #444; deeper grey for fields; lighter grey for frame headers), white/light-grey text, small sans-serif font, minimal bevelling. Before 2016 Maya had a lighter grey, more bevelled look and 3D-styled icons.
- **Icons**: flat, simple glyphs designed in 2016 to scale cleanly on HiDPI displays; the same icon appears on the shelf, in the menu next to the item and in marking menus.
- **Accent colours**: active/selected highlights in a blue (list selections, active tabs, selected time range), **yellow** for the active manipulator handle, **light green** lead object, **red** keys and Auto Key, **orange/yellow** selected components.
- **Axis colour language** used everywhere: X red, Y green, Z blue (manipulators, view axis, Graph Editor curves, colour-coded key beads).
- **Frame layouts**: collapsible sections with a dark header bar and a ▸/▾ triangle (Attribute Editor, tool settings, option windows, UV Toolkit, Modeling Toolkit).
- **Option windows**: consistent template — a menu bar (Edit: Save Settings, Reset Settings; Help), frames of options, and three buttons at the bottom: *[Action]*, **Apply**, **Close** (and *Apply and Close*).
- **Sliders**: numeric field + horizontal slider pairs (`floatSliderGrp`), often with a map/checker button at the end.
- **Viewport**: grey gradient background, mid-grey grid with darker axes, white HUD text, coloured axis triad.
- **Feedback**: Help Line text, In-View Messages (fading text overlays), command result field colours, red error text in the Script Editor.
- **Density**: Maya packs a lot of controls into small spaces (Status Line icons, toolbar rows), relying on tooltips and the Help Line.

---

## 22. Recreating Maya in Blender

A practical map of each defining element to Blender, with a rough difficulty rating (★ easy, config only → ★★★★ needs C/C++ changes or a fork).

| Maya element | Closest Blender mechanism | How to replicate | Difficulty |
|---|---|---|---|
| Alt+LMB/MMB/RMB navigation, F/A framing | Industry Compatible keymap; `view3d.view_selected`, `view3d.view_all` | Start from Industry Compatible, adjust remaining keys | ★ |
| Q/W/E/R/T/Y tools | Toolbar tools (`builtin.select_box`, `builtin.move`…) | Keymap; Y = custom operator remembering last tool | ★ |
| Shift toggles / Ctrl deselects / Ctrl+Shift adds | Select operators' `mode` (SET/ADD/SUB/XOR) | Rebind click and box-select modes per modifier | ★ |
| F8 object/component, F9–F12 component types | Tab, 1/2/3 select modes | Keymap to `object.mode_set` / `mesh.select_mode` | ★ |
| RMB marking menu on object | Pie menus (`wm.call_menu_pie`) | Python pie menus; but Maya-style "flick before draw" and hold-and-release need a modal operator | ★★★ |
| Shift/Ctrl/Ctrl+Shift + RMB menus | Pie menus on modifier+RMB | Context-aware Python pies that inspect selection mode | ★★ |
| Hold W/E/R + LMB tool menus | Keymap supports key+mouse only via modal operator | Modal operator that listens for key-held + click, then calls pie | ★★★ |
| Hotbox (Space hold) | No equivalent | Custom modal operator drawing all menus with `gpu`/`blf`, or a large popup menu + four directional pies; tap-vs-hold detection | ★★★★ (★★★ in Python with a simplified look) |
| Menu sets (F2–F6) | Workspaces/headers | Custom `TOPBAR` menus registered/unregistered per "set" | ★★ |
| Option boxes (□) | Redo/Adjust Last Operation panel (F9), operator `invoke_props_dialog` | Add "□" entries that open the operator's properties dialog | ★★ |
| Tear-off menus | None | Floating panel via a new window area showing a menu as buttons | ★★★ |
| Status Line | Top bar / header | Custom header with selection masks (via `tool_settings` and filters), snapping toggles, history toggle, render buttons, input box | ★★ (masks and input box need custom operators) |
| Shelf | Header buttons, sidebar panels | Python-registered tabbed shelf panel; drag-to-shelf from Info editor needs custom code | ★★ |
| Tool Box + Quick Layouts | Toolbar (T) + screen layouts | Custom vertical toolbar region; buttons switching `bpy.context.window.screen` areas | ★★ |
| Channel Box (keyable attrs, INPUTS/OUTPUTS) | N-panel / Properties editor | Python panel listing transform + custom props; "INPUTS" = modifier stack and geometry nodes inputs | ★★ |
| Channel Box colour states | Animated/driven field tinting exists (keyed fields yellow/green, driven purple) | Change theme colours; Maya's full colour set is not supported | ★★★ |
| Channel Box virtual slider (MMB drag in viewport) | None | Modal operator applying mouse delta to the selected property | ★★ |
| Attribute Editor tabs per node | Properties editor tabs (Object, Modifiers, Data, Material…) | Theme and reorder; per-node tabs need a custom panel | ★★ |
| Outliner middle-drag parenting | Outliner drag-and-drop parenting | Keymap tweaks; MMB drag needs custom handling | ★★ |
| Pick-walk with arrow keys | `select_hierarchy`, `select_more/less`, `select_next_item` | Keymap | ★ |
| Momentary X/C/V snapping | Ctrl hold toggles snapping | Modal operator toggling snap element on press and resetting on release | ★★ |
| D/Insert pivot editing | Options > Affect Only Origins / 3D cursor | Operator wrapping "affect only origins" | ★★ |
| B soft select + B-drag radius | Proportional editing (O), wheel to resize | Keymap; B-drag needs a modal operator | ★★ |
| G repeat last | Shift+R | Rebind | ★ |
| Shift+drag duplicate / extrude | Shift+D / E | Modal wrapper detecting Shift during gizmo drag | ★★★ |
| Pre-selection highlight | None for edit mode | `gpu` overlay drawn by modal hover operator; costly in Python | ★★★ |
| Manipulator look (yellow active, plane squares, centre box) | Gizmo theme colours | Theme; custom gizmos via `bpy.types.Gizmo` | ★★ |
| Time Slider (red ticks, bookmarks, range slider) | Timeline (markers, preview range) | Theme + custom draw handler for ticks/bookmarks | ★★ |
| Graph Editor / Dope Sheet | Graph Editor / Dope Sheet | Keymap and theme; tangent buttons in header | ★ |
| Hypershade / Node Editor | Shader Editor / Geometry Nodes | Keymaps (Tab-create already similar) | ★ |
| Script Editor + echo all commands | Info editor (reports operators) + Text editor + Python console | Workspace combining Info (history) and Text (input) with an Execute button | ★★ |
| Command Line with MEL/Python toggle | Python console | Custom one-line field in the status bar running Python | ★★ |
| Help Line | Status bar (shows hints) | Theme/position | ★ |
| Construction history (editable INPUTS) | Modifiers, geometry nodes, Adjust Last Operation | Conceptual difference — modifiers are the nearest equivalent | ★★★★ |
| Display layers (V/P/T/R) | Collections with visibility/selectability toggles | Panel that mirrors Maya's layer rows | ★★ |
| Visual theme | Theme XML | Dark grey Maya-like theme | ★ |

**Suggested build order**: theme → keymap (start from Industry Compatible) → Status Line and Shelf header → Channel Box panel → context pie menus → modal key+click menus → Hotbox overlay → pre-selection highlight and any remaining items that need C changes.

---

## 23. Version timeline

| Version | Notable UI change |
|---|---|
| ≤ 2015 | Light-grey, bevelled UI; Animation/Polygons/Surfaces/Dynamics/Rendering menu sets; F2 Animation, F3 Polygons, F4 Surfaces |
| **2016** | "Humanized Maya" refresh: dark-grey flat theme, new icons (also in menus), HiDPI scaling, reorganised menu sets (Modeling/Rigging/Animation/FX/Rendering), workflow-focused shelves, redesigned Hypershade, Mudbox-style sculpting, Modeling Toolkit folded into the native tools |
| **2017** | Workspaces with free docking, Time Editor, Arnold bundled |
| 2018–2022.0 | ViewCube absent from Viewport 2.0; a start screen that grew into today's Application Home; Cached Playback (2019) with the blue Time Slider stripe; Time Slider Bookmarks |
| **2022.1** | ViewCube returns (on by default, right-click to hide) |
| **2023** | In-View Editor hotkeys (Ctrl+Tab cycling) and extrude/bevel attribute marking menus; "General" naming for the default workspace in docs |
| **2024** | Time/Range Slider refresh: bookmarks in a top margin, white selected keys, muted blue range, grey waveform |
| **2025** | Qt 6; Smart Extrude; Flow Retopology |
| **2026** | Animate in Context (Cut Slider/Context view), WebM playblasts, OpenPBR default surface, Golaem |
| **2027** | Rebuilt Sequencer, Skin Tools (ngSkinTools-based), Autodesk Assistant, Smart Bevel, MotionMaker editor improvements, Graph Editor auto-tangent group |
| 2027.1–2027.3 | OTIO in Sequencer; Autodesk Assistant can modify scenes; USD Composition Editor |

---

## 24. Sources

Primary sources are Autodesk's official Maya help pages (2026/2027 where available, older versions where the current page lacked detail). Items marked *(older)* describe long-standing behaviour documented in earlier releases.

**Interface overview and main window**
- [Maya 2026 – Interface overview (main window elements)](https://help.autodesk.com/cloudhelp/2026/ENU/Maya-Basics/files/GUID-F4FCE554-1FA5-447A-8835-63EB43D2690B.htm)
- [Maya 2026 – Status Line](https://help.autodesk.com/cloudhelp/2026/ENU/Maya-Basics/files/GUID-86E5CEDA-4100-40AE-8F95-346206CF8456.htm)
- [Maya 2026 – Menus and menu sets](https://help.autodesk.com/cloudhelp/2026/ENU/Maya-Basics/files/GUID-D90A2BDB-FD05-4528-8A95-C33A02D15129.htm)
- [Maya 2026 – Windows menu](https://help.autodesk.com/cloudhelp/2026/ENU/Maya-Basics/files/GUID-67B0B363-94D9-4BF9-BDB6-75B966F5B144.htm)
- [Maya 2026 – Workspaces](https://help.autodesk.com/cloudhelp/2026/ENU/Maya-Basics/files/GUID-0384C282-3CA1-4587-9775-F7164D3F6980.htm)
- [Maya 2017 – Dock and undock windows and panels](https://help.autodesk.com/cloudhelp/2017/ENU/Maya/files/GUID-67562106-21C8-4ADD-B315-297F94CC8B4C.htm)
- [Maya Creative – Tool Box](https://help.autodesk.com/cloudhelp/ENU/MayaCRE-Basics/files/GUID-B345E162-0149-4E09-AC98-48DCFC227F33.htm)
- [Maya Creative – Application Home](https://help.autodesk.com/cloudhelp/ENU/MayaCRE-Basics/files/GUID-BA0DEED7-B0A4-4304-9A2B-DD3CAB0F688A.htm)
- [Maya 2018 – Help menu (Find Menu)](https://help.autodesk.com/cloudhelp/2018/ENU/Maya-Basics/files/GUID-E1AB1D0E-88F6-4CDC-A110-407F75FE660C.htm)
- [Maya 2017 – Shelves](https://help.autodesk.com/cloudhelp/2017/ENU/Maya/files/GUID-4A21F741-C9AC-4AE5-897E-B6F8C68ADF90.htm); [Shelf Editor](https://help.autodesk.com/cloudhelp/2017/ENU/Maya/files/GUID-06C06384-6FE5-4618-84A6-22289814D1EE.htm); [Add items to a shelf](https://help.autodesk.com/cloudhelp/2017/ENU/Maya/files/GUID-C693E884-F81A-4858-B5D6-3856EB8F394E.htm)

**Marking menus, hotbox, hotkeys**
- [Maya 2025 – Marking Menus](https://help.autodesk.com/cloudhelp/2025/ENU/Maya-Basics/files/GUID-8BA1A3AA-4C44-4779-8B22-0AAE3627E8EB.htm)
- [Maya 2023 – Hotbox customisation](https://help.autodesk.com/cloudhelp/2023/ENU/Maya-Customizing/files/GUID-750C1AEB-1247-4900-ADDC-C7B6B73A9D39.htm); *(older)* [Add a marking menu to the hotbox](https://download.autodesk.com/us/maya/2009help/files/PC_Add_a_marking_menu_to_the_hotbox.htm); [Marking Menu Editor](https://download.autodesk.com/global/docs/maya2013/en_us/files/GUID-B31BB0AC-E43F-47CC-872E-7BDF1DCDD77E.htm)
- [Autodesk – Maya keyboard shortcuts](https://www.autodesk.com/br/shortcuts/maya)
- [Maya 2019 – Default hotkeys](https://help.autodesk.com/cloudhelp/2019/ENU/Maya-KeyboardShortcuts/files/GUID-30CACC9D-8FBE-4B85-8A8F-C5ADF32DDD4E.htm)
- [Maya 2027 – Hotkey Editor](https://help.autodesk.com/cloudhelp/2027/ENU/Maya-KeyboardShortcuts/files/GUID-36D24C0F-19E4-411E-8CA9-DB7B64C3E6EA.htm); [Assign a hotkey](https://help.autodesk.com/cloudhelp/ENU/MayaCRE-KeyboardShortcuts/files/GUID-92F8EBD9-A658-4A1E-9D85-571B5B809F52.htm)

**Viewport**
- [Maya 2026 – Panel toolbar](https://help.autodesk.com/cloudhelp/2026/ENU/Maya-Basics/files/GUID-42224988-F140-4BFF-849B-F89CCB554E13.htm)
- [Maya 2026 – Panel menu: Panels](https://help.autodesk.com/cloudhelp/2026/ENU/Maya-Basics/files/GUID-EBFC78C9-0524-4928-AA66-6536C01AC316.htm); [Shading](https://help.autodesk.com/cloudhelp/2026/ENU/Maya-Basics/files/GUID-C6188583-EA9E-4880-AAE7-8D895FD94DD6.htm); [View](https://help.autodesk.com/cloudhelp/2023/ENU/Maya-Basics/files/GUID-6C1FACC3-8B01-45CB-8458-581DFAFC2A2F.htm); [Show](https://help.autodesk.com/cloudhelp/2026/ENU/Maya-Basics/files/GUID-A15B3808-D3C4-482F-98DD-BC7F45E13A36.htm); [Lighting](https://help.autodesk.com/cloudhelp/2016/ENU/Maya/files/GUID-1B8B8CF2-66F9-4262-B057-74EF1C08EDDB.htm)
- [Maya 2026 – Heads Up Display options](https://help.autodesk.com/cloudhelp/2026/ENU/Maya-Basics/files/GUID-0E9D9594-6664-4B69-B944-8B69E9551415.htm)
- [Maya 2026 – Using the ViewCube](https://help.autodesk.com/cloudhelp/2026/ENU/Maya-Basics/files/GUID-C1861E55-85FA-47F9-B4D2-71366875E56D.htm); [Autodesk forum: ViewCube returned in 2022.1](https://forums.autodesk.com/t5/maya-ideas/bring-back-the-viewcube/idi-p/7959050)
- [Maya Creative – Camera Tools menu](https://help.autodesk.com/cloudhelp/ENU/MayaCRE-Basics/files/GUID-DDE25A30-0D59-4F92-8150-98DD12EF39DE.htm)

**Selection, tools, manipulators**
- [Maya 2024 – Select Tool options](https://help.autodesk.com/cloudhelp/2024/ENU/Maya-Basics/files/GUID-60FD5F79-AC1D-46DE-B66D-2FBE73E15A30.htm); [Modeling Toolkit selection options](https://help.autodesk.com/cloudhelp/2023/ENU/Maya-Modeling/files/GUID-7EC09146-E5E8-449E-83D7-BFE7C780C32D.htm)
- [Maya 2017 – Select objects or components (modifiers)](https://help.autodesk.com/cloudhelp/2017/ENU/Maya/files/GUID-5C5F2B9B-BE16-4C49-B72B-70EA7CB4C688.htm); [Highlight components before selecting](https://help.autodesk.com/cloudhelp/ENU/MayaCRE-Basics/files/GUID-B6AB4EA9-47AC-402A-A8A8-47F62ADA72B1.htm); [Polygon component display colours](https://help.autodesk.com/cloudhelp/2016/ENU/Maya/files/GUID-500F5DE2-E5E2-43A9-9072-A128BE0DE6F4.htm); [Wireframe / lead object colour](https://help.autodesk.com/cloudhelp/ENU/MayaCRE-Basics/files/GUID-9FFD52C1-F55B-4BE5-B50E-1F28CDFD922F.htm)
- [Maya – Change the pivot point](https://help.autodesk.com/cloudhelp/2024/ENU/Maya-Basics/files/GUID-150B390E-840B-4FE3-B8E9-8DEBCE7CEC97.htm); [Soft Select components](https://help.autodesk.com/cloudhelp/ENU/MayaCRE-Basics/files/GUID-FF7C8670-97C7-4C13-9A6F-3B0A8F881EC9.htm)
- *(older)* [Use manipulators](https://download.autodesk.com/us/maya/2011help/files/Transforming_objects_Use_manipulators.htm); [Universal Manipulator](https://help.autodesk.com/cloudhelp/2017/ENU/Maya/files/GUID-84457CC5-90FE-4421-915D-D8BC1B6A0692.htm); [Manipulators preferences](https://help.autodesk.com/cloudhelp/2020/ENU/MayaLT-CustomizingMayaLT/files/GUID-8740471F-BD72-4BDC-87B4-4DE870AD51E5.htm)
- [Maya Creative – In-View Editor](https://help.autodesk.com/cloudhelp/ENU/MayaCRE-Modeling/files/GUID-C9C88AA3-CE61-4389-9A19-B6456427EBA2.htm); [Smart Extrude](https://help.autodesk.com/cloudhelp/ENU/MayaCRE-Modeling/files/GUID-64343508-9FC9-451F-AE8A-A21C09242516.htm); [Maya 2023 What's New in modelling (In-View Editor hotkeys)](https://help.autodesk.com/cloudhelp/2023/ENU/Maya-WhatsNewPR/files/GUID-A68AA257-2CAC-445D-98C4-BEA924A35FE9.htm)

**Channel Box, Attribute Editor, Outliner**
- [Maya 2026 – Channel Box menus](https://help.autodesk.com/cloudhelp/2026/ENU/Maya-Basics/files/GUID-19CD9DD8-0119-448F-A1B8-93C82A74B633.htm); [Maya 2024 – Channel Box](https://help.autodesk.com/cloudhelp/2024/ENU/Maya-Basics/files/GUID-4C954FB2-8B6A-4BBD-9695-DF432616D0D2.htm); [Channel Box colours](https://help.autodesk.com/cloudhelp/ENU/MayaCRE-Basics/files/GUID-13A3F17C-A9F9-43C5-B9C2-56B76C13AA75.htm)
- [Maya 2024 – Attribute Editor menus](https://help.autodesk.com/cloudhelp/2024/ENU/Maya-Basics/files/GUID-58E2BEDE-4C1F-4FF7-B838-AD8307D7065A.htm); [Work with the Attribute Editor](https://help.autodesk.com/cloudhelp/2023/ENU/Maya-Basics/files/GUID-240DEBFF-A7A1-466E-9F1D-004E1F823A50.htm); *(older)* [Attribute Editor](https://download.autodesk.com/us/maya/2011help/files/Basics_Windows_and_Editors_Attribute_Editor.htm)
- [Maya 2026 – Outliner](https://help.autodesk.com/cloudhelp/2026/ENU/Maya-Basics/files/GUID-4B9A9A3A-83C5-445A-95D5-64104BC47406.htm); [Outliner menus](https://help.autodesk.com/cloudhelp/2026/ENU/Maya-Basics/files/GUID-2EDE871D-ECA9-4D9F-90DF-FCA1FFF492F8.htm)

**Time Slider and animation**
- [Maya – Time Slider](https://help.autodesk.com/cloudhelp/2024/ENU/Maya-Basics/files/GUID-827ED8CD-C6AA-4495-8B5E-2FC98C8D49EE.htm); [Range Slider](https://help.autodesk.com/cloudhelp/2023/ENU/Maya-Basics/files/GUID-E9E054A1-A5D0-412C-976A-F57C0F6960B1.htm); [Playback options (2026)](https://help.autodesk.com/cloudhelp/2026/ENU/Maya-Basics/files/GUID-9853B7B5-8AD5-46F6-A921-A3771A505AD1.htm); [Animation controls menu (2026)](https://help.autodesk.com/cloudhelp/2026/ENU/Maya-Customizing/files/GUID-4A45C257-9E4D-4C63-A181-B2F94EA0C8B4.htm); [Maya 2024 Time/Range Slider updates](https://help.autodesk.com/cloudhelp/2024/ENU/Maya-WhatsNew/files/GUID-E2E58DF6-68C5-4BEC-B2A5-F35525ACE5D3.htm)
- [Graph Editor toolbar](https://help.autodesk.com/cloudhelp/2024/ENU/Maya-Animation/files/GUID-A6061A36-81FF-4F57-A081-C967F749D546.htm); [View menu (2026)](https://help.autodesk.com/cloudhelp/2026/ENU/Maya-Animation/files/GUID-ABB47176-9119-47F2-8466-6FA19C427F9F.htm); [Tangents menu](https://help.autodesk.com/cloudhelp/2022/ENU/Maya-Animation/files/GUID-43A4FE2C-4863-4EA6-B6AE-6D2B6757F6C7.htm); [Graph Editor colours](https://help.autodesk.com/cloudhelp/2020/ENU/Maya-Animation/files/GUID-778FC53E-F9C1-4B32-9ED3-0DF0981ADE84.htm)
- [Dope Sheet overview](https://help.autodesk.com/cloudhelp/ENU/MayaCRE-Animation/files/GUID-8D1AD8BC-82E9-44CB-86A4-9A68BD0ACB68.htm); [Dope Sheet view area](https://help.autodesk.com/cloudhelp/ENU/MayaCRE-Animation/files/GUID-FCE19FDD-F428-4E75-8E32-E148E495CB70.htm)

**Other editors and scripting**
- [Node Editor basics](https://help.autodesk.com/cloudhelp/2023/ENU/Maya-Basics/files/GUID-68E825E4-140B-4B4E-97AC-E1C5E0AA84A0.htm); [Node Editor menu and toolbar](https://help.autodesk.com/cloudhelp/2023/ENU/Maya-Basics/files/GUID-6AA14E01-4E9D-4DD4-9ECE-49646C9A917C.htm)
- [Hypershade layout](https://help.autodesk.com/cloudhelp/2023/ENU/Maya-LightingShading/files/GUID-FD108D16-572C-44BA-99C7-52307CDBB3AA.htm); [Hypershade Window menu](https://help.autodesk.com/cloudhelp/ENU/MayaCRE-LightingShading/files/GUID-C479BDAD-79F0-4163-B7ED-F0EC74F5DC87.htm)
- [UV Editor overview (2026)](https://help.autodesk.com/cloudhelp/2026/ENU/Maya-Modeling/files/GUID-73BF7546-3BF2-44F3-9192-15A024CEC173.htm)
- [Script Editor menus and hotkeys](https://help.autodesk.com/cloudhelp/2024/ENU/Maya-Scripting/files/GUID-B66020CC-1BBE-4EA1-B1DE-A288B044DD80.htm); [Script Editor](https://help.autodesk.com/cloudhelp/2024/ENU/Maya-Scripting/files/GUID-7C861047-C7E0-4780-ACB5-752CD22AB02E.htm); [Command line](https://help.autodesk.com/cloudhelp/2017/ENU/Maya/files/GUID-4981A0A5-9418-4274-918C-561E33B0102D.htm)
- [Preferences window](https://help.autodesk.com/cloudhelp/2022/ENU/Maya-Customizing/files/GUID-A62CF59A-3600-4709-A3B7-0F2DB83EC829.htm); [Interface scaling](https://help.autodesk.com/cloudhelp/2019/ENU/Maya-Customizing/files/GUID-03BF2E0E-6FB1-438E-A238-3298994CFADB.htm); [Customize look and feel (Qt)](https://help.autodesk.com/cloudhelp/2016/ENU/Maya/files/GUID-F17409C3-1288-46D1-A111-277615E6A956.htm)

**Release history**
- [What's New in Maya 2016 – new look and feel](https://help.autodesk.com/cloudhelp/2016/ENU/Maya/files/GUID-B4AD4B8A-8208-48E9-AE74-9D7BD263EE3C.htm); [CG Channel on Maya 2016](https://www.cgchannel.com/2015/04/discover-the-new-features-in-maya-2016/)
- [What's New in Maya 2026](https://help.autodesk.com/cloudhelp/2026/ENU/Maya-WhatsNew/files/GUID-BAF59B47-E24F-4F87-9B77-ABE78D3F8268.htm); [What's New in Maya 2027](https://help.autodesk.com/cloudhelp/2027/ENU/Maya-WhatsNew/files/GUID-D24D261B-4A78-47C2-918B-6EA461ADB002.htm); [CG Channel: Maya 2027](https://www.cgchannel.com/?p=174872); [CG Channel: Maya 2027.3](https://www.cgchannel.com/?p=180356); [80.lv on the rebuilt Sequencer](https://80.lv/articles/autodesk-rolls-out-tons-of-updates-for-maya-3ds-max-flow-studio-and-more); [Digital Production: Maya 2027.1 OTIO](https://digitalproduction.com/2026/05/22/maya-2027-1-adds-otio-to-sequencer/)

---

*Compiled December 2026. Hotkeys and defaults reflect the Maya_Default hotkey set and factory preferences; studios often ship their own. Where Autodesk's pages disagree with each other (they sometimes do between versions), the most recent page was preferred and the discrepancy noted in the text.*
