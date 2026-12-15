# photo-dump-generator


**Status: v1 shipped.** CLI + word-card generator, 13 tests passing. Next: run on real photo batches and tune scoring weights from picks/rejects.
Drop in a batch of photos. Get back the best 5–6, ordered for an
Instagram carousel — with the score and reason for every pick.

## What it does

1. **Evaluates** every photo on technical quality: sharpness,
   exposure, contrast, colorfulness (0–100 each, fixed weights).
2. **Kills near-duplicates** (perceptual aHash + palette check) so the
   dump never has the same shot twice.
3. **Orders** the picks: strongest photo opens, second-strongest /
   most distinct closes, middle slides alternate so no two adjacent
   photos look alike.
4. **Explains itself**: `selection.json` carries every photo's scores
   and reasons.
5. **Word slides**: renders definition cards like the "sprezzatura"
   reference — white 1080×1350, serif word, definition below.

## Setup

Python 3.11+, Pillow + numpy only. No OpenCV, no network, no API keys.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

## Usage

```bash
# Pick 6 from a folder of photos, write results to out/
python -m dumpgen my-photos/ --count 6 --out out/

# Pick 5 instead
python -m dumpgen my-photos/ --count 5

# Word-definition slide (1080x1350 PNG)
python -m dumpgen word --word sprezzatura \
  --definition "(n.) the ability to make one's actions seem effortless or to disguise one's true desire, feeling, or meaning (n.) studied carelessness" \
  --out out/
```

## Outputs (`--out`, default `out/`)

| File | What it is |
|---|---|
| `selection.json` | Ranked picks with sub-scores, reasons, dropped duplicates, and the full score table for every photo evaluated. |
| `01_<name>` … `06_<name>` | The selected photos, copied in dump order. Your source folder is never touched. |
| `contact-sheet.jpg` | 2-column preview grid of the ordered dump — eyeball the sequence before posting. |
| `word-<word>.png` | Word-definition slide, 1080×1350. |

## Scoring (weights, out of 100)

| Component | Weight | Method |
|---|---|---|
| Sharpness | 30 | Laplacian variance (numpy, no cv2), log-scaled |
| Exposure | 25 | Clipping + mean-brightness penalties |
| Contrast | 15 | Grayscale std |
| Colorfulness | 15 | Hasler–Süsstrunk metric |
| Diversity | 15 | Mean palette distance from picks already made |

See `ARCHITECTURE.md` for the full spec and the ordering rule.

## Known limitations (read this before trusting it)

- It scores **technical quality + diversity only**. It does not
  understand faces, emotion, story, or taste. A technically perfect
  photo of nothing still scores well.
- Sharpness favors texture/detail; a clean minimal shot (plain sky,
  blank wall) scores low on sharpness even if it is a great dump
  slide. Use `--count` and your own eye as the final filter.
- Exposure scoring assumes normal daylight photos; night shots and
  intentional low-key photos will score lower on exposure.
- aHash dedupe can miss duplicates that are heavily cropped or
  re-framed. Check `selection.json` — the full score table is there
  so you can catch what it missed.
- The word card uses DejaVu Serif (bundled on Linux). On macOS/
  Windows, point `slides.py` at a local serif font if DejaVu is
  missing.

Final taste is always your call — this tool narrows the batch, it
does not post for you.
