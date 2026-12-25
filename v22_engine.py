#!/usr/bin/env python3
"""AI Cartoon Studio V22 — Reusable CPU-compatible 3D animation engine.

Compiles structured scene prompts into validated timestamped action, camera,
dialogue, and collision timelines, renders connected articulated 3D rigs
(Max & Villain) via VTK with contact shadows, rim lighting, sparks/shockwaves,
and pipes synchronized audio + frames straight into FFmpeg.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import re
import resource
import subprocess
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import v22_audio
from v22_characters import (
    JOINT_LIMITS,
    CharacterSpec,
    V,
    Z,
    VtkCharacterRig,
    bone_lengths,
    clamp,
    collision_volumes,
    get_character_spec,
    solve_ik2,
    unit,
)

QUALITY_PRESETS = {
    "draft": (640, 360, 24),
    "standard": (1280, 720, 30),
    "high": (1920, 1080, 30),
}

DEFAULT_ACTION_DURATIONS = {
    "idle": 0.9,
    "wait": 0.8,
    "approach": 1.8,
    "walk": 1.9,
    "run": 1.35,
    "turn": 0.7,
    "jump": 1.0,
    "guard": 0.85,
    "block": 0.95,
    "dodge": 0.95,
    "punch": 0.85,
    "kick": 1.0,
    "flying_kick": 1.35,
    "land": 0.65,
    "talk": 1.5,
    "counter": 0.9,
    "stagger": 0.85,
    "fall": 1.25,
    "recover": 0.75,
}

STRIKE_ACTIONS = {"punch", "kick", "flying_kick", "counter"}

ACTION_PATTERNS = [
    ("block", r"\bblocks?(?:\s+the\s+[\w\s]+)?|\bparr(?:y|ies|ying)\b|\bdefends?\b"),
    ("dodge", r"\bdodg(?:e|es|ing)(?:\s+a\s+\w+)?|\bducks?\b|\bslips?\b|\bevad(?:e|es|ing)\b"),
    ("stagger", r"\breacts?(?:\s+to\s+[\w\s]+)?|\bstaggers?\b|\brecoils?\b|\bflinch(?:es)?\b"),
    ("guard", r"\brais(?:e|es|ing)\s+(?:his\s+|her\s+)?guard|\bguards?\b|\bfight(?:ing)?\s+stance\b"),
    ("flying_kick", r"\bflying\s+kick|\bjump(?:ing)?\s+kick|\bair(?:borne)?\s+kick\b"),
    ("counter", r"\bcounter(?:-?\s*attack)?s?\b"),
    ("kick", r"\bfinal\s+kick|\bfinal\s+strike|\bkicks?\b|\broundhouse\b"),
    ("punch", r"\bpunch(?:es|ing)?\b|\bjabs?\b|\bhook\b|\bcross\b|\bstrikes?\b"),
    ("approach", r"\bapproach(?:es|ing)?\b|\bsteps?\s+forward\b"),
    ("run", r"\bruns?\b|\brunning\b|\bsprints?\b|\bdash(?:es|ing)?\b"),
    ("walk", r"\bwalks?\b|\bwalking\b|\bstrides?\b"),
    ("jump", r"\bjumps?\b|\bleaps?\b"),
    ("land", r"\blands?\b|\blanding\b"),
    ("turn", r"\bturns?\b|\bpivots?\b"),
    ("talk", r"\bspeaks?\b|\btalks?\b|\bsays?\b|\bshouts?\b"),
    ("fall", r"\bfalls?\b|\bknocked\s+down\b|\bkneels?\b"),
    ("recover", r"\brecovers?\b|\bregains?\s+balance\b|\bstands?\s+up\b"),
    ("idle", r"\bidle\b|\bwaits?\b|\bstops?\b|\bbreathes?\b"),
]

CAMERA_PATTERNS = [
    ("dialogue_closeup", r"dialogue\s+close[- ]?up|close[- ]?up|portrait|face\s+shot"),
    ("ots", r"over[- ]the[- ]shoulder|ots"),
    ("low_angle", r"low[- ]angle|hero\s+angle|upward"),
    ("high_angle", r"high[- ]angle|bird|overhead|above"),
    ("wide_impact", r"wide\s+impact|impact\s+shot|impact\s+wide"),
    ("wide_tracking", r"wide\s+tracking|tracking|follow"),
    ("medium_combat", r"medium\s+combat|combat\s+shot|medium|duel"),
    ("dolly", r"dolly|push[- ]?in|pull[- ]?back"),
    ("wide", r"wide|establishing"),
]


def smooth(u: float) -> float:
    u = clamp(u, 0.0, 1.0)
    return u * u * (3.0 - 2.0 * u)


def smoother(u: float) -> float:
    u = clamp(u, 0.0, 1.0)
    return u * u * u * (u * (u * 6.0 - 15.0) + 10.0)


def lerp(a, b, u: float):
    return a + (b - a) * u


def smix(a, b, u: float):
    return a + (b - a) * smooth(u)


def ramp_progress(u: float, ramp: float = 0.16) -> float:
    """Integral of a smooth trapezoidal velocity profile (zero vel at both ends)."""
    u = clamp(u, 0.0, 1.0)
    if u < ramp:
        return (u * u) / (2.0 * ramp * (1.0 - ramp))
    if u > 1.0 - ramp:
        return 1.0 - ((1.0 - u) ** 2) / (2.0 * ramp * (1.0 - ramp))
    return (u - ramp * 0.5) / (1.0 - ramp)


def _split_clauses(text: str) -> List[str]:
    if not text or not text.strip():
        return []
    raw = re.split(r"\s*(?:,|;|\bthen\b|\band\b|\.)\s*", text.strip(), flags=re.IGNORECASE)
    return [c.strip() for c in raw if c.strip()]


def parse_actions(text: str, role_label: str = "movement") -> Tuple[List[dict], List[str]]:
    """Parse a natural ordered action prompt into validated action descriptors + warnings."""
    if not text or not text.strip():
        return [{"action": "idle", "speed": 1.0, "raw": "idle"}], []
    actions: List[dict] = []
    warnings: List[str] = []
    for clause in _split_clauses(text):
        low = clause.lower()
        speed = 1.0
        if re.search(r"\b(slow|slowly|carefully)\b", low):
            speed = 1.32
        elif re.search(r"\b(fast|quickly|rapid|rapidly|hard|final|heavy)\b", low):
            speed = 0.84
        matched = None
        for act_name, pat in ACTION_PATTERNS:
            if re.search(pat, low):
                matched = act_name
                break
        if matched is None:
            warnings.append(f"Unsupported {role_label} instruction skipped: '{clause}'")
            continue
        if matched == "punch" and re.search(r"\bcombo|combination|two|double\b", low):
            actions.append({"action": "punch", "speed": 0.82, "hand": "left", "raw": clause})
            actions.append({"action": "punch", "speed": 0.82, "hand": "right", "raw": clause})
        else:
            item = {"action": matched, "speed": speed, "raw": clause}
            if matched == "punch" and "left" in low:
                item["hand"] = "left"
            actions.append(item)
    if not actions:
        actions = [{"action": "idle", "speed": 1.0, "raw": "idle"}]
        warnings.append(f"No recognized actions in {role_label}; defaulting to idle.")
    return actions, warnings


def parse_camera(text: str) -> Tuple[List[str], List[str]]:
    if not text or not text.strip():
        return ["wide_tracking", "medium_combat", "wide_impact"], []
    shots: List[str] = []
    warnings: List[str] = []
    for clause in _split_clauses(text):
        low = clause.lower()
        found = None
        for name, pat in CAMERA_PATTERNS:
            if re.search(pat, low):
                found = name
                break
        if found:
            shots.append(found)
        else:
            warnings.append(f"Unsupported camera instruction skipped: '{clause}'")
    if not shots:
        shots = ["wide_tracking", "medium_combat"]
        warnings.append("No recognized camera cues; defaulting to wide tracking -> medium combat.")
    return shots, warnings


def parse_dialogue(text: str, default_speaker: str = "max") -> List[dict]:
    if not text or not text.strip():
        return []
    events: List[dict] = []
    for line in re.split(r"[\n|]+", text.strip()):
        line = line.strip()
        if not line:
            continue
        m = re.match(r"^([A-Za-z][A-Za-z0-9 _]{0,20}):\s*(.+)$", line)
        if m:
            who = m.group(1).strip().lower()
            spoken = m.group(2).strip()
        else:
            who = default_speaker
            spoken = line
        if spoken:
            spec = get_character_spec(who)
            events.append({"speaker": spec.id, "text": spoken, "voice_role": spec.voice_role})
    return events


def parse_structured_script(text: str) -> dict:
    """Parse Section 11 structured scene markdown/text into a scene config dictionary."""
    fields = {
        "title": "Rooftop Fight",
        "duration": 10.0,
        "characters": "Max, Villain",
        "background": "Sunset rooftop",
        "movement": "",
        "partner_movement": "",
        "camera": "",
        "dialogue": "",
        "voice": "Natural American English",
    }
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        clean = re.sub(r"\*+", "", line).strip()
        if re.match(r"^scene\s+\d+", clean, re.I):
            fields["title"] = clean
            continue
        m = re.match(r"^([A-Za-z ]+?):\s*(.+)$", clean)
        if not m:
            continue
        key = m.group(1).strip().lower()
        val = m.group(2).strip()
        if "duration" in key:
            num = re.search(r"(\d+(?:\.\d+)?)", val)
            if num:
                fields["duration"] = float(num.group(1))
        elif key in ("characters", "character", "cast"):
            fields["characters"] = val
        elif key in ("background", "environment", "set"):
            fields["background"] = val
        elif key in ("partner movement", "partner action", "partner"):
            fields["partner_movement"] = val
        elif key in ("movement", "action", "lead movement"):
            fields["movement"] = val
        elif key == "camera":
            fields["camera"] = val
        elif key in ("dialogue", "narration", "speech"):
            fields["dialogue"] = (fields["dialogue"] + "\n" + val).strip()
        elif key == "voice":
            fields["voice"] = val
    return fields


def _allocate_segments(parsed: List[dict], duration: float) -> List[dict]:
    weights = [max(0.45, DEFAULT_ACTION_DURATIONS.get(a["action"], 1.0) * a.get("speed", 1.0)) for a in parsed]
    total_w = sum(weights) or 1.0
    segs: List[dict] = []
    cur = 0.0
    for i, (item, w) in enumerate(zip(parsed, weights)):
        d = duration * (w / total_w)
        end = duration if i == len(parsed) - 1 else cur + d
        segs.append({
            **item,
            "start": cur,
            "end": end,
            "duration": max(0.05, end - cur),
            "index": i,
        })
        cur = end
    return segs


def compile_scene(config: dict) -> dict:
    """Compile user scene inputs into a validated, deterministic timeline plan."""
    duration = clamp(float(config.get("duration", 10.0)), 1.0, 120.0)
    char_names = [c.strip() for c in re.split(r"[,&]+", str(config.get("characters", "Max, Villain"))) if c.strip()]
    lead_spec = get_character_spec(char_names[0] if char_names else "max")
    partner_spec = get_character_spec(char_names[1]) if len(char_names) > 1 else None

    lead_raw, w1 = parse_actions(config.get("movement", ""), "lead movement")
    partner_raw, w2 = parse_actions(config.get("partner_movement", ""), "partner movement") if partner_spec else ([], [])
    cam_shots, w3 = parse_camera(config.get("camera", ""))
    dialogue_items = parse_dialogue(config.get("dialogue", ""), lead_spec.id)

    warnings = w1 + w2 + w3
    bg_desc = str(config.get("background", "Sunset rooftop"))
    if config.get("background_image"):
        warnings.append("Using uploaded background image as a static backplate; characters remain 3D articulated rigs.")

    lead_segs = _allocate_segments(lead_raw, duration)
    partner_segs = _allocate_segments(partner_raw, duration) if partner_spec else []

    # Time dialogue onto matching 'talk' segment if available, else sensible midpoint
    for idx, d in enumerate(dialogue_items):
        host_segs = partner_segs if (partner_spec and d["speaker"] == partner_spec.id) else lead_segs
        talk_seg = next((sg for sg in host_segs if sg["action"] == "talk"), None)
        if talk_seg:
            d["start"] = talk_seg["start"] + 0.08
        else:
            d["start"] = min(duration - 1.2, max(0.35, duration * (0.25 + 0.35 * idx)))

    # Allocate camera shots cleanly (anchor dialogue_closeup to dialogue line if present)
    cam_segs: List[dict] = []
    if cam_shots:
        slot = duration / len(cam_shots)
        for i, shot in enumerate(cam_shots):
            a = i * slot
            b = duration if i == len(cam_shots) - 1 else (i + 1) * slot
            if shot == "dialogue_closeup" and dialogue_items:
                d_start = dialogue_items[0]["start"]
                a = max(0.0, d_start - 0.15)
                b = min(duration, d_start + 1.55)
            cam_segs.append({"shot": shot, "start": a, "end": b})
        # Re-normalize sequential boundaries to avoid gaps
        cam_segs.sort(key=lambda x: x["start"])
        cam_segs[0]["start"] = 0.0
        for i in range(len(cam_segs) - 1):
            mid = max(cam_segs[i]["start"] + 0.35, cam_segs[i + 1]["start"])
            cam_segs[i]["end"] = mid
            cam_segs[i + 1]["start"] = mid
        cam_segs[-1]["end"] = duration

    return {
        "title": str(config.get("title", "Rooftop Fight")),
        "duration": duration,
        "background": bg_desc,
        "background_image": config.get("background_image") or None,
        "lead_spec": lead_spec,
        "partner_spec": partner_spec,
        "lead_segments": lead_segs,
        "partner_segments": partner_segs,
        "camera_segments": cam_segs,
        "dialogue": dialogue_items,
        "warnings": warnings,
    }


def _active_segment(segs: List[dict], t: float) -> dict:
    for sg in segs:
        if t < sg["end"]:
            return sg
    return segs[-1]


def _blink_factor(t: float, offset: float = 0.0) -> float:
    cyc = (t + offset) % 3.6
    if 1.72 < cyc < 1.92:
        return math.sin(((cyc - 1.72) / 0.20) * math.pi)
    return 0.0


def _solve_full_pose(
    spec: CharacterSpec,
    t: float,
    root_x: float,
    root_y: float,
    root_z: float,
    yaw: float,
    action: str,
    u: float,
    seg_dur: float,
    action_meta: dict,
    is_partner: bool,
    impact_reaction: Optional[dict],
    mouth_shape: str,
    is_speaking: bool,
    expression: str,
    string_sway: Tuple[float, float],
    planted_state: dict,
) -> dict:
    """Evaluate a complete, constrained, zero-gap hierarchical 3D pose with IK & foot locking."""
    s = spec.scale
    w = spec.width
    bl = bone_lengths(spec)
    ankle_z = bl["ankle_height"]

    f = V(math.cos(yaw), math.sin(yaw), 0.0)
    side = V(-f[1], f[0], 0.0)  # +side = left, -side = right

    # Pose scalars
    hip_z = bl["thigh"] + bl["shin"] - 0.045 * s + ankle_z
    hip_shift_f = 0.0
    hip_shift_s = 0.0
    spine_pitch = 0.0
    spine_yaw = 0.0
    head_yaw_rel = 0.0
    head_pitch = 0.0
    air_z = 0.0

    # Foot offsets in local (forward, lateral, lift, foot_pitch)
    foot_l = [0.0, 0.132 * s * w, 0.0, 0.0]
    foot_r = [0.0, -0.132 * s * w, 0.0, 0.0]
    # Hand targets in chest-relative (forward, lateral, up)
    hand_l = [0.08 * s, 0.26 * s * w, -0.34 * s]
    hand_r = [0.08 * s, -0.26 * s * w, -0.34 * s]
    elbow_l_hint = -f * 0.45 + side * 0.65 - Z * 0.45
    elbow_r_hint = -f * 0.45 - side * 0.65 - Z * 0.45
    world_foot_overrides: Dict[int, np.ndarray] = {}

    # Subtle breathing & weight shift baseline for every pose
    breath = math.sin(t * 2.7 + (1.2 if is_partner else 0.0))
    hip_z += breath * 0.012 * s
    spine_pitch += breath * 0.02

    strike_phase = 0.0
    strike_hand = action_meta.get("hand", "right")

    if action in ("idle", "wait"):
        hip_shift_s = 0.026 * s * math.sin(t * 1.15)
        head_yaw_rel = 0.04 * math.sin(t * 0.9)
        hand_l = [0.10 * s, 0.26 * s * w, -0.30 * s + 0.018 * breath * s]
        hand_r = [0.10 * s, -0.26 * s * w, -0.30 * s + 0.018 * breath * s]

    elif action in ("walk", "approach", "run"):
        is_run = action == "run"
        steps = 4 if not is_run else 6
        prog = ramp_progress(u, 0.14)
        phase = prog * steps
        step_i = min(steps - 1, int(phase))
        q = phase - step_i
        env = smooth(u / 0.12) * smooth((1.0 - u) / 0.12)

        # World-space planted feet (zero horizontal sliding during stance!)
        start_x = float(action_meta.get("start_x", root_x))
        end_x = float(action_meta.get("end_x", root_x))
        span = (end_x - start_x) / steps
        root_x = lerp(start_x, end_x, prog)
        facing_sign = 1.0 if end_x >= start_x else -1.0

        for k in range(2):
            last = step_i - 1 if (step_i - 1) % 2 == k else step_i - 2
            prev_x = start_x if last < 0 else start_x + (steps if last >= steps - 2 else last + 1.5) * span
            if step_i % 2 == k:
                target_x = start_x + (steps if step_i >= steps - 2 else step_i + 1.5) * span
                fx = lerp(prev_x, target_x, smooth(q))
                lift = (0.125 if not is_run else 0.195) * s * (math.sin(math.pi * q) ** 2)
                # Heel-to-toe roll: toe pushes off early, heel strikes late
                fpitch = 0.28 * math.sin(math.pi * (q - 0.5)) * env
                world_foot_overrides[k] = V(fx, root_y + (-1.0 if k == 0 else 1.0) * 0.132 * s * w, ankle_z + lift)
                if k == 0:
                    foot_r[3] = fpitch
                else:
                    foot_l[3] = fpitch
            else:
                # Planted foot locked at exact world position prev_x!
                world_foot_overrides[k] = V(prev_x, root_y + (-1.0 if k == 0 else 1.0) * 0.132 * s * w, ankle_z)

        swing = -math.cos(math.pi * phase) * env
        hip_shift_s = (0.036 if not is_run else 0.022) * s * math.sin(math.pi * phase) * env
        hip_z += (0.022 if not is_run else 0.052) * s * (math.sin(math.pi * q) ** 2) * env - (0.03 if is_run else 0.01) * s * env
        spine_pitch = (0.07 if not is_run else 0.24) * env
        spine_yaw = (0.14 if not is_run else 0.22) * swing * facing_sign
        head_pitch = -spine_pitch * 0.55

        if is_run:
            # Brief flight lift on fast stride peaks
            air_z = 0.045 * s * (max(0.0, 1.0 - abs(q - 0.85) / 0.15) ** 2) * env
            for k in (0, 1):
                world_foot_overrides[k][2] += air_z

        arm_amp = 0.26 if not is_run else 0.34
        hand_r = [(0.12 + swing * arm_amp) * s, -0.26 * s * w, (-0.28 + abs(swing) * 0.12 + (0.08 if is_run else 0.0)) * s]
        hand_l = [(0.12 - swing * arm_amp) * s, 0.26 * s * w, (-0.28 + abs(swing) * 0.12 + (0.08 if is_run else 0.0)) * s]

    elif action == "turn":
        # Coordinated head -> shoulders -> hips turn
        head_yaw_rel = smooth(clamp(u / 0.55)) * 0.55 - 0.25 * smooth(clamp((u - 0.65) / 0.35))
        spine_yaw = smooth(clamp((u - 0.12) / 0.65)) * 0.32
        foot_l[0] = 0.08 * s
        foot_r[0] = -0.06 * s

    elif action == "jump":
        # Anticipation crouch -> takeoff extension -> airborne tuck -> landing compression
        if u < 0.20:
            c = math.sin((u / 0.20) * math.pi)
            hip_z -= 0.16 * s * c
            spine_pitch = 0.20 * c
            hand_l = [-0.14 * s * c, 0.27 * s * w, -0.26 * s]
            hand_r = [-0.14 * s * c, -0.27 * s * w, -0.26 * s]
        elif u < 0.82:
            air = (u - 0.20) / 0.62
            air_z = 0.68 * s * 4.0 * air * (1.0 - air)
            tuck = math.sin(air * math.pi)
            foot_l[0] = 0.16 * s * tuck
            foot_l[2] = 0.16 * s * tuck
            foot_r[0] = -0.14 * s * tuck
            foot_r[2] = 0.20 * s * tuck
            spine_pitch = 0.14 * tuck
            hand_l = [0.22 * s, 0.30 * s * w, 0.18 * s * tuck]
            hand_r = [0.22 * s, -0.30 * s * w, 0.18 * s * tuck]
        else:
            land = math.sin(((u - 0.82) / 0.18) * math.pi)
            hip_z -= 0.19 * s * land
            spine_pitch = 0.24 * land
            hand_l = [0.26 * s, 0.28 * s * w, -0.18 * s]
            hand_r = [0.26 * s, -0.28 * s * w, -0.18 * s]

    elif action in ("guard", "block"):
        g = smooth(u / 0.20) * (1.0 - smooth((u - 0.82) / 0.18)) if action == "block" else smooth(u / 0.28)
        hip_z -= 0.08 * s * g
        spine_pitch = 0.14 * g
        spine_yaw = -0.22 * g
        foot_l[0] = 0.20 * s * g
        foot_r[0] = -0.18 * s * g
        if action == "block":
            hand_r = [0.36 * s * g + 0.10 * s, -0.11 * s * w, 0.19 * s * g]
            hand_l = [0.38 * s * g + 0.10 * s, 0.11 * s * w, 0.21 * s * g]
            elbow_r_hint = f * 0.45 - side * 0.55 - Z * 0.4
            elbow_l_hint = f * 0.45 + side * 0.55 - Z * 0.4
        else:
            hand_r = [0.34 * s * g + 0.08 * s, -0.18 * s * w, 0.08 * s * g]
            hand_l = [0.40 * s * g + 0.08 * s, 0.16 * s * w, 0.14 * s * g]

    elif action == "dodge":
        # Lean back & slip low with clear weight transfer
        d = smooth(u / 0.24) * (1.0 - smooth((u - 0.68) / 0.32))
        hip_z -= 0.15 * s * d
        hip_shift_f = -0.18 * s * d
        spine_pitch = -0.34 * d
        spine_yaw = 0.28 * d
        foot_l[0] = 0.22 * s * d
        foot_r[0] = -0.20 * s * d
        hand_r = [0.22 * s, -0.26 * s * w, 0.06 * s]
        hand_l = [0.26 * s, 0.26 * s * w, 0.10 * s]

    elif action in ("punch", "counter"):
        # 6-phase strike: prep(0-.22), transfer(.22-.34), snap(.34-.48), contact(.48-.58), follow(.58-.76), recover(.76-1)
        prep = smooth(u / 0.24) * (1.0 - smooth((u - 0.24) / 0.14))
        ext = smooth((u - 0.30) / 0.16) * (1.0 - smooth((u - 0.58) / 0.28))
        strike_phase = ext
        hip_z -= (0.06 * prep + 0.05 * ext) * s
        hip_shift_f = (-0.06 * prep + 0.14 * ext) * s
        spine_pitch = (-0.08 * prep + 0.26 * ext) * (1.1 if action == "counter" else 1.0)
        sign = -1.0 if strike_hand == "right" else 1.0
        spine_yaw = (0.34 * prep - 0.58 * ext) * sign
        foot_l[0] = 0.22 * s
        foot_r[0] = -0.18 * s
        reach = (0.76 * ext - 0.18 * prep) * s
        if strike_hand == "right":
            hand_r = [reach + 0.12 * s, -0.12 * s * w, 0.10 * s]
            hand_l = [0.26 * s, 0.22 * s * w, 0.08 * s]
        else:
            hand_l = [reach + 0.12 * s, 0.12 * s * w, 0.12 * s]
            hand_r = [0.26 * s, -0.22 * s * w, 0.08 * s]

    elif action == "kick":
        # Chamber -> hip pivot -> snap extension -> hold contact -> retract -> plant
        chamber = smooth(u / 0.26) * (1.0 - smooth((u - 0.26) / 0.12))
        ext = smooth((u - 0.32) / 0.15) * (1.0 - smooth((u - 0.58) / 0.26))
        strike_phase = ext
        hip_z -= 0.05 * s * (chamber + ext)
        hip_shift_f = -0.08 * s * ext
        hip_shift_s = 0.10 * s * (chamber + ext)
        spine_pitch = -0.24 * ext
        spine_yaw = -0.38 * ext
        foot_l[0] = -0.04 * s
        foot_r[0] = (0.28 * chamber + 0.88 * ext) * s
        foot_r[2] = (0.48 * chamber + 0.92 * ext) * s
        foot_r[3] = -0.28 * ext
        hand_l = [0.24 * s, 0.28 * s * w, 0.12 * s]
        hand_r = [-0.14 * s * ext + 0.18 * s * (1.0 - ext), -0.28 * s * w, 0.06 * s]

    elif action == "flying_kick":
        # Anticipation crouch -> explosive jump -> airborne tuck -> dynamic flying kick -> absorb landing
        if u < 0.18:
            c = math.sin((u / 0.18) * math.pi)
            hip_z -= 0.16 * s * c
            spine_pitch = 0.22 * c
            hand_l = [-0.10 * s, 0.28 * s * w, -0.20 * s]
            hand_r = [-0.10 * s, -0.28 * s * w, -0.20 * s]
        else:
            air = clamp((u - 0.18) / 0.64)
            air_z = 0.72 * s * 4.0 * air * (1.0 - air)
            tuck = math.sin(air * math.pi)
            ext = smooth((u - 0.36) / 0.14) * (1.0 - smooth((u - 0.56) / 0.16))
            strike_phase = ext
            spine_pitch = -0.30 * ext + 0.18 * tuck
            spine_yaw = -0.40 * ext
            foot_l[0] = -0.22 * s * tuck
            foot_l[2] = 0.24 * s * tuck
            foot_r[0] = (0.26 * tuck + 0.88 * ext) * s
            foot_r[2] = (0.26 * tuck + 0.42 * ext) * s
            foot_r[3] = -0.25 * ext
            hand_l = [-0.20 * s * tuck, 0.34 * s * w, 0.18 * s * tuck]
            hand_r = [0.22 * s * tuck, -0.32 * s * w, 0.12 * s * tuck]
            if u > 0.82:
                land = math.sin(((u - 0.82) / 0.18) * math.pi)
                hip_z -= 0.18 * s * land
                spine_pitch = 0.24 * land

    elif action == "land":
        land = math.sin(u * math.pi)
        hip_z -= 0.17 * s * land
        spine_pitch = 0.20 * land
        foot_l[0] = 0.16 * s
        foot_r[0] = -0.14 * s
        hand_l = [0.24 * s, 0.28 * s * w, -0.12 * s]
        hand_r = [0.24 * s, -0.28 * s * w, -0.12 * s]

    elif action == "talk":
        # Natural dialogue gestures + subtle weight shift + head nod
        gest = math.sin(t * 4.8) * 0.5 + 0.5
        nod = math.sin(t * 6.2) * 0.08
        hip_shift_s = 0.025 * s * math.sin(t * 1.8)
        spine_pitch = 0.06
        head_pitch = nod
        hand_r = [(0.26 + 0.10 * gest) * s, -0.24 * s * w, (0.04 + 0.14 * gest) * s]
        hand_l = [(0.20 + 0.06 * (1.0 - gest)) * s, 0.24 * s * w, (-0.04 + 0.10 * (1.0 - gest)) * s]

    elif action in ("stagger", "fall"):
        if action == "fall":
            drop = smooth(u / 0.45) * (1.0 - 0.35 * smooth((u - 0.72) / 0.28))
            hip_z -= 0.34 * s * drop
            spine_pitch = -0.32 * drop
            hip_shift_f = -0.24 * s * drop
            foot_r[0] = -0.32 * s * drop
            foot_l[0] = 0.24 * s * drop
            hand_l = [0.26 * s, 0.30 * s * w, -0.12 * s]
            hand_r = [0.18 * s, -0.26 * s * w, 0.12 * s]
        else:
            st = math.sin(u * math.pi)
            hip_z -= 0.10 * s * st
            spine_pitch = -0.28 * st
            hip_shift_f = -0.16 * s * st
            hand_l = [0.18 * s, 0.30 * s * w, 0.12 * s * st]
            hand_r = [0.18 * s, -0.30 * s * w, 0.12 * s * st]

    elif action == "recover":
        rec = 1.0 - smooth(u)
        hip_z -= 0.10 * s * rec
        spine_pitch = 0.14 * rec
        hand_l = [0.24 * s, 0.24 * s * w, 0.06 * s]
        hand_r = [0.24 * s, -0.24 * s * w, 0.06 * s]

    # Shared Collision-Event Reaction (overrides recoil accurately!)
    if impact_reaction is not None:
        imp = float(impact_reaction["impulse"])
        blocked = bool(impact_reaction["blocked"])
        push_dir = float(impact_reaction["push_dir"])  # world X sign
        scale_r = 0.34 if blocked else 1.0
        spine_pitch -= 0.32 * imp * scale_r
        head_pitch += 0.18 * imp * scale_r
        hip_z -= 0.09 * imp * scale_r * s
        hip_shift_f += push_dir * (1.0 if math.cos(yaw) >= 0 else -1.0) * 0.14 * imp * scale_r * s
        if not blocked:
            expression = "pain"

    # Enforce joint rotation limits
    spine_pitch = clamp(spine_pitch, *JOINT_LIMITS["spine_pitch"])
    spine_yaw = clamp(spine_yaw, *JOINT_LIMITS["spine_yaw"])
    head_pitch = clamp(head_pitch, *JOINT_LIMITS["head_pitch"])
    head_yaw_rel = clamp(head_yaw_rel, *JOINT_LIMITS["head_yaw"])

    # Compute hierarchical skeleton joints
    root = V(root_x, root_y, air_z)
    hip = root + f * hip_shift_f + side * hip_shift_s + Z * hip_z
    chest_yaw = yaw + spine_yaw
    fc = V(math.cos(chest_yaw), math.sin(chest_yaw), 0.0)
    sc = V(-fc[1], fc[0], 0.0)

    # First compute leg ankle world targets, clamp hip height so planted feet stay reachable without detachment
    ankles_raw = []
    for k, (fl, sg) in enumerate(((foot_r, -1.0), (foot_l, 1.0))):
        if k in world_foot_overrides:
            ak = world_foot_overrides[k].copy()
        else:
            ak = V(root_x, root_y, root_z + ankle_z + air_z) + f * fl[0] + side * fl[1] + Z * fl[2]
        ak[2] = max(ankle_z, ak[2])
        ankles_raw.append(ak)

    max_leg_reach = bl["thigh"] + bl["shin"] - 0.008 * s
    for k, sg in enumerate((-1.0, 1.0)):
        h_pt = hip + side * (sg * 0.118 * s * w)
        ak = ankles_raw[k]
        horiz = float(np.linalg.norm((ak - h_pt)[:2]))
        if horiz < max_leg_reach:
            max_z = ak[2] + math.sqrt(max(0.0, max_leg_reach * max_leg_reach - horiz * horiz))
            if hip[2] > max_z:
                hip[2] = max_z

    spine = hip + Z * bl["pelvis_to_spine"] + fc * (math.sin(spine_pitch) * 0.14 * s)
    chest = spine + Z * (math.cos(spine_pitch) * bl["spine_to_chest"]) + fc * (math.sin(spine_pitch) * bl["spine_to_chest"])
    neck = chest + Z * (math.cos(spine_pitch * 0.6) * bl["chest_to_neck"]) + fc * (math.sin(spine_pitch * 0.6) * bl["chest_to_neck"])
    head = neck + Z * bl["neck_to_head"] + fc * (math.sin(spine_pitch * 0.25) * 0.05 * s)

    # Solve exact two-bone IK for legs
    legs = []
    for k, sg in enumerate((-1.0, 1.0)):
        h_pt = hip + side * (sg * 0.118 * s * w)
        knee, ankle_clamped = solve_ik2(h_pt, ankles_raw[k], bl["thigh"], bl["shin"], f)
        ankle_clamped[2] = max(ankle_z, ankle_clamped[2])
        legs.append((h_pt, knee, ankle_clamped))

    # Solve exact two-bone IK for arms
    arms = []
    for k, (ht, sg, eh) in enumerate(((hand_r, -1.0, elbow_r_hint), (hand_l, 1.0, elbow_l_hint))):
        sh_pt = chest + sc * (sg * 0.255 * s * w) + Z * (0.105 * s)
        target = chest + fc * ht[0] + sc * ht[1] + Z * ht[2]
        el_pt, hand_clamped = solve_ik2(sh_pt, target, bl["upper_arm"], bl["forearm"], eh)
        arms.append((sh_pt, el_pt, hand_clamped))

    return {
        "root": root,
        "hip": hip,
        "spine": spine,
        "chest": chest,
        "neck": neck,
        "head": head,
        "yaw": yaw,
        "chest_yaw": chest_yaw,
        "head_yaw": chest_yaw + head_yaw_rel,
        "head_pitch": head_pitch,
        "arms": arms,
        "legs": legs,
        "foot_dirs": (f, f),
        "foot_pitches": (foot_r[3], foot_l[3]),
        "action": action,
        "strike_phase": strike_phase,
        "strike_hand": strike_hand,
        "is_blocking": action in ("block", "guard"),
        "expression": expression,
        "mouth_shape": mouth_shape if is_speaking else "X",
        "blink": _blink_factor(t, 1.5 if is_partner else 0.0),
        "string_sway": string_sway,
    }


def _plan_root_waypoints(segs: List[dict], initial_x: float, direction: float, partner_x: float | None = None) -> List[dict]:
    """Assign world start_x/end_x to every segment so movement closes distance naturally."""
    x = initial_x
    for sg in segs:
        act = sg["action"]
        if act in ("approach", "walk"):
            dist = 1.65 * direction
            if partner_x is not None:
                # Approach toward engaging range without walking through partner
                target = partner_x - direction * 1.62
                if (target - x) * direction > 0.25:
                    dist = clamp(abs(target - x), 0.7, 2.6) * direction
                else:
                    dist = 0.45 * direction
            sg["start_x"] = x
            sg["end_x"] = x + dist
            x = sg["end_x"]
        elif act == "run":
            dist = 2.0 * direction
            if partner_x is not None:
                target = partner_x - direction * 1.48
                if (target - x) * direction > 0.25:
                    dist = clamp(abs(target - x), 0.9, 3.0) * direction
            sg["start_x"] = x
            sg["end_x"] = x + dist
            x = sg["end_x"]
        elif act == "flying_kick":
            # Forward momentum carries flying kick straight into range!
            sg["start_x"] = x
            sg["end_x"] = x + 0.72 * direction
            x = sg["end_x"]
        else:
            sg["start_x"] = x
            sg["end_x"] = x
    return segs


def simulate_timeline(plan: dict, fps: int) -> dict:
    """Pre-simulate all poses, real active-frame collisions, hit-stops, and motion SFX."""
    duration = float(plan["duration"])
    total_frames = int(round(duration * fps))
    lead_spec: CharacterSpec = plan["lead_spec"]
    partner_spec: Optional[CharacterSpec] = plan["partner_spec"]

    lead_x0 = -2.15 if partner_spec else -1.6
    partner_x0 = 1.08
    _plan_root_waypoints(plan["lead_segments"], lead_x0, 1.0, partner_x0 if partner_spec else None)
    if partner_spec:
        _plan_root_waypoints(plan["partner_segments"], partner_x0, -1.0, None)

    frames_lead: List[dict] = []
    frames_partner: List[dict] = []
    collisions: List[dict] = []
    motion_sfx: List[dict] = []
    last_hit_by_seg: Dict[Tuple[str, int], int] = {}
    last_sfx_by_seg: Dict[Tuple[str, int], bool] = {}

    lead_vel_x = 0.0
    partner_vel_x = 0.0
    lead_prev_x = lead_x0
    partner_prev_x = partner_x0
    lead_knock = 0.0
    partner_knock = 0.0
    hit_pause_remaining = 0
    cached_last = None

    for fi in range(total_frames):
        t = fi / float(fps)

        # Short hit-stop pause on heavy unblocked impacts!
        if hit_pause_remaining > 0 and cached_last is not None:
            hit_pause_remaining -= 1
            frames_lead.append(cached_last[0])
            if partner_spec:
                frames_partner.append(cached_last[1])
            continue

        lsg = _active_segment(plan["lead_segments"], t)
        lu = clamp((t - lsg["start"]) / lsg["duration"])

        psg = _active_segment(plan["partner_segments"], t) if partner_spec else None
        pu = clamp((t - psg["start"]) / psg["duration"]) if psg else 0.0

        # Active motion SFX (footsteps, jump takeoff/landing, strike whooshes)
        l_key = ("lead", lsg["index"])
        if l_key not in last_sfx_by_seg:
            last_sfx_by_seg[l_key] = True
            if lsg["action"] in ("walk", "approach", "run"):
                steps = 4 if lsg["action"] != "run" else 6
                for k in range(steps):
                    motion_sfx.append({"kind": "footstep", "time": lsg["start"] + (k + 0.5) * lsg["duration"] / steps})
            elif lsg["action"] in STRIKE_ACTIONS:
                motion_sfx.append({"kind": "whoosh", "time": lsg["start"] + lsg["duration"] * 0.25, "dur": 0.22})
            elif lsg["action"] == "flying_kick":
                motion_sfx.append({"kind": "whoosh", "time": lsg["start"] + lsg["duration"] * 0.22, "dur": 0.28})
                motion_sfx.append({"kind": "land", "time": lsg["start"] + lsg["duration"] * 0.88})
            elif lsg["action"] == "jump":
                motion_sfx.append({"kind": "land", "time": lsg["start"] + lsg["duration"] * 0.82})
            elif lsg["action"] == "land":
                motion_sfx.append({"kind": "land", "time": lsg["start"] + lsg["duration"] * 0.25})

        # Compute base root X (including flying kick forward glide)
        lx = lerp(lsg["start_x"], lsg["end_x"], ramp_progress(lu)) + lead_knock
        px = (lerp(psg["start_x"], psg["end_x"], ramp_progress(pu)) + partner_knock) if psg else 0.0

        # Keep clean minimum separation so fighters never interpenetrate or obscure faces
        if partner_spec and (px - lx) < 1.32:
            push = (1.32 - (px - lx)) * 0.5
            lx -= push
            px += push

        # Secondary physics sway for hoodie drawstrings
        lead_vel_x = (lx - lead_prev_x) * fps
        lead_prev_x = lx
        partner_vel_x = (px - partner_prev_x) * fps
        partner_prev_x = px
        l_sway = (math.sin(t * 7.5) * 0.2, clamp(-lead_vel_x * 0.24, -1.0, 1.0))
        p_sway = (math.sin(t * 7.1 + 1.0) * 0.2, clamp(-partner_vel_x * 0.24, -1.0, 1.0))

        # Decay knockback smoothly
        lead_knock *= 0.94
        partner_knock *= 0.94

        # Check active collision reactions from previously registered collisions
        def get_reaction(target_id: str) -> Optional[dict]:
            for col in reversed(collisions):
                age = t - col["time"]
                if col["defender"] == target_id and 0.0 <= age < 0.42:
                    imp = smooth(age / 0.06) * (1.0 - smooth((age - 0.07) / 0.35))
                    return {"impulse": imp, "blocked": col["blocked"], "push_dir": col["push_dir"]}
            return None

        l_expr = "determined" if lsg["action"] in ("guard", "punch", "kick", "flying_kick", "approach", "run") else "neutral"
        if lsg["action"] == "dodge":
            l_expr = "surprise"
        elif lsg["action"] == "talk":
            l_expr = "determined"
        elif lsg["action"] == "idle":
            l_expr = "neutral"

        p_expr = "anger" if (psg and psg["action"] in ("punch", "counter", "guard", "block")) else "determined"
        if psg and psg["action"] in ("stagger", "fall"):
            p_expr = "pain"

        lead_pose = _solve_full_pose(
            lead_spec, t, lx, 0.0, 0.0, 0.0,
            lsg["action"], lu, lsg["duration"], lsg, False,
            get_reaction(lead_spec.id), "X", False, l_expr, l_sway, {},
        )
        partner_pose = None
        if partner_spec and psg:
            partner_pose = _solve_full_pose(
                partner_spec, t, px, 0.0, 0.0, math.pi,
                psg["action"], pu, psg["duration"], psg, True,
                get_reaction(partner_spec.id), "X", False, p_expr, p_sway, {},
            )

        # Active-frame body-part sphere collision detection!
        if partner_spec and partner_pose:
            for att_label, att_sg, att_pose, att_spec, def_pose, def_spec, push_dir in (
                ("lead", lsg, lead_pose, lead_spec, partner_pose, partner_spec, 1.0),
                ("partner", psg, partner_pose, partner_spec, lead_pose, lead_spec, -1.0),
            ):
                if att_sg["action"] not in STRIKE_ACTIONS or att_pose["strike_phase"] < 0.55:
                    continue
                seg_key = (att_label, att_sg["index"])
                if seg_key in last_hit_by_seg:
                    continue

                a_vols = collision_volumes(att_pose, att_spec)
                d_vols = collision_volumes(def_pose, def_spec)
                strike_part = (
                    "right_foot" if att_sg["action"] in ("kick", "flying_kick")
                    else ("left_hand" if att_pose["strike_hand"] == "left" else "right_hand")
                )
                s_pos, s_rad = a_vols[strike_part]

                # Prioritize forearm block volumes when defender is actively blocking/guarding
                targets = ["left_forearm", "right_forearm", "torso", "head"] if def_pose["is_blocking"] else ["torso", "head"]
                hit_part = None
                hit_pt = None
                for tp in targets:
                    d_pos, d_rad = d_vols[tp]
                    dist = float(np.linalg.norm(s_pos - d_pos))
                    # Slightly generous active contact envelope for expressive animated hits
                    if dist <= (s_rad + d_rad + 0.16):
                        hit_part = tp
                        hit_pt = (s_pos + d_pos) * 0.5
                        break

                if hit_part is not None and hit_pt is not None:
                    blocked = hit_part.endswith("forearm")
                    strength = 0.72 if blocked else (1.35 if att_sg["action"] == "flying_kick" else 1.1)
                    collisions.append({
                        "frame": fi,
                        "time": t,
                        "attacker": att_spec.id,
                        "defender": def_spec.id,
                        "strike_part": strike_part,
                        "hit_part": hit_part,
                        "point": hit_pt.tolist(),
                        "blocked": blocked,
                        "strength": strength,
                        "push_dir": push_dir,
                    })
                    last_hit_by_seg[seg_key] = fi
                    if att_label == "lead":
                        partner_knock += (0.14 if blocked else 0.42)
                    else:
                        lead_knock -= (0.14 if blocked else 0.34)
                    # Crisp 2-frame hit-stop pause on heavy unblocked strikes!
                    if not blocked and att_sg["action"] in ("flying_kick", "kick"):
                        hit_pause_remaining = 2

        cached_last = (lead_pose, partner_pose)
        frames_lead.append(lead_pose)
        if partner_spec and partner_pose:
            frames_partner.append(partner_pose)

    return {
        "fps": fps,
        "total_frames": total_frames,
        "frames_lead": frames_lead,
        "frames_partner": frames_partner,
        "collisions": collisions,
        "motion_sfx": motion_sfx,
    }


def validate_simulation(plan: dict, sim: dict) -> dict:
    """Automated acceptance checks: bone lengths, ground penetration, planted foot slide, timing."""
    lead_spec: CharacterSpec = plan["lead_spec"]
    bl = bone_lengths(lead_spec)
    max_bone_err = 0.0
    min_foot_z = 999.0
    max_planted_slide = 0.0

    frames = sim["frames_lead"]
    for i, p in enumerate(frames):
        for h, k, a in p["legs"]:
            max_bone_err = max(max_bone_err, abs(float(np.linalg.norm(h - k)) - bl["thigh"]), abs(float(np.linalg.norm(a - k)) - bl["shin"]))
            min_foot_z = min(min_foot_z, float(a[2]) - bl["ankle_height"])
        for sh, el, ha in p["arms"]:
            max_bone_err = max(max_bone_err, abs(float(np.linalg.norm(sh - el)) - bl["upper_arm"]), abs(float(np.linalg.norm(ha - el)) - bl["forearm"]))
        if i > 0 and p["action"] in ("walk", "approach") and frames[i - 1]["action"] == p["action"]:
            prev = frames[i - 1]
            for (_, _, ak_prev), (_, _, ak_now) in zip(prev["legs"], p["legs"]):
                if max(float(ak_prev[2]), float(ak_now[2])) <= bl["ankle_height"] + 1e-4:
                    slide = float(np.linalg.norm(ak_now[:2] - ak_prev[:2]))
                    max_planted_slide = max(max_planted_slide, slide)

    return {
        "total_frames": len(frames),
        "max_bone_error_m": round(max_bone_err, 6),
        "min_ankle_clearance_m": round(min_foot_z, 6),
        "max_planted_foot_slide_m": round(max_planted_slide, 6),
        "collisions": len(sim["collisions"]),
    }


def _camera_for_frame(plan: dict, sim: dict, fi: int, t: float) -> Tuple[np.ndarray, np.ndarray, float]:
    cam_segs = plan["camera_segments"]
    shot = _active_segment(cam_segs, t)["shot"] if cam_segs else "wide_tracking"

    lp = sim["frames_lead"][fi]
    pp = sim["frames_partner"][fi] if sim["frames_partner"] else None
    lx = float(lp["hip"][0])
    lz = float(lp["hip"][2])
    if pp:
        px = float(pp["hip"][0])
        mid_x = (lx + px) * 0.5
        span = max(2.2, abs(px - lx) + 1.4)
        mid_z = (lz + float(pp["hip"][2])) * 0.5 + 0.30
    else:
        mid_x = lx
        span = 3.2
        mid_z = lz + 0.30

    if shot == "dialogue_closeup":
        # Push smoothly to a clean 3/4 front view of the speaking character's face (unobstructed lip-sync!)
        d_ev = plan["dialogue"][0] if plan["dialogue"] else None
        is_p = bool(d_ev and pp and d_ev["speaker"] == plan["partner_spec"].id)
        head = (pp if is_p else lp)["head"]
        sign = -1.0 if is_p else 1.0
        pos = V(float(head[0]) + sign * 0.95, -2.15, float(head[2]) + 0.04)
        foc = V(float(head[0]), float(head[1]), float(head[2]) - 0.05)
        fov = 34.0
    elif shot == "ots":
        pos = V(lx - 1.65, -2.35, lz + 0.68)
        foc = V(mid_x + 0.45, 0.0, mid_z + 0.15)
        fov = 36.0
    elif shot == "low_angle":
        pos = V(mid_x - 0.65, -max(5.2, span * 1.4), 0.92)
        foc = V(mid_x, 0.0, mid_z + 0.18)
        fov = 38.0
    elif shot == "high_angle":
        pos = V(mid_x, -max(5.6, span * 1.45), 4.15)
        foc = V(mid_x, 0.0, mid_z - 0.10)
        fov = 38.0
    elif shot == "medium_combat":
        pos = V(mid_x + 0.25, -max(4.8, span * 1.25), 1.68)
        foc = V(mid_x, 0.0, mid_z)
        fov = 34.0
    elif shot == "wide_impact":
        pos = V(mid_x - 0.35, -max(6.2, span * 1.55), 1.88)
        foc = V(mid_x, 0.0, mid_z)
        fov = 35.0
    elif shot == "dolly":
        u = clamp(t / max(0.1, plan["duration"]))
        pos = V(mid_x, lerp(-7.8, -4.6, smooth(u)), lerp(2.2, 1.55, smooth(u)))
        foc = V(mid_x, 0.0, mid_z)
        fov = 35.0
    else:  # wide_tracking / wide
        pos = V(mid_x, -max(6.4, span * 1.52), 2.08)
        foc = V(mid_x, 0.0, mid_z)
        fov = 36.0

    # Controlled impact shake strictly from shared CollisionEvent list
    shake = 0.0
    for c in sim["collisions"]:
        dt = t - c["time"]
        if 0.0 <= dt < 0.28:
            shake = max(shake, math.exp(-dt * 14.0) * 0.11 * c["strength"])
    if shake > 0.002:
        dx = math.sin(t * 95.0) * shake
        dz = math.cos(t * 117.0) * shake * 0.75
        pos = pos + V(dx, 0.0, dz)
        foc = foc + V(dx * 0.45, 0.0, dz * 0.45)

    return pos, foc, fov


def _create_vtk_mappers():
    import vtk

    sph = vtk.vtkSphereSource()
    sph.SetRadius(1.0)
    sph.SetThetaResolution(26)
    sph.SetPhiResolution(22)
    sm = vtk.vtkPolyDataMapper()
    sm.SetInputConnection(sph.GetOutputPort())

    cap_sph = vtk.vtkSphereSource()
    cap_sph.SetRadius(1.0)
    cap_sph.SetThetaResolution(18)
    cap_sph.SetPhiResolution(14)
    csm = vtk.vtkPolyDataMapper()
    csm.SetInputConnection(cap_sph.GetOutputPort())

    box = vtk.vtkCubeSource()
    box.SetXLength(2.0)
    box.SetYLength(2.0)
    box.SetZLength(2.0)
    bm = vtk.vtkPolyDataMapper()
    bm.SetInputConnection(box.GetOutputPort())

    ring = vtk.vtkRegularPolygonSource()
    ring.SetNumberOfSides(36)
    ring.SetRadius(1.0)
    ring.GeneratePolygonOff()
    tube = vtk.vtkTubeFilter()
    tube.SetInputConnection(ring.GetOutputPort())
    tube.SetRadius(0.065)
    tube.SetNumberOfSides(10)
    rm = vtk.vtkPolyDataMapper()
    rm.SetInputConnection(tube.GetOutputPort())

    return {"sphere": sm, "capsule_seg": csm, "box": bm, "ring": rm}


def _populate_rooftop(renderer, mappers):
    import vtk

    def obj(color, scale, pos, kind="box", shine=0.10, lit=True, opacity=1.0):
        ac = vtk.vtkActor()
        ac.SetMapper(mappers[kind])
        ac.SetScale(*scale)
        ac.SetPosition(*pos)
        pr = ac.GetProperty()
        pr.SetColor(*color)
        pr.SetAmbient(0.30)
        pr.SetDiffuse(0.76)
        pr.SetSpecular(shine)
        pr.SetSpecularPower(20)
        if not lit:
            pr.LightingOff()
        if opacity < 1.0:
            pr.SetOpacity(opacity)
        renderer.AddActor(ac)
        return ac

    # Rooftop deck + subtle grid tiles
    obj((0.22, 0.25, 0.34), (9.8, 4.8, 0.14), (0, 0, -0.14), "box", shine=0.18)
    for i in range(-9, 10):
        obj((0.15, 0.18, 0.26), (0.012, 4.0, 0.006), (i, 0, 0.002), "box", lit=False)
    for j in range(-4, 5):
        obj((0.15, 0.18, 0.26), (9.6, 0.012, 0.006), (0, j * 0.9, 0.003), "box", lit=False)
    # Parapet & coping
    obj((0.16, 0.19, 0.27), (9.8, 0.20, 0.36), (0, 3.25, 0.35), "box")
    obj((0.40, 0.42, 0.49), (9.9, 0.25, 0.07), (0, 3.25, 0.72), "box")
    # Safety rail
    obj((0.28, 0.32, 0.42), (9.6, 0.032, 0.032), (0, 3.25, 1.12), "box")
    for px in range(-8, 9, 2):
        obj((0.26, 0.30, 0.40), (0.038, 0.038, 0.21), (px, 3.25, 0.92), "box")
    # Rooftop HVAC props
    obj((0.27, 0.30, 0.38), (0.85, 0.55, 0.44), (-5.5, 2.35, 0.44), "box")
    obj((0.12, 0.14, 0.19), (0.45, 0.04, 0.28), (-5.5, 1.79, 0.46), "box")
    obj((0.26, 0.29, 0.37), (0.72, 0.48, 0.36), (5.6, 2.40, 0.36), "box")
    # Sun disc + soft halo
    obj((1.0, 0.68, 0.30), (1.75, 0.10, 1.75), (-3.8, 22.0, 4.3), "sphere", lit=False)
    obj((1.0, 0.48, 0.22), (2.90, 0.08, 2.90), (-3.8, 22.3, 4.3), "sphere", lit=False, opacity=0.22)
    # 3-row city skyline
    rng = random.Random(22)
    for row in range(3):
        y = 7.6 + row * 4.8
        for i in range(-11, 12):
            x = i * 1.65 + rng.uniform(-0.2, 0.2)
            hh = rng.uniform(0.85, 2.8) + row * 0.32
            ww = rng.uniform(0.52, 0.80)
            col = (0.16 + row * 0.055, 0.18 + row * 0.045, 0.29 + row * 0.05)
            obj(col, (ww, 0.70, hh), (x, y, -2.1 + hh), "box", shine=0.04)
            if row < 2:
                win_c = (0.98, 0.74, 0.36) if rng.random() > 0.32 else (0.38, 0.88, 1.0)
                for zz in np.arange(0.35, -2.1 + 2 * hh - 0.3, 0.58):
                    for xx in (-0.26, 0.26):
                        if rng.random() > 0.40:
                            obj(win_c, (0.09, 0.015, 0.13), (x + xx, y - 0.715, zz), "box", lit=False)


def _load_background_texture(bg_path: str, width: int, height: int) -> np.ndarray:
    img = Image.open(bg_path).convert("RGB")
    scale = max(width / img.width, height / img.height)
    nw, nh = max(1, int(round(img.width * scale))), max(1, int(round(img.height * scale)))
    img = img.resize((nw, nh), Image.Resampling.LANCZOS)
    left = (nw - width) // 2
    top = (nh - height) // 2
    return np.asarray(img.crop((left, top, left + width, top + height)), dtype=np.uint8)


def render_turnaround_sheet(output_path: str, char_name: str = "max", size: int = 420) -> Path:
    """Phase 1 deliverable: render Front, 3/4, Side, and Back turnaround views of a V22 character."""
    import vtk
    from vtk.util.numpy_support import vtk_to_numpy

    spec = get_character_spec(char_name)
    r = vtk.vtkRenderer()
    r.SetBackground(0.20, 0.24, 0.34)
    r.SetBackground2(0.11, 0.13, 0.20)
    r.GradientBackgroundOn()
    win = vtk.vtkRenderWindow()
    win.SetOffScreenRendering(1)
    win.SetSize(size, size)
    win.SetMultiSamples(0)
    win.AddRenderer(r)

    for pos, col, intensity in [
        ((-4.0, -5.0, 6.0), (1.0, 0.94, 0.84), 1.15),
        ((4.5, 3.5, 4.5), (0.62, 0.82, 1.0), 0.72),
        ((0.0, -5.5, 2.0), (0.90, 0.92, 1.0), 0.38),
    ]:
        l = vtk.vtkLight()
        l.SetLightTypeToSceneLight()
        l.SetPosition(*pos)
        l.SetFocalPoint(0, 0, 1.1)
        l.SetColor(*col)
        l.SetIntensity(intensity)
        r.AddLight(l)

    mappers = _create_vtk_mappers()
    floor = vtk.vtkActor()
    floor.SetMapper(mappers["box"])
    floor.SetScale(2.5, 2.5, 0.04)
    floor.SetPosition(0, 0, -0.04)
    floor.GetProperty().SetColor(0.24, 0.28, 0.37)
    r.AddActor(floor)

    rig = VtkCharacterRig(r, mappers, spec)
    cam = r.GetActiveCamera()
    cam.SetViewUp(0, 0, 1)
    cam.SetViewAngle(32)
    grab = vtk.vtkWindowToImageFilter()
    grab.SetInput(win)
    grab.ReadFrontBufferOff()
    grab.SetInputBufferTypeToRGB()

    views = [
        ("FRONT", -math.pi * 0.5, "neutral", "X"),
        ("THREE-QUARTER", -math.pi * 0.24, "determined", "C"),
        ("SIDE", 0.0, "neutral", "X"),
        ("BACK", math.pi * 0.5, "neutral", "X"),
    ]
    sheet = Image.new("RGB", (size * 4, size + 36), (14, 17, 26))
    draw = ImageDraw.Draw(sheet)
    fp = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    font = ImageFont.truetype(fp, 20) if Path(fp).exists() else ImageFont.load_default()

    for idx, (label, yaw, expr, mouth) in enumerate(views):
        pose = _solve_full_pose(
            spec, 0.4, 0.0, 0.0, 0.0, yaw,
            "idle", 0.5, 1.0, {}, False, None,
            mouth, mouth != "X", expr, (0.0, 0.0), {},
        )
        rig.apply_pose(pose, 0.4)
        cam.SetPosition(0.0, -4.45, 1.42)
        cam.SetFocalPoint(0.0, 0.0, 1.08)
        r.ResetCameraClippingRange()
        win.Render()
        grab.Modified()
        grab.Update()
        arr = vtk_to_numpy(grab.GetOutput().GetPointData().GetScalars()).reshape(size, size, 3)[::-1]
        sheet.paste(Image.fromarray(arr), (idx * size, 0))
        tw = draw.textlength(f"{spec.display_name} · {label}", font=font)
        draw.text((idx * size + (size - tw) / 2, size + 7), f"{spec.display_name} · {label}", font=font, fill=(255, 224, 130))

    win.Finalize()
    out = Path(output_path).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    return out


def render_scene(
    config: dict,
    output_path: str,
    quality: str = "standard",
    progress_cb: Optional[Callable[[int, int, str], None]] = None,
    cancel_event: Optional[threading.Event] = None,
    save_sheet_path: Optional[str] = None,
) -> dict:
    """Compile, simulate, mix audio, and render a full V22 3D MP4 directly to FFmpeg."""
    import vtk
    from vtk.util.numpy_support import vtk_to_numpy

    t_wall0 = time.perf_counter()
    width, height, fps = QUALITY_PRESETS.get(quality, QUALITY_PRESETS["standard"])
    plan = compile_scene(config)
    sim = simulate_timeline(plan, fps)
    metrics = validate_simulation(plan, sim)

    out_path = Path(output_path).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="studio-v22-") as tmp:
        tmp_dir = Path(tmp)
        wav_path, mouth_tracks, audio_report = v22_audio.build_soundtrack(
            plan["duration"], fps, plan["dialogue"], sim["collisions"], sim["motion_sfx"], tmp_dir, music=True
        )

        # Build reusable VTK renderer
        r = vtk.vtkRenderer()
        has_bg_img = bool(plan["background_image"] and Path(plan["background_image"]).is_file())
        if has_bg_img:
            # Transparent-like chroma key fallback: dark slate bg composited under RGBA foreground
            r.SetBackground(0.0, 0.0, 0.0)
        else:
            r.SetBackground(0.90, 0.48, 0.30)
            r.SetBackground2(0.09, 0.13, 0.28)
            r.GradientBackgroundOn()

        win = vtk.vtkRenderWindow()
        win.SetOffScreenRendering(1)
        win.SetSize(width, height)
        win.SetMultiSamples(0)
        win.AddRenderer(r)
        if hasattr(r, "UseFXAAOn"):
            r.UseFXAAOn()

        for pos, col, intensity in [
            ((-5.8, -6.8, 8.8), (1.0, 0.86, 0.68), 1.15),
            ((5.6, 4.8, 6.2), (0.48, 0.76, 1.0), 0.76),
            ((0.0, -8.5, 2.8), (0.86, 0.90, 1.0), 0.36),
        ]:
            l = vtk.vtkLight()
            l.SetLightTypeToSceneLight()
            l.SetPosition(*pos)
            l.SetFocalPoint(0, 0, 1.15)
            l.SetColor(*col)
            l.SetIntensity(intensity)
            r.AddLight(l)

        mappers = _create_vtk_mappers()
        bg_arr = None
        if has_bg_img:
            bg_arr = _load_background_texture(plan["background_image"], width, height)
            win.SetAlphaBitPlanes(1)
            r.SetBackgroundAlpha(0.0)
        else:
            _populate_rooftop(r, mappers)

        lead_rig = VtkCharacterRig(r, mappers, plan["lead_spec"])
        partner_rig = VtkCharacterRig(r, mappers, plan["partner_spec"]) if plan["partner_spec"] else None

        # Reusable 3D collision VFX pool (sparks + expanding shockwave ring)
        num_sparks = 18
        spark_actors = []
        srng = random.Random(222)
        spark_dirs = [unit(V(srng.uniform(-1, 1), srng.uniform(-0.7, 0.7), srng.uniform(-0.2, 1.0))) for _ in range(num_sparks)]
        for _ in range(num_sparks):
            ac = vtk.vtkActor()
            ac.SetMapper(mappers["sphere"])
            ac.GetProperty().LightingOff()
            ac.SetScale(0.001, 0.001, 0.001)
            r.AddActor(ac)
            spark_actors.append(ac)
        shock_ac = vtk.vtkActor()
        shock_ac.SetMapper(mappers["ring"])
        shock_ac.GetProperty().LightingOff()
        shock_ac.SetScale(0.001, 0.001, 0.001)
        r.AddActor(shock_ac)

        cam = r.GetActiveCamera()
        cam.SetViewUp(0, 0, 1)
        grab = vtk.vtkWindowToImageFilter()
        grab.SetInput(win)
        grab.ReadFrontBufferOff()
        grab.SetInputBufferTypeToRGBA() if has_bg_img else grab.SetInputBufferTypeToRGB()

        fp = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        font_cap = ImageFont.truetype(fp, max(16, int(height * 0.044))) if Path(fp).exists() else ImageFont.load_default()

        cmd = [
            "ffmpeg", "-y", "-v", "error",
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{height}",
            "-r", str(fps), "-i", "-",
            "-i", str(wav_path),
            "-c:v", "libx264", "-preset", "fast", "-threads", "4",
            "-crf", "19", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-shortest",
            "-movflags", "+faststart", str(out_path),
        ]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        total = sim["total_frames"]
        sample_indices = set(np.linspace(0, total - 1, 9, dtype=int).tolist()) if save_sheet_path else set()
        sheet_frames: List[Image.Image] = []

        try:
            for fi in range(total):
                if cancel_event is not None and cancel_event.is_set():
                    raise RuntimeError("Render cancelled by user.")
                t = fi / float(fps)

                lp = dict(sim["frames_lead"][fi])
                l_id = plan["lead_spec"].id
                l_mouth = mouth_tracks.get(l_id, [])
                if fi < len(l_mouth):
                    lp["mouth_shape"] = l_mouth[fi]

                gaze_l = None
                gaze_p = None
                if partner_rig and sim["frames_partner"]:
                    pp = dict(sim["frames_partner"][fi])
                    p_id = plan["partner_spec"].id
                    p_mouth = mouth_tracks.get(p_id, [])
                    if fi < len(p_mouth):
                        pp["mouth_shape"] = p_mouth[fi]
                    gaze_l = pp["head"]
                    gaze_p = lp["head"]
                    partner_rig.apply_pose(pp, t, gaze_p)

                lead_rig.apply_pose(lp, t, gaze_l)

                # Update shared collision VFX
                active_col = None
                flash = 0.0
                for c in sim["collisions"]:
                    dt = t - c["time"]
                    if 0.0 <= dt < 0.38:
                        active_col = (dt, c)
                        if not c["blocked"] and dt < 0.08:
                            flash = max(flash, (1.0 - dt / 0.08) * 0.42)

                if active_col:
                    dt, col = active_col
                    u = dt / 0.38
                    p0 = V(*col["point"])
                    c_rgb = (0.35, 0.94, 1.0) if col["blocked"] else (1.0, 0.84, 0.28)
                    for si, sac in enumerate(spark_actors):
                        pos = p0 + spark_dirs[si] * (3.2 * dt) - Z * (2.6 * dt * dt)
                        sc = max(0.001, (1.0 - u) * 0.055 * col["strength"])
                        sac.SetPosition(*pos)
                        sac.SetScale(sc, sc, sc)
                        sac.GetProperty().SetColor(*(1.0, 1.0, 0.9) if si % 2 == 0 else c_rgb)
                    rs = 0.16 + u * (0.95 if col["blocked"] else 1.42)
                    shock_ac.SetPosition(*p0)
                    shock_ac.SetOrientation(0.0, 90.0, 0.0)
                    shock_ac.SetScale(rs, rs, 0.35)
                    shock_ac.GetProperty().SetColor(*c_rgb)
                    shock_ac.GetProperty().SetOpacity(max(0.02, 1.0 - u))
                else:
                    for sac in spark_actors:
                        sac.SetScale(0.001, 0.001, 0.001)
                    shock_ac.SetScale(0.001, 0.001, 0.001)

                cpos, cfoc, fov = _camera_for_frame(plan, sim, fi, t)
                cam.SetPosition(*cpos)
                cam.SetFocalPoint(*cfoc)
                cam.SetViewAngle(fov)
                r.ResetCameraClippingRange()
                win.Render()
                grab.Modified()
                grab.Update()

                if has_bg_img and bg_arr is not None:
                    rgba = vtk_to_numpy(grab.GetOutput().GetPointData().GetScalars()).reshape(height, width, 4)[::-1]
                    alpha = rgba[:, :, 3:4].astype(np.float32) / 255.0
                    rgb = (rgba[:, :, :3].astype(np.float32) * alpha + bg_arr.astype(np.float32) * (1.0 - alpha)).astype(np.uint8)
                else:
                    rgb = vtk_to_numpy(grab.GetOutput().GetPointData().GetScalars()).reshape(height, width, 3)[::-1].copy()

                # Subtle caption + brief impact flash overlay
                active_line = next(
                    (d for d in plan["dialogue"] if d["start"] - 0.06 <= t <= d["start"] + d.get("actual_duration", 1.2) + 0.18),
                    None,
                )
                if active_line or flash > 0.02:
                    im = Image.fromarray(rgb)
                    dr = ImageDraw.Draw(im, "RGBA")
                    if flash > 0.02:
                        dr.rectangle([0, 0, width, height], fill=(255, 255, 255, int(clamp(flash) * 180)))
                    if active_line:
                        label = f"{active_line['speaker'].upper()}: {active_line['text']}"
                        tw = dr.textlength(label, font=font_cap)
                        tx = (width - tw) * 0.5
                        ty = height - int(height * 0.115)
                        dr.rounded_rectangle([tx - 16, ty - 6, tx + tw + 16, ty + int(height * 0.062)], radius=10, fill=(8, 12, 24, 210))
                        tcol = (255, 218, 92, 255) if active_line["speaker"] == "max" else (255, 132, 148, 255)
                        dr.text((tx, ty), label, font=font_cap, fill=tcol)
                    rgb = np.asarray(im, dtype=np.uint8)

                if fi in sample_indices:
                    sheet_frames.append(Image.fromarray(rgb).resize((426, 240), Image.Resampling.LANCZOS))

                proc.stdin.write(rgb.tobytes())
                if progress_cb and (fi % max(1, fps // 2) == 0 or fi == total - 1):
                    progress_cb(fi + 1, total, f"Rendering {fi + 1}/{total} frames")

            proc.stdin.close()
            if proc.wait() != 0:
                raise RuntimeError("FFmpeg encoding failed.")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            win.Finalize()

    if save_sheet_path and sheet_frames:
        cols, rows = 3, 3
        sh = Image.new("RGB", (426 * cols, 240 * rows), (10, 12, 20))
        for idx, fim in enumerate(sheet_frames[:9]):
            sh.paste(fim, ((idx % cols) * 426, (idx // cols) * 240))
        sh.save(Path(save_sheet_path).resolve())

    elapsed = time.perf_counter() - t_wall0
    peak_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    return {
        "output": str(out_path),
        "quality": quality,
        "width": width,
        "height": height,
        "fps": fps,
        "render_seconds": round(elapsed, 2),
        "effective_fps": round(sim["total_frames"] / max(0.01, elapsed), 2),
        "peak_rss_mb": round(peak_mb, 1),
        "size_bytes": out_path.stat().st_size,
        "metrics": metrics,
        "audio": audio_report,
        "warnings": plan["warnings"],
        "collisions": sim["collisions"],
    }


def main():
    p = argparse.ArgumentParser(description="AI Cartoon Studio V22 — 3D animation engine CLI.")
    p.add_argument("--scene", help="Path to structured scene text file.")
    p.add_argument("--movement", default="approaches, raises his guard, dodges a punch, performs a flying kick, lands, speaks, and delivers a final kick")
    p.add_argument("--partner-movement", default="guards, punches, blocks the flying kick, recovers, and reacts to the final strike")
    p.add_argument("--camera", default="wide tracking shot, medium combat shot, dialogue close-up, wide impact shot")
    p.add_argument("--dialogue", default="Max: Not today!")
    p.add_argument("--characters", default="Max, Villain")
    p.add_argument("--duration", type=float, default=10.0)
    p.add_argument("--background-image", default=None)
    p.add_argument("--quality", choices=list(QUALITY_PRESETS), default="standard")
    p.add_argument("--output", default="v22_benchmark.mp4")
    p.add_argument("--sheet", default=None, help="Optional path to save a 3x3 contact sheet PNG.")
    p.add_argument("--turnaround", choices=["max", "villain"], default=None, help="Render a 4-angle character turnaround sheet instead of video.")
    p.add_argument("--report-json", default=None, help="Optional JSON path for render metrics and verification report.")
    args = p.parse_args()

    if args.turnaround:
        out = render_turnaround_sheet(args.output, args.turnaround)
        print(f"Turnaround saved -> {out}")
        return

    if args.scene:
        cfg = parse_structured_script(Path(args.scene).read_text(encoding="utf-8"))
    else:
        cfg = {
            "characters": args.characters,
            "movement": args.movement,
            "partner_movement": args.partner_movement,
            "camera": args.camera,
            "dialogue": args.dialogue,
            "duration": args.duration,
        }
    if args.background_image:
        cfg["background_image"] = args.background_image

    def on_prog(done, total, msg):
        if done == 1 or done % 30 == 0 or done == total:
            print(f"  {done}/{total} ({done * 100 / total:5.1f}%)", flush=True)

    rep = render_scene(cfg, args.output, args.quality, progress_cb=on_prog, save_sheet_path=args.sheet)
    print(json.dumps(rep, indent=2), flush=True)
    if args.report_json:
        Path(args.report_json).write_text(json.dumps(rep, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
