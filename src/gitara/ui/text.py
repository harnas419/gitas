"""Napisy z polskimi znakami na obrazie OpenCV.

cv2.putText nie obsługuje „ą, ę, ł…", więc renderujemy tekst przez Pillow
czcionką systemową macOS i zapamiętujemy gotowe napisy (cache) – dzięki temu
rysowanie co klatkę jest szybkie.

Dwie rodziny:
  "arial" – stara wersja (kamera), napisy z obrysem na obrazie z kamery,
  "sf"    – SF Pro (czcionka systemowa Apple) z płynną grubością – nowy, czysty wygląd.
"""

from __future__ import annotations

from collections import OrderedDict
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

SF_PATH = "/System/Library/Fonts/SFNS.ttf"
FONT_CANDIDATES = [
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
    SF_PATH,
]
BOLD_CANDIDATES = [
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    *FONT_CANDIDATES,
]

# Nazwane grubości (jak w CSS / SF Pro)
WEIGHTS = {"regular": 400, "medium": 510, "semibold": 590, "bold": 700, "heavy": 860}


def _find(cands: list[str]) -> str | None:
    for c in cands:
        if Path(c).exists():
            return c
    return None


class TextRenderer:
    def __init__(self, cache_size: int = 1200, family: str = "arial", default_outline: int = 2):
        self.family = family if (family != "sf" or Path(SF_PATH).exists()) else "arial"
        self.default_outline = default_outline
        self._regular = _find(FONT_CANDIDATES)
        self._bold = _find(BOLD_CANDIDATES)
        self._fonts: dict[tuple[int, int], ImageFont.FreeTypeFont] = {}
        self._cache: OrderedDict[tuple, np.ndarray] = OrderedDict()
        self._cache_size = cache_size

    def _font(self, size: int, weight: int):
        key = (size, weight)
        if key not in self._fonts:
            if self.family == "sf":
                f = ImageFont.truetype(SF_PATH, size)
                # osie: szerokość, rozmiar optyczny, GRAD, grubość
                f.set_variation_by_axes([100, max(17, min(96, size)), 400, weight])
            else:
                path = self._bold if weight >= 600 else self._regular
                f = ImageFont.truetype(path, size) if path else ImageFont.load_default(size)
            self._fonts[key] = f
        return self._fonts[key]

    def _render(self, text: str, size: int, color: tuple[int, int, int], weight: int,
                outline: int, tight: bool) -> np.ndarray:
        key = (text, size, color, weight, outline, tight)
        hit = self._cache.get(key)
        if hit is not None:
            self._cache.move_to_end(key)
            return hit
        font = self._font(size, weight)
        l, t, r, b = font.getbbox(text, stroke_width=outline)
        if not tight:
            # stała wysokość linii (od górnej linii pisma) – teksty obok siebie trzymają poziom
            ascent, descent = font.getmetrics()
            t, b = 0, ascent + descent
        w, h = max(1, r - l), max(1, b - t)
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        rgb = (color[2], color[1], color[0])  # BGR → RGB
        draw.text((-l, -t), text, font=font, fill=rgb + (255,),
                  stroke_width=outline, stroke_fill=(0, 0, 0, 220))
        arr = np.asarray(img)[:, :, [2, 1, 0, 3]].copy()  # → BGRA
        self._cache[key] = arr
        if len(self._cache) > self._cache_size:
            self._cache.popitem(last=False)
        return arr

    def _weight(self, bold: bool, weight: str | int | None) -> int:
        if weight is None:
            return 700 if bold else 400
        return WEIGHTS[weight] if isinstance(weight, str) else int(weight)

    @staticmethod
    def _scale() -> float:
        from . import draw
        return draw.SCALE

    def size(self, text: str, size: int = 20, bold: bool = False, outline: int | None = None,
             weight: str | int | None = None) -> tuple[int, int]:
        """Rozmiar napisu w punktach (niezależnie od skali ekranu)."""
        outline = self.default_outline if outline is None else outline
        sc = self._scale()
        p = self._render(text, max(1, int(round(size * sc))), (255, 255, 255),
                         self._weight(bold, weight), int(round(outline * sc)),
                         self.family != "sf")
        return int(round(p.shape[1] / sc)), int(round(p.shape[0] / sc))

    def fit(self, text: str, max_w: int, size: int, weight: str | int | None = None) -> str:
        """Skraca tekst z „…", żeby zmieścił się w max_w pikseli."""
        if self.size(text, size, weight=weight)[0] <= max_w:
            return text
        while len(text) > 1 and self.size(text + "…", size, weight=weight)[0] > max_w:
            text = text[:-1]
        return text.rstrip() + "…"

    def put(self, img: np.ndarray, text: str, org: tuple[int, int], size: int = 20,
            color: tuple[int, int, int] = (255, 255, 255), bold: bool = False,
            outline: int | None = None, anchor: str = "lt",
            weight: str | int | None = None) -> tuple[int, int]:
        """Rysuje tekst. anchor: 'lt' lewy-górny, 'mm' środek, 'rt' prawy-górny, 'lb' lewy-dolny…"""
        if not text:
            return 0, 0
        outline = self.default_outline if outline is None else outline
        tight = self.family != "sf" or anchor == "mm"
        sc = self._scale()
        patch = self._render(text, max(1, int(round(size * sc))), color, self._weight(bold, weight),
                             int(round(outline * sc)), tight)
        ph, pw = patch.shape[:2]
        x, y = int(round(org[0] * sc)), int(round(org[1] * sc))
        if anchor[0] == "m":
            x -= pw // 2
        elif anchor[0] == "r":
            x -= pw
        if anchor[1] == "m":
            y -= ph // 2
        elif anchor[1] == "b":
            y -= ph
        H, W = img.shape[:2]
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(W, x + pw), min(H, y + ph)
        if x0 >= x1 or y0 >= y1:
            return int(round(pw / sc)), int(round(ph / sc))
        sub = patch[y0 - y:y1 - y, x0 - x:x1 - x]
        alpha = sub[:, :, 3:4].astype(np.float32) / 255.0
        roi = img[y0:y1, x0:x1]
        roi[:] = (sub[:, :, :3] * alpha + roi * (1.0 - alpha)).astype(np.uint8)
        return int(round(pw / sc)), int(round(ph / sc))
