"""Maya projects: Set Project, Project Window, Recent Projects, project-aware Open/Save/Render/Playblast paths."""
import json
import os
import bpy
from bpy.app.handlers import persistent
from bpy.props import BoolProperty, EnumProperty, StringProperty

MARKER = "maya_skin_project.json"
# Maya's default workspace folders; rule key -> folder (Project Window rows)
FOLDERS = ("scenes", "sourceimages", "images", "renderData", "movies", "cache", "assets", "data", "scripts", "sound", "clips")
RULES = (("scenes", "Scenes"), ("images", "Images"), ("sourceimages", "Source Images"), ("renderData", "Render Data"),
         ("movies", "Movies"), ("cache", "Cache"), ("assets", "Assets"), ("data", "Data"), ("scripts", "Scripts"),
         ("sound", "Sound"), ("clips", "Clips"))
MAX_RECENT = 10


def config_path():
    """Env MAYASKIN_PROJECT_CONFIG wins (tests); else <user CONFIG>/maya_skin_project.json."""
    p = os.environ.get("MAYASKIN_PROJECT_CONFIG")
    if p:
        return p
    try:
        return os.path.join(bpy.utils.user_resource('CONFIG', create=True), "maya_skin_project.json")
    except Exception:
        return ""


def _load():
    """{'current': str, 'recent': [str]}; missing/corrupt file = empty (never raises)."""
    try:
        with open(config_path()) as f:
            d = json.load(f)
        rec = [p for p in d.get("recent", []) if isinstance(p, str)][:MAX_RECENT]
        cur = d.get("current")
        return {"current": cur if isinstance(cur, str) else "", "recent": rec}
    except Exception:
        return {"current": "", "recent": []}


def _save(d):
    p = config_path()
    if not p:
        return
    try:
        with open(p, "w") as f:
            json.dump(d, f, indent=1)
    except OSError:
        pass


def current():
    """Current project dir ('' = none); read lazily, dropped if the folder vanished."""
    p = _load()["current"]
    return p if p and os.path.isdir(p) else ""


def recent():
    return [p for p in _load()["recent"] if os.path.isdir(p)]


def is_project(path):
    return os.path.isfile(os.path.join(path, MARKER)) or os.path.isfile(os.path.join(path, "workspace.mel"))


def rules(path=None):
    """{key: relative folder} - defaults overlaid with the project's marker file."""
    r = {k: k for k in FOLDERS}
    path = path or current()
    try:
        with open(os.path.join(path, MARKER)) as f:
            r.update({k: v for k, v in json.load(f).get("rules", {}).items() if k in r and isinstance(v, str) and v})
    except Exception:
        pass
    return r


def rule_dir(key):
    """Absolute folder for a rule in the current project, or None without a project."""
    p = current()
    return os.path.join(p, rules(p)[key]) if p else None


def write_rules(path, r):
    with open(os.path.join(path, MARKER), "w") as f:
        json.dump({"rules": r}, f, indent=1)


def create_workspace(path):
    os.makedirs(path, exist_ok=True)
    for k in FOLDERS:
        os.makedirs(os.path.join(path, k), exist_ok=True)
    write_rules(path, {k: k for k in FOLDERS})


def set_project(path):
    path = os.path.abspath(path)
    d = _load()
    d["current"] = path
    d["recent"] = ([path] + [p for p in d["recent"] if p != path])[:MAX_RECENT]
    _save(d)


def apply_render_default(scene):
    """Unset/default render output -> <project>/images/."""
    img = rule_dir("images")
    if img and scene.render.filepath in ("", "/tmp/"):
        scene.render.filepath = img + os.sep


class MAYASKIN_OT_project_set(bpy.types.Operator):
    """Pick the project folder (File > Set Project)"""
    bl_idname = "mayaskin.project_set"
    bl_label = "Set Project"
    directory: StringProperty(subtype='DIR_PATH')
    create_default: BoolProperty(name="Create default workspace", default=True,
                                 description="Create the Maya folders when the chosen folder is not a project yet")

    def invoke(self, context, event):
        self.directory = current() or self.directory
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        path = os.path.abspath(self.directory)
        if not self.directory:
            self.report({'ERROR'}, "No folder chosen")
            return {'CANCELLED'}
        if not is_project(path):
            if not self.create_default:
                self.report({'WARNING'}, "Not a project folder (enable Create default workspace)")
                return {'CANCELLED'}
            create_workspace(path)
        set_project(path)
        apply_render_default(context.scene)
        self.report({'INFO'}, f"Project: {os.path.basename(path)}")
        return {'FINISHED'}


