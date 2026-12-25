"""AI Cartoon Studio V30 — Universal Skeletal Mapping & Character-Independent Retargeting.

Provides:
- Canonical 18-bone humanoid mapping covering Mixamo, Blender Rigify, Unreal Mannequin,
  ReadyPlayerMe, VRM/GLTF, and built-in AI-Cartoon-Studio rigs.
- Automatic limb-length & height proportion measurement for root-motion scaling.
- Character-independent pose retargeting preserving ground contact and joint limits.
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

import numpy as np

from v23_profiles import CharacterProfile

CANONICAL_HUMANOID_BONES: Tuple[str, ...] = (
    "Root", "Pelvis", "Spine", "Chest", "Neck", "Head",
    "UpperArm_R", "Forearm_R", "Hand_R",
    "UpperArm_L", "Forearm_L", "Hand_L",
    "Thigh_R", "Shin_R", "Foot_R",
    "Thigh_L", "Shin_L", "Foot_L",
)

REQUIRED_CORE_BONES: Tuple[str, ...] = (
    "Pelvis", "Spine", "Head",
    "UpperArm_R", "Forearm_R", "UpperArm_L", "Forearm_L",
    "Thigh_R", "Shin_R", "Thigh_L", "Shin_L",
)

BONE_ALIASES: Dict[str, Tuple[str, ...]] = {
    "Root":       ("root", "armature", "hips_root", "mixamorig:root"),
    "Pelvis":     ("pelvis", "hips", "hip", "mixamorig:hips", "def-hips", "bip01 pelvis"),
    "Spine":      ("spine", "spine_01", "spine1", "mixamorig:spine", "def-spine.001", "torso"),
    "Chest":      ("chest", "upperchest", "upper_chest", "spine_02", "spine2", "mixamorig:spine2", "def-spine.003"),
    "Neck":       ("neck", "neck_01", "mixamorig:neck", "def-spine.004"),
    "Head":       ("head", "head_01", "mixamorig:head", "def-spine.006"),
    "UpperArm_R": ("upperarm_r", "upperarm.r", "rightarm", "mixamorig:rightarm", "def-upper_arm.r", "upper_arm_r", "arm_r"),
    "Forearm_R":  ("forearm_r", "forearm.r", "rightforearm", "mixamorig:rightforearm", "def-forearm.r", "lowerarm_r"),
    "Hand_R":     ("hand_r", "hand.r", "righthand", "mixamorig:righthand", "def-hand.r", "wrist_r"),
    "UpperArm_L": ("upperarm_l", "upperarm.l", "leftarm", "mixamorig:leftarm", "def-upper_arm.l", "upper_arm_l", "arm_l"),
    "Forearm_L":  ("forearm_l", "forearm.l", "leftforearm", "mixamorig:leftforearm", "def-forearm.l", "lowerarm_l"),
    "Hand_L":     ("hand_l", "hand.l", "lefthand", "mixamorig:lefthand", "def-hand.l", "wrist_l"),
    "Thigh_R":    ("thigh_r", "thigh.r", "rightupleg", "mixamorig:rightupleg", "def-thigh.r", "upperleg_r"),
    "Shin_R":     ("shin_r", "shin.r", "rightleg", "mixamorig:rightleg", "def-shin.r", "calf_r", "lowerleg_r"),
    "Foot_R":     ("foot_r", "foot.r", "rightfoot", "mixamorig:rightfoot", "def-foot.r", "ankle_r"),
    "Thigh_L":    ("thigh_l", "thigh.l", "leftupleg", "mixamorig:leftupleg", "def-thigh.l", "upperleg_l"),
    "Shin_L":     ("shin_l", "shin.l", "leftleg", "mixamorig:leftleg", "def-shin.l", "calf_l", "lowerleg_l"),
    "Foot_L":     ("foot_l", "foot.l", "leftfoot", "mixamorig:leftfoot", "def-foot.l", "ankle_l"),
}

# Anatomical joint angle limits (degrees) for validation & clamping
JOINT_LIMITS_DEG: Dict[str, Tuple[float, float]] = {
    "Neck": (-45.0, 55.0),
    "Head": (-60.0, 65.0),
    "Elbow": (0.0, 148.0),
    "Knee": (0.0, 145.0),
    "Spine": (-35.0, 55.0),
}


def map_humanoid_bones(bone_names: List[str], custom_map: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    """Map arbitrary skeleton bone names to canonical AI-Cartoon-Studio 18-bone identifiers."""
    lookup = {bn.lower().strip(): bn for bn in bone_names}
    mapped: Dict[str, str] = {}

    if custom_map:
        for canon, actual in custom_map.items():
            if canon in CANONICAL_HUMANOID_BONES and actual in bone_names:
                mapped[canon] = actual

    for canon in CANONICAL_HUMANOID_BONES:
        if canon in mapped:
            continue
        # Direct exact/case-insensitive match first
        if canon.lower() in lookup:
            mapped[canon] = lookup[canon.lower()]
            continue
        # Known alias match
        for alias in BONE_ALIASES.get(canon, ()):
            if alias in lookup:
                mapped[canon] = lookup[alias]
                break
        if canon in mapped:
            continue
        # Suffix match (e.g. "character1:RightArm" or "Armature_Spine")
        for alias in BONE_ALIASES.get(canon, ()):
            hit = next((orig for low, orig in lookup.items() if low.endswith(alias)), None)
            if hit is not None:
                mapped[canon] = hit
                break

    return mapped


def evaluate_bone_mapping_coverage(bone_map: Dict[str, str]) -> dict:
    """Summarize mapping completeness and report missing required/optional bones."""
    missing_req = [b for b in REQUIRED_CORE_BONES if b not in bone_map]
    missing_opt = [b for b in CANONICAL_HUMANOID_BONES if b not in bone_map and b not in REQUIRED_CORE_BONES]
    pct = round(100.0 * len(bone_map) / len(CANONICAL_HUMANOID_BONES), 1)
    return {
        "mapped_count": len(bone_map),
        "total_canonical": len(CANONICAL_HUMANOID_BONES),
        "coverage_pct": pct,
        "missing_required": missing_req,
        "missing_optional": missing_opt,
        "is_animatable": len(missing_req) == 0,
    }


def compute_proportion_profile(asset_info: dict, fallback_scale: float = 1.0) -> dict:
    """Compute root-motion & limb scaling factors from validated imported character dimensions."""
    ref_height = 1.80
    height = float(asset_info.get("height_m", ref_height))
    width = float(asset_info.get("width_m", 0.62))
    if height < 0.05 or not math.isfinite(height):
        height = ref_height * fallback_scale
    scale = max(0.35, min(2.5, height / ref_height))
    # Approximate horizontal torso bulk relative to reference 0.62m width
    ref_w = 0.62 * scale
    width_ratio = max(0.70, min(1.50, width / max(0.1, ref_w)))
    return {
        "height_m": round(height, 4),
        "width_m": round(width, 4),
        "scale": round(scale, 4),
        "width_ratio": round(width_ratio, 4),
        "root_motion_scale": round(scale, 4),
    }


def profile_from_asset_report(report: dict, char_id: str) -> CharacterProfile:
    """Build a CharacterProfile carrying real imported geometry proportions & glb/asset path."""
    props = compute_proportion_profile(report.get("dimensions", {}))
    return CharacterProfile(
        id=char_id,
        label=report.get("name", char_id),
        scale=props["scale"],
        width=props["width_ratio"],
        head_color=(0.08, 0.08, 0.10),
        hoodie_color=(0.75, 0.75, 0.78),
        pants_color=(0.20, 0.24, 0.34),
        shoe_color=(0.90, 0.90, 0.92),
        default_expression="determination",
    )


def retarget_pose_to_character(
    pose: dict,
    src_height_m: float,
    dst_height_m: float,
    dst_ground_z: float = 0.0,
) -> dict:
    """Retarget a world-space solver pose to another character's height/proportions while keeping feet grounded."""
    ratio = max(0.35, min(2.5, float(dst_height_m) / max(0.2, float(src_height_m))))
    if abs(ratio - 1.0) < 1e-4 and abs(dst_ground_z) < 1e-4:
        return dict(pose)

    out = dict(pose)
    root = np.asarray(pose["root"], dtype=float)
    anchor_xy = np.array([root[0], root[1], 0.0])

    def _xf(pt):
        v = np.asarray(pt, dtype=float)
        # Scale local offset from character's XY root & world Z relative to ground
        rel = v - anchor_xy
        rel_s = np.array([rel[0] * ratio, rel[1] * ratio, rel[2] * ratio + dst_ground_z])
        return anchor_xy + rel_s

    for k in ("root", "hip", "spine", "chest", "neck", "head"):
        if k in pose:
            out[k] = _xf(pose[k])
    for lk in ("arms", "legs"):
        if lk in pose:
            out[lk] = [tuple(_xf(j) for j in limb) for limb in pose[lk]]

    # Clamp minimum ankle height above destination ground
    if "legs" in out:
        min_z = min(float(limb[-1][2]) for limb in out["legs"])
        if min_z < dst_ground_z:
            dz = dst_ground_z - min_z
            for k in ("root", "hip", "spine", "chest", "neck", "head"):
                if k in out:
                    out[k] = np.asarray(out[k], dtype=float) + np.array([0.0, 0.0, dz])
            for lk in ("arms", "legs"):
                if lk in out:
                    out[lk] = [tuple(np.asarray(j, dtype=float) + np.array([0.0, 0.0, dz]) for j in limb) for limb in out[lk]]
    return out
