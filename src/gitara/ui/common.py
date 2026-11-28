"""Wspólne elementy ekranów: karty, wiersze list, przyciski, przełączniki, pasek „Co słyszę".

Każda sekcja rysuje się na obrazie 1280×720 („widok"), a powłoka (shell.py) dokleja go
pod paskiem zakładek. Współrzędne w sekcjach są więc lokalne (0..720 w pionie).
"""

from __future__ import annotations

from dataclasses import dataclass

from . import draw as cv2
import numpy as np

from ..audio import AudioState
from ..feedback import Feedback
from . import theme as T
from .text import TextRenderer

VW, VH = 1280, 720
LIST_CARD = (20, 12, 330, 700)
MAIN_CARD = (350, 12, 1260, 700)
BAR = (380, 616, 1232, 684)
MIC_BTN = (BAR[2] - 58, BAR[1] + 12, BAR[2] - 14, BAR[1] + 56)   # kwadrat: klik = wycisz mikrofon

_base_cache: dict[str, np.ndarray] = {}


@dataclass
class Hit:
    action: str
    index: int = -1
    value: object = None


def inside(x, y, rect) -> bool:
    return rect[0] <= x <= rect[2] and rect[1] <= y <= rect[3]


def base_two_cards() -> np.ndarray:
    """Tło + lewa i prawa karta (liczone raz)."""
    key = f"two@{cv2.SCALE}"
    if key not in _base_cache:
        img = cv2.canvas(VH, VW, T.BG)
        T.card(img, *LIST_CARD, r=28, shadow_strength=0.35)
        T.card(img, *MAIN_CARD, r=28, shadow_strength=0.35)
        _base_cache[key] = img
    return _base_cache[key]


def circle(img, center, r, color) -> None:
    cv2.circle(img, center, r, color, -1, cv2.LINE_AA)


def ring(img, center, r, color, th=2) -> None:
    cv2.circle(img, center, r, color, th, cv2.LINE_AA)


def wrap_px(text: TextRenderer, s: str, max_w: int, size: int, weight=None) -> list[str]:
    words, lines, cur = s.split(), [], ""
    for w in words:
        cand = f"{cur} {w}".strip()
        if cur and text.size(cand, size, weight=weight)[0] > max_w:
            lines.append(cur)
            cur = w
        else:
            cur = cand
    if cur:
        lines.append(cur)
    return lines


def fmt_s(v: float | None, digits: int = 2) -> str:
    """1.234 → „1,23 s" (polski przecinek)."""
    if v is None:
        return "–"
    return f"{v:.{digits}f}".replace(".", ",") + " s"


def fmt_duration(sec: float) -> str:
    sec = int(round(sec))
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h} h {m} min"
    if m:
        return f"{m} min {s:02d} s" if m < 10 else f"{m} min"
    return f"{s} s"


def list_header(img, text: TextRenderer, title: str, meta: str) -> None:
    x0, y0 = LIST_CARD[0], LIST_CARD[1]
    text.put(img, title, (x0 + 24, y0 + 22), size=26, color=T.TEXT, weight="bold")
    text.put(img, meta, (x0 + 24, y0 + 58), size=13, color=T.MUTED, weight="medium")


