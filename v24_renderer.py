#!/usr/bin/env python3
"""AI Cartoon Studio V24 — Cinematic Realism Parallel Episode Renderer & Benchmark Engine.

Enforces the strict V24 pipeline for every scene:
1. Synthesize final Kokoro ONNX dialogue audio (zero post-render audio replacement).
2. Measure exact duration and extract Rhubarb phonetic mouth-shape cues (A-H, X).
3. Solve emotion-driven V24 poses (3/4 angles, unique combos, foot locks) & swept collisions.
4. Build variable-length multi-angle shot timeline (wide, 3/4 medium, close-up, reaction, OTS, low-hero).
5. Render synced video + event VFX (rain, embers, speed lines, 1-2f impact flash, dust puffs, vignette).
6. Cache per scene via SHA-256 and stitch in parallel across 1, 2, or 4 CPU workers via FFmpeg.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import math
import os
import random
import resource
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import v22_dance_10s
from v22_characters import V, Z, clamp, unit
from v23_environments import animate_env_handles, build_environment, create_v23_mappers
from v23_episode import draw_kinetic_caption, smooth, swept_segment_sphere_hit
from v23_hybrid import _slice_cutout, create_sample_illustration_assets, detect_joints_auto, render_hybrid_2d_frame, segment_character_rgba
from v23_profiles import get_profile, profile_collision_volumes
from v24_audio import build_scene_sound_bundle, detect_audio_stack
from v24_camera import apply_v24_camera, build_shot_timeline
from v24_motion import COMBAT_COMBOS, solve_actor_pose_v24
from v24_rig_backend import create_character_rig, detect_rig_backends
from v24_vfx import apply_event_vfx_v24, apply_lighting_v24

QUALITY_PRESETS = {
    "draft":    (640, 360, 24),
    "preview":  (960, 540, 24),
    "standard": (1280, 720, 30),
    "high":     (1920, 1080, 30),
}


def scene_cache_key_v24(scene: dict, quality: str) -> str:
    payload = json.dumps({"scene": scene, "quality": quality, "v": "v24.0"}, sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def _draw_chapter_card(rgb: np.ndarray, title: str, t: float) -> np.ndarray:
    if not title or t > 2.6:
        return rgb
    alpha = smooth(t / 0.35) * (1.0 - smooth((t - 2.0) / 0.6))
    if alpha <= 0.02:
        return rgb
    im = Image.fromarray(rgb)
    dr = ImageDraw.Draw(im, "RGBA")
    w, h = im.size
    fp = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    sz = max(18, int(h * 0.048))
    font = ImageFont.truetype(fp, sz) if Path(fp).exists() else ImageFont.load_default()
    tw = dr.textlength(title, font=font)
    cx, cy = (w - tw) * 0.5, int(h * 0.10)
    dr.rounded_rectangle([cx - 24, cy - 8, cx + tw + 24, cy + sz + 14], radius=12, fill=(8, 12, 24, int(198 * alpha)), outline=(68, 232, 246, int(225 * alpha)), width=2)
    dr.text((cx, cy), title, font=font, fill=(255, 246, 224, int(255 * alpha)))
    return np.asarray(im, dtype=np.uint8)


def _render_single_scene_worker(args: Tuple[dict, str, str, str]) -> dict:
    """Self-contained worker function safe for ProcessPoolExecutor."""
    scene, quality, cache_dir_s, out_mp4_s = args
    import vtk
    from vtk.util.numpy_support import vtk_to_numpy

    out_mp4 = Path(out_mp4_s)
    cache_dir = Path(cache_dir_s)
    cache_dir.mkdir(parents=True, exist_ok=True)
    ckey = scene_cache_key_v24(scene, quality)
    cached_mp4 = cache_dir / f"{ckey}.mp4"
    cached_meta = cache_dir / f"{ckey}.json"
    if cached_mp4.is_file() and cached_meta.is_file():
        shutil.copy2(cached_mp4, out_mp4)
        meta = json.loads(cached_meta.read_text(encoding="utf-8"))
        meta["cache_hit"] = True
        return meta

    t0 = time.perf_counter()
    width, height, fps = QUALITY_PRESETS[quality]
    mode = str(scene.get("mode", "rigged_3d"))
    grade = str(scene.get("grade", "sunset"))
    env_name = str(scene.get("environment", "rooftop"))
    atmos = str(scene.get("atmosphere", "rain" if env_name == "train_platform" else "embers" if env_name == "clocktower" else "none"))

    with tempfile.TemporaryDirectory(prefix="v24-sc-") as tmp:
        td = Path(tmp)

        # Pass 1: Synthesize final Kokoro audio + measure duration + Rhubarb cues BEFORE rendering!
        audio_b = build_scene_sound_bundle(scene, fps, td, mood=str(scene.get("mood", "action" if scene.get("combo") else "mystery")))
        duration = audio_b["duration"]
        total_frames = audio_b["total_frames"]
        dialogue = audio_b["dialogue"]
        mouth_tracks = audio_b["mouth_tracks"]

        if mode == "hybrid":
            bg_p, ch_p = create_sample_illustration_assets(td)
            bg_img = Image.open(bg_p).convert("RGB")
            cutout, _ = segment_character_rgba(Image.open(ch_p))
            joints = detect_joints_auto(cutout)
            parts = _slice_cutout(cutout, joints)
            sp_id = dialogue[0]["speaker"] if dialogue else "arjun"
            m_tr = mouth_tracks.get(sp_id, ["X"] * total_frames)
            cmd = [
                "ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                "-s", f"{width}x{height}", "-r", str(fps), "-i", "-", "-i", str(audio_b["wav_path"]),
                "-c:v", "libx264", "-preset", "fast", "-threads", "2", "-crf", "19", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(out_mp4),
            ]
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
            try:
                for fi in range(total_frames):
                    t = fi / float(fps); u = fi / max(1, total_frames - 1)
                    mc = m_tr[fi] if fi < len(m_tr) else "X"
                    mo = 0.0 if mc == "X" else 0.72 if mc in ("C", "D") else 0.36
                    act = str(scene.get("action", "walk"))
                    if any(e["start"] <= t <= e["start"] + e["actual_duration"] for e in dialogue):
                        act = "talk"
                    rgb = render_hybrid_2d_frame(bg_img, parts, joints, cutout.size, width, height, t, u, act, mo, grade, "")
                    rgb = apply_event_vfx_v24(rgb, t, atmosphere=atmos)
                    ev_now = next((e for e in dialogue if e["start"] - 0.06 <= t <= e["start"] + e["actual_duration"] + 0.16), None)
                    if ev_now:
                        rgb = draw_kinetic_caption(rgb, ev_now["text"], ev_now["speaker"], (t - ev_now["start"]) / max(0.3, ev_now["actual_duration"]))
                    proc.stdin.write(rgb.tobytes())
                proc.stdin.close(); assert proc.wait() == 0
            finally:
                if proc.poll() is None:
                    proc.kill(); proc.wait()
            collisions_list: List[dict] = []
            shots: List[dict] = [{"start": 0.0, "end": duration, "type": "hybrid_parallax"}]
        else:
            # Pass 2: Precompute V24 acting poses, unique combat combos, footsteps, and continuous swept collisions
            cast_specs = scene.get("cast", [{"name": "arjun", "x": 0.0, "y": 0.0, "yaw": 0.0, "action": "idle"}])
            if scene.get("combo") in COMBAT_COMBOS and len(cast_specs) >= 2:
                atk_tl, def_tl = COMBAT_COMBOS[scene["combo"]]
                cast_specs = [dict(cast_specs[0], timeline=atk_tl), dict(cast_specs[1], timeline=def_tl)] + [dict(c) for c in cast_specs[2:]]

            profiles = [get_profile(c["name"]) for c in cast_specs]
            poses_all: List[List[dict]] = []
            collisions_list = []
            footsteps: List[float] = []
            knock = [0.0] * len(cast_specs)
            prev_pts: Dict[int, np.ndarray] = {}
            hit_seen = set()

            for fi in range(total_frames):
                t = fi / float(fps); u = fi / max(1, total_frames - 1)
                cp: List[dict] = []
                for ci, cdef in enumerate(cast_specs):
                    prof = profiles[ci]
                    if mode == "dance":
                        dp = v22_dance_10s.solve_dance_pose(prof, t, t / (124.0 / 60.0))
                        dp.update({"strike_active": False, "is_blocking": False, "is_speed_action": False, "foot_planted_event": False})
                        cp.append(dp)
                        continue
                    act = str(cdef.get("action", "idle"))
                    su = u
                    if "timeline" in cdef:
                        for seg in cdef["timeline"]:
                            if seg["start"] <= t <= seg["end"]:
                                act = seg["action"]
                                su = clamp((t - seg["start"]) / max(1e-4, seg["end"] - seg["start"]))
                                break
                    ev_sp = next((e for e in dialogue if e["speaker"] == prof.id and e["start"] <= t <= e["start"] + e["actual_duration"]), None)
                    m_tr = mouth_tracks.get(prof.id, [])
                    m_code = m_tr[fi] if fi < len(m_tr) else "X"
                    if ev_sp and act in ("idle", "idle_calm", "listen", "listen_nod"):
                        act = "talk_urgent" if cdef.get("expression") in ("anger", "fear") else "talk_explain"
                    imp_r = None
                    for col in reversed(collisions_list):
                        age = t - col["time"]
                        if col["defender"] == ci and 0.0 <= age < 0.40:
                            imp_r = {"impulse": smooth(age / 0.06) * (1.0 - smooth((age - 0.07) / 0.33)), "blocked": col["blocked"]}
                            break
                    pose = solve_actor_pose_v24(
                        prof, t, float(cdef.get("x", 0.0)) + knock[ci], float(cdef.get("y", 0.0)),
                        float(cdef.get("yaw", 0.0)), act, su, str(cdef.get("expression", prof.default_expression)),
                        m_code, bool(ev_sp), ci * 1.15, imp_r, cdef.get("walk_range"),
                    )
                    if pose.get("foot_planted_event") and (not footsteps or t - footsteps[-1] > 0.25):
                        footsteps.append(t)
                    cp.append(pose)
                    knock[ci] *= 0.94

                if len(cp) >= 2 and mode != "dance":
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
                                collisions_list.append({"frame": fi, "time": t, "attacker": ai, "defender": di, "point": hpt.tolist(), "blocked": blocked, "strength": 0.72 if blocked else 1.28})
                                hit_seen.add(key); knock[di] += pdir * (0.12 if blocked else 0.36)
                                break
                poses_all.append(cp)

            # Rebuild scene audio with exact collision SFX & footstep foley synced to frame 0 (preserving Kokoro dialogue + Rhubarb cues!)
            if collisions_list or footsteps:
                audio_b = build_scene_sound_bundle(scene, fps, td, collisions=collisions_list, footsteps=footsteps, mood=str(scene.get("mood", "action" if scene.get("combo") else "mystery")))

            shots = build_shot_timeline(scene, duration, dialogue, collisions_list)

            # Pass 3: Offscreen VTK cel render with variable-length multi-angle camera + event VFX
            r = vtk.vtkRenderer()
            win = vtk.vtkRenderWindow(); win.SetOffScreenRendering(1); win.SetSize(width, height); win.SetMultiSamples(0); win.AddRenderer(r)
            if hasattr(r, "UseFXAAOn"):
                r.UseFXAAOn()
            for lpos, lcol, li in [
                ((-5.6, -6.5, 8.2), (1.0, 0.88, 0.74), 1.18),
                ((5.4, 4.4, 5.8), (0.42, 0.82, 1.0), 0.88),
                ((0.0, -8.2, 2.8), (0.94, 0.96, 1.0), 0.45),
            ]:
                l = vtk.vtkLight(); l.SetLightTypeToSceneLight(); l.SetPosition(*lpos); l.SetFocalPoint(0, 0, 1.15)
                l.SetColor(*lcol); l.SetIntensity(li); r.AddLight(l)

            mappers = create_v23_mappers()
            env_h = build_environment(r, mappers, env_name)
            rigs = [create_character_rig(r, mappers, pf, outline=True) for pf in profiles]

            sparks = []
            srng = random.Random(24)
            sdirs = [unit(V(srng.uniform(-1, 1), srng.uniform(-0.6, 0.6), srng.uniform(-0.2, 1.0))) for _ in range(18)]
            for _ in range(18):
                ac = vtk.vtkActor(); ac.SetMapper(mappers["sphere"]); ac.GetProperty().LightingOff()
                ac.SetScale(0.001, 0.001, 0.001); r.AddActor(ac); sparks.append(ac)
            shock = vtk.vtkActor(); shock.SetMapper(mappers["ring"]); shock.GetProperty().LightingOff()
            shock.SetScale(0.001, 0.001, 0.001); r.AddActor(shock)

            cam = r.GetActiveCamera(); cam.SetViewUp(0, 0, 1)
            grab = vtk.vtkWindowToImageFilter(); grab.SetInput(win); grab.ReadFrontBufferOff(); grab.SetInputBufferTypeToRGB()

            cmd = [
                "ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                "-s", f"{width}x{height}", "-r", str(fps), "-i", "-", "-i", str(audio_b["wav_path"]),
                "-c:v", "libx264", "-preset", "fast", "-threads", "2", "-crf", "19", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(out_mp4),
            ]
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
            try:
                for fi in range(total_frames):
                    t = fi / float(fps)
                    cp = poses_all[fi]
                    for ci, rg in enumerate(rigs):
                        gaze = cp[1 - ci]["head"] if len(cp) == 2 else None
                        rg.apply_pose(cp[ci], t, gaze)
                    animate_env_handles(env_h, t, t * 2.0, 0.55 + 0.35 * math.sin(t * 4.0), 0.55)

                    active_c = next(((t - c["time"], c) for c in reversed(collisions_list) if 0.0 <= t - c["time"] < 0.36), None)
                    flash_a = 0.0
                    if active_c:
                        dt, col = active_c; cu = dt / 0.36; p0 = V(*col["point"])
                        rgb_c = (0.30, 0.96, 1.0) if col["blocked"] else (1.0, 0.84, 0.24)
                        if dt < 0.09 and not col["blocked"]:
                            flash_a = 1.0 - (dt / 0.09)
                        for idx_s, sac in enumerate(sparks):
                            pos = p0 + sdirs[idx_s] * (3.1 * dt) - Z * (2.5 * dt * dt)
                            ssc = max(0.001, (1.0 - cu) * 0.058 * col["strength"])
                            sac.SetPosition(*pos); sac.SetScale(ssc, ssc, ssc)
                            sac.GetProperty().SetColor(*(1.0, 1.0, 0.9) if idx_s % 2 == 0 else rgb_c)
                        rs = 0.16 + cu * 1.3
                        shock.SetPosition(*p0); shock.SetOrientation(0, 90, 0); shock.SetScale(rs, rs, 0.35)
                        shock.GetProperty().SetColor(*rgb_c); shock.GetProperty().SetOpacity(max(0.02, 1.0 - cu))
                    else:
                        for sac in sparks:
                            sac.SetScale(0.001, 0.001, 0.001)
                        shock.SetScale(0.001, 0.001, 0.001)

                    apply_v24_camera(cam, shots, t, cp, profiles, active_c)
                    r.ResetCameraClippingRange()
                    win.Render(); grab.Modified(); grab.Update()
                    rgb = vtk_to_numpy(grab.GetOutput().GetPointData().GetScalars()).reshape(height, width, 3)[::-1].copy()
                    rgb = apply_lighting_v24(rgb, grade)

                    speed_on = any(p.get("is_speed_action") for p in cp)
                    dust_a = max([max(0.0, 1.0 - (t - ft) / 0.24) for ft in footsteps if 0.0 <= t - ft < 0.24], default=0.0)
                    rgb = apply_event_vfx_v24(rgb, t, atmosphere=atmos, speed_lines=speed_on, impact_flash=flash_a, dust_puff=dust_a)

                    if fi < 5:
                        rgb = (rgb.astype(np.float32) * (fi / 5.0)).astype(np.uint8)
                    elif fi >= total_frames - 5:
                        rgb = (rgb.astype(np.float32) * ((total_frames - 1 - fi) / 5.0)).astype(np.uint8)

                    if scene.get("chapter"):
                        rgb = _draw_chapter_card(rgb, scene["chapter"], t)

                    ev_now = next((e for e in dialogue if e["start"] - 0.06 <= t <= e["start"] + e["actual_duration"] + 0.16), None)
                    if ev_now:
                        rgb = draw_kinetic_caption(rgb, ev_now["text"], ev_now["speaker"], (t - ev_now["start"]) / max(0.3, ev_now["actual_duration"]))

                    proc.stdin.write(rgb.tobytes())
                proc.stdin.close(); assert proc.wait() == 0
            finally:
                if proc.poll() is None:
                    proc.kill(); proc.wait()
                win.Finalize()

    meta = {
        "id": scene.get("id", "scene"),
        "mode": mode,
        "environment": env_name,
        "duration": duration,
        "frames": total_frames,
        "quality": quality,
        "cache_key": ckey,
        "cache_hit": False,
        "shots": len(shots),
        "collisions": len(collisions_list),
        "voice_engines": audio_b["voice_engines"],
        "lipsync_engines": audio_b["lipsync_engines"],
        "render_seconds": round(time.perf_counter() - t0, 2),
        "peak_rss_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0, 1),
        "size_bytes": out_mp4.stat().st_size,
    }
    shutil.copy2(out_mp4, cache_dir / f"{ckey}.mp4")
    (cache_dir / f"{ckey}.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta


def render_episode_v24(scenes: List[dict], out_mp4: Path, quality: str = "preview", workers: int = 2, cache_dir: Optional[Path] = None, sheet_path: Optional[Path] = None) -> dict:
    t0 = time.perf_counter()
    cdir = cache_dir or (out_mp4.parent / ".cache_v24")
    cdir.mkdir(parents=True, exist_ok=True)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    eff_workers = max(1, min(workers, os.cpu_count() or 1, len(scenes)))

    with tempfile.TemporaryDirectory(prefix="v24-ep-") as tmp:
        td = Path(tmp)
        jobs = [(sc, quality, str(cdir), str(td / f"sc_{i:02d}.mp4")) for i, sc in enumerate(scenes)]
        if eff_workers == 1:
            reports = [_render_single_scene_worker(j) for j in jobs]
        else:
            with concurrent.futures.ProcessPoolExecutor(max_workers=eff_workers) as pool:
                reports = list(pool.map(_render_single_scene_worker, jobs))

        for i, rep in enumerate(reports):
            print(f"  [sc {i+1:02d}/{len(scenes)}] {rep['id']:22s} {rep['duration']:5.1f}s shots={rep['shots']} col={rep['collisions']} {rep['render_seconds']:5.1f}s cache={rep['cache_hit']} sync={rep['lipsync_engines']}", flush=True)

        lst = td / "concat.txt"
        lst.write_text("\n".join(f"file '{td / f'sc_{i:02d}.mp4'}'" for i in range(len(scenes))) + "\n", encoding="utf-8")
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
             "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out_mp4)],
            check=True,
        )

    total_dur = round(sum(r["duration"] for r in reports), 2)
    if sheet_path:
        n_tiles = min(12, max(9, len(scenes)))
        cols = 4 if n_tiles > 9 else 3
        rows = math.ceil(n_tiles / cols)
        ts = np.linspace(0.3, max(0.4, total_dur - 0.3), n_tiles)
        tiles = []
        with tempfile.TemporaryDirectory() as ft:
            for i, tt in enumerate(ts):
                fp = Path(ft) / f"f{i}.png"
                subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{tt:.2f}", "-i", str(out_mp4), "-frames:v", "1", str(fp)], check=True)
                if fp.is_file():
                    tiles.append(Image.open(fp).resize((426, 240), Image.Resampling.LANCZOS))
        if tiles:
            sh = Image.new("RGB", (426 * cols, 240 * rows), (10, 12, 20))
            for i, im in enumerate(tiles):
                sh.paste(im, ((i % cols) * 426, (i // cols) * 240))
            sh.save(sheet_path)

    return {
        "output": str(out_mp4),
        "quality": quality,
        "workers": eff_workers,
        "scenes": reports,
        "cache_hits": sum(1 for r in reports if r.get("cache_hit")),
        "total_duration": total_dur,
        "total_render_seconds": round(time.perf_counter() - t0, 2),
        "size_bytes": out_mp4.stat().st_size,
        "audio_stack": detect_audio_stack(),
        "rig_backends": detect_rig_backends(),
    }


def shadow_120s_v24_scenes() -> List[dict]:
    """Improved V24 version of the V23 120s 'What If Your Shadow Ran Ahead Of You?' episode
    for direct side-by-side comparison (exact same cast, environments & lines + V24 acting/shots/VFX/Rhubarb!)."""
    import whatif_120s
    base = whatif_120s.episode_scenes()
    out = []
    for sc in base:
        ns = dict(sc)
        if sc["id"] == "s05_dojo_training":
            ns["combo"] = "dojo_spar"
            ns["camera_style"] = "combat"
            ns["mood"] = "action"
            ns["atmosphere"] = "embers"
        elif sc["id"] == "s09_clocktower_duel":
            ns["combo"] = "clocktower_duel"
            ns["camera_style"] = "combat"
            ns["mood"] = "action"
            ns["atmosphere"] = "embers"
        elif sc["environment"] == "train_platform":
            ns["atmosphere"] = "rain"
            ns["mood"] = "mystery"
            ns["camera_style"] = "dialogue" if sc.get("dialogue") else "auto"
        elif sc["environment"] == "skybridge":
            ns["atmosphere"] = "rain" if sc["grade"] == "noir" else "none"
            ns["mood"] = "warm" if sc["grade"] == "warm" else "mystery"
            ns["camera_style"] = "dialogue" if sc.get("dialogue") else "auto"
        else:
            ns["mood"] = "warm" if sc["grade"] in ("warm", "sunset") else "mystery"
            ns["camera_style"] = "dialogue" if sc.get("dialogue") else sc.get("camera", "auto")
        out.append(ns)
    return out


def benchmark_presets() -> Dict[str, List[dict]]:
    return {
        "walk_turn": [
            {"id": "v24_walk_turn", "mode": "rigged_3d", "duration": 10.0, "environment": "skybridge", "grade": "daylight", "camera_style": "tracking",
             "cast": [{"name": "arjun", "x": 0.0, "y": 0.0, "yaw": 0.0, "walk_range": [-1.8, 1.4], "expression": "confidence",
                       "timeline": [{"action": "walk", "start": 0.0, "end": 5.0}, {"action": "turn_around", "start": 5.0, "end": 7.4}, {"action": "idle_calm", "start": 7.4, "end": 10.0}]}]},
        ],
        "dialogue15": [
            {"id": "v24_dialogue15", "mode": "rigged_3d", "duration": 15.0, "environment": "neon_dojo", "grade": "warm", "camera_style": "dialogue", "mood": "warm",
             "cast": [{"name": "mira", "x": -0.92, "y": 0.0, "yaw": 0.0, "expression": "confidence", "action": "talk_explain"},
                      {"name": "arjun", "x": 0.92, "y": 0.0, "yaw": math.pi, "expression": "confusion", "action": "listen_nod"}],
             "dialogue": [
                 {"speaker": "mira", "text": "Every choice you avoid leaves an echo behind.", "start": 1.2},
                 {"speaker": "arjun", "text": "Then why did mine wait until midnight?", "start": 5.8},
                 {"speaker": "mira", "text": "Because that is when you finally looked back.", "start": 9.8},
             ]},
        ],
        "fight15": [
            {"id": "v24_fight15", "mode": "rigged_3d", "duration": 15.0, "environment": "clocktower", "grade": "sunset", "camera_style": "combat", "combo": "clocktower_duel", "mood": "action", "atmosphere": "embers",
             "cast": [{"name": "arjun", "x": -0.78, "y": 0.0, "yaw": 0.0, "expression": "determination"},
                      {"name": "echo", "x": 0.85, "y": 0.0, "yaw": math.pi, "expression": "anger"}],
             "dialogue": [{"speaker": "arjun", "text": "Not ahead of me anymore!", "start": 5.8}]},
        ],
        "dance15": [
            {"id": "v24_dance15", "mode": "dance", "duration": 15.0, "environment": "dance_stage", "grade": "neon", "camera_style": "dance", "mood": "dance",
             "cast": [{"name": "luna", "x": 0.0, "y": 0.0, "yaw": -math.pi * 0.5}]},
        ],
        "hybrid30": [
            {"id": "v24_hyb_1", "mode": "hybrid", "duration": 15.0, "environment": "rooftop", "grade": "sunset", "action": "walk", "atmosphere": "embers", "mood": "warm",
             "dialogue": [{"speaker": "arjun", "text": "Sometimes the quietest step changes everything.", "start": 2.0}]},
            {"id": "v24_hyb_2", "mode": "rigged_3d", "duration": 15.0, "environment": "skybridge", "grade": "night", "camera_style": "dialogue", "atmosphere": "rain", "mood": "mystery",
             "cast": [{"name": "arjun", "x": -0.9, "y": 0.0, "yaw": 0.0, "expression": "determination", "action": "talk_explain"},
                      {"name": "zero", "x": 0.9, "y": 0.0, "yaw": math.pi, "expression": "confidence", "action": "listen_nod"}],
             "dialogue": [{"speaker": "zero", "text": "Welcome to the bridge between tomorrow and today.", "start": 1.6},
                          {"speaker": "arjun", "text": "I am ready to cross it.", "start": 7.4}]},
        ],
        "shadow120": shadow_120s_v24_scenes(),
    }


def main():
    p = argparse.ArgumentParser(description="AI Cartoon Studio V24 Cinematic Realism Engine")
    p.add_argument("--preset", choices=list(benchmark_presets().keys()) + ["worker_bench"], default="shadow120")
    p.add_argument("--quality", choices=list(QUALITY_PRESETS.keys()), default="preview")
    p.add_argument("--workers", type=int, default=min(4, os.cpu_count() or 1))
    p.add_argument("--out-dir", default="v24_outputs")
    args = p.parse_args()

    od = Path(args.out_dir).resolve()
    od.mkdir(parents=True, exist_ok=True)
    if args.preset == "worker_bench":
        # Benchmark real 1 vs 2 vs 4 worker scaling on 4 short scenes (isolated cache per run!)
        test_scenes = benchmark_presets()["shadow120"][:4]
        results = {}
        for w in (1, 2, 4):
            wcache = od / f".bench_cache_w{w}"
            if wcache.exists():
                shutil.rmtree(wcache)
            rep = render_episode_v24(test_scenes, od / f"worker_bench_w{w}.mp4", quality="draft", workers=w, cache_dir=wcache)
            results[f"workers_{w}"] = {"wall_seconds": rep["total_render_seconds"], "effective_workers": rep["workers"]}
            print(f"[BENCH] workers={w} -> {rep['total_render_seconds']}s", flush=True)
        (od / "worker_bench.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
        return

    scenes = benchmark_presets()[args.preset]
    out_mp4 = od / f"v24_{args.preset}.mp4"
    out_sh = od / f"v24_{args.preset}_sheet.png"
    rep = render_episode_v24(scenes, out_mp4, quality=args.quality, workers=args.workers, cache_dir=od / ".cache_v24", sheet_path=out_sh)
    (od / f"v24_{args.preset}_report.json").write_text(json.dumps(rep, indent=2), encoding="utf-8")
    print(f"DONE -> {out_mp4} ({rep['size_bytes']/1024/1024:.2f} MB) in {rep['total_render_seconds']}s (workers={rep['workers']}, cache_hits={rep['cache_hits']})", flush=True)


if __name__ == "__main__":
    main()
