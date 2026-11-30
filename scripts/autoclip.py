"""Create optional short cuts from a finished source video; no paid services."""
import argparse
import json
import math
import re
import subprocess
import textwrap
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

FORMATS = {"9:16": (1080,1920), "16:9": (1920,1080), "1:1": (1080,1080)}
CAPTIONS = ("off","plain","animated","highlight","selective")
HOOKS = {"en": {"why","how","imagine","but","secret","surprising","however","most","never","first"},
         "pt": {"por","como","imagine","mas","segredo","surpreendente","nunca","primeiro","maior","sabia"},
         "es": {"por","cómo","imagina","pero","secreto","sorprendente","nunca","primero","mayor","sabías"}}

def ffprobe(path):
    result = subprocess.run(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(path)],
                            check=True,capture_output=True,text=True)
    data = json.loads(result.stdout)
    video = next((s for s in data["streams"] if s["codec_type"]=="video"),None)
    if video is None:
        raise ValueError("Source has no video stream")
    duration = float(data["format"]["duration"])
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("Source has invalid duration")
    return data,video,duration

def transcript(source, report, language, duration):
    if report and report.is_file():
        data = json.loads(report.read_text(encoding="utf-8"))
        words = data.get("words",[])
    else:
        from faster_whisper import WhisperModel
        model = WhisperModel("small",device="cpu",compute_type="int8",cpu_threads=4)
        segments,_ = model.transcribe(str(source),language=language,word_timestamps=True,
                                      beam_size=3,vad_filter=True,condition_on_previous_text=False)
        words = [{"text":w.word.strip(),"start":w.start,"end":w.end}
                 for segment in segments for w in segment.words or []]
    clean = []
    for word in words:
        start,end = max(0,float(word["start"])),min(duration,float(word["end"]))
        text = str(word["text"]).strip()
        if text and math.isfinite(start) and math.isfinite(end) and end>start:
            clean.append({"text":text,"start":start,"end":end})
    return sorted(clean,key=lambda w:w["start"])

def sentences(words):
    result = []
    start = 0
    for i,word in enumerate(words):
        gap = words[i+1]["start"]-word["end"] if i+1<len(words) else 10
        if re.search(r"[.!?…][\"')\]]?$",word["text"]) or gap>.65 or i-start>=36 or i+1==len(words):
            result.append(words[start:i+1])
            start=i+1
    return result

