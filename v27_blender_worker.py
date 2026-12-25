"""AI Cartoon Studio V27 — Blender 4.x Cycles CPU Worker (Collision-Aware Camera & Time-Based Damping).

Reuses V26's textured PBR rigs, 3-point lighting, AgX color management, DoF, and V25's
0.001 cm evaluated armature solver, while fixing:
- Frame-rate-independent exponential camera damping (alpha = 1 - exp(-dt / tau)).
- Zero interpolation across intentional hard cuts.
- Environment wall/floor bounds clamping & character-head occlusion avoidance.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import v25_blender_worker as v25
import v26_blender_worker as v26
from v27_camera import avoid_character_occlusion, clamp_camera_to_env, damp_camera_state


def main():
    argv = sys.argv
    if "--" not in argv:
        raise SystemExit("Usage: blender --background --python v27_blender_worker.py -- --job job.json")
    job_path = argv[argv.index("--") + 2]
    job = json.loads(Path(job_path).read_text(encoding="utf-8"))

    v25._clear_scene()
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = int(job.get("samples", 16))
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = float(job.get("adaptive_threshold", 0.025))
    scene.cycles.sample_clamp_direct = 10.0
    scene.cycles.sample_clamp_indirect = 5.0
    scene.render.use_persistent_data = True
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.render.use_motion_blur = bool(job.get("motion_blur", False))
    scene.render.motion_blur_shutter = 0.25
    # Cycles exposes this enum dynamically. Assigning it directly is more
    # reliable than reading static RNA enum_items, which can be empty.
    try:
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
        scene.cycles.use_denoising = True
        denoiser = "OPENIMAGEDENOISE"
    except (TypeError, ValueError, RuntimeError):
        scene.cycles.use_denoising = False
        denoiser = "unavailable"
        print("WARNING: Intel OIDN is unavailable in this Blender build; output may be grainy.", file=sys.stderr)
    Path(job["frames_prefix"]).parent.joinpath("render_info.json").write_text(
        json.dumps({"denoiser": denoiser}), encoding="utf-8"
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
        try:
            scene.view_settings.view_transform = "Filmic"
        except Exception:
            pass

    env_name = job.get("environment", "rooftop")
    v26._build_environment_v26(env_name, job.get("grade", "sunset"))
    collision_tree = v25.build_environment_collision_tree()

    rest_frames = job["poses_per_frame"][0]
    chars = []
    for ci, prof in enumerate(job["profiles"]):
        if prof.get("glb_path") and Path(prof["glb_path"]).is_file():
            chars.append(v25._import_and_retarget_glb_character(prof["glb_path"], prof))
        else:
            chars.append(v26._create_rigged_character_v26(prof, rest_frames[ci], ci))

    cam_data = bpy.data.cameras.new("MainCam")
    cam_data.lens = 40.0
    cam_data.clip_start = 0.08
    cam_data.dof.use_dof = bool(job.get("use_dof", True))
    cam_data.dof.aperture_fstop = float(job.get("fstop", 8.0))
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
        # Re-validate actual BVH geometry clearance AFTER damping so damped path never clips a wall!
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
