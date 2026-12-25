"""Reusable V23 character profiles, costumes, age variants, expressions, and cel-outlined 3D rigs.

Builds on V22's exact connected hierarchical skeleton and adds:
- Serializable CharacterProfile registry (Max, Villain, Luna, Dad, Kid Max, Moretti, Officer)
- Costume/age presets (hoodie, suit, trenchcoat, uniform, kid/teen/adult proportions)
- 10 expressive emotion presets (happiness, sadness, anger, fear, surprise, confusion, confidence, determination, pain, neutral)
- Inverted-hull cartoon outlines & crisp cel-like Phong shading (CPU-only VTK)
- Accessories (tie/lapels, fedora hat, glasses, mustache, glowing cuffs, animated drawstrings)
"""
from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np

from v22_characters import MOUTH_SHAPES, V, Z, clamp, unit

# Expanded V23 expression presets: (brow_slant, brow_lift, eye_open_mult, mouth_smile_offset, eye_squint)
EXPRESSIONS_V23: Dict[str, Tuple[float, float, float, float, float]] = {
    "neutral":       (0.00,  0.00, 1.00,  0.00, 0.00),
    "happiness":     (-0.18, 0.04, 0.96,  0.025, 0.12),
    "sadness":       (-0.82, 0.04, 0.88, -0.025, 0.08),
    "anger":         (0.95, -0.04, 0.90, -0.022, 0.14),
    "fear":          (-0.78, 0.07, 1.28, -0.015, 0.00),
    "surprise":      (0.00,  0.10, 1.34,  0.005, 0.00),
    "confusion":     (0.45,  0.05, 1.04, -0.010, 0.05),
    "confidence":    (0.32,  0.02, 0.92,  0.018, 0.16),
    "determination": (0.70, -0.02, 0.94, -0.008, 0.10),
    "pain":          (0.88, -0.03, 0.42, -0.022, 0.35),
}


@dataclass(frozen=True)
class CharacterProfile:
    id: str
    display_name: str
    age_group: str = "teen"                  # kid | teen | adult
    costume: str = "hoodie"                  # hoodie | suit | trenchcoat | uniform
    scale: float = 1.0
    width: float = 1.0
    hoodie_color: Tuple[float, float, float] = (0.91, 0.68, 0.12)
    hoodie_dark: Tuple[float, float, float] = (0.70, 0.49, 0.07)
    trim_color: Tuple[float, float, float] = (0.82, 0.59, 0.10)
    trousers_color: Tuple[float, float, float] = (0.10, 0.15, 0.27)
    shoe_color: Tuple[float, float, float] = (0.94, 0.95, 0.98)
    shoe_sole_color: Tuple[float, float, float] = (0.74, 0.77, 0.83)
    shoe_accent_color: Tuple[float, float, float] = (0.89, 0.66, 0.12)
    head_color: Tuple[float, float, float] = (0.04, 0.045, 0.065)
    hand_color: Tuple[float, float, float] = (0.045, 0.05, 0.07)
    eye_color: Tuple[float, float, float] = (0.97, 0.98, 1.0)
    brow_color: Tuple[float, float, float] = (0.96, 0.97, 1.0)
    string_color: Tuple[float, float, float] = (0.96, 0.97, 1.0)
    accent_color: Tuple[float, float, float] = (0.24, 0.90, 1.0)
    voice_role: str = "Young"
    has_hat: bool = False
    has_tie: bool = False
    has_glasses: bool = False
    has_mustache: bool = False
    has_badge: bool = False
    has_scarf: bool = False
    reference_image: str = ""
    default_expression: str = "neutral"
    available_poses: Tuple[str, ...] = ("idle", "walk", "run", "jump", "talk", "guard", "punch", "kick", "flying_kick", "block", "dodge", "dance")
    # Consistent skeleton bone lengths (scaled by self.scale)
    thigh_len: float = 0.44
    shin_len: float = 0.43
    upper_arm_len: float = 0.30
    forearm_len: float = 0.28
    pelvis_to_spine: float = 0.19
    spine_to_chest: float = 0.23
    chest_to_neck: float = 0.18
    neck_to_head: float = 0.30
    ankle_height: float = 0.095

    def to_dict(self) -> dict:
        return asdict(self)


