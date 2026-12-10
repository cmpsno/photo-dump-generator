"""Image scoring: sharpness, exposure, contrast, colorfulness, aHash.

Pillow + numpy only. No OpenCV.
"""
from __future__ import annotations

import numpy as np
from PIL import Image

MAX_SIDE = 512  # downscale for scoring; keeps a big batch fast

WEIGHTS = {
    "sharpness": 0.30,
    "exposure": 0.25,
    "contrast": 0.15,
    "colorfulness": 0.15,
    # diversity (0.15) is added at selection time, relative to picks
    # already made — see select.py.
}
DIVERSITY_WEIGHT = 0.15


def load_for_scoring(path: str) -> tuple[np.ndarray, np.ndarray]:
    """Return (rgb float array, grayscale float array), max side 512px."""
    img = Image.open(path).convert("RGB")
    if max(img.size) > MAX_SIDE:
        img.thumbnail((MAX_SIDE, MAX_SIDE), Image.LANCZOS)
    rgb = np.asarray(img, dtype=np.float32)
    gray = (
        0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
    )
    return rgb, gray


def sharpness_score(gray: np.ndarray) -> tuple[float, float]:
    """Laplacian variance (3x3 kernel, numpy shifts, no cv2).

    Returns (score 0-100, raw laplacian variance).
    Log-scaled: var ~1000 -> 100, ~100 -> 67, ~10 -> 35.
    """
    center = gray[1:-1, 1:-1]
    up = gray[:-2, 1:-1]
    down = gray[2:, 1:-1]
    left = gray[1:-1, :-2]
    right = gray[1:-1, 2:]
    lap = 4.0 * center - up - down - left - right
    var = float(np.var(lap))
    score = 100.0 * np.log10(1.0 + var) / 3.0
    return float(np.clip(score, 0, 100)), var


def exposure_score(gray: np.ndarray) -> tuple[float, dict]:
    """Penalize clipping and a mean brightness far from the 70-180 band.

    Returns (score 0-100, detail dict).
    """
    flat = gray.ravel()
    mean = float(np.mean(flat))
    clip_low = float(np.mean(flat <= 5))
    clip_high = float(np.mean(flat >= 250))
    score = 100.0
    score -= min(60.0, (clip_low + clip_high) * 300.0)
    if mean < 70:
        score -= min(40.0, (70 - mean) * 0.8)
    elif mean > 180:
        score -= min(40.0, (mean - 180) * 0.8)
    detail = {
        "mean_brightness": round(mean, 1),
        "clip_low_frac": round(clip_low, 4),
        "clip_high_frac": round(clip_high, 4),
    }
    return float(np.clip(score, 0, 100)), detail


def contrast_score(gray: np.ndarray) -> tuple[float, float]:
    """Grayscale std. std=64 -> 100."""
    std = float(np.std(gray))
    return float(np.clip(std / 64.0 * 100.0, 0, 100)), std


def colorfulness_score(rgb: np.ndarray) -> tuple[float, float]:
    """Hasler-Susstrunk colorfulness. C=80 -> 100."""
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    rg = r - g
    yb = 0.5 * (r + g) - b
    std_rg, std_yb = float(np.std(rg)), float(np.std(yb))
    mean_rg, mean_yb = float(np.mean(rg)), float(np.mean(yb))
    std_root = np.sqrt(std_rg ** 2 + std_yb ** 2)
    mean_root = np.sqrt(mean_rg ** 2 + mean_yb ** 2)
    metric = float(std_root + 0.3 * mean_root)
    return float(np.clip(metric / 80.0 * 100.0, 0, 100)), metric


def average_rgb(rgb: np.ndarray) -> tuple[float, float, float]:
    return tuple(float(np.mean(rgb[..., i])) for i in range(3))


def palette_distance(a: tuple[float, float, float],
                     b: tuple[float, float, float]) -> float:
    """Euclidean distance between average RGB palettes (0-441.7)."""
    return float(np.sqrt(sum((x - y) ** 2 for x, y in zip(a, b))))


def ahash(path: str) -> int:
    """64-bit perceptual hash: 8x8 grayscale, threshold at the mean."""
    img = Image.open(path).convert("L").resize((8, 8), Image.LANCZOS)
    px = np.asarray(img, dtype=np.float32)
    mean = float(np.mean(px))
    bits = (px > mean).flatten()
    value = 0
    for bit in bits:
        value = (value << 1) | int(bit)
    return value


def hamming(a: int, b: int) -> int:
    return bin(a ^ b).count("1")


def score_photo(path: str) -> dict:
    """Score one photo. Returns sub-scores + raw measurements."""
    rgb, gray = load_for_scoring(path)
    sharp, lap_var = sharpness_score(gray)
    expo, expo_detail = exposure_score(gray)
    contra, gray_std = contrast_score(gray)
    color, color_metric = colorfulness_score(rgb)
    base = (
        WEIGHTS["sharpness"] * sharp
        + WEIGHTS["exposure"] * expo
        + WEIGHTS["contrast"] * contra
        + WEIGHTS["colorfulness"] * color
    )
    return {
        "scores": {
            "sharpness": round(sharp, 1),
            "exposure": round(expo, 1),
            "contrast": round(contra, 1),
            "colorfulness": round(color, 1),
        },
        "base_score": round(base, 1),  # out of 85; diversity adds up to 15
        "measurements": {
            "laplacian_variance": round(lap_var, 1),
            "gray_std": round(gray_std, 1),
            "colorfulness_metric": round(color_metric, 1),
            **expo_detail,
        },
        "palette": average_rgb(rgb),
    }
