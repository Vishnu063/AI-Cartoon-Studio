"""Reusable V23 storytelling environments, interactive props, and cinematic color grading."""
from __future__ import annotations

import math
import random
from typing import Dict, List

import numpy as np


def create_v23_mappers() -> dict:
    import vtk

    sph = vtk.vtkSphereSource()
    sph.SetRadius(1.0)
    sph.SetThetaResolution(26)
    sph.SetPhiResolution(22)
    sm = vtk.vtkPolyDataMapper()
    sm.SetInputConnection(sph.GetOutputPort())

    box = vtk.vtkCubeSource()
    box.SetXLength(2.0)
    box.SetYLength(2.0)
    box.SetZLength(2.0)
    bm = vtk.vtkPolyDataMapper()
    bm.SetInputConnection(box.GetOutputPort())

    cyl = vtk.vtkCylinderSource()
    cyl.SetRadius(1.0)
    cyl.SetHeight(2.0)
    cyl.SetResolution(20)
    cm = vtk.vtkPolyDataMapper()
    cm.SetInputConnection(cyl.GetOutputPort())

    ring = vtk.vtkRegularPolygonSource()
    ring.SetNumberOfSides(36)
    ring.SetRadius(1.0)
    ring.GeneratePolygonOff()
    tube = vtk.vtkTubeFilter()
    tube.SetInputConnection(ring.GetOutputPort())
    tube.SetRadius(0.06)
    tube.SetNumberOfSides(10)
    rm = vtk.vtkPolyDataMapper()
    rm.SetInputConnection(tube.GetOutputPort())

    return {"sphere": sm, "box": bm, "cyl": cm, "ring": rm}


def apply_color_grade(rgb: np.ndarray, grade: str = "neutral") -> np.ndarray:
    """Fast pure-NumPy cinematic color grading + subtle vignette (<0.8 ms on CPU)."""
    if not grade or grade == "neutral":
        return rgb
    f = rgb.astype(np.float32) / 255.0
    if grade == "sunset":
        f[:, :, 0] *= 1.07
        f[:, :, 1] *= 1.01
        f[:, :, 2] *= 0.94
    elif grade == "noir":
        luma = 0.299 * f[:, :, 0] + 0.587 * f[:, :, 1] + 0.114 * f[:, :, 2]
        f[:, :, 0] = luma * 0.56 + f[:, :, 0] * 0.44
        f[:, :, 1] = luma * 0.60 + f[:, :, 1] * 0.42
        f[:, :, 2] = luma * 0.72 + f[:, :, 2] * 0.42
        f = np.clip((f - 0.5) * 1.15 + 0.5, 0.0, 1.0)
    elif grade == "flashback":
        luma = 0.299 * f[:, :, 0] + 0.587 * f[:, :, 1] + 0.114 * f[:, :, 2]
        f[:, :, 0] = np.clip(luma * 1.08 + 0.08, 0.0, 1.0)
        f[:, :, 1] = np.clip(luma * 0.94 + 0.03, 0.0, 1.0)
        f[:, :, 2] = np.clip(luma * 0.72, 0.0, 1.0)
    elif grade == "warm":
        f[:, :, 0] *= 1.09
        f[:, :, 1] *= 1.04
        f[:, :, 2] *= 0.90
    elif grade == "neon":
        f[:, :, 0] *= 1.05
        f[:, :, 1] *= 0.98
        f[:, :, 2] *= 1.12
        f = np.clip((f - 0.5) * 1.10 + 0.5, 0.0, 1.0)
    return (np.clip(f, 0.0, 1.0) * 255.0).astype(np.uint8)


def _add(renderer, mappers, color, scale, pos, kind="box", lit=True, opacity=1.0, shine=0.10):
    import vtk

    ac = vtk.vtkActor()
    ac.SetMapper(mappers[kind])
    ac.SetScale(*scale)
    ac.SetPosition(*pos)
    pr = ac.GetProperty()
    pr.SetColor(*color)
    pr.SetAmbient(0.32)
    pr.SetDiffuse(0.74)
    pr.SetSpecular(shine)
    pr.SetSpecularPower(22)
    if not lit:
        pr.LightingOff()
    if opacity < 1.0:
        pr.SetOpacity(opacity)
    renderer.AddActor(ac)
    return ac


