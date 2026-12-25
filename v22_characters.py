"""Reusable, articulated 3D cartoon characters for AI Cartoon Studio V22.

Provides connected, zero-gap stylized humanoid rigs rendered via CPU-compatible VTK.
Characters share a unified hierarchical skeleton:
  pelvis -> spine -> chest -> neck -> head
  chest  -> shoulder -> elbow -> wrist -> hand (left & right)
  pelvis -> hip -> knee -> ankle -> toe/foot (left & right)
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Tuple

import numpy as np

V = lambda *a: np.array(a, dtype=float)
Z = V(0.0, 0.0, 1.0)


def unit(v: np.ndarray) -> np.ndarray:
    n = float(np.linalg.norm(v))
    return v / n if n > 1e-9 else V(0.0, 0.0, 1.0)


def clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return lo if x < lo else hi if x > hi else x


def solve_ik2(origin: np.ndarray, target: np.ndarray, l1: float, l2: float, bend_hint: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Exact two-bone IK solver returning (mid_joint, clamped_end_effector)."""
    delta = target - origin
    raw_len = float(np.linalg.norm(delta))
    n = unit(delta)
    min_d = abs(l1 - l2) + 1e-3
    max_d = (l1 + l2) - 1e-3
    d = clamp(raw_len, min_d, max_d)
    end = origin + n * d
    proj = (l1 * l1 + d * d - l2 * l2) / (2.0 * d)
    perp = bend_hint - n * float(np.dot(bend_hint, n))
    if np.linalg.norm(perp) < 1e-6:
        perp = np.cross(n, V(0.0, 1.0, 0.0))
        if np.linalg.norm(perp) < 1e-6:
            perp = np.cross(n, V(1.0, 0.0, 0.0))
    perp = unit(perp)
    h = math.sqrt(max(0.0, l1 * l1 - proj * proj))
    mid = origin + n * proj + perp * h
    return mid, end


@dataclass(frozen=True)
class CharacterSpec:
    id: str
    display_name: str
    scale: float
    width: float
    hoodie_color: Tuple[float, float, float]
    hoodie_dark: Tuple[float, float, float]
    trim_color: Tuple[float, float, float]
    trousers_color: Tuple[float, float, float]
    shoe_color: Tuple[float, float, float]
    shoe_sole_color: Tuple[float, float, float]
    shoe_accent_color: Tuple[float, float, float]
    head_color: Tuple[float, float, float]
    hand_color: Tuple[float, float, float]
    eye_color: Tuple[float, float, float]
    brow_color: Tuple[float, float, float]
    string_color: Tuple[float, float, float]
    accent_color: Tuple[float, float, float]
    head_gloss: float = 0.55
    has_drawstrings: bool = True
    has_collar_guard: bool = False
    voice_role: str = "Young"
    # Consistent bone lengths (scaled by self.scale)
    thigh_len: float = 0.44
    shin_len: float = 0.43
    upper_arm_len: float = 0.30
    forearm_len: float = 0.28
    pelvis_to_spine: float = 0.19
    spine_to_chest: float = 0.23
    chest_to_neck: float = 0.18
    neck_to_head: float = 0.30
    ankle_height: float = 0.095


