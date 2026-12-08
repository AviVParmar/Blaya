<div align="center">

# Maya Skin for Blender

### Use Blender the way you use Maya.

Maya's menus, shelves, Channel Box, Hotbox, marking menus, hotkeys and modelling tools,<br>
running on Blender. A weekend project.

<br>

![Blender 5.2+](https://img.shields.io/badge/Blender-5.2%2B-E87D0D?logo=blender&logoColor=white)
![Version](https://img.shields.io/badge/version-1.0.0-2F80ED)
![Tested on macOS](https://img.shields.io/badge/tested%20on-macOS-555555?logo=apple&logoColor=white)

**[Install](#install)** &nbsp;·&nbsp; **[Features](#features)** &nbsp;·&nbsp; **[Hotkeys](#hotkeys)** &nbsp;·&nbsp; **[Request a feature](#feedback)**

<br>

<img src="docs/images/hotbox.jpg" alt="Blender running Maya Skin with the Hotbox open over an Audi R8 model: Maya menu bar, shelf, Channel Box, Time Slider and Range Slider" width="100%">

</div>

<br>

<a id="install"></a>

## 🚀 Install

> **Needs [Blender 5.2](https://www.blender.org/download/) or newer.** Takes about two minutes.

| Step | |
|:---:|---|
| **1** | Download **`maya_skin.zip`** from the [latest release](../../releases/latest). *Don't unzip it.* |
| **2** | In Blender, open **Edit ▸ Preferences ▸ Add-ons**. |
| **3** | Click **⌄** (top right) ▸ **Install from Disk…** and choose `maya_skin.zip`. |
| **4** | Make sure **Maya Skin** is ticked. |
| **5** | **Restart Blender.** It opens in the **Maya Classic** workspace. 🎉 |

<details>
<summary><b>Installing from a clone instead?</b></summary>
<br>

```sh
git clone <this-repo-url> maya-skin && cd maya-skin
scripts/build_zip.sh        # makes dist/maya_skin.zip, then follow steps 2–5
```

For development, `./install.sh` (macOS / Linux) links the add-on straight from your clone, so code edits load when Blender restarts. Use `BLENDER=/path/to/blender ./install.sh` if Blender isn't in the usual place.
</details>

<details>
<summary><b>What changes when you turn it on, and how to undo it</b></summary>
<br>

**Turning it on**
- switches the keymap to **Industry Compatible** and adds Maya's hotkeys on top;
- applies a dark Maya-style theme;
- builds a **Maya Classic** workspace (shelf, Channel Box, Time Slider);
- starts new files with an empty scene at 24 fps, like Maya. Your saved files aren't touched.

**Switching back**
1. **Preferences ▸ Add-ons**: untick **Maya Skin**. The theme resets automatically.
2. **Preferences ▸ Keymap**: pick the **Blender** preset to get Blender's own keys back.
</details>

<br>

<a id="features"></a>

## ✨ What's inside

<table>
<tr>
<td width="50%" valign="top">
<img src="docs/images/hotbox-crop.jpg" alt="Hotbox"><br>
<h3>Hotbox</h3>
Hold <kbd>Space</kbd> for every menu under your cursor. Tap <kbd>Space</kbd> over a panel to maximise it, and tap again for four views.
</td>
<td width="50%" valign="top">
<img src="docs/images/marking-menu.jpg" alt="Marking menu"><br>
<h3>Marking menus</h3>
Right-click shows Maya's component compass over objects, a different menu over empty space, and <kbd>Shift</kbd>/<kbd>Ctrl</kbd> variants.
</td>
</tr>
<tr>
<td valign="top">
<img src="docs/images/attribute-editor.jpg" alt="Attribute Editor"><br>
<h3>Channel Box &amp; Attribute Editor</h3>
Keyed and locked channels, middle-drag value slider, INPUTS and SHAPES, Layer Editor. <kbd>Ctrl</kbd>+<kbd>A</kbd> swaps between them.
</td>
<td valign="top">
<img src="docs/images/modeling-toolkit.jpg" alt="Modeling Toolkit"><br>
<h3>Modelling</h3>
Modeling Toolkit, Multi-Cut, Insert Edge Loop with hover preview, Target Weld, Quad Draw, <kbd>Shift</kbd>-drag a manipulator to extrude, and soft selection.
</td>
</tr>
<tr>
<td valign="top">
<img src="docs/images/graph-editor.jpg" alt="Graph Editor"><br>
<h3>Animation</h3>
Graph Editor with stats fields and buffer curves, animation layers, ghosting, motion trails, Time Slider menus and Playblast.
</td>
<td valign="top">
<img src="docs/images/rigging.jpg" alt="Rigging"><br>
<h3>Rigging</h3>
Joint Tool, IK Handle, Bind Skin, Paint Skin Weights, skin weight tools, Component Editor, Set Driven Key, constraints and deformers.
</td>
</tr>
<tr>
<td valign="top">
<img src="docs/images/uv-toolkit.jpg" alt="UV Toolkit"><br>
<h3>UV Toolkit</h3>
Projections, cut and sew, unfold, layout and texel density, in the UV Editor.
</td>
<td valign="top">
<img src="docs/images/hypershade.jpg" alt="Hypershade"><br>
<h3>Hypershade</h3>
Maya node names, a material swatch browser, and right-click <i>Assign New Material</i>.
</td>
</tr>
<tr>
<td valign="top">
<img src="docs/images/four-view.jpg" alt="Four view with the car in top, persp, front and side"><br>
<h3>Four view &amp; Quick Layout</h3>
Top, persp, front and side in Maya's order. Tap <kbd>Space</kbd> over a panel to maximise it. Quick Layout buttons sit under the toolbar.
</td>
<td valign="top">
<img src="docs/images/hero.jpg" alt="Maya Classic overview with the car selected"><br>
<h3>Maya Classic workspace</h3>
Menu bar and menu sets, Status Line, shelves, Channel Box and Layer Editor, Heads-Up Display: laid out where Maya puts them.
</td>
</tr>
</table>

<br>

<h3 align="center">The bottom of the window, like Maya</h3>

<img src="docs/images/bottom-bar.jpg" alt="Time Slider with playback controls, Range Slider row, Command Line and Help Line" width="100%">

<p align="center">Time Slider with key ticks and playback controls · Range Slider with a draggable range bar, fps, anim layers and auto key · Python Command Line with a result field · Help Line</p>

<details>
<summary><b>Full feature list</b></summary>
<br>

**Interface**
- Maya menu bar with menu sets: Modeling <kbd>F2</kbd>, Rigging <kbd>F3</kbd>, Animation <kbd>F4</kbd>, FX <kbd>F5</kbd>, Rendering <kbd>F6</kbd>
- Labelled menu sections and option boxes
- Status Line, Help Line, Python command line, Script Editor
- Shelves with tooltips, right-click editing, middle-drag reordering, and *Add to Shelf* from any menu item
- Viewport panel menus and toolbar in every mode, Heads-Up Display, view label and axis tripod
- Maya's bottom rows: Time Slider with playback controls, Range Slider (draggable range bar, fps, anim layer, auto key), Command Line with result field, Help Line
- Quick Layout buttons under the toolbar; tap <kbd>Space</kbd> over a panel to maximise it (four-view always keeps top / persp / front / side)
- Outliner with middle-drag parenting, Quick Select Sets, floating editor windows, Maya workspaces
- Hotkey Editor, Marking Menu Editor and Shelf Editor
- Projects, Import / Export, references and the Reference Editor
- On macOS, Ctrl shortcuts also work with <kbd>⌘</kbd>

**Modelling**
- <kbd>Q</kbd> <kbd>W</kbd> <kbd>E</kbd> <kbd>R</kbd> tools, kept when you switch modes; middle-drag anywhere to move, rotate or scale
- Maya selection rules, double-click loops, arrow-key pick-walking, loop / ring / border / path tools, pre-selection highlight
- Smooth preview <kbd>1</kbd> <kbd>2</kbd> <kbd>3</kbd>, hold <kbd>X</kbd> <kbd>C</kbd> <kbd>V</kbd> to snap, <kbd>B</kbd> soft select, <kbd>D</kbd> pivot editing
- Multi-Cut, Insert Edge Loop (hover preview, relative / equal / multiple), Target Weld, Quad Draw with Make Live
- <kbd>Shift</kbd>-drag a Move / Rotate / Scale manipulator handle to extrude faces or edges
- Extrude (<kbd>Ctrl</kbd>+<kbd>E</kbd>), Bevel and Bridge with In-View editing
- Maya-style primitives and materials (Lambert, Blinn, Standard Surface); sculpt and paint hotkeys

**Animation & rigging**
- Time Slider and Range Slider, right-click menu, Shift-drag range, Playblast, Render View
- Graph Editor and Dope Sheet: Maya menus, tangents, stats fields, buffer curves, Insert Keys tool, breakdowns
- Animation layers, ghosting, motion trails, camera tools, bookmarks, <kbd>[</kbd> <kbd>]</kbd> view history
- Joints, IK, Bind Skin, Paint Skin Weights, mirror / copy / prune weights, Component Editor, Set Driven Key
- Constraints and deformers: lattice, nonlinear, cluster, blend shape, delta mush, wrap
</details>

<br>

<a id="hotkeys"></a>

## ⌨️ Everyday hotkeys

| Key | Action |
|---|---|
| <kbd>Space</kbd> | **Hold:** Hotbox · **Tap:** maximise the panel under the mouse / back to four views |
| <kbd>Q</kbd> <kbd>W</kbd> <kbd>E</kbd> <kbd>R</kbd> | Select · Move · Rotate · Scale |
| Right-click | Marking menu (<kbd>Shift</kbd> = tools, <kbd>Ctrl</kbd> = convert selection) |
| <kbd>F8</kbd> · <kbd>F9</kbd> <kbd>F10</kbd> <kbd>F11</kbd> | Object / component mode · vertex · edge · face |
| <kbd>F</kbd> · <kbd>A</kbd> | Frame selected · frame all |
| <kbd>Alt</kbd> + left / middle / right drag | Tumble · track · dolly |
| <kbd>1</kbd> <kbd>2</kbd> <kbd>3</kbd> | Smooth mesh preview off · cage · on |
| <kbd>S</kbd> · <kbd>Shift</kbd>+<kbd>W</kbd> <kbd>E</kbd> <kbd>R</kbd> | Set key · key translate / rotate / scale |
| <kbd>Ctrl</kbd>+<kbd>A</kbd> | Attribute Editor ↔ Channel Box |
| <kbd>Ctrl</kbd>+<kbd>D</kbd> · <kbd>Shift</kbd>+<kbd>D</kbd> | Duplicate · duplicate with transform |
| <kbd>Ctrl</kbd>+<kbd>E</kbd> · <kbd>Shift</kbd>-drag manipulator | Extrude |
| Middle-drag | Move / rotate / scale along the last-used handle |
| Hold <kbd>X</kbd> · <kbd>C</kbd> · <kbd>V</kbd> | Snap to grid · curve · point |

> 💡 Every hotkey the add-on sets is listed, and can be changed, in **Windows ▸ Settings/Preferences ▸ Hotkey Editor**.

<br>

<a id="feedback"></a>

## 💬 Feature requests and bugs

Missing a Maya feature you use every day? Found something broken? **Let me know.** This is a one-person weekend project, so I can't promise to build everything, but requests help me decide what to work on next.

<div align="center">

[![Request a feature](https://img.shields.io/badge/Request_a_feature-2EA44F?style=for-the-badge&logo=github&logoColor=white)](../../issues/new?template=feature_request.yml)
&nbsp;&nbsp;
[![Report a bug](https://img.shields.io/badge/Report_a_bug-D73A49?style=for-the-badge&logo=github&logoColor=white)](../../issues/new?template=bug_report.yml)

</div>

You can also do this from inside Blender: **Help ▸ Request a Feature…** or **Help ▸ Report a Bug…**. Both open the form in your browser, and the bug form comes pre-filled with your Blender and Maya Skin versions.

<br>

## 📝 Good to know

- **It's still Blender underneath.** Some Maya features have no Blender equivalent, such as MEL, tear-off menus and Maya's docking. Those are left out rather than faked.
- **Option boxes** are an *Option Box ▸* submenu at the bottom of each menu, because Blender can't put a □ beside each menu item.
- **The In-View editor** is Blender's *Adjust Last Operation* panel in the bottom-left of the viewport. It opens collapsed: click it to expand.
- **Tested on macOS** with Blender 5.2. Linux and Windows should work, but haven't been tested yet.

<br>

<details>
<summary><b>🛠 For developers</b></summary>
<br>

```
maya_skin/            the add-on: one module per feature, each with register() / unregister()
maya_skin/config/     JSON for menus, shelves, hotkeys, marking menus, theme and links
tests/                headless tests (smoke.py runs every tests/test_*.py)
scripts/run_tests.sh  run the tests:  scripts/run_tests.sh [module]
scripts/build_zip.sh  build dist/maya_skin.zip
docs/SPEC.md          module contract and implementation notes
docs/Maya_GUI_Reference.md   the Maya behaviour this add-on recreates
```

- **Releases:** push a tag like `v1.0.0`. `.github/workflows/release.yml` builds `maya_skin.zip` and attaches it to a GitHub release, which is the file the install steps point to.
- **In-app feedback links:** set `"repo"` in `maya_skin/config/links.json` to this repository's URL.
</details>

<br>

---

<sub>Maya is a trademark of Autodesk, Inc. This project is not affiliated with or endorsed by Autodesk, and contains no Autodesk code or assets. All icons are Blender's own, recoloured.</sub>
