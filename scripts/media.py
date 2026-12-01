"""Download licensed scene media and record provenance for the rendered episode."""
import argparse
import html
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import math
import subprocess
import time
import urllib.parse
import urllib.request
import numpy as np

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
        {"query": scene["query"], "per_page": 5, "orientation": "landscape" if scene.get("format") == "16:9" else "portrait"}, headers)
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

def pixabay_query(endpoint, params, key):
    # Pixabay requires API responses to be cached for 24 hours.
    cache = Path(".rankrush-cache/pixabay")
    cache.mkdir(parents=True, exist_ok=True)
    cache_id = hashlib.sha256((endpoint + "?" + urllib.parse.urlencode(params)).encode()).hexdigest()
    path = cache / (cache_id + ".json")
    if path.is_file() and time.time() - path.stat().st_mtime < 86400:
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
    data = get_json(endpoint, {**params, "key": key})
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data), encoding="utf-8")
    temporary.replace(path)
    return data

def pixabay_media(scene, key):
    params = {"q": scene["query"][:100], "safesearch": "true", "per_page": 5}
    license_url = "https://pixabay.com/service/license-summary/"
    videos = pixabay_query("https://pixabay.com/api/videos/", params, key)
    for item in videos.get("hits", []):
        candidates = [item.get("videos", {}).get(size, {}) for size in ("medium", "small", "tiny")]
        best = next((file for file in candidates if file.get("url", "").startswith("https://")
                     and 0 < file.get("size", 0) < MAX_BYTES), None)
        if best and item.get("pageURL") and item.get("user"):
            yield {"provider": "Pixabay", "title": item.get("tags") or scene["query"],
                   "author": item["user"], "license": "Pixabay Content License",
                   "licenseUrl": license_url, "source": item["pageURL"],
                   "url": best["url"], "kind": "video"}
    orientation = "horizontal" if scene.get("format") == "16:9" else "vertical"
    images = pixabay_query("https://pixabay.com/api/", {**params, "image_type": "photo",
                           "orientation": orientation}, key)
    for item in images.get("hits", []):
        url = item.get("largeImageURL") or item.get("webformatURL")
        if url and url.startswith("https://") and item.get("pageURL") and item.get("user"):
            yield {"provider": "Pixabay", "title": item.get("tags") or scene["query"],
                   "author": item["user"], "license": "Pixabay Content License",
                   "licenseUrl": license_url, "source": item["pageURL"],
                   "url": url, "kind": "image"}

def nasa_media(scene):
    # NASA's Image and Video Library is public; individual source rights still need review.
    base = "https://images-api.nasa.gov"
    query_terms = set(re.findall(r"[A-Za-z0-9]{3,}", scene["query"].casefold()))
    kinds = (scene["media_kind"],) if scene.get("media_kind") in ("image", "video") else ("video", "image")
    for kind in kinds:
        data = get_json(base + "/search", {"q": scene["query"], "media_type": kind, "page_size": 5})
        for item in data.get("collection", {}).get("items", []):
            metadata = (item.get("data") or [{}])[0]
            nasa_id = metadata.get("nasa_id", "")
            center = metadata.get("center", "")
            if not re.fullmatch(r"[A-Za-z0-9 _.-]{1,300}", nasa_id) or not center:
                continue
            searchable = " ".join([str(metadata.get("title") or ""), *(str(item) for item in (metadata.get("keywords") or []))])
            asset_terms = set(re.findall(r"[A-Za-z0-9]{3,}", searchable.casefold()))
            if len(query_terms) > 1 and len(query_terms & asset_terms) < 2:
                continue
            rights = " ".join(str(metadata.get(field, "")) for field in ("copyright", "description", "secondary_creator"))
            if re.search(r"copyright|all rights reserved|used with permission|courtesy of", rights, re.I):
                continue
            manifest = get_json(base + "/asset/" + urllib.parse.quote(nasa_id, safe=""), {})
            extensions = (".mp4",) if kind == "video" else (".jpg", ".jpeg", ".png")
            urls = [entry.get("href", "") for entry in manifest.get("collection", {}).get("items", [])]
            urls = [url.replace("http://", "https://", 1) for url in urls
                    if urllib.parse.urlparse(url).hostname in {"images-assets.nasa.gov", "images.nasa.gov"}
                    and urllib.parse.urlparse(url).path.lower().endswith(extensions)]
            if not urls:
                continue
            raw_url = min(urls, key=lambda value: (0 if "~medium." in value else 1 if "~small." in value else 2 if "~large." in value else 3))
            parts = urllib.parse.urlsplit(raw_url)
            url = urllib.parse.urlunsplit(parts._replace(path=urllib.parse.quote(parts.path, safe="/%")))
            creator = metadata.get("photographer") or metadata.get("secondary_creator")
            yield {"provider": "NASA Image and Video Library",
                   "title": metadata.get("title") or scene["query"],
                   "author": "NASA/" + center + ("; " + creator if creator else ""),
                   "license": "NASA media use guidelines (review individual source)",
                   "licenseUrl": "https://www.nasa.gov/nasa-brand-center/images-and-media/",
                   "source": "https://images.nasa.gov/details/" + urllib.parse.quote(nasa_id, safe=""),
                   "url": url, "kind": kind}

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

