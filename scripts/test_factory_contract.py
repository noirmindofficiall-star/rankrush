"""Fast offline checks of the factory settings and Gemini rate-limit handling."""
import base64
import io
import itertools
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
import wave
from email.message import Message
from unittest.mock import patch
from urllib.error import HTTPError

from episode import NICHES, validate
import gemini_tts


class FactorySettingsTests(unittest.TestCase):
    def episode(self):
        return {"title": "Demo", "description": "Test", "scenes": [
            {"label": "First", "narration": "First scene.", "query": "forest", "rank": 2},
            {"label": "Second", "narration": "Second scene.", "query": "mountain", "rank": 1},
        ]}

    def settings(self, niche, lang, fmt, gender, mode, duration):
        return {"niche": niche, "language": lang, "format": fmt, "voice": gender,
                "duration": duration, "theme": "Nature", "country": "Brasil",
                "brand": "", "caption_mode": mode}

    def maximum(self, niche, fmt):
        return 180 if fmt == "9:16" else (600 if niche == "terror_misterios" else 300)

    def test_all_supported_settings(self):
        modes = ("auto", "off", "plain", "animated", "highlight", "selective")
        for niche, lang, fmt, gender, mode, bound in itertools.product(
                sorted(NICHES), ("pt", "en", "es"), ("9:16", "16:9"),
                ("male", "female"), modes, ("min", "max")):
            duration = 15 if bound == "min" else self.maximum(niche, fmt)
            with self.subTest(niche=niche, lang=lang, fmt=fmt, gender=gender, mode=mode, duration=duration):
                result = validate(self.settings(niche, lang, fmt, gender, mode, duration), self.episode())
                self.assertEqual(result["duration"], duration)
                self.assertEqual(result["captionMode"], mode)
                self.assertEqual(result["format"], fmt)

    def test_invalid_duration_boundaries(self):
        for niche, fmt in itertools.product(sorted(NICHES), ("9:16", "16:9")):
            for duration in (14, self.maximum(niche, fmt) + 1):
                with self.subTest(niche=niche, fmt=fmt, duration=duration):
                    with self.assertRaisesRegex(ValueError, "Duration"):
                        validate(self.settings(niche, "pt", fmt, "male", "auto", duration), self.episode())


class GeminiRetryTests(unittest.TestCase):
    def error(self, code, retry=None):
        headers = Message()
        if retry is not None:
            headers["Retry-After"] = str(retry)
        return HTTPError(gemini_tts.URL, code, "test", headers, None)

    def response(self):
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as audio:
            audio.setparams((1, 2, 24000, 0, "NONE", "not compressed"))
            audio.writeframes(b"\x01\x02" * 2400)
        payload = {"steps": [{"type": "model_output", "content": [
            {"type": "audio", "data": base64.b64encode(buffer.getvalue()).decode()}]}]}
        return io.BytesIO(json.dumps(payload).encode())

    def convert_locally(self, command, **kwargs):
        shutil.copyfile(command[command.index("-i") + 1], command[-1])

    def test_recover_from_temporary_rate_limit(self):
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder) / "output.wav"
            with patch.dict(os.environ, {"GEMINI_API_KEY": "test-only"}), \
                    patch.object(gemini_tts, "urlopen", side_effect=[self.error(429, 35), self.response()]) as api, \
                    patch.object(gemini_tts.time, "sleep") as delay, \
                    patch.object(gemini_tts.subprocess, "run", side_effect=self.convert_locally):
                self.assertEqual(gemini_tts.synthesize("Hello", "en", "male", "US", dest), "Puck")
                self.assertTrue(dest.is_file())
                self.assertEqual(api.call_count, 2)
                delay.assert_called_once_with(35)

    def test_bounded_retries_and_permission_errors(self):
        for code, retry, calls in ((403, None, 1), (429, None, 3), (429, 120, 1)):
            with tempfile.TemporaryDirectory() as folder:
                with patch.dict(os.environ, {"GEMINI_API_KEY": "test-only"}), \
                        patch.object(gemini_tts, "urlopen", side_effect=self.error(code, retry)) as api, \
                        patch.object(gemini_tts.time, "sleep"):
                    with self.assertRaisesRegex(RuntimeError, str(code)):
                        gemini_tts.synthesize("Hello", "en", "male", "US", Path(folder) / "output.wav")
                    self.assertEqual(api.call_count, calls)


if __name__ == "__main__":
    unittest.main()
