"""Background job manager for AI Cartoon Studio V23 Hybrid Cinema web studio.

Provides:
- capabilities(): profiles, environments, grades, modes, expressions, camera & quality presets, audio backend status
- compile_story(): validate & compile plain-text or JSON custom story into editable scenes
- inspect_cutout(): segment an uploaded character image + return trimmed preview data URL & editable normalized joints
- start_episode_render() / start_scene_preview(): background rendering with persistent asset-aware SHA-256 cache, progress, and cancellation
"""
from __future__ import annotations

import base64
import io
import re
import tempfile
import threading
import uuid
from pathlib import Path
from typing import Dict, List, Optional

from PIL import Image

import v22_audio
import v23_episode
import v23_hybrid
from v23_profiles import EXPRESSIONS_V23, PROFILES

_lock = threading.Lock()
_jobs: Dict[str, dict] = {}
_CACHE_ROOT = Path(tempfile.gettempdir()) / "ai-cartoon-studio-v23-cache"
_ASSETS_ROOT = Path(tempfile.gettempdir()) / "ai-cartoon-studio-v23-assets"


def capabilities() -> dict:
    return {
        "profiles": [
            {"id": p.id, "display_name": p.display_name, "age_group": p.age_group, "costume": p.costume, "voice_role": p.voice_role}
            for p in PROFILES.values()
        ],
        "modes": list(v23_episode.VALID_MODES),
        "environments": list(v23_episode.VALID_ENVS),
        "grades": list(v23_episode.VALID_GRADES),
        "cameras": list(v23_episode.VALID_CAMERAS),
        "expressions": list(EXPRESSIONS_V23.keys()),
        "qualities": {k: {"width": v[0], "height": v[1], "fps": v[2]} for k, v in v23_episode.QUALITY_PRESETS.items()},
        "audio": v22_audio.detect_backends(),
    }


def _decode_image_data(data_url: str, folder: Path, stem: str) -> str:
    if not data_url:
        raise ValueError("Empty image data.")
    m = re.fullmatch(r"data:image/(png|jpeg|webp);base64,([A-Za-z0-9+/=\s]+)", data_url)
    if not m:
        raise ValueError("Unsupported image format. Use PNG, JPEG, or WebP.")
    raw = base64.b64decode(m.group(2))
    if len(raw) > 12_000_000:
        raise ValueError("Image must be 12 MB or smaller.")
    ext = "jpg" if m.group(1) == "jpeg" else m.group(1)
    folder.mkdir(parents=True, exist_ok=True)
    p = folder / f"{stem}.{ext}"
    p.write_bytes(raw)
    return str(p)


def inspect_cutout(data: dict) -> dict:
    data_url = str(data.get("image_data", ""))
    if not data_url:
        raise ValueError("Upload a character image first.")
    _ASSETS_ROOT.mkdir(parents=True, exist_ok=True)
    uid = uuid.uuid4().hex[:10]
    src_path = _decode_image_data(data_url, _ASSETS_ROOT, f"char_{uid}")
    cutout, seg_rep = v23_hybrid.segment_character_rgba(Image.open(src_path))
    joints = v23_hybrid.detect_joints_auto(cutout, data.get("joints"))
    buf = io.BytesIO()
    cutout.save(buf, format="PNG")
    preview_url = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
    return {
        "preview_data": preview_url,
        "joints": {k: [round(v[0], 4), round(v[1], 4)] for k, v in joints.items()},
        "report": seg_rep,
    }


def compile_story(data: dict) -> dict:
    raw = data.get("story") if "story" in data else data
    return v23_episode.validate_and_compile_story(raw)


def _materialize_scene_assets(scene: dict, folder: Path) -> dict:
    sc = dict(scene)
    if sc.get("bg_image_data"):
        sc["bg_image"] = _decode_image_data(str(sc.pop("bg_image_data")), folder, f"{sc.get('id','sc')}_bg")
    if sc.get("char_image_data"):
        sc["char_image"] = _decode_image_data(str(sc.pop("char_image_data")), folder, f"{sc.get('id','sc')}_char")
    return sc