CHARACTER_DEFS: Dict[str, CharacterSpec] = {
    "max": CharacterSpec(
        id="max",
        display_name="Max",
        scale=1.0,
        width=1.0,
        hoodie_color=(0.91, 0.68, 0.12),       # Signature mustard-yellow hoodie
        hoodie_dark=(0.70, 0.49, 0.07),
        trim_color=(0.82, 0.59, 0.10),
        trousers_color=(0.10, 0.15, 0.27),     # Navy trousers
        shoe_color=(0.94, 0.95, 0.98),         # Crisp white sneakers
        shoe_sole_color=(0.74, 0.77, 0.83),
        shoe_accent_color=(0.89, 0.66, 0.12),
        head_color=(0.04, 0.045, 0.065),       # Glossy spherical black head
        hand_color=(0.045, 0.05, 0.07),        # Rounded black hands
        eye_color=(0.97, 0.98, 1.0),
        brow_color=(0.96, 0.97, 1.0),
        string_color=(0.96, 0.97, 1.0),
        accent_color=(0.24, 0.90, 1.0),
        head_gloss=0.62,
        has_drawstrings=True,
        has_collar_guard=False,
        voice_role="Young",
    ),
    "villain": CharacterSpec(
        id="villain",
        display_name="Villain",
        scale=1.05,
        width=1.06,
        hoodie_color=(0.22, 0.14, 0.34),       # Deep plum-obsidian tactical jacket
        hoodie_dark=(0.13, 0.08, 0.22),
        trim_color=(0.10, 0.09, 0.15),
        trousers_color=(0.08, 0.09, 0.14),     # Charcoal-navy combat pants
        shoe_color=(0.16, 0.17, 0.23),         # Dark combat boots
        shoe_sole_color=(0.82, 0.15, 0.26),    # Crimson sole edge
        shoe_accent_color=(0.96, 0.22, 0.32),
        head_color=(0.04, 0.042, 0.062),
        hand_color=(0.055, 0.055, 0.078),
        eye_color=(0.98, 0.94, 0.95),
        brow_color=(0.96, 0.26, 0.34),
        string_color=(0.90, 0.20, 0.30),
        accent_color=(0.98, 0.22, 0.32),
        head_gloss=0.58,
        has_drawstrings=True,
        has_collar_guard=True,
        voice_role="Deep",
    ),
    "luna": CharacterSpec(
        id="luna",
        display_name="Luna",
        scale=0.95,
        width=0.96,
        hoodie_color=(0.94, 0.28, 0.56),       # Electric coral-pink hoodie
        hoodie_dark=(0.66, 0.14, 0.38),
        trim_color=(0.24, 0.88, 0.86),         # Bright mint-cyan cuffs/hem trim
        trousers_color=(0.12, 0.13, 0.26),     # Deep plum-indigo trousers
        shoe_color=(0.92, 0.99, 0.97),         # Crisp mint-white sneakers
        shoe_sole_color=(0.95, 0.30, 0.58),    # Coral-pink sole edge
        shoe_accent_color=(0.22, 0.92, 0.88),
        head_color=(0.04, 0.042, 0.065),       # Glossy spherical black head
        hand_color=(0.045, 0.05, 0.072),
        eye_color=(0.98, 0.99, 1.0),
        brow_color=(0.97, 0.98, 1.0),
        string_color=(0.98, 0.98, 1.0),
        accent_color=(0.24, 0.95, 0.92),
        head_gloss=0.66,
        has_drawstrings=True,
        has_collar_guard=False,
        voice_role="Bright",
    ),
}

# Joint rotation limits (radians) enforced before solving poses
JOINT_LIMITS = {
    "spine_pitch": (-0.65, 0.78),
    "spine_yaw": (-0.85, 0.85),
    "head_pitch": (-0.62, 0.65),
    "head_yaw": (-1.15, 1.15),
    "hip_roll": (-0.32, 0.32),
}


def get_character_spec(name: str) -> CharacterSpec:
    key = (name or "max").strip().lower()
    if key in CHARACTER_DEFS:
        return CHARACTER_DEFS[key]
    if "lun" in key or "danc" in key or "pink" in key:
        return CHARACTER_DEFS["luna"]
    if "vil" in key or "knox" in key or "rival" in key or "shadow" in key:
        return CHARACTER_DEFS["villain"]
    return CHARACTER_DEFS["max"]


# Rhubarb-compatible mouth shape parameters: (half_width, half_height, teeth_vis, roundness)
MOUTH_SHAPES: Dict[str, Tuple[float, float, float, float]] = {
    "X": (0.068, 0.010, 0.0, 0.15),  # Closed / rest
    "A": (0.065, 0.014, 0.0, 0.20),  # Pressed lips (P, B, M)
    "B": (0.092, 0.026, 0.85, 0.22), # Slight open + teeth (K, S, T, EE)
    "C": (0.095, 0.044, 0.65, 0.35), # Open vowel (EH, AE)
    "D": (0.102, 0.068, 0.72, 0.45), # Wide open (AA, AH, shout)
    "E": (0.072, 0.056, 0.35, 0.85), # Rounded (AO, ER)
    "F": (0.054, 0.050, 0.20, 0.95), # Tight O (UW, OW, W)
    "G": (0.088, 0.024, 0.95, 0.18), # Upper teeth on lower lip (F, V)
    "H": (0.085, 0.040, 0.60, 0.30), # Tongue / L
}

