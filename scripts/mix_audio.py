"""Create an original, quiet electronic backing track and mix under narration."""
import json
import math
from pathlib import Path
import wave
import subprocess
import re
import hashlib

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

def wind_texture(rng, size, sr):
    step = max(1, sr // 80)
    points = np.arange(0, size + step, step)
    gusts = np.interp(np.arange(size), points, rng.normal(0, .25, len(points)))
    fine = np.convolve(rng.normal(0, .12, size), np.ones(24) / 24, mode="same")
    return gusts + fine[:size]

def insect_texture(t):
    chirps = np.clip(np.sin(2*np.pi*2.7*t + .15*np.sin(2*np.pi*.19*t)), 0, 1)**9
    distant = np.clip(np.sin(2*np.pi*1.8*t + 1.1), 0, 1)**12
    return .65*np.sin(2*np.pi*3600*t)*chirps + .28*np.sin(2*np.pi*4200*t)*distant

def layered_ambience(rng, size, sr):
    """Low-level continuous outdoor bed; individual events sit above it."""
    t = np.arange(size) / sr
    wind = wind_texture(rng, size, sr)
    insects = insect_texture(t)
    return .45 * wind + .055 * insects

def documentary_bed(props, sr, length):
    """Original stereo ambience with scene-specific silence and whistle distance."""
    result = np.zeros((length, 2), dtype=np.float32)
    rng = np.random.default_rng(42)
    scenes = props.get("scenes", [])
    for i, scene in enumerate(scenes):
        start = min(length, round(scene["start"] * sr))
        end = min(length, round(scenes[i+1]["start"] * sr)) if i+1 < len(scenes) else length
        size = end - start
        cue = scene.get("sound", "drone")
        if size <= 0 or cue == "silence" or scene.get("music_level") == "silent":
            continue
        t = np.arange(size) / sr
        envelope = np.minimum(t / .15, 1) * np.minimum((size / sr - t) / .15, 1)
        if cue.startswith("whistle"):
            distance = {"whistle_far": (.016, -.8), "whistle_near": (.035, .65), "whistle_inside": (.06, 0)}[cue]
            pulse = np.clip(np.sin(2*np.pi*.45*t), 0, 1)**3
            phase = 2*np.pi*(810*t + 15*np.sin(2*np.pi*.45*t))
            signal = (np.sin(phase) + .07*np.sin(phase*2)) * pulse
            gain, pan = distance
        elif cue == "wind":
            signal = wind_texture(rng, size, sr)
            gain, pan = .027, -.2
        elif cue == "crickets":
            signal = insect_texture(t)
            gain, pan = .012, .3
        elif cue in ("forest", "farm"):
            signal = wind_texture(rng, size, sr) + (.35 if cue == "forest" else .18)*insect_texture(t)
            gain, pan = .025, -.1
        elif cue == "room":
            signal = wind_texture(rng, size, sr)*.25 + .1*np.sin(2*np.pi*60*t)
            gain, pan = .013, 0
        elif cue == "wood":
            onset = np.maximum(0, t - .2)
            creak = np.sin(2*np.pi*(170*onset + 95*onset**2))*np.exp(-onset*3.5)*(t >= .2)
            signal = .45*creak + .15*wind_texture(rng, size, sr)
            gain, pan = .023, -.3
        else:
            signal = (np.sin(2*np.pi*46*t) + .35*np.sin(2*np.pi*49*t)) * (.7+.3*np.sin(2*np.pi*.12*t))
            gain, pan = .022, 0
        intensity = {"quiet": .55, "normal": 1, "intense": 1.35}.get(scene.get("music_level"), 1)
        # Local cues and ambience have separate gains; silence remains exact.
        event = signal * envelope * gain * intensity
        background = layered_ambience(rng, size, sr) * envelope * .018 * intensity
        if cue == "room":
            background *= .20
        if cue.startswith("whistle"):
            # A small delayed reflection gives the whistle a sense of space.
            delay = min(size, int(sr * (.095 if cue == "whistle_far" else .045)))
            reflected = np.zeros(size)
            if delay < size:
                reflected[delay:] = .19 * event[:size-delay]
        else:
            reflected = np.zeros(size)
        result[start:end, 0] = event * math.sqrt((1-pan)/2) + background * .72 + reflected * .55
        result[start:end, 1] = event * math.sqrt((1+pan)/2) + background * .65 + reflected * .8
    return result

def main():
    # Preserve sample rate and timestamps while removing rumble and evening voice dynamics.
    filtered = Path("public/voice-treated.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", "public/narration.wav", "-af",
        "highpass=f=75,lowpass=f=11000,acompressor=threshold=0.125:ratio=2.2:attack=12:release=140:makeup=1.1",
        "-c:a", "pcm_s16le", str(filtered)], check=True)
    with wave.open(str(filtered), "rb") as voice:
        sr = voice.getframerate()
        narration = np.frombuffer(voice.readframes(voice.getnframes()), dtype="<i2").astype(np.float32) / 32768
    props = json.loads(Path("out/props.json").read_text(encoding="utf-8"))
    length = math.ceil(props["durationInFrames"] / 30 * sr)
    spoken = np.zeros(length, dtype=np.float32)
    spoken[:min(length, len(narration))] = narration[:length]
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
        "luxo": (76, [49, 65.406, 73.416, 82.407]),
        "ciencia": (92, [55, 73.416, 82.407, 98]),
        "futebol": (124, [55, 65.406, 73.416, 98]),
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
    # Shape the original score by narrative role; retain word-level cue timing.
    scenes = props.get("scenes", [])
    gain_points = [0]
    gain_values = [1.0]
    levels = {"hook":1.05,"explanation":.68,"reveal":1.18,"humor":.7,"suspense":.25,"closing":.75}
    overrides = {"quiet":.3,"normal":.75,"intense":1.2,"silent":0}
    for scene in scenes:
        offset = min(length-1, max(0, int(scene["start"]*sr)))
        gain = overrides.get(scene.get("music_level"),levels.get(scene.get("beat"),.8))
        if offset == gain_points[-1]:
            gain_values[-1] = gain
        else:
            gain_points.extend([max(gain_points[-1],offset-int(.25*sr)),offset])
            gain_values.extend([gain_values[-1],gain])
    gain_points.append(length)
    gain_values.append(gain_values[-1])
    music *= np.interp(np.arange(length),gain_points,gain_values)
    # Detect actual beat positions for the editorial report; the exact scene cue is not moved.
    beat_report = []
    try:
        import librosa
        excerpt = music[:min(length,sr*60)]
        _, beats = librosa.beat.beat_track(y=excerpt, sr=sr, units="time")
        beat_report = [round(float(x),3) for x in beats]
    except Exception as error:
        print("Beat analysis unavailable:",type(error).__name__)
    Path("out/music-beats.json").write_text(json.dumps({"plannedBPM":tempo,"detectedBeatSeconds":beat_report,"analysisSeconds":min(length/sr,60)},indent=2),encoding="utf-8")
    # Short original ascending accent at rank changes.
    effects = np.zeros(length, dtype=np.float32)
    for scene in props.get("scenes", []):
        cue = scene.get("effect", "whoosh" if scene["start"] else "none")
        if cue == "none" or scene.get("sound") == "silence":
            continue
        offset = int(scene["start"] * sr)
        size = min(int(0.28 * sr), length - offset)
        if size <= 0:
            continue
        t = np.arange(size) / sr
        if cue == "impact":
            effect = np.sin(2*np.pi*(85*t+3*(1-np.exp(-35*t)))) * np.exp(-15*t)
        elif cue == "pop":
            effect = np.sin(2*np.pi*(500*t-100*t*t)) * np.exp(-18*t)
        else:
            effect = np.sin(2*np.pi*(420*t+1100*t*t)) * np.sin(np.pi*t/.28)**2
        effects[offset:offset+size] += effect
    # Stable three-note motif for a named channel, with restrained volume.
    if props.get("brand") and props.get("niche") != "terror_misterios":
        digest = hashlib.sha256(props["brand"].casefold().encode()).digest()
        for i, byte in enumerate(digest[:3]):
            start = int(i*.12*sr)
            size = min(int(.19*sr), length-start)
            if size <= 0:
                continue
            t = np.arange(size)/sr
            hz = 220*2**((byte%12)/12)
            effects[start:start+size] += .3*np.sin(2*np.pi*hz*t)*np.sin(np.pi*t/.19)**2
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
    documentary = props.get("niche") == "terror_misterios"
    if documentary:
        cues = [{"start": scene["start"], "end": scenes[i+1]["start"] if i+1<len(scenes) else length/sr,
                 "cue": scene.get("sound", "drone"), "timeOfDay": scene.get("time_of_day", "unspecified")}
                for i, scene in enumerate(scenes)]
        Path("out/sound-cues.json").write_text(json.dumps(cues, indent=2), encoding="utf-8")
        bed = documentary_bed(props, sr, length)
        # Preserve audible ambience during speech, while pauses expose the full soundscape.
        documentary_duck = .55 + .45 * duck
        mixed = spoken[:, None] + bed * documentary_duck[:, None] + scale(effects, 0.065)[:, None]
    else:
        mixed = spoken + scale(music, 0.16) * duck + scale(effects, 0.045)
    fade = min(int(sr * 0.15), length // 2)
    tail = np.linspace(1, 0, fade)
    mixed[-fade:] *= tail[:, None] if documentary else tail
    mixed *= min(1.0, 0.94 / max(float(np.max(np.abs(mixed))), 0.001))
    with wave.open("public/mixed.wav", "wb") as out:
        out.setparams((2 if documentary else 1, 2, sr, 0, "NONE", "not compressed"))
        out.writeframes((mixed * 32767).astype("<i2").tobytes())
    normalize_audio(Path("public/mixed.wav"))
    props["audioFile"] = "mixed.wav"
    Path("out/props.json").write_text(json.dumps(props, ensure_ascii=False), encoding="utf-8")
    Path("out/audio-credits.txt").write_text(
        ("Original procedural stereo suspense ambience and whistle cues generated by RankRush. No external samples.\n" if documentary else "Original procedural backing track and transition tones generated by RankRush. No external music samples.\n"), encoding="utf-8")

if __name__ == "__main__":
    main()
