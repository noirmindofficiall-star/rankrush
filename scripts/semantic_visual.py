"""CPU-only CLIP similarity for checking visual content against a scene description."""
from functools import lru_cache
from io import BytesIO
import subprocess

MODEL = "openai/clip-vit-base-patch32"
MIN_SIMILARITY = 0.20

@lru_cache(maxsize=1)
def load_model():
    import torch
    from transformers import CLIPModel, CLIPProcessor
    torch.set_num_threads(min(4, torch.get_num_threads()))
    return CLIPModel.from_pretrained(MODEL).eval(), CLIPProcessor.from_pretrained(MODEL)

def frame(path, kind):
    from PIL import Image
    if kind == "image":
        with Image.open(path) as image:
            return image.convert("RGB")
    result = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-frames:v", "1",
         "-vf", "scale=448:448:force_original_aspect_ratio=decrease",
         "-f", "image2pipe", "-vcodec", "png", "-"],
        capture_output=True, check=True, timeout=30
    )
    with Image.open(BytesIO(result.stdout)) as image:
        return image.convert("RGB")

def similarity(path, kind, description):
    import torch
    model, processor = load_model()
    image = frame(path, kind)
    inputs = processor(text=[description], images=image, return_tensors="pt",
                       padding=True, truncation=True)
    with torch.inference_mode():
        result = model(**inputs)
        score = torch.nn.functional.cosine_similarity(
            result.image_embeds, result.text_embeds
        ).item()
    return score
