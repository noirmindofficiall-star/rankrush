"""Import a script and optional visual brief, or preserve and transcribe supplied narration."""
import argparse
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
from urllib.request import Request, build_opener, ProxyHandler

from import_video import check_public, drive_download, platform, PublicRedirect, SOCIAL

AUDIO_EXTENSIONS = {".wav",".mp3",".m4a",".aac",".ogg",".flac",".opus"}
TEXT_EXTENSIONS = {".pdf",".txt"}
MAX_BYTES = 80*1024*1024
MAX_PAGES = 40

def acquire(source, kind, directory, name, public_only=False):
    directory.mkdir(parents=True,exist_ok=True)
    if source.startswith("https://"):
        target=drive_download(source)
        check_public(target)
        if platform(target) in SOCIAL.values():
            raise ValueError("Use a publicly downloadable file, not a social media page")
        path=directory/(name+".download")
        part=path.with_suffix(".part")
        total=0
        try:
            opener=build_opener(ProxyHandler({}),PublicRedirect())
            request=Request(target,headers={"User-Agent":"RankRush-Input/1.0"})
            with opener.open(request,timeout=90) as response:
                if "text/html" in response.headers.get("Content-Type","").lower():
                    raise ValueError("Public link returned a page or login; enable download or provide a direct file")
                with part.open("wb") as output:
                    while True:
                        block=response.read(1024*1024)
                        if not block:
                            break
                        total+=len(block)
                        if total>MAX_BYTES:
                            raise ValueError("Input exceeds 80 MB")
                        output.write(block)
            part.replace(path)
        finally:
            part.unlink(missing_ok=True)
    else:
        path=Path(source)
        if public_only and not path.resolve().is_relative_to(Path("inputs").resolve()):
            raise ValueError("Repository input must be in inputs/")
        if not path.is_file():
            raise ValueError("Source file not found")
        extensions=AUDIO_EXTENSIONS if kind=="audio" else TEXT_EXTENSIONS
        if path.suffix.lower() not in extensions:
            raise ValueError("Unsupported input file extension")
        if path.stat().st_size>MAX_BYTES:
            raise ValueError("Input exceeds 80 MB")
    return path

def document_text(path):
    with path.open("rb") as file:
        header=file.read(8)
    if header.startswith(b"%PDF-"):
        info=subprocess.run(["pdfinfo",str(path)],capture_output=True,text=True,check=True,timeout=30).stdout
        pages=re.search(r"^Pages:\s+(\d+)",info,re.M)
        if not pages or int(pages.group(1))>MAX_PAGES:
            raise ValueError("PDF exceeds 40 pages or page count is unknown")
        raw=subprocess.run(["pdftotext","-layout",str(path),"-"],capture_output=True,text=True,check=True,timeout=60).stdout
        if len(raw.strip())<30:
            # Local OCR for scanned PDFs, retaining page order.
            import tempfile
            with tempfile.TemporaryDirectory() as tmp:
                prefix=Path(tmp)/"page"
                subprocess.run(["pdftoppm","-r","145","-png",str(path),str(prefix)],check=True,timeout=180,capture_output=True)
                pages=sorted(Path(tmp).glob("page-*.png"),key=lambda p:int(p.stem.rsplit("-",1)[1]))
                chunks=[]
                for page in pages:
                    result=subprocess.run(["tesseract",str(page),"stdout","-l","por+eng+spa"],capture_output=True,text=True,check=True,timeout=60)
                    chunks.append(result.stdout)
                raw="\n\n".join(chunks)
    else:
        raw=path.read_text(encoding="utf-8-sig")
        if "\x00" in raw:
            raise ValueError("Expected PDF or UTF-8 TXT")
    if not raw.strip():
        raise ValueError("Document contains no readable text")
    return raw.strip()

TIME_HEADER=re.compile(r"^\s*\[\d{1,2}:\d{2}\s*[-–—]\s*\d{1,2}:\d{2}\]\s*(.*)$")
DIRECTIVE=re.compile(r"^\s*(?:🎵|🎥|⚠|🔁|📝|🏷|#️⃣|📌|🎬|📦|💡|Por que a |Observação de estratégia:)",re.I)
END_HEADER=re.compile(r"^\s*(?:📝\s*)?(?:Descrição\s*\(|Tags\s*\(|Hashtags|Comentário fixado)",re.I)
PAUSE=re.compile(r"\[(?:pausa|silêncio|silencio)\s*[^\]]*\]",re.I)

