"""Natural reframing and bounded, optional local AI enhancement for scene media."""
import functools
import json
from pathlib import Path
import urllib.request
import urllib.error
import time
import shutil
import subprocess

import cv2
import numpy as np
from PIL import Image, ImageOps, ImageDraw, ImageFont

PUBLIC = Path("public")
OUT = Path("out")
MODELS = Path(".rankrush-models")
MAX_AI_SCENES = 8

def subject_point(image):
    """Prefer a prominent face; otherwise use a spatially weighted detail map."""
    sample = image.copy()
    sample.thumbnail((480, 480))
    gray = cv2.cvtColor(np.asarray(sample.convert("RGB")), cv2.COLOR_RGB2GRAY)
    h, w = gray.shape
    face_model = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    faces = face_model.detectMultiScale(gray, scaleFactor=1.12, minNeighbors=5, minSize=(28, 28))
    if len(faces):
        x, y, fw, fh = max(faces, key=lambda box: box[2]*box[3])
        return [float(np.clip((x+fw/2)/w,.15,.85)), float(np.clip((y+fh*.65)/h,.15,.85))]
    gradients = cv2.Laplacian(gray, cv2.CV_32F)
    detail = cv2.GaussianBlur(np.abs(gradients), (0,0), 5)
    yy, xx = np.mgrid[0:h, 0:w]
    weight = (detail + 1) * np.exp(-((xx/w-.5)**2+(yy/h-.5)**2)*3)
    return [round(float(np.sum(weight*xx)/np.sum(weight)/w),3), round(float(np.sum(weight*yy)/np.sum(weight)/h),3)]

def natural_restore(image):
    """Restrained denoising and upscaling, without generating new detail."""
    rgb = np.asarray(image.convert("RGB"))
    h, w = rgb.shape[:2]
    if min(h,w) >= 640:
        return image
    factor = min(2, 1080/min(h,w), 1920/max(h,w))
    if factor <= 1:
        return image
    clean = cv2.bilateralFilter(rgb, 5, 10, 10)
    return Image.fromarray(cv2.resize(clean, None, fx=factor, fy=factor, interpolation=cv2.INTER_CUBIC))

@functools.lru_cache(maxsize=1)
def segmentation_session():
    from rembg import new_session
    return new_session("u2netp", providers=["CPUExecutionProvider"])

def foreground_mask(image):
    from rembg import remove
    return remove(image.convert("RGB"), session=segmentation_session(), only_mask=True).convert("L")

@functools.lru_cache(maxsize=1)
def depth_estimator():
    from transformers import pipeline
    return pipeline("depth-estimation", model="depth-anything/Depth-Anything-V2-Small-hf", device=-1)

def estimate_depth(image):
    return depth_estimator()(image.convert("RGB"))["depth"].convert("L")

@functools.lru_cache(maxsize=1)
def restoration_model():
    import torch
    from spandrel import ModelLoader, ImageModelDescriptor
    MODELS.mkdir(exist_ok=True)
    path = MODELS / "realesr-general-x4v3.pth"
    if not path.exists():
        temporary = path.with_suffix(".part")
        try:
            url = "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesr-general-x4v3.pth"
            for attempt in range(3):
                try:
                    request = urllib.request.Request(url if attempt == 0 else url + "?retry=" + str(time.time_ns()),
                                                     headers={"Cache-Control": "no-cache"})
                    with urllib.request.urlopen(request, timeout=90) as response, temporary.open("wb") as destination:
                        shutil.copyfileobj(response, destination)
                    temporary.replace(path)
                    break
                except (urllib.error.URLError, TimeoutError) as error:
                    temporary.unlink(missing_ok=True)
                    if attempt == 2:
                        raise
                    print("Restoration model download retry:", type(error).__name__)
                    time.sleep(2 ** attempt)
        finally:
            temporary.unlink(missing_ok=True)
    model = ModelLoader().load_from_file(str(path))
    if not isinstance(model, ImageModelDescriptor):
        raise RuntimeError("Unexpected restoration architecture")
    return model.to(torch.device("cpu")).eval()

