"""Generate a narration and word timing from a chosen demo script."""
import argparse
import os
import json
import math
from pathlib import Path
import wave
import difflib
import unicodedata
import re
import subprocess

import numpy as np
from gemini_tts import synthesize, MODEL
from faster_whisper import WhisperModel

DEMOS = {
    "en": ("a", "am_michael", "Three aquatic animals with unbelievable superpowers. Number three, the octopus can change its color to blend in. Number two, the electric eel produces powerful electric shocks. And number one, the mantis shrimp strikes incredibly fast. Which of these surprised you most?"),
    "pt": ("p", "pm_santa", "Três animais aquáticos com superpoderes incríveis. Em terceiro lugar, o polvo muda de cor para se camuflar. Em segundo lugar, o poraquê produz descargas elétricas potentes. E em primeiro lugar, o camarão mantis golpeia com uma velocidade impressionante. Qual deles mais surpreendeu você?"),
    "es": ("e", "em_alex", "Tres animales acuáticos con superpoderes increíbles. En tercer lugar, el pulpo cambia de color para camuflarse. En segundo lugar, la anguila eléctrica produce descargas muy potentes. Y en primer lugar, el camarón mantis golpea a una velocidad impresionante. ¿Cuál te sorprendió más?"),
}

FEMALE_VOICES = {"en": "af_heart", "pt": "pf_dora", "es": "ef_dora"}

def normalized(text):
    return re.findall(r"\w+", unicodedata.normalize("NFC", text).casefold())

