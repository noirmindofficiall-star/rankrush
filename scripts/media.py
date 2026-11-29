"""Download licensed scene media and record provenance for the rendered episode."""
import argparse
import html
import json
import os
from pathlib import Path
import re
import subprocess
import urllib.parse
import urllib.request

API = "https://commons.wikimedia.org/w/api.php"
AGENT = "RankRush/0.1 (https://github.com/noirmindofficiall-star/rankrush)"
MAX_BYTES = 45 * 1024 * 1024

def get_json(url, params, headers=None):
    request = urllib.request.Request(url + "?" + urllib.parse.urlencode(params),
        headers={"User-Agent": AGENT, **(headers or {})})
    with urllib.request.urlopen(request, timeout=35) as response:
        return json.load(response)

def plain(value):
    return html.unescape(re.sub(r"<[^>]*>", " ", value or "")).strip()

def commons_candidates(scene):
    options = {"action": "query", "format": "json", "formatversion": 2,
        "prop": "imageinfo", "iiprop": "url|mime|size|extmetadata"}
    if scene.get("commons_file"):
        data = get_json(API, {**options, "titles": "File:" + scene["commons_file"]})
        for page in data.get("query", {}).get("pages", []):
            yield page
    data = get_json(API, {**options, "generator": "search", "gsrnamespace": 6,
        "gsrsearch": scene["query"], "gsrlimit": 15})
    yield from sorted(data.get("query", {}).get("pages", []), key=lambda p: p.get("index", 100))

def commons_media(scene):
    for page in commons_candidates(scene):
        info = (page.get("imageinfo") or [{}])[0]
        metadata = info.get("extmetadata", {})
        field = lambda name: plain(metadata.get(name, {}).get("value", ""))
        license_name = field("LicenseShortName")
        license_url = field("LicenseUrl")
        author = field("Artist")
        # Limit automatic selection to public domain, CC0, and CC BY.
        if license_name not in {"Public domain", "CC0", "CC0 1.0", "CC BY 2.0", "CC BY 2.5", "CC BY 3.0", "CC BY 4.0"}:
            continue
        if license_name.startswith("CC BY") and (not author or not license_url):
            continue
        mime = info.get("mime", "")
        if mime not in {"image/jpeg", "image/png", "video/webm", "video/ogg", "application/ogg", "video/mp4"}:
            continue
        if not info.get("url") or not 0 < info.get("size", 0) < MAX_BYTES:
            continue
        yield {"provider": "Wikimedia Commons", "title": page["title"],
            "author": author or "See source page", "license": license_name,
            "licenseUrl": license_url or "https://commons.wikimedia.org/wiki/Commons:Reusing_content_outside_Wikimedia",
            "source": info.get("descriptionurl") or "https://commons.wikimedia.org/wiki/" + urllib.parse.quote(page["title"].replace(" ", "_")),
            "url": info["url"], "kind": "image" if mime.startswith("image/") else "video"}

def pexels_media(scene, key):
    headers = {"Authorization": key}
    data = get_json("https://api.pexels.com/v1/videos/search",
        {"query": scene["query"], "per_page": 5, "orientation": "portrait"}, headers)
    for video in data.get("videos", []):
        candidates = [f for f in video.get("video_files", []) if f.get("file_type") == "video/mp4" and 0 < (f.get("width") or 0) <= 1080]
        if candidates:
            best = max(candidates, key=lambda f: f.get("width", 0))
            yield {"provider": "Pexels", "title": scene["query"], "author": video["user"]["name"],
                "license": "Pexels License", "licenseUrl": "https://www.pexels.com/license/",
                "source": video["url"], "url": best["link"], "kind": "video"}
    data = get_json("https://api.pexels.com/v1/search",
        {"query": scene["query"], "per_page": 5, "orientation": "portrait"}, headers)
    for photo in data.get("photos", []):
        yield {"provider": "Pexels", "title": scene["query"], "author": photo["photographer"],
            "license": "Pexels License", "licenseUrl": "https://www.pexels.com/license/",
            "source": photo["url"], "url": photo["src"]["large2x"], "kind": "image"}

def openverse_media(scene):
    data = get_json("https://api.openverse.org/v1/images/",
        {"q": scene["query"], "license": "cc0,pdm,by", "excluded_source": "wikimedia",
         "page_size": 10, "mature": "false", "filter_dead": "true"})
    for item in data.get("results", []):
        key = item.get("license")
        version = item.get("license_version")
        if key not in {"cc0", "pdm", "by"} or not item.get("license_url") or not item.get("foreign_landing_url"):
            continue
        if key == "by" and (not version or not item.get("creator")):
            continue
        if not item.get("url", "").startswith("https://"):
            continue
        yield {"provider": "Openverse (" + str(item.get("source", "source")) + ")",
            "title": item.get("title") or scene["query"], "author": item.get("creator") or "See original source",
            "license": ("CC BY " + version) if key == "by" else ("CC0" if key == "cc0" else "Public domain"),
            "licenseUrl": item["license_url"], "source": item["foreign_landing_url"],
            "url": item["url"], "kind": "image"}

