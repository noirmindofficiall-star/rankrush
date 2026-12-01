"""Optional local CPU image generation with explicit editorial prompts and provenance."""
import argparse
import gc
import json
import os
from pathlib import Path
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

BASE = "stable-diffusion-v1-5/stable-diffusion-v1-5"
LCM = "latent-consistency/lcm-lora-sdv1-5"
MODELS = {
    "sd15_lcm": (BASE, LCM),
    "sd15_openvino": ("OpenVINO/stable-diffusion-v1-5-int8-ov",),
    "dreamshaper": ("OpenVINO/LCM_Dreamshaper_v7-int8-ov",),
    "ssd1b": ("segmind/SSD-1B", "latent-consistency/lcm-lora-ssd-1b"),
    "controlnet": (BASE, LCM, "lllyasviel/control_v11p_sd15_canny"),
    "ip_adapter": (BASE, "h94/IP-Adapter"),
}
PUBLIC = Path("public")
OV_MODELS = {"sd15_openvino", "dreamshaper"}
LICENSES = {
    "sd15_lcm":"CreativeML OpenRAIL-M / OpenRAIL++",
    "sd15_openvino":"CreativeML OpenRAIL-M",
    "dreamshaper":"MIT model card; respect upstream model restrictions",
    "ssd1b":"Apache-2.0 / OpenRAIL++",
    "controlnet":"CreativeML OpenRAIL-M / OpenRAIL++",
    "ip_adapter":"CreativeML OpenRAIL-M / Apache-2.0",
}

_loaded_name = None
_loaded_pipe = None

def pipeline_for(name):
    global _loaded_name, _loaded_pipe
    if _loaded_name == name and _loaded_pipe is not None:
        return _loaded_pipe
    _loaded_pipe = None
    _loaded_name = None
    gc.collect()
    import torch
    from diffusers import AutoPipelineForText2Image, LCMScheduler, ControlNetModel, StableDiffusionControlNetPipeline
    torch.set_num_threads(min(4, os.cpu_count() or 1))
    if name in OV_MODELS:
        from optimum.intel.openvino import OVDiffusionPipeline
        from diffusers.pipelines.stable_diffusion.safety_checker import StableDiffusionSafetyChecker
        checker = StableDiffusionSafetyChecker.from_pretrained(BASE, subfolder="safety_checker", use_safetensors=True)
        _loaded_pipe = OVDiffusionPipeline.from_pretrained(MODELS[name][0], device="CPU", safety_checker=checker)
        _loaded_name = name
        return _loaded_pipe
    if name == "controlnet":
        control = ControlNetModel.from_pretrained(MODELS[name][2],torch_dtype=torch.float32,use_safetensors=True)
        pipe = StableDiffusionControlNetPipeline.from_pretrained(BASE,controlnet=control,torch_dtype=torch.float32,use_safetensors=True)
    else:
        pipe = AutoPipelineForText2Image.from_pretrained(MODELS[name][0],torch_dtype=torch.float32,use_safetensors=True)
    if name in ("sd15_lcm", "ssd1b", "controlnet"):
        pipe.scheduler = LCMScheduler.from_config(pipe.scheduler.config)
        pipe.load_lora_weights(MODELS[name][1])
    if name == "ip_adapter":
        pipe.load_ip_adapter("h94/IP-Adapter",subfolder="models",weight_name="ip-adapter_sd15.safetensors")
        pipe.set_ip_adapter_scale(.55)
    if name != "ip_adapter":
        pipe.enable_attention_slicing()
    pipe.set_progress_bar_config(disable=True)
    _loaded_pipe = pipe.to("cpu")
    _loaded_name = name
    return _loaded_pipe

