#!/usr/bin/env python3
"""AI Cartoon Studio V27 — Natural Motion & Cinematic Perfection Engine & CLI.

Integrates:
- Continuous 120 Hz acceleration-limited trajectory (v27_trajectory.py) directly
  into production frame generation (validated 4.20 m/s^2 peak acceleration).
- Non-locomotion action compatibility (talk, kick, punch, block, jump, celebrate, stagger)
  anchored at the trajectory's exact continuous (x, y, yaw) with bone-length-preserving blends.
- Consistent quality-preset defaults (draft: 640x360@24 s=4, preview: 1280x720@30 s=12,
  production: 1920x1080@30 s=16 w/ Intel OIDN when available).
- Frame-level lossless PNG recovery: detects completed/missing/corrupted frames and resumes.
- Source-code-aware cache invalidation including v27_trajectory.py.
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
from pathlib import Path
from fractions import Fraction
from typing import Dict, List, Optional, Tuple

import numpy as np
from PIL import Image

from v23_episode import _asset_fingerprint, draw_kinetic_caption, smooth, swept_segment_sphere_hit
from v23_profiles import get_profile, profile_collision_volumes
from v24_audio import detect_audio_stack, mix_scene_audio_from_bundle, synth_dialogue_once
from v25_engine import QUALITY_PRESETS, _serialize_pose, find_blender, get_blender_version
from v25_motion import blend_poses_v25
from v26_motion import apply_secondary_motion_v26, layer_upper_body_v26, measure_temporal_smoothness
from v27_motion import compute_segment_states_v27, evaluate_actor_timeline_v27
from v27_pacing import compile_narration_shots_v27
from v27_trajectory import REF_SPEEDS, build_continuous_trajectory_v27, sample_trajectory_pose_v27

V27_VERSION = "v27.2"
_REPO_ROOT = Path(__file__).resolve().parent

# Consistent quality-dependent defaults shared across CLI, engine, worker & docs
QUALITY_DEFAULTS_V27: Dict[str, dict] = {
    "draft":      {"width": 640,  "height": 360,  "fps": 24, "samples": 4,  "adaptive_threshold": 0.05},
    "preview":    {"width": 1280, "height": 720,  "fps": 30, "samples": 12, "adaptive_threshold": 0.03},
    "production": {"width": 1920, "height": 1080, "fps": 30, "samples": 16, "adaptive_threshold": 0.025},
}

_TRAJ_ACTIONS = set(REF_SPEEDS.keys()) | {"idle", "idle_calm", "stand"}
_UPPER_ACTIONS = {"talk", "point", "guard", "block", "punch", "celebrate", "stagger"}


def _anchor_specialized_pose(pose: dict, root: np.ndarray) -> dict:
    """Translate the whole skeleton, not just its root, into trajectory space."""
    out = dict(pose)
    shift = root - pose["root"]
    for key in ("root", "hip", "spine", "chest", "neck", "head"):
        out[key] = pose[key] + shift
    for key in ("arms", "legs"):
        out[key] = [tuple(joint + shift for joint in limb) for limb in pose[key]]
    return out


def _source_hashes_v27() -> Dict[str, str]:
    tracked = (
        "v27_engine.py", "v27_trajectory.py", "v27_motion.py", "v27_camera.py",
        "v27_pacing.py", "v27_blender_worker.py",
        "v26_motion.py", "v26_blender_worker.py",
        "v25_motion.py", "v25_blender_worker.py",
        "v24_audio.py", "v23_profiles.py", "v22_characters.py",
    )
    return {n: hashlib.sha256((_REPO_ROOT / n).read_bytes()).hexdigest()[:16] for n in tracked if (_REPO_ROOT / n).is_file()}


def cache_key_v27(scene: dict, quality: str, config: Optional[dict] = None) -> str:
    assets = {k: _asset_fingerprint(str(scene[k])) for k in ("bg_image", "char_image", "glb_path", "music_file") if scene.get(k)}
    astack = detect_audio_stack()
    width, height, fps = QUALITY_PRESETS.get(quality, (0, 0, 0))
    payload = {
        "v": V27_VERSION,
        "renderer_version": get_blender_version(),
        "source_hashes": _source_hashes_v27(),
        "quality": quality,
        "resolution": [width, height],
        "fps": fps,
        "assets": assets,
        "audio": {"voice": astack["voice_engine"], "lipsync": astack["lipsync_engine"]},
        "config": config or {},
        "scene": scene,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()[:20]


def is_valid_png_frame(path: Path, min_bytes: int = 1, expected_size: Optional[Tuple[int, int]] = None) -> bool:
    """Return True iff path exists, exceeds min_bytes, and decodes cleanly as a PNG image."""
    if not path.is_file() or path.stat().st_size < min_bytes:
        return False
    try:
        with Image.open(path) as im:
            if im.format != "PNG" or (expected_size is not None and im.size != expected_size):
                return False
            im.verify()
        return True
    except Exception:
        return False


def detect_frame_recovery_status(frames_dir: Path, total_frames: int, expected_size: Optional[Tuple[int, int]] = None) -> Tuple[List[int], List[int]]:
    """Return (valid_frame_indices_1based, missing_or_corrupt_indices_1based)."""
    valid: List[int] = []
    missing: List[int] = []
    for bf in range(1, total_frames + 1):
        fp = frames_dir / f"frame_{bf:04d}.png"
        if is_valid_png_frame(fp, expected_size=expected_size):
            valid.append(bf)
        else:
            missing.append(bf)
    return valid, missing


def _solve_scene_motion_v27(scene: dict, total_frames: int, fps: int, dialogue: List[dict], mouth_tracks: Dict[str, List[str]]):
    """Solve full-scene character motion using continuous 120 Hz trajectories (v27_trajectory.py)."""
    cast_specs = scene.get("cast", [{"name": "max", "x": 0.0, "y": 0.0, "yaw": 0.0, "action": "idle"}])
    profiles = [get_profile(c["name"]) for c in cast_specs]
    duration = total_frames / float(fps)

    trajectories = []
    actor_states = []
    for ci, cdef in enumerate(cast_specs):
        tl = cdef.get("timeline") or [{"action": str(cdef.get("action", "idle")), "start": 0.0, "end": duration}]
        sx = float(cdef.get("x", 0.0))
        sy = float(cdef.get("y", 0.0))
        syaw = float(cdef.get("yaw", 0.0))
        max_accel = float(cdef.get("max_accel", 4.2))
        trajectories.append(build_continuous_trajectory_v27(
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
        for ci, cdef in enumerate(cast_specs):
            prof = profiles[ci]
            traj = trajectories[ci]
            ev_sp = next((e for e in dialogue if e["speaker"] == prof.id and e["start"] <= t <= e["start"] + e["actual_duration"]), None)
            m_tr = mouth_tracks.get(prof.id, [])
            m_code = m_tr[fi] if fi < len(m_tr) else "X"
            expr = str(cdef.get("expression", prof.default_expression))
            enable_sec = bool(cdef.get("enable_secondary", True))

            imp_r = None
            for col in reversed(collisions):
                age = t - col["time"]
                if col["defender"] == ci and 0.0 <= age < 0.40:
                    imp_r = {"impulse": smooth(age / 0.06) * (1.0 - smooth((age - 0.07) / 0.33)), "blocked": col["blocked"]}
                    break

            # Always sample the continuous 120 Hz trajectory for locomotion/idle/persistence
            traj_pose = sample_trajectory_pose_v27(
                traj, prof, t, expression=expr, mouth_shape=m_code,
                is_speaking=bool(ev_sp), phase_offset=ci * 1.15,
            )
            cur_act = str(traj_pose.get("action", "idle"))
            # The trajectory is the sole source of world-space position. The
            # legacy action solver uses different segment endpoints, so its
            # skeleton must never replace the trajectory root directly.
            pose = traj_pose
            if cur_act not in _TRAJ_ACTIONS or imp_r is not None:
                states = actor_states[ci]
                active = next((st for st in states if st["start"] <= t <= st["end"]), states[-1])
                spec_pose = evaluate_actor_timeline_v27(
                    prof, states, t, expr, m_code, bool(ev_sp), ci * 1.15, imp_r,
                    blend_sec=0.0, enable_secondary=False,
                )
                spec_pose = _anchor_specialized_pose(spec_pose, traj_pose["root"])
                if cur_act in _TRAJ_ACTIONS:
                    # Contact reaction adds upper-body recoil without teleporting
                    # the planted feet or resetting the locomotion trajectory.
                    weight = float(imp_r["impulse"])
                else:
                    edge = 0.16
                    weight = max(0.0, min(1.0, (t - active["start"]) / edge,
                                          (active["end"] - t) / edge))
                if cur_act in _UPPER_ACTIONS or cur_act in _TRAJ_ACTIONS:
                    pose = layer_upper_body_v26(traj_pose, spec_pose, prof, weight)
                elif weight >= 1.0:
                    pose = spec_pose
                elif weight > 0.0:
                    pose = blend_poses_v25(traj_pose, spec_pose, weight, profile=prof)
                pose = dict(pose)
                pose["action"] = cur_act
                pose["strike_active"] = bool(weight > 0.5 and spec_pose.get("strike_active"))
                pose["is_blocking"] = bool(weight > 0.5 and spec_pose.get("is_blocking"))
            if enable_sec:
                pose = apply_secondary_motion_v26(pose, prof, t, phase_offset=ci * 1.15)

            if pose.get("foot_planted_event") and (not footsteps or t - footsteps[-1] > 0.25):
                footsteps.append(t)
            cp.append(pose)

        if len(cp) >= 2:
            for ai, di in ((0, 1), (1, 0)):
                ap = cp[ai]
                if not ap.get("strike_active"):
                    prev_pts.pop(ai, None); continue
                av = profile_collision_volumes(ap, profiles[ai])
                dv = profile_collision_volumes(cp[di], profiles[di])
                sp_n = "right_foot" if ap["action"] in ("kick", "flying_kick") else "right_hand"
                cur_pt = av[sp_n][0]; prev_pt = prev_pts.get(ai, cur_pt); prev_pts[ai] = cur_pt
                key = (ai, ap["action"], int(t * 2))
                if key in hit_seen:
                    continue
                tgts = ["left_forearm", "right_forearm", "torso"] if cp[di]["is_blocking"] else ["torso", "head"]
                for tp in tgts:
                    hit, hpt = swept_segment_sphere_hit(prev_pt, cur_pt, dv[tp][0], av[sp_n][1] + dv[tp][1] + 0.14)
                    if hit:
                        blocked = tp.endswith("forearm")
                        collisions.append({"frame": fi, "time": t, "attacker": ai, "defender": di, "point": hpt.tolist(), "blocked": blocked, "strength": 0.72 if blocked else 1.28})
                        hit_seen.add(key)
                        break
        poses_all.append(cp)

    return profiles, poses_all, collisions, footsteps


def render_scene_v27(
    scene: dict,
    out_mp4: Path,
    quality: str = "preview",
    cache_dir: Optional[Path] = None,
    force_rebuild: bool = False,
    samples: Optional[int] = None,
    use_dof: bool = True,
    motion_blur: bool = False,
    resume_frames: bool = True,
    adaptive_threshold: Optional[float] = None,
) -> dict:
    if not find_blender():
        raise RuntimeError("Blender 4.2+ is required for V27 Cycles rendering.")
    qd = QUALITY_DEFAULTS_V27[quality]
    width, height, fps = qd["width"], qd["height"], qd["fps"]
    eff_samples = int(samples) if samples is not None else int(qd["samples"])
    eff_thresh = float(adaptive_threshold if adaptive_threshold is not None else qd["adaptive_threshold"])
    if eff_samples < 1 or not 0.0 < eff_thresh <= 1.0:
        raise ValueError("samples must be positive and adaptive threshold must be in (0, 1]")

    cfg = {"samples": eff_samples, "adaptive_threshold": eff_thresh, "use_dof": use_dof, "motion_blur": motion_blur}
    ckey = cache_key_v27(scene, quality, cfg)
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

    # Use persistent per-key frame cache when cache_dir is provided (enables crash/interruption resume!)
    persistent_frames = (cache_dir / f"frames_{ckey}") if (cache_dir and resume_frames) else None
    if persistent_frames:
        persistent_frames.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="v27-sc-") as tmp:
        td = Path(tmp)
        bundle = synth_dialogue_once(scene, fps, td)
        duration = bundle["duration"]
        total_frames = bundle["total_frames"]
        dialogue = bundle["dialogue"]
        mouth_tracks = bundle["mouth_tracks"]

        profiles, poses_all, collisions, footsteps = _solve_scene_motion_v27(scene, total_frames, fps, dialogue, mouth_tracks)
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
                "environment": env_name, "grade": grade,
                "frames_prefix": str(frames_dir / "frame_"),
                "render_frames": missing_before,
                "profiles": [pf.to_dict() for pf in profiles],
                "shots": shots,
                "poses_per_frame": [[_serialize_pose(p) for p in cp] for cp in poses_all],
            }
            job_json = td / "blender_job.json"
            job_json.write_text(json.dumps(job), encoding="utf-8")
            worker_py = _REPO_ROOT / "v27_blender_worker.py"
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
        # Gentle fallback rather than claiming that an OIDN-less build is
        # denoised by Cycles. This reduces grain but is not equivalent to OIDN.
        fallback_filter = ["-vf", "hqdn3d=1.5:1.5:2:2"] if denoiser == "unavailable" else []
        black_frames = 0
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
                if float(rgb.mean()) < 4.0:
                    black_frames += 1
                ev_now = next((e for e in dialogue if e["start"] - 0.06 <= t <= e["start"] + e["actual_duration"] + 0.16), None)
                if ev_now:
                    rgb = draw_kinetic_caption(rgb, ev_now["text"], ev_now["speaker"], (t - ev_now["start"]) / max(0.3, ev_now["actual_duration"]))
                proc.stdin.write(rgb.tobytes())
        finally:
            proc.stdin.close()
            returncode = proc.wait()
        if returncode:
            raise subprocess.CalledProcessError(returncode, cmd)
        # Do not report a planned frame count as a verified export.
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
        "id": scene.get("id", "v27_scene"),
        "version": V27_VERSION,
        "motion_engine": "v27_trajectory_120hz",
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
        cache_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(out_mp4, cache_dir / f"{ckey}.mp4")
        (cache_dir / f"{ckey}.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta


def main():
    ap = argparse.ArgumentParser(description="AI Cartoon Studio V27 CLI")
    ap.add_argument("--story", required=True, help="Scene JSON path")
    ap.add_argument("--quality", choices=list(QUALITY_DEFAULTS_V27.keys()), default="preview")
    ap.add_argument("--samples", type=int, default=None, help="Override preset sample count (draft=4, preview=12, production=16)")
    ap.add_argument("--adaptive-threshold", type=float, default=None, help="Override quality preset adaptive sampling threshold")
    ap.add_argument("--out-dir", default="v27_outputs")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--no-dof", action="store_true")
    ap.add_argument("--motion-blur", action="store_true")
    ap.add_argument("--no-resume", action="store_true")
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    scene = json.loads(Path(args.story).read_text(encoding="utf-8"))
    out_mp4 = out_dir / f"{scene.get('id', 'v27_video')}.mp4"
    meta = render_scene_v27(
        scene, out_mp4, quality=args.quality, cache_dir=out_dir / ".cache_v27",
        force_rebuild=args.force, samples=args.samples,
        use_dof=not args.no_dof, motion_blur=args.motion_blur,
        resume_frames=not args.no_resume, adaptive_threshold=args.adaptive_threshold,
    )
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
