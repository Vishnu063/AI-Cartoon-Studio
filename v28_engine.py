#!/usr/bin/env python3
"""AI Cartoon Studio V28 — Animation Realism & Cinematic Quality Engine & CLI.

Builds directly on V27.2 (preserving all working features & caching) while upgrading:
- Motion solver: v28_motion.py (upright walk/run/sprint, true flight phase,
  3D heel-to-toe foot pitch, 4-phase combat choreography + limb clearance guards).
- Blender worker: v28_blender_worker.py (satin non-mirror head, skinned shoulder/hip
  blend caps, curved drawstrings, fabric fold modulation, multi-tone PBR materials,
  enhanced environments, balanced 3-point lighting, reliable OIDN detection).
- Strictly 16:9 widescreen production default: 1920x1080 @ 30 FPS constant frame rate.
- Frame-level lossless PNG recovery + exact ffprobe output verification.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import resource
import shutil
import subprocess
import tempfile
import time
from fractions import Fraction
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
from PIL import Image

from v23_episode import _asset_fingerprint, draw_kinetic_caption, smooth, swept_segment_sphere_hit
from v23_profiles import get_profile, profile_collision_volumes
from v24_audio import detect_audio_stack, mix_scene_audio_from_bundle, synth_dialogue_once
from v25_engine import _serialize_pose, find_blender, get_blender_version
from v25_motion import blend_poses_v25
from v26_motion import apply_secondary_motion_v26, layer_upper_body_v26, measure_temporal_smoothness
from v27_engine import (
    _anchor_specialized_pose,
    detect_frame_recovery_status,
)
from v27_motion import compute_segment_states_v27, evaluate_actor_timeline_v27
from v27_pacing import compile_narration_shots_v27
from v27_trajectory import REF_SPEEDS
from v28_motion import (
    V28_COMBAT_ACTIONS,
    apply_combat_pose_v28,
    build_continuous_trajectory_v28,
    sample_trajectory_pose_v28,
)

V28_VERSION = "v28.0"
_REPO_ROOT = Path(__file__).resolve().parent

QUALITY_DEFAULTS_V28: Dict[str, dict] = {
    "draft":      {"width": 640,  "height": 360,  "fps": 24, "samples": 4,  "adaptive_threshold": 0.05},
    "preview":    {"width": 1280, "height": 720,  "fps": 30, "samples": 8,  "adaptive_threshold": 0.04},
    "production": {"width": 1920, "height": 1080, "fps": 30, "samples": 16, "adaptive_threshold": 0.025},
}

_TRAJ_ACTIONS = set(REF_SPEEDS.keys()) | {"idle", "idle_calm", "stand"}
_UPPER_ACTIONS = {"talk", "point", "guard", "celebrate"}


def _source_hashes_v28() -> Dict[str, str]:
    tracked = (
        "v28_engine.py", "v28_motion.py", "v28_blender_worker.py",
        "v27_engine.py", "v27_trajectory.py", "v27_motion.py", "v27_camera.py",
        "v27_pacing.py", "v26_motion.py", "v26_blender_worker.py",
        "v25_motion.py", "v25_blender_worker.py",
        "v24_audio.py", "v23_profiles.py", "v22_characters.py",
    )
    return {n: hashlib.sha256((_REPO_ROOT / n).read_bytes()).hexdigest()[:16] for n in tracked if (_REPO_ROOT / n).is_file()}


def cache_key_v28(scene: dict, quality: str, config: Optional[dict] = None) -> str:
    assets = {k: _asset_fingerprint(str(scene[k])) for k in ("bg_image", "char_image", "glb_path", "music_file") if scene.get(k)}
    astack = detect_audio_stack()
    qd = QUALITY_DEFAULTS_V28[quality]
    payload = {
        "v": V28_VERSION,
        "renderer_version": get_blender_version(),
        "source_hashes": _source_hashes_v28(),
        "quality": quality,
        "resolution": [qd["width"], qd["height"]],
        "fps": qd["fps"],
        "assets": assets,
        "audio": {"voice": astack["voice_engine"], "lipsync": astack["lipsync_engine"]},
        "config": config or {},
        "scene": scene,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()[:20]


def _solve_scene_motion_v28(scene: dict, total_frames: int, fps: int, dialogue: List[dict], mouth_tracks: Dict[str, List[str]]):
    """Solve full-scene character motion with V28 upright locomotion, flight phase & 4-phase combat."""
    cast_specs = scene.get("cast", [{"name": "max", "x": 0.0, "y": 0.0, "yaw": 0.0, "action": "idle"}])
    profiles = [get_profile(c["name"]) for c in cast_specs]
    duration = total_frames / float(fps)

    trajectories = []
    timelines = []
    actor_states = []
    for ci, cdef in enumerate(cast_specs):
        tl = cdef.get("timeline") or [{"action": str(cdef.get("action", "idle")), "start": 0.0, "end": duration}]
        timelines.append(tl)
        sx = float(cdef.get("x", 0.0))
        sy = float(cdef.get("y", 0.0))
        syaw = float(cdef.get("yaw", 0.0))
        max_accel = float(cdef.get("max_accel", 4.6))
        trajectories.append(build_continuous_trajectory_v28(
            tl, duration=duration, start_x=sx, start_y=sy, start_yaw=syaw,
            scale=profiles[ci].scale, max_accel=max_accel,
        ))
        actor_states.append(compute_segment_states_v27(
            tl, sx, sy, syaw, scale=profiles[ci].scale, walk_range=cdef.get("walk_range"),
        ))

    poses_all: List[List[dict]] = []
    collisions: List[dict] = []
    footsteps: List[float] = []
    prev_pts: Dict[int, np.ndarray] = {}
    hit_seen = set()

    for fi in range(total_frames):
        t = fi / float(fps)
        cp: List[dict] = []
        # First pass: sample trajectory roots so combat poses know opponent position
        base_poses = []
        for ci, cdef in enumerate(cast_specs):
            prof = profiles[ci]
            ev_sp = next((e for e in dialogue if e["speaker"] == prof.id and e["start"] <= t <= e["start"] + e["actual_duration"]), None)
            m_tr = mouth_tracks.get(prof.id, [])
            m_code = m_tr[fi] if fi < len(m_tr) else "X"
            expr = str(cdef.get("expression", prof.default_expression))
            base_poses.append((
                sample_trajectory_pose_v28(
                    trajectories[ci], prof, t, expression=expr, mouth_shape=m_code,
                    is_speaking=bool(ev_sp), phase_offset=ci * 1.15,
                ),
                ev_sp, m_code, expr,
            ))

        for ci, cdef in enumerate(cast_specs):
            prof = profiles[ci]
            traj_pose, ev_sp, m_code, expr = base_poses[ci]
            enable_sec = bool(cdef.get("enable_secondary", True))
            cur_act = str(traj_pose.get("action", "idle"))
            opp_root = base_poses[1 - ci][0]["root"] if len(base_poses) >= 2 else None

            # Check active impact reaction from collision event
            imp_r = None
            for col in reversed(collisions):
                age = t - col["time"]
                if col["defender"] == ci and 0.0 <= age < 0.42:
                    imp_r = {"impulse": smooth(age / 0.06) * (1.0 - smooth((age - 0.08) / 0.34)), "blocked": col["blocked"]}
                    break

            pose = traj_pose
            tl = timelines[ci]
            active_seg = next((sg for sg in tl if float(sg["start"]) <= t <= float(sg["end"])), tl[-1])
            seg_dur = max(1e-4, float(active_seg["end"]) - float(active_seg["start"]))
            seg_u = max(0.0, min(1.0, (t - float(active_seg["start"])) / seg_dur))

            if cur_act in V28_COMBAT_ACTIONS:
                c_pose = apply_combat_pose_v28(traj_pose, prof, cur_act, seg_u, opponent_root=opp_root)
                edge = min(0.14, seg_dur * 0.25)
                weight = max(0.0, min(1.0, (t - float(active_seg["start"])) / max(edge, 1e-4), (float(active_seg["end"]) - t) / max(edge, 1e-4)))
                pose = c_pose if weight >= 0.99 else blend_poses_v25(traj_pose, c_pose, weight, profile=prof)
                pose = dict(pose)
                pose["action"] = cur_act
                pose["strike_active"] = bool(weight > 0.4 and c_pose.get("strike_active"))
                pose["is_blocking"] = bool(weight > 0.4 and c_pose.get("is_blocking"))
            elif cur_act == "turn_around":
                pose = traj_pose
            elif cur_act not in _TRAJ_ACTIONS or imp_r is not None:
                states = actor_states[ci]
                active = next((st for st in states if st["start"] <= t <= st["end"]), states[-1])
                spec_pose = evaluate_actor_timeline_v27(
                    prof, states, t, expr, m_code, bool(ev_sp), ci * 1.15, imp_r,
                    blend_sec=0.0, enable_secondary=False,
                )
                spec_pose = _anchor_specialized_pose(spec_pose, traj_pose["root"])
                if cur_act in _TRAJ_ACTIONS:
                    weight = float(imp_r["impulse"])
                else:
                    edge = 0.16
                    weight = max(0.0, min(1.0, (t - active["start"]) / edge, (active["end"] - t) / edge))
                if cur_act in _UPPER_ACTIONS or cur_act in _TRAJ_ACTIONS:
                    pose = layer_upper_body_v26(traj_pose, spec_pose, prof, weight)
                elif weight >= 1.0:
                    pose = spec_pose
                elif weight > 0.0:
                    pose = blend_poses_v25(traj_pose, spec_pose, weight, profile=prof)
                pose = dict(pose)
                pose["action"] = cur_act

            if enable_sec:
                pose = apply_secondary_motion_v26(pose, prof, t, phase_offset=ci * 1.15)
            if pose.get("foot_planted_event") and (not footsteps or t - footsteps[-1] > 0.25):
                footsteps.append(t)
            cp.append(pose)

        # Shared swept collision detection between combatants
        if len(cp) >= 2:
            for ai, di in ((0, 1), (1, 0)):
                ap = cp[ai]
                if not ap.get("strike_active"):
                    prev_pts.pop(ai, None)
                    continue
                av = profile_collision_volumes(ap, profiles[ai])
                dv = profile_collision_volumes(cp[di], profiles[di])
                sp_n = "right_foot" if ap["action"] in ("kick", "flying_kick") else "right_hand"
                cur_pt = av[sp_n][0]; prev_pt = prev_pts.get(ai, cur_pt); prev_pts[ai] = cur_pt
                key = (ai, ap["action"], int(t * 2))
                if key in hit_seen:
                    continue
                tgts = ["left_forearm", "right_forearm", "torso"] if cp[di]["is_blocking"] else ["torso", "head"]
                for tp in tgts:
                    hit, hpt = swept_segment_sphere_hit(prev_pt, cur_pt, dv[tp][0], av[sp_n][1] + dv[tp][1] + 0.16)
                    if hit:
                        blocked = tp.endswith("forearm")
                        collisions.append({"frame": fi, "time": t, "attacker": ai, "defender": di, "point": hpt.tolist(), "blocked": blocked, "strength": 0.72 if blocked else 1.28})
                        hit_seen.add(key)
                        break
        poses_all.append(cp)

    return profiles, poses_all, collisions, footsteps


def render_scene_v28(
    scene: dict,
    out_mp4: Path,
    quality: str = "production",
    cache_dir: Optional[Path] = None,
    force_rebuild: bool = False,
    samples: Optional[int] = None,
    use_dof: bool = True,
    motion_blur: bool = False,
    resume_frames: bool = True,
    adaptive_threshold: Optional[float] = None,
) -> dict:
    if not find_blender():
        raise RuntimeError("Blender 4.2+ is required for V28 Cycles rendering.")
    qd = QUALITY_DEFAULTS_V28[quality]
    width, height, fps = qd["width"], qd["height"], qd["fps"]
    eff_samples = int(samples) if samples is not None else int(qd["samples"])
    eff_thresh = float(adaptive_threshold if adaptive_threshold is not None else qd["adaptive_threshold"])
    if eff_samples < 1 or not 0.0 < eff_thresh <= 1.0:
        raise ValueError("samples must be positive and adaptive threshold must be in (0, 1]")

    cfg = {"samples": eff_samples, "adaptive_threshold": eff_thresh, "use_dof": use_dof, "motion_blur": motion_blur}
    ckey = cache_key_v28(scene, quality, cfg)
    if cache_dir and not force_rebuild:
        cache_dir.mkdir(parents=True, exist_ok=True)
        cmp4, cmeta = cache_dir / f"{ckey}.mp4", cache_dir / f"{ckey}.json"
        if cmp4.is_file() and cmeta.is_file():
            shutil.copy2(cmp4, out_mp4)
            meta = json.loads(cmeta.read_text(encoding="utf-8"))
            meta["cache_hit"] = True
            return meta

    t0 = time.perf_counter()
    env_name = str(scene.get("environment", "rooftop"))
    grade = str(scene.get("grade", "sunset"))
    mood = str(scene.get("mood", "epic"))

    persistent_frames = (cache_dir / f"frames_{ckey}") if (cache_dir and resume_frames) else None
    if persistent_frames:
        persistent_frames.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="v28-sc-") as tmp:
        td = Path(tmp)
        bundle = synth_dialogue_once(scene, fps, td)
        duration = bundle["duration"]
        total_frames = bundle["total_frames"]
        dialogue = bundle["dialogue"]
        mouth_tracks = bundle["mouth_tracks"]

        profiles, poses_all, collisions, footsteps = _solve_scene_motion_v28(scene, total_frames, fps, dialogue, mouth_tracks)
        shots = scene.get("shots") or compile_narration_shots_v27(duration, dialogue, [p.id for p in profiles], collisions)
        audio_out = mix_scene_audio_from_bundle(bundle, scene, td, collisions=collisions, footsteps=footsteps, mood=mood)

        frames_dir = persistent_frames if persistent_frames else (td / "bframes")
        frames_dir.mkdir(parents=True, exist_ok=True)

        if force_rebuild and persistent_frames:
            for old_f in frames_dir.glob("frame_*.png"):
                old_f.unlink()

        valid_before, missing_before = detect_frame_recovery_status(frames_dir, total_frames, (width, height))
        if missing_before:
            job = {
                "width": width, "height": height, "fps": fps,
                "samples": eff_samples, "adaptive_threshold": eff_thresh,
                "use_dof": use_dof, "motion_blur": motion_blur,
                "fstop": float(scene.get("fstop", 9.0)),
                "exposure": float(scene.get("exposure", 0.0)),
                "environment": env_name, "grade": grade,
                "frames_prefix": str(frames_dir / "frame_"),
                "render_frames": missing_before,
                "profiles": [pf.to_dict() for pf in profiles],
                "shots": shots,
                "poses_per_frame": [[_serialize_pose(p) for p in cp] for cp in poses_all],
            }
            job_json = td / "blender_job.json"
            job_json.write_text(json.dumps(job), encoding="utf-8")
            worker_py = _REPO_ROOT / "v28_blender_worker.py"
            subprocess.run(
                [find_blender(), "--background", "--python-exit-code", "1", "--python", str(worker_py), "--", "--job", str(job_json)],
                check=True,
                stdout=subprocess.DEVNULL,
            )

        out_frames = [frames_dir / f"frame_{bf:04d}.png" for bf in range(1, total_frames + 1)]
        _, still_missing = detect_frame_recovery_status(frames_dir, total_frames, (width, height))
        if still_missing:
            raise RuntimeError(f"Missing or invalid rendered frames: {still_missing[:10]}")

        info_path = frames_dir / "render_info.json"
        denoiser = json.loads(info_path.read_text(encoding="utf-8")).get("denoiser", "unknown") if info_path.is_file() else "unknown"
        fallback_filter = ["-vf", "hqdn3d=1.4:1.4:2:2"] if denoiser == "unavailable" else []
        black_frames = 0
        mean_luma_diffs = []
        prev_mean = None

        cmd = [
            "ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
            "-s", f"{width}x{height}", "-r", str(fps), "-i", "-", "-i", str(audio_out["wav_path"]),
            *fallback_filter, "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-af", "apad", "-frames:v", str(total_frames), "-t", f"{total_frames / fps:.9f}", "-shortest", "-movflags", "+faststart", str(out_mp4),
        ]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        try:
            for fi, fp in enumerate(out_frames):
                t = fi / float(fps)
                rgb = np.asarray(Image.open(fp).convert("RGB"), dtype=np.uint8)
                cur_mean = float(rgb.mean())
                if cur_mean < 4.0:
                    black_frames += 1
                if prev_mean is not None:
                    mean_luma_diffs.append(abs(cur_mean - prev_mean))
                prev_mean = cur_mean
                ev_now = next((e for e in dialogue if e["start"] - 0.06 <= t <= e["start"] + e["actual_duration"] + 0.16), None)
                if ev_now:
                    rgb = draw_kinetic_caption(rgb, ev_now["text"], ev_now["speaker"], (t - ev_now["start"]) / max(0.3, ev_now["actual_duration"]))
                proc.stdin.write(rgb.tobytes())
        finally:
            proc.stdin.close()
            returncode = proc.wait()
        if returncode:
            raise subprocess.CalledProcessError(returncode, cmd)

        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames",
             "-show_entries", "stream=width,height,avg_frame_rate,nb_read_frames:format=duration",
             "-of", "json", str(out_mp4)], check=True, capture_output=True, text=True,
        )
        probe_data = json.loads(probe.stdout)
        stream = probe_data["streams"][0]
        if (int(stream["width"]), int(stream["height"])) != (width, height) or Fraction(stream["avg_frame_rate"]) != fps or int(stream["nb_read_frames"]) != total_frames:
            raise RuntimeError(f"Export verification failed: {stream}; expected {width}x{height}@{fps}, {total_frames} frames")
        if abs(float(probe_data["format"]["duration"]) - total_frames / fps) > 1.0 / fps:
            raise RuntimeError(f"Export container duration mismatch: {probe_data['format']['duration']} seconds")

        smooth_metrics = measure_temporal_smoothness([cp[0] for cp in poses_all], fps, profiles[0])

    dt = time.perf_counter() - t0
    peak_rss_mb = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1024.0
    meta = {
        "id": scene.get("id", "v28_scene"),
        "version": V28_VERSION,
        "motion_engine": "v28_realism_120hz",
        "renderer": "blender",
        "blender_version": get_blender_version(),
        "quality": quality,
        "samples": eff_samples,
        "adaptive_threshold": eff_thresh,
        "denoising": "ffmpeg_hqdn3d" if fallback_filter else denoiser,
        "resolution": f"{width}x{height}",
        "fps": fps,
        "duration": round(duration, 3),
        "frames": total_frames,
        "frames_reused": len(valid_before),
        "frames_rendered": len(missing_before),
        "shots": len(shots),
        "avg_shot_sec": round(duration / max(1, len(shots)), 2),
        "black_frames": black_frames,
        "mean_luma_step": round(float(np.mean(mean_luma_diffs)), 3) if mean_luma_diffs else 0.0,
        "collisions": len(collisions),
        "synth_calls": bundle["synth_calls"],
        "voice_engines": sorted({e.get("voice_engine", e.get("engine", "unknown")) for e in dialogue}),
        "lipsync_engines": sorted({e.get("lipsync_engine", e.get("lipsync", "unknown")) for e in dialogue}),
        "smoothness": smooth_metrics,
        "cache_key": ckey,
        "cache_hit": False,
        "render_seconds": round(dt, 2),
        "peak_rss_mb": round(peak_rss_mb, 1),
        "size_bytes": out_mp4.stat().st_size,
    }
    if cache_dir:
        shutil.copy2(out_mp4, cache_dir / f"{ckey}.mp4")
        (cache_dir / f"{ckey}.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta


def main():
    ap = argparse.ArgumentParser(description="AI Cartoon Studio V28 — Animation Realism & Cinematic Quality CLI")
    ap.add_argument("--story", required=True, help="Scene JSON path")
    ap.add_argument("--quality", choices=list(QUALITY_DEFAULTS_V28.keys()), default="production")
    ap.add_argument("--samples", type=int, default=None, help="Override Cycles samples per frame")
    ap.add_argument("--adaptive-threshold", type=float, default=None)
    ap.add_argument("--out-dir", default="v28_outputs")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--no-resume", action="store_true")
    ap.add_argument("--motion-blur", action="store_true")
    args = ap.parse_args()

    story = json.loads(Path(args.story).read_text(encoding="utf-8"))
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    cache_dir = out_dir / ".cache_v28"
    out_mp4 = out_dir / f"{story.get('id', 'v28_scene')}.mp4"
    meta = render_scene_v28(
        story, out_mp4, quality=args.quality, cache_dir=cache_dir,
        force_rebuild=args.force, samples=args.samples,
        motion_blur=args.motion_blur, resume_frames=not args.no_resume,
        adaptive_threshold=args.adaptive_threshold,
    )
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
