#!/usr/bin/env python3
"""AI Cartoon Studio V29.4 — Final Production Quality Engine & CLI.

Preserves all verified V29.3 capabilities while routing rendering through v29_4_blender_worker.py:
- 3-point cinematic sunset lighting (warm key SUN, cool sky FILL, crisp RIM backlight).
- Multi-tier layered railway skyline + foreground trackside bollards + AgX exposure tuning.
- Native 1920x1080 (strictly 16:9), 30 FPS, CRF 17 H.264 + AAC 192k export.
- Kokoro ONNX + Rhubarb lip-sync + procedural SFX/music mix.
- Renderer-isolated persistent frame caches (eevee / cycles / workbench).
- Fast CPU BLENDER_WORKBENCH --motion-preview mode (~0.4s/f).
- Full active-motion frozen-frame & black-frame rejection.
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
from typing import Dict, Optional

import numpy as np
from PIL import Image

from v23_episode import _asset_fingerprint, draw_kinetic_caption
from v24_audio import detect_audio_stack, mix_scene_audio_from_bundle, synth_dialogue_once
from v25_engine import _serialize_pose, find_blender, get_blender_version
from v26_motion import measure_temporal_smoothness
from v27_engine import detect_frame_recovery_status
from v27_pacing import compile_narration_shots_v27
from v29_2_engine import build_blender_cmd_v29_2
from v29_3_textures import ensure_texture_cache_v29_3
from v29_engine import _solve_scene_v29, validate_exported_mp4_v29
from v29_vfx import composite_hybrid_vfx_v29

V29_4_VERSION = "v29.4"
_REPO_ROOT = Path(__file__).resolve().parent

QUALITY_DEFAULTS_V29_4: Dict[str, dict] = {
    "draft":      {"width": 640,  "height": 360,  "fps": 24, "samples": 2, "adaptive_threshold": 0.06},
    "preview":    {"width": 1280, "height": 720,  "fps": 30, "samples": 4, "adaptive_threshold": 0.04},
    "production": {"width": 1920, "height": 1080, "fps": 30, "samples": 8, "adaptive_threshold": 0.03},
}


def _source_hashes_v29_4() -> Dict[str, str]:
    tracked = (
        "v29_4_engine.py", "v29_4_blender_worker.py",
        "v29_3_engine.py", "v29_3_blender_worker.py", "v29_3_textures.py",
        "v29_2_engine.py", "v29_2_blender_worker.py",
        "v29_engine.py", "v29_vfx.py", "v29_blender_worker.py",
        "v28_motion.py", "v28_engine.py", "v27_trajectory.py", "v27_camera.py",
        "v25_blender_worker.py",
    )
    return {n: hashlib.sha256((_REPO_ROOT / n).read_bytes()).hexdigest()[:16] for n in tracked if (_REPO_ROOT / n).is_file()}


def cache_key_v29_4(scene: dict, quality: str, config: Optional[dict] = None) -> str:
    assets = {k: _asset_fingerprint(str(scene[k])) for k in ("bg_image", "char_image", "glb_path", "music_file") if scene.get(k)}
    astack = detect_audio_stack()
    qd = QUALITY_DEFAULTS_V29_4[quality]
    payload = {
        "v": V29_4_VERSION,
        "renderer_version": get_blender_version(),
        "source_hashes": _source_hashes_v29_4(),
        "quality": quality,
        "resolution": [qd["width"], qd["height"]],
        "fps": (config or {}).get("fps", qd["fps"]),
        "assets": assets,
        "audio": {"voice": astack["voice_engine"], "lipsync": astack["lipsync_engine"]},
        "config": config or {},
        "scene": scene,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()[:20]


def render_scene_v29_4(
    scene: dict,
    out_mp4: Path,
    quality: str = "production",
    renderer: str = "eevee",
    cache_dir: Optional[Path] = None,
    force_rebuild: bool = False,
    samples: Optional[int] = None,
    fps_override: Optional[int] = None,
    cel_outlines: bool = True,
    resume_frames: bool = True,
) -> dict:
    if not find_blender():
        raise RuntimeError("Blender 4.2+ is required for V29.4 rendering.")
    qd = QUALITY_DEFAULTS_V29_4[quality]
    width, height = qd["width"], qd["height"]
    fps = int(fps_override) if fps_override is not None else int(qd["fps"])
    eff_samples = int(samples) if samples is not None else int(qd["samples"])

    cfg = {"renderer": renderer, "samples": eff_samples, "fps": fps, "cel_outlines": cel_outlines}
    ckey = cache_key_v29_4(scene, quality, cfg)
    if cache_dir and not force_rebuild:
        cache_dir.mkdir(parents=True, exist_ok=True)
        cmp4, cmeta = cache_dir / f"{ckey}.mp4", cache_dir / f"{ckey}.json"
        if cmp4.is_file() and cmeta.is_file():
            try:
                meta = json.loads(cmeta.read_text(encoding="utf-8"))
                validate_exported_mp4_v29(cmp4, width, height, fps, int(meta["frames"]), require_audio=True)
                shutil.copy2(cmp4, out_mp4)
                meta["cache_hit"] = True
                return meta
            except (json.JSONDecodeError, KeyError, ValueError, TypeError, RuntimeError):
                cmp4.unlink(missing_ok=True)
                cmeta.unlink(missing_ok=True)

    t0 = time.perf_counter()
    env_name = str(scene.get("environment", "railway_yard"))
    grade = str(scene.get("grade", "sunset"))
    mood = str(scene.get("mood", "epic"))
    tex_cache_dir = (cache_dir / "textures") if cache_dir else (_REPO_ROOT / ".v29_4_textures")
    textures = ensure_texture_cache_v29_3(tex_cache_dir)

    active_renderer = renderer
    persistent_frames = (cache_dir / f"frames_{ckey}_{active_renderer}") if (cache_dir and resume_frames) else None
    if persistent_frames:
        persistent_frames.mkdir(parents=True, exist_ok=True)

    fallback_used = False
    astack = detect_audio_stack()
    with tempfile.TemporaryDirectory(prefix="v294-sc-") as tmp:
        td = Path(tmp)
        bundle = synth_dialogue_once(scene, fps, td)
        duration = bundle["duration"]
        total_frames = bundle["total_frames"]
        dialogue = bundle["dialogue"]
        mouth_tracks = bundle["mouth_tracks"]

        profiles, poses_all, collisions, footsteps, vfx_data = _solve_scene_v29(scene, total_frames, fps, dialogue, mouth_tracks)
        shots = scene.get("shots") or compile_narration_shots_v27(duration, dialogue, [p.id for p in profiles], collisions)
        audio_out = mix_scene_audio_from_bundle(bundle, scene, td, collisions=collisions, footsteps=footsteps, mood=mood)

        frames_dir = persistent_frames if persistent_frames else (td / f"bframes_{active_renderer}")
        frames_dir.mkdir(parents=True, exist_ok=True)
        if force_rebuild and persistent_frames:
            for old_f in frames_dir.glob("frame_*.png"):
                old_f.unlink()

        valid_before, missing_before = detect_frame_recovery_status(frames_dir, total_frames, (width, height))
        if missing_before:
            job = {
                "renderer": active_renderer, "width": width, "height": height, "fps": fps,
                "samples": eff_samples, "adaptive_threshold": qd["adaptive_threshold"],
                "cel_outlines": cel_outlines, "environment": env_name, "grade": grade,
                "textures": textures, "frames_prefix": str(frames_dir / "frame_"),
                "render_frames": missing_before,
                "profiles": [pf.to_dict() for pf in profiles],
                "shots": shots, "vfx": vfx_data,
                "poses_per_frame": [[_serialize_pose(p) for p in cp] for cp in poses_all],
            }
            job_json = td / "blender_job.json"
            job_json.write_text(json.dumps(job), encoding="utf-8")
            cmd_renderer = "eevee" if active_renderer in ("eevee", "workbench") else active_renderer
            cmd = build_blender_cmd_v29_2(_REPO_ROOT / "v29_4_blender_worker.py", job_json, renderer=cmd_renderer, width=width, height=height)
            try:
                subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
            except (subprocess.CalledProcessError, FileNotFoundError):
                if active_renderer == "eevee":
                    fallback_used = True
                    active_renderer = "cycles"
                    frames_dir = (cache_dir / f"frames_{ckey}_cycles") if (cache_dir and resume_frames) else (td / "bframes_cycles")
                    frames_dir.mkdir(parents=True, exist_ok=True)
                    valid_before, missing_before = detect_frame_recovery_status(frames_dir, total_frames, (width, height))
                    job["renderer"] = "cycles"
                    job["samples"] = max(4, eff_samples)
                    job["frames_prefix"] = str(frames_dir / "frame_")
                    job["render_frames"] = missing_before
                    job_json.write_text(json.dumps(job), encoding="utf-8")
                    fb_cmd = build_blender_cmd_v29_2(_REPO_ROOT / "v29_4_blender_worker.py", job_json, renderer="cycles", width=width, height=height)
                    subprocess.run(fb_cmd, check=True, stdout=subprocess.DEVNULL)
                else:
                    raise

        out_frames = [frames_dir / f"frame_{bf:04d}.png" for bf in range(1, total_frames + 1)]
        _, still_missing = detect_frame_recovery_status(frames_dir, total_frames, (width, height))
        if still_missing:
            raise RuntimeError(f"Missing or invalid rendered frames: {still_missing[:10]}")

        info_path = frames_dir / "render_info.json"
        rinfo = json.loads(info_path.read_text(encoding="utf-8")) if info_path.is_file() else {}
        pulse_time = float(vfx_data["pulse_time"]) if vfx_data else 9999.0
        black_frames = 0
        moving_duplicate_frames = 0
        consec_frozen = 0
        max_consec_frozen = 0
        luma_diffs = []
        prev_mean = None
        prev_thumb = None

        def _pose_joint_delta(p_prev: dict, p_cur: dict) -> float:
            d = 0.0
            for k in ("root", "head"):
                if k in p_prev and k in p_cur:
                    d = max(d, float(np.linalg.norm(p_cur[k] - p_prev[k])))
            for lk in ("arms", "legs"):
                for l0, l1 in zip(p_prev.get(lk, ()), p_cur.get(lk, ())):
                    for j0, j1 in zip(l0, l1):
                        d = max(d, float(np.linalg.norm(j1 - j0)))
            return d

        ff_cmd = [
            "ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
            "-s", f"{width}x{height}", "-r", str(fps), "-i", "-", "-i", str(audio_out["wav_path"]),
            "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-af", "apad", "-frames:v", str(total_frames),
            "-t", f"{total_frames / fps:.9f}", "-shortest", "-movflags", "+faststart", str(out_mp4),
        ]
        proc = subprocess.Popen(ff_cmd, stdin=subprocess.PIPE)
        try:
            for fi, fp in enumerate(out_frames):
                t = fi / float(fps)
                rgb = np.asarray(Image.open(fp).convert("RGB"), dtype=np.uint8)
                sp = max(float(np.hypot(pa.get("vx", 0.0), pa.get("vy", 0.0))) for pa in poses_all[fi])
                j_delta = max(_pose_joint_delta(poses_all[fi - 1][ci], poses_all[fi][ci]) for ci in range(len(poses_all[fi]))) if fi > 0 else 0.0
                face_active = False
                if fi > 0:
                    for ci in range(len(poses_all[fi])):
                        if poses_all[fi][ci].get("mouth") != poses_all[fi - 1][ci].get("mouth") or poses_all[fi][ci].get("emotion") != poses_all[fi - 1][ci].get("emotion"):
                            face_active = True
                            break
                cam_active = any(
                    sh["start"] <= t <= sh["end"] and sh.get("type") in ("low_angle_track", "tracking", "orbit", "escape_wide", "aerial_track")
                    for sh in shots
                )
                vfx_active = bool(vfx_data and pulse_time <= t <= pulse_time + 2.4)
                is_active = (sp > 0.25) or (j_delta > 0.015) or face_active or cam_active or vfx_active
                if vfx_data:
                    sl = max(0.0, min(0.30, (sp - 2.3) / 3.2)) if t > pulse_time + 1.5 else 0.0
                    rgb = composite_hybrid_vfx_v29(rgb, t, pulse_time=pulse_time, speed_lines_strength=sl)
                cur_mean = float(rgb.mean())
                if cur_mean < 4.0:
                    black_frames += 1
                thumb = rgb[::16, ::16, :].astype(np.float32)
                if prev_thumb is not None and is_active and float(np.mean(np.abs(thumb - prev_thumb))) < 0.02:
                    moving_duplicate_frames += 1
                    consec_frozen += 1
                    max_consec_frozen = max(max_consec_frozen, consec_frozen)
                else:
                    consec_frozen = 0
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
            rc = proc.wait()
        if rc:
            raise subprocess.CalledProcessError(rc, ff_cmd)
        if black_frames > 0:
            raise RuntimeError(f"Export rejected: detected {black_frames} unexpected black frame(s)")
        if max_consec_frozen >= 3:
            raise RuntimeError(f"Export rejected: detected {max_consec_frozen} consecutive frozen frames during active motion")

        validate_exported_mp4_v29(out_mp4, width, height, fps, total_frames, require_audio=True)
        smooth_metrics = measure_temporal_smoothness([cp[0] for cp in poses_all], fps, profiles[0])

    dt = time.perf_counter() - t0
    peak_rss_mb = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1024.0
    meta = {
        "id": scene.get("id", "v29_4_scene"),
        "version": V29_4_VERSION,
        "engine": rinfo.get("renderer", renderer),
        "fallback_used": fallback_used,
        "denoising": rinfo.get("denoiser", "unknown"),
        "blender_version": rinfo.get("blender_version", get_blender_version()),
        "audio_stack": astack,
        "cel_outlines": cel_outlines,
        "quality": quality,
        "samples": eff_samples,
        "crf": 17,
        "resolution": f"{width}x{height}",
        "fps": fps,
        "duration": round(duration, 3),
        "frames": total_frames,
        "frames_reused": len(valid_before),
        "frames_rendered": len(missing_before),
        "avg_per_frame_sec": round(dt / max(1, len(missing_before)), 2) if missing_before else 0.0,
        "black_frames": black_frames,
        "moving_duplicate_frames": moving_duplicate_frames,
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
    ap = argparse.ArgumentParser(description="AI Cartoon Studio V29.4 — Final Production Quality Engine")
    ap.add_argument("--story", required=True)
    ap.add_argument("--quality", choices=list(QUALITY_DEFAULTS_V29_4.keys()), default="production")
    ap.add_argument("--renderer", choices=("eevee", "cycles", "workbench"), default="eevee")
    ap.add_argument("--motion-preview", action="store_true", help="Fast CPU BLENDER_WORKBENCH preview (640x360@30)")
    ap.add_argument("--samples", type=int, default=None)
    ap.add_argument("--fps", type=int, default=None)
    ap.add_argument("--no-outlines", action="store_true")
    ap.add_argument("--out-dir", default="v29_4_outputs")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--no-resume", action="store_true")
    args = ap.parse_args()

    if args.motion_preview:
        args.renderer = "workbench"
        args.quality = "draft"
        if args.fps is None:
            args.fps = 30

    story = json.loads(Path(args.story).read_text(encoding="utf-8"))
    out_dir = Path(args.out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    out_mp4 = out_dir / f"{story.get('id', 'v29_4_scene')}.mp4"
    meta = render_scene_v29_4(
        story, out_mp4, quality=args.quality, renderer=args.renderer,
        cache_dir=out_dir / ".cache_v29_4", force_rebuild=args.force,
        samples=args.samples, fps_override=args.fps,
        cel_outlines=not args.no_outlines, resume_frames=not args.no_resume,
    )
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
