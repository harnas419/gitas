"""Rysuje ikonę aplikacji (1024×1024 PNG): ciemny „squircle" z białym diagramem chwytu Am.

Użycie:  uv run python macos/make_icon.py <plik.png>
"""

import sys

from PIL import Image, ImageDraw, ImageFilter

S = 2048                       # rysujemy w 2× i zmniejszamy – gładkie krawędzie
OUT = 1024


def squircle_mask(size: int, inset: int, radius: int) -> Image.Image:
    m = Image.new("L", (size, size), 0)
    ImageDraw.Draw(m).rounded_rectangle((inset, inset, size - inset, size - inset), radius, fill=255)
    return m


def main(path: str) -> None:
    inset = int(S * 0.098)     # margines jak w ikonach macOS
    radius = int(S * 0.18)
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))

    # cień pod ikoną
    shadow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    sm = squircle_mask(S, inset, radius)
    shadow.putalpha(sm.point(lambda v: int(v * 0.45)))
    shadow = shadow.transform((S, S), Image.AFFINE, (1, 0, 0, 0, 1, -int(S * 0.012)))
    shadow = shadow.filter(ImageFilter.GaussianBlur(S * 0.015))
    img.alpha_composite(shadow)

    # tło: pionowy gradient grafit → czerń
    bg = Image.new("RGBA", (S, S))
    d = ImageDraw.Draw(bg)
    top, bot = (52, 56, 64), (12, 13, 16)
    for y in range(S):
        k = y / S
        d.line([(0, y), (S, y)], fill=tuple(int(a + (b - a) * k) for a, b in zip(top, bot)) + (255,))
    face = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    face.paste(bg, (0, 0), squircle_mask(S, inset, radius))
    img.alpha_composite(face)

    # delikatna jaśniejsza krawędź u góry
    rim = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(rim).rounded_rectangle((inset, inset, S - inset, S - inset), radius,
                                          outline=(255, 255, 255, 40), width=int(S * 0.004))
    img.alpha_composite(rim)

    # diagram chwytu
    d = ImageDraw.Draw(img)
    gx0, gx1 = int(S * 0.30), int(S * 0.70)
    gy0, gy1 = int(S * 0.30), int(S * 0.76)
    white = (246, 245, 244, 255)
    soft = (120, 126, 136, 255)
    n_frets = 4
    fy = (gy1 - gy0) / n_frets
    sx = (gx1 - gx0) / 5
    for j in range(1, n_frets + 1):
        y = int(gy0 + j * fy)
        d.line([(gx0 - S * 0.02, y), (gx1 + S * 0.02, y)], fill=soft, width=int(S * 0.008))
    for i in range(6):
        x = int(gx0 + i * sx)
        d.line([(x, gy0), (x, gy1)], fill=white, width=int(S * (0.014 - i * 0.0014)))
    d.rounded_rectangle((gx0 - S * 0.03, gy0 - S * 0.03, gx1 + S * 0.03, gy0 + S * 0.006),
                        int(S * 0.012), fill=white)
    r = int(min(sx, fy) * 0.36)
    accent = (90, 168, 255, 255)
    # Am: struna H próg 1 (palec 1), D próg 2 (2), G próg 2 (3)
    for string, fret, col in ((4, 1, accent), (2, 2, white), (3, 2, white)):
        cx = int(gx0 + string * sx)
        cy = int(gy0 + (fret - 0.5) * fy)
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=col)
    # „X" nad grubą E, „O" nad pustymi
    o = int(S * 0.022)
    yx = int(gy0 - S * 0.075)
    x0 = int(gx0)
    d.line([(x0 - o, yx - o), (x0 + o, yx + o)], fill=soft, width=int(S * 0.008))
    d.line([(x0 - o, yx + o), (x0 + o, yx - o)], fill=soft, width=int(S * 0.008))
    for string in (1, 5):
        cx = int(gx0 + string * sx)
        d.ellipse((cx - o, yx - o, cx + o, yx + o), outline=white, width=int(S * 0.008))

    img.resize((OUT, OUT), Image.LANCZOS).save(path)


if __name__ == "__main__":
    main(sys.argv[1])
