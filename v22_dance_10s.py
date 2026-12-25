#!/usr/bin/env python3
"""10-second beat-synced 3D dance video featuring the new character Luna + original song.

Reuses V22's connected VtkCharacterRig and exact two-bone IK solver so limbs stay
consistent, feet plant cleanly, and hoodie drawstrings whip with the rhythm.
"""
from __future__ import annotations

import argparse
import math
import random
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np
import vtk
from PIL import Image, ImageDraw, ImageFont
from vtk.util.numpy_support import vtk_to_numpy

from v22_characters import (
    V,
    Z,
    VtkCharacterRig,
    bone_lengths,
    clamp,
    get_character_spec,
    solve_ik2,
    unit,
)
from v22_engine import _create_vtk_mappers

DURATION = 10.0
BPM = 124.0
BEAT_SEC = 60.0 / BPM
RATE = 44100


def smooth(u: float) -> float:
    u = clamp(u, 0.0, 1.0)
    return u * u * (3.0 - 2.0 * u)


def lerp(a: float, b: float, u: float) -> float:
    return a + (b - a) * u


def make_dance_song(tmp_dir: Path, fps: int = 30) -> tuple[Path, np.ndarray, np.ndarray]:
    """Synthesize a catchy, original 124 BPM upbeat synthwave-pop 10-second song.

    Returns (wav_path, bass_energy_per_frame, mid_energy_per_frame).
    """
    n = int(round(DURATION * RATE))
    t = np.arange(n, dtype=np.float64) / RATE
    rng = np.random.default_rng(124)

    beat_pos = t / BEAT_SEC
    beat_i = np.floor(beat_pos).astype(np.int64)
    beat_u = beat_pos - beat_i

    eighth_pos = t / (BEAT_SEC * 0.5)
    eighth_i = np.floor(eighth_pos).astype(np.int64)
    eighth_u = eighth_pos - eighth_i

    # Chord progression (Fmaj7 -> G6 -> Em7 -> Am7) — bright upbeat groove!
    # Frequencies in Hz
    chords = [
        (174.61, 220.00, 261.63, 329.63),  # Fmaj7
        (196.00, 246.94, 293.66, 329.63),  # G6
        (164.81, 196.00, 246.94, 293.66),  # Em7
        (220.00, 261.63, 329.63, 392.00),  # Am7
    ]
    bar_i = (beat_i // 4) % 4

    # 1. Punchy 4-on-the-floor kick drum
    kick_env = np.exp(-beat_u * 9.8)
    kick_freq = 48.0 + 108.0 * np.exp(-beat_u * 24.0)
    kick = np.sin(2.0 * np.pi * kick_freq * beat_u * BEAT_SEC) * kick_env * 0.42

    # 2. Crisp clap/snare on beats 2 & 4
    snare_mask = ((beat_i % 2) == 1).astype(np.float64)
    snare_env = np.exp(-beat_u * 18.0) * snare_mask
    snare_noise = np.convolve(rng.normal(0.0, 1.0, n), np.ones(6) / 6.0, mode="same")
    snare = (snare_noise * 0.28 + np.sin(2.0 * np.pi * 195.0 * t) * 0.10) * snare_env

    # 3. Shimmering offbeat hi-hat
    hat_u = (beat_pos + 0.5) % 1.0
    hat_env = np.exp(-hat_u * 42.0)
    hat = rng.normal(0.0, 1.0, n) * hat_env * 0.085

    # 4. Bouncy funky octave bassline (eighth notes)
    bass_roots = np.array([87.31, 98.00, 82.41, 110.00])
    b_hz = bass_roots[bar_i] * np.where((eighth_i % 2) == 1, 2.0, 1.0)
    b_env = np.exp(-eighth_u * 5.2) * (0.65 + 0.35 * (eighth_u < 0.08))
    bass_phase = 2.0 * np.pi * np.cumsum(b_hz) / RATE
    bass = (0.20 * np.sin(bass_phase) + 0.08 * np.sin(2.0 * bass_phase) + 0.04 * np.sin(3.0 * bass_phase)) * b_env

    # 5. Warm shimmering synth pad / chord stabs
    pad = np.zeros(n, dtype=np.float64)
    stab_env = 0.55 + 0.45 * np.exp(-beat_u * 6.0)
    for ci, chord in enumerate(chords):
        m = (bar_i == ci)
        if not np.any(m):
            continue
        tm = t[m]
        val = np.zeros_like(tm)
        for hz in chord:
            val += np.sin(2.0 * np.pi * hz * tm) * 0.032 + np.sin(2.0 * np.pi * (hz * 1.004) * tm) * 0.018
        pad[m] = val * stab_env[m]

    # 6. Catchy bright lead melody (16-step upbeat hook!)
    melody_notes = [
        523.25, 0, 659.25, 587.33, 523.25, 0, 440.00, 523.25,
        587.33, 0, 659.25, 783.99, 659.25, 587.33, 523.25, 0,
        493.88, 0, 587.33, 659.25, 783.99, 0, 659.25, 587.33,
        659.25, 783.99, 880.00, 0, 783.99, 659.25, 523.25, 0,
    ]
    step_hz = np.array([melody_notes[int(k) % len(melody_notes)] for k in eighth_i], dtype=np.float64)
    active = (step_hz > 0).astype(np.float64)
    m_phase = 2.0 * np.pi * np.cumsum(np.maximum(1.0, step_hz)) / RATE
    m_env = np.minimum(1.0, eighth_u * 26.0) * np.exp(-eighth_u * 4.2) * active
    lead = (0.14 * np.sin(m_phase) + 0.05 * np.sin(2.0 * m_phase) + 0.025 * np.sin(3.0 * m_phase)) * m_env

    # Sparkly final chord shimmer in the last 0.8s
    fin_mask = t >= 9.0
    if np.any(fin_mask):
        tf = t[fin_mask] - 9.0
        shimmer = np.zeros_like(tf)
        for hz in (523.25, 659.25, 783.99, 1046.50):
            shimmer += np.sin(2.0 * np.pi * hz * tf) * 0.045
        lead[fin_mask] = lead[fin_mask] * 0.3 + shimmer * np.exp(-tf * 1.6)

    # Gentle stereo-like width via slight echo on lead
    delay = int(BEAT_SEC * 0.75 * RATE)
    lead_echo = np.zeros(n, dtype=np.float64)
    lead_echo[delay:] = lead[:-delay] * 0.28

    fade_in = np.clip(t / 0.12, 0.0, 1.0)
    fade_out = np.clip((DURATION - t) / 0.38, 0.0, 1.0)
    mono = np.tanh((kick + snare + hat + bass + pad + lead + lead_echo) * 1.15) * fade_in * fade_out * 0.90

    # Stereo L/R slight pan on echo/pad for lively music feel
    left = np.clip(mono + lead_echo * 0.12, -1.0, 1.0)
    right = np.clip(mono - lead_echo * 0.12, -1.0, 1.0)
    stereo = np.empty(n * 2, dtype="<i2")
    stereo[0::2] = (left * 32767).astype("<i2")
    stereo[1::2] = (right * 32767).astype("<i2")

    wav_path = tmp_dir / "luna_dance_song.wav"
    with wave.open(str(wav_path), "wb") as wf:
        wf.setparams((2, 2, RATE, 0, "NONE", "NONE"))
        wf.writeframes(stereo.tobytes())

    # Compute exact per-frame bass & mid energy for reactive stage equalizer bars!
    total_frames = int(round(DURATION * fps))
    hop = max(1, RATE // fps)
    bass_e = np.zeros(total_frames, dtype=np.float32)
    mid_e = np.zeros(total_frames, dtype=np.float32)
    for fi in range(total_frames):
        a = fi * hop
        b = min(n, a + hop)
        if b > a:
            bass_e[fi] = float(np.sqrt(np.mean((kick[a:b] + bass[a:b]) ** 2)))
            mid_e[fi] = float(np.sqrt(np.mean((lead[a:b] + pad[a:b] + snare[a:b]) ** 2)))
    bass_e = np.clip(bass_e / max(0.05, float(bass_e.max())), 0.0, 1.0)
    mid_e = np.clip(mid_e / max(0.05, float(mid_e.max())), 0.0, 1.0)
    return wav_path, bass_e, mid_e


def solve_dance_pose(spec, t: float, beat: float) -> dict:
    """Expressive multi-phase choreography synced strictly to every beat of the 124 BPM song."""
    s = spec.scale
    w = spec.width
    bl = bone_lengths(spec)
    ankle_z = bl["ankle_height"]

    # Base bounce synced to quarter-note beat!
    pulse = abs(math.sin(beat * math.pi)) ** 0.85
    sway_wave = math.sin(beat * math.pi * 0.5)
    hip_z = bl["thigh"] + bl["shin"] - 0.05 * s + ankle_z - pulse * 0.075 * s

    yaw = -math.pi * 0.5  # face front toward camera (-Y)
    root_x = 0.0
    root_y = 0.0
    air_z = 0.0
    spine_yaw = 0.0
    spine_pitch = 0.04
    hip_shift_s = 0.0
    head_yaw_rel = 0.0
    head_pitch = -0.05 * pulse
    expr = "happiness"
    mouth = "C" if math.sin(beat * math.pi * 2.0) > -0.15 else "B"
    blink = 0.0

    # Local foot targets (forward, lateral, lift)
    fl = [0.02 * s, 0.145 * s * w, 0.0]
    fr = [0.02 * s, -0.145 * s * w, 0.0]
    # Local hand targets (forward, lateral, up relative to chest)
    hl = [0.22 * s, 0.30 * s * w, 0.0]
    hr = [0.22 * s, -0.30 * s * w, 0.0]

    if t < 1.94:
        # Phase 1: Groove Intro — bouncing hips, shoulder pops, big grin & playful wink!
        hip_shift_s = 0.095 * s * sway_wave
        root_x = 0.10 * sway_wave
        spine_yaw = 0.22 * sway_wave
        head_yaw_rel = -0.14 * sway_wave
        hl = [0.28 * s, (0.34 + 0.08 * sway_wave) * s * w, (0.04 + 0.18 * pulse) * s]
        hr = [0.28 * s, (-0.34 + 0.08 * sway_wave) * s * w, (0.04 + 0.18 * (1.0 - pulse)) * s]
        if 1.15 < t < 1.55:
            blink = 0.85
            expr = "happiness"
    elif t < 3.88:
        # Phase 2: Two-Step Side Shuffle & Sweeping Arm Wave!
        step_sin = math.sin((beat - 4.0) * math.pi)
        root_x = 0.36 * math.sin((beat - 4.0) * math.pi * 0.5)
        hip_shift_s = 0.08 * s * step_sin
        spine_yaw = 0.30 * step_sin
        # Crisp alternating step lift on each beat
        if step_sin >= 0:
            fl[2] = 0.13 * s * (abs(step_sin) ** 0.7)
            fl[1] = 0.18 * s * w
        else:
            fr[2] = 0.13 * s * (abs(step_sin) ** 0.7)
            fr[1] = -0.18 * s * w
        # Sweeping wave arms arcing up overhead!
        arm_ang = (beat - 4.0) * math.pi * 0.5
        hl = [0.26 * s, (0.40 + 0.10 * math.cos(arm_ang)) * s * w, (0.28 + 0.26 * math.sin(arm_ang)) * s]
        hr = [0.26 * s, (-0.40 + 0.10 * math.cos(arm_ang)) * s * w, (0.28 - 0.26 * math.sin(arm_ang)) * s]
        mouth = "D" if pulse > 0.65 else "C"
    elif t < 5.82:
        # Phase 3: Energetic 360° Spin Turn!
        u = clamp((t - 3.88) / 1.94)
        spin_u = smooth(clamp((u - 0.12) / 0.72))
        yaw = -math.pi * 0.5 + spin_u * 2.0 * math.pi
        hip_z -= 0.06 * s * math.sin(u * math.pi)
        flare = math.sin(u * math.pi)
        hl = [0.16 * s, (0.46 + 0.10 * flare) * s * w, (0.14 + 0.18 * flare) * s]
        hr = [0.16 * s, (-0.46 - 0.10 * flare) * s * w, (0.14 + 0.18 * flare) * s]
        fl[2] = 0.08 * s * abs(math.sin(spin_u * math.pi * 2.0))
        expr = "surprise" if 0.35 < u < 0.7 else "happiness"
        mouth = "F" if 0.35 < u < 0.7 else "D"
    elif t < 7.76:
        # Phase 4: Double Jump Pop & Skyward Fist Pumps!
        local_b = beat - 12.0
        hop_u = local_b % 1.0
        if 0.0 <= local_b < 2.0 or 2.0 <= local_b < 4.0:
            air_z = 0.32 * s * (math.sin(hop_u * math.pi) ** 1.15)
        alt = 1.0 if int(local_b) % 2 == 0 else -1.0
        spine_yaw = 0.24 * alt
        spine_pitch = -0.06
        if alt > 0:
            hr = [0.22 * s, -0.24 * s * w, (0.50 + 0.12 * pulse) * s]
            hl = [0.26 * s, 0.32 * s * w, -0.04 * s]
        else:
            hl = [0.22 * s, 0.24 * s * w, (0.50 + 0.12 * pulse) * s]
            hr = [0.26 * s, -0.32 * s * w, -0.04 * s]
        fl[2] = 0.12 * s * (air_z / max(0.01, 0.32 * s))
        fr[2] = 0.08 * s * (air_z / max(0.01, 0.32 * s))
        mouth = "D"
    else:
        # Phase 5: Freestyle Groove & Iconic Finale Pose!
        if t < 8.95:
            hip_shift_s = 0.11 * s * sway_wave
            spine_yaw = 0.26 * sway_wave
            hl = [0.26 * s, 0.44 * s * w, (0.34 + 0.14 * pulse) * s]
            hr = [0.26 * s, -0.44 * s * w, (0.34 + 0.14 * (1.0 - pulse)) * s]
            fr[2] = 0.11 * s * max(0.0, math.sin(beat * math.pi))
            fl[2] = 0.11 * s * max(0.0, -math.sin(beat * math.pi))
        else:
            # Clean celebratory star finale pose!
            fin = smooth((t - 8.95) / 0.35)
            yaw = -math.pi * 0.5 + 0.22 * fin
            hip_z = bl["thigh"] + bl["shin"] - 0.03 * s + ankle_z
            spine_yaw = -0.18 * fin
            head_yaw_rel = 0.10 * fin
            head_pitch = -0.06 * fin
            fl = [0.16 * s, 0.20 * s * w, 0.0]
            fr = [-0.10 * s, -0.18 * s * w, 0.0]
            hl = [0.20 * s, 0.46 * s * w, 0.48 * s * fin]
            hr = [0.30 * s, -0.32 * s * w, 0.06 * s]
            mouth = "D"
            expr = "happiness"

    # Build hierarchical joints
    f = V(math.cos(yaw), math.sin(yaw), 0.0)
    side = V(-f[1], f[0], 0.0)
    root = V(root_x, root_y, air_z)
    hip = root + side * hip_shift_s + Z * hip_z

    chest_yaw = yaw + spine_yaw
    fc = V(math.cos(chest_yaw), math.sin(chest_yaw), 0.0)
    sc = V(-fc[1], fc[0], 0.0)

    # Clamp hip height so standing feet stay strictly grounded
    ankles_raw = [
        V(root_x, root_y, ankle_z + air_z) + f * fr[0] + side * fr[1] + Z * fr[2],
        V(root_x, root_y, ankle_z + air_z) + f * fl[0] + side * fl[1] + Z * fl[2],
    ]
    max_reach = bl["thigh"] + bl["shin"] - 0.008 * s
    for k, sg in enumerate((-1.0, 1.0)):
        hp = hip + side * (sg * 0.118 * s * w)
        horiz = float(np.linalg.norm((ankles_raw[k] - hp)[:2]))
        if horiz < max_reach:
            max_z = ankles_raw[k][2] + math.sqrt(max(0.0, max_reach * max_reach - horiz * horiz))
            hip[2] = min(hip[2], max_z)

    spine = hip + Z * bl["pelvis_to_spine"] + fc * (math.sin(spine_pitch) * 0.12 * s)
    chest = spine + Z * (math.cos(spine_pitch) * bl["spine_to_chest"]) + fc * (math.sin(spine_pitch) * bl["spine_to_chest"])
    neck = chest + Z * bl["chest_to_neck"]
    head = neck + Z * bl["neck_to_head"]

    legs = []
    for k, sg in enumerate((-1.0, 1.0)):
        hp = hip + side * (sg * 0.118 * s * w)
        kn, ak = solve_ik2(hp, ankles_raw[k], bl["thigh"], bl["shin"], f)
        ak[2] = max(ankle_z, ak[2])
        legs.append((hp, kn, ak))

    arms = []
    for k, (ht, sg) in enumerate(((hr, -1.0), (hl, 1.0))):
        sh = chest + sc * (sg * 0.255 * s * w) + Z * (0.105 * s)
        target = chest + fc * ht[0] + sc * ht[1] + Z * ht[2]
        eh = -fc * 0.35 + sc * (sg * 0.65) - Z * 0.35
        el, ha = solve_ik2(sh, target, bl["upper_arm"], bl["forearm"], eh)
        arms.append((sh, el, ha))

    # Secondary physics sway for Luna's drawstrings bouncing on the beat!
    sway = (sway_wave * 0.95, pulse * 0.65 * (-1.0 if 3.88 < t < 5.82 else 1.0))

    return {
        "root": root, "hip": hip, "spine": spine, "chest": chest, "neck": neck, "head": head,
        "yaw": yaw, "chest_yaw": chest_yaw, "head_yaw": chest_yaw + head_yaw_rel, "head_pitch": head_pitch,
        "arms": arms, "legs": legs, "foot_dirs": (f, f), "foot_pitches": (0.0, 0.0),
        "expression": expr, "mouth_shape": mouth, "blink": blink, "string_sway": sway,
    }


def render_dance_video(output_path: str, width: int = 1280, height: int = 720, fps: int = 30, sheet_path: str | None = None):
    out = Path(output_path).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    total_frames = int(round(DURATION * fps))

    with tempfile.TemporaryDirectory(prefix="luna-dance-") as tmp:
        print("Composing original 124 BPM pop/synthwave song...", flush=True)
        wav_path, bass_e, mid_e = make_dance_song(Path(tmp), fps=fps)

        r = vtk.vtkRenderer()
        r.SetBackground(0.24, 0.10, 0.36)      # Vibrant synthwave magenta-violet horizon
        r.SetBackground2(0.05, 0.07, 0.20)     # Deep midnight zenith
        r.GradientBackgroundOn()
        win = vtk.vtkRenderWindow()
        win.SetOffScreenRendering(1)
        win.SetSize(width, height)
        win.SetMultiSamples(0)
        win.AddRenderer(r)
        if hasattr(r, "UseFXAAOn"):
            r.UseFXAAOn()

        # Colorful stage lighting (warm pink key + electric cyan rim + crisp white front fill)
        for pos, col, intensity in [
            ((-4.5, -5.5, 6.8), (1.0, 0.80, 0.90), 1.15),
            ((4.8, 3.8, 5.2), (0.30, 0.92, 1.0), 0.95),
            ((0.0, -7.2, 2.4), (0.95, 0.96, 1.0), 0.52),
        ]:
            l = vtk.vtkLight()
            l.SetLightTypeToSceneLight()
            l.SetPosition(*pos)
            l.SetFocalPoint(0, 0, 1.15)
            l.SetColor(*col)
            l.SetIntensity(intensity)
            r.AddLight(l)

        mappers = _create_vtk_mappers()

        def stage_obj(color, scale, pos, kind="box", lit=True, opacity=1.0):
            ac = vtk.vtkActor()
            ac.SetMapper(mappers[kind])
            ac.SetScale(*scale)
            ac.SetPosition(*pos)
            pr = ac.GetProperty()
            pr.SetColor(*color)
            pr.SetAmbient(0.32)
            pr.SetDiffuse(0.72)
            pr.SetSpecular(0.22)
            pr.SetSpecularPower(26)
            if not lit:
                pr.LightingOff()
            if opacity < 1.0:
                pr.SetOpacity(opacity)
            r.AddActor(ac)
            return ac

        # Glossy neon dance stage floor + glowing grid
        stage_obj((0.11, 0.12, 0.22), (8.0, 5.0, 0.10), (0, 0, -0.10), "box")
        for gx in range(-6, 7):
            stage_obj((0.28, 0.18, 0.48), (0.015, 4.2, 0.004), (gx, 0, 0.002), "box", lit=False)
        for gy in range(-3, 5):
            stage_obj((0.18, 0.48, 0.58), (6.5, 0.015, 0.004), (0, gy, 0.003), "box", lit=False)

        # Glowing pulsing stage rings under Luna's feet
        ring_outer = stage_obj((0.96, 0.26, 0.58), (1.35, 1.35, 0.25), (0, 0, 0.015), "ring", lit=False, opacity=0.85)
        ring_inner = stage_obj((0.22, 0.94, 0.92), (0.85, 0.85, 0.22), (0, 0, 0.025), "ring", lit=False, opacity=0.92)

        # Music-reactive glowing equalizer bars behind Luna!
        num_eq = 15
        eq_bars = []
        eq_colors = [
            (0.96, 0.26, 0.58), (0.98, 0.54, 0.22), (1.0, 0.84, 0.28),
            (0.24, 0.92, 0.88), (0.36, 0.62, 1.0),
        ]
        for i in range(num_eq):
            x = (i - (num_eq - 1) / 2.0) * 0.48
            eq_bars.append(stage_obj(eq_colors[i % len(eq_colors)], (0.17, 0.08, 0.4), (x, 2.85, 0.4), "box", lit=False, opacity=0.92))

        # Distant sparkling city skyline backdrop
        rng = random.Random(99)
        for i in range(-10, 11):
            x = i * 1.55
            h = rng.uniform(1.1, 3.2)
            stage_obj((0.10, 0.11, 0.24), (0.62, 0.60, h), (x, 7.6, h - 1.6), "box")
            wc = (0.96, 0.34, 0.66) if i % 3 == 0 else (0.28, 0.92, 0.96) if i % 3 == 1 else (1.0, 0.82, 0.38)
            for zz in np.arange(0.4, 2 * h - 1.8, 0.65):
                if rng.random() > 0.35:
                    stage_obj(wc, (0.10, 0.02, 0.13), (x, 6.98, zz), "box", lit=False)

        # Floating ambient sparkle particles reacting to the song!
        sparks = []
        sp_meta = []
        for i in range(22):
            col = (0.98, 0.38, 0.68) if i % 3 == 0 else (0.32, 0.96, 0.94) if i % 3 == 1 else (1.0, 0.88, 0.42)
            sparks.append(stage_obj(col, (0.04, 0.04, 0.04), (0, 0, 1), "sphere", lit=False, opacity=0.85))
            sp_meta.append((rng.uniform(0, 2 * math.pi), rng.uniform(1.6, 3.4), rng.uniform(0.6, 2.8), rng.uniform(0.4, 0.9)))

        # Build reusable V22 character rig for Luna!
        spec = get_character_spec("luna")
        luna = VtkCharacterRig(r, mappers, spec)

        cam = r.GetActiveCamera()
        cam.SetViewUp(0, 0, 1)
        grab = vtk.vtkWindowToImageFilter()
        grab.SetInput(win)
        grab.ReadFrontBufferOff()
        grab.SetInputBufferTypeToRGB()

        fp = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        font_tag = ImageFont.truetype(fp, 24) if Path(fp).exists() else ImageFont.load_default()

        cmd = [
            "ffmpeg", "-y", "-v", "error",
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{height}",
            "-r", str(fps), "-i", "-",
            "-i", str(wav_path),
            "-c:v", "libx264", "-preset", "fast", "-threads", "4",
            "-crf", "19", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-shortest",
            "-movflags", "+faststart", str(out),
        ]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        sample_idxs = set(np.linspace(0, total_frames - 1, 9, dtype=int).tolist()) if sheet_path else set()
        sheet_imgs = []

        print(f"Rendering {total_frames} frames ({width}x{height} @ {fps} fps) -> {out}", flush=True)
        try:
            for fi in range(total_frames):
                t = fi / float(fps)
                beat = t / BEAT_SEC
                be = float(bass_e[fi])
                me = float(mid_e[fi])

                pose = solve_dance_pose(spec, t, beat)
                luna.apply_pose(pose, t)

                # Animate beat-reactive floor rings
                rs1 = 1.22 + 0.34 * be
                rs2 = 0.78 + 0.24 * me
                ring_outer.SetScale(rs1, rs1, 0.25)
                ring_inner.SetScale(rs2, rs2, 0.22)

                # Animate reactive equalizer wall
                for i, bar in enumerate(eq_bars):
                    dist_c = abs(i - (num_eq - 1) / 2.0) / ((num_eq - 1) / 2.0)
                    wave = 0.5 + 0.5 * math.sin(beat * math.pi * 1.5 - dist_c * 3.8)
                    bh = 0.24 + (1.45 * (1.0 - 0.55 * dist_c) * be + 0.95 * me) * (0.45 + 0.55 * wave)
                    x = (i - (num_eq - 1) / 2.0) * 0.48
                    bar.SetScale(0.17, 0.08, bh)
                    bar.SetPosition(x, 2.85, bh)

                # Animate floating neon sparkles
                for sac, (a0, rad, z0, spd) in zip(sparks, sp_meta):
                    ang = a0 + t * spd
                    zz = z0 + math.sin(t * 2.2 + a0) * 0.25
                    sc = 0.032 + 0.035 * me
                    sac.SetPosition(math.cos(ang) * rad, math.sin(ang) * rad * 0.55 + 0.6, zz)
                    sac.SetScale(sc, sc, sc)

                # Smooth lively dance camera
                if t < 3.88:
                    cam_x = 0.45 * math.sin(t * 0.9)
                    cam_y = lerp(-5.4, -4.5, smooth(t / 3.88))
                    cam_z = 1.48 + 0.14 * math.sin(beat * math.pi * 0.5)
                    fov = 36.0
                elif t < 5.82:
                    cam_x = 0.55 * math.cos((t - 3.88) * 1.6)
                    cam_y = -4.25
                    cam_z = 1.25
                    fov = 36.0
                elif t < 7.76:
                    cam_x = -0.35 * math.sin((t - 5.82) * 1.5)
                    cam_y = -4.85
                    cam_z = 1.32 + 0.18 * be
                    fov = 38.0
                else:
                    u = smooth((t - 7.76) / 2.24)
                    cam_x = lerp(-0.3, 0.25, u)
                    cam_y = lerp(-4.5, -5.0, u)
                    cam_z = lerp(1.38, 1.55, u)
                    fov = 36.0

                cam.SetPosition(cam_x, cam_y, cam_z)
                cam.SetFocalPoint(0.0, 0.0, 1.12)
                cam.SetViewAngle(fov)
                r.ResetCameraClippingRange()
                win.Render()
                grab.Modified()
                grab.Update()
                rgb = vtk_to_numpy(grab.GetOutput().GetPointData().GetScalars()).reshape(height, width, 3)[::-1].copy()

                # Brief subtle title badge in opening 1.6s
                if t < 1.6:
                    im = Image.fromarray(rgb)
                    dr = ImageDraw.Draw(im, "RGBA")
                    txt = "LUNA  ·  124 BPM"
                    tw = dr.textlength(txt, font=font_tag)
                    dr.rounded_rectangle([24, 22, 48 + tw, 64], radius=10, fill=(10, 12, 26, 190), outline=(255, 86, 158, 220), width=2)
                    dr.text((36, 29), txt, font=font_tag, fill=(255, 240, 248, 255))
                    rgb = np.asarray(im, dtype=np.uint8)

                if fi in sample_idxs:
                    sheet_imgs.append(Image.fromarray(rgb).resize((426, 240), Image.Resampling.LANCZOS))
                proc.stdin.write(rgb.tobytes())
                if fi % 60 == 0 or fi == total_frames - 1:
                    print(f"  {fi + 1}/{total_frames} ({(fi + 1) * 100 / total_frames:5.1f}%)", flush=True)
            proc.stdin.close()
            if proc.wait() != 0:
                raise RuntimeError("FFmpeg encoding failed.")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            win.Finalize()

    if sheet_path and sheet_imgs:
        sh = Image.new("RGB", (426 * 3, 240 * 3), (12, 10, 22))
        for i, im in enumerate(sheet_imgs[:9]):
            sh.paste(im, ((i % 3) * 426, (i // 3) * 240))
        sh.save(Path(sheet_path).resolve())
    print(f"Done -> {out} ({out.stat().st_size / (1024 * 1024):.2f} MB)", flush=True)


def main():
    p = argparse.ArgumentParser(description="Render 10s beat-synced Luna dance video.")
    p.add_argument("--output", default="luna_dance_10s.mp4")
    p.add_argument("--width", type=int, default=1280)
    p.add_argument("--height", type=int, default=720)
    p.add_argument("--fps", type=int, default=30)
    p.add_argument("--sheet", default=None)
    args = p.parse_args()
    render_dance_video(args.output, args.width, args.height, args.fps, args.sheet)


if __name__ == "__main__":
    main()