def assess_visual(path, fmt, documentary=False):
    probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height", "-of", "json", str(path)],
        capture_output=True, text=True, check=True, timeout=20)
    stream = json.loads(probe.stdout)["streams"][0]
    width, height = stream["width"], stream["height"]
    frame = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-frames:v", "1",
        "-vf", "scale=64:64,format=gray", "-f", "rawvideo", "-"], capture_output=True, check=True, timeout=20)
    pixels = np.frombuffer(frame.stdout, dtype=np.uint8).reshape(64, 64).astype(np.float32)
    sharpness = float(np.mean(np.abs(np.diff(pixels, axis=0))) + np.mean(np.abs(np.diff(pixels, axis=1))))
    brightness = float(pixels.mean())
    aspect = 16/9 if fmt == "16:9" else 9/16
    crop = min((width/height)/aspect, aspect/(width/height))
    score = 35 * min(width/1080, height/1080, 1) + 25 * crop + min(sharpness, 30)
    if brightness < (15 if documentary else 32) or brightness > 240:
        score -= 25
    if sharpness < 2:
        score -= 25
    small = pixels.reshape(8,8,8,8).mean(axis=(1,3))
    fingerprint = "".join("1" if x >= small.mean() else "0" for x in small.flat)
    return {"width": width, "height": height, "brightness": round(brightness, 2),
            "sharpness": round(sharpness, 2), "cropRetention": round(crop, 3),
            "score": round(score, 2), "fingerprint": fingerprint}

def relevance(candidate, query):
    tokens = lambda value: set(re.findall(r"\w{3,}", value.casefold()))
    words = tokens(query)
    return 12 * len(words & tokens(candidate["title"])) / max(1, len(words))

def generated_media(scene, stem):
    from generate_image import generate_scene_image
    target = stem.with_name(stem.name + "-ai").with_suffix(".jpg")
    candidate = generate_scene_image(scene, target)
    candidate["quality"] = assess_visual(target, scene.get("format"), scene.get("documentary", False))
    return candidate

def try_generate(scene, stem):
    try:
        return generated_media(scene, stem)
    except Exception as error:
        scene["aiGenerationFailed"] = type(error).__name__
        print("Local AI image generation unavailable:", type(error).__name__)
        return None

def visual_description(scene):
    description = scene.get("expected_visual")
    time_of_day = scene.get("time_of_day")
    if description and time_of_day in {"day", "dusk", "night", "dawn"}:
        # The structured time is authoritative when the model prose contradicts it.
        description = re.sub(r"\b(?:daylight|daytime|dusk|sunset|nighttime|night|dawn|sunrise)\b",
                             time_of_day, description, flags=re.IGNORECASE)
        if time_of_day not in description.casefold().split():
            description += ", " + time_of_day + " lighting"
    return description

