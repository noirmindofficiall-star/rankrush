"""Exercise the automatic substitution end to end with actual CPU generation."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import os
import media

def main():
    original = Path.cwd()
    with TemporaryDirectory() as tmp:
        try:
            os.chdir(tmp)
            directory = Path("public/media")
            directory.mkdir(parents=True)
            scene = {
                "label": "Red apple", "format": "16:9",
                "query": "a red apple on a plain white background",
                "expected_visual": "A photograph of a red apple",
                "generation_prompt": "Studio photograph of a single red apple on a plain white background, centered, natural realistic texture",
            }
            budget = [1]
            # No online stock results, so only the generation and CLIP paths run.
            with patch.object(media, "commons_media", side_effect=lambda s: iter(())), \
                 patch.object(media, "openverse_media", side_effect=lambda s: iter(())), \
                 patch.dict(os.environ, {"PEXELS_API_KEY": "", "PIXABAY_API_KEY": ""}):
                selected = media.select_media(scene, directory / "apple", set(),
                                             generation_budget=budget)
            print(selected)
            assert budget == [0], budget
            assert selected.get("aiGenerated") and selected["kind"] == "image", selected
            assert (Path("public") / selected["file"]).is_file(), selected
            assert "semanticSimilarity" in selected["quality"], selected
            assert "illustration" in selected["changes"].lower(), selected
            print("Real SD1.5 generation, CLIP review, credits and fallback routing passed.")
            second_scene = {**scene, "visual_group": "apple_studio",
                            "generation_prompt": "Natural close-up photograph of the same red apple from a slightly different angle, white background"}
            with patch.object(media, "commons_media", side_effect=lambda s: iter(())), \
                 patch.object(media, "openverse_media", side_effect=lambda s: iter(())), \
                 patch.dict(os.environ, {"PEXELS_API_KEY": "", "PIXABAY_API_KEY": ""}):
                second = media.select_media(second_scene, directory / "second-apple", set(),
                                            generation_budget=[1], reference_groups={"apple_studio": selected})
            print(second)
            assert second.get("model") == "ip_adapter", second
            assert second["referenceGroup"] == "apple_studio"
            assert second["referenceFile"] == selected["file"]
            assert second["aiGenerated"] and "Reference:" in second["changes"]
            print("Actual IP-Adapter generation used the earlier visual as a credited reference.")
        finally:
            os.chdir(original)

if __name__ == "__main__":
    main()