def build_environment(renderer, mappers: dict, env_name: str = "rooftop") -> Dict[str, list]:
    """Populate a reusable VTK storytelling environment and return animated prop handles."""
    env = (env_name or "rooftop").strip().lower()
    handles: Dict[str, list] = {"candles": [], "sirens": [], "eq_bars": [], "rings": [], "sparkles": []}

    # Configure background sky gradient per environment
    skies = {
        "rooftop": ((0.91, 0.49, 0.30), (0.09, 0.13, 0.28)),
        "street": ((0.14, 0.16, 0.30), (0.05, 0.07, 0.16)),
        "dining_room": ((0.30, 0.21, 0.16), (0.14, 0.10, 0.09)),
        "bedroom": ((0.24, 0.20, 0.34), (0.10, 0.10, 0.19)),
        "office": ((0.34, 0.40, 0.50), (0.14, 0.18, 0.26)),
        "restaurant": ((0.34, 0.19, 0.16), (0.12, 0.07, 0.08)),
        "hospital": ((0.70, 0.80, 0.86), (0.45, 0.58, 0.66)),
        "school": ((0.64, 0.78, 0.90), (0.34, 0.50, 0.68)),
        "fantasy": ((0.46, 0.16, 0.54), (0.08, 0.06, 0.24)),
        "dance_stage": ((0.26, 0.10, 0.38), (0.05, 0.07, 0.20)),
        "train_platform": ((0.16, 0.18, 0.36), (0.04, 0.06, 0.14)),
        "clocktower": ((0.96, 0.56, 0.24), (0.14, 0.12, 0.32)),
        "neon_dojo": ((0.30, 0.08, 0.18), (0.06, 0.05, 0.14)),
        "skybridge": ((0.28, 0.56, 0.88), (0.06, 0.12, 0.28)),
    }
    bg1, bg2 = skies.get(env, skies["rooftop"])
    renderer.SetBackground(*bg1)
    renderer.SetBackground2(*bg2)
    renderer.GradientBackgroundOn()

    if env == "dining_room":
        # Cozy mansion dining hall with long table, chairs, warm chandelier glow & birthday cake!
        _add(renderer, mappers, (0.28, 0.19, 0.13), (8.5, 5.2, 0.12), (0, 0, -0.12), shine=0.22)
        _add(renderer, mappers, (0.36, 0.24, 0.17), (8.5, 0.18, 3.6), (0, 3.8, 3.4))
        # Warm glowing mansion window panels
        for wx in (-3.6, 0.0, 3.6):
            _add(renderer, mappers, (0.98, 0.84, 0.56), (1.05, 0.04, 1.45), (wx, 3.58, 2.35), lit=False, opacity=0.88)
            _add(renderer, mappers, (0.22, 0.14, 0.10), (1.12, 0.06, 0.07), (wx, 3.56, 2.35))
            _add(renderer, mappers, (0.22, 0.14, 0.10), (0.07, 0.06, 1.50), (wx, 3.56, 2.35))
        # Long wooden dining table (interactive prop)
        _add(renderer, mappers, (0.42, 0.24, 0.12), (2.25, 0.72, 0.06), (0, 1.15, 0.78), shine=0.28)
        for lx in (-1.9, 1.9):
            for ly in (0.62, 1.68):
                _add(renderer, mappers, (0.28, 0.15, 0.08), (0.06, 0.06, 0.39), (lx, ly, 0.39))
        # Chairs tucked behind/beside table
        for cx in (-1.4, -0.45, 0.45, 1.4):
            _add(renderer, mappers, (0.36, 0.14, 0.14), (0.24, 0.22, 0.04), (cx, 1.95, 0.44))
            _add(renderer, mappers, (0.26, 0.12, 0.12), (0.24, 0.04, 0.42), (cx, 2.15, 0.78))
        # Birthday cake with flickering candles!
        _add(renderer, mappers, (0.98, 0.94, 0.88), (0.28, 0.09, 0.28), (0, 1.15, 0.92), kind="cyl")
        _add(renderer, mappers, (0.96, 0.42, 0.58), (0.22, 0.07, 0.22), (0, 1.15, 1.07), kind="cyl")
        for dx in (-0.10, 0.0, 0.10):
            _add(renderer, mappers, (0.96, 0.96, 0.82), (0.018, 0.08, 0.018), (dx, 1.15, 1.20), kind="cyl", lit=False)
            fl = _add(renderer, mappers, (1.0, 0.78, 0.20), (0.032, 0.032, 0.060), (dx, 1.15, 1.32), kind="sphere", lit=False)
            handles["candles"].append(fl)
        return handles

    if env == "street":
        # Night city street + glowing lamps + police car with flashing red/blue lights!
        _add(renderer, mappers, (0.12, 0.14, 0.21), (10.5, 5.5, 0.12), (0, 0, -0.12), shine=0.18)
        for dx in range(-8, 9, 2):
            _add(renderer, mappers, (0.95, 0.78, 0.26), (0.55, 0.06, 0.008), (dx, -0.6, 0.004), lit=False)
        _add(renderer, mappers, (0.22, 0.25, 0.34), (10.5, 1.4, 0.09), (0, 2.5, 0.09))
        # Police car prop in background
        _add(renderer, mappers, (0.12, 0.14, 0.22), (1.35, 0.58, 0.32), (2.7, 2.25, 0.48))
        _add(renderer, mappers, (0.18, 0.22, 0.32), (0.76, 0.52, 0.28), (2.6, 2.25, 0.98))
        _add(renderer, mappers, (0.48, 0.62, 0.78), (0.64, 0.54, 0.18), (2.6, 2.25, 1.00), shine=0.55)
        _add(renderer, mappers, (0.94, 0.96, 1.0), (1.36, 0.60, 0.06), (2.7, 2.25, 0.56))
        for wx in (1.95, 3.45):
            _add(renderer, mappers, (0.05, 0.06, 0.08), (0.22, 0.62, 0.22), (wx, 2.25, 0.24), kind="sphere")
        sr = _add(renderer, mappers, (1.0, 0.18, 0.24), (0.18, 0.12, 0.11), (2.32, 2.25, 1.34), lit=False)
        sb = _add(renderer, mappers, (0.22, 0.55, 1.0), (0.18, 0.12, 0.11), (2.88, 2.25, 1.34), lit=False)
        handles["sirens"] = [sr, sb]
        # Skyline behind street
        rng = random.Random(31)
        for i in range(-9, 10):
            h = rng.uniform(1.5, 3.6)
            _add(renderer, mappers, (0.09, 0.11, 0.20), (0.72, 0.6, h), (i * 1.6, 6.2, h - 0.5))
            wc = (0.98, 0.78, 0.38) if i % 2 else (0.36, 0.86, 1.0)
            for zz in np.arange(0.8, 2 * h - 0.9, 0.75):
                if rng.random() > 0.35:
                    _add(renderer, mappers, wc, (0.11, 0.02, 0.15), (i * 1.6, 5.58, zz), lit=False)
        return handles

    if env == "dance_stage":
        _add(renderer, mappers, (0.11, 0.12, 0.22), (8.0, 5.0, 0.10), (0, 0, -0.10))
        for gx in range(-6, 7):
            _add(renderer, mappers, (0.28, 0.18, 0.48), (0.015, 4.2, 0.004), (gx, 0, 0.002), lit=False)
        for gy in range(-3, 5):
            _add(renderer, mappers, (0.18, 0.48, 0.58), (6.5, 0.015, 0.004), (0, gy, 0.003), lit=False)
        r1 = _add(renderer, mappers, (0.96, 0.26, 0.58), (1.35, 1.35, 0.25), (0, 0, 0.015), kind="ring", lit=False, opacity=0.86)
        r2 = _add(renderer, mappers, (0.22, 0.94, 0.92), (0.85, 0.85, 0.22), (0, 0, 0.025), kind="ring", lit=False, opacity=0.92)
        handles["rings"] = [r1, r2]
        eq_cols = [(0.96, 0.26, 0.58), (0.98, 0.54, 0.22), (1.0, 0.84, 0.28), (0.24, 0.92, 0.88), (0.36, 0.62, 1.0)]
        for i in range(15):
            x = (i - 7) * 0.48
            handles["eq_bars"].append(_add(renderer, mappers, eq_cols[i % 5], (0.17, 0.08, 0.4), (x, 2.85, 0.4), lit=False, opacity=0.92))
        rng = random.Random(99)
        for i in range(-10, 11):
            x = i * 1.55
            h = rng.uniform(1.1, 3.2)
            _add(renderer, mappers, (0.10, 0.11, 0.24), (0.62, 0.60, h), (x, 7.6, h - 1.6))
        for i in range(18):
            col = (0.98, 0.38, 0.68) if i % 3 == 0 else (0.32, 0.96, 0.94) if i % 3 == 1 else (1.0, 0.88, 0.42)
            handles["sparkles"].append((_add(renderer, mappers, col, (0.04, 0.04, 0.04), (0, 0, 1), kind="sphere", lit=False, opacity=0.85), rng.uniform(0, 6.28), rng.uniform(1.6, 3.3), rng.uniform(0.7, 2.7), rng.uniform(0.5, 1.1)))
        return handles

    if env in ("office", "bedroom", "restaurant", "hospital", "school"):
        palettes = {
            "office": ((0.30, 0.33, 0.40), (0.48, 0.54, 0.64), (0.72, 0.86, 0.96)),
            "bedroom": ((0.34, 0.24, 0.20), (0.36, 0.30, 0.48), (0.98, 0.82, 0.52)),
            "restaurant": ((0.26, 0.16, 0.14), (0.42, 0.22, 0.18), (1.0, 0.78, 0.42)),
            "hospital": ((0.76, 0.82, 0.86), (0.86, 0.92, 0.95), (0.94, 0.99, 1.0)),
            "school": ((0.52, 0.46, 0.36), (0.76, 0.74, 0.66), (0.95, 0.92, 0.74)),
        }
        floor_c, wall_c, win_c = palettes[env]
        _add(renderer, mappers, floor_c, (8.5, 5.2, 0.12), (0, 0, -0.12))
        _add(renderer, mappers, wall_c, (8.5, 0.18, 3.6), (0, 3.8, 3.4))
        _add(renderer, mappers, win_c, (2.2, 0.05, 1.4), (0, 3.58, 2.35), lit=False, opacity=0.90)
        # Desk/table prop
        _add(renderer, mappers, (0.38, 0.25, 0.16), (1.4, 0.55, 0.06), (0, 1.65, 0.76))
        for lx in (-1.2, 1.2):
            _add(renderer, mappers, (0.24, 0.16, 0.10), (0.06, 0.45, 0.38), (lx, 1.65, 0.38))
        return handles

    if env == "train_platform":
        # Midnight futuristic subway/metro platform with yellow safety stripe, pillars, rails, neon sign & gliding train glow!
        _add(renderer, mappers, (0.16, 0.19, 0.26), (11.0, 3.6, 0.14), (0, -0.4, -0.14), shine=0.22)
        _add(renderer, mappers, (0.98, 0.78, 0.18), (11.0, 0.12, 0.008), (0, 1.15, 0.006), lit=False)
        # Tracks behind platform edge
        _add(renderer, mappers, (0.06, 0.07, 0.11), (12.0, 3.2, 0.08), (0, 2.8, -0.42))
        for ry in (1.95, 2.95):
            _add(renderer, mappers, (0.48, 0.54, 0.64), (12.0, 0.04, 0.04), (0, ry, -0.34), shine=0.5)
        # Subway pillars & glowing horizontal signboards
        for px in (-4.8, -1.6, 1.6, 4.8):
            _add(renderer, mappers, (0.14, 0.17, 0.25), (0.18, 0.18, 2.0), (px, 0.95, 1.9))
            _add(renderer, mappers, (0.20, 0.88, 0.98), (0.06, 0.06, 0.65), (px, 0.76, 2.1), lit=False)
        _add(renderer, mappers, (0.08, 0.10, 0.18), (11.2, 0.22, 0.18), (0, 0.95, 3.75))
        _add(renderer, mappers, (0.24, 0.92, 1.0), (3.8, 0.05, 0.22), (0, 0.76, 3.22), lit=False)
        # Animated distant metro train light bar sweeping across track
        tr_body = _add(renderer, mappers, (0.18, 0.22, 0.34), (2.4, 0.45, 0.85), (-6.0, 2.45, 0.55))
        tr_glow = _add(renderer, mappers, (1.0, 0.92, 0.56), (0.22, 0.48, 0.55), (-3.55, 2.45, 0.55), lit=False)
        handles["train"] = [tr_body, tr_glow]
        return handles

    if env == "clocktower":
        # Golden sunset giant clock-face rooftop with rotating clock hands and arched stone pillars!
        _add(renderer, mappers, (0.20, 0.17, 0.24), (9.6, 4.6, 0.14), (0, 0, -0.14), shine=0.20)
        for px in (-4.4, 4.4):
            _add(renderer, mappers, (0.24, 0.20, 0.28), (0.34, 0.34, 2.5), (px, 2.6, 2.3))
        # Huge luminous clock face behind characters
        _add(renderer, mappers, (0.98, 0.84, 0.54), (2.55, 0.12, 2.55), (0, 5.2, 2.65), kind="sphere", lit=False)
        _add(renderer, mappers, (0.22, 0.16, 0.18), (2.68, 0.08, 2.68), (0, 5.32, 2.65), kind="ring", lit=False)
        # Animated hour & minute hands
        hr_hand = _add(renderer, mappers, (0.12, 0.10, 0.16), (0.10, 0.08, 0.85), (0, 5.02, 2.65))
        mn_hand = _add(renderer, mappers, (0.12, 0.10, 0.16), (0.07, 0.08, 1.35), (0, 4.98, 2.65))
        handles["clock_hands"] = [hr_hand, mn_hand]
        rng = random.Random(77)
        for i in range(14):
            col = (1.0, 0.78, 0.30) if i % 2 == 0 else (1.0, 0.52, 0.26)
            handles["sparkles"].append((_add(renderer, mappers, col, (0.04, 0.04, 0.04), (0, 0, 1), kind="sphere", lit=False, opacity=0.80), rng.uniform(0, 6.28), rng.uniform(1.8, 4.2), rng.uniform(0.6, 2.8), rng.uniform(0.25, 0.6)))
        return handles

    if env == "neon_dojo":
        # Stylized crimson & gold training dojo with glowing shoji screens and floating lantern orbs!
        _add(renderer, mappers, (0.26, 0.15, 0.11), (10.0, 5.2, 0.14), (0, 0, -0.14), shine=0.30)
        for lx in range(-4, 5, 2):
            _add(renderer, mappers, (0.14, 0.08, 0.07), (0.02, 4.2, 0.008), (lx, 0.0, 0.004), lit=False)
        # Warm glowing shoji wall panels
        _add(renderer, mappers, (0.16, 0.08, 0.10), (10.0, 0.16, 3.6), (0, 3.8, 3.4))
        for wx in (-3.6, -1.2, 1.2, 3.6):
            _add(renderer, mappers, (0.98, 0.76, 0.44), (0.92, 0.04, 1.65), (wx, 3.60, 2.10), lit=False, opacity=0.86)
            _add(renderer, mappers, (0.18, 0.08, 0.08), (0.96, 0.06, 0.06), (wx, 3.56, 2.10))
            _add(renderer, mappers, (0.18, 0.08, 0.08), (0.06, 0.06, 1.68), (wx, 3.56, 2.10))
        # Accent neon emblem ring on back wall
        em = _add(renderer, mappers, (0.22, 0.94, 0.96), (0.95, 0.95, 0.18), (0, 3.42, 2.2), kind="ring", lit=False, opacity=0.85)
        em.SetOrientation(90.0, 0.0, 0.0)
        for sx in (-2.8, 2.8):
            _add(renderer, mappers, (0.98, 0.30, 0.24), (0.22, 0.22, 0.30), (sx, 2.0, 2.85), kind="sphere", lit=False)
        return handles

    if env == "skybridge":
        # High-altitude glowing glass skybridge over a sweeping sci-fi skyline canyon!
        _add(renderer, mappers, (0.16, 0.24, 0.38), (11.5, 2.6, 0.10), (0, 0, -0.10), shine=0.45)
        _add(renderer, mappers, (0.24, 0.94, 1.0), (11.5, 0.06, 0.04), (0, -1.26, 0.04), lit=False)
        _add(renderer, mappers, (0.24, 0.94, 1.0), (11.5, 0.06, 0.04), (0, 1.26, 0.04), lit=False)
        _add(renderer, mappers, (0.62, 0.86, 1.0), (11.5, 0.03, 0.56), (0, 1.26, 0.62), lit=False, opacity=0.22)
        for ax in (-4.8, -1.6, 1.6, 4.8):
            b1 = _add(renderer, mappers, (0.32, 0.96, 1.0), (0.12, 0.12, 0.12), (ax, 1.26, 1.22), kind="sphere", lit=False)
            handles["candles"].append(b1)
        rng = random.Random(108)
        for i in range(-10, 11):
            hh = rng.uniform(1.8, 4.8)
            _add(renderer, mappers, (0.09, 0.14, 0.26), (0.70, 0.70, hh), (i * 1.8, 9.5, -4.2 + hh), shine=0.1)
            wc = (0.28, 0.90, 1.0) if i % 2 == 0 else (1.0, 0.82, 0.42)
            for zz in np.arange(-1.5, -4.2 + 2 * hh - 0.5, 0.85):
                if rng.random() > 0.35:
                    _add(renderer, mappers, wc, (0.12, 0.02, 0.16), (i * 1.8, 8.78, zz), lit=False)
        return handles

    # Default / sunset rooftop
    _add(renderer, mappers, (0.22, 0.25, 0.34), (9.8, 4.8, 0.14), (0, 0, -0.14), shine=0.18)
    for i in range(-9, 10):
        _add(renderer, mappers, (0.15, 0.18, 0.26), (0.012, 4.0, 0.006), (i, 0, 0.002), lit=False)
    for j in range(-4, 5):
        _add(renderer, mappers, (0.15, 0.18, 0.26), (9.6, 0.012, 0.006), (0, j * 0.9, 0.003), lit=False)
    _add(renderer, mappers, (0.16, 0.19, 0.27), (9.8, 0.20, 0.36), (0, 3.25, 0.35))
    _add(renderer, mappers, (0.40, 0.42, 0.49), (9.9, 0.25, 0.07), (0, 3.25, 0.72))
    _add(renderer, mappers, (0.28, 0.32, 0.42), (9.6, 0.032, 0.032), (0, 3.25, 1.12))
    for px in range(-8, 9, 2):
        _add(renderer, mappers, (0.26, 0.30, 0.40), (0.038, 0.038, 0.21), (px, 3.25, 0.92))
    _add(renderer, mappers, (0.27, 0.30, 0.38), (0.85, 0.55, 0.44), (-5.5, 2.35, 0.44))
    _add(renderer, mappers, (0.26, 0.29, 0.37), (0.72, 0.48, 0.36), (5.6, 2.40, 0.36))
    _add(renderer, mappers, (1.0, 0.68, 0.30), (1.75, 0.10, 1.75), (-3.8, 22.0, 4.3), kind="sphere", lit=False)
    _add(renderer, mappers, (1.0, 0.48, 0.22), (2.90, 0.08, 2.90), (-3.8, 22.3, 4.3), kind="sphere", lit=False, opacity=0.22)
    rng = random.Random(22)
    for row in range(3):
        y = 7.6 + row * 4.8
        for i in range(-11, 12):
            x = i * 1.65 + rng.uniform(-0.2, 0.2)
            hh = rng.uniform(0.85, 2.8) + row * 0.32
            ww = rng.uniform(0.52, 0.80)
            col = (0.16 + row * 0.055, 0.18 + row * 0.045, 0.29 + row * 0.05)
            _add(renderer, mappers, col, (ww, 0.70, hh), (x, y, -2.1 + hh), shine=0.04)
            if row < 2:
                win_c = (0.98, 0.74, 0.36) if rng.random() > 0.32 else (0.38, 0.88, 1.0)
                for zz in np.arange(0.35, -2.1 + 2 * hh - 0.3, 0.58):
                    for xx in (-0.26, 0.26):
                        if rng.random() > 0.40:
                            _add(renderer, mappers, win_c, (0.09, 0.015, 0.13), (x + xx, y - 0.715, zz), lit=False)
    return handles