def reuse_compatible_image(scene, stem, candidates):
    """Reuse a previously cleared still only after checking this scene's description."""
    expected = visual_description(scene)
    if not expected or scene.get("media_kind") == "video":
        return None
    from semantic_visual import review, accepted
    group = scene.get("visual_group")
    time_of_day = scene.get("time_of_day", "unspecified")
    eligible = []
    def reuse_identity(item):
        return item.get("quality", {}).get("fingerprint") or item.get("source") or item.get("file")
    recent = {reuse_identity(item) for item in candidates[-3:]}
    for item in reversed(candidates):
        if item.get("kind") != "image" or not item.get("file") or not item.get("quality"):
            continue
        if item.get("custom") or not item.get("license"):
            continue
        if scene.get("documentary") and (reuse_identity(item) in recent or
                sum(reuse_identity(previous) == reuse_identity(item) for previous in candidates) >= 2):
            continue
        prior_time = item.get("time_of_day", "unspecified")
        if time_of_day != "unspecified" and prior_time not in ("unspecified", time_of_day):
            continue
        if time_of_day == "night" and item["quality"].get("brightness", 0) > 155:
            continue
        eligible.append(item)
    eligible.sort(key=lambda item: item.get("visualGroup") == group, reverse=True)
    best = None
    seen = set()
    for item in eligible:
        identity = (item.get("reusedMedia") or item["file"]) if item.get("aiGenerated") else item.get("source", item["file"])
        if identity in seen:
            continue
        seen.add(identity)
        if len(seen) > 8:
            break
        source = Path("public") / item["file"]
        if not source.is_file():
            continue
        score, details = review(source, "image", expected)
        if accepted(score, details) and (best is None or score > best[0]):
            best = (score, details, item, source)
    if best is None:
        return None
    score, details, item, source = best
    target = stem.with_name(stem.name + "-reused").with_suffix(source.suffix)
    shutil.copyfile(source, target)
    quality = {**item["quality"], "semanticSimilarity": round(score,4),
               "semanticDetails": {key:round(value,4) for key,value in details.items()}}
    return {**item, "file": str(target.relative_to("public")), "quality": quality,
            "reusedMedia": source.name,
            "replacementReason": "Previously verified image passed relevance check for this scene",
            "changes": item["changes"] + " Reused in a separately validated scene."}

