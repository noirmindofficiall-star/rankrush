"""Generate Gemini narration with the free-tier Flash-Lite TTS model."""
import base64
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

MODEL = "gemini-3.8-flash-lite-tts"
URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
VOICES = {"male": "Puck", "female": "Kore"}
ACCENTS = {"en": "natural American English", "pt": "natural Brazilian Portuguese",
           "es": "natural Spanish"}

def synthesize(text, language, gender, country, output, niche="rankings"):
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise RuntimeError("Configure the GitHub secret GEMINI_API_KEY first.")
    voice = VOICES[gender]
    accent = ACCENTS[language]
    if language == "es" and country:
        accent += f" suited to the audience in {country}"
    style = (f"Speak in {accent}. Sound like a friendly young adult video narrator, "
             "with natural conversational rhythm, light humor, clear pronunciation, "
             "expressive emphasis and energetic pacing. Speak the transcript verbatim.")
    if niche == "terror_misterios":
        style = f"Speak in {accent}. Narrate verbatim in an intimate, restrained documentary voice, with deliberate suspense, natural breathing and clear articulation."
    payload = {"model": MODEL, "input": [{"type": "user_input", "content": [
        {"type": "text", "text": text,
         "annotations": [{"type": "speech_metadata", "style": style}]}]}],
        "response_format": {"type": "audio"},
        "generation_config": {"speech_config": [{"voice": voice}]}}
    request = Request(URL, data=json.dumps(payload).encode("utf-8"),
                      headers={"Content-Type": "application/json", "x-goog-api-key": key},
                      method="POST")
    for attempt in range(3):
        try:
            with urlopen(request, timeout=300) as response:
                result = json.load(response)
            break
        except HTTPError as error:
            if error.code == 429 and attempt < 2:
                retry_after = error.headers.get("Retry-After", "")
                delay = max(30 * (attempt + 1), int(retry_after) if retry_after.isdigit() else 0)
                if delay <= 90:
                    print(f"Gemini TTS rate limited. Retrying in {delay} seconds.")
                    time.sleep(delay)
                    continue
            raise RuntimeError(f"Gemini TTS failed (HTTP {error.code}). Check key, model access and free quota.") from None
        except URLError:
            raise RuntimeError("Could not connect to Gemini TTS.") from None
    blocks = [item for step in result.get("steps", []) if step.get("type") == "model_output"
              for item in step.get("content", []) if item.get("type") == "audio"]
    if not blocks or not blocks[-1].get("data"):
        raise RuntimeError("Gemini TTS returned no audio.")
    audio = base64.b64decode(blocks[-1]["data"], validate=True)
    with tempfile.TemporaryDirectory() as temp:
        source = Path(temp) / "gemini.wav"
        source.write_bytes(audio)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(source),
                        "-ac", "1", "-ar", "24000", "-c:a", "pcm_s16le", str(output)],
                       check=True)
    return voice
