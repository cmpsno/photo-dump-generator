"""Tests for dumpgen scoring, dedupe, ordering, and word cards.

All images are synthetic (Pillow-generated) so tests need no fixtures.
Run: python -m unittest discover -s tests -v
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from dumpgen.scoring import (
    ahash,
    colorfulness_score,
    contrast_score,
    exposure_score,
    hamming,
    load_for_scoring,
    score_photo,
    sharpness_score,
)
from dumpgen.select import dedupe, order_dump, select
from dumpgen.slides import CARD_H, CARD_W, word_card


def checkerboard(size=256, squares=16):
    img = Image.new("RGB", (size, size), "white")
    d = ImageDraw.Draw(img)
    step = size // squares
    for y in range(squares):
        for x in range(squares):
            if (x + y) % 2 == 0:
                d.rectangle([x * step, y * step, (x + 1) * step, (y + 1) * step],
                            fill="black")
    return img


def solid(color, size=(256, 256)):
    return Image.new("RGB", size, color)


def gradient():
    """Colorful diagonal gradient."""
    arr = np.zeros((256, 256, 3), dtype=np.uint8)
    x = np.linspace(0, 255, 256, dtype=np.uint8)
    arr[..., 0] = x[None, :]
    arr[..., 1] = x[:, None]
    arr[..., 2] = 255 - x[None, :]
    return Image.fromarray(arr, "RGB")


def save(img, path):
    img.save(path)
    return path


class TestScoring(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def test_sharp_beats_blurred(self):
        sharp = save(checkerboard(), os.path.join(self.dir, "sharp.png"))
        blurred = save(checkerboard().filter(ImageFilter.GaussianBlur(4)),
                       os.path.join(self.dir, "blur.png"))
        _, g_sharp = load_for_scoring(sharp)
        _, g_blur = load_for_scoring(blurred)
        s_sharp, _ = sharpness_score(g_sharp)
        s_blur, _ = sharpness_score(g_blur)
        self.assertGreater(s_sharp, s_blur + 20)

    def test_dark_image_penalized_on_exposure(self):
        dark = save(solid((15, 15, 15)), os.path.join(self.dir, "dark.png"))
        normal = save(solid((140, 140, 140)), os.path.join(self.dir, "mid.png"))
        _, g_dark = load_for_scoring(dark)
        _, g_mid = load_for_scoring(normal)
        s_dark, _ = exposure_score(g_dark)
        s_mid, _ = exposure_score(g_mid)
        self.assertGreater(s_mid, s_dark + 30)

    def test_colorful_beats_gray(self):
        color = save(gradient(), os.path.join(self.dir, "color.png"))
        gray = save(solid((140, 140, 140)), os.path.join(self.dir, "gray.png"))
        rgb_c, _ = load_for_scoring(color)
        rgb_g, _ = load_for_scoring(gray)
        s_c, _ = colorfulness_score(rgb_c)
        s_g, _ = colorfulness_score(rgb_g)
        self.assertGreater(s_c, s_g + 40)

    def test_low_contrast_penalized(self):
        flat = save(solid((140, 140, 140)), os.path.join(self.dir, "flat.png"))
        _, g_flat = load_for_scoring(flat)
        s_flat, _ = contrast_score(g_flat)
        self.assertLess(s_flat, 5)

    def test_score_photo_returns_full_shape(self):
        p = save(checkerboard(), os.path.join(self.dir, "cb.png"))
        result = score_photo(p)
        self.assertIn("scores", result)
        self.assertIn("base_score", result)
        self.assertLessEqual(result["base_score"], 85.0)
        for v in result["scores"].values():
            self.assertGreaterEqual(v, 0)
            self.assertLessEqual(v, 100)


class TestDedupe(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def test_identical_images_hash_distance_zero(self):
        a = save(checkerboard(), os.path.join(self.dir, "a.png"))
        b = save(checkerboard(), os.path.join(self.dir, "b.png"))
        self.assertEqual(hamming(ahash(a), ahash(b)), 0)

    def test_different_images_hash_far_apart(self):
        a = save(checkerboard(), os.path.join(self.dir, "a.png"))
        b = save(gradient(), os.path.join(self.dir, "b.png"))
        self.assertGreater(hamming(ahash(a), ahash(b)), 6)

    def test_same_structure_different_colors_not_duplicates(self):
        """aHash is grayscale: two gradients in different colors hash
        alike, so the palette gate must keep both alive."""
        red = save(solid((220, 60, 40)), os.path.join(self.dir, "red.png"))
        blue = save(solid((40, 90, 220)), os.path.join(self.dir, "blue.png"))
        evaluated = []
        for path in (red, blue):
            r = score_photo(path)
            evaluated.append({"file": os.path.basename(path), "path": path,
                              "scores": r["scores"], "base_score": r["base_score"],
                              "palette": r["palette"], "orientation": "square",
                              "ahash": ahash(path)})
        picks, dropped = select(evaluated, 6)
        self.assertEqual(len(picks), 2)
        self.assertEqual(dropped, [])

    def test_near_duplicate_dropped_keeps_better(self):
        sharp = save(checkerboard(), os.path.join(self.dir, "sharp.png"))
        # Same image, lightly blurred: near-duplicate by aHash.
        dup = save(checkerboard().filter(ImageFilter.GaussianBlur(0.6)),
                   os.path.join(self.dir, "dup.png"))
        other = save(gradient(), os.path.join(self.dir, "other.png"))
        evaluated = []
        for path in (sharp, dup, other):
            r = score_photo(path)
            evaluated.append({"file": os.path.basename(path), "path": path,
                              "scores": r["scores"], "base_score": r["base_score"],
                              "palette": r["palette"], "orientation": "square",
                              "ahash": ahash(path)})
        picks, dropped = select(evaluated, 6)
        files = {p["file"] for p in picks}
        self.assertEqual(len(files), 2)  # one of the near-dup pair is gone
        self.assertEqual(len(dropped), 1)
        self.assertIn(dropped[0]["file"], {"sharp.png", "dup.png"})


class TestOrdering(unittest.TestCase):
    def _pick(self, name, total, palette, orient="portrait"):
        return {"file": name, "total_score": total, "palette": palette,
                "orientation": orient, "scores": {}, "diversity_bonus": 0}

    def test_opener_is_best_and_closer_is_distinct(self):
        picks = [
            self._pick("a.jpg", 90, (200, 30, 30)),
            self._pick("b.jpg", 85, (210, 40, 40)),   # close palette to opener
            self._pick("c.jpg", 80, (30, 30, 200)),   # distinct
            self._pick("d.jpg", 75, (30, 200, 30)),
        ]
        ordered = order_dump(picks)
        self.assertEqual(ordered[0]["file"], "a.jpg")       # opener = best
        self.assertEqual(ordered[-1]["file"], "c.jpg")      # closer = distinct
        self.assertEqual(len(ordered), 4)

    def test_no_adjacent_near_identical_palettes(self):
        picks = [
            self._pick("a.jpg", 90, (200, 30, 30)),
            self._pick("b.jpg", 88, (205, 35, 35)),
            self._pick("c.jpg", 86, (30, 30, 200)),
            self._pick("d.jpg", 84, (35, 35, 205)),
            self._pick("e.jpg", 82, (30, 200, 30)),
        ]
        ordered = order_dump(picks)
        from dumpgen.scoring import palette_distance
        for left, right in zip(ordered, ordered[1:]):
            # Adjacent slides should not share a near-identical palette.
            self.assertGreater(palette_distance(left["palette"], right["palette"]), 30)

    def test_ordering_is_deterministic(self):
        picks = [self._pick(f"{c}.jpg", 90 - i, (i * 40 % 256, 30, 30))
                 for i, c in enumerate("abcdef")]
        self.assertEqual([p["file"] for p in order_dump(picks)],
                         [p["file"] for p in order_dump(picks)])


class TestWordCard(unittest.TestCase):
    def test_card_size_and_white(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "card.png")
            word_card("sprezzatura",
                      "(n.) the ability to make one's actions seem effortless "
                      "or to disguise one's true desire, feeling, or meaning",
                      out)
            img = Image.open(out)
            self.assertEqual(img.size, (CARD_W, CARD_H))
            # Corners are white; text exists (some non-white pixels).
            arr = np.asarray(img.convert("L"))
            self.assertEqual(arr[0, 0], 255)
            self.assertLess(arr.min(), 50)


if __name__ == "__main__":
    unittest.main()
