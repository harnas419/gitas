"""Powłoka aplikacji: pasek zakładek u góry + bieżąca sekcja + okienko stroika."""

from __future__ import annotations

import numpy as np

from ..chords_db import MODE_DESC, MODES, get_mode
from . import common as C
from . import theme as T
from .builder_view import BuilderView
from .chords_view import ChordsView
from .practice_view import PracticeView
from .songs_view import SongsView
from .stats_view import StatsView
from .text import TextRenderer
from .tuner_popup import TunerPopup

W, H = 1280, 780
TOP = 64                     # wysokość paska zakładek; sekcje rysowane są pod nim
SECTIONS = ["Chwyty", "Ćwiczenia", "Piosenki", "Postępy"]
# zakładka → widok w aplikacji (Ćwiczenia mają dwa widoki: gotowe ćwiczenie = 1,
# Twoje ćwiczenie (budowanie i gra w pętli) = 3; obie podświetlają zakładkę „Ćwiczenia")
TAB_SECTIONS = [0, 1, 2, 4]
TAB_ICONS = [
    lambda im, cx, cy, c: T.icon_hand(im, cx, cy, 8, c, 2),
    lambda im, cx, cy, c: T.icon_metronome(im, cx, cy, 8, c, 2),
    lambda im, cx, cy, c: T.icon_note(im, cx, cy, 8, c, 2),
    lambda im, cx, cy, c: T.icon_chart(im, cx, cy, 8, c, 2),
]
TAB_X0, TAB_W, TAB_GAP, TAB_Y = 350, 166, 8, (14, 54)


def tab_of(section: int) -> int:
    """Która zakładka jest podświetlona dla danego widoku."""
    return 1 if section == 3 else TAB_SECTIONS.index(section)
BTN_TUNER = (1108, 14, 1260, 54)
LEVEL_BTN = (150, 16, 334, 52)          # pigułka z trybem (poziomem) obok logo
LEVEL_MENU = (150, 60, 470, 60 + 4 * 62 + 16)   # rozwinięta lista trybów
LEVEL_ROW_H = 62
APP_NAME = "Gitas"


