"""Generate a publication thumbnail and technical review report from the completed MP4."""
import json
from pathlib import Path
import subprocess
import re
from PIL import Image, ImageDraw, ImageFont, ImageOps

OUT = Path("out")

def thumbnail(props, episode):
    scenes = props.get("scenes", [])
    candidates = [s for s in scenes if s["kind"] in ("image", "video", "map")]
    scene = max(candidates, key=lambda s: s.get("quality", {}).get("score", 50)) if candidates else None
    second = (scene["start"] + .2) if scene else 0
    source = OUT / "thumbnail-source.png"
    if scene and scene.get("file") and scene["kind"] == "image":
        background = Image.open(Path("public") / scene.get("originalFile",scene["file"])).convert("RGB")
    else:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(second), "-i", str(OUT/"video.mp4"),
                        "-frames:v", "1", str(source)], check=True)
        background = Image.open(source).convert("RGB")
    size = (1280, 720) if episode["format"] == "16:9" else (720, 1280)
    canvas = ImageOps.fit(background, size)
    shadow = Image.new("RGBA", size)
    draw = ImageDraw.Draw(shadow)
    for y in range(size[1]):
        alpha = int(25+185*(y/size[1])**1.5)
        draw.line((0,y,size[0],y), fill=(0,0,0,alpha))
    canvas = Image.alpha_composite(canvas.convert("RGBA"), shadow)
    draw = ImageDraw.Draw(canvas)
    title = episode.get("headline") or episode["title"]
    font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    for font_size in range(110 if size[0]>size[1] else 83, 23, -3):
        font = ImageFont.truetype(font_path, font_size)
        lines = [""]
        for word in title.split():
            if draw.textlength((lines[-1]+" "+word).strip(), font=font) > size[0]*.84 and lines[-1]:
                lines.append(word)
            else:
                lines[-1] = (lines[-1]+" "+word).strip()
        if len(lines) <= 3 and all(draw.textlength(line,font=font) <= size[0]*.84 for line in lines):
            break
    line_height = font_size+12
    y = size[1]-int(size[1]*.10)-len(lines)*line_height
    accents = {"terror_misterios":"#D2C5A3", "rankings":"#FFDA42", "luxo":"#D6B76B", "ciencia":"#8DE5FF", "futebol":"#B8FD53"}
    accent = accents.get(episode["niche"], "#ffffff")
    for line in lines:
        draw.text((int(size[0]*.08),y), line, font=font, fill=accent, stroke_width=2, stroke_fill="#111111")
        y += line_height
    canvas.convert("RGB").save(OUT/"thumbnail.jpg", quality=94, optimize=True)
    source.unlink(missing_ok=True)

def review(props, episode):
    probe = json.loads((OUT/"probe.json").read_text())
    mix = json.loads((OUT/"mix-report.json").read_text())
    duration = float(probe["format"]["duration"])
    warnings = []
    critical = []
    scenes = props.get("scenes", [])
    semantic_checked = 0
    if abs(duration - episode["duration"]) > 1:
        critical.append("Final video duration differs from planned duration")
    if any(scene["start"] < 0 or scene["start"] >= duration for scene in scenes) or any(b["start"] <= a["start"] for a, b in zip(scenes, scenes[1:])):
        critical.append("Scene timeline is invalid")
    for i, scene in enumerate(scenes):
        quality = scene.get("quality")
        for detail in scene.get("enhancement", []):
            if "unavailable" in detail or "limit reached" in detail:
                warnings.append(f"Scene {i+1}: {detail}")
        if scene["kind"] == "fallback":
            critical.append(f"Scene {i+1}: no acceptable replacement visual")
        if scene.get("expectedVisual") and scene["kind"] in ("image", "video"):
            if quality and "semanticSimilarity" in quality:
                semantic_checked += 1
                if quality["semanticSimilarity"] < .20:
                    critical.append(f"Scene {i+1}: visual relevance score below threshold")
                if any(score < .17 for score in quality.get("semanticDetails", {}).values()):
                    critical.append(f"Scene {i+1}: required visual detail below threshold")
            elif scene.get("provider") != "Custom visual":
                warnings.append(f"Scene {i+1}: visual relevance requires review")
        if quality and (quality["cropRetention"] < .4 or min(quality["width"],quality["height"]) < 480 or quality["sharpness"] < 2):
            warnings.append(f"Scene {i+1}: low visual quality or substantial crop")
        if quality and quality["brightness"] < (15 if episode["niche"]=="terror_misterios" else 32):
            warnings.append(f"Scene {i+1}: very dark source")
    words = props.get("words", [])
    if any(len(w["text"]) > 28 for w in words):
        warnings.append("Long subtitle words may require visual review")
    if any(w["end"] < w["start"] or w["start"] < 0 or w["end"] > duration+.1 for w in words) or any(b["start"] < a["start"] for a,b in zip(words, words[1:])):
        critical.append("Invalid subtitle timing")
    if props.get("voice") == "original" and " ".join(w["text"] for w in words) != " ".join(episode["script"].split()):
        critical.append("Original narration transcript changed")
    if not -19 <= float(mix["output_i"]) <= -13 or float(mix["output_tp"]) > -1:
        critical.append("Audio mastering outside target")
    # Decode the final file to catch broken frames/audio.
    decoded = subprocess.run(["ffmpeg", "-hide_banner", "-v", "error", "-i", str(OUT/"video.mp4"), "-f", "null", "-"],
                             capture_output=True, text=True)
    if decoded.returncode or decoded.stderr.strip():
        critical.append("Decoder reported errors")
    black = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(OUT/"video.mp4"), "-an", "-vf",
        "blackdetect=d=0.5:pix_th=0.10", "-f", "null", "-"], capture_output=True, text=True)
    intervals = [{"start": float(a), "end": float(b)} for a,b in re.findall(r"black_start:([0-9.]+) black_end:([0-9.]+)", black.stderr)]
    for interval in intervals:
        planned_black = any(scene["kind"] == "black" and interval["start"] >= scene["start"]-.2 and interval["end"] <= (scenes[i+1]["start"] if i+1<len(scenes) else duration)+.2 for i,scene in enumerate(scenes))
        if not planned_black:
            warnings.append(f"Unplanned black interval {interval['start']:.1f}–{interval['end']:.1f} seconds")
    editorial_path = OUT / "editorial-report.json"
    editorial = json.loads(editorial_path.read_text()) if editorial_path.is_file() else None
    if editorial:
        warnings.extend(editorial.get("warnings", []))
    report = {"previewOnly": episode.get("previewOnly",False), "blackIntervals": intervals, "durationSeconds": duration, "expectedSeconds": episode["duration"], "audioLUFS": mix["output_i"],
              "truePeakDb": mix["output_tp"], "sceneCount": len(scenes), "warnings": warnings,
              "criticalIssues": critical, "semanticCheckedScenes": semantic_checked,
              "editorialReview": editorial.get("status") if editorial else "not_run",
              "status": "needs_review" if critical or warnings else "technical_checks_passed",
              "note": "Visual relevance, subtitle layout and intentional black frames require human review."}
    (OUT/"quality-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    if decoded.returncode:
        raise RuntimeError("Final video could not be decoded")

def main():
    props = json.loads((OUT/"props.json").read_text())
    episode = json.loads((OUT/"episode.json").read_text())
    thumbnail(props, episode)
    review(props, episode)

if __name__ == "__main__":
    main()
