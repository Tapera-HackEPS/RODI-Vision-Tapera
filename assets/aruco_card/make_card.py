"""Generate the printable L3 card: card_a4.pdf and card_a4.png (300 dpi, true scale).

Run:  uv run python assets/aruco_card/make_card.py

The 297 x 180 mm card sits at the top-left of an A4 landscape page
(297 x 210 mm) with a thin dashed cut line around it. Print at 100 % /
"actual size" (no fit-to-page), check the 100 mm line with a ruler, then
mount the card on rigid foam board.
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from rodi_core.tread.card import CARD, render_card

DPI = 300
PPM = DPI / 25.4
PAGE_MM = (297, 210)
OUT = Path(__file__).resolve().parent


def build_page() -> np.ndarray:
    pw, ph = round(PAGE_MM[0] * PPM), round(PAGE_MM[1] * PPM)
    page = np.full((ph, pw), 255, dtype=np.uint8)
    card = render_card(PPM)
    page[: card.shape[0], : card.shape[1]] = card

    # Thin dashed cut line around the card (grey so it is not mistaken for ink).
    cw, ch = card.shape[1] - 1, card.shape[0] - 1
    dash, gap, grey = round(3 * PPM), round(2 * PPM), 150
    for (x0, y0), (x1, y1) in (((0, 0), (cw, 0)), ((cw, 0), (cw, ch)), ((cw, ch), (0, ch)), ((0, ch), (0, 0))):
        n = max(abs(x1 - x0), abs(y1 - y0))
        for s in range(0, n, dash + gap):
            e = min(s + dash, n)
            p = (x0 + (x1 - x0) * s // n, y0 + (y1 - y0) * s // n)
            q = (x0 + (x1 - x0) * e // n, y0 + (y1 - y0) * e // n)
            cv2.line(page, p, q, grey, 2)

    notes = [
        "RODI VISION - L3 tread card v1 (ArUco DICT_4X4_50, 30 mm markers)",
        "Print A4 landscape at 100% / actual size. The 100 mm line must measure 100 mm.",
        "Cut along the dashed line, mount on rigid foam board, keep the white area clean and matte.",
    ]
    font = cv2.FONT_HERSHEY_SIMPLEX
    scale = 2.6 * PPM / cv2.getTextSize("A", font, 1.0, 1)[0][1]
    for i, text in enumerate(notes):
        org = (round(10 * PPM), round((CARD.height_mm + 9 + 7 * i) * PPM))
        cv2.putText(page, text, org, font, scale, 0, max(1, round(0.3 * PPM)), cv2.LINE_AA)
    return page


def main() -> None:
    im = Image.fromarray(build_page(), mode="L")
    im.save(OUT / "card_a4.png", dpi=(DPI, DPI))
    im.save(OUT / "card_a4.pdf", resolution=DPI)
    print(f"wrote {OUT / 'card_a4.pdf'} and {OUT / 'card_a4.png'} ({im.width}x{im.height} px @ {DPI} dpi)")


if __name__ == "__main__":
    main()