def select_media(scene, stem, used, fingerprints=None, generation_budget=None, retry=True, reference_groups=None, accepted_media=None):
    fingerprints = fingerprints if fingerprints is not None else set()
    expected = visual_description(scene)
    rejected_semantic = 0

    if scene.get("black"):
        return {"provider": "RankRush", "kind": "black", "title": scene["label"]}
    if scene.get("map_country"):
        return {"provider": "Natural Earth", "kind": "map", "mapCountry": scene["map_country"],
            "title": "Natural Earth country map: " + scene["label"],
            **({"mapPoint": scene["map_point"]} if scene.get("map_point") else {}),
            **({"mapLabel": scene["map_label"]} if scene.get("map_label") else {}),
            "author": "Natural Earth contributors", "license": "Public domain",
            "licenseUrl": "https://www.naturalearthdata.com/about/terms-of-use/",
            "source": "https://www.naturalearthdata.com/", "changes": "Projected, colored and animated."}
    if scene.get("custom_file"):
        result = custom_media(scene)
        if scene.get("foreground_file"):
            layer = Path("public") / scene["foreground_file"]
            if not layer.resolve().is_relative_to(Path("public").resolve()) or not layer.is_file() or layer.suffix.lower() not in (".png", ".webp"):
                raise ValueError("Invalid depth foreground")
            result["foregroundFile"] = str(layer.relative_to("public"))
        result["quality"] = assess_visual(Path("public") / result["file"], scene.get("format"), scene.get("documentary", False))
        return result
    if scene.get("ai_prompt") and scene.get("ai_mode") == "generate":
        generated = try_generate(scene, stem)
        if generated:
            return generated
    key = os.getenv("PEXELS_API_KEY")
    pixabay_key = os.getenv("PIXABAY_API_KEY")
    sources = []
    if scene.get("provider") == "nasa":
        sources.append(lambda: nasa_media(scene))
    if pixabay_key and scene.get("provider") == "pixabay":
        sources.append(lambda: pixabay_media(scene, pixabay_key))
    if key and not scene.get("documentary"):
        sources.append(lambda: pexels_media(scene, key))
    if scene.get("provider") == "openverse":
        sources.append(lambda: openverse_media(scene))
    sources.append(lambda: commons_media(scene))
    if scene.get("provider") != "openverse":
        sources.append(lambda: openverse_media(scene))
    if key and scene.get("documentary"):
        sources.append(lambda: pexels_media(scene, key))
    if pixabay_key and scene.get("provider") != "pixabay":
        sources.append(lambda: pixabay_media(scene, pixabay_key))
    for source in sources:
        try:
            best = None
            attempts = 0
            for candidate in source():
                if candidate["source"] in used:
                    continue
                if scene.get("media_kind") in ("image", "video") and candidate["kind"] != scene["media_kind"]:
                    continue
                attempts += 1
                if attempts > 3:
                    break
                try:
                    target = download(candidate, stem.with_name(stem.name + f"-{attempts}"))
                    quality = assess_visual(target, scene.get("format"), scene.get("documentary", False))
                    if (quality["brightness"] < 8 or quality["sharpness"] < 0.3
                            or (scene.get("time_of_day") == "night" and quality["brightness"] > 155)):
                        target.unlink(missing_ok=True)
                        continue
                    fingerprint = quality["fingerprint"]
                    if any(sum(a != b for a,b in zip(fingerprint, old)) <= 3 for old in fingerprints):
                        target.unlink(missing_ok=True)
                        continue
                    score = quality["score"] + relevance(candidate, scene["query"])
                    if expected:
                        from semantic_visual import review, accepted
                        visual_score, detail_scores = review(target, candidate["kind"], expected)
                        quality["semanticSimilarity"] = round(visual_score, 4)
                        quality["semanticDetails"] = {key: round(value, 4) for key, value in detail_scores.items()}
                        if not accepted(visual_score, detail_scores):
                            rejected_semantic += 1
                            target.unlink(missing_ok=True)
                            continue
                        score += 180 * visual_score + 80 * min(detail_scores.values(), default=visual_score)
                    explicit = scene.get("commons_file")
                    if explicit and candidate["title"].removeprefix("File:").replace("_", " ").casefold() == explicit.replace("_", " ").casefold():
                        score += 1000
                    if best is None or score > best[0]:
                        if best:
                            best[1].unlink(missing_ok=True)
                        best = (score, target, candidate, quality)
                    else:
                        target.unlink(missing_ok=True)
                except (OSError, ValueError, subprocess.SubprocessError) as exc:
                    print(f"Media download failed: {type(exc).__name__}")
        except (OSError, ValueError, KeyError) as exc:
            print(f"Media source unavailable: {type(exc).__name__}")
        if best:
            _, target, candidate, quality = best
            used.add(candidate["source"])
            fingerprints.add(quality["fingerprint"])
            return {**candidate, "file": str(target.relative_to("public")), "quality": quality,
                "changes": "Cropped, resized or excerpted; subtle color and sharpness correction; integrated into narrated video."}
    if expected and retry:
        stopwords = {"a","an","the","and","of","with","at","in","on","near","surrounding"}
        compact = " ".join(word for word in re.findall(r"\w+", expected) if word.lower() not in stopwords)
        compact = " ".join(compact.split()[:5])
        alternatives = list(dict.fromkeys((compact, expected.rstrip(".")[:100])))
        for alternative in alternatives:
            if not alternative or alternative.casefold() == scene["query"].casefold():
                continue
            alternate_scene = {**scene, "query": alternative}
            alternate_scene.pop("ai_prompt", None)
            alternate_scene.pop("generation_prompt", None)
            alternate = select_media(alternate_scene, stem.with_name(stem.name + "-alt-" + str(alternatives.index(alternative))),
                                     used, fingerprints, retry=False)
            if alternate["kind"] != "fallback":
                alternate["replacementQuery"] = alternative
                return alternate
            rejected_semantic += alternate.get("semanticRejectedCount", 0)
    if scene.get("ai_prompt") and scene.get("ai_mode") == "fallback":
        generated = try_generate(scene, stem)
        if generated:
            return generated
    if (expected and scene.get("generation_prompt") and generation_budget is not None
            and generation_budget[0] > 0 and not scene.get("ai_prompt")
            and scene.get("media_kind") != "video"):
        generation_budget[0] -= 1
        prompt = scene["generation_prompt"]
        if scene.get("time_of_day") not in (None, "unspecified"):
            prompt = re.sub(r"\b(?:daylight|daytime|dusk|sunset|nighttime|night|dawn|sunrise)\b",
                            scene["time_of_day"], prompt, flags=re.IGNORECASE)
            prompt += ", lighting and time of day: " + scene["time_of_day"]
        context = ", ".join(scene[key] for key in ("location", "period", "shot") if scene.get(key) not in (None, "unspecified", "auto"))
        prompt = "Realistic documentary photograph. Clearly visible " + expected + ". " + context + ". " + prompt
        generation_scene = {**scene, "ai_model": "sd15_lcm", "ai_prompt": prompt, "detailed_generation": True,
                            "ai_seed": int(hashlib.sha256(prompt.encode()).hexdigest()[:8], 16)}
        group = scene.get("visual_group")
        reference = reference_groups.get(group) if reference_groups and group else None
        if reference:
            generation_scene.update({
                "ai_model": "ip_adapter", "ai_reference": reference["file"],
                "ai_reference_credit": reference["author"],
                "ai_reference_rights": reference["license"],
            })
        generated = try_generate(generation_scene, stem)
        if generated:
            from semantic_visual import review, accepted
            target = Path("public") / generated["file"]
            score, detail_scores = review(target, "image", expected)
            generated["quality"]["semanticSimilarity"] = round(score, 4)
            generated["quality"]["semanticDetails"] = {key: round(value, 4) for key, value in detail_scores.items()}
            if accepted(score, detail_scores):
                generated["replacementReason"] = "No licensed candidate passed visual validation"
                if reference:
                    generated["referenceGroup"] = group
                    generated["referenceFile"] = reference["file"]
                return generated
            target.unlink(missing_ok=True)
            rejected_semantic += 1
            scene["aiGenerationFailed"] = "VisualMismatch"
        else:
            scene["aiGenerationFailed"] = generation_scene.get("aiGenerationFailed", "GenerationUnavailable")
    if expected and accepted_media and not scene.get("ai_prompt"):
        reused = reuse_compatible_image(scene, stem, accepted_media)
        if reused:
            return reused
    return {"provider": "RankRush", "kind": "fallback", "title": scene["query"],
        "reason": "No media passed visual-textual validation" if rejected_semantic else "No verified licensed media found",
        "semanticRejectedCount": rejected_semantic}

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
    fingerprints = set()
    documentary = any("sound" in scene for scene in scenes)
    maximum = min(16, max(4, math.ceil(len(scenes)/4))) if documentary else 4
    generation_budget = [max(0, maximum - sum(bool(scene.get("ai_prompt")) for scene in scenes))]
    reference_groups = {}
    for index, scene in enumerate(scenes):
        start = scene.get("visualStartWord", scene["startWord"]) if "startWord" in scene else starts[scene["sentence"]]
        scene["documentary"] = "sound" in scene
        media = select_media(scene, directory / f"scene-{index}", used, fingerprints, generation_budget,
                             reference_groups=reference_groups, accepted_media=results if documentary else None)
        group = scene.get("visual_group")
        if group and media["kind"] == "image" and media.get("file") and (media.get("aiGenerated") or media.get("license") in {"Public domain", "CC0", "CC0 1.0"}):
            reference_groups.setdefault(group, media)
        results.append({**media, "query": scene["query"], "start": 0 if index == 0 else words[start]["start"],
            **{key: scene[key] for key in ("still", "overlay", "sound", "beat", "transition", "camera", "effect", "caption", "graphic", "route", "enhance", "lighting", "shot", "music_level", "memeText", "focalPoint", "visualAnchor", "aiGenerationFailed") if key in scene},
            "label": scene["label"], **({"rank": scene["rank"]} if "rank" in scene else {}),
            **({"expectedVisual": scene["expected_visual"]} if scene.get("expected_visual") else {}),
            **({"visualGroup": group} if group else {}),
            **{key: scene[key] for key in ("time_of_day", "location", "period") if key in scene}})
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
