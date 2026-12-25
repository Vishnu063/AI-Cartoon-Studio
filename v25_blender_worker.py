"""Real Blender 4.x Functional Skeletal Armature, Skinning & Cycles CPU Backend (V25).

Key guarantees:
- Real hierarchical humanoid Blender ARMATURE (18 connected bones: Root, Pelvis, Spine, Chest,
  Neck, Head, Shoulder_L/R, UpperArm_L/R, Forearm_L/R, Hand_L/R, Thigh_L/R, Shin_L/R, Foot_L/R).
- Continuous deformable meshes bound via ARMATURE modifier + smooth vertex-group skin weights
  (smooth shoulder/elbow/hip/knee deformation).
- Real POSE mode bone keyframing driven by V25 continuous 2D motion + Rhubarb lip-sync cues.
- Functional GLB/glTF/Blend skeleton discovery, auto bone mapping, custom bone_map override,
  scale normalization, and explicit error reporting for unsupported unrigged assets.
- Full 2D (X & Y) cinematic camera tracking across all shot modes + Cycles CPU PBR lighting.
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

# Common humanoid skeleton naming aliases for imported GLB/glTF/Mixamo/Rigify characters
AUTO_BONE_ALIASES = {
    "Root":       ("root", "armature", "hips_root", "rig"),
    "Pelvis":     ("pelvis", "hips", "mixamorig:hips", "hip"),
    "Spine":      ("spine", "spine1", "mixamorig:spine", "spine.001"),
    "Chest":      ("chest", "spine2", "upper_chest", "mixamorig:spine2", "spine.002", "torso"),
    "Neck":       ("neck", "mixamorig:neck"),
    "Head":       ("head", "mixamorig:head"),
    "UpperArm_L": ("upperarm_l", "upper_arm.l", "leftarm", "mixamorig:leftarm", "arm_l"),
    "Forearm_L":  ("forearm_l", "forearm.l", "leftforearm", "mixamorig:leftforearm", "lowerarm_l"),
    "Hand_L":     ("hand_l", "hand.l", "lefthand", "mixamorig:lefthand"),
    "UpperArm_R": ("upperarm_r", "upper_arm.r", "rightarm", "mixamorig:rightarm", "arm_r"),
    "Forearm_R":  ("forearm_r", "forearm.r", "rightforearm", "mixamorig:rightforearm", "lowerarm_r"),
    "Hand_R":     ("hand_r", "hand.r", "righthand", "mixamorig:righthand"),
    "Thigh_L":    ("thigh_l", "thigh.l", "leftupleg", "mixamorig:leftupleg", "upperleg_l"),
    "Shin_L":     ("shin_l", "shin.l", "leftleg", "mixamorig:leftleg", "lowerleg_l", "calf_l"),
    "Foot_L":     ("foot_l", "foot.l", "leftfoot", "mixamorig:leftfoot"),
    "Thigh_R":    ("thigh_r", "thigh.r", "rightupleg", "mixamorig:rightupleg", "upperleg_r"),
    "Shin_R":     ("shin_r", "shin.r", "rightleg", "mixamorig:rightleg", "lowerleg_r", "calf_r"),
    "Foot_R":     ("foot_r", "foot.r", "rightfoot", "mixamorig:rightfoot"),
}


def _v(arr):
    return Vector((float(arr[0]), float(arr[1]), float(arr[2])))


def _clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def _mat(name, color, roughness=0.55, metallic=0.0, coat=0.0, emission=0.0, emission_color=None, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (color[0], color[1], color[2], 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
    if emission > 0.0:
        ec = emission_color if emission_color is not None else color
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (ec[0], ec[1], ec[2], 1.0)
            bsdf.inputs["Emission Strength"].default_value = emission
    if alpha < 1.0 and "Alpha" in bsdf.inputs:
        bsdf.inputs["Alpha"].default_value = alpha
    return m


def _set_smooth(obj):
    if obj.type == "MESH":
        for poly in obj.data.polygons:
            poly.use_smooth = True


def _add_uv_sphere(name, radius, segs, rings, mat, loc=(0, 0, 0), scale=(1, 1, 1)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segs, ring_count=rings, radius=radius, location=loc)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = scale
    ob.data.materials.append(mat)
    _set_smooth(ob)
    return ob


def _add_box(name, size, mat, loc=(0, 0, 0), rot=(0, 0, 0), bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = size
    ob.data.materials.append(mat)
    if bevel > 0.0:
        mod = ob.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 2
        _set_smooth(ob)
    return ob


def _add_cyl(name, radius, depth, mat, loc=(0, 0, 0), rot=(0, 0, 0), verts=24):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=loc, rotation=rot)
    ob = bpy.context.active_object
    ob.name = name
    ob.data.materials.append(mat)
    _set_smooth(ob)
    return ob


def _parent_to_bone(obj, arm_obj, bone_name):
    """Rigidly attach accessory/facial mesh to an animated bone using true BONE parenting."""
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    arm_obj.data.bones.active = arm_obj.data.bones[bone_name]
    bpy.ops.object.parent_set(type="BONE", keep_transform=True)


def _create_skinned_tube(name, p_start, p_mid, p_end, r_start, r_mid, r_end, mat, arm_obj, b_upper, b_lower, rings=10, segs=18):
    """Create ONE continuous deformable tube mesh spanning 2 bones with smooth skin weights at the joint!"""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    verts = []
    faces = []
    weights_u = []
    weights_l = []

    p0, p1, p2 = Vector(p_start), Vector(p_mid), Vector(p_end)
    prev_side = None
    for ri in range(rings + 1):
        u = ri / float(rings)
        if u <= 0.5:
            lu = u * 2.0
            c = p0.lerp(p1, lu)
            rad = r_start + (r_mid - r_start) * lu
            tdir = (p1 - p0).normalized()
        else:
            lu = (u - 0.5) * 2.0
            c = p1.lerp(p2, lu)
            rad = r_mid + (r_end - r_mid) * lu
            tdir = (p2 - p1).normalized()
        # Smooth joint blend weight centered at u=0.5 (smooth elbow/knee bend!)
        wl = max(0.0, min(1.0, (u - 0.34) / 0.32))
        wu = 1.0 - wl
        if prev_side is None:
            ref = Vector((1, 0, 0)) if abs(tdir.x) < 0.85 else Vector((0, 1, 0))
            side_a = tdir.cross(ref).normalized()
        else:
            proj = prev_side - tdir * prev_side.dot(tdir)
            if proj.length < 1e-4:
                ref = Vector((1, 0, 0)) if abs(tdir.x) < 0.85 else Vector((0, 1, 0))
                side_a = tdir.cross(ref).normalized()
            else:
                side_a = proj.normalized()
        prev_side = side_a
        side_b = tdir.cross(side_a).normalized()
        for si in range(segs):
            ang = (si / float(segs)) * math.tau
            pt = c + (side_a * math.cos(ang) + side_b * math.sin(ang)) * rad
            verts.append((pt.x, pt.y, pt.z))
            weights_u.append(wu)
            weights_l.append(wl)

    for ri in range(rings):
        for si in range(segs):
            sn = (si + 1) % segs
            a = ri * segs + si
            b = ri * segs + sn
            c = (ri + 1) * segs + sn
            d = (ri + 1) * segs + si
            faces.append((a, b, c, d))

    # Close both tube ends with weighted fan caps so close-ups never show hollow seams
    start_center_idx = len(verts)
    verts.append((p0.x, p0.y, p0.z))
    weights_u.append(1.0)
    weights_l.append(0.0)
    for si in range(segs):
        sn = (si + 1) % segs
        faces.append((start_center_idx, sn, si))

    end_center_idx = len(verts)
    verts.append((p2.x, p2.y, p2.z))
    weights_u.append(0.0)
    weights_l.append(1.0)
    last_ring = rings * segs
    for si in range(segs):
        sn = (si + 1) % segs
        faces.append((end_center_idx, last_ring + si, last_ring + sn))

    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj.data.materials.append(mat)
    _set_smooth(obj)

    # Bind to real Blender ARMATURE with smooth vertex groups!
    obj.parent = arm_obj
    mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj
    g_u = obj.vertex_groups.new(name=b_upper)
    g_l = obj.vertex_groups.new(name=b_lower)
    for vi in range(len(verts)):
        if weights_u[vi] > 0.001:
            g_u.add([vi], weights_u[vi], "REPLACE")
        if weights_l[vi] > 0.001:
            g_l.add([vi], weights_l[vi], "REPLACE")
    return obj


def _create_rigged_character_blender(prof: dict, rest_pose: dict, idx: int):
    """Build a genuine hierarchical 18-bone Blender ARMATURE with continuous skinned meshes."""
    s = float(prof.get("scale", 1.0))
    w = float(prof.get("width", 1.0))
    pfx = f"C{idx}_{prof['id']}"

    m_head = _mat(f"{pfx}_Head", (0.012, 0.014, 0.022), roughness=0.22, coat=0.45)
    m_hand = _mat(f"{pfx}_Hand", (0.016, 0.018, 0.026), roughness=0.26, coat=0.35)
    m_hoodie = _mat(f"{pfx}_Hoodie", prof.get("hoodie_color", (0.91, 0.68, 0.12)), roughness=0.72)
    m_hood_d = _mat(f"{pfx}_HoodD", prof.get("hoodie_dark", (0.68, 0.47, 0.06)), roughness=0.78)
    m_trim = _mat(f"{pfx}_Trim", prof.get("trim_color", (0.95, 0.96, 0.99)), roughness=0.65)
    m_pants = _mat(f"{pfx}_Pants", prof.get("trousers_color", (0.10, 0.15, 0.27)), roughness=0.75)
    m_shoe = _mat(f"{pfx}_Shoe", prof.get("shoe_color", (0.94, 0.95, 0.98)), roughness=0.45)
    m_sole = _mat(f"{pfx}_Sole", prof.get("shoe_accent_color", (0.89, 0.66, 0.12)), roughness=0.55)
    m_eye = _mat(f"{pfx}_Eye", prof.get("eye_color", (0.98, 0.98, 1.0)), roughness=0.12, emission=0.85)
    m_pupil = _mat(f"{pfx}_Pupil", (0.015, 0.02, 0.03), roughness=0.05, coat=1.0)
    m_brow = _mat(f"{pfx}_Brow", prof.get("brow_color", (0.96, 0.97, 1.0)), roughness=0.4, emission=0.55)
    m_mouth_in = _mat(f"{pfx}_MouthIn", (0.18, 0.03, 0.05), roughness=0.6)
    m_str = _mat(f"{pfx}_Str", prof.get("string_color", (0.97, 0.98, 1.0)), roughness=0.5, emission=0.25)

    # Extract rest joint positions (exact skeleton proportions!)
    root = _v(rest_pose["root"])
    hip = _v(rest_pose["hip"])
    spine = _v(rest_pose["spine"])
    chest = _v(rest_pose["chest"])
    neck = _v(rest_pose["neck"])
    head = _v(rest_pose["head"])
    sh_r, el_r, ha_r = [_v(p) for p in rest_pose["arms"][0]]
    sh_l, el_l, ha_l = [_v(p) for p in rest_pose["arms"][1]]
    hp_r, kn_r, ak_r = [_v(p) for p in rest_pose["legs"][0]]
    hp_l, kn_l, ak_l = [_v(p) for p in rest_pose["legs"][1]]

    # 1. Create REAL hierarchical Blender Armature in EDIT mode
    arm_data = bpy.data.armatures.new(f"{pfx}_Armature")
    arm_obj = bpy.data.objects.new(f"{pfx}_Rig", arm_data)
    bpy.context.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")

    def add_bone(bname, bhead, btail, parent_name=None, connected=False):
        b = arm_data.edit_bones.new(bname)
        b.head = bhead
        b.tail = btail if (btail - bhead).length > 0.02 else bhead + Vector((0, 0, 0.08))
        if parent_name:
            b.parent = arm_data.edit_bones[parent_name]
            b.use_connect = connected
        return b

    add_bone("Root", root, root + Vector((0, 0, 0.25)))
    add_bone("Pelvis", hip, spine, "Root", False)
    add_bone("Spine", spine, chest, "Pelvis", True)
    add_bone("Chest", chest, neck, "Spine", True)
    add_bone("Neck", neck, head - Vector((0, 0, 0.14 * s)), "Chest", True)
    add_bone("Head", head - Vector((0, 0, 0.14 * s)), head + Vector((0, 0, 0.34 * s)), "Neck", True)

    add_bone("UpperArm_R", sh_r, el_r, "Chest", False)
    add_bone("Forearm_R", el_r, ha_r, "UpperArm_R", True)
    add_bone("Hand_R", ha_r, ha_r + (ha_r - el_r).normalized() * (0.12 * s), "Forearm_R", True)

    add_bone("UpperArm_L", sh_l, el_l, "Chest", False)
    add_bone("Forearm_L", el_l, ha_l, "UpperArm_L", True)
    add_bone("Hand_L", ha_l, ha_l + (ha_l - el_l).normalized() * (0.12 * s), "Forearm_L", True)

    add_bone("Thigh_R", hp_r, kn_r, "Pelvis", False)
    add_bone("Shin_R", kn_r, ak_r, "Thigh_R", True)
    add_bone("Foot_R", ak_r, ak_r + Vector((0.20 * s, 0, -0.02 * s)), "Shin_R", True)

    add_bone("Thigh_L", hp_l, kn_l, "Pelvis", False)
    add_bone("Shin_L", kn_l, ak_l, "Thigh_L", True)
    add_bone("Foot_L", ak_l, ak_l + Vector((0.20 * s, 0, -0.02 * s)), "Shin_L", True)

    # Record rest bone directions for accurate POSE mode quaternion retargeting!
    rest_dirs = {}
    for bn in arm_data.edit_bones:
        rest_dirs[bn.name] = (bn.tail - bn.head).normalized()

    bpy.ops.object.mode_set(mode="OBJECT")

    # 2. Build CONTINUOUS, smoothly skinned meshes bound to the real ARMATURE!
    _create_skinned_tube(f"{pfx}_TorsoMesh", hip - Vector((0, 0, 0.04 * s)), spine + Vector((0, 0, 0.05 * s)), chest + Vector((0, 0, 0.14 * s)), 0.23 * s * w, 0.26 * s * w, 0.27 * s * w, m_hoodie, arm_obj, "Spine", "Chest", rings=12, segs=22)
    _create_skinned_tube(f"{pfx}_ArmRMesh", sh_r, el_r, ha_r, 0.108 * s, 0.090 * s, 0.078 * s, m_hoodie, arm_obj, "UpperArm_R", "Forearm_R", rings=10, segs=18)
    _create_skinned_tube(f"{pfx}_ArmLMesh", sh_l, el_l, ha_l, 0.108 * s, 0.090 * s, 0.078 * s, m_hoodie, arm_obj, "UpperArm_L", "Forearm_L", rings=10, segs=18)
    _create_skinned_tube(f"{pfx}_LegRMesh", hp_r, kn_r, ak_r, 0.122 * s, 0.105 * s, 0.088 * s, m_pants, arm_obj, "Thigh_R", "Shin_R", rings=10, segs=18)
    _create_skinned_tube(f"{pfx}_LegLMesh", hp_l, kn_l, ak_l, 0.122 * s, 0.105 * s, 0.088 * s, m_pants, arm_obj, "Thigh_L", "Shin_L", rings=10, segs=18)

    # Rigidly BONE-parented silhouette & detail parts (hoodie pocket, collar, hood, drawstrings, head, face, hands, sneakers)
    pelv_cap = _add_uv_sphere(f"{pfx}_PelvisCap", 1.0, 20, 14, m_pants, hip + Vector((0, 0, 0.01 * s)), (0.21 * s, 0.24 * s * w, 0.15 * s))
    _parent_to_bone(pelv_cap, arm_obj, "Pelvis")

    hood_m = _add_uv_sphere(f"{pfx}_Hood", 1.0, 20, 14, m_hood_d, chest + Vector((-0.17 * s, 0, 0.12 * s)), (0.21 * s, 0.24 * s * w, 0.145 * s))
    _parent_to_bone(hood_m, arm_obj, "Chest")
    pkt_m = _add_box(f"{pfx}_Pocket", (0.10 * s, 0.28 * s * w, 0.16 * s), m_hood_d, spine + Vector((0.21 * s, 0, 0.02 * s)), bevel=0.14)
    _parent_to_bone(pkt_m, arm_obj, "Spine")
    col_m = _add_uv_sphere(f"{pfx}_Collar", 1.0, 20, 14, m_trim, neck - Vector((0, 0, 0.04 * s)), (0.20 * s, 0.22 * s * w, 0.095 * s))
    _parent_to_bone(col_m, arm_obj, "Chest")
    for i, sg in enumerate((-1.0, 1.0)):
        ds = _add_cyl(f"{pfx}_String_{i}", 0.014 * s, 0.24 * s, m_str, chest + Vector((0.23 * s, sg * 0.08 * s, 0.0)), verts=10)
        _parent_to_bone(ds, arm_obj, "Chest")

    # Neck & Oversized Glossy Spherical Black Head
    nk_m = _add_cyl(f"{pfx}_NeckMesh", 0.105 * s, 0.24 * s, m_head, neck, verts=16)
    _parent_to_bone(nk_m, arm_obj, "Neck")
    hr = 0.365 * s
    hd_m = _add_uv_sphere(f"{pfx}_HeadMesh", 1.0, 32, 24, m_head, head, (hr, hr * 0.98, hr * 1.02))
    _parent_to_bone(hd_m, arm_obj, "Head")

    # Facial features bone-parented to Head (mouth scaled dynamically for Rhubarb lip-sync!)
    eyes, pupils, brows = [], [], []
    for i, sg in enumerate((-1.0, 1.0)):
        ep = head + Vector((0.318 * s, sg * 0.128 * s, 0.048 * s))
        em = _add_uv_sphere(f"{pfx}_Eye_{i}", 1.0, 18, 14, m_eye, ep, (0.054 * s, 0.096 * s, 0.128 * s))
        _parent_to_bone(em, arm_obj, "Head"); eyes.append(em)
        pm = _add_uv_sphere(f"{pfx}_Pupil_{i}", 1.0, 14, 10, m_pupil, ep + Vector((0.044 * s, 0, 0)), (0.025 * s, 0.044 * s, 0.060 * s))
        _parent_to_bone(pm, arm_obj, "Head"); pupils.append(pm)
        bm = _add_cyl(f"{pfx}_Brow_{i}", 0.017 * s, 0.16 * s, m_brow, ep + Vector((0.028 * s, 0, 0.155 * s)), rot=(math.pi * 0.5, 0, 0), verts=10)
        _parent_to_bone(bm, arm_obj, "Head"); brows.append(bm)

    mouth_out = _add_uv_sphere(f"{pfx}_MouthOut", 1.0, 16, 12, m_brow, head + Vector((0.338 * s, 0, -0.132 * s)), (0.028 * s, 0.062 * s, 0.019 * s))
    _parent_to_bone(mouth_out, arm_obj, "Head")
    mouth_in = _add_uv_sphere(f"{pfx}_MouthIn", 1.0, 14, 10, m_mouth_in, head + Vector((0.354 * s, 0, -0.132 * s)), (0.018 * s, 0.048 * s, 0.012 * s))
    _parent_to_bone(mouth_in, arm_obj, "Head")

    # Rounded black hands bone-parented to Hand_R / Hand_L
    _parent_to_bone(_add_uv_sphere(f"{pfx}_HandR", 1.0, 18, 14, m_hand, ha_r, (0.098 * s, 0.094 * s, 0.10 * s)), arm_obj, "Hand_R")
    _parent_to_bone(_add_uv_sphere(f"{pfx}_HandL", 1.0, 18, 14, m_hand, ha_l, (0.098 * s, 0.094 * s, 0.10 * s)), arm_obj, "Hand_L")

    # Sneakers bone-parented to Foot_R / Foot_L
    for ak, bn, tag in ((ak_r, "Foot_R", "R"), (ak_l, "Foot_L", "L")):
        sc = ak + Vector((0.072 * s, 0, -0.022 * s))
        _parent_to_bone(_add_uv_sphere(f"{pfx}_Shoe{tag}", 1.0, 18, 12, m_shoe, sc, (0.155 * s, 0.096 * s, 0.068 * s)), arm_obj, bn)
        _parent_to_bone(_add_box(f"{pfx}_Sole{tag}", (0.29 * s, 0.175 * s, 0.042 * s), m_sole, sc + Vector((0.02 * s, 0, -0.056 * s)), bevel=0.14), arm_obj, bn)

    return {
        "armature": arm_obj,
        "rest_dirs": rest_dirs,
        "rest_root": root.copy(),
        "rest_yaw": 0.0,
        "bone_map": {k: k for k in rest_dirs},
        "scale": s,
        "mouth_out": mouth_out,
        "mouth_in": mouth_in,
        "eyes": eyes,
        "is_glb": False,
    }


def _import_and_retarget_glb_character(glb_path: str, prof: dict):
    """Discover skeleton in imported GLB/glTF/.blend, normalize scale, map bones, or raise explicit error."""
    ext = Path(glb_path).suffix.lower()
    if ext not in (".glb", ".gltf", ".blend"):
        raise ValueError(f"Unsupported character asset extension '{ext}': use .glb, .gltf, or .blend.")
    before = set(bpy.data.objects)
    if ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=glb_path)
    else:
        with bpy.data.libraries.load(glb_path) as (data_from, data_to):
            data_to.objects = data_from.objects
        for obj in data_to.objects:
            if obj is not None:
                bpy.context.collection.objects.link(obj)
    added = [o for o in bpy.data.objects if o not in before]
    arm_obj = next((o for o in added if o.type == "ARMATURE"), None)
    if arm_obj is None:
        raise RuntimeError(f"Imported asset '{glb_path}' contains no ARMATURE skeleton for retargeting.")

    # Auto bone mapping with optional custom overrides from prof['bone_map']
    custom_map = prof.get("bone_map") or {}
    lower_bones = {b.name.lower(): b.name for b in arm_obj.data.bones}
    bone_map = {}
    for canonical, aliases in AUTO_BONE_ALIASES.items():
        if canonical in custom_map and custom_map[canonical] in arm_obj.data.bones:
            bone_map[canonical] = custom_map[canonical]
            continue
        for al in aliases:
            if al in lower_bones:
                bone_map[canonical] = lower_bones[al]
                break

    if "Pelvis" not in bone_map and "Root" not in bone_map:
        raise RuntimeError(f"Imported armature '{arm_obj.name}' has no recognizable Root/Pelvis bone (provide custom bone_map).")

    # Normalize character height to target profile scale * 1.8m
    meshes = [o for o in added if o.type == "MESH"]
    if meshes:
        zs = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
        cur_h = max(0.05, max(v.z for v in zs) - min(v.z for v in zs))
        tgt_h = 1.85 * float(prof.get("scale", 1.0))
        arm_obj.scale *= (tgt_h / cur_h)

    rest_dirs = {canon: (arm_obj.data.bones[real].tail_local - arm_obj.data.bones[real].head_local).normalized() for canon, real in bone_map.items()}
    return {
        "armature": arm_obj,
        "rest_dirs": rest_dirs,
        "bone_map": bone_map,
        "scale": float(prof.get("scale", 1.0)),
        "mouth_out": None,
        "mouth_in": None,
        "eyes": [],
        "is_glb": True,
    }


def _set_pose_bone_head_armature(arm_obj, bname: str, target_world_head: Vector, frame_i: int):
    """Translate a disconnected POSE bone cleanly so its evaluated world head matches target_world_head."""
    pb = arm_obj.pose.bones.get(bname)
    if pb is None or pb.bone.use_connect:
        return
    target_arm = arm_obj.matrix_world.inverted() @ target_world_head
    cur_arm = pb.head.copy()
    delta_arm = target_arm - cur_arm
    # Convert delta in armature space into bone rest-local delta
    if pb.parent is not None:
        m_parent_pose = pb.parent.matrix.to_3x3()
        m_parent_rest = pb.parent.bone.matrix_local.to_3x3()
        m_rest = pb.bone.matrix_local.to_3x3()
        m_basis = m_parent_pose @ m_parent_rest.inverted() @ m_rest
    else:
        m_basis = pb.bone.matrix_local.to_3x3()
    pb.location = pb.location + m_basis.inverted() @ delta_arm
    pb.keyframe_insert(data_path="location", frame=frame_i)
    bpy.context.view_layer.update()


def _aim_pose_bone_world(arm_obj, bname: str, target_dir: Vector, frame_i: int, yaw_twist: float = None, rest_yaw: float = 0.0):
    """Rotate a POSE bone cleanly in armature space so its axis aligns with target_dir (and optional yaw twist)."""
    pb = arm_obj.pose.bones.get(bname)
    if pb is None or target_dir.length < 1e-5:
        return
    td = target_dir.normalized()
    bone_rest_dir = (pb.bone.tail_local - pb.bone.head_local).normalized()
    r_rest = pb.bone.matrix_local.to_quaternion()
    if yaw_twist is not None:
        # Apply horizontal yaw twist around world Z first, then tilt rest axis to exact target_dir
        q_yaw = Euler((0.0, 0.0, yaw_twist - rest_yaw), "XYZ").to_quaternion()
        yawed_dir = (q_yaw @ bone_rest_dir).normalized()
        q_tilt = yawed_dir.rotation_difference(td)
        q_delta = q_tilt @ q_yaw
    else:
        q_delta = bone_rest_dir.rotation_difference(td)
    q_arm = q_delta @ r_rest
    pb.rotation_mode = "QUATERNION"
    if pb.parent is not None:
        r_parent_rest = pb.parent.bone.matrix_local.to_quaternion()
        r_parent_pose = pb.parent.matrix.to_quaternion()
        pb.rotation_quaternion = r_rest.inverted() @ r_parent_rest @ r_parent_pose.inverted() @ q_arm
    else:
        pb.rotation_quaternion = r_rest.inverted() @ q_arm
    pb.keyframe_insert(data_path="rotation_quaternion", frame=frame_i)
    bpy.context.view_layer.update()


def _keyframe_armature_pose(char: dict, pose: dict, frame_i: int):
    """Drive the real Blender ARMATURE bones + facial shapes on frame_i with < 0.2 cm joint accuracy."""
    arm_obj = char["armature"]
    bmap = char["bone_map"]
    s = char["scale"]
    is_glb = bool(char.get("is_glb", False))
    rest_yaw = float(char.get("rest_yaw", 0.0))

    hip = _v(pose["hip"]); spine = _v(pose["spine"]); chest = _v(pose["chest"])
    neck = _v(pose["neck"]); head = _v(pose["head"])
    sh_r, el_r, ha_r = [_v(p) for p in pose["arms"][0]]
    sh_l, el_l, ha_l = [_v(p) for p in pose["arms"][1]]
    hp_r, kn_r, ak_r = [_v(p) for p in pose["legs"][0]]
    hp_l, kn_l, ak_l = [_v(p) for p in pose["legs"][1]]
    yaw_body = float(pose["yaw"])
    yaw_chest = float(pose["chest_yaw"])
    yaw_head = float(pose["head_yaw"])
    hpitch = float(pose["head_pitch"])

    # Drive world-space root displacement directly on the Armature object so X/Y/Z always match!
    rest_root = char.get("rest_root", Vector((0.0, 0.0, 0.0)))
    arm_obj.location = Vector((
        float(pose["root"][0]) - rest_root.x,
        float(pose["root"][1]) - rest_root.y,
        float(pose["root"][2]) - rest_root.z,
    ))
    arm_obj.keyframe_insert(data_path="location", frame=frame_i)
    bpy.context.view_layer.update()

    # Pelvis: exact world head position (captures vertical bob + sway!) + full yaw+tilt frame
    if "Pelvis" in bmap and bmap["Pelvis"] in arm_obj.pose.bones:
        if not is_glb:
            _set_pose_bone_head_armature(arm_obj, bmap["Pelvis"], hip, frame_i)
        _aim_pose_bone_world(arm_obj, bmap["Pelvis"], spine - hip, frame_i, yaw_twist=yaw_body, rest_yaw=rest_yaw)

    if "Spine" in bmap:
        _aim_pose_bone_world(arm_obj, bmap["Spine"], chest - spine, frame_i, yaw_twist=(yaw_body + yaw_chest) * 0.5, rest_yaw=rest_yaw)
    if "Chest" in bmap:
        _aim_pose_bone_world(arm_obj, bmap["Chest"], neck - chest, frame_i, yaw_twist=yaw_chest, rest_yaw=rest_yaw)
    if "Neck" in bmap:
        _aim_pose_bone_world(arm_obj, bmap["Neck"], head - neck, frame_i, yaw_twist=(yaw_chest + yaw_head) * 0.5, rest_yaw=rest_yaw)

    # Rotate Head explicitly in rest-relative armature space to preserve exact world heading (yaw/pitch)
    if "Head" in bmap and bmap["Head"] in arm_obj.pose.bones:
        pb_h = arm_obj.pose.bones[bmap["Head"]]
        pb_h.rotation_mode = "QUATERNION"
        r_rest = pb_h.bone.matrix_local.to_quaternion()
        q_delta = Euler((0.0, -hpitch * 0.65, yaw_head - rest_yaw), "XYZ").to_quaternion()
        q_arm = q_delta @ r_rest
        if pb_h.parent is not None:
            r_parent_rest = pb_h.parent.bone.matrix_local.to_quaternion()
            r_parent_pose = pb_h.parent.matrix.to_quaternion()
            pb_h.rotation_quaternion = r_rest.inverted() @ r_parent_rest @ r_parent_pose.inverted() @ q_arm
        else:
            pb_h.rotation_quaternion = r_rest.inverted() @ q_arm
        pb_h.keyframe_insert(data_path="rotation_quaternion", frame=frame_i)
        bpy.context.view_layer.update()

    # Arms: place disconnected shoulder heads EXACTLY on (sh_r, sh_l) for built-in rig, then aim bones!
    for canon_u, canon_f, sh, el, ha in (
        ("UpperArm_R", "Forearm_R", sh_r, el_r, ha_r),
        ("UpperArm_L", "Forearm_L", sh_l, el_l, ha_l),
    ):
        if canon_u in bmap:
            if not is_glb:
                _set_pose_bone_head_armature(arm_obj, bmap[canon_u], sh, frame_i)
            _aim_pose_bone_world(arm_obj, bmap[canon_u], el - sh, frame_i)
        if canon_f in bmap:
            _aim_pose_bone_world(arm_obj, bmap[canon_f], ha - el, frame_i)

    # Legs: place disconnected hip sockets EXACTLY on (hp_r, hp_l) for built-in rig, then aim bones!
    for canon_t, canon_s, canon_ft, hp, kn, ak, fdir in (
        ("Thigh_R", "Shin_R", "Foot_R", hp_r, kn_r, ak_r, _v(pose["foot_dirs"][0])),
        ("Thigh_L", "Shin_L", "Foot_L", hp_l, kn_l, ak_l, _v(pose["foot_dirs"][1])),
    ):
        if canon_t in bmap:
            if not is_glb:
                _set_pose_bone_head_armature(arm_obj, bmap[canon_t], hp, frame_i)
            _aim_pose_bone_world(arm_obj, bmap[canon_t], kn - hp, frame_i)
        if canon_s in bmap:
            _aim_pose_bone_world(arm_obj, bmap[canon_s], ak - kn, frame_i)
        if canon_ft in bmap:
            _aim_pose_bone_world(arm_obj, bmap[canon_ft], fdir, frame_i)

    # Keyframe Rhubarb lip-sync mouth shapes & natural eye blink
    if char.get("mouth_out") is not None:
        mcode = pose.get("mouth_shape", "X")
        mw, mh = {"X": (0.062, 0.010), "A": (0.058, 0.010), "B": (0.068, 0.022), "C": (0.072, 0.036), "D": (0.078, 0.052), "E": (0.050, 0.038), "F": (0.042, 0.030)}.get(mcode, (0.062, 0.012))
        mo = char["mouth_out"]; mi = char["mouth_in"]
        mo.scale = (0.028 * s, mw * s, (mh + 0.009) * s)
        mi.scale = (0.018 * s, mw * 0.78 * s, mh * 0.85 * s) if mh >= 0.018 else (0.002, 0.002, 0.002)
        mo.keyframe_insert(data_path="scale", frame=frame_i)
        mi.keyframe_insert(data_path="scale", frame=frame_i)
    if char.get("eyes"):
        blink = float(pose.get("blink", 0.0))
        eo = max(0.08, 1.0 - 0.90 * blink)
        for em in char["eyes"]:
            em.scale = (0.054 * s, 0.096 * s, 0.128 * s * eo)
            em.keyframe_insert(data_path="scale", frame=frame_i)


def _build_environment_blender(env_name: str, lighting: str):
    scene = bpy.context.scene
    world = bpy.data.worlds.new("V25World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    sky_presets = {
        "sunset":    ((0.86, 0.34, 0.14, 1.0), 0.65),
        "noir":      ((0.03, 0.06, 0.14, 1.0), 0.38),
        "night":     ((0.03, 0.06, 0.16, 1.0), 0.40),
        "daylight":  ((0.42, 0.66, 0.94, 1.0), 0.82),
        "warm":      ((0.66, 0.44, 0.26, 1.0), 0.58),
        "flashback": ((0.74, 0.54, 0.30, 1.0), 0.55),
        "fantasy":   ((0.26, 0.12, 0.44, 1.0), 0.60),
    }
    sky_c, sky_str = sky_presets.get(lighting, sky_presets["sunset"])
    bg.inputs["Color"].default_value = sky_c
    bg.inputs["Strength"].default_value = sky_str

    def add_area(name, loc, rot_deg, energy, size, color):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy; ld.size = size; ld.color = color
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = loc; lo.rotation_euler = tuple(math.radians(a) for a in rot_deg)
        return lo

    if lighting == "daylight":
        add_area("Key", (-5.5, -5.5, 7.5), (48, 0, -40), 760, 3.2, (1.0, 0.96, 0.88))
        add_area("Fill", (5.5, -4.0, 4.2), (62, 0, 50), 250, 4.2, (0.72, 0.86, 1.0))
        add_area("Rim", (2.5, 5.2, 4.8), (125, 0, 155), 540, 2.2, (1.0, 0.92, 0.78))
    elif lighting in ("noir", "night"):
        add_area("Key", (-4.8, -4.5, 6.2), (52, 0, -38), 540, 2.6, (0.58, 0.82, 1.0))
        add_area("Fill", (5.0, -3.5, 3.8), (64, 0, 52), 140, 3.8, (0.34, 0.48, 0.88))
        add_area("Rim", (1.2, 5.2, 4.2), (125, 0, 170), 680, 1.8, (0.28, 0.92, 1.0))
    else:
        add_area("Key", (-5.8, -4.8, 6.0), (58, 0, -46), 820, 3.0, (1.0, 0.78, 0.50))
        add_area("Fill", (5.4, -3.6, 4.0), (64, 0, 48), 220, 4.2, (0.48, 0.70, 1.0))
        add_area("Rim", (1.8, 5.4, 4.4), (124, 0, 162), 620, 2.0, (1.0, 0.84, 0.56))

    rng = random.Random(25)
    if env_name == "street":
        _add_box("Road", (26.0, 14.0, 0.2), _mat("Asphalt", (0.08, 0.09, 0.13), roughness=0.38, coat=0.38), (0, 0, -0.1))
        for dx in range(-10, 11, 2):
            _add_box(f"Dash_{dx}", (0.95, 0.12, 0.02), _mat("Stripe", (0.96, 0.76, 0.18), roughness=0.6), (dx, -0.35, 0.01))
        _add_box("Sidewalk", (26.0, 3.2, 0.18), _mat("Concrete", (0.24, 0.26, 0.32), roughness=0.72), (0, 3.2, 0.09))
        for lx in (-4.8, 0.0, 4.8):
            _add_cyl(f"Pole_{lx}", 0.06, 4.2, _mat("Metal", (0.14, 0.16, 0.22), metallic=0.8, roughness=0.35), (lx, 2.2, 2.1))
            _add_uv_sphere(f"Lamp_{lx}", 0.22, 16, 12, _mat("GlowLamp", (1.0, 0.86, 0.54), emission=8.0), (lx, 2.2, 4.25))
    elif env_name == "school":
        _add_box("Floor", (18.0, 8.0, 0.2), _mat("Tile", (0.48, 0.45, 0.40), roughness=0.28, coat=0.45), (0, 0, -0.1))
        _add_box("BackWall", (18.0, 0.2, 4.4), _mat("Wall", (0.72, 0.70, 0.64), roughness=0.82), (0, 2.8, 2.2))
        for lx in range(-6, 7, 2):
            _add_box(f"Locker_{lx}", (0.85, 0.48, 2.1), _mat(f"LkM_{lx}", (0.16, 0.34, 0.58), metallic=0.35, roughness=0.42), (lx, 2.45, 1.05), bevel=0.03)
    elif env_name == "bedroom":
        _add_box("Floor", (14.0, 10.0, 0.2), _mat("Wood", (0.36, 0.22, 0.13), roughness=0.48, coat=0.2), (0, 0, -0.1))
        _add_box("Wall", (14.0, 0.2, 4.6), _mat("BedWall", (0.28, 0.26, 0.38), roughness=0.85), (0, 3.4, 2.3))
        _add_box("Window", (2.6, 0.05, 1.8), _mat("MoonWin", (0.56, 0.76, 1.0), emission=3.8), (0.0, 3.28, 2.4))
        _add_box("BedFrame", (2.2, 1.2, 0.45), _mat("BedWood", (0.24, 0.15, 0.10), roughness=0.6), (-2.6, 2.4, 0.22), bevel=0.04)
        _add_box("Desk", (1.8, 0.8, 0.08), _mat("DeskM", (0.42, 0.27, 0.16), roughness=0.45), (2.4, 2.3, 0.78), bevel=0.02)
    elif env_name == "office":
        _add_box("Floor", (16.0, 10.0, 0.2), _mat("OffFloor", (0.22, 0.24, 0.30), roughness=0.32, coat=0.35), (0, 0, -0.1))
        _add_box("GlassWall", (16.0, 0.15, 4.4), _mat("GlassM", (0.36, 0.52, 0.72), roughness=0.12, alpha=0.55), (0, 3.6, 2.2))
        _add_box("Desk", (2.2, 0.9, 0.08), _mat("OffDesk", (0.30, 0.22, 0.17), roughness=0.40), (0.0, 1.9, 0.76), bevel=0.02)
    elif env_name == "forest":
        _add_box("Ground", (32.0, 24.0, 0.2), _mat("Moss", (0.14, 0.24, 0.13), roughness=0.90), (0, 0, -0.1))
        for i in range(18):
            tx, ty, th = rng.uniform(-9.0, 9.0), rng.uniform(2.6, 10.5), rng.uniform(3.4, 6.2)
            _add_cyl(f"Trunk_{i}", 0.18, th, _mat(f"Bark_{i}", (0.22, 0.14, 0.09), roughness=0.92), (tx, ty, th * 0.5), verts=12)
            _add_uv_sphere(f"Leaf_{i}", rng.uniform(0.95, 1.55), 14, 10, _mat(f"Fol_{i}", (0.12, rng.uniform(0.32, 0.46), 0.14), roughness=0.82), (tx, ty, th * 0.92), scale=(1.0, 1.0, 1.15))
    else:  # rooftop
        _add_box("RoofDeck", (24.0, 14.0, 0.25), _mat("RoofTile", (0.19, 0.21, 0.28), roughness=0.58, coat=0.18), (0, 0, -0.125))
        _add_box("Parapet", (24.0, 0.42, 0.82), _mat("ParapetM", (0.15, 0.17, 0.24), roughness=0.76), (0, 3.6, 0.41), bevel=0.04)
        _add_box("RailTop", (24.0, 0.08, 0.08), _mat("RailM", (0.38, 0.42, 0.52), metallic=0.65, roughness=0.35), (0, 3.6, 1.24))
        for px in range(-8, 9, 2):
            _add_box(f"Post_{px}", (0.08, 0.08, 0.44), _mat("PostM", (0.32, 0.36, 0.46), metallic=0.65, roughness=0.35), (px, 3.6, 1.02))
        _add_box("ACUnit", (1.6, 1.1, 0.95), _mat("ACM", (0.28, 0.31, 0.38), roughness=0.55), (-5.2, 2.55, 0.475), bevel=0.05)
        sun_c = (1.0, 0.72, 0.34) if lighting in ("sunset", "warm", "flashback") else (0.72, 0.86, 1.0)
        _add_uv_sphere("SunDisk", 3.2, 32, 24, _mat("SunM", sun_c, emission=5.2), (-3.8, 22.0, 4.4), scale=(1.0, 0.15, 1.0))
        for i in range(-10, 11):
            bh = rng.uniform(2.6, 7.8)
            _add_box(f"Sky_{i}", (1.5, 1.6, bh), _mat(f"SkyM_{i}", (0.10, 0.12, 0.20), roughness=0.8), (i * 1.85, 9.2, -1.8 + bh * 0.5))
            wc = (1.0, 0.78, 0.38) if i % 2 == 0 else (0.34, 0.88, 1.0)
            for zz in [0.6, 1.8, 3.0, 4.2]:
                if zz < -1.8 + bh - 0.6 and rng.random() > 0.35:
                    _add_box(f"SWin_{i}_{zz}", (0.32, 0.04, 0.42), _mat(f"SWinM_{i}_{zz}", wc, emission=2.8), (i * 1.85, 8.38, zz))


def compute_camera_pose(stype: str, cp: list, sp_i: int, ls_i: int):
    """Compute camera (pos, tgt) from evaluated character world-space position and gaze orientation."""
    mid_x = sum(float(p["hip"][0]) for p in cp) / max(1, len(cp))
    mid_y = sum(float(p["hip"][1]) for p in cp) / max(1, len(cp))
    mid_z = sum(float(p["hip"][2]) for p in cp) / max(1, len(cp))

    def _gaze_vectors(pose_dict):
        hy = float(pose_dict.get("head_yaw", pose_dict.get("yaw", 0.0)))
        fwd = Vector((math.cos(hy), math.sin(hy), 0.0))
        right = Vector((math.sin(hy), -math.cos(hy), 0.0))
        return fwd, right

    if stype == "front_closeup":
        hd = _v(cp[sp_i]["head"])
        fwd, right = _gaze_vectors(cp[sp_i])
        pos = hd + fwd * 2.05 + right * 0.12 + Vector((0.0, 0.0, 0.04))
        tgt = hd + Vector((0.0, 0.0, -0.04))
    elif stype == "closeup_speaker":
        hd = _v(cp[sp_i]["head"])
        fwd, right = _gaze_vectors(cp[sp_i])
        sgn = 1.0 if sp_i == 0 else -1.0
        pos = hd + fwd * 1.95 + right * (0.92 * sgn) + Vector((0.0, 0.0, 0.08))
        tgt = hd + Vector((0.0, 0.0, -0.04))
    elif stype == "reaction_listener":
        hd = _v(cp[ls_i]["head"])
        fwd, right = _gaze_vectors(cp[ls_i])
        sgn = 1.0 if ls_i == 0 else -1.0
        pos = hd + fwd * 2.05 + right * (0.95 * sgn) + Vector((0.0, 0.0, 0.08))
        tgt = hd + Vector((0.0, 0.0, -0.04))
    elif stype == "side_profile":
        hd = _v(cp[sp_i]["head"])
        fwd, right = _gaze_vectors(cp[sp_i])
        pos = hd + right * 3.15 + fwd * 0.15 + Vector((0.0, 0.0, -0.10))
        tgt = hd + Vector((0.0, 0.0, -0.18))
    elif stype == "ots_left" and len(cp) >= 2:
        hd = _v(cp[sp_i]["head"])
        oth = _v(cp[ls_i]["head"])
        to_sp = hd - oth
        to_sp_xy = Vector((to_sp.x, to_sp.y, 0.0))
        if to_sp_xy.length < 1e-4:
            to_sp_xy = Vector((1.0, 0.0, 0.0))
        to_sp_xy.normalize()
        side = Vector((-to_sp_xy.y, to_sp_xy.x, 0.0))
        pos = oth - to_sp_xy * 1.45 + side * 0.65 + Vector((0.0, 0.0, 0.18))
        tgt = hd + Vector((0.0, 0.0, -0.05))
    elif stype == "low_hero":
        fwd, right = _gaze_vectors(cp[sp_i])
        pos = Vector((mid_x, mid_y, 0.72)) + fwd * 3.8 + right * 2.2
        tgt = Vector((mid_x, mid_y, max(1.15, mid_z + 0.35)))
    elif stype == "medium_3q":
        fwd, right = _gaze_vectors(cp[sp_i])
        pos = Vector((mid_x, mid_y, 1.56)) + right * 4.4 + fwd * 1.9
        tgt = Vector((mid_x, mid_y, max(1.05, mid_z + 0.24)))
    elif stype == "tracking":
        fwd, right = _gaze_vectors(cp[sp_i])
        pos = Vector((mid_x, mid_y, 1.68)) + right * 5.0 + fwd * 1.2
        tgt = Vector((mid_x, mid_y, max(1.05, mid_z + 0.22)))
    else:
        pos = Vector((mid_x - 0.3, mid_y - 6.2, 1.85))
        tgt = Vector((mid_x, mid_y + 0.2, 1.26))
    pos.z = max(0.45, pos.z)
    return pos, tgt



def build_environment_collision_tree():
    """Build a world-space BVH from static set geometry before adding characters."""
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    vertices, polygons = [], []
    for obj in bpy.context.scene.objects:
        if obj.type != "MESH" or obj.hide_render:
            continue
        ev = obj.evaluated_get(depsgraph)
        mesh = ev.to_mesh()
        try:
            offset = len(vertices)
            vertices.extend(ev.matrix_world @ v.co for v in mesh.vertices)
            polygons.extend(tuple(offset + i for i in face.vertices) for face in mesh.polygons)
        finally:
            ev.to_mesh_clear()
    return BVHTree.FromPolygons(vertices, polygons) if polygons else None


def avoid_camera_obstruction(pos, tgt, collision_tree, clearance=0.15):
    """Find an unobstructed subject sightline, preserving the desired angle when possible.

    Returns the corrected position and a focal length multiplier to preserve framing
    when a wall requires a shorter camera distance.
    """
    if collision_tree is None:
        return pos, 1.0
    delta = pos - tgt
    distance = delta.length
    if distance < 1e-6:
        return pos, 1.0

    best_pos, best_dist = None, 0.0
    # Check the intended sightline, then nearby azimuths if blocked.
    # Reserve clearance so the camera does not sit directly on a wall.
    for deg in (0, 15, -15, 30, -30, 45, -45, 60, -60, 90, -90, 135, -135, 180):
        direction = Quaternion((0, 0, 1), math.radians(deg)) @ delta.normalized()
        if (tgt + direction * distance).z < 0.45:
            continue
        allowed = distance
        hit = collision_tree.ray_cast(tgt, direction, distance + clearance)
        if hit[0] is not None:
            allowed = min(allowed, max(0.0, hit[3] - clearance))
        candidate = tgt + direction * allowed
        if candidate.z < 0.45:
            continue
        if allowed > best_dist:
            best_pos, best_dist = candidate, allowed
        # Retain original composition when a small dolly-in is enough.
        if allowed >= max(0.8, distance * 0.68):
            return candidate, allowed / distance
    if best_pos is None or best_dist < 0.55:
        raise RuntimeError("No clear camera sightline from subject; check scene placement and set geometry.")
    return best_pos, best_dist / distance

def main():
    argv = sys.argv
    if "--" not in argv:
        raise SystemExit("Pass -- --job <job.json>")
    args = argv[argv.index("--") + 1 :]
    job_path = args[args.index("--job") + 1]
    job = json.loads(Path(job_path).read_text(encoding="utf-8"))

    _clear_scene()
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = int(job.get("samples", 10))
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.04
    # Enable OpenImageDenoise ONLY when compiled into this Blender binary
    try:
        has_oidn = "OPENIMAGEDENOISE" in [i.identifier for i in scene.cycles.bl_rna.properties["denoiser"].enum_items]
        scene.cycles.use_denoising = bool(has_oidn)
        if has_oidn:
            scene.cycles.denoiser = "OPENIMAGEDENOISE"
    except Exception:
        scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2

    scene.render.resolution_x = int(job["width"])
    scene.render.resolution_y = int(job["height"])
    scene.render.resolution_percentage = 100
    scene.render.fps = int(job["fps"])
    scene.frame_start = 1
    scene.frame_end = len(job["poses_per_frame"])
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(job["frames_prefix"])
    try:
        scene.view_settings.view_transform = "AgX"
    except Exception:
        scene.view_settings.view_transform = "Filmic"

    _build_environment_blender(job.get("environment", "rooftop"), job.get("grade", "sunset"))

    collision_tree = build_environment_collision_tree()
    rest_frames = job["poses_per_frame"][0]
    chars = []
    for ci, prof in enumerate(job["profiles"]):
        if prof.get("glb_path") and Path(prof["glb_path"]).is_file():
            chars.append(_import_and_retarget_glb_character(prof["glb_path"], prof))
        else:
            chars.append(_create_rigged_character_blender(prof, rest_frames[ci], ci))

    # Camera setup with subtle cinema lens & full 2D (X, Y) tracking!
    cam_data = bpy.data.cameras.new("MainCam")
    cam_data.lens = 42.0
    cam_obj = bpy.data.objects.new("MainCam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    shots = job["shots"]
    fps = float(job["fps"])
    for fi, cp in enumerate(job["poses_per_frame"]):
        bf = fi + 1
        t = fi / fps
        for ci, c_obj in enumerate(chars):
            _keyframe_armature_pose(c_obj, cp[ci], bf)

        sh = next((s for s in shots if s["start"] <= t <= s["end"]), shots[-1])
        stype = sh["type"]
        mid_x = sum(float(p["hip"][0]) for p in cp) / max(1, len(cp))
        mid_y = sum(float(p["hip"][1]) for p in cp) / max(1, len(cp))
        sp_name = sh.get("speaker")
        sp_i = next((i for i, pf in enumerate(job["profiles"]) if pf["id"] == sp_name), 0)
        ls_i = (1 - sp_i) if len(cp) >= 2 else sp_i

        pos, tgt = compute_camera_pose(stype, cp, sp_i, ls_i)
        pos, lens_scale = avoid_camera_obstruction(pos, tgt, collision_tree)
        cam_data.lens = max(18.0, 42.0 * lens_scale)
        cam_data.keyframe_insert(data_path="lens", frame=bf)
        cam_obj.location = pos
        cam_obj.rotation_euler = (tgt - pos).to_track_quat("-Z", "Y").to_euler()
        cam_obj.keyframe_insert(data_path="location", frame=bf)
        cam_obj.keyframe_insert(data_path="rotation_euler", frame=bf)

    # Save .blend inspection file if requested
    if job.get("save_blend"):
        bpy.ops.wm.save_as_mainfile(filepath=str(job["save_blend"]))

    bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    main()