# Expression presets: (brow_slant, brow_lift, eye_open_mult, mouth_smile_offset)
EXPRESSIONS: Dict[str, Tuple[float, float, float, float]] = {
    "neutral":       (0.00, 0.00, 1.00, 0.00),
    "determined":    (0.65, -0.02, 0.94, -0.01),
    "anger":         (0.95, -0.04, 0.90, -0.02),
    "fear":          (-0.75, 0.06, 1.24, -0.01),
    "surprise":      (0.00, 0.09, 1.30, 0.00),
    "happiness":     (-0.15, 0.03, 0.95, 0.02),
    "pain":          (0.85, -0.03, 0.42, -0.02),
}


def bone_lengths(spec: CharacterSpec) -> Dict[str, float]:
    s = spec.scale
    return {
        "thigh": spec.thigh_len * s,
        "shin": spec.shin_len * s,
        "upper_arm": spec.upper_arm_len * s,
        "forearm": spec.forearm_len * s,
        "pelvis_to_spine": spec.pelvis_to_spine * s,
        "spine_to_chest": spec.spine_to_chest * s,
        "chest_to_neck": spec.chest_to_neck * s,
        "neck_to_head": spec.neck_to_head * s,
        "ankle_height": spec.ankle_height * s,
    }


def collision_volumes(pose: dict, spec: CharacterSpec) -> Dict[str, Tuple[np.ndarray, float]]:
    """Compute world-space sphere collision volumes strictly from the evaluated pose."""
    s = spec.scale
    head = pose["head"]
    chest = pose["chest"]
    spine = pose["spine"]
    vols = {
        "head": (head, 0.34 * s),
        "torso": ((chest + spine) * 0.5, 0.30 * s * spec.width),
        "left_hand": (pose["arms"][1][2], 0.12 * s),
        "right_hand": (pose["arms"][0][2], 0.12 * s),
        "left_forearm": ((pose["arms"][1][1] + pose["arms"][1][2]) * 0.5, 0.13 * s),
        "right_forearm": ((pose["arms"][0][1] + pose["arms"][0][2]) * 0.5, 0.13 * s),
        "left_foot": (pose["legs"][1][2] + pose["foot_dirs"][1] * (0.09 * s), 0.145 * s),
        "right_foot": (pose["legs"][0][2] + pose["foot_dirs"][0] * (0.09 * s), 0.145 * s),
    }
    return vols


