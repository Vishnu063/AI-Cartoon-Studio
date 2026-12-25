"""Audio, TTS, lip-sync, and collision-synced SFX engine for AI Cartoon Studio V22.

Reuses soundtrack.py (Kokoro TTS + Rhubarb Lip Sync) whenever installed.
Falls back cleanly to system TTS (say / espeak-ng / espeak) and a multi-shape
audio-driven mouth estimator when optional dependencies are absent, clearly
reporting which backends ran.
"""
from __future__ import annotations

import json
import math
import shutil
import subprocess
import sys
import wave
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np

RATE = 44100


def detect_backends() -> Dict[str, object]:
    kokoro_ok = False
    try:
        import soundtrack

        caps = soundtrack.capabilities()
        kokoro_ok = bool(caps.get("kokoro"))
    except Exception:
        kokoro_ok = False
    sys_tts = (
        "say" if sys.platform == "darwin" and shutil.which("say")
        else "espeak-ng" if shutil.which("espeak-ng")
        else "espeak" if shutil.which("espeak")
        else "none"
    )
    rhubarb_ok = bool(shutil.which("rhubarb"))
    return {
        "kokoro": kokoro_ok,
        "system_tts": sys_tts,
        "rhubarb": rhubarb_ok,
        "voice_engine": "kokoro" if kokoro_ok else sys_tts,
        "lipsync_engine": "rhubarb" if rhubarb_ok else "audio-estimator (fallback)",
    }


def _synthesize_line(text: str, role: str, tmp_dir: Path, prefer_kokoro: bool = True) -> Tuple[np.ndarray, str, str]:
    """Return (mono float32 waveform at RATE, engine_used, note)."""
    if not text.strip():
        return np.zeros(0, dtype=np.float32), "none", ""

    caps = detect_backends()
    if prefer_kokoro and caps["kokoro"]:
        try:
            import soundtrack

            wav_f, _ = soundtrack.synth(text, "kokoro", role, 1.0, False)
            raw_p = tmp_dir / f"kokoro_{abs(hash(text)) % 999999}.wav"
            with wave.open(str(raw_p), "wb") as wf:
                wf.setparams((1, 2, soundtrack.RATE, 0, "NONE", "NONE"))
                wf.writeframes((np.clip(wav_f, -1.0, 1.0) * 32767).astype("<i2").tobytes())
            pcm = subprocess.check_output(
                ["ffmpeg", "-v", "error", "-i", str(raw_p), "-ar", str(RATE), "-ac", "1", "-f", "s16le", "-"]
            )
            return np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768.0, "kokoro", ""
        except Exception as exc:
            note = f"Kokoro failed ({exc}); used system voice."
    else:
        note = "" if caps["kokoro"] else "Kokoro not installed; using system voice fallback."

    wav_out = tmp_dir / f"tts_{abs(hash((text, role))) % 999999}.wav"
    if sys.platform == "darwin" and shutil.which("say"):
        voice_name = "Alex" if role == "Young" else "Daniel"
        subprocess.run(["say", "-v", voice_name, "-r", "168", "-o", str(wav_out), "--data-format=LEI16@22050", text], check=True)
        used = "say"
    elif shutil.which("espeak-ng"):
        pitch = 42 if role == "Young" else 22
        spd = 158 if role == "Young" else 142
        subprocess.run(["espeak-ng", "-v", "en-us", "-s", str(spd), "-p", str(pitch), "-w", str(wav_out), "--", text], check=True)
        used = "espeak-ng"
    elif shutil.which("espeak"):
        pitch = 42 if role == "Young" else 22
        spd = 158 if role == "Young" else 142
        subprocess.run(["espeak", "-v", "en-us", "-s", str(spd), "-p", str(pitch), "-w", str(wav_out), "--", text], check=True)
        used = "espeak"
    else:
        return np.zeros(0, dtype=np.float32), "silent", "No local TTS binary found."

    pcm = subprocess.check_output(
        ["ffmpeg", "-v", "error", "-i", str(wav_out), "-ar", str(RATE), "-ac", "1", "-f", "s16le", "-"]
    )
    sig = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768.0
    # Soft normalize
    rms = float(np.sqrt(np.mean(sig * sig) + 1e-9))
    if rms > 1e-4:
        sig = np.tanh(sig * (0.20 / rms)) * 0.88
    return sig.astype(np.float32), used, note


