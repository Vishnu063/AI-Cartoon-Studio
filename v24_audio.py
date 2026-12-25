"""AI Cartoon Studio V24 — Kokoro ONNX + Rhubarb Lip Sync + Cinematic Stereo Sound Engine.

Strict rendering order enforced:
1. Synthesize final Kokoro dialogue audio (per character + optional narrator voice).
2. Measure exact actual audio duration.
3. Extract phoneme-aligned mouth-shape cues via Rhubarb Lip Sync (A-H, X).
4. Return exact dialogue spans & per-frame mouth tracks so animation renders synced in ONE pass.
5. Master stereo 44.1 kHz soundtrack (evolving music + ambience + SFX + ducking + -14 LUFS loudnorm).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import wave
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np

SR = 44100

VOICE_CAST_V24: Dict[str, dict] = {
    "arjun":    {"kokoro": "am_puck",    "speed": 1.02, "pitch": 56, "espeed": 158, "af": "highpass=f=85,lowpass=f=12500,acompressor=threshold=-18dB:ratio=2.5:attack=6:release=60,volume=1.28"},
    "echo":     {"kokoro": "am_onyx",    "speed": 0.93, "pitch": 28, "espeed": 140, "af": "highpass=f=60,lowpass=f=10500,equalizer=f=160:t=q:w=1.0:g=3,aecho=0.8:0.86:40|82:0.17|0.08,acompressor=threshold=-18dB:ratio=2.5:attack=6:release=80,volume=1.36"},
    "mira":     {"kokoro": "af_heart",   "speed": 0.98, "pitch": 68, "espeed": 152, "af": "highpass=f=100,lowpass=f=12500,acompressor=threshold=-18dB:ratio=2.5:attack=6:release=60,volume=1.28"},
    "zero":     {"kokoro": "bm_daniel",  "speed": 0.95, "pitch": 36, "espeed": 146, "af": "highpass=f=70,lowpass=f=11000,equalizer=f=240:t=q:w=1.0:g=2.5,aecho=0.8:0.82:26:0.13,acompressor=threshold=-18dB:ratio=2.5:attack=6:release=70,volume=1.34"},
    "max":      {"kokoro": "am_adam",    "speed": 1.00, "pitch": 54, "espeed": 156, "af": "highpass=f=85,lowpass=f=12000,acompressor=threshold=-18dB:ratio=2.5:attack=6:release=60,volume=1.28"},
    "kid_max":  {"kokoro": "af_sky",     "speed": 1.04, "pitch": 72, "espeed": 162, "af": "highpass=f=110,lowpass=f=12500,acompressor=threshold=-18dB:ratio=2.5:attack=6:release=60,volume=1.26"},
    "villain":  {"kokoro": "am_fenrir",  "speed": 0.92, "pitch": 30, "espeed": 138, "af": "highpass=f=60,lowpass=f=10500,equalizer=f=160:t=q:w=1.0:g=3,acompressor=threshold=-18dB:ratio=2.5:attack=6:release=75,volume=1.36"},
    "luna":     {"kokoro": "af_bella",   "speed": 1.02, "pitch": 68, "espeed": 158, "af": "highpass=f=100,lowpass=f=12500,acompressor=threshold=-18dB:ratio=2.5:attack=6:release=60,volume=1.26"},
    "dad":      {"kokoro": "am_michael", "speed": 0.96, "pitch": 38, "espeed": 146, "af": "highpass=f=75,lowpass=f=11500,acompressor=threshold=-18dB:ratio=2.5:attack=6:release=70,volume=1.32"},
    "moretti":  {"kokoro": "bm_george",  "speed": 0.92, "pitch": 32, "espeed": 140, "af": "highpass=f=65,lowpass=f=11000,equalizer=f=200:t=q:w=1.0:g=2.5,acompressor=threshold=-18dB:ratio=2.5:attack=6:release=75,volume=1.34"},
    "officer":  {"kokoro": "am_eric",    "speed": 0.98, "pitch": 44, "espeed": 150, "af": "highpass=f=85,lowpass=f=11800,acompressor=threshold=-18dB:ratio=2.5:attack=6:release=60,volume=1.28"},
    "kairo":    {"kokoro": "am_liam",    "speed": 1.02, "pitch": 55, "espeed": 160, "af": "highpass=f=85,lowpass=f=12500,acompressor=threshold=-18dB:ratio=2.5:attack=6:release=60,volume=1.30"},
    "nyx":      {"kokoro": "am_fenrir",  "speed": 0.93, "pitch": 30, "espeed": 140, "af": "highpass=f=60,lowpass=f=10800,equalizer=f=170:t=q:w=1.0:g=3,aecho=0.8:0.85:36|74:0.16|0.08,acompressor=threshold=-18dB:ratio=2.5:attack=6:release=80,volume=1.36"},
    "narrator": {"kokoro": "bm_george",  "speed": 0.97, "pitch": 42, "espeed": 148, "af": "highpass=f=75,lowpass=f=12000,equalizer=f=180:t=q:w=1.0:g=2.0,acompressor=threshold=-18dB:ratio=2.5:attack=6:release=70,volume=1.30"},
}


def find_rhubarb() -> Optional[str]:
    p = shutil.which("rhubarb")
    if p:
        return p
    for cand in (
        Path.home() / ".local/bin/rhubarb",
        Path("/usr/local/bin/rhubarb"),
        Path("/opt/homebrew/bin/rhubarb"),
    ):
        if cand.is_file() and os.access(cand, os.X_OK):
            return str(cand)
    return None


def detect_audio_stack() -> dict:
    kokoro_ok = False
    try:
        import soundtrack
        kokoro_ok = bool(soundtrack.capabilities().get("kokoro"))
    except Exception:
        kokoro_ok = False
    rh = find_rhubarb()
    return {
        "kokoro": kokoro_ok,
        "rhubarb": bool(rh),
        "rhubarb_path": rh,
        "voice_engine": "kokoro-onnx" if kokoro_ok else ("espeak" if shutil.which("espeak") else "silent"),
        "lipsync_engine": "rhubarb-phonetic" if rh else "rms-fallback",
    }


def synth_line_v24(speaker: str, text: str, tmp_dir: Path, idx: int) -> Tuple[np.ndarray, float, Path, str]:
    """Synthesize a dialogue/narration line via Kokoro ONNX (fallback: espeak) + FFmpeg mastering polish."""
    vp = VOICE_CAST_V24.get(speaker.lower(), VOICE_CAST_V24["arjun"])
    raw_wav = tmp_dir / f"v24_raw_{idx}.wav"
    fx_wav = tmp_dir / f"v24_fx_{idx}.wav"
    eng = "silent"
    try:
        import soundfile as sf
        import soundtrack
        if soundtrack.capabilities().get("kokoro"):
            audio, sr_k = soundtrack.engine().create(text, voice=vp["kokoro"], speed=vp["speed"])
            sf.write(str(raw_wav), audio, sr_k)
            eng = f"kokoro:{vp['kokoro']}"
    except Exception:
        pass
    if eng == "silent" and shutil.which("espeak"):
        subprocess.run(
            ["espeak", "-v", "en-us", "-p", str(vp["pitch"]), "-s", str(vp["espeed"]), "-w", str(raw_wav), text],
            check=True,
        )
        eng = "espeak-fallback"
    if not raw_wav.is_file():
        return np.zeros(SR // 2, dtype=np.float32), 0.5, fx_wav, "silent"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(raw_wav), "-af", vp["af"], "-ar", str(SR), "-ac", "1", str(fx_wav)],
        check=True,
    )
    with wave.open(str(fx_wav), "rb") as wf:
        data = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    return data, len(data) / float(SR), fx_wav, eng


def extract_mouth_cues_v24(
    wav_path: Path,
    samples: np.ndarray,
    text: str,
    total_frames: int,
    fps: int,
    start_s: float,
) -> Tuple[List[str], str]:
    """Generate exact phoneme-aligned mouth shapes using Rhubarb Lip Sync (fallback: RMS estimator)."""
    codes = ["X"] * total_frames
    rh = find_rhubarb()
    if rh and wav_path.is_file():
        try:
            dlg_txt = wav_path.with_suffix(".txt")
            dlg_txt.write_text(text, encoding="utf-8")
            out_json = wav_path.with_suffix(".rhubarb.json")
            subprocess.run(
                [rh, "-f", "json", "-r", "phonetic", "-d", str(dlg_txt), "-o", str(out_json), str(wav_path)],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            cues = json.loads(out_json.read_text(encoding="utf-8")).get("mouthCues", [])
            for cue in cues:
                c0 = max(0, int(round((start_s + float(cue["start"])) * fps)))
                c1 = min(total_frames, int(round((start_s + float(cue["end"])) * fps)))
                val = str(cue.get("value", "X")).upper()
                if val not in ("A", "B", "C", "D", "E", "F", "G", "H", "X"):
                    val = "B"
                for fi in range(c0, c1):
                    codes[fi] = val
            return codes, "rhubarb-phonetic"
        except Exception:
            pass

    # Fallback RMS volume estimator
    s_idx = int(start_s * fps)
    hop = max(1, SR // fps)
    for k in range(len(samples) // hop):
        fi = s_idx + k
        if 0 <= fi < total_frames:
            rms = float(np.sqrt(np.mean(samples[k * hop : (k + 1) * hop] ** 2) + 1e-10))
            codes[fi] = "X" if rms < 0.025 else "B" if rms < 0.08 else "C" if rms < 0.16 else "D"
    return codes, "rms-fallback"


def synth_dialogue_once(scene: dict, fps: int, tmp_dir: Path) -> dict:
    """Pass A: Synthesize Kokoro dialogue audio ONCE, measure exact duration, and extract Rhubarb cues ONCE."""
    dialogue = [dict(ev) for ev in scene.get("dialogue", [])]
    min_dur = float(scene.get("duration", 10.0))

    voice_items: List[Tuple[float, np.ndarray, str, dict]] = []
    voice_engines: List[str] = []
    cursor = 0.0
    for idx, ev in enumerate(dialogue):
        req_start = float(ev.get("start", max(0.45, cursor + 0.35)))
        actual_start = max(req_start, cursor + 0.22) if idx > 0 else req_start
        arr, dur, fx_wav, eng = synth_line_v24(ev.get("speaker", "arjun"), ev.get("text", ""), tmp_dir, idx)
        ev["start"] = round(actual_start, 3)
        ev["actual_duration"] = round(dur, 3)
        ev["voice_engine"] = eng
        voice_engines.append(eng)
        voice_items.append((actual_start, arr, str(fx_wav), ev))
        cursor = actual_start + dur

    duration = max(min_dur, round(cursor + 0.75, 2)) if dialogue else min_dur
    total_frames = int(round(duration * fps))

    mouth_tracks: Dict[str, List[str]] = {}
    lipsync_engines: List[str] = []
    dialogue_spans: List[Tuple[float, float]] = []
    for actual_start, arr, fx_wav_s, ev in voice_items:
        sp = ev.get("speaker", "arjun")
        line_track, ls_eng = extract_mouth_cues_v24(Path(fx_wav_s), arr, ev.get("text", ""), total_frames, fps, actual_start)
        lipsync_engines.append(ls_eng)
        dialogue_spans.append((actual_start, actual_start + ev["actual_duration"]))
        if sp != "narrator":
            existing = mouth_tracks.get(sp, ["X"] * total_frames)
            for fi in range(total_frames):
                if line_track[fi] != "X":
                    existing[fi] = line_track[fi]
            mouth_tracks[sp] = existing

    return {
        "duration": duration,
        "total_frames": total_frames,
        "dialogue": dialogue,
        "mouth_tracks": mouth_tracks,
        "dialogue_spans": dialogue_spans,
        "voice_items": voice_items,
        "voice_engines": sorted(set(voice_engines)),
        "lipsync_engines": sorted(set(lipsync_engines)),
        "synth_calls": len(dialogue),
    }


def mix_scene_audio_from_bundle(
    bundle: dict,
    scene: dict,
    tmp_dir: Path,
    collisions: Optional[List[dict]] = None,
    footsteps: Optional[List[float]] = None,
    mood: str = "mystery",
) -> dict:
    """Pass B: Mix stereo music, ambience, footsteps, and impact SFX with ALREADY synthesized dialogue (zero re-synthesis!)."""
    duration = float(bundle["duration"])
    voice_items = bundle["voice_items"]
    dialogue_spans = bundle["dialogue_spans"]

    n = int(round(duration * SR))
    t = np.arange(n, dtype=np.float32) / float(SR)
    L = np.zeros(n, dtype=np.float32)
    R = np.zeros(n, dtype=np.float32)

    chord_bank = {
        "mystery": [(146.83, 174.61, 220.00), (116.54, 146.83, 174.61)],
        "action":  [(146.83, 174.61, 220.00), (196.00, 233.08, 293.66)],
        "warm":    [(146.83, 185.00, 220.00), (196.00, 246.94, 293.66)],
        "sad":     [(130.81, 155.56, 196.00), (110.00, 130.81, 164.81)],
        "dance":   [(146.83, 174.61, 220.00), (174.61, 220.00, 261.63)],
    }
    chords = chord_bank.get(mood, chord_bank["mystery"])
    bar_len = 5.0
    for b in range(max(1, int(np.ceil(duration / bar_len)))):
        ch = chords[b % len(chords)]
        i0, i1 = int(b * bar_len * SR), min(n, int((b + 1) * bar_len * SR))
        if i1 <= i0:
            break
        bt = t[i0:i1] - b * bar_len
        env = np.minimum(1.0, bt / 0.4) * np.minimum(1.0, np.maximum(0.0, (bar_len - bt) / 0.5))
        L[i0:i1] += sum(np.sin(2 * np.pi * f * bt) for f in ch) * 0.045 * env
        R[i0:i1] += sum(np.sin(2 * np.pi * f * 1.003 * bt) for f in ch) * 0.045 * env

    if mood in ("action", "dance", "mystery"):
        bpm = 126.0 if mood == "dance" else 120.0 if mood == "action" else 84.0
        step = 60.0 / bpm
        for st in range(int(duration / step)):
            p0 = int(st * step * SR)
            ml = min(int(step * 0.85 * SR), n - p0)
            if ml <= 0:
                break
            pt = np.arange(ml, dtype=np.float32) / float(SR)
            if mood != "mystery" or st % 2 == 0:
                ka = 0.22 if mood in ("action", "dance") else 0.08
                fs = 48.0 + 96.0 * np.exp(-pt * 24.0)
                k = np.sin(2 * np.pi * np.cumsum(fs) / SR) * np.exp(-pt * 14.0) * ka
                L[p0 : p0 + ml] += k
                R[p0 : p0 + ml] += k

    env_name = str(scene.get("environment", "rooftop"))
    rng = np.random.default_rng(17)
    if env_name == "clocktower":
        for tt in np.arange(0.5, duration, 1.0):
            i0 = int(tt * SR); ml = min(int(0.05 * SR), n - i0)
            if ml > 0:
                pt = np.arange(ml, dtype=np.float32) / float(SR)
                fq = 1650.0 if int(tt) % 2 == 0 else 1260.0
                tk = np.sin(2 * np.pi * fq * pt) * np.exp(-pt * 90.0) * 0.055
                L[i0 : i0 + ml] += tk * 0.6; R[i0 : i0 + ml] += tk * 0.4
    elif env_name in ("train_platform", "street", "forest"):
        noise = rng.normal(0, 0.011, n).astype(np.float32)
        sm = np.convolve(noise, np.ones(14, dtype=np.float32) / 14.0, mode="same")
        L += sm; R += sm * 0.9

    for ft in (footsteps or []):
        i0 = int(ft * SR); ml = min(int(0.06 * SR), n - i0)
        if 0 <= i0 and ml > 0:
            pt = np.arange(ml, dtype=np.float32) / float(SR)
            st_s = (np.sin(2 * np.pi * 110.0 * pt) * 0.09 + rng.normal(0, 0.04, ml).astype(np.float32)) * np.exp(-pt * 45.0)
            L[i0 : i0 + ml] += st_s; R[i0 : i0 + ml] += st_s

    for col in (collisions or []):
        i0 = int(float(col["time"]) * SR); ml = min(int(0.50 * SR), n - i0)
        if 0 <= i0 and ml > 0:
            pt = np.arange(ml, dtype=np.float32) / float(SR)
            if col.get("blocked"):
                sig = (np.sin(2 * np.pi * 380.0 * np.exp(-pt * 9.0) * pt) * 0.25 + rng.normal(0, 0.12, ml).astype(np.float32)) * np.exp(-pt * 16.0)
            else:
                fs = 42.0 + 180.0 * np.exp(-pt * 22.0)
                sig = (np.sin(2 * np.pi * np.cumsum(fs) / SR) * 0.56 + rng.normal(0, 0.18, ml).astype(np.float32) * np.exp(-pt * 18.0)) * np.exp(-pt * 7.5)
            L[i0 : i0 + ml] += sig; R[i0 : i0 + ml] += sig

    duck = np.ones(n, dtype=np.float32)
    for d0, d1 in dialogue_spans:
        duck[max(0, int((d0 - 0.16) * SR)) : min(n, int((d1 + 0.20) * SR))] = 0.26
    win = int(0.11 * SR)
    duck_s = np.convolve(duck, np.ones(win, dtype=np.float32) / win, mode="same")
    L *= duck_s; R *= duck_s

    for actual_start, arr, _, _ in voice_items:
        i0 = int(actual_start * SR)
        i1 = min(n, i0 + len(arr))
        if i1 > i0:
            seg = arr[: i1 - i0]
            L[i0:i1] += seg; R[i0:i1] += seg

    mix = np.clip(np.stack([L, R], axis=1), -0.98, 0.98)
    raw_wav = tmp_dir / "scene_mix_raw.wav"
    norm_wav = tmp_dir / "scene_mix_norm.wav"
    with wave.open(str(raw_wav), "wb") as wf:
        wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(SR)
        wf.writeframes((mix * 32767.0).astype(np.int16).tobytes())
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(raw_wav),
         "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", str(SR), "-ac", "2", str(norm_wav)],
        check=True,
    )
    out = dict(bundle)
    out["wav_path"] = norm_wav
    return out


def build_scene_sound_bundle(
    scene: dict,
    fps: int,
    tmp_dir: Path,
    collisions: Optional[List[dict]] = None,
    footsteps: Optional[List[float]] = None,
    mood: str = "mystery",
) -> dict:
    """Backward-compatible helper delegating to Pass A + Pass B."""
    b = synth_dialogue_once(scene, fps, tmp_dir)
    return mix_scene_audio_from_bundle(b, scene, tmp_dir, collisions=collisions, footsteps=footsteps, mood=mood)
