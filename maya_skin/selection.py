"""Maya component selection: pick-walk with arrow keys, and the Select Loop/Ring/Border/Path tools."""
import bmesh
import bpy
from bpy.props import EnumProperty
from mathutils import Vector

_DIRS = {"LEFT": (-1, 0), "RIGHT": (1, 0), "UP": (0, 1), "DOWN": (0, -1)}


def best_neighbour(origin, points, direction):
    """Index of the 2D point whose delta from origin best aligns with the arrow direction; None if none points that way."""
    d = Vector(_DIRS[direction])
    best, bi = 0.0, None
    for i, p in enumerate(points):
        v = Vector(p) - Vector(origin)
        if v.length < 1e-9:
            continue
        c = v.normalized().dot(d)
        if c > best + 1e-6 or (bi is not None and abs(c - best) <= 1e-6 and v.length < (Vector(points[bi]) - Vector(origin)).length):
            best, bi = c, i
    return bi


def _center(e):
    if isinstance(e, bmesh.types.BMVert):
        return e.co
    return e.calc_center_median() if isinstance(e, bmesh.types.BMFace) else (e.verts[0].co + e.verts[1].co) / 2


def neighbours(e):
    """Elements one step from e: verts via edges, edges via shared verts plus the opposite edge of adjacent quads (ring), faces via shared edges."""
    if isinstance(e, bmesh.types.BMVert):
        return [ed.other_vert(e) for ed in e.link_edges]
    if isinstance(e, bmesh.types.BMEdge):
        out = {x for v in e.verts for x in v.link_edges if x is not e}
        for f in e.link_faces:
            if len(f.verts) == 4:
                out |= {x for x in f.edges if not set(x.verts) & set(e.verts)}
        return list(out)
    return list({f for ed in e.edges for f in ed.link_faces if f is not e})


def walk(e, direction, project):
    """Next element from e for an arrow key; project maps a local 3D point to 2D screen. None when nothing lies that way."""
    cand = neighbours(e)
    i = best_neighbour(project(_center(e)), [project(_center(c)) for c in cand], direction)
    return None if i is None else cand[i]


def _mode(bm):
    s = bm.select_mode
    return "VERT" if 'VERT' in s else "EDGE" if 'EDGE' in s else "FACE"


def _seq(bm):
    return {"VERT": bm.verts, "EDGE": bm.edges, "FACE": bm.faces}[_mode(bm)]


class MAYASKIN_OT_pickwalk_component(bpy.types.Operator):
    """Pick-walk the selected vertex/edge/face to its neighbour in the arrow direction (screen space)"""
    bl_idname = "mayaskin.pickwalk_component"
    bl_label = "Pick Walk Component"
    bl_options = {'REGISTER', 'UNDO'}
    direction: EnumProperty(items=[(k, k.title(), "") for k in _DIRS], default="RIGHT")

    @classmethod
    def poll(cls, context):
        return context.mode == 'EDIT_MESH' and context.region_data is not None

    def execute(self, context):
        from bpy_extras.view3d_utils import location_3d_to_region_2d as l2d
        ob, rv3d, rg = context.edit_object, context.region_data, context.region
        bm = bmesh.from_edit_mesh(ob.data)
        mw = ob.matrix_world

        def project(p):
            return l2d(rg, rv3d, mw @ p) or Vector((0, 0))

        cur = [e for e in _seq(bm) if e.select]
        act = bm.select_history.active
        if act is not None and act in cur:
            cur.remove(act)
            cur.append(act)  # active walks last so it stays active
        if not cur:
            return {'CANCELLED'}
        nxt = [(walk(e, self.direction, project) or e) for e in cur]
        bpy.ops.mesh.select_all(action='DESELECT')
        bm.select_history.clear()
        for e in nxt:
            e.select_set(True)
            bm.select_history.add(e)
        bm.select_flush_mode()
        bmesh.update_edit_mesh(ob.data, loop_triangles=False, destructive=False)
        return {'FINISHED'}


_KINDS = {"LOOP": "Select Edge Loop Tool", "RING": "Select Edge Ring Tool",
          "BORDER": "Select Border Edge Tool", "PATH": "Select Shortest Edge Path Tool"}


class MAYASKIN_OT_select_loop_tool(bpy.types.Operator):
    """Click to select an edge loop / ring / border / shortest path until Q, Esc or RMB"""
    bl_idname = "mayaskin.select_loop_tool"
    bl_label = "Select Loop Tool"
    kind: EnumProperty(items=[(k, v, "") for k, v in _KINDS.items()], default="LOOP")

    @classmethod
    def poll(cls, context):
        return context.mode == 'EDIT_MESH'

    def _click(self, context, event):
        k = self.kind
        if k == "RING":
            bpy.ops.mesh.edgering_select('INVOKE_DEFAULT', extend=event.shift)
        elif k == "PATH":
            bpy.ops.mesh.shortest_path_pick('INVOKE_DEFAULT', use_face_step=False)
        else:
            bpy.ops.mesh.loop_select('INVOKE_DEFAULT', extend=event.shift)
            if k == "BORDER":  # keep only boundary edges (a loop through the interior is not a border)
                bm = bmesh.from_edit_mesh(context.edit_object.data)
                for e in bm.edges:
                    if e.select and len(e.link_faces) > 1:
                        bpy.ops.mesh.select_all(action='DESELECT')
                        self.report({'INFO'}, "Not a border edge")
                        break

    def _end(self, context):
        context.workspace.status_text_set(None)
        return {'FINISHED'}

    def invoke(self, context, event):
        context.window_manager.modal_handler_add(self)
        context.workspace.status_text_set(f"{_KINDS[self.kind]}: click edges; Q / Esc / RMB to finish")
        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        if context.mode != 'EDIT_MESH' or (event.type in {'Q', 'ESC', 'RIGHTMOUSE', 'RET'} and event.value == 'PRESS'):
            r = self._end(context)
            return {'FINISHED', 'PASS_THROUGH'} if event.type == 'Q' else r  # Q also falls through: Maya's Select tool
        if event.type == 'LEFTMOUSE' and not event.alt:
            if event.value == 'PRESS':
                self._click(context, event)
            return {'RUNNING_MODAL'}
        return {'PASS_THROUGH'}


_classes = (MAYASKIN_OT_pickwalk_component, MAYASKIN_OT_select_loop_tool)


def register():
    for c in _classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(_classes):
        bpy.utils.unregister_class(c)