def custom_media(scene):
    # A manually supplied or independently generated image must be in public/.
    path = Path("public") / scene["custom_file"]
    if not path.resolve().is_relative_to(Path("public").resolve()) or not path.is_file():
        raise ValueError("Missing or invalid custom image path")
    if path.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
        raise ValueError("Custom image must be a supported image")
    if not scene.get("custom_credit") or not scene.get("custom_rights"):
        raise ValueError("Custom assets require a credit and rights declaration")
    return {"kind": "image", "file": str(path.relative_to("public")), "provider": "Custom visual",
        "title": scene["label"], "author": scene["custom_credit"], "license": scene["custom_rights"],
        "licenseUrl": scene.get("custom_license_url", ""), "source": scene.get("custom_source", str(path)),
        "changes": "Cropped or animated; integrated into narrated video.", "aiGenerated": bool(scene.get("ai_generated"))}

def download(candidate, stem):
    request = urllib.request.Request(candidate["url"], headers={"User-Agent": AGENT})
    raw = stem.with_suffix(".download")
    target = stem.with_suffix(".mp4" if candidate["kind"] == "video" else ".jpg")
    try:
        with urllib.request.urlopen(request, timeout=45) as response, raw.open("wb") as file:
            size = 0
            while True:
                chunk = response.read(65536)
                if not chunk:
                    break
                size += len(chunk)
                if size > MAX_BYTES:
                    raise ValueError("Media exceeds download limit")
                file.write(chunk)
        command = ["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-an"]
        if candidate["kind"] == "video":
            command += ["-t", "12", "-vf", "scale=1920:1920:force_original_aspect_ratio=decrease:force_divisible_by=2,eq=contrast=1.025:saturation=1.045,unsharp=5:5:0.18", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]
        else:
            command += ["-frames:v", "1", "-vf", "scale=1920:1920:force_original_aspect_ratio=decrease,eq=contrast=1.025:saturation=1.045,unsharp=5:5:0.18", "-q:v", "3"]
        subprocess.run(command + [str(target)], check=True, timeout=90)
        return target
    finally:
        raw.unlink(missing_ok=True)

def select_media(scene, stem, used):
    if scene.get("black"):
        return {"provider": "RankRush", "kind": "black", "title": scene["label"]}
    if scene.get("map_country"):
        return {"provider": "Natural Earth", "kind": "map", "mapCountry": scene["map_country"],
            "title": "Natural Earth country map: " + scene["label"],
            "author": "Natural Earth contributors", "license": "Public domain",
            "licenseUrl": "https://www.naturalearthdata.com/about/terms-of-use/",
            "source": "https://www.naturalearthdata.com/", "changes": "Projected, colored and animated."}
    if scene.get("custom_file"):
        return custom_media(scene)
    key = os.getenv("PEXELS_API_KEY")
    sources = [lambda: pexels_media(scene, key)] if key and not scene.get("documentary") else []
    if scene.get("provider") == "openverse":
        sources.append(lambda: openverse_media(scene))
    sources.append(lambda: commons_media(scene))
    if scene.get("provider") != "openverse":
        sources.append(lambda: openverse_media(scene))
    if key and scene.get("documentary"):
        sources.append(lambda: pexels_media(scene, key))
    for source in sources:
        try:
            for candidate in source():
                if candidate["source"] in used:
                    continue
                try:
                    target = download(candidate, stem)
                    used.add(candidate["source"])
                    return {**candidate, "file": str(target.relative_to("public")),
                        "changes": "Cropped, resized or excerpted; subtle color and sharpness correction; integrated into narrated video."}
                except (OSError, ValueError, subprocess.SubprocessError) as exc:
                    print(f"Media download failed: {type(exc).__name__}")
        except (OSError, ValueError, KeyError) as exc:
            print(f"Media source unavailable: {type(exc).__name__}")
    return {"provider": "RankRush", "kind": "fallback", "title": scene["query"],
        "reason": "No verified licensed media found"}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--scenes", type=Path, required=True)
    args = parser.parse_args()
    scenes = json.loads(args.scenes.read_text(encoding="utf-8"))
    props = json.loads(Path("out/props.json").read_text(encoding="utf-8"))
    words = props["words"]
    starts = [0] + [i + 1 for i, word in enumerate(words[:-1]) if re.search(r"[.!?]$", word["text"])]
    directory = Path("public/media")
    directory.mkdir(parents=True, exist_ok=True)
    results = []
    used = set()
    for index, scene in enumerate(scenes):
        start = scene["startWord"] if "startWord" in scene else starts[scene["sentence"]]
        scene["documentary"] = "sound" in scene
        media = select_media(scene, directory / f"scene-{index}", used)
        results.append({**media, "query": scene["query"], "start": 0 if index == 0 and scene.get("documentary") else words[start]["start"],
            **{key: scene[key] for key in ("still", "overlay", "sound") if key in scene},
            "label": scene["label"], **({"rank": scene["rank"]} if "rank" in scene else {})})
    props["scenes"] = results
    Path("out/props.json").write_text(json.dumps(props, ensure_ascii=False), encoding="utf-8")
    Path("out/media-credits.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    credits = []
    for item in results:
        if item["kind"] not in ("fallback", "black"):
            credits.append(f'{item["title"]} — {item["author"]}\n{item["source"]}\n{item["license"]}: {item["licenseUrl"]}\n{item["changes"]}')
    Path("out/media-credits.txt").write_text("\n\n".join(credits), encoding="utf-8")
    print(json.dumps([{"label": x["label"], "kind": x["kind"], "provider": x["provider"]} for x in results]))

if __name__ == "__main__":
    main()
