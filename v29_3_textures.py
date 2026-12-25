"""AI Cartoon Studio V29.3 — Fast Cached Seamless Tile Texture Generator.

Replaces expensive live 6-octave 3D ShaderNodeTexNoise + Bump evaluations (the main
bottleneck under Mesa llvmpipe CPU OpenGL) with cached seamless 256x256/512x512 PNG
textures generated once in <0.1s with NumPy + Pillow. Preserves rich tactile detail
on both environments and cel-shaded character fabrics!
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, Tuple

import numpy as np
from PIL import Image


def _smooth_noise_tile(h: int, w: int, grid: int, seed: int) -> np.ndarray:
    """Periodic bilinear value noise tile in [0, 1] for seamless wrapping."""
    rng = np.random.default_rng(seed)
    coarse = rng.random((grid, grid), dtype=np.float32)
    yy = np.linspace(0, grid, h, endpoint=False, dtype=np.float32)
    xx = np.linspace(0, grid, w, endpoint=False, dtype=np.float32)
    y0 = np.floor(yy).astype(np.int32) % grid
    x0 = np.floor(xx).astype(np.int32) % grid
    y1 = (y0 + 1) % grid
    x1 = (x0 + 1) % grid
    fy = (yy - np.floor(yy))[:, None]
    fx = (xx - np.floor(xx))[None, :]
    fy = fy * fy * (3.0 - 2.0 * fy)
    fx = fx * fx * (3.0 - 2.0 * fx)
    v00 = coarse[y0[:, None], x0[None, :]]
    v10 = coarse[y0[:, None], x1[None, :]]
    v01 = coarse[y1[:, None], x0[None, :]]
    v11 = coarse[y1[:, None], x1[None, :]]
    return (v00 * (1 - fx) + v10 * fx) * (1 - fy) + (v01 * (1 - fx) + v11 * fx) * fy


def _make_tile_rgb(base_rgb: Tuple[float, float, float], kind: str, size: int = 256, seed: int = 293) -> np.ndarray:
    n1 = _smooth_noise_tile(size, size, 8, seed)
    n2 = _smooth_noise_tile(size, size, 24, seed + 17)
    n3 = _smooth_noise_tile(size, size, 64, seed + 41)
    if kind == "fabric":
        # Subtle woven diagonal twill + fine fiber noise (preserves cel readability!)
        yy, xx = np.mgrid[0:size, 0:size]
        weave = 0.5 + 0.5 * np.sin((xx + yy) * (2.0 * np.pi / 8.0))
        mod = 0.90 + 0.14 * (0.55 * n2 + 0.25 * n3 + 0.20 * weave)
    elif kind == "wood":
        yy, xx = np.mgrid[0:size, 0:size]
        grain = 0.5 + 0.5 * np.sin((yy * 0.22) + n1 * 7.5)
        mod = 0.78 + 0.34 * (0.65 * grain + 0.35 * n2)
    elif kind == "gravel":
        mod = 0.70 + 0.52 * (0.30 * n1 + 0.35 * n2 + 0.35 * n3)
    elif kind == "rust":
        mod = 0.74 + 0.44 * (0.50 * n1 + 0.35 * n2 + 0.15 * n3)
    elif kind == "asphalt":
        mod = 0.80 + 0.34 * (0.25 * n1 + 0.35 * n2 + 0.40 * n3)
    else:  # concrete / plaster / terrazzo
        mod = 0.84 + 0.26 * (0.45 * n1 + 0.35 * n2 + 0.20 * n3)

    base = np.array(base_rgb, dtype=np.float32)[None, None, :] * 255.0
    rgb = np.clip(base * mod[..., None], 0.0, 255.0).astype(np.uint8)
    return rgb


def ensure_texture_cache_v29_3(cache_dir: Path) -> Dict[str, str]:
    """Generate and cache seamless PNG textures; returns {key: absolute_path}."""
    tex_dir = Path(cache_dir)
    tex_dir.mkdir(parents=True, exist_ok=True)
    specs = {
        "fabric_white": ((0.96, 0.96, 0.96), "fabric", 256, 101),
        "gravel":       ((0.26, 0.23, 0.20), "gravel", 256, 102),
        "wood_tie":     ((0.25, 0.17, 0.11), "wood",   256, 103),
        "rust_orange":  ((0.40, 0.20, 0.13), "rust",   256, 104),
        "rust_teal":    ((0.22, 0.34, 0.36), "rust",   256, 105),
        "concrete":     ((0.36, 0.35, 0.34), "concrete", 256, 106),
        "asphalt":      ((0.16, 0.18, 0.22), "asphalt", 256, 107),
        "terrazzo":     ((0.64, 0.62, 0.58), "concrete", 256, 108),
    }
    paths: Dict[str, str] = {}
    for key, (rgb, kind, sz, seed) in specs.items():
        fp = tex_dir / f"v29_3_{key}.png"
        if not fp.is_file() or fp.stat().st_size < 256:
            Image.fromarray(_make_tile_rgb(rgb, kind, sz, seed)).save(fp)
        paths[key] = str(fp.resolve())
    return paths
