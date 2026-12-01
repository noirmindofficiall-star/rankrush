"""Check scene ambience and the real FFmpeg mastering path."""
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import wave

import numpy as np
from mix_audio import documentary_bed, main

def run():
    props = {"niche": "terror_misterios", "durationInFrames": 180,
             "scenes": [{"start": 0, "sound": "forest", "time_of_day": "night"},
                        {"start": 2, "sound": "silence"},
                        {"start": 4, "sound": "whistle_far"}]}
    bed = documentary_bed(props, 24000, 144000)
    assert bed.shape == (144000, 2)
    assert float(np.max(np.abs(bed[:48000]))) > 0
    assert np.all(bed[48000:96000] == 0)
    assert np.std(bed[96000:, 0]) > np.std(bed[96000:, 1])
    original = Path.cwd()
    with TemporaryDirectory() as tmp:
        try:
            os.chdir(tmp)
            Path("public").mkdir()
            Path("out").mkdir()
            subprocess.run(["espeak-ng", "-w", "public/narration.wav",
                            "This is a narration test. The voice continues naturally."], check=True)
            Path("out/props.json").write_text(json.dumps(props))
            main()
            with wave.open("public/mixed.wav", "rb") as audio:
                assert audio.getnchannels() == 2
                assert abs(audio.getnframes()/audio.getframerate() - 6) < .02
            cues = json.loads(Path("out/sound-cues.json").read_text())
            assert [x["cue"] for x in cues] == ["forest", "silence", "whistle_far"]
            assert cues[-1]["end"] == 6
            report = json.loads(Path("out/mix-report.json").read_text())
            assert -19 <= float(report["output_i"]) <= -13, report
            assert float(report["output_tp"]) <= -1, report
        finally:
            os.chdir(original)
    print("Context cues, natural duration, stereo position and FFmpeg master passed.")

if __name__ == "__main__":
    run()
