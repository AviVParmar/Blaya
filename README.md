# Maya Skin for Blender

**Use Blender the way you use Maya.** Maya Skin is a Blender add-on that gives Blender Maya's interface and habits: its menus and menu sets, shelves, Channel Box, Attribute Editor, Hotbox, marking menus, hotkeys and modelling tools. Blender stays the engine underneath.

![Blender with Maya Skin: menu bar, shelf, Channel Box, Layer Editor, Time Slider and HUD](docs/images/02_hotbox.png)

---

## Install (about 2 minutes)

**You need [Blender 5.2](https://www.blender.org/download/) or newer.**

1. **Download** `maya_skin.zip` from the [latest release](../../releases/latest). Don't unzip it.
2. Open Blender, then go to **Edit ▸ Preferences ▸ Add-ons**.
3. Click the **⌄** menu at the top right and choose **Install from Disk…**. Pick `maya_skin.zip`.
4. Tick **Maya Skin** in the list if it isn't already ticked.
5. **Restart Blender.** It opens in the **Maya Classic** workspace.

That's it. If _Auto-Save Preferences_ is off, also choose **Save Preferences** from the **☰** menu in the same window so the setup sticks.

<details>
<summary><b>No release yet, or installing from a clone?</b></summary>

**Build the zip yourself** (macOS or Linux):

```sh
git clone <this-repo-url> maya-skin && cd maya-skin
scripts/build_zip.sh          # creates dist/maya_skin.zip
```

Then install `dist/maya_skin.zip` with steps 2–5 above.

**Developer install** (symlinks the add-on, so code edits take effect when Blender restarts):

```sh
./install.sh                              # macOS / Linux
BLENDER=/path/to/blender ./install.sh     # if Blender isn't in the default place
```

On Windows, use the zip.

</details>

### What changes when you enable it

Enabling Maya Skin:

- switches Blender's keymap to **Industry Compatible**, then layers Maya's hotkeys on top;
- applies a dark Maya-style theme;
- builds a **Maya Classic** workspace with the shelf, Channel Box and Time Slider;
- for brand-new files only, starts with an empty scene at 24 fps, like Maya.

Your saved .blend files aren't changed.

### Uninstall or switch back

1. **Edit ▸ Preferences ▸ Add-ons**, untick **Maya Skin**. The theme resets to Blender's default.
2. **Preferences ▸ Keymap**, choose the **Blender** preset to get Blender's own keys back.
3. Optionally, use **⌄ ▸ Remove** on the add-on to delete it.

---

## What you get

|                                                                                                                                                                                                                        |                                                                                                                                                                                                            |
| ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| ![Hotbox](docs/images/hotbox.jpg) **Hotbox:** hold Space for every menu under the cursor. Tap Space to switch between one view and four.                                                                               | ![Marking menu](docs/images/marking-menu.jpg) **Marking menus:** right-click shows Maya's component compass over objects, a different menu over empty space, and Shift/Ctrl variants.                      |
| ![Attribute Editor](docs/images/attribute-editor.jpg) **Channel Box and Attribute Editor:** keyed and locked channels, middle-drag value slider, INPUTS/SHAPES, Layer Editor. Ctrl+A swaps between them.               | ![Modeling Toolkit](docs/images/modeling-toolkit.jpg) **Modeling Toolkit:** Multi-Cut, Insert Edge Loop, Target Weld, Quad Draw, Maya-style Extrude/Bevel/Bridge, and soft selection with falloff colours. |
| ![Graph Editor](docs/images/graph-editor.jpg) **Animation:** Graph Editor with Maya menus, stats fields and buffer curves. Also animation layers, ghosting, motion trails, Time Slider right-click menu and Playblast. | ![Rigging](docs/images/rigging.jpg) **Rigging:** Joint Tool, IK Handle, Bind Skin, Paint Skin Weights, skin weight tools, Component Editor, Set Driven Key, constraints and deformers.                     |
| ![UV Toolkit](docs/images/uv-toolkit.jpg) **UV Toolkit** in the UV Editor: projections, cut and sew, unfold, layout, texel density.                                                                                    | ![Hypershade](docs/images/hypershade.jpg) **Hypershade:** Maya node names, a material swatch browser, and right-click Assign New Material.                                                                 |

<details>
<summary><b>Full feature list</b></summary>

**Interface**

- Maya menu bar with menu sets (Modeling F2, Rigging F3, Animation F4, FX F5, Rendering F6), labelled sections and option boxes
- Status Line, Help Line, Python command line, Script Editor (history + input, Ctrl+Enter)
- Shelves with Maya tabs and tinted icons, tooltips, right-click edit, middle-drag reorder, _Add to Shelf_ on any menu item's right-click
- Viewport panel menus (View / Shading / Lighting / Show / Renderer / Panels) and toolbar in every mode
- Heads-Up Display (poly count, object details, fps, frame, focal length), view label and axis tripod
- Outliner (flat, middle-drag parenting), Quick Select Sets, Windows menu with floating editors, Maya workspaces
- Hotkey Editor, Marking Menu Editor, Shelf Editor
- Projects: Set Project, Project Window, Recent Projects; Import / Export, references and Reference Editor
- On macOS, Ctrl shortcuts also work with ⌘

**Modelling**

- Q/W/E/R tools (kept across mode switches), middle-drag anywhere to manipulate, +/- manipulator size
- Maya selection rules (Shift toggle, Ctrl deselect, Ctrl+Shift add), double-click loops, arrow-key pick-walk, edge loop/ring/border/path tools, pre-selection highlight
- Smooth preview 1/2/3, hold X/C/V to snap, B soft select, D pivot editing
- Modeling Toolkit, Multi-Cut, Insert Edge Loop with slide preview, Target Weld, Quad Draw with Make Live, Extrude (Ctrl+E) / Bevel / Bridge with In-View editing
- Maya-style primitives (1-unit cube, smooth normals), Display and Modify menus, materials (Lambert, Blinn, Standard Surface)
- UV Toolkit, sculpt and paint hotkeys (B/M/N drag)

**Animation and rigging**

- Time Slider and Range Slider, right-click menu, Shift-drag range, Playblast, Render View
- Graph Editor and Dope Sheet with Maya menus, tangents, stats fields, buffer curves, Insert Keys tool, breakdowns
- Animation layers, ghosting, motion trails, camera tools and bookmarks, `[` `]` view history
- Joints, IK, Bind Skin, Paint Skin Weights, mirror/copy/prune weights, Component Editor, Set Driven Key, constraints, deformers (lattice, nonlinear, cluster, blend shape, delta mush, wrap)
</details>

## Everyday keys

| Key                                  | Does                                                                 |
| ------------------------------------ | -------------------------------------------------------------------- |
| **Space** (hold / tap)               | Hotbox / switch between one view and four                            |
| **Q W E R**                          | Select, Move, Rotate, Scale                                          |
| **Right-click**                      | Marking menu (Shift / Ctrl + right-click for tool and convert menus) |
| **F8, F9–F11**                       | Object/component mode, vertex / edge / face                          |
| **F / A**                            | Frame selected / frame all                                           |
| **1 / 2 / 3**                        | Smooth mesh preview off / cage / on                                  |
| **Alt + left / middle / right drag** | Tumble / track / dolly                                               |
| **S, Shift+W/E/R**                   | Set key / key translate / rotate / scale                             |
| **Ctrl+A**                           | Attribute Editor ↔ Channel Box                                       |
| **Ctrl+D / Shift+D**                 | Duplicate / duplicate with transform                                 |
| **Ctrl+E**                           | Extrude                                                              |
| **Hold X / C / V**                   | Snap to grid / curve / point                                         |

Every Maya hotkey the add-on sets is listed, and can be changed, in **Windows ▸ Settings/Preferences ▸ Hotkey Editor**.

## Good to know

- **Blender, not Maya.** Some Maya features have no Blender equivalent: MEL, tear-off menus, Maya's docking, and a few hotkeys. Those are left out rather than faked.
- **Option boxes** are an _Option Box ▸_ submenu at the bottom of each menu. Blender can't put a □ beside each menu item.
- **The In-View editor** is Blender's _Adjust Last Operation_ panel at the bottom-left of the viewport. It opens collapsed: click it to expand.
- Tested on macOS with Blender 5.2. Linux and Windows should work, but haven't been tested.

## For developers

```
maya_skin/            the add-on: one module per feature, each with register() / unregister()
maya_skin/config/     JSON for menus, shelves, hotkeys, marking menus and the theme
tests/                headless tests (smoke.py runs every tests/test_*.py)
scripts/run_tests.sh  run the tests:  scripts/run_tests.sh [module]
scripts/build_zip.sh  build dist/maya_skin.zip
docs/SPEC.md          module contract and implementation notes
docs/Maya_GUI_Reference.md   the Maya behaviour this add-on recreates
```

Pushing a tag like `v1.0.0` runs `.github/workflows/release.yml`, which builds `maya_skin.zip` and attaches it to a GitHub release. That's the file the install steps above point to.

---

_Maya is a trademark of Autodesk, Inc. This project is not affiliated with or endorsed by Autodesk. It contains no Autodesk code or assets; all icons are Blender's own, recoloured._
