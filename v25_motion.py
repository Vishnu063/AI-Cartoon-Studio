"""AI Cartoon Studio V25 — Continuous 2D Stateful Motion System & Bone-Length-Preserving Blending.

Fixes all independently reproduced V24/V25 motion defects:
1. Continuous movement along BOTH X and Y axes (walk -> turn 90 deg -> walk moves cleanly along +Y/-Y with zero jump!).
2. Persistent world-space position, yaw, velocity, and foot orientation across turns and stops.
3. Custom turn_around angles rotate EVERY body joint, arm, leg, and foot_dir consistently around the root.
4. Pose blending uses shortest-arc/quaternion rotation interpolation AND reapplies 2-bone IK so bone lengths stay invariant!
5. Grounded foot-contact clamping prevents floor penetration during planted phases.
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

import numpy as np

from v22_characters import V, Z, clamp, solve_ik2, unit
from v23_episode import lerp, smooth
from v23_profiles import CharacterProfile, profile_bone_lengths
from v24_motion import solve_actor_pose_v24


def _shortest_angle_delta(a0: float, a1: float) -> float:
    return ((a1 - a0 + math.pi) % math.tau) - math.pi


def _rot_z(vec: np.ndarray, angle: float) -> np.ndarray:
    c, s = math.cos(angle), math.sin(angle)
    return V(c * vec[0] - s * vec[1], s * vec[0] + c * vec[1], vec[2])


def _slerp_dir(d0: np.ndarray, d1: np.ndarray, a: float) -> np.ndarray:
    """Spherical linear interpolation between two unit 3D direction vectors."""
    u0, u1 = unit(d0), unit(d1)
    dot = clamp(float(np.dot(u0, u1)), -1.0, 1.0)
    if dot > 0.9995:
        return unit(lerp(u0, u1, a))
    if dot < -0.9995:
        # Rotate cleanly around Z axis for 180-degree opposite headings
        return _rot_z(u0, math.pi * a)
    theta = math.acos(dot)
    sin_t = math.sin(theta)
    w0 = math.sin((1.0 - a) * theta) / sin_t
    w1 = math.sin(a * theta) / sin_t
    return unit(u0 * w0 + u1 * w1)


def _rotate_pose_around_root(pose: dict, delta_yaw: float) -> dict:
    """Consistently rotate every body joint, limb, and foot direction around root XY by delta_yaw."""
    if abs(delta_yaw) < 1e-6:
        return pose
    rxy = V(pose["root"][0], pose["root"][1], 0.0)
    out = dict(pose)
    for k in ("root", "hip", "spine", "chest", "neck", "head"):
        out[k] = rxy + _rot_z(pose[k] - rxy, delta_yaw)
    out["yaw"] = float(pose["yaw"]) + delta_yaw
    out["chest_yaw"] = float(pose["chest_yaw"]) + delta_yaw
    out["head_yaw"] = float(pose["head_yaw"]) + delta_yaw
    out["arms"] = [
        tuple(rxy + _rot_z(j - rxy, delta_yaw) for j in arm)
        for arm in pose["arms"]
    ]
    out["legs"] = [
        tuple(rxy + _rot_z(j - rxy, delta_yaw) for j in leg)
        for leg in pose["legs"]
    ]
    out["foot_dirs"] = [unit(_rot_z(fd, delta_yaw)) for fd in pose["foot_dirs"]]
    return out


def blend_poses_v25(p0: dict, p1: dict, alpha: float, profile: Optional[CharacterProfile] = None) -> dict:
    """Blend two full-body poses while strictly preserving bone lengths via direction slerp + 2-bone IK."""
    a = smooth(clamp(alpha, 0.0, 1.0))
    out = dict(p1)

    out["root"] = lerp(p0["root"], p1["root"], a)
    out["hip"] = lerp(p0["hip"], p1["hip"], a)

    # Shortest-arc angular blending
    for k in ("yaw", "chest_yaw", "head_yaw", "head_pitch"):
        out[k] = float(p0[k]) + _shortest_angle_delta(float(p0[k]), float(p1[k])) * a

    # Preserve torso segment lengths using slerped unit directions
    if profile is not None:
        bl = profile_bone_lengths(profile)
        ankle_z = bl["ankle_height"]
        for src, dst, blen in (
            ("hip", "spine", bl["pelvis_to_spine"]),
            ("spine", "chest", bl["spine_to_chest"]),
            ("chest", "neck", bl["chest_to_neck"]),
            ("neck", "head", bl["neck_to_head"]),
        ):
            d0 = p0[dst] - p0[src]
            d1 = p1[dst] - p1[src]
            out[dst] = out[src] + _slerp_dir(d0, d1, a) * blen

        f_c = V(math.cos(out["chest_yaw"]), math.sin(out["chest_yaw"]), 0.0)
        side_c = V(-f_c[1], f_c[0], 0.0)
        f_b = V(math.cos(out["yaw"]), math.sin(out["yaw"]), 0.0)

        # Reapply 2-bone IK for both arms so upper_arm & forearm lengths stay exact!
        arms = []
        for i, sg in enumerate((-1.0, 1.0)):
            sh = out["chest"] + side_c * (sg * 0.24 * profile.scale * profile.width) + Z * (0.10 * profile.scale)
            ha_tgt = lerp(p0["arms"][i][2], p1["arms"][i][2], a)
            pole = unit(-f_c * 0.65 + side_c * (sg * 0.72) - Z * 0.25)
            el, ha = solve_ik2(sh, ha_tgt, bl["upper_arm"], bl["forearm"], pole)
            arms.append((sh, el, ha))
        out["arms"] = arms

        # Reapply 2-bone IK for both legs so thigh & shin lengths stay exact + ground clamp!
        side_b = V(-f_b[1], f_b[0], 0.0)
        legs = []
        lift_all = 0.0
        for i, sg in enumerate((-1.0, 1.0)):
            hp = out["hip"] + side_b * (sg * 0.132 * profile.scale * profile.width)
            ak_tgt = lerp(p0["legs"][i][2], p1["legs"][i][2], a)
            if ak_tgt[2] < ankle_z:
                ak_tgt = V(ak_tgt[0], ak_tgt[1], ankle_z)
            kn, ak = solve_ik2(hp, ak_tgt, bl["thigh"], bl["shin"], f_b)
            if ak[2] < ankle_z:
                lift_all = max(lift_all, ankle_z - ak[2])
            legs.append((hp, kn, ak))
        if lift_all > 0.0:
            for k in ("hip", "spine", "chest", "neck", "head"):
                out[k] = out[k] + Z * lift_all
            out["arms"] = [(x + Z * lift_all, y + Z * lift_all, z + Z * lift_all) for x, y, z in out["arms"]]
            legs = [(x + Z * lift_all, y + Z * lift_all, z + Z * lift_all) for x, y, z in legs]
        out["legs"] = legs
    else:
        for k in ("spine", "chest", "neck", "head"):
            out[k] = lerp(p0[k], p1[k], a)
        out["arms"] = [
            (lerp(p0["arms"][i][0], p1["arms"][i][0], a), lerp(p0["arms"][i][1], p1["arms"][i][1], a), lerp(p0["arms"][i][2], p1["arms"][i][2], a))
            for i in range(2)
        ]
        out["legs"] = [
            (lerp(p0["legs"][i][0], p1["legs"][i][0], a), lerp(p0["legs"][i][1], p1["legs"][i][1], a), lerp(p0["legs"][i][2], p1["legs"][i][2], a))
            for i in range(2)
        ]

    # Shortest-arc slerp for foot directions (never shrinks or reverses!)
    out["foot_dirs"] = [_slerp_dir(p0["foot_dirs"][i], p1["foot_dirs"][i], a) for i in range(2)]
    out["blink"] = lerp(float(p0.get("blink", 0.0)), float(p1.get("blink", 0.0)), a)
    return out


def compute_segment_states(
    timeline: List[dict],
    start_x: float,
    start_y: float,
    start_yaw: float,
    walk_range: Optional[Tuple[float, float]] = None,
) -> List[dict]:
    """Accumulate continuous 2D (x0,y0 -> x1,y1) and yaw (yaw0 -> yaw1) across all action segments."""
    x = float(start_x)
    y = float(start_y)
    yaw = float(start_yaw)
    states: List[dict] = []
    used_initial_wr = False

    for seg in timeline:
        s0 = float(seg["start"])
        s1 = float(seg["end"])
        dur = max(1e-4, s1 - s0)
        act = str(seg.get("action", "idle"))
        x0, y0, yaw0 = x, y, yaw
        x1, y1, yaw1 = x, y, yaw

        if act in ("walk", "approach", "run", "strafe_left", "strafe_right", "walk_back"):
            spd = 1.45 if act == "run" else 0.78
            if "walk_range" in seg and len(states) == 0:
                wr = seg["walk_range"]
                x0, x1 = float(wr[0]), float(wr[1])
                y0, y1 = y, y
                used_initial_wr = True
            elif walk_range and not used_initial_wr and len(states) == 0:
                x0, x1 = float(walk_range[0]), float(walk_range[1])
                y0, y1 = y, y
                used_initial_wr = True
            else:
                move_yaw = yaw0
                if act == "walk_back":
                    move_yaw = yaw0 + math.pi
                elif act == "strafe_left":
                    move_yaw = yaw0 + math.pi * 0.5
                elif act == "strafe_right":
                    move_yaw = yaw0 - math.pi * 0.5
                dist = float(seg.get("distance", spd * dur))
                x1 = x0 + math.cos(move_yaw) * dist
                y1 = y0 + math.sin(move_yaw) * dist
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
            "vx": (x1 - x0) / dur,
            "vy": (y1 - y0) / dur,
        })
        x, y, yaw = x1, y1, yaw1
    return states


def _solve_segment_pose_2d(
    profile: CharacterProfile,
    st: dict,
    t: float,
    u: float,
    expression: str,
    mouth_shape: str,
    is_speaking: bool,
    phase_offset: float,
    impact: Optional[dict],
    knock_offset_x: float = 0.0,
    knock_offset_y: float = 0.0,
) -> dict:
    """Solve any segment along true 2D heading (X & Y) with consistent full-body yaw rotation."""
    act = st["action"]
    prog = smooth(u)
    x0, y0, x1, y1 = st["x0"], st["y0"], st["x1"], st["y1"]
    dist = math.hypot(x1 - x0, y1 - y0)
    yaw_base = st["yaw0"]

    if act in ("walk", "approach", "run", "walk_back", "strafe_left", "strafe_right"):
        # Solve cleanly in local forward frame [0 -> dist], then rotate & translate to exact world (x, y, yaw_base)!
        local_act = "run" if act == "run" else "walk"
        local_pose = solve_actor_pose_v24(
            profile, t, 0.0, 0.0, 0.0, local_act, u,
            expression, mouth_shape, is_speaking, phase_offset, impact, (0.0, dist),
        )
        # Center local pose at origin, rotate entire body around Z to exact yaw_base, then place at world XY
        r_loc = V(local_pose["root"][0], local_pose["root"][1], 0.0)
        centered = dict(local_pose)
        for k in ("root", "hip", "spine", "chest", "neck", "head"):
            centered[k] = local_pose[k] - r_loc
        centered["arms"] = [tuple(j - r_loc for j in arm) for arm in local_pose["arms"]]
        centered["legs"] = [tuple(j - r_loc for j in leg) for leg in local_pose["legs"]]
        rot_pose = _rotate_pose_around_root(centered, yaw_base)
        shift = V(lerp(x0, x1, prog) + knock_offset_x, lerp(y0, y1, prog) + knock_offset_y, 0.0)
        for k in ("root", "hip", "spine", "chest", "neck", "head"):
            rot_pose[k] = rot_pose[k] + shift
        rot_pose["arms"] = [tuple(j + shift for j in arm) for arm in rot_pose["arms"]]
        rot_pose["legs"] = [tuple(j + shift for j in leg) for leg in rot_pose["legs"]]
        rot_pose["vx"] = st["vx"]
        rot_pose["vy"] = st["vy"]
        rot_pose["action"] = act
        return rot_pose

    if act == "turn_around":
        # Smooth continuous rotation from yaw0 -> yaw1 rotating EVERY body joint consistently!
        cur_yaw = lerp(st["yaw0"], st["yaw1"], prog)
        base_pose = solve_actor_pose_v24(
            profile, t, x0 + knock_offset_x, y0 + knock_offset_y, 0.0, "idle_calm", u,
            expression, mouth_shape, is_speaking, phase_offset, impact, None,
        )
        rot_pose = _rotate_pose_around_root(base_pose, cur_yaw)
        rot_pose["yaw"] = cur_yaw
        rot_pose["chest_yaw"] = cur_yaw
        rot_pose["head_yaw"] = cur_yaw
        rot_pose["action"] = act
        return rot_pose

    # Non-locomotion actions (idle, talk, combat, jump, sit, point, celebrate)
    base_pose = solve_actor_pose_v24(
        profile, t, x0 + knock_offset_x, y0 + knock_offset_y, yaw_base, act, u,
        expression, mouth_shape, is_speaking, phase_offset, impact, None,
    )
    base_pose["vx"] = 0.0
    base_pose["vy"] = 0.0
    return base_pose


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
    knock_offset_y: float = 0.0,
) -> dict:
    """Evaluate a continuous 2D actor pose at time t with invariant bone lengths & persistent heading."""
    idx = 0
    for i, st in enumerate(states):
        if st["start"] <= t <= st["end"]:
            idx = i
            break
        elif t > st["end"]:
            idx = i
    st = states[idx]
    u = clamp((t - st["start"]) / max(1e-4, st["end"] - st["start"]))
    pose = _solve_segment_pose_2d(
        profile, st, t, u, expression, mouth_shape, is_speaking, phase_offset, impact, knock_offset_x, knock_offset_y
    )

    if idx > 0 and (t - st["start"]) < blend_sec:
        prev = states[idx - 1]
        prev_pose = _solve_segment_pose_2d(
            profile, prev, t, 1.0, expression, mouth_shape, is_speaking, phase_offset, impact, knock_offset_x, knock_offset_y
        )
        pose = blend_poses_v25(prev_pose, pose, (t - st["start"]) / blend_sec, profile=profile)

    return pose
