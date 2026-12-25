"""AI Cartoon Studio V28 — Blender 4.x Cycles CPU Worker (Animation Realism & Cinematic Quality).

Major visual upgrades over V27.2 / V26:
- Satin stylized black head (no mirror-ball reflections!) + gentle shaded white eyes/brows.
- Connected organic silhouettes: rings=22/segs=32 smoothstep-weighted tubes with subtle
  cloth fold rings, skinned shoulder blend caps (Chest <-> UpperArm), sculpted hoodie hem,
  curved drawstrings with metal aglets, rounded kangaroo pocket, and multi-piece sneakers.
- Multi-tone procedural PBR materials (color + roughness + micro-bump variation) with a
  material cache so repeated props reuse shaders cleanly on CPU.
- Richer multi-layer environments (rooftop, street, school, bedroom) with grounded contact
  shadows, balanced 3-point lighting, soft rim separation, and AgX color grading.
- Reliable Intel OIDN detection + graceful CPU fallback metadata + frame-level PNG resume.
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path
from typing import Dict

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import v25_blender_worker as v25
import v26_blender_worker as v26
from v27_camera import avoid_character_occlusion, clamp_camera_to_env, damp_camera_state

_MAT_CACHE: Dict[str, bpy.types.Material] = {}


def _mat_pbr(
    name: str,
    color,
    roughness: float = 0.62,
    metallic: float = 0.0,
    coat: float = 0.0,
    coat_roughness: float = 0.35,
    specular_ior: float = 0.45,
    emission: float = 0.0,
    bump_strength: float = 0.08,
    noise_scale: float = 36.0,
    albedo_var: float = 0.0,
    rough_var: float = 0.0,
) -> bpy.types.Material:
    """Create (or reuse from cache) a tactile multi-tone procedural Principled BSDF material."""
    if name in _MAT_CACHE and _MAT_CACHE[name].name in bpy.data.materials:
        return _MAT_CACHE[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    base = (float(color[0]), float(color[1]), float(color[2]), 1.0)
    bsdf.inputs["Base Color"].default_value = base
    bsdf.inputs["Roughness"].default_value = float(roughness)
    bsdf.inputs["Metallic"].default_value = float(metallic)
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = float(specular_ior)
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = float(coat)
        if "Coat Roughness" in bsdf.inputs:
            bsdf.inputs["Coat Roughness"].default_value = float(coat_roughness)
    elif "Clearcoat" in bsdf.inputs:
        bsdf.inputs["Clearcoat"].default_value = float(coat)
        if "Clearcoat Roughness" in bsdf.inputs:
            bsdf.inputs["Clearcoat Roughness"].default_value = float(coat_roughness)
    if emission > 0.0 and "Emission Strength" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = base
        bsdf.inputs["Emission Strength"].default_value = float(emission)

    if bump_strength > 0.0 or albedo_var > 0.0 or rough_var > 0.0:
        tex_coord = nt.nodes.new("ShaderNodeTexCoord")
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = float(noise_scale)
        noise.inputs["Detail"].default_value = 6.0
        noise.inputs["Roughness"].default_value = 0.58
        nt.links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])

        if albedo_var > 0.0:
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.inputs["A"].default_value = (
                max(0.0, base[0] * (1.0 - albedo_var)),
                max(0.0, base[1] * (1.0 - albedo_var)),
                max(0.0, base[2] * (1.0 - albedo_var)),
                1.0,
            )
            mix.inputs["B"].default_value = (
                min(1.0, base[0] * (1.0 + albedo_var * 0.7)),
                min(1.0, base[1] * (1.0 + albedo_var * 0.7)),
                min(1.0, base[2] * (1.0 + albedo_var * 0.7)),
                1.0,
            )
            nt.links.new(noise.outputs["Fac"], mix.inputs["Factor"])
            nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])

        if rough_var > 0.0:
            mr = nt.nodes.new("ShaderNodeMapRange")
            mr.inputs["To Min"].default_value = max(0.05, roughness - rough_var)
            mr.inputs["To Max"].default_value = min(0.98, roughness + rough_var)
            nt.links.new(noise.outputs["Fac"], mr.inputs["Value"])
            nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])

        if bump_strength > 0.0:
            bump = nt.nodes.new("ShaderNodeBump")
            bump.inputs["Strength"].default_value = float(bump_strength)
            bump.inputs["Distance"].default_value = 0.014
            nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
            nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    _MAT_CACHE[name] = m
    return m


def _create_organic_tube_v28(
    name: str,
    p_start,
    p_mid,
    p_end,
    r_start: float,
    r_mid: float,
    r_end: float,
    mat: bpy.types.Material,
    arm_obj: bpy.types.Object,
    b_upper: str,
    b_lower: str,
    rings: int = 22,
    segs: int = 32,
    fold_amp: float = 0.025,
    bulge_u: float = 0.0,
) -> bpy.types.Object:
    """High-res capped parallel-transported tube with smoothstep weights & subtle fabric fold rings."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    verts, faces, w_u, w_l = [], [], [], []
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
        # Subtle organic cloth fold ripples near joint bend & hem (zero cartoon ballooning)
        fold = 1.0 + fold_amp * math.sin(u * math.tau * 3.0) * math.sin(u * math.pi)
        if bulge_u > 0.0:
            fold += bulge_u * math.exp(-((u - 0.5) / 0.18) ** 2)
        rad *= fold

        # Smoothstep skin weight across [0.26, 0.74] for crease-free shoulder/elbow/knee bends
        x = max(0.0, min(1.0, (u - 0.26) / 0.48))
        wl = x * x * (3.0 - 2.0 * x)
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
            w_u.append(wu)
            w_l.append(wl)

    for ri in range(rings):
        for si in range(segs):
            sn = (si + 1) % segs
            a = ri * segs + si
            b = ri * segs + sn
            c = (ri + 1) * segs + sn
            d = (ri + 1) * segs + si
            faces.append((a, b, c, d))

    sc_i = len(verts)
    verts.append((p0.x, p0.y, p0.z)); w_u.append(1.0); w_l.append(0.0)
    for si in range(segs):
        faces.append((sc_i, (si + 1) % segs, si))
    ec_i = len(verts)
    verts.append((p2.x, p2.y, p2.z)); w_u.append(0.0); w_l.append(1.0)
    lr = rings * segs
    for si in range(segs):
        faces.append((ec_i, lr + si, lr + (si + 1) % segs))

    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj.data.materials.append(mat)
    v25._set_smooth(obj)
    obj.parent = arm_obj
    mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj
    gu = obj.vertex_groups.new(name=b_upper)
    gl = obj.vertex_groups.new(name=b_lower)
    for vi in range(len(verts)):
        if w_u[vi] > 0.001:
            gu.add([vi], w_u[vi], "REPLACE")
        if w_l[vi] > 0.001:
            gl.add([vi], w_l[vi], "REPLACE")
    return obj


