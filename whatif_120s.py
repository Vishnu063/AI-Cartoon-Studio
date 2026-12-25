#!/usr/bin/env python3
"""Render a complete 120-second original 'What If Hero' episode with V23 3D cel animation
and a custom stereo cinematic soundtrack (4-chapter evolving score, shaped voices,
ducking, transition whooshes, clock ticks, combat SFX, and -14 LUFS loudness mastering).

Title: "What If Your Shadow Ran Ahead Of You?"
New Cast: Arjun, Echo, Mira, Zero
New Environments: train_platform, neon_dojo, skybridge, clocktower
"""
from __future__ import annotations

import argparse
import json
import math
import random
import resource
import subprocess
import tempfile
import time
import wave
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from v22_characters import V, Z, clamp, unit
from v23_environments import animate_env_handles, apply_color_grade, build_environment, create_v23_mappers
from v23_episode import (
    _solve_pose_v23,
    draw_kinetic_caption,
    lerp,
    smooth,
    swept_segment_sphere_hit,
)
from v23_profiles import CelCharacterRigV23, get_profile, profile_collision_volumes

SR = 44100
WIDTH = 960
HEIGHT = 540
FPS = 24
TOTAL_DURATION = 120.0

VOICE_PROFILES = {
    "arjun": {"kokoro": "am_puck",    "kspeed": 1.02, "pitch": 56, "speed": 158, "af": "highpass=f=85,lowpass=f=12000,acompressor=threshold=-18dB:ratio=2.5:attack=6:release=60,volume=1.25"},
    "echo":  {"kokoro": "am_onyx",    "kspeed": 0.94, "pitch": 28, "speed": 140, "af": "highpass=f=60,lowpass=f=10500,equalizer=f=160:t=q:w=1.0:g=3,aecho=0.8:0.86:42|86:0.18|0.09,acompressor=threshold=-18dB:ratio=2.5:attack=6:release=80,volume=1.35"},
    "mira":  {"kokoro": "af_heart",   "kspeed": 0.98, "pitch": 68, "speed": 152, "af": "highpass=f=100,lowpass=f=12500,acompressor=threshold=-18dB:ratio=2.5:attack=6:release=60,volume=1.25"},
    "zero":  {"kokoro": "bm_daniel",  "kspeed": 0.96, "pitch": 36, "speed": 146, "af": "highpass=f=70,lowpass=f=11000,equalizer=f=240:t=q:w=1.0:g=2.5,aecho=0.8:0.82:28:0.14,acompressor=threshold=-18dB:ratio=2.5:attack=6:release=70,volume=1.32"},
}


