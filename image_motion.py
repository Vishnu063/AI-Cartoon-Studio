"""Optional local ComfyUI image-to-video adapter and bounded FFmpeg clip import.

No model, API key, paid provider or cloud service is required by this module.
A trusted, locally installed ComfyUI workflow is required for generation.
"""
import base64
import json
import subprocess
import tempfile
import threading
import time
import uuid
from pathlib import Path
from urllib import request, parse, error

COMFY = "http://127.0.0.1:8188"
MAX_VIDEO = 32_000_000
FPS = 12
SECONDS = 8
# Ignore proxy environment settings for loopback.
HTTP = request.build_opener(request.ProxyHandler({}))
_lock = threading.Lock()
_jobs = {}


def extract(raw, hd=False, native_wan=False):
    """Decode at most eight seconds, without audio or external protocols."""
    fps = 16 if native_wan else (30 if hd else FPS)
    width, height = (1920,1080) if hd else (960,960)
    if not 0 < len(raw) <= MAX_VIDEO:
        raise ValueError("Choose a motion clip up to 32 MB.")
    if raw[4:8] == b"ftyp":
        fmt = "mov"
    elif raw.startswith(b"\x1a\x45\xdf\xa3"):
        fmt = "matroska"
    else:
        raise ValueError("Use a real MP4, MOV or WebM video.")
    with tempfile.TemporaryDirectory(prefix="cartoon-motion-") as folder:
        root = Path(folder)
        clip = root / "input.video"
        clip.write_bytes(raw)
        args = [
            "ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "file,pipe",
            "-threads", "2", "-f", fmt, "-i", str(clip), "-map", "0:v:0",
            "-t", str(SECONDS), "-an", "-sn", "-dn",
            "-vf", f"fps={fps},scale='min(if(gte(iw,ih),{width},{height}),iw)':'min(if(gte(iw,ih),{height},{width}),ih)':force_original_aspect_ratio=decrease:force_divisible_by=2",
            "-threads", "2", "-q:v", "4", str(root / "frame-%04d.jpg"),
        ]
        try:
            subprocess.run(args, check=True, capture_output=True, timeout=90)
        except subprocess.CalledProcessError as exc:
            raise ValueError("Unable to decode the motion clip.") from exc
        files = sorted(root.glob("frame-*.jpg"))[:fps * SECONDS]
        if not files:
            raise ValueError("No visual frames found in this clip.")
        # Keep total encoded project size bounded.
        if sum(p.stat().st_size for p in files) > (48_000_000 if hd else 15_000_000):
            raise ValueError("Clip frames are too large. Import a lower-resolution clip.")
        return dict(fps=fps, duration=len(files) / fps, frames=[
            "data:image/jpeg;base64," + base64.b64encode(p.read_bytes()).decode("ascii")
            for p in files
        ])


def _request(path, data=None, mime="application/json", max_bytes=2_000_000):
    req = request.Request(COMFY + path, data=data, headers={"Content-Type": mime})
    with HTTP.open(req, timeout=30) as res:
        raw = res.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise ValueError("ComfyUI response exceeds the size limit.")
    return raw


def _json(path, value=None):
    raw = None if value is None else json.dumps(value).encode()
    return json.loads(_request(path, raw))


def _replace(value, image_name, prompt):
    if isinstance(value, dict):
        return {k: _replace(v, image_name, prompt) for k, v in value.items()}
    if isinstance(value, list):
        return [_replace(v, image_name, prompt) for v in value]
    if value == "__STUDIO_IMAGE__":
        return image_name
    if value == "__STUDIO_PROMPT__":
        return prompt
    return value