def ai_restore(image):
    import torch
    # Compact model, bounded input and output, blend with the original to preserve texture.
    limited = image.convert("RGB")
    limited.thumbnail((480,480), Image.Resampling.LANCZOS)
    tensor = torch.from_numpy(np.asarray(limited).copy()).float().permute(2,0,1).unsqueeze(0)/255
    with torch.inference_mode():
        result = restoration_model()(tensor).clamp(0,1)
    result = Image.fromarray((result[0].permute(1,2,0).cpu().numpy()*255).round().astype(np.uint8))
    original = image.resize(result.size, Image.Resampling.LANCZOS)
    return Image.blend(original, result, .45)

def depth_layers(image):
    """Create aligned foreground/background; use depth only to calibrate subtle motion."""
    sample = image.convert("RGB")
    sample.thumbnail((960,960), Image.Resampling.LANCZOS)
    mask = foreground_mask(sample).resize(sample.size, Image.Resampling.BILINEAR)
    depth = np.asarray(estimate_depth(sample).resize(sample.size, Image.Resampling.BILINEAR), dtype=np.float32)
    alpha = np.asarray(mask)
    coverage = float(np.mean(alpha>128))
    if not .04 <= coverage <= .62:
        raise ValueError("Unreliable foreground coverage")
    foreground = sample.convert("RGBA")
    foreground.putalpha(mask)
    binary = cv2.dilate((alpha>100).astype(np.uint8)*255, np.ones((9,9),np.uint8))
    background = Image.fromarray(cv2.inpaint(np.asarray(sample),binary,4,cv2.INPAINT_TELEA))
    separation = abs(float(np.mean(depth[alpha>128])-np.mean(depth[alpha<=128])))/255
    strength = round(float(np.clip(.012+separation*.025,.012,.028)),3)
    return background, foreground, strength