def _skin_blend_sphere(name: str, center, radii, mat, arm_obj, bone_a: str, bone_b: str, weight_a: float = 0.55):
    """Add a rounded joint-blend sphere weighted between two bones to hide armpit/hip seams."""
    obj = v25._add_uv_sphere(name, 1.0, 20, 14, mat, center, radii)
    obj.parent = arm_obj
    mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj
    ga = obj.vertex_groups.new(name=bone_a)
    gb = obj.vertex_groups.new(name=bone_b)
    all_v = list(range(len(obj.data.vertices)))
    ga.add(all_v, float(weight_a), "REPLACE")
    gb.add(all_v, float(1.0 - weight_a), "REPLACE")
    return obj


def _create_rigged_character_v28(prof: dict, rest_pose: dict, idx: int):
    """Build V28 organic character: satin non-mirror head, shoulder blend caps, curved drawstrings."""
    s = float(prof.get("scale", 1.0))
    w = float(prof.get("width", 1.0))
    pfx = f"C{idx}_{prof['id']}"

    # Key V28 material fix: satin stylized black head (NO harsh mirror-ball light reflections!)
    m_head = _mat_pbr(
        f"{pfx}_Head", (0.018, 0.020, 0.028),
        roughness=0.40, coat=0.14, coat_roughness=0.42, specular_ior=0.32,
        bump_strength=0.0, rough_var=0.04, noise_scale=24.0,
    )
    m_hand = _mat_pbr(
        f"{pfx}_Hand", (0.022, 0.024, 0.034),
        roughness=0.42, coat=0.10, coat_roughness=0.45, specular_ior=0.30, bump_strength=0.0,
    )
    m_hoodie = _mat_pbr(
        f"{pfx}_Hoodie", prof.get("hoodie_color", (0.91, 0.68, 0.12)),
        roughness=0.80, bump_strength=0.11, noise_scale=64.0, albedo_var=0.08, rough_var=0.06,
    )
    m_hood_d = _mat_pbr(
        f"{pfx}_HoodD", prof.get("hoodie_dark", (0.68, 0.47, 0.06)),
        roughness=0.84, bump_strength=0.12, noise_scale=68.0, albedo_var=0.07,
    )
    m_trim = _mat_pbr(
        f"{pfx}_Trim", prof.get("trim_color", (0.95, 0.96, 0.99)),
        roughness=0.72, bump_strength=0.06, noise_scale=56.0,
    )
    m_pants = _mat_pbr(
        f"{pfx}_Pants", prof.get("trousers_color", (0.10, 0.15, 0.27)),
        roughness=0.82, bump_strength=0.10, noise_scale=52.0, albedo_var=0.09, rough_var=0.06,
    )
    m_shoe = _mat_pbr(
        f"{pfx}_Shoe", prof.get("shoe_color", (0.94, 0.95, 0.98)),
        roughness=0.44, coat=0.14, coat_roughness=0.36, bump_strength=0.03,
    )
    m_sole = _mat_pbr(
        f"{pfx}_Sole", prof.get("shoe_accent_color", (0.89, 0.66, 0.12)),
        roughness=0.58, bump_strength=0.06, noise_scale=44.0,
    )
    # Softer shaded eyes/brows so highlights stay natural and never blow out
    m_eye = _mat_pbr(f"{pfx}_Eye", prof.get("eye_color", (0.96, 0.97, 0.99)), roughness=0.18, coat=0.30, coat_roughness=0.18, emission=0.28, bump_strength=0.0)
    m_pupil = _mat_pbr(f"{pfx}_Pupil", (0.015, 0.018, 0.026), roughness=0.10, coat=0.65, coat_roughness=0.10, bump_strength=0.0)
    m_brow = _mat_pbr(f"{pfx}_Brow", prof.get("brow_color", (0.95, 0.96, 0.99)), roughness=0.42, emission=0.18, bump_strength=0.0)
    m_mouth_in = _mat_pbr(f"{pfx}_MouthIn", (0.20, 0.04, 0.06), roughness=0.60, bump_strength=0.0)
    m_str = _mat_pbr(f"{pfx}_Str", prof.get("string_color", (0.95, 0.96, 0.99)), roughness=0.55, emission=0.08, bump_strength=0.04)
    m_aglet = _mat_pbr(f"{pfx}_Aglet", (0.82, 0.85, 0.90), roughness=0.24, metallic=0.85, bump_strength=0.0)

    root = v25._v(rest_pose["root"])
    hip = v25._v(rest_pose["hip"])
    spine = v25._v(rest_pose["spine"])
    chest = v25._v(rest_pose["chest"])
    neck = v25._v(rest_pose["neck"])
    head = v25._v(rest_pose["head"])
    sh_r, el_r, ha_r = [v25._v(p) for p in rest_pose["arms"][0]]
    sh_l, el_l, ha_l = [v25._v(p) for p in rest_pose["arms"][1]]
    hp_r, kn_r, ak_r = [v25._v(p) for p in rest_pose["legs"][0]]
    hp_l, kn_l, ak_l = [v25._v(p) for p in rest_pose["legs"][1]]

    # Identical 18-bone canonical armature for 100% V25/V26/V27/V28 compatibility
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

    rest_dirs = {bn.name: (bn.tail - bn.head).normalized() for bn in arm_data.edit_bones}
    bpy.ops.object.mode_set(mode="OBJECT")

    # Organic high-resolution tubes with cloth fold modulation
    _create_organic_tube_v28(f"{pfx}_TorsoMesh", hip - Vector((0, 0, 0.045 * s)), spine + Vector((0, 0, 0.05 * s)), chest + Vector((0, 0, 0.145 * s)), 0.242 * s * w, 0.268 * s * w, 0.285 * s * w, m_hoodie, arm_obj, "Spine", "Chest", fold_amp=0.022, bulge_u=0.03)
    _create_organic_tube_v28(f"{pfx}_ArmRMesh", sh_r, el_r, ha_r, 0.112 * s, 0.098 * s, 0.084 * s, m_hoodie, arm_obj, "UpperArm_R", "Forearm_R", fold_amp=0.028)
    _create_organic_tube_v28(f"{pfx}_ArmLMesh", sh_l, el_l, ha_l, 0.112 * s, 0.098 * s, 0.084 * s, m_hoodie, arm_obj, "UpperArm_L", "Forearm_L", fold_amp=0.028)
    _create_organic_tube_v28(f"{pfx}_LegRMesh", hp_r, kn_r, ak_r, 0.122 * s, 0.106 * s, 0.090 * s, m_pants, arm_obj, "Thigh_R", "Shin_R", fold_amp=0.020)
    _create_organic_tube_v28(f"{pfx}_LegLMesh", hp_l, kn_l, ak_l, 0.122 * s, 0.106 * s, 0.090 * s, m_pants, arm_obj, "Thigh_L", "Shin_L", fold_amp=0.020)

    # Skinned shoulder & hip blend spheres (eliminates armpit & groin gaps!)
    _skin_blend_sphere(f"{pfx}_ShoulderCapR", sh_r, (0.122 * s, 0.118 * s, 0.120 * s), m_hoodie, arm_obj, "Chest", "UpperArm_R", 0.50)
    _skin_blend_sphere(f"{pfx}_ShoulderCapL", sh_l, (0.122 * s, 0.118 * s, 0.120 * s), m_hoodie, arm_obj, "Chest", "UpperArm_L", 0.50)
    _skin_blend_sphere(f"{pfx}_HipCapR", hp_r, (0.126 * s, 0.122 * s, 0.124 * s), m_pants, arm_obj, "Pelvis", "Thigh_R", 0.52)
    _skin_blend_sphere(f"{pfx}_HipCapL", hp_l, (0.126 * s, 0.122 * s, 0.124 * s), m_pants, arm_obj, "Pelvis", "Thigh_L", 0.52)

    # Sculpted hoodie details: rounded hem rib, curved kangaroo pocket, soft hood & collar
    pelv_cap = v25._add_uv_sphere(f"{pfx}_PelvisCap", 1.0, 24, 16, m_pants, hip + Vector((0, 0, 0.01 * s)), (0.222 * s, 0.248 * s * w, 0.158 * s))
    v25._parent_to_bone(pelv_cap, arm_obj, "Pelvis")
    hem_rib = v25._add_uv_sphere(f"{pfx}_HemRib", 1.0, 26, 14, m_hood_d, hip + Vector((0, 0, 0.032 * s)), (0.244 * s * w, 0.258 * s * w, 0.056 * s))
    v25._parent_to_bone(hem_rib, arm_obj, "Spine")
    hood_m = v25._add_uv_sphere(f"{pfx}_Hood", 1.0, 26, 18, m_hood_d, chest + Vector((-0.175 * s, 0, 0.128 * s)), (0.218 * s, 0.248 * s * w, 0.152 * s))
    v25._parent_to_bone(hood_m, arm_obj, "Chest")
    pkt_m = v25._add_uv_sphere(f"{pfx}_Pocket", 1.0, 22, 14, m_hood_d, spine + Vector((0.212 * s, 0, 0.025 * s)), (0.068 * s, 0.165 * s * w, 0.095 * s))
    v25._parent_to_bone(pkt_m, arm_obj, "Spine")
    col_m = v25._add_uv_sphere(f"{pfx}_Collar", 1.0, 26, 16, m_trim, neck - Vector((0, 0, 0.042 * s)), (0.210 * s, 0.230 * s * w, 0.098 * s))
    v25._parent_to_bone(col_m, arm_obj, "Chest")

    # Slightly angled natural drawstrings + metal aglets
    for i, sg in enumerate((-1.0, 1.0)):
        ds_top = chest + Vector((0.236 * s, sg * 0.078 * s, -0.008 * s))
        ds = v25._add_cyl(f"{pfx}_String_{i}", 0.013 * s, 0.235 * s, m_str, ds_top, rot=(0.06 * sg, 0.05, 0.0), verts=14)
        v25._parent_to_bone(ds, arm_obj, "Chest")
        ag = v25._add_cyl(f"{pfx}_Aglet_{i}", 0.015 * s, 0.032 * s, m_aglet, ds_top - Vector((0.006 * s, sg * 0.008 * s, 0.120 * s)), rot=(0.06 * sg, 0.05, 0.0), verts=12)
        v25._parent_to_bone(ag, arm_obj, "Chest")

    # Cuffs & sculpted hands
    for ha, bn, tag in ((ha_r, "Hand_R", "R"), (ha_l, "Hand_L", "L")):
        cuff = v25._add_uv_sphere(f"{pfx}_Cuff{tag}", 1.0, 18, 12, m_hood_d, ha, (0.094 * s, 0.094 * s, 0.088 * s))
        v25._parent_to_bone(cuff, arm_obj, bn)
        v25._parent_to_bone(v25._add_uv_sphere(f"{pfx}_Hand{tag}", 1.0, 24, 16, m_hand, ha, (0.100 * s, 0.094 * s, 0.102 * s)), arm_obj, bn)

    # Neck & oversized satin black head (high-res sphere, zero faceting!)
    nk_m = v25._add_cyl(f"{pfx}_NeckMesh", 0.112 * s, 0.24 * s, m_head, neck, verts=24)
    v25._parent_to_bone(nk_m, arm_obj, "Neck")
    hr = 0.365 * s
    hd_m = v25._add_uv_sphere(f"{pfx}_HeadMesh", 1.0, 48, 32, m_head, head, (hr, hr * 0.98, hr * 1.02))
    v25._parent_to_bone(hd_m, arm_obj, "Head")

    # Expressive face
    eyes = []
    for i, sg in enumerate((-1.0, 1.0)):
        ep = head + Vector((0.318 * s, sg * 0.128 * s, 0.048 * s))
        em = v25._add_uv_sphere(f"{pfx}_Eye_{i}", 1.0, 24, 16, m_eye, ep, (0.054 * s, 0.096 * s, 0.128 * s))
        v25._parent_to_bone(em, arm_obj, "Head"); eyes.append(em)
        pm = v25._add_uv_sphere(f"{pfx}_Pupil_{i}", 1.0, 18, 12, m_pupil, ep + Vector((0.044 * s, 0, 0)), (0.025 * s, 0.044 * s, 0.060 * s))
        v25._parent_to_bone(pm, arm_obj, "Head")
        bm = v25._add_cyl(f"{pfx}_Brow_{i}", 0.017 * s, 0.16 * s, m_brow, ep + Vector((0.028 * s, 0, 0.155 * s)), rot=(math.pi * 0.5, 0, 0), verts=14)
        v25._parent_to_bone(bm, arm_obj, "Head")

    mouth_out = v25._add_uv_sphere(f"{pfx}_MouthOut", 1.0, 22, 14, m_brow, head + Vector((0.338 * s, 0, -0.132 * s)), (0.028 * s, 0.062 * s, 0.019 * s))
    v25._parent_to_bone(mouth_out, arm_obj, "Head")
    mouth_in = v25._add_uv_sphere(f"{pfx}_MouthIn", 1.0, 16, 12, m_mouth_in, head + Vector((0.354 * s, 0, -0.132 * s)), (0.018 * s, 0.048 * s, 0.012 * s))
    v25._parent_to_bone(mouth_in, arm_obj, "Head")

    # Multi-piece sculpted sneakers (heel collar + upper + toe cap + sole)
    for ak, bn, tag in ((ak_r, "Foot_R", "R"), (ak_l, "Foot_L", "L")):
        sc = ak + Vector((0.072 * s, 0, -0.022 * s))
        v25._parent_to_bone(v25._add_uv_sphere(f"{pfx}_AnkleCol{tag}", 1.0, 18, 12, m_trim, ak + Vector((0.0, 0, 0.018 * s)), (0.095 * s, 0.092 * s, 0.042 * s)), arm_obj, bn)
        v25._parent_to_bone(v25._add_uv_sphere(f"{pfx}_Shoe{tag}", 1.0, 24, 14, m_shoe, sc, (0.165 * s, 0.098 * s, 0.070 * s)), arm_obj, bn)
        v25._parent_to_bone(v25._add_uv_sphere(f"{pfx}_Toe{tag}", 1.0, 18, 12, m_shoe, sc + Vector((0.108 * s, 0, -0.010 * s)), (0.074 * s, 0.088 * s, 0.048 * s)), arm_obj, bn)
        v25._parent_to_bone(v25._add_box(f"{pfx}_Sole{tag}", (0.312 * s, 0.184 * s, 0.044 * s), m_sole, sc + Vector((0.022 * s, 0, -0.056 * s)), bevel=0.22), arm_obj, bn)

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


