"""Episode-specific editorial repair, using the already validated narration and timing."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import shutil

from episode import validate
from generate_image import generate_scene_image
from media import assess_visual
from semantic_visual import review, accepted

# Photographic illustrations of recurring locations, with no depicted attack.
GROUPS = {
    "farm_dusk": ("Old rural Brazilian farmhouse and fenced yard at dusk", "dusk"),
    "farm_night": ("Small old rural farmhouse in northeastern Brazil at night, one dim window", "night"),
    "yard": ("Empty rural farmhouse courtyard, packed earth and wooden fence at dusk", "dusk"),
    "corral": ("Empty rustic wooden cattle corral on a quiet rural farm at night", "night"),
    "brush": ("Dense wild bushes and branches beside a rural dirt path at night", "night"),
    "interior": ("Dimly lit old rural house interior with oil lamp and weathered wood", "night"),
    "closed_door": ("Close view of a closed weathered wooden door inside a dim rural house", "night"),
    "open_door": ("Open wooden doorway leading into a dark empty rural house", "night"),
    "empty_bed": ("Empty small rustic bedroom with a simple wooden bed and folded blanket", "night"),
    "family_photo": ("Old blurred black and white family photograph in a worn frame on a wooden table", "unspecified"),
    "archive": ("Old books and papers on a wooden research desk illuminated by a small lamp", "night"),
    "cow": ("Silhouette of a single cow beside a rustic wooden fence at dusk", "dusk"),
    "horse": ("Silhouette of a single horse in an empty fenced field at dusk", "dusk"),
    "gate": ("Closed rustic wooden farm gate on a dirt path at night, dense bushes beyond", "night"),
}
# The original scene text and timestamps are read from the validated plan and report.
ASSIGNMENTS = [
    "archive", "map", "farm_night", "interior", "interior", "family_photo",
    "interior", "family_photo", "family_photo", "family_photo", "family_photo",
    "empty_bed", "family_photo", "yard", "farm_night", "yard", "brush", "brush",
    "interior", "closed_door", "closed_door", "interior", "gate", "farm_night",
    "yard", "cow", "cow", "horse", "horse", "corral", "corral", "interior",
    "farm_night", "brush", "yard", "gate", "closed_door", "open_door", "open_door",
    "empty_bed", "interior", "farm_night", "empty_bed", "family_photo",
    "family_photo", "family_photo", "archive", "gate", "yard", "archive",
    "archive", "interior", "family_photo", "brush", "farm_night", "farm_dusk",
    "gate", "closed_door",
]
REFERENCE_GROUPS = {"farm_night", "yard", "corral", "gate"}

def write(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")

def generate(group, reference=None):
    expected, time_of_day = GROUPS[group]
    directory = Path("public/media")
    directory.mkdir(parents=True, exist_ok=True)
    out = Path("out/asset")
    out.mkdir(parents=True, exist_ok=True)
    target = directory / (group + ".jpg")
    for attempt in range(3):
        prompt = (
            "Realistic documentary photograph, " + expected +
            ". Rural Alagoas atmosphere, subdued warm earthy colors, weathered natural materials, film grain, cinematic shadows, "
            "no text, no collage, no modern city, no church, no church interior, no creature, no injury."
        )
        settings = {"label": group, "format": "16:9", "ai_model": "sd15_lcm",
                    "ai_prompt": prompt, "ai_seed": int(hashlib.sha256((group+str(attempt)).encode()).hexdigest()[:8],16),
                    "detailed_generation": True}
        if reference and group in REFERENCE_GROUPS and attempt == 0:
            row = json.loads((reference / "asset.json").read_text())
            ref = directory / "farm-reference.jpg"
            shutil.copyfile(reference / "image.jpg", ref)
            settings.update(ai_model="ip_adapter", ai_reference=str(ref.relative_to("public")),
                            ai_reference_credit=row["author"], ai_reference_rights=row["license"])
        asset = generate_scene_image(settings, target)
        quality = assess_visual(target, "16:9", True)
        score, details = review(target, "image", expected)
        quality["semanticSimilarity"] = round(score,4)
        quality["semanticDetails"] = {k: round(v,4) for k,v in details.items()}
        print(group, attempt+1, quality, flush=True)
        if accepted(score, details):
            asset.update(quality=quality, time_of_day=time_of_day, visualGroup=group,
                         expectedVisual=expected)
            shutil.copyfile(target, out / "image.jpg")
            write(out / "asset.json", asset)
            print("Approved",group,flush=True)
            return
    raise RuntimeError("No acceptable generated asset for "+group)

def assemble():
    first = Path("out/first")
    intake = Path("out/intake")
    assets = Path("out/assets")
    out = Path("out")
    package = json.loads((intake / "planned-episode.json").read_text())
    original = json.loads((first / "media-credits.json").read_text())
    narration = json.loads((first / "narration-report.json").read_text())
    assert len(original)==len(ASSIGNMENTS)==len(package["episode"]["scenes"])==58
    assert len(narration["script"].split())==841
    settings = {**package["settings"], "duration":round(narration["durationSeconds"]+.5)}
    episode = validate(settings, package["episode"])
    directory = Path("public/media")
    directory.mkdir(parents=True,exist_ok=True)
    results=[]
    for i,(group,old) in enumerate(zip(ASSIGNMENTS,original)):
        if group=="map":
            assert old["kind"]=="map"
            results.append(old)
            continue
        folder=assets/("cravo-asset-"+group)
        asset=json.loads((folder/"asset.json").read_text())
        target=directory/f"repair-{i:02d}.jpg"
        shutil.copyfile(folder/"image.jpg",target)
        row={**old,**asset,"file":str(target.relative_to("public")),
             "query":GROUPS[group][0], "expectedVisual":GROUPS[group][0],
             "visualGroup":group,"time_of_day":GROUPS[group][1],
             "label":old["label"],"start":old["start"],"caption":"off",
             "camera":("pan" if i%3==0 else ("push" if i%3==1 else "pull")),
             "shot":("wide" if i%3==0 else ("medium" if i%3==1 else "close"))}
        for key in ("originalFile","renderedFile","enhancement","reason","semanticRejectedCount","aiGenerationFailed","foregroundFile","depthStrength","focalPoint"):
            row.pop(key,None)
        results.append(row)
    props={"words":narration["words"], "durationInFrames":math.ceil(narration["durationSeconds"]*30)+15,
           "language":"pt","voice":narration["voice"],"scenes":results,"audioFile":"mixed.wav",
           "niche":"terror_misterios","format":"16:9","headline":episode["headline"],
           "brand":episode["brand"],"captionMode":"off"}
    write(out/"props.json",props)
    write(out/"media-credits.json",results)
    write(out/"episode.json",episode)
    for name in ("narration-report.json","mix-report.json","sound-cues.json","audio-credits.txt"):
        shutil.copyfile(first/name,out/name)
    print("Rebuilt",len(results),"visual scenes; original narration and scene starts retained.")

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("command",choices=("generate","assemble"))
    parser.add_argument("--group",choices=sorted(GROUPS))
    parser.add_argument("--reference",type=Path)
    args=parser.parse_args()
    if args.command=="generate":
        generate(args.group,args.reference)
    else:
        assemble()