def episode_scenes() -> List[dict]:
    return [
        # CHAPTER 1: THE SPLIT (0:00 - 0:30)
        {
            "id": "s01_platform_hook", "chapter": "CHAPTER 1 · THE SPLIT", "duration": 10.0,
            "environment": "train_platform", "grade": "noir", "camera": "low_hero",
            "cast": [
                {"name": "arjun", "x": -0.95, "y": 0.0, "yaw": 0.0, "expression": "surprise", "action": "look_up"},
                {"name": "echo", "x": 1.05, "y": 0.0, "yaw": math.pi, "expression": "confidence", "action": "idle"},
            ],
            "dialogue": [
                {"speaker": "echo", "text": "At midnight, your shadow stopped waiting for you.", "start": 2.1},
            ],
        },
        {
            "id": "s02_split_confront", "duration": 10.0,
            "environment": "train_platform", "grade": "noir", "camera": "dialogue",
            "cast": [
                {"name": "arjun", "x": -0.88, "y": 0.0, "yaw": 0.0, "expression": "fear", "action": "listen"},
                {"name": "echo", "x": 0.88, "y": 0.0, "yaw": math.pi, "expression": "anger", "action": "talk"},
            ],
            "dialogue": [
                {"speaker": "arjun", "text": "Who are you?", "start": 1.1},
                {"speaker": "echo", "text": "The step you refused to take.", "start": 4.4},
            ],
        },
        {
            "id": "s03_subway_escape", "duration": 10.0,
            "environment": "train_platform", "grade": "neon", "camera": "wide",
            "cast": [
                {"name": "arjun", "x": 0.0, "y": 0.0, "yaw": 0.0, "expression": "determination", "walk_range": [-2.1, 2.2], "action": "run"},
            ],
            "dialogue": [
                {"speaker": "arjun", "text": "Every train left. Except the one behind me.", "start": 1.8},
            ],
        },
        # CHAPTER 2: THE GLASS BRIDGE (0:30 - 1:00)
        {
            "id": "s04_dojo_warning", "chapter": "CHAPTER 2 · THE GLASS BRIDGE", "duration": 10.0,
            "environment": "neon_dojo", "grade": "warm", "camera": "dialogue",
            "cast": [
                {"name": "mira", "x": -0.92, "y": 0.0, "yaw": 0.0, "expression": "determination", "action": "talk"},
                {"name": "arjun", "x": 0.92, "y": 0.0, "yaw": math.pi, "expression": "confusion", "action": "listen"},
            ],
            "dialogue": [
                {"speaker": "mira", "text": "Every choice leaves an echo.", "start": 1.6},
                {"speaker": "mira", "text": "Yours just learned how to fight.", "start": 5.2},
            ],
        },
        {
            "id": "s05_dojo_training", "duration": 10.0,
            "environment": "neon_dojo", "grade": "sunset", "camera": "medium",
            "cast": [
                {"name": "arjun", "x": -0.78, "y": 0.0, "yaw": 0.0, "expression": "determination", "timeline": [
                    {"action": "guard", "start": 0.0, "end": 1.6},
                    {"action": "punch", "start": 1.6, "end": 2.9},
                    {"action": "dodge", "start": 2.9, "end": 4.2},
                    {"action": "flying_kick", "start": 4.2, "end": 6.2},
                    {"action": "guard", "start": 6.2, "end": 7.5},
                    {"action": "kick", "start": 7.5, "end": 9.0},
                    {"action": "idle", "start": 9.0, "end": 10.0},
                ]},
                {"name": "zero", "x": 0.85, "y": 0.0, "yaw": math.pi, "expression": "confidence", "timeline": [
                    {"action": "guard", "start": 0.0, "end": 1.6},
                    {"action": "block", "start": 1.6, "end": 2.9},
                    {"action": "punch", "start": 2.9, "end": 4.2},
                    {"action": "block", "start": 4.2, "end": 6.2},
                    {"action": "guard", "start": 6.2, "end": 7.5},
                    {"action": "stagger", "start": 7.5, "end": 9.0},
                    {"action": "idle", "start": 9.0, "end": 10.0},
                ]},
            ],
            "dialogue": [
                {"speaker": "zero", "text": "Faster! He already knows that move.", "start": 6.1},
            ],
        },
        {
            "id": "s06_bridge_crossing", "duration": 10.0,
            "environment": "skybridge", "grade": "neon", "camera": "wide",
            "cast": [
                {"name": "arjun", "x": 0.0, "y": 0.0, "yaw": 0.0, "expression": "determination", "walk_range": [-1.8, 1.5], "action": "walk"},
                {"name": "mira", "x": -1.65, "y": 0.25, "yaw": 0.0, "expression": "happiness", "action": "idle"},
            ],
            "dialogue": [
                {"speaker": "mira", "text": "Meet him at the clocktower before midnight.", "start": 1.8},
            ],
        },
        # CHAPTER 3: ZERO HOUR (1:00 - 1:30)
        {
            "id": "s07_bridge_ambush", "chapter": "CHAPTER 3 · ZERO HOUR", "duration": 10.0,
            "environment": "skybridge", "grade": "noir", "camera": "dialogue",
            "cast": [
                {"name": "echo", "x": -0.92, "y": 0.0, "yaw": 0.0, "expression": "anger", "action": "talk"},
                {"name": "arjun", "x": 0.92, "y": 0.0, "yaw": math.pi, "expression": "determination", "action": "guard"},
            ],
            "dialogue": [
                {"speaker": "echo", "text": "Tomorrow belongs to the faster one.", "start": 1.7},
                {"speaker": "arjun", "text": "Then stop hiding in my past.", "start": 5.5},
            ],
        },
        {
            "id": "s08_clocktower_climb", "duration": 10.0,
            "environment": "clocktower", "grade": "sunset", "camera": "low_hero",
            "cast": [
                {"name": "arjun", "x": -0.45, "y": 0.0, "yaw": 0.0, "expression": "determination", "action": "look_up"},
            ],
            "dialogue": [
                {"speaker": "arjun", "text": "Two minutes left. No more running.", "start": 1.8},
            ],
        },
        {
            "id": "s09_clocktower_duel", "duration": 10.0,
            "environment": "clocktower", "grade": "sunset", "camera": "medium",
            "cast": [
                {"name": "arjun", "x": -0.78, "y": 0.0, "yaw": 0.0, "expression": "anger", "timeline": [
                    {"action": "guard", "start": 0.0, "end": 1.5},
                    {"action": "punch", "start": 1.5, "end": 2.8},
                    {"action": "dodge", "start": 2.8, "end": 4.0},
                    {"action": "flying_kick", "start": 4.0, "end": 6.1},
                    {"action": "guard", "start": 6.1, "end": 7.4},
                    {"action": "kick", "start": 7.4, "end": 9.0},
                    {"action": "idle", "start": 9.0, "end": 10.0},
                ]},
                {"name": "echo", "x": 0.85, "y": 0.0, "yaw": math.pi, "expression": "anger", "timeline": [
                    {"action": "guard", "start": 0.0, "end": 1.5},
                    {"action": "block", "start": 1.5, "end": 2.8},
                    {"action": "punch", "start": 2.8, "end": 4.0},
                    {"action": "block", "start": 4.0, "end": 6.1},
                    {"action": "guard", "start": 6.1, "end": 7.4},
                    {"action": "stagger", "start": 7.4, "end": 9.0},
                    {"action": "idle", "start": 9.0, "end": 10.0},
                ]},
            ],
            "dialogue": [
                {"speaker": "arjun", "text": "You're not ahead of me anymore!", "start": 6.1},
            ],
        },
        # CHAPTER 4: ONE STEP AHEAD (1:30 - 2:00)
        {
            "id": "s10_zero_intervention", "chapter": "CHAPTER 4 · ONE STEP AHEAD", "duration": 10.0,
            "environment": "clocktower", "grade": "noir", "camera": "dialogue",
            "cast": [
                {"name": "zero", "x": -0.92, "y": 0.0, "yaw": 0.0, "expression": "confidence", "action": "talk"},
                {"name": "echo", "x": 0.92, "y": 0.0, "yaw": math.pi, "expression": "sadness", "action": "listen"},
            ],
            "dialogue": [
                {"speaker": "zero", "text": "He stopped running from you.", "start": 1.6},
                {"speaker": "echo", "text": "Then I guess the race is over.", "start": 5.3},
            ],
        },
        {
            "id": "s11_bridge_resolution", "duration": 10.0,
            "environment": "skybridge", "grade": "warm", "camera": "dialogue",
            "cast": [
                {"name": "mira", "x": -0.90, "y": 0.0, "yaw": 0.0, "expression": "happiness", "action": "talk"},
                {"name": "arjun", "x": 0.90, "y": 0.0, "yaw": math.pi, "expression": "happiness", "action": "listen"},
            ],
            "dialogue": [
                {"speaker": "mira", "text": "You didn't defeat your shadow.", "start": 1.4},
                {"speaker": "arjun", "text": "No. I finally caught up to it.", "start": 5.2},
            ],
        },
        {
            "id": "s12_finale_horizon", "duration": 10.0,
            "environment": "clocktower", "grade": "sunset", "camera": "wide",
            "cast": [
                {"name": "arjun", "x": 0.0, "y": 0.0, "yaw": 0.0, "expression": "confidence", "walk_range": [-1.5, 1.4], "action": "walk"},
            ],
            "dialogue": [
                {"speaker": "arjun", "text": "And for the first time, it stayed behind me.", "start": 1.8},
            ],
        },
    ]


