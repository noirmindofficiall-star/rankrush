"""Validate a localized episode package and run the free rendering pipeline."""
import argparse
import json
import os
import re
from pathlib import Path
import subprocess
import sys
import math
import shutil

NICHES = {"rankings", "curiosidades", "geografia", "historia", "psicologia", "noticias",
          "motivacao", "terror_misterios", "tecnologia", "historias_biblicas", "viagens", "luxo", "ciencia", "futebol"}

def text(value, name, maximum):
    if not isinstance(value, str) or not value.strip() or len(value) > maximum:
        raise ValueError(f"{name}: text required, maximum {maximum} characters")
    return value.strip()

def strings(value, name, maximum):
    if not isinstance(value, list) or len(value) > maximum:
        raise ValueError(f"{name}: expected list of at most {maximum} entries")
    return [text(item, name, 300) for item in value]

def editorial_direction(scene, index, count, terror):
    role = scene.get("beat", "suspense" if terror else ("hook" if index == 0 else "closing" if index == count - 1 else "explanation"))
    if role not in ("hook", "explanation", "reveal", "humor", "suspense", "closing"):
        raise ValueError("Invalid beat")
    defaults = {
        "hook": ("fade", "push", "impact"), "explanation": ("fade", "pan", "none"),
        "reveal": ("flash", "push", "impact"), "humor": ("cut", "push", "pop"),
        "suspense": ("cut", "still", "none"), "closing": ("fade", "pull", "none"),
    }
    transition, camera, effect = defaults[role]
    result = {"beat": role, "transition": scene.get("transition", transition),
              "camera": scene.get("camera", camera), "effect": scene.get("effect", effect),
              "caption": scene.get("caption", "off" if terror else "highlight")}
    for key, choices in {
        "transition": ("cut", "fade", "flash", "wipe"),
        "camera": ("still", "push", "pull", "pan", "depth"),
        "effect": ("none", "impact", "whoosh", "pop"),
        "caption": ("off", "plain", "animated", "highlight", "selective"),
    }.items():
        if result[key] not in choices:
            raise ValueError(f"Invalid {key}")
    if terror and "camera" not in scene:
        result["camera"] = "still" if scene.get("still") else "push"
    result["enhance"] = scene.get("enhance", "depth" if result["camera"] == "depth" else "natural")
    result["lighting"] = scene.get("lighting", "natural")
    result["shot"] = scene.get("shot", "auto")
    result["music_level"] = scene.get("music_level", "auto")
    for key, choices in {
        "enhance": ("off", "natural", "restore", "depth", "restore_depth"),
        "lighting": ("natural", "soft", "dramatic", "documentary"),
        "shot": ("auto", "wide", "medium", "close", "detail"),
        "music_level": ("auto", "quiet", "normal", "intense", "silent"),
    }.items():
        if result[key] not in choices:
            raise ValueError(f"Invalid {key}")
    if scene.get("overlay"):
        result["overlay"] = text(scene["overlay"], "overlay", 140)
    if "meme_text" in scene:
        if role != "humor":
            raise ValueError("meme_text requires a humor beat")
        result["memeText"] = text(scene["meme_text"], "meme text", 85)
    if "focal_point" in scene:
        point = scene["focal_point"]
        if not isinstance(point, list) or len(point) != 2 or any(type(x) not in (int, float) or not 0 <= x <= 1 for x in point):
            raise ValueError("focal_point requires two normalized coordinates")
        result["focalPoint"] = point
    if "ai_prompt" in scene:
        if scene.get("black") or scene.get("map_country") or scene.get("custom_file"):
            raise ValueError("AI scene cannot also specify black screen, map or custom visual")
        result["ai_prompt"] = text(scene["ai_prompt"], "AI visual prompt", 950)
        result["ai_mode"] = scene.get("ai_mode", "fallback")
        result["ai_model"] = scene.get("ai_model", "sd15_lcm")
        if result["ai_mode"] not in ("fallback", "generate"):
            raise ValueError("Invalid AI visual mode")
        if result["ai_model"] not in ("sd15_lcm", "sd15_openvino", "dreamshaper", "ssd1b", "controlnet", "ip_adapter"):
            raise ValueError("Invalid AI image model")
        seed = scene.get("ai_seed", index+314159)
        if type(seed) is not int or not 0 <= seed < 2**32:
            raise ValueError("AI seed must be an unsigned 32-bit integer")
        result["ai_seed"] = seed
        if result["ai_model"] in ("controlnet", "ip_adapter"):
            result["ai_reference"] = text(scene["ai_reference"], "reference image", 200)
            result["ai_reference_credit"] = text(scene["ai_reference_credit"], "reference credit", 250)
            result["ai_reference_rights"] = text(scene["ai_reference_rights"], "reference rights", 150)
    if "graphic" in scene:
        graphic = scene["graphic"]
        if not isinstance(graphic, dict) or graphic.get("type") not in ("counter", "bars", "timeline"):
            raise ValueError("Invalid graphic")
        kind = graphic["type"]
        clean = {"type": kind, "title": text(graphic["title"], "graphic title", 65)}
        if kind == "counter":
            value = graphic["value"]
            if type(value) not in (int, float) or not -1e9 <= value <= 1e9:
                raise ValueError("Invalid counter")
            clean.update(value=value, unit=text(graphic["unit"], "unit", 15) if graphic.get("unit") else "")
        else:
            items = graphic["items"]
            if not isinstance(items, list) or not 2 <= len(items) <= 5:
                raise ValueError("Graphic requires 2–5 items")
            clean["items"] = []
            for entry in items:
                item = {"label": text(entry["label"], "graphic label", 36)}
                if kind == "bars":
                    value = entry["value"]
                    if type(value) not in (int, float) or not 0 <= value <= 1e9:
                        raise ValueError("Invalid bar value")
                    item["value"] = value
                clean["items"].append(item)
        result["graphic"] = clean
    if "route" in scene:
        points = scene["route"]
        if not scene.get("map_country") or not isinstance(points, list) or not 2 <= len(points) <= 10:
            raise ValueError("Route requires a country map and 2–10 coordinates")
        for point in points:
            if not isinstance(point, list) or len(point) != 2 or any(type(x) not in (int, float) for x in point) or not -180 <= point[0] <= 180 or not -90 <= point[1] <= 90:
                raise ValueError("Invalid route coordinates")
        result["route"] = points
    if "foreground_file" in scene:
        if not scene.get("custom_file") or not scene.get("custom_credit") or not scene.get("custom_rights"):
            raise ValueError("Depth foreground requires a credited custom image")
        result["foreground_file"] = text(scene["foreground_file"], "foreground file", 200)
        result["camera"] = "depth"
    return result

