"""V23 Hybrid Illustrated 2D & Intelligent Image-to-Animation pipeline.

Supports:
- Automatic plain-background segmentation (flood-fill matte) + alpha trim
- Proportion-based automatic joint detection (with manual override support)
- Independent articulated 2D cutout animation (torso sway/breathing, head nod/tilt,
  arm wave/talk gesture, leg step cycle, blink, speech-driven mouth deformation)
- Multi-plane depth parallax over uploaded illustrated backgrounds + foreground props
- Honest documentation: a flattened image does NOT contain hidden limbs or occluded backdrops.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from v23_environments import apply_color_grade


def segment_character_rgba(img: Image.Image, tolerance: int = 40) -> Tuple[Image.Image, dict]:
    """Remove flat edge-connected background colors and trim tightly to character bounds.

    Returns (rgba_cutout, metadata_report). Does not hallucinate hidden rear pixels.
    """
    rgba = img.convert("RGBA")
    arr = np.asarray(rgba, dtype=np.uint8).copy()
    h, w = arr.shape[:2]

    # Sample corners to estimate flat background color
    corners = np.array([arr[0, 0, :3], arr[0, w - 1, :3], arr[h - 1, 0, :3], arr[h - 1, w - 1, :3]], dtype=np.float32)
    alpha_min = int(arr[:, :, 3].min())
    removed = False
    if alpha_min >= 250:
        bg_med = np.median(corners, axis=0)
        diff = np.max(np.abs(arr[:, :, :3].astype(np.float32) - bg_med[None, None, :]), axis=2)
        is_bg = diff <= tolerance
        # Flood fill strictly from edges so interior matching colors stay intact
        seen = np.zeros((h, w), dtype=bool)
        stack = []
        for x in range(w):
            if is_bg[0, x]: stack.append((0, x)); seen[0, x] = True
            if is_bg[h - 1, x]: stack.append((h - 1, x)); seen[h - 1, x] = True
        for y in range(h):
            if is_bg[y, 0]: stack.append((y, 0)); seen[y, 0] = True
            if is_bg[y, w - 1]: stack.append((y, w - 1)); seen[y, w - 1] = True
        while stack:
            cy, cx = stack.pop()
            arr[cy, cx, 3] = 0
            for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                if 0 <= ny < h and 0 <= nx < w and not seen[ny, nx] and is_bg[ny, nx]:
                    seen[ny, nx] = True
                    stack.append((ny, nx))
        removed = True

    # Trim to opaque bbox
    ys, xs = np.where(arr[:, :, 3] > 20)
    if len(xs) > 0:
        x0, x1 = max(0, int(xs.min()) - 2), min(w, int(xs.max()) + 3)
        y0, y1 = max(0, int(ys.min()) - 2), min(h, int(ys.max()) + 3)
        arr = arr[y0:y1, x0:x1]

    out = Image.fromarray(arr, mode="RGBA")
    return out, {
        "width": out.width,
        "height": out.height,
        "background_removed": removed,
        "note": "Edge flood-fill matte only; hidden limbs and occluded backgrounds are not inferred from a flattened image.",
    }


def detect_joints_auto(rgba: Image.Image, overrides: Optional[dict] = None) -> Dict[str, Tuple[float, float]]:
    """Heuristic proportion-based normalized joint detector (supports manual overrides)."""
    joints = {
        "head": (0.50, 0.16),
        "neck": (0.50, 0.34),
        "shoulder_l": (0.28, 0.40),
        "shoulder_r": (0.72, 0.40),
        "hip_l": (0.37, 0.66),
        "hip_r": (0.63, 0.66),
        "mouth": (0.50, 0.27),
        "eyes": (0.50, 0.18),
    }
    if overrides:
        for k, v in overrides.items():
            if k in joints and isinstance(v, (list, tuple)) and len(v) == 2:
                joints[k] = (float(v[0]), float(v[1]))
    return joints


def _slice_cutout(rgba: Image.Image, joints: dict, separate_parts: Optional[Dict[str, Image.Image]] = None) -> dict:
    """Slice a trimmed RGBA character into articulated overlapping layers (head, torso, arms, legs).

    If separate_parts is supplied (dict mapping part name -> RGBA PIL Image), those clean layers
    are used directly instead of cropping from a flattened cutout.
    """
    w, h = rgba.size
    ny = int(h * joints["neck"][1])
    hy = int(h * ((joints["hip_l"][1] + joints["hip_r"][1]) * 0.5))
    sx_l = int(w * joints["shoulder_l"][0])
    sx_r = int(w * joints["shoulder_r"][0])
    hx_l = int(w * joints["hip_l"][0])
    hx_r = int(w * joints["hip_r"][0])

    # Slight vertical overlaps eliminate cracks during rotation
    head = rgba.crop((0, 0, w, min(h, ny + int(h * 0.04))))
    torso = rgba.crop((max(0, sx_l - int(w * 0.04)), max(0, ny - int(h * 0.02)), min(w, sx_r + int(w * 0.04)), min(h, hy + int(h * 0.05))))
    arm_l = rgba.crop((0, max(0, ny - int(h * 0.01)), min(w, sx_l + int(w * 0.08)), min(h, hy + int(h * 0.06))))
    arm_r = rgba.crop((max(0, sx_r - int(w * 0.08)), max(0, ny - int(h * 0.01)), w, min(h, hy + int(h * 0.06))))
    leg_l = rgba.crop((0, max(0, hy - int(h * 0.03)), int(w * 0.52), h))
    leg_r = rgba.crop((int(w * 0.48), max(0, hy - int(h * 0.03)), w, h))

    sliced = {
        "head": (head, (0, 0), (w * joints["head"][0], ny)),
        "torso": (torso, (max(0, sx_l - int(w * 0.04)), max(0, ny - int(h * 0.02))), (w * 0.5, hy)),
        "arm_l": (arm_l, (0, max(0, ny - int(h * 0.01))), (sx_l, ny + int(h * 0.05))),
        "arm_r": (arm_r, (max(0, sx_r - int(w * 0.08)), max(0, ny - int(h * 0.01))), (sx_r, ny + int(h * 0.05))),
        "leg_l": (leg_l, (0, max(0, hy - int(h * 0.03))), (hx_l, hy)),
        "leg_r": (leg_r, (int(w * 0.48), max(0, hy - int(h * 0.03))), (hx_r, hy)),
    }
    if separate_parts:
        for k, p_img in separate_parts.items():
            if k in sliced and p_img is not None:
                _, bxy, pxy = sliced[k]
                sliced[k] = (p_img.convert("RGBA").resize(sliced[k][0].size, Image.Resampling.BILINEAR), bxy, pxy)
    return sliced


def _paste_rotated(canvas: Image.Image, part: Image.Image, base_xy: Tuple[float, float], pivot_xy: Tuple[float, float], angle_deg: float, offset_xy: Tuple[float, float], scale: float):
    """Rotate a sliced cutout around its exact anatomical pivot and alpha-composite onto canvas."""
    if abs(angle_deg) < 0.05:
        pw = max(1, int(round(part.width * scale)))
        ph = max(1, int(round(part.height * scale)))
        rp = part.resize((pw, ph), Image.Resampling.BILINEAR)
        px = int(round(offset_xy[0] + base_xy[0] * scale))
        py = int(round(offset_xy[1] + base_xy[1] * scale))
        canvas.alpha_composite(rp, dest=(px, py))
        return

    # Pad symmetrically around pivot so rotation never clips the limb
    rel_px = pivot_xy[0] - base_xy[0]
    rel_py = pivot_xy[1] - base_xy[1]
    pad = int(max(part.width, part.height) * 0.65)
    padded = Image.new("RGBA", (part.width + pad * 2, part.height + pad * 2), (0, 0, 0, 0))
    padded.paste(part, (pad, pad))
    rot_center = (pad + rel_px, pad + rel_py)
    rot = padded.rotate(angle_deg, resample=Image.Resampling.BICUBIC, center=rot_center)
    rw = max(1, int(round(rot.width * scale)))
    rh = max(1, int(round(rot.height * scale)))
    rot_s = rot.resize((rw, rh), Image.Resampling.BILINEAR)
    dx = int(round(offset_xy[0] + (base_xy[0] - pad) * scale))
    dy = int(round(offset_xy[1] + (base_xy[1] - pad) * scale))
    canvas.alpha_composite(rot_s, dest=(dx, dy))


def create_sample_illustration_assets(out_dir: Path) -> Tuple[Path, Path]:
    """Generate original clean illustrated background + isolated character PNGs for the V23 image-animation benchmark."""
    out_dir.mkdir(parents=True, exist_ok=True)
    # 1. Illustrated layered background (warm sunset street café)
    bw, bh = 1600, 900
    bg = Image.new("RGB", (bw, bh), (28, 22, 48))
    d = ImageDraw.Draw(bg)
    for y in range(bh):
        u = y / float(bh)
        r = int(26 + 210 * max(0.0, 1.0 - abs(u - 0.56) * 2.1))
        g = int(20 + 115 * max(0.0, 1.0 - abs(u - 0.58) * 2.3))
        b = int(58 + 75 * (1.0 - u))
        d.line([(0, y), (bw, y)], fill=(min(255, r), min(255, g), min(255, b)))
    # Setting sun glow (shifted left for strong foreground silhouette separation)
    d.ellipse([320, 250, 620, 550], fill=(255, 196, 106))
    # Illustrated buildings
    for x, w, top, col in [
        (0, 260, 240, (24, 24, 46)), (240, 210, 310, (32, 28, 56)), (430, 180, 380, (42, 34, 62)),
        (980, 220, 350, (38, 32, 60)), (1190, 200, 280, (28, 26, 52)), (1380, 240, 200, (22, 22, 42)),
    ]:
        d.rectangle([x, top, x + w, 660], fill=col)
        for wy in range(top + 38, 630, 54):
            for wx in range(x + 28, x + w - 28, 44):
                if (wx + wy) % 3 != 0:
                    d.rectangle([wx, wy, wx + 22, wy + 30], fill=(255, 206, 118))
    # Cobble sidewalk & glowing streetlamp
    d.rectangle([0, 660, bw, bh], fill=(38, 36, 58))
    d.rectangle([0, 660, bw, 672], fill=(92, 86, 118))
    d.rectangle([1215, 250, 1230, 690], fill=(22, 24, 38))
    d.ellipse([1175, 205, 1270, 275], fill=(255, 224, 146))
    bg_p = out_dir / "sample_illustrated_bg.png"
    bg.save(bg_p)

    # 2. Clean isolated front-facing illustrated character cutout (transparent PNG)
    cw, ch = 520, 760
    ch_img = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    dc = ImageDraw.Draw(ch_img)
    # Legs (navy trousers)
    dc.rounded_rectangle([185, 480, 246, 680], radius=24, fill=(28, 42, 74, 255))
    dc.rounded_rectangle([274, 480, 335, 680], radius=24, fill=(28, 42, 74, 255))
    # White sneakers
    dc.rounded_rectangle([168, 665, 256, 725], radius=22, fill=(242, 246, 255, 255))
    dc.rounded_rectangle([264, 665, 352, 725], radius=22, fill=(242, 246, 255, 255))
    dc.rounded_rectangle([168, 706, 256, 726], radius=8, fill=(235, 178, 42, 255))
    dc.rounded_rectangle([264, 706, 352, 726], radius=8, fill=(235, 178, 42, 255))
    # Arms (mustard hoodie sleeves + black rounded hands)
    dc.rounded_rectangle([96, 290, 168, 490], radius=28, fill=(232, 172, 34, 255))
    dc.rounded_rectangle([352, 290, 424, 490], radius=28, fill=(232, 172, 34, 255))
    dc.ellipse([96, 466, 166, 536], fill=(16, 18, 28, 255))
    dc.ellipse([354, 466, 424, 536], fill=(16, 18, 28, 255))
    # Torso (mustard hoodie + pocket + drawstrings)
    dc.rounded_rectangle([156, 275, 364, 505], radius=48, fill=(238, 180, 38, 255))
    dc.rounded_rectangle([196, 388, 324, 468], radius=16, fill=(198, 140, 24, 255))
    dc.line([(234, 286), (234, 372)], fill=(250, 250, 255, 255), width=8)
    dc.line([(286, 286), (286, 372)], fill=(250, 250, 255, 255), width=8)
    # Glossy black head + expressive eyes/brows/mouth
    dc.ellipse([136, 48, 384, 292], fill=(14, 16, 26, 255))
    dc.ellipse([180, 112, 248, 196], fill=(252, 253, 255, 255))
    dc.ellipse([272, 112, 340, 196], fill=(252, 253, 255, 255))
    dc.ellipse([206, 134, 236, 174], fill=(14, 16, 26, 255))
    dc.ellipse([292, 134, 322, 174], fill=(14, 16, 26, 255))
    dc.ellipse([212, 138, 224, 152], fill=(255, 255, 255, 255))
    dc.ellipse([298, 138, 310, 152], fill=(255, 255, 255, 255))
    dc.line([(182, 96), (244, 102)], fill=(252, 253, 255, 255), width=11)
    dc.line([(276, 102), (338, 96)], fill=(252, 253, 255, 255), width=11)
    dc.rounded_rectangle([232, 224, 288, 242], radius=8, fill=(252, 253, 255, 255))
    ch_p = out_dir / "sample_character_cutout.png"
    ch_img.save(ch_p)
    return bg_p, ch_p


def render_hybrid_2d_frame(
    bg_img: Image.Image,
    parts: dict,
    joints: dict,
    char_size: Tuple[int, int],
    w: int,
    h: int,
    t: float,
    u: float,
    action: str = "walk",
    mouth_open: float = 0.0,
    grade: str = "neutral",
    caption: str = "",
) -> np.ndarray:
    """Render one frame of genuine articulated 2D cutout animation over a parallax illustrated background."""
    # Depth-based camera parallax on background (overscaled slightly so edges never show)
    bg_scale = max(w / bg_img.width, h / bg_img.height) * (1.06 + 0.05 * math.sin(u * math.pi * 0.5))
    bw, bh = int(bg_img.width * bg_scale), int(bg_img.height * bg_scale)
    bg_r = bg_img.resize((bw, bh), Image.Resampling.BILINEAR)
    pan_x = int((bw - w) * (0.25 + 0.50 * u))
    pan_y = int((bh - h) * 0.5)
    frame = bg_r.crop((pan_x, pan_y, pan_x + w, pan_y + h)).convert("RGBA")

    # Articulated character motion (independent limbs, breathing, head tilt, walking/running stride!)
    cw, ch = char_size
    c_scale = (h * 0.64) / max(1, ch)
    walk_prog = u if action in ("walk", "approach", "run") else 0.5
    base_x = w * (0.24 + 0.46 * walk_prog) - cw * c_scale * 0.5
    freq = 9.0 if action == "run" else 6.0
    amp_b = 14.0 if action == "run" else 9.0 if action in ("walk", "approach") else 2.5
    breath = math.sin(t * 2.4) * 3.0
    bounce = abs(math.sin(t * freq)) * amp_b + breath * 0.4
    base_y = h * 0.90 - ch * c_scale - bounce

    # Ground contact shadow
    sh_draw = ImageDraw.Draw(frame, "RGBA")
    scx = base_x + cw * c_scale * 0.5
    sh_w = cw * c_scale * 0.42 * max(0.75, 1.0 - max(0.0, bounce) * 0.008)
    sh_draw.ellipse([scx - sh_w, h * 0.875, scx + sh_w, h * 0.915], fill=(8, 10, 22, 115))

    swing = math.sin(t * freq) * (15.0 if action == "run" else 10.0 if action in ("walk", "approach") else 2.6)
    wave_ang = 26.0 + math.sin(t * 7.5) * 14.0 if action in ("wave", "talk") else -swing * 0.85
    head_ang = math.sin(t * 2.8) * (6.0 if action == "talk" else 4.2)
    torso_ang = math.sin(t * 3.0) * (2.6 if action == "run" else 1.8)

    off = (base_x, base_y)
    _paste_rotated(frame, *parts["leg_l"], swing * 0.9, off, c_scale)
    _paste_rotated(frame, *parts["leg_r"], -swing * 0.9, off, c_scale)
    _paste_rotated(frame, *parts["arm_l"], -abs(swing) * 0.45, off, c_scale)
    _paste_rotated(frame, *parts["torso"], torso_ang, off, c_scale)
    _paste_rotated(frame, *parts["arm_r"], wave_ang, off, c_scale)
    _paste_rotated(frame, *parts["head"], head_ang, off, c_scale)

    # Subtle natural blink bar across eyes every ~3.4 seconds
    b_phase = t % 3.4
    if 0.0 < b_phase < 0.13:
        ex = int(off[0] + cw * joints["eyes"][0] * c_scale)
        ey = int(off[1] + ch * joints["eyes"][1] * c_scale)
        ew = int(max(12, cw * 0.22 * c_scale))
        eh = int(max(3, ch * 0.022 * c_scale))
        bd = ImageDraw.Draw(frame, "RGBA")
        bd.rounded_rectangle([ex - ew, ey - eh, ex + ew, ey + eh], radius=max(2, eh // 2), fill=(16, 18, 28, 210))

    # Subtle animated mouth overlay for speech sync
    if mouth_open > 0.15:
        mx = int(off[0] + cw * joints["mouth"][0] * c_scale)
        my = int(off[1] + ch * joints["mouth"][1] * c_scale)
        mr = int(max(4, 14 * c_scale * (0.4 + mouth_open)))
        sh_draw = ImageDraw.Draw(frame, "RGBA")
        sh_draw.ellipse([mx - mr, my - mr * 0.7, mx + mr, my + mr * 0.8], fill=(22, 8, 14, 235), outline=(255, 255, 255, 240), width=2)

    # Subtle foreground drifting atmospheric dust motes (depth separation!)
    fd = ImageDraw.Draw(frame, "RGBA")
    for i in range(12):
        px = ((i * 173 + t * (24 + (i % 4) * 8)) % (w + 60)) - 30
        py = (i * 97 + math.sin(t * 1.4 + i) * 20) % (h * 0.86)
        r = 1 + (i % 2)
        fd.ellipse([px - r, py - r, px + r, py + r], fill=(255, 238, 186, 85))

    if caption:
        from PIL import ImageFont

        fp = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        font = ImageFont.truetype(fp, max(18, int(h * 0.044))) if Path(fp).exists() else ImageFont.load_default()
        tw = fd.textlength(caption, font=font)
        tx = (w - tw) * 0.5
        ty = h - int(h * 0.115)
        fd.rounded_rectangle([tx - 16, ty - 6, tx + tw + 16, ty + int(h * 0.062)], radius=10, fill=(8, 12, 24, 205))
        fd.text((tx, ty), caption, font=font, fill=(255, 224, 108, 255))

    rgb = np.asarray(frame.convert("RGB"), dtype=np.uint8)
    return apply_color_grade(rgb, grade)
