"""Tests the source stage using real PDF parsing, OCR and audio word timings."""
import json
from pathlib import Path
import subprocess
import tempfile
import wave

from intake import prepare, extract_script
from episode import validate
from reportlab.pdfgen import canvas
from PIL import Image, ImageDraw, ImageFont

def main():
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        pdf=root/"script.pdf"
        c=canvas.Canvas(str(pdf))
        c.drawString(72,720,"A quiet forest stands beside a river.")
        c.drawString(72,700,"The morning light reaches the leaves.")
        c.save()
        brief=root/"brief.txt"
        brief.write_text("Natural light, realistic forest, no artificial pauses.",encoding="utf-8")
        prepare(str(pdf),"script","en",root/"pdf-out",str(brief))
        assert "quiet forest" in (root/"pdf-out/source-text.txt").read_text()
        assert "realistic forest" in (root/"pdf-out/visual-direction.txt").read_text()
        scan=root/"scan.pdf"
        image=Image.new("RGB",(1200,500),"white")
        font=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",48)
        ImageDraw.Draw(image).text((40,120),"A forest beside a quiet river.",font=font,fill="black")
        image.save(scan,"PDF")
        prepare(str(scan),"script","en",root/"scan-out")
        assert "forest" in (root/"scan-out/source-text.txt").read_text().lower()
        txt=root/"script.txt"
        txt.write_text("Primeira frase. [pausa 2s] Segunda frase.",encoding="utf-8")
        prepare(str(txt),"script","pt",root/"txt-out")
        assert (root/"txt-out/source-text.txt").read_text()=="Primeira frase. Segunda frase."
        structured="[0:00–0:25] HOOK\nOpção A\n  Esta é a fala. [pausa 2s]\nOpção B\n  Outra abertura.\n[0:25–1:00] BLOCO 1\n  Aqui continua.\n📝 Descrição (pronta para colar)\n  Metadados."
        spoken,notes,sections=extract_script(structured)
        assert spoken=="Esta é a fala. Aqui continua." and len(sections)==2, spoken
        audio=root/"voice.wav"
        subprocess.run(["espeak-ng","-v","en-us","-s","135","-w",str(audio),"A quiet forest stands beside a river. The morning light reaches the leaves and birds sing in the distance."],check=True)
        prepare(str(audio),"audio","en",root/"audio-out")
        data=json.loads((root/"audio-out/narration-report.json").read_text())
        assert len(data["words"])>=10
        assert data["provider"]=="uploaded_audio"
        assert all(w["end"]>w["start"] for w in data["words"])
        with wave.open(str(root/"audio-out/narration.wav"),"rb") as wav:
            assert abs(wav.getnframes()/wav.getframerate()-data["durationSeconds"])<.1
        settings={"niche":"terror_misterios","language":"pt","format":"16:9","voice":"male","duration":20,"theme":"Teste","country":"Brasil"}
        episode={"title":"Teste","description":"Teste","scenes":[{"label":"Cena 1","query":"house","narration":"Uma casa.","pause_after":3},{"label":"Cena 2","query":"forest","narration":"Uma mata.","pause_after":2}]}
        assert all(s["pauseAfter"]==0 for s in validate(settings,episode)["scenes"])
    print("PDF, TXT, visual brief, original audio, timestamps and no artificial pauses passed.")

if __name__=="__main__":
    main()