def _draw_chapter_card(rgb: np.ndarray, title: str, t: float) -> np.ndarray:
    """Sleek cinematic What If Hero chapter title overlay fading in/out over the first 2.6 seconds."""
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
    cx = (w - tw) * 0.5
    cy = int(h * 0.11)
    pad_x = 26
    dr.rounded_rectangle([cx - pad_x, cy - 10, cx + tw + pad_x, cy + sz + 14], radius=12, fill=(8, 12, 24, int(195 * alpha)), outline=(68, 232, 246, int(220 * alpha)), width=2)
    dr.text((cx, cy), title, font=font, fill=(255, 246, 224, int(255 * alpha)))
    return np.asarray(im, dtype=np.uint8)


def _synth_voice_line(speaker: str, text: str, tmp_dir: Path, idx: int) -> Tuple[np.ndarray, float]:
    """Generate distinct neural character voices via Kokoro ONNX (or espeak fallback) + FFmpeg polish."""
    vp = VOICE_PROFILES.get(speaker, VOICE_PROFILES["arjun"])
    raw_wav = tmp_dir / f"v_raw_{idx}.wav"
    fx_wav = tmp_dir / f"v_fx_{idx}.wav"
    used_kokoro = False
    try:
        import soundfile as sf
        import soundtrack

        if soundtrack.capabilities().get("kokoro"):
            audio, sr_k = soundtrack.engine().create(text, voice=vp["kokoro"], speed=vp["kspeed"])
            sf.write(str(raw_wav), audio, sr_k)
            used_kokoro = True
    except Exception as exc:
        print(f"  [warn] Kokoro fallback for {speaker}: {exc}", flush=True)
    if not used_kokoro:
        subprocess.run(
            ["espeak", "-v", "en-us", "-p", str(vp["pitch"]), "-s", str(vp["speed"]), "-w", str(raw_wav), text],
            check=True,
        )
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(raw_wav), "-af", vp["af"], "-ar", str(SR), "-ac", "1", str(fx_wav)],
        check=True,
    )
    with wave.open(str(fx_wav), "rb") as wf:
        frames = wf.readframes(wf.getnframes())
        data = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
    return data, len(data) / float(SR)