class Shell:
    def __init__(self):
        self.text = TextRenderer(family="sf", default_outline=0)
        self.chords = ChordsView(self.text)
        self.practice = PracticeView(self.text)
        self.songs = SongsView(self.text)
        self.stats = StatsView(self.text)
        self.builder = BuilderView(self.text, self.practice)
        self.popup = TunerPopup(self.text)
        self._top_key = None
        self._top = None

    def tab_rect(self, i: int):
        x = TAB_X0 + i * (TAB_W + TAB_GAP)
        return (x, TAB_Y[0], x + TAB_W, TAB_Y[1])

    def hit_level_menu(self, x: float, y: float) -> C.Hit:
        """Kliknięcie przy rozwiniętej liście trybów (y w punktach okna)."""
        x0, y0, x1, y1 = LEVEL_MENU
        if x0 <= x <= x1 and y0 + 8 <= y < y0 + 8 + len(MODES) * LEVEL_ROW_H:
            return C.Hit("level", int((y - y0 - 8) // LEVEL_ROW_H))
        return C.Hit("level_close")

    def hit_top(self, x: int, y: int) -> C.Hit | None:
        if C.inside(x, y, LEVEL_BTN):
            return C.Hit("level_menu")
        for i in range(len(SECTIONS)):
            if C.inside(x, y, self.tab_rect(i)):
                return C.Hit("section", TAB_SECTIONS[i])
        if C.inside(x, y, BTN_TUNER):
            return C.Hit("tuner")
        return None

    def compose(self, section: int, view_img: np.ndarray, tuner, st, popup_t: float,
                warning: tuple[str, str, float] | None = None,
                level_open: bool = False) -> np.ndarray:
        """warning: (tytuł, podpis, ile sekund już widać) – dyskretna podpowiedź nad
        kwadratem z mikrofonem w prawym dolnym rogu."""
        from .draw import canvas
        frame = canvas(H, W, None)          # i tak całe zamalujemy poniżej
        top = self._topbar(section)
        frame[:top.shape[0]] = top
        rest = frame.shape[0] - top.shape[0]
        frame[top.shape[0]:] = view_img[:rest]
        if warning:
            self._hint(frame, *warning)
        if popup_t > 0:
            self.popup.draw(frame, tuner, st, popup_t)
        if level_open:
            self._level_menu(frame)
        return frame

    def _level_menu(self, img) -> None:
        """Rozwinięta lista trybów: nazwa, krótki opis, ptaszek przy wybranym."""
        t = self.text
        x0, y0, x1, y1 = LEVEL_MENU
        T.shadow(img, x0, y0, x1, y1, 18, blur=30, strength=0.55, dy=12)
        T.rrect(img, x0, y0, x1, y1, 18, T.CARD_2)
        T.rrect_outline(img, x0, y0, x1, y1, 18, T.LINE, 1)
        cur = get_mode()
        for i, (name, desc) in enumerate(zip(MODES, MODE_DESC)):
            ry = y0 + 8 + i * LEVEL_ROW_H
            if i == cur:
                T.rrect(img, x0 + 8, ry + 2, x1 - 8, ry + LEVEL_ROW_H - 2, 12, T.LIGHT)
            _level_bars(img, x0 + 34, ry + LEVEL_ROW_H / 2, i, T.TEXT if i == cur else T.MUTED)
            t.put(img, name, (x0 + 62, ry + 14), size=15, color=T.TEXT, weight="semibold")
            t.put(img, t.fit(desc, x1 - x0 - 110, 12), (x0 + 62, ry + 36), size=12,
                  color=T.MUTED)
            if i == cur:
                T.icon_check(img, x1 - 30, ry + LEVEL_ROW_H / 2, 6, T.ACCENT, 2)

    def _hint(self, img, title: str, sub: str, age: float) -> None:
        """Mały „dymek" nad kwadratem z mikrofonem: płynnie się pojawia (0,25 s),
        czerwony jest tylko akcent ikonki – reszta w kolorach aplikacji."""
        from . import draw as cv2
        t = self.text
        a = min(1.0, max(0.0, age / 0.25))
        a = a * a * (3 - 2 * a)                       # łagodne wejście
        lift = (1 - a) * 8                            # i lekkie „podjechanie" do góry
        tw = max(t.size(title, 14, weight="semibold")[0], t.size(sub, 12)[0])
        x1 = C.BAR[2]
        x0 = x1 - tw - 74
        y1 = TOP + C.BAR[1] - 14 + lift
        y0 = y1 - 56
        mx = (C.MIC_BTN[0] + C.MIC_BTN[2]) / 2       # dzióbek celuje w kwadrat
        reg = (int(x0) - 30, int(y0) - 30, int(x1) + 30, int(y1) + 40)
        roi = cv2.region(img, *reg)
        before = roi.copy()
        T.shadow(img, x0, y0, x1, y1, 18, blur=24, strength=0.45, dy=8)
        T.rrect(img, x0, y0, x1, y1, 18, T.CARD_2)
        T.rrect_outline(img, x0, y0, x1, y1, 18, T.LINE, 1)
        tri = np.array([[mx - 9, y1 - 1], [mx + 9, y1 - 1], [mx, y1 + 8]], np.float64)
        cv2.fillPoly(img, [tri], T.CARD_2, cv2.LINE_AA)
        cy = (y0 + y1) / 2
        C.circle(img, (x0 + 30, cy), 16, T.BAD_BG)
        T.icon_mic(img, x0 + 30, cy - 1, 8.5, T.BAD, 2, slashed=True, bg=T.BAD_BG)
        t.put(img, title, (x0 + 56, y0 + 11), size=14, color=T.TEXT, weight="semibold")
        t.put(img, sub, (x0 + 56, y0 + 31), size=12, color=T.MUTED)
        if a < 1.0:                                   # przenikanie z tłem
            import cv2 as _cv2
            _cv2.addWeighted(roi, a, before, 1 - a, 0, dst=roi)

    def _topbar(self, section: int) -> np.ndarray:
        key = (section, get_mode())
        if self._top_key == key and self._top is not None:
            return self._top
        t = self.text
        from .draw import canvas
        img = canvas(TOP, W, T.BG)
        # logo: biała nutka + nazwa
        C.circle(img, (42, 34), 16, T.INK)
        T.icon_note(img, 42, 34, 8, T.ON_INK, 2)
        t.put(img, APP_NAME, (66, 34), size=22, color=T.TEXT, anchor="lm", weight="bold")
        for i, name in enumerate(SECTIONS):
            x0, y0, x1, y1 = self.tab_rect(i)
            active = i == section
            T.rrect(img, x0, y0, x1, y1, 20, T.INK if active else T.CARD)
            col = T.ON_INK if active else T.MUTED
            lw, _ = t.size(name, 15, weight="semibold")
            sx = (x0 + x1) // 2 - (lw + 26) // 2
            TAB_ICONS[i](img, sx + 8, (y0 + y1) // 2, col)
            t.put(img, name, (sx + 26, (y0 + y1) // 2), size=15, color=col, anchor="lm",
                  weight="semibold")
        x0, y0, x1, y1 = BTN_TUNER
        T.rrect(img, x0, y0, x1, y1, 20, T.CARD)
        T.icon_tuner(img, x0 + 34, (y0 + y1) // 2 - 3, 10, T.TEXT, 2)
        t.put(img, "Stroik", (x0 + 56, (y0 + y1) // 2), size=15, color=T.TEXT, anchor="lm",
              weight="semibold")
        t.put(img, "T", (x1 - 18, (y0 + y1) // 2), size=11, color=T.FAINT, anchor="mm",
              weight="semibold")
        # tryb (poziom): pigułka obok logo – klik rozwija listę
        x0, y0, x1, y1 = LEVEL_BTN
        T.rrect(img, x0, y0, x1, y1, (y1 - y0) / 2, T.CARD)
        _level_bars(img, x0 + 22, (y0 + y1) / 2, get_mode(), T.TEXT)
        t.put(img, t.fit(MODES[get_mode()], x1 - x0 - 70, 14, "semibold"),
              (x0 + 42, (y0 + y1) / 2), size=14, color=T.TEXT, anchor="lm", weight="semibold")
        T.icon_chevron(img, x1 - 20, (y0 + y1) / 2, 4, "down", T.MUTED, 2)
        self._top_key, self._top = key, img
        return img


def _level_bars(img, cx: float, cy: float, mode: int, color) -> None:
    """Cztery słupki rosnącej wysokości – wypełnione do wybranego trybu (jak „zasięg")."""
    w, gap = 3.2, 2.6
    for k in range(4):
        h = 5 + k * 3
        x = cx - 2 * (w + gap) + gap / 2 + k * (w + gap)
        col = color if k <= mode else T.TRACK
        T.rrect(img, x, cy + 7 - h, x + w, cy + 7, 1.4, col)
