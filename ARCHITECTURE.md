# photo-dump-generator — Architecture

Pick the best 5–6 photos from a batch, order them for an Instagram
carousel (a "dump"), and explain every pick. Plus a word-definition
slide generator for the definition cards that go in dumps.

## Inputs

- A directory of photos (`.jpg`, `.jpeg`, `.png`, `.webp`). Any size;
  images are downscaled internally for scoring (max side 512px) so a
  40-photo batch scores in seconds.
- `--count N` (default 6): how many photos to pick.
- Optional `--word` / `--definition` for the slide generator.

## Scoring (per photo, 0–100)

Each photo gets four technical sub-scores, then a diversity bonus
added at selection time. Weights are fixed and documented in
`selection.json` so every total is reproducible.

| Component    | Weight | How it is measured |
|--------------|--------|--------------------|
| Sharpness    | 30     | Variance of the Laplacian (3×3 kernel) on grayscale, computed with numpy only — no OpenCV. Log-scaled: `var=1000 → 100`. |
| Exposure     | 25     | Grayscale histogram: penalize clipped pixels (<5 or >250) and a mean brightness far from the 70–180 band. |
| Contrast     | 15     | Standard deviation of grayscale. `std=64 → 100`. |
| Colorfulness | 15     | Hasler–Süsstrunk metric on RGB (`rg = R−G`, `yb = 0.5(R+G)−B`). `C=80 → 100`. |
| Diversity    | 15     | Mean palette distance (average-RGB Euclidean distance) from the photos already selected, scaled to 15. First pick gets 15 by definition (nothing to clash with). |

`total = 0.30·sharpness + 0.25·exposure + 0.15·contrast + 0.15·colorfulness + diversity_bonus`

## Duplicate suppression

Perceptual aHash (Pillow): downscale to 8×8 grayscale, threshold at
the mean, 64-bit hash. Two photos with Hamming distance ≤ 6 **and**
average-RGB palette distance < 60 are near-identical; only the
better-scoring one survives. The palette gate is load-bearing: aHash
is grayscale, so two different photos with the same smooth luminance
structure would otherwise hash alike. The loser is listed in
`selection.json` under `dropped_duplicates` with the reason.

## Selection

1. Score every photo.
2. Drop near-duplicates (keep the higher total).
3. Rank by total, take the top N.

## Ordering (deterministic, documented)

Instagram dumps live or die on the first slide, and the last slide
is what people remember. The rule:

1. **Opener** = highest total score.
2. **Closer** = highest-scoring remaining photo whose palette is
   clearly different from the opener (distance > 90); if none
   qualifies, the highest-scoring remaining photo.
3. **Middle slots** = greedy fill: at each step, among the remaining
   picks, take the one most dissimilar (palette + orientation) to the
   last placed photo. Ties break by total score, then filename.

Result: no two adjacent slides look alike, the strongest photo opens,
the second-strongest (or most distinct) closes. Ties always break by
filename, so the same batch always yields the same order.

## Outputs (`--out`, default `out/`)

- `selection.json` — ranked picks with per-photo sub-scores, reasons,
  dropped duplicates, weights, and the ordering rule. This is the
  explainability artifact: every pick can be defended from this file.
- `01_<name>` … `0N_<name>` — the selected photos, copied in dump
  order. (Copies, never moves — the source batch is untouched.)
- `contact-sheet.jpg` — a 2-column preview grid of the ordered dump,
  so the sequence can be eyeballed before posting.
- Word slides (separate command) land as `word-<word>.png`.

## Word-definition slides

`dumpgen word --word sprezzatura --definition "..."` renders a white
1080×1350 card (Instagram portrait): serif word at the top in
DejaVu Serif Bold, definition below in DejaVu Serif, text wrapped to
the card margins. Matches the reference card the user sent
(white card, serif word, definition, "studied carelessness").

## What it deliberately does NOT do

No faces, no emotion, no taste. It scores technical quality and
diversity only. A technically perfect photo of nothing still scores
well — the final call on what belongs in the dump is the user's.
See `EVALUATION.md` and the limitations section of `README.md`.

## Module map

- `dumpgen/scoring.py` — sharpness, exposure, contrast,
  colorfulness, palette, aHash.
- `dumpgen/select.py` — dedupe, selection, ordering, reasons.
- `dumpgen/slides.py` — word-definition card, contact sheet.
- `dumpgen/cli.py` — argument parsing, `selection.json`, copying.
- `dumpgen/__main__.py` — `python -m dumpgen` entry point.
