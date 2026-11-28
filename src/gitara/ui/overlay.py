"""Rysowanie nakładek na obraz z kamery: dłonie, panel dźwięku, status, pomoc."""

from __future__ import annotations

import time

import cv2
import numpy as np

from ..audio import AudioState
from ..hands import FINGER_TIPS, HAND_CONNECTIONS, THUMB_LABEL, THUMB_TIP, WRIST, Hand
from ..theory import CHORD_QUALITIES, NOTE_NAMES, TEMPLATES_BY_NAME
from .text import TextRenderer

# Kolory BGR
WHITE = (255, 255, 255)
GRAY = (170, 170, 170)
DARK = (40, 40, 40)
GREEN = (90, 220, 90)
YELLOW = (0, 215, 255)
RED = (60, 60, 235)
ACCENT = (255, 190, 60)

FINGER_COLORS = {
    1: (0, 215, 255),    # wskazujący – złoty
    2: (90, 220, 90),    # środkowy – zielony
    3: (255, 190, 40),   # serdeczny – niebieski
    4: (220, 90, 220),   # mały – fioletowy
}
FINGER_NAMES = {1: "wskazujący", 2: "środkowy", 3: "serdeczny", 4: "mały"}

SIDE_PL = {"left": "lewa", "right": "prawa"}


def shade(img: np.ndarray, x: int, y: int, w: int, h: int, alpha: float = 0.55) -> None:
    """Przyciemnia prostokąt (półprzezroczyste tło pod napisy)."""
    H, W = img.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x0 < x1 and y0 < y1:
        roi = img[y0:y1, x0:x1]
        roi[:] = (roi * (1 - alpha)).astype(np.uint8)


PANEL_W = 320   # szerokość prawego panelu przy wysokości 720 px