def align_script(text, recognized_words, duration):
    """Retain the exact script and use recognition only for timing."""
    source = text.split()
    keys = lambda tokens: ["".join(normalized(token)) for token in tokens]
    matcher = difflib.SequenceMatcher(
        None, keys(source), keys([word["text"] for word in recognized_words]),
        autojunk=False,
    )
    aligned = []
    for op, i, j, k, m in matcher.get_opcodes():
        if op == "insert":
            continue
        if op == "equal":
            for original, timing in zip(source[i:j], recognized_words[k:m]):
                aligned.append({**timing, "text": original})
            continue
        if k < m:
            lo, hi = recognized_words[k]["start"], recognized_words[m - 1]["end"]
        else:
            lo = recognized_words[k - 1]["end"] if k else 0.0
            hi = recognized_words[k]["start"] if k < len(recognized_words) else duration
            # A word missed by recognition may have no gap between neighbors.
            # Allocate a small part of the previous word when possible.
            if hi - lo < 0.04 * (j - i) and aligned:
                prev = aligned[-1]
                lo = max(prev["start"], prev["end"] - 0.12 * (j - i))
                prev["end"] = lo
        lo = max(lo, aligned[-1]["end"] if aligned else 0.0)
        hi = max(lo, min(duration, hi))
        weights = [max(1, len(token)) for token in source[i:j]]
        total = sum(weights)
        offset = 0
        for token, weight in zip(source[i:j], weights):
            start = lo + (hi - lo) * offset / total
            offset += weight
            end = lo + (hi - lo) * offset / total
            aligned.append({"text": token, "start": start, "end": end})
    if " ".join(word["text"] for word in aligned) != " ".join(source):
        raise RuntimeError("Subtitle text differs from the original script.")
    return aligned

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--language", choices=DEMOS, required=True)
    parser.add_argument("--script", type=Path)
    parser.add_argument("--gender", choices=["male", "female"], default="male")
    parser.add_argument("--target-seconds", type=float)
    parser.add_argument("--provider", choices=["auto", "gemini", "kokoro"], default=os.environ.get("RR_TTS_PROVIDER", "auto"))
    parser.add_argument("--country", default="")
    parser.add_argument("--niche", default="rankings")
    parser.add_argument("--scenes", type=Path)
    args = parser.parse_args()
    scenes = json.loads(args.scenes.read_text(encoding="utf-8")) if args.scenes else []
    pauses = [(scenes[i+1]["startWord"] if i+1 < len(scenes) else None, scene.get("pauseAfter", 0)) for i, scene in enumerate(scenes) if scene.get("pauseAfter", 0)]
    pause_total = sum(seconds for _, seconds in pauses)
    code, voice, text = DEMOS[args.language]
    if args.gender == "female":
        voice = FEMALE_VOICES[args.language]
    if args.script:
        text = args.script.read_text(encoding="utf-8").strip()
    if not text or len(text) > 7000:
        parser.error("Narration must contain 1–7000 characters.")
    public = Path("public")
    public.mkdir(exist_ok=True)
    audio = public / "narration.wav"
    provider = args.provider
    if provider == "auto":
        provider = "gemini" if os.environ.get("GEMINI_API_KEY", "").strip() else "kokoro"
    if provider == "gemini":
        voice = synthesize(text, args.language, args.gender, args.country, audio, args.niche)
    else:
        from kokoro import KPipeline
        pipeline = KPipeline(lang_code=code, device="cpu")
        chunks = []
        for _, _, samples in pipeline(text, voice=voice, speed=1.0):
            chunks.append(samples.detach().cpu().numpy())
            chunks.append(np.zeros(3600, dtype=np.float32))
        if not chunks:
            raise RuntimeError("Kokoro returned no audio.")
        samples = np.concatenate(chunks)
        if not np.isfinite(samples).all() or not np.any(samples):
            raise RuntimeError("Invalid audio.")
        with wave.open(str(audio), "wb") as wav:
            wav.setparams((1, 2, 24000, 0, "NONE", "not compressed"))
            wav.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())
        duration = len(samples) / 24000
    with wave.open(str(audio), "rb") as wav:
        samples = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2")
        duration = wav.getnframes() / wav.getframerate()
    if not duration or not np.any(samples):
        raise RuntimeError("Narration is empty or silent.")
    if args.target_seconds:
        target = args.target_seconds - 0.5 - pause_total
        if target <= 0:
            raise RuntimeError("Pauses exceed requested duration")
        rate = duration / target
        if not 0.75 <= rate <= 1.35:
            raise RuntimeError(f"Script duration {duration:.1f}s is too far from target {args.target_seconds:.1f}s; adjust script length")
        if abs(rate - 1) > 0.01:
            adjusted = audio.with_name("adjusted.wav")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(audio), "-af", f"atempo={rate:.6f}", str(adjusted)], check=True)
            adjusted.replace(audio)
            with wave.open(str(audio), "rb") as wav:
                duration = wav.getnframes() / wav.getframerate()
    model = WhisperModel("small", device="cpu", compute_type="int8")
    segments, _ = model.transcribe(str(audio), language=args.language,
        word_timestamps=True, beam_size=5, condition_on_previous_text=False)
    words = []
    for segment in segments:
        for word in segment.words or []:
            start = min(duration, max(0, float(word.start)))
            end = min(duration, max(start, float(word.end)))
            if word.word.strip() and end > start:
                words.append({"text": word.word.strip(), "start": start, "end": end})
    recognized = " ".join(word["text"] for word in words)
    score = difflib.SequenceMatcher(None, normalized(text), normalized(recognized)).ratio()
    if not words or score < 0.75:
        raise RuntimeError(f"Transcription similarity too low: {score:.2f}; transcript: {recognized}")
    words = align_script(text, words, duration)
    if pauses:
        with wave.open(str(audio), "rb") as wav:
            params = wav.getparams()
            source = wav.readframes(wav.getnframes())
        sr = params.framerate
        chunks = []
        previous = 0
        shift = 0
        for boundary, seconds in pauses:
            index = len(words) if boundary is None else boundary
            at = min(len(source) // 2, max(previous, round((words[index-1]["end"] - shift) * sr)))
            gap = round(seconds * sr)
            chunks.extend([source[previous*2:at*2], bytes(2 * gap)])
            previous = at
            for word in words[index:]:
                word["start"] += gap / sr
                word["end"] += gap / sr
            shift += gap / sr
        chunks.append(source[previous*2:])
        with wave.open(str(audio), "wb") as wav:
            wav.setparams(params)
            wav.writeframes(b"".join(chunks))
        duration += shift
    props = {"words": words, "durationInFrames": math.ceil(duration * 30) + 15,
             "language": args.language, "voice": voice}
    Path("out").mkdir(exist_ok=True)
    Path("out/props.json").write_text(json.dumps(props, ensure_ascii=False), encoding="utf-8")
    Path("out/narration-report.json").write_text(json.dumps({
        "script": text, "transcript": recognized, "similarity": score,
        "durationSeconds": duration, "voice": voice, "language": args.language,
        "provider": provider, "model": MODEL if provider == "gemini" else "kokoro",
        "words": words}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Voice {voice}: {duration:.2f}s; word-match similarity {score:.2f}")

if __name__ == "__main__":
    main()
