"""AI Cartoon Studio V29.4 — Final Production Quality Blender Worker.

Extends V29.3 cleanly with:
1. Cinematic 3-point lighting rig (warm golden key SUN, cool sky FILL area, crisp RIM backlight).
2. Multi-tier layered railway skyline: rooftop HVAC/water-tower architecture, distant atmospheric
   skyline haze silhouettes, and foreground trackside safety bollards for true 3-layer depth.
3. Full V29.3 verified fixes preserved: zero-clipping flared hoodie/tapered thigh geometry,
   organic Fresnel-feathered dust clouds, irregular wavy cyan plasma shockwave/core,
   UV/alpha-preserving directional 3-tone cel shading, NDC bbox framing with reaction_closeup
   headroom, widened gantry arches (x=-16.5/9.5), exact debris dimensions, and fast
   BLENDER_WORKBENCH CPU motion-preview mode.
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import v25_blender_worker as v25
import v28_blender_worker as v28
import v29_blender_worker as v29
import v29_2_blender_worker as v292
import v29_3_blender_worker as v293
from v27_camera import avoid_character_occlusion, clamp_camera_to_env, damp_camera_state


def _setup_cinematic_3point_lighting_v29_4(grade: str = "sunset"):
    """Add balanced Key + Cool Sky Fill + Rim Backlight separating characters cleanly from the set."""
    # Cool sky fill area (camera side) so shadows retain rich slate-blue readability
    if "V294_FillLight" not in bpy.data.objects:
        ld = bpy.data.lights.new("V294_FillLight", type="AREA")
        ld.shape = "RECTANGLE"
        ld.size = 10.0
        ld.size_y = 6.0
        ld.color = (0.58, 0.74, 1.0) if grade == "sunset" else (0.76, 0.86, 1.0)
        ld.energy = 140.0
        lo = bpy.data.objects.new("V294_FillLight", ld)
        bpy.context.collection.objects.link(lo)
        lo.location = (-2.5, -8.5, 4.8)
        lo.rotation_euler = (Vector((0.0, 0.0, 1.1)) - lo.location).to_track_quat("-Z", "Y").to_euler()

    # Crisp rim backlight (behind/above tracks) separating black head & yellow hoodie silhouette
    if "V294_RimLight" not in bpy.data.objects:
        rd = bpy.data.lights.new("V294_RimLight", type="AREA")
        rd.shape = "RECTANGLE"
        rd.size = 14.0
        rd.size_y = 2.6
        rd.color = (1.0, 0.82, 0.56) if grade == "sunset" else (0.85, 0.92, 1.0)
        rd.energy = 320.0
        ro = bpy.data.objects.new("V294_RimLight", rd)
        bpy.context.collection.objects.link(ro)
        ro.location = (0.5, 6.2, 5.2)
        ro.rotation_euler = (Vector((0.0, 0.0, 1.1)) - ro.location).to_track_quat("-Z", "Y").to_euler()

    # Tune any existing SUN key light slightly warmer and softer for crisp directional cel bands
    for obj in bpy.data.objects:
        if obj.type == "LIGHT" and obj.data.type == "SUN":
            obj.data.energy = max(3.6, float(obj.data.energy))
            obj.data.angle = math.radians(2.2)
            if grade == "sunset":
                obj.data.color = (1.0, 0.84, 0.64)


def _upgrade_railway_environment_v29_4():
    """Add rooftop structures, distant atmospheric skyline layer, and foreground trackside bollards."""
    v293._upgrade_railway_buildings_v29_3()
    m_roof = v28._mat_pbr("V294_RoofProp", (0.19, 0.17, 0.20), roughness=0.84, bump_strength=0.0)
    m_haze = v28._mat_pbr("V294_DistantSkyline", (0.26, 0.24, 0.30), roughness=0.95, bump_strength=0.0)
    m_bollard = v28._mat_pbr("V294_Bollard", (0.88, 0.62, 0.14), roughness=0.62, bump_strength=0.0)
    m_stripe = v28._mat_pbr("V294_BollardDark", (0.10, 0.10, 0.12), roughness=0.72, bump_strength=0.0)

    # Rooftop HVAC vents & industrial water-tank silos on main building row ONLY (exclude _Win/_Parapet/_Pil)
    blds = [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("IndBld_") and o.name.count("_") == 1]
    for bi, b in enumerate(blds):
        loc = b.location
        bw, bd, bh = float(b.dimensions.x), float(b.dimensions.y), float(b.dimensions.z)
        top_z = loc.z + bh * 0.5 + 0.12
        if bi % 2 == 0:
            # HVAC rooftop unit
            v25._add_box(f"V294_HVAC_{bi}", (min(0.95, bw * 0.42), 0.72, 0.44), m_roof, (loc.x - bw * 0.16, loc.y, top_z + 0.22), bevel=0.03)
        else:
            # Rooftop cylindrical water tank on legs
            v25._add_cyl(f"V294_Tank_{bi}", 0.34, 0.85, m_roof, (loc.x + bw * 0.18, loc.y, top_z + 0.62), verts=14)
            v25._add_cyl(f"V294_TankCap_{bi}", 0.38, 0.10, m_roof, (loc.x + bw * 0.18, loc.y, top_z + 1.08), verts=14)

    # Distant atmospheric haze skyline silhouettes (creates true aerial perspective depth)
    rng = random.Random(294)
    for i in range(-8, 9):
        bh = 4.2 + rng.random() * 6.5
        bw = 2.0 + rng.random() * 1.8
        v25._add_box(
            f"V294_FarBld_{i}",
            (bw, 2.2, bh),
            m_haze,
            (i * 2.9 + rng.uniform(-0.3, 0.3), 20.5 + rng.random() * 2.6, bh * 0.5 - 0.8),
        )

    # Subtle trackside safety bollards well outside the camera corridor (far side of tracks)
    for bx in (-7.2, -2.4, 2.0, 5.8):
        v25._add_cyl(f"V294_Bollard_{bx:.1f}", 0.065, 0.58, m_bollard, (bx, 2.05, 0.29), verts=12)
        v25._add_cyl(f"V294_BollardBand_{bx:.1f}", 0.069, 0.10, m_stripe, (bx, 2.05, 0.44), verts=12)


def main():
    argv = sys.argv
    if "--" not in argv:
        raise SystemExit("Usage: blender --background --python v29_4_blender_worker.py -- --job job.json")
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
        scene.eevee.taa_render_samples = int(job.get("samples", 8))
        try:
            scene.eevee.use_shadows = True
        except Exception:
            pass
        try:
            scene.eevee.use_raytracing = False
        except Exception:
            pass
        denoiser = "eevee_taa"
    else:
        scene.cycles.device = "CPU"
        scene.cycles.samples = int(job.get("samples", 8))
        scene.cycles.use_adaptive_sampling = True
        scene.cycles.adaptive_threshold = float(job.get("adaptive_threshold", 0.03))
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
        scene.view_settings.exposure = 0.12
    except Exception:
        scene.view_settings.view_transform = "Filmic"

    env_name = job.get("environment", "railway_yard")
    grade = job.get("grade", "sunset")
    debris_objs = {}
    if env_name == "railway_yard":
        debris_objs = v29._build_railway_yard_v29(grade)
        v293._reposition_railway_gantries_v29_3()
        _upgrade_railway_environment_v29_4()
    else:
        v28._build_environment_v28(env_name, grade)

    if active_renderer != "BLENDER_WORKBENCH":
        _setup_cinematic_3point_lighting_v29_4(grade)

    tex_paths = job.get("textures") or {}
    if active_renderer == "BLENDER_EEVEE_NEXT" and tex_paths:
        v293._replace_procedural_env_materials_with_baked(tex_paths)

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
        v293._upgrade_vfx_organic_v29_3(vfx_rig)
        if vfx_data.get("debris"):
            debris_objs.update(v293._spawn_exact_debris(vfx_data["debris"][0]))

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
            v293._fix_hoodie_pelvis_clearance_v29_3(ch, scale=sc_p)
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
            v293._apply_textured_cel_shading_v29_3(ch, fabric_tex_path=fabric_tex, use_outlines=use_outlines, scale=sc_p)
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
        raw_pos, raw_tgt, base_lens = v293._frame_camera_bbox_safe(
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
                amp = 0.08 * math.exp(-p_age * 5.2)
                pos_v.x += amp * math.sin(p_age * 46.0)
                pos_v.z += amp * 0.65 * math.cos(p_age * 58.0)
        pos_v, lens_scale = v25.avoid_camera_obstruction(pos_v, tgt_v, collision_tree)
        eff_lens = max(18.0, base_lens * lens_scale)
        pos_v, tgt_v, eff_lens = v293._frame_camera_bbox_safe(
            pos_v, tgt_v, cp[target_i], float(job["profiles"][target_i].get("scale", 1.0)), stype, base_lens=eff_lens
        )
        pos_v = Vector(clamp_camera_to_env((pos_v.x, pos_v.y, pos_v.z), env_name))
        prev_pos, prev_tgt, prev_shot_idx = (pos_v.x, pos_v.y, pos_v.z), (tgt_v.x, tgt_v.y, tgt_v.z), shot_idx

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
