# DECISIONS

## 2026-12-10 — Repo over web app (user's call)

User chose "Repo — build it as a project" over a web app. This waives
his standing rule of no new repos until Fourier Tutor ships — his
call, made explicitly, not re-litigated. Local only; no push (no
fresh PAT on hand).

## 2026-12-10 — Pillow + numpy only, no OpenCV

Keeps install to two wheels and zero native deps beyond what Pillow
already needs. Laplacian variance is a 3×3 kernel computed with
numpy array shifts — 5 lines, no cv2 import.

## 2026-12-10 — Fixed weights, no learning

Sharpness 30 / exposure 25 / contrast 15 / colorfulness 15 /
diversity 15. Fixed and documented in `selection.json` so any total
is reproducible by hand. No ML model: the user wants an explainable
pick, and a model would trade explainability for vibes.

## 2026-12-10 — Diversity is a selection-time bonus, not a per-photo score

Diversity only makes sense relative to what is already picked, so it
is awarded greedily in rank order (first pick gets the full 15).
Per-photo sub-scores in `selection.json` are the four technical ones;
`diversity_bonus` is listed separately per pick.

## 2026-12-10 — Dedupe needs BOTH aHash and palette agreement

First end-to-end run: plain aHash (Hamming ≤ 6) collapsed six
different-colored gradient scenes into "duplicates" because aHash is
grayscale and smooth scenes share luminance structure. Added a
palette gate: a pair is a duplicate only if Hamming ≤ 6 AND
average-RGB distance < 60. True near-dups (same photo, slight
crop/blur) share a palette; different photos usually don't. Test
added: same-structure/different-color images must both survive.

## 2026-12-10 — Opener/closer/middle ordering, deterministic

Opener = best, closer = best remaining with a clearly different
palette from the opener, middle = greedy most-dissimilar to the last
placed photo. Ties break by score, then filename. Same batch always
yields the same order — no randomness anywhere in selection.

## 2026-12-10 — Outputs copy, never move

Selected photos are copied into `out/` as `01_…`–`06_…`. The source
batch is never modified. `selection.json` is the explainability
artifact; `contact-sheet.jpg` is the eyeball check.

## 2026-12-10 — Word card: DejaVu Serif, 1080×1350

Matches the user's reference card (white, serif word, definition).
DejaVu Serif ships with the Linux font stack, so no font download.
Font size for the word shrinks to fit long words; definition wraps
to the card margins.
