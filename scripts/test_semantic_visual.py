"""Check real model scores for clearly matching and unrelated photographs."""
from pathlib import Path
from tempfile import TemporaryDirectory
from PIL import Image
from skimage import data
from semantic_visual import similarity, MIN_SIMILARITY

def main():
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

if __name__ == "__main__":
    main()
