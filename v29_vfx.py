"""AI Cartoon Studio V29 — Deterministic CPU-Friendly VFX, Shockwave & Debris Physics.

Zero external GPU or simulation dependencies; purely deterministic NumPy/Python math so
every frame can be cached, resumed, and unit-tested identically across macOS and Linux.
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

import numpy as np


def _clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def _smooth(u: float) -> float:
    u = _clamp(u, 0.0, 1.0)
    return u * u * (3.0 - 2.0 * u)


def evaluate_energy_source_v29(
    t: float,
    pulse_time: float = 7.2,
    discover_time: float = 4.0,
) -> Dict[str, object]:
    """Return energy core intensity, radius, light energy, and RGB color at time t."""
    # Quiet ambient hum -> brightens on discovery -> huge pulse spike -> pulsing decay
    disc_u = _smooth((t - discover_time) / 1.4)
    pulse_age = t - pulse_time
    if pulse_age < 0.0:
        charge = _smooth((t - (pulse_time - 1.2)) / 1.2)
        pulse_env = 0.0
    else:
        charge = math.exp(-pulse_age * 1.8)
        pulse_env = math.exp(-pulse_age * 2.2) * (1.0 - math.exp(-pulse_age * 18.0))

    shimmer = 0.5 + 0.5 * math.sin(t * 7.5)
    core_radius = 0.24 + 0.04 * shimmer * (0.4 + 0.6 * disc_u) + 0.14 * pulse_env
    emission = 3.2 + 3.8 * disc_u + 5.5 * charge + 16.0 * pulse_env
    light_energy = 85.0 + 180.0 * disc_u + 260.0 * charge + 1400.0 * pulse_env

    # Blend cyan core -> electric white-gold at peak pulse
    r = _clamp(0.18 + 0.72 * pulse_env + 0.12 * charge, 0.0, 1.0)
    g = _clamp(0.76 + 0.22 * pulse_env, 0.0, 1.0)
    b = _clamp(1.00 - 0.10 * pulse_env, 0.0, 1.0)
    return {
        "radius": round(core_radius, 4),
        "emission": round(emission, 3),
        "light_energy": round(light_energy, 2),
        "color": [round(r, 4), round(g, 4), round(b, 4)],
        "pulse_env": round(pulse_env, 4),
        "ring_angle_a": round(t * (1.6 + 2.8 * disc_u + 5.0 * pulse_env), 4),
        "ring_angle_b": round(-t * (1.2 + 2.2 * disc_u + 4.0 * pulse_env), 4),
    }


def evaluate_shockwave_v29(
    t: float,
    pulse_time: float = 7.2,
    duration: float = 2.4,
    max_radius: float = 9.5,
) -> Dict[str, object]:
    """Return expanding radial shockwave ring state (radius, thickness, opacity, active)."""
    age = t - pulse_time
    if age < 0.0 or age > duration:
        return {"active": False, "radius": 0.01, "thickness": 0.02, "alpha": 0.0, "dust_height": 0.0}
    u = age / max(duration, 1e-4)
    # Fast initial blast easing out naturally
    ease = 1.0 - (1.0 - u) ** 2.4
    radius = 0.28 + ease * max_radius
    thickness = 0.18 * (1.0 - 0.65 * u)
    alpha = (1.0 - u) ** 1.35 * _smooth(age / 0.08)
    dust_height = 0.85 * math.sin(math.pi * _clamp(u * 1.15, 0.0, 1.0)) * (1.0 - 0.35 * u)
    return {
        "active": True,
        "radius": round(radius, 4),
        "thickness": round(thickness, 4),
        "alpha": round(alpha, 4),
        "dust_height": round(dust_height, 4),
    }


def shockwave_arrival_time_v29(
    distance: float,
    pulse_time: float,
    duration: float = 2.4,
    max_radius: float = 9.5,
) -> float:
    """Inverse of evaluate_shockwave_v29 radius curve: exact time the blast reaches `distance`."""
    r0 = 0.28
    if distance <= r0:
        return pulse_time
    frac = _clamp((distance - r0) / max(max_radius, 1e-4), 0.0, 1.0)
    # radius = r0 + (1 - (1 - u)^2.4) * max_radius  =>  u = 1 - (1 - frac)^(1/2.4)
    u = 1.0 - (1.0 - frac) ** (1.0 / 2.4)
    return pulse_time + u * duration


def _oriented_half_height(dims: Tuple[float, float, float], rot: List[float]) -> float:
    """Conservative vertical half-extent of a rotated box/cylinder so corners never sink below z=0."""
    hx, hy, hz = dims[0] * 0.5, dims[1] * 0.5, dims[2] * 0.5
    rx, ry = abs(math.sin(rot[0])), abs(math.sin(rot[1]))
    cx, cy = abs(math.cos(rot[0])), abs(math.cos(rot[1]))
    return max(min(hx, hy, hz), hx * ry + hy * rx * cy + hz * cx * cy)


def simulate_debris_v29(
    objects: List[dict],
    source_pos: Tuple[float, float, float],
    pulse_time: float,
    total_frames: int,
    fps: int,
    gravity: float = 9.81,
    impulse_strength: float = 4.8,
    shockwave_duration: float = 2.4,
    shockwave_max_radius: float = 9.5,
) -> List[List[dict]]:
    """Deterministically simulate loose yard props synced directly to shockwave propagation."""
    sx, sy, sz = float(source_pos[0]), float(source_pos[1]), float(source_pos[2])
    dt = 1.0 / max(float(fps), 1.0)
    state = []
    for obj in objects:
        px, py, pz = [float(v) for v in obj["pos"]]
        r = float(obj.get("radius", 0.26))
        dims = tuple(float(v) for v in obj.get("dims", (r * 2.0, r * 2.0, r * 2.0)))
        mass = max(0.3, float(obj.get("mass", 1.0)))
        dist = max(0.30, math.hypot(px - sx, py - sy))
        rot0 = [0.0, 0.0, float(obj.get("yaw", 0.0))]
        h0 = _oriented_half_height(dims, rot0)
        state.append({
            "name": obj["name"],
            "dims": dims,
            "pos": [px, py, max(h0, pz)],
            "vel": [0.0, 0.0, 0.0],
            "rot": rot0,
            "ang_vel": [0.0, 0.0, 0.0],
            "radius": r,
            "mass": mass,
            "hit_time": shockwave_arrival_time_v29(dist, pulse_time, shockwave_duration, shockwave_max_radius),
            "triggered": False,
            "sleeping": False,
        })

    history: List[List[dict]] = []
    for fi in range(total_frames):
        t = fi * dt
        snap: List[dict] = []
        for s in state:
            if not s["triggered"] and t >= s["hit_time"]:
                dx = s["pos"][0] - sx
                dy = s["pos"][1] - sy
                d = max(0.35, math.hypot(dx, dy))
                nx, ny = dx / d, dy / d
                push = impulse_strength / (s["mass"] * (0.65 + 0.35 * d))
                s["vel"][0] += nx * push
                s["vel"][1] += ny * push
                s["vel"][2] += push * 0.58
                s["ang_vel"][0] += ny * push * 1.35
                s["ang_vel"][1] += -nx * push * 1.35
                s["ang_vel"][2] += push * 0.42
                s["triggered"] = True

            if s["triggered"] and not s["sleeping"]:
                s["vel"][2] -= gravity * dt
                s["pos"][0] += s["vel"][0] * dt
                s["pos"][1] += s["vel"][1] * dt
                s["pos"][2] += s["vel"][2] * dt
                s["rot"][0] += s["ang_vel"][0] * dt
                s["rot"][1] += s["ang_vel"][1] * dt
                s["rot"][2] += s["ang_vel"][2] * dt
                h_eff = _oriented_half_height(s["dims"], s["rot"])
                if s["pos"][2] < h_eff:
                    s["pos"][2] = h_eff
                    if s["vel"][2] < -0.45:
                        s["vel"][2] = -s["vel"][2] * 0.34
                    else:
                        s["vel"][2] = 0.0
                    # Coulomb ground friction & rotational damping
                    s["vel"][0] *= 0.76
                    s["vel"][1] *= 0.76
                    s["ang_vel"][0] *= 0.72
                    s["ang_vel"][1] *= 0.72
                    s["ang_vel"][2] *= 0.72
                    # Sleep once settled so resting debris never jitters
                    spd = math.hypot(s["vel"][0], s["vel"][1]) + abs(s["vel"][2])
                    ang = abs(s["ang_vel"][0]) + abs(s["ang_vel"][1]) + abs(s["ang_vel"][2])
                    if spd < 0.04 and ang < 0.08:
                        s["vel"] = [0.0, 0.0, 0.0]
                        s["ang_vel"] = [0.0, 0.0, 0.0]
                        s["sleeping"] = True
            snap.append({
                "name": s["name"],
                "pos": [round(v, 4) for v in s["pos"]],
                "rot": [round(v, 4) for v in s["rot"]],
                "dims": [round(v, 4) for v in s["dims"]],
                "radius": round(float(s["radius"]), 4),
            })
        history.append(snap)
    return history


def evaluate_energy_motes_v29(
    t: float,
    source_pos: Tuple[float, float, float],
    count: int = 10,
    pulse_time: float = 7.2,
) -> List[Tuple[float, float, float]]:
    """Return deterministic 3D world positions of glowing energy motes orbiting/rising from the source."""
    sx, sy, sz = source_pos
    pulse_age = max(0.0, t - pulse_time) if t >= pulse_time else 0.0
    spread = 0.48 + 1.85 * (1.0 - math.exp(-pulse_age * 1.6))
    pts: List[Tuple[float, float, float]] = []
    for i in range(count):
        ang = t * (0.9 + 0.14 * (i % 5)) + i * (math.tau / max(1, count))
        r = spread * (0.55 + 0.45 * math.sin(i * 2.1 + t * 1.3))
        z_bob = 0.25 * math.sin(t * 2.2 + i * 1.7) + 0.08 * (i % 4) + pulse_age * 0.22 * (1.0 if i % 2 == 0 else 0.5)
        pts.append((round(sx + math.cos(ang) * r, 4), round(sy + math.sin(ang) * r, 4), round(max(0.18, sz + z_bob), 4)))
    return pts


def composite_hybrid_vfx_v29(
    rgb: np.ndarray,
    t: float,
    pulse_time: float = 7.2,
    speed_lines_strength: float = 0.0,
) -> np.ndarray:
    """Apply subtle, CPU-fast post VFX (brief pulse flash & optional crisp radial speed lines)."""
    out = rgb
    pulse_age = t - pulse_time
    flash = 0.0
    if 0.0 <= pulse_age < 0.26:
        flash = 0.24 * math.exp(-pulse_age * 14.0) * _smooth(pulse_age / 0.03)

    if flash <= 0.004 and speed_lines_strength <= 0.01:
        return out

    arr = out.astype(np.float32)
    h, w, _ = arr.shape
    if flash > 0.004:
        tint = np.array([210.0, 240.0, 255.0], dtype=np.float32)
        arr = arr * (1.0 - flash) + tint * flash

    if speed_lines_strength > 0.01:
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        nx = (xx - w * 0.5) / (w * 0.5)
        ny = (yy - h * 0.5) / (h * 0.5)
        rad = np.sqrt(nx * nx + ny * ny)
        ang = np.arctan2(ny, nx)
        streaks = np.power(np.clip(np.sin(ang * 28.0 + t * 24.0), 0.0, 1.0), 10.0)
        edge_mask = np.clip((rad - 0.62) / 0.48, 0.0, 1.0)
        mask = (streaks * edge_mask * float(_clamp(speed_lines_strength, 0.0, 0.45)))[..., None]
        arr = arr * (1.0 - mask) + 255.0 * mask

    return np.clip(arr, 0, 255).astype(np.uint8)
