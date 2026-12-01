"""Measure editorial features of a local video, without publishing its content."""
import argparse
import json
from pathlib import Path
import statistics

import cv2
import numpy as np
from PIL import Image
from scenedetect import detect, ContentDetector


def sample_frames(path, seconds):
    capture = cv2.VideoCapture(str(path))
    try:
        if not capture.isOpened():
            raise ValueError(f"Cannot open {path}")
        images = []
        for second in seconds:
            capture.set(cv2.CAP_PROP_POS_MSEC, second * 1000)
            success, frame = capture.read()
            if not success:
                raise ValueError(f"Cannot decode frame at {second:.2f}s")
            images.append(Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)))
        return images
    finally:
        capture.release()


def visual_embeddings(images):
    import torch
    from transformers import AutoImageProcessor, AutoModel

    processor = AutoImageProcessor.from_pretrained("facebook/dinov2-small")
    model = AutoModel.from_pretrained("facebook/dinov2-small", use_safetensors=True).eval()
    vectors = []
    with torch.inference_mode():
        for start in range(0, len(images), 8):
            batch = processor(images=images[start:start + 8], return_tensors="pt")
            features = model(**batch).last_hidden_state[:, 0]
            vectors.append(torch.nn.functional.normalize(features, dim=1).numpy())
    return np.concatenate(vectors)


def repeated_shots(vectors, times, threshold=0.92):
    matches = []
    similarity = vectors @ vectors.T
    for index in range(1, len(times)):
        previous = int(np.argmax(similarity[index, :index]))
        score = float(similarity[index, previous])
        if score >= threshold:
            matches.append({"second": times[index], "previousSecond": times[previous],
                            "similarity": round(score, 4)})
    return matches


def describe_frames(images, times, limit=8):
    import torch
    from transformers import AutoProcessor, Florence2ForConditionalGeneration

    name = "florence-community/Florence-2-base"
    processor = AutoProcessor.from_pretrained(name)
    model = Florence2ForConditionalGeneration.from_pretrained(name, use_safetensors=True).eval()
    descriptions = []
    task = "<DETAILED_CAPTION>"
    indices = np.linspace(0, len(images) - 1, min(limit, len(images)), dtype=int)
    with torch.inference_mode():
        for index in indices:
            image = images[index]
            inputs = processor(text=task, images=image, return_tensors="pt")
            output = model.generate(**inputs, max_new_tokens=80, num_beams=1)
            decoded = processor.batch_decode(output, skip_special_tokens=False)[0]
            result = processor.post_process_generation(decoded, task=task, image_size=image.size)
            descriptions.append({"second": times[index], "description": result[task]})
    return descriptions


def audio_profile(path):
    import librosa
    import subprocess

    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(path), "-vn",
                                   "-ac", "1", "-ar", "16000", "-f", "f32le", "-"])
    audio = np.frombuffer(raw, dtype=np.float32)
    if not len(audio):
        raise ValueError("No audio samples")
    rms = librosa.feature.rms(y=audio, frame_length=1024, hop_length=512)[0]
    db = librosa.amplitude_to_db(rms, ref=np.max)
    return {"quietFrameFraction": round(float(np.mean(db < -35)), 4),
            "rmsDbRelativePercentiles": [round(float(x), 2) for x in np.percentile(db, [10, 50, 90])],
            "note": "Relative mix energy, not speech pauses or perceived artistic quality"}


def analyze(path, use_models=False, captions=False):
    capture = cv2.VideoCapture(str(path))
    fps = capture.get(cv2.CAP_PROP_FPS)
    count = capture.get(cv2.CAP_PROP_FRAME_COUNT)
    capture.release()
    if fps <= 0 or count <= 0:
        raise ValueError("Invalid video")
    duration = count / fps
    scenes = detect(str(path), ContentDetector(threshold=27), start_in_scene=True)
    intervals = [(a.get_seconds(), b.get_seconds()) for a, b in scenes]
    lengths = [end - start for start, end in intervals]
    # Uniform sampling also catches repeated material across slow dissolves and pans.
    times = [round(float(t), 3) for t in np.arange(min(0.5, duration / 2), duration, max(4, duration / 180))]
    images = sample_frames(path, times)
    report = {"durationSeconds": round(duration, 3), "detectedShots": len(intervals),
              "shotsPerMinute": round(len(intervals) * 60 / duration, 2),
              "medianShotSeconds": round(statistics.median(lengths), 3) if lengths else None,
              "shotBoundariesSeconds": [round(start, 3) for start, _ in intervals],
              "sampleCount": len(images), "audio": audio_profile(path),
              "note": "Shot detector estimates hard cuts; similarity flags require editorial review."}
    if use_models:
        matches = repeated_shots(visual_embeddings(images), times)
        report["similarityReview"] = {"model": "facebook/dinov2-small", "threshold": 0.92,
                                     "flaggedSamples": len(matches), "matches": matches}
    if captions:
        report["imageDescriptions"] = describe_frames(images, times)
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("video", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--models", action="store_true")
    parser.add_argument("--captions", action="store_true")
    args = parser.parse_args()
    report = analyze(args.video, args.models, args.captions)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
