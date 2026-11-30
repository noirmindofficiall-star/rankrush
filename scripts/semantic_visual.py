"""CPU-only CLIP similarity for checking visual content against a scene description."""
from functools import lru_cache
from io import BytesIO
import subprocess
import re

MODEL = "openai/clip-vit-base-patch32"
MIN_SIMILARITY = 0.20
MIN_DETAIL_SIMILARITY = 0.17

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

def similarities(path, kind, descriptions):
    import torch
    model, processor = load_model()
    image = frame(path, kind)
    inputs = processor(text=descriptions, images=image, return_tensors="pt",
                       padding=True, truncation=True)
    with torch.inference_mode():
        result = model(**inputs)
        scores = torch.nn.functional.cosine_similarity(
            result.image_embeds, result.text_embeds
        ).tolist()
    return scores

def similarity(path, kind, description):
    return similarities(path, kind, [description])[0]

def details(description):
    parts = re.split(r"\s+and\s+|,\s+", description, flags=re.IGNORECASE)
    if len(parts) < 2:
        return []
    return [part.strip() for part in parts if len(part.split()) >= 2 and not re.match(r"^(?:at|under|lighting|natural textures|accurate lighting|no text|day|night|dawn|dusk)", part, re.IGNORECASE)][:3]

def review(path, kind, description):
    phrases = details(description)
    scores = similarities(path, kind, [description, *phrases])
    return scores[0], dict(zip(phrases, scores[1:]))

def accepted(score, detail_scores):
    return score >= MIN_SIMILARITY and all(value >= MIN_DETAIL_SIMILARITY for value in detail_scores.values())