def list_row(img, text: TextRenderer, y: int, h: int, number: int | None, title: str, sub: str,
             selected: bool, done: bool = False, right: str = "", two_lines: bool = False) -> None:
    x0, _, x1, _ = LIST_CARD
    cy = y + h // 2
    if selected:
        T.rrect(img, x0 + 10, y + 2, x1 - 10, y + h - 2, 12, T.LIGHT)
    elif number is not None:
        text.put(img, f"{number:02d}", (x0 + 26, cy), size=13, color=T.FAINT, anchor="lm",
                 weight="medium")
    right_w = 0
    if done:
        circle(img, (x1 - 34, cy), 10, T.GOOD_BG)
        T.icon_check(img, x1 - 34, cy, 4, T.GOOD, 2)
        right_w = 40
    elif right:
        rw, _ = text.put(img, right, (x1 - 26, cy), size=12, color=T.MUTED, anchor="rm",
                         weight="medium")
        right_w = rw + 30
    max_w = x1 - 26 - right_w - (x0 + 64)
    if two_lines:
        text.put(img, text.fit(title, max_w, 15, "semibold"), (x0 + 64, cy - 17), size=15,
                 color=T.TEXT, weight="semibold" if selected else "medium")
        text.put(img, text.fit(sub, max_w, 12), (x0 + 64, cy + 3), size=12, color=T.MUTED)
    else:
        nw, _ = text.put(img, title, (x0 + 64, cy), size=16, color=T.TEXT, anchor="lm",
                         weight="semibold" if selected else "medium")
        if sub:
            text.put(img, text.fit(sub, max(10, max_w - nw - 10), 13), (x0 + 64 + nw + 10, cy),
                     size=13, color=T.MUTED, anchor="lm")


def list_eq(img, y: int, h: int, levels: list[float], now: float) -> None:
    """Animowany „equalizer" w miejscu numeru zaznaczonego wiersza."""
    x0 = LIST_CARD[0]
    lv = levels[-4:] if len(levels) >= 4 else [0.3] * 4
    wiggle = [0.6 + 0.4 * np.sin(now * 7 + k * 1.7) for k in range(4)]
    T.icon_eq(img, x0 + 25, y + h // 2 + 8, 16,
              [max(0.4, float(a)) * w for a, w in zip(lv, wiggle)], T.INK, bar_w=3, gap=2)