PROFILES: Dict[str, CharacterProfile] = {
    "max": CharacterProfile(
        id="max", display_name="Max", age_group="teen", costume="hoodie",
        scale=1.0, width=1.0,
        hoodie_color=(0.91, 0.68, 0.12), hoodie_dark=(0.68, 0.47, 0.06),
        trim_color=(0.82, 0.59, 0.10), trousers_color=(0.10, 0.15, 0.27),
        shoe_color=(0.94, 0.95, 0.98), shoe_sole_color=(0.74, 0.77, 0.83),
        shoe_accent_color=(0.89, 0.66, 0.12), accent_color=(0.24, 0.90, 1.0),
        voice_role="Young", default_expression="determination",
    ),
    "kid_max": CharacterProfile(
        id="kid_max", display_name="Young Max", age_group="kid", costume="hoodie",
        scale=0.68, width=1.06,
        hoodie_color=(0.94, 0.73, 0.16), hoodie_dark=(0.72, 0.52, 0.09),
        trim_color=(0.86, 0.64, 0.14), trousers_color=(0.12, 0.18, 0.31),
        shoe_color=(0.95, 0.96, 0.99), shoe_sole_color=(0.78, 0.80, 0.86),
        shoe_accent_color=(0.94, 0.72, 0.18), accent_color=(0.30, 0.92, 1.0),
        voice_role="Bright", default_expression="happiness",
    ),
    "villain": CharacterProfile(
        id="villain", display_name="Villain", age_group="adult", costume="hoodie",
        scale=1.06, width=1.07,
        hoodie_color=(0.22, 0.14, 0.34), hoodie_dark=(0.12, 0.08, 0.21),
        trim_color=(0.10, 0.09, 0.15), trousers_color=(0.08, 0.09, 0.14),
        shoe_color=(0.16, 0.17, 0.23), shoe_sole_color=(0.84, 0.16, 0.28),
        shoe_accent_color=(0.96, 0.22, 0.32), brow_color=(0.96, 0.28, 0.36),
        string_color=(0.92, 0.22, 0.32), accent_color=(0.98, 0.22, 0.32),
        voice_role="Deep", default_expression="anger",
    ),
    "luna": CharacterProfile(
        id="luna", display_name="Luna", age_group="teen", costume="hoodie",
        scale=0.95, width=0.96,
        hoodie_color=(0.94, 0.28, 0.56), hoodie_dark=(0.66, 0.14, 0.38),
        trim_color=(0.24, 0.88, 0.86), trousers_color=(0.12, 0.13, 0.26),
        shoe_color=(0.92, 0.99, 0.97), shoe_sole_color=(0.95, 0.30, 0.58),
        shoe_accent_color=(0.22, 0.92, 0.88), accent_color=(0.24, 0.95, 0.92),
        voice_role="Bright", default_expression="happiness",
    ),
    "dad": CharacterProfile(
        id="dad", display_name="Dad", age_group="adult", costume="suit",
        scale=1.10, width=1.10,
        hoodie_color=(0.13, 0.15, 0.22), hoodie_dark=(0.08, 0.09, 0.14),
        trim_color=(0.93, 0.94, 0.97), trousers_color=(0.10, 0.11, 0.17),
        shoe_color=(0.09, 0.08, 0.10), shoe_sole_color=(0.22, 0.18, 0.16),
        shoe_accent_color=(0.82, 0.18, 0.22), string_color=(0.82, 0.18, 0.22),
        accent_color=(0.94, 0.74, 0.28),
        voice_role="Parent", has_tie=True, has_mustache=True, has_hat=False,
        default_expression="confidence",
    ),
    "moretti": CharacterProfile(
        id="moretti", display_name="Moretti", age_group="adult", costume="trenchcoat",
        scale=1.08, width=1.08,
        hoodie_color=(0.30, 0.24, 0.20), hoodie_dark=(0.18, 0.14, 0.12),
        trim_color=(0.85, 0.76, 0.62), trousers_color=(0.12, 0.11, 0.12),
        shoe_color=(0.14, 0.11, 0.10), shoe_sole_color=(0.32, 0.22, 0.16),
        shoe_accent_color=(0.90, 0.70, 0.34), accent_color=(0.92, 0.72, 0.36),
        voice_role="Deep", has_hat=True, has_glasses=True, has_tie=True,
        default_expression="anger",
    ),
    "officer": CharacterProfile(
        id="officer", display_name="Officer", age_group="adult", costume="uniform",
        scale=1.04, width=1.04,
        hoodie_color=(0.12, 0.22, 0.42), hoodie_dark=(0.08, 0.14, 0.28),
        trim_color=(0.07, 0.12, 0.24), trousers_color=(0.09, 0.14, 0.26),
        shoe_color=(0.07, 0.08, 0.10), shoe_sole_color=(0.18, 0.20, 0.24),
        shoe_accent_color=(0.95, 0.78, 0.24), accent_color=(0.95, 0.78, 0.24),
        voice_role="Calm", has_badge=True, has_hat=True,
        default_expression="determination",
    ),
    "arjun": CharacterProfile(
        id="arjun", display_name="Arjun", age_group="teen", costume="hoodie",
        scale=1.0, width=1.0,
        hoodie_color=(0.09, 0.72, 0.76), hoodie_dark=(0.05, 0.46, 0.52),
        trim_color=(0.94, 0.96, 0.99), trousers_color=(0.10, 0.13, 0.22),
        shoe_color=(0.95, 0.97, 1.0), shoe_sole_color=(0.10, 0.72, 0.76),
        shoe_accent_color=(0.98, 0.76, 0.22), string_color=(0.98, 0.99, 1.0),
        accent_color=(0.24, 0.95, 0.98),
        voice_role="Young", default_expression="determination",
    ),
    "echo": CharacterProfile(
        id="echo", display_name="Echo", age_group="adult", costume="trenchcoat",
        scale=1.06, width=1.04,
        hoodie_color=(0.11, 0.08, 0.20), hoodie_dark=(0.06, 0.04, 0.12),
        trim_color=(0.48, 0.22, 0.98), trousers_color=(0.06, 0.06, 0.11),
        shoe_color=(0.10, 0.09, 0.16), shoe_sole_color=(0.60, 0.24, 1.0),
        shoe_accent_color=(0.24, 0.94, 1.0), brow_color=(0.40, 0.95, 1.0),
        string_color=(0.64, 0.28, 1.0), accent_color=(0.56, 0.26, 1.0),
        voice_role="Deep", default_expression="confidence",
    ),
    "mira": CharacterProfile(
        id="mira", display_name="Mira", age_group="adult", costume="hoodie",
        scale=0.96, width=0.98,
        hoodie_color=(0.94, 0.42, 0.16), hoodie_dark=(0.68, 0.26, 0.08),
        trim_color=(0.96, 0.84, 0.56), trousers_color=(0.16, 0.18, 0.26),
        shoe_color=(0.92, 0.90, 0.86), shoe_sole_color=(0.90, 0.40, 0.16),
        shoe_accent_color=(0.96, 0.78, 0.26), string_color=(0.98, 0.88, 0.62),
        accent_color=(0.98, 0.80, 0.28),
        voice_role="Calm", has_glasses=True, default_expression="happiness",
    ),
    "zero": CharacterProfile(
        id="zero", display_name="Zero", age_group="adult", costume="uniform",
        scale=1.10, width=1.10,
        hoodie_color=(0.88, 0.91, 0.97), hoodie_dark=(0.62, 0.68, 0.80),
        trim_color=(0.14, 0.34, 0.88), trousers_color=(0.14, 0.20, 0.36),
        shoe_color=(0.86, 0.90, 0.96), shoe_sole_color=(0.14, 0.38, 0.94),
        shoe_accent_color=(0.24, 0.86, 1.0), brow_color=(0.24, 0.86, 1.0),
        accent_color=(0.24, 0.86, 1.0),
        voice_role="Parent", has_badge=True, default_expression="anger",
    ),
    "kairo": CharacterProfile(
        id="kairo", display_name="Kairo", age_group="teen", costume="hoodie",
        scale=1.01, width=1.01,
        hoodie_color=(0.88, 0.19, 0.24), hoodie_dark=(0.60, 0.11, 0.15),
        trim_color=(0.97, 0.93, 0.86), trousers_color=(0.09, 0.11, 0.18),
        shoe_color=(0.97, 0.96, 0.94), shoe_sole_color=(0.88, 0.19, 0.24),
        shoe_accent_color=(0.98, 0.82, 0.30), string_color=(0.98, 0.96, 0.90),
        accent_color=(0.98, 0.82, 0.30),
        voice_role="Young", default_expression="determination",
    ),
    "nyx": CharacterProfile(
        id="nyx", display_name="Nyx", age_group="adult", costume="trenchcoat",
        scale=1.07, width=1.03,
        hoodie_color=(0.06, 0.24, 0.26), hoodie_dark=(0.03, 0.14, 0.16),
        trim_color=(0.18, 0.92, 0.72), trousers_color=(0.06, 0.08, 0.12),
        shoe_color=(0.10, 0.14, 0.16), shoe_sole_color=(0.18, 0.92, 0.72),
        shoe_accent_color=(0.22, 0.96, 0.78), brow_color=(0.28, 0.96, 0.78),
        string_color=(0.22, 0.96, 0.78), accent_color=(0.22, 0.96, 0.78),
        voice_role="Deep", has_glasses=True, default_expression="confidence",
    ),
}


