"""Sekcja „Chwyty": lista akordów, karta chwytu z diagramem, „Jak złapać", dźwięki w mikrofonie."""

from __future__ import annotations

import time

import numpy as np

from ..audio import AudioState
from ..chords_db import (CHORDS, FINGER_NAMES, LEVELS, MODES, ChordShape, get_mode,
                         string_name, string_number, visible_chords)
from ..feedback import Feedback
from ..theory import CHORD_QUALITIES, NOTE_NAMES, TEMPLATES_BY_NAME, pl

AUTO_TITLE = "Rozpoznaj automatycznie"
from . import common as C
from . import theme as T
from . import chord_list as CL
from .chord_list import chord_subtitle  # noqa: F401  (używane też przez inne widoki)
from .chord_diagram import draw_chord_diagram
from .text import TextRenderer

ROW_Y0, ROW_H = 94, 34          # wiersz 0 = „Rozpoznaj automatycznie", potem chwyty
LIST_TOP, LIST_BOTTOM = 132, 692  # przewijana lista chwytów (z nagłówkami poziomów)
LEVEL_ADJ = ("podstawowy", "średniozaawansowany", "profesjonalny")
RESET_DONE = (196, 64, 316, 92)
SEARCH_BTN = (272, 28, 308, 64)  # lupa w nagłówku listy
SEARCH_FIELD = (34, 26, 312, 62)  # pole wyszukiwania (zamiast tytułu „Chwyty")   # link „wyzeruj" przy „zaliczone N" (nagłówek listy)
ART = (380, 42, 290, 320)
HX = 704
BTN_LISTEN = (HX, 300, HX + 166, 350)
BTN_SHUFFLE = (HX + 178, 300, HX + 352, 350)
BTN_PRACTICE = (HX + 364, 300, HX + 528, 350)
BTN_PREV = (1160, 36, 1196, 72)
BTN_NEXT = (1206, 36, 1242, 72)


