#!/usr/bin/env python3
"""AI Cartoon Studio V26 — Premium Cinematic Engine & CLI.

Builds directly on V25 while adding:
- V26 layered motion (additive breathing/sway + optional upper-body layering + subframe curves).
- V26 Blender Cycles CPU worker (textured PBR materials, higher-res capped skinned meshes,
  cuffs/hem rib/aglets, 3-point lighting, subject-locked Depth of Field, damped cinema camera).
- Source-hash cache invalidation covering both V25 and V26 modules, voice models, and Blender version.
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
from typing import Dict, List, Optional

import numpy as np
from PIL import Image

from v23_episode import _asset_fingerprint, draw_kinetic_caption, smooth, swept_segment_sphere_hit
from v23_profiles import get_profile, profile_collision_volumes
from v24_audio import detect_audio_stack, mix_scene_audio_from_bundle, synth_dialogue_once
from v24_camera import build_shot_timeline
from v25_engine import QUALITY_PRESETS, _serialize_pose, find_blender, get_blender_version
from v25_motion import compute_segment_states
from v26_motion import evaluate_actor_timeline_v26, measure_temporal_smoothness

V26_VERSION = "v26.0"
_REPO_ROOT = Path(__file__).resolve().parent


def _source_hashes_v26() -> Dict[str, str]:
    tracked = (
        "v26_engine.py", "v26_motion.py", "v26_blender_worker.py",
        "v25_engine.py", "v25_motion.py", "v25_blender_worker.py",
        "v24_audio.py", "v24_camera.py", "v23_profiles.py", "v22_characters.py",
    )
    return {n: hashlib.sha256((_REPO_ROOT / n).read_bytes()).hexdigest()[:16] for n in tracked if (_REPO_ROOT / n).is_file()}


def _voice_model_fps() -> Dict[str, str]:
    out = {}
    for rel in ("voices/kokoro-v1.0.onnx", "voices/voices-v1.0.bin"):
        p = _REPO_ROOT / rel
        if p.is_file():
            st = p.stat()
            out[rel] = f"{st.st_size}:{int(st.st_mtime)}"
    return out


def cache_key_v26(scene: dict, quality: str, renderer: str, config: Optional[dict] = None) -> str:
    assets = {k: _asset_fingerprint(str(scene[k])) for k in ("bg_image", "char_image", "glb_path", "music_file") if scene.get(k)}
    astack = detect_audio_stack()
    width, height, fps = QUALITY_PRESETS.get(quality, (0, 0, 0))
    payload = {
        "v": V26_VERSION,
        "renderer": renderer,
        "renderer_version": get_blender_version() if renderer == "blender" else "vtk",
        "source_hashes": _source_hashes_v26(),
        "voice_models": _voice_model_fps(),
        "quality": quality,
        "resolution": [width, height],
        "fps": fps,
        "assets": assets,
        "audio": {"voice": astack["voice_engine"], "lipsync": astack["lipsync_engine"]},
        "config": config or {},
        "scene": scene,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()[:20]


def _solve_scene_motion_v26(scene: dict, total_frames: int, fps: int, dialogue: List[dict], mouth_tracks: Dict[str, List[str]]):
    cast_specs = scene.get("cast", [{"name": "max", "x": 0.0, "y": 0.0, "yaw": 0.0, "action": "idle"}])
    profiles = [get_profile(c["name"]) for c in cast_specs]
    duration = total_frames / float(fps)

    actor_states = []
    upper_states_list = []
    for cdef in cast_specs:
        tl = cdef.get("timeline") or [{"action": str(cdef.get("action", "idle")), "start": 0.0, "end": duration}]
        actor_states.append(compute_segment_states(tl, float(cdef.get("x", 0.0)), float(cdef.get("y", 0.0)), float(cdef.get("yaw", 0.0)), cdef.get("walk_range")))
        utl = cdef.get("upper_timeline")
        upper_states_list.append(compute_segment_states(utl, float(cdef.get("x", 0.0)), float(cdef.get("y", 0.0)), float(cdef.get("yaw", 0.0))) if utl else None)

    poses_all: List[List[dict]] = []
    collisions: List[dict] = []
    footsteps: List[float] = []
    knock = [0.0] * len(cast_specs)
    prev_pts: Dict[int, np.ndarray] = {}
    hit_seen = set()

    for fi in range(total_frames):
        t = fi / float(fps)
        cp: List[dict] = []
        for ci, cdef in enumerate(cast_specs):
            prof = profiles[ci]
            ev_sp = next((e for e in dialogue if e["speaker"] == prof.id and e["start"] <= t <= e["start"] + e["actual_duration"]), None)
            m_tr = mouth_tracks.get(prof.id, [])
            m_code = m_tr[fi] if fi < len(m_tr) else "X"
            imp_r = None
            for col in reversed(collisions):
                age = t - col["time"]
                if col["defender"] == ci and 0.0 <= age < 0.40:
                    imp_r = {"impulse": smooth(age / 0.06) * (1.0 - smooth((age - 0.07) / 0.33)), "blocked": col["blocked"]}
                    break
            pose = evaluate_actor_timeline_v26(
                prof, actor_states[ci], t,
                str(cdef.get("expression", prof.default_expression)),
                m_code, bool(ev_sp), ci * 1.15, imp_r,
                upper_states=upper_states_list[ci],
                upper_weight=float(cdef.get("upper_weight", 0.0)),
                knock_offset_x=knock[ci],
                enable_secondary=bool(cdef.get("enable_secondary", True)),
            )
            if pose.get("foot_planted_event") and (not footsteps or t - footsteps[-1] > 0.25):
                footsteps.append(t)
            cp.append(pose)
            knock[ci] *= 0.94

        if len(cp) >= 2:
            for ai, di, pdir in ((0, 1, 1.0), (1, 0, -1.0)):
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
                        hit_seen.add(key); knock[di] += pdir * (0.12 if blocked else 0.36)
                        break
        poses_all.append(cp)

    return profiles, poses_all, collisions, footsteps


def render_scene_v26(
    scene: dict,
    out_mp4: Path,
    quality: str = "draft",
    cache_dir: Optional[Path] = None,
    force_rebuild: bool = False,
    samples: int = 4,
    use_dof: bool = True,
    motion_blur: bool = False,
) -> dict:
    if not find_blender():
        raise RuntimeError("Blender 4.x is required for V26 Cycles rendering.")
    width, height, fps = QUALITY_PRESETS[quality]
    cfg = {"samples": samples, "use_dof": use_dof, "motion_blur": motion_blur}
    ckey = cache_key_v26(scene, quality, "blender", cfg)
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

    with tempfile.TemporaryDirectory(prefix="v26-sc-") as tmp:
        td = Path(tmp)
        bundle = synth_dialogue_once(scene, fps, td)
        duration = bundle["duration"]
        total_frames = bundle["total_frames"]
        dialogue = bundle["dialogue"]
        mouth_tracks = bundle["mouth_tracks"]

        profiles, poses_all, collisions, footsteps = _solve_scene_motion_v26(scene, total_frames, fps, dialogue, mouth_tracks)
        shots = scene.get("shots") or build_shot_timeline(scene, duration, dialogue, collisions)
        audio_out = mix_scene_audio_from_bundle(bundle, scene, td, collisions=collisions, footsteps=footsteps, mood=mood)

        frames_dir = td / "bframes"
        frames_dir.mkdir(parents=True, exist_ok=True)
        job = {
            "width": width, "height": height, "fps": fps, "samples": samples,
            "use_dof": use_dof, "motion_blur": motion_blur,
            "environment": env_name, "grade": grade,
            "frames_prefix": str(frames_dir / "frame_"),
            "profiles": [pf.to_dict() for pf in profiles],
            "shots": shots,
            "poses_per_frame": [[_serialize_pose(p) for p in cp] for cp in poses_all],
        }
        job_json = td / "blender_job.json"
        job_json.write_text(json.dumps(job), encoding="utf-8")
        worker_py = _REPO_ROOT / "v26_blender_worker.py"
        subprocess.run(
            [find_blender(), "--background", "--python-exit-code", "1", "--python", str(worker_py), "--", "--job", str(job_json)],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        out_frames = sorted(frames_dir.glob("frame_*.png"))
        assert len(out_frames) == total_frames, f"Expected {total_frames} frames, got {len(out_frames)}"
        cmd = [
            "ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
            "-s", f"{width}x{height}", "-r", str(fps), "-i", "-", "-i", str(audio_out["wav_path"]),
            "-vf", "hqdn3d=3:2:4:3",
            "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(out_mp4),
        ]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        try:
            for fi, fp in enumerate(out_frames):
                t = fi / float(fps)
                rgb = np.asarray(Image.open(fp).convert("RGB"), dtype=np.uint8)
                ev_now = next((e for e in dialogue if e["start"] - 0.06 <= t <= e["start"] + e["actual_duration"] + 0.16), None)
                if ev_now:
                    rgb = draw_kinetic_caption(rgb, ev_now["text"], ev_now["speaker"], (t - ev_now["start"]) / max(0.3, ev_now["actual_duration"]))
                proc.stdin.write(rgb.tobytes())
        finally:
            proc.stdin.close()
            proc.wait()

        smooth_metrics = measure_temporal_smoothness([cp[0] for cp in poses_all], fps, profiles[0])

    dt = time.perf_counter() - t0
    peak_rss_mb = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1024.0
    meta = {
        "id": scene.get("id", "v26_scene"),
        "version": V26_VERSION,
        "renderer": "blender",
        "quality": quality,
        "resolution": f"{width}x{height}",
        "fps": fps,
        "duration": round(duration, 3),
        "frames": total_frames,
        "shots": len(shots),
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
    ap = argparse.ArgumentParser(description="AI Cartoon Studio V26 CLI")
    ap.add_argument("--story", required=True, help="Scene JSON path")
    ap.add_argument("--quality", choices=list(QUALITY_PRESETS.keys()), default="draft")
    ap.add_argument("--samples", type=int, default=4)
    ap.add_argument("--out-dir", default="v26_outputs")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--no-dof", action="store_true")
    ap.add_argument("--motion-blur", action="store_true")
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    scene = json.loads(Path(args.story).read_text(encoding="utf-8"))
    out_mp4 = out_dir / f"{scene.get('id', 'v26_video')}.mp4"
    meta = render_scene_v26(
        scene, out_mp4, quality=args.quality, cache_dir=out_dir / ".cache_v26",
        force_rebuild=args.force, samples=args.samples,
        use_dof=not args.no_dof, motion_blur=args.motion_blur,
    )
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
