"""Single-user MP4 editing. Inputs and results live only in the studio temp directory."""
import json
import math
from pathlib import Path
import secrets
import subprocess

source = None


def load(stream, length):
    global source
    if not 1 <= length <= 1024**3:
        raise ValueError("Choose an MP4 up to 1 GB.")
    tmp = Path("pending.mp4")
    with tmp.open("wb") as out:
        while length:
            part = stream.read(min(length, 1024**2))
            if not part:
                raise ValueError("Incomplete MP4.")
            out.write(part)
            length -= len(part)
    probe = subprocess.run(["ffprobe","-v","error","-protocol_whitelist","file","-f","mov",
                            "-show_entries","format=duration:stream=codec_type","-of","json",str(tmp)],
                           check=True, capture_output=True, timeout=45)
    data = json.loads(probe.stdout)
    types = [x["codec_type"] for x in data["streams"]]
    duration = float(data["format"]["duration"])
    if "video" not in types or not .1 <= duration <= 14400:
        raise ValueError("Choose a video between 0.1 seconds and 4 hours.")
    tmp.replace("source.mp4")
    source = dict(token=secrets.token_hex(12), duration=duration, audio="audio" in types)
    return source


def export(data):
    if not source or source["token"] != data.get("token"):
        raise ValueError("Reopen the video in the cutter to continue.")
    clips = data["clips"]
    if not 1 <= len(clips) <= 32:
        raise ValueError("Use 1 to 32 clips.")
    args = ["ffmpeg","-nostdin","-y","-loglevel","error","-filter_complex_threads","2"]
    parts, outputs = [], []
    total = 0
    for i, clip in enumerate(clips):
        start,end,speed,gain = (float(clip[k]) for k in ("start","end","speed","gain"))
        if not (0 <= start < end <= source["duration"]+.001 and end-start >= .099
                and .5 <= speed <= 2 and 0 <= gain <= 2 and math.isfinite(end)):
            raise ValueError(f"Check the time, speed and volume of clip {i+1}.")
        total += (end-start)/speed
        if total > 14400:
            raise ValueError("Keep the cut under four hours.")
        args.extend(["-threads","1","-protocol_whitelist","file","-f","mov","-ss",str(start),
                     "-t",str(end-start),"-i","source.mp4"])
        parts.append(f"[{i}:v:0]setpts=(PTS-STARTPTS)/{speed},fps=30,pad=ceil(iw/2)*2:ceil(ih/2)*2[v{i}]")
        outputs.append(f"[v{i}]")
        if source["audio"]:
            parts.append(f"[{i}:a:0]asetpts=PTS-STARTPTS,atempo={speed},volume={gain},aresample=48000[a{i}]")
            outputs.append(f"[a{i}]")
    parts.append("".join(outputs)+f"concat=n={len(clips)}:v=1:a={int(source['audio'])}[out]"+
                 ("[sound]" if source["audio"] else ""))
    args.extend(["-filter_complex",";".join(parts),"-map","[out]"])
    if source["audio"]:
        args.extend(["-map","[sound]","-c:a","aac","-b:a","224k"])
    subprocess.run(args+["-threads","3","-c:v","libx264","-crf","16","-preset","veryfast",
                         "-pix_fmt","yuv420p","-movflags","+faststart","revision.mp4"],
                   check=True,capture_output=True,timeout=3600)
