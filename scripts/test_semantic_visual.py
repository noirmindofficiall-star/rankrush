"""Check real model scores for clearly matching and unrelated photographs."""
from pathlib import Path
import os
import shutil
from unittest.mock import patch
import media
from tempfile import TemporaryDirectory
from PIL import Image
from skimage import data
from semantic_visual import similarity, MIN_SIMILARITY, review, MIN_DETAIL_SIMILARITY, accepted

def main():
    assert media.visual_description({"expected_visual": "A farm at dusk", "time_of_day": "dawn"}) == "A farm at dawn"
    assert media.visual_description({"expected_visual": "A farm", "time_of_day": "night"}) == "A farm, night lighting"
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        astronaut = root / "astronaut.jpg"
        cat = root / "cat.jpg"
        Image.fromarray(data.astronaut()).save(astronaut)
        Image.fromarray(data.chelsea()).save(cat)
        descriptions = ["An astronaut in a space suit", "A close-up photograph of a tabby cat"]
        scores = [[similarity(path, "image", text) for text in descriptions]
                  for path in (astronaut, cat)]
        print("Visual similarity matrix (astronaut, cat):", scores)
        assert scores[0][0] >= MIN_SIMILARITY and scores[1][1] >= MIN_SIMILARITY, scores
        assert scores[0][0] > scores[1][0] and scores[1][1] > scores[0][1], scores
        assert scores[1][0] < MIN_SIMILARITY and scores[0][1] < MIN_SIMILARITY, scores
        print("Actual CLIP model matched both photos and rejected unrelated content.")
        compound_score, detail_scores = review(cat, "image", "A close-up tabby cat and a Saturn V rocket launching into space")
        print("Required element scores:", detail_scores)
        assert len(detail_scores) == 2 and min(detail_scores.values()) < MIN_DETAIL_SIMILARITY, detail_scores
        assert not accepted(compound_score, detail_scores)
        print("A relevant main subject does not mask a missing required visual element.")
        original = Path.cwd()
        try:
            os.chdir(root)
            directory = Path("public/media")
            directory.mkdir(parents=True)
            candidates = [
                {"kind": "image", "title": descriptions[0], "source": str(path),
                 "url": str(path), "author": "test fixture", "license": "test fixture",
                 "licenseUrl": "", "provider": "test"}
                for path in (cat, astronaut)
            ]
            def fixture_download(candidate, stem):
                target = stem.with_suffix(".jpg")
                shutil.copyfile(candidate["url"], target)
                return target
            scene = {"label": "Astronaut", "format": "16:9", "query": descriptions[0],
                     "expected_visual": descriptions[0]}
            with patch.object(media, "commons_media", return_value=iter(candidates)), \
                 patch.object(media, "openverse_media", return_value=iter(())), \
                 patch.object(media, "download", side_effect=fixture_download), \
                 patch.dict(os.environ, {"PEXELS_API_KEY": "", "PIXABAY_API_KEY": ""}):
                selected = media.select_media(scene, directory / "scene", set())
            assert selected["source"] == str(astronaut), selected
            assert selected["quality"]["semanticSimilarity"] >= MIN_SIMILARITY
            print("Actual selection rejected the misleading cat candidate and chose the astronaut.")
            reused = media.reuse_compatible_image(scene, directory / "reused", [selected])
            assert reused and reused["source"] == selected["source"] and reused["file"] != selected["file"]
            assert (Path("public") / reused["file"]).is_file()
            unrelated = {"expected_visual": descriptions[1]}
            assert media.reuse_compatible_image(unrelated, directory / "unrelated", [selected]) is None
            assert media.reuse_compatible_image({**scene, "time_of_day": "night"}, directory / "night",
                                                [{**selected, "time_of_day": "day"}]) is None
            print("Reuse preserves provenance and rejects unrelated imagery and incompatible time.")
            planned = {**scene, "query": "no matching stock visual",
                       "generation_prompt": "Photo of an astronaut in a space suit"}
            def fixture_generate(config, stem):
                assert config["ai_model"] == "sd15_lcm"
                assert "astronaut" in config["ai_prompt"]
                target = stem.with_suffix(".jpg")
                shutil.copyfile(astronaut, target)
                return {"kind": "image", "file": str(target.relative_to("public")),
                        "aiGenerated": True, "quality": {}}
            budget = [1]
            with patch.object(media, "commons_media", side_effect=lambda s: iter(())), \
                 patch.object(media, "openverse_media", side_effect=lambda s: iter(())), \
                 patch.object(media, "try_generate", side_effect=fixture_generate) as generator, \
                 patch.dict(os.environ, {"PEXELS_API_KEY": "", "PIXABAY_API_KEY": ""}):
                replacement = media.select_media(planned, directory / "replacement", set(),
                                                 generation_budget=budget)
                assert replacement["aiGenerated"] and replacement["quality"]["semanticSimilarity"] >= MIN_SIMILARITY
                assert budget == [0]
                missing = media.select_media(planned, directory / "exhausted", set(),
                                             generation_budget=budget)
                assert missing["kind"] == "fallback" and generator.call_count == 1
            print("Replacement routing passed with real CLIP validation and a simulated generator.")
            grouped = {**planned, "visual_group": "space_suit"}
            reference = {"file": replacement["file"], "author": "local test fixture",
                         "license": "test fixture"}
            def fixture_reference_generate(config, stem):
                assert config["ai_model"] == "ip_adapter"
                assert config["ai_reference"] == reference["file"]
                assert config["ai_reference_credit"] == reference["author"]
                target = stem.with_suffix(".jpg")
                shutil.copyfile(astronaut, target)
                return {"kind": "image", "file": str(target.relative_to("public")),
                        "quality": {}, "aiGenerated": True}
            with patch.object(media, "commons_media", side_effect=lambda s: iter(())), \
                 patch.object(media, "openverse_media", side_effect=lambda s: iter(())), \
                 patch.object(media, "try_generate", side_effect=fixture_reference_generate), \
                 patch.dict(os.environ, {"PEXELS_API_KEY": "", "PIXABAY_API_KEY": ""}):
                coherent = media.select_media(grouped, directory / "coherent", set(),
                                             generation_budget=[1], reference_groups={"space_suit": reference})
            assert coherent["referenceGroup"] == "space_suit"
            assert coherent["referenceFile"] == reference["file"]
            print("Reference routing preserves the visual group and credits.")
        finally:
            os.chdir(original)

if __name__ == "__main__":
    main()
