"""Wygląd aplikacji: kolory i proste, wygładzone kształty (zaokrąglone karty, cienie, ikony).

Styl: ciemny motyw – czarne tło, grafitowe karty, białe przyciski i akcenty – jak nowoczesne
aplikacje muzyczne. Kolory w formacie BGR (tak jak w OpenCV).
"""

from __future__ import annotations

import math

import cv2 as _cv2           # prawdziwe OpenCV – do rysowania w pikselach
import numpy as np

from . import draw as cv2    # rysowanie w punktach (skalowane do pikseli ekranu)
from .draw import px

# --- paleta (ciemny motyw)
BG = (12, 10, 9)              # tło okna (#090A0C)
CARD = (30, 26, 24)           # karty (#181A1E)
CARD_2 = (40, 36, 33)         # wyższe elementy: okienka, kafelki (#21242A)
INK = (246, 245, 244)         # główny akcent: białe przyciski / kółka
ON_INK = (24, 20, 18)         # tekst na białym przycisku
INK_2 = (58, 53, 50)          # miniaturka na pasku (#323539)
BAR = (46, 41, 38)            # dolny pasek „Co słyszę" (#26292E)
TEXT = (244, 242, 240)
MUTED = (150, 142, 137)       # szary tekst
FAINT = (92, 86, 82)
LIGHT = (44, 40, 37)          # subtelne wypełnienie: zaznaczony wiersz, jasne pigułki
TRACK = (54, 49, 46)          # tło słupków / pustej skali
LINE = (52, 47, 44)
WHITE = (255, 255, 255)
GOOD = (110, 205, 72)         # zieleń (#48CD6E)
GOOD_BG = (44, 64, 34)
WARN = (48, 180, 245)         # bursztyn (#F5B430)
WARN_BG = (26, 52, 74)
BAD = (100, 100, 245)         # czerwień (#F56464)
BAD_BG = (40, 38, 78)
ACCENT = (255, 168, 90)       # niebieski akcent do wykresów (#5AA8FF)

STATE_COLORS = {"good": GOOD, "almost": WARN, "wrong": BAD, "quiet": FAINT, "single": FAINT}
STATE_BG = {"good": GOOD_BG, "almost": WARN_BG, "wrong": BAD_BG}


