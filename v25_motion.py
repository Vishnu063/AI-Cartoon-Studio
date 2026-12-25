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


def _solve_grounded_locomotion_2d(
    profile: CharacterProfile,
    st: dict,
    t: float,
    u: float,
    expression: str,
    mouth_shape: str,
    is_speaking: bool,
    phase_offset: float,
    knock_offset_x: float = 0.0,
    knock_offset_y: float = 0.0,
) -> dict:
    """Direction-specific locomotion with EXACT world-space foot locking (zero planted-foot slide)."""
    act = st["action"]
    prog = smooth(clamp(u, 0.0, 1.0))
    x0, y0, x1, y1 = st["x0"], st["y0"], st["x1"], st["y1"]
    dist = math.hypot(x1 - x0, y1 - y0)
    yaw_base = st["yaw0"]
    s = profile.scale
    w = profile.width
    bl = profile_bone_lengths(profile)
    ankle_z = bl["ankle_height"]

    # True movement direction vs body facing direction
    if dist > 1e-5:
        move_dir = V((x1 - x0) / dist, (y1 - y0) / dist, 0.0)
    else:
        move_dir = V(math.cos(yaw_base), math.sin(yaw_base), 0.0)
    fwd_b = V(math.cos(yaw_base), math.sin(yaw_base), 0.0)
    side_b = V(-fwd_b[1], fwd_b[0], 0.0)

    p_start = V(x0 + knock_offset_x, y0 + knock_offset_y, 0.0)
    root_xy = p_start + move_dir * (prog * dist)

    # Direction-specific stride parameters
    is_run = (act == "run")
    is_back = (act == "walk_back")
    is_strafe = act in ("strafe_left", "strafe_right")
    if is_run:
        step_len = 0.62 * s
        lift_h = 0.22 * s
        fwd_lean = 0.20
        lat_lean = 0.0
        arm_amp = 0.28 * s
        stance_w = 0.132 * s * w
    elif is_back:
        step_len = 0.34 * s
        lift_h = 0.09 * s
        fwd_lean = -0.05
        lat_lean = 0.0
        arm_amp = 0.11 * s
        stance_w = 0.138 * s * w
    elif is_strafe:
        step_len = 0.32 * s
        lift_h = 0.11 * s
        fwd_lean = 0.04
        lat_lean = (0.06 if act == "strafe_left" else -0.06)
        arm_amp = 0.08 * s
        stance_w = 0.165 * s * w
    else:
        step_len = 0.42 * s
        lift_h = 0.13 * s
        fwd_lean = 0.07
        lat_lean = 0.0
        arm_amp = 0.18 * s
        stance_w = 0.132 * s * w

    # Discrete step-anchored foot positions (planted foot NEVER moves while in stance!)
    s_pos = prog * dist
    if dist < 1e-4:
        step_idx = 0
        step_u = 0.0
        stance_i = 0
        ankles = [
            p_start + side_b * (-stance_w) + Z * ankle_z,
            p_start + side_b * stance_w + Z * ankle_z,
        ]
        foot_planted_event = False
        swing_sin = 0.0
    else:
        # Fit complete strides to the segment: avoid stopping mid-swing.
        step_count = max(2, math.ceil(dist / step_len))
        step_len = dist / step_count
        step_idx = min(step_count - 1, int(math.floor(s_pos / step_len)))
        step_u = clamp((s_pos - step_idx * step_len) / step_len, 0.0, 1.0)
        stance_i = step_idx % 2
        swing_i = 1 - stance_i
        sg_st = -1.0 if stance_i == 0 else 1.0
        sg_sw = -sg_st

        def anchor(step):
            if step <= 0:
                return 0.0
            if step >= step_count - 1:
                return dist
            return (step + 0.5) * step_len

        s_anchor_st = anchor(step_idx)
        s_anchor_prev = anchor(step_idx - 1)
        s_anchor_next = anchor(step_idx + 1)

        ak_stance = p_start + move_dir * s_anchor_st + side_b * (sg_st * stance_w) + Z * ankle_z
        sw_from = p_start + move_dir * s_anchor_prev + side_b * (sg_sw * stance_w)
        sw_to = p_start + move_dir * s_anchor_next + side_b * (sg_sw * stance_w)
        sw_prog = smooth(step_u)
        swing_sin = math.sin(math.pi * step_u)
        # Keep stance foot strictly grounded; swing foot arcs cleanly above ground
        ak_swing = lerp(sw_from, sw_to, sw_prog) + Z * (ankle_z + lift_h * swing_sin)

        ankles = [None, None]
        ankles[stance_i] = ak_stance
        ankles[swing_i] = ak_swing
        foot_planted_event = (step_u < 0.10 or step_u > 0.90)

    # Subtle natural weight transfer & bobbing (clamped so legs never over-stretch!)
    sg_st = -1.0 if stance_i == 0 else 1.0
    bob = -0.025 * s * (1.0 - swing_sin) + (0.045 * s * swing_sin if is_run else 0.012 * s * swing_sin)
    hip_z_base = ankle_z + bl["thigh"] + bl["shin"] - 0.042 * s + bob
    sway = sg_st * (0.028 * s if not is_strafe else 0.018 * s) * math.sin(math.pi * (step_u if dist > 1e-4 else 0.5))
    hip = root_xy + side_b * sway + Z * hip_z_base

    # Ensure hip is strictly within leg reach of BOTH ankles (preserves exact bone lengths!)
    max_reach = (bl["thigh"] + bl["shin"]) * 0.975
    for i, sg in enumerate((-1.0, 1.0)):
        hp_i = hip + side_b * (sg * 0.132 * s * w)
        d_vec = hp_i - ankles[i]
        horiz = math.hypot(d_vec[0], d_vec[1])
        if math.hypot(horiz, d_vec[2]) > max_reach:
            dz_allow = math.sqrt(max(0.04, max_reach * max_reach - min(horiz, max_reach * 0.96) ** 2))
            target_z = ankles[i][2] + dz_allow
            if hip[2] > target_z:
                hip = V(hip[0], hip[1], target_z)

    # Coordinated torso twist & lean
    twist = (0.09 if not is_strafe else 0.04) * sg_st * math.cos(math.pi * (step_u if dist > 1e-4 else 0.5))
    chest_yaw = yaw_base - twist
    head_yaw = yaw_base + 0.08 * math.sin(t * 0.9 + phase_offset)
    f_c = V(math.cos(chest_yaw), math.sin(chest_yaw), 0.0)
    side_c = V(-f_c[1], f_c[0], 0.0)

    lean_vec = fwd_b * fwd_lean + side_b * lat_lean
    spine = hip + unit(Z + lean_vec * 0.45) * bl["pelvis_to_spine"]
    chest = spine + unit(Z + lean_vec * 0.85) * bl["spine_to_chest"]
    neck = chest + unit(Z + lean_vec * 0.55) * bl["chest_to_neck"]
    head = neck + Z * bl["neck_to_head"]

    # Solve exact 2-bone IK for both legs (planted foot locked to world coordinate!)
    legs = []
    for i, sg in enumerate((-1.0, 1.0)):
        hp_i = hip + side_b * (sg * 0.132 * s * w)
        kn_i, ak_i = solve_ik2(hp_i, ankles[i], bl["thigh"], bl["shin"], fwd_b)
        legs.append((hp_i, kn_i, ak_i))

    # Direction-specific natural arm swing
    arms = []
    for i, sg in enumerate((-1.0, 1.0)):
        sh_i = chest + side_c * (sg * 0.24 * s * w) + Z * (0.10 * s)
        # Opposite arm swings forward with swinging leg
        phase_sg = (1.0 if i == stance_i else -1.0) * math.cos(math.pi * (step_u if dist > 1e-4 else 0.5))
        if is_strafe:
            ha_tgt = sh_i + side_c * (sg * 0.20 * s) + f_c * (0.14 * s) - Z * (0.34 * s)
        elif is_run:
            ha_tgt = sh_i + f_c * (0.20 * s + phase_sg * arm_amp) + side_c * (sg * 0.10 * s) - Z * (0.22 * s - 0.08 * s * max(0.0, phase_sg))
        elif is_back:
            ha_tgt = sh_i + f_c * (0.12 * s - phase_sg * arm_amp) + side_c * (sg * 0.12 * s) - Z * (0.34 * s)
        else:
            ha_tgt = sh_i + f_c * (0.10 * s + phase_sg * arm_amp) + side_c * (sg * 0.09 * s) - Z * (0.39 * s)
        pole = unit(-f_c * 0.68 + side_c * (sg * 0.68) - Z * 0.25)
        el_i, ha_i = solve_ik2(sh_i, ha_tgt, bl["upper_arm"], bl["forearm"], pole)
        arms.append((sh_i, el_i, ha_i))

    # Slight heel-to-toe pitch on swing foot; planted foot stays flat!
    foot_dirs = []
    for i, sg in enumerate((-1.0, 1.0)):
        if is_strafe:
            fd = unit(fwd_b + side_b * (sg * 0.18))
        elif dist > 1e-4 and i != stance_i:
            pitch_z = 0.14 * math.cos(math.pi * step_u)
            fd = unit(fwd_b + Z * pitch_z)
        else:
            fd = unit(fwd_b)
        foot_dirs.append(fd)

    blink = 1.0 if ((t + phase_offset) % 3.6) < 0.13 else 0.0
    return {
        "root": root_xy,
        "hip": hip,
        "spine": spine,
        "chest": chest,
        "neck": neck,
        "head": head,
        "yaw": yaw_base,
        "chest_yaw": chest_yaw,
        "head_yaw": head_yaw,
        "head_pitch": 0.02 if not is_back else -0.04,
        "arms": arms,
        "legs": legs,
        "foot_dirs": foot_dirs,
        "blink": blink,
        "mouth_shape": mouth_shape if is_speaking else "X",
        "expression": expression,
        "action": act,
        "vx": st["vx"],
        "vy": st["vy"],
        "foot_planted_event": foot_planted_event,
        "strike_active": False,
        "is_blocking": False,
    }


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
    yaw_base = st["yaw0"]

    if act in ("walk", "approach", "run", "walk_back", "strafe_left", "strafe_right"):
        return _solve_grounded_locomotion_2d(
            profile, st, t, u, expression, mouth_shape, is_speaking,
            phase_offset, knock_offset_x, knock_offset_y,
        )

    if act == "turn_around":
        # Smooth continuous rotation from yaw0 -> yaw1 rotating EVERY body joint consistently!
        cur_yaw = lerp(st["yaw0"], st["yaw1"], prog)
        base_pose = solve_actor_pose_v24(
            profile, t, x0 + knock_offset_x, y0 + knock_offset_y, 0.0, "idle_calm", u,
            expression, mouth_shape, is_speaking, phase_offset, impact, None,
        )
        rest_foot_yaw = float(base_pose["yaw"])
        rot_pose = _rotate_pose_around_root(base_pose, cur_yaw)
        rot_pose["yaw"] = cur_yaw
        rot_pose["chest_yaw"] = cur_yaw
        rot_pose["head_yaw"] = cur_yaw
        # Alternate raised steps around the turn. Each supporting ankle has
        # a fixed world-space anchor until that foot is lifted.
        angle = st["yaw1"] - yaw_base
        if abs(angle) > 1e-6:
            s, w = profile.scale, profile.width
            bl = profile_bone_lengths(profile)
            width = 0.132 * s * w
            ankle_z = bl["ankle_height"]
            step_count = max(2, 2 * math.ceil(abs(angle) / (math.pi / 2)))
            phase = prog * step_count
            step = min(step_count - 1, int(phase))
            q = clamp(phase - step)
            # The last two steps bring both feet to the final stance.
            def heading(k):
                return yaw_base + rest_foot_yaw + angle * (0.0 if k < 0 else min(1.0, (k + 1) / (step_count - 1)))

            swing = (step + (0 if angle > 0 else 1)) % 2
            pivot = V(x0 + knock_offset_x, y0 + knock_offset_y, 0.0)
            ankles, dirs = [], []
            for i, sg in enumerate((-1.0, 1.0)):
                last = step - 2 if i == swing else step - 1
                a0 = heading(last)
                a1 = heading(step) if i == swing else a0
                h0 = pivot + V(-math.sin(a0), math.cos(a0), 0.0) * (sg * width)
                h1 = pivot + V(-math.sin(a1), math.cos(a1), 0.0) * (sg * width)
                f = smooth(q) if i == swing else 0.0
                lift = 0.13 * s * math.sin(math.pi * q) if i == swing else 0.0
                ankles.append(lerp(h0, h1, f) + Z * (ankle_z + lift))
                a = lerp(a0, a1, f)
                dirs.append(V(math.cos(a), math.sin(a), 0.0))

            side = V(-math.sin(cur_yaw), math.cos(cur_yaw), 0.0)
            forward = V(math.cos(cur_yaw), math.sin(cur_yaw), 0.0)
            # Lower the entire torso as needed so both IK targets are reachable.
            hip = rot_pose["hip"]
            reach = (bl["thigh"] + bl["shin"]) * 0.98
            hip_z = hip[2]
            for i, sg in enumerate((-1.0, 1.0)):
                delta = hip + side * (sg * width) - ankles[i]
                horizontal = math.hypot(delta[0], delta[1])
                hip_z = min(hip_z, ankles[i][2] + math.sqrt(max(0.0, reach**2 - horizontal**2)))
            dz = Z * (hip_z - hip[2])
            for key in ("hip", "spine", "chest", "neck", "head"):
                rot_pose[key] = rot_pose[key] + dz
            rot_pose["arms"] = [tuple(j + dz for j in arm) for arm in rot_pose["arms"]]
            legs = []
            for i, sg in enumerate((-1.0, 1.0)):
                hp = rot_pose["hip"] + side * (sg * width)
                knee, foot = solve_ik2(hp, ankles[i], bl["thigh"], bl["shin"], forward)
                legs.append((hp, knee, foot))
            rot_pose["legs"] = legs
            rot_pose["foot_dirs"] = dirs
            rot_pose["foot_planted_event"] = q < 0.1 or q > 0.9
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

