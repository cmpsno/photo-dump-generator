"""CLI: evaluate a batch, pick 5-6, order the dump.

Usage:
    python -m dumpgen photos/ [--count 6] [--out out/]
    python -m dumpgen word --word sprezzatura --definition "..." [--out out/]
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys

from PIL import Image

from .scoring import WEIGHTS, ahash, score_photo
from .select import order_dump, orientation_of, reasons_for, select
from .slides import contact_sheet, word_card

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
DEFAULT_COUNT = 6


def find_photos(directory: str) -> list[str]:
    files = []
    for name in sorted(os.listdir(directory)):
        if os.path.splitext(name)[1].lower() in IMAGE_EXTS:
            files.append(os.path.join(directory, name))
    return files


def cmd_dump(args: argparse.Namespace) -> int:
    photos = find_photos(args.photos_dir)
    if not photos:
        print(f"No photos found in {args.photos_dir}", file=sys.stderr)
        return 1
    if len(photos) < args.count:
        print(f"Note: only {len(photos)} photos found, picking all of them.")

    evaluated = []
    for path in photos:
        try:
            result = score_photo(path)
        except Exception as exc:  # unreadable file: skip, say so
            print(f"Skipping {os.path.basename(path)}: {exc}", file=sys.stderr)
            continue
        with Image.open(path) as img:
            w, h = img.size
        evaluated.append({
            "file": os.path.basename(path),
            "path": path,
            "scores": result["scores"],
            "base_score": result["base_score"],
            "measurements": result["measurements"],
            "palette": result["palette"],
            "orientation": orientation_of(w, h),
            "ahash": ahash(path),
        })

    picks, dropped = select(evaluated, args.count)
    ordered = order_dump(picks)

    os.makedirs(args.out, exist_ok=True)
    ordered_paths = []
    picks_json = []
    for rank, pick in enumerate(ordered):
        dest_name = f"{rank + 1:02d}_{pick['file']}"
        dest = os.path.join(args.out, dest_name)
        shutil.copy2(pick["path"], dest)
        ordered_paths.append(dest)
        picks_json.append({
            "rank": rank + 1,
            "file": pick["file"],
            "total_score": pick["total_score"],
            "scores": pick["scores"],
            "diversity_bonus": pick["diversity_bonus"],
            "reasons": reasons_for(pick, rank, len(ordered)),
        })

    sheet = os.path.join(args.out, "contact-sheet.jpg")
    contact_sheet(ordered_paths, sheet)

    report = {
        "source_dir": os.path.abspath(args.photos_dir),
        "count_requested": args.count,
        "count_picked": len(ordered),
        "evaluated_count": len(evaluated),
        "weights": {**WEIGHTS, "diversity": 0.15},
        "order_rule": (
            "opener = highest total score; closer = highest-scoring "
            "remaining pick with a clearly different palette from the "
            "opener; middle slots = most dissimilar to the previous "
            "photo (palette + orientation), ties by score then filename."
        ),
        "picks": picks_json,
        "dropped_duplicates": [
            {"file": d["file"], "duplicate_of": d["duplicate_of"],
             "base_score": d["base_score"]}
            for d in dropped
        ],
        "all_scores": [
            {"file": e["file"], "base_score": e["base_score"],
             "scores": e["scores"]}
            for e in sorted(evaluated, key=lambda x: -x["base_score"])
        ],
    }
    with open(os.path.join(args.out, "selection.json"), "w") as f:
        json.dump(report, f, indent=2)

    print(f"Evaluated {len(evaluated)} photos, picked {len(ordered)}.")
    for p in picks_json:
        print(f"  {p['rank']:>2}. {p['file']} — {p['total_score']}/100 "
              f"({'; '.join(p['reasons'])})")
    if dropped:
        for d in dropped:
            print(f"  dropped {d['file']} (near-duplicate of "
                  f"{d['duplicate_of']})")
    print(f"Wrote {args.out}/selection.json, ordered copies, contact-sheet.jpg")
    return 0


def cmd_word(args: argparse.Namespace) -> int:
    os.makedirs(args.out, exist_ok=True)
    safe = "".join(c if c.isalnum() or c in "-_" else "-" for c in args.word.lower())
    out_path = os.path.join(args.out, f"word-{safe or 'card'}.png")
    word_card(args.word, args.definition, out_path)
    print(f"Wrote {out_path} (1080x1350)")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="dumpgen",
        description="Evaluate a photo batch, pick the best 5-6, order the dump.")
    sub = parser.add_subparsers(dest="command")

    p_dump = sub.add_parser("dump", help="pick and order a photo batch")
    p_dump.add_argument("photos_dir")
    p_dump.add_argument("--count", type=int, default=DEFAULT_COUNT)
    p_dump.add_argument("--out", default="out")
    p_dump.set_defaults(func=cmd_dump)

    p_word = sub.add_parser("word", help="render a word-definition slide")
    p_word.add_argument("--word", required=True)
    p_word.add_argument("--definition", required=True)
    p_word.add_argument("--out", default="out")
    p_word.set_defaults(func=cmd_word)

    # `python -m dumpgen photos/` with no subcommand = dump.
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] not in ("dump", "word"):
        argv = ["dump"] + argv
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
