"""Diagram chwytu jak w śpiewniku, w stylu „okładki albumu" (ciemny motyw).

Struny pionowo (gruba E po lewej), progi poziomo, główka gitary u góry.
Białe kropki z numerem palca, X = nie grać, O = pusta struna, pasek = barré.
"""

from __future__ import annotations

from . import draw as cv2
import numpy as np

from ..chords_db import OPEN_STRINGS, STRING_LABELS, ChordShape
from ..theory import NOTE_NAMES, pl
from . import theme as T
from .text import TextRenderer

ART_BG = (48, 43, 40)          # „okładka" trochę jaśniejsza od karty (ciemny motyw)
FRET = (86, 80, 76)
STRING = (214, 209, 205)
NUT = (244, 242, 240)
DOT = (248, 247, 246)
SOFT = (150, 142, 137)
ALERT = (100, 100, 245)

# Kolory palców zostały w starym module kamery; tu styl jest jednobarwny.
FINGER_COLORS = {1: DOT, 2: DOT, 3: DOT, 4: DOT}


def draw_chord_diagram(img: np.ndarray, shape: ChordShape, x: int, y: int, w: int, h: int,
                       text: TextRenderer, highlight_strings: set[int] | None = None,
                       with_card: bool = True, active_string: int | None = None) -> None:
    """Rysuje kartę z diagramem w prostokącie (x, y, w, h).
    highlight_strings – indeksy strun zaznaczonych na czerwono (np. stłumione wg dźwięku)."""
    highlight_strings = set(highlight_strings or set())
    if with_card:
        T.shadow(img, x, y, x + w, y + h, 24, blur=30, strength=0.45, dy=14)
        T.rrect(img, x, y, x + w, y + h, 24, ART_BG)

    # wszystko skaluje się z wielkością karty (mały diagram „Następny" = mniejsze X/O i napisy)
    k = max(0.55, min(1.0, w / 290, h / 320))
    top_pad, bottom_pad, left_pad, right_pad = 62 * k, 70 * k, 52 * k, 34 * k
    gx0, gx1 = x + left_pad, x + w - right_pad
    gy0, gy1 = y + top_pad, y + h - bottom_pad
    played = [f for f in shape.frets if f]
    hi = max(played) if played else 1
    # chwyt wysoko na gryfie (np. barré na 5. progu): pokazujemy wycinek gryfu od
    # najniższego progu chwytu, a nie od siodełka – jak w śpiewnikach
    base = min(played) if played and hi > 5 else 1
    n_frets = max(4, hi - base + 1)
    sx = (gx1 - gx0) / 5
    fy = (gy1 - gy0) / n_frets
    xs = [int(gx0 + i * sx) for i in range(6)]
    ys = [int(gy0 + j * fy) for j in range(n_frets + 1)]
    mark = min(7.0, sx * 0.2)                      # promień O / połowa X nad siodełkiem
    lbl, note_sz, fret_sz = max(10, round(16 * k)), max(9, round(13 * k)), max(9, round(13 * k))

    # progi + numery progów
    for j, yy in enumerate(ys[1:], start=1):
        cv2.line(img, (gx0 - 6 * k, yy), (gx1 + 6 * k, yy), FRET, 2, cv2.LINE_AA)
        fr_no = base + j - 1
        text.put(img, str(fr_no), (gx0 - 26 * k, int((ys[j - 1] + yy) / 2)), size=fret_sz,
                 color=NUT if (base > 1 and j == 1) else SOFT, anchor="mm",
                 weight="bold" if (base > 1 and j == 1) else "medium")
    # struny (grubsze po lewej)
    for i, xx in enumerate(xs):
        col = ALERT if i in highlight_strings else STRING
        th = 3 if i < 2 else 2 if i < 4 else 1
        if i == active_string:                       # struna, która właśnie gra w podglądzie
            col, th = T.ACCENT, th + 3
        cv2.line(img, (xx, gy0), (xx, gy1), col, th, cv2.LINE_AA)
    # siodełko (albo zwykły próg, gdy pokazujemy wycinek wyżej na gryfie)
    if base == 1:
        T.rrect(img, gx0 - 8 * k, gy0 - 5 * k, gx1 + 8 * k, gy0 + 3 * k, 4 * k, NUT)
    else:
        cv2.line(img, (gx0 - 6, gy0), (gx1 + 6, gy0), FRET, 2, cv2.LINE_AA)

    r = int(min(sx, fy) * 0.36)
    # barré
    if shape.barre:
        fret, a, b = shape.barre
        fret -= base - 1
        cy = int((ys[fret - 1] + ys[fret]) / 2)
        T.rrect(img, xs[a] - r, cy - r, xs[b] + r, cy + r, r, DOT)
        text.put(img, "1", ((xs[a] + xs[b]) // 2, cy), size=int(r * 1.15), color=T.ON_INK,
                 anchor="mm", weight="bold")

    # palce, X i O
    for i, (fr, fg) in enumerate(zip(shape.frets, shape.fingers)):
        xx = xs[i]
        yy = gy0 - 24 * k
        if fr is None:
            T.icon_close(img, xx, yy, mark * 0.85, ALERT if i in highlight_strings else SOFT,
                         max(1.2, 2 * k))
            continue
        if fr == 0:
            cv2.circle(img, (xx, yy), mark, ALERT if i in highlight_strings else NUT,
                       max(1.2, 2 * k), cv2.LINE_AA)
            continue
        if shape.barre and fg == 1 and fr == shape.barre[0]:
            continue
        rf = fr - (base - 1)
        cy = int((ys[rf - 1] + ys[rf]) / 2)
        cv2.circle(img, (xx, cy), r, DOT, -1, cv2.LINE_AA)
        text.put(img, str(fg), (xx, cy), size=int(r * 1.15), color=T.ON_INK, anchor="mm",
                 weight="bold")

    # podpisy strun i dźwięki
    for i, xx in enumerate(xs):
        hl = i in highlight_strings
        text.put(img, STRING_LABELS[i], (xx, gy1 + 12 * k), size=lbl,
                 color=T.ACCENT if i == active_string else (ALERT if hl else NUT), anchor="mt",
                 weight="semibold")
        fr = shape.frets[i]
        note = "–" if fr is None else pl(NOTE_NAMES[(OPEN_STRINGS[i] + fr) % 12])
        text.put(img, note, (xx, gy1 + 36 * k), size=note_sz, color=SOFT, anchor="mt",
                 weight="medium")