def _build_environment_v28(env_name: str, lighting: str):
    """Build detailed, multi-tone V28 environments with soft balanced 3-point lighting."""
    world = bpy.data.worlds.new("V28World")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")

    # Balanced exposure & color grading moods (characters stay crisp, blacks never crush)
    moods = {
        "sunset":   ((0.40, 0.24, 0.18, 1.0), 0.80, (1.0, 0.74, 0.44), 3.4, (0.50, 0.68, 0.96), 115.0, (1.0, 0.84, 0.62), 165.0),
        "daylight": ((0.48, 0.65, 0.88, 1.0), 0.92, (1.0, 0.96, 0.90), 3.8, (0.70, 0.84, 1.0), 125.0, (0.95, 0.98, 1.0), 130.0),
        "warm":     ((0.42, 0.34, 0.25, 1.0), 0.82, (1.0, 0.88, 0.68), 3.2, (0.62, 0.74, 0.95), 105.0, (1.0, 0.90, 0.74), 145.0),
        "noir":     ((0.08, 0.11, 0.18, 1.0), 0.56, (0.76, 0.86, 1.0), 3.0, (0.34, 0.48, 0.76), 85.0, (0.86, 0.93, 1.0), 190.0),
    }
    bg_c, bg_s, k_c, k_e, f_c, f_e, r_c, r_e = moods.get(lighting, moods["sunset"])
    bg.inputs["Color"].default_value = bg_c
    bg.inputs["Strength"].default_value = bg_s

    # Soft large area fill/rim so glossy surfaces show gentle gradients instead of harsh rectangles
    bpy.ops.object.light_add(type="SUN", location=(5.5, -5.5, 8.2))
    sun = bpy.context.active_object
    sun.data.color = k_c; sun.data.energy = k_e; sun.data.angle = math.radians(7.0)
    sun.rotation_euler = (math.radians(48), 0.0, math.radians(38))

    bpy.ops.object.light_add(type="AREA", location=(-5.2, -3.8, 4.4))
    fill = bpy.context.active_object
    fill.data.color = f_c; fill.data.energy = f_e; fill.data.size = 6.5
    fill.rotation_euler = (math.radians(58), 0.0, math.radians(-42))

    bpy.ops.object.light_add(type="AREA", location=(0.6, 5.2, 3.8))
    rim = bpy.context.active_object
    rim.data.color = r_c; rim.data.energy = r_e; rim.data.size = 5.0
    rim.rotation_euler = (math.radians(-62), 0.0, math.radians(176))

    if env_name == "street":
        m_asphalt = _mat_pbr("Asphalt", (0.14, 0.16, 0.20), roughness=0.68, bump_strength=0.14, noise_scale=38.0, albedo_var=0.14, rough_var=0.10)
        m_curb = _mat_pbr("Curb", (0.48, 0.50, 0.54), roughness=0.82, bump_strength=0.10, noise_scale=28.0, albedo_var=0.10)
        m_stripe = _mat_pbr("RoadStripe", (0.94, 0.80, 0.26), roughness=0.56, bump_strength=0.04, albedo_var=0.06)
        m_trunk = _mat_pbr("Trunk", (0.28, 0.19, 0.12), roughness=0.88, bump_strength=0.16, noise_scale=24.0)
        m_leaf = _mat_pbr("Foliage", (0.18, 0.42, 0.20), roughness=0.78, bump_strength=0.12, noise_scale=30.0, albedo_var=0.18)
        m_pole = _mat_pbr("LampPole", (0.18, 0.20, 0.24), metallic=0.82, roughness=0.38, bump_strength=0.0)
        m_globe = _mat_pbr("LampGlow", (1.0, 0.90, 0.66), emission=4.6, bump_strength=0.0)

        v25._add_box("Road", (28.0, 14.0, 0.2), m_asphalt, (0, 0, -0.10))
        v25._add_box("Sidewalk", (28.0, 5.2, 0.18), m_curb, (0, 4.8, 0.09))
        for i in range(-5, 6):
            v25._add_box(f"Dash_{i}", (0.95, 0.12, 0.014), m_stripe, (i * 2.2, 0.0, 0.008))
        for ci in range(-3, 4):
            v25._add_box(f"Cross_{ci}", (0.36, 3.2, 0.012), _mat_pbr("CrossWhite", (0.86, 0.87, 0.88), roughness=0.70, albedo_var=0.06), (ci * 0.72 + 4.8, 0.0, 0.006))
        for tx in (-6.2, -1.8, 2.6, 7.2):
            v25._add_box(f"Planter_{tx}", (0.95, 0.95, 0.36), m_curb, (tx, 3.1, 0.28), bevel=0.05)
            v25._add_cyl(f"Trunk_{tx}", 0.09, 1.35, m_trunk, (tx, 3.1, 1.12), verts=12)
            v25._add_uv_sphere(f"Crown_{tx}", 0.68, 16, 12, m_leaf, (tx, 3.1, 2.15))
        for lx in (-4.8, 4.8):
            v25._add_cyl(f"LampP_{lx}", 0.055, 4.8, m_pole, (lx, 2.55, 2.4))
            v25._add_uv_sphere(f"LampG_{lx}", 0.20, 16, 12, m_globe, (lx, 2.55, 4.85))
        # Layered distant storefronts
        rng = random.Random(28)
        for i in range(-4, 5):
            bh = 4.2 + rng.random() * 3.4
            col = (0.34 + rng.random() * 0.14, 0.32 + rng.random() * 0.12, 0.30 + rng.random() * 0.14)
            v25._add_box(f"Store_{i}", (2.5, 2.2, bh), _mat_pbr(f"StM_{i}", col, roughness=0.86, bump_strength=0.08, albedo_var=0.10), (i * 2.8, 7.6, bh * 0.5))
            v25._add_box(f"Awning_{i}", (2.3, 0.75, 0.16), _mat_pbr(f"AwM_{i}", (0.62, 0.22, 0.18) if i % 2 == 0 else (0.18, 0.34, 0.52), roughness=0.78, bump_strength=0.06), (i * 2.8, 6.25, 2.35), bevel=0.03)

    elif env_name == "school":
        m_floor = _mat_pbr("Terrazzo", (0.62, 0.60, 0.56), roughness=0.38, coat=0.18, coat_roughness=0.28, bump_strength=0.04, noise_scale=52.0, albedo_var=0.09)
        m_wall = _mat_pbr("WallCream", (0.76, 0.72, 0.64), roughness=0.86, bump_strength=0.06, noise_scale=30.0, albedo_var=0.06)
        m_base = _mat_pbr("Baseboard", (0.26, 0.28, 0.32), roughness=0.65, bump_strength=0.02)
        m_locker = _mat_pbr("LockerSteel", (0.20, 0.38, 0.54), roughness=0.42, metallic=0.48, bump_strength=0.03, albedo_var=0.06)
        m_handle = _mat_pbr("Chrome", (0.82, 0.85, 0.88), metallic=0.88, roughness=0.24, bump_strength=0.0)
        m_cl = _mat_pbr("CeilLight", (0.98, 0.96, 0.90), emission=3.8, bump_strength=0.0)

        v25._add_box("SchoolFloor", (26.0, 12.0, 0.2), m_floor, (0, 0, -0.10))
        v25._add_box("BackWall", (26.0, 0.3, 4.6), m_wall, (0, 3.2, 2.3))
        v25._add_box("BaseTrim", (26.0, 0.36, 0.16), m_base, (0, 3.16, 0.08))
        for i in range(-5, 6):
            v25._add_box(f"Locker_{i}", (0.78, 0.42, 2.15), m_locker, (i * 1.45, 2.86, 1.075), bevel=0.03)
            v25._add_box(f"LHandle_{i}", (0.04, 0.05, 0.14), m_handle, (i * 1.45 + 0.28, 2.63, 1.15))
            v25._add_box(f"LVent_{i}", (0.42, 0.03, 0.12), m_base, (i * 1.45, 2.64, 1.82))
        v25._add_box("BoardFrame", (1.8, 0.06, 0.95), m_base, (0.0, 3.04, 2.75))
        v25._add_box("BoardCork", (1.68, 0.04, 0.84), _mat_pbr("Cork", (0.58, 0.40, 0.24), roughness=0.90, bump_strength=0.14, noise_scale=64.0), (0.0, 3.02, 2.75))
        for lx in (-4.0, 0.0, 4.0):
            v25._add_box(f"CeilLight_{lx}", (1.8, 0.35, 0.06), m_cl, (lx, 0.8, 4.15))

    elif env_name == "bedroom":
        m_wood = _mat_pbr("WoodFloor", (0.42, 0.28, 0.18), roughness=0.48, coat=0.12, bump_strength=0.09, noise_scale=24.0, albedo_var=0.10)
        m_wall = _mat_pbr("BedW", (0.26, 0.32, 0.44), roughness=0.86, bump_strength=0.05, albedo_var=0.06)
        m_rug = _mat_pbr("Rug", (0.64, 0.56, 0.48), roughness=0.94, bump_strength=0.14, noise_scale=60.0, albedo_var=0.12)
        m_bedf = _mat_pbr("BedFrameM", (0.30, 0.20, 0.13), roughness=0.66, bump_strength=0.06)
        m_blk = _mat_pbr("BlanketM", (0.22, 0.36, 0.62), roughness=0.86, bump_strength=0.11, noise_scale=46.0, albedo_var=0.08)
        m_pil = _mat_pbr("PillowM", (0.90, 0.90, 0.92), roughness=0.88, bump_strength=0.08)

        v25._add_box("BedFloor", (12.0, 10.0, 0.2), m_wood, (0, 0, -0.10))
        v25._add_box("BedWall", (12.0, 0.3, 4.0), m_wall, (0, 3.4, 2.0))
        v25._add_box("BedRug", (3.8, 2.4, 0.025), m_rug, (0.2, 0.6, 0.012), bevel=0.02)
        v25._add_box("BedFrame", (2.1, 1.4, 0.48), m_bedf, (-2.6, 2.2, 0.24), bevel=0.04)
        v25._add_box("Headboard", (0.14, 1.46, 1.05), m_bedf, (-3.6, 2.2, 0.52), bevel=0.03)
        v25._add_box("Blanket", (1.95, 1.32, 0.22), m_blk, (-2.6, 2.2, 0.56), bevel=0.08)
        v25._add_uv_sphere("Pillow", 1.0, 18, 12, m_pil, (-3.28, 2.2, 0.72), (0.22, 0.42, 0.11))
        v25._add_box("WindowGlow", (1.8, 0.05, 1.5), _mat_pbr("WinG", (1.0, 0.85, 0.62), emission=2.6, bump_strength=0.0), (1.8, 3.22, 2.1))
        v25._add_box("WinMullV", (0.06, 0.08, 1.54), m_bedf, (1.8, 3.19, 2.1))
        v25._add_box("WinMullH", (1.84, 0.08, 0.06), m_bedf, (1.8, 3.19, 2.1))
        v25._add_box("Desk", (1.4, 0.65, 0.76), m_bedf, (2.2, 2.55, 0.38), bevel=0.02)

    else:
        # Detailed rooftop with varied concrete slab, parapet coping, HVAC grille, door housing & lit skyline
        m_conc = _mat_pbr("Concrete", (0.31, 0.32, 0.36), roughness=0.74, coat=0.04, bump_strength=0.14, noise_scale=28.0, albedo_var=0.12, rough_var=0.08)
        m_para = _mat_pbr("ParapetM", (0.23, 0.24, 0.29), roughness=0.84, bump_strength=0.12, noise_scale=24.0, albedo_var=0.10)
        m_cap = _mat_pbr("CapM", (0.38, 0.40, 0.44), roughness=0.68, bump_strength=0.08, albedo_var=0.08)
        m_steel = _mat_pbr("Steel", (0.56, 0.60, 0.66), metallic=0.82, roughness=0.34, bump_strength=0.02)
        m_hvac = _mat_pbr("HVACm", (0.38, 0.40, 0.44), metallic=0.45, roughness=0.56, bump_strength=0.06, albedo_var=0.08)

        v25._add_box("RoofSlab", (24.0, 14.0, 0.25), m_conc, (0, 0, -0.125))
        v25._add_box("Parapet", (24.0, 0.45, 0.92), m_para, (0, 3.2, 0.46))
        v25._add_box("ParapetCap", (24.0, 0.56, 0.08), m_cap, (0, 3.2, 0.95))
        v25._add_box("Rail", (24.0, 0.06, 0.06), m_steel, (0, 3.2, 1.32))
        v25._add_box("MidRail", (24.0, 0.03, 0.03), m_steel, (0, 3.2, 1.14))
        for rx in range(-10, 12, 2):
            v25._add_box(f"Post_{rx}", (0.06, 0.06, 0.44), m_steel, (rx, 3.2, 1.12))
        v25._add_box("HVAC", (1.45, 1.0, 0.85), m_hvac, (-3.8, 2.0, 0.425), bevel=0.04)
        v25._add_cyl("HVACFan", 0.30, 0.08, m_para, (-3.8, 2.0, 0.86), verts=20)
        v25._add_box("RoofDoorBox", (1.8, 1.6, 2.2), m_para, (-6.8, 2.2, 1.1), bevel=0.04)
        v25._add_cyl("Antenna", 0.035, 3.6, m_steel, (4.6, 2.8, 2.2))
        v25._add_uv_sphere("Beacon", 0.075, 12, 8, _mat_pbr("BcnM", (1.0, 0.14, 0.14), emission=6.0, bump_strength=0.0), (4.6, 2.8, 4.05))
        v25._add_uv_sphere("SunDisc", 2.4, 28, 20, _mat_pbr("SunM", (1.0, 0.78, 0.48), emission=3.4, bump_strength=0.0), (-1.5, 22.0, 5.2))
        rng = random.Random(28)
        for i in range(-7, 8):
            bh = 2.6 + rng.random() * 6.0
            bw = 1.1 + rng.random() * 0.9
            bc = (0.11 + rng.random() * 0.05, 0.12 + rng.random() * 0.05, 0.17 + rng.random() * 0.06)
            v25._add_box(f"SkyBld_{i}", (bw, 1.8, bh), _mat_pbr(f"SM_{i}", bc, roughness=0.90, bump_strength=0.05, albedo_var=0.10), (i * 1.85, 9.6 + rng.random() * 1.4, bh * 0.5 - 2.0))
            for zz in (0.6, 1.7, 2.8, 3.9):
                if zz < bh - 1.5 and rng.random() < 0.72:
                    wc = (1.0, 0.86, 0.52) if rng.random() < 0.6 else (0.56, 0.84, 1.0)
                    v25._add_box(f"SWin_{i}_{zz}", (0.30, 0.04, 0.40), _mat_pbr(f"SW_{i}_{zz}", wc, emission=2.6, bump_strength=0.0), (i * 1.85, 8.58, zz))


