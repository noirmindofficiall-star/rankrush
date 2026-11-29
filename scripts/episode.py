"""Validate a localized episode package and run the free rendering pipeline."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

NICHES = {"rankings", "curiosidades", "geografia", "historia", "psicologia", "noticias",
          "motivacao", "terror_misterios", "tecnologia", "historias_biblicas", "viagens"}

def text(value, name, maximum):
    if not isinstance(value, str) or not value.strip() or len(value) > maximum:
        raise ValueError(f"{name}: text required, maximum {maximum} characters")
    return value.strip()

def strings(value, name, maximum):
    if not isinstance(value, list) or len(value) > maximum:
        raise ValueError(f"{name}: expected list of at most {maximum} entries")
    return [text(item, name, 300) for item in value]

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
        item = {"label": label, "query": query, "startWord": start_word}
        if terror:
            for key in ("black", "still"):
                if key in scene and type(scene[key]) is not bool:
                    raise ValueError(f"{key} must be boolean")
                item[key] = scene.get(key, False)
            item["overlay"] = text(scene["overlay"], "overlay", 140) if scene.get("overlay") else ""
            item["sound"] = scene.get("sound", "drone")
            if item["sound"] not in ("drone", "wind", "crickets", "whistle_far", "whistle_near", "whistle_inside", "silence"):
                raise ValueError("Unsupported sound cue")
            pause = scene.get("pause_after", 0)
            if type(pause) not in (int, float) or not 0 <= pause <= 10:
                raise ValueError("pause_after must be 0–10 seconds")
            item["pauseAfter"] = pause
        if niche == "rankings":
            rank = scene.get("rank")
            if rank is not None and (type(rank) is not int or not 1 <= rank <= 20):
                raise ValueError("Rank must be an integer from 1 to 20 or null")
            if rank is None and index != 0:
                raise ValueError("Only the opening scene may have a null rank")
            item["rank"] = rank
            if rank is not None:
                ranks.append(rank)
        for key in ("commons_file", "provider", "custom_file", "custom_credit", "custom_rights",
                    "custom_license_url", "custom_source", "ai_generated"):
            if key in scene:
                item[key] = scene[key]
        if "map_country" in scene:
            code = scene["map_country"]
            if not isinstance(code, str) or len(code) != 3 or not code.isdigit():
                raise ValueError("map_country must be a 3-digit ISO numeric country code, e.g. 076 for Brazil")
            item["map_country"] = code
        script_parts.append(narration)
        media.append(item)
        start_word += len(narration.split())
    if niche == "rankings" and (not ranks or list(dict.fromkeys(ranks)) != list(range(max(ranks), 0, -1)) or ranks != sorted(ranks, reverse=True)):
        raise ValueError("Ranking scenes must count down consecutively to number one")
    script = " ".join(script_parts)
    if len(script) > 7000:
        raise ValueError("Narration exceeds 7000 characters")
    return {"niche": niche, "language": language, "format": fmt, "voice": gender,
            "duration": duration, "theme": theme, "country": country, "brand": brand,
            "headline": headline, "title": title, "description": description, "keywords": keywords,
            "tags": tags, "hashtags": hashtags, "sources": sources, "script": script, "scenes": media}

def load_config(path):
    if path:
        data = json.loads(path.read_text(encoding="utf-8"))
        return validate(data["settings"], data["episode"])
    settings = {key: os.environ["RR_" + key.upper()] for key in
        ("niche", "language", "format", "voice", "duration", "theme", "country", "brand")}
    return validate(settings, json.loads(os.environ["RR_PACKAGE"]))

def run_python(path, *args):
    subprocess.run([sys.executable, path, *args], check=True)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", type=Path, help="Local test episode package")
    parser.add_argument("--validate-only", action="store_true")
    args = parser.parse_args()
    data = load_config(args.file)
    if args.validate_only:
        print("Episode package validated")
        return
    out = Path("out")
    out.mkdir(exist_ok=True)
    (out / "script.txt").write_text(data["script"], encoding="utf-8")
    (out / "scenes.json").write_text(json.dumps(data["scenes"], ensure_ascii=False), encoding="utf-8")
    run_python("scripts/narrate.py", "--language", data["language"], "--gender", data["voice"],
               "--target-seconds", str(data["duration"]), "--script", str(out / "script.txt"),
               "--country", data["country"], "--niche", data["niche"], "--scenes", str(out / "scenes.json"))
    run_python("scripts/media.py", "--scenes", str(out / "scenes.json"))
    props_path = out / "props.json"
    props = json.loads(props_path.read_text(encoding="utf-8"))
    props.update({key: data[key] for key in ("niche", "format", "headline", "brand")})
    props_path.write_text(json.dumps(props, ensure_ascii=False), encoding="utf-8")
    run_python("scripts/mix_audio.py")
    credits = (out / "media-credits.txt").read_text(encoding="utf-8")
    audio = (out / "audio-credits.txt").read_text(encoding="utf-8")
    media = json.loads((out / "media-credits.json").read_text(encoding="utf-8"))
    notes = []
    if any(scene["kind"] == "fallback" for scene in media):
        notes.append("Some scenes use fallback cards. Review or replace before publication.")
    if any(scene.get("provider", "").startswith("Openverse") for scene in media):
        notes.append("Check the original source page for Openverse assets before publication.")
    if any(scene.get("aiGenerated") for scene in media):
        notes.append("Check whether the platform requires a synthetic-media disclosure.")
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