def _start_job(kind: str, scenes: List[dict], quality: str, force_scenes: Optional[List[str]] = None) -> dict:
    if quality not in v23_episode.QUALITY_PRESETS:
        raise ValueError("Choose draft, standard, or high quality.")
    if not scenes:
        raise ValueError("No scenes provided.")

    job_id = uuid.uuid4().hex
    cancel_ev = threading.Event()
    folder = Path(tempfile.mkdtemp(prefix=f"v23-{kind}-"))
    out_mp4 = folder / f"v23_{kind}.mp4"
    _CACHE_ROOT.mkdir(parents=True, exist_ok=True)

    mat_scenes = [_materialize_scene_assets(sc, folder) for sc in scenes]
    compiled = v23_episode.validate_and_compile_story({"title": kind, "scenes": mat_scenes})
    if compiled["errors"]:
        raise ValueError("; ".join(compiled["errors"]))
    clean_scenes = compiled["scenes"]

    with _lock:
        if len(_jobs) > 3:
            for old_id in list(_jobs.keys())[:-3]:
                old = _jobs.pop(old_id, None)
                if old and old.get("state") == "running":
                    old["cancel"].set()
        _jobs[job_id] = {
            "id": job_id,
            "kind": kind,
            "state": "running",
            "done": 0,
            "total": len(clean_scenes),
            "message": f"Starting {kind} render ({len(clean_scenes)} scene(s), {quality})…",
            "warnings": compiled["warnings"],
            "output": str(out_mp4),
            "report": None,
            "error": None,
            "cancel": cancel_ev,
        }

    def worker():
        def on_prog(done, total, msg):
            with _lock:
                j = _jobs.get(job_id)
                if j:
                    j["done"] = done
                    j["total"] = total
                    j["message"] = msg

        try:
            if kind == "scene":
                rep = v23_episode.render_v23_scene_clip(
                    clean_scenes[0],
                    out_mp4,
                    quality=quality,
                    cache_dir=_CACHE_ROOT,
                    progress_cb=on_prog,
                    cancel_event=cancel_ev,
                    force_rebuild=bool(force_scenes),
                )
            else:
                rep = v23_episode.assemble_episode(
                    clean_scenes,
                    out_mp4,
                    quality=quality,
                    cache_dir=_CACHE_ROOT,
                    progress_cb=on_prog,
                    cancel_event=cancel_ev,
                    force_scenes=force_scenes,
                )
            with _lock:
                j = _jobs.get(job_id)
                if j:
                    j["state"] = "done"
                    j["done"] = j["total"]
                    j["message"] = "Render complete."
                    j["report"] = rep
        except Exception as exc:
            with _lock:
                j = _jobs.get(job_id)
                if j:
                    j["state"] = "cancelled" if cancel_ev.is_set() else "error"
                    j["error"] = str(exc)

    threading.Thread(target=worker, daemon=True).start()
    return {"id": job_id, "warnings": compiled["warnings"]}


def start_scene_preview(data: dict) -> dict:
    sc = data.get("scene")
    if not isinstance(sc, dict):
        raise ValueError("Missing scene object.")
    quality = str(data.get("quality", "draft"))
    force = [str(sc.get("id", "scene"))] if data.get("force") else None
    return _start_job("scene", [sc], quality, force_scenes=force)


def start_episode_render(data: dict) -> dict:
    scenes = data.get("scenes")
    if not isinstance(scenes, list):
        raise ValueError("Missing scenes list.")
    quality = str(data.get("quality", "draft"))
    force = [str(x) for x in data.get("force_scenes", [])] if isinstance(data.get("force_scenes"), list) else None
    return _start_job("episode", scenes, quality, force_scenes=force)


def get_status(job_id: str) -> dict:
    with _lock:
        j = _jobs.get(job_id)
        if not j:
            raise ValueError("Unknown V23 render job.")
        return {k: v for k, v in j.items() if k not in ("cancel", "output")}


def get_file(job_id: str) -> Path:
    with _lock:
        j = _jobs.get(job_id)
        if not j or j["state"] != "done":
            raise ValueError("V23 render is not finished yet.")
        return Path(j["output"])


def cancel(job_id: str) -> dict:
    with _lock:
        j = _jobs.get(job_id)
        if not j:
            raise ValueError("Unknown V23 render job.")
        j["cancel"].set()
        return {"ok": True}