def main():
    argv = sys.argv
    if "--" not in argv:
        raise SystemExit("Usage: blender --background --python v28_blender_worker.py -- --job job.json")
    job_path = argv[argv.index("--") + 2]
    job = json.loads(Path(job_path).read_text(encoding="utf-8"))

    _MAT_CACHE.clear()
    v25._clear_scene()
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = int(job.get("samples", 16))
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = float(job.get("adaptive_threshold", 0.03))
    scene.cycles.sample_clamp_direct = 10.0
    scene.cycles.sample_clamp_indirect = 5.0
    scene.render.use_persistent_data = True
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.render.use_motion_blur = bool(job.get("motion_blur", False))
    scene.render.motion_blur_shutter = 0.22

    # Reliable dynamic OIDN detection (matches V27.2 proven fix)
    try:
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
        scene.cycles.use_denoising = True
        denoiser = "OPENIMAGEDENOISE"
    except (TypeError, ValueError, RuntimeError):
        scene.cycles.use_denoising = False
        denoiser = "unavailable"
        print("WARNING: Intel OIDN unavailable; FFmpeg fallback denoiser will be applied.", file=sys.stderr)
    Path(job["frames_prefix"]).parent.joinpath("render_info.json").write_text(
        json.dumps({"denoiser": denoiser, "blender_version": bpy.app.version_string}),
        encoding="utf-8",
    )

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
        scene.view_settings.look = "AgX - Medium High Contrast"
        scene.view_settings.exposure = float(job.get("exposure", 0.0))
    except Exception:
        try:
            scene.view_settings.view_transform = "Filmic"
        except Exception:
            pass

    env_name = job.get("environment", "rooftop")
    _build_environment_v28(env_name, job.get("grade", "sunset"))
    collision_tree = v25.build_environment_collision_tree()

    rest_frames = job["poses_per_frame"][0]
    chars = []
    for ci, prof in enumerate(job["profiles"]):
        if prof.get("glb_path") and Path(prof["glb_path"]).is_file():
            chars.append(v25._import_and_retarget_glb_character(prof["glb_path"], prof))
        else:
            chars.append(_create_rigged_character_v28(prof, rest_frames[ci], ci))

    cam_data = bpy.data.cameras.new("MainCam")
    cam_data.lens = 40.0
    cam_data.clip_start = 0.08
    cam_data.dof.use_dof = bool(job.get("use_dof", True))
    cam_data.dof.aperture_fstop = float(job.get("fstop", 9.0))  # Crisp background readability!
    cam_obj = bpy.data.objects.new("MainCam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    shots = job["shots"]
    fps = float(job["fps"])
    dt = 1.0 / max(fps, 1.0)
    prev_pos = None
    prev_tgt = None
    prev_shot_idx = -1

    for fi, cp in enumerate(job["poses_per_frame"]):
        bf = fi + 1
        t = fi / fps
        for ci, c_obj in enumerate(chars):
            v25._keyframe_armature_pose(c_obj, cp[ci], bf)

        shot_idx = len(shots) - 1
        for si, sh in enumerate(shots):
            if sh["start"] <= t <= sh["end"]:
                shot_idx = si
                break
        sh = shots[shot_idx]
        stype = sh["type"]
        sdur = max(1e-4, float(sh["end"]) - float(sh["start"]))
        shot_u = (t - float(sh["start"])) / sdur
        sp_name = sh.get("speaker")
        sp_i = next((i for i, pf in enumerate(job["profiles"]) if pf["id"] == sp_name), 0)
        ls_i = (1 - sp_i) if len(cp) >= 2 else sp_i
        target_i = ls_i if stype == "reaction_listener" else sp_i

        raw_pos, raw_tgt = v26.compute_camera_pose_v26(stype, cp, sp_i, ls_i, shot_u=shot_u)
        safe_pos = clamp_camera_to_env((raw_pos.x, raw_pos.y, raw_pos.z), env_name)
        safe_pos = avoid_character_occlusion(safe_pos, (raw_tgt.x, raw_tgt.y, raw_tgt.z), cp, target_i, env_name=env_name)
        is_hard_cut = (shot_idx != prev_shot_idx)

        damped_pos, damped_tgt = damp_camera_state(
            prev_pos, prev_tgt,
            safe_pos, (raw_tgt.x, raw_tgt.y, raw_tgt.z),
            dt=dt, is_hard_cut=is_hard_cut,
        )
        pos_v = Vector(damped_pos)
        tgt_v = Vector(damped_tgt)
        pos_v, lens_scale = v25.avoid_camera_obstruction(pos_v, tgt_v, collision_tree)
        damped_pos = (pos_v.x, pos_v.y, pos_v.z)
        prev_pos, prev_tgt, prev_shot_idx = damped_pos, damped_tgt, shot_idx

        cam_data.lens = max(18.0, 40.0 * lens_scale)
        cam_data.keyframe_insert(data_path="lens", frame=bf)
        cam_obj.location = pos_v
        cam_obj.rotation_euler = (tgt_v - pos_v).to_track_quat("-Z", "Y").to_euler()
        cam_data.dof.focus_distance = max(0.8, (tgt_v - pos_v).length)
        cam_data.dof.keyframe_insert(data_path="focus_distance", frame=bf)
        cam_obj.keyframe_insert(data_path="location", frame=bf)
        cam_obj.keyframe_insert(data_path="rotation_euler", frame=bf)

    if job.get("save_blend"):
        bpy.ops.wm.save_as_mainfile(filepath=str(job["save_blend"]))

    render_frames = job.get("render_frames")
    if render_frames and len(render_frames) < len(job["poses_per_frame"]):
        base_prefix = str(job["frames_prefix"])
        for bf in render_frames:
            scene.frame_set(int(bf))
            scene.render.filepath = f"{base_prefix}{int(bf):04d}.png"
            bpy.ops.render.render(write_still=True)
    else:
        bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    main()
