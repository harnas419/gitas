"""Ćwiczenia → Twoje ćwiczenie: układasz swój ciąg chwytów i grasz go w pętli.

Lewa karta: wspólna lista ćwiczeń (gotowe + TWOJE) – rysuje ją widok ćwiczeń.
Główna karta: kafelki (klik = zaznacz; ◀ ▶ przesuwa, „Usuń", „Wyczyść"), tryb gry, oko
(chowa podpowiedzi – gra z pamięci), Zapisz, Posłuchaj i Start. Niżej: pigułki z chwytami
do dodawania (poziomy + lupa), a podczas gry / odsłuchu – diagramy teraz / następny.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

import numpy as np

from ..audio import AudioState
from ..chords_db import short_name, CHORDS, CHORDS_BY_NAME
from ..feedback import Feedback
from ..loop import DEFAULT_STEPS, MAX_STEPS, LoopSession
from . import common as C
from . import theme as T
from . import chord_list as CL
from . import practice_view as PV
from ..chords_db import get_mode
from .chord_diagram import draw_chord_diagram
from .chords_view import chord_subtitle
from .songs_view import _icon_pause, _pause_pair
from .text import TextRenderer

ROW_Y0, ROW_H = 132, 34
CHORDS_BOTTOM = 692                            # dół przewijanej listy chwytów (z poziomami)
# wybór chwytów (pigułki) w głównej karcie – zamiast dawnej listy po lewej
PICK_X0, PICK_X1, PICK_TITLE_Y = 380, 850, 318
PICK_LEVEL = (556, 304, 806, 332)
PICK_SEARCH_BTN = (814, 300, 850, 336)
PICK_SEARCH_FIELD = (556, 301, 850, 335)
PICK_Y, PICK_COLS, PICK_H, PICK_GAP = 348, 6, 30, 8
SEG_LIST = (34, 88, 316, 120)                  # lewa karta: Chwyty | Zapisane
LIST_TABS = ["Chwyty", "Zapisane"]
SAVE_NEW = (30, 132, 320, 174)                 # „+ Zapisz obecny jako nowy"
SAVED_Y0, SAVED_H = 184, 52
SAVED_BOTTOM = 690                             # dół przewijanej listy zapisanych
SAVED_PER_PAGE = 8                             # (zostawione dla zgodności)
MAX_SAVED = 200
BTN_SAVE = (870, 36, 1000, 84)                 # Zapisz (nowy albo zmiany w wczytanym)
TITLE = (377, 50, 860, 102)                    # tytuł – klik = zmień nazwę wczytanego układu
BTN_START = (1076, 36, 1232, 84)
BTN_EYE = (1012, 36, 1060, 84)                 # oko: pokaż / schowaj podpowiedzi
SEG_MODE = (380, 112, 650, 148)
BPM_MINUS, BPM_PLUS = (684, 130), (812, 130)
SEG_BEATS = (848, 112, 1010, 148)
BTN_LISTEN = (1076, 104, 1232, 148)            # Posłuchaj: zagra Twój układ
START_RESTART = (1076, 36, 1148, 84)           # pauza ćwiczenia: ⏮ od początku
START_RESUME = (1160, 36, 1232, 84)            #                  ▶ dalej od tego chwytu
LISTEN_RESTART = (1076, 104, 1148, 148)        # pauza odsłuchu: ⏮ od początku
LISTEN_RESUME = (1160, 104, 1232, 148)         #                 ▶ dalej
STRIP = (380, 164, 1100, 282)                  # kafelki układu (2 rzędy po 11)
TILE_W, TILE_H, TILE_GAP, TILE_ROW = 56, 50, 8, 62
EDIT_Y = (164, 272)
EDIT_BTNS = {"left": (1112, 164, 1166, 196), "right": (1178, 164, 1232, 196),
             "delete": (1112, 204, 1232, 236), "clear": (1112, 244, 1232, 276)}
ART_NOW = (380, 336, 214, 262)                 # proporcje jak w innych zakładkach
ART_NEXT = (652, 372, 168, 206)
PANEL = (868, 320, 1232, 596)
MODES = ["Czekam na akord", "Z metronomem"]


def short(name: str) -> str:
    return short_name(name)


def tile_rects(n: int) -> list[tuple[int, int, int, int]]:
    x0, y0, x1, _ = STRIP
    per_row = (x1 - x0 + TILE_GAP) // (TILE_W + TILE_GAP)
    out = []
    for i in range(n):
        r, c = divmod(i, per_row)
        x = x0 + c * (TILE_W + TILE_GAP)
        y = y0 + r * TILE_ROW
        out.append((x, y, x + TILE_W, y + TILE_H))
    return out


def layout_name(steps: list[str]) -> str:
    """Nazwa zapisanego układu z jego chwytów, np. „Em – C – G – D"."""
    return " – ".join(short(c) for c in steps) if steps else "pusty układ"