class MAYASKIN_OT_project_window(bpy.types.Operator):
    """Edit the current project's folder rules (File > Project Window)"""
    bl_idname = "mayaskin.project_window"
    bl_label = "Project Window"
    _vals = {}

    def invoke(self, context, event):
        MAYASKIN_OT_project_window._vals = rules() if current() else {}
        return context.window_manager.invoke_props_dialog(self, width=420, confirm_text="Accept")

    def draw(self, context):
        col = self.layout.column()
        p = current()
        col.label(text=f"Current Project: {os.path.basename(p)}" if p else "Current Project: (none)")
        col.label(text=p or "Use New to choose a project folder")
        col.operator("mayaskin.project_set", text="New / Set Project...", icon='FILE_NEW')
        if p:
            col.separator()
            for k, label in RULES:
                col.prop(self, "r_" + k, text=label)

    def execute(self, context):
        p = current()
        if p:
            write_rules(p, {k: getattr(self, "r_" + k).strip() or k for k, _ in RULES})
        return {'FINISHED'}


def _rule_prop(key):
    def get(self):
        return MAYASKIN_OT_project_window._vals.get(key, key)

    def set_(self, v):
        MAYASKIN_OT_project_window._vals[key] = v
    return StringProperty(get=get, set=set_)


MAYASKIN_OT_project_window.__annotations__ = {"r_" + k: _rule_prop(k) for k, _ in RULES}


class MAYASKIN_OT_project_save_as(bpy.types.Operator):
    """Save Scene As, starting in <project>/scenes"""
    bl_idname = "mayaskin.project_save_as"
    bl_label = "Save Scene As"

    def invoke(self, context, event):
        d = rule_dir("scenes")
        if d:
            os.makedirs(d, exist_ok=True)
            name = os.path.basename(bpy.data.filepath) or "untitled.blend"
            return bpy.ops.wm.save_as_mainfile('INVOKE_DEFAULT', filepath=os.path.join(d, name))
        return bpy.ops.wm.save_as_mainfile('INVOKE_DEFAULT')

    def execute(self, context):
        return self.invoke(context, None)


class MAYASKIN_OT_project_open(bpy.types.Operator):
    """Open Scene, starting in <project>/scenes"""
    bl_idname = "mayaskin.project_open"
    bl_label = "Open Scene"

    def invoke(self, context, event):
        d = rule_dir("scenes")
        if d:
            os.makedirs(d, exist_ok=True)
            return bpy.ops.wm.open_mainfile('INVOKE_DEFAULT', filepath=d + os.sep)
        return bpy.ops.wm.open_mainfile('INVOKE_DEFAULT')

    def execute(self, context):
        return self.invoke(context, None)


# ---------------------------------------------------------------- Import / Export / References
# ext -> (bpy.ops module, operator); .blend is handled separately
IMPORTERS = {".fbx": ("wm", "fbx_import"), ".obj": ("wm", "obj_import"), ".abc": ("wm", "alembic_import"),
             ".usd": ("wm", "usd_import"), ".usda": ("wm", "usd_import"), ".usdc": ("wm", "usd_import"),
             ".usdz": ("wm", "usd_import"), ".stl": ("wm", "stl_import"), ".ply": ("wm", "ply_import"),
             ".glb": ("import_scene", "gltf"), ".gltf": ("import_scene", "gltf")}
# ext -> (module, operator, "selected only" property)
EXPORTERS = {".fbx": ("export_scene", "fbx", "use_selection"), ".obj": ("wm", "obj_export", "export_selected_objects"),
             ".abc": ("wm", "alembic_export", "selected"), ".usd": ("wm", "usd_export", "selected_objects_only"),
             ".usdc": ("wm", "usd_export", "selected_objects_only"), ".usda": ("wm", "usd_export", "selected_objects_only"),
             ".stl": ("wm", "stl_export", "export_selected_objects"), ".ply": ("wm", "ply_export", "export_selected_objects"),
             ".glb": ("export_scene", "gltf", "use_selection"), ".gltf": ("export_scene", "gltf", "use_selection")}
