"""Word-definition slide + contact-sheet preview.

Word card matches the reference the user sent: white 1080x1350
portrait card, serif word at the top, definition below.
"""
from __future__ import annotations

import textwrap

from PIL import Image, ImageDraw, ImageFont

CARD_W, CARD_H = 1080, 1350
SERIF = "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"
SERIF_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"


def _fit_font(path: str, text: str, max_width: int, start_size: int) -> ImageFont.FreeTypeFont:
    """Largest font size (down from start_size) that fits max_width."""
    size = start_size
    while size > 24:
        font = ImageFont.truetype(path, size)
        if font.getlength(text) <= max_width:
            return font
        size -= 4
    return ImageFont.truetype(path, 24)


def word_card(word: str, definition: str, out_path: str,
              width: int = CARD_W, height: int = CARD_H) -> str:
    """Render a white portrait card: serif word, definition below."""
    img = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(img)
    margin = int(width * 0.09)
    max_w = width - 2 * margin

    word_font = _fit_font(SERIF_BOLD, word, max_w, 130)
    word_y = int(height * 0.27)
    draw.text((width / 2, word_y), word, font=word_font, fill="black",
              anchor="mm")

    # Definition: wrap to the card width, centered block.
    def_font = ImageFont.truetype(SERIF, 54)
    # Rough wrap: measure by average char width, then refine per line.
    avg_char = def_font.getlength("x")
    chars_per_line = max(12, int(max_w / avg_char))
    lines = []
    for para in definition.split("\n"):
        lines.extend(textwrap.wrap(para, width=chars_per_line) or [""])
    line_h = int(54 * 1.55)
    block_h = line_h * len(lines)
    y = word_y + 130
    # Keep the block vertically centered in the lower 2/3 if it is short.
    if block_h < height * 0.35:
        y = int(height * 0.44)
    for line in lines:
        draw.text((width / 2, y), line, font=def_font, fill="black",
                  anchor="ma")
        y += line_h
    img.save(out_path)
    return out_path


def contact_sheet(ordered_paths: list[str], out_path: str,
                  cols: int = 2, cell_w: int = 540, cell_h: int = 675) -> str:
    """Grid preview of the ordered dump, rank number on each cell."""
    rows = (len(ordered_paths) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * cell_w, rows * cell_h), "white")
    draw = ImageDraw.Draw(sheet)
    badge_font = ImageFont.truetype(SERIF_BOLD, 64)
    for i, path in enumerate(ordered_paths):
        img = Image.open(path).convert("RGB")
        img.thumbnail((cell_w, cell_h), Image.LANCZOS)
        x = (i % cols) * cell_w + (cell_w - img.width) // 2
        y = (i // cols) * cell_h + (cell_h - img.height) // 2
        sheet.paste(img, (x, y))
        # Rank badge, top-left of the cell.
        bx, by = (i % cols) * cell_w + 16, (i // cols) * cell_h + 16
        draw.ellipse([bx, by, bx + 76, by + 76], fill="black")
        draw.text((bx + 38, by + 40), str(i + 1), font=badge_font,
                  fill="white", anchor="mm")
    sheet.save(out_path, quality=90)
    return out_path
