"""AI Cartoon Studio V27 — Collision-Aware, Frame-Rate-Independent Camera Solver.

Fixes all V26/V25 camera root causes:
1. Frame-rate-independent exponential time-based damping: alpha = 1 - exp(-dt / tau)
   (behaves identically at 24 FPS, 30 FPS, 60 FPS, and 120 Hz!).
2. Zero unwanted interpolation across intentional hard cuts (shot index / type change resets state).
3. Environment wall & floor collision clamping (never clips behind rooftop parapet,
   school corridor wall, bedroom wall, or below floor!).
4. Character-head occlusion avoidance: nudges camera laterally/upward if a non-target
   character's head blocks the line-of-sight to the active subject (eliminates near-black
   head-blocking frames!).
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

# Conservative safe interior bounds (x_min, x_max, y_min, y_max, z_min, z_max)
ENV_CAMERA_BOUNDS: Dict[str, Tuple[float, float, float, float, float, float]] = {
    "rooftop":      (-9.5, 9.5, -6.2, 2.75, 0.50, 5.2),
    "school":       (-10.5, 10.5, -5.2, 2.45, 0.55, 3.65),
    "bedroom":      (-4.8, 4.8, -4.2, 2.75, 0.55, 3.35),
    "street":       (-11.5, 11.5, -6.5, 2.25, 0.50, 6.0),
    "office":       (-8.0, 8.0, -5.0, 2.65, 0.55, 3.55),
    "railway_yard": (-13.5, 13.5, -10.5, 3.05, 0.50, 7.5),
}


def clamp_camera_to_env(pos: Tuple[float, float, float], env_name: str) -> Tuple[float, float, float]:
    xmin, xmax, ymin, ymax, zmin, zmax = ENV_CAMERA_BOUNDS.get(env_name, ENV_CAMERA_BOUNDS["rooftop"])
    return (
        max(xmin, min(xmax, float(pos[0]))),
        max(ymin, min(ymax, float(pos[1]))),
        max(zmin, min(zmax, float(pos[2]))),
    )


def _dist_point_to_segment_3d(p, a, b) -> Tuple[float, float]:
    ab = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
    ap = (p[0] - a[0], p[1] - a[1], p[2] - a[2])
    ab2 = ab[0] * ab[0] + ab[1] * ab[1] + ab[2] * ab[2]
    if ab2 < 1e-8:
        d = math.sqrt(ap[0] ** 2 + ap[1] ** 2 + ap[2] ** 2)
        return d, 0.0
    t = max(0.0, min(1.0, (ap[0] * ab[0] + ap[1] * ab[1] + ap[2] * ab[2]) / ab2))
    cx, cy, cz = a[0] + t * ab[0], a[1] + t * ab[1], a[2] + t * ab[2]
    d = math.sqrt((p[0] - cx) ** 2 + (p[1] - cy) ** 2 + (p[2] - cz) ** 2)
    return d, t


def avoid_character_occlusion(
    pos: Tuple[float, float, float],
    tgt: Tuple[float, float, float],
    cp: List[dict],
    target_idx: int,
    head_radius: float = 0.44,
    env_name: str = "rooftop",
) -> Tuple[float, float, float]:
    """Push camera safely away if a non-target character head blocks the camera or sightline."""
    px, py, pz = pos
    for ci, actor in enumerate(cp):
        if ci == target_idx:
            continue
        hd = tuple(float(v) for v in actor["head"])
        # 1. Camera directly inside another character's head -> step back and slightly up
        d_cam = math.sqrt((px - hd[0]) ** 2 + (py - hd[1]) ** 2 + (pz - hd[2]) ** 2)
        if d_cam < head_radius * 1.45:
            vx, vy = px - hd[0], py - hd[1]
            vl = math.hypot(vx, vy)
            if vl < 1e-4:
                vx, vy, vl = 0.0, -1.0, 1.0
            push = head_radius * 1.65 - d_cam
            px += (vx / vl) * push
            py += (vy / vl) * push
            pz += 0.16
        # 2. Non-target head intersecting the line-of-sight to subject -> nudge laterally & up
        d_los, u = _dist_point_to_segment_3d(hd, (px, py, pz), tgt)
        if 0.05 < u < 0.90 and d_los < head_radius:
            dx, dy = tgt[0] - px, tgt[1] - py
            dl = max(1e-4, math.hypot(dx, dy))
            # Perpendicular horizontal escape away from occluder
            sx, sy = -dy / dl, dx / dl
            side_sign = 1.0 if ((hd[0] - px) * sx + (hd[1] - py) * sy) <= 0.0 else -1.0
            shift = (head_radius - d_los) + 0.34
            px += sx * side_sign * shift
            py += sy * side_sign * shift
            pz += 0.14
    return clamp_camera_to_env((px, py, pz), env_name)


def damp_camera_state(
    prev_pos: Optional[Tuple[float, float, float]],
    prev_tgt: Optional[Tuple[float, float, float]],
    cur_pos: Tuple[float, float, float],
    cur_tgt: Tuple[float, float, float],
    dt: float,
    is_hard_cut: bool,
    tau_pos: float = 0.12,
    tau_tgt: float = 0.08,
) -> Tuple[Tuple[float, float, float], Tuple[float, float, float]]:
    """Frame-rate-independent exponential damping that NEVER bleeds across intentional hard cuts."""
    if is_hard_cut or prev_pos is None or prev_tgt is None or dt <= 0.0:
        return cur_pos, cur_tgt
    ap = 1.0 - math.exp(-dt / max(tau_pos, 1e-4))
    at = 1.0 - math.exp(-dt / max(tau_tgt, 1e-4))
    out_pos = tuple(prev_pos[i] + (cur_pos[i] - prev_pos[i]) * ap for i in range(3))
    out_tgt = tuple(prev_tgt[i] + (cur_tgt[i] - prev_tgt[i]) * at for i in range(3))
    return out_pos, out_tgt
