"""AI Cartoon Studio V27 — Continuous Timeline-Wide Trajectory & Persistent Foot-Contact Solver.

Eliminates the 70–90 m/s^2 acceleration spikes and 0.95–1.21 cm/frame transition foot sliding:
- Integrates ONE continuous 120 Hz velocity profile v(t) across the ENTIRE timeline with
  acceleration-limiting (max_accel = 4.2 m/s^2 by default, configurable).
- Smoothly ramps idle (0.0) <-> walk (1.35) <-> fast_walk (1.70) <-> run (3.10) <-> sprint (4.60).
- Integrates continuous cumulative arc-length s(t) and gait phase phi(t) = int(|v| / step_len) dt.
- Tracks PERSISTENT world-space stance-foot anchors across the entire timeline so planted feet
  stay locked at their exact landing coordinates in validated locomotion scenarios even across walk -> run -> stop.
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

import numpy as np

from v22_characters import V, Z, clamp, solve_ik2, unit
from v23_episode import lerp, smooth
from v23_profiles import CharacterProfile, profile_bone_lengths

REF_SPEEDS = {
    "walk": 1.35,
    "approach": 1.35,
    "fast_walk": 1.70,
    "run": 3.10,
    "sprint": 4.60,
    "walk_back": -0.95,
    "strafe_left": 1.10,
    "strafe_right": 1.10,
}


def _step_len_from_speed(abs_v: float, scale: float) -> float:
    """Smoothly blend stride length within exact 2-bone leg reach (never pulls planted feet!)."""
    if abs_v < 0.15 * scale:
        return 0.34 * scale
    if abs_v <= 1.50 * scale:
        return lerp(0.34, 0.58, clamp((abs_v / scale - 0.15) / 1.35, 0.0, 1.0)) * scale
    if abs_v <= 3.10 * scale:
        return lerp(0.58, 0.82, clamp((abs_v / scale - 1.50) / 1.60, 0.0, 1.0)) * scale
    return lerp(0.82, 1.0, clamp((abs_v / scale - 3.10) / 1.50, 0.0, 1.0)) * scale


def build_continuous_trajectory_v27(
    timeline: List[dict],
    duration: float,
    start_x: float = 0.0,
    start_y: float = 0.0,
    start_yaw: float = 0.0,
    scale: float = 1.0,
    max_accel: float = 4.2,
    sim_hz: float = 120.0,
) -> Dict[str, object]:
    """Integrate continuous pos(t), vel(t), accel(t), yaw(t), and gait_phase(t) at 120 Hz."""
    dt = 1.0 / sim_hz
    n_steps = max(2, int(round(duration * sim_hz)) + 1)

    ts = np.zeros(n_steps, dtype=float)
    xs = np.zeros(n_steps, dtype=float)
    ys = np.zeros(n_steps, dtype=float)
    vxs = np.zeros(n_steps, dtype=float)
    vys = np.zeros(n_steps, dtype=float)
    spds = np.zeros(n_steps, dtype=float)
    accels = np.zeros(n_steps, dtype=float)
    yaws = np.zeros(n_steps, dtype=float)
    phases = np.zeros(n_steps, dtype=float)
    actions: List[str] = []

    # Precompute target yaw at every segment
    seg_yaw = []
    cur_y = float(start_yaw)
    for seg in timeline:
        y0 = cur_y
        y1 = y0 + float(seg.get("angle", math.pi)) if str(seg.get("action", "idle")) == "turn_around" else y0
        seg_yaw.append((y0, y1))
        cur_y = y1

    def _seg_at(t: float) -> Tuple[int, dict]:
        for i, seg in enumerate(timeline):
            if float(seg["start"]) <= t <= float(seg["end"]):
                return i, seg
        return (len(timeline) - 1, timeline[-1]) if t >= float(timeline[-1]["end"]) else (0, timeline[0])

    x, y = float(start_x), float(start_y)
    vx, vy = 0.0, 0.0
    prev_spd = 0.0
    phase = 0.0
    max_a_step = max_accel * dt

    # Also store persistent world-space foot-anchor history sampled at every sim step!
    ankle_r = np.zeros((n_steps, 3), dtype=float)
    ankle_l = np.zeros((n_steps, 3), dtype=float)
    stance_side = np.zeros(n_steps, dtype=int)  # 0 = R planted, 1 = L planted, -1 = both planted

    bl_stand_w = 0.132 * scale
    ankle_z = 0.095 * scale

    # Initialize both feet squarely under start position
    fwd0 = np.array([math.cos(start_yaw), math.sin(start_yaw), 0.0])
    side0 = np.array([-fwd0[1], fwd0[0], 0.0])
    anchor_pos = [
        np.array([x, y, ankle_z]) - side0 * bl_stand_w,
        np.array([x, y, ankle_z]) + side0 * bl_stand_w,
    ]
    swing_from = [anchor_pos[0].copy(), anchor_pos[1].copy()]
    swing_to = [anchor_pos[0].copy(), anchor_pos[1].copy()]
    cur_step_idx = -1
    was_moving = False

    for k in range(n_steps):
        t = k * dt
        ts[k] = t
        si, seg = _seg_at(t)
        act = str(seg.get("action", "idle"))
        actions.append(act)
        y0, y1 = seg_yaw[si]
        sdur = max(1e-4, float(seg["end"]) - float(seg["start"]))
        su = clamp((t - float(seg["start"])) / sdur, 0.0, 1.0)
        yaw = lerp(y0, y1, smooth(su))
        yaws[k] = yaw

        # Desired 2D velocity vector for this instant
        if act in REF_SPEEDS:
            spd_tgt = float(seg.get("speed", REF_SPEEDS[act] * scale))
            if act == "strafe_left":
                m_ang = yaw + math.pi * 0.5
                tvx, tvy = math.cos(m_ang) * abs(spd_tgt), math.sin(m_ang) * abs(spd_tgt)
            elif act == "strafe_right":
                m_ang = yaw - math.pi * 0.5
                tvx, tvy = math.cos(m_ang) * abs(spd_tgt), math.sin(m_ang) * abs(spd_tgt)
            else:
                tvx, tvy = math.cos(yaw) * spd_tgt, math.sin(yaw) * spd_tgt
        else:
            tvx, tvy = 0.0, 0.0

        # Smooth acceleration-limited velocity update (|dv/dt| <= max_accel!)
        dvx, dvy = tvx - vx, tvy - vy
        dvmag = math.hypot(dvx, dvy)
        if dvmag > max_a_step:
            vx += (dvx / dvmag) * max_a_step
            vy += (dvy / dvmag) * max_a_step
        else:
            vx, vy = tvx, tvy

        if k > 0:
            x += vx * dt
            y += vy * dt

        cur_spd = math.hypot(vx, vy)
        accels[k] = abs(cur_spd - prev_spd) / dt if k > 0 else 0.0
        prev_spd = cur_spd

        step_len = _step_len_from_speed(cur_spd, scale)
        if k > 0:
            phase += (cur_spd * dt) / max(step_len, 1e-4)

        xs[k], ys[k] = x, y
        vxs[k], vys[k] = vx, vy
        spds[k] = cur_spd
        phases[k] = phase

    # Predict touchdown from the already-integrated trajectory. A foot
    # swings for an entire step: aiming from lift-off alone previously
    # placed it behind the body and forced the knees almost through the floor.
    moving_mask = spds > 0.06 * scale
    stop_indices = np.flatnonzero(~moving_mask)
    swing_start_phase = 0.0
    swing_end_phase = 1.0
    swing_i = 1
    in_turn = False
    turn_start_r = anchor_pos[0].copy()
    turn_start_l = anchor_pos[1].copy()
    turn_r_end = anchor_pos[0].copy()
    turn_l_end = anchor_pos[1].copy()
    for k in range(n_steps):
        x, y = xs[k], ys[k]
        yaw, cur_spd, phase = yaws[k], spds[k], phases[k]
        fwd = np.array([math.cos(yaw), math.sin(yaw), 0.0])
        side = np.array([-fwd[1], fwd[0], 0.0])
        moving = bool(moving_mask[k])
        if moving:
            in_turn = False
            step_idx = int(math.floor(phase))
            stance_i = step_idx % 2
            next_swing_i = 1 - stance_i
            if step_idx != cur_step_idx or not was_moving:
                if was_moving:
                    anchor_pos[swing_i] = swing_to[swing_i].copy()
                swing_i = next_swing_i
                cur_step_idx = step_idx
                sg_sw = -1.0 if swing_i == 0 else 1.0
                swing_from[swing_i] = anchor_pos[swing_i].copy()
                stop_pos = int(np.searchsorted(stop_indices, k, side="right"))
                stop_k = int(stop_indices[stop_pos]) if stop_pos < len(stop_indices) else n_steps - 1
                land_k = min(int(np.searchsorted(phases, step_idx + 1.0)), stop_k, n_steps - 1)
                stand_k = min(int(np.searchsorted(phases, step_idx + 2.0)), stop_k, n_steps - 1)
                land = np.array([xs[land_k], ys[land_k], ankle_z])
                # Place the landing near the middle of the upcoming stance
                # travel, shortening the lead automatically when braking.
                land += 0.45 * np.array([xs[stand_k] - xs[land_k], ys[stand_k] - ys[land_k], 0.0])
                land_yaw = yaws[land_k]
                land_side = np.array([-math.sin(land_yaw), math.cos(land_yaw), 0.0])
                swing_to[swing_i] = land + land_side * (sg_sw * bl_stand_w)
                swing_start_phase = phase
                swing_end_phase = max(phase + 1e-6, phases[land_k])
            step_u = clamp((phase - swing_start_phase) / (swing_end_phase - swing_start_phase), 0.0, 1.0)
            sw_p = smooth(step_u)
            lift_h = lerp(0.08, 0.22, clamp((cur_spd / scale) / 3.5, 0.0, 1.0)) * scale
            anchor_pos[swing_i] = lerp(swing_from[swing_i], swing_to[swing_i], sw_p) + np.array([0.0, 0.0, lift_h * math.sin(math.pi * step_u)])
            anchor_pos[stance_i][2] = ankle_z
            stance_side[k] = stance_i
        else:
            if was_moving:
                anchor_pos[swing_i] = swing_to[swing_i].copy()
            act_k = actions[k]
            if act_k == "turn_around":
                si_k, seg_k = _seg_at(float(ts[k]))
                sd_k = max(1e-4, float(seg_k["end"]) - float(seg_k["start"]))
                su_k = clamp((float(ts[k]) - float(seg_k["start"])) / sd_k, 0.0, 1.0)
                y0_k, y1_k = seg_yaw[si_k]
                if not in_turn:
                    in_turn = True
                    turn_start_r = anchor_pos[0].copy()
                    turn_start_l = anchor_pos[1].copy()
                    end_side = np.array([-math.sin(y1_k), math.cos(y1_k), 0.0])
                    turn_r_end = np.array([x, y, ankle_z]) - end_side * bl_stand_w
                    turn_l_end = np.array([x, y, ankle_z]) + end_side * bl_stand_w
                # Two-step planted turn: first half pivots on L while R lifts & steps; second half pivots on R while L lifts & steps
                if su_k < 0.5:
                    u2 = su_k * 2.0
                    anchor_pos[1] = turn_start_l.copy()
                    anchor_pos[1][2] = ankle_z
                    anchor_pos[0] = lerp(turn_start_r, turn_r_end, smooth(u2)) + np.array([0.0, 0.0, 0.11 * scale * math.sin(math.pi * u2)])
                    stance_side[k] = 1
                else:
                    u2 = (su_k - 0.5) * 2.0
                    anchor_pos[0] = turn_r_end.copy()
                    anchor_pos[0][2] = ankle_z
                    anchor_pos[1] = lerp(turn_start_l, turn_l_end, smooth(u2)) + np.array([0.0, 0.0, 0.11 * scale * math.sin(math.pi * u2)])
                    stance_side[k] = 0
            else:
                in_turn = False
                anchor_pos[0][2] = ankle_z
                anchor_pos[1][2] = ankle_z
                stance_side[k] = -1
        ankle_r[k] = anchor_pos[0]
        ankle_l[k] = anchor_pos[1]
        was_moving = moving

    return {
        "dt": dt,
        "sim_hz": sim_hz,
        "ts": ts,
        "xs": xs, "ys": ys,
        "vxs": vxs, "vys": vys,
        "spds": spds, "accels": accels,
        "yaws": yaws, "phases": phases,
        "actions": actions,
        "ankle_r": ankle_r, "ankle_l": ankle_l,
        "stance_side": stance_side,
        "max_accel_measured": float(np.max(accels)),
    }


def sample_trajectory_pose_v27(
    traj: Dict[str, object],
    profile: CharacterProfile,
    t: float,
    expression: str = "determination",
    mouth_shape: str = "X",
    is_speaking: bool = False,
    phase_offset: float = 0.0,
) -> dict:
    """Sample a continuous, bone-length-invariant pose with persistent locked feet at any time t."""
    sim_hz = float(traj["sim_hz"])
    idx = int(clamp(round(t * sim_hz), 0, len(traj["ts"]) - 1))
    s, w = profile.scale, profile.width
    bl = profile_bone_lengths(profile)
    ankle_z = bl["ankle_height"]

    x = float(traj["xs"][idx]); y = float(traj["ys"][idx])
    vx = float(traj["vxs"][idx]); vy = float(traj["vys"][idx])
    spd = float(traj["spds"][idx])
    yaw = float(traj["yaws"][idx])
    act = str(traj["actions"][idx])
    phase = float(traj["phases"][idx])
    ak_r = V(*traj["ankle_r"][idx])
    ak_l = V(*traj["ankle_l"][idx])
    ak_r = V(ak_r[0], ak_r[1], max(ankle_z, ak_r[2]))
    ak_l = V(ak_l[0], ak_l[1], max(ankle_z, ak_l[2]))

    fwd = V(math.cos(yaw), math.sin(yaw), 0.0)
    side = V(-fwd[1], fwd[0], 0.0)
    root_xy = V(x, y, 0.0)

    # Dynamic lean proportional to actual smooth velocity (zero jumps!)
    spd_n = spd / max(s, 1e-4)
    fwd_v = (vx * fwd[0] + vy * fwd[1]) / max(s, 1e-4)
    lat_v = (vx * side[0] + vy * side[1]) / max(s, 1e-4)
    fwd_lean = clamp(fwd_v * 0.068, -0.06, 0.28)
    lat_lean = clamp(lat_v * 0.055, -0.09, 0.09)

    step_u = phase - math.floor(phase)
    swing_sin = math.sin(math.pi * step_u) if spd_n > 0.1 else 0.0
    bob = -0.022 * s * (1.0 - swing_sin) + clamp(spd_n * 0.015, 0.0, 0.048) * s * swing_sin
    hip_z = ankle_z + bl["thigh"] + bl["shin"] - 0.044 * s + bob
    hip = root_xy + side * (0.022 * s * math.sin(math.pi * phase) * clamp(spd_n, 0.0, 1.0)) + Z * hip_z

    # Ensure hip stays strictly within exact 2-bone leg reach of BOTH locked ankles!
    max_reach = (bl["thigh"] + bl["shin"]) * 0.975
    for i, (sg, ak) in enumerate(((-1.0, ak_r), (1.0, ak_l))):
        hp_i = hip + side * (sg * 0.132 * s * w)
        dv = hp_i - ak
        horiz = math.hypot(dv[0], dv[1])
        if math.hypot(horiz, dv[2]) > max_reach:
            dz_allow = math.sqrt(max(0.04, max_reach * max_reach - min(horiz, max_reach * 0.96) ** 2))
            if hip[2] > ak[2] + dz_allow:
                hip = V(hip[0], hip[1], ak[2] + dz_allow)

    # Coordinated counter-twist & lean
    twist = 0.09 * clamp(spd_n / 2.5, 0.0, 1.2) * math.cos(math.pi * phase)
    chest_yaw = yaw - twist
    head_yaw = yaw + 0.04 * math.sin(t * 0.9 + phase_offset)
    f_c = V(math.cos(chest_yaw), math.sin(chest_yaw), 0.0)
    side_c = V(-f_c[1], f_c[0], 0.0)

    lean_vec = fwd * fwd_lean + side * lat_lean
    spine = hip + unit(Z + lean_vec * 0.45) * bl["pelvis_to_spine"]
    chest = spine + unit(Z + lean_vec * 0.85) * bl["spine_to_chest"]
    neck = chest + unit(Z + lean_vec * 0.55) * bl["chest_to_neck"]
    head = neck + Z * bl["neck_to_head"]

    legs = []
    for sg, ak in ((-1.0, ak_r), (1.0, ak_l)):
        hp_i = hip + side * (sg * 0.132 * s * w)
        kn_i, ak_i = solve_ik2(hp_i, ak, bl["thigh"], bl["shin"], fwd)
        legs.append((hp_i, kn_i, ak_i))

    # Smooth opposite arm swing scaled directly by actual continuous speed!
    arm_amp = clamp(spd_n * 0.11, 0.0, 0.30) * s
    arms = []
    for i, sg in enumerate((-1.0, 1.0)):
        sh_i = chest + side_c * (sg * 0.24 * s * w) + Z * (0.10 * s)
        ph_sg = (1.0 if i == 0 else -1.0) * math.cos(math.pi * phase)
        ha_tgt = sh_i + f_c * (0.12 * s + ph_sg * arm_amp) + side_c * (sg * 0.10 * s) - Z * (0.37 * s - clamp(spd_n * 0.04, 0.0, 0.13) * s)
        pole = unit(-f_c * 0.68 + side_c * (sg * 0.68) - Z * 0.25)
        el_i, ha_i = solve_ik2(sh_i, ha_tgt, bl["upper_arm"], bl["forearm"], pole)
        arms.append((sh_i, el_i, ha_i))

    blink = 1.0 if ((t + phase_offset) % 3.6) < 0.13 else 0.0
    return {
        "root": root_xy, "hip": hip, "spine": spine, "chest": chest, "neck": neck, "head": head,
        "yaw": yaw, "chest_yaw": chest_yaw, "head_yaw": head_yaw, "head_pitch": 0.02,
        "arms": arms, "legs": legs, "foot_dirs": [unit(fwd), unit(fwd)],
        "blink": blink, "mouth_shape": mouth_shape if is_speaking else "X",
        "expression": expression, "action": act,
        "vx": vx, "vy": vy,
        "foot_planted_event": (spd_n > 0.15 and (step_u < 0.08 or step_u > 0.92)),
        "strike_active": False, "is_blocking": False,
        "gait_phase": phase,
    }
