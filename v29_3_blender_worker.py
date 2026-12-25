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
            # Preserve any existing original character texture image (e.g. GLB/glTF UV map!)
            orig_img = None
            for n in nt.nodes:
                if n.type == "TEX_IMAGE" and n.image is not None:
                    orig_img = n.image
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
                # Multiply original UV-mapped texture with directional cel lighting band
                tex = nt.nodes.new("ShaderNodeTexImage")
                tex.image = orig_img
                mul = nt.nodes.new("ShaderNodeMix")
                mul.data_type = "RGBA"
                mul.blend_type = "MULTIPLY"
                mul.inputs["Factor"].default_value = 0.85
                nt.links.new(ramp.outputs["Color"], mul.inputs["A"])
                nt.links.new(tex.outputs["Color"], mul.inputs["B"])
                nt.links.new(mul.outputs["Result"], out.inputs["Surface"])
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
                nt.links.new(mul.outputs["Result"], out.inputs["Surface"])
            else:
                nt.links.new(ramp.outputs["Color"], out.inputs["Surface"])

        if use_outlines and not any(tok in obj.name for tok in skip_outline):
            th = 0.0095 * scale * (1.12 if "HeadMesh" in obj.name else 0.92)
            v29._apply_ink_outline(obj, thickness=th, ink_mat=ink_mat)


def _pose_world_z_bounds(actor_pose: dict, scale: float) -> tuple:
    """Actual animated vertical bounding box (z_min, z_max) across all skeleton joints."""
    zs = []
    for k in ("root", "hip", "spine", "chest", "neck", "head"):
        if k in actor_pose:
            zs.append(float(actor_pose[k][2]))
    for limb_k in ("arms", "legs"):
        for limb in actor_pose.get(limb_k, ()):
            for joint in limb:
                zs.append(float(joint[2]))
    if not zs:
        return 0.0, 1.8 * scale
    z_min = max(0.0, min(zs) - 0.12 * scale)
    z_max = max(zs) + 0.42 * scale
    return z_min, max(z_min + 0.8 * scale, z_max)


def _frame_camera_bbox_safe(pos: Vector, tgt: Vector, actor_pose: dict, scale: float, stype: str, base_lens: float = 36.0) -> tuple:
    """Pull camera back / widen lens using the ACTUAL animated skeleton bounding box."""
    if stype in ("extreme_closeup", "reaction_closeup"):
        return pos, tgt, base_lens
    ft_bot, hd_top = _pose_world_z_bounds(actor_pose, scale)
    char_h = max(0.8, hd_top - ft_bot)
    mid_z = 0.5 * (ft_bot + hd_top)
    new_tgt = Vector((tgt.x, tgt.y, mid_z if stype in ("low_angle_track", "wide_est", "escape_wide") else tgt.z))
    vec = pos - new_tgt
    dist = max(0.5, vec.length)
    # 16:9 sensor height 20.25mm / width 36mm: keep full bbox inside ~72% vertical safe frame
    req_dist = (char_h * 0.56) / (0.68 * (10.125 / max(18.0, base_lens)))
    if stype in ("low_angle_track", "wide_est", "escape_wide") and dist < req_dist:
        pos = new_tgt + vec.normalized() * req_dist
        pos.z = max(0.75, pos.z)
    lens = min(base_lens, 32.0) if stype == "low_angle_track" else base_lens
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
    active_renderer = "BLENDER_EEVEE_NEXT" if requested == "eevee" else "CYCLES"
    try:
        scene.render.engine = active_renderer
    except Exception:
        active_renderer = "CYCLES"
        scene.render.engine = active_renderer

    if active_renderer == "BLENDER_EEVEE_NEXT":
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
        v292._reposition_railway_gantries()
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
        if active_renderer == "BLENDER_EEVEE_NEXT":
            _apply_textured_cel_shading_v29_3(ch, fabric_tex_path=fabric_tex, use_outlines=use_outlines, scale=sc_p)
        elif use_outlines:
            v29._apply_cel_shading_v29_1(ch)
            v29._apply_character_outlines_v29(ch, scale=sc_p)
        chars.append(ch)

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
        damped_pos = (pos_v.x, pos_v.y, pos_v.z)
        prev_pos, prev_tgt, prev_shot_idx = damped_pos, damped_tgt, shot_idx

        cam_data.lens = max(18.0, base_lens * lens_scale)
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
