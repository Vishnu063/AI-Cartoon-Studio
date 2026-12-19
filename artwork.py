"""Optional local Stable Diffusion WebUI adapter. No cloud endpoint."""
import base64
import http.client
import json


def generate(data):
    prompt = str(data.get("prompt","")).strip()
    if not 1 <= len(prompt) <= 700:
        raise ValueError("Describe the artwork in 1 to 700 characters.")
    prop = data.get("layer") == "object"
    body = dict(prompt=("single centered object, clean plain background, " if prop else
                        "empty 2D animated film background, level floor in lower quarter, ") + prompt,
                negative_prompt="people, watermark, lettering, text, logo", steps=20,
                width=512 if prop else 896, height=512, batch_size=1)
    client = http.client.HTTPConnection("127.0.0.1",7860,timeout=480)
    try:
        client.request("POST","/sdapi/v1/txt2img",json.dumps(body),{"Content-Type":"application/json"})
        reply = client.getresponse()
        if reply.status != 200:
            raise ValueError("Local image engine failed. Check the loaded model and --api flag.")
        payload = json.loads(reply.read(12_000_000))
        encoded = payload["images"][0].split(",")[-1]
        raw = base64.b64decode(encoded,validate=True)
        if not raw.startswith((b"\x89PNG",b"\xff\xd8")):
            raise ValueError("The local engine must return PNG or JPEG.")
        return dict(image="data:image/"+("png" if raw[0]==137 else "jpeg")+";base64,"+encoded)
    except OSError as exc:
        raise ValueError("Start Stable Diffusion WebUI locally on port 7860 with --api, or upload an image.") from exc
    finally:
        client.close()
