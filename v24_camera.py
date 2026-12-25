"""AI Cartoon Studio V24 — Variable-Length Shot Timeline & Multi-Angle Cinematic Camera Director.

Decouples the scene timeline from camera shots so a single scene smoothly cuts across
wide establishing shots, 3/4 mediums, speaker close-ups, listener reaction cuts,
over-the-shoulder shots, low-angle hero shots, and impact whip-shakes!
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

import numpy as np

from v23_episode import lerp, smooth


def validate_shot_timeline(raw_shots: List[dict], duration: float) -> List[dict]:
    """Ensure camera shots are valid, strictly ordered (start < end), non-overlapping, and cover [0, duration]."""
    dur = max(0.5, float(duration))
    cleaned: List[dict] = []
    for sh in raw_shots or []:
        if not isinstance(sh, dict):
            continue
        s0 = max(0.0, min(dur, float(sh.get("start", 0.0))))
        s1 = max(0.0, min(dur, float(sh.get("end", 0.0))))
        if s1 - s0 < 0.08:
            continue
        ns = dict(sh)
        ns["start"] = round(s0, 3)
        ns["end"] = round(s1, 3)
        ns["type"] = str(ns.get("type", "wide_est"))
        cleaned.append(ns)
    if not cleaned:
        return [{"start": 0.0, "end": round(dur, 3), "type": "wide_est"}]
    cleaned.sort(key=lambda s: (s["start"], s["end"]))
    out: List[dict] = []
    cursor = 0.0
    for sh in cleaned:
        s0 = max(cursor, sh["start"])
        s1 = sh["end"]
        if s1 - s0 < 0.08:
            continue
        if s0 > cursor + 0.05:
            out.append({"start": round(cursor, 3), "end": round(s0, 3), "type": "medium_3q"})
        ns = dict(sh)
        ns["start"] = round(s0, 3)
        ns["end"] = round(s1, 3)
        out.append(ns)
        cursor = s1
    if not out:
        return [{"start": 0.0, "end": round(dur, 3), "type": "wide_est"}]
    out[0]["start"] = 0.0
    out[-1]["end"] = round(dur, 3)
    return out


def build_shot_timeline(scene: dict, duration: float, dialogue: List[dict], collisions: List[dict]) -> List[dict]:
    """Generate a validated story-driven sequence of variable-length shots (2-5s) for one scene."""
    if scene.get("shots"):
        return validate_shot_timeline(list(scene["shots"]), duration)

    mode = str(scene.get("camera_style", scene.get("camera", "auto")))
    shots: List[dict] = []

    if mode == "combat" or scene.get("combo"):
        cuts = [
            (0.0, 1.8, "wide_est"),
            (1.8, 4.4, "medium_3q"),
            (4.4, 6.2, "low_hero"),
            (6.2, 8.6, "closeup_speaker" if dialogue else "tracking"),
            (8.6, duration, "medium_3q"),
        ]
        for s0, s1, kind in cuts:
            if s0 < duration:
                shots.append({"start": s0, "end": min(duration, s1), "type": kind})
        return validate_shot_timeline(shots, duration)

    if dialogue and mode in ("dialogue", "auto"):
        cur = 0.0
        shots.append({"start": 0.0, "end": min(duration, max(1.4, float(dialogue[0]["start"]) - 0.15)), "type": "wide_est"})
        cur = shots[-1]["end"]
        for i, ev in enumerate(dialogue):
            st = max(cur, float(ev["start"]) - 0.12)
            en = min(duration, float(ev["start"]) + float(ev.get("actual_duration", 2.0)) + 0.25)
            if st - cur > 0.3:
                shots.append({"start": cur, "end": st, "type": "medium_3q"})
            if en - st > 2.4 and len(scene.get("cast", [])) >= 2:
                mid = st + (en - st) * 0.68
                shots.append({"start": st, "end": mid, "type": "closeup_speaker", "speaker": ev["speaker"]})
                shots.append({"start": mid, "end": en, "type": "reaction_listener", "speaker": ev["speaker"]})
            elif en - st > 0.12:
                shots.append({"start": st, "end": en, "type": "ots_left" if i % 2 == 0 else "closeup_speaker", "speaker": ev["speaker"]})
            cur = max(cur, en)
        if cur < duration:
            shots.append({"start": cur, "end": duration, "type": "wide_est"})
        return validate_shot_timeline(shots, duration)

    if mode == "low_hero":
        shots.append({"start": 0.0, "end": min(duration, 4.0), "type": "low_hero"})
        if duration > 4.0:
            shots.append({"start": 4.0, "end": duration, "type": "medium_3q"})
        return validate_shot_timeline(shots, duration)

    if mode == "dance":
        cuts = [
            (0.0, 3.5, "wide_est"),
            (3.5, 7.0, "low_hero"),
            (7.0, 10.5, "tracking"),
            (10.5, duration, "wide_est"),
        ]
        for s0, s1, kind in cuts:
            if s0 < duration:
                shots.append({"start": s0, "end": min(duration, s1), "type": kind})
        return validate_shot_timeline(shots, duration)

    return validate_shot_timeline([{"start": 0.0, "end": duration, "type": "tracking"}], duration)


def apply_v24_camera(cam, shots: List[dict], t: float, cp: List[dict], profiles: list, active_col: Optional[Tuple[float, dict]]):
    """Apply smooth, story-driven camera framing with controlled impact shake (no random zooming)."""
    shot = next((sh for sh in shots if sh["start"] <= t <= sh["end"]), shots[-1])
    stype = shot["type"]
    su = clamp_u = max(0.0, min(1.0, (t - shot["start"]) / max(1e-4, shot["end"] - shot["start"])))

    sh_x, sh_z = 0.0, 0.0
    if active_col and not active_col[1]["blocked"] and active_col[0] < 0.24:
        dt_s, col_s = active_col
        amp = (1.0 - dt_s / 0.24) * 0.12 * float(col_s.get("strength", 1.0))
        sh_x = math.sin(dt_s * 98.0) * amp
        sh_z = math.cos(dt_s * 124.0) * amp * 0.72

    mid_x = float(np.mean([float(p["hip"][0]) for p in cp]))
    sp_name = shot.get("speaker")
    sp_idx = next((i for i, pf in enumerate(profiles) if pf.id == sp_name), 0)
    ls_idx = (1 - sp_idx) if len(cp) >= 2 else sp_idx

    if stype == "closeup_speaker":
        hd = cp[sp_idx]["head"]
        sgn = 0.92 if sp_idx == 0 else -0.92
        cam.SetPosition(float(hd[0]) + sgn + sh_x, -2.42, float(hd[2]) + 0.05 + sh_z)
        cam.SetFocalPoint(float(hd[0]), float(hd[1]), float(hd[2]) - 0.06)
        cam.SetViewAngle(33.0)
    elif stype == "reaction_listener":
        hd = cp[ls_idx]["head"]
        sgn = 0.88 if ls_idx == 0 else -0.88
        cam.SetPosition(float(hd[0]) + sgn + sh_x, -2.55, float(hd[2]) + 0.06 + sh_z)
        cam.SetFocalPoint(float(hd[0]), float(hd[1]), float(hd[2]) - 0.06)
        cam.SetViewAngle(34.0)
    elif stype == "ots_left" and len(cp) >= 2:
        hd = cp[sp_idx]["head"]
        other = cp[ls_idx]["head"]
        sgn = -1.0 if float(other[0]) < float(hd[0]) else 1.0
        cam.SetPosition(float(other[0]) + sgn * 0.55 + sh_x, -2.95, float(other[2]) + 0.16 + sh_z)
        cam.SetFocalPoint(float(hd[0]), float(hd[1]), float(hd[2]) - 0.05)
        cam.SetViewAngle(35.0)
    elif stype == "low_hero":
        cam.SetPosition(lerp(mid_x - 0.9, mid_x + 0.35, smooth(su)) + sh_x, lerp(-5.6, -4.5, smooth(su)), lerp(0.92, 1.24, smooth(su)) + sh_z)
        cam.SetFocalPoint(mid_x, 0.1, 1.32)
        cam.SetViewAngle(37.0)
    elif stype == "medium_3q":
        cam.SetPosition(mid_x + 0.55 * math.sin(t * 0.65) + sh_x, -5.35, 1.62 + sh_z)
        cam.SetFocalPoint(mid_x, 0.1, 1.28)
        cam.SetViewAngle(36.0)
    elif stype == "tracking":
        cam.SetPosition(mid_x + 0.25 * math.sin(t * 0.4) + sh_x, -5.75, 1.72 + sh_z)
        cam.SetFocalPoint(mid_x, 0.2, 1.22)
        cam.SetViewAngle(37.0)
    else:  # wide_est
        cam.SetPosition(mid_x - 0.25 + 0.15 * math.sin(t * 0.3) + sh_x, -6.45, 1.92 + sh_z)
        cam.SetFocalPoint(mid_x, 0.25, 1.28)
        cam.SetViewAngle(38.0)