def _rrect_px(img: np.ndarray, X0: int, Y0: int, X1: int, Y1: int, R: int, color) -> None:
    R = int(max(0, min(R, (X1 - X0) // 2, (Y1 - Y0) // 2)))
    if R == 0:
        _cv2.rectangle(img, (X0, Y0), (X1, Y1), color, -1)
        return
    _cv2.rectangle(img, (X0 + R, Y0), (X1 - R, Y1), color, -1)
    _cv2.rectangle(img, (X0, Y0 + R), (X1, Y1 - R), color, -1)
    for cx, cy in ((X0 + R, Y0 + R), (X1 - R, Y0 + R), (X0 + R, Y1 - R), (X1 - R, Y1 - R)):
        _cv2.circle(img, (cx, cy), R, color, -1, _cv2.LINE_AA)


def rrect(img: np.ndarray, x0, y0, x1, y1, r, color) -> None:
    """Wypełniony prostokąt z zaokrąglonymi rogami (współrzędne w punktach)."""
    _rrect_px(img, px(x0), px(y0), px(x1), px(y1), int(round(r * cv2.SCALE)), color)


def rrect_outline(img, x0, y0, x1, y1, r, color, th=2) -> None:
    X0, Y0, X1, Y1 = px(x0), px(y0), px(x1), px(y1)
    R = int(round(r * cv2.SCALE))
    T = max(1, int(round(th * cv2.SCALE)))
    aa = _cv2.LINE_AA
    _cv2.line(img, (X0 + R, Y0), (X1 - R, Y0), color, T, aa)
    _cv2.line(img, (X0 + R, Y1), (X1 - R, Y1), color, T, aa)
    _cv2.line(img, (X0, Y0 + R), (X0, Y1 - R), color, T, aa)
    _cv2.line(img, (X1, Y0 + R), (X1, Y1 - R), color, T, aa)
    for (cx, cy), ang in (((X0 + R, Y0 + R), 180), ((X1 - R, Y0 + R), 270),
                          ((X1 - R, Y1 - R), 0), ((X0 + R, Y1 - R), 90)):
        _cv2.ellipse(img, (cx, cy), (R, R), ang, 0, 90, color, T, aa)


_shadow_cache: dict = {}


def shadow(img: np.ndarray, x0, y0, x1, y1, r, blur: int = 28, strength: float = 0.10,
           dy: int = 10) -> None:
    """Miękki cień pod kartą (przyciemnia tło wokół prostokąta).
    Maska rozmycia jest liczona raz dla danego kształtu i zapamiętywana – w kolejnych
    klatkach to już tylko jedno szybkie mnożenie."""
    H, W = img.shape[:2]
    key = (round(x0, 2), round(y0, 2), round(x1, 2), round(y1, 2), r, blur, round(strength, 3),
           dy, cv2.SCALE, H, W)
    hit = _shadow_cache.get(key)
    if hit is None:
        pad = px(blur * 2)
        X0, Y0, X1, Y1 = px(x0), px(y0 + dy), px(x1), px(y1 + dy)
        bx0, by0 = max(0, X0 - pad), max(0, Y0 - pad)
        bx1, by1 = min(W, X1 + pad), min(H, Y1 + pad)
        if bx1 <= bx0 or by1 <= by0:
            return
        mask = np.zeros((by1 - by0, bx1 - bx0), np.uint8)
        _rrect_px(mask, X0 - bx0, Y0 - by0, X1 - bx0, Y1 - by0, int(round(r * cv2.SCALE)), 255)
        m = _cv2.GaussianBlur(mask, (0, 0), blur / 2 * cv2.SCALE).astype(np.float32)
        factor = np.clip(255.0 - m * strength, 0, 255).astype(np.uint8)
        hit = (bx0, by0, bx1, by1, _cv2.merge([factor, factor, factor]))
        if len(_shadow_cache) > 400:
            _shadow_cache.clear()
        _shadow_cache[key] = hit
    bx0, by0, bx1, by1, f3 = hit
    roi = img[by0:by1, bx0:bx1]
    _cv2.multiply(roi, f3, dst=roi, scale=1 / 255.0)


def card(img, x0, y0, x1, y1, r=28, color=CARD, shadow_strength=0.10) -> None:
    if shadow_strength > 0:
        shadow(img, x0, y0, x1, y1, r, strength=shadow_strength)
    rrect(img, x0, y0, x1, y1, r, color)


def blend(img: np.ndarray, color, alpha: float) -> None:
    """Przyciemnia / przebarwia cały obraz (np. tło pod okienkiem)."""
    if alpha <= 0:
        return
    if tuple(color) == (0, 0, 0):                 # przyciemnianie – najszybsza ścieżka
        _cv2.convertScaleAbs(img, dst=img, alpha=1 - alpha, beta=0)
        return
    overlay = np.empty_like(img)
    overlay[:] = color
    _cv2.addWeighted(overlay, alpha, img, 1 - alpha, 0, dst=img)


def dim(img: np.ndarray, x0, y0, x1, y1, color, alpha: float) -> None:
    """Przygasza prostokąt (np. podgląd „następnego" akordu)."""
    roi = cv2.region(img, x0, y0, x1, y1)
    col = np.empty_like(roi)
    col[:] = color
    _cv2.addWeighted(roi, 1 - alpha, col, alpha, 0, dst=roi)


# ------------------------------------------------------------------ ikony
# Współrzędne zmiennoprzecinkowe – warstwa draw rysuje je z dokładnością do 1/16 piksela.
AA = _cv2.LINE_AA


def _poly(pts) -> np.ndarray:
    return np.array(pts, np.float64)


def icon_check(img, cx, cy, s, color, th=None) -> None:
    th = th or max(2, s / 3.5)
    cv2.polylines(img, [_poly([[cx - s, cy], [cx - s * 0.3, cy + s * 0.7], [cx + s, cy - s * 0.7]])],
                  False, color, th, AA)


def icon_close(img, cx, cy, s, color, th=2) -> None:
    cv2.line(img, (cx - s, cy - s), (cx + s, cy + s), color, th, AA)
    cv2.line(img, (cx - s, cy + s), (cx + s, cy - s), color, th, AA)


def icon_chevron(img, cx, cy, s, direction, color, th=2) -> None:
    """Strzałka ‹ › ˄ ˅ (direction: left / right / up / down)."""
    if direction in ("up", "down"):
        d = -1 if direction == "up" else 1
        cv2.polylines(img, [_poly([[cx - s, cy - d * s * 0.5], [cx, cy + d * s * 0.5],
                                   [cx + s, cy - d * s * 0.5]])], False, color, th, AA)
        return
    d = -1 if direction == "left" else 1
    cv2.polylines(img, [_poly([[cx - d * s * 0.5, cy - s], [cx + d * s * 0.5, cy],
                               [cx - d * s * 0.5, cy + s]])], False, color, th, AA)


def icon_shuffle(img, cx, cy, s, color, th=2) -> None:
    """Dwie krzyżujące się strzałki (jak „losowo" w odtwarzaczu)."""
    x0, x1 = cx - s, cx + s
    ya, yb = cy - s * 0.55, cy + s * 0.55
    for (ys, ye) in ((ya, yb), (yb, ya)):
        cv2.polylines(img, [_poly([[x0, ys], [cx - s * 0.35, ys], [cx + s * 0.35, ye], [x1, ye]])],
                      False, color, th, AA)
        a = s * 0.38
        cv2.polylines(img, [_poly([[x1 - a, ye - a], [x1, ye], [x1 - a, ye + a]])], False, color,
                      th, AA)


def icon_tuner(img, cx, cy, s, color, th=2) -> None:
    """Tarcza stroika: łuk z podziałką i wskazówka."""
    c = (cx, cy + s * 0.5)
    cv2.ellipse(img, c, (s, s), 0, 200, 340, color, th, AA)
    for ang in (215, 240, 270, 300, 325):
        a = math.radians(ang)
        r0, r1 = s * 0.62, s * 0.8
        cv2.line(img, (c[0] + r0 * math.cos(a), c[1] + r0 * math.sin(a)),
                 (c[0] + r1 * math.cos(a), c[1] + r1 * math.sin(a)), color, max(1, th * 0.6), AA)
    a = math.radians(-58)
    cv2.line(img, c, (c[0] + s * 0.78 * math.cos(a), c[1] + s * 0.78 * math.sin(a)), color, th, AA)
    cv2.circle(img, c, max(2, th + 0.5), color, -1, AA)


def icon_eq(img, x, y_bottom, h, levels, color, bar_w=3, gap=3) -> None:
    """Słupki „equalizera" (animowane wysokością dźwięku)."""
    for i, lv in enumerate(levels):
        bh = max(3.0, h * float(np.clip(lv, 0.15, 1.0)))
        bx = x + i * (bar_w + gap)
        rrect(img, bx, y_bottom - bh, bx + bar_w, y_bottom, bar_w / 2, color)


def dotted_underline(img, x0, x1, y, color) -> None:
    x = float(x0)
    while x < x1:
        cv2.circle(img, (x, y), 1, color, -1, AA)
        x += 4


def icon_play(img, cx, cy, s, color) -> None:
    cv2.fillPoly(img, [_poly([[cx - s * 0.6, cy - s], [cx + s * 0.9, cy], [cx - s * 0.6, cy + s]])],
                 color, AA)


def icon_stop(img, cx, cy, s, color) -> None:
    rrect(img, cx - s, cy - s, cx + s, cy + s, max(2, s / 3), color)


def icon_eye(img, cx, cy, s, color, th=2, slashed: bool = False, bg=None) -> None:
    """Oko (podpowiedzi widoczne); slashed=True – przekreślone (podpowiedzi schowane)."""
    h = s * 0.62
    ts = np.linspace(0, 1, 25)
    xs = cx - s + 2 * s * ts
    top = np.stack([xs, cy - h * np.sin(np.pi * ts)], 1)
    bot = np.stack([xs, cy + h * np.sin(np.pi * ts)], 1)
    cv2.polylines(img, [top, bot], False, color, th, AA)
    cv2.circle(img, (cx, cy), s * 0.34, color, th, AA)
    cv2.circle(img, (cx, cy), s * 0.13, color, -1, AA)
    if slashed:
        p0, p1 = (cx - s * 0.9, cy - s * 0.9), (cx + s * 0.9, cy + s * 0.9)
        if bg is not None:
            cv2.line(img, p0, p1, bg, th * 2.8, AA)
        cv2.line(img, p0, p1, color, th, AA)


def icon_pencil(img, cx, cy, s, color, th=2) -> None:
    """Ołówek (zmień nazwę): ukośny korpus, zaostrzony grafit i gumka."""
    d = np.array([1.0, -1.0]) / math.sqrt(2)          # w stronę prawego górnego rogu
    n = np.array([1.0, 1.0]) / math.sqrt(2)
    w = s * 0.42
    tip = np.array([cx, cy]) - d * s * 1.05
    b0 = tip + d * s * 0.6                            # koniec grafitu
    e0 = tip + d * s * 1.65                           # początek gumki
    e1 = tip + d * s * 2.1
    cv2.fillPoly(img, [_poly([b0 + n * w / 2, e0 + n * w / 2, e0 - n * w / 2, b0 - n * w / 2])],
                 color, AA)
    cv2.fillPoly(img, [_poly([tip, b0 + n * w / 2, b0 - n * w / 2])], color, AA)
    cv2.fillPoly(img, [_poly([e0 + d * s * 0.12 + n * w / 2, e1 + n * w / 2, e1 - n * w / 2,
                              e0 + d * s * 0.12 - n * w / 2])], color, AA)


def icon_list(img, cx, cy, s, color, th=2) -> None:
    """Lista (własny układ): trzy kropki i trzy kreski."""
    for k in (-1, 0, 1):
        y = cy + k * s * 0.7
        cv2.circle(img, (cx - s * 0.75, y), max(1.2, th * 0.8), color, -1, AA)
        cv2.line(img, (cx - s * 0.3, y), (cx + s * 0.95, y), color, th, AA)


def icon_to_start(img, cx, cy, s, color) -> None:
    """Piktogram „od początku" (⏮): pionowa kreska i trójkąt w lewo."""
    rrect(img, cx - s * 0.95, cy - s * 0.9, cx - s * 0.6, cy + s * 0.9, s * 0.15, color)
    cv2.fillPoly(img, [_poly([[cx + s * 0.85, cy - s * 0.9], [cx + s * 0.85, cy + s * 0.9],
                              [cx - s * 0.45, cy]])], color, AA)


def icon_restart(img, cx, cy, s, color, th=2) -> None:
    cv2.ellipse(img, (cx, cy), (s, s), 0, -60, 250, color, th, AA)
    a = math.radians(-60)
    ex, ey = cx + s * math.cos(a), cy + s * math.sin(a)
    cv2.fillPoly(img, [_poly([[ex + 5, ey - 5], [ex, ey + 2], [ex - 6, ey - 4]])], color, AA)


def icon_metronome(img, cx, cy, s, color, th=2) -> None:
    """Metronom: trapez, wahadło i ciężarek."""
    cv2.polylines(img, [_poly([[cx - s * 0.78, cy + s], [cx - s * 0.32, cy - s],
                               [cx + s * 0.32, cy - s], [cx + s * 0.78, cy + s]])], True, color,
                  th, AA)
    cv2.line(img, (cx - s * 0.6, cy + s * 0.55), (cx + s * 0.6, cy + s * 0.55), color,
             max(1, th * 0.7), AA)
    p0, p1 = (cx, cy + s * 0.55), (cx + s * 0.55, cy - s * 0.6)
    cv2.line(img, p0, p1, color, th, AA)
    cv2.circle(img, (cx + s * 0.33, cy - s * 0.12), max(1.5, s * 0.18), color, -1, AA)


def _bezier(p0, p1, p2, n=14):
    return [[(1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t ** 2 * p2[0],
             (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t ** 2 * p2[1]]
            for t in np.linspace(0, 1, n)]


def icon_note(img, cx, cy, s, color, th=2) -> None:
    """Ósemka (♪): pochylona główka, prosta laska i wypełniona, łagodna chorągiewka."""
    hx, hy = cx - s * 0.30, cy + s * 0.62                 # środek główki
    rx, ry = s * 0.44, s * 0.31
    cv2.ellipse(img, (hx, hy), (rx, ry), -25, 0, 360, color, -1, AA)
    sx = hx + rx * 0.86                                   # laska od prawego brzegu główki
    w = max(1.2, s * 0.15)
    cv2.fillPoly(img, [_poly([[sx - w, hy - ry * 0.2], [sx - w, cy - s], [sx, cy - s],
                              [sx, hy - ry * 0.2]])], color, AA)
    top = (sx - w, cy - s)
    outer = _bezier(top, (sx + s * 0.75, cy - s * 0.55), (sx + s * 0.55, cy + s * 0.05))
    inner = _bezier((sx + s * 0.38, cy - s * 0.05), (sx + s * 0.45, cy - s * 0.42),
                    (sx - w, cy - s * 0.48))
    cv2.fillPoly(img, [_poly(outer + inner)], color, AA)


def icon_search(img, cx, cy, s, color, th=1.6) -> None:
    """Lupa: cienkie szkło i smukła, zaokrąglona rączka pod 45° (całość mieści się w ±s)."""
    lw = max(1.2, float(th))
    r = s * 0.62
    ox, oy = cx - s * 0.17, cy - s * 0.17           # środek szkła
    cv2.circle(img, (ox, oy), r, color, lw, AA)
    d = 0.7071
    x0, y0 = ox + (r + lw * 0.5) * d, oy + (r + lw * 0.5) * d
    x1, y1 = cx + s * 0.86, cy + s * 0.86
    cv2.line(img, (x0, y0), (x1, y1), color, lw * 1.35, AA)
    cv2.circle(img, (x1, y1), lw * 0.675, color, -1, AA)   # zaokrąglony koniec


def icon_speaker(img, cx, cy, s, color, th=2) -> None:
    """Głośnik z dwiema falami – „posłuchaj"."""
    bx = cx - s * 0.55
    cv2.fillPoly(img, [_poly([[bx - s * 0.45, cy - s * 0.32], [bx, cy - s * 0.32],
                              [bx + s * 0.45, cy - s * 0.78], [bx + s * 0.45, cy + s * 0.78],
                              [bx, cy + s * 0.32], [bx - s * 0.45, cy + s * 0.32]])], color, AA)
    lw = min(th, max(1.2, s * 0.16))
    for r in (s * 0.5, s * 1.0):
        pts = [[bx + s * 0.4 + r * math.cos(a), cy + r * math.sin(a)]
               for a in np.linspace(-0.75, 0.75, 16)]
        cv2.polylines(img, [_poly(pts)], False, color, lw, AA)


def icon_chart(img, cx, cy, s, color, th=2) -> None:
    """Wykres słupkowy."""
    w = s * 0.42
    for i, h in enumerate((0.55, 1.0, 0.75)):
        x = cx - s * 0.75 + i * s * 0.75
        rrect(img, x - w / 2, cy + s - 2 * s * h, x + w / 2, cy + s, w / 2, color)


def icon_hand(img, cx, cy, s, color, th=2) -> None:
    """Mały diagram chwytu (ikona sekcji Chwyty): siodełko, struny, próg i kropka."""
    x0, x1 = cx - s * 0.75, cx + s * 0.75
    y0, y1 = cy - s * 0.8, cy + s
    rrect(img, x0 - s * 0.12, y0 - s * 0.2, x1 + s * 0.12, y0 + s * 0.05, s * 0.08, color)
    for k in range(4):
        x = x0 + k * (x1 - x0) / 3
        cv2.line(img, (x, y0), (x, y1), color, max(1, th * 0.6), AA)
    for fy in (cy + s * 0.1,):
        cv2.line(img, (x0, fy), (x1, fy), color, max(1, th * 0.6), AA)
    cv2.circle(img, (x0 + (x1 - x0) * 2 / 3, cy - s * 0.35), s * 0.3, color, -1, AA)


def icon_mic(img, cx, cy, s, color, th=2, slashed: bool = False, bg=None) -> None:
    """Mikrofon: pełna kapsuła, uchwyt w kształcie U, nóżka; opcjonalnie przekreślony."""
    w = s * 0.4
    rrect(img, cx - w, cy - s, cx + w, cy + s * 0.25, w, color)          # kapsuła
    cv2.ellipse(img, (cx, cy - s * 0.05), (s * 0.7, s * 0.68), 0, 0, 180, color, th, AA)
    cv2.line(img, (cx, cy + s * 0.63), (cx, cy + s * 0.95), color, th, AA)
    if slashed:
        p0, p1 = (cx - s * 0.85, cy - s * 0.95), (cx + s * 0.85, cy + s * 0.95)
        if bg is not None:                       # odstęp wokół kreski – czytelniej
            cv2.line(img, p0, p1, bg, th * 2.4, AA)
        cv2.line(img, p0, p1, color, th, AA)
