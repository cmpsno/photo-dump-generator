"""Generate a synthetic photo batch to verify the CLI end to end.

Creates 10 images with known qualities: sharp/colorful standouts,
a blurred copy, a dark copy, a flat copy, near-duplicates, and
different palettes. Run:
    python scripts/make_sample_batch.py
    python -m dumpgen sample_batch --count 6 --out sample_out
"""
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT = os.path.join(os.path.dirname(__file__), "..", "sample_batch")
random.seed(7)
np.random.seed(7)


def noisy_scene(base_color, size=(900, 1200), detail=True):
    """A photo-like scene: gradient + shapes + noise."""
    w, h = size
    arr = np.zeros((h, w, 3), dtype=np.uint8)
    x = np.linspace(0, 1, w)
    y = np.linspace(0, 1, h)
    xx, yy = np.meshgrid(x, y)
    for i, c in enumerate(base_color):
        arr[..., i] = np.clip(
            c * (0.6 + 0.4 * xx) + 40 * yy * (1 if i % 2 else -1), 0, 255
        ).astype(np.uint8)
    img = Image.fromarray(arr, "RGB")
    d = ImageDraw.Draw(img)
    if detail:
        for _ in range(60):
            x0, y0 = random.randint(0, w - 40), random.randint(0, h - 40)
            r = random.randint(5, 60)
            fill = tuple(random.randint(0, 255) for _ in range(3))
            d.ellipse([x0, y0, x0 + r, y0 + r], fill=fill)
        for _ in range(25):
            x0, y0 = random.randint(0, w), random.randint(0, h)
            d.line([x0, y0, x0 + random.randint(-150, 150),
                    y0 + random.randint(-150, 150)],
                   fill=tuple(random.randint(0, 255) for _ in range(3)), width=4)
    # Sensor-noise texture for real sharpness signal.
    noise = np.random.randint(-12, 13, size=(h, w, 1), dtype=np.int16)
    arr = np.clip(np.asarray(img, dtype=np.int16) + noise, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, "RGB")


def main():
    os.makedirs(OUT, exist_ok=True)
    scenes = {
        "01_sunset_red.jpg": ((220, 90, 40), True),
        "02_ocean_blue.jpg": ((40, 110, 220), True),
        "03_park_green.jpg": ((50, 180, 80), True),
        "04_city_warm.jpg": ((200, 160, 60), True),
        "05_neon_purple.jpg": ((150, 60, 200), True),
        "06_golden_hour.jpg": ((230, 170, 90), True),
    }
    for name, (color, detail) in scenes.items():
        noisy_scene(color, detail=detail).save(os.path.join(OUT, name), quality=92)

    # Near-duplicate of the sunset (same base, tiny crop shift).
    dup = noisy_scene((220, 90, 40), detail=True)
    dup.crop((8, 8, 900, 1200)).resize((900, 1200)).save(
        os.path.join(OUT, "07_sunset_red_copy.jpg"), quality=92)
    # Blurred version of the ocean scene.
    noisy_scene((40, 110, 220)).filter(ImageFilter.GaussianBlur(6)).save(
        os.path.join(OUT, "08_ocean_blurry.jpg"), quality=92)
    # Dark version of the park scene.
    dark = noisy_scene((50, 180, 80))
    dark = Image.fromarray((np.asarray(dark, dtype=np.float32) * 0.18).astype(np.uint8))
    dark.save(os.path.join(OUT, "09_park_dark.jpg"), quality=92)
    # Flat gray, no detail.
    Image.new("RGB", (900, 1200), (128, 128, 128)).save(
        os.path.join(OUT, "10_flat_gray.jpg"), quality=92)
    print(f"Wrote 10 synthetic photos to {OUT}")


if __name__ == "__main__":
    main()
