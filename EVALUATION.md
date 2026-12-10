# EVALUATION — how to judge whether the selection is good

There is no ground-truth "correct" dump. Judge the tool on whether
it reliably does the boring work and leaves the taste calls to you.

## Checks you can run yourself

### 1. Unit tests (fast, deterministic)

```bash
python -m unittest discover -s tests -v
```

Covers: sharp beats blurred, dark loses on exposure, colorful beats
gray, flat loses on contrast, identical images hash to distance 0,
same-structure/different-color images are NOT treated as duplicates,
opener is the best photo, closer is distinct from the opener, no
adjacent near-identical palettes, ordering is deterministic, word
card is 1080×1350 and white.

### 2. Synthetic batch (end to end)

```bash
python scripts/make_sample_batch.py
python -m dumpgen sample_batch --count 6 --out sample_out
```

The batch has 10 photos with known qualities. A correct run:

- Picks exactly 6.
- Drops `07_sunset_red_copy.jpg` (near-duplicate of the sunset).
- Drops `08_ocean_blurry.jpg` (blurred copy of the ocean scene).
- Does **not** pick `09_park_dark.jpg` (base 30.1) or
  `10_flat_gray.jpg` (base 25.0).
- Opener is `04_city_warm.jpg` (84.8, highest total).
- Closer is `02_ocean_blue.jpg` (81.0, strong and distinct from the
  opener).

Actual run, 2026-12-10: all of the above held. Full numbers are in
`sample_out/selection.json`.

### 3. A real batch (the honest test)

Run it on a real camera-roll batch (20–40 photos) and check:

- **No near-dupes in the picks.** Open `selection.json` →
  `dropped_duplicates`. If two near-identical shots both made the
  picks, the aHash threshold (6) or palette gate (60) needs tuning.
- **The opener earns the first slide.** If the top pick is a photo
  you would never open with, the weights are wrong for your taste —
  bump sharpness down or diversity up in `scoring.py`/`select.py`.
- **The middle doesn't feel samey.** Look at `contact-sheet.jpg`.
  If two adjacent slides feel like the same vibe, the ordering
  similarity (palette 0.7 / orientation 0.3) needs a stronger
  diversity term.
- **Nothing embarrassing survives.** A blurry or dark photo in the
  picks means its other sub-scores carried it — check its row in
  `all_scores` and decide whether the weights or the photo is wrong.

## What "good" looks like

- The tool's top 6 and your top 6 overlap on 4–5 photos, and the
  disagreements are taste (a photo you love for the memory, not the
  pixels) rather than technical misses.
- Zero near-duplicates in the picks.
- The contact sheet reads as a sequence: varied, no two neighbors
  alike, strong first and last slide.

## What it will never do well

Faces, emotion, story, humor, a photo that matters because of who is
in it or what happened that day. Those are the user's job — the tool
just clears the technical underbrush first.