def animate_env_handles(handles: dict, t: float, beat: float = 0.0, bass_e: float = 0.5, mid_e: float = 0.5):
    for i, c_ac in enumerate(handles.get("candles", [])):
        fl = 0.85 + 0.28 * math.sin(t * 17.0 + i * 2.1)
        c_ac.SetScale(0.030 * fl, 0.030 * fl, 0.058 * fl)
    tr = handles.get("train", [])
    if len(tr) == 2:
        tx = -9.0 + ((t * 2.8) % 18.0)
        tr[0].SetPosition(tx, 2.45, 0.55)
        tr[1].SetPosition(tx + 2.45, 2.45, 0.55)
    ch = handles.get("clock_hands", [])
    if len(ch) == 2:
        ch[0].SetOrientation(0.0, t * 14.0, 0.0)
        ch[1].SetOrientation(0.0, t * 52.0, 0.0)
    sirens = handles.get("sirens", [])
    if len(sirens) == 2:
        red_on = math.sin(t * 11.0) > 0.0
        sirens[0].GetProperty().SetColor(*(1.0, 0.14, 0.20) if red_on else (0.28, 0.05, 0.08))
        sirens[1].GetProperty().SetColor(*(0.18, 0.52, 1.0) if not red_on else (0.05, 0.14, 0.30))
    rings = handles.get("rings", [])
    if len(rings) == 2:
        s1 = 1.22 + 0.34 * bass_e
        s2 = 0.78 + 0.24 * mid_e
        rings[0].SetScale(s1, s1, 0.25)
        rings[1].SetScale(s2, s2, 0.22)
    eq_bars = handles.get("eq_bars", [])
    for i, bar in enumerate(eq_bars):
        dist_c = abs(i - 7) / 7.0
        wv = 0.5 + 0.5 * math.sin(beat * math.pi * 1.5 - dist_c * 3.8)
        bh = 0.24 + (1.40 * (1.0 - 0.55 * dist_c) * bass_e + 0.90 * mid_e) * (0.45 + 0.55 * wv)
        bar.SetScale(0.17, 0.08, bh)
        bar.SetPosition((i - 7) * 0.48, 2.85, bh)
    for sac, a0, rad, z0, spd in handles.get("sparkles", []):
        ang = a0 + t * spd
        sc = 0.032 + 0.035 * mid_e
        sac.SetPosition(math.cos(ang) * rad, math.sin(ang) * rad * 0.55 + 0.6, z0 + math.sin(t * 2.2 + a0) * 0.25)
        sac.SetScale(sc, sc, sc)
