"""AI Cartoon Studio V27 — Narration-Driven Pacing Compiler.

Targets What If reference pacing (~32 visual changes per 40.4s ≈ 1.25s avg shot):
- Establishing shots: 2.0-3.2s
- Action shots: 0.9-1.8s
- Reaction shots: 0.6-1.3s
- Normal storytelling shots: 1.0-2.4s
No dead air, no repetitive back-to-back identical camera modes, monotonic [0, duration].
"""
from __future__ import annotations

from typing import List, Optional

SHOT_CYCLE_STORY = ("medium_3q", "front_closeup", "dolly_in", "ots_left", "tracking", "low_hero", "side_profile", "orbit_slow")
SHOT_CYCLE_ACTION = ("low_hero", "tracking", "medium_3q", "side_profile", "dolly_in", "extreme_closeup")


def compile_narration_shots_v27(
    duration: float,
    dialogue: List[dict],
    cast_names: List[str],
    collisions: Optional[List[dict]] = None,
    target_avg_shot: float = 1.35,
) -> List[dict]:
    """Generate dynamic, non-repetitive, narration-aligned shot timeline covering [0, duration]."""
    duration = max(1.0, float(duration))
    default_sp = cast_names[0] if cast_names else "max"
    other_sp = cast_names[1] if len(cast_names) >= 2 else default_sp

    # Collect narrative beat timestamps: start, dialogue starts/mids/ends, collisions
    beats = [0.0, duration]
    beat_meta = {}
    for ev in dialogue:
        s = max(0.0, min(duration, float(ev.get("start", 0.0))))
        d = float(ev.get("actual_duration", ev.get("duration", 1.8)))
        e = max(s + 0.4, min(duration, s + d))
        sp = str(ev.get("speaker", default_sp))
        beats.append(s)
        beat_meta[round(s, 2)] = ("dialogue", sp)
        if e - s > 1.8:
            mid = 0.5 * (s + e)
            beats.append(mid)
            beat_meta[round(mid, 2)] = ("reaction", other_sp if sp == default_sp else default_sp)
        beats.append(e)
        beat_meta[round(e, 2)] = ("reaction", other_sp if sp == default_sp else default_sp)

    for col in (collisions or []):
        ct = max(0.0, min(duration, float(col.get("time", 0.0))))
        beats.append(max(0.0, ct - 0.15))
        beat_meta[round(max(0.0, ct - 0.15), 2)] = ("action", default_sp)

    # Sort & merge beats that are too close (< 0.55s)
    beats = sorted(set(round(b, 3) for b in beats))
    merged = [beats[0]]
    for b in beats[1:]:
        if b - merged[-1] >= 0.55 or b == duration:
            merged.append(b)
    if len(merged) >= 3 and merged[-1] - merged[-2] < 0.50:
        merged.pop(-2)

    # Subdivide any long stretch (> 2.4s) to keep pacing lively (~1.25-1.6s avg)
    final_pts = [merged[0]]
    for nxt in merged[1:]:
        prev = final_pts[-1]
        span = nxt - prev
        if span > 2.35:
            chunks = max(2, int(round(span / target_avg_shot)))
            for k in range(1, chunks):
                final_pts.append(round(prev + span * (k / float(chunks)), 3))
        final_pts.append(nxt)

    shots: List[dict] = []
    last_type = None
    story_i = 0
    action_i = 0
    for idx in range(len(final_pts) - 1):
        s0, s1 = final_pts[idx], final_pts[idx + 1]
        if s1 - s0 < 0.05:
            continue
        kind, sp = beat_meta.get(round(s0, 2), ("story", default_sp))
        if idx == 0:
            stype = "wide_est"
        elif kind == "action":
            stype = SHOT_CYCLE_ACTION[action_i % len(SHOT_CYCLE_ACTION)]
            action_i += 1
        elif kind == "reaction":
            stype = "reaction_listener" if last_type != "reaction_listener" else "ots_left"
        elif kind == "dialogue":
            stype = "front_closeup" if last_type != "front_closeup" else "dolly_in"
        else:
            stype = SHOT_CYCLE_STORY[story_i % len(SHOT_CYCLE_STORY)]
            story_i += 1
        if stype == last_type:
            stype = SHOT_CYCLE_STORY[(story_i + 1) % len(SHOT_CYCLE_STORY)]
            story_i += 1
        last_type = stype
        shots.append({"start": round(s0, 3), "end": round(s1, 3), "type": stype, "speaker": sp})

    if shots:
        shots[0]["start"] = 0.0
        shots[-1]["end"] = round(duration, 3)
    return shots
