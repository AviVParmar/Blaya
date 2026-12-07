import bpy
assert hasattr(bpy.types, "MAYASKIN_PT_channelbox") and hasattr(bpy.types, "MAYASKIN_PT_layer_editor")
assert hasattr(bpy.ops.mayaskin, "key_selected") and hasattr(bpy.ops.mayaskin, "layer_from_selection")
bpy.ops.mesh.primitive_cube_add()
ob = bpy.context.active_object
n = len(bpy.data.collections)
bpy.ops.mayaskin.layer_from_selection()
assert len(bpy.data.collections) == n + 1
assert ob.users_collection[0].name.startswith("layer")
bpy.ops.mayaskin.key_selected()
assert ob.animation_data and ob.animation_data.action
wm = bpy.context.window_manager
ob.rotation_mode = "XYZ"
bpy.ops.mayaskin.channel_select(key="location:0")
assert wm.mayaskin_chan_sel == "location:0"
ob.animation_data_clear()
bpy.ops.mayaskin.key_selected()
assert [fc.data_path for fc in __import__("maya_skin.channelbox", fromlist=["x"])._fcurves(ob)] == ["location"]
bpy.ops.mayaskin.channel_lock(mode="LOCK")
assert ob.lock_location[0] and not ob.lock_location[1]
bpy.ops.mayaskin.channel_lock(mode="LOCKHIDE")
assert "location:0" in ob["_mayaskin_hidden"]
bpy.ops.mayaskin.channel_lock(mode="UNLOCK")
assert not ob.lock_location[0]
bpy.ops.mayaskin.channel_lock(mode="SHOWALL")
assert not ob["_mayaskin_hidden"]
bpy.ops.mayaskin.channel_mute(mute=True)
bpy.ops.mayaskin.channel_delete_keys()
bpy.ops.mayaskin.channel_select(key="")
assert not wm.mayaskin_chan_sel
bpy.ops.mayaskin.layer_from_selection(empty=True)

# ---- Channel Box right-click menu ops
from maya_skin import channelbox as _cb
assert hasattr(bpy.types, "MAYASKIN_MT_cb_names") and _cb._button_menu in bpy.types.UI_MT_button_context_menu._dyn_ui_initialize()
ob.animation_data_clear()
sc = bpy.context.scene
sc.frame_set(3)
bpy.ops.mayaskin.channel_select(key="location:1")
ob.location.y = 2.0
bpy.ops.mayaskin.key_selected(breakdown=True)
fc = [c for c in _cb._fcurves(ob) if c.array_index == 1][0]
assert fc.keyframe_points[0].type == "BREAKDOWN" and len(_cb._fcurves(ob)) == 1
bpy.ops.mayaskin.channel_clip(mode="COPY")
sc.frame_set(8)
bpy.ops.mayaskin.channel_clip(mode="PASTE")
assert len(fc.keyframe_points) == 2
bpy.ops.mayaskin.channel_mute(mute=True, all=True)
assert fc.mute
bpy.ops.mayaskin.channel_mute(mute=False, all=True)
bpy.ops.mayaskin.channel_clip(mode="CUT")
assert len(fc.keyframe_points) == 1
bpy.ops.mayaskin.channel_break()
assert not _cb._fcurves(ob)
ob.location = (1, 2, 3)
ob.scale = (2, 2, 2)
bpy.ops.mayaskin.channel_freeze(what="scale")
assert tuple(ob.scale) == (1, 1, 1)
bpy.ops.mayaskin.channel_select(key="")

# ---- Animation layers (Layer Editor > Anim): additive NLA tracks, shared per-scene registry
bpy.ops.mesh.primitive_cube_add()
cube = bpy.context.active_object
sc = bpy.context.scene
cube.location = (0, 0, 0)
cube.keyframe_insert("location", index=0, frame=1)
cube.location.x = 10
cube.keyframe_insert("location", index=0, frame=10)
bpy.ops.object.select_all(action='DESELECT')
cube.select_set(True)
bpy.context.view_layer.objects.active = cube


def _x(f):
    sc.frame_set(f + 1)  # force a re-evaluation (frame_set to the same frame is skipped)
    sc.frame_set(f)
    return cube.location.x


assert abs(_x(10) - 10) < 1e-4
bpy.ops.mayaskin.animlayer(action="CREATE_SEL")
L = sc.mayaskin_animlayers
ad = cube.animation_data
assert len(L) == 1 and sc.mayaskin_animlayer_active == 0 and ad.use_tweak_mode
assert [t.name for t in ad.nla_tracks] == ["BaseAnimation", "AnimLayer1"]
assert abs(_x(10) - 10) < 1e-4  # empty additive layer changes nothing
sc.frame_set(10)  # key (via the Channel Box key operator) into the layer: tweak mode remaps the value so the layer holds the +5 offset
cube.location.x = 15
bpy.ops.mayaskin.key_selected()
assert abs(_x(10) - 15) < 1e-3
bpy.ops.mayaskin.animlayer(action="SELECT", index=-1)  # base: keys of the base action are editable again
assert ad.use_tweak_mode and ad.action.name != L[0].name and abs(_x(10) - 10) < 1e-3  # tweaking Base: layers above are not evaluated (Blender)
ad.use_tweak_mode = False
assert abs(_x(10) - 15) < 1e-3
L[0].weight = 0.5
assert abs(_x(10) - 12.5) < 1e-3
L[0].mute = True
assert abs(_x(10) - 10) < 1e-3
L[0].mute = False
L[0].weight = 1.0
bpy.ops.mayaskin.animlayer(action="CREATE_EMPTY")  # second layer, empty (no members)
assert len(L) == 2 and sc.mayaskin_animlayer_active == 1 and not any(t.name == "AnimLayer2" for t in ad.nla_tracks)
bpy.ops.mayaskin.animlayer(action="ADD_SEL")
assert any(t.name == "AnimLayer2" for t in ad.nla_tracks)
L[1].solo = True  # solo layer 2 (empty): layer 1 and base muted -> additive nothing on top of nothing
assert ad.nla_tracks["AnimLayer1"].mute and ad.nla_tracks["BaseAnimation"].mute and not ad.nla_tracks["AnimLayer2"].mute
L[1].solo = False
assert not ad.nla_tracks["AnimLayer1"].mute and not ad.nla_tracks["BaseAnimation"].mute
L[0].lock = True
assert ad.nla_tracks["AnimLayer1"].lock
L[0].lock = False
bpy.ops.mayaskin.animlayer(action="MERGE")
assert not len(L) and [t.name for t in ad.nla_tracks] == ["BaseAnimation"]
assert abs(_x(10) - 15) < 1e-3 and abs(_x(1) - 5) < 1e-3  # the layer held +5 from its single key
bpy.ops.mayaskin.animlayer(action="CREATE_SEL")
bpy.ops.mayaskin.animlayer(action="DELETE")
assert not len(L) and [t.name for t in ad.nla_tracks] == ["BaseAnimation"]
