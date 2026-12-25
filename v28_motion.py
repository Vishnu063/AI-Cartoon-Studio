"""AI Cartoon Studio V28 — Universal Natural Locomotion & Combat Realism Engine.

Eliminates crouched/robotic V27.2 motion while preserving 100% of V27.2's
acceleration-limited 120 Hz continuous trajectory and persistent foot-contact locking:
- Distinct upright biomechanics for idle, walk (inverted-pendulum), fast_walk,
  run (spring-mass with true aerial flight phase), and sprint.
- Genuine 3D heel-to-toe foot pitch encoded in foot_dirs (heel strike -> flat -> toe-off).
- Coordinated hip roll, spine lean, chest counter-twist, head lead/stabilization,
  and natural relaxed arm swing arcs scaled from profile_bone_lengths().
- 4-phase combat choreography (anticipation -> strike -> follow-through -> recovery)
  with limb-torso clearance guards and synchronized attacker-defender reactions.
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

import numpy as np

from v22_characters import V, Z, clamp, solve_ik2, unit
from v23_episode import lerp, smooth
from v23_profiles import CharacterProfile, profile_bone_lengths
from v27_trajectory import (
    REF_SPEEDS,
    build_continuous_trajectory_v27,
)

V28_COMBAT_ACTIONS = {"punch", "kick", "flying_kick", "block", "dodge", "jump", "stagger"}


def _clamp_outside_torso(
    pt: np.ndarray,
    hip: np.ndarray,
    chest: np.ndarray,
    min_radius: float,
) -> np.ndarray:
    """Push a hand/elbow/foot joint cleanly outside the torso capsule so limbs never clip the hoodie."""
    seg = chest - hip
    seg_len2 = float(np.dot(seg, seg))
    if seg_len2 < 1e-8:
        t = 0.0
    else:
        t = clamp(float(np.dot(pt - hip, seg)) / seg_len2, 0.0, 1.0)
    closest = hip + seg * t
    diff = pt - closest
    dist = float(np.linalg.norm(diff))
    if dist < min_radius:
        nrm = diff / dist if dist > 1e-6 else np.array([1.0, 0.0, 0.0], dtype=float)
        return closest + nrm * min_radius
    return pt


def _foot_pitch_vector(fwd: np.ndarray, pitch_rad: float) -> np.ndarray:
    """Rotate horizontal forward unit vector by vertical pitch (+ = toes up heel-strike, - = toe-off)."""
    c = math.cos(pitch_rad)
    s = math.sin(pitch_rad)
    return unit(V(fwd[0] * c, fwd[1] * c, s))


def _gait_weights(spd_n: float) -> Tuple[float, float, float, float]:
    """Return smooth (w_idle, w_walk, w_run, w_sprint) blending weights from normalized speed."""
    # Speed bands (scale-normalized m/s): idle 0, walk ~1.35, run ~3.10, sprint ~4.60
    w_idle = 1.0 - smooth(clamp((spd_n - 0.04) / 0.28, 0.0, 1.0))
    w_walk = smooth(clamp((spd_n - 0.04) / 0.30, 0.0, 1.0)) * (1.0 - smooth(clamp((spd_n - 1.75) / 0.90, 0.0, 1.0)))
    w_run = smooth(clamp((spd_n - 1.65) / 0.85, 0.0, 1.0)) * (1.0 - smooth(clamp((spd_n - 3.35) / 0.95, 0.0, 1.0)))
    w_sprint = smooth(clamp((spd_n - 3.25) / 0.95, 0.0, 1.0))
    tot = max(1e-6, w_idle + w_walk + w_run + w_sprint)
    return (w_idle / tot, w_walk / tot, w_run / tot, w_sprint / tot)


def build_continuous_trajectory_v28(
    timeline: List[dict],
    duration: float,
    start_x: float = 0.0,
    start_y: float = 0.0,
    start_yaw: float = 0.0,
    scale: float = 1.0,
    max_accel: float = 4.6,
    sim_hz: float = 120.0,
) -> Dict[str, object]:
    """Build V28 continuous 120 Hz trajectory with natural human speeds and locked stance anchors."""
    traj = build_continuous_trajectory_v27(
        timeline,
        duration=duration,
        start_x=start_x,
        start_y=start_y,
        start_yaw=start_yaw,
        scale=scale,
        max_accel=max_accel,
        sim_hz=sim_hz,
    )
    # Tag V28 metadata and smooth yaw angular velocity for natural head-lead turning
    yaws = np.asarray(traj["yaws"], dtype=float)
    dt = float(traj["dt"])
    yaw_vel = np.gradient(yaws, dt) if len(yaws) > 2 else np.zeros_like(yaws)
    traj["yaw_vel"] = yaw_vel
    traj["scale"] = float(scale)
    traj["version"] = "v28"
    return traj


def sample_trajectory_pose_v28(
    traj: Dict[str, object],
    profile: CharacterProfile,
    t: float,
    expression: str = "determination",
    mouth_shape: str = "X",
    is_speaking: bool = False,
    phase_offset: float = 0.0,
) -> dict:
    """Sample upright, natural, bone-length-invariant pose with distinct walk/run/sprint & heel-to-toe roll."""
    sim_hz = float(traj["sim_hz"])
    idx = int(clamp(round(t * sim_hz), 0, len(traj["ts"]) - 1))
    s, w = profile.scale, profile.width
    bl = profile_bone_lengths(profile)
    ankle_z = bl["ankle_height"]
    leg_full = bl["thigh"] + bl["shin"]

    x = float(traj["xs"][idx]); y = float(traj["ys"][idx])
    vx = float(traj["vxs"][idx]); vy = float(traj["vys"][idx])
    spd = float(traj["spds"][idx])
    yaw = float(traj["yaws"][idx])
    yaw_vel = float(traj["yaw_vel"][idx]) if "yaw_vel" in traj else 0.0
    act = str(traj["actions"][idx])
    phase = float(traj["phases"][idx])
    stance_i = int(traj["stance_side"][idx]) if "stance_side" in traj else -1

    ak_r = V(*traj["ankle_r"][idx])
    ak_l = V(*traj["ankle_l"][idx])
    ak_r = V(ak_r[0], ak_r[1], max(ankle_z, ak_r[2]))
    ak_l = V(ak_l[0], ak_l[1], max(ankle_z, ak_l[2]))

    fwd = V(math.cos(yaw), math.sin(yaw), 0.0)
    side = V(-fwd[1], fwd[0], 0.0)
    root_xy = V(x, y, 0.0)

    spd_n = spd / max(s, 1e-4)
    fwd_v = (vx * fwd[0] + vy * fwd[1]) / max(s, 1e-4)
    lat_v = (vx * side[0] + vy * side[1]) / max(s, 1e-4)
    w_idle, w_walk, w_run, w_sprint = _gait_weights(spd_n)

    step_u = phase - math.floor(phase)  # 0..1 inside each step
    sin_u = math.sin(math.pi * step_u)

    # ---- Distinct flight phase during running & sprinting ----
    # When step_u is near mid-flight (0.35..0.65), raise the stance ankle smoothly to form a real aerial phase
    flight_amp = (0.048 * w_run + 0.115 * w_sprint) * s
    flight_env = max(0.0, math.sin(math.pi * clamp((step_u - 0.18) / 0.64, 0.0, 1.0))) ** 1.5
    flight_lift = flight_amp * flight_env
    if flight_lift > 1e-4 and stance_i in (0, 1):
        # Slightly raise stance ankle during true aerial flight (preserves locked ground contact everywhere else)
        if stance_i == 0:
            ak_r = V(ak_r[0], ak_r[1], ak_r[2] + flight_lift * 0.55)
        else:
            ak_l = V(ak_l[0], ak_l[1], ak_l[2] + flight_lift * 0.55)
    is_flight = bool(flight_lift > 0.015 * s)

    # Extra crisp heel kick-up for swing foot in run/sprint (distinct silhouette from walk!)
    kick_amp = (0.05 * w_run + 0.11 * w_sprint) * s
    if kick_amp > 1e-4 and stance_i in (0, 1):
        kick_env = math.sin(math.pi * clamp(step_u, 0.0, 1.0)) ** 1.4
        if stance_i == 0:
            ak_l = V(ak_l[0], ak_l[1], max(ankle_z, ak_l[2] + kick_amp * kick_env))
        else:
            ak_r = V(ak_r[0], ak_r[1], max(ankle_z, ak_r[2] + kick_amp * kick_env))

    # ---- Upright posture & opposite-phase vertical bounce (walk vs run!) ----
    # Human walking = inverted pendulum (HIGHEST at mid-stance sin_u=1, LOWEST at double-support sin_u=0).
    # Human running/sprinting = spring-mass (LOWEST at mid-stance absorption, HIGHEST during flight phase).
    idle_base = leg_full * 0.968  # upright relaxed stand (NO crouch!)
    walk_bob = (-0.014 + 0.032 * sin_u) * s
    run_bob = (-0.034 * (1.0 - flight_env) + 0.052 * flight_env) * s
    sprint_bob = (-0.040 * (1.0 - flight_env) + 0.068 * flight_env) * s
    bob = w_walk * walk_bob + w_run * run_bob + w_sprint * sprint_bob + w_idle * (0.004 * s * math.sin(t * 2.1 + phase_offset))

    # Keep hip upright! No permanent -0.044*s crouch deduction like V27.2
    hip_z = ankle_z + idle_base + bob + flight_lift * 0.45
    hip_sway = (0.018 * w_walk + 0.012 * w_run + 0.008 * w_sprint) * s * math.sin(math.pi * phase)
    idle_shift = w_idle * 0.012 * s * math.sin(t * 0.85 + phase_offset)
    hip = root_xy + side * (hip_sway + idle_shift) + Z * hip_z

    # Soft IK reach clamp (keeps knees natural instead of snapping straight OR crouching)
    max_reach = leg_full * 0.985
    for sg, ak in ((-1.0, ak_r), (1.0, ak_l)):
        hp_i = hip + side * (sg * 0.132 * s * w)
        dv = hp_i - ak
        horiz = math.hypot(dv[0], dv[1])
        if math.hypot(horiz, dv[2]) > max_reach:
            dz_allow = math.sqrt(max(0.04, max_reach * max_reach - min(horiz, max_reach * 0.97) ** 2))
            if hip[2] > ak[2] + dz_allow:
                hip = V(hip[0], hip[1], ak[2] + dz_allow)

    # ---- Distinct forward lean, counter-twist & head-lead turning ----
    fwd_sign = 1.0 if fwd_v >= -0.05 else -1.0
    fwd_lean = fwd_sign * (0.035 * w_walk + 0.14 * w_run + 0.22 * w_sprint) + w_idle * 0.012
    fwd_lean = clamp(fwd_lean, -0.08, 0.26)
    lat_lean = clamp(lat_v * 0.045 - yaw_vel * 0.025, -0.10, 0.10)

    twist_amp = 0.075 * w_walk + 0.15 * w_run + 0.20 * w_sprint
    twist = twist_amp * math.cos(math.pi * phase)
    chest_yaw = yaw - twist
    # Head leads into turns slightly and stays stabilized during locomotion
    head_lead = clamp(yaw_vel * 0.08, -0.22, 0.22)
    head_yaw = yaw + head_lead + 0.025 * math.sin(t * 0.9 + phase_offset)
    head_pitch = clamp(0.02 - fwd_lean * 0.45, -0.14, 0.08)

    f_c = V(math.cos(chest_yaw), math.sin(chest_yaw), 0.0)
    side_c = V(-f_c[1], f_c[0], 0.0)
    lean_vec = fwd * fwd_lean + side * lat_lean

    # Subtle breathing chest lift
    breath = 0.008 * s * math.sin(t * 2.1 + phase_offset)
    spine = hip + unit(Z + lean_vec * 0.40) * bl["pelvis_to_spine"]
    chest = spine + unit(Z + lean_vec * 0.78) * (bl["spine_to_chest"] + breath * 0.35)
    neck = chest + unit(Z + lean_vec * 0.35) * bl["chest_to_neck"]
    head = neck + Z * bl["neck_to_head"]

    # ---- Legs with natural forward knee bend & 3D heel-to-toe foot pitch ----
    legs = []
    foot_dirs = []
    for i, (sg, ak) in enumerate(((-1.0, ak_r), (1.0, ak_l))):
        hp_i = hip + side * (sg * 0.132 * s * w)
        kn_i, ak_i = solve_ik2(hp_i, ak, bl["thigh"], bl["shin"], fwd)
        legs.append((hp_i, kn_i, ak_i))

        if spd_n < 0.08 or stance_i == -1:
            pitch = 0.0
        elif i == stance_i:
            # Stance foot rolls from heel-strike (+16°) -> flat (0°) -> toe push-off (-20°)
            if step_u < 0.22:
                pitch = lerp(0.28, 0.0, step_u / 0.22) * (w_walk + 0.65 * w_run + 0.45 * w_sprint)
            elif step_u > 0.68:
                pitch = lerp(0.0, -0.35, (step_u - 0.68) / 0.32) * (w_walk + 1.1 * w_run + 1.2 * w_sprint)
            else:
                pitch = 0.0
        else:
            # Swing foot clears toe smoothly (-14° -> level -> +18° ready for heel strike)
            if step_u < 0.45:
                pitch = lerp(-0.24, 0.0, step_u / 0.45) * (w_walk + 0.9 * w_run + 1.0 * w_sprint)
            else:
                pitch = lerp(0.0, 0.30, (step_u - 0.45) / 0.55) * (w_walk + 0.7 * w_run + 0.5 * w_sprint)
        foot_dirs.append(_foot_pitch_vector(fwd, pitch * fwd_sign))

    # ---- Natural opposite arm swing with distinct elbow bend (walk vs run vs sprint) ----
    arm_fwd_amp = (0.14 * w_walk + 0.24 * w_run + 0.31 * w_sprint) * s
    arm_up_base = (0.37 * w_idle + 0.34 * w_walk + 0.23 * w_run + 0.19 * w_sprint) * s
    elbow_out = (0.10 * w_idle + 0.095 * w_walk + 0.115 * w_run + 0.125 * w_sprint) * s
    arms = []
    for i, sg in enumerate((-1.0, 1.0)):
        sh_i = chest + side_c * (sg * 0.245 * s * w) + Z * (0.095 * s)
        ph_sg = (1.0 if i == 0 else -1.0) * math.cos(math.pi * phase)
        fwd_off = (0.04 * w_idle + 0.07 * w_walk + 0.16 * w_run + 0.20 * w_sprint) * s + ph_sg * arm_fwd_amp
        up_boost = max(0.0, ph_sg) * (0.04 * w_walk + 0.10 * w_run + 0.14 * w_sprint) * s
        ha_tgt = sh_i + f_c * fwd_off + side_c * (sg * elbow_out) - Z * (arm_up_base - up_boost)
        # Keep hands cleanly outside torso capsule
        ha_tgt = _clamp_outside_torso(ha_tgt, hip, chest, 0.29 * s * w)
        pole = unit(-f_c * (0.48 + 0.28 * (w_run + w_sprint)) + side_c * (sg * 0.72) - Z * 0.26)
        el_i, ha_i = solve_ik2(sh_i, ha_tgt, bl["upper_arm"], bl["forearm"], pole)
        el_i = _clamp_outside_torso(el_i, hip, chest, 0.27 * s * w)
        arms.append((sh_i, el_i, ha_i))

    blink = 1.0 if ((t + phase_offset + 1.4) % 3.6) < 0.13 else 0.0
    return {
        "root": root_xy, "hip": hip, "spine": spine, "chest": chest, "neck": neck, "head": head,
        "yaw": yaw, "chest_yaw": chest_yaw, "head_yaw": head_yaw, "head_pitch": head_pitch,
        "arms": arms, "legs": legs, "foot_dirs": foot_dirs,
        "blink": blink, "mouth_shape": mouth_shape if is_speaking else "X",
        "expression": expression, "action": act,
        "vx": vx, "vy": vy,
        "foot_planted_event": (spd_n > 0.15 and not is_flight and (step_u < 0.08 or step_u > 0.92)),
        "strike_active": False, "is_blocking": False,
        "gait_phase": phase,
        "is_flight_phase": is_flight,
    }


def apply_combat_pose_v28(
    base_pose: dict,
    profile: CharacterProfile,
    action: str,
    u: float,
    opponent_root: Optional[np.ndarray] = None,
) -> dict:
    """Apply 4-phase combat choreography (anticipation -> strike -> follow-through -> recovery)
    anchored strictly on base_pose['root'] with torso-clearance clamping and balanced stance feet."""
    u = clamp(u, 0.0, 1.0)
    s, w = profile.scale, profile.width
    bl = profile_bone_lengths(profile)
    out = dict(base_pose)
    yaw = float(base_pose["yaw"])
    if opponent_root is not None:
        dv = opponent_root - base_pose["root"]
        if math.hypot(float(dv[0]), float(dv[1])) > 0.25:
            yaw = math.atan2(float(dv[1]), float(dv[0]))

    fwd = V(math.cos(yaw), math.sin(yaw), 0.0)
    side = V(-fwd[1], fwd[0], 0.0)
    hip = base_pose["hip"].copy()
    spine = base_pose["spine"].copy()
    chest = base_pose["chest"].copy()
    neck = base_pose["neck"].copy()
    head = base_pose["head"].copy()
    arms = list(base_pose["arms"])
    legs = list(base_pose["legs"])
    foot_dirs = list(base_pose["foot_dirs"])
    strike_active = False
    is_blocking = False

    def _envelope(t_u: float) -> Tuple[float, float, float]:
        # returns (windup 0..1, extend 0..1, recoil 0..1)
        wind = smooth(clamp(t_u / 0.24, 0.0, 1.0)) * (1.0 - smooth(clamp((t_u - 0.24) / 0.14, 0.0, 1.0)))
        ext = smooth(clamp((t_u - 0.22) / 0.16, 0.0, 1.0)) * (1.0 - smooth(clamp((t_u - 0.56) / 0.44, 0.0, 1.0)))
        return wind, ext, 1.0 if 0.30 <= t_u <= 0.56 else 0.0

    wind, ext, active_f = _envelope(u)

    if action == "punch":
        twist = -0.34 * wind + 0.46 * ext
        chest_yaw = yaw + twist
        f_c = V(math.cos(chest_yaw), math.sin(chest_yaw), 0.0)
        side_c = V(-f_c[1], f_c[0], 0.0)
        hip = hip + fwd * (0.06 * ext - 0.03 * wind) * s - Z * (0.03 * (wind + ext) * s)
        spine = hip + unit(Z + fwd * (0.14 * ext - 0.05 * wind)) * bl["pelvis_to_spine"]
        chest = spine + unit(Z + fwd * (0.20 * ext - 0.06 * wind)) * bl["spine_to_chest"]
        neck = chest + unit(Z + fwd * 0.06) * bl["chest_to_neck"]
        head = neck + Z * bl["neck_to_head"]
        # Right hand punches forward; left hand guards chin
        sh_r = chest - side_c * (0.245 * s * w) + Z * (0.095 * s)
        ha_r = sh_r + f_c * ((-0.16 * wind + 0.62 * ext + 0.14 * (1 - ext)) * s) - side_c * (0.05 * s) + Z * (0.02 * ext * s - 0.10 * (1 - ext) * s)
        ha_r = _clamp_outside_torso(ha_r, hip, chest, 0.29 * s * w)
        el_r, ha_r = solve_ik2(sh_r, ha_r, bl["upper_arm"], bl["forearm"], unit(-side_c * 0.7 - Z * 0.5))
        arms[0] = (sh_r, el_r, ha_r)
        sh_l = chest + side_c * (0.245 * s * w) + Z * (0.095 * s)
        ha_l = sh_l + f_c * (0.26 * s) - side_c * (0.06 * s) + Z * (0.04 * s)
        el_l, ha_l = solve_ik2(sh_l, _clamp_outside_torso(ha_l, hip, chest, 0.29 * s * w), bl["upper_arm"], bl["forearm"], unit(side_c * 0.6 - Z * 0.6))
        arms[1] = (sh_l, el_l, ha_l)
        out["chest_yaw"] = chest_yaw
        strike_active = bool(active_f)

    elif action in ("kick", "flying_kick"):
        # Supporting left foot stays firmly grounded; right leg chambers then extends cleanly
        ak_l = legs[1][2]
        chamber = smooth(clamp(u / 0.28, 0.0, 1.0)) * (1.0 - smooth(clamp((u - 0.30) / 0.22, 0.0, 1.0)))
        lean_back = -0.22 * ext - 0.08 * chamber
        spine = hip + unit(Z + fwd * lean_back * 0.5) * bl["pelvis_to_spine"]
        chest = spine + unit(Z + fwd * lean_back) * bl["spine_to_chest"]
        neck = chest + unit(Z + fwd * 0.04) * bl["chest_to_neck"]
        head = neck + Z * bl["neck_to_head"]
        hp_r = hip - side * (0.132 * s * w)
        ak_r_tgt = hp_r + fwd * ((0.16 * chamber + 0.76 * ext + 0.06 * (1 - ext - chamber)) * s) + Z * ((-0.42 + 0.36 * chamber + 0.44 * ext) * s)
        if action == "flying_kick":
            hip = hip + Z * (0.28 * math.sin(math.pi * u) * s)
            ak_r_tgt = ak_r_tgt + Z * (0.28 * math.sin(math.pi * u) * s)
        kn_r, ak_r = solve_ik2(hp_r, ak_r_tgt, bl["thigh"], bl["shin"], fwd)
        legs[0] = (hp_r, kn_r, ak_r)
        hp_l = hip + side * (0.132 * s * w)
        kn_l, ak_l = solve_ik2(hp_l, ak_l, bl["thigh"], bl["shin"], fwd)
        legs[1] = (hp_l, kn_l, ak_l)
        foot_dirs[0] = _foot_pitch_vector(fwd, -0.35 * ext)
        strike_active = bool(active_f)

    elif action == "block":
        # High tight double-forearm guard braced against impact
        brace = smooth(clamp(u / 0.16, 0.0, 1.0)) * (1.0 - smooth(clamp((u - 0.78) / 0.22, 0.0, 1.0)))
        hip = hip - fwd * (0.04 * brace * s) - Z * (0.03 * brace * s)
        spine = hip + unit(Z - fwd * (0.05 * brace)) * bl["pelvis_to_spine"]
        chest = spine + unit(Z + fwd * (0.08 * brace)) * bl["spine_to_chest"]
        neck = chest + unit(Z) * bl["chest_to_neck"]
        head = neck + Z * bl["neck_to_head"]
        for i, sg in enumerate((-1.0, 1.0)):
            sh = chest + side * (sg * 0.245 * s * w) + Z * (0.095 * s)
            ha = sh + fwd * (0.28 * s) - side * (sg * 0.12 * s) + Z * (0.14 * brace * s)
            el, ha = solve_ik2(sh, _clamp_outside_torso(ha, hip, chest, 0.28 * s * w), bl["upper_arm"], bl["forearm"], unit(side * (sg * 0.65) - Z * 0.65))
            arms[i] = (sh, el, ha)
        is_blocking = bool(brace > 0.35)

    elif action == "dodge":
        ev = math.sin(math.pi * u)
        hip = hip - fwd * (0.18 * ev * s) + side * (0.12 * ev * s) - Z * (0.08 * ev * s)
        spine = hip + unit(Z - fwd * (0.22 * ev) + side * (0.14 * ev)) * bl["pelvis_to_spine"]
        chest = spine + unit(Z - fwd * (0.28 * ev) + side * (0.16 * ev)) * bl["spine_to_chest"]
        neck = chest + unit(Z - fwd * (0.08 * ev)) * bl["chest_to_neck"]
        head = neck + Z * bl["neck_to_head"]
        for i, sg in enumerate((-1.0, 1.0)):
            hp_i = hip + side * (sg * 0.132 * s * w)
            kn_i, ak_i = solve_ik2(hp_i, legs[i][2], bl["thigh"], bl["shin"], fwd)
            legs[i] = (hp_i, kn_i, ak_i)

    elif action == "jump":
        # Anticipation crouch -> takeoff -> parabolic arc -> soft landing absorption
        if u < 0.22:
            crouch = smooth(u / 0.22)
            hip = hip - Z * (0.16 * crouch * s)
        elif u < 0.80:
            air_u = (u - 0.22) / 0.58
            arc = 4.0 * air_u * (1.0 - air_u)
            hip = hip + Z * (0.48 * arc * s)
            for i, sg in enumerate((-1.0, 1.0)):
                hp_i = hip + side * (sg * 0.132 * s * w)
                ak_t = legs[i][2] + Z * (0.36 * arc * s) - fwd * (0.06 * arc * s)
                kn_i, ak_i = solve_ik2(hp_i, ak_t, bl["thigh"], bl["shin"], fwd)
                legs[i] = (hp_i, kn_i, ak_i)
                foot_dirs[i] = _foot_pitch_vector(fwd, -0.35 * arc)
        else:
            absorb = math.sin(math.pi * clamp((u - 0.80) / 0.20, 0.0, 1.0))
            hip = hip - Z * (0.14 * absorb * s)
        spine = hip + unit(Z + fwd * 0.06) * bl["pelvis_to_spine"]
        chest = spine + unit(Z + fwd * 0.08) * bl["spine_to_chest"]
        neck = chest + Z * bl["chest_to_neck"]
        head = neck + Z * bl["neck_to_head"]

    elif action == "stagger":
        rec = math.sin(math.pi * clamp(u, 0.0, 1.0)) ** 0.8
        hip = hip - fwd * (0.16 * rec * s)
        spine = hip + unit(Z - fwd * (0.24 * rec)) * bl["pelvis_to_spine"]
        chest = spine + unit(Z - fwd * (0.32 * rec)) * bl["spine_to_chest"]
        neck = chest + unit(Z - fwd * (0.10 * rec)) * bl["chest_to_neck"]
        head = neck + Z * bl["neck_to_head"]

    out.update({
        "hip": hip, "spine": spine, "chest": chest, "neck": neck, "head": head,
        "yaw": yaw, "arms": arms, "legs": legs, "foot_dirs": foot_dirs,
        "action": action, "strike_active": strike_active, "is_blocking": is_blocking,
    })
    return out