def validate(settings, episode):
    niche = settings["niche"]
    language = settings["language"]
    fmt = settings["format"]
    gender = settings["voice"]
    duration = int(settings["duration"])
    if niche not in NICHES or language not in {"en", "pt", "es"} or fmt not in {"9:16", "16:9"} or gender not in {"male", "female"}:
        raise ValueError("Unsupported niche, language, format or voice")
    terror = niche == "terror_misterios"
    maximum = 180 if fmt == "9:16" else (600 if terror else 300)
    if not 15 <= duration <= maximum:
        raise ValueError("Duration outside supported range")
    theme = text(settings["theme"], "theme", 180)
    country = text(settings["country"], "country", 80)
    brand = settings.get("brand", "").strip()
    if len(brand) > 40:
        raise ValueError("Channel name too long")
    title = text(episode["title"], "title", 100)
    description = text(episode["description"], "description", 2500)
    headline = text(episode.get("headline", theme), "headline", 75)
    keywords = strings(episode.get("keywords", []), "keywords", 25)
    tags = strings(episode.get("tags", []), "tags", 30)
    hashtags = strings(episode.get("hashtags", []), "hashtags", 15)
    sources = strings(episode.get("sources", []), "sources", 30)
    if any(not url.startswith("https://") for url in sources):
        raise ValueError("Factual sources must be HTTPS links")
    caption_mode = settings.get("caption_mode", "auto")
    if caption_mode == "auto":
        caption_mode = episode.get("caption_mode", "auto")
    if caption_mode not in ("auto", "off", "plain", "animated", "highlight", "selective"):
        raise ValueError("Invalid caption mode")
    preview = episode.get("preview_only", False)
    if type(preview) is not bool:
        raise ValueError("preview_only must be boolean")
    scenes = episode["scenes"]
    if not isinstance(scenes, list) or not 2 <= len(scenes) <= (100 if terror else 30):
        raise ValueError("Invalid scene count")
    script_parts = []
    media = []
    start_word = 0
    ranks = []
    for index, scene in enumerate(scenes):
        narration = text(scene["narration"], f"scene {index+1} narration", 1000)
        label = text(scene["label"], f"scene {index+1} label", 65)
        query = text(scene.get("query", "black") if terror and scene.get("black") else scene["query"], f"scene {index+1} query", 150)
        item = {"label": label, "query": query, "startWord": start_word, "format": fmt,
                **editorial_direction(scene, index, len(scenes), terror)}
        if "visual_anchor" in scene:
            anchor = text(scene["visual_anchor"], "visual anchor", 100)
            normalize = lambda word: re.sub(r"[^\w]", "", word.casefold())
            phrase = [normalize(word) for word in anchor.split()]
            tokens = [normalize(word) for word in narration.split()]
            matches = [j for j in range(len(tokens)-len(phrase)+1) if tokens[j:j+len(phrase)] == phrase]
            if not matches or any(not word for word in phrase):
                raise ValueError(f"Scene {index+1}: visual anchor must occur in narration")
            if index == 0 and matches[0] != 0:
                raise ValueError("Opening visual anchor must start the narration")
            item["visualStartWord"] = start_word + matches[0]
            item["visualAnchor"] = anchor
        if terror:
            for key in ("black", "still"):
                if key in scene and type(scene[key]) is not bool:
                    raise ValueError(f"{key} must be boolean")
                item[key] = scene.get(key, False)
            item["overlay"] = text(scene["overlay"], "overlay", 140) if scene.get("overlay") else ""
            item["sound"] = scene.get("sound", "drone")
            if item["sound"] not in ("drone", "wind", "crickets", "whistle_far", "whistle_near", "whistle_inside", "silence", "forest", "farm", "room", "wood"):
                raise ValueError("Unsupported sound cue")
            pause = scene.get("pause_after", 0)
            if type(pause) not in (int, float) or not 0 <= pause <= 10:
                raise ValueError("pause_after must be 0–10 seconds")
            # Historical packages may contain pause markers; do not insert dead air.
            item["pauseAfter"] = 0
        if niche == "rankings":
            rank = scene.get("rank")
            if rank is not None and (type(rank) is not int or not 1 <= rank <= 20):
                raise ValueError("Rank must be an integer from 1 to 20 or null")
            if rank is None and index != 0:
                raise ValueError("Only the opening scene may have a null rank")
            item["rank"] = rank
            if rank is not None:
                ranks.append(rank)
        for key, maximum_length in (("expected_visual",350),("visual_group",80),("location",100),("period",80),("generation_prompt",950)):
            if key in scene:
                item[key] = text(scene[key],key,maximum_length)
        if "time_of_day" in scene:
            if scene["time_of_day"] not in ("day","dusk","night","dawn","unspecified"):
                raise ValueError("Invalid visual time of day")
            item["time_of_day"] = scene["time_of_day"]
        if "media_kind" in scene:
            if scene["media_kind"] not in ("image", "video", "any"):
                raise ValueError("Invalid media kind")
            item["media_kind"] = scene["media_kind"]
        for key in ("commons_file", "provider", "custom_file", "custom_credit", "custom_rights",
                    "custom_license_url", "custom_source", "ai_generated"):
            if key in scene:
                item[key] = scene[key]
        if "map_country" in scene:
            code = scene["map_country"]
            if not isinstance(code, str) or len(code) != 3 or not code.isdigit():
                raise ValueError("map_country must be a 3-digit ISO numeric country code, e.g. 076 for Brazil")
            item["map_country"] = code
            if "map_point" in scene:
                point = scene["map_point"]
                if not isinstance(point, list) or len(point) != 2 or any(type(x) not in (int, float) for x in point) or not -180 <= point[0] <= 180 or not -90 <= point[1] <= 90:
                    raise ValueError("Map point requires longitude and latitude")
                item["map_point"] = point
            if scene.get("map_label"):
                item["map_label"] = text(scene["map_label"], "map label", 80)
        script_parts.append(narration)
        media.append(item)
        start_word += len(narration.split())
    if niche == "rankings" and (not ranks or list(dict.fromkeys(ranks)) != list(range(max(ranks), 0, -1)) or ranks != sorted(ranks, reverse=True)):
        raise ValueError("Ranking scenes must count down consecutively to number one")
    if sum("ai_prompt" in scene for scene in media) > 4:
        raise ValueError("Use at most four generated-image scenes per episode on the free CPU runner")
    script = " ".join(script_parts)
    if len(script) > 7000:
        raise ValueError("Narration exceeds 7000 characters")
    return {"niche": niche, "language": language, "format": fmt, "voice": gender,
            "captionMode": caption_mode, "previewOnly": preview, "duration": duration, "theme": theme, "country": country, "brand": brand,
            "headline": headline, "title": title, "description": description, "keywords": keywords,
            "tags": tags, "hashtags": hashtags, "sources": sources, "script": script, "scenes": media}

