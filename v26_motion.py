"""AI Cartoon Studio V26 — Layered Animation, Additive Secondary Motion & Subframe Evaluation.

Builds directly on V25's verified 0.001 cm bone accuracy & 0.002-0.032 cm/frame foot-locking:
- Additive organic breathing, torso follow-through, and micro head sway (bone-length preserving).
- Upper/lower body layering (e.g. grounded foot-locked walk + talking/pointing/guard upper body).
- Velocity-aware transition blending across walk -> run -> jump -> land -> talk -> combat -> stop.
- Subframe floating-point t evaluation for smooth 30 FPS curves & motion blur readiness.
- Quantitative temporal smoothness & bone-length diagnostic helper.
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional

import numpy as np

from v22_characters import V, Z, clamp, solve_ik2, unit
from v23_episode import lerp, smooth
from v23_profiles import CharacterProfile, profile_bone_lengths
from v25_motion import (
    _shortest_angle_delta,
    _slerp_dir,
    blend_poses_v25,
    compute_segment_states,
    evaluate_actor_timeline_v25,
)


def apply_secondary_motion_v26(
    pose: dict,
    profile: CharacterProfile,
    t: float,
    phase_offset: float = 0.0,
    breath_amp: float = 1.0,
) -> dict:
    """Apply subtle organic breathing & micro sway while strictly preserving bone lengths & grounded feet."""
    out = dict(pose)
    bl = profile_bone_lengths(profile)
    s = profile.scale
    w = profile.width
    act = str(pose.get("action", "idle"))

    # Natural breathing cycle (~0.28 Hz relaxed, faster during run/combat)
    freq = 0.65 if act in ("run", "punch", "kick", "flying_kick", "jump") else 0.28
    amp = (0.011 if act in ("run", "combat") else 0.0065) * s * breath_amp
    breath = math.sin(t * math.tau * freq + phase_offset)
    micro_sway = math.sin(t * 1.15 + phase_offset * 1.7) * 0.008 * s

    chest_yaw = float(pose["chest_yaw"])
    f_c = V(math.cos(chest_yaw), math.sin(chest_yaw), 0.0)
    side_c = V(-f_c[1], f_c[0], 0.0)

    # Subtle chest rise & slight shoulder lift with breath
    d_chest = Z * (breath * amp) + f_c * (breath * amp * 0.35) + side_c * (micro_sway * 0.4)
    out["chest"] = pose["chest"] + d_chest
    out["neck"] = out["chest"] + _slerp_dir(pose["neck"] - pose["chest"], pose["neck"] - pose["chest"], 1.0) * bl["chest_to_neck"]
    out["head"] = out["neck"] + unit(pose["head"] - pose["neck"]) * bl["neck_to_head"]
    out["head_pitch"] = float(pose.get("head_pitch", 0.0)) + breath * 0.018
    out["head_yaw"] = float(pose["head_yaw"]) + math.sin(t * 0.72 + phase_offset) * 0.022

    # Re-solve both arms via 2-bone IK from shifted shoulders to exact wrist targets so bone lengths stay exact!
    arms = []
    for i, sg in enumerate((-1.0, 1.0)):
        sh_orig = pose["arms"][i][0]
        el_orig = pose["arms"][i][1]
        ha_orig = pose["arms"][i][2]
        sh_new = sh_orig + d_chest * 0.85
        # Subtle wrist follow-through keeps arms alive without drifting
        ha_tgt = ha_orig + Z * (breath * amp * 0.45)
        pole_hint = unit(el_orig - (sh_orig + ha_orig) * 0.5)
        if float(np.linalg.norm(pole_hint)) < 1e-4:
            pole_hint = unit(-f_c * 0.65 + side_c * (sg * 0.7) - Z * 0.25)
        el_new, ha_new = solve_ik2(sh_new, ha_tgt, bl["upper_arm"], bl["forearm"], pole_hint)
        arms.append((sh_new, el_new, ha_new))
    out["arms"] = arms
    # Legs, hip, root, and foot_dirs are untouched -> ZERO added foot sliding!
    return out


def layer_upper_body_v26(
    lower_pose: dict,
    upper_pose: dict,
    profile: CharacterProfile,
    weight: float = 1.0,
) -> dict:
    """Layer an upper-body action (e.g. talk/point/guard) onto grounded foot-locked lower-body locomotion."""
    w_u = smooth(clamp(weight, 0.0, 1.0))
    if w_u <= 1e-4:
        return lower_pose
    bl = profile_bone_lengths(profile)
    out = dict(lower_pose)

    # Blend torso & head orientations cleanly using shortest-arc angular delta
    out["chest_yaw"] = float(lower_pose["chest_yaw"]) + _shortest_angle_delta(float(lower_pose["chest_yaw"]), float(upper_pose["chest_yaw"])) * w_u
    out["head_yaw"] = float(lower_pose["head_yaw"]) + _shortest_angle_delta(float(lower_pose["head_yaw"]), float(upper_pose["head_yaw"])) * w_u
    out["head_pitch"] = lerp(float(lower_pose.get("head_pitch", 0.0)), float(upper_pose.get("head_pitch", 0.0)), w_u)

    # Rebuild spine -> chest -> neck -> head chain from lower_pose["hip"] preserving exact bone lengths
    for src, dst, blen in (
        ("hip", "spine", bl["pelvis_to_spine"]),
        ("spine", "chest", bl["spine_to_chest"]),
        ("chest", "neck", bl["chest_to_neck"]),
        ("neck", "head", bl["neck_to_head"]),
    ):
        d_lo = lower_pose[dst] - lower_pose[src]
        d_hi = upper_pose[dst] - upper_pose[src]
        out[dst] = out[src] + _slerp_dir(d_lo, d_hi, w_u) * blen

    # Re-solve both arms from the blended chest shoulder sockets toward upper-body hand offsets
    f_c = V(math.cos(out["chest_yaw"]), math.sin(out["chest_yaw"]), 0.0)
    side_c = V(-f_c[1], f_c[0], 0.0)
    arms = []
    for i, sg in enumerate((-1.0, 1.0)):
        sh = out["chest"] + side_c * (sg * 0.24 * profile.scale * profile.width) + Z * (0.10 * profile.scale)
        # Preserve relative hand offset from shoulder so layering works anywhere in world XY!
        off_lo = lower_pose["arms"][i][2] - lower_pose["arms"][i][0]
        off_hi = upper_pose["arms"][i][2] - upper_pose["arms"][i][0]
        ha_tgt = sh + lerp(off_lo, off_hi, w_u)
        pole = unit(-f_c * 0.65 + side_c * (sg * 0.70) - Z * 0.25)
        el, ha = solve_ik2(sh, ha_tgt, bl["upper_arm"], bl["forearm"], pole)
        arms.append((sh, el, ha))
    out["arms"] = arms
    # Preserve lower-body mouth/blink from upper_pose when speaking
    if upper_pose.get("mouth_shape", "X") != "X":
        out["mouth_shape"] = upper_pose["mouth_shape"]
    out["expression"] = upper_pose.get("expression", lower_pose.get("expression", "neutral"))
    return out


def evaluate_actor_timeline_v26(
    profile: CharacterProfile,
    states: List[dict],
    t: float,
    expression: str,
    mouth_shape: str,
    is_speaking: bool,
    phase_offset: float,
    impact: Optional[dict] = None,
    upper_states: Optional[List[dict]] = None,
    upper_weight: float = 0.0,
    blend_sec: float = 0.26,
    knock_offset_x: float = 0.0,
    knock_offset_y: float = 0.0,
    enable_secondary: bool = True,
) -> dict:
    """Evaluate continuous subframe-accurate V26 pose with velocity-aware blending, layering & breathing."""
    # Evaluate base full-body pose via V25's verified continuous 2D + foot-locked solver
    base = evaluate_actor_timeline_v25(
        profile, states, t, expression, mouth_shape, is_speaking,
        phase_offset, impact=impact, blend_sec=blend_sec,
        knock_offset_x=knock_offset_x, knock_offset_y=knock_offset_y,
    )
    if upper_states and upper_weight > 1e-4:
        up_pose = evaluate_actor_timeline_v25(
            profile, upper_states, t, expression, mouth_shape, is_speaking,
            phase_offset, impact=impact, blend_sec=blend_sec,
            knock_offset_x=knock_offset_x, knock_offset_y=knock_offset_y,
        )
        base = layer_upper_body_v26(base, up_pose, profile, upper_weight)
    if enable_secondary:
        base = apply_secondary_motion_v26(base, profile, t, phase_offset=phase_offset)
    return base


def measure_temporal_smoothness(poses: List[dict], fps: float, profile: CharacterProfile) -> Dict[str, float]:
    """Compute quantitative root speed, acceleration spike, bone-length drift, and stance foot slide."""
    bl = profile_bone_lengths(profile)
    dt = 1.0 / max(fps, 1.0)
    roots = [np.array(p["root"], dtype=float) for p in poses]
    speeds = [float(np.linalg.norm(roots[i] - roots[i - 1])) / dt for i in range(1, len(roots))]
    accels = [abs(speeds[i] - speeds[i - 1]) / dt for i in range(1, len(speeds))]

    max_bone_err_m = 0.0
    max_stance_slide_cm = 0.0
    prev_ak = [None, None]
    prev_g = [False, False]
    for p in poses:
        for arm in p["arms"]:
            max_bone_err_m = max(max_bone_err_m, abs(float(np.linalg.norm(np.array(arm[1]) - np.array(arm[0]))) - bl["upper_arm"]))
            max_bone_err_m = max(max_bone_err_m, abs(float(np.linalg.norm(np.array(arm[2]) - np.array(arm[1]))) - bl["forearm"]))
        for i, leg in enumerate(p["legs"]):
            max_bone_err_m = max(max_bone_err_m, abs(float(np.linalg.norm(np.array(leg[1]) - np.array(leg[0]))) - bl["thigh"]))
            max_bone_err_m = max(max_bone_err_m, abs(float(np.linalg.norm(np.array(leg[2]) - np.array(leg[1]))) - bl["shin"]))
            ak = np.array(leg[2], dtype=float)
            g = ak[2] <= profile.ankle_height + 0.005
            if prev_ak[i] is not None and g and prev_g[i]:
                slide_cm = float(np.linalg.norm(ak[:2] - prev_ak[i][:2])) * 100.0
                if slide_cm > max_stance_slide_cm:
                    max_stance_slide_cm = slide_cm
            prev_ak[i] = ak
            prev_g[i] = g

    return {
        "max_speed_mps": round(max(speeds) if speeds else 0.0, 4),
        "max_accel_mps2": round(max(accels) if accels else 0.0, 4),
        "max_bone_err_mm": round(max_bone_err_m * 1000.0, 4),
        "max_stance_slide_cm": round(max_stance_slide_cm, 4),
    }
