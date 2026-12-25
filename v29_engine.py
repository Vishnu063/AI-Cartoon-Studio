#!/usr/bin/env python3
"""AI Cartoon Studio V29 — Premium Hybrid Cinematic Animation Engine & CLI.

Combines:
- V28 universal upright locomotion, flight phase, 3D heel-to-toe pitch & 4-phase combat.
- V29 deterministic VFX & physics (v29_vfx.py): glowing energy core, radial shockwave,
  ballistic loose debris, orbiting motes, rising dust, subtle post flash & speed lines.
- V29 hybrid Blender Cycles worker (v29_blender_worker.py): clean inverted-hull ink
  outlines over detailed 3D PBR environments (incl. abandoned industrial railway yard).
- Strictly 16:9 widescreen production default: 1920x1080 @ 30 FPS (optional 60 FPS).
- Frame-level lossless PNG recovery, exact ffprobe verification & source-hash caching.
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

from v23_episode import _asset_fingerprint, draw_kinetic_caption
from v24_audio import detect_audio_stack, mix_scene_audio_from_bundle, synth_dialogue_once
from v25_engine import _serialize_pose, find_blender, get_blender_version
from v26_motion import measure_temporal_smoothness
from v27_engine import detect_frame_recovery_status
from v27_pacing import compile_narration_shots_v27
from v28_engine import _solve_scene_motion_v28
from v29_vfx import (
    composite_hybrid_vfx_v29,
    evaluate_energy_motes_v29,
    evaluate_energy_source_v29,
    evaluate_shockwave_v29,
    simulate_debris_v29,
)

V29_VERSION = "v29.1"
_REPO_ROOT = Path(__file__).resolve().parent


def validate_exported_mp4_v29(
    mp4_path: Path,
    expected_width: int,
    expected_height: int,
    expected_fps: int,
    expected_frames: int,
    require_audio: bool = False,
) -> dict:
    """Validate resolution, FPS, exact frame count, container duration & A/V sync via ffprobe."""
    if not mp4_path.is_file() or mp4_path.stat().st_size < 1024:
        raise RuntimeError(f"MP4 missing or suspiciously small: {mp4_path}")
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-count_frames",
         "-show_entries", "stream=codec_type,width,height,avg_frame_rate,nb_read_frames,duration:format=duration",
         "-of", "json", str(mp4_path)],
        check=True, capture_output=True, text=True,
    )
    data = json.loads(probe.stdout)
    streams = data.get("streams", [])
    v_streams = [s for s in streams if s.get("codec_type") == "video"]
    a_streams = [s for s in streams if s.get("codec_type") == "audio"]
    if not v_streams:
        raise RuntimeError(f"No video stream in {mp4_path}")
    vs = v_streams[0]
    w, h = int(vs["width"]), int(vs["height"])
    fps_val = Fraction(vs["avg_frame_rate"])
    n_frames = int(vs["nb_read_frames"])
    expected_dur = expected_frames / float(expected_fps)
    container_dur = float(data.get("format", {}).get("duration", 0.0))

    if (w, h) != (expected_width, expected_height) or fps_val != expected_fps or n_frames != expected_frames:
        raise RuntimeError(
            f"Export verification failed: {vs}; expected {expected_width}x{expected_height}@{expected_fps}, {expected_frames} frames"
        )
    if abs(container_dur - expected_dur) > (1.0 / max(1, expected_fps)) + 0.02:
        raise RuntimeError(f"Container duration mismatch: {container_dur:.4f}s vs expected {expected_dur:.4f}s")
    if require_audio and not a_streams:
        raise RuntimeError(f"Missing required audio stream in {mp4_path}")
    if a_streams and a_streams[0].get("duration") is not None:
        a_dur = float(a_streams[0]["duration"])
        if abs(a_dur - expected_dur) > 0.25:
            raise RuntimeError(f"Audio-video duration sync mismatch: audio={a_dur:.3f}s vs video={expected_dur:.3f}s")
    return {
        "width": w, "height": h, "fps": float(fps_val), "frames": n_frames,
        "duration": round(container_dur, 4), "has_audio": bool(a_streams),
    }


QUALITY_DEFAULTS_V29: Dict[str, dict] = {
    "draft":      {"width": 640,  "height": 360,  "fps": 24, "samples": 4,  "adaptive_threshold": 0.05},
    "preview":    {"width": 1280, "height": 720,  "fps": 30, "samples": 8,  "adaptive_threshold": 0.04},
    "production": {"width": 1920, "height": 1080, "fps": 30, "samples": 16, "adaptive_threshold": 0.025},
}

DEFAULT_RAILWAY_DEBRIS = [
    {"name": "CrateA",  "pos": [2.2,  1.25, 0.26], "radius": 0.26, "mass": 1.0, "yaw": 0.2},
    {"name": "CrateB",  "pos": [2.7, -1.25, 0.22], "radius": 0.22, "mass": 0.9, "yaw": -0.3},
    {"name": "BarrelA", "pos": [1.0,  1.45, 0.36], "radius": 0.36, "mass": 1.3, "yaw": 0.0},
    {"name": "BarrelB", "pos": [3.5,  1.05, 0.34], "radius": 0.34, "mass": 1.2, "yaw": 0.1},
    {"name": "RubbleA", "pos": [0.9, -1.10, 0.13], "radius": 0.13, "mass": 0.5, "yaw": 0.5},
    {"name": "RubbleB", "pos": [3.0, -0.85, 0.12], "radius": 0.12, "mass": 0.4, "yaw": -0.4},
]


def _source_hashes_v29() -> Dict[str, str]:
    tracked = (
        "v29_engine.py", "v29_vfx.py", "v29_blender_worker.py",
        "v28_engine.py", "v28_motion.py", "v28_blender_worker.py",
        "v27_trajectory.py", "v27_camera.py", "v25_blender_worker.py",
        "v24_audio.py", "v23_profiles.py",
    )
    return {n: hashlib.sha256((_REPO_ROOT / n).read_bytes()).hexdigest()[:16] for n in tracked if (_REPO_ROOT / n).is_file()}


def cache_key_v29(scene: dict, quality: str, config: Optional[dict] = None) -> str:
    assets = {k: _asset_fingerprint(str(scene[k])) for k in ("bg_image", "char_image", "glb_path", "music_file") if scene.get(k)}
    astack = detect_audio_stack()
    qd = QUALITY_DEFAULTS_V29[quality]
    payload = {
        "v": V29_VERSION,
        "renderer_version": get_blender_version(),
        "source_hashes": _source_hashes_v29(),
        "quality": quality,
        "resolution": [qd["width"], qd["height"]],
        "fps": (config or {}).get("fps", qd["fps"]),
        "assets": assets,
        "audio": {"voice": astack["voice_engine"], "lipsync": astack["lipsync_engine"]},
        "config": config or {},
        "scene": scene,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()[:20]


def _solve_scene_v29(scene: dict, total_frames: int, fps: int, dialogue: List[dict], mouth_tracks: Dict[str, List[str]]):
    profiles, poses_all, collisions, footsteps = _solve_scene_motion_v28(scene, total_frames, fps, dialogue, mouth_tracks)
    vfx_cfg = scene.get("vfx")
    vfx_data = None
    if vfx_cfg or scene.get("environment") == "railway_yard":
        cfg = vfx_cfg or {}
        source_pos = tuple(cfg.get("source_pos", [1.9, 0.0, 0.88]))
        pulse_time = float(cfg.get("pulse_time", 7.2))
        discover_time = float(cfg.get("discover_time", 4.0))
        debris_defs = cfg.get("debris", DEFAULT_RAILWAY_DEBRIS)
        vfx_data = {
            "source_pos": list(source_pos),
            "pulse_time": pulse_time,
            "discover_time": discover_time,
            "energy": [evaluate_energy_source_v29(fi / float(fps), pulse_time, discover_time) for fi in range(total_frames)],
            "shockwave": [evaluate_shockwave_v29(fi / float(fps), pulse_time) for fi in range(total_frames)],
            "motes": [evaluate_energy_motes_v29(fi / float(fps), source_pos, count=10, pulse_time=pulse_time) for fi in range(total_frames)],
            "debris": simulate_debris_v29(debris_defs, source_pos, pulse_time, total_frames, fps),
        }
    return profiles, poses_all, collisions, footsteps, vfx_data


def render_scene_v29(
    scene: dict,
    out_mp4: Path,
    quality: str = "production",
    cache_dir: Optional[Path] = None,
    force_rebuild: bool = False,
    samples: Optional[int] = None,
    fps_override: Optional[int] = None,
    cel_outlines: bool = True,
    use_dof: bool = True,
    motion_blur: bool = False,
    resume_frames: bool = True,
    adaptive_threshold: Optional[float] = None,
) -> dict:
    if not find_blender():
        raise RuntimeError("Blender 4.2+ is required for V29 hybrid Cycles rendering.")
    qd = QUALITY_DEFAULTS_V29[quality]
    width, height = qd["width"], qd["height"]
    fps = int(fps_override) if fps_override is not None else int(qd["fps"])
    eff_samples = int(samples) if samples is not None else int(qd["samples"])
    eff_thresh = float(adaptive_threshold if adaptive_threshold is not None else qd["adaptive_threshold"])

    cfg = {
        "samples": eff_samples, "adaptive_threshold": eff_thresh, "fps": fps,
        "cel_outlines": cel_outlines, "use_dof": use_dof, "motion_blur": motion_blur,
    }
    ckey = cache_key_v29(scene, quality, cfg)
    if cache_dir and not force_rebuild:
        cache_dir.mkdir(parents=True, exist_ok=True)
        cmp4, cmeta = cache_dir / f"{ckey}.mp4", cache_dir / f"{ckey}.json"
        if cmp4.is_file() and cmeta.is_file():
            meta = json.loads(cmeta.read_text(encoding="utf-8"))
            try:
                validate_exported_mp4_v29(
                    cmp4, width, height, fps, int(meta.get("frames", 0)),
                    require_audio=False,
                )
                shutil.copy2(cmp4, out_mp4)
                meta["cache_hit"] = True
                return meta
            except Exception:
                # Corrupt/invalid cached MP4 -> discard & rebuild cleanly
                cmp4.unlink(missing_ok=True)
                cmeta.unlink(missing_ok=True)

    t0 = time.perf_counter()
    env_name = str(scene.get("environment", "railway_yard"))
    grade = str(scene.get("grade", "sunset"))
    mood = str(scene.get("mood", "epic"))
    persistent_frames = (cache_dir / f"frames_{ckey}") if (cache_dir and resume_frames) else None
    if persistent_frames:
        persistent_frames.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="v29-sc-") as tmp:
        td = Path(tmp)
        bundle = synth_dialogue_once(scene, fps, td)
        duration = bundle["duration"]
        total_frames = bundle["total_frames"]
        dialogue = bundle["dialogue"]
        mouth_tracks = bundle["mouth_tracks"]

        profiles, poses_all, collisions, footsteps, vfx_data = _solve_scene_v29(scene, total_frames, fps, dialogue, mouth_tracks)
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
                "cel_outlines": cel_outlines, "use_dof": use_dof, "motion_blur": motion_blur,
                "fstop": float(scene.get("fstop", 9.0)),
                "exposure": float(scene.get("exposure", 0.0)),
                "environment": env_name, "grade": grade,
                "frames_prefix": str(frames_dir / "frame_"),
                "render_frames": missing_before,
                "profiles": [pf.to_dict() for pf in profiles],
                "shots": shots,
                "vfx": vfx_data,
                "poses_per_frame": [[_serialize_pose(p) for p in cp] for cp in poses_all],
            }
            job_json = td / "blender_job.json"
            job_json.write_text(json.dumps(job), encoding="utf-8")
            worker_py = _REPO_ROOT / "v29_blender_worker.py"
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
        pulse_time = float(vfx_data["pulse_time"]) if vfx_data else 9999.0
        black_frames = 0
        duplicate_frames = 0
        luma_diffs = []
        prev_mean = None
        prev_thumb = None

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
                if vfx_data:
                    sp = float(np.hypot(poses_all[fi][0].get("vx", 0.0), poses_all[fi][0].get("vy", 0.0)))
                    sl = max(0.0, min(0.32, (sp - 2.3) / 3.2)) if t > pulse_time + 1.5 else 0.0
                    rgb = composite_hybrid_vfx_v29(rgb, t, pulse_time=pulse_time, speed_lines_strength=sl)
                cur_mean = float(rgb.mean())
                if cur_mean < 4.0:
                    black_frames += 1
                thumb = rgb[::16, ::16, :].astype(np.float32)
                if prev_thumb is not None and float(np.mean(np.abs(thumb - prev_thumb))) < 0.02:
                    duplicate_frames += 1
                prev_thumb = thumb
                if prev_mean is not None:
                    luma_diffs.append(abs(cur_mean - prev_mean))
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
        if black_frames > 0:
            raise RuntimeError(f"Export rejected: detected {black_frames} unexpected black frame(s) in {out_mp4}")

        validate_exported_mp4_v29(out_mp4, width, height, fps, total_frames, require_audio=True)

        smooth_metrics = measure_temporal_smoothness([cp[0] for cp in poses_all], fps, profiles[0])

    dt = time.perf_counter() - t0
    peak_rss_mb = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1024.0
    meta = {
        "id": scene.get("id", "v29_scene"),
        "version": V29_VERSION,
        "engine": "v29_1_hybrid_cel",
        "cel_outlines": cel_outlines,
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
        "black_frames": black_frames,
        "duplicate_frames": duplicate_frames,
        "mean_luma_step": round(float(np.mean(luma_diffs)), 3) if luma_diffs else 0.0,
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
    ap = argparse.ArgumentParser(description="AI Cartoon Studio V29 — Hybrid Cinematic Animation Engine CLI")
    ap.add_argument("--story", required=True)
    ap.add_argument("--quality", choices=list(QUALITY_DEFAULTS_V29.keys()), default="production")
    ap.add_argument("--samples", type=int, default=None)
    ap.add_argument("--fps", type=int, default=None, help="Optional FPS override (e.g., 30 or 60)")
    ap.add_argument("--no-outlines", action="store_true")
    ap.add_argument("--out-dir", default="v29_outputs")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--no-resume", action="store_true")
    ap.add_argument("--motion-blur", action="store_true")
    args = ap.parse_args()

    story = json.loads(Path(args.story).read_text(encoding="utf-8"))
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_mp4 = out_dir / f"{story.get('id', 'v29_scene')}.mp4"
    meta = render_scene_v29(
        story, out_mp4, quality=args.quality, cache_dir=out_dir / ".cache_v29",
        force_rebuild=args.force, samples=args.samples, fps_override=args.fps,
        cel_outlines=not args.no_outlines, motion_blur=args.motion_blur,
        resume_frames=not args.no_resume,
    )
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
