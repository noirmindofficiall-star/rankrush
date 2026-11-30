"""Verify selection and caption opt-in through actual FFmpeg renders of a fixture."""
import json
from pathlib import Path
import subprocess
import tempfile
from autoclip import ffprobe, transcript, pick_clips, render_clip, write_ass
from episode import validate

def main():
    with tempfile.TemporaryDirectory(dir=".") as temp:
        root=Path(temp)
        source=root/"source.mp4"
        subprocess.run(["ffmpeg","-v","error","-y","-f","lavfi","-i","testsrc2=size=640x360:rate=30","-f","lavfi","-i","sine=frequency=220:sample_rate=24000","-t","36","-c:v","libx264","-pix_fmt","yuv420p","-c:a","aac",str(source)],check=True)
        data,video,duration=ffprobe(source)
        words=[]
        for i,phrase in enumerate(["Imagine a quiet forest with a surprising secret.", "How does this work in nature every day?", "But the most interesting fact is still ahead.", "The first detail changes how you see this."]):
            for j,word in enumerate(phrase.split()):
                start=i*9+j*.8
                words.append({"text":word,"start":start,"end":start+.6})
        report=root/"report.json"
        report.write_text(json.dumps({"words":words}))
        words=transcript(source,report,"en",duration)
        clips=pick_clips(words,duration,2,8,17,"en")
        assert len(clips)==2 and clips[0]["end"]<=clips[1]["start"]
        for i,mode in enumerate(["off","plain","animated","highlight","selective"]):
            output=root/mode
            output.mkdir()
            rendered=render_clip(source,video,clips[0],words,"9:16",mode,output,1,scale=.25)
            assert (output/rendered["file"]).is_file()
            assert (output/rendered["thumbnail"]).is_file()
            assert (output/"clip-01.ass").exists() == (mode!="off")
            _,stream,_=ffprobe(output/rendered["file"])
            assert (stream["width"],stream["height"])==(270,480)
        settings={"niche":"curiosidades","language":"en","format":"9:16","voice":"male","duration":20,"theme":"Forest","country":"US","caption_mode":"off"}
        pkg={"title":"Forest","description":"A story","scenes":[{"label":"A","narration":"A tree grows.","query":"tree","caption":"highlight"},{"label":"B","narration":"A forest grows.","query":"forest"}]}
        assert validate(settings,pkg)["captionMode"]=="off"
        settings.pop("caption_mode")
        pkg["caption_mode"]="animated"
        assert validate(settings,pkg)["captionMode"]=="animated"
    print("Independent clip selection, all five caption modes, video output and factory caption preference passed.")

if __name__=="__main__":
    main()
