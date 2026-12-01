"""Pre-render review of actual selected scene media, using the tested CPU models."""
import argparse
from collections import Counter
import json
from pathlib import Path

from PIL import Image
import cv2

from reference_analysis import sample_frames, visual_embeddings, repeated_shots, describe_frames


def representative_image(scene):
    path = Path("public") / scene["file"]
    if scene["kind"] == "image":
        with Image.open(path) as image:
            return image.convert("RGB")
    capture = cv2.VideoCapture(str(path))
    try:
        fps = capture.get(cv2.CAP_PROP_FPS)
        frames = capture.get(cv2.CAP_PROP_FRAME_COUNT)
        if not fps or not frames:
            raise ValueError(f"Invalid video asset {path}")
        second = min(1.0, (frames - 1) / fps)
    finally:
        capture.release()
    return sample_frames(path, [second])[0]


def assess(scenes, images):
    times = [scene["start"] for scene in scenes]
    fingerprints = Counter(scene.get("quality", {}).get("fingerprint") for scene in scenes
                           if scene.get("quality", {}).get("fingerprint"))
    matches = repeated_shots(visual_embeddings(images), times)
    ratio = len(matches) / max(1, len(images))
    warnings = []
    if ratio >= .45 and len(images) >= 5:
        warnings.append("Excessive visual similarity across distinct scenes")
    if any(count > 2 for count in fingerprints.values()):
        warnings.append("At least one source fingerprint occurs more than twice")
    descriptions = describe_frames(images, times)
    by_time = {scene["start"]: scene for scene in scenes}
    for entry in descriptions:
        scene = by_time[entry["second"]]
        entry["expectedVisual"] = scene.get("expectedVisual", scene.get("query", scene.get("label", "")))
    return {"mediaScenes": len(images), "similarScenePairs": matches,
            "similarSceneFraction": round(ratio, 4), "descriptions": descriptions,
            "warnings": warnings, "status": "needs_editorial_review" if warnings else "screened",
            "note": "DINOv2 flags and Florence descriptions are provisional evidence, not artistic approval."}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--props", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--rendered", type=Path, help="Review scene midpoints in a previously rendered video")
    args = parser.parse_args()
    data = json.loads(args.props.read_text())
    all_scenes = data["scenes"] if isinstance(data, dict) else data
    scenes = [scene for scene in all_scenes if scene["kind"] in ("image", "video") and scene.get("file")]
    report = {"status": "not_applicable", "mediaScenes": len(scenes), "warnings": []}
    if len(scenes) >= 2:
        try:
            if args.rendered:
                ends = {scene["start"]: all_scenes[i+1]["start"] if i+1 < len(all_scenes)
                        else scene.get("end", scene["start"] + .5)
                        for i, scene in enumerate(all_scenes)}
                times = [(scene["start"] + ends[scene["start"]]) / 2 for scene in scenes]
                images = sample_frames(args.rendered, times)
            else:
                images = [representative_image(scene) for scene in scenes]
            report = assess(scenes, images)
        except Exception as error:
            report = {"status": "unavailable", "mediaScenes": len(scenes),
                      "warnings": [f"Editorial model review unavailable: {type(error).__name__}"]}
            print(f"Editorial review unavailable: {type(error).__name__}: {error}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
