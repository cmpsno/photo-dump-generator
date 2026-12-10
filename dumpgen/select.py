"""Selection and ordering: dedupe, rank, order the dump.

Ordering rule (also documented in ARCHITECTURE.md):
  1. Opener = highest total score.
  2. Closer = highest-scoring remaining pick whose palette is clearly
     different from the opener (distance > 90); otherwise the
     highest-scoring remaining pick.
  3. Middle slots = greedy fill: the remaining pick most dissimilar
     (palette + orientation) to the last placed photo wins.
     Ties break by total score, then filename — deterministic.
"""
from __future__ import annotations

from .scoring import DIVERSITY_WEIGHT, ahash, hamming, palette_distance

DUP_HAMMING_MAX = 6  # aHash distance at or below this = near-identical
CLOSER_MIN_PALETTE_DISTANCE = 90.0


def diversity_bonus(candidate_palette, selected_palettes) -> float:
    """0-15. Mean palette distance from already-selected photos.

    First pick gets the full 15 (nothing to clash with).
    """
    if not selected_palettes:
        return 15.0
    dists = [palette_distance(candidate_palette, p) for p in selected_palettes]
    mean_dist = sum(dists) / len(dists)
    return round(15.0 * min(mean_dist / 220.0, 1.0), 1)


def similarity(a: dict, b: dict) -> float:
    """0-1, higher = more alike. Palette (0.7) + orientation (0.3)."""
    pal_sim = 1.0 - palette_distance(a["palette"], b["palette"]) / 441.7
    orient_same = 1.0 if a["orientation"] == b["orientation"] else 0.0
    return 0.7 * max(pal_sim, 0.0) + 0.3 * orient_same


def orientation_of(width: int, height: int) -> str:
    if width > height:
        return "landscape"
    if height > width:
        return "portrait"
    return "square"


def dedupe(evaluated: list[dict]) -> tuple[list[dict], list[dict]]:
    """Drop near-identical photos, keep the better-scoring one.

    A pair counts as near-identical only when BOTH hold:
      * aHash Hamming distance <= 6 (same structure), AND
      * average-RGB palette distance < 60 (same colors).
    The palette gate matters: aHash is grayscale, so two different
    photos with the same smooth luminance structure (e.g. two sky
    gradients in different colors) hash alike but are not duplicates.

    `evaluated` must already be sorted by base score desc (ties by
    filename). Returns (survivors, dropped).
    """
    survivors, dropped = [], []
    for cand in evaluated:
        loser = None
        for kept in survivors:
            if (hamming(cand["ahash"], kept["ahash"]) <= DUP_HAMMING_MAX
                    and palette_distance(cand["palette"], kept["palette"]) < 60.0):
                loser = kept
                break
        if loser is None:
            survivors.append(cand)
        else:
            dropped.append({**cand, "duplicate_of": loser["file"]})
    return survivors, dropped


def select(evaluated: list[dict], count: int) -> tuple[list[dict], list[dict]]:
    """Rank by total (base + diversity), take top `count`.

    Diversity is awarded greedily in rank order: the best photo gets
    15, each next photo is scored against the ones already picked.
    Returns (picks, dropped_duplicates).
    """
    ranked = sorted(evaluated, key=lambda e: (-e["base_score"], e["file"]))
    survivors, dropped = dedupe(ranked)
    picks: list[dict] = []
    for cand in survivors:
        if len(picks) >= count:
            break
        bonus = diversity_bonus(
            cand["palette"], [p["palette"] for p in picks]
        )
        picks.append({**cand, "diversity_bonus": bonus,
                      "total_score": round(cand["base_score"] + bonus, 1)})
    picks.sort(key=lambda p: (-p["total_score"], p["file"]))
    return picks, dropped


def order_dump(picks: list[dict]) -> list[dict]:
    """Order picks for the carousel. See module docstring."""
    if len(picks) <= 2:
        return list(picks)
    remaining = list(picks)
    opener = remaining.pop(0)  # highest total
    # Closer: best remaining with a clearly different palette from opener.
    closer_idx = None
    for i, cand in enumerate(remaining):
        if palette_distance(cand["palette"], opener["palette"]) > CLOSER_MIN_PALETTE_DISTANCE:
            closer_idx = i
            break
    if closer_idx is None:
        closer_idx = 0  # fall back to highest-scoring remaining
    closer = remaining.pop(closer_idx)
    ordered = [opener]
    middle = remaining
    while middle:
        # Most dissimilar to the last placed photo; ties by score, then name.
        best = min(
            middle,
            key=lambda c: (similarity(c, ordered[-1]), -c["total_score"], c["file"]),
        )
        middle.remove(best)
        ordered.append(best)
    ordered.append(closer)
    return ordered


def reasons_for(pick: dict, rank: int, total_picks: int) -> list[str]:
    """Human-readable reasons for a pick, from its scores."""
    s = pick["scores"]
    reasons = []
    if s["sharpness"] >= 70:
        reasons.append(f"sharp (lap var {pick['measurements']['laplacian_variance']:.0f})")
    elif s["sharpness"] < 40:
        reasons.append("a bit soft — still picked on other strengths")
    if s["exposure"] >= 80:
        reasons.append("well exposed")
    elif s["exposure"] < 60:
        reasons.append("exposure is off (clipped or too dark/bright)")
    if s["contrast"] >= 70:
        reasons.append("strong contrast")
    elif s["contrast"] < 30:
        reasons.append("flat / low contrast")
    if s["colorfulness"] >= 60:
        reasons.append("rich color")
    elif s["colorfulness"] < 20:
        reasons.append("muted color")
    if pick.get("diversity_bonus", 0) >= 12:
        reasons.append("distinct palette vs the other picks")
    elif pick.get("diversity_bonus", 0) < 6:
        reasons.append("palette is close to another pick")
    if rank == 0:
        reasons.append("opener — highest total score")
    elif rank == total_picks - 1:
        reasons.append("closer — strong score, distinct from the opener")
    return reasons