def extract_script(raw):
    """Separate timed editorial blocks, alternative hooks and notes from spoken text."""
    lines=raw.replace("\f","\n").splitlines()
    timed=any(TIME_HEADER.match(line) for line in lines)
    if not timed:
        clean=PAUSE.sub("",raw)
        return " ".join(clean.split()),"",[]
    notes=[]
    sections=[]
    current=[]
    heading=""
    started=False
    skip=False
    capture_rehook=False
    rehook=""
    def flush():
        if current:
            passage=" ".join(" ".join(current).split())
            passage=PAUSE.sub("",passage)
            passage=" ".join(passage.split())
            if passage:
                sections.append({"heading":heading,"narration":passage})
            current.clear()
    for line in lines:
        stripped=line.strip()
        if not stripped:
            continue
        header=TIME_HEADER.match(line)
        if header:
            flush()
            heading=header.group(1).strip()
            started=True
            skip=False
            capture_rehook=False
            continue
        if not started:
            notes.append(stripped)
            continue
        if END_HEADER.match(line):
            flush()
            notes.append(stripped)
            break
        if stripped.startswith("Opção A"):
            skip=False
            notes.append(stripped)
            continue
        if stripped.startswith(("Opção B","Opção C","Por que a A")):
            flush()
            skip=True
            notes.append(stripped)
            continue
        if stripped.startswith("🔁"):
            capture_rehook=True
            notes.append(stripped)
            continue
        if capture_rehook:
            rehook=stripped
            capture_rehook=False
            notes.append("Rehook: "+stripped)
            continue
        if DIRECTIVE.match(line):
            notes.append(stripped)
            # A directive is a standalone paragraph. Subsequent indented narration is
            # allowed after warnings, while metadata paragraphs are handled by prefix.
            continue
        if skip:
            notes.append(stripped)
            continue
        # Layout extraction indents spoken paragraphs in the supplied editorial format.
        # Unindented continuation of metadata is retained as a note.
        if line.startswith("  "):
            current.append(stripped)
        else:
            notes.append(stripped)
    flush()
    if rehook:
        for section in sections:
            if "cantiga" in section["heading"].casefold():
                words=section["narration"]
                match=re.search(r"A cada animal devorado",words)
                if match:
                    section["narration"]=words[:match.start()].rstrip()+" "+rehook+" "+words[match.start():]
                else:
                    section["narration"]+=" "+rehook
                break
    narration=" ".join(section["narration"] for section in sections)
    if not narration:
        raise ValueError("Timed script has no identifiable spoken passages; supply a clean TXT or PDF narration")
    return narration,"\n".join(notes),sections

def import_audio(path, output, language):
    from faster_whisper import WhisperModel
    probe=subprocess.run(["ffprobe","-v","error","-protocol_whitelist","file,pipe","-show_entries","stream=codec_type:format=duration","-of","json",str(path)],capture_output=True,text=True,check=True,timeout=30)
    data=json.loads(probe.stdout)
    duration=float(data["format"]["duration"])
    if not math.isfinite(duration) or not 0<duration<=600 or not any(s["codec_type"]=="audio" for s in data["streams"]):
        raise ValueError("Audio must contain a narration of up to 10 minutes")
    audio=output/"narration.wav"
    subprocess.run(["ffmpeg","-v","error","-y","-protocol_whitelist","file,pipe","-i",str(path),"-vn","-ac","1","-ar","24000","-c:a","pcm_s16le",str(audio)],check=True,timeout=120)
    model=WhisperModel("small",device="cpu",compute_type="int8",cpu_threads=4)
    segments,_=model.transcribe(str(audio),language=language,word_timestamps=True,beam_size=5,vad_filter=True,condition_on_previous_text=False)
    words=[]
    for segment in segments:
        for word in segment.words or []:
            text=word.word.strip()
            start=max(0,float(word.start))
            end=min(duration,float(word.end))
            if text and math.isfinite(start) and math.isfinite(end) and end>start:
                words.append({"text":text,"start":start,"end":end})
    if not words:
        raise ValueError("No intelligible narration found")
    transcript=" ".join(w["text"] for w in words)
    return transcript,{"durationSeconds":duration,"words":words,"script":transcript,"language":language,"provider":"uploaded_audio","voice":"original"}

def prepare(source, kind, language, output, brief="", public_only=False):
    output.mkdir(parents=True,exist_ok=True)
    working=output/"_source"
    path=acquire(source,kind,working,"source",public_only)
    metadata={"type":kind,"language":language,"sourceName":Path(source).name if not source.startswith("https://") else "public download","artificialPauses":False}
    if kind=="audio":
        narration,report=import_audio(path,output,language)
        metadata["durationSeconds"]=report["durationSeconds"]
        (output/"narration-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
        notes=""
        sections=[]
    else:
        raw=document_text(path)
        (output/"document-original.txt").write_text(raw,encoding="utf-8")
        narration,notes,sections=extract_script(raw)
    if brief:
        direction=document_text(acquire(brief,"script",working,"visual",public_only))
        notes=(notes+"\n\n"+direction).strip()
    (output/"source-text.txt").write_text(narration,encoding="utf-8")
    (output/"visual-direction.txt").write_text(notes,encoding="utf-8")
    (output/"sections.json").write_text(json.dumps(sections,ensure_ascii=False,indent=2),encoding="utf-8")
    metadata.update(words=len(narration.split()),characters=len(narration),hasVisualBrief=bool(brief),structuredSections=len(sections))
    (output/"intake-report.json").write_text(json.dumps(metadata,ensure_ascii=False,indent=2),encoding="utf-8")
    shutil.rmtree(working,ignore_errors=True)
    print(json.dumps(metadata,ensure_ascii=False))

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--source",required=True)
    parser.add_argument("--kind",choices=("script","audio"),required=True)
    parser.add_argument("--language",choices=("pt","en","es"),default="pt")
    parser.add_argument("--brief",default="")
    parser.add_argument("--output",type=Path,default=Path("out/intake"))
    parser.add_argument("--repository-inputs-only",action="store_true")
    args=parser.parse_args()
    prepare(args.source,args.kind,args.language,args.output,args.brief,args.repository_inputs_only)

if __name__=="__main__":
    main()
