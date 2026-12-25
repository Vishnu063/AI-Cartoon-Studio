"""AI Cartoon Studio V27 — Natural Motion Speed, Trapezoidal Velocity & Continuous Gait Phase.

Fixes all V26/V25 locomotion root causes:
1. Realistic physical speeds (walk 1.35 m/s, fast_walk 1.70 m/s, run 3.10 m/s, sprint 4.60 m/s)
   adapted cleanly to character proportions (profile.scale).
2. Replaces full-duration cubic smooth(u) easing with a true trapezoidal velocity profile:
   separate acceleration, steady cruise, and deceleration phases!
3. Momentum preservation across consecutive locomotion segments (walk -> run -> fast_walk
   does NOT brake to zero between segments!).
4. Cumulative gait phase continuity across segment boundaries.
5. World-space stance foot locking (< 0.1 cm/frame slide) + exact 2-bone IK bone lengths.
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

import numpy as np

from v22_characters import V, Z, clamp, solve_ik2, unit
from v23_episode import lerp, smooth
from v23_profiles import CharacterProfile, profile_bone_lengths
from v25_motion import _rotate_pose_around_root, _shortest_angle_delta, _slerp_dir, blend_poses_v25
from v24_motion import solve_actor_pose_v24
from v26_motion import apply_secondary_motion_v26, layer_upper_body_v26

# Physically believable reference speeds (m/s at scale=1.0)
SPEED_TABLE_V27: Dict[str, float] = {
    "walk": 1.35,
    "approach": 1.35,
    "fast_walk": 1.70,
    "run": 3.10,
    "sprint": 4.60,
    "walk_back": 0.95,
    "strafe_left": 1.10,
    "strafe_right": 1.10,
}

LOCOMOTION_ACTIONS = tuple(SPEED_TABLE_V27.keys())


def _step_len_for_action(act: str, scale: float) -> float:
    if act == "sprint":
        return 0.92 * scale
    if act == "run":
        return 0.72 * scale
    if act == "fast_walk":
        return 0.56 * scale
    if act == "walk_back":
        return 0.36 * scale
    if act in ("strafe_left", "strafe_right"):
        return 0.34 * scale
    return 0.48 * scale


def trapezoidal_progress(
    t_local: float,
    dur: float,
    accel_in: bool = True,
    decel_out: bool = True,
    ramp_frac: float = 0.16,
    ramp_max_s: float = 0.30,
) -> Tuple[float, float]:
    """Return (progress in [0,1], normalized_speed) with separate accel / steady cruise / decel phases."""
    dur = max(1e-4, dur)
    t_local = clamp(t_local, 0.0, dur)
    ta = min(ramp_max_s, dur * ramp_frac) if accel_in else 0.0
    td = min(ramp_max_s, dur * ramp_frac) if decel_out else 0.0
    if ta + td >= dur * 0.92:
        sc = (dur * 0.92) / max(ta + td, 1e-4)
        ta *= sc
        td *= sc
    tc = max(0.0, dur - ta - td)
    # Peak cruise velocity v_c normalized so total area == 1.0
    # area = 0.5*v_c*ta + v_c*tc + 0.5*v_c*td = v_c * (tc + 0.5*(ta + td))
    v_c = 1.0 / max(1e-5, tc + 0.5 * (ta + td))

    if ta > 0.0 and t_local < ta:
        # Cosine-free smooth quadratic ramp -> continuous velocity from 0 to v_c
        s = 0.5 * v_c * (t_local * t_local) / ta
        v = v_c * (t_local / ta)
    elif t_local <= ta + tc:
        s = 0.5 * v_c * ta + v_c * (t_local - ta)
        v = v_c
    else:
        tr = t_local - (ta + tc)
        if td > 0.0:
            s = 0.5 * v_c * ta + v_c * tc + v_c * tr - 0.5 * v_c * (tr * tr) / td
            v = v_c * max(0.0, 1.0 - tr / td)
        else:
            s = 1.0
            v = v_c
    return clamp(s, 0.0, 1.0), v


def compute_segment_states_v27(
    timeline: List[dict],
    start_x: float,
    start_y: float,
    start_yaw: float,
    scale: float = 1.0,
    walk_range: Optional[Tuple[float, float]] = None,
) -> List[dict]:
    """Accumulate continuous 2D (x, y), yaw, momentum flags, and cumulative gait phase across segments."""
    x, y, yaw = float(start_x), float(start_y), float(start_yaw)
    gait_phase = 0.0
    states: List[dict] = []
    used_wr = False

    n = len(timeline)
    for idx, seg in enumerate(timeline):
        s0 = float(seg["start"])
        s1 = float(seg["end"])
        dur = max(1e-4, s1 - s0)
        act = str(seg.get("action", "idle"))
        prev_is_loco = idx > 0 and str(timeline[idx - 1].get("action", "idle")) in LOCOMOTION_ACTIONS
        next_is_loco = idx + 1 < n and str(timeline[idx + 1].get("action", "idle")) in LOCOMOTION_ACTIONS

        x0, y0, yaw0 = x, y, yaw
        x1, y1, yaw1 = x, y, yaw
        step_len = _step_len_for_action(act, scale)
        phase0 = gait_phase

        if act in LOCOMOTION_ACTIONS:
            spd = float(seg.get("speed", SPEED_TABLE_V27[act] * scale))
            if "walk_range" in seg and idx == 0:
                wr = seg["walk_range"]
                x0, x1 = float(wr[0]), float(wr[1])
                y0, y1 = y, y
                dist = abs(x1 - x0)
                used_wr = True
            elif walk_range and not used_wr and idx == 0:
                x0, x1 = float(walk_range[0]), float(walk_range[1])
                y0, y1 = y, y
                dist = abs(x1 - x0)
                used_wr = True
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
            phase1 = phase0 + (dist / max(step_len, 1e-4))
            accel_in = not prev_is_loco
            decel_out = not next_is_loco
        else:
            dist = 0.0
            phase1 = phase0
            accel_in = False
            decel_out = False
            if act == "turn_around":
                yaw1 = yaw0 + float(seg.get("angle", math.pi))

        states.append({
            **seg,
            "action": act,
            "start": s0, "end": s1,
            "x0": x0, "x1": x1,
            "y0": y0, "y1": y1,
            "yaw0": yaw0, "yaw1": yaw1,
            "dist": dist,
            "step_len": step_len,
            "phase0": phase0,
            "phase1": phase1,
            "accel_in": accel_in,
            "decel_out": decel_out,
            "vx": (x1 - x0) / dur,
            "vy": (y1 - y0) / dur,
        })
        x, y, yaw = x1, y1, yaw1
        gait_phase = phase1
    return states


def _solve_locomotion_v27(
    profile: CharacterProfile,
    st: dict,
    t: float,
    t_local: float,
    expression: str,
    mouth_shape: str,
    is_speaking: bool,
    phase_offset: float,
    knock_offset_x: float = 0.0,
    knock_offset_y: float = 0.0,
) -> dict:
    """Natural speed, trapezoidal velocity, continuous gait phase, exact world-space foot locking."""
    act = st["action"]
    dur = max(1e-4, st["end"] - st["start"])
    prog, v_norm = trapezoidal_progress(
        t_local, dur,
        accel_in=bool(st.get("accel_in", True)),
        decel_out=bool(st.get("decel_out", True)),
    )
    x0, y0, x1, y1 = st["x0"], st["y0"], st["x1"], st["y1"]
    dist = float(st["dist"])
    step_len = float(st["step_len"])
    yaw_base = float(st["yaw0"])
    s, w = profile.scale, profile.width
    bl = profile_bone_lengths(profile)
    ankle_z = bl["ankle_height"]

    move_dir = V((x1 - x0) / dist, (y1 - y0) / dist, 0.0) if dist > 1e-5 else V(math.cos(yaw_base), math.sin(yaw_base), 0.0)
    fwd_b = V(math.cos(yaw_base), math.sin(yaw_base), 0.0)
    side_b = V(-fwd_b[1], fwd_b[0], 0.0)
    p_start = V(x0 + knock_offset_x, y0 + knock_offset_y, 0.0)
    root_xy = p_start + move_dir * (prog * dist)

    is_sprint = (act == "sprint")
    is_run = act in ("run", "sprint")
    is_fast = (act == "fast_walk")
    is_back = (act == "walk_back")
    is_strafe = act in ("strafe_left", "strafe_right")

    if is_sprint:
        lift_h, fwd_lean, lat_lean, arm_amp, stance_w = 0.28 * s, 0.28, 0.0, 0.34 * s, 0.128 * s * w
    elif is_run:
        lift_h, fwd_lean, lat_lean, arm_amp, stance_w = 0.23 * s, 0.21, 0.0, 0.28 * s, 0.132 * s * w
    elif is_fast:
        lift_h, fwd_lean, lat_lean, arm_amp, stance_w = 0.16 * s, 0.11, 0.0, 0.22 * s, 0.132 * s * w
    elif is_back:
        lift_h, fwd_lean, lat_lean, arm_amp, stance_w = 0.09 * s, -0.05, 0.0, 0.11 * s, 0.138 * s * w
    elif is_strafe:
        lift_h, fwd_lean, lat_lean, arm_amp, stance_w = 0.11 * s, 0.04, (0.06 if act == "strafe_left" else -0.06), 0.08 * s, 0.165 * s * w
    else:
        lift_h, fwd_lean, lat_lean, arm_amp, stance_w = 0.13 * s, 0.07, 0.0, 0.18 * s, 0.132 * s * w

    # Continuous gait phase across consecutive locomotion segments with stride-fitted complete steps!
    s_pos = prog * dist
    cont_phase = float(st.get("phase0", 0.0)) + (s_pos / max(step_len, 1e-4))
    if dist < 1e-4:
        step_idx, step_u, stance_i, swing_sin = 0, 0.0, 0, 0.0
        ankles = [p_start + side_b * (-stance_w) + Z * ankle_z, p_start + side_b * stance_w + Z * ankle_z]
        foot_planted_event = False
    else:
        step_count = max(2, math.ceil(dist / max(step_len, 1e-4)))
        fitted_len = dist / step_count
        local_idx = min(step_count - 1, int(math.floor(s_pos / fitted_len)))
        step_u = clamp((s_pos - local_idx * fitted_len) / fitted_len, 0.0, 1.0)
        base_phase_i = int(math.floor(float(st.get("phase0", 0.0))))
        step_idx = base_phase_i + local_idx
        cont_phase = float(st.get("phase0", 0.0)) + (s_pos / fitted_len)
        stance_i = step_idx % 2
        swing_i = 1 - stance_i
        sg_st = -1.0 if stance_i == 0 else 1.0
        sg_sw = -sg_st

        def _anchor(k: int) -> float:
            if k <= 0:
                return 0.0
            if k >= step_count - 1:
                return dist
            return (k + 0.5) * fitted_len

        ak_stance = p_start + move_dir * _anchor(local_idx) + side_b * (sg_st * stance_w) + Z * ankle_z
        sw_from = p_start + move_dir * _anchor(local_idx - 1) + side_b * (sg_sw * stance_w)
        sw_to = p_start + move_dir * _anchor(local_idx + 1) + side_b * (sg_sw * stance_w)
        swing_sin = math.sin(math.pi * step_u)
        ak_swing = lerp(sw_from, sw_to, smooth(step_u)) + Z * (ankle_z + lift_h * swing_sin)
        ankles = [None, None]
        ankles[stance_i] = ak_stance
        ankles[swing_i] = ak_swing
        foot_planted_event = (step_u < 0.09 or step_u > 0.91)

    # Dynamic weight transfer & hip bob proportional to actual velocity v_norm
    sg_st = -1.0 if stance_i == 0 else 1.0
    lean_scale = clamp(v_norm, 0.25, 1.15)
    bob = -0.024 * s * (1.0 - swing_sin) + (0.052 * s * swing_sin if is_run else 0.014 * s * swing_sin)
    hip_z = ankle_z + bl["thigh"] + bl["shin"] - 0.044 * s + bob
    sway = sg_st * (0.028 * s if not is_strafe else 0.018 * s) * math.sin(math.pi * (step_u if dist > 1e-4 else 0.5))
    hip = root_xy + side_b * sway + Z * hip_z

    # Strictly clamp hip height within leg reach of both ankles (exact bone lengths!)
    max_reach = (bl["thigh"] + bl["shin"]) * 0.975
    for i, sg in enumerate((-1.0, 1.0)):
        hp_i = hip + side_b * (sg * 0.132 * s * w)
        dv = hp_i - ankles[i]
        horiz = math.hypot(dv[0], dv[1])
        if math.hypot(horiz, dv[2]) > max_reach:
            dz_allow = math.sqrt(max(0.04, max_reach * max_reach - min(horiz, max_reach * 0.96) ** 2))
            if hip[2] > ankles[i][2] + dz_allow:
                hip = V(hip[0], hip[1], ankles[i][2] + dz_allow)

    twist = (0.11 if is_run else 0.08 if not is_strafe else 0.04) * sg_st * math.cos(math.pi * (step_u if dist > 1e-4 else 0.5))
    chest_yaw = yaw_base - twist
    head_yaw = yaw_base + 0.06 * math.sin(t * 0.9 + phase_offset)
    f_c = V(math.cos(chest_yaw), math.sin(chest_yaw), 0.0)
    side_c = V(-f_c[1], f_c[0], 0.0)

    lean_vec = (fwd_b * fwd_lean + side_b * lat_lean) * lean_scale
    spine = hip + unit(Z + lean_vec * 0.45) * bl["pelvis_to_spine"]
    chest = spine + unit(Z + lean_vec * 0.85) * bl["spine_to_chest"]
    neck = chest + unit(Z + lean_vec * 0.55) * bl["chest_to_neck"]
    head = neck + Z * bl["neck_to_head"]

    legs = []
    for i, sg in enumerate((-1.0, 1.0)):
        hp_i = hip + side_b * (sg * 0.132 * s * w)
        kn_i, ak_i = solve_ik2(hp_i, ankles[i], bl["thigh"], bl["shin"], fwd_b)
        legs.append((hp_i, kn_i, ak_i))

    arms = []
    for i, sg in enumerate((-1.0, 1.0)):
        sh_i = chest + side_c * (sg * 0.24 * s * w) + Z * (0.10 * s)
        phase_sg = (1.0 if i == stance_i else -1.0) * math.cos(math.pi * (step_u if dist > 1e-4 else 0.5))
        if is_strafe:
            ha_tgt = sh_i + side_c * (sg * 0.20 * s) + f_c * (0.14 * s) - Z * (0.34 * s)
        elif is_run:
            ha_tgt = sh_i + f_c * (0.22 * s + phase_sg * arm_amp) + side_c * (sg * 0.10 * s) - Z * (0.20 * s - 0.09 * s * max(0.0, phase_sg))
        elif is_back:
            ha_tgt = sh_i + f_c * (0.12 * s - phase_sg * arm_amp) + side_c * (sg * 0.12 * s) - Z * (0.34 * s)
        else:
            ha_tgt = sh_i + f_c * (0.10 * s + phase_sg * arm_amp) + side_c * (sg * 0.09 * s) - Z * (0.39 * s)
        pole = unit(-f_c * 0.68 + side_c * (sg * 0.68) - Z * 0.25)
        el_i, ha_i = solve_ik2(sh_i, ha_tgt, bl["upper_arm"], bl["forearm"], pole)
        arms.append((sh_i, el_i, ha_i))

    foot_dirs = []
    for i, sg in enumerate((-1.0, 1.0)):
        if is_strafe:
            fd = unit(fwd_b + side_b * (sg * 0.18))
        elif dist > 1e-4 and i != stance_i:
            fd = unit(fwd_b + Z * (0.16 * math.cos(math.pi * step_u)))
        else:
            fd = unit(fwd_b)
        foot_dirs.append(fd)

    blink = 1.0 if ((t + phase_offset) % 3.6) < 0.13 else 0.0
    return {
        "root": root_xy, "hip": hip, "spine": spine, "chest": chest, "neck": neck, "head": head,
        "yaw": yaw_base, "chest_yaw": chest_yaw, "head_yaw": head_yaw,
        "head_pitch": 0.02 if not is_back else -0.04,
        "arms": arms, "legs": legs, "foot_dirs": foot_dirs,
        "blink": blink, "mouth_shape": mouth_shape if is_speaking else "X",
        "expression": expression, "action": act,
        "vx": move_dir[0] * (st["vx"] if abs(st["vx"]) > 1e-5 else 0.0),
        "vy": move_dir[1] * (st["vy"] if abs(st["vy"]) > 1e-5 else 0.0),
        "foot_planted_event": foot_planted_event,
        "strike_active": False, "is_blocking": False,
        "gait_phase": cont_phase,
    }


def _solve_seg_v27(profile, st, t, expression, mouth_shape, is_speaking, phase_offset, impact, kx, ky):
    dur = max(1e-4, st["end"] - st["start"])
    tl = clamp(t - st["start"], 0.0, dur)
    u = tl / dur
    act = st["action"]
    if act in LOCOMOTION_ACTIONS:
        return _solve_locomotion_v27(profile, st, t, tl, expression, mouth_shape, is_speaking, phase_offset, kx, ky)
    if act == "turn_around":
        from v25_motion import _solve_segment_pose_2d
        return _solve_segment_pose_2d(profile, st, t, u, expression, mouth_shape, is_speaking, phase_offset, impact, kx, ky)
    return solve_actor_pose_v24(profile, t, st["x0"] + kx, st["y0"] + ky, st["yaw0"], act, u, expression, mouth_shape, is_speaking, phase_offset, impact, None)


def evaluate_actor_timeline_v27(
    profile: CharacterProfile,
    states: List[dict],
    t: float,
    expression: str,
    mouth_shape: str,
    is_speaking: bool,
    phase_offset: float,
    impact: Optional[dict] = None,
    blend_sec: float = 0.20,
    knock_offset_x: float = 0.0,
    knock_offset_y: float = 0.0,
    enable_secondary: bool = True,
) -> dict:
    """Evaluate continuous time-based V27 pose (120 Hz safe) with momentum & gait continuity."""
    idx = 0
    for i, st in enumerate(states):
        if st["start"] <= t <= st["end"]:
            idx = i; break
        if t > st["end"]:
            idx = i
    cur = _solve_seg_v27(profile, states[idx], t, expression, mouth_shape, is_speaking, phase_offset, impact, knock_offset_x, knock_offset_y)
    if idx > 0 and (t - states[idx]["start"]) < blend_sec:
        alpha = clamp((t - states[idx]["start"]) / blend_sec, 0.0, 1.0)
        prev = _solve_seg_v27(profile, states[idx - 1], states[idx - 1]["end"], expression, mouth_shape, is_speaking, phase_offset, impact, knock_offset_x, knock_offset_y)
        cur = blend_poses_v25(prev, cur, alpha, profile=profile)
    if enable_secondary:
        cur = apply_secondary_motion_v26(cur, profile, t, phase_offset=phase_offset)
    return cur
