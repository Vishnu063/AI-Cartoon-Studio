"""Episode audio, speech timing and local story planning."""

import array, functools, json, math, os, shutil, subprocess, sys, wave
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import URLError

ROOT = Path(__file__).resolve().parent
MODEL = Path(
    os.environ.get("PIPER_MODEL", ROOT / "voices/en_US-lessac-low.onnx")
).resolve()
RATE = 24000
FPS = 24


def execute(*args, raw=None):
    return subprocess.run(
        args, input=raw, capture_output=True, check=True, timeout=180
    ).stdout


@functools.lru_cache(1)
def neural():
    import onnxruntime as ort
    from piper_tts import PiperVoice, PiperConfig

    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 2
    session = ort.InferenceSession(str(MODEL), opts, providers=["CPUExecutionProvider"])
    return PiperVoice(
        session,
        PiperConfig.from_dict(json.loads(Path(str(MODEL) + ".json").read_text())),
    )


def wav(name, raw):
    with wave.open(str(name), "wb") as out:
        out.setparams((1, 2, RATE, 0, "NONE", "NONE"))
        out.writeframes(raw)


@functools.lru_cache(125)
def speak(text, voice, use_sync):
    Path("words.txt").write_text(text, encoding="utf8")
    raw = None
    if voice == "neural":
        chunks = list(neural().synthesize(text))
        if not chunks:
            raise ValueError("No speech. Check the text and voice model.")
        rate = chunks[0].sample_rate
        raw = bytes(int(rate * 0.12) * 2).join(a.audio_int16_bytes for a in chunks)
        src = ["-f", "s16le", "-ar", str(rate), "-ac", "1", "-i", "-"]
    elif voice == "silent":
        return bytes(int(max(2, len(text.split()) * 0.4) * RATE) * 2), []
    elif sys.platform == "darwin":
        execute(
            "say",
            "-r",
            "154",
            "-o",
            "spoken.aiff",
            "-f",
            "words.txt",
            *(["-v", "Lekha"] if voice == "hi" else []),
        )
        src = ["-i", "spoken.aiff"]
    elif shutil.which("espeak-ng"):
        execute(
            "espeak-ng",
            "-s",
            "150",
            "-v",
            "hi" if voice == "hi" else "en-us",
            "-f",
            "words.txt",
            "-w",
            "spoken.wav",
        )
        src = ["-i", "spoken.wav"]
    elif voice == "hi":
        raise ValueError("Hindi needs espeak-ng or macOS Lekha")
    else:
        src = ["-f", "lavfi", "-i", "flite=textfile=words.txt:voice=slt"]
    data = execute(
        "ffmpeg",
        "-loglevel",
        "error",
        *src,
        "-ar",
        str(RATE),
        "-ac",
        "1",
        "-f",
        "s16le",
        "-",
        raw=raw,
    )
    cues = []
    if use_sync:
        wav("speech.wav", data)
        args = ["rhubarb", "-q", "--threads", "2", "-f", "json", "-d", "words.txt"]
        if voice == "hi" or os.getenv("FAST_SYNC") == "1":
            args += ["-r", "phonetic"]
        cues = json.loads(execute(*args, "speech.wav"))["mouthCues"]
    return data, cues