def page_count(n: int) -> int:
    return 1


def saved_rows(n: int, scroll: float = 0.0,
               content: bool = False) -> list[tuple[int, tuple, tuple, tuple]]:
    """Widoczne (po przewinięciu): (numer układu, wiersz, przycisk ✎, przycisk ×).
    content=True: wszystkie wiersze w układzie „taśmy" (y = 0 to góra listy)."""
    x0, _, x1, _ = C.LIST_CARD
    out = []
    for i in range(n):
        y = (i * SAVED_H) if content else SAVED_Y0 + i * SAVED_H - scroll
        if not content and (y + SAVED_H < SAVED_Y0 or y > SAVED_BOTTOM):
            continue
        out.append((i, (x0 + 10, y, x1 - 10, y + SAVED_H - 4),
                    (x1 - 94, y + 10, x1 - 60, y + SAVED_H - 14),
                    (x1 - 56, y + 10, x1 - 20, y + SAVED_H - 14)))
    return out


def picker_visible(m: "BuilderModel") -> bool:
    """Pigułki z chwytami widać, gdy nic nie gra (inaczej: diagramy teraz / następny)."""
    return not m.running() and m.preview is None and not m.listen_paused


def pick_rects(m: "BuilderModel") -> list[tuple[str, tuple]]:
    names = PV.chip_names(m.pick_level, m.search)[:PICK_COLS * 5]
    w = (PICK_X1 - PICK_X0 - PICK_GAP * (PICK_COLS - 1)) / PICK_COLS
    out = []
    for i, name in enumerate(names):
        r, k = divmod(i, PICK_COLS)
        x = PICK_X0 + k * (w + PICK_GAP)
        y = PICK_Y + r * (PICK_H + PICK_GAP)
        out.append((name, (int(x), y, int(x + w), y + PICK_H)))
    return out


@dataclass
class BuilderModel:
    steps: list[str] = field(default_factory=lambda: list(DEFAULT_STEPS))
    selected: int | None = None     # zaznaczony kafelek (do przesuwania / usuwania)
    mode: int = 0
    bpm: int = 60
    beats: int = 4
    hints: bool = True              # False = podpowiedzi schowane (gra z pamięci)
    session: LoopSession | None = None
    listening: bool = False         # gra „Posłuchaj"
    listen_paused: bool = False     # odsłuch zatrzymany (pauza)
    preview: int | None = None      # który kafelek gra teraz odsłuch
    saved: list[dict] = field(default_factory=list)   # zapisane układy
    slot: int | None = None         # który zapisany układ jest wczytany
    list_tab: int = 0               # lewa karta: 0 = Chwyty, 1 = Zapisane
    scroll: float = 0.0             # przewinięcie listy zapisanych
    chord_scroll: float = 0.0       # przewinięcie listy chwytów do dodawania
    search: str | None = None       # lupa przy pigułkach chwytów (None = schowana)
    pick_level: int = 0             # poziom chwytów w pigułkach
    pending_delete: int | None = None   # pierwsze kliknięcie × – czekamy na potwierdzenie
    note: str = ""                  # krótki komunikat („Zapisano", „Lista jest pełna"…)
    note_until: float = 0.0

    def as_dict(self) -> dict:
        return {"nazwa": layout_name(self.steps), "chwyty": list(self.steps),
                "tryb": self.mode, "bpm": self.bpm, "co": self.beats}

    def modified(self) -> bool:
        """Czy wczytany układ różni się od zapisanego (albo nic nie wczytano)?"""
        if self.slot is None or self.slot >= len(self.saved):
            return True
        d = self.saved[self.slot]
        return (d.get("chwyty") != self.steps or d.get("tryb") != self.mode
                or d.get("bpm") != self.bpm or d.get("co") != self.beats)

    def running(self) -> bool:
        return self.session is not None and self.session.state != "idle"

    def paused(self) -> bool:
        return self.session is not None and self.session.state == "paused"

    def current_index(self) -> int:
        return self.session.index() if self.running() else (self.selected or 0)