_FORMATS = [(".fbx", "FBX (.fbx)", ""), (".obj", "OBJ (.obj)", ""), (".abc", "Alembic (.abc)", ""), (".usd", "USD (.usd)", ""),
            (".glb", "glTF Binary (.glb)", ""), (".gltf", "glTF (.gltf)", ""), (".stl", "STL (.stl)", ""),
            (".ply", "PLY (.ply)", ""), (".blend", "Blender (.blend)", "")]
_IGLOB = ";".join("*" + e for e in sorted(set(IMPORTERS) | {".blend"}))
_EGLOB = ";".join("*" + e for e in sorted(set(EXPORTERS) | {".blend"}))


def _start_dir(*keys):
    """First project folder among the rule keys (created if missing), else ''."""
    for k in keys:
        d = rule_dir(k)
        if d:
            os.makedirs(d, exist_ok=True)
            return d + os.sep
    return ""


def import_file(path):
    """Dispatch by extension. .blend opens Append's own browser inside the file."""
    ext = os.path.splitext(path)[1].lower()
    if ext == ".blend":
        return bpy.ops.wm.append('INVOKE_DEFAULT', filepath=path)
    if ext not in IMPORTERS:
        raise ValueError("Unsupported file type: " + (ext or path))
    mod, name = IMPORTERS[ext]
    return getattr(getattr(bpy.ops, mod), name)(filepath=path)


def export_file(path, selection=False):
    """Dispatch by extension. .blend = a temporary collection written with bpy.data.libraries.write."""
    ext = os.path.splitext(path)[1].lower()
    if ext == ".blend":
        objs = list(bpy.context.selected_objects) if selection else list(bpy.context.scene.objects)
        if not objs:
            raise ValueError("Nothing to export")
        col = bpy.data.collections.new(os.path.splitext(os.path.basename(path))[0])
        for o in objs:
            col.objects.link(o)
        try:
            bpy.data.libraries.write(path, {col}, fake_user=True)
        finally:
            bpy.data.collections.remove(col)
        return {'FINISHED'}
    if ext not in EXPORTERS:
        raise ValueError("Unsupported file type: " + (ext or path))
    mod, name, sel = EXPORTERS[ext]
    return getattr(getattr(bpy.ops, mod), name)(**{"filepath": path, sel: bool(selection)})


class MAYASKIN_OT_import_file(bpy.types.Operator):
    """Import a file (FBX, OBJ, Alembic, USD, STL, PLY, glTF; .blend opens Append), starting in the project's assets folder"""
    bl_idname = "mayaskin.import_file"
    bl_label = "Import"
    filepath: StringProperty(subtype='FILE_PATH')
    filter_glob: StringProperty(default=_IGLOB, options={'HIDDEN'})

    def invoke(self, context, event):
        self.filepath = _start_dir("assets", "scenes") or self.filepath
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        try:
            r = import_file(self.filepath)
        except (ValueError, RuntimeError) as e:
            self.report({'ERROR'}, str(e).strip().splitlines()[-1])
            return {'CANCELLED'}
        return {'FINISHED'} if r & {'FINISHED', 'RUNNING_MODAL'} else {'CANCELLED'}


class _ExportBase:
    filepath: StringProperty(subtype='FILE_PATH')
    filter_glob: StringProperty(default=_EGLOB, options={'HIDDEN'})
    format: EnumProperty(name="Format", items=_FORMATS, default=".fbx",
                         description="Appended when the file name has no known extension")
    selection = False

    def invoke(self, context, event):
        stem = os.path.splitext(os.path.basename(bpy.data.filepath))[0] or "untitled"
        self.filepath = _start_dir("assets", "scenes") + stem + self.format
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        path = self.filepath
        if os.path.splitext(path)[1].lower() not in set(EXPORTERS) | {".blend"}:
            path += self.format
        try:
            export_file(path, self.selection)
        except (ValueError, RuntimeError) as e:
            self.report({'ERROR'}, str(e).strip().splitlines()[-1])
            return {'CANCELLED'}
        self.report({'INFO'}, "Exported " + os.path.basename(path))
        return {'FINISHED'}


