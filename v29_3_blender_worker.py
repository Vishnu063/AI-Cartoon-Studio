"""AI Cartoon Studio V29.3 — Fast Textured Cel EEVEE Next Worker with BBox-Aware Camera.

Directly fixes verified V29.2 bottlenecks & visual defects:
1. Replaces expensive per-pixel 6-octave 3D ShaderNodeTexNoise + Bump graphs with cached
   seamless PNG ShaderNodeTexImage textures (preserves tactile detail while slashing
   Mesa llvmpipe CPU compile & shading cost!).
2. Preserves clothing fabric weave texture INSIDE directional ShaderToRGB 3-tone cel shading.
3. Fixes Benchmark A head-clipping defect with bbox-aware safe vertical framing
   (auto-pulls back camera distance / widens lens so head & feet stay cleanly inside frame).
4. Preserves exact debris dimensions (dims) matching physics collision geometry 1:1.
5. Keeps native backface-culled Solidify ink outlines, shifted railway gantries,
   shockwave alpha fade, and graceful Cycles CPU fallback.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Dict

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import v25_blender_worker as v25
import v28_blender_worker as v28
import v29_blender_worker as v29
import v29_2_blender_worker as v292
from v27_camera import avoid_character_occlusion, clamp_camera_to_env, damp_camera_state


def _load_image_cached(path: str):
    name = Path(path).name
    if name in bpy.data.images:
        return bpy.data.images[name]
    im = bpy.data.images.load(path, check_existing=True)
    return im


def _replace_procedural_env_materials_with_baked(tex_paths: Dict[str, str]):
    """Replace heavy live 3D Noise/Bump nodes in environment materials with fast Image Textures."""
    name_map = {
        "RY_Gravel": "gravel",
        "RY_WoodTie": "wood_tie",
        "RY_Rust": "rust_orange",
        "RY_RustTeal": "rust_teal",
        "RY_Concrete": "concrete",
        "RY_Crate": "wood_tie",
        "Asphalt": "asphalt",
        "Curb": "concrete",
        "Concrete": "concrete",
        "ParapetM": "concrete",
        "Terrazzo": "terrazzo",
    }
    for mname, tkey in name_map.items():
        mat = bpy.data.materials.get(mname)
        tpath = tex_paths.get(tkey)
        if not mat or not tpath or not mat.use_nodes:
            continue
        nt = mat.node_tree
        bsdf = nt.nodes.get("Principled BSDF")
        if not bsdf:
            continue
        # Remove heavy live Noise/Bump/Mix nodes cleanly
        for n in list(nt.nodes):
            if n.type in ("TEX_NOISE", "BUMP", "MIX", "MAP_RANGE"):
                nt.nodes.remove(n)
        tc = nt.nodes.get("Texture Coordinate") or nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1.6, 1.6, 1.6)
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = _load_image_cached(tpath)
        tex.projection = "BOX"
        tex.projection_blend = 0.2
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = max(0.55, float(bsdf.inputs["Roughness"].default_value))


def _apply_textured_cel_shading_v29_3(char_info: dict, fabric_tex_path: str = "", use_outlines: bool = True, scale: float = 1.0):
    """Directional 3-tone ShaderToRGB cel shader that PRESERVES clothing fabric weave texture."""
    arm = char_info["armature"]
    ink_mat = v292._get_eevee_ink_material()
    skip_cel = ("Head", "Hand", "Eye", "Pupil", "Brow", "Mouth", "Aglet", "Str", "Ink")
    skip_outline = ("Eye_", "Pupil_", "Brow_", "MouthIn", "MouthOut", "Aglet_", "String_")
    seen = set()

    for obj in bpy.data.objects:
        if obj.type != "MESH" or obj.parent != arm:
            continue
        for mat in list(obj.data.materials):
            if mat is None or mat.name in seen or any(t in mat.name for t in skip_cel):
                continue
            seen.add(mat.name)
            nt = mat.node_tree
            if nt is None:
                continue
            bsdf = nt.nodes.get("Principled BSDF")
            if bsdf is None:
                continue
            base_c = tuple(bsdf.inputs["Base Color"].default_value)
            orig_alpha = float(bsdf.inputs["Alpha"].default_value) if "Alpha" in bsdf.inputs else 1.0
            # Preserve any existing original character texture image, alpha & UV link (e.g. GLB/glTF UV map!)
            orig_img = None
            orig_uv_source = None
            for n in nt.nodes:
                if n.type == "TEX_IMAGE" and n.image is not None:
                    orig_img = n.image
                    if n.inputs["Vector"].is_linked:
                        src_n = n.inputs["Vector"].links[0].from_node
                        if src_n.type in ("TEX_COORD", "UVMAP"):
                            orig_uv_source = (src_n.type, n.inputs["Vector"].links[0].from_socket.name)
                    break
            for n in list(nt.nodes):
                nt.nodes.remove(n)
            out = nt.nodes.new("ShaderNodeOutputMaterial")
            diff = nt.nodes.new("ShaderNodeBsdfDiffuse")
            diff.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
            s2r = nt.nodes.new("ShaderNodeShaderToRGB")
            ramp = nt.nodes.new("ShaderNodeValToRGB")
            cr = ramp.color_ramp
            cr.interpolation = "CONSTANT"
            cr.elements[0].position = 0.0
            cr.elements[0].color = (base_c[0] * 0.56, base_c[1] * 0.58, min(1.0, base_c[2] * 0.68 + 0.02), 1.0)
            cr.elements[1].position = 0.24
            cr.elements[1].color = (base_c[0], base_c[1], base_c[2], 1.0)
            e_hi = cr.elements.new(0.68)
            e_hi.color = (min(1.0, base_c[0] * 1.18 + 0.04), min(1.0, base_c[1] * 1.16 + 0.03), min(1.0, base_c[2] * 1.12 + 0.02), 1.0)
            nt.links.new(diff.outputs["BSDF"], s2r.inputs["Shader"])
            nt.links.new(s2r.outputs["Color"], ramp.inputs["Fac"])

            if orig_img is not None:
                # Multiply original UV-mapped texture with directional cel lighting band, preserving alpha & UV coords
                tex = nt.nodes.new("ShaderNodeTexImage")
                tex.image = orig_img
                if orig_uv_source is not None:
                    tc = nt.nodes.new("ShaderNodeTexCoord" if orig_uv_source[0] == "TEX_COORD" else "ShaderNodeUVMap")
                    if orig_uv_source[1] in tc.outputs:
                        nt.links.new(tc.outputs[orig_uv_source[1]], tex.inputs["Vector"])
                mul = nt.nodes.new("ShaderNodeMix")
                mul.data_type = "RGBA"
                mul.blend_type = "MULTIPLY"
                mul.inputs["Factor"].default_value = 0.85
                nt.links.new(ramp.outputs["Color"], mul.inputs["A"])
                nt.links.new(tex.outputs["Color"], mul.inputs["B"])
                surf_out = mul.outputs["Result"]
            elif fabric_tex_path and Path(fabric_tex_path).is_file():
                tc = nt.nodes.new("ShaderNodeTexCoord")
                tex = nt.nodes.new("ShaderNodeTexImage")
                tex.image = _load_image_cached(fabric_tex_path)
                tex.projection = "BOX"
                mul = nt.nodes.new("ShaderNodeMix")
                mul.data_type = "RGBA"
                mul.blend_type = "MULTIPLY"
                mul.inputs["Factor"].default_value = 0.42
                nt.links.new(tc.outputs["Object"], tex.inputs["Vector"])
                nt.links.new(ramp.outputs["Color"], mul.inputs["A"])
                nt.links.new(tex.outputs["Color"], mul.inputs["B"])
                surf_out = mul.outputs["Result"]
            else:
                surf_out = ramp.outputs["Color"]

            if orig_alpha < 0.999:
                transp = nt.nodes.new("ShaderNodeBsdfTransparent")
                mix_sh = nt.nodes.new("ShaderNodeMixShader")
                mix_sh.inputs["Fac"].default_value = orig_alpha
                nt.links.new(transp.outputs["BSDF"], mix_sh.inputs[1])
                nt.links.new(surf_out, mix_sh.inputs[2])
                nt.links.new(mix_sh.outputs["Shader"], out.inputs["Surface"])
            else:
                nt.links.new(surf_out, out.inputs["Surface"])

        if use_outlines and not any(tok in obj.name for tok in skip_outline):
            th = 0.0095 * scale * (1.12 if "HeadMesh" in obj.name else 0.92)
            v29._apply_ink_outline(obj, thickness=th, ink_mat=ink_mat)


def _fix_hoodie_pelvis_clearance_v29_3(char_info: dict, scale: float):
    """Eliminate rear lower hoodie-hem / blue-trouser intersection during deep crouches & bends.

    Root cause in V28 geometry:
    - PelvisCap (rigidly on Pelvis) is taller than HemRib (rigidly on Spine).
    - When Spine bends forward relative to Pelvis, the back of HemRib tilts up and exposes PelvisCap.
    Fix:
    - Tuck PelvisCap & HipCaps slightly inward/down so trousers sit cleanly underneath the hoodie.
    - Re-skin HemRib across Pelvis (65%) and Spine (35%) with a small outward/vertical margin so
      the hem hugs the pelvis smoothly during crouching, running, and forward leans.
    """
    arm = char_info["armature"]
    for obj in bpy.data.objects:
        if obj.type != "MESH" or obj.parent != arm:
            continue
        nm = obj.name
        if nm.endswith("_PelvisCap"):
            obj.scale.x *= 0.85
            obj.scale.y *= 0.88
            obj.scale.z *= 0.65
            obj.location.z -= 0.032 * scale
        elif nm.endswith("_HipCapR") or nm.endswith("_HipCapL"):
            obj.scale.x *= 0.86
            obj.scale.y *= 0.86
            obj.scale.z *= 0.84
            obj.location.z -= 0.022 * scale
        elif nm.endswith("_TorsoMesh"):
            # Flare bottom hoodie hem slightly outward so it drapes cleanly over both thighs
            zs = [v.co.z for v in obj.data.vertices]
            if zs:
                z_min = min(zs)
                band = 0.22 * scale
                cx = sum(v.co.x for v in obj.data.vertices) / len(obj.data.vertices)
                cy = sum(v.co.y for v in obj.data.vertices) / len(obj.data.vertices)
                for v in obj.data.vertices:
                    dz = v.co.z - z_min
                    if dz < band:
                        t = 1.0 - (dz / band)
                        f = 1.0 + 0.13 * t * t
                        v.co.x = cx + (v.co.x - cx) * f
                        v.co.y = cy + (v.co.y - cy) * f
                obj.data.update()
        elif nm.endswith("_LegRMesh") or nm.endswith("_LegLMesh"):
            # Taper upper thigh cap slightly inward & down so it never pokes through the hoodie hem
            zs = [v.co.z for v in obj.data.vertices]
            if zs:
                z_max = max(zs)
                band = 0.22 * scale
                top_vs = [v for v in obj.data.vertices if (z_max - v.co.z) < band]
                if top_vs:
                    cx = sum(v.co.x for v in top_vs) / len(top_vs)
                    cy = sum(v.co.y for v in top_vs) / len(top_vs)
                    for v in top_vs:
                        t = 1.0 - ((z_max - v.co.z) / band)
                        f = 1.0 - 0.18 * t * t
                        v.co.x = cx + (v.co.x - cx) * f
                        v.co.y = cy + (v.co.y - cy) * f
                        v.co.z -= 0.025 * scale * t
                    obj.data.update()
        elif nm.endswith("_HemRib"):
            obj.scale.x *= 1.13
            obj.scale.y *= 1.09
            obj.scale.z *= 1.36
            # Convert rigid Spine bone parenting to smooth 2-bone Armature skinning (Pelvis + Spine)
            mw = obj.matrix_world.copy()
            obj.parent = arm
            obj.parent_type = "OBJECT"
            obj.parent_bone = ""
            obj.matrix_world = mw
            for m in list(obj.modifiers):
                if m.type == "ARMATURE":
                    obj.modifiers.remove(m)
            mod = obj.modifiers.new("Armature", "ARMATURE")
            mod.object = arm
            obj.vertex_groups.clear()
            gv_p = obj.vertex_groups.new(name="Pelvis")
            gv_s = obj.vertex_groups.new(name="Spine")
            all_v = list(range(len(obj.data.vertices)))
            gv_p.add(all_v, 0.65, "REPLACE")
            gv_s.add(all_v, 0.35, "REPLACE")


def _upgrade_vfx_organic_v29_3(vfx_rig: dict):
    """Replace smooth dust spheres and flat white shockwave bands with organic wispy clouds & layered plasma."""
    if not vfx_rig:
        return
    # 1. Soft translucent feathered dust cloud shader
    d_mat = bpy.data.materials.new("V29_3_DustCloudMat")
    d_mat.use_nodes = True
    nt = d_mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix_sh = nt.nodes.new("ShaderNodeMixShader")
    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    diff = nt.nodes.new("ShaderNodeBsdfDiffuse")
    diff.inputs["Color"].default_value = (0.48, 0.38, 0.30, 1.0)
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.42
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.08
    ramp.color_ramp.elements[0].color = (0.48, 0.48, 0.48, 1.0)
    ramp.color_ramp.elements[1].position = 0.78
    ramp.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
    nt.links.new(lw.outputs["Facing"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], mix_sh.inputs["Fac"])
    nt.links.new(transp.outputs["BSDF"], mix_sh.inputs[1])
    nt.links.new(diff.outputs["BSDF"], mix_sh.inputs[2])
    nt.links.new(mix_sh.outputs["Shader"], out.inputs["Surface"])

    # Displace dust puff vertices into irregular billowy cloud lobes
    for idx, (dp, ang) in enumerate(vfx_rig.get("dust", ())):
        dp.data.materials.clear()
        dp.data.materials.append(d_mat)
        for v in dp.data.vertices:
            x, y, z = v.co.x, v.co.y, v.co.z
            n = 0.24 * math.sin(x * 7.2 + idx * 1.7) * math.cos(y * 6.5 - idx)
            n += 0.16 * math.sin(z * 8.4 + x * 4.1 + idx * 2.3)
            v.co.x *= 1.18 + n
            v.co.y *= 1.12 - n * 0.6
            v.co.z *= 0.62 + max(-0.18, n * 0.8)
        dp.data.update()

    # 2. Layered feathered cyan-blue plasma energy core
    core = vfx_rig.get("core")
    if core is not None:
        cmat = vfx_rig["core_mat"]
        c_nt = cmat.node_tree
        bsdf = c_nt.nodes.get("Principled BSDF")
        out_c = c_nt.nodes.get("Material Output")
        if bsdf and out_c:
            transp_c = c_nt.nodes.new("ShaderNodeBsdfTransparent")
            lw_c = c_nt.nodes.new("ShaderNodeLayerWeight")
            lw_c.inputs["Blend"].default_value = 0.45
            ramp_c = c_nt.nodes.new("ShaderNodeValToRGB")
            ramp_c.color_ramp.elements[0].position = 0.05
            ramp_c.color_ramp.elements[0].color = (0.95, 0.95, 0.95, 1.0)
            ramp_c.color_ramp.elements[1].position = 0.88
            ramp_c.color_ramp.elements[1].color = (0.12, 0.12, 0.12, 1.0)
            mix_c = c_nt.nodes.new("ShaderNodeMixShader")
            c_nt.links.new(lw_c.outputs["Facing"], ramp_c.inputs["Fac"])
            c_nt.links.new(ramp_c.outputs["Color"], mix_c.inputs["Fac"])
            c_nt.links.new(transp_c.outputs["BSDF"], mix_c.inputs[1])
            c_nt.links.new(bsdf.outputs["BSDF"], mix_c.inputs[2])
            c_nt.links.new(mix_c.outputs["Shader"], out_c.inputs["Surface"])

    # 3. Irregular wavy shockwave plasma ring with softer cyan-white glow
    shock = vfx_rig.get("shock")
    if shock is not None:
        for v in shock.data.vertices:
            a = math.atan2(v.co.y, v.co.x)
            wave = 1.0 + 0.075 * math.sin(a * 7.0) + 0.045 * math.cos(a * 13.0)
            v.co.x *= wave
            v.co.y *= wave
            v.co.z *= 0.85 + 0.35 * math.sin(a * 5.0)
        shock.data.update()
        smix = vfx_rig.get("shock_mix")
        smat = vfx_rig.get("shock_mat")
        if smat and smat.use_nodes:
            for n in smat.node_tree.nodes:
                if n.type == "EMISSION":
                    n.inputs["Color"].default_value = (0.34, 0.82, 1.0, 1.0)
                    n.inputs["Strength"].default_value = 3.2


def _upgrade_railway_buildings_v29_3():
    """Add architectural detail (rooftop parapets, structural pilasters, glowing windows) to IndBld_* silhouettes."""
    m_trim = v28._mat_pbr("V29_3_BldTrim", (0.20, 0.17, 0.18), roughness=0.88, bump_strength=0.0)
    m_win_warm = v28._mat_pbr("V29_3_WinWarm", (1.0, 0.72, 0.36), roughness=0.25, emission=2.2, bump_strength=0.0)
    m_win_cool = v28._mat_pbr("V29_3_WinCool", (0.44, 0.64, 0.86), roughness=0.25, emission=1.1, bump_strength=0.0)
    blds = [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("IndBld_")]
    for bi, b in enumerate(blds):
        loc = b.location
        dims = b.dimensions
        bw, bd, bh = float(dims.x), float(dims.y), float(dims.z)
        if bw < 0.4 or bh < 0.8:
            continue
        # Rooftop parapet cornice
        v25._add_box(f"{b.name}_Parapet", (bw + 0.18, bd + 0.18, 0.18), m_trim, (loc.x, loc.y, loc.z + bh * 0.5 + 0.06))
        # Vertical structural pilasters on front (-Y) facade
        front_y = loc.y - bd * 0.5 - 0.03
        for px in (-bw * 0.42, bw * 0.42):
            v25._add_box(f"{b.name}_Pil_{px:.1f}", (0.14, 0.10, bh), m_trim, (loc.x + px, front_y, loc.z))
        # Warm/cool lit window grid on front facade
        rows = max(2, min(4, int(bh / 1.15)))
        cols = 3
        for r in range(rows):
            wz = (loc.z - bh * 0.30) + r * (bh * 0.62 / max(1, rows - 1))
            for c in range(cols):
                if (bi * 7 + r * 3 + c) % 4 == 0:
                    continue  # dark unlit window variation
                wx = loc.x + (c - 1) * (bw * 0.25)
                wm = m_win_warm if (bi + r + c) % 3 != 0 else m_win_cool
                v25._add_box(f"{b.name}_Win_{r}_{c}", (bw * 0.14, 0.04, 0.32), wm, (wx, front_y - 0.01, wz))


def _pose_world_bbox_points(actor_pose: dict, scale: float) -> list:
    """Return 8 world-space bounding-box corners covering all animated joints + head/feet padding."""
    xs, ys, zs = [], [], []
    for k in ("root", "hip", "spine", "chest", "neck", "head"):
        if k in actor_pose:
            p = actor_pose[k]
            xs.append(float(p[0])); ys.append(float(p[1])); zs.append(float(p[2]))
    for limb_k in ("arms", "legs"):
        for limb in actor_pose.get(limb_k, ()):
            for joint in limb:
                xs.append(float(joint[0])); ys.append(float(joint[1])); zs.append(float(joint[2]))
    if not xs:
        return [Vector((-0.4 * scale, -0.4 * scale, 0.0)), Vector((0.4 * scale, 0.4 * scale, 1.8 * scale))]
    pad_xy = 0.32 * scale
    x0, x1 = min(xs) - pad_xy, max(xs) + pad_xy
    y0, y1 = min(ys) - pad_xy, max(ys) + pad_xy
    z0 = max(0.0, min(zs) - 0.12 * scale)
    z1 = max(max(zs) + 0.44 * scale, z0 + 0.85 * scale)
    return [Vector((x, y, z)) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]


def _pose_world_z_bounds(actor_pose: dict, scale: float) -> tuple:
    """Actual animated vertical bounding box (z_min, z_max) across all skeleton joints."""
    pts = _pose_world_bbox_points(actor_pose, scale)
    return min(p.z for p in pts), max(p.z for p in pts)


def _project_points_ndc(pos: Vector, tgt: Vector, pts: list, lens: float, sensor_w: float = 36.0, aspect: float = 16.0 / 9.0) -> tuple:
    """Project world-space points into normalized camera frame coordinates (u, v) in [-1, 1]."""
    fwd = (tgt - pos)
    if fwd.length < 1e-5:
        return (0.0, 0.0, 0.0, 0.0)
    fwd = fwd.normalized()
    world_up = Vector((0.0, 0.0, 1.0))
    right = fwd.cross(world_up)
    if right.length < 1e-5:
        right = Vector((1.0, 0.0, 0.0))
    else:
        right = right.normalized()
    up = right.cross(fwd).normalized()
    tan_x = (sensor_w * 0.5) / max(12.0, float(lens))
    tan_y = tan_x / max(0.5, float(aspect))
    us, vs = [], []
    for p in pts:
        d = p - pos
        z = max(0.15, d.dot(fwd))
        us.append(d.dot(right) / (z * tan_x))
        vs.append(d.dot(up) / (z * tan_y))
    return (min(us), max(us), min(vs), max(vs))


def _reposition_railway_gantries_v29_3():
    """Place gantry arches wide along the track so no pillar ever crosses the sprint/escape camera corridor."""
    for obj in bpy.data.objects:
        if obj.name.startswith("Gantry") and "-5.2" in obj.name:
            obj.location.x = -16.5
        elif obj.name.startswith("Gantry") and "3.2" in obj.name:
            obj.location.x = 9.5


def _frame_camera_bbox_safe(pos: Vector, tgt: Vector, actor_pose: dict, scale: float, stype: str, base_lens: float = 36.0, aspect: float = 16.0 / 9.0) -> tuple:
    """Pull camera back / widen lens so projected animated bbox fits safely inside both X and Y frame."""
    if stype == "extreme_closeup":
        return pos, tgt, base_lens
    if stype == "reaction_closeup":
        hd = Vector(actor_pose["head"])
        ch = Vector(actor_pose.get("chest", hd - Vector((0.0, 0.0, 0.35 * scale))))
        r_xy = 0.42 * scale
        pts_cu = [
            Vector((hd.x + dx, hd.y + dy, z))
            for dx in (-r_xy, r_xy) for dy in (-r_xy, r_xy)
            for z in (ch.z - 0.14 * scale, hd.z + 0.50 * scale)
        ]
        # Aim cleanly at face/upper-chest midpoint for balanced headroom
        new_tgt = Vector((tgt.x, tgt.y, 0.5 * (hd.z + ch.z) + 0.14 * scale))
        lens = min(base_lens, 32.0)
        vec = pos - new_tgt
        dist = max(0.8, vec.length)
        vdir = vec.normalized()
        for _ in range(12):
            u0, u1, v0, v1 = _project_points_ndc(pos, new_tgt, pts_cu, lens, aspect=aspect)
            if u0 >= -0.82 and u1 <= 0.82 and v0 >= -0.86 and v1 <= 0.76:
                break
            dist *= 1.12
            pos = new_tgt + vdir * dist
            pos.z = max(0.95, pos.z)
        return pos, new_tgt, lens
    pts = _pose_world_bbox_points(actor_pose, scale)
    z_min, z_max = min(p.z for p in pts), max(p.z for p in pts)
    mid_z = 0.5 * (z_min + z_max)
    new_tgt = Vector((tgt.x, tgt.y, mid_z if stype in ("low_angle_track", "wide_est", "escape_wide") else tgt.z))
    lens = min(base_lens, 32.0) if stype == "low_angle_track" else base_lens
    if stype not in ("low_angle_track", "wide_est", "escape_wide"):
        return pos, new_tgt, lens
    vec = pos - new_tgt
    dist = max(0.6, vec.length)
    vdir = vec.normalized()
    for _ in range(10):
        u0, u1, v0, v1 = _project_points_ndc(pos, new_tgt, pts, lens, aspect=aspect)
        if u0 >= -0.82 and u1 <= 0.82 and v0 >= -0.84 and v1 <= 0.80:
            break
        dist *= 1.12
        pos = new_tgt + vdir * dist
        pos.z = max(0.75, pos.z)
    return pos, new_tgt, lens


def _spawn_exact_debris(debris_list: list) -> dict:
    """Spawn reusable debris using EXACT physics dimensions (dims) so collisions match visuals 1:1."""
    out = {}
    m_crate = v28._mat_pbr("V29_3_Crate", (0.48, 0.33, 0.18), roughness=0.86, bump_strength=0.0)
    m_barrel = v28._mat_pbr("V29_3_Barrel", (0.54, 0.24, 0.14), metallic=0.45, roughness=0.58, bump_strength=0.0)
    for item in debris_list:
        name = item["name"]
        if name in bpy.data.objects:
            out[name] = bpy.data.objects[name]
            continue
        r = float(item.get("radius", 0.26))
        dims = tuple(float(v) for v in item.get("dims", (r * 2.0, r * 2.0, r * 2.0)))
        if "Barrel" in name:
            ob = v25._add_cyl(name, dims[0] * 0.5, dims[2], m_barrel, item["pos"], verts=16)
        else:
            ob = v25._add_box(name, dims, m_crate, item["pos"], bevel=0.02)
        out[name] = ob
    return out


def main():
    argv = sys.argv
    if "--" not in argv:
        raise SystemExit("Usage: blender --background --python v29_3_blender_worker.py -- --job job.json")
    job_path = argv[argv.index("--") + 2]
    job = json.loads(Path(job_path).read_text(encoding="utf-8"))

    v28._MAT_CACHE.clear()
    v25._clear_scene()
    scene = bpy.context.scene
    requested = str(job.get("renderer", "eevee")).lower()
    if requested == "workbench":
        active_renderer = "BLENDER_WORKBENCH"
    elif requested == "eevee":
        active_renderer = "BLENDER_EEVEE_NEXT"
    else:
        active_renderer = "CYCLES"
    try:
        scene.render.engine = active_renderer
    except Exception:
        active_renderer = "CYCLES"
        scene.render.engine = active_renderer

    if active_renderer == "BLENDER_WORKBENCH":
        sh = scene.display.shading
        sh.light = "STUDIO"
        sh.color_type = "MATERIAL"
        sh.show_shadows = False
        sh.show_cavity = False
        sh.show_object_outline = True
        sh.object_outline_color = (0.04, 0.04, 0.06)
        scene.display.render_aa = "FXAA"
        denoiser = "workbench_fast"
    elif active_renderer == "BLENDER_EEVEE_NEXT":
        scene.eevee.taa_render_samples = int(job.get("samples", 2))
        try:
            scene.eevee.use_shadows = True
        except Exception:
            pass
        denoiser = "eevee_taa"
    else:
        scene.cycles.device = "CPU"
        scene.cycles.samples = int(job.get("samples", 8))
        scene.cycles.use_adaptive_sampling = True
        scene.cycles.adaptive_threshold = float(job.get("adaptive_threshold", 0.05))
        scene.render.use_persistent_data = True
        try:
            scene.cycles.denoiser = "OPENIMAGEDENOISE"
            scene.cycles.use_denoising = True
            denoiser = "OPENIMAGEDENOISE"
        except Exception:
            scene.cycles.use_denoising = False
            denoiser = "unavailable"

    Path(job["frames_prefix"]).parent.joinpath("render_info.json").write_text(
        json.dumps({"renderer": active_renderer, "denoiser": denoiser, "blender_version": bpy.app.version_string}),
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
    except Exception:
        scene.view_settings.view_transform = "Filmic"

    env_name = job.get("environment", "railway_yard")
    debris_objs = {}
    if env_name == "railway_yard":
        debris_objs = v29._build_railway_yard_v29(job.get("grade", "sunset"))
        _reposition_railway_gantries_v29_3()
        _upgrade_railway_buildings_v29_3()
    else:
        v28._build_environment_v28(env_name, job.get("grade", "sunset"))

    # Replace expensive live 3D procedural Noise/Bump shaders with cached seamless PNG textures!
    tex_paths = job.get("textures") or {}
    if active_renderer == "BLENDER_EEVEE_NEXT" and tex_paths:
        _replace_procedural_env_materials_with_baked(tex_paths)

    collision_tree = v25.build_environment_collision_tree()
    vfx_data = job.get("vfx")
    vfx_rig = None
    source_pos = tuple(vfx_data["source_pos"]) if vfx_data else (2.9, 0.0, 0.92)
    if vfx_data:
        vfx_rig = v29._create_energy_vfx_rig_v29(source_pos)
        if active_renderer == "BLENDER_EEVEE_NEXT":
            sw_mat, sw_mix = v292._create_eevee_shockwave_mat()
            vfx_rig["shock"].data.materials.clear()
            vfx_rig["shock"].data.materials.append(sw_mat)
            vfx_rig["shock_mat"] = sw_mat
            vfx_rig["shock_mix"] = sw_mix
        _upgrade_vfx_organic_v29_3(vfx_rig)
        if vfx_data.get("debris"):
            debris_objs.update(_spawn_exact_debris(vfx_data["debris"][0]))

    rest_frames = job["poses_per_frame"][0]
    chars = []
    use_outlines = bool(job.get("cel_outlines", True))
    fabric_tex = tex_paths.get("fabric_white", "")
    for ci, prof in enumerate(job["profiles"]):
        sc_p = float(prof.get("scale", 1.0))
        if prof.get("glb_path") and Path(prof["glb_path"]).is_file():
            ch = v25._import_and_retarget_glb_character(prof["glb_path"], prof)
        else:
            ch = v28._create_rigged_character_v28(prof, rest_frames[ci], ci)
            _fix_hoodie_pelvis_clearance_v29_3(ch, scale=sc_p)
        if active_renderer == "BLENDER_WORKBENCH":
            for obj in bpy.data.objects:
                if obj.type != "MESH" or obj.parent != ch["armature"]:
                    continue
                for mat in obj.data.materials:
                    if mat and mat.use_nodes:
                        bsdf = mat.node_tree.nodes.get("Principled BSDF")
                        if bsdf and "Base Color" in bsdf.inputs:
                            mat.diffuse_color = tuple(bsdf.inputs["Base Color"].default_value)
        elif active_renderer == "BLENDER_EEVEE_NEXT":
            _apply_textured_cel_shading_v29_3(ch, fabric_tex_path=fabric_tex, use_outlines=use_outlines, scale=sc_p)
        elif use_outlines:
            v29._apply_cel_shading_v29_1(ch)
            v29._apply_character_outlines_v29(ch, scale=sc_p)
        chars.append(ch)

    if active_renderer == "BLENDER_WORKBENCH":
        for mat in bpy.data.materials:
            if mat and mat.use_nodes:
                bsdf = mat.node_tree.nodes.get("Principled BSDF")
                if bsdf and "Base Color" in bsdf.inputs:
                    mat.diffuse_color = tuple(bsdf.inputs["Base Color"].default_value)

    cam_data = bpy.data.cameras.new("MainCam")
    cam_data.lens = 36.0
    cam_data.clip_start = 0.08
    cam_data.dof.use_dof = False
    cam_obj = bpy.data.objects.new("MainCam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    shots = job["shots"]
    fps = float(job["fps"])
    dt = 1.0 / max(fps, 1.0)
    prev_pos, prev_tgt, prev_shot_idx = None, None, -1

    for fi, cp in enumerate(job["poses_per_frame"]):
        bf = fi + 1
        t = fi / fps
        for ci, c_obj in enumerate(chars):
            v25._keyframe_armature_pose(c_obj, cp[ci], bf)

        if vfx_data and debris_objs:
            for item in vfx_data["debris"][fi]:
                ob = debris_objs.get(item["name"])
                if ob:
                    ob.location = item["pos"]
                    ob.rotation_euler = item["rot"]
                    ob.keyframe_insert(data_path="location", frame=bf)
                    ob.keyframe_insert(data_path="rotation_euler", frame=bf)

        if vfx_rig and vfx_data:
            en = vfx_data["energy"][fi]
            sw = vfx_data["shockwave"][fi]
            core = vfx_rig["core"]
            core.scale = (en["radius"], en["radius"], en["radius"] * 1.2)
            core.keyframe_insert(data_path="scale", frame=bf)
            bsdf = vfx_rig["core_mat"].node_tree.nodes.get("Principled BSDF")
            if bsdf and "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Strength"].default_value = float(en["emission"])
                bsdf.inputs["Emission Strength"].keyframe_insert(data_path="default_value", frame=bf)
                bsdf.inputs["Emission Color"].default_value = (*en["color"], 1.0)
                bsdf.inputs["Emission Color"].keyframe_insert(data_path="default_value", frame=bf)
            vfx_rig["ring_a"].rotation_euler = (0.6, en["ring_angle_a"], en["ring_angle_b"] * 0.4)
            vfx_rig["ring_a"].keyframe_insert(data_path="rotation_euler", frame=bf)
            vfx_rig["ring_b"].rotation_euler = (en["ring_angle_b"], -0.5, en["ring_angle_a"] * 0.6)
            vfx_rig["ring_b"].keyframe_insert(data_path="rotation_euler", frame=bf)
            vfx_rig["light"].data.energy = float(en["light_energy"])
            vfx_rig["light"].data.color = tuple(en["color"])
            vfx_rig["light"].data.keyframe_insert(data_path="energy", frame=bf)
            vfx_rig["light"].data.keyframe_insert(data_path="color", frame=bf)

            shock = vfx_rig["shock"]
            smix = vfx_rig["shock_mix"]
            if sw["active"]:
                shock.scale = (sw["radius"], sw["radius"], max(0.3, sw["thickness"] * 8.0))
                shock.location = (source_pos[0], source_pos[1], 0.24)
                smix.inputs["Fac"].default_value = float(sw["alpha"])
            else:
                shock.scale = (0.01, 0.01, 0.01)
                shock.location = (source_pos[0], source_pos[1], -5.0)
                smix.inputs["Fac"].default_value = 0.0
            smix.inputs["Fac"].keyframe_insert(data_path="default_value", frame=bf)
            shock.keyframe_insert(data_path="scale", frame=bf)
            shock.keyframe_insert(data_path="location", frame=bf)

            for mi, mt in enumerate(vfx_rig["motes"]):
                mt.location = vfx_data["motes"][fi][mi]
                mt.keyframe_insert(data_path="location", frame=bf)
            for di, (dp, ang) in enumerate(vfx_rig["dust"]):
                if sw["active"] and sw["dust_height"] > 0.05:
                    rr = 0.8 + sw["radius"] * 0.48
                    dp.location = (source_pos[0] + math.cos(ang) * rr, source_pos[1] + math.sin(ang) * rr, sw["dust_height"] * 0.65)
                    ds = 0.45 + sw["dust_height"] * 0.72
                    dp.scale = (ds, ds, ds * 0.65)
                else:
                    dp.location = (source_pos[0], source_pos[1], -5.0)
                    dp.scale = (0.05, 0.05, 0.05)
                dp.keyframe_insert(data_path="location", frame=bf)
                dp.keyframe_insert(data_path="scale", frame=bf)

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

        raw_pos, raw_tgt = v29._compute_camera_v29(stype, cp, sp_i, ls_i, shot_u=shot_u, source_pos=source_pos)
        raw_pos, raw_tgt, base_lens = _frame_camera_bbox_safe(
            raw_pos, raw_tgt, cp[target_i], float(job["profiles"][target_i].get("scale", 1.0)), stype
        )
        safe_pos = clamp_camera_to_env((raw_pos.x, raw_pos.y, raw_pos.z), env_name)
        safe_pos = avoid_character_occlusion(safe_pos, (raw_tgt.x, raw_tgt.y, raw_tgt.z), cp, target_i, env_name=env_name)
        is_hard_cut = (shot_idx != prev_shot_idx)

        damped_pos, damped_tgt = damp_camera_state(prev_pos, prev_tgt, safe_pos, (raw_tgt.x, raw_tgt.y, raw_tgt.z), dt=dt, is_hard_cut=is_hard_cut)
        pos_v, tgt_v = Vector(damped_pos), Vector(damped_tgt)
        if vfx_data:
            p_age = t - float(vfx_data.get("pulse_time", 9999.0))
            if 0.0 <= p_age < 0.55:
                amp = 0.09 * math.exp(-p_age * 5.2)
                pos_v.x += amp * math.sin(p_age * 46.0)
                pos_v.z += amp * 0.7 * math.cos(p_age * 58.0)
        pos_v, lens_scale = v25.avoid_camera_obstruction(pos_v, tgt_v, collision_tree)
        eff_lens = max(18.0, base_lens * lens_scale)
        # Revalidate projected animated bbox framing AFTER damping & collision avoidance
        pos_v, tgt_v, eff_lens = _frame_camera_bbox_safe(
            pos_v, tgt_v, cp[target_i], float(job["profiles"][target_i].get("scale", 1.0)), stype, base_lens=eff_lens
        )
        pos_c = clamp_camera_to_env((pos_v.x, pos_v.y, pos_v.z), env_name)
        pos_v = Vector(pos_c)
        damped_pos = (pos_v.x, pos_v.y, pos_v.z)
        damped_tgt = (tgt_v.x, tgt_v.y, tgt_v.z)
        prev_pos, prev_tgt, prev_shot_idx = damped_pos, damped_tgt, shot_idx

        cam_data.lens = max(18.0, eff_lens)
        cam_data.keyframe_insert(data_path="lens", frame=bf)
        cam_obj.location = pos_v
        cam_obj.rotation_euler = (tgt_v - pos_v).to_track_quat("-Z", "Y").to_euler()
        cam_obj.keyframe_insert(data_path="location", frame=bf)
        cam_obj.keyframe_insert(data_path="rotation_euler", frame=bf)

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