class BuilderView:
    def __init__(self, text: TextRenderer, practice=None):
        self.text = text
        self.practice = practice                    # lewa karta = wspólna lista ćwiczeń
        self._key = None
        self._layer = None
        self._seg_mode: list = []
        self.strip = C.ScrollStrip()                # lista chwytów (płynne przewijanie)
        self.saved_strip = C.ScrollStrip()          # zapisane układy
        self._seg_beats: list = []

    # ------------------------------------------------------------ klikanie
    def hit(self, x: int, y: int, m: BuilderModel) -> C.Hit | None:
        """Główna karta (lewą kartę – listę ćwiczeń – obsługuje widok ćwiczeń)."""
        if picker_visible(m):
            if m.search is not None:
                fx0, fy0, fx1, fy1 = PICK_SEARCH_FIELD
                if C.inside(x, y, (fx1 - 36, fy0, fx1, fy1)):
                    return C.Hit("search_close")
                if C.inside(x, y, PICK_SEARCH_FIELD):
                    return C.Hit("noop")
            else:
                if C.inside(x, y, PICK_SEARCH_BTN):
                    return C.Hit("search_open")
                tabs = PV.level_tabs()
                for i, r in enumerate(C.seg_rects(PICK_LEVEL, len(tabs)) if tabs else []):
                    if C.inside(x, y, r):
                        return C.Hit("pick_level", tabs[i])
            for name, r in pick_rects(m):
                if C.inside(x, y, r):
                    return C.Hit("add", name)
        if C.inside(x, y, BTN_SAVE) and not m.running():
            return C.Hit("save")
        if C.inside(x, y, TITLE) and m.slot is not None and not m.running():
            return C.Hit("rename_saved", m.slot)
        if m.paused():
            if C.inside(x, y, START_RESTART):
                return C.Hit("restart")
            if C.inside(x, y, START_RESUME):
                return C.Hit("resume")
        elif C.inside(x, y, BTN_START):
            return C.Hit("start")
        if C.inside(x, y, BTN_EYE):
            return C.Hit("hints")
        if m.listen_paused and not m.running():
            if C.inside(x, y, LISTEN_RESTART):
                return C.Hit("listen_restart")
            if C.inside(x, y, LISTEN_RESUME):
                return C.Hit("listen_resume")
        elif C.inside(x, y, BTN_LISTEN) and m.steps and not m.running():
            return C.Hit("listen")
        if m.running():
            return None
        for i, r in enumerate(tile_rects(len(m.steps))):
            if C.inside(x, y, r):
                return C.Hit("tile", i)
        if m.steps:
            for name, r in EDIT_BTNS.items():
                if C.inside(x, y, r):
                    return C.Hit(name)
        for i, r in enumerate(self._seg_mode):
            if C.inside(x, y, r):
                return C.Hit("mode", i)
        if m.mode == 1:
            for i, r in enumerate(self._seg_beats):
                if C.inside(x, y, r):
                    return C.Hit("beats", (4, 2)[i])
            for (cx, cy), d in ((BPM_MINUS, -5), (BPM_PLUS, 5)):
                if (x - cx) ** 2 + (y - cy) ** 2 <= 20 ** 2:
                    return C.Hit("bpm", d)
        return None

    # ------------------------------------------------------------ rysowanie
    def render(self, m: BuilderModel, st: AudioState, fb: Feedback,
               levels: list[float], pm=None, progress=None) -> np.ndarray:
        running = m.running()
        own = pm.own if pm is not None else None
        key = (tuple(m.steps), m.selected, m.mode, m.bpm, m.beats, m.hints, running,
               m.slot, m.pending_delete, len(m.saved), m.listening,
               m.listen_paused, m.paused(), m.pick_level, get_mode(),
               tuple(d.get("nazwa") for d in m.saved), m.modified(),
               None if pm is None else (pm.reset_pending, len(progress.sessions),
                                        tuple(own.names) if own else ()))
        if key != self._key or self._layer is None:
            img = C.base_two_cards().copy()
            if self.practice is not None and pm is not None:
                self.practice._draw_list(img, pm, progress, False)
            self._draw_header(img, m, running)
            self._key, self._layer = key, img
        img = self._layer.copy()
        now = time.monotonic()
        if self.practice is not None and pm is not None:
            self.practice._draw_rows(img, pm, progress, False)
            self.practice.list_eq(img, pm, levels, now)
        self._draw_strip(img, m, now)
        if m.note and now < m.note_until:          # „Zapisano ✓" itp.
            t = self.text
            x0, y0, x1, y1 = BTN_SAVE
            t.put(img, m.note, ((x0 + x1) // 2, y1 + 10), size=12, color=T.GOOD, anchor="mt",
                  weight="semibold")
        if picker_visible(m):
            self._draw_picker(img, m, now)
        else:
            self._draw_stage(img, m)
        self._draw_panel(img, m, now)
        title = None
        if running and m.steps:
            cur = short(m.session.current())
            title = f"Graj: {cur}" if fb.state != "good" else f"Brzmi dobrze! To jest {cur}"
        C.heard_bar(img, self.text, fb, st, levels, title=title)
        return img

    def _draw_header(self, img, m: BuilderModel, running: bool) -> None:
        t = self.text
        n = len(m.steps)
        t.put(img, f"Twoje ćwiczenie  •  {n} " + ("chwyt" if n == 1 else
                                               "chwyty" if 2 <= n % 10 <= 4 and not 12 <= n <= 14
                                               else "chwytów") + "  •  w pętli",
              (380, 38), size=14, color=T.MUTED, weight="medium")
        title = "Nowe ćwiczenie"
        if m.slot is not None and m.slot < len(m.saved):
            title = m.saved[m.slot].get("nazwa", title)
        tw, _ = t.put(img, t.fit(title, BTN_SAVE[0] - 420, 40, "bold"), (377, 56), size=40,
                      color=T.TEXT, weight="bold")
        if m.slot is not None:                     # ołówek = kliknij tytuł, żeby zmienić nazwę
            T.icon_pencil(img, 377 + tw + 18, 82, 8, T.FAINT, 1)
        # Zapisz: nowy układ albo zmiany we wczytanym
        if not running and m.steps:
            dirty = m.modified()
            label = ("Zapisz" if m.slot is None else "Zapisz zmiany") if dirty else "Zapisane"
            x0, y0, x1, y1 = BTN_SAVE
            T.rrect(img, x0, y0, x1, y1, 16, T.LIGHT)
            fg = T.TEXT if dirty else T.GOOD
            if not dirty:
                T.icon_check(img, x0 + 20, (y0 + y1) // 2, 5, T.GOOD, 2)
            t.put(img, t.fit(label, x1 - x0 - 30, 14, "semibold"),
                  ((x0 + x1) // 2 + (8 if not dirty else 10), (y0 + y1) // 2), size=14,
                  color=fg, anchor="mm", weight="semibold")
        self._seg_mode = C.segmented(img, t, SEG_MODE, MODES, m.mode, size=13)
        if m.mode == 1:
            C.round_button(img, BPM_MINUS, 18, "minus")
            C.round_button(img, BPM_PLUS, 18, "plus")
            t.put(img, f"{m.bpm} BPM", ((BPM_MINUS[0] + BPM_PLUS[0]) // 2, BPM_MINUS[1]),
                  size=16, color=T.TEXT, anchor="mm", weight="semibold")
            self._seg_beats = C.segmented(img, t, SEG_BEATS, ["co 4", "co 2"],
                                          0 if m.beats == 4 else 1, size=13)
        else:
            self._seg_beats = []
            t.put(img, "następny chwyt, gdy usłyszę bieżący", (672, 130), size=13,
                  color=T.MUTED, anchor="lm")
        # oko: podpowiedzi widoczne / schowane
        x0, y0, x1, y1 = BTN_EYE
        T.rrect(img, x0, y0, x1, y1, 16, T.LIGHT if m.hints else T.INK)
        T.icon_eye(img, (x0 + x1) / 2, (y0 + y1) / 2, 12, T.TEXT if m.hints else T.ON_INK, 2,
                   slashed=not m.hints, bg=T.LIGHT if m.hints else T.INK)
        if m.paused():
            _pause_pair(img, START_RESTART, START_RESUME, primary=True)
        elif running:
            C.pill(img, t, BTN_START, "Stop",
                   icon=lambda im, cx, cy, c: T.icon_stop(im, cx, cy, 6, c), primary=False)
        else:
            C.pill(img, t, BTN_START, "Start",
                   icon=lambda im, cx, cy, c: T.icon_play(im, cx, cy, 8, c))
        # edycja układu
        if m.steps and not running:
            sel = m.selected is not None
            for name, r in EDIT_BTNS.items():
                x0, y0, x1, y1 = r
                active = sel or name == "clear"
                T.rrect(img, x0, y0, x1, y1, 14, T.LIGHT)
                col = T.TEXT if active else T.FAINT
                cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
                if name in ("left", "right"):
                    T.icon_chevron(img, cx, cy, 6, name, col, 2)
                else:
                    t.put(img, "Usuń" if name == "delete" else "Wyczyść", (cx, cy), size=13,
                          color=col, anchor="mm", weight="semibold")
            hint = ("zaznaczony kafelek: ‹ › przesuwa, Usuń kasuje; nowy chwyt wstawię za nim"
                    if sel else "kliknij kafelek, żeby go przesunąć albo usunąć")
            t.put(img, hint, (380, 290), size=12, color=T.FAINT)
        if m.steps and not running:                # Posłuchaj / Pauza / ⏮ ▶
            if m.listen_paused:
                _pause_pair(img, LISTEN_RESTART, LISTEN_RESUME, primary=False)
            elif m.listening:
                C.pill(img, t, BTN_LISTEN, "Pauza",
                       icon=lambda im, cx, cy, c: _icon_pause(im, cx, cy, 7, c), primary=False,
                       size=15)
            else:
                C.pill(img, t, BTN_LISTEN, "Posłuchaj",
                       icon=lambda im, cx, cy, c: T.icon_speaker(im, cx, cy, 8, c, 2), primary=False,
                       size=15)

    def _draw_strip(self, img, m: BuilderModel, now: float) -> None:
        t = self.text
        rects = tile_rects(len(m.steps))
        if not m.steps:
            x0, y0, x1, y1 = STRIP
            T.rrect_outline(img, x0, y0, x1, y0 + 64, 16, T.FAINT, 1)
            t.put(img, "Pusto – kliknij chwyty po lewej, żeby ułożyć swój układ",
                  ((x0 + x1) // 2, y0 + 32), size=15, color=T.MUTED, anchor="mm")
            return
        s = m.session
        cur = s.index() if m.running() else m.preview
        flash = m.running() and now - s.last_hit_at < 0.3
        for i, (name, (x0, y0, x1, y1)) in enumerate(zip(m.steps, rects)):
            if i == cur:
                bg, fg = (T.GOOD if flash else T.INK), T.ON_INK
            elif i == m.selected and not m.running():
                bg, fg = T.LIGHT, T.TEXT
            else:
                bg, fg = T.LIGHT, T.TEXT
            T.rrect(img, x0, y0, x1, y1, 14, bg)
            if i == m.selected and not m.running():
                T.rrect_outline(img, x0, y0, x1, y1, 14, T.ACCENT, 2)
            label = short(name)
            t.put(img, label, ((x0 + x1) // 2, (y0 + y1) // 2), size=18 if len(label) <= 3 else 14,
                  color=fg, anchor="mm", weight="bold")
            t.put(img, str(i + 1), (x0 + 6, y0 + 4), size=9, color=T.FAINT if i != cur else fg)
        # strzałka „wraca na początek" za ostatnim kafelkiem
        lx0, ly0, lx1, ly1 = rects[-1]
        if lx1 + 40 <= STRIP[2]:
            T.icon_restart(img, lx1 + 22, (ly0 + ly1) / 2 + 1, 9, T.FAINT, 2)

    def _draw_picker(self, img, m: BuilderModel, now: float) -> None:
        """Pigułki chwytów do dodawania (poziomy albo wyniki lupy)."""
        t = self.text
        t.put(img, "Dodaj chwyt", (PICK_X0, PICK_TITLE_Y), size=17, color=T.TEXT, anchor="lm",
              weight="bold")
        if m.search is None:
            tabs = PV.level_tabs()
            if tabs:
                lv = PV.tab_level(m.pick_level)
                C.segmented(img, t, PICK_LEVEL, [PV.LEVEL_TABS[k] for k in tabs],
                            tabs.index(lv), size=12)
            CL.draw_search_button(img, PICK_SEARCH_BTN)
        else:
            CL.draw_search_field(img, t, PICK_SEARCH_FIELD, m.search, now, size=13)
        used = set(m.steps)
        full = len(m.steps) >= MAX_STEPS
        rects = pick_rects(m)
        for name, (a, b, c, d) in rects:
            on = name in used
            T.rrect(img, a, b, c, d, PICK_H // 2, T.INK if on else T.TRACK)
            col = T.ON_INK if on else (T.FAINT if full else T.TEXT)
            t.put(img, t.fit(PV.chip_label(name), c - a - 8, 13, "semibold"),
                  ((a + c) // 2, (b + d) // 2), size=13, color=col, anchor="mm",
                  weight="semibold")
        if m.search is not None and m.search.strip() and not rects:
            t.put(img, "Nie ma takiego chwytu – spróbuj np. Am, fis, sus, barré",
                  (PICK_X0, PICK_Y + 12), size=13, color=T.MUTED)
        hint = ("kliknij chwyt – dopisze się za zaznaczonym kafelkiem" if m.selected is not None
                else "kliknij chwyt – dopisze się na końcu (białe = już są w ćwiczeniu)")
        t.put(img, hint, (PICK_X0, PICK_Y + 5 * (PICK_H + PICK_GAP) + 6), size=12,
              color=T.FAINT)

    def _draw_stage(self, img, m: BuilderModel) -> None:
        t = self.text
        if not m.steps:
            return
        if m.running():
            cur, nxt = m.session.current(), m.session.next()
        else:
            i = m.preview if m.preview is not None else (m.selected if m.selected is not None
                                                         else 0)
            cur, nxt = m.steps[i], m.steps[(i + 1) % len(m.steps)]
        x, y, w, h = ART_NOW
        t.put(img, "TERAZ", (x, y - 26), size=12, color=T.MUTED, weight="semibold")
        t.put(img, short(cur), (x + w, y - 32), size=22, color=T.TEXT, anchor="rt", weight="bold")
        x2, y2, w2, h2 = ART_NEXT
        t.put(img, "NASTĘPNY", (x2, y2 - 24), size=12, color=T.MUTED, weight="semibold")
        t.put(img, short(nxt), (x2 + w2, y2 - 30), size=17, color=T.MUTED, anchor="rt",
              weight="bold")
        if m.hints:
            draw_chord_diagram(img, CHORDS_BY_NAME[cur], x, y, w, h, t)
            draw_chord_diagram(img, CHORDS_BY_NAME[nxt], x2, y2, w2, h2, t)
            T.dim(img, x2 - 4, y2 - 4, x2 + w2 + 4, y2 + h2 + 20, T.CARD, 0.45)
        else:
            # z pamięci: tylko nazwa chwytu, bez diagramu
            for (a, b, ww, hh), name, size, main in (((x, y, w, h), cur, 64, True),
                                                     ((x2, y2, w2, h2), nxt, 36, False)):
                T.rrect(img, a, b, a + ww, b + hh, 18, T.LIGHT)
                t.put(img, short(name), (a + ww // 2, b + hh // 2 - 10), size=size,
                      color=T.TEXT if main else T.MUTED, anchor="mm", weight="bold")
                T.icon_eye(img, a + ww // 2, b + hh - 30, 9, T.FAINT, 2, slashed=True,
                           bg=T.LIGHT)
        T.icon_chevron(img, (x + w + x2) // 2, y + h // 2, 8, "right", T.MUTED, 3)
        if m.preview is not None:
            t.put(img, "odsłuch – posłuchaj, jak brzmi układ", (x, y + h + 4), size=11,
                  color=T.ACCENT, weight="semibold")

    def _draw_panel(self, img, m: BuilderModel, now: float) -> None:
        t = self.text
        x0, y0, x1, y1 = PANEL
        cx = (x0 + x1) // 2
        T.rrect(img, x0, y0, x1, y1, 22, T.LIGHT)
        s = m.session
        if not m.running():
            t.put(img, "Jak to działa", (x0 + 22, y0 + 18), size=16, color=T.TEXT, weight="bold")
            txt = ("Ułóż swoje ćwiczenie: klikaj chwyty w pigułkach – dopisują się po kolei. "
                   "Posłuchaj zagra je z głośników, Start – ćwiczysz w pętli. Zapisz, a "
                   "znajdziesz je na liście w części TWOJE. Oko schowa diagramy.")
            y = y0 + 50
            for line in C.wrap_px(t, txt, x1 - x0 - 44, 13)[:5]:
                t.put(img, line, (x0 + 22, y), size=13, color=T.MUTED)
                y += 19
            if len(m.steps) >= MAX_STEPS:
                t.put(img, f"Układ jest pełny ({MAX_STEPS} chwytów).", (x0 + 22, y + 6),
                      size=12, color=T.WARN, weight="medium")
            return
        if s.state == "paused":
            t.put(img, "Pauza", (cx, y0 + 24), size=15, color=T.MUTED, anchor="mt")
            t.put(img, short(s.current()), (cx, y0 + 52), size=56, color=T.TEXT, anchor="mt",
                  weight="bold")
            t.put(img, f"zatrzymane na chwycie {s.index() + 1} / {len(s.steps)}",
                  (cx, y0 + 128), size=13, color=T.MUTED, anchor="mt")
            ly = y0 + 168                                  # legenda piktogramów z góry
            a, b = "od początku", "dalej od tego chwytu"
            wa = t.size(a, 13, weight="medium")[0]
            wb = t.size(b, 13, weight="medium")[0]
            x = cx - (wa + wb + 92) / 2
            T.icon_to_start(img, x + 8, ly, 6, T.TEXT)
            t.put(img, a, (x + 22, ly), size=13, color=T.TEXT, anchor="lm", weight="medium")
            x += 22 + wa + 26
            T.icon_play(img, x + 8, ly, 6, T.TEXT)
            t.put(img, b, (x + 22, ly), size=13, color=T.TEXT, anchor="lm", weight="medium")
            t.put(img, "Spacja – dalej", (cx, y1 - 22), size=12, color=T.FAINT, anchor="mt")
            return
        if s.state == "countdown":
            left = s.countdown_left(now)
            t.put(img, "Odliczanie", (cx, y0 + 24), size=15, color=T.MUTED, anchor="mt")
            t.put(img, str(left or 1), (cx, y0 + 56), size=90, color=T.TEXT, anchor="mt",
                  weight="bold")
            t.put(img, f"przygotuj {short(s.current())}", (cx, y0 + 176), size=14,
                  color=T.MUTED, anchor="mt")
            return
        t.put(img, f"pętla {s.loops + 1}", (x0 + 22, y0 + 18), size=14, color=T.MUTED,
              weight="semibold")
        t.put(img, f"chwyt {s.index() + 1} / {len(s.steps)}", (x1 - 22, y0 + 18), size=14,
              color=T.MUTED, anchor="rt", weight="semibold")
        t.put(img, "Graj", (cx, y0 + 46), size=15, color=T.MUTED, anchor="mt")
        t.put(img, short(s.current()), (cx, y0 + 66), size=56, color=T.TEXT, anchor="mt",
              weight="bold")
        if m.mode == 0:
            avg = s.avg_change
            info = f"średnia zmiana {C.fmt_s(avg)}" if avg else "zmieniaj w swoim tempie"
        else:
            # kropki uderzeń w takcie
            bp = s.beat_pos(now)
            beat = int(bp % s.beats) if bp >= 0 else -1
            for k in range(s.beats):
                bx = cx + (k - (s.beats - 1) / 2) * 26
                C.circle(img, (bx, y0 + 146), 8 if k == beat else 6,
                         T.INK if k == beat else T.TRACK)
            acc = s.accuracy()
            info = f"trafione takty {acc:.0%}" if acc is not None else f"{s.bpm} BPM"
        t.put(img, info, (cx, y0 + 166), size=13, color=T.MUTED, anchor="mt")
        if not m.hints:
            t.put(img, "podpowiedzi schowane – grasz z pamięci", (cx, y0 + 190), size=12,
                  color=T.ACCENT, anchor="mt", weight="medium")
        t.put(img, "Spacja – pauza", (cx, y1 - 22), size=12, color=T.FAINT, anchor="mt")
