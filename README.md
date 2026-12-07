<div align="center">

# Maya Skin for Blender

**Use Blender the way you use Maya.**

Maya's menus, shelves, Channel Box, Hotbox, marking menus and hotkeys, with Blender still doing the work underneath.

![Blender 5.2+](https://img.shields.io/badge/Blender-5.2%2B-orange?logo=blender&logoColor=white)
![Tested on macOS](https://img.shields.io/badge/tested-macOS-lightgrey)

[**Install**](#-install) · [**Features**](#-what-you-get) · [**Keys**](#-everyday-keys) · [**Good to know**](#-good-to-know) · [**Request a feature**](#-missing-something) · [**Developers**](#-for-developers)

![Blender with Maya Skin: menu bar, shelf, Channel Box, Layer Editor, Time Slider and HUD](docs/images/02_hotbox.png)

</div>

---

## 📦 Install

> **You need [Blender 5.2](https://www.blender.org/download/) or newer.** It takes about 2 minutes.

1. **Download** `maya_skin.zip` from the [latest release](../../releases/latest). Don't unzip it.
2. In Blender, open **Edit ▸ Preferences ▸ Add-ons**.
3. Click the **⌄** menu (top right) ▸ **Install from Disk…** and pick `maya_skin.zip`.
4. Tick **Maya Skin** in the list if it isn't already ticked.
5. **Restart Blender.** It opens in the **Maya Classic** workspace. 🎉

> [!TIP]
> If _Auto-Save Preferences_ is off, choose **☰ ▸ Save Preferences** in the same window so the setup sticks.

<details>
<summary><b>No release yet, or installing from a clone?</b></summary>
<br>

**Build the zip yourself** (macOS or Linux):

```sh
git clone <this-repo-url> maya-skin && cd maya-skin
scripts/build_zip.sh          # creates dist/maya_skin.zip
```

Then install `dist/maya_skin.zip` using steps 2–5 above.

**Developer install** (symlinks the add-on, so code edits take effect when Blender restarts):

```sh
./install.sh                              # macOS / Linux
BLENDER=/path/to/blender ./install.sh     # if Blender isn't in the default place
```

On Windows, use the zip.

</details>

<details>
<summary><b>What changes when you enable it?</b></summary>
<br>

- Blender's keymap switches to **Industry Compatible**, with Maya's hotkeys layered on top.
- A dark Maya-style theme is applied.
- A **Maya Classic** workspace is built, with the shelf, Channel Box and Time Slider.
- Brand-new files start with an empty scene at 24 fps, like Maya.

Your saved `.blend` files are not changed.

</details>

<details>
<summary><b>Uninstall or switch back</b></summary>
<br>

1. **Edit ▸ Preferences ▸ Add-ons**, untick **Maya Skin**. The theme resets to Blender's default.
2. **Preferences ▸ Keymap**, choose the **Blender** preset to get Blender's own keys back.
3. Optional: **⌄ ▸ Remove** on the add-on to delete it.

</details>

---

## ✨ What you get

<table>
<tr>
<td width="50%" valign="top">
<img src="docs/images/hotbox.jpg" alt="Hotbox"><br>
<b>Hotbox</b><br>
Hold Space for every menu under the cursor. Tap Space to switch between one view and four.
</td>
<td width="50%" valign="top">
<img src="docs/images/marking-menu.jpg" alt="Marking menu"><br>
<b>Marking menus</b><br>
Right-click for Maya's component compass over objects, a different menu over empty space, plus Shift/Ctrl variants.
</td>
</tr>
<tr>
<td valign="top">
<img src="docs/images/attribute-editor.jpg" alt="Attribute Editor"><br>
<b>Channel Box &amp; Attribute Editor</b><br>
Keyed and locked channels, middle-drag value slider, INPUTS/SHAPES and Layer Editor. Ctrl+A swaps between them.
</td>
<td valign="top">
<img src="docs/images/modeling-toolkit.jpg" alt="Modeling Toolkit"><br>
<b>Modeling Toolkit</b><br>
Multi-Cut, Insert Edge Loop, Target Weld, Quad Draw, Maya-style Extrude/Bevel/Bridge, and soft selection with falloff colours.
</td>
</tr>
<tr>
<td valign="top">
<img src="docs/images/graph-editor.jpg" alt="Graph Editor"><br>
<b>Animation</b><br>
Graph Editor with Maya menus, stats fields and buffer curves. Plus animation layers, ghosting, motion trails, Time Slider right-click menu and Playblast.
</td>
<td valign="top">
<img src="docs/images/rigging.jpg" alt="Rigging"><br>
<b>Rigging</b><br>
Joint Tool, IK Handle, Bind Skin, Paint Skin Weights, skin weight tools, Component Editor, Set Driven Key, constraints and deformers.
</td>
</tr>
<tr>
<td valign="top">
<img src="docs/images/uv-toolkit.jpg" alt="UV Toolkit"><br>
<b>UV Toolkit</b><br>
In the UV Editor: projections, cut and sew, unfold, layout, texel density.
</td>
<td valign="top">
<img src="docs/images/hypershade.jpg" alt="Hypershade"><br>
<b>Hypershade</b><br>
Maya node names, a material swatch browser, and right-click Assign New Material.
</td>
</tr>
</table>

<details>
<summary><b>Full feature list</b></summary>

#### Interface

- Maya menu bar with menu sets (Modeling F2, Rigging F3, Animation F4, FX F5, Rendering F6), labelled sections and option boxes
- Status Line, Help Line, Python command line, Script Editor (history + input, Ctrl+Enter)
- Shelves with Maya tabs and tinted icons, tooltips, right-click edit, middle-drag reorder, _Add to Shelf_ on any menu item's right-click
- Viewport panel menus (View / Shading / Lighting / Show / Renderer / Panels) and toolbar in every mode
- Heads-Up Display (poly count, object details, fps, frame, focal length), view label and axis tripod
- Outliner (flat, middle-drag parenting), Quick Select Sets, Windows menu with floating editors, Maya workspaces
- Hotkey Editor, Marking Menu Editor, Shelf Editor
- Projects: Set Project, Project Window, Recent Projects; Import / Export, references and Reference Editor
- On macOS, Ctrl shortcuts also work with ⌘

#### Modelling

- Q/W/E/R tools (kept across mode switches), middle-drag anywhere to manipulate, +/- manipulator size
- Maya selection rules (Shift toggle, Ctrl deselect, Ctrl+Shift add), double-click loops, arrow-key pick-walk, edge loop/ring/border/path tools, pre-selection highlight
- Smooth preview 1/2/3, hold X/C/V to snap, B soft select, D pivot editing
- Modeling Toolkit, Multi-Cut, Insert Edge Loop with slide preview, Target Weld, Quad Draw with Make Live, Extrude (Ctrl+E) / Bevel / Bridge with In-View editing
- Maya-style primitives (1-unit cube, smooth normals), Display and Modify menus, materials (Lambert, Blinn, Standard Surface)
- UV Toolkit, sculpt and paint hotkeys (B/M/N drag)

#### Animation and rigging

- Time Slider and Range Slider, right-click menu, Shift-drag range, Playblast, Render View
- Graph Editor and Dope Sheet with Maya menus, tangents, stats fields, buffer curves, Insert Keys tool, breakdowns
- Animation layers, ghosting, motion trails, camera tools and bookmarks, `[` `]` view history
- Joints, IK, Bind Skin, Paint Skin Weights, mirror/copy/prune weights, Component Editor, Set Driven Key, constraints, deformers (lattice, nonlinear, cluster, blend shape, delta mush, wrap)

</details>

---

## 🔑 Everyday keys

| Key | Does |
| --- | --- |
| <kbd>Space</kbd> hold / tap | Hotbox / switch between one view and four |
| <kbd>Q</kbd> <kbd>W</kbd> <kbd>E</kbd> <kbd>R</kbd> | Select, Move, Rotate, Scale |
| <kbd>Right-click</kbd> | Marking menu (add <kbd>Shift</kbd> / <kbd>Ctrl</kbd> for tool and convert menus) |
| <kbd>F8</kbd>, <kbd>F9</kbd>–<kbd>F11</kbd> | Object/component mode, vertex / edge / face |
| <kbd>F</kbd> / <kbd>A</kbd> | Frame selected / frame all |
| <kbd>1</kbd> / <kbd>2</kbd> / <kbd>3</kbd> | Smooth mesh preview off / cage / on |
| <kbd>Alt</kbd> + left / middle / right drag | Tumble / track / dolly |
| <kbd>S</kbd>, <kbd>Shift</kbd>+<kbd>W</kbd>/<kbd>E</kbd>/<kbd>R</kbd> | Set key / key translate / rotate / scale |
| <kbd>Ctrl</kbd>+<kbd>A</kbd> | Attribute Editor ↔ Channel Box |
| <kbd>Ctrl</kbd>+<kbd>D</kbd> / <kbd>Shift</kbd>+<kbd>D</kbd> | Duplicate / duplicate with transform |
| <kbd>Ctrl</kbd>+<kbd>E</kbd> | Extrude |
| Hold <kbd>X</kbd> / <kbd>C</kbd> / <kbd>V</kbd> | Snap to grid / curve / point |

Every hotkey the add-on sets can be viewed and changed in **Windows ▸ Settings/Preferences ▸ Hotkey Editor**.

---

## 💡 Good to know

- **It's still Blender, not Maya.** Features with no Blender equivalent (MEL, tear-off menus, Maya's docking, a few hotkeys) are left out rather than faked.
- **Option boxes** live in an _Option Box ▸_ submenu at the bottom of each menu, since Blender can't put a □ beside each item.
- **The In-View editor** is Blender's _Adjust Last Operation_ panel, bottom-left of the viewport. It opens collapsed: click to expand.
- **Platforms:** tested on macOS with Blender 5.2. Linux and Windows should work but haven't been tested.

---

## 🙋 Missing something?

Is there a Maya feature, hotkey or habit you miss? **[Request a feature](../../issues/new?template=feature_request.yml)**. It's a short form: tell us what it does in Maya and what Maya Skin does now. Screenshots help.

Found a bug? [Open an issue](../../issues/new) and include your Blender version and OS.

---

## 🛠 For developers

| Path | What it is |
| --- | --- |
| `maya_skin/` | The add-on: one module per feature, each with `register()` / `unregister()` |
| `maya_skin/config/` | JSON for menus, shelves, hotkeys, marking menus and the theme |
| `tests/` | Headless tests (`smoke.py` runs every `tests/test_*.py`) |
| `scripts/run_tests.sh` | Run the tests: `scripts/run_tests.sh [module]` |
| `scripts/build_zip.sh` | Build `dist/maya_skin.zip` |
| `docs/SPEC.md` | Module contract and implementation notes |
| `docs/Maya_GUI_Reference.md` | The Maya behaviour this add-on recreates |

**Releasing:** push a tag like `v1.0.0` and `.github/workflows/release.yml` builds `maya_skin.zip` and attaches it to a GitHub release. That's the file the install steps point to.

---

<sub>Maya is a trademark of Autodesk, Inc. This project is not affiliated with or endorsed by Autodesk. It contains no Autodesk code or assets; all icons are Blender's own, recoloured.</sub>
