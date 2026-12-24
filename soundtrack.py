"""V3 voice casting, timing, synthesized effects and two-pass stereo mastering."""

import functools, importlib.util, json, os, re, shutil, subprocess, wave
from pathlib import Path
import production as base

ROOT = Path(__file__).resolve().parent
ASSETS = Path(os.environ.get("KOKORO_DIR", ROOT / "voices")).resolve()
MODEL = ASSETS / "kokoro-v1.0.onnx"
BANK = ASSETS / "voices-v1.0.bin"
RATE = 48000
VOICES = {
    "Narrator": "af_heart",
    "Young": "am_fenrir",
    "Parent": "am_michael",
    "Bright": "af_sky",
    "Guide": "bf_emma",
    "Warm": "af_bella",
    "Deep": "bm_george",
    "Calm": "am_adam",
}


def capabilities():
    mixer = all(importlib.util.find_spec(k) is not None for k in ("numpy", "scipy"))
    return dict(
        mixer=mixer,
        kokoro=bool(
            mixer
            and MODEL.exists()
            and BANK.exists()
            and importlib.util.find_spec("kokoro_onnx")
        ),
    )


@functools.lru_cache(1)
def engine():
    from kokoro_onnx import Kokoro

    return Kokoro(str(MODEL), str(BANK))


@functools.lru_cache(96)
def synth(text, mode, role, speed, sync):
    import numpy as np
    from scipy.signal import resample_poly, butter, sosfilt

    if mode == "kokoro":
        if not capabilities()["kokoro"]:
            raise ValueError("Install Kokoro with setup-v3.sh and restart.")
        v, sr = engine().create(text, voice=VOICES.get(role, "af_heart"), speed=speed)
        v = resample_poly(v, RATE, sr)
    else:
        raw, _ = base.speak(text, mode, False)
        v = resample_poly(np.frombuffer(raw, "<i2").astype("float32") / 32768, 2, 1)
    if not len(v):
        raise ValueError("No speech returned for this line.")
    v = sosfilt(butter(2, 75, fs=RATE, btype="highpass", output="sos"), v)
    v = 0.77 * np.tanh(0.15 * v / (0.77 * np.sqrt(np.mean(v * v) + 1e-9)))
    cues = []
    if sync:
        base.wav("align.wav", (v[::2] * 32767).astype("<i2").tobytes())
        Path("align.txt").write_text(text, encoding="utf8")
        args = ["rhubarb", "-q", "--threads", "2", "-f", "json", "-d", "align.txt"]
        if mode == "hi" or os.getenv("FAST_SYNC") == "1":
            args += ["-r", "phonetic"]
        cues = json.loads(base.execute(*args, "align.wav"))["mouthCues"]
    return v.astype("float32"), cues


def soften_sibilance(voice):
    """Reduce brief, loud high-frequency bursts before music and effects."""
    import numpy as np
    from scipy.signal import butter, sosfiltfilt
    from scipy.ndimage import gaussian_filter1d, maximum_filter1d

    block = RATE // 100
    if len(voice) < block:
        return voice
    high = sosfiltfilt(butter(2, 5450, fs=RATE, btype="highpass", output="sos"), voice)
    padded = np.pad(high, (0, -len(high) % block))
    rms = np.sqrt(np.mean(padded.reshape(-1, block) ** 2, axis=1))
    gain = np.clip((0.032 / (maximum_filter1d(rms, 3) + 1e-5)) ** 0.61, 0.45, 1)
    smooth = np.repeat(gaussian_filter1d(gain, 1.2), block)[:len(voice)]
    return voice + high * (smooth - 1)


