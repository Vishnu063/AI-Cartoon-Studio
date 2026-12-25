"""AI Cartoon Studio V30 — Natural-Language Story-to-Animation Engine.

Converts plain-English story prompts OR external structured story JSON into a validated
production timeline without requiring any local LLM or paid API:
- Detects characters, environments, actions, emotions, dialogue/narration, props, SFX, cameras.
- Computes variable action durations based on natural motion speed & dialogue length
  (never forces every scene to have the same fixed duration!).
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List, Optional

ENV_KEYWORDS: Dict[str, tuple] = {
    "railway_yard": ("rail", "train", "track", "yard", "station", "locomotive"),
    "rooftop": ("roof", "rooftop", "skyline", "ledge", "city above", "terrace"),
    "street": ("street", "road", "city", "alley", "sidewalk", "crosswalk"),
    "school": ("school", "classroom", "hallway", "locker", "desk", "corridor"),
    "bedroom": ("bedroom", "room", "bed", "desk lamp", "window", "home"),
}

ACTION_PATTERNS: List[tuple] = [
    ("sprint",      ("sprint", "bolt", "dash", "full speed", "racing")),
    ("run",         ("run", "chase", "escape", "flee", "jog", "hurry")),
    ("turn_around", ("turn around", "turns around", "spins around", "looks back", "turns back")),
    ("jump",        ("jump", "leap", "vault", "hop")),
    ("punch",       ("punch", "strikes", "hits", "swing")),
    ("kick",        ("kick", "sweeps")),
    ("block",       ("block", "brace", "shield", "defend", "guard")),
    ("dodge",       ("dodge", "duck", "evade", "sidestep")),
    ("fall",        ("fall", "stumble", "trip", "collapse")),
    ("point",       ("point", "points")),
    ("wave",        ("wave", "waves", "greet")),
    ("sit",         ("sit", "sits")),
    ("stand",       ("stand", "stands", "gets up")),
    ("pick_up",     ("pick up", "grabs", "lifts")),
    ("walk",        ("walk", "walks", "stroll", "steps", "approaches", "heads")),
    ("idle",        ("wait", "waits", "looks", "watches", "pauses", "listens", "breathes")),
]

BASE_ACTION_DURATION: Dict[str, float] = {
    "walk": 3.2,
    "run": 2.6,
    "sprint": 2.4,
    "turn_around": 0.7,
    "jump": 1.1,
    "punch": 0.8,
    "kick": 0.9,
    "block": 1.4,
    "dodge": 0.9,
    "fall": 1.3,
    "point": 1.5,
    "wave": 1.6,
    "sit": 2.0,
    "stand": 1.5,
    "pick_up": 1.4,
    "idle": 2.2,
}

EMOTION_KEYWORDS: Dict[str, tuple] = {
    "fear": ("scared", "afraid", "terrified", "panic", "blowing", "danger"),
    "anger": ("angry", "furious", "rage", "glare", "shout", "too late"),
    "surprise": ("wait", "what", "whoa", "suddenly", "glowing", "shock"),
    "happiness": ("happy", "smile", "laugh", "win", "finally", "celebrate"),
    "sadness": ("sad", "cry", "lost", "alone", "sorry"),
    "determination": ("ready", "stop", "fight", "run", "focus", "shut it down"),
}

SFX_KEYWORDS: Dict[str, tuple] = {
    "energy_pulse": ("glow", "pulse", "core", "boom", "blast", "explod", "blowing"),
    "footstep": ("walk", "run", "sprint", "step"),
    "impact": ("punch", "kick", "hit", "block", "crash"),
    "whoosh": ("dodge", "jump", "leap", "dash"),
}


def _detect_environment(text: str, default: str = "railway_yard") -> str:
    low = text.lower()
    for env, kws in ENV_KEYWORDS.items():
        if any(k in low for k in kws):
            return env
    return default


def _detect_action(sentence: str) -> str:
    low = sentence.lower()
    for act, kws in ACTION_PATTERNS:
        if any(k in low for k in kws):
            return act
    return "idle"


def _detect_emotion(sentence: str) -> str:
    low = sentence.lower()
    for emo, kws in EMOTION_KEYWORDS.items():
        if any(k in low for k in kws):
            return emo
    return "determination"


def _detect_sfx(sentence: str) -> List[str]:
    low = sentence.lower()
    hits = []
    for sfx, kws in SFX_KEYWORDS.items():
        if any(k in low for k in kws):
            hits.append(sfx)
    return hits


def _choose_camera(act: str, speaker_idx: int, has_dialogue: bool) -> str:
    if act in ("sprint", "run"):
        return "escape_wide"
    if act == "walk":
        return "low_angle_track"
    if act in ("punch", "kick", "block", "dodge"):
        return "wide_est"
    if has_dialogue and act in ("idle", "turn_around", "point", "wave"):
        return "reaction_closeup"
    return "wide_est"


def compile_story_to_scene(
    story_input: str | Path,
    characters: Optional[List[str]] = None,
    scene_id: str = "v30_story",
) -> dict:
    """Compile natural-language story text OR structured story JSON into a validated V30 scene dict."""
    p = Path(story_input)
    if p.is_file():
        raw = p.read_text(encoding="utf-8").strip()
        if p.suffix.lower() == ".json":
            data = json.loads(raw)
            validate_story_scene(data)
            return data
    else:
        raw = str(story_input).strip()
        if raw.startswith("{"):
            data = json.loads(raw)
            validate_story_scene(data)
            return data

    cast_names = list(characters) if characters else ["max"]
    env = _detect_environment(raw)
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", raw) if s.strip()]
    if not sentences:
        raise ValueError("Story text is empty.")

    t_cur = 0.0
    timelines: Dict[str, List[dict]] = {n: [] for n in cast_names}
    dialogue: List[dict] = []
    shots: List[dict] = []
    sfx_cues: List[dict] = []
    pulse_time: Optional[float] = None

    # Preserve the last explicitly identified actor across unnamed beats.
    sp_name = cast_names[0]
    for sent in sentences:
        action_text = re.sub(r'"[^"]*"', "", sent)
        mentions = []
        for name in cast_names:
            match = re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", action_text, re.IGNORECASE)
            if match:
                mentions.append((match.start(), name))
        if mentions:
            sp_name = min(mentions)[1]
        sp_idx = cast_names.index(sp_name)
        act = _detect_action(action_text)
        emo = _detect_emotion(sent)
        # Extract quoted dialogue if present, otherwise treat as narration
        q_match = re.search(r'"([^"]+)"', sent)
        spoken = q_match.group(1) if q_match else sent
        est_speech = max(1.0, len(spoken.split()) / 2.6)
        dur = max(BASE_ACTION_DURATION.get(act, 2.0), est_speech + 0.35)
        if act == "turn_around":
            dur = max(0.65, min(1.0, dur))
        t_end = round(t_cur + dur, 3)

        seg: dict = {"action": act, "start": round(t_cur, 3), "end": t_end, "emotion": emo}
        if act == "turn_around":
            seg["angle"] = 3.14159
        timelines[sp_name].append(seg)
        # Non-active cast idles naturally during this beat
        for other in cast_names:
            if other != sp_name:
                timelines[other].append({"action": "idle", "start": round(t_cur, 3), "end": t_end})

        dialogue.append({"speaker": sp_name, "start": round(t_cur + 0.15, 3), "text": spoken})
        shots.append({"start": round(t_cur, 3), "end": t_end, "type": _choose_camera(act, sp_idx, True), "speaker": sp_name})
        for sfx in _detect_sfx(sent):
            sfx_cues.append({"sfx": sfx, "time": round(t_cur + 0.2, 3)})
            if sfx == "energy_pulse" and pulse_time is None:
                pulse_time = round(t_cur + 0.3, 3)
        t_cur = t_end

    cast_entries = []
    for ci, name in enumerate(cast_names):
        cast_entries.append({
            "name": name,
            "x": -3.2 if ci == 0 else 1.8,
            "y": 0.0,
            "yaw": 0.0 if ci == 0 else 3.14159,
            "expression": "determination",
            "timeline": timelines[name],
        })

    scene: dict = {
        "id": scene_id,
        "environment": env,
        "grade": "sunset" if env in ("railway_yard", "rooftop", "street") else "day",
        "mood": "epic",
        "duration": round(t_cur, 3),
        "cast": cast_entries,
        "dialogue": dialogue,
        "shots": shots,
        "sfx_cues": sfx_cues,
    }
    if pulse_time is not None:
        scene["vfx"] = {
            "source_pos": [2.9, 0.0, 0.92],
            "discover_time": max(0.5, round(pulse_time - 1.5, 3)),
            "pulse_time": pulse_time,
        }
    validate_story_scene(scene)
    return scene


def validate_story_scene(scene: dict) -> None:
    """Validate structured V30 scene JSON before rendering."""
    if not isinstance(scene, dict):
        raise ValueError("Scene must be a JSON object.")
    dur = float(scene.get("duration", 0.0))
    if dur <= 0.0:
        raise ValueError("Scene duration must be > 0.")
    cast = scene.get("cast", [])
    if not cast:
        raise ValueError("Scene must include at least one character in 'cast'.")
    for c in cast:
        if "name" not in c:
            raise ValueError("Each cast entry must have a 'name'.")
        tl = c.get("timeline", [])
        if not tl:
            continue
        for seg in tl:
            if float(seg["end"]) <= float(seg["start"]):
                raise ValueError(f"Invalid timeline segment duration for {c['name']}: {seg}")
    for sh in scene.get("shots", []):
        if float(sh["end"]) <= float(sh["start"]):
            raise ValueError(f"Invalid shot timing: {sh}")