def _mouth_track_from_audio(samples: np.ndarray, total_frames: int, start_s: float) -> List[str]:
    codes = ["X"] * total_frames
    s_idx = int(start_s * FPS)
    hop = max(1, SR // FPS)
    for k in range(len(samples) // hop):
        fi = s_idx + k
        if 0 <= fi < total_frames:
            chunk = samples[k * hop : (k + 1) * hop]
            rms = float(np.sqrt(np.mean(chunk * chunk) + 1e-10))
            if rms < 0.025:
                codes[fi] = "X"
            elif rms < 0.08:
                codes[fi] = "B"
            elif rms < 0.16:
                codes[fi] = "C"
            else:
                codes[fi] = "D"
    return codes


def _build_master_score(
    total_dur: float,
    dialogue_spans: List[Tuple[float, float]],
    collisions_global: List[Tuple[float, bool]],
    scene_boundaries: List[float],
    clock_ranges: List[Tuple[float, float]],
) -> np.ndarray:
    """Synthesize a rich 4-chapter stereo cinematic score + Foley + auto-ducking in pure NumPy."""
    n = int(total_dur * SR)
    t = np.arange(n, dtype=np.float32) / float(SR)
    L = np.zeros(n, dtype=np.float32)
    R = np.zeros(n, dtype=np.float32)

    # Chord progressions per 30s act (frequencies in Hz)
    acts = [
        # Ch1: dark mystery (Dm - Bb - C - Am)
        [(146.83, 174.61, 220.00), (116.54, 146.83, 174.61), (130.81, 164.81, 196.00), (110.00, 130.81, 164.81)],
        # Ch2: driving momentum (Dm - F - C - G)
        [(146.83, 174.61, 220.00), (174.61, 220.00, 261.63), (130.81, 164.81, 196.00), (196.00, 246.94, 293.66)],
        # Ch3: dramatic duel tension (Dm - Bb - Gm - A7)
        [(146.83, 174.61, 220.00), (116.54, 146.83, 174.61), (196.00, 233.08, 293.66), (110.00, 138.59, 164.81)],
        # Ch4: heroic dawn uplift (D - A - Bm - G)
        [(146.83, 185.00, 220.00), (110.00, 138.59, 164.81), (123.47, 146.83, 185.00), (196.00, 246.94, 293.66)],
    ]

    for ai, chords in enumerate(acts):
        a0 = int(ai * 30.0 * SR)
        a1 = min(n, int((ai + 1) * 30.0 * SR))
        tt = t[a0:a1] - ai * 30.0
        seg_l = np.zeros(a1 - a0, dtype=np.float32)
        seg_r = np.zeros(a1 - a0, dtype=np.float32)
        bar_len = 5.0
        for b in range(6):
            ch = chords[b % 4]
            b0 = int(b * bar_len * SR)
            b1 = min(a1 - a0, int((b + 1) * bar_len * SR))
            bt = tt[b0:b1] - b * bar_len
            env = np.minimum(1.0, bt / 0.45) * np.minimum(1.0, np.maximum(0.0, (bar_len - bt) / 0.55))
            # Lush stereo detuned pad
            pad_l = sum(np.sin(2 * np.pi * f * bt) * 0.5 + np.sin(2 * np.pi * f * 1.003 * bt) * 0.3 for f in ch) * 0.08 * env
            pad_r = sum(np.sin(2 * np.pi * f * 0.997 * bt) * 0.5 + np.sin(2 * np.pi * f * bt) * 0.3 for f in ch) * 0.08 * env
            seg_l[b0:b1] += pad_l
            seg_r[b0:b1] += pad_r

        # Act-appropriate rhythmic bass pulse & soft arp
        bpm = [86.0, 114.0, 128.0, 96.0][ai]
        step = 60.0 / bpm
        steps = int(30.0 / step)
        for st in range(steps):
            p0 = int(st * step * SR)
            if p0 >= a1 - a0:
                break
            plen = min(int(step * 0.9 * SR), a1 - a0 - p0)
            pt = np.arange(plen, dtype=np.float32) / float(SR)
            bar_i = int((st * step) / bar_len) % 4
            root_f = chords[bar_i][0] * 0.5
            # Kick thump on beats 0, 2 (or every beat in Ch3 duel)
            if ai in (1, 2) or (st % 2 == 0):
                k_amp = 0.24 if ai == 2 else 0.16 if ai == 1 else 0.09
                f_sweep = 48.0 + 95.0 * np.exp(-pt * 24.0)
                kick = np.sin(2 * np.pi * np.cumsum(f_sweep) / SR) * np.exp(-pt * 14.0) * k_amp
                seg_l[p0 : p0 + plen] += kick
                seg_r[p0 : p0 + plen] += kick
            # Subtle plucky synth arp
            if ai in (1, 2, 3):
                note_f = chords[bar_i][st % 3] * (2.0 if ai == 2 else 1.5 if ai == 3 else 1.0)
                arp = np.sin(2 * np.pi * note_f * pt) * np.exp(-pt * 9.5) * (0.055 if ai == 2 else 0.038)
                pan = 0.65 if st % 2 == 0 else 0.35
                seg_l[p0 : p0 + plen] += arp * pan
                seg_r[p0 : p0 + plen] += arp * (1.0 - pan)
        # Smooth act crossfade envelope
        xf = min(int(0.8 * SR), len(seg_l) // 4)
        seg_l[:xf] *= np.linspace(0.2, 1.0, xf)
        seg_r[:xf] *= np.linspace(0.2, 1.0, xf)
        L[a0:a1] += seg_l
        R[a0:a1] += seg_r

    # Gentle clock ticks during clocktower scenes
    for c0, c1 in clock_ranges:
        for tick_t in np.arange(c0 + 0.5, c1, 1.0):
            idx = int(tick_t * SR)
            ml = min(int(0.055 * SR), n - idx)
            if ml > 0:
                pt = np.arange(ml, dtype=np.float32) / float(SR)
                freq = 1650.0 if int(tick_t) % 2 == 0 else 1280.0
                tick = np.sin(2 * np.pi * freq * pt) * np.exp(-pt * 85.0) * 0.06
                L[idx : idx + ml] += tick * 0.6
                R[idx : idx + ml] += tick * 0.4

    # Smooth scene transition whooshes
    rng = np.random.default_rng(42)
    for bt in scene_boundaries:
        idx = int(max(0.0, bt - 0.18) * SR)
        ml = min(int(0.45 * SR), n - idx)
        if ml > 0:
            pt = np.arange(ml, dtype=np.float32) / float(SR)
            env = np.sin(np.pi * pt / (ml / float(SR))) ** 2
            noise = rng.normal(0.0, 1.0, ml).astype(np.float32)
            # Lowpass smoothing for velvet cinematic whoosh
            k = np.ones(18, dtype=np.float32) / 18.0
            sw = np.convolve(noise, k, mode="same") * env * 0.18
            L[idx : idx + ml] += sw
            R[idx : idx + ml] += sw * 0.9

    # Thunderous impact booms on exact fight collisions!
    for ct, blocked in collisions_global:
        idx = int(ct * SR)
        ml = min(int(0.55 * SR), n - idx)
        if ml > 0:
            pt = np.arange(ml, dtype=np.float32) / float(SR)
            if blocked:
                sig = (np.sin(2 * np.pi * (420.0 * np.exp(-pt * 10.0)) * pt) * 0.25 + rng.normal(0, 0.12, ml).astype(np.float32)) * np.exp(-pt * 16.0)
            else:
                fs = 42.0 + 180.0 * np.exp(-pt * 22.0)
                sig = (np.sin(2 * np.pi * np.cumsum(fs) / SR) * 0.55 + rng.normal(0, 0.18, ml).astype(np.float32) * np.exp(-pt * 18.0)) * np.exp(-pt * 7.5)
            L[idx : idx + ml] += sig
            R[idx : idx + ml] += sig

    # Smooth sidechain-style music ducking during dialogue
    duck = np.ones(n, dtype=np.float32)
    for d0, d1 in dialogue_spans:
        i0 = max(0, int((d0 - 0.18) * SR))
        i1 = min(n, int((d1 + 0.22) * SR))
        duck[i0:i1] = 0.28
    # Smooth duck envelope (moving average ~120ms)
    win = int(0.12 * SR)
    duck_s = np.convolve(duck, np.ones(win, dtype=np.float32) / win, mode="same")
    L *= duck_s
    R *= duck_s

    # Gentle final 2.5s master fade-out
    fo = int(2.5 * SR)
    L[-fo:] *= np.linspace(1.0, 0.0, fo)
    R[-fo:] *= np.linspace(1.0, 0.0, fo)

    return np.stack([L, R], axis=1)


def render_episode_120s(out_mp4: Path, sheet_png: Path, report_json: Path):
    import vtk
    from vtk.util.numpy_support import vtk_to_numpy

    t0 = time.perf_counter()
    scenes = episode_scenes()
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    frames_per_scene = int(round(10.0 * FPS))
    total_frames = len(scenes) * frames_per_scene

    with tempfile.TemporaryDirectory(prefix="whatif120-") as tmp:
        td = Path(tmp)
        # 1. Pre-synthesize shaped voice lines & mouth tracks
        print("[1/3] Synthesizing shaped character voices...", flush=True)
        dialogue_spans: List[Tuple[float, float]] = []
        voice_placements: List[Tuple[int, np.ndarray]] = []
        mouth_by_scene: List[Dict[str, List[str]]] = []
        line_idx = 0
        for si, sc in enumerate(scenes):
            sc_start = si * 10.0
            m_map: Dict[str, List[str]] = {}
            for ev in sc.get("dialogue", []):
                wav_arr, dur = _synth_voice_line(ev["speaker"], ev["text"], td, line_idx)
                line_idx += 1
                ev["actual_duration"] = dur
                g_start = sc_start + float(ev["start"])
                dialogue_spans.append((g_start, g_start + dur))
                voice_placements.append((int(g_start * SR), wav_arr))
                m_map[ev["speaker"]] = _mouth_track_from_audio(wav_arr, frames_per_scene, float(ev["start"]))
            mouth_by_scene.append(m_map)

        # 2. Precompute poses + swept collisions for all scenes so SFX hit frame 0!
        print("[2/3] Solving poses, collisions & mastering stereo -14 LUFS soundtrack...", flush=True)
        all_poses: List[List[List[dict]]] = []
        all_collisions: List[List[dict]] = []
        collisions_global: List[Tuple[float, bool]] = []
        clock_ranges: List[Tuple[float, float]] = []
        for si, sc in enumerate(scenes):
            if sc["environment"] == "clocktower":
                clock_ranges.append((si * 10.0, (si + 1) * 10.0))
            cast_specs = sc["cast"]
            profiles = [get_profile(c["name"]) for c in cast_specs]
            sc_poses: List[List[dict]] = []
            sc_cols: List[dict] = []
            knock = [0.0] * len(cast_specs)
            prev_pts: Dict[int, np.ndarray] = {}
            hit_seen = set()
            m_map = mouth_by_scene[si]
            for fi in range(frames_per_scene):
                t = fi / float(FPS)
                u = fi / max(1, frames_per_scene - 1)
                cp: List[dict] = []
                for ci, cdef in enumerate(cast_specs):
                    prof = profiles[ci]
                    act = str(cdef.get("action", "idle"))
                    su = u
                    if "timeline" in cdef:
                        for seg in cdef["timeline"]:
                            if seg["start"] <= t <= seg["end"]:
                                act = seg["action"]
                                su = clamp((t - seg["start"]) / max(1e-4, seg["end"] - seg["start"]))
                                break
                    ev_sp = next((e for e in sc.get("dialogue", []) if e["speaker"] == prof.id and e["start"] <= t <= e["start"] + e.get("actual_duration", 1.8)), None)
                    m_tr = m_map.get(prof.id, [])
                    m_code = m_tr[fi] if fi < len(m_tr) else "X"
                    if ev_sp and act in ("idle", "listen"):
                        act = "talk"
                    imp_r = None
                    for col in reversed(sc_cols):
                        age = t - col["time"]
                        if col["defender"] == ci and 0.0 <= age < 0.40:
                            imp_r = {"impulse": smooth(age / 0.06) * (1.0 - smooth((age - 0.07) / 0.33)), "blocked": col["blocked"]}
                            break
                    pose = _solve_pose_v23(
                        prof, t, float(cdef.get("x", 0.0)) + knock[ci], float(cdef.get("y", 0.0)),
                        float(cdef.get("yaw", 0.0)), act, su, str(cdef.get("expression", prof.default_expression)),
                        m_code, bool(ev_sp), ci * 1.1, imp_r, cdef.get("walk_range"),
                    )
                    cp.append(pose)
                    knock[ci] *= 0.94
                if len(cp) >= 2:
                    for ai, di, pdir in ((0, 1, 1.0), (1, 0, -1.0)):
                        ap = cp[ai]
                        if not ap.get("strike_active"):
                            prev_pts.pop(ai, None)
                            continue
                        av = profile_collision_volumes(ap, profiles[ai])
                        dv = profile_collision_volumes(cp[di], profiles[di])
                        sp_n = "right_foot" if ap["action"] in ("kick", "flying_kick") else "right_hand"
                        cur_pt = av[sp_n][0]
                        prev_pt = prev_pts.get(ai, cur_pt)
                        prev_pts[ai] = cur_pt
                        key = (ai, ap["action"], int(t * 2))
                        if key in hit_seen:
                            continue
                        tgts = ["left_forearm", "right_forearm", "torso"] if cp[di]["is_blocking"] else ["torso", "head"]
                        for tp in tgts:
                            hit, hpt = swept_segment_sphere_hit(prev_pt, cur_pt, dv[tp][0], av[sp_n][1] + dv[tp][1] + 0.14)
                            if hit:
                                blocked = tp.endswith("forearm")
                                sc_cols.append({"frame": fi, "time": t, "attacker": ai, "defender": di, "point": hpt.tolist(), "blocked": blocked, "strength": 0.72 if blocked else 1.25})
                                collisions_global.append((si * 10.0 + t, blocked))
                                hit_seen.add(key)
                                knock[di] += pdir * (0.12 if blocked else 0.36)
                                break
                sc_poses.append(cp)
            all_poses.append(sc_poses)
            all_collisions.append(sc_cols)

        # Build stereo master score + overlay shaped voices + loudness normalize (-14 LUFS)
        boundaries = [i * 10.0 for i in range(1, len(scenes))]
        mix = _build_master_score(TOTAL_DURATION, dialogue_spans, collisions_global, boundaries, clock_ranges)
        for s_idx, v_arr in voice_placements:
            end_i = min(len(mix), s_idx + len(v_arr))
            if end_i > s_idx:
                v_seg = v_arr[: end_i - s_idx]
                mix[s_idx:end_i, 0] += v_seg
                mix[s_idx:end_i, 1] += v_seg
        mix = np.clip(mix, -0.98, 0.98)
        raw_mix_wav = td / "mix_raw.wav"
        norm_wav = td / "mix_norm.wav"
        with wave.open(str(raw_mix_wav), "wb") as wf:
            wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(SR)
            wf.writeframes((mix * 32767.0).astype(np.int16).tobytes())
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", str(raw_mix_wav),
             "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", str(SR), "-ac", "2", str(norm_wav)],
            check=True,
        )

        # 3. Stream all 12 scenes (2,880 frames at 960x540 @ 24fps) directly into FFmpeg H.264 + AAC
        print(f"[3/3] Rendering {total_frames} frames ({WIDTH}x{HEIGHT} @ {FPS}fps)...", flush=True)
        cmd = [
            "ffmpeg", "-y", "-v", "error",
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{WIDTH}x{HEIGHT}",
            "-r", str(FPS), "-i", "-", "-i", str(norm_wav),
            "-c:v", "libx264", "-preset", "fast", "-threads", "4",
            "-crf", "19", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-shortest",
            "-movflags", "+faststart", str(out_mp4),
        ]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        sheet_imgs: List[Image.Image] = []
        srng = random.Random(2026)
        sdirs = [unit(V(srng.uniform(-1, 1), srng.uniform(-0.6, 0.6), srng.uniform(-0.2, 1.0))) for _ in range(18)]

        try:
            for si, sc in enumerate(scenes):
                r = vtk.vtkRenderer()
                win = vtk.vtkRenderWindow()
                win.SetOffScreenRendering(1)
                win.SetSize(WIDTH, HEIGHT)
                win.SetMultiSamples(0)
                win.AddRenderer(r)
                if hasattr(r, "UseFXAAOn"):
                    r.UseFXAAOn()
                for lpos, lcol, li in [
                    ((-5.6, -6.5, 8.2), (1.0, 0.88, 0.74), 1.15),
                    ((5.4, 4.4, 5.8), (0.42, 0.80, 1.0), 0.84),
                    ((0.0, -8.2, 2.8), (0.92, 0.94, 1.0), 0.44),
                ]:
                    l = vtk.vtkLight()
                    l.SetLightTypeToSceneLight(); l.SetPosition(*lpos); l.SetFocalPoint(0, 0, 1.15)
                    l.SetColor(*lcol); l.SetIntensity(li); r.AddLight(l)

                mappers = create_v23_mappers()
                env_h = build_environment(r, mappers, sc["environment"])
                rigs = [CelCharacterRigV23(r, mappers, get_profile(c["name"]), outline=True) for c in sc["cast"]]
                profiles = [rg.profile for rg in rigs]

                sparks = []
                for _ in range(18):
                    ac = vtk.vtkActor(); ac.SetMapper(mappers["sphere"]); ac.GetProperty().LightingOff()
                    ac.SetScale(0.001, 0.001, 0.001); r.AddActor(ac); sparks.append(ac)
                shock = vtk.vtkActor(); shock.SetMapper(mappers["ring"]); shock.GetProperty().LightingOff()
                shock.SetScale(0.001, 0.001, 0.001); r.AddActor(shock)

                cam = r.GetActiveCamera(); cam.SetViewUp(0, 0, 1)
                grab = vtk.vtkWindowToImageFilter(); grab.SetInput(win); grab.ReadFrontBufferOff(); grab.SetInputBufferTypeToRGB()
                sc_poses = all_poses[si]
                sc_cols = all_collisions[si]
                cam_mode = sc["camera"]
                grade = sc["grade"]
                ch_title = sc.get("chapter", "")

                for fi in range(frames_per_scene):
                    t = fi / float(FPS)
                    u = fi / max(1, frames_per_scene - 1)
                    cp = sc_poses[fi]
                    for ci, rg in enumerate(rigs):
                        gaze = cp[1 - ci]["head"] if len(cp) == 2 else None
                        rg.apply_pose(cp[ci], t, gaze)
                    animate_env_handles(env_h, t, t * 2.0, 0.55 + 0.35 * math.sin(t * 4.0), 0.55)

                    active_c = next(((t - c["time"], c) for c in reversed(sc_cols) if 0.0 <= t - c["time"] < 0.36), None)
                    if active_c:
                        dt, col = active_c
                        cu = dt / 0.36
                        p0 = V(*col["point"])
                        rgb_c = (0.30, 0.96, 1.0) if col["blocked"] else (1.0, 0.84, 0.24)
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

                    sh_x, sh_z = 0.0, 0.0
                    if active_c and not active_c[1]["blocked"] and active_c[0] < 0.24:
                        dt_s, col_s = active_c
                        amp = (1.0 - dt_s / 0.24) * 0.11 * col_s["strength"]
                        sh_x = math.sin(dt_s * 95.0) * amp
                        sh_z = math.cos(dt_s * 120.0) * amp * 0.7

                    ev_cam = next((e for e in sc.get("dialogue", []) if e["start"] - 0.15 <= t <= e["start"] + e.get("actual_duration", 1.8) + 0.25), None)
                    if ev_cam and cam_mode == "dialogue":
                        sp_i = next((i for i, pf in enumerate(profiles) if pf.id == ev_cam["speaker"]), 0)
                        hd = cp[sp_i]["head"]
                        sgn = 1.0 if sp_i == 0 else -1.0
                        cam.SetPosition(float(hd[0]) + sgn * 0.85, -2.35, float(hd[2]) + 0.05)
                        cam.SetFocalPoint(float(hd[0]), float(hd[1]), float(hd[2]) - 0.05)
                        cam.SetViewAngle(34.0)
                    elif cam_mode == "medium" and len(cp) >= 2:
                        mx = float(np.mean([float(p["hip"][0]) for p in cp]))
                        if ev_cam:
                            sp_i = next((i for i, pf in enumerate(profiles) if pf.id == ev_cam["speaker"]), 0)
                            hd = cp[sp_i]["head"]
                            sgn = 1.0 if sp_i == 0 else -1.0
                            cam.SetPosition(float(hd[0]) + sgn * 0.90 + sh_x, -2.65, float(hd[2]) + 0.06 + sh_z)
                            cam.SetFocalPoint(float(hd[0]), float(hd[1]), float(hd[2]) - 0.06)
                            cam.SetViewAngle(34.0)
                        elif u < 0.16:
                            cam.SetPosition(mx - 0.5 + sh_x, -6.2, 1.88 + sh_z)
                            cam.SetFocalPoint(mx, 0.2, 1.24); cam.SetViewAngle(37.0)
                        elif u < 0.72:
                            cam.SetPosition(mx + 0.35 * math.sin(t * 0.7) + sh_x, -5.45, 1.62 + sh_z)
                            cam.SetFocalPoint(mx, 0.1, 1.30); cam.SetViewAngle(37.0)
                        else:
                            cam.SetPosition(mx - 0.85 + sh_x, -4.55, 1.02 + sh_z)
                            cam.SetFocalPoint(mx, 0.0, 1.28); cam.SetViewAngle(36.0)
                    elif cam_mode == "low_hero":
                        cam.SetPosition(lerp(-0.9, 0.35, smooth(u)), lerp(-5.8, -4.5, smooth(u)), lerp(0.95, 1.32, smooth(u)))
                        cam.SetFocalPoint(0.0, 0.1, 1.35); cam.SetViewAngle(37.0)
                    else:
                        mx = float(np.mean([float(p["hip"][0]) for p in cp]))
                        cam.SetPosition(mx + 0.25 * math.sin(t * 0.45), -5.85, 1.82)
                        cam.SetFocalPoint(mx, 0.25, 1.24); cam.SetViewAngle(37.0)

                    r.ResetCameraClippingRange()
                    win.Render(); grab.Modified(); grab.Update()
                    rgb = vtk_to_numpy(grab.GetOutput().GetPointData().GetScalars()).reshape(HEIGHT, WIDTH, 3)[::-1].copy()
                    rgb = apply_color_grade(rgb, grade)

                    # Smooth brief dip fade on scene boundaries
                    if fi < 6:
                        rgb = (rgb.astype(np.float32) * (fi / 6.0)).astype(np.uint8)
                    elif fi >= frames_per_scene - 6:
                        rgb = (rgb.astype(np.float32) * ((frames_per_scene - 1 - fi) / 6.0)).astype(np.uint8)

                    if ch_title:
                        rgb = _draw_chapter_card(rgb, ch_title, t)

                    ev_now = next((e for e in sc.get("dialogue", []) if e["start"] - 0.06 <= t <= e["start"] + e.get("actual_duration", 1.5) + 0.18), None)
                    if ev_now:
                        prog = (t - ev_now["start"]) / max(0.3, ev_now.get("actual_duration", 1.5))
                        rgb = draw_kinetic_caption(rgb, ev_now["text"], ev_now["speaker"], prog)

                    if fi == int(frames_per_scene * 0.48):
                        sheet_imgs.append(Image.fromarray(rgb).resize((426, 240), Image.Resampling.LANCZOS))
                    proc.stdin.write(rgb.tobytes())
                win.Finalize()
                print(f"  [scene {si+1:02d}/12] {sc['id']} ({sc['environment']}) collisions={len(sc_cols)}", flush=True)
            proc.stdin.close()
            assert proc.wait() == 0
        finally:
            if proc.poll() is None:
                proc.kill(); proc.wait()

    # Build 4x3 contact sheet showing ALL 12 scenes!
    sh = Image.new("RGB", (426 * 4, 240 * 3), (10, 12, 20))
    for i, im in enumerate(sheet_imgs[:12]):
        sh.paste(im, ((i % 4) * 426, (i // 4) * 240))
    sh.save(sheet_png)

    rep = {
        "title": "What If Your Shadow Ran Ahead Of You?",
        "output": str(out_mp4),
        "resolution": f"{WIDTH}x{HEIGHT}",
        "fps": FPS,
        "duration_s": TOTAL_DURATION,
        "frames": total_frames,
        "scenes": len(scenes),
        "collisions_total": len(collisions_global),
        "audio": "Stereo 44.1kHz 4-chapter evolving score + espeak EQ/reverb-shaped voices (arjun/echo/mira/zero) + auto-ducking + SFX + -14 LUFS loudnorm",
        "render_seconds": round(time.perf_counter() - t0, 2),
        "peak_rss_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0, 1),
        "size_bytes": out_mp4.stat().st_size,
    }
    report_json.write_text(json.dumps(rep, indent=2), encoding="utf-8")
    print(f"DONE -> {out_mp4} ({rep['size_bytes'] / 1024 / 1024:.2f} MB) in {rep['render_seconds']}s", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out-dir", default="whatif_120s_out")
    args = p.parse_args()
    od = Path(args.out_dir).resolve()
    render_episode_120s(od / "shadow_ahead_120s.mp4", od / "shadow_ahead_120s_sheet.png", od / "shadow_ahead_120s_report.json")