def speech_shapes(raw):
    """Estimate jaw opening and frication at 30 fps when Rhubarb is absent."""
    import numpy as np
    from scipy.ndimage import gaussian_filter1d

    rows = raw.reshape(-1, RATE // 30)
    power = np.mean(rows ** 2, axis=1)
    rms = np.sqrt(power)
    # Use each line's active level, independent of the score and effects.
    active = rms[rms > 0.012]
    if not len(active):
        return "X" * len(rows)
    scale = max(0.045, np.percentile(active, 85))
    envelope = gaussian_filter1d(rms / scale, 0.68)
    brightness = np.mean(np.diff(rows, axis=1) ** 2, axis=1) / (power + 1e-8)
    shapes = []
    for level, amp, bright in zip(envelope, rms, brightness):
        shapes.append("X" if amp < 0.009 else "G" if bright > 0.42 else
                      "B" if level < 0.30 else "E" if bright < 0.005 and level > 0.5 else
                      "C" if level < 0.84 else "D")
    return "".join(shapes)


def arrange(s, voice, index, music, fx):
    import numpy as np
    from scipy.signal import butter, sosfilt

    mix = np.zeros((len(voice), 2), dtype="float32")
    rng = np.random.default_rng(310 + index)

    def put(at, a, pan):
        k = int(at * RATE)
        n = min(len(a), len(mix) - k)
        if n > 0:
            mix[k : k + n] += a[:n, None] * np.sqrt([1 - pan, 1 + pan])

    def tone(at, hz, gain, d, pan=0, soft=False):
        t = np.arange(int(d * RATE)) / RATE
        w = 2 * np.pi * t * hz
        y = np.sin(w + 0.21 * np.sin(2 * w) * np.exp(-6 * t)) + 0.26 * np.sin(
            2.003 * w
        ) * np.exp(-2 * t)
        y *= (
            np.minimum(1, t * (3 if soft else 130))
            * np.exp(-t * (0.62 if soft else 2.6))
            * np.minimum(1, (d - t) * 6)
        )
        put(at, y * gain, pan)
        put(at + 0.16, y * gain * 0.19, -pan)

    def rush(at, d, level):
        t = np.arange(int(d * RATE)) / RATE
        n = sosfilt(
            butter(2, [160, 3000], fs=RATE, btype="bandpass", output="sos"),
            rng.normal(size=len(t)),
        )
        put(at, n * level * np.sin(t * np.pi / d) ** 2, 0.24)

    dur = len(voice) / RATE
    brief = s.get("brief") or {}
    if music != "Off" and brief.get("score") in ("Pulse","Quiet","Wonder","Off"):
        music = brief["score"]
    if music != "Off":
        chord = {
            "Wonder": [53, 48, 50, 46],
            "Pulse": [50, 46, 43, 45],
            "Quiet": [53, 58, 53, 48],
        }[music]
        root = 440 * 2 ** ((chord[index % 4] - 69) / 12)
        for k, z in enumerate([0.5, 1, 1.5, 2.25]):
            tone(
                0.03 * k,
                root * z,
                0.026 if k == 0 else 0.016,
                dur,
                0.39 * (-1) ** k,
                True,
            )
        for j, t in enumerate(np.arange(0, dur, 0.45 if music == "Pulse" else 0.84)):
            tone(
                t,
                root * [2, 3, 2.5, 3][j % 4],
                0.014 if music == "Quiet" else 0.022,
                1.9,
                (-1) ** j * 0.45,
            )
            if music == "Pulse":
                tone(t, root * 0.5, 0.04, 0.28)
    score_layer = mix.copy()
    mix.fill(0)
    effect = s.get("effect") if fx else "none"
    sound = brief.get("sound","").lower() if fx else ""
    rescue = any(q.get("shadowRescue") for q in brief.get("cuts", [])) and not brief.get("manual")
    if "horn" in sound:
        for hz in (392, 494):
            tone(dur*.12,hz,.048,.56,-.44)
            tone(dur*.23,hz,.038,.34,-.25)
    if "heartbeat" in sound:
        for at in np.arange(.08,dur,.52):
            tone(at,67,.078,.14)
            tone(at+.17,52,.058,.15)
    if "countdown" in sound:
        for j in range(3):
            tone(j*dur/4,880+j*110,.055,.22)
        effect = "none"
    if "click" in sound:
        rush(dur*.51,.042,.18)
    if "hum" in sound:
        tone(0,133,.034,dur)
    if "bird" in sound:
        for at in (.08,.41,.6):
            tone(at,2340,.016,.09)
            tone(at+.06,2790,.015,.14)
    # Mirror spans12 including the end-card reservation and integer frame boundaries.
    cuts = [] if brief.get("manual") else (brief.get("cuts") or [])[:32]
    spans = []
    if cuts and fx:
        frames = round(dur * 30)
        if brief.get("end") or brief.get("cta"):
            frames -= min(66, frames * 2 // 5)
        weights = [w if w in (1, 2, 3, 4) else 1 for w in (q.get("weight") for q in cuts)]
        total, used, stop = sum(weights), 0, 0
        for q, weight in zip(cuts, weights):
            start = stop
            used += weight
            stop = (frames * used + total - 1) // total
            spans.append((q.get("action"), start / 30, stop / 30))
    cues = [effect]
    if fx and not brief.get("manual"):
        cues.extend(brief.get("effects", [])[:5])
    for cue in dict.fromkeys(cues):
        if cue == "knock":
            for at in (.03,.24,.5):
                rush(at,.065,.09)
                tone(at,154,.085,.15)
        if cue == "latch":
            at = dur * .76
            rush(at, .11, .12)
            tone(at, 97, .09, .24)
            tone(at+.05, 740, .025, .07)
        if cue == "squelch":
            for start in (0.03, 0.14):
                tone(start, 1030, 0.032, 0.09)
        if cue == "ring":
            for t in [0.04, 0.4, 1.3, 1.66]:
                for hz in [754, 941]:
                    tone(t, hz, 0.034, 0.32, 0.27)
        if cue == "chime":
            for j, h in enumerate([587, 698, 880, 1046, 1318]):
                tone(0.115 * j, h, 0.042, 1.85, -0.62 + 0.28 * j)
        if cue == "keys":
            for j in range(6):
                tone(0.08 + j * 0.19, 440 * 2 ** ((j % 3) / 6), 0.031, 0.17)
        if cue == "whoosh":
            points = [a + (b-a)*.36 for move,a,b in spans
                      if move in ("jump","throw ball","throw back","dodge","fly")]
            for at in points or ([dur*.4] if rescue else [0]):
                rush(at, 0.54, 0.05)
        if cue == "impact" and isinstance(s.get("hitTimes17"),list):
            for u in s["hitTimes17"][:144]:
                if isinstance(u,(int,float)) and 0 <= u <= 1:
                    at = u * max(0, dur - 1 / 30)
                    rush(at, 0.14, 0.11)
                    tone(at, 85, 0.095, 0.55)
            continue
        if cue == "impact":
            at = dur*.34 if rescue else dur*.61 if s.get("action")=="dodge" else 0
            rush(at, 0.14, 0.11)
            tone(at, 85, 0.095, 0.55)
            if at:
                for i,hz in enumerate([723,1200,2310,822]):
                    tone(at+i*.043,hz,.027,.42,(-1)**i*.32)
        if cue == "footsteps":
            moving = [(move,a,b) for move,a,b in spans
                      if move in ("walk","run","sprint","hurry","chase")]
            if isinstance(s.get("moves17"), list):
                moving = [(m,a*dur,b*dur) for m,a,b in s["moves17"][:48]
                          if m in ("run","walk") and 0 <= a < b <= 1]
                if not moving:
                    continue
            for move,a,b in moving or [("default",0,dur)]:
                step = .56 if move == "walk" else .24 if move == "default" else .278
                for t in np.arange(a, b, step):
                    rush(t, 0.11, 0.058)
        if cue == "clock":
            for t in np.arange(0, dur, 1):
                rush(t, 0.068, 0.07)
                tone(t, 112, 0.048, 0.14)
    ambience=s.get("ambience","auto")
    if ambience=="auto":
        where=str(s.get("setting",""))+" "+str(s.get("place",""))
        ambience="rain" if "rain" in where else "waves" if any(word in where for word in ("island","reef","deck")) else "quiet"
    if fx and ambience in ("rain","wind","waves"):
        cutoff=dict(rain=6200,wind=520,waves=1650)[ambience]
        bed=sosfilt(butter(2,[95,cutoff],fs=RATE,btype="bandpass",output="sos"),rng.normal(size=len(voice)))
        phase=np.arange(len(voice))/RATE
        swell=.65+.35*np.cos(phase*(1.8 if ambience=="waves" else .81))
        taper=np.minimum(1,np.minimum(phase,dur-phase)*6)
        put(0,bed*swell*taper*.035,-.2)
    if fx and s.get("setting")=="dusk roof":
        rush(0,dur,.013)
        if s.get("action")=="warning":
            tone(dur*.66,61,.074,.6)
    if effect == "phone":
        voice = 0.4 * voice + 0.7 * sosfilt(
            butter(2, [210, 5100], fs=RATE, btype="bandpass", output="sos"), voice
        )
    voice = soften_sibilance(voice)
    envelope = np.sqrt(np.mean(voice.reshape(-1, 1600) ** 2, axis=1))
    from scipy.ndimage import gaussian_filter1d, maximum_filter1d
    # Start ducking ahead of speech and recover smoothly between phrases.
    activity = maximum_filter1d(np.clip(envelope * 11, 0, 1), 7, origin=1)
    duck = gaussian_filter1d(activity, 2)
    gain = np.interp(np.arange(len(voice)) / 1600, np.arange(len(duck)), duck)
    delay = int(min(3,max(0,float(s.get("effectDelay",0))))*RATE)
    if delay:
        mix = np.pad(mix,((delay,0),(0,0)))[:len(voice)]
    mix *= (1 - 0.53 * gain[:, None])
    mix[-4800:] *= np.linspace(1, 0, 4800)[:, None]
    mix *= max(0,min(150,float(s.get("fxGain",100)))) / 100
    mix += score_layer * (max(0,min(150,float(s.get("music",100)))) / 100) * (1 - 0.53 * gain[:, None])
    mix += voice[:, None] * (max(0,min(150,float(s.get("volume",100)))) / 100)
    return np.clip(mix, -0.98, 0.98), envelope


def master():
    args = ["ffmpeg", "-y", "-hide_banner", "-nostats", "-i", "dry.wav", "-af"]
    target = "loudnorm=I=-14:TP=-1.6:LRA=9"
    check = subprocess.run(
        args + [target + ":print_format=json", "-f", "null", "-"],
        capture_output=True,
        check=True,
        timeout=400,
    )
    log = check.stderr.decode()
    report = json.loads(log[log.rindex("{") : log.rindex("}") + 1])
    if report["input_i"] == "-inf":
        os.replace("dry.wav", "track.wav")
        return
    settings = ":".join(
        "measured_" + k + "=" + report["input_" + k.lower()]
        for k in ["I", "TP", "LRA", "thresh"]
    )
    subprocess.run(
        args
        + [
            target
            + ":"
            + settings
            + ":offset="
            + report["target_offset"]
            + ":linear=true",
            "-ar",
            "48000",
            "-ac",
            "2",
            "track.wav",
        ],
        check=True,
        capture_output=True,
        timeout=400,
    )


def mix(d):
    if not capabilities()["mixer"]:
        raise ValueError("Run bash setup-v3.sh or use V2.")
    import numpy as np

    shots = d["shots"]
    mode = d["voice"]
    if mode not in ("kokoro", "hi", "en", "neural", "silent"):
        raise ValueError("Choose a supported voice engine.")
    if not 1 <= len(shots) <= 400 or any(
        not s["text"].strip() or len(s["text"]) > 400 for s in shots
    ):
        raise ValueError("Use 1 to 400 spoken lines of 1–400 characters.")
    sync = bool(shutil.which("rhubarb") and mode != "silent")

    def get(s):
        rate = {"urgent": 1.12, "gentle": 0.91, "natural": 1.02}.get(
            s.get("delivery"), 1.02
        )
        return synth(s["text"], mode, s.get("castVoice", "Narrator"), rate, sync)

    target = d.get("long")
    pauses = [
        0.12 + min(3,max(0,float(s.get("voiceDelay",0)))) + max(0,min(8,float(s.get("hold",0))))
        + {"short": 0.19, "normal": 0.35, "hold": 0.84, "dramatic": 1.62}.get(
            s.get("pause"), 0.35
        )
        for s in shots
    ]
    tempo = 1.0
    if target:
        if sum(pauses)>=480:
            raise ValueError("Shorten holds or disable fixed duration.")
        tempo = sum(len(get(s)[0]) / RATE for s in shots) / (480 - sum(pauses))
        if not 0.65 <= tempo <= 1.55:
            raise ValueError(
                "Use natural duration or adjust the script to around 1100 words."
            )
    result = []
    written = 0
    with wave.open("dry.wav", "wb") as out:
        out.setparams((2, 2, RATE, 0, "NONE", "NONE"))
        for i, s in enumerate(shots):
            v, cues = get(s)
            orig = len(v)
            brief = s.get("brief") or {}
            requested = 0 if target else max(0,min(120,float((s.get("imageScene") or {}).get("duration",brief.get("duration",0)))))
            tail = 2.2 if brief.get("end") or brief.get("cta") else .12
            speed = tempo
            if requested:
                available = max(.1,requested-tail-.12-float(s.get("voiceDelay",0)))
                speed = max(1,min(1.25,len(v)/RATE/available))
            if speed != 1:
                v = np.frombuffer(
                    base.execute(
                        "ffmpeg",
                        "-loglevel",
                        "error",
                        "-f",
                        "f32le",
                        "-ar",
                        "48000",
                        "-ac",
                        "1",
                        "-i",
                        "-",
                        "-af",
                        f"atempo={speed}",
                        "-f",
                        "f32le",
                        "-",
                        raw=v.astype("<f4").tobytes(),
                    ),
                    "<f4",
                )
            frames = round((len(v) / RATE + pauses[i]) * 30)
            if target and i == len(shots) - 1:
                frames = 14400 - written
            onset=5760+round(min(3,max(0,float(s.get("voiceDelay",0))))*RATE)
            if requested:
                frames = max(round(requested*30), (len(v)+onset+round(tail*RATE)+1599)//1600) + round(30*min(8,max(0,float(s.get("hold",0)))))
            elif not target and tail>1:
                frames += round(tail*30)
            if frames * 1600 < len(v) + onset:
                raise ValueError("Timing too tight. Disable fixed duration.")
            raw = np.zeros(frames * 1600, dtype="float32")
            raw[onset : onset + len(v)] = v
            stereo, levels = arrange(s, raw, i, d["score"], d["effects"])
            out.writeframes((stereo * 32767).astype("<i2").tobytes())
            vis = ["X"] * frames
            if cues:
                for cue in cues:
                    lo, hi = [
                        round((onset/RATE + cue[k] * len(v) / orig) * 30)
                        for k in ("start", "end")
                    ]
                    for j in range(lo, min(hi, frames)):
                        vis[j] = cue["value"]
            else:
                vis = speech_shapes(raw)
            result.append(dict(clipped=bool(np.max(np.abs(stereo))>=.98), frames=frames, mouth="".join(vis), spoken=len(v) / RATE))
            written += frames
    master()
    return dict(shots=result, tempo=tempo, sync="Rhubarb" if sync else "Audio estimate")