def render(name, prompt, width, height, seed, reference=None, test=False):
    import torch
    pipe = pipeline_for(name)
    if name == "sd15_openvino":
        steps, guidance = (4 if test else 16), 7.0
    elif name == "ip_adapter":
        steps, guidance = (4 if test else 14), 6.0
    elif name == "dreamshaper":
        steps, guidance = (4 if test else 6), 8.0
    else:
        steps, guidance = (4 if test else 6), 1.4
    kwargs = {"prompt":prompt,"width":width,"height":height,"num_inference_steps":steps,"guidance_scale":guidance,
              "generator":torch.Generator(device="cpu").manual_seed(seed)}
    if name == "controlnet":
        from PIL import ImageOps
        import cv2
        ref = ImageOps.fit(reference.convert("RGB"), (width,height))
        edges = cv2.Canny(cv2.cvtColor(np.asarray(ref),cv2.COLOR_RGB2GRAY),100,200)
        kwargs["image"] = Image.fromarray(edges).convert("RGB")
        kwargs["controlnet_conditioning_scale"] = .7
    elif name == "ip_adapter":
        kwargs["ip_adapter_image"] = reference.convert("RGB")
    with torch.inference_mode():
        output = pipe(**kwargs)
    if getattr(output,"nsfw_content_detected",None) and any(output.nsfw_content_detected):
        raise ValueError("Model filtered image")
    image = output.images[0].convert("RGB")
    if image.size != (width,height) or np.asarray(image).std() < 3:
        raise ValueError("Invalid or blank generated image")
    return image

def get_reference(scene):
    if not scene.get("ai_reference"):
        return None
    path = PUBLIC/scene["ai_reference"]
    if not path.resolve().is_relative_to(PUBLIC.resolve()) or not path.is_file():
        raise ValueError("Invalid reference image")
    return Image.open(path).convert("RGB")

def generate_scene_image(scene, target):
    name = scene.get("ai_model","sd15_lcm")
    landscape = scene.get("format")=="16:9"
    if scene.get("detailed_generation"):
        width,height = (832,480) if landscape else (480,832)
    else:
        width,height = (640,384) if landscape else (384,640)
    prompt = scene["ai_prompt"]
    seed = scene["ai_seed"]
    start = time.monotonic()
    image = render(name,prompt,width,height,seed,get_reference(scene))
    target.parent.mkdir(parents=True,exist_ok=True)
    image.save(target,quality=95)
    model = MODELS[name]
    details = "AI-generated illustration, not documentary source. Models: "+", ".join(model)+f"; seed {seed}."
    if scene.get("ai_reference"):
        details += " Reference: "+scene["ai_reference_credit"]+" ("+scene["ai_reference_rights"]+")."
    return {"provider":"RankRush local AI","kind":"image","file":str(target.relative_to(PUBLIC)),
            "aiGenerated":True,"title":scene["label"],"author":"Generated with "+name,
            "license":LICENSES[name],"licenseUrl":"https://huggingface.co/"+model[0],
            "source":"https://huggingface.co/"+model[0],"changes":details,
            "model":name,"seed":seed,"generationSeconds":round(time.monotonic()-start,2)}

def smoke_test(name, output):
    # Original simple reference for testing composition-conditioned pipelines.
    reference = Image.new("RGB",(384,512),"#7796ae")
    d = ImageDraw.Draw(reference)
    d.rectangle((0,310,384,512),fill="#807b60")
    d.polygon([(40,310),(194,142),(348,310)],fill="#50574e")
    d.rectangle((155,260,234,431),fill="#ad8053")
    reference = reference.filter(ImageFilter.GaussianBlur(1))
    start = time.monotonic()
    image = render(name,"Natural photograph of a weathered stone cottage on a quiet hillside, soft overcast daylight, realistic documentary photography",384,512,1234,reference,test=True)
    output.mkdir(parents=True,exist_ok=True)
    image.save(output/"example.jpg",quality=95)
    report = {"model":name,"weights":MODELS[name],"width":image.width,"height":image.height,"seconds":round(time.monotonic()-start,2)}
    (output/"report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(report)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--test",choices=MODELS,required=True)
    parser.add_argument("--output",type=Path,default=Path("out/generation-test"))
    args=parser.parse_args()
    smoke_test(args.test,args.output)
