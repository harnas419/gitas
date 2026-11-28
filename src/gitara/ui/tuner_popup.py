"""Stroik w wyskakującym okienku (otwierany przyciskiem „Stroik" albo klawiszem T)."""

from __future__ import annotations

import cv2 as _cv2
import numpy as np

from ..audio import AudioState
from ..chords_db import STRING_LABELS, string_number
from ..tuner import STRING_FREQS, Tuner
from . import theme as T
from .text import TextRenderer

CARD = (380, 104, 900, 676)         # x0, y0, x1, y1 (w oknie 1280×780)
CLOSE_R = 20

# Wysokości „kresek" skali – jak fala dźwięku, wyższe przy środku
_rng = np.random.default_rng(7)
TICKS = np.arange(-50, 50.1, 2.5)
TICK_H = np.array([
    (0.35 + 0.65 * np.exp(-(c / 28) ** 2)) * _rng.uniform(0.55, 1.0) for c in TICKS
])


def _ease(t: float) -> float:
    return 1 - (1 - t) ** 3


class TunerPopup:
    def __init__(self, text: TextRenderer):
        self.text = text
        self._masks: dict[int, tuple] = {}
        self._factors: dict[tuple, np.ndarray] = {}

    def _shadow(self, img: np.ndarray, dy: int, strength: float) -> None:
        """Cień pod okienkiem – maska liczona raz dla danego przesunięcia i zapamiętana."""
        if dy not in self._masks:
            from .draw import SCALE, px
            x0, y0, x1, y1 = CARD
            H, W = img.shape[:2]
            blur, off = 40, 16
            pad = px(blur * 2)
            X0, Y0, X1, Y1 = px(x0), px(y0 + dy + off), px(x1), px(y1 + dy + off)
            bx0, by0 = max(0, X0 - pad), max(0, Y0 - pad)
            bx1, by1 = min(W, X1 + pad), min(H, Y1 + pad)
            mask = np.zeros((by1 - by0, bx1 - bx0), np.uint8)
            T._rrect_px(mask, X0 - bx0, Y0 - by0, X1 - bx0, Y1 - by0, px(30), 255)
            m = _cv2.GaussianBlur(mask, (0, 0), blur / 2 * SCALE)
            self._masks[dy] = (bx0, by0, bx1, by1, m)
        bx0, by0, bx1, by1, m = self._masks[dy]
        key = (dy, round(strength, 2))
        f3 = self._factors.get(key)
        if f3 is None:
            f = np.clip(255.0 - m.astype(np.float32) * strength, 0, 255).astype(np.uint8)
            f3 = _cv2.merge([f, f, f])
            if len(self._factors) > 80:
                self._factors.clear()
            self._factors[key] = f3
        roi = img[by0:by1, bx0:bx1]
        _cv2.multiply(roi, f3, dst=roi, scale=1 / 255.0)

    def close_center(self, dy: int = 0) -> tuple[int, int]:
        return CARD[2] - 44, CARD[1] + 44 + dy

    def hit_close(self, x: int, y: int) -> bool:
        cx, cy = self.close_center()
        inside = CARD[0] <= x <= CARD[2] and CARD[1] <= y <= CARD[3]
        return (x - cx) ** 2 + (y - cy) ** 2 <= (CLOSE_R + 6) ** 2 or not inside

    def draw(self, img: np.ndarray, tuner: Tuner, st: AudioState, t: float) -> None:
        e = _ease(float(np.clip(t, 0, 1)))
        T.blend(img, (0, 0, 0), 0.6 * e)
        dy = int((1 - e) * 30)
        x0, y0, x1, y1 = CARD
        y0, y1 = y0 + dy, y1 + dy
        self._shadow(img, dy, 0.5 * e)
        T.rrect(img, x0, y0, x1, y1, 30, T.CARD_2)
        tx = self.text
        cx = (x0 + x1) // 2

        # nagłówek
        tx.put(img, "Stroik", (x0 + 32, y0 + 26), size=24, color=T.TEXT, weight="bold")
        tx.put(img, "Szarpnij jedną pustą strunę (bez palców na gryfie)", (x0 + 32, y0 + 60),
               size=13, color=T.MUTED)
        ccx, ccy = self.close_center(dy)
        cv_circle(img, ccx, ccy, CLOSE_R, T.LIGHT)
        T.icon_close(img, ccx, ccy, 6, T.TEXT, 2)

        r = tuner.reading
        live = r is not None and tuner.age() < 1.2
        stale = r is not None and tuner.age() < 5.0
        if r is not None and stale:
            col = (T.GOOD if r.status == "ok" else T.WARN if abs(r.cents) < 15 else T.BAD) \
                if live else T.FAINT
        else:
            col = T.FAINT

        # duża nazwa dźwięku
        y = y0 + 92
        if r is not None and stale:
            tx.put(img, r.note, (cx, y), size=76, color=T.TEXT if live else T.FAINT,
                   anchor="mt", weight="bold")
            sub = (r.string_label + "  •  " if r.string_label else "") + f"{r.freq:.1f} Hz"
            tx.put(img, sub, (cx, y + 96), size=15, color=T.MUTED, anchor="mt", weight="medium")
        else:
            tx.put(img, "–", (cx, y), size=76, color=T.FAINT, anchor="mt", weight="bold")
            tx.put(img, "czekam na dźwięk…", (cx, y + 96), size=15, color=T.MUTED, anchor="mt")

        # skala −50…+50 ct w stylu fali dźwięku
        sy = y0 + 284
        sx0, sx1 = x0 + 56, x1 - 56
        n = len(TICKS)
        step = (sx1 - sx0) / (n - 1)
        cur = float(np.clip(r.cents, -50, 50)) if (r is not None and stale) else None
        for i, c in enumerate(TICKS):
            xx = int(sx0 + i * step)
            hh = int(TICK_H[i] * 30)
            if abs(c) <= 5:
                tcol = T.GOOD
            elif cur is not None and min(0, cur) <= c <= max(0, cur):
                tcol = T.INK if live else T.FAINT
            else:
                tcol = T.TRACK
            T.rrect(img, xx - 2, sy - hh, xx + 2, sy + hh, 2, tcol)
        for c, lab in ((-50, "−50"), (-25, "−25"), (0, "0"), (25, "+25"), (50, "+50")):
            xx = int(sx0 + (c + 50) / 100 * (sx1 - sx0))
            tx.put(img, lab, (xx, sy + 42), size=12, color=T.MUTED, anchor="mt", weight="medium")
        tx.put(img, "za nisko", (sx0, sy - 56), size=12, color=T.MUTED, weight="medium")
        tx.put(img, "za wysoko", (sx1, sy - 56), size=12, color=T.MUTED, anchor="rt",
               weight="medium")
        if cur is not None:
            xx = int(sx0 + (cur + 50) / 100 * (sx1 - sx0))
            T.rrect(img, xx - 3, sy - 44, xx + 3, sy + 44, 3, col)
            cv_circle(img, xx, sy - 44, 7, col)

        # odchyłka i rada
        y = sy + 70
        if r is not None and stale:
            tx.put(img, f"{r.cents:+.0f} ct", (cx, y), size=30, color=col, anchor="mt",
                   weight="bold")
            advice = r.advice if r.string_idx is not None else "To nie jest pusta struna"
            bg = {"ok": T.GOOD_BG}.get(r.status, T.WARN_BG if abs(r.cents) < 15 else T.BAD_BG)
            if not live or r.string_idx is None:
                bg = T.LIGHT
            aw = tx.size(advice, 15, weight="semibold")[0] + 36
            T.rrect(img, cx - aw // 2, y + 44, cx + aw // 2, y + 76, 16, bg)
            tx.put(img, advice, (cx, y + 60), size=15, color=col if live else T.MUTED,
                   anchor="mm", weight="semibold")
        else:
            tx.put(img, "Uderz jedną strunę", (cx, y + 8), size=18, color=T.MUTED, anchor="mt",
                   weight="medium")

        # kafelki strun
        by = y1 - 106
        bw, gap = 66, 10
        bx0 = cx - (6 * bw + 5 * gap) // 2
        for i in range(6):
            bx = bx0 + i * (bw + gap)
            current = r is not None and live and r.string_idx == i
            tuned = i in tuner.tuned
            fill = T.INK if current else (T.GOOD_BG if tuned else T.LIGHT)
            fg = T.ON_INK if current else T.TEXT
            T.rrect(img, bx, by, bx + bw, by + 60, 16, fill)
            tx.put(img, STRING_LABELS[i], (bx + bw // 2, by + 9), size=20, color=fg, anchor="mt",
                   weight="bold")
            sub_col = (90, 84, 80) if current else T.MUTED
            tx.put(img, f"{string_number(i)}  •  {STRING_FREQS[i]:.0f} Hz",
                   (bx + bw // 2, by + 38), size=10, color=sub_col, anchor="mt", weight="medium")
            if tuned and not current:
                T.icon_check(img, bx + bw - 13, by + 13, 4, T.GOOD, 2)
        tx.put(img, "T lub Esc – zamknij   •   R – wyczyść ptaszki", (cx, y1 - 30), size=12,
               color=T.MUTED, anchor="mt")


def cv_circle(img, x, y, r, color) -> None:
    from . import draw as cv2
    cv2.circle(img, (x, y), r, color, -1, cv2.LINE_AA)
