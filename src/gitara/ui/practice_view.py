"""Sekcja „Ćwiczenia": zmiany chwytów na czas albo z metronomem."""

from __future__ import annotations

import math
import time
from dataclasses import dataclass, field

import numpy as np

from ..audio import AudioState
from ..chords_db import (CHORDS, CHORDS_BY_NAME, get_mode, is_visible, short_name,
                         visible_chords, visible_levels)
from ..feedback import Feedback
from ..practice import (BARRE, EXERCISES, LEVEL_POOLS, RANDOM_ALL, RANDOM_COUNT, RANDOM_POOL,
                        RANDOM_PRESETS, TRANSITION_MAX, ChangeDrill, Exercise, MetronomeDrill,
                        pool_ok)
from ..progress import Progress
from . import common as C
from . import theme as T
from . import chord_list as CL
from .chord_diagram import draw_chord_diagram
from .text import TextRenderer

ROW_Y0, ROW_H = 96, 38
LIST_TOP, LIST_BOTTOM = ROW_Y0, 634            # przewijana lista ćwiczeń
BTN_NEW_TR = (34, 644, 316, 688)               # „+ Nowe ćwiczenie" (pod listą)
HEAD_H = 30                                    # nagłówek sekcji listy (GOTOWE / TWOJE)
SEG_MODE = (380, 150, 650, 192)
BPM_MINUS = (684, 171)
BPM_PLUS = (812, 171)
SEG_BEATS = (848, 150, 1010, 192)
BTN_START = (1076, 146, 1232, 196)
BTN_EYE = (1020, 148, 1066, 194)               # oko: pokaż / schowaj podpowiedzi (diagramy)
ART_NOW = (380, 252, 250, 296)
ART_NEXT = (684, 300, 170, 210)
PANEL = (888, 222, 1232, 596)
MODES = ["Zmiany na czas", "Z metronomem"]
CHIP_COLS, CHIP_H, CHIP_GAP = 5, 26, 6
SEG_LEVEL = (PANEL[0] + 22, PANEL[1] + 50, PANEL[2] - 64, PANEL[1] + 78)   # poziomy w filtrze
F_SEARCH_BTN = (PANEL[2] - 56, PANEL[1] + 47, PANEL[2] - 22, PANEL[1] + 81)  # lupa w filtrze
F_SEARCH_FIELD = (PANEL[0] + 22, PANEL[1] + 47, PANEL[2] - 22, PANEL[1] + 81)
F_RESET_BTN = (PANEL[2] - 112, PANEL[1] + 12, PANEL[2] - 22, PANEL[1] + 40)  # „Resetuj"
LEVEL_TABS = ["Podstawowe", "Średnie", "Pro"]
CHIPS_Y = PANEL[1] + 88                       # filtr chwytów (Losowe chwyty)
CHIP_ROWS = 5
PRESETS_Y = CHIPS_Y + CHIP_ROWS * (CHIP_H + CHIP_GAP) + 4


def chip_label(name: str) -> str:
    return name.replace(" (łatwy)", " łatwy").replace(" (barré)", " bar.")


def level_tabs() -> list[int]:
    """Zakładki poziomów w pigułkach – tylko te z widocznymi chwytami. W trybie
    „Pierwsze kroki" bez zakładek (wszystkie 14 chwytów naraz)."""
    return [] if get_mode() == 0 else visible_levels()


def tab_level(level: int) -> int:
    """Poziom do pokazania (gdy zapamiętany jest niewidoczny – pierwszy widoczny)."""
    tabs = level_tabs()
    return level if (not tabs or level in tabs) else tabs[0]


def chip_names(level: int = 0, search: str | None = None) -> list[str]:
    """Chwyty w pigułkach: jeden poziom albo wyniki wyszukiwania (tylko widoczne w trybie)."""
    if search is not None and search.strip():
        return [CHORDS[i].name for i in CL.search_results(search)]
    if get_mode() == 0:
        return [c.name for c in visible_chords()]
    return [c for c in LEVEL_POOLS[tab_level(level)] if is_visible(c)]


def chip_rects(level: int = 0, search: str | None = None
               ) -> list[tuple[str, tuple[int, int, int, int]]]:
    """Pigułki z chwytami do filtra (5 w rzędzie)."""
    x0, _, x1, _ = PANEL
    w = (x1 - x0 - 44 - CHIP_GAP * (CHIP_COLS - 1)) // CHIP_COLS
    out = []
    for i, name in enumerate(chip_names(level, search)[:CHIP_COLS * CHIP_ROWS]):
        r, c = divmod(i, CHIP_COLS)
        cx = x0 + 22 + c * (w + CHIP_GAP)
        cy = CHIPS_Y + r * (CHIP_H + CHIP_GAP)
        out.append((name, (cx, cy, cx + w, cy + CHIP_H)))
    return out


def preset_rects() -> list[tuple[str, tuple[int, int, int, int]]]:
    x0, _, x1, _ = PANEL
    names = list(RANDOM_PRESETS)
    w = (x1 - x0 - 44 - CHIP_GAP * (len(names) - 1)) // len(names)
    return [(n, (x0 + 22 + i * (w + CHIP_GAP), PRESETS_Y,
                 x0 + 22 + i * (w + CHIP_GAP) + w, PRESETS_Y + 28)) for i, n in enumerate(names)]