def pill(img, text: TextRenderer, rect, label: str, icon=None, primary=True, size=17) -> None:
    x0, y0, x1, y1 = rect
    T.rrect(img, x0, y0, x1, y1, min(16, (y1 - y0) // 2), T.INK if primary else T.LIGHT)
    fg = T.ON_INK if primary else T.TEXT
    cy = (y0 + y1) // 2
    lw, _ = text.size(label, size, weight="semibold")
    total = lw + (30 if icon else 0)
    x = (x0 + x1) // 2 - total // 2
    if icon:
        icon(img, x + 9, cy, fg)
        x += 30
    text.put(img, label, (x, cy), size=size, color=fg, anchor="lm", weight="semibold")


def seg_rects(rect, n: int) -> list[tuple[int, int, int, int]]:
    """Prostokąty opcji przełącznika (te same co rysuje segmented) – do klikania."""
    x0, y0, x1, y1 = rect
    w = (x1 - x0 - 8) / n
    return [(int(x0 + 4 + i * w), y0, int(x0 + 4 + (i + 1) * w), y1) for i in range(n)]


def segmented(img, text: TextRenderer, rect, options: list[str], active: int,
              size: int = 14) -> list[tuple[int, int, int, int]]:
    """Przełącznik kilku opcji (jak w iOS). Zwraca prostokąty opcji do klikania."""
    x0, y0, x1, y1 = rect
    T.rrect(img, x0, y0, x1, y1, (y1 - y0) // 2, T.LIGHT)
    n = len(options)
    w = (x1 - x0 - 8) / n
    rects = []
    for i, opt in enumerate(options):
        ox0 = int(x0 + 4 + i * w)
        ox1 = int(x0 + 4 + (i + 1) * w)
        if i == active:
            T.rrect(img, ox0, y0 + 4, ox1, y1 - 4, (y1 - y0 - 8) // 2, T.INK)
        text.put(img, opt, ((ox0 + ox1) // 2, (y0 + y1) // 2), size=size,
                 color=T.ON_INK if i == active else T.MUTED, anchor="mm", weight="semibold")
        rects.append((ox0, y0, ox1, y1))
    return rects


def round_button(img, center, r, kind: str, color=None, bg=None) -> None:
    circle(img, center, r, bg or T.LIGHT)
    c = color or T.TEXT
    cx, cy = center
    if kind == "minus":
        cv2.line(img, (cx - 7, cy), (cx + 7, cy), c, 2, cv2.LINE_AA)
    elif kind == "plus":
        cv2.line(img, (cx - 7, cy), (cx + 7, cy), c, 2, cv2.LINE_AA)
        cv2.line(img, (cx, cy - 7), (cx, cy + 7), c, 2, cv2.LINE_AA)
    elif kind in ("left", "right"):
        T.icon_chevron(img, cx, cy, 6, kind, c, 2)


def heard_bar(img, text: TextRenderer, fb: Feedback, st: AudioState, levels: list[float],
              title: str | None = None, sub: str | None = None, rect=BAR) -> None:
    """Dolny pasek „Co słyszę" (jak mini-odtwarzacz w aplikacjach muzycznych)."""
    x0, y0, x1, y1 = rect
    T.rrect(img, x0, y0, x1, y1, 20, T.BAR)
    tx0, ty0 = x0 + 10, y0 + (y1 - y0 - 48) // 2
    T.rrect(img, tx0, ty0, tx0 + 48, ty0 + 48, 12, T.INK_2)
    heard = fb.heard or "–"
    text.put(img, heard, (tx0 + 24, ty0 + 24), size=18 if len(heard) <= 3 else 14,
             color=T.TEXT, anchor="mm", weight="bold")
    tx = tx0 + 64
    if not st.ready:
        title, sub = "Przygotowuję analizę dźwięku…", "pierwsze uruchomienie trwa ok. 15 s"
    else:
        title = title or fb.title
        if sub is None:
            if fb.hints:
                sub = fb.hints[0]
            elif fb.state == "good":
                sub = "Tak trzymaj!"
            else:
                sub = "Tu pojawi się ocena tego, co grasz"
    if st.error:
        sub = st.error
    max_w = (x1 - 84 - 44 * 5) - tx - 20
    text.put(img, text.fit(title, max_w, 16, "semibold"), (tx, y0 + 13), size=16, color=T.TEXT,
             weight="semibold")
    text.put(img, text.fit(sub, max_w, 13), (tx, y0 + 38), size=13, color=T.MUTED)
    # fala głośności
    n = 44
    wx1 = x1 - 80
    wx0 = wx1 - n * 5
    mid = (y0 + y1) // 2
    lv = list(levels[-n:])
    lv = [0.0] * (n - len(lv)) + lv
    for i, v in enumerate(lv):
        hh = max(2, int(20 * v))
        col = T.TEXT if i >= n - 10 else T.FAINT
        xx = wx0 + i * 5
        T.rrect(img, xx, mid - hh, xx + 2, mid + hh, 1, col)
    # kwadrat ze stanem – kliknięcie (albo klawisz M) wycisza mikrofon
    bx0, by0 = x1 - 58, y0 + (y1 - y0 - 44) // 2
    cx, cy = bx0 + 22, by0 + 22
    if fb.state == "muted":
        T.rrect(img, bx0, by0, bx0 + 44, by0 + 44, 14, T.BAD_BG)
        T.icon_mic(img, cx, cy - 1, 10, T.BAD, 2, slashed=True, bg=T.BAD_BG)
        return
    T.rrect(img, bx0, by0, bx0 + 44, by0 + 44, 14, T.INK)
    if fb.state == "good":
        T.icon_check(img, cx, cy, 9, (60, 150, 40), 3)
    elif fb.state == "wrong":
        T.icon_close(img, cx, cy, 7, (60, 60, 210), 3)
    elif fb.state == "almost":
        text.put(img, "!", (cx, cy), size=24, color=(20, 130, 200), anchor="mm", weight="heavy")
    else:
        T.icon_eq(img, cx - 9, cy + 9, 18, [max(0.2, v) for v in lv[-4:]], T.ON_INK, 3, 2)


def paste_region(dst: np.ndarray, src: np.ndarray, x0, y0, x1, y1) -> None:
    """Kopiuje prostokąt (w punktach) z src do dst – przycinanie przewijanej listy."""
    from .draw import region
    region(dst, x0, y0, x1, y1)[:] = region(src, x0, y0, x1, y1)


def scrollbar(img, x, y0, y1, content_h: float, offset: float) -> None:
    """Cienki suwak z boku listy (tylko gdy treść jest dłuższa niż okno)."""
    view = y1 - y0
    if content_h <= view + 1:
        return
    h = max(30.0, view * view / content_h)
    top = y0 + (view - h) * (offset / (content_h - view))
    T.rrect(img, x - 2, top, x + 2, top + h, 2, T.FAINT)


def clamp_scroll(offset: float, content_h: float, view_h: float) -> float:
    return float(min(max(0.0, offset), max(0.0, content_h - view_h)))


def scroll_to_show(offset: float, top: float, bottom: float, view_h: float) -> float:
    """Przewinięcie tak, żeby element [top, bottom] (w treści) był widoczny."""
    if top < offset:
        return top
    if bottom > offset + view_h:
        return bottom - view_h
    return offset


class ScrollStrip:
    """Płynne przewijanie list: wszystkie wiersze rysujemy RAZ na wysokiej „taśmie"
    (w pamięci), a przy przewijaniu tylko kopiujemy widoczny wycinek – zamiast co klatkę
    rysować na nowo wszystkie napisy. Taśmę przerysowujemy dopiero, gdy zmieni się jej
    treść (key), np. zaznaczony wiersz albo wpisany tekst wyszukiwania."""

    def __init__(self) -> None:
        self.key = None
        self.img: np.ndarray | None = None
        self.height = 0.0

    def ensure(self, key, content_h: float, draw_fn, x1: float = LIST_CARD[2]) -> None:
        """draw_fn(taśma) rysuje wiersze w punktach treści (y = 0 to góra listy)."""
        full_key = (key, cv2.SCALE, round(content_h, 1))
        if full_key == self.key and self.img is not None:
            return
        base = base_two_cards()
        bg = base[cv2.px(300), cv2.px(LIST_CARD[0] + 40)].copy()   # kolor karty listy
        h = max(1, cv2.px(content_h) + 2)
        strip = np.empty((h, cv2.px(x1), 3), np.uint8)
        strip[:] = bg
        draw_fn(strip)
        self.key, self.img, self.height, self.bg = full_key, strip, content_h, bg

    def blit(self, dst: np.ndarray, x0: float, top: float, bottom: float, scroll: float,
             x1: float = LIST_CARD[2] - 2) -> None:
        if self.img is None:
            return
        out = cv2.region(dst, x0, top, x1, bottom)
        h, w = out.shape[:2]
        sy, sx = cv2.px(scroll), cv2.px(x0)
        part = self.img[max(0, sy):max(0, sy) + h, sx:sx + w]
        ph, pw = part.shape[:2]
        out[:ph, :pw] = part
        if ph < h:                                 # lista krótsza niż okno – reszta to tło
            out[ph:, :pw] = self.bg


RESET_LINK = (206, 28, 318, 58)               # „wyzeruj" w wierszu tytułu listy (prawa strona)


def reset_link(img, text: TextRenderer, pending: bool, label: str = "wyzeruj wyniki") -> None:
    """Link „wyzeruj …" po prawej od tytułu listy; po pierwszym kliknięciu – „wyzerować?"."""
    x1, cy = RESET_LINK[2] - 12, (RESET_LINK[1] + RESET_LINK[3]) // 2
    if pending:
        w = text.size("wyzerować?", 12, weight="bold")[0] + 16
        T.rrect(img, x1 - w, cy - 11, x1, cy + 11, 8, T.BAD_BG)
        text.put(img, "wyzerować?", (x1 - 8, cy), size=12, color=T.BAD, anchor="rm",
                 weight="bold")
    else:
        text.put(img, label, (x1, cy), size=12, color=T.ACCENT, anchor="rm", weight="medium")