class VtkCharacterRig:
    """Reusable VTK mesh assembly for a single stylized 3D character.

    All meshes are allocated once and repositioned every frame with zero memory churn.
    Joint overlap spheres ensure smooth silhouette continuity across extreme bends.
    """

    def __init__(self, renderer, mappers: dict, spec: CharacterSpec):
        self.spec = spec
        self.renderer = renderer
        self.mappers = mappers
        self.actors: List = []

        def make(color, kind="sphere", ambient=0.30, diffuse=0.72, specular=0.14, spec_pow=22, lit=True, opacity=1.0):
            import vtk

            ac = vtk.vtkActor()
            ac.SetMapper(mappers[kind])
            pr = ac.GetProperty()
            pr.SetColor(*color)
            pr.SetAmbient(ambient)
            pr.SetDiffuse(diffuse)
            pr.SetSpecular(specular)
            pr.SetSpecularPower(spec_pow)
            pr.SetInterpolationToPhong()
            if not lit:
                pr.LightingOff()
            if opacity < 1.0:
                pr.SetOpacity(opacity)
            renderer.AddActor(ac)
            self.actors.append(ac)
            return ac

        # Torso & layered hoodie/jacket geometry (connected pelvis -> spine -> chest -> hood -> collar -> neck -> head)
        self.pelvis_mesh = make(spec.trousers_color, "sphere", specular=0.10)
        self.hem_mesh = make(spec.trim_color, "sphere", specular=0.10)
        self.spine_mesh = make(spec.hoodie_color, "sphere", specular=0.14)
        self.chest_mesh = make(spec.hoodie_color, "sphere", specular=0.16)
        self.pocket_mesh = make(spec.hoodie_dark, "box", specular=0.08)
        self.zipper_mesh = make(spec.hoodie_dark if spec.id == "max" else spec.accent_color, "box", lit=(spec.id == "max"))
        self.hood_mesh = make(spec.hoodie_dark, "sphere", specular=0.12)
        self.collar_mesh = make(spec.trim_color, "sphere", specular=0.14)
        self.shoulder_pads = [make(spec.hoodie_color if spec.id == "max" else spec.trim_color, "sphere", specular=0.18) for _ in range(2)]
        self.collar_guard = make(spec.accent_color, "box", lit=False) if spec.has_collar_guard else None

        # Hoodie drawstrings (multi-segment with secondary physics sway)
        self.strings = [
            [make(spec.string_color, "capsule_seg", lit=False) for _ in range(2)]
            for _ in range(2)
        ] if spec.has_drawstrings else []
        self.string_tips = [make(spec.string_color, "sphere", specular=0.25) for _ in range(2)] if spec.has_drawstrings else []

        # Neck & Glossy Spherical Head
        self.neck_mesh = make(spec.head_color, "sphere", specular=0.32, spec_pow=30)
        self.head_mesh = make(spec.head_color, "sphere", ambient=0.20, diffuse=0.66, specular=spec.head_gloss, spec_pow=46)
        # Head rim accent disabled (key/rim lights already shade the glossy black sphere cleanly)
        self.head_rim = None

        # Expressive eyes, pupils, specular eye glints, eyebrows, eyelids
        self.eyes = [make(spec.eye_color, "sphere", lit=False) for _ in range(2)]
        self.pupils = [make((0.02, 0.025, 0.04), "sphere", lit=False) for _ in range(2)]
        self.glints = [make((1.0, 1.0, 1.0), "sphere", lit=False) for _ in range(2)]
        self.brows = [make(spec.brow_color, "capsule_seg", lit=False) for _ in range(2)]

        # Expressive multi-shape mouth (lips/outline + dark interior + upper teeth bar)
        self.mouth_outline = make((0.96, 0.96, 0.99), "sphere", lit=False)
        self.mouth_inner = make((0.15, 0.03, 0.05), "sphere", lit=False)
        self.mouth_teeth = make((0.97, 0.97, 0.99), "box", lit=False)

        # Arms: upper sleeve, elbow blend, forearm sleeve, wrist cuff, rounded hand, thumb
        self.arms = [
            (
                make(spec.hoodie_color, "sphere", specular=0.14),   # upper arm
                make(spec.hoodie_color, "sphere", specular=0.12),   # elbow cap (zero gap)
                make(spec.hoodie_color, "sphere", specular=0.14),   # forearm
                make(spec.trim_color, "sphere", specular=0.16),     # wrist cuff
                make(spec.hand_color, "sphere", specular=0.40, spec_pow=32),  # rounded hand
                make(spec.hand_color, "sphere", specular=0.36, spec_pow=28),  # thumb bump
            )
            for _ in range(2)
        ]

        # Legs: hip cap, thigh, knee blend, shin, ankle cuff, shoe upper, toe cap, sole, accent stripe
        self.legs = [
            (
                make(spec.trousers_color, "sphere", specular=0.10), # hip overlap
                make(spec.trousers_color, "sphere", specular=0.11), # thigh
                make(spec.trousers_color, "sphere", specular=0.10), # knee cap (zero gap)
                make(spec.trousers_color, "sphere", specular=0.11), # shin
                make(spec.trousers_color, "sphere", specular=0.10), # ankle cuff
                make(spec.shoe_color, "sphere", specular=0.22),     # sneaker body
                make(spec.shoe_color, "sphere", specular=0.28),     # rounded toe box
                make(spec.shoe_sole_color, "box", specular=0.06),   # flat rubber sole
                make(spec.shoe_accent_color, "box", lit=(spec.id == "max")),  # stripe
            )
            for _ in range(2)
        ]

        # Soft grounded contact shadow (layered inner dark core + soft outer penumbra)
        self.shadow_core = make((0.03, 0.04, 0.08), "sphere", lit=False, opacity=0.46)
        self.shadow_soft = make((0.05, 0.06, 0.11), "sphere", lit=False, opacity=0.22)

    @staticmethod
    def _set_obj(ac, pos, scale, yaw_deg=0.0, pitch_deg=0.0, roll_deg=0.0):
        ac.SetPosition(float(pos[0]), float(pos[1]), float(pos[2]))
        ac.SetScale(float(scale[0]), float(scale[1]), float(scale[2]))
        ac.SetOrientation(float(roll_deg), float(pitch_deg), float(yaw_deg))

    @staticmethod
    def _aim_seg(ac, p1, p2, rx, ry=None):
        delta = p2 - p1
        d = float(np.linalg.norm(delta))
        n = unit(delta)
        axis = np.cross(Z, n)
        ang = math.degrees(math.acos(clamp(float(np.dot(Z, n)), -1.0, 1.0)))
        ac.SetOrientation(0.0, 0.0, 0.0)
        if np.linalg.norm(axis) > 1e-7:
            ac.RotateWXYZ(ang, float(axis[0]), float(axis[1]), float(axis[2]))
        elif n[2] < 0.0:
            ac.RotateX(180.0)
        mid = (p1 + p2) * 0.5
        ac.SetPosition(float(mid[0]), float(mid[1]), float(mid[2]))
        ac.SetScale(float(rx), float(ry if ry is not None else rx), max(0.008, d * 0.5 + rx * 0.48))

    def apply_pose(self, pose: dict, t: float, gaze_target: np.ndarray | None = None):
        s = self.spec.scale
        w = self.spec.width
        yaw = float(pose["yaw"])
        yaw_chest = float(pose.get("chest_yaw", yaw))
        yaw_head = float(pose.get("head_yaw", yaw_chest))
        head_pitch = float(pose.get("head_pitch", 0.0))

        f_pelvis = V(math.cos(yaw), math.sin(yaw), 0.0)
        f_chest = V(math.cos(yaw_chest), math.sin(yaw_chest), 0.0)
        side_chest = V(-f_chest[1], f_chest[0], 0.0)
        f_head = V(
            math.cos(yaw_head) * math.cos(head_pitch),
            math.sin(yaw_head) * math.cos(head_pitch),
            math.sin(head_pitch),
        )
        side_head = unit(V(-math.sin(yaw_head), math.cos(yaw_head), 0.0))
        up_head = unit(np.cross(f_head, side_head))

        root = pose["root"]
        hip = pose["hip"]
        spine = pose["spine"]
        chest = pose["chest"]
        neck = pose["neck"]
        head = pose["head"]

        deg_p = math.degrees(yaw)
        deg_c = math.degrees(yaw_chest)
        deg_h = math.degrees(yaw_head)
        pitch_c = math.degrees(math.atan2(float(np.dot(chest - hip, f_chest)), max(1e-4, float(chest[2] - hip[2]))))

        # Grounded contact shadow (always at floor z=0.008, shrinks and softens when airborne)
        air_h = max(0.0, float(root[2]))
        sh_scale = clamp(1.0 - air_h * 0.36, 0.36, 1.0)
        self._set_obj(self.shadow_core, V(hip[0], hip[1], 0.008), (0.34 * s * w * sh_scale, 0.22 * s * sh_scale, 0.004), deg_p)
        self._set_obj(self.shadow_soft, V(hip[0], hip[1], 0.005), (0.50 * s * w * sh_scale, 0.32 * s * sh_scale, 0.003), deg_p)
        self.shadow_core.GetProperty().SetOpacity(0.46 * sh_scale)
        self.shadow_soft.GetProperty().SetOpacity(0.22 * sh_scale)

        # Connected torso stack (zero visible gaps!)
        self._set_obj(self.pelvis_mesh, hip + Z * (0.02 * s), (0.205 * s, 0.235 * s * w, 0.145 * s), deg_p)
        self._set_obj(self.hem_mesh, hip + Z * (0.068 * s), (0.222 * s, 0.252 * s * w, 0.082 * s), deg_c, pitch_c * 0.4)
        self._set_obj(self.spine_mesh, spine + Z * (0.02 * s), (0.235 * s, 0.268 * s * w, 0.225 * s), deg_c, pitch_c * 0.7)
        self._set_obj(self.chest_mesh, chest - Z * (0.01 * s), (0.245 * s, 0.295 * s * w, 0.235 * s), deg_c, pitch_c)
        self._set_obj(self.pocket_mesh, spine + f_chest * (0.195 * s) - Z * (0.02 * s), (0.055 * s, 0.155 * s * w, 0.085 * s), deg_c, pitch_c * 0.6)
        self._set_obj(self.zipper_mesh, (spine + chest) * 0.5 + f_chest * (0.238 * s), (0.018 * s, 0.016 * s, 0.20 * s), deg_c, pitch_c * 0.85)
        self._set_obj(self.hood_mesh, chest - f_chest * (0.165 * s) + Z * (0.125 * s), (0.215 * s, 0.245 * s * w, 0.145 * s), deg_c, pitch_c * 0.5)
        self._set_obj(self.collar_mesh, neck - Z * (0.055 * s), (0.195 * s, 0.215 * s * w, 0.095 * s), deg_c, pitch_c * 0.4)
        if self.collar_guard is not None:
            self._set_obj(self.collar_guard, neck + f_chest * (0.185 * s) - Z * (0.065 * s), (0.022 * s, 0.115 * s * w, 0.024 * s), deg_c)

        # Hoodie drawstrings with secondary physics sway
        sway = pose.get("string_sway", (0.0, 0.0))
        if self.strings:
            for i, sg in enumerate((-1.0, 1.0)):
                p0 = chest + f_chest * (0.215 * s) + side_chest * (sg * 0.085 * s) + Z * (0.115 * s)
                sw_lat = sway[0] * 0.09 + 0.014 * math.sin(t * 5.2 + i * 1.4)
                sw_fwd = sway[1] * 0.08 + 0.010 * math.cos(t * 4.4 + i)
                p1 = p0 - Z * (0.125 * s) + side_chest * (sw_lat * s) + f_chest * ((0.022 + sw_fwd) * s)
                p2 = p1 - Z * (0.125 * s) + side_chest * (sw_lat * 1.45 * s) + f_chest * (sw_fwd * 1.35 * s)
                self._aim_seg(self.strings[i][0], p0, p1, 0.012 * s)
                self._aim_seg(self.strings[i][1], p1, p2, 0.011 * s)
                self._set_obj(self.string_tips[i], p2, (0.018 * s, 0.018 * s, 0.026 * s))

        # Connected neck & glossy spherical black head
        self._aim_seg(self.neck_mesh, chest + Z * (0.08 * s), head - Z * (0.22 * s), 0.118 * s)
        head_r = 0.365 * s
        self._set_obj(self.head_mesh, head, (head_r, head_r * 0.98, head_r * 1.02), deg_h, -math.degrees(head_pitch) * 0.5)

        # Facial animation: expression + blink + eye tracking + distinct mouth shapes
        expr_name = pose.get("expression", "neutral")
        b_slant, b_lift, eye_mult, m_off = EXPRESSIONS.get(expr_name, EXPRESSIONS["neutral"])
        blink = float(pose.get("blink", 0.0))
        eye_open = max(0.08, eye_mult * (1.0 - 0.92 * blink))

        # Compute subtle eye gaze offset toward partner/target
        gaze_u = 0.0
        gaze_v = 0.0
        if gaze_target is not None:
            to_t = unit(gaze_target - head)
            gaze_u = clamp(float(np.dot(to_t, side_head)) * 0.026, -0.022, 0.022)
            gaze_v = clamp(float(np.dot(to_t, up_head)) * 0.022, -0.018, 0.018)

        for i, sg in enumerate((-1.0, 1.0)):
            eye_pos = head + f_head * (0.312 * s) + side_head * (sg * 0.128 * s) + up_head * (0.048 * s)
            self._set_obj(self.eyes[i], eye_pos, (0.052 * s, 0.095 * s, 0.126 * s * eye_open), deg_h, -math.degrees(head_pitch) * 0.5)
            pupil_pos = eye_pos + f_head * (0.044 * s) + side_head * (gaze_u * s) + up_head * (gaze_v * s)
            self._set_obj(self.pupils[i], pupil_pos, (0.024 * s, 0.044 * s, 0.060 * s * eye_open), deg_h)
            glint_pos = pupil_pos + f_head * (0.018 * s) + side_head * (sg * 0.012 * s) + up_head * (0.022 * s * eye_open)
            self._set_obj(self.glints[i], glint_pos, (0.010 * s, 0.016 * s, 0.018 * s * eye_open), deg_h)

            # Expressive eyebrow
            brow_center = eye_pos + up_head * ((0.155 + b_lift) * s) + f_head * (0.024 * s)
            inner = brow_center - side_head * (sg * 0.088 * s) - up_head * (b_slant * 0.042 * s)
            outer = brow_center + side_head * (sg * 0.088 * s) + up_head * (b_slant * 0.026 * s)
            self._aim_seg(self.brows[i], inner, outer, 0.017 * s)

        # Expressive multi-shape mouth
        shape_code = pose.get("mouth_shape", "X")
        mw, mh, teeth_v, roundness = MOUTH_SHAPES.get(shape_code, MOUTH_SHAPES["X"])
        mouth_pos = head + f_head * (0.332 * s) + up_head * ((-0.132 + m_off) * s)
        self._set_obj(self.mouth_outline, mouth_pos, (0.028 * s, mw * s * (1.0 - 0.16 * roundness), (mh + 0.008) * s), deg_h)
        if mh >= 0.018:
            self._set_obj(self.mouth_inner, mouth_pos + f_head * (0.018 * s), (0.018 * s, mw * 0.80 * s * (1.0 - 0.15 * roundness), mh * 0.86 * s), deg_h)
        else:
            self._set_obj(self.mouth_inner, mouth_pos - f_head * (0.04 * s), (0.001, 0.001, 0.001))
        if teeth_v > 0.1 and mh >= 0.020:
            self._set_obj(self.mouth_teeth, mouth_pos + f_head * (0.022 * s) + up_head * (mh * 0.42 * s), (0.012 * s, mw * 0.56 * s, max(0.009 * s, mh * 0.24 * s)), deg_h)
        else:
            self._set_obj(self.mouth_teeth, mouth_pos - f_head * (0.04 * s), (0.001, 0.001, 0.001))

        # Articulated Arms (connected shoulder -> upper -> elbow -> forearm -> wrist -> hand)
        for i, sg in enumerate((-1.0, 1.0)):
            sh, el, ha = pose["arms"][i]
            self._set_obj(self.shoulder_pads[i], sh, (0.118 * s, 0.112 * s, 0.105 * s), deg_c)
            up_ac, el_ac, lo_ac, cuff_ac, hand_ac, thumb_ac = self.arms[i]
            self._aim_seg(up_ac, sh, el, 0.094 * s)
            self._set_obj(el_ac, el, (0.090 * s, 0.090 * s, 0.090 * s))
            self._aim_seg(lo_ac, el, ha, 0.082 * s)
            fore_dir = unit(ha - el)
            wrist_pos = ha - fore_dir * (0.068 * s)
            self._set_obj(cuff_ac, wrist_pos, (0.084 * s, 0.084 * s, 0.068 * s), deg_c)
            self._set_obj(hand_ac, ha, (0.096 * s, 0.092 * s, 0.100 * s), deg_c)
            thumb_dir = unit(np.cross(fore_dir, side_chest * sg))
            self._set_obj(thumb_ac, ha + thumb_dir * (0.068 * s) + Z * (0.025 * s), (0.040 * s, 0.036 * s, 0.042 * s))

        # Articulated Legs (connected hip -> thigh -> knee -> shin -> ankle -> sneaker)
        for i, sg in enumerate((-1.0, 1.0)):
            hp, kn, ak = pose["legs"][i]
            fd = pose["foot_dirs"][i]
            foot_pitch = float(pose.get("foot_pitches", (0.0, 0.0))[i])
            fdeg = math.degrees(math.atan2(float(fd[1]), float(fd[0])))
            hip_ac, th_ac, kn_ac, sh_ac, ak_ac, shoe_ac, toe_ac, sole_ac, stripe_ac = self.legs[i]
            self._set_obj(hip_ac, hp, (0.118 * s, 0.118 * s, 0.118 * s))
            self._aim_seg(th_ac, hp, kn, 0.112 * s)
            self._set_obj(kn_ac, kn, (0.106 * s, 0.106 * s, 0.106 * s))
            self._aim_seg(sh_ac, kn, ak, 0.094 * s)
            self._set_obj(ak_ac, ak + Z * (0.02 * s), (0.088 * s, 0.088 * s, 0.068 * s))

            shoe_center = ak + fd * (0.072 * s) - Z * (0.022 * s)
            self._set_obj(shoe_ac, shoe_center, (0.145 * s, 0.096 * s, 0.068 * s), fdeg, math.degrees(foot_pitch))
            self._set_obj(toe_ac, shoe_center + fd * (0.092 * s) - Z * (0.012 * s), (0.086 * s, 0.088 * s, 0.052 * s), fdeg, math.degrees(foot_pitch))
            self._set_obj(sole_ac, shoe_center + fd * (0.022 * s) - Z * (0.056 * s), (0.148 * s, 0.086 * s, 0.020 * s), fdeg, math.degrees(foot_pitch))
            self._set_obj(stripe_ac, shoe_center + fd * (0.035 * s) - Z * (0.010 * s), (0.082 * s, 0.092 * s, 0.014 * s), fdeg, math.degrees(foot_pitch))
