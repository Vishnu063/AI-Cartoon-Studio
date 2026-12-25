"""AI Cartoon Studio V25 — Continuous Stateful Motion System & Smooth Pose Blending.

Fixes V24 defects:
1. Character position NO LONGER resets between walking, running, turning, and stopping.
2. Character rotation (yaw) PERSISTS after turn_around into all subsequent actions.
3. Smooth cross-fade pose blending (0.22s smoothstep window) eliminates abrupt action snaps.
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

import numpy as np

from v22_characters import V, Z, clamp
from v23_episode import lerp, smooth
from v23_profiles import CharacterProfile
from v24_motion import solve_actor_pose_v24


def blend_poses_v25(p0: dict, p1: dict, alpha: float) -> dict:
    """Smoothly interpolate two full-body poses (positions, angles, limbs) with zero detachment."""
    a = smooth(clamp(alpha, 0.0, 1.0))
    out = dict(p1)
    for k in ("root", "hip", "spine", "chest", "neck", "head"):
        out[k] = lerp(p0[k], p1[k], a)
    # Shortest-arc angular blend
    for k in ("yaw", "chest_yaw", "head_yaw", "head_pitch"):
        d = ((float(p1[k]) - float(p0[k]) + math.pi) % math.tau) - math.pi
        out[k] = float(p0[k]) + d * a
    out["arms"] = [
        (lerp(p0["arms"][i][0], p1["arms"][i][0], a), lerp(p0["arms"][i][1], p1["arms"][i][1], a), lerp(p0["arms"][i][2], p1["arms"][i][2], a))
        for i in range(2)
    ]
    out["legs"] = [
        (lerp(p0["legs"][i][0], p1["legs"][i][0], a), lerp(p0["legs"][i][1], p1["legs"][i][1], a), lerp(p0["legs"][i][2], p1["legs"][i][2], a))
        for i in range(2)
    ]
    out["foot_dirs"] = [lerp(p0["foot_dirs"][i], p1["foot_dirs"][i], a) for i in range(2)]
    out["blink"] = lerp(float(p0.get("blink", 0.0)), float(p1.get("blink", 0.0)), a)
    return out


def compute_segment_states(
    timeline: List[dict],
    start_x: float,
    start_y: float,
    start_yaw: float,
    walk_range: Optional[Tuple[float, float]] = None,
) -> List[dict]:
    """Accumulate continuous (x0, x1, y, yaw0, yaw1) across all segments so position & heading never reset."""
    x = float(start_x)
    y = float(start_y)
    yaw = float(start_yaw)
    states: List[dict] = []

    for seg in timeline:
        s0 = float(seg["start"])
        s1 = float(seg["end"])
        dur = max(1e-4, s1 - s0)
        act = str(seg.get("action", "idle"))
        x0, y0, yaw0 = x, y, yaw
        x1, y1, yaw1 = x, y, yaw

        if act in ("walk", "approach", "run"):
            if "walk_range" in seg:
                wr = seg["walk_range"]
                x0, x1 = float(wr[0]), float(wr[1])
            elif walk_range and not any(st["action"] in ("walk", "approach", "run") for st in states):
                x0, x1 = float(walk_range[0]), float(walk_range[1])
            else:
                spd = 1.45 if act == "run" else 0.78
                dist = spd * dur
                x1 = x0 + math.cos(yaw0) * dist
                y1 = y0 + math.sin(yaw0) * dist
        elif act == "turn_around":
            ang = float(seg.get("angle", math.pi))
            yaw1 = yaw0 + ang

        states.append({
            **seg,
            "action": act,
            "start": s0,
            "end": s1,
            "x0": x0, "x1": x1,
            "y0": y0, "y1": y1,
            "yaw0": yaw0, "yaw1": yaw1,
        })
        x, y, yaw = x1, y1, yaw1
    return states


def evaluate_actor_timeline_v25(
    profile: CharacterProfile,
    states: List[dict],
    t: float,
    expression: str,
    mouth_shape: str,
    is_speaking: bool,
    phase_offset: float,
    impact: Optional[dict] = None,
    blend_sec: float = 0.22,
    knock_offset_x: float = 0.0,
) -> dict:
    """Evaluate a continuous actor pose at time t with persistent position/yaw and smooth transition blending."""
    idx = 0
    for i, st in enumerate(states):
        if st["start"] <= t <= st["end"]:
            idx = i
            break
        elif t > st["end"]:
            idx = i
    st = states[idx]
    u = clamp((t - st["start"]) / max(1e-4, st["end"] - st["start"]))
    act = st["action"]
    wr = (st["x0"], st["x1"]) if act in ("walk", "approach", "run") else None
    yaw_in = st["yaw0"]
    cur_x = st["x0"] + knock_offset_x
    cur_y = st["y0"]

    pose = solve_actor_pose_v24(
        profile, t, cur_x, cur_y, yaw_in, act, u,
        expression, mouth_shape, is_speaking, phase_offset, impact, wr,
    )
    # Persist exact cumulative yaw for turn_around & all subsequent segments
    if act == "turn_around":
        pose["yaw"] = lerp(st["yaw0"], st["yaw1"], smooth(u))
        pose["chest_yaw"] = pose["yaw"]
        pose["head_yaw"] = pose["yaw"]

    # Smooth pose cross-fade blending right after a segment boundary!
    if idx > 0 and (t - st["start"]) < blend_sec:
        prev = states[idx - 1]
        p_wr = (prev["x0"], prev["x1"]) if prev["action"] in ("walk", "approach", "run") else None
        prev_pose = solve_actor_pose_v24(
            profile, t, prev["x1"] + knock_offset_x, prev["y1"], prev["yaw1"], prev["action"], 1.0,
            expression, mouth_shape, is_speaking, phase_offset, impact, p_wr,
        )
        if prev["action"] == "turn_around":
            prev_pose["yaw"] = prev["yaw1"]
            prev_pose["chest_yaw"] = prev["yaw1"]
            prev_pose["head_yaw"] = prev["yaw1"]
        pose = blend_poses_v25(prev_pose, pose, (t - st["start"]) / blend_sec)

    return pose