def get_profile(name: str) -> CharacterProfile:
    key = (name or "max").strip().lower().replace(" ", "_")
    if key in PROFILES:
        return PROFILES[key]
    if "kairo" in key:
        return PROFILES["kairo"]
    if "nyx" in key:
        return PROFILES["nyx"]
    if "arjun" in key:
        return PROFILES["arjun"]
    if "echo" in key:
        return PROFILES["echo"]
    if "mira" in key:
        return PROFILES["mira"]
    if "zero" in key or "sentinel" in key:
        return PROFILES["zero"]
    if "kid" in key or "young" in key:
        return PROFILES["kid_max"]
    if "dad" in key or "father" in key or "boss" in key:
        return PROFILES["dad"]
    if "moretti" in key or "uncle" in key or "rival" in key:
        return PROFILES["moretti"]
    if "police" in key or "officer" in key or "cop" in key:
        return PROFILES["officer"]
    if "luna" in key or "danc" in key:
        return PROFILES["luna"]
    if "vil" in key or "knox" in key or "shadow" in key:
        return PROFILES["villain"]
    return PROFILES["max"]


def save_profile_json(profile: CharacterProfile, path: str | Path) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(profile.to_dict(), indent=2), encoding="utf-8")
    return p


def profile_bone_lengths(p: CharacterProfile) -> Dict[str, float]:
    s = p.scale
    return {
        "thigh": p.thigh_len * s,
        "shin": p.shin_len * s,
        "upper_arm": p.upper_arm_len * s,
        "forearm": p.forearm_len * s,
        "pelvis_to_spine": p.pelvis_to_spine * s,
        "spine_to_chest": p.spine_to_chest * s,
        "chest_to_neck": p.chest_to_neck * s,
        "neck_to_head": p.neck_to_head * s,
        "ankle_height": p.ankle_height * s,
    }