def _estimate_mouth_shapes(sig: np.ndarray, text: str, fps: int) -> List[str]:
    """Fallback mouth-shape estimator using RMS energy, zero-crossing rate, and low/high band ratio.

    Returns Rhubarb-compatible shape codes at exact scene fps: X, A, B, C, D, E, F, G.
    """
    hop = max(1, RATE // fps)
    total = max(1, int(math.ceil(len(sig) / hop)))
    if len(sig) == 0:
        return ["X"] * total

    rms_vals = np.zeros(total, dtype=np.float32)
    zcr_vals = np.zeros(total, dtype=np.float32)
    diff_vals = np.zeros(total, dtype=np.float32)
    for i in range(total):
        chunk = sig[i * hop : (i + 1) * hop]
        if len(chunk) < 4:
            continue
        p = float(np.mean(chunk * chunk))
        rms_vals[i] = math.sqrt(p)
        zcr_vals[i] = float(np.mean(np.abs(np.diff(np.signbit(chunk).astype(np.float32)))))
        diff_vals[i] = float(np.mean(np.diff(chunk) ** 2)) / (p + 1e-7)

    active = rms_vals[rms_vals > 0.015]
    if len(active) == 0:
        return ["X"] * total
    scale = max(0.05, float(np.percentile(active, 85)))

    # Subtle 3-tap smoothing so shapes don't flicker frantically
    kernel = np.array([0.2, 0.6, 0.2], dtype=np.float32)
    env = np.convolve(rms_vals / scale, kernel, mode="same")

    shapes: List[str] = []
    for i in range(total):
        amp = float(rms_vals[i])
        lvl = float(env[i])
        bright = float(diff_vals[i])
        zcr = float(zcr_vals[i])
        if amp < 0.012 or lvl < 0.10:
            shapes.append("X")
        elif lvl < 0.24:
            shapes.append("A")      # pressed/closed consonant transition
        elif zcr > 0.20 or bright > 0.36:
            shapes.append("G")      # sharp fricative / teeth (F, V, S)
        elif bright < 0.04 and lvl > 0.55:
            shapes.append("F")      # dark rounded vowel (O, U, W)
        elif bright < 0.09 and lvl > 0.42:
            shapes.append("E")      # rounded mid vowel
        elif lvl < 0.46:
            shapes.append("B")      # slight open (K, T, EE)
        elif lvl < 0.78:
            shapes.append("C")      # open vowel (EH, AE)
        else:
            shapes.append("D")      # wide open (AA, AH, shout)
    return shapes


def _rhubarb_shapes(sig: np.ndarray, text: str, fps: int, tmp_dir: Path) -> List[str]:
    wav_p = tmp_dir / f"rhubarb_{abs(hash(text)) % 999999}.wav"
    txt_p = tmp_dir / f"rhubarb_{abs(hash(text)) % 999999}.txt"
    txt_p.write_text(text, encoding="utf-8")
    pcm16 = (np.clip(sig, -1.0, 1.0) * 32767).astype("<i2").tobytes()
    with wave.open(str(wav_p), "wb") as wf:
        wf.setparams((1, 2, RATE, 0, "NONE", "NONE"))
        wf.writeframes(pcm16)
    out = subprocess.check_output(
        ["rhubarb", "-q", "--threads", "2", "-f", "json", "-d", str(txt_p), str(wav_p)]
    )
    cues = json.loads(out)["mouthCues"]
    total = max(1, int(math.ceil((len(sig) / RATE) * fps)))
    shapes = ["X"] * total
    for cue in cues:
        a = max(0, int(round(float(cue["start"]) * fps)))
        b = min(total, int(round(float(cue["end"]) * fps)))
        val = str(cue.get("value", "X"))[:1].upper()
        for k in range(a, b):
            shapes[k] = val
    return shapes


def build_soundtrack(
    duration: float,
    fps: int,
    dialogue_events: List[dict],
    collision_events: List[dict],
    motion_sfx_events: List[dict],
    tmp_dir: Path,
    music: bool = True,
) -> Tuple[Path, Dict[int, Dict[str, str]], dict]:
    """Build synchronized stereo-clean mono WAV + per-frame speaker mouth shape tracks.

    Returns:
      (wav_path, mouth_tracks_by_character, report_dict)
    """
    total_frames = int(round(duration * fps))
    n = int(round(duration * RATE))
    mix = np.zeros(n, dtype=np.float64)
    mouth_tracks: Dict[str, List[str]] = {}
    voice_engines = set()
    lipsync_engines = set()
    notes: List[str] = []

    rhubarb_ok = bool(shutil.which("rhubarb"))

    # 1. Dialogue synthesis & frame-accurate lip-sync tracks
    for ev in dialogue_events:
        speaker = str(ev["speaker"]).lower()
        text = str(ev["text"]).strip()
        start_s = float(ev["start"])
        role = str(ev.get("voice_role", "Young" if speaker == "max" else "Deep"))
        if speaker not in mouth_tracks:
            mouth_tracks[speaker] = ["X"] * total_frames

        sig, v_eng, note = _synthesize_line(text, role, tmp_dir)
        voice_engines.add(v_eng)
        if note and note not in notes:
            notes.append(note)
        if len(sig) == 0:
            continue

        start_idx = max(0, int(round(start_s * RATE)))
        end_idx = min(n, start_idx + len(sig))
        mix[start_idx:end_idx] += sig[: end_idx - start_idx] * 0.96

        if rhubarb_ok:
            try:
                shapes = _rhubarb_shapes(sig, text, fps, tmp_dir)
                lipsync_engines.add("rhubarb")
            except Exception as exc:
                shapes = _estimate_mouth_shapes(sig, text, fps)
                lipsync_engines.add("audio-estimator (fallback)")
                notes.append(f"Rhubarb failed ({exc}); used audio estimator.")
        else:
            shapes = _estimate_mouth_shapes(sig, text, fps)
            lipsync_engines.add("audio-estimator (fallback)")

        f0 = max(0, int(round(start_s * fps)))
        for k, sh in enumerate(shapes):
            fi = f0 + k
            if 0 <= fi < total_frames:
                mouth_tracks[speaker][fi] = sh
        ev["actual_duration"] = len(sig) / RATE

    # 2. Subtle atmospheric pulse score (ducked under speech)
    if music:
        t_arr = np.arange(n, dtype=np.float64) / RATE
        speech_mask = np.zeros(n, dtype=np.float64)
        for ev in dialogue_events:
            a = max(0, int(round(ev["start"] * RATE)) - RATE // 8)
            b = min(n, int(round((ev["start"] + ev.get("actual_duration", 1.2)) * RATE)) + RATE // 8)
            speech_mask[a:b] = 1.0
        # Smooth duck envelope
        duck = 1.0 - 0.55 * np.convolve(speech_mask, np.ones(4096) / 4096.0, mode="same")
        bpm = 124.0
        bl = 60.0 / bpm
        bu = (t_arr % bl) / bl
        bi = np.floor(t_arr / bl).astype(np.int64)
        roots = np.array([55.0, 55.0, 49.0, 49.0, 43.65, 43.65, 51.91, 49.0])
        rf = roots[(bi // 2) % len(roots)]
        pad = 0.055 * np.sin(2 * np.pi * rf * t_arr) + 0.032 * np.sin(2 * np.pi * rf * 1.5 * t_arr)
        pulse = 0.095 * np.sin(2 * np.pi * (48.0 + 55.0 * np.exp(-bu * 18.0)) * bu * bl) * np.exp(-bu * 8.5)
        fade = np.clip(t_arr / 0.25, 0.0, 1.0) * np.clip((duration - t_arr) / 0.5, 0.0, 1.0)
        mix += (pad + pulse) * duck * fade

    rng = np.random.default_rng(2026)

    def place(at_s: float, sig: np.ndarray):
        j = int(round(at_s * RATE))
        if j < 0 or j >= n:
            return
        end = min(n, j + len(sig))
        mix[j:end] += sig[: end - j]

    # 3. Motion SFX (footsteps, whooshes, jump/landing thuds)
    for m in motion_sfx_events:
        kind = m["kind"]
        at = float(m["time"])
        if kind == "footstep":
            L = int(0.085 * RATE)
            tt = np.arange(L) / RATE
            sig = (np.sin(2 * np.pi * (115 * tt - 85 * tt * tt)) * 0.45 + rng.normal(0, 1, L) * 0.14) * np.exp(-tt * 42.0) * 0.14
            place(at, sig)
        elif kind == "whoosh":
            dur = float(m.get("dur", 0.20))
            L = int(dur * RATE)
            tt = np.arange(L) / RATE
            noise = np.convolve(rng.normal(0, 1, L), np.ones(20) / 20.0, mode="same")
            sig = noise * (np.sin(np.pi * tt / dur) ** 2) * 0.19
            place(at, sig)
        elif kind == "land":
            L = int(0.16 * RATE)
            tt = np.arange(L) / RATE
            sig = (np.sin(2 * np.pi * (95 * tt - 75 * tt * tt)) * 0.72 + rng.normal(0, 1, L) * 0.22) * np.exp(-tt * 24.0) * 0.26
            place(at, sig)

    # 4. Shared Collision-Event Impact SFX (exact frame alignment!)
    for c in collision_events:
        at = float(c["time"])
        blocked = bool(c["blocked"])
        strength = float(c.get("strength", 1.0))
        L = int((0.22 if blocked else 0.34) * RATE)
        tt = np.arange(L) / RATE
        if blocked:
            clang = (np.sin(2 * np.pi * 890 * tt) + 0.55 * np.sin(2 * np.pi * 1410 * tt)) * np.exp(-tt * 22.0) * 0.18
            thud = np.sin(2 * np.pi * (140 * tt - 90 * tt * tt)) * np.exp(-tt * 26.0) * 0.24
            noise = rng.normal(0, 1, L) * np.exp(-tt * 48.0) * 0.18
            place(at, (clang + thud + noise) * min(1.3, strength))
        else:
            sub = np.sin(2 * np.pi * (120 * tt - 95 * tt * tt)) * np.exp(-tt * 12.5) * 0.52
            crack = rng.normal(0, 1, L) * np.exp(-tt * 34.0) * 0.28
            place(at, (sub + crack) * min(1.4, strength))

    # Soft master limiter (prevents clipping)
    mix = np.tanh(mix * 1.12) * 0.90
    wav_path = tmp_dir / "v22_mix.wav"
    with wave.open(str(wav_path), "wb") as wf:
        wf.setparams((1, 2, RATE, 0, "NONE", "NONE"))
        wf.writeframes((np.clip(mix, -1.0, 1.0) * 32767).astype("<i2").tobytes())

    report = {
        "voice_engines": sorted(voice_engines) or ["silent"],
        "lipsync_engines": sorted(lipsync_engines) or ["none"],
        "notes": notes,
        "collision_sfx_count": len(collision_events),
        "motion_sfx_count": len(motion_sfx_events),
    }
    return wav_path, mouth_tracks, report
