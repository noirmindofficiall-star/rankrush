"""Regression for repeated documentary stills and fallback ordering."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import os

import media


def main():
    original = Path.cwd()
    with TemporaryDirectory() as directory:
        try:
            os.chdir(directory)
            target = Path("public/media")
            target.mkdir(parents=True)
            (target / "a.jpg").write_bytes(b"fixture")
            selected = {"kind": "image", "file": "media/a.jpg", "source": "fixture",
                        "license": "CC0", "quality": {"fingerprint": "1010"}, "changes": ""}
            filler = {"kind": "map"}
            scene = {"documentary": True, "expected_visual": "room", "query": "room"}
            with patch("semantic_visual.review", return_value=(.9, {})):
                assert media.reuse_compatible_image(scene, target / "too-soon", [selected]) is None
                distant = [selected, filler, filler, filler]
                reused = media.reuse_compatible_image(scene, target / "later", distant)
                assert reused and reused["source"] == selected["source"]
                assert media.reuse_compatible_image(scene, target / "third",
                    distant + [reused, filler, filler, filler]) is None
            print("Documentary reuse spacing and maximum two appearances verified.")
        finally:
            os.chdir(original)


if __name__ == "__main__":
    main()