def _validate(data):
    workflow = wan19(data.get("portrait") is True, data.get("duration", 5)) if data.get("builtin") is True else data.get("workflow")
    prompt = data.get("prompt")
    image = data.get("image")
    if not isinstance(workflow, dict) or not workflow or len(workflow) > 300 or len(json.dumps(workflow)) > 500_000:
        raise ValueError("Choose a ComfyUI API-format workflow JSON (300 nodes or fewer).")
    if not all(isinstance(n, dict) and isinstance(n.get("class_type"), str)
               and isinstance(n.get("inputs"), dict) for n in workflow.values()):
        raise ValueError("Export the workflow in API format, not the normal editor format.")
    if data.get("wan") is True:
        workflow = bind_wan(workflow)
    encoded = json.dumps(workflow)
    if '"__STUDIO_IMAGE__"' not in encoded or '"__STUDIO_PROMPT__"' not in encoded:
        raise ValueError("Workflow inputs must contain __STUDIO_IMAGE__ and __STUDIO_PROMPT__.")
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 2000:
        raise ValueError("Enter a motion prompt of 1–2000 characters.")
    if not isinstance(image, str) or len(image) > 8_000_000:
        raise ValueError("Choose a valid source image under 6 MB.")
    header, sep, body = image.partition(",")
    extensions = {"data:image/png;base64": "png", "data:image/jpeg;base64": "jpg",
                  "data:image/webp;base64": "webp"}
    if not sep or header not in extensions:
        raise ValueError("Invalid source image.")
    try:
        content = base64.b64decode(body, validate=True)
    except ValueError as exc:
        raise ValueError("Invalid image encoding.") from exc
    if not content:
        raise ValueError("Empty source image.")
    return workflow, prompt, content, extensions[header]


def _upload(content, ext):
    boundary = "cartoon-" + uuid.uuid4().hex
    name = "studio-" + uuid.uuid4().hex + "." + ext
    mime = {"png": "image/png", "jpg": "image/jpeg", "webp": "image/webp"}[ext]
    prefix = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"image\"; filename=\"{name}\"\r\n"
              f"Content-Type: {mime}\r\n\r\n").encode()
    suffix = f"\r\n--{boundary}--\r\n".encode()
    reply = json.loads(_request("/upload/image", prefix + content + suffix, "multipart/form-data; boundary=" + boundary))
    return "/".join(filter(None, (reply.get("subfolder"), reply["name"])))


def _set(job, **result):
    with _lock:
        _jobs[job] = result


def _generate(job, validated, hd=False, native_wan=False):
    workflow, text, raw, ext = validated
    try:
        name = _upload(raw, ext)
        reply = _json("/prompt", {"prompt": _replace(workflow, name, text)})
        pid = reply.get("prompt_id")
        if not isinstance(pid, str):
            raise ValueError("ComfyUI refused this workflow. Check models and node configuration.")
        _set(job, state="generating")
        deadline = time.monotonic() + 570
        while time.monotonic() < deadline:
            history = _json("/history/" + parse.quote(pid, safe="")).get(pid)
            if history:
                status = history.get("status", {})
                if status.get("status_str") == "error":
                    raise ValueError("ComfyUI generation failed. Check its console and workflow.")
                for node in history.get("outputs", {}).values():
                    for items in node.values():
                        if not isinstance(items, list):
                            continue
                        for item in items:
                            if not isinstance(item, dict):
                                continue
                            filename = item.get("filename", "")
                            if (isinstance(filename, str) and filename.lower().endswith((".mp4", ".webm", ".mov"))
                                    and item.get("type", "output") in ("output", "temp")):
                                query = parse.urlencode(dict(filename=filename,
                                    subfolder=item.get("subfolder",""), type=item.get("type","output")))
                                _set(job, state="extracting frames")
                                result = extract(_request("/view?" + query, max_bytes=MAX_VIDEO), hd, native_wan)
                                _set(job, state="done", **result)
                                return
                if status.get("completed"):
                    raise ValueError("Workflow completed without an MP4, MOV or WebM output. Add a video save node.")
            time.sleep(2)
        raise ValueError("Timed out waiting for ComfyUI. Its job may still be running.")
    except (error.URLError, TimeoutError):
        _set(job, state="failed", error="Cannot reach ComfyUI on 127.0.0.1:8188 or its request failed. Check its server and workflow.")
    except Exception as exc:
        _set(job, state="failed", error=str(exc)[:400])


