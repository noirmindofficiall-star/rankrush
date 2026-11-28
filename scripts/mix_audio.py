"""Create an original, quiet electronic backing track and mix under narration."""
import json
import math
from pathlib import Path
import wave
import subprocess
import re

import numpy as np

def normalize_audio(path):
    base = "loudnorm=I=-16:TP=-1.5:LRA=9"
    measured = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-af", base + ":print_format=json", "-f", "null", "-"],
        capture_output=True, text=True, check=True)
    stats = json.loads(re.findall(r"\{[^{}]+\}", measured.stderr)[-1])
    settings = base + ":linear=true:print_format=json"
    for key, source in [("measured_I", "input_i"), ("measured_TP", "input_tp"), ("measured_LRA", "input_lra"),
                        ("measured_thresh", "input_thresh"), ("offset", "target_offset")]:
        settings += ":" + key + "=" + stats[source]
    target = path.with_name("mastered.wav")
    completed = subprocess.run(["ffmpeg", "-hide_banner", "-y", "-i", str(path), "-af", settings,
        "-ar", "48000", "-c:a", "pcm_s16le", str(target)], capture_output=True, text=True, check=True)
    final_stats = json.loads(re.findall(r"\{[^{}]+\}", completed.stderr)[-1])
    target.replace(path)
    Path("out/mix-report.json").write_text(json.dumps(final_stats, indent=2), encoding="utf-8")
    print("Audio mastering:", final_stats["output_i"], "LUFS; peak", final_stats["output_tp"], "dBTP")

def main():
    with wave.open("public/narration.wav", "rb") as voice:
        sr = voice.getframerate()
        narration = np.frombuffer(voice.readframes(voice.getnframes()), dtype="<i2").astype(np.float32) / 32768
    props = json.loads(Path("out/props.json").read_text(encoding="utf-8"))
    length = math.ceil(props["durationInFrames"] / 30 * sr)
    spoken = np.zeros(length, dtype=np.float32)
    spoken[:len(narration)] = narration
    music = np.zeros(length, dtype=np.float32)
    rng = np.random.default_rng(42)
    profile = {
        "rankings": (112, [55, 65.406, 49, 73.416]),
        "curiosidades": (104, [65.406, 82.407, 73.416, 98]),
        "geografia": (88, [55, 73.416, 65.406, 82.407]),
        "historia": (72, [49, 58.27, 65.406, 55]),
        "psicologia": (76, [55, 65.406, 69.296, 58.27]),
        "noticias": (116, [65.406, 73.416, 65.406, 82.407]),
        "motivacao": (96, [65.406, 82.407, 98, 87.307]),
        "terror_misterios": (60, [46.249, 49, 51.913, 43.654]),
        "tecnologia": (106, [55, 82.407, 65.406, 73.416]),
        "historias_biblicas": (66, [65.406, 73.416, 87.307, 98]),
        "viagens": (100, [65.406, 87.307, 73.416, 98]),
    }
    tempo, notes = profile.get(props.get("niche", "rankings"), profile["rankings"])
    beat = 60 / tempo
    # An original four-note bass pattern with muted percussion.
    for i, start in enumerate(np.arange(0, length / sr, beat)):
        begin = int(start * sr)
        size = min(int(beat * sr), length - begin)
        t = np.arange(size) / sr
        envelope = np.minimum(t / 0.025, 1) * np.exp(-t * 5.5)
        frequency = notes[(i // 2) % 4]
        tone = (np.sin(2 * np.pi * frequency * t) + 0.2 * np.sin(4 * np.pi * frequency * t)) * envelope
        kick = np.sin(2 * np.pi * (52 * t + 4 * (1 - np.exp(-t * 35)))) * np.exp(-t * 25)
        hat = rng.normal(0, 1, size) * np.exp(-t * 65)
        music[begin:begin+size] += (0.48 * tone + 0.25 * kick + 0.055 * hat)
    # Short original ascending accent at rank changes.
    effects = np.zeros(length, dtype=np.float32)
    for scene in props.get("scenes", [])[1:]:
        offset = int(scene["start"] * sr)
        size = min(int(0.20 * sr), length - offset)
        t = np.arange(size) / sr
        effects[offset:offset+size] += np.sin(2 * np.pi * (420 * t + 1100 * t * t)) * np.sin(np.pi * t / 0.20) ** 2
    voice_rms = float(np.sqrt(np.mean(narration ** 2)))
    voice_gain = min(0.20 / max(voice_rms, 0.001), 0.88 / max(float(np.max(np.abs(narration))), 0.001))
    spoken *= voice_gain
    level = float(np.sqrt(np.mean(spoken ** 2)))
    def scale(signal, ratio):
        rms = float(np.sqrt(np.mean(signal ** 2)))
        return signal * min(ratio * level / max(rms, 0.001), 0.20)
    # Maintain a substantially lower bed and accent level than speech.
    block = max(1, int(sr * 0.04))
    pad = (-len(spoken)) % block
    levels = np.sqrt(np.mean(np.pad(spoken, (0, pad)).reshape(-1, block) ** 2, axis=1))
    activity = np.clip(levels / max(level * 0.4, 0.003), 0, 1)
    # Smooth gain changes over a few frames so the music breathes in pauses.
    smooth = np.convolve(activity, np.ones(5) / 5, mode="same")
    duck = 1 - 0.65 * np.interp(np.arange(length), np.arange(len(smooth)) * block, smooth)
    mixed = spoken + scale(music, 0.16) * duck + scale(effects, 0.045)
    fade = min(int(sr * 0.15), length // 2)
    mixed[-fade:] *= np.linspace(1, 0, fade)
    mixed *= min(1.0, 0.94 / max(float(np.max(np.abs(mixed))), 0.001))
    with wave.open("public/mixed.wav", "wb") as out:
        out.setparams((1, 2, sr, 0, "NONE", "not compressed"))
        out.writeframes((mixed * 32767).astype("<i2").tobytes())
    normalize_audio(Path("public/mixed.wav"))
    props["audioFile"] = "mixed.wav"
    Path("out/props.json").write_text(json.dumps(props, ensure_ascii=False), encoding="utf-8")
    Path("out/audio-credits.txt").write_text(
        "Original procedural backing track and transition tones generated by RankRush. No external music samples.\n", encoding="utf-8")

if __name__ == "__main__":
    main()
