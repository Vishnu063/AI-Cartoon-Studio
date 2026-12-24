"""Background job manager for AI Cartoon Studio V22 web UI (progress + cancellation)."""
from __future__ import annotations

import base64
import re
import tempfile
import threading
import uuid
from pathlib import Path
from typing import Dict

import v22_audio
import v22_engine

_lock = threading.Lock()
_jobs: Dict[str, dict] = {}


def capabilities() -> dict:
    return v22_audio.detect_backends()


def parse_script(data: dict) -> dict:
    return v22_engine.parse_structured_script(str(data.get("script", "")))


def compile_preview(data: dict) -> dict:
    cfg = dict(data)
    if data.get("background_image_data"):
        cfg["background_image"] = "(uploaded image)"
    plan = v22_engine.compile_scene(cfg)
    return {
        "title": plan["title"],
        "duration": plan["duration"],
        "lead": plan["lead_spec"].display_name,
        "partner": plan["partner_spec"].display_name if plan["partner_spec"] else None,
        "lead_segments": plan["lead_segments"],
        "partner_segments": plan["partner_segments"],
        "camera_segments": plan["camera_segments"],
        "dialogue": plan["dialogue"],
        "warnings": plan["warnings"],
    }


def _decode_bg_image(data_url: str, folder: Path) -> str | None:
    if not data_url:
        return None
    m = re.fullmatch(r"data:image/(png|jpeg|webp);base64,([A-Za-z0-9+/=\s]+)", data_url)
    if not m:
        raise ValueError("Unsupported background image format. Use PNG, JPEG, or WebP.")
    raw = base64.b64decode(m.group(2))
    if len(raw) > 12_000_000:
        raise ValueError("Background image must be 12 MB or smaller.")
    ext = "jpg" if m.group(1) == "jpeg" else m.group(1)
    p = folder / f"bg.{ext}"
    p.write_bytes(raw)
    return str(p)


def start_render(data: dict) -> dict:
    quality = str(data.get("quality", "standard"))
    if quality not in v22_engine.QUALITY_PRESETS:
        raise ValueError("Choose draft, standard, or high quality.")

    job_id = uuid.uuid4().hex
    cancel_ev = threading.Event()
    folder = Path(tempfile.mkdtemp(prefix="v22-job-"))
    out_mp4 = folder / "v22_scene.mp4"

    cfg = dict(data)
    if data.get("background_image_data"):
        cfg["background_image"] = _decode_bg_image(data["background_image_data"], folder)

    with _lock:
        # Keep only the latest 3 jobs in memory to stay bounded on laptops
        if len(_jobs) > 2:
            for old_id in list(_jobs.keys())[:-2]:
                old = _jobs.pop(old_id, None)
                if old and old.get("state") == "running":
                    old["cancel"].set()
        _jobs[job_id] = {
            "id": job_id,
            "state": "running",
            "done": 0,
            "total": 0,
            "message": "Preparing timeline and audio…",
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
            rep = v22_engine.render_scene(cfg, str(out_mp4), quality, progress_cb=on_prog, cancel_event=cancel_ev)
            with _lock:
                j = _jobs.get(job_id)
                if j:
                    j["state"] = "done"
                    j["done"] = j["total"] or rep["metrics"]["total_frames"]
                    j["message"] = "Render complete."
                    j["report"] = rep
        except Exception as exc:
            with _lock:
                j = _jobs.get(job_id)
                if j:
                    j["state"] = "cancelled" if cancel_ev.is_set() else "error"
                    j["error"] = str(exc)

    threading.Thread(target=worker, daemon=True).start()
    return {"id": job_id}


def get_status(job_id: str) -> dict:
    with _lock:
        j = _jobs.get(job_id)
        if not j:
            raise ValueError("Unknown render job.")
        return {k: v for k, v in j.items() if k not in ("cancel", "output")}


def get_file(job_id: str) -> Path:
    with _lock:
        j = _jobs.get(job_id)
        if not j or j["state"] != "done":
            raise ValueError("Render is not finished yet.")
        return Path(j["output"])


def cancel(job_id: str) -> dict:
    with _lock:
        j = _jobs.get(job_id)
        if not j:
            raise ValueError("Unknown render job.")
        j["cancel"].set()
        return {"ok": True}