def prepare(data):
    lines = data["lines"]
    if not 1 <= len(lines) <= 120 or any(not x.strip() or len(x) > 400 for x in lines):
        raise ValueError("Use 1–120 lines, each with 1–400 characters")
    sync = bool(shutil.which("rhubarb") and data["voice"] != "silent")
    tracks = [speak(x, data["voice"], sync) for x in lines]
    length = sum(len(x) / (2 * RATE) for x, _ in tracks)
    tempo = length / (480 - 0.48 * len(tracks)) if data.get("long") else 1
    if not 0.65 <= tempo <= 1.55:
        raise ValueError(
            "Eight minutes needs roughly 1,000–1,250 spoken words. Adjust the script or use natural timing."
        )
    results = []
    with wave.open("track.wav", "wb") as out:
        out.setparams((1, 2, RATE, 0, "NONE", "NONE"))
        written = 0
        for i, (raw, cues) in enumerate(tracks):
            orig = len(raw)
            if tempo != 1:
                raw = execute(
                    "ffmpeg",
                    "-loglevel",
                    "error",
                    "-f",
                    "s16le",
                    "-ar",
                    str(RATE),
                    "-ac",
                    "1",
                    "-i",
                    "-",
                    "-af",
                    f"atempo={tempo}",
                    "-f",
                    "s16le",
                    "-",
                    raw=raw,
                )
            samples = array.array("h", raw)
            frames = round((len(samples) / RATE + 0.48) * FPS)
            if i == len(tracks) - 1 and data.get("long"):
                frames = 480 * FPS - written
            n = frames * (RATE // FPS)
            if n < len(samples):
                raise ValueError("Speech exceeds last shot. Try natural timing.")
            lead = min(int(0.16 * RATE), n - len(samples))
            vis = ["X"] * frames
            if sync:
                for q in cues:
                    a, b = [
                        round((lead / RATE + q[k] * len(raw) / orig) * FPS)
                        for k in ("start", "end")
                    ]
                    for j in range(a, min(frames, b)):
                        vis[j] = q["value"]
            else:
                for j in range(frames):
                    a = j * 1000 - lead
                    if a >= 0:
                        peak = max(map(abs, samples[a : a + 1000]), default=0)
                        vis[j] = (
                            "D"
                            if peak > 8500
                            else "C" if peak > 2300 else "B" if peak > 500 else "X"
                        )
            results.append(dict(frames=frames, mouth="".join(vis)))
            out.writeframes(
                bytes(lead * 2) + raw + bytes(2 * (n - len(samples) - lead))
            )
            written += frames
    return dict(shots=results, sync="Rhubarb" if sync else "Amplitude", tempo=tempo)


def write_story(d):
    story = []
    count = 8 if d["long"] else 1
    for part in range(count):
        beat = (
            [
                "hook and discovery",
                "first test",
                "unexpected cost",
                "a failed plan",
                "revelation",
                "hard choice",
                "climax",
                "resolution and payoff",
            ][part]
            if count > 1
            else "complete short story"
        )
        prompt = f"""Second-person cartoon. Premise: {d['topic'][:500]}. Write ONLY part {part+1} of {count}: {beat}. Prior events: {str(story[-4:])}.
The protagonist has no name. Return JSON object with key scenes, 6 objects each with text (one 23-word spoken line in {'Hindi' if d['voice']=='hi' else 'English'}), place chosen from {d['places'][:500]}, action from {d['actions'][:1500]}, mood from happy, worried, serious, surprised, sad, angry, hopeful. No stage directions."""
        if d.get('cinematic'):
            prompt += " Include a speaker field (lead, other or narrator), use a recurring second character, preserve locations and objects between shots and use short dialogue. The lead is the protagonist, other is the recurring supporting actor. Never speak role labels. For every shot include call (none, lead mobile, other mobile, lead receiver, other receiver). Maintain the same phone holder while listening or speaking until hangup. Use receiver only for a booth or landline. Choose shotCamera (auto, two shot, track, portrait, close, slow zoom or wide) for composition. Use track for movement, two shot for shared interactions and portrait for personal reactions. Use child (lead, other or none) to keep a child smaller even during reaction shots. Include castVoice (Narrator for narration, Parent for father, Bright for a child, Young for protagonist), delivery (natural, urgent or gentle) and prop (none, incoming, telescope, timer, dial, meteor, bridge, train, photo, book, ball, watch, wheel, sword or spark). An incoming call is only shown before answering."
            if part + 1 == count:
                prompt += " End with a payoff that resolves the original premise."
        req = Request(
            "http://127.0.0.1:11434/api/generate",
            json.dumps(
                dict(model=d["model"], prompt=prompt, format="json", stream=False)
            ).encode(),
            {"Content-Type": "application/json"},
        )
        for attempt in range(3):
            try:
                with urlopen(req, timeout=360) as r:
                    shots = json.loads(json.load(r)["response"])["scenes"]
            except URLError as e:
                raise ValueError(
                    "Ollama unavailable. Start Ollama, install the selected model, or choose Offline."
                ) from e
            except (KeyError, TypeError, ValueError):
                shots = []
            valid = (
                isinstance(shots, list)
                and 4 <= len(shots) <= 9
                and all(
                    isinstance(s, dict)
                    and isinstance(s.get("text"), str)
                    and 0 < len(s["text"].strip()) <= 400
                    for s in shots
                )
            )
            words = sum(len(s["text"].split()) for s in shots) if valid else 0
            if valid and (
                count == 1 or 122 <= words <= 162 or d["voice"] == "hi" or attempt == 2
            ):
                break
            req.data = json.dumps(
                dict(
                    model=d["model"],
                    prompt=prompt
                    + " Follow the schema precisely. Target 135 total words across six shots.",
                    format="json",
                    stream=False,
                )
            ).encode()
        else:
            raise ValueError(
                "Model did not return valid shots for part "
                + str(part + 1)
                + ". Try another model."
            )
        story.extend(shots)
    return story
