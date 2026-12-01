"""Create an editorial sample from the original Puck recording and licensed stock."""
import json
import math
from pathlib import Path
import subprocess
import sys

import media

OUT = Path("out")
PUBLIC = Path("public")
REFERENCE = Path("reference")

# Explicit cuts follow the original Puck word timings, including original pauses.
SHOTS = [
    (0, "Confissão", None, "black", "still", "A história que não existe na internet", "silence"),
    (4.54, "Busca", "Old books placed on an old wooden office table.jpg", "image", "pan", "", "room"),
    (9.8, "Arquivos", "Grossherzogliche Gymnasiums-Bibliothek Mannheim, library book stamp (cropped).jpg", "image", "pull", "", "room"),
    (15.06, "Procedência", "2020 Foto do dia.jpg", "image", "pull", "Relato oral • interior de Alagoas", "wind"),
    (19.42, "Quase meia-noite", "Old alarm clock on the bookshelf - 50233824038.jpg", "image", "push", "23h45", "wood"),
    (23.72, "Depois da meia-noite", "Purple night sky.jpg", "image", "pan", "", "crickets"),
    (27.32, "Aviso", None, "black", "still", "", "silence"),
]


def main():
    OUT.mkdir(exist_ok=True)
    (PUBLIC / "media").mkdir(parents=True, exist_ok=True)
    report = json.loads((REFERENCE / "narration-report.json").read_text())
    assert report["voice"] == "Puck" and report["provider"] == "gemini"
    duration = 30
    words = [word for word in report["words"] if word["end"] <= duration]
    assert words[-1]["text"] == "contada."
    scenes = []
    for i, (start, label, filename, kind, camera, overlay, sound) in enumerate(SHOTS):
        scene = {"start": start, "kind": kind, "label": label, "camera": camera,
                 "still": camera == "still", "transition": "cut", "overlay": overlay,
                 "sound": sound, "shot": "detail" if i == 4 else "wide",
                 "query": filename or label, "expectedVisual": filename or label}
        if filename:
            options = {"commons_file": filename, "query": filename, "format": "16:9"}
            candidates = media.commons_media(options)
            candidate = next((c for c in candidates if c["title"].removeprefix("File:") == filename), None)
            if candidate is None:
                raise RuntimeError(f"Exact licensed media unavailable: {filename}")
            target = media.download(candidate, PUBLIC / "media" / f"shot-{i}")
            scene.update(candidate, file=str(target.relative_to(PUBLIC)))
            scene["quality"] = media.assess_visual(target, "16:9", True)
        scenes.append(scene)
    # Preserve the original recording and music as a single stereo master.
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(REFERENCE / "preview.mp4"),
                    "-t", str(duration), "-vn", "-ar", "48000", "-ac", "2",
                    "-c:a", "pcm_s16le", str(PUBLIC / "puck-original.wav")], check=True)
    props = {"words": words, "durationInFrames": duration * 30, "language": "pt",
             "voice": report["voice"], "niche": "terror_misterios", "format": "16:9",
             "captionMode": "off", "brand": "", "audioFile": "puck-original.wav",
             "scenes": scenes}
    (OUT / "props.json").write_text(json.dumps(props, ensure_ascii=False, indent=2))
    (OUT / "media-credits.json").write_text(json.dumps(scenes, ensure_ascii=False, indent=2))
    (OUT / "narration-report.json").write_text(json.dumps({
        **{key: report[key] for key in ("voice", "provider", "model", "language")},
        "sourceRun": 46420678721, "durationSeconds": duration, "words": words,
        "script": " ".join(word["text"] for word in words), "originalMix": True
    }, ensure_ascii=False, indent=2))
    print(f"Prepared {len(scenes)} scenes and {len(words)} original Puck words")


if __name__ == "__main__":
    main()
