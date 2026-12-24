"""Optional local SAM 2 worker. Only the operator selects model files."""
import base64
import io
import json
import os
import sys


def segment(data):
    import numpy as np
    from PIL import Image
    model = os.environ.get("STUDIO_SAM2_MODEL")
    if not model:
        raise ValueError("Set STUDIO_SAM2_MODEL to a local SAM 2 model directory.")
    import torch
    from transformers import Sam2Model, Sam2Processor
    raw = base64.b64decode(data["image"].split(",", 1)[1], validate=True)
    image = Image.open(io.BytesIO(raw))
    if max(image.size) > 1600:
        raise ValueError("Use an image up to 1600 pixels per side.")
    image = image.convert("RGB")
    x,y,r,b = map(float, data["box"])
    if not (0 <= x < r <= 1 and 0 <= y < b <= 1):
        raise ValueError("Mark opposite corners of a character.")
    box = [x*image.width,y*image.height,r*image.width,b*image.height]
    device = "cuda" if torch.cuda.is_available() else "cpu"
    processor = Sam2Processor.from_pretrained(model, local_files_only=True)
    network = Sam2Model.from_pretrained(model, local_files_only=True, use_safetensors=True).to(device).eval()
    inputs = processor(images=image, input_boxes=[[box]], return_tensors="pt").to(device)
    with torch.inference_mode():
        result = network(**inputs, multimask_output=False)
    mask = processor.post_process_masks(result.pred_masks.cpu(), inputs["original_sizes"].cpu())[0]
    alpha = np.asarray(mask.reshape(image.height,image.width)>0, dtype=np.uint8)*255
    if not alpha.any():
        raise ValueError("No foreground detected. Try a tighter box.")
    image.putalpha(Image.fromarray(alpha))
    buf=io.BytesIO()
    image.save(buf, format="PNG")
    return {"src":"data:image/png;base64,"+base64.b64encode(buf.getvalue()).decode()}


if __name__ == "__main__":
    try:
        print(json.dumps(segment(json.load(sys.stdin))))
    except ImportError:
        sys.exit("Install torch, transformers with SAM 2 support, numpy and Pillow.")
    except Exception as exc:
        sys.exit(str(exc)[:300])