def start(data):
    validated = _validate(data)
    with _lock:
        if any(v["state"] not in ("done", "failed") for v in _jobs.values()):
            raise ValueError("A motion job is already running.")
        _jobs.clear()
        job = uuid.uuid4().hex
        _jobs[job] = dict(state="uploading image")
    threading.Thread(target=_generate, args=(job, validated, data.get("hd") is True, data.get("builtin") is True), daemon=True).start()
    return dict(id=job)


def status(data):
    with _lock:
        job = _jobs.get(data.get("id"))
        if job is None:
            raise ValueError("Unknown motion job.")
        return dict(job)


def bind_wan(workflow):
    """Bind a simple Wan graph without editing model loaders or negative prompts."""
    import copy
    graph = copy.deepcopy(workflow)
    def unique(kind):
        matches = [node for node in graph.values() if node.get("class_type")==kind]
        if len(matches)!=1:
            raise ValueError("Choose a single WanImageToVideo graph or use manual placeholders.")
        return matches[0]["inputs"]

    def upstream(link, kind):
        node = graph.get(str(link[0]), {}) if isinstance(link,list) and link else {}
        if node.get("class_type")!=kind:
            raise ValueError("Use direct LoadImage and CLIPTextEncode connections or manual placeholders.")
        return node["inputs"]

    wan = unique("WanImageToVideo")
    if wan.get("positive")==wan.get("negative"):
        raise ValueError("Use separate positive and negative encoders.")
    upstream(wan.get("start_image"),"LoadImage")["image"]="__STUDIO_IMAGE__"
    upstream(wan.get("positive"),"CLIPTextEncode")["text"]="__STUDIO_PROMPT__"
    return graph


def wan19(portrait=False, duration=5):
    """ComfyUI core nodes for the split Wan 2.1 14B I2V 480p checkpoint."""
    graph = {}
    def node(kind, **inputs):
        key = str(len(graph)+1)
        graph[key] = {"class_type":kind, "inputs":inputs}
        return [key,0]

    image = node("LoadImage", image="__STUDIO_IMAGE__")
    if type(duration) not in (float, int) or not 1 <= duration <= 120:
        raise ValueError("Invalid shot duration.")
    # Wan temporal compression requires 4n+1 frames. Bound VRAM to the V19 preset.
    length = 4 * round(min(duration, 5) * 4) + 1
    model = node("UNETLoader", unet_name="wan2.1_i2v_480p_14B_fp16.safetensors", weight_dtype="default")
    model = node("ModelSamplingSD3", model=model, shift=8.0)
    clip = node("CLIPLoader", clip_name="umt5_xxl_fp8_e4m3fn_scaled.safetensors", type="wan", device="default")
    positive = node("CLIPTextEncode", clip=clip, text="__STUDIO_PROMPT__")
    negative = node("CLIPTextEncode", clip=clip, text="flicker, duplicate characters, extra limbs, distorted faces, watermark, subtitles")
    vae = node("VAELoader", vae_name="wan_2.1_vae.safetensors")
    vision = node("CLIPVisionLoader", clip_name="clip_vision_h.safetensors")
    encoded = node("CLIPVisionEncode", clip_vision=vision, image=image, crop="center")
    width,height = (480,832) if portrait else (832,480)
    cond = node("WanImageToVideo", positive=positive, negative=negative, vae=vae,
                width=width, height=height, length=length, batch_size=1,
                start_image=image, clip_vision_output=encoded)
    latent = node("KSampler", model=model, seed=1901, steps=30, cfg=6.0,
                  sampler_name="uni_pc", scheduler="simple", denoise=1.0,
                  positive=cond, negative=[cond[0],1], latent_image=[cond[0],2])
    frames = node("VAEDecode", samples=latent, vae=vae)
    video = node("CreateVideo", images=frames, fps=16.0)
    node("SaveVideo", video=video, filename_prefix="video/studio19", format="mp4", codec="h264")
    return graph