def pick_clips(words, duration, count, minimum, maximum, language):
    if not 1<=count<=10 or not 8<=minimum<=maximum<=90:
        raise ValueError("Choose 1–10 clips and 8–90 second lengths")
    if duration<minimum:
        raise ValueError("Source shorter than minimum clip duration")
    if not words:
        length=min(maximum,duration/max(1,count))
        if length<minimum:
            count=max(1,int(duration//minimum))
            length=min(maximum,duration/count)
        starts=np.linspace(0,duration-length,count) if count>1 else [0]
        return [{"start":round(float(t),3),"end":round(float(t)+length,3),"score":0,"text":"","reason":"No speech; evenly spaced excerpts"} for t in starts]
    groups=sentences(words)
    candidates=[]
    for i,group in enumerate(groups):
        begin=max(0,group[0]["start"]-.12)
        for j in range(i,len(groups)):
            end=min(duration,groups[j][-1]["end"]+.22)
            length=end-begin
            if length>maximum:
                break
            if length<minimum:
                continue
            selected=[w for s in groups[i:j+1] for w in s]
            text=" ".join(w["text"] for w in selected)
            tokens=re.findall(r"\w+",text.casefold())
            first=set(re.findall(r"\w+"," ".join(w["text"] for w in group).casefold()))
            density=min(1,len(tokens)/max(length*2,1))
            unique=len(set(tokens))/max(1,len(tokens))
            hook=len(first & HOOKS.get(language,set()))
            score=2.2*hook+1.5*density+unique+.4*("?" in text)+.5*bool(re.search(r"[.!?…]$",text))
            score-=.35*abs(length-(minimum+maximum)/2)/max(1,maximum-minimum)
            candidates.append({"start":round(begin,3),"end":round(end,3),"score":round(score,3),"text":text,
                               "reason":"Transcript relevance, opening hook, speech density and sentence boundaries"})
    # Fall back to word boundaries when an unusually long sentence prevents a candidate.
    if not candidates:
        for i,w in enumerate(words):
            begin=w["start"]
            end=min(duration,begin+maximum)
            chunk=[word for word in words[i:] if word["end"]<=end]
            if chunk and chunk[-1]["end"]-begin>=minimum:
                candidates.append({"start":round(begin,3),"end":round(chunk[-1]["end"],3),"score":0,
                                   "text":" ".join(x["text"] for x in chunk),"reason":"Word-boundary fallback"})
    ranked=sorted(candidates,key=lambda c:(-c["score"],c["start"]))
    chosen=[]
    for candidate in ranked:
        if all(candidate["end"]<=old["start"] or candidate["start"]>=old["end"] for old in chosen):
            chosen.append(candidate)
            if len(chosen)==count:
                break
    if not chosen:
        raise RuntimeError("No complete excerpt fits the requested duration range")
    return sorted(chosen,key=lambda c:c["start"])

def timed_words(words,start,end):
    return [{"text":w["text"],"start":max(0,w["start"]-start),"end":min(end-start,w["end"]-start)}
            for w in words if w["start"]>=start-.03 and w["end"]<=end+.03]

def caption_groups(words):
    groups=[]
    current=[]
    for word in words:
        if current and (len(current)>=5 or len(" ".join(w["text"] for w in current))+len(word["text"])>36
                        or word["start"]-current[-1]["end"]>.55):
            groups.append(current)
            current=[]
        current.append(word)
        if re.search(r"[.!?]$",word["text"]):
            groups.append(current)
            current=[]
    if current:
        groups.append(current)
    return groups

def stamp(seconds):
    cs=max(0,round(seconds*100))
    return f"{cs//360000}:{cs//6000%60:02d}:{cs//100%60:02d}.{cs%100:02d}"

def safe_caption(value):
    return value.replace("\\","／").replace("{","(").replace("}",")").replace("\n"," ")

def write_ass(path, words, mode, width, height):
    # Vertical margins leave room for social platform controls.
    font=round(width*.055 if height>=width else height*.055)
    margin=round(height*(.20 if height>width else .12))
    header=f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,DejaVu Sans,{font},&H00FFFFFF,&H0042DAFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,{max(1,round(font*.07))},1,2,{round(width*.12)},{round(width*.12)},{margin},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events=[]
    groups=caption_groups(words)
    if mode=="selective":
        groups=groups[:1]
    for group in groups:
        start,end=group[0]["start"],group[-1]["end"]+.12
        if end<=start:
            continue
        if mode=="highlight":
            for i,w in enumerate(group):
                a=w["start"]
                b=group[i+1]["start"] if i+1<len(group) else end
                if b<=a:
                    continue
                parts=[(r"{\c&H0042DAFF&}"+safe_caption(x["text"])+r"{\r}") if j==i else safe_caption(x["text"]) for j,x in enumerate(group)]
                events.append((a,b," ".join(parts)))
        else:
            phrase=" ".join(safe_caption(w["text"]) for w in group)
            if mode=="animated":
                phrase=r"{\fad(80,80)\fscx92\fscy92\t(0,120,\fscx100\fscy100)}"+phrase
            events.append((start,end,phrase))
    body="".join(f"Dialogue: 0,{stamp(a)},{stamp(b)},Default,,0,0,0,,{text}\n" for a,b,text in events)
    path.write_text(header+body,encoding="utf-8")

def crop_dimensions(width,height,target):
    ratio=target[0]/target[1]
    if width/height>ratio:
        return max(2,int(height*ratio)//2*2),height//2*2
    return width//2*2,max(2,int(width/ratio)//2*2)

def crop_track(source,start,end,video,target):
    width,height=int(video["width"]),int(video["height"])
    rotation=next((side.get("rotation",0) for side in video.get("side_data_list",[]) if "rotation" in side),0)
    if abs(rotation)%180==90:
        width,height=height,width
    crop_w,crop_h=crop_dimensions(width,height,target)
    if crop_w==width and crop_h==height:
        return crop_w,crop_h,[(0,0,0)]
    cap=cv2.VideoCapture(str(source))
    face_model=cv2.CascadeClassifier(cv2.data.haarcascades+"haarcascade_frontalface_default.xml")
    samples=[]
    previous=None
    for t in np.arange(start,end,1.0):
        cap.set(cv2.CAP_PROP_POS_MSEC,float(t)*1000)
        ok,frame=cap.read()
        if not ok:
            continue
        small=cv2.resize(frame,(320,180))
        gray=cv2.cvtColor(small,cv2.COLOR_BGR2GRAY)
        faces=face_model.detectMultiScale(gray,scaleFactor=1.12,minNeighbors=5,minSize=(30,30))
        if len(faces):
            x,y,w,h=max(faces,key=lambda a:a[2]*a[3])
            center=np.array([(x+w/2)/320,(y+h*.65)/180])
        else:
            center=np.array([.5,.5])
        # Stabilize movement inside a shot; jump at detected edits.
        if previous is not None:
            last_gray,last_center=previous
            if np.mean(cv2.absdiff(gray,last_gray))<38:
                center=.75*last_center+.25*center
        previous=(gray,center)
        x=int(np.clip(center[0]*width-crop_w/2,0,width-crop_w))
        y=int(np.clip(center[1]*height-crop_h/2,0,height-crop_h))
        samples.append((round(float(t-start),3),x,y))
    cap.release()
    return crop_w,crop_h,samples or [(0,(width-crop_w)//2,(height-crop_h)//2)]

def crop_expression(points, axis):
    # Use interpolation between observations; values and times come only from numeric computations.
    expr=str(points[-1][axis])
    for i in range(len(points)-2,-1,-1):
        t0,v0=points[i][0],points[i][axis]
        t1,v1=points[i+1][0],points[i+1][axis]
        if t1<=t0:
            continue
        slope=(v1-v0)/(t1-t0)
        expr=f"if(lt(t,{t1:.3f}),{v0}+({slope:.5f})*(t-{t0:.3f}),{expr})"
    return expr

def make_thumbnail(video,output,title,seconds):
    raw=output.with_suffix(".png")
    subprocess.run(["ffmpeg","-v","error","-y","-ss",str(min(.5,seconds/2)),"-i",str(video),"-frames:v","1",str(raw)],check=True)
    with Image.open(raw) as src:
        canvas=ImageOps.fit(src.convert("RGB"),(720,1280) if src.height>src.width else (1280,720) if src.width>src.height else (900,900))
    draw=ImageDraw.Draw(canvas,"RGBA")
    w,h=canvas.size
    font=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",round(w*.065))
    lines=textwrap.wrap(title,width=25 if h>w else 40)[:3]
    draw.rectangle((0,h*.66,w,h),fill=(0,0,0,175))
    y=int(h*.72)
    for line in lines:
        while draw.textlength(line,font=font)>w*.88 and len(line)>1:
            line=line[:-1]
        draw.text((w*.06,y),line,font=font,fill="#FFFFFF",stroke_width=1,stroke_fill="#000000")
        y+=round(w*.085)
    canvas.save(output,quality=92)
    raw.unlink(missing_ok=True)

def render_clip(source,video,clip,words,format,caption,output,index,scale=1):
    width,height=FORMATS[format]
    width,height=int(width*scale)//2*2,int(height*scale)//2*2
    start,end=clip["start"],clip["end"]
    cw,ch,points=crop_track(source,start,end,video,(width,height))
    filters=[f"crop={cw}:{ch}:x='{crop_expression(points,1)}':y='{crop_expression(points,2)}'",
             f"scale={width}:{height}:flags=lanczos","setsar=1","fps=30"]
    basename=f"clip-{index:02d}"
    rendered=output/(basename+".mp4")
    relative_words=timed_words(words,start,end)
    ass=output/(basename+".ass")
    if caption!="off" and relative_words:
        write_ass(ass,relative_words,caption,width,height)
        filters.append("ass="+str(ass))
    subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-y","-ss",str(start),"-i",str(source),
        "-t",str(end-start),"-map","0:v:0","-map","0:a:0?","-vf",",".join(filters),
        "-c:v","libx264","-preset","fast","-crf","20","-pix_fmt","yuv420p","-c:a","aac","-b:a","160k",
        "-movflags","+faststart",str(rendered)],check=True)
    _,probe,actual=ffprobe(rendered)
    if probe["width"]!=width or probe["height"]!=height or abs(actual-(end-start))>1:
        raise RuntimeError("Rendered clip has unexpected size or length")
    title=clip["text"].split(".")[0].split("?")[0].strip()[:75] or f"Clip {index}"
    make_thumbnail(rendered,output/(basename+".jpg"),title,actual)
    return {**clip,"file":rendered.name,"thumbnail":basename+".jpg","title":title,
            "captionMode":caption,"description":clip["text"],"durationSeconds":round(actual,3),"format":format}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--source",type=Path,required=True)
    parser.add_argument("--report",type=Path)
    parser.add_argument("--language",choices=HOOKS,default="pt")
    parser.add_argument("--count",type=int,default=5)
    parser.add_argument("--minimum",type=int,default=15)
    parser.add_argument("--maximum",type=int,default=45)
    parser.add_argument("--format",choices=FORMATS,default="9:16")
    parser.add_argument("--captions",choices=CAPTIONS,default="off")
    parser.add_argument("--credits",type=Path)
    parser.add_argument("--output",type=Path,default=Path("out/clips"))
    args=parser.parse_args()
    data,video,duration=ffprobe(args.source)
    if duration>1800:
        raise ValueError("Source duration exceeds 30-minute CPU processing limit")
    words=transcript(args.source,args.report,args.language,duration) if any(s["codec_type"]=="audio" for s in data["streams"]) else []
    selected=pick_clips(words,duration,args.count,args.minimum,args.maximum,args.language)
    args.output.mkdir(parents=True,exist_ok=True)
    clips=[render_clip(args.source,video,c,words,args.format,args.captions,args.output,i+1) for i,c in enumerate(selected)]
    manifest={"source":args.source.name,"requested":args.count,"produced":len(clips),"captions":args.captions,
              "note":"Captions already embedded in the source video remain visible. Review clips before publication.",
              "clips":clips}
    (args.output/"manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
    credits=args.credits.read_text(encoding="utf-8") if args.credits and args.credits.is_file() else ""
    (args.output/"publication.txt").write_text("\n\n".join(f'{c["file"]}\n{c["title"]}\n{c["description"]}' for c in clips)+( "\n\nSource credits:\n"+credits if credits else ""),encoding="utf-8")
    print(f"Created {len(clips)} of {args.count} requested clips")

if __name__=="__main__":
    main()