class ChordsView:
    def __init__(self, text: TextRenderer):
        self.text = text
        self._key = None
        self._layer: np.ndarray | None = None
        self.strip = C.ScrollStrip()

    def hit(self, x: int, y: int, scroll: float = 0.0, done: int = 0,
            search: str | None = None) -> C.Hit | None:
        lx0, _, lx1, _ = C.LIST_CARD
        if search is not None:
            if C.inside(x, y, (SEARCH_FIELD[2] - 40, SEARCH_FIELD[1], SEARCH_FIELD[2],
                               SEARCH_FIELD[3])):
                return C.Hit("search_close")
            if C.inside(x, y, SEARCH_FIELD):
                return C.Hit("noop")
        elif C.inside(x, y, SEARCH_BTN):
            return C.Hit("search_open")
        if done and search is None and C.inside(x, y, RESET_DONE):
            return C.Hit("reset_done")
        if lx0 + 10 <= x <= lx1 - 10 and ROW_Y0 <= y < ROW_Y0 + ROW_H:
            return C.Hit("auto")
        i = CL.hit(x, y, LIST_TOP, LIST_BOTTOM, scroll, ROW_H, search)
        if i is not None:
            return C.Hit("select", i)
        for rect, action in ((BTN_LISTEN, "listen"), (BTN_SHUFFLE, "shuffle"),
                             (BTN_PRACTICE, "practice"),
                             (BTN_PREV, "prev"), (BTN_NEXT, "next")):
            if C.inside(x, y, rect):
                return C.Hit(action)
        return None

    def render(self, selected: int, st: AudioState, fb: Feedback, completed: set[str],
               levels: list[float], listening: bool = False,
               active_string: int | None = None, auto: bool = False,
               auto_found: bool = False, scroll: float = 0.0,
               reset_pending: bool = False, search: str | None = None) -> np.ndarray:
        """auto = tryb „Rozpoznaj automatycznie"; auto_found = już rozpoznano chwyt."""
        shape = CHORDS[selected]
        prompt = auto and not auto_found
        highlight = set()
        if fb.state in ("almost", "wrong") and not prompt:
            for pc in fb.missing:
                highlight.update(shape.strings_for_pc(pc))
        key = (selected, frozenset(completed), frozenset(highlight), listening, active_string,
               auto, auto_found, reset_pending, search, get_mode())
        if key != self._key or self._layer is None:
            img = C.base_two_cards().copy()
            self._draw_list_head(img, completed, auto, reset_pending, search)
            if prompt:
                self._draw_prompt(img)
            else:
                self._draw_header(img, shape, highlight, shape.name in completed, listening,
                                  active_string, auto)
                self._draw_instructions(img, shape)
            self._key, self._layer = key, img
        img = self._layer.copy()
        now = time.monotonic()
        self._draw_rows(img, selected, completed, auto, auto_found, scroll, search)
        if search is not None:
            CL.draw_search_field(img, self.text, SEARCH_FIELD, search, now)
        if auto:
            C.list_eq(img, ROW_Y0, ROW_H, levels, now)
        else:
            top = CL.row_top(selected, ROW_H, search)
            ey = LIST_TOP + (top if top is not None else -999) - scroll
            if LIST_TOP <= ey and ey + ROW_H <= LIST_BOTTOM:
                C.list_eq(img, ey, ROW_H, levels, now)
        if prompt:
            self._draw_prompt_live(img, st, levels, now)
        else:
            self._draw_sound_tile(img, shape, fb, st)
        C.heard_bar(img, self.text, fb, st, levels)
        return img

    # --- tryb automatyczny: zaproszenie do zagrania
    def _draw_prompt(self, img) -> None:
        t = self.text
        x, y, w, h = ART
        T.rrect(img, x, y, x + w, y + h, 26, T.LIGHT)
        t.put(img, "Automatyczne rozpoznawanie", (HX, 46), size=14, color=T.MUTED,
              weight="medium")
        t.put(img, "Zagraj pierwszy", (HX - 3, 62), size=52, color=T.TEXT, weight="bold")
        t.put(img, "chwyt", (HX - 3, 118), size=52, color=T.TEXT, weight="bold")
        txt = ("Złap dowolny akord i uderz we wszystkie grane struny. Gdy go rozpoznam, pokażę "
               "diagram i dokładną instrukcję, jak go złapać. Zmienisz chwyt – zmienię widok.")
        yy = 196
        for line in C.wrap_px(t, txt, 520, 15)[:4]:
            t.put(img, line, (HX, yy), size=15, color=T.MUTED)
            yy += 22
        bx, by = ART[0], 388
        t.put(img, "Rozpoznaję chwyty", (bx, by), size=18, color=T.TEXT, weight="bold")
        t.put(img, f"wszystkie {len(visible_chords())} z listy",
              (bx + 190, by + 4), size=13, color=T.MUTED, anchor="lt")
        xx, yy = bx, by + 36
        labels = []
        for c in visible_chords():
            label = c.name.replace(" (łatwy)", "").replace(" (barré)", "")
            if label not in labels:
                labels.append(label)
        for k, label in enumerate(labels):
            cw = max(40, t.size(label, 14, weight="semibold")[0] + 22)
            if xx + cw > 800:
                xx, yy = bx, yy + 42
            if yy + 32 > 540 or (yy + 74 > 540 and xx + cw + 60 > 800):
                more = f"+{len(labels) - k}"
                T.rrect(img, xx, yy, xx + 52, yy + 32, 16, T.TRACK)
                t.put(img, more, (xx + 26, yy + 16), size=13, color=T.MUTED, anchor="mm",
                      weight="semibold")
                break
            T.rrect(img, xx, yy, xx + cw, yy + 32, 16, T.LIGHT)
            t.put(img, label, (xx + cw // 2, yy + 16), size=14, color=T.TEXT, anchor="mm",
                  weight="semibold")
            xx += cw + 8
        t.put(img, "Tryb wyłączysz, wybierając chwyt z listy (albo klawiszem R).", (bx, 574),
              size=13, color=T.FAINT)

    def _draw_prompt_live(self, img, st: AudioState, levels: list[float], now: float) -> None:
        """Duża ikona mikrofonu z „falą" głośności – widać, że program słucha."""
        x, y, w, h = ART
        cx, cy = x + w // 2, y + h // 2 - 10
        lv = float(np.mean(levels[-3:])) if levels else 0.0
        for k in range(3):
            r = 46 + k * 22 + lv * 26
            col = T.TRACK if k else T.FAINT
            C.ring(img, (cx, cy), int(r), col, 2)
        C.circle(img, (cx, cy), 42, T.INK)
        T.icon_mic(img, cx, cy - 2, 22, T.ON_INK, 3)
        msg = "Słucham…" if st.active else "Czekam na dźwięk"
        self.text.put(img, msg, (cx, y + h - 34), size=15, color=T.MUTED, anchor="mt",
                      weight="semibold")
        # dźwięki z mikrofonu (bez oceniania)
        x0, y0, x1, y1 = (820, 384, 1232, 596)
        T.rrect(img, x0, y0, x1, y1, 20, T.LIGHT)
        t = self.text
        t.put(img, "Słychać w mikrofonie", (x0 + 20, y0 + 16), size=15, color=T.TEXT,
              weight="semibold")
        t.put(img, "najmocniejsze dźwięki są najwyżej", (x0 + 20, y0 + 38), size=12,
              color=T.MUTED)
        chroma = st.chroma if (st.active or now - st.last_sound_at < 1.5) else np.zeros(12)
        bw, gap = 24, 8
        bx0 = x0 + (x1 - x0 - (12 * bw + 11 * gap)) // 2
        top, bottom = y0 + 70, y1 - 34
        for i in range(12):
            bx = bx0 + i * (bw + gap)
            T.rrect(img, bx, top, bx + bw, bottom, 8, T.TRACK)
            v = float(np.clip(chroma[i], 0, 1))
            if v > 0.02:
                T.rrect(img, bx, bottom - max(10, int(v * (bottom - top))), bx + bw, bottom, 8,
                        T.INK if v > 0.5 else T.FAINT)
            t.put(img, pl(NOTE_NAMES[i]), (bx + bw // 2, bottom + 8), size=11, color=T.MUTED,
                  anchor="mt")

    # --- lista
    def _draw_list_head(self, img, completed: set[str], auto: bool, reset_pending: bool,
                        search: str | None) -> None:
        vis = visible_chords()
        done = sum(1 for c in vis if c.name in completed)
        meta = f"{len(vis)} chwytów  •  zaliczone {done}"
        if search is not None:                     # pole wyszukiwania rysujemy co klatkę
            n = len(CL.search_results(search))
            meta = (f"znaleziono {n}  •  Enter wybiera pierwszy" if search.strip()
                    else "wpisz nazwę, np. Am, fis, sus, barré")
            self.text.put(img, meta, (C.LIST_CARD[0] + 24, C.LIST_CARD[1] + 58), size=13,
                          color=T.MUTED, weight="medium")
        else:
            C.list_header(img, self.text, "Chwyty", meta)
            CL.draw_search_button(img, SEARCH_BTN)
        if done and search is None:                # link: wyzeruj ptaszki (2 kliknięcia)
            t = self.text
            x = C.LIST_CARD[0] + 24 + t.size(meta, 13, weight="medium")[0] + 10
            if reset_pending:
                w = t.size("wyzerować?", 12, weight="bold")[0] + 16
                T.rrect(img, x - 2, 67, x + w, 89, 8, T.BAD_BG)
                t.put(img, "wyzerować?", (x + 6, 78), size=12, color=T.BAD, anchor="lm",
                      weight="bold")
            else:
                t.put(img, "•  wyzeruj", (x, 77), size=13, color=T.ACCENT, anchor="lm",
                      weight="medium")
        # wiersz „Rozpoznaj automatycznie"
        x0, _, x1, _ = C.LIST_CARD
        if auto:
            T.rrect(img, x0 + 10, ROW_Y0 + 2, x1 - 10, ROW_Y0 + ROW_H - 2, 12, T.INK)
        else:
            T.icon_mic(img, x0 + 34, ROW_Y0 + ROW_H // 2 - 1, 8, T.ACCENT, 2)
        self.text.put(img, AUTO_TITLE, (x0 + 64, ROW_Y0 + ROW_H // 2), size=15,
                      color=T.ON_INK if auto else T.ACCENT, anchor="lm", weight="semibold")

    def _draw_rows(self, img, selected: int, completed: set[str], auto: bool,
                   auto_found: bool, scroll: float, search: str | None) -> None:
        sel_i = selected if (not auto or auto_found) else -1

        def row(dst, y, i, num):
            c = CHORDS[i]
            C.list_row(dst, self.text, y, ROW_H, num, c.name, chord_subtitle(c), i == sel_i,
                       c.name in completed)

        CL.draw(img, self.text, LIST_TOP, LIST_BOTTOM, scroll, ROW_H, row, self.strip,
                (sel_i, frozenset(completed)), search)

    # --- nagłówek z „okładką"
    def _draw_header(self, img, shape: ChordShape, highlight: set[int], done: bool,
                     listening: bool, active_string: int | None, auto: bool = False) -> None:
        t = self.text
        draw_chord_diagram(img, shape, *ART, t, highlight, active_string=active_string)
        n = len({f for f in shape.fingers if f})
        meta = ("Rozpoznany  •  " if auto else "Akord  •  ") + LEVEL_ADJ[shape.level] + \
            f"  •  {n} " + ("palec" if n == 1 else "palce")
        if shape.barre:
            meta += "  •  barré"
        muted = [string_number(i) for i, f in enumerate(shape.frets) if f is None]
        if muted:
            meta += "  •  nie graj: " + ", ".join(map(str, muted))
        t.put(img, meta, (HX, 46), size=14, color=T.MUTED, weight="medium")
        nw, _ = t.put(img, shape.name, (HX - 3, 62), size=64, color=T.TEXT, weight="bold")
        if done:
            bx = HX + nw + 16
            T.rrect(img, bx, 92, bx + 104, 120, 14, T.GOOD_BG)
            T.icon_check(img, bx + 18, 106, 5, T.GOOD, 2)
            t.put(img, "zaliczony", (bx + 30, 106), size=13, color=T.GOOD, anchor="lm",
                  weight="semibold")
        sw, _ = t.put(img, chord_subtitle(shape), (HX, 142), size=18, color=T.MUTED,
                      weight="medium")
        T.dotted_underline(img, HX, HX + sw, 168, T.FAINT)
        x = HX
        t.put(img, "dźwięki", (x, 194), size=13, color=T.MUTED, anchor="lm", weight="medium")
        x += 58
        for nname in shape.chord_note_names():
            w = max(30, t.size(nname, 14, weight="semibold")[0] + 20)
            T.rrect(img, x, 180, x + w, 208, 14, T.LIGHT)
            t.put(img, nname, (x + w // 2, 194), size=14, color=T.TEXT, anchor="mm",
                  weight="semibold")
            x += w + 8
        y = 226
        for line in C.wrap_px(t, shape.tip, 520, 14)[:2 if auto else 3]:
            t.put(img, line, (HX, y), size=14, color=T.MUTED)
            y += 20
        if auto:
            t.put(img, "Zmień chwyt i uderz – widok zmieni się sam.", (HX, y + 2), size=13,
                  color=T.ACCENT, weight="semibold")
        if listening:
            C.pill(img, t, BTN_LISTEN, "Stop",
                   icon=lambda im, cx, cy, c: T.icon_stop(im, cx, cy, 6, c), primary=True)
        else:
            C.pill(img, t, BTN_LISTEN, "Posłuchaj",
                   icon=lambda im, cx, cy, c: T.icon_play(im, cx, cy, 8, c), primary=True)
        C.pill(img, t, BTN_SHUFFLE, "Losuj",
               icon=lambda im, cx, cy, c: T.icon_shuffle(im, cx, cy, 10, c, 2), primary=False)
        C.pill(img, t, BTN_PRACTICE, "Ćwicz zmiany",
               icon=lambda im, cx, cy, c: T.icon_metronome(im, cx, cy, 9, c, 2), primary=False,
               size=16)
        for rect, d in ((BTN_PREV, "left"), (BTN_NEXT, "right")):
            C.round_button(img, ((rect[0] + rect[2]) // 2, (rect[1] + rect[3]) // 2), 18, d)

    # --- „Jak złapać"
    def _draw_instructions(self, img, shape: ChordShape) -> None:
        t = self.text
        x, y = ART[0], 388
        t.put(img, "Jak złapać", (x, y), size=18, color=T.TEXT, weight="bold")
        y += 34
        rows = []
        if shape.barre:
            fret, a, b = shape.barre
            rows.append((1, "Wskazujący – barré",
                         f"płasko na strunach {string_number(b)}–{string_number(a)}  •  próg {fret}"))
        for finger in (1, 2, 3, 4):
            for i, (fr, fg) in enumerate(zip(shape.frets, shape.fingers)):
                if fg != finger or fr in (None, 0):
                    continue
                if shape.barre and finger == 1 and fr == shape.barre[0]:
                    continue
                rows.append((finger, FINGER_NAMES[finger].capitalize(),
                             f"{string_name(i)}  •  próg {fr}"))
        for finger, title, sub in rows[:4]:
            C.circle(img, (x + 16, y + 18), 16, T.INK)
            t.put(img, str(finger), (x + 16, y + 18), size=15, color=T.ON_INK, anchor="mm",
                  weight="bold")
            t.put(img, title, (x + 44, y), size=16, color=T.TEXT, weight="semibold")
            t.put(img, sub, (x + 44, y + 20), size=13, color=T.MUTED)
            y += 44
        opened = [string_number(i) for i, f in enumerate(shape.frets) if f == 0]
        if opened and len(rows) < 4:
            C.circle(img, (x + 16, y + 18), 16, T.LIGHT)
            C.ring(img, (x + 16, y + 18), 6, T.TEXT)
            t.put(img, "Puste struny", (x + 44, y), size=16, color=T.TEXT, weight="semibold")
            t.put(img, "grają bez palca: " + ", ".join(map(str, opened)), (x + 44, y + 20),
                  size=13, color=T.MUTED)

    # --- dźwięki w mikrofonie
    def _draw_sound_tile(self, img, shape: ChordShape, fb: Feedback, st: AudioState) -> None:
        draw_sound_tile(img, self.text, (820, 384, 1232, 596), shape, fb, st)


def draw_sound_tile(img, t: TextRenderer, rect, shape: ChordShape, fb: Feedback,
                    st: AudioState) -> None:
    x0, y0, x1, y1 = rect
    T.rrect(img, x0, y0, x1, y1, 20, T.LIGHT)
    t.put(img, "Słychać w mikrofonie", (x0 + 20, y0 + 16), size=15, color=T.TEXT,
          weight="semibold")
    t.put(img, "dźwięki akordu jasne, brakujące czerwone", (x0 + 20, y0 + 38), size=12,
          color=T.MUTED)
    pcs = shape.pitch_classes()
    show_missing = fb.state in ("almost", "wrong")
    chroma = st.chroma if fb.state not in ("quiet", "muted") else np.zeros(12)
    bw, gap = 24, 8
    bx0 = x0 + (x1 - x0 - (12 * bw + 11 * gap)) // 2
    top, bottom = y0 + 70, y1 - 34
    for i in range(12):
        bx = bx0 + i * (bw + gap)
        T.rrect(img, bx, top, bx + bw, bottom, 8, T.TRACK)
        v = float(np.clip(chroma[i], 0, 1))
        missing = show_missing and i in fb.missing
        if v > 0.02:
            col = (T.BAD if missing else T.INK) if i in pcs else T.FAINT
            T.rrect(img, bx, bottom - max(10, int(v * (bottom - top))), bx + bw, bottom, 8, col)
        elif missing:
            T.rrect(img, bx, bottom - 10, bx + bw, bottom, 5, T.BAD)
        t.put(img, pl(NOTE_NAMES[i]), (bx + bw // 2, bottom + 8), size=11,
              color=T.TEXT if i in pcs else T.MUTED, anchor="mt",
              weight="semibold" if i in pcs else "regular")