def profile_collision_volumes(pose: dict, p: CharacterProfile) -> Dict[str, Tuple[np.ndarray, float]]:
    s = p.scale
    return {
        "head": (pose["head"], 0.35 * s),
        "torso": ((pose["chest"] + pose["spine"]) * 0.5, 0.31 * s * p.width),
        "left_hand": (pose["arms"][1][2], 0.125 * s),
        "right_hand": (pose["arms"][0][2], 0.125 * s),
        "left_forearm": ((pose["arms"][1][1] + pose["arms"][1][2]) * 0.5, 0.135 * s),
        "right_forearm": ((pose["arms"][0][1] + pose["arms"][0][2]) * 0.5, 0.135 * s),
        "left_foot": (pose["legs"][1][2] + pose["foot_dirs"][1] * (0.09 * s), 0.15 * s),
        "right_foot": (pose["legs"][0][2] + pose["foot_dirs"][0] * (0.09 * s), 0.15 * s),
    }


class CelCharacterRigV23:
    """Upgraded V23 VTK character rig with cel-style inverted-hull dark outlines,
    smoothly overlapped joint blends, 10 expressions, and costume accessories."""

    def __init__(self, renderer, mappers: dict, profile: CharacterProfile, outline: bool = True):
        import vtk

        self.profile = profile
        self.renderer = renderer
        self.mappers = mappers
        self.outline_enabled = outline
        self._parts: List[Tuple] = []  # (actor, outline_actor_or_None, outline_scale)

        def make(color, kind="sphere", ambient=0.38, diffuse=0.68, specular=0.16, spec_pow=26, lit=True, opacity=1.0, out_scale=1.075):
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

            out_ac = None
            if outline and out_scale > 1.0 and opacity >= 0.99:
                out_ac = vtk.vtkActor()
                out_ac.SetMapper(mappers[kind])
                opr = out_ac.GetProperty()
                opr.SetColor(0.035, 0.04, 0.075)
                opr.LightingOff()
                opr.FrontfaceCullingOn()
                renderer.AddActor(out_ac)

            self._parts.append((ac, out_ac, out_scale))
            return ac, out_ac, out_scale

        # Torso & connected layered clothing
        self.pelvis = make(profile.trousers_color, "sphere", out_scale=1.07)
        self.hem = make(profile.trim_color, "sphere", out_scale=1.065)
        self.spine = make(profile.hoodie_color, "sphere", out_scale=1.065)
        self.chest = make(profile.hoodie_color, "sphere", out_scale=1.06)
        self.coat_skirt = make(profile.hoodie_color, "sphere", out_scale=1.055) if profile.costume == "trenchcoat" else None
        self.pocket = make(profile.hoodie_dark, "box", out_scale=1.0) if profile.costume == "hoodie" else None
        self.shirt_v = make(profile.trim_color, "box", out_scale=1.0) if profile.has_tie else None
        self.tie = make(profile.string_color, "box", out_scale=1.0) if profile.has_tie else None
        self.badge = make(profile.accent_color, "sphere", lit=False, out_scale=1.0) if profile.has_badge else None
        self.hood = make(profile.hoodie_dark, "sphere", out_scale=1.065) if profile.costume == "hoodie" else None
        self.collar = make(profile.trim_color, "sphere", out_scale=1.06)
        self.shoulders = [make(profile.hoodie_color, "sphere", out_scale=1.07) for _ in range(2)]

        # Hoodie drawstrings with secondary physics sway
        self.strings = [
            [make(profile.string_color, "sphere", lit=False, out_scale=1.0) for _ in range(2)]
            for _ in range(2)
        ] if profile.costume == "hoodie" else []

        # Neck & Glossy Spherical Head (larger eyes + specular sheen + cel rim outline)
        self.neck = make(profile.head_color, "sphere", specular=0.35, spec_pow=32, out_scale=1.08)
        self.head = make(profile.head_color, "sphere", ambient=0.22, diffuse=0.68, specular=0.68, spec_pow=48, out_scale=1.045)

        # Accessories (hat, glasses, mustache)
        self.hat_brim = make(profile.hoodie_dark if profile.costume != "uniform" else profile.trim_color, "cyl", out_scale=1.05) if profile.has_hat else None
        self.hat_crown = make(profile.hoodie_color if profile.costume != "uniform" else profile.hoodie_dark, "sphere", out_scale=1.05) if profile.has_hat else None
        self.hat_band = make(profile.accent_color, "cyl", lit=False, out_scale=1.0) if profile.has_hat else None
        self.glasses = [make(profile.accent_color, "ring", lit=False, out_scale=1.0) for _ in range(2)] if profile.has_glasses else []
        self.mustache = make((0.34, 0.29, 0.27), "sphere", ambient=0.45, diffuse=0.75, out_scale=1.06) if profile.has_mustache else None

        # Eyes, pupils, glints, eyebrows, multi-shape mouth
        self.eyes = [make(profile.eye_color, "sphere", lit=False, out_scale=1.0) for _ in range(2)]
        self.pupils = [make((0.02, 0.025, 0.04), "sphere", lit=False, out_scale=1.0) for _ in range(2)]
        self.glints = [make((1.0, 1.0, 1.0), "sphere", lit=False, out_scale=1.0) for _ in range(2)]
        self.brows = [make(profile.brow_color, "sphere", lit=False, out_scale=1.0) for _ in range(2)]
        self.mouth_out = make((0.97, 0.97, 1.0), "sphere", lit=False, out_scale=1.0)
        self.mouth_in = make((0.15, 0.03, 0.05), "sphere", lit=False, out_scale=1.0)
        self.mouth_teeth = make((0.98, 0.98, 1.0), "box", lit=False, out_scale=1.0)

        # Arms (connected joint overlaps + outlines)
        self.arms = [
            (
                make(profile.hoodie_color, "sphere", out_scale=1.08),
                make(profile.hoodie_color, "sphere", out_scale=1.08),
                make(profile.hoodie_color, "sphere", out_scale=1.08),
                make(profile.trim_color, "sphere", out_scale=1.08),
                make(profile.hand_color, "sphere", specular=0.40, spec_pow=32, out_scale=1.09),
                make(profile.hand_color, "sphere", specular=0.38, spec_pow=30, out_scale=1.08),
            )
            for _ in range(2)
        ]

        # Legs (connected joint overlaps + sleek sneakers + outlines)
        self.legs = [
            (
                make(profile.trousers_color, "sphere", out_scale=1.08),
                make(profile.trousers_color, "sphere", out_scale=1.08),
                make(profile.trousers_color, "sphere", out_scale=1.08),
                make(profile.trousers_color, "sphere", out_scale=1.08),
                make(profile.trousers_color, "sphere", out_scale=1.08),
                make(profile.shoe_color, "sphere", specular=0.22, out_scale=1.07),
                make(profile.shoe_color, "sphere", specular=0.26, out_scale=1.07),
                make(profile.shoe_sole_color, "box", out_scale=1.04),
                make(profile.shoe_accent_color, "box", lit=(profile.costume == "hoodie"), out_scale=1.0),
            )
            for _ in range(2)
        ]

        # Layered soft contact shadow
        self.shadow_core = make((0.03, 0.04, 0.08), "sphere", lit=False, opacity=0.46, out_scale=1.0)
        self.shadow_soft = make((0.04, 0.05, 0.10), "sphere", lit=False, opacity=0.22, out_scale=1.0)

        # Lookup map for paired outline updates
        self._out_map = {ac: (out_ac, sc) for ac, out_ac, sc in self._parts}

    def _set(self, pair, pos, scale, yaw_deg=0.0, pitch_deg=0.0, roll_deg=0.0):
        ac, out_ac, osc = pair
        ac.SetPosition(float(pos[0]), float(pos[1]), float(pos[2]))
        ac.SetScale(float(scale[0]), float(scale[1]), float(scale[2]))
        ac.SetOrientation(float(roll_deg), float(pitch_deg), float(yaw_deg))
        if out_ac is not None:
            out_ac.SetPosition(float(pos[0]), float(pos[1]), float(pos[2]))
            out_ac.SetScale(float(scale[0] * osc), float(scale[1] * osc), float(scale[2] * osc))
            out_ac.SetOrientation(float(roll_deg), float(pitch_deg), float(yaw_deg))

    def _aim(self, pair, p1, p2, rx, ry=None):
        ac, out_ac, osc = pair
        delta = p2 - p1
        d = float(np.linalg.norm(delta))
        n = unit(delta)
        axis = np.cross(Z, n)
        ang = math.degrees(math.acos(clamp(float(np.dot(Z, n)), -1.0, 1.0)))
        mid = (p1 + p2) * 0.5
        sy = ry if ry is not None else rx
        sz = max(0.008, d * 0.5 + rx * 0.52)
        for target, mult in ((ac, 1.0), (out_ac, osc)):
            if target is None:
                continue
            target.SetOrientation(0.0, 0.0, 0.0)
            if np.linalg.norm(axis) > 1e-7:
                target.RotateWXYZ(ang, float(axis[0]), float(axis[1]), float(axis[2]))
            elif n[2] < 0.0:
                target.RotateX(180.0)
            target.SetPosition(float(mid[0]), float(mid[1]), float(mid[2]))
            target.SetScale(float(rx * mult), float(sy * mult), float(sz * (1.0 + (mult - 1.0) * 0.35)))

    def apply_pose(self, pose: dict, t: float, gaze_target: Optional[np.ndarray] = None):
        p = self.profile
        s = p.scale
        w = p.width
        yaw = float(pose["yaw"])
        yaw_chest = float(pose.get("chest_yaw", yaw))
        yaw_head = float(pose.get("head_yaw", yaw_chest))
        head_pitch = float(pose.get("head_pitch", 0.0))

        f_c = V(math.cos(yaw_chest), math.sin(yaw_chest), 0.0)
        side_c = V(-f_c[1], f_c[0], 0.0)
        f_h = V(math.cos(yaw_head) * math.cos(head_pitch), math.sin(yaw_head) * math.cos(head_pitch), math.sin(head_pitch))
        side_h = unit(V(-math.sin(yaw_head), math.cos(yaw_head), 0.0))
        up_h = unit(np.cross(f_h, side_h))  # Always +Z upright!

        root, hip, spine, chest, neck, head = pose["root"], pose["hip"], pose["spine"], pose["chest"], pose["neck"], pose["head"]
        deg_p = math.degrees(yaw)
        deg_c = math.degrees(yaw_chest)
        deg_h = math.degrees(yaw_head)
        pitch_c = math.degrees(math.atan2(float(np.dot(chest - hip, f_c)), max(1e-4, float(chest[2] - hip[2]))))

        # Ground contact shadow
        air_h = max(0.0, float(root[2]))
        sh_s = clamp(1.0 - air_h * 0.36, 0.36, 1.0)
        self._set(self.shadow_core, V(hip[0], hip[1], 0.008), (0.35 * s * w * sh_s, 0.22 * s * sh_s, 0.004), deg_p)
        self._set(self.shadow_soft, V(hip[0], hip[1], 0.005), (0.52 * s * w * sh_s, 0.33 * s * sh_s, 0.003), deg_p)
        self.shadow_core[0].GetProperty().SetOpacity(0.46 * sh_s)
        self.shadow_soft[0].GetProperty().SetOpacity(0.22 * sh_s)

        # Connected torso stack
        self._set(self.pelvis, hip + Z * (0.02 * s), (0.21 * s, 0.24 * s * w, 0.15 * s), deg_p)
        self._set(self.hem, hip + Z * (0.068 * s), (0.228 * s, 0.258 * s * w, 0.085 * s), deg_c, pitch_c * 0.4)
        self._set(self.spine, spine + Z * (0.02 * s), (0.24 * s, 0.275 * s * w, 0.235 * s), deg_c, pitch_c * 0.7)
        self._set(self.chest, chest - Z * (0.01 * s), (0.25 * s, 0.30 * s * w, 0.245 * s), deg_c, pitch_c)
        self._set(self.collar, neck - Z * (0.055 * s), (0.20 * s, 0.22 * s * w, 0.095 * s), deg_c, pitch_c * 0.4)

        if self.coat_skirt is not None:
            self._set(self.coat_skirt, hip - Z * (0.10 * s), (0.245 * s, 0.275 * s * w, 0.22 * s), deg_p)
        if self.pocket is not None:
            self._set(self.pocket, spine + f_c * (0.195 * s) - Z * (0.02 * s), (0.058 * s, 0.155 * s * w, 0.082 * s), deg_c, pitch_c * 0.6)
        if self.hood is not None:
            self._set(self.hood, chest - f_c * (0.175 * s) + Z * (0.125 * s), (0.215 * s, 0.245 * s * w, 0.145 * s), deg_c, pitch_c * 0.5)
        if self.shirt_v is not None:
            self._set(self.shirt_v, chest + f_c * (0.22 * s) + Z * (0.05 * s), (0.025 * s, 0.085 * s, 0.14 * s), deg_c, pitch_c * 0.8)
        if self.tie is not None:
            self._set(self.tie, (spine + chest) * 0.5 + f_c * (0.242 * s), (0.018 * s, 0.032 * s, 0.18 * s), deg_c, pitch_c * 0.8)
        if self.badge is not None:
            self._set(self.badge, chest + f_c * (0.245 * s) + side_c * (0.10 * s * w) + Z * (0.04 * s), (0.022 * s, 0.044 * s, 0.052 * s), deg_c)

        # Secondary physics sway for hoodie drawstrings
        sway = pose.get("string_sway", (0.0, 0.0))
        if self.strings:
            for i, sg in enumerate((-1.0, 1.0)):
                p0 = chest + f_c * (0.22 * s) + side_c * (sg * 0.085 * s) + Z * (0.115 * s)
                sw_lat = sway[0] * 0.085 + 0.014 * math.sin(t * 5.0 + i * 1.4)
                sw_fwd = sway[1] * 0.075 + 0.010 * math.cos(t * 4.2 + i)
                p1 = p0 - Z * (0.125 * s) + side_c * (sw_lat * s) + f_c * ((0.022 + sw_fwd) * s)
                p2 = p1 - Z * (0.125 * s) + side_c * (sw_lat * 1.45 * s) + f_c * (sw_fwd * 1.35 * s)
                self._aim(self.strings[i][0], p0, p1, 0.013 * s)
                self._aim(self.strings[i][1], p1, p2, 0.012 * s)

        # Neck & Head
        self._aim(self.neck, chest + Z * (0.08 * s), head - Z * (0.22 * s), 0.118 * s)
        head_r = 0.365 * s
        self._set(self.head, head, (head_r, head_r * 0.98, head_r * 1.02), deg_h, -math.degrees(head_pitch) * 0.5)

        # Hat (orient Y-axis cylinder flat along head up_h / +Z)
        if self.hat_brim is not None:
            hc = head + up_h * (0.275 * s)
            self._set(self.hat_brim, hc, (0.44 * s, 0.025 * s, 0.44 * s), deg_h, 0.0, 90.0)
            self._set(self.hat_crown, hc + up_h * (0.10 * s), (0.31 * s, 0.30 * s, 0.17 * s), deg_h)
            self._set(self.hat_band, hc + up_h * (0.035 * s), (0.318 * s, 0.032 * s, 0.318 * s), deg_h, 0.0, 90.0)

        # Facial animation (10 emotions + blink + eye tracking + distinct lip-sync mouth)
        b_slant, b_lift, eye_mult, m_off, squint = EXPRESSIONS_V23.get(pose.get("expression", "neutral"), EXPRESSIONS_V23["neutral"])
        blink = float(pose.get("blink", 0.0))
        eye_open = max(0.08, eye_mult * (1.0 - 0.92 * blink) * (1.0 - squint))

        gaze_u, gaze_v = 0.0, 0.0
        if gaze_target is not None:
            to_t = unit(gaze_target - head)
            gaze_u = clamp(float(np.dot(to_t, side_h)) * 0.026, -0.022, 0.022)
            gaze_v = clamp(float(np.dot(to_t, up_h)) * 0.022, -0.018, 0.018)

        for i, sg in enumerate((-1.0, 1.0)):
            ep = head + f_h * (0.315 * s) + side_h * (sg * 0.128 * s) + up_h * (0.048 * s)
            self._set(self.eyes[i], ep, (0.052 * s, 0.095 * s, 0.126 * s * eye_open), deg_h, -math.degrees(head_pitch) * 0.5)
            pp = ep + f_h * (0.044 * s) + side_h * (gaze_u * s) + up_h * (gaze_v * s)
            self._set(self.pupils[i], pp, (0.024 * s, 0.044 * s, 0.060 * s * eye_open), deg_h)
            gp = pp + f_h * (0.018 * s) + side_h * (sg * 0.012 * s) + up_h * (0.022 * s * eye_open)
            self._set(self.glints[i], gp, (0.010 * s, 0.016 * s, 0.018 * s * eye_open), deg_h)
            if self.glasses:
                self._set(self.glasses[i], ep + f_h * (0.052 * s), (0.115 * s, 0.115 * s, 0.08 * s), deg_h, 90.0, 0.0)
            bc = ep + up_h * ((0.155 + b_lift) * s) + f_h * (0.024 * s)
            # Subtle brow asymmetry for 'confusion'
            skew = (0.032 * sg if pose.get("expression") == "confusion" else 0.0)
            inner = bc - side_h * (sg * 0.088 * s) - up_h * ((b_slant * 0.042 + skew) * s)
            outer = bc + side_h * (sg * 0.088 * s) + up_h * ((b_slant * 0.026 + skew) * s)
            self._aim(self.brows[i], inner, outer, 0.017 * s)

        if self.mustache is not None:
            self._set(self.mustache, head + f_h * (0.345 * s) - up_h * (0.055 * s), (0.032 * s, 0.132 * s, 0.030 * s), deg_h)

        # Distinct mouth shapes
        mw, mh, teeth_v, roundness = MOUTH_SHAPES.get(pose.get("mouth_shape", "X"), MOUTH_SHAPES["X"])
        mp = head + f_h * (0.335 * s) + up_h * ((-0.132 + m_off) * s)
        self._set(self.mouth_out, mp, (0.028 * s, mw * s * (1.0 - 0.16 * roundness), (mh + 0.008) * s), deg_h)
        if mh >= 0.018:
            self._set(self.mouth_in, mp + f_h * (0.018 * s), (0.018 * s, mw * 0.80 * s * (1.0 - 0.15 * roundness), mh * 0.86 * s), deg_h)
        else:
            self._set(self.mouth_in, mp - f_h * (0.04 * s), (0.001, 0.001, 0.001))
        if teeth_v > 0.1 and mh >= 0.020:
            self._set(self.mouth_teeth, mp + f_h * (0.022 * s) + up_h * (mh * 0.42 * s), (0.012 * s, mw * 0.56 * s, max(0.009 * s, mh * 0.24 * s)), deg_h)
        else:
            self._set(self.mouth_teeth, mp - f_h * (0.04 * s), (0.001, 0.001, 0.001))

        # Connected Arms
        for i, sg in enumerate((-1.0, 1.0)):
            sh, el, ha = pose["arms"][i]
            self._set(self.shoulders[i], sh, (0.120 * s, 0.114 * s, 0.108 * s), deg_c)
            up_a, el_a, lo_a, cuff_a, hand_a, th_a = self.arms[i]
            self._aim(up_a, sh, el, 0.095 * s)
            self._set(el_a, el, (0.092 * s, 0.092 * s, 0.092 * s))
            self._aim(lo_a, el, ha, 0.083 * s)
            fd = unit(ha - el)
            self._set(cuff_a, ha - fd * (0.068 * s), (0.085 * s, 0.085 * s, 0.068 * s), deg_c)
            self._set(hand_a, ha, (0.096 * s, 0.092 * s, 0.100 * s), deg_c)
            tdir = unit(np.cross(fd, side_c * sg))
            self._set(th_a, ha + tdir * (0.068 * s) + Z * (0.024 * s), (0.040 * s, 0.036 * s, 0.042 * s))

        # Connected Legs & Sneakers
        for i, sg in enumerate((-1.0, 1.0)):
            hp, kn, ak = pose["legs"][i]
            fd = pose["foot_dirs"][i]
            fpitch = float(pose.get("foot_pitches", (0.0, 0.0))[i])
            fdeg = math.degrees(math.atan2(float(fd[1]), float(fd[0])))
            h_a, t_a, k_a, s_a, ak_a, shoe_a, toe_a, sole_a, str_a = self.legs[i]
            self._set(h_a, hp, (0.120 * s, 0.120 * s, 0.120 * s))
            self._aim(t_a, hp, kn, 0.114 * s)
            self._set(k_a, kn, (0.108 * s, 0.108 * s, 0.108 * s))
            self._aim(s_a, kn, ak, 0.096 * s)
            self._set(ak_a, ak + Z * (0.02 * s), (0.088 * s, 0.088 * s, 0.068 * s))
            sc = ak + fd * (0.072 * s) - Z * (0.022 * s)
            self._set(shoe_a, sc, (0.145 * s, 0.096 * s, 0.068 * s), fdeg, math.degrees(fpitch))
            self._set(toe_a, sc + fd * (0.092 * s) - Z * (0.012 * s), (0.086 * s, 0.088 * s, 0.052 * s), fdeg, math.degrees(fpitch))
            self._set(sole_a, sc + fd * (0.022 * s) - Z * (0.056 * s), (0.148 * s, 0.086 * s, 0.020 * s), fdeg, math.degrees(fpitch))
            self._set(str_a, sc + fd * (0.035 * s) - Z * (0.010 * s), (0.082 * s, 0.092 * s, 0.014 * s), fdeg, math.degrees(fpitch))