class MAYASKIN_OT_export_all(_ExportBase, bpy.types.Operator):
    """Export the whole scene; the format follows the file extension"""
    bl_idname = "mayaskin.export_all"
    bl_label = "Export All"


class MAYASKIN_OT_export_selection(_ExportBase, bpy.types.Operator):
    """Export the selected objects; the format follows the file extension"""
    bl_idname = "mayaskin.export_selection"
    bl_label = "Export Selection"
    selection = True


def instances_of(lib):
    return [o for o in bpy.data.objects if o.instance_collection and o.instance_collection.library == lib]


def create_reference(path, parent=None):
    """Link the .blend's top-level collections and instance each as an empty '<stem>RN'. Returns the empties."""
    stem = os.path.splitext(os.path.basename(path))[0]
    with bpy.data.libraries.load(path, link=True) as (src, dst):
        dst.collections = list(src.collections)
    cols = [c for c in dst.collections if c]
    nested = {ch for c in cols for ch in c.children}
    top = [c for c in cols if c not in nested]
    if not top:
        raise ValueError("%s has no collections to reference" % os.path.basename(path))
    parent = parent or bpy.context.collection
    out = []
    for c in top:
        e = bpy.data.objects.new(stem + "RN", None)
        e.instance_type, e.instance_collection = 'COLLECTION', c
        parent.objects.link(e)
        out.append(e)
    return out


def remove_reference(lib):
    for e in instances_of(lib):
        bpy.data.objects.remove(e)
    bpy.data.libraries.remove(lib)


def import_from_reference(lib):
    """Local copies of the referenced objects at each instance's transform, then drop the reference."""
    from mathutils import Matrix
    made = []
    for e in instances_of(lib):
        col = e.instance_collection
        coll = e.users_collection[0] if e.users_collection else bpy.context.scene.collection
        base = e.matrix_world @ Matrix.Translation(-col.instance_offset)
        copies = {}
        for o in col.all_objects:
            n = o.copy()
            if o.data is not None:
                n.data = o.data.copy()
                for m in getattr(n.data, "materials", []):
                    if m and m.library:
                        m.make_local()
            coll.objects.link(n)
            copies[o] = n
        for o, n in copies.items():
            if o.parent in copies:
                n.parent = copies[o.parent]
            else:
                n.parent = None
                n.matrix_world = base @ o.matrix_world
        made += list(copies.values())
    remove_reference(lib)
    return made


class MAYASKIN_OT_create_reference(bpy.types.Operator):
    """Create Reference: link a .blend's collections and instance them as '<name>RN'"""
    bl_idname = "mayaskin.create_reference"
    bl_label = "Create Reference"
    bl_options = {'REGISTER', 'UNDO'}
    filepath: StringProperty(subtype='FILE_PATH')
    filter_glob: StringProperty(default="*.blend", options={'HIDDEN'})

    def invoke(self, context, event):
        self.filepath = _start_dir("scenes") or self.filepath
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        try:
            n = create_reference(self.filepath)
        except (ValueError, OSError, RuntimeError) as e:
            self.report({'ERROR'}, str(e).strip().splitlines()[-1] if str(e).strip() else "failed")
            return {'CANCELLED'}
        self.report({'INFO'}, "Referenced %d collection(s)" % len(n))
        return {'FINISHED'}


