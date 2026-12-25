"""AI Cartoon Studio V24 — Emotion-Driven Acting Engine & Reusable Animation Clip Library.

Improves on V23's procedural poses with:
- Physical acting modifiers per emotion (shoulders, spine slouch/lean, head pitch/tilt, breath cadence, gesture energy)
- Distinct reusable motion clips (walk, run, turn_around, idle_calm, idle_tense, sit, point, celebrate, exhausted, talk_explain, talk_urgent, listen_nod, etc.)
- Scene-specific unique combat choreography combos ('dojo_spar', 'clocktower_duel', 'street_clash')
- 3/4 character facing offsets during dialogue so expressive faces & Rhubarb lip shapes read cleanly!
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

from v22_characters import V, Z, clamp, solve_ik2, unit
from v23_episode import lerp, parabolic_jump_height, smooth
from v23_profiles import CharacterProfile, profile_bone_lengths

# (spine_pitch_offset, shoulder_lift, head_pitch_offset, head_tilt, breath_rate, gesture_scale)
EMOTION_ACTING: Dict[str, Tuple[float, float, float, float, float, float]] = {
    "neutral":       ( 0.00,  0.000,  0.00,  0.00, 2.4, 1.00),
    "happiness":     (-0.04,  0.012,  0.04,  0.05, 2.8, 1.28),
    "sadness":       ( 0.14, -0.025, -0.18,  0.08, 1.7, 0.62),
    "anger":         ( 0.12,  0.024, -0.06, -0.04, 3.6, 1.35),
    "fear":          (-0.06,  0.032, -0.05,  0.06, 4.4, 0.80),
    "surprise":      (-0.10,  0.028,  0.08, -0.03, 3.4, 1.18),
    "confusion":     ( 0.02,  0.008,  0.03,  0.16, 2.2, 0.92),
    "confidence":    (-0.07,  0.014,  0.05, -0.03, 2.0, 1.08),
    "determination": ( 0.07,  0.016, -0.02,  0.00, 2.7, 1.15),
    "exhaustion":    ( 0.22, -0.032, -0.22,  0.04, 4.8, 0.50),
    "pain":          ( 0.18,  0.018, -0.12,  0.10, 4.2, 0.55),
}

# Unique combat choreography sequences (attacker, defender) so scenes never repeat the same moves!
COMBAT_COMBOS: Dict[str, Tuple[List[dict], List[dict]]] = {
    "dojo_spar": (
        [
            {"action": "guard", "start": 0.0, "end": 1.3},
            {"action": "punch", "start": 1.3, "end": 2.6},
            {"action": "dodge_slip", "start": 2.6, "end": 3.8},
            {"action": "kick", "start": 3.8, "end": 5.3},
            {"action": "guard", "start": 5.3, "end": 6.6},
            {"action": "flying_kick", "start": 6.6, "end": 8.6},
            {"action": "idle_tense", "start": 8.6, "end": 15.0},
        ],
        [
            {"action": "guard", "start": 0.0, "end": 1.3},
            {"action": "block", "start": 1.3, "end": 2.6},
            {"action": "punch", "start": 2.6, "end": 3.8},
            {"action": "block", "start": 3.8, "end": 5.3},
            {"action": "guard", "start": 5.3, "end": 6.6},
            {"action": "stagger", "start": 6.6, "end": 8.6},
            {"action": "exhausted", "start": 8.6, "end": 15.0},
        ],
    ),
    "clocktower_duel": (
        [
            {"action": "idle_tense", "start": 0.0, "end": 1.2},
            {"action": "flying_kick", "start": 1.2, "end": 3.1},
            {"action": "punch", "start": 3.1, "end": 4.3},
            {"action": "dodge_slip", "start": 4.3, "end": 5.5},
            {"action": "point", "start": 5.5, "end": 7.0},
            {"action": "kick", "start": 7.0, "end": 8.8},
            {"action": "celebrate", "start": 8.8, "end": 15.0},
        ],
        [
            {"action": "guard", "start": 0.0, "end": 1.2},
            {"action": "block", "start": 1.2, "end": 3.1},
            {"action": "stagger", "start": 3.1, "end": 4.3},
            {"action": "kick", "start": 4.3, "end": 5.5},
            {"action": "guard", "start": 5.5, "end": 7.0},
            {"action": "stagger", "start": 7.0, "end": 8.8},
            {"action": "exhausted", "start": 8.8, "end": 15.0},
        ],
    ),
}


def solve_actor_pose_v24(
    profile: CharacterProfile,
    t: float,
    root_x: float,
    root_y: float,
    yaw: float,
    action: str,
    u: float,
    expression: str,
    mouth_shape: str,
    is_speaking: bool,
    phase_offset: float,
    impact: Optional[dict] = None,
    walk_range: Optional[Tuple[float, float]] = None,
) -> dict:
    """Solve full-body V24 pose with emotion-driven physical acting, 3/4 gaze turn, foot lock, and IK."""
    s = profile.scale
    w = profile.width
    bl = profile_bone_lengths(profile)
    ankle_z = bl["ankle_height"]

    # Emotion-driven physical modifiers
    e_sp, e_sh, e_hp, e_ht, e_br, e_gs = EMOTION_ACTING.get(expression, EMOTION_ACTING["neutral"])

    # Smooth natural 3/4 facing adjustment during dialogue so eyes & Rhubarb mouth read toward camera
    yaw_draw = yaw
    if action in ("idle", "idle_calm", "talk", "talk_explain", "talk_urgent", "listen", "listen_nod", "point", "celebrate", "exhausted", "sit"):
        # Slightly turn chest & head toward -Y camera
        if abs(yaw) < 0.5:
            yaw_draw = yaw - 0.30
        elif abs(abs(yaw) - math.pi) < 0.5:
            yaw_draw = yaw + 0.30

    f = V(math.cos(yaw_draw), math.sin(yaw_draw), 0.0)
    side = V(-f[1], f[0], 0.0)

    hip_z = bl["thigh"] + bl["shin"] - 0.045 * s + ankle_z
    hip_shift_f = 0.0
    hip_shift_s = 0.0
    spine_pitch = e_sp
    spine_yaw = 0.0
    head_yaw_rel = e_ht * 0.6
    head_pitch = e_hp
    air_z = 0.0
    foot_l = [0.0, 0.132 * s * w, 0.0, 0.0]
    foot_r = [0.0, -0.132 * s * w, 0.0, 0.0]
    hand_l = [0.09 * s, 0.26 * s * w, (-0.32 + e_sh) * s]
    hand_r = [0.09 * s, -0.26 * s * w, (-0.32 + e_sh) * s]
    world_feet: Dict[int, np.ndarray] = {}

    breath = math.sin(t * e_br + phase_offset)
    hip_z += breath * (0.020 if expression == "exhaustion" else 0.012) * s
    spine_pitch += breath * (0.055 if expression == "exhaustion" else 0.022)

    strike_active = False
    is_speed_action = False
    foot_planted_event = False

    if action in ("idle", "idle_calm"):
        hip_shift_s = 0.026 * s * math.sin(t * 1.1 + phase_offset)
        head_yaw_rel += 0.06 * math.sin(t * 0.8 + phase_offset)
    elif action == "idle_tense":
        hip_z -= 0.08 * s
        spine_pitch += 0.12
        foot_l[0] = 0.16 * s; foot_r[0] = -0.16 * s
        hand_l = [0.28 * s, 0.20 * s * w, 0.05 * s]
        hand_r = [0.28 * s, -0.20 * s * w, 0.05 * s]
    elif action == "turn_around":
        yaw_draw = yaw + smooth(u) * math.pi
        f = V(math.cos(yaw_draw), math.sin(yaw_draw), 0.0)
        side = V(-f[1], f[0], 0.0)
        spine_yaw = math.sin(u * math.pi) * 0.28
        hip_z -= 0.04 * s * math.sin(u * math.pi)
    elif action == "exhausted":
        hip_z -= 0.12 * s
        hand_l = [0.24 * s, 0.18 * s * w, -0.16 * s]
        hand_r = [0.24 * s, -0.18 * s * w, -0.16 * s]
    elif action == "sit":
        hip_z -= 0.34 * s
        foot_l[0] = 0.34 * s; foot_r[0] = 0.34 * s
        hand_l = [0.22 * s, 0.20 * s * w, -0.06 * s]
        hand_r = [0.22 * s, -0.20 * s * w, -0.06 * s]
    elif action == "point":
        g = smooth(u / 0.25)
        spine_yaw = -0.18 * g
        hand_r = [(0.58 * g + 0.12) * s, -0.14 * s * w, (0.14 * g + e_sh) * s]
        hand_l = [0.16 * s, 0.26 * s * w, -0.18 * s]
    elif action == "celebrate":
        b = abs(math.sin(t * 5.2 + phase_offset))
        air_z = b * 0.12 * s
        hand_l = [0.18 * s, 0.28 * s * w, (0.44 + 0.14 * b) * s]
        hand_r = [0.18 * s, -0.28 * s * w, (0.44 + 0.14 * b) * s]
    elif action in ("listen", "listen_nod"):
        hip_shift_s = 0.02 * s * math.sin(t * 0.9 + phase_offset)
        head_pitch += 0.10 * math.sin(t * 2.6 + phase_offset)
        hand_l = [0.16 * s, 0.24 * s * w, (-0.22 + e_sh) * s]
        hand_r = [0.16 * s, -0.24 * s * w, (-0.22 + e_sh) * s]
    elif action in ("talk", "talk_explain", "talk_urgent"):
        freq = 6.2 if action == "talk_urgent" else 4.2
        g = 0.5 + 0.5 * math.sin(t * freq + phase_offset)
        head_pitch += 0.07 * math.sin(t * 5.4 + phase_offset)
        head_yaw_rel += 0.08 * math.sin(t * 1.9 + phase_offset)
        amp = e_gs * (1.25 if action == "talk_urgent" else 1.0)
        hand_r = [(0.24 + 0.14 * g * amp) * s, -0.22 * s * w, (0.04 + 0.18 * g * amp + e_sh) * s]
        hand_l = [(0.20 + 0.10 * (1.0 - g) * amp) * s, 0.23 * s * w, (-0.02 + 0.13 * (1.0 - g) * amp + e_sh) * s]
    elif action in ("walk", "approach", "run"):
        is_run = action == "run"
        is_speed_action = is_run
        steps = 6 if is_run else 4
        x0, x1 = walk_range if walk_range else (root_x - 0.9, root_x + 0.9)
        prog = smooth(u)
        phase = prog * steps
        step_i = min(steps - 1, int(phase))
        q = phase - step_i
        if q < 0.10 and step_i > 0:
            foot_planted_event = True
        span = (x1 - x0) / steps
        root_x = lerp(x0, x1, prog)
        env = smooth(u / 0.12) * smooth((1.0 - u) / 0.12)
        for k in range(2):
            last = step_i - 1 if (step_i - 1) % 2 == k else step_i - 2
            prev_x = x0 if last < 0 else x0 + (steps if last >= steps - 2 else last + 1.5) * span
            if step_i % 2 == k:
                target_x = x0 + (steps if step_i >= steps - 2 else step_i + 1.5) * span
                fx = lerp(prev_x, target_x, smooth(q))
                lift = (0.20 if is_run else 0.125) * s * (math.sin(math.pi * q) ** 2)
                world_feet[k] = V(fx, root_y + (-1.0 if k == 0 else 1.0) * 0.132 * s * w, ankle_z + lift)
            else:
                world_feet[k] = V(prev_x, root_y + (-1.0 if k == 0 else 1.0) * 0.132 * s * w, ankle_z)
        sw = -math.cos(math.pi * phase) * env
        spine_pitch += (0.26 if is_run else 0.08) * env
        spine_yaw = (0.24 if is_run else 0.15) * sw
        hip_shift_s = 0.032 * s * math.sin(math.pi * phase) * env
        hand_r = [(0.14 + sw * 0.28) * s, -0.25 * s * w, (-0.22 + (0.08 if is_run else 0.0)) * s]
        hand_l = [(0.14 - sw * 0.28) * s, 0.25 * s * w, (-0.22 + (0.08 if is_run else 0.0)) * s]
    elif action == "jump_hero":
        if u < 0.20:
            c = math.sin((u / 0.20) * math.pi)
            hip_z -= 0.19 * s * c; spine_pitch += 0.24 * c
        elif u < 0.80:
            is_speed_action = True
            air_z = parabolic_jump_height(u, 0.20, 0.80, 0.78 * s)
            tuck = math.sin(((u - 0.20) / 0.60) * math.pi)
            foot_l[2] = 0.18 * s * tuck; foot_r[2] = 0.24 * s * tuck
            hand_l = [0.22 * s, 0.30 * s * w, 0.26 * s * tuck]
            hand_r = [0.22 * s, -0.30 * s * w, 0.26 * s * tuck]
        else:
            land = math.sin(((u - 0.80) / 0.20) * math.pi)
            hip_z -= 0.22 * s * land; spine_pitch += 0.26 * land
            foot_planted_event = True
    elif action in ("guard", "block"):
        g = smooth(u / 0.22) * (1.0 - smooth((u - 0.82) / 0.18)) if action == "block" else smooth(u / 0.26)
        hip_z -= 0.09 * s * g; spine_pitch += 0.14 * g; spine_yaw = -0.22 * g
        foot_l[0] = 0.18 * s * g; foot_r[0] = -0.18 * s * g
        hand_r = [0.38 * s * g + 0.08 * s, -0.12 * s * w, 0.18 * s * g]
        hand_l = [0.40 * s * g + 0.08 * s, 0.12 * s * w, 0.20 * s * g]
    elif action in ("dodge", "dodge_slip"):
        is_speed_action = True
        d = smooth(u / 0.22) * (1.0 - smooth((u - 0.66) / 0.34))
        hip_z -= 0.17 * s * d; hip_shift_f = -0.20 * s * d; spine_pitch -= 0.34 * d
        hand_r = [0.24 * s, -0.25 * s * w, 0.08 * s]
        hand_l = [0.28 * s, 0.25 * s * w, 0.12 * s]
    elif action in ("punch", "kick", "flying_kick"):
        prep = smooth(u / 0.24) * (1.0 - smooth((u - 0.24) / 0.12))
        ext = smooth((u - 0.30) / 0.16) * (1.0 - smooth((u - 0.58) / 0.26))
        strike_active = 0.34 <= u <= 0.62
        is_speed_action = strike_active
        if action == "punch":
            hip_z -= (0.05 * prep + 0.04 * ext) * s
            spine_pitch += -0.08 * prep + 0.26 * ext
            spine_yaw = 0.34 * prep - 0.58 * ext
            hand_r = [(0.78 * ext - 0.16 * prep + 0.12) * s, -0.12 * s * w, 0.10 * s]
            hand_l = [0.24 * s, 0.22 * s * w, 0.08 * s]
        elif action == "kick":
            hip_z -= 0.04 * s * (prep + ext); spine_pitch -= 0.24 * ext; spine_yaw = -0.36 * ext
            foot_r[0] = (0.26 * prep + 0.88 * ext) * s; foot_r[2] = (0.44 * prep + 0.86 * ext) * s
            hand_l = [0.22 * s, 0.28 * s * w, 0.10 * s]
        else:
            if u < 0.18:
                hip_z -= 0.16 * s * math.sin((u / 0.18) * math.pi)
            else:
                air_z = parabolic_jump_height(u, 0.18, 0.82, 0.74 * s)
                tuck = math.sin(clamp((u - 0.18) / 0.64) * math.pi)
                spine_pitch += -0.26 * ext + 0.16 * tuck
                foot_l[0] = -0.20 * s * tuck; foot_l[2] = 0.22 * s * tuck
                foot_r[0] = (0.24 * tuck + 0.90 * ext) * s; foot_r[2] = (0.24 * tuck + 0.40 * ext) * s
                hand_l = [-0.18 * s * tuck, 0.32 * s * w, 0.16 * s * tuck]
                hand_r = [0.20 * s * tuck, -0.30 * s * w, 0.10 * s * tuck]
    elif action == "look_up":
        lu = smooth(u / 0.45)
        head_pitch += 0.34 * lu; spine_pitch -= 0.10 * lu
    elif action == "stagger":
        st = math.sin(u * math.pi)
        hip_z -= 0.11 * s * st; spine_pitch -= 0.30 * st; hip_shift_f = -0.18 * s * st
        hand_l = [0.18 * s, 0.30 * s * w, 0.14 * s * st]
        hand_r = [0.18 * s, -0.30 * s * w, 0.14 * s * st]

    if impact and impact.get("impulse", 0.0) > 0.0:
        imp = float(impact["impulse"])
        spine_pitch -= imp * (0.14 if impact.get("blocked") else 0.34)
        hip_shift_f -= imp * (0.06 if impact.get("blocked") else 0.15) * s
        head_pitch -= imp * 0.22
        expression = "pain" if not impact.get("blocked") else "determination"

    root = V(root_x, root_y, air_z)
    hip = root + f * hip_shift_f + side * hip_shift_s + Z * hip_z
    chest_yaw = yaw_draw + spine_yaw
    f_c = V(math.cos(chest_yaw), math.sin(chest_yaw), 0.0)
    side_c = V(-f_c[1], f_c[0], 0.0)
    lean = unit(Z * math.cos(spine_pitch) + f_c * math.sin(spine_pitch))
    spine = hip + lean * bl["pelvis_to_spine"]
    chest = spine + lean * bl["spine_to_chest"]
    neck = chest + lean * bl["chest_to_neck"]
    head_yaw = chest_yaw + head_yaw_rel
    f_h = V(math.cos(head_yaw), math.sin(head_yaw), 0.0)
    head = neck + unit(Z * math.cos(head_pitch) + f_h * math.sin(head_pitch)) * bl["neck_to_head"]

    arms = []
    for sg, hvec in ((-1.0, hand_r), (1.0, hand_l)):
        sh = chest + side_c * (sg * 0.24 * s * w) + Z * ((0.10 + e_sh) * s)
        ht = chest + f_c * hvec[0] + side_c * hvec[1] + Z * hvec[2]
        pole = unit(-f_c * 0.65 + side_c * (sg * 0.72) - Z * 0.25)
        el, ha = solve_ik2(sh, ht, bl["upper_arm"], bl["forearm"], pole)
        arms.append((sh, el, ha))

    legs = []
    foot_dirs = []
    for k, (sg, fvec) in enumerate(((-1.0, foot_r), (1.0, foot_l))):
        hp = hip + side * (sg * 0.132 * s * w)
        if k in world_feet:
            at = world_feet[k]
        else:
            at = root + f * fvec[0] + side * fvec[1] + Z * (ankle_z + fvec[2])
        kn, ak = solve_ik2(hp, at, bl["thigh"], bl["shin"], f)
        if ak[2] < ankle_z:
            lift_z = ankle_z - ak[2]
            hip += Z * lift_z; spine += Z * lift_z; chest += Z * lift_z; neck += Z * lift_z; head += Z * lift_z
            hp += Z * lift_z; kn += Z * lift_z; ak += Z * lift_z
            arms = [(a + Z * lift_z, b + Z * lift_z, c + Z * lift_z) for a, b, c in arms]
        legs.append((hp, kn, ak))
        foot_dirs.append(f)

    bt = (t + phase_offset) % 3.6
    blink = math.sin((bt / 0.14) * math.pi) if bt < 0.14 else 0.0

    return {
        "root": root, "hip": hip, "spine": spine, "chest": chest, "neck": neck, "head": head,
        "yaw": yaw_draw, "chest_yaw": chest_yaw, "head_yaw": head_yaw, "head_pitch": head_pitch,
        "arms": arms, "legs": legs, "foot_dirs": foot_dirs, "foot_pitches": (0.0, 0.0),
        "expression": expression, "blink": blink,
        "mouth_shape": mouth_shape if is_speaking else "X",
        "action": action, "strike_active": strike_active,
        "is_blocking": action in ("block", "guard"),
        "is_speed_action": is_speed_action,
        "foot_planted_event": foot_planted_event,
    }