@dataclass
class PracticeModel:
    ex_idx: int
    mode: int                       # 0 = zmiany na czas, 1 = z metronomem
    bpm: int
    beats: int                      # 4 albo 2 uderzenia na akord
    drill: ChangeDrill | MetronomeDrill | None
    record: bool = False            # ostatni wynik to rekord
    beat_pos: float = 0.0           # pozycja metronomu (uderzenia od pierwszego taktu)
    custom: Exercise | None = None  # „Losowe chwyty": wylosowana kolejność na następny start
    hints: bool = True              # False = diagramy schowane (gra z pamięci)
    pool: tuple = RANDOM_POOL       # „Losowe chwyty": z jakich chwytów losować (filtr)
    filter_level: int = 0           # który poziom chwytów widać w filtrze
    search: str | None = None       # lupa w filtrze (None = schowana)
    own: "OwnList" = None           # Twoje ćwiczenia (zapisane układy) – ustawia aplikacja
    scroll: float = 0.0             # przewinięcie listy ćwiczeń
    pending_delete: str | None = None   # × przy własnym przejściu – czeka na 2. kliknięcie
    reset_pending: bool = False     # „wyzeruj wyniki" – czeka na 2. kliknięcie
    pool_warn: float = 0.0          # do kiedy pokazać „zostaw co najmniej 2 chwyty"

    def exercise(self) -> Exercise:
        ex = EXERCISES[self.ex_idx]
        if ex.random and self.custom is not None:
            return self.custom
        return ex


@dataclass
class OwnList:
    """Twoje ćwiczenia w liście (z zakładki budowania układów)."""
    names: list = field(default_factory=list)      # nazwy zapisanych układów
    subs: list = field(default_factory=list)       # podpisy (np. „C G Am F • w kółko")
    unsaved: bool = False           # jest niezapisany układ w edytorze
    sel: object = None              # zaznaczone w edytorze: numer układu albo "new"; None = nie
    pending_delete: int | None = None


def list_entries(own: "OwnList | None") -> list[tuple]:
    """Wiersze listy: ("ex", i) ćwiczenia, ("head", tytuł), ("own", nr), ("new", None),
    ("empty", None). Zwraca [(rodzaj, wartość, y w treści, wysokość, numer)]."""
    own = own or OwnList()
    out, y = [], 0.0

    def add(kind, val, h, num=0):
        nonlocal y
        out.append((kind, val, y, h, num))
        y += h

    n_ex = len(EXERCISES)
    for i in range(n_ex):
        if i == 0 and EXERCISES[0].random:
            add("ex", 0, ROW_H)
            add("head", "GOTOWE", HEAD_H)
            continue
        add("ex", i, ROW_H, i)
    add("head", "TWOJE", HEAD_H)
    for k in range(len(own.names)):
        add("own", k, ROW_H, k + 1)
    if own.unsaved:
        add("new", None, ROW_H)
    if not own.names and not own.unsaved:
        add("empty", None, ROW_H)
    return out


def list_height(own: "OwnList | None") -> float:
    e = list_entries(own)[-1]
    return e[2] + e[3] + 6


def _ex_del_rect(ry: float) -> tuple:
    x1 = C.LIST_CARD[2]
    return (x1 - 50, ry + 8, x1 - 18, ry + ROW_H - 8)


def _ex_edit_rect(ry: float) -> tuple:
    x1 = C.LIST_CARD[2]
    return (x1 - 86, ry + 8, x1 - 54, ry + ROW_H - 8)