def storyboard(scenes, duration):
    entries = []
    for i, scene in enumerate(scenes):
        end = scenes[i+1]["start"] if i+1<len(scenes) else duration
        entry = {key: scene[key] for key in ("label","query","kind","start","beat","camera","shot","visualAnchor","lighting","music_level","file","originalFile","focalPoint","enhancement","time_of_day","location","period","visualGroup","referenceGroup","expectedVisual","quality") if key in scene}
        entry.update(end=end, seconds=round(end-scene["start"],3))
        entries.append(entry)
    (OUT/"storyboard.json").write_text(json.dumps(entries,ensure_ascii=False,indent=2),encoding="utf-8")
    columns = 3
    row_height = 186
    sheet = Image.new("RGB",(960,row_height*((len(entries)+columns-1)//columns)),"#15191f")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",15)
    for i, entry in enumerate(entries):
        x,y = (i%columns)*320,(i//columns)*row_height
        path = PUBLIC/entry.get("originalFile",entry["file"]) if entry.get("file") else None
        if path and entry["kind"]=="image":
            thumb = ImageOps.fit(Image.open(path).convert("RGB"),(300,125), centering=tuple(entry.get("focalPoint",[.5,.5])))
            sheet.paste(thumb,(x+10,y+8))
        elif path and entry["kind"]=="video":
            try:
                frame = subprocess.run(["ffmpeg","-v","error","-i",str(path),"-frames:v","1","-vf","scale=300:125:force_original_aspect_ratio=increase,crop=300:125","-f","rawvideo","-pix_fmt","rgb24","-"],capture_output=True,check=True,timeout=20)
                sheet.paste(Image.frombytes("RGB",(300,125),frame.stdout),(x+10,y+8))
            except (OSError,ValueError,subprocess.SubprocessError):
                draw.rectangle((x+10,y+8,x+310,y+133),fill="#26313c")
                draw.text((x+22,y+55),"VIDEO",font=font,fill="#fafafa")
        else:
            draw.rectangle((x+10,y+8,x+310,y+133),fill="#26313c")
            draw.text((x+22,y+55),entry["kind"].upper(),font=font,fill="#fafafa")
        label = entry["label"]
        while draw.textlength(label,font=font)>290 and len(label)>1:
            label = label[:-1]
        draw.text((x+10,y+140),label,font=font,fill="#fafafa")
        draw.text((x+10,y+159),f'{entry["start"]:.1f}–{entry["end"]:.1f}s  {entry.get("camera","")}',font=font,fill="#a6b9cc")
    sheet.save(OUT/"storyboard.jpg",quality=85)

def main():
    props_path = OUT/"props.json"
    credit_path = OUT/"media-credits.json"
    props = json.loads(props_path.read_text())
    scenes = props["scenes"]
    credits = json.loads(credit_path.read_text())
    budget = MAX_AI_SCENES
    for i, scene in enumerate(scenes):
        mode = scene.get("enhance","natural")
        if scene["kind"] != "image" or not scene.get("file") or mode=="off":
            continue
        source = PUBLIC/scene["file"]
        image = Image.open(source).convert("RGB")
        original = scene["file"]
        scene["originalFile"] = original
        if "focalPoint" not in scene:
            scene["focalPoint"] = subject_point(image)
        details = []
        if mode in ("restore","restore_depth") and not budget:
            details.append("AI processing limit reached for restoration")
        if mode in ("restore","restore_depth") and budget:
            budget-=1
            try:
                image = ai_restore(image)
                details.append("Real-ESRGAN compact, blended restoration")
            except Exception as error:
                details.append("AI restoration unavailable: "+type(error).__name__)
                image = natural_restore(image)
        elif min(image.size)<640:
            image = natural_restore(image)
            details.append("OpenCV restrained upscale")
        if image.size != Image.open(source).size or mode in ("restore","restore_depth"):
            target = source.with_name(source.stem+"-restored.jpg")
            image.save(target,quality=94)
            scene["file"] = str(target.relative_to(PUBLIC))
        if mode in ("depth","restore_depth") and not scene.get("foregroundFile") and not budget:
            details.append("AI processing limit reached for depth")
            scene["camera"] = "push"
        if mode in ("depth","restore_depth") and not scene.get("foregroundFile") and budget:
            budget -= 1
            try:
                bg, fg, strength = depth_layers(image)
                target = source.with_name(source.stem+"-depth-bg.jpg")
                layer = source.with_name(source.stem+"-depth-fg.png")
                bg.save(target,quality=95)
                fg.save(layer)
                scene.update(file=str(target.relative_to(PUBLIC)),foregroundFile=str(layer.relative_to(PUBLIC)),depthStrength=strength,camera="depth")
                details.append("U2NETP ONNX mask + Depth Anything V2 Small")
            except Exception as error:
                details.append("AI depth unavailable or unsuitable: "+type(error).__name__)
                scene["camera"] = "push"
        scene["enhancement"] = details
        credits[i].update(enhancement=details, renderedFile=scene["file"], originalFile=original)
        if details:
            credits[i]["changes"] = credits[i].get("changes","") + " " + "; ".join(details)
    props_path.write_text(json.dumps(props,ensure_ascii=False),encoding="utf-8")
    credit_path.write_text(json.dumps(credits,ensure_ascii=False,indent=2),encoding="utf-8")
    credit_lines = []
    for item in credits:
        if item["kind"] not in ("black","fallback"):
            credit_lines.append(f'{item["title"]} — {item["author"]}\n{item["source"]}\n{item["license"]}: {item["licenseUrl"]}\n{item["changes"]}')
    (OUT/"media-credits.txt").write_text("\n\n".join(credit_lines),encoding="utf-8")
    storyboard(scenes,props["durationInFrames"]/30)

if __name__ == "__main__":
    main()