def load_config(path, intake=None):
    if path:
        data = json.loads(path.read_text(encoding="utf-8"))
        if intake and (intake/"narration-report.json").is_file():
            report=json.loads((intake/"narration-report.json").read_text(encoding="utf-8"))
            data["settings"]["duration"]=round(float(report["durationSeconds"])+.5)
        return validate(data["settings"], data["episode"])
    settings = {key: os.environ["RR_" + key.upper()] for key in
        ("niche", "language", "format", "voice", "duration", "theme", "country", "brand")}
    settings["caption_mode"] = os.environ.get("RR_CAPTION_MODE", "auto")
    return validate(settings, json.loads(os.environ["RR_PACKAGE"]))

def run_python(path, *args):
    subprocess.run([sys.executable, path, *args], check=True)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", type=Path, help="Local test episode package")
    parser.add_argument("--validate-only", action="store_true")
    parser.add_argument("--intake", type=Path, help="Prepared input folder with original narration and timestamps")
    parser.add_argument("--natural-duration", action="store_true", help="Keep the natural TTS duration")
    args = parser.parse_args()
    if args.intake and not args.file:
        parser.error("--intake requires a planned episode JSON file")
    data = load_config(args.file,args.intake)
    if args.validate_only:
        print("Episode package validated")
        return
    out = Path("out")
    out.mkdir(exist_ok=True)
    (out / "script.txt").write_text(data["script"], encoding="utf-8")
    (out / "scenes.json").write_text(json.dumps(data["scenes"], ensure_ascii=False), encoding="utf-8")
    imported = args.intake and (args.intake/"narration-report.json").is_file()
    if imported:
        report = json.loads((args.intake/"narration-report.json").read_text(encoding="utf-8"))
        words = report["words"]
        if " ".join(data["script"].split()) != " ".join(word["text"] for word in words):
            raise ValueError("Planned narration must preserve every transcribed word in its original order")
        if report["language"] != data["language"]:
            raise ValueError("Imported audio language does not match the episode")
        Path("public").mkdir(exist_ok=True)
        shutil.copyfile(args.intake/"narration.wav",Path("public/narration.wav"))
        frames = math.ceil(float(report["durationSeconds"])*30)+15
        props = {"words":words,"durationInFrames":frames,"language":data["language"],"voice":"original"}
        (out/"props.json").write_text(json.dumps(props,ensure_ascii=False),encoding="utf-8")
        shutil.copyfile(args.intake/"narration-report.json",out/"narration-report.json")
    else:
        target = [] if args.natural_duration else ["--target-seconds",str(data["duration"])]
        run_python("scripts/narrate.py", "--language", data["language"], "--gender", data["voice"],
                   *target, "--script", str(out / "script.txt"), "--country", data["country"],
                   "--niche", data["niche"], "--scenes", str(out / "scenes.json"))
        if args.natural_duration:
            props = json.loads((out/"props.json").read_text(encoding="utf-8"))
            actual = round(props["durationInFrames"]/30)
            maximum = 180 if data["format"]=="9:16" else (600 if data["niche"]=="terror_misterios" else 300)
            if not 15 <= actual <= maximum:
                raise ValueError("Natural narration length exceeds supported format duration")
            data["duration"] = actual
    run_python("scripts/media.py", "--scenes", str(out / "scenes.json"))
    props_path = out / "props.json"
    props = json.loads(props_path.read_text(encoding="utf-8"))
    props.update({key: data[key] for key in ("niche", "format", "headline", "brand", "captionMode")})
    props_path.write_text(json.dumps(props, ensure_ascii=False), encoding="utf-8")
    run_python("scripts/visual_enhance.py")
    run_python("scripts/mix_audio.py")
    credits = (out / "media-credits.txt").read_text(encoding="utf-8")
    audio = (out / "audio-credits.txt").read_text(encoding="utf-8")
    media = json.loads((out / "media-credits.json").read_text(encoding="utf-8"))
    notes = []
    if any(scene["kind"] == "fallback" for scene in media):
        notes.append("Some scenes use fallback cards. Review or replace before publication.")
    if any(scene.get("provider", "") == "NASA Image and Video Library" for scene in media):
        notes.append("Review individual NASA media source rights and credits before publication; avoid implying NASA endorsement.")
    if any(scene.get("provider", "").startswith("Openverse") for scene in media):
        notes.append("Check the original source page for Openverse assets before publication.")
    if any(scene.get("aiGenerated") for scene in media):
        notes.append("Check whether the platform requires a synthetic-media disclosure.")
    if data.get("previewOnly"):
        notes.append("Preview render only; render the final full-resolution version before publishing.")
    if any(scene.get("aiGenerationFailed") for scene in media):
        notes.append("An AI image could not be generated; replacement visual used or fallback card. Review before publication.")
    if not data["sources"]:
        notes.append("No factual source links supplied. Verify facts before publication.")
    description = "\n\n".join([
        data["description"], " ".join(data["hashtags"]),
        "Sources / Fontes:\n" + "\n".join(data["sources"]),
        "Media credits / Créditos:\n" + credits, audio,
    ])
    if len(description) > 5000:
        notes.append("Description exceeds YouTube's 5000-character limit. Condense it while retaining required credits.")
    publication = {"title": data["title"], "description": description, "tags": data["tags"],
        "keywords": data["keywords"], "hashtags": data["hashtags"], "country": data["country"],
        "language": data["language"], "theme": data["theme"], "niche": data["niche"],
        "reviewNotes": notes}
    (out / "publication.json").write_text(json.dumps(publication, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "publication.txt").write_text(
        f'{data["title"]}\n\n{description}\n\nTags: {", ".join(data["tags"])}\n\n'
        + "Review notes / Revisão:\n" + "\n".join(notes), encoding="utf-8")
    (out / "episode.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Episode assets and publication package prepared")

if __name__ == "__main__":
    main()
