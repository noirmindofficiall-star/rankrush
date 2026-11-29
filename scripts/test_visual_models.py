"""Smoke test all three local AI inference paths using a bundled sample photo."""
from PIL import Image
from skimage import data
import numpy as np
from visual_enhance import foreground_mask, estimate_depth, ai_restore, subject_point

def main():
    image = Image.fromarray(data.astronaut()).resize((128,128))
    mask = foreground_mask(image)
    depth = estimate_depth(image)
    restored = ai_restore(image)
    assert mask.size == image.size and np.asarray(mask).std()>0
    assert depth.size == image.size and np.asarray(depth).std()>0
    assert restored.width == image.width*4 and restored.height == image.height*4
    assert all(0 <= value <= 1 for value in subject_point(image))
    print("ONNX segmentation, transformer depth estimation and Real-ESRGAN CPU inference passed.")

if __name__ == "__main__":
    main()
