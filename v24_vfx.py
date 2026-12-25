"""AI Cartoon Studio V24 — Cinematic Lighting Presets & Event-Driven Visual Effects.

Fast vectorized NumPy/Pillow overlays tailored for What If Hero storytelling on CPU:
- 7 lighting/color-grade presets (daylight, sunset, noir, warm, flashback, night, fantasy)
- Subtle cinematic vignette for foreground focus
- Atmospheric rain streaks (noir / train_platform / night)
- Drifting golden embers (clocktower / sunset / dojo)
- Event-driven radial speed lines (only during run / dodge / flying_kick!)
- Crisp 1-2 frame impact flash (only on real detected contact!)
- Subtle footstep / landing dust puffs
"""
from __future__ import annotations

import math
from typing import Dict, Optional

import numpy as np
from PIL import Image, ImageDraw

_VIGNETTE_CACHE: Dict[tuple, np.ndarray] = {}


def _get_vignette(h: int, w: int, strength: float = 0.28) -> np.ndarray:
    key = (h, w, round(strength, 2))
    if key in _VIGNETTE_CACHE:
        return _VIGNETTE_CACHE[key]
    yy, xx = np.ogrid[:h, :w]
    cy, cx = h * 0.5, w * 0.5
    ny = (yy - cy) / max(1.0, cy)
    nx = (xx - cx) / max(1.0, cx)
    r2 = nx * nx + ny * ny
    mask = np.clip(1.0 - strength * (r2 ** 1.25), 0.58, 1.0).astype(np.float32)
    mask = mask[:, :, None]
    _VIGNETTE_CACHE[key] = mask
    return mask


def apply_lighting_v24(rgb: np.ndarray, preset: str = "sunset") -> np.ndarray:
    """Apply cinematic color grading + subtle lens vignette."""
    h, w = rgb.shape[:2]
    f = rgb.astype(np.float32) / 255.0
    p = (preset or "sunset").lower()
    if p == "daylight":
        f[:, :, 0] *= 1.03; f[:, :, 1] *= 1.04; f[:, :, 2] *= 1.06
        vig = 0.14
    elif p == "sunset":
        f[:, :, 0] *= 1.09; f[:, :, 1] *= 1.01; f[:, :, 2] *= 0.92
        vig = 0.26
    elif p == "noir":
        luma = 0.299 * f[:, :, 0] + 0.587 * f[:, :, 1] + 0.114 * f[:, :, 2]
        f[:, :, 0] = luma * 0.52 + f[:, :, 0] * 0.48
        f[:, :, 1] = luma * 0.56 + f[:, :, 1] * 0.46
        f[:, :, 2] = luma * 0.72 + f[:, :, 2] * 0.44
        f = np.clip((f - 0.5) * 1.16 + 0.5, 0.0, 1.0)
        vig = 0.36
    elif p == "warm":
        f[:, :, 0] *= 1.10; f[:, :, 1] *= 1.04; f[:, :, 2] *= 0.89
        vig = 0.22
    elif p == "flashback":
        luma = 0.299 * f[:, :, 0] + 0.587 * f[:, :, 1] + 0.114 * f[:, :, 2]
        f[:, :, 0] = np.clip(luma * 1.08 + 0.08, 0.0, 1.0)
        f[:, :, 1] = np.clip(luma * 0.94 + 0.03, 0.0, 1.0)
        f[:, :, 2] = np.clip(luma * 0.72, 0.0, 1.0)
        vig = 0.34
    elif p in ("night", "neon"):
        f[:, :, 0] *= 0.96; f[:, :, 1] *= 1.00; f[:, :, 2] *= 1.14
        f = np.clip((f - 0.5) * 1.10 + 0.5, 0.0, 1.0)
        vig = 0.30
    elif p == "fantasy":
        f[:, :, 0] *= 1.08; f[:, :, 1] *= 0.95; f[:, :, 2] *= 1.12
        vig = 0.28
    else:
        vig = 0.18
    f *= _get_vignette(h, w, vig)
    return (np.clip(f, 0.0, 1.0) * 255.0).astype(np.uint8)


def apply_event_vfx_v24(
    rgb: np.ndarray,
    t: float,
    atmosphere: str = "none",
    speed_lines: bool = False,
    impact_flash: float = 0.0,
    dust_puff: float = 0.0,
) -> np.ndarray:
    """Layer crisp event-driven What If Hero VFX on top of the graded frame."""
    if atmosphere == "none" and not speed_lines and impact_flash <= 0.01 and dust_puff <= 0.01:
        return rgb
    im = Image.fromarray(rgb)
    dr = ImageDraw.Draw(im, "RGBA")
    w, h = im.size

    if atmosphere == "rain":
        for i in range(44):
            x = int(((i * 97 + t * 180) % (w + 120)) - 60)
            y = int(((i * 173 + t * 880) % (h + 100)) - 50)
            dr.line([(x, y), (x - 10, y + 34)], fill=(195, 228, 255, 76), width=1)
    elif atmosphere == "embers":
        for i in range(20):
            x = int(((i * 131 + math.sin(t * 1.4 + i) * 38 + t * 28) % (w + 40)) - 20)
            y = int((h - ((i * 89 + t * (48 + (i % 4) * 14)) % (h + 30))))
            r = 2 + (i % 2)
            dr.ellipse([x - r, y - r, x + r, y + r], fill=(255, 198, 86, 130))

    if speed_lines:
        cx, cy = w * 0.5, h * 0.5
        outer = math.hypot(cx, cy) * 1.05
        for i in range(24):
            ang = (i / 24.0) * math.tau + math.sin(t * 18.0 + i) * 0.06
            inner = outer * (0.58 + 0.14 * ((i * 7 + int(t * 12)) % 3))
            x0, y0 = cx + math.cos(ang) * inner, cy + math.sin(ang) * inner
            x1, y1 = cx + math.cos(ang) * outer, cy + math.sin(ang) * outer
            dr.line([(x0, y0), (x1, y1)], fill=(255, 255, 255, 128), width=2)

    if dust_puff > 0.02:
        a = int(105 * min(1.0, dust_puff))
        for dx, rr in ((-18, 12), (0, 18), (22, 13)):
            cx = int(w * 0.5 + dx * (1.2 - dust_puff * 0.4))
            cy = int(h * 0.80)
            dr.ellipse([cx - rr, cy - rr // 2, cx + rr, cy + rr // 2], fill=(228, 224, 214, a))

    if impact_flash > 0.02:
        dr.rectangle([0, 0, w, h], fill=(255, 248, 222, int(115 * min(1.0, impact_flash))))

    return np.asarray(im, dtype=np.uint8)