class MAYASKIN_OT_reference_op(bpy.types.Operator):
    """Reference Editor action on one referenced file"""
    bl_idname = "mayaskin.reference_op"
    bl_label = "Reference"
    bl_options = {'REGISTER', 'UNDO'}
    name: StringProperty(options={'HIDDEN'})
    action: EnumProperty(items=[('RELOAD', "Reload", ""), ('REMOVE', "Remove Reference", ""),
                                ('IMPORT', "Import Objects from Reference", ""), ('REPLACE', "Replace Reference", "")],
                         options={'HIDDEN'})
    filepath: StringProperty(subtype='FILE_PATH')
    filter_glob: StringProperty(default="*.blend", options={'HIDDEN'})

    def invoke(self, context, event):
        if self.action == 'REPLACE':
            lib = bpy.data.libraries.get(self.name)
            self.filepath = bpy.path.abspath(lib.filepath) if lib else ""
            context.window_manager.fileselect_add(self)
            return {'RUNNING_MODAL'}
        return self.execute(context)

    def execute(self, context):
        lib = bpy.data.libraries.get(self.name)
        if lib is None:
            self.report({'ERROR'}, "Reference not found")
            return {'CANCELLED'}
        if self.action == 'RELOAD':
            lib.reload()
        elif self.action == 'REMOVE':
            remove_reference(lib)
        elif self.action == 'IMPORT':
            import_from_reference(lib)
        else:
            lib.filepath = self.filepath
            lib.reload()
        return {'FINISHED'}


class MAYASKIN_OT_reference_editor(bpy.types.Operator):
    """Reference Editor: list the referenced (linked) files; reload, replace, import objects or remove"""
    bl_idname = "mayaskin.reference_editor"
    bl_label = "Reference Editor"

    def invoke(self, context, event):
        return context.window_manager.invoke_popup(self, width=460)

    def execute(self, context):
        return {'FINISHED'}

    def draw(self, context):
        col = self.layout.column()
        col.label(text="Reference Editor")
        libs = [l for l in bpy.data.libraries if l.users_id]  # undo of Create Reference leaves a user-less library behind
        if not libs:
            col.label(text="No references in this scene")
        for lib in libs:
            box = col.box()
            n = len(instances_of(lib))
            ok = os.path.isfile(bpy.path.abspath(lib.filepath)) and not lib.is_missing
            box.label(text="%sRN   [%s, %d instance%s]" % (os.path.splitext(os.path.basename(lib.filepath))[0],
                      "Loaded" if ok else "Missing", n, "" if n == 1 else "s"), icon='LINKED')
            box.label(text=lib.filepath)
            row = box.row(align=True)
            for act, text in (('RELOAD', "Reload"), ('REPLACE', "Replace"), ('IMPORT', "Import Objects"),
                              ('REMOVE', "Remove")):
                op = row.operator("mayaskin.reference_op", text=text)
                op.name, op.action = lib.name, act
        col.label(text="Unload: n/a (Blender has no unloaded-reference state)")


class MAYASKIN_MT_recent_projects(bpy.types.Menu):
    bl_label = "Recent Projects"

    def draw(self, context):
        recs = recent()
        for p in recs:
            op = self.layout.operator("mayaskin.project_set", text=os.path.basename(p) or p, translate=False)
            op.directory, op.create_default = p, False
        if not recs:
            self.layout.label(text="No recent projects")


def _file_menu_label(self, context):
    p = current()
    row = self.layout.row()
    row.enabled = False
    row.label(text="Project: " + (os.path.basename(p) if p else "(none)"))
    self.layout.separator()


@persistent
def _load_post(_):
    try:
        apply_render_default(bpy.context.scene)
    except Exception:
        pass


_classes = (MAYASKIN_OT_project_set, MAYASKIN_OT_project_window, MAYASKIN_OT_project_save_as,
            MAYASKIN_OT_project_open, MAYASKIN_MT_recent_projects, MAYASKIN_OT_import_file,
            MAYASKIN_OT_export_all, MAYASKIN_OT_export_selection, MAYASKIN_OT_create_reference,
            MAYASKIN_OT_reference_op, MAYASKIN_OT_reference_editor)


def _file_menu():
    return getattr(bpy.types, "MAYASKIN_MT_common_File", None)


def register():
    for c in _classes:
        bpy.utils.register_class(c)
    m = _file_menu()
    if m:
        m.prepend(_file_menu_label)
    bpy.app.handlers.load_post.append(_load_post)


def unregister():
    if _load_post in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_load_post)
    m = _file_menu()
    if m:
        try:
            m.remove(_file_menu_label)
        except Exception:
            pass
    for c in reversed(_classes):
        bpy.utils.unregister_class(c)