class PracticeView:
    def __init__(self, text: TextRenderer):
        self.text = text
        self._key = None
        self._layer = None
        self.seg_mode_rects: list = []
        self.seg_beats_rects: list = []
        self.strip = C.ScrollStrip()            # lista ćwiczeń (płynne przewijanie)

    # ------------------------------------------------------------ klikanie
    def hit(self, x: int, y: int, m: PracticeModel) -> C.Hit | None:
        lx0, _, lx1, _ = C.LIST_CARD
        running = m.drill is not None and m.drill.state not in ("idle", "done")
        if C.inside(x, y, C.RESET_LINK):
            return C.Hit("reset_results")
        h = self.hit_list(x, y, m, running)
        if h is not None or x <= lx1:
            return h
        if EXERCISES[m.ex_idx].random and not running:
            if m.search is not None:
                fx0, fy0, fx1, fy1 = F_SEARCH_FIELD
                if C.inside(x, y, (fx1 - 36, fy0, fx1, fy1)):
                    return C.Hit("search_close")
                if C.inside(x, y, F_SEARCH_FIELD):
                    return C.Hit("noop")
            else:
                if C.inside(x, y, F_SEARCH_BTN):
                    return C.Hit("search_open")
                tabs = level_tabs()
                for i, r in enumerate(C.seg_rects(SEG_LEVEL, len(tabs)) if tabs else []):
                    if C.inside(x, y, r):
                        return C.Hit("pool_level", tabs[i])
            if C.inside(x, y, F_RESET_BTN):
                return C.Hit("pool_reset")
            for name, r in chip_rects(m.filter_level, m.search):
                if C.inside(x, y, r):
                    return C.Hit("pool", name)
            for name, r in preset_rects():
                if C.inside(x, y, r):
                    return C.Hit("pool_preset", name)
        for i, r in enumerate(self.seg_mode_rects):
            if C.inside(x, y, r):
                return C.Hit("mode", i)
        if m.mode == 1:
            for i, r in enumerate(self.seg_beats_rects):
                if C.inside(x, y, r):
                    return C.Hit("beats", (4, 2)[i])
            for (cx, cy), d in ((BPM_MINUS, -5), (BPM_PLUS, 5)):
                if (x - cx) ** 2 + (y - cy) ** 2 <= 22 ** 2:
                    return C.Hit("bpm", d)
        if C.inside(x, y, BTN_START):
            return C.Hit("start")
        if C.inside(x, y, BTN_EYE):
            return C.Hit("hints")
        return None

    def hit_list(self, x: int, y: int, m: PracticeModel, running: bool = False
                 ) -> C.Hit | None:
        """Lewa karta: ćwiczenia (gotowe i Twoje) – wspólna dla obu widoków ćwiczeń."""
        lx0, _, lx1, _ = C.LIST_CARD
        if C.inside(x, y, C.RESET_LINK):
            return C.Hit("reset_results")
        if C.inside(x, y, BTN_NEW_TR) and not running:
            return C.Hit("own_new")
        if not (lx0 + 10 <= x <= lx1 - 10 and LIST_TOP <= y < LIST_BOTTOM):
            return None
        cy = y - LIST_TOP + m.scroll
        own = m.own or OwnList()
        for kind, val, ey, eh, _ in list_entries(own):
            if not ey <= cy < ey + eh:
                continue
            ry = LIST_TOP + ey - m.scroll
            if kind == "ex":
                return C.Hit("select", val)
            if kind == "own":
                if own.sel == val and not running:
                    if C.inside(x, y, _ex_del_rect(ry)):
                        return C.Hit("own_delete", val)
                    if C.inside(x, y, _ex_edit_rect(ry)):
                        return C.Hit("own_rename", val)
                return C.Hit("own_select", val)
            if kind in ("new", "empty"):
                return C.Hit("own_open_new" if kind == "new" else "own_new")
            return None
        return None

    # ------------------------------------------------------------ rysowanie
    def render(self, m: PracticeModel, st: AudioState, fb: Feedback, progress: Progress,
               levels: list[float]) -> np.ndarray:
        running = m.drill is not None and m.drill.state not in ("idle", "done")
        now = time.monotonic()
        n_res = sum(1 for s in progress.sessions if not s.wyzerowana)
        key = (m.ex_idx, m.mode, m.bpm, m.beats, running, len(progress.sessions), n_res,
               m.exercise().chords, m.pool, m.hints, m.filter_level, m.reset_pending, get_mode(),
               len(EXERCISES), m.search,
               (tuple((m.own or OwnList()).names), (m.own or OwnList()).unsaved))
        if key != self._key or self._layer is None:
            img = C.base_two_cards().copy()
            self._draw_list(img, m, progress, running)
            self._draw_header(img, m, progress, running)
            self._key, self._layer = key, img
        img = self._layer.copy()
        self._draw_rows(img, m, progress, running)
        self.list_eq(img, m, levels, now)

        self._draw_stage(img, m, now)
        self._draw_panel(img, m, progress, now)
        if m.search is not None and m.exercise().random and not running:
            CL.draw_search_field(img, self.text, F_SEARCH_FIELD, m.search, now, size=13)
        title = None
        if running:
            target = self._target(m, now)[0]
            title = f"Graj: {target}" if fb.state != "good" else f"Brzmi dobrze! To jest {target}"
        C.heard_bar(img, self.text, fb, st, levels, title=title)
        return img

    def _draw_list(self, img, m: PracticeModel, progress: Progress, running: bool) -> None:
        t = self.text
        own = m.own or OwnList()
        meta = f"{len(EXERCISES)} gotowych" + (f"  •  Twoje {len(own.names)}" if own.names
                                                else "  •  zmiany chwytów")
        C.list_header(img, t, "Ćwiczenia", meta)
        if progress.has_results(("zmiany", "metronom")):
            C.reset_link(img, t, m.reset_pending)
        C.pill(img, t, BTN_NEW_TR, "Nowe ćwiczenie",
               icon=lambda im, cx, cy, c: _plus(im, cx, cy, c),
               primary=own.sel == "new", size=14)

    def list_eq(self, img, m: PracticeModel, levels, now: float) -> None:
        """Animowany „equalizer" przy zaznaczonym wierszu (ćwiczenie albo Twoje)."""
        own = m.own or OwnList()
        want = (("own", own.sel) if isinstance(own.sel, int) else ("new", None)
                if own.sel == "new" else ("ex", m.ex_idx))
        for kind, val, ey, eh, _ in list_entries(own):
            if (kind, val) == want:
                y = LIST_TOP + ey - m.scroll
                if LIST_TOP <= y and y + eh <= LIST_BOTTOM:
                    C.list_eq(img, y, eh, levels, now)
                return

    def _draw_rows(self, img, m: PracticeModel, progress: Progress, running: bool) -> None:
        """Wiersze listy przez „taśmę" (płynne przewijanie)."""
        t = self.text
        own = m.own or OwnList()
        bests = tuple(progress.best_avg(ex.id) for ex in EXERCISES)
        in_own = own.sel is not None
        key = (tuple(e.id for e in EXERCISES), m.ex_idx, bests, running, tuple(own.names),
               tuple(own.subs), own.unsaved, own.sel, own.pending_delete)
        ents = list_entries(own)
        x0, _, x1, _ = C.LIST_CARD

        def draw_all(rows) -> None:
            for kind, val, y, h, num in ents:
                if kind == "head":
                    t.put(rows, val, (x0 + 26, y + HEAD_H - 10), size=11, color=T.MUTED,
                          anchor="lm", weight="bold")
                    T.dotted_underline(rows, x0 + 26, x1 - 26, y + HEAD_H - 1, T.TRACK)
                elif kind == "ex":
                    ex = EXERCISES[val]
                    best = bests[val]
                    right = C.fmt_s(best, 1) if best else ""
                    sel = val == m.ex_idx and not in_own
                    if ex.random:                   # na samej górze: losowe chwyty (ikonka)
                        C.list_row(rows, t, y, ROW_H, None, ex.title,
                                   f"{RANDOM_COUNT} chwytów  •  co raz inne", sel, right=right,
                                   two_lines=True)
                        if not sel:
                            T.icon_shuffle(rows, x0 + 33, y + ROW_H / 2, 9, T.ACCENT, 2)
                        continue
                    C.list_row(rows, t, y, ROW_H, num, ex.title, ex.level, sel, right=right,
                               two_lines=True)
                elif kind == "own":
                    sel = own.sel == val
                    show_btns = sel and not running
                    C.list_row(rows, t, y, ROW_H, num, own.names[val], own.subs[val], sel,
                               two_lines=True)
                    if show_btns:                   # ✎ nazwa  •  × usuń (2 kliknięcia)
                        a, b, c, e = _ex_edit_rect(y)
                        T.icon_pencil(rows, (a + c) / 2, (b + e) / 2, 6, T.MUTED, 1)
                        a, b, c, e = _ex_del_rect(y)
                        if own.pending_delete == val:
                            T.rrect(rows, a - 26, b, c, e, 10, T.BAD_BG)
                            t.put(rows, "Usuń?", ((a - 26 + c) // 2, (b + e) // 2), size=11,
                                  color=T.BAD, anchor="mm", weight="bold")
                        else:
                            T.icon_close(rows, (a + c) / 2, (b + e) / 2, 5, T.MUTED, 2)
                elif kind == "new":
                    C.list_row(rows, t, y, ROW_H, None, "Nowe ćwiczenie", "niezapisane",
                               own.sel == "new", two_lines=True)
                    if own.sel != "new":
                        _plus(rows, x0 + 33, y + ROW_H / 2, T.ACCENT)
                elif kind == "empty":
                    t.put(rows, "Ułóż własny ciąg chwytów –", (x0 + 26, y + 10), size=12,
                          color=T.FAINT)
                    t.put(rows, "przycisk „Nowe ćwiczenie” na dole", (x0 + 26, y + 26),
                          size=12, color=T.FAINT)

        h = list_height(own)
        self.strip.ensure(key, h, draw_all)
        self.strip.blit(img, x0, LIST_TOP, LIST_BOTTOM, m.scroll)
        C.scrollbar(img, x1 - 6, LIST_TOP, LIST_BOTTOM, h, m.scroll)

    def _draw_header(self, img, m: PracticeModel, progress: Progress, running: bool) -> None:
        t = self.text
        ex = m.exercise()
        best = progress.best_avg(ex.id)
        meta = f"Ćwiczenie  •  {ex.level}"
        if best:
            meta += f"  •  rekord {C.fmt_s(best)}"
        bpm_best = progress.best_bpm(ex.id)
        if bpm_best:
            meta += f"  •  najszybciej {bpm_best} BPM"
        t.put(img, meta, (380, 38), size=14, color=T.MUTED, weight="medium")
        t.put(img, ex.title, (377, 56), size=44, color=T.TEXT, weight="bold")
        t.put(img, ex.desc, (380, 114), size=14, color=T.MUTED)
        self.seg_mode_rects = C.segmented(img, t, SEG_MODE, MODES, m.mode)
        if m.mode == 1:
            C.round_button(img, BPM_MINUS, 18, "minus")
            C.round_button(img, BPM_PLUS, 18, "plus")
            t.put(img, f"{m.bpm} BPM", ((BPM_MINUS[0] + BPM_PLUS[0]) // 2, 171), size=17,
                  color=T.TEXT, anchor="mm", weight="semibold")
            self.seg_beats_rects = C.segmented(img, t, SEG_BEATS, ["co 4", "co 2"],
                                               0 if m.beats == 4 else 1, size=13)
        else:
            self.seg_beats_rects = []
            t.put(img, (f"{RANDOM_COUNT} losowych chwytów" if ex.random else "10 zmian")
                  + "  •  zegar od pokazania akordu", (672, 171), size=13,
                  color=T.MUTED, anchor="lm")
        # oko: podpowiedzi widoczne / schowane (jak w zakładce Własne)
        x0, y0, x1, y1 = BTN_EYE
        T.rrect(img, x0, y0, x1, y1, 16, T.LIGHT if m.hints else T.INK)
        T.icon_eye(img, (x0 + x1) / 2, (y0 + y1) / 2, 11, T.TEXT if m.hints else T.ON_INK, 2,
                   slashed=not m.hints, bg=T.LIGHT if m.hints else T.INK)
        if running:
            C.pill(img, t, BTN_START, "Stop", icon=lambda im, cx, cy, c: T.icon_stop(im, cx, cy, 6, c),
                   primary=False)
        else:
            C.pill(img, t, BTN_START, "Start", icon=lambda im, cx, cy, c: T.icon_play(im, cx, cy, 8, c))

    # --- środek: akord teraz / następny
    def _target(self, m: PracticeModel, now: float) -> tuple[str, str]:
        ex = m.exercise()
        d = m.drill
        if isinstance(d, ChangeDrill) and d.state in ("first", "running"):
            return d.target, d.next_chord
        if isinstance(d, MetronomeDrill) and d.state in ("countdown", "running"):
            bar = max(0, d.bar_at(now))
            return d.chord_for_bar(bar), d.chord_for_bar(bar + 1)
        return ex.chords[0], ex.chords[1 % len(ex.chords)]

    def _draw_stage(self, img, m: PracticeModel, now: float) -> None:
        t = self.text
        cur, nxt = self._target(m, now)
        t.put(img, "TERAZ", (ART_NOW[0], 222), size=12, color=T.MUTED, weight="semibold")
        x, y, w, h = ART_NOW
        flash = False
        d = m.drill
        if isinstance(d, ChangeDrill) and now - d.last_result_at < 0.35 and d.times \
                and d.times[-1] is not None:
            flash = True
        if flash:
            T.rrect(img, x - 6, y - 6, x + w + 6, y + h + 6, 30, T.GOOD)
        x2, y2, w2, h2 = ART_NEXT
        if m.hints:
            draw_chord_diagram(img, CHORDS_BY_NAME[cur], x, y, w, h, t)
        else:
            _memory_card(img, t, (x, y, w, h), cur, 72, True)
        t.put(img, cur, (x + w, 214), size=22, color=T.TEXT, anchor="rt", weight="bold")
        # następny (przygaszony)
        t.put(img, "NASTĘPNY", (ART_NEXT[0], 276), size=12, color=T.MUTED, weight="semibold")
        # (nazwa następnego akordu jest w tej samej linii, po prawej)
        if m.hints:
            draw_chord_diagram(img, CHORDS_BY_NAME[nxt], x2, y2, w2, h2, t)
            T.dim(img, x2 - 4, y2 - 4, x2 + w2 + 4, y2 + h2 + 20, T.CARD, 0.45)
        else:
            _memory_card(img, t, (x2, y2, w2, h2), nxt, 40, False)
        t.put(img, nxt, (x2 + w2, 270), size=18, color=T.MUTED, anchor="rt", weight="bold")
        T.icon_chevron(img, 657, y + h // 2, 9, "right", T.MUTED, 3)

    # --- prawy panel: zegar / metronom / wyniki
    def _draw_panel(self, img, m: PracticeModel, progress: Progress, now: float) -> None:
        t = self.text
        x0, y0, x1, y1 = PANEL
        T.rrect(img, x0, y0, x1, y1, 22, T.LIGHT)
        cx = (x0 + x1) // 2
        d = m.drill
        if d is None or d.state == "idle":
            self._panel_idle(img, m, progress)
        elif isinstance(d, ChangeDrill):
            self._panel_change(img, d, m, now, cx)
        else:
            self._panel_metronome(img, d, m, now, cx)

    def _panel_filter(self, img, m: PracticeModel, progress: Progress) -> None:
        """Losowe chwyty: wybór, z jakich chwytów losować + ostatnie wyniki."""
        t = self.text
        x0, y0, x1, _ = PANEL
        t.put(img, "Losuj z chwytów", (x0 + 22, y0 + 18), size=17, color=T.TEXT, weight="bold")
        vis = [c.name for c in visible_chords()]
        sel = {c for c in m.pool if is_visible(c)}
        t.put(img, f"{len(sel)} z {len(vis)}", (F_RESET_BTN[0] - 10, y0 + 26), size=13,
              color=T.MUTED, anchor="rm", weight="semibold")
        a, b, c, d = F_RESET_BTN                   # „Resetuj" = odznacz wszystkie
        on = bool(sel)
        T.rrect(img, a, b, c, d, (d - b) / 2, T.LIGHT if on else T.CARD_2)
        T.icon_close(img, a + 17, (b + d) / 2, 3.5, T.TEXT if on else T.FAINT, 1.6)
        t.put(img, "Resetuj", (a + 29, (b + d) / 2), size=12, color=T.TEXT if on else T.FAINT,
              anchor="lm", weight="semibold")
        tabs = level_tabs()
        labels = []
        for k in tabs:
            n = sum(1 for c in LEVEL_POOLS[k] if c in sel)
            labels.append(f"{LEVEL_TABS[k]} {n}" if n else LEVEL_TABS[k])
        if m.search is None:                       # pole wyszukiwania rysujemy co klatkę
            if tabs:
                C.segmented(img, t, SEG_LEVEL, labels, tabs.index(tab_level(m.filter_level)),
                            size=12)
            else:
                t.put(img, "Pierwsze kroki – kliknij, z czego losować", (x0 + 22, y0 + 64),
                      size=12, color=T.MUTED, anchor="lm", weight="medium")
            CL.draw_search_button(img, F_SEARCH_BTN)
        chips = chip_rects(m.filter_level, m.search)
        if m.search is not None and m.search.strip() and not chips:
            t.put(img, "Nie ma takiego chwytu", (x0 + 22, CHIPS_Y + 6), size=13, color=T.MUTED)
        for name, (a, b, c, d) in chips:
            on = name in sel
            T.rrect(img, a, b, c, d, CHIP_H // 2, T.INK if on else T.TRACK)
            label = t.fit(chip_label(name), c - a - 6, 12, "semibold")
            t.put(img, label, ((a + c) // 2, (b + d) // 2), size=12,
                  color=T.ON_INK if on else T.MUTED, anchor="mm",
                  weight="semibold" if on else "medium")
            if name in BARRE:                      # mała kropka = chwyt z barré (trudniejszy)
                C.circle(img, (c - 7, b + 6), 2, T.WARN)
        for name, (a, b, c, d) in preset_rects():
            active = {c for c in RANDOM_PRESETS[name] if is_visible(c)} == sel
            T.rrect(img, a, b, c, d, 14, T.CARD_2 if not active else T.LINE)
            if active:
                T.rrect_outline(img, a, b, c, d, 14, T.FAINT, 1)
            t.put(img, name, ((a + c) // 2, (b + d) // 2), size=12,
                  color=T.TEXT if active else T.MUTED, anchor="mm", weight="semibold")
        y = PRESETS_Y + 40
        if not sel:
            txt, col = ("Nic nie jest zaznaczone – kliknij chwyty, z których mam losować "
                        "(co najmniej 2 różne, np. C i G)."), T.WARN
        elif not pool_ok(tuple(sel)):
            txt, col = "Zaznacz co najmniej 2 wyraźnie różne chwyty (np. C i G) – inaczej " \
                       "nie ma czego losować.", T.BAD
        else:
            txt, col = (f"Kliknij chwyt, żeby go dodać albo usunąć. Losuję {RANDOM_COUNT} "
                        f"z zaznaczonych (żółta kropka = barré).", T.MUTED)
        for line in C.wrap_px(t, txt, x1 - x0 - 44, 12)[:2]:
            t.put(img, line, (x0 + 22, y), size=12, color=col)
            y += 17
        sessions = progress.sessions_for(m.exercise().id, "zmiany" if m.mode == 0 else "metronom")
        if sessions:
            s = sessions[-1]
            val = (f"średnio {C.fmt_s(s.avg_change)}  •  najlepsza {C.fmt_s(s.best_change)}"
                   if m.mode == 0 else f"{s.hits}/{s.total} taktów  •  {s.bpm} BPM")
            t.put(img, f"Ostatnio: {val}", (x0 + 22, y + 8), size=12, color=T.TEXT,
                  weight="medium")

    def _panel_idle(self, img, m: PracticeModel, progress: Progress) -> None:
        t = self.text
        x0, y0, x1, _ = PANEL
        if m.exercise().random:
            self._panel_filter(img, m, progress)
            return
        t.put(img, "Jak to działa", (x0 + 22, y0 + 20), size=17, color=T.TEXT, weight="bold")
        if m.mode == 0:
            txt = ("Naciśnij Start (albo spację). Po odliczaniu złap pierwszy akord. "
                   "Gdy program go usłyszy, od razu pokaże następny – zmieniaj jak najszybciej. "
                   "Mierzymy czas każdej z 10 zmian.")
        else:
            txt = ("Metronom stuka równo. Co takt (4 albo 2 uderzenia) zmieniasz akord – "
                   "najlepiej dokładnie na „raz”. Program sprawdza, czy w każdym takcie zagrałeś "
                   "właściwy akord i jak szybko. Tempo zmieniasz przyciskami − i +.")
        if m.exercise().random:
            txt = (f"Program losuje {RANDOM_COUNT} chwytów – za każdym razem inną kolejność "
                   "(widzisz już pierwsze dwa). " + ("Złap pierwszy, a potem zmieniaj jak "
                   "najszybciej. Po 10. chwycie ćwiczenie się kończy." if m.mode == 0 else
                   f"Co takt nowy chwyt, razem {RANDOM_COUNT} taktów – potem koniec."))
        y = y0 + 54
        for line in C.wrap_px(t, txt, x1 - x0 - 44, 14):
            t.put(img, line, (x0 + 22, y), size=14, color=T.MUTED)
            y += 21
        ex = m.exercise()
        sessions = progress.sessions_for(ex.id, "zmiany" if m.mode == 0 else "metronom")
        y = max(y + 18, y0 + 250)
        t.put(img, "Twoje wyniki", (x0 + 22, y), size=15, color=T.TEXT, weight="semibold")
        y += 28
        if not sessions:
            t.put(img, "jeszcze brak – zrób pierwszą próbę", (x0 + 22, y), size=13,
                  color=T.MUTED)
            return
        for s in sessions[-3:][::-1]:
            if m.mode == 0:
                val = f"średnio {C.fmt_s(s.avg_change)}  •  najlepsza {C.fmt_s(s.best_change)}"
            else:
                val = f"{s.hits}/{s.total} taktów  •  {s.bpm} BPM"
            t.put(img, s.started[5:16].replace("T", " "), (x0 + 22, y), size=12, color=T.FAINT,
                  weight="medium")
            t.put(img, val, (x0 + 120, y), size=13, color=T.TEXT)
            y += 24

    def _panel_change(self, img, d: ChangeDrill, m: PracticeModel, now: float, cx: int) -> None:
        t = self.text
        x0, y0, x1, y1 = PANEL
        if d.state == "countdown":
            n = math.ceil(d.countdown_left(now))
            t.put(img, str(max(1, n)), (cx, y0 + 70), size=110, color=T.TEXT, anchor="mt",
                  weight="bold")
            t.put(img, f"Przygotuj się – złap {d.chord_at(0)}", (cx, y0 + 220), size=16,
                  color=T.MUTED, anchor="mt", weight="medium")
            return
        if d.state == "first":
            t.put(img, f"Złap {d.target}", (cx, y0 + 90), size=40, color=T.TEXT, anchor="mt",
                  weight="bold")
            t.put(img, "zegar ruszy, gdy usłyszę pierwszy akord", (cx, y0 + 150), size=14,
                  color=T.MUTED, anchor="mt")
            return
        if d.state == "running":
            t.put(img, "Czas zmiany", (x0 + 22, y0 + 20), size=14, color=T.MUTED,
                  weight="semibold")
            t.put(img, f"zmiana {len(d.times) + 1} / {d.n_changes}", (x1 - 22, y0 + 20),
                  size=14, color=T.MUTED, anchor="rt", weight="semibold")
            el = d.current_elapsed(now)
            col = T.TEXT if el < 2.0 else (T.WARN if el < 4.0 else T.BAD)
            t.put(img, C.fmt_s(el, 1), (cx, y0 + 52), size=64, color=col, anchor="mt",
                  weight="bold")
            self._times_chart(img, d, (x0 + 22, y0 + 160, x1 - 22, y1 - 60))
            t.put(img, f"średnia {C.fmt_s(d.avg)}   •   najlepsza {C.fmt_s(d.best)}",
                  (cx, y1 - 40), size=13, color=T.MUTED, anchor="mt", weight="medium")
            return
        # wyniki
        t.put(img, "Wynik", (x0 + 22, y0 + 20), size=15, color=T.MUTED, weight="semibold")
        if m.record:
            T.rrect(img, x1 - 140, y0 + 16, x1 - 22, y0 + 44, 14, T.GOOD_BG)
            t.put(img, "Nowy rekord!", (x1 - 81, y0 + 30), size=13, color=T.GOOD, anchor="mm",
                  weight="bold")
        t.put(img, C.fmt_s(d.avg), (cx, y0 + 52), size=60, color=T.TEXT, anchor="mt",
              weight="bold")
        t.put(img, "średni czas zmiany", (cx, y0 + 124), size=14, color=T.MUTED, anchor="mt")
        self._times_chart(img, d, (x0 + 22, y0 + 160, x1 - 22, y1 - 96))
        per_min = 60 / d.avg if d.avg else 0
        t.put(img, f"najlepsza {C.fmt_s(d.best)}  •  pudła {d.misses}  •  ≈ {per_min:.0f} zmian/min",
              (cx, y1 - 80), size=13, color=T.TEXT, anchor="mt", weight="medium")
        t.put(img, "Spacja – jeszcze raz", (cx, y1 - 46), size=13, color=T.MUTED, anchor="mt")

    def _times_chart(self, img, d: ChangeDrill, rect) -> None:
        x0, y0, x1, y1 = rect
        n = d.n_changes
        gap = 6
        bw = (x1 - x0 - gap * (n - 1)) / n
        top = max(2.5, max(d.ok_times, default=0) * 1.1)
        for i in range(n):
            bx = int(x0 + i * (bw + gap))
            bx1 = int(bx + bw)
            T.rrect(img, bx, y0, bx1, y1, 6, T.TRACK)
            if i < len(d.times):
                v = d.times[i]
                if v is None:
                    T.rrect(img, bx, y1 - 12, bx1, y1, 6, T.BAD)
                else:
                    hh = max(12, int((y1 - y0) * min(1.0, v / top)))
                    col = T.GOOD if v <= (d.best or v) + 1e-9 else T.INK
                    T.rrect(img, bx, y1 - hh, bx1, y1, 6, col)
        if d.avg:
            ay = int(y1 - (y1 - y0) * min(1.0, d.avg / top))
            for xx in range(x0, x1, 8):
                C.circle(img, (xx, ay), 1, T.ACCENT)

    def _panel_metronome(self, img, d: MetronomeDrill, m: PracticeModel, now: float,
                         cx: int) -> None:
        t = self.text
        x0, y0, x1, y1 = PANEL
        bp = d.beat_pos(now)
        if d.state == "done":
            ok = d.hits / d.bars
            t.put(img, "Wynik", (x0 + 22, y0 + 20), size=15, color=T.MUTED, weight="semibold")
            if m.record:
                T.rrect(img, x1 - 140, y0 + 16, x1 - 22, y0 + 44, 14, T.GOOD_BG)
                t.put(img, "Nowy rekord!", (x1 - 81, y0 + 30), size=13, color=T.GOOD,
                      anchor="mm", weight="bold")
            t.put(img, f"{d.hits}/{d.bars}", (cx, y0 + 52), size=60, color=T.TEXT, anchor="mt",
                  weight="bold")
            t.put(img, f"trafione takty ({ok:.0%}) przy {d.bpm} BPM", (cx, y0 + 124), size=14,
                  color=T.MUTED, anchor="mt")
            self._bar_chips(img, d, y0 + 170, cx)
            lat = d.avg_latency
            if lat is not None:
                t.put(img, f"średnio {C.fmt_s(lat)} po „raz”", (cx, y0 + 236), size=14,
                      color=T.TEXT, anchor="mt", weight="medium")
            if ok >= 0.875:
                tip = f"Świetnie! Spróbuj szybciej: {d.bpm + 5} BPM (+)"
            elif ok < 0.5:
                tip = f"Zwolnij do {max(30, d.bpm - 10)} BPM (−) i wróć do tego tempa"
            else:
                tip = "Powtórz to tempo, aż trafisz prawie wszystkie takty"
            for i, line in enumerate(C.wrap_px(t, tip, x1 - x0 - 44, 14)):
                t.put(img, line, (cx, y0 + 274 + i * 20), size=14, color=T.MUTED, anchor="mt")
            t.put(img, "Spacja – jeszcze raz", (cx, y1 - 46), size=13, color=T.MUTED, anchor="mt")
            return
        # kropki uderzeń
        beats = d.beats_per_chord
        if bp < 0:
            label = "Odliczanie"
            beat_i = int(math.floor(bp + d.count_in_beats)) % d.count_in_beats
            n_dots = d.count_in_beats
        else:
            label = f"Takt {min(d.bars, d.bar_at(now) + 1)} / {d.bars}"
            beat_i = int(math.floor(bp)) % beats
            n_dots = beats
        t.put(img, label, (x0 + 22, y0 + 20), size=14, color=T.MUTED, weight="semibold")
        t.put(img, f"{d.bpm} BPM", (x1 - 22, y0 + 20), size=14, color=T.MUTED, anchor="rt",
              weight="semibold")
        frac = bp - math.floor(bp)
        spacing = 64 if n_dots == 4 else 96
        sx = cx - spacing * (n_dots - 1) // 2
        for i in range(n_dots):
            r = 22 if i == 0 else 17
            pos = (sx + i * spacing, y0 + 110)
            if i == beat_i:
                pulse = 1.0 + 0.25 * max(0.0, 1 - frac * 4)
                C.circle(img, pos, int(r * pulse), T.INK)
                t.put(img, str(i + 1), pos, size=16, color=T.ON_INK, anchor="mm", weight="bold")
            else:
                C.circle(img, pos, r, T.TRACK)
                t.put(img, str(i + 1), pos, size=14, color=T.MUTED, anchor="mm", weight="semibold")
        if bp < 0:
            t.put(img, f"Na „raz” zagraj {d.chord_for_bar(0)}", (cx, y0 + 170), size=16,
                  color=T.TEXT, anchor="mt", weight="semibold")
        self._bar_chips(img, d, y0 + 210, cx, current=max(0, d.bar_at(now)) if bp >= 0 else -1)
        t.put(img, f"trafione {d.hits} z {len(d.results)}", (cx, y0 + 276), size=14,
              color=T.MUTED, anchor="mt", weight="medium")

    def _bar_chips(self, img, d: MetronomeDrill, y: int, cx: int, current: int = -1) -> None:
        n = d.bars
        w, gap = 30, 8
        sx = cx - (n * w + (n - 1) * gap) // 2
        for i in range(n):
            bx = sx + i * (w + gap)
            if i < len(d.results):
                ok = d.results[i] is not None
                T.rrect(img, bx, y, bx + w, y + 30, 8, T.GOOD_BG if ok else T.BAD_BG)
                if ok:
                    T.icon_check(img, bx + w // 2, y + 15, 5, T.GOOD, 2)
                else:
                    T.icon_close(img, bx + w // 2, y + 15, 5, T.BAD, 2)
            else:
                T.rrect(img, bx, y, bx + w, y + 30, 8, T.TRACK)
                if i == current:
                    T.rrect_outline(img, bx, y, bx + w, y + 30, 8, T.INK, 2)
                self.text.put(img, short_name(d.chord_for_bar(i)),
                              (bx + w // 2, y + 15), size=10,
                              color=T.MUTED, anchor="mm", weight="semibold")


def _memory_card(img, t: TextRenderer, rect, name: str, size: int, main: bool) -> None:
    """Gra z pamięci: zamiast diagramu tylko nazwa chwytu i przekreślone oko."""
    x, y, w, h = rect
    T.rrect(img, x, y, x + w, y + h, 22, T.LIGHT)
    t.put(img, short_name(name), (x + w // 2, y + h // 2 - 12), size=size,
          color=T.TEXT if main else T.MUTED, anchor="mm", weight="bold")
    T.icon_eye(img, x + w // 2, y + h - 34, 10, T.FAINT, 2, slashed=True, bg=T.LIGHT)
    if main:
        t.put(img, "z pamięci", (x + w // 2, y + h - 18), size=12, color=T.FAINT, anchor="mt",
              weight="medium")


def _plus(img, cx, cy, color) -> None:
    from . import draw as cv2
    cv2.line(img, (cx - 6, cy), (cx + 6, cy), color, 2, cv2.LINE_AA)
    cv2.line(img, (cx, cy - 6), (cx, cy + 6), color, 2, cv2.LINE_AA)