class Overlay:
    def __init__(self):
        self.text = TextRenderer()
        self.show_chroma = True

    # ------------------------------------------------------------------ dłonie
    def draw_hands(self, img: np.ndarray, hands: list[Hand], fretting_side: str,
                   right_limit: int | None = None) -> None:
        """right_limit – prawa granica obszaru na etykiety (żeby nie wchodziły pod panel)."""
        H, W = img.shape[:2]
        s = H / 720.0
        right_limit = W if right_limit is None else right_limit
        for hand in hands:
            pts = hand.points.astype(int)
            fretting = hand.side == fretting_side
            line_col = WHITE if fretting else GRAY
            thick = max(1, int((3 if fretting else 2) * s))
            for a, b in HAND_CONNECTIONS:
                cv2.line(img, tuple(pts[a]), tuple(pts[b]), line_col, thick, cv2.LINE_AA)
            for p in pts:
                cv2.circle(img, tuple(p), max(2, int(4 * s)), line_col, -1, cv2.LINE_AA)

            role = "chwyt" if fretting else "bicie"
            label = f"{SIDE_PL[hand.side]} – {role} ({hand.score:.0%})"
            lw, lh = self.text.size(label, int(18 * s), bold=True)
            wx, wy = pts[WRIST]
            lx = int(np.clip(wx - lw // 2, 4, max(4, right_limit - lw - 4)))
            ly = wy + int(14 * s)
            if ly + lh > H - int(80 * s):                 # przy dolnej krawędzi – nad dłonią
                ly = max(int(70 * s), int(pts[:, 1].min()) - lh - int(10 * s))
            self.text.put(img, label, (lx, ly), size=int(18 * s),
                          color=ACCENT if fretting else GRAY, bold=True)

            if not fretting:
                continue
            r = int(15 * s)
            for num, idx in FINGER_TIPS.items():
                x, y = pts[idx]
                cv2.circle(img, (x, y), r, FINGER_COLORS[num], -1, cv2.LINE_AA)
                cv2.circle(img, (x, y), r, DARK, max(1, int(2 * s)), cv2.LINE_AA)
                self.text.put(img, str(num), (x, y), size=int(20 * s), color=DARK,
                              bold=True, outline=0, anchor="mm")
            tx, ty = pts[THUMB_TIP]
            cv2.circle(img, (tx, ty), int(r * 0.8), GRAY, -1, cv2.LINE_AA)
            self.text.put(img, THUMB_LABEL, (tx, ty), size=int(16 * s), color=DARK,
                          bold=True, outline=0, anchor="mm")

    # ------------------------------------------------------------ panel audio
    def draw_audio(self, img: np.ndarray, st: AudioState, gate_db: float) -> None:
        H, W = img.shape[:2]
        s = H / 720.0
        pw = int(PANEL_W * s)
        x0 = W - pw
        pad = int(16 * s)
        shade(img, x0, 0, pw, H, 0.6)
        x = x0 + pad
        y = pad
        bar_w = pw - 2 * pad
        t = self.text

        t.put(img, "DŹWIĘK", (x, y), size=int(16 * s), color=GRAY, bold=True)
        y += int(28 * s)

        # --- pasek głośności
        t.put(img, f"Głośność  {st.level_db:5.0f} dB", (x, y), size=int(18 * s))
        y += int(28 * s)
        lo, hi = -70.0, 0.0
        bh = int(18 * s)

        def xpos(db: float) -> int:
            return x + int(np.clip((db - lo) / (hi - lo), 0, 1) * bar_w)

        cv2.rectangle(img, (x, y), (x + bar_w, y + bh), DARK, -1)
        lvl = st.level_db
        col = GREEN if lvl < -12 else (YELLOW if lvl < -3 else RED)
        cv2.rectangle(img, (x, y), (xpos(lvl), y + bh), col, -1)
        cv2.line(img, (xpos(st.peak_db), y), (xpos(st.peak_db), y + bh), WHITE, max(1, int(2 * s)))
        gx = xpos(gate_db)
        cv2.line(img, (gx, y - int(4 * s)), (gx, y + bh + int(4 * s)), GRAY, 1)
        y += bh + int(6 * s)
        t.put(img, "próg ciszy", (gx, y), size=int(12 * s), color=GRAY, anchor="mt")
        y += int(26 * s)

        if st.error:
            for line in _wrap(st.error, 34):
                t.put(img, line, (x, y), size=int(15 * s), color=RED)
                y += int(20 * s)
            y += int(8 * s)
        if not st.ready:
            t.put(img, "Przygotowuję analizę dźwięku…", (x, y), size=int(16 * s), color=YELLOW)
            y += int(22 * s)
            t.put(img, "(pierwsze uruchomienie ~15 s)", (x, y), size=int(14 * s), color=GRAY)
            return

        fresh = st.active or (time.monotonic() - st.last_sound_at) < 1.5
        dim = WHITE if st.active else GRAY

        # --- nuta
        t.put(img, "NUTA", (x, y), size=int(16 * s), color=GRAY, bold=True)
        y += int(24 * s)
        if st.note and fresh:
            t.put(img, st.note, (x, y), size=int(40 * s), color=dim, bold=True)
            t.put(img, f"{st.note_freq:.1f} Hz  {st.note_cents:+.0f} ct",
                  (x + int(100 * s), y + int(12 * s)), size=int(18 * s), color=dim)
        elif st.dominant_pc and fresh:
            t.put(img, st.dominant_pc, (x, y), size=int(40 * s), color=dim, bold=True)
            t.put(img, "dominujący dźwięk", (x + int(100 * s), y + int(14 * s)),
                  size=int(15 * s), color=GRAY)
        else:
            t.put(img, "—", (x, y), size=int(40 * s), color=GRAY, bold=True)
        y += int(58 * s)

        # --- akord
        t.put(img, "AKORD", (x, y), size=int(16 * s), color=GRAY, bold=True)
        y += int(22 * s)
        if st.chord and fresh:
            sure = st.chord_score >= 0.85
            col = (GREEN if sure else YELLOW) if st.active else GRAY
            size = int(64 * s) if len(st.chord) <= 3 else int(46 * s)
            nw, _ = t.put(img, st.chord, (x, y), size=size, color=col, bold=True)
            q = CHORD_QUALITIES[TEMPLATES_BY_NAME[st.chord].quality]["name"]
            ix = x + nw + int(12 * s)
            t.put(img, q, (ix, y + int(10 * s)), size=int(16 * s), color=GRAY)
            t.put(img, f"pewność {st.chord_score:.0%}", (ix, y + int(34 * s)),
                  size=int(16 * s), color=col)
            y += int(80 * s)
            others = [c for c in st.candidates if c.name != st.chord][:2]
            if others:
                t.put(img, "inne: " + ", ".join(f"{c.name} {c.score:.0%}" for c in others),
                      (x, y), size=int(14 * s), color=GRAY)
            y += int(26 * s)
        else:
            t.put(img, "—", (x, y + int(14 * s)), size=int(40 * s), color=GRAY, bold=True)
            y += int(80 * s)
            t.put(img, "zagraj akord…", (x, y), size=int(14 * s), color=GRAY)
            y += int(26 * s)

        # --- chromagram
        if self.show_chroma:
            t.put(img, "CHROMAGRAM (C)", (x, y), size=int(14 * s), color=GRAY, bold=True)
            y += int(22 * s)
            ch = int(70 * s)
            cw = bar_w / 12
            chroma = st.chroma if fresh else np.zeros(12)
            chord_pcs = set()
            if st.chord and fresh:
                tpl = TEMPLATES_BY_NAME[st.chord]
                chord_pcs = {i for i in range(12) if tpl.vector[i] > 0}
            for i in range(12):
                bx0 = int(x + i * cw + 2)
                bx1 = int(x + (i + 1) * cw - 2)
                v = float(np.clip(chroma[i], 0, 1))
                cv2.rectangle(img, (bx0, y), (bx1, y + ch), DARK, -1)
                cv2.rectangle(img, (bx0, y + ch - int(v * ch)), (bx1, y + ch),
                              ACCENT if i in chord_pcs else GRAY, -1)
                t.put(img, NOTE_NAMES[i], ((bx0 + bx1) // 2, y + ch + int(4 * s)),
                      size=int(11 * s), color=WHITE if i in chord_pcs else GRAY, anchor="mt")
            y += ch + int(26 * s)

        t.put(img, f"analiza {st.analysis_ms:.0f} ms · {st.samplerate} Hz", (x, H - pad),
              size=int(12 * s), color=GRAY, anchor="lb")

    # ------------------------------------------------------------ status/pomoc
    def draw_status(self, img: np.ndarray, fps: float, cam_fps: float, infer_ms: float,
                    mirror: bool, fretting_side: str, n_hands: int) -> None:
        H, W = img.shape[:2]
        s = H / 720.0
        t = self.text
        shade(img, 0, 0, int(470 * s), int(66 * s), 0.55)
        col = GREEN if fps >= 24 else (YELLOW if fps >= 15 else RED)
        t.put(img, f"FPS {fps:4.1f}", (int(12 * s), int(8 * s)), size=int(24 * s), color=col, bold=True)
        t.put(img, f"kamera {cam_fps:.0f} · dłonie {infer_ms:.0f} ms · wykryte: {n_hands}",
              (int(130 * s), int(14 * s)), size=int(16 * s), color=GRAY)
        mir = "WŁ" if mirror else "WYŁ"
        t.put(img, f"Lustro: {mir} (M)   ·   Ręka na gryfie: {SIDE_PL[fretting_side]} (H)",
              (int(12 * s), int(40 * s)), size=int(16 * s), color=WHITE)

    def draw_help(self, img: np.ndarray) -> None:
        H, W = img.shape[:2]
        s = H / 720.0
        msg = "M – lustro    H – zamień rękę    C – chromagram    Q / Esc – wyjście"
        w, h = self.text.size(msg, int(15 * s))
        shade(img, 0, H - h - int(16 * s), w + int(24 * s), h + int(16 * s), 0.55)
        self.text.put(img, msg, (int(12 * s), H - int(8 * s)), size=int(15 * s),
                      color=GRAY, anchor="lb")

    def draw_legend(self, img: np.ndarray) -> None:
        """Mała legenda numeracji palców (lewy dół, nad pomocą)."""
        H, _ = img.shape[:2]
        s = H / 720.0
        y = H - int(70 * s)
        x = int(12 * s)
        for num in (1, 2, 3, 4):
            cv2.circle(img, (x + int(9 * s), y), int(9 * s), FINGER_COLORS[num], -1, cv2.LINE_AA)
            self.text.put(img, str(num), (x + int(9 * s), y), size=int(13 * s), color=DARK,
                          bold=True, outline=0, anchor="mm")
            w, _ = self.text.put(img, FINGER_NAMES[num], (x + int(22 * s), y), size=int(14 * s),
                                 color=WHITE, anchor="lm")
            x += int(22 * s) + w + int(14 * s)


def _wrap(text: str, width: int) -> list[str]:
    words, lines, cur = text.split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > width and cur:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    if cur:
        lines.append(cur)
    return lines
