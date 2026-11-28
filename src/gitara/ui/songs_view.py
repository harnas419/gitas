"""Sekcja „Piosenki".

Dwa tryby:
  - „W tempie z biciem" – piosenka idzie sama w wybranym tempie; pasek bicia pokazuje, które
    uderzenie jest teraz, i koloruje Twoje uderzenia (w rytm / za wcześnie / za późno /
    pominięte / w pauzie); panel po prawej podpowiada jak trener,
  - „Czekam na akord" – piosenka stoi, dopóki nie zagrasz właściwego akordu.
Gdy masz plik z tekstem (przycisk „Tekst"), zamiast kafelków akordów widać tekst z akordami
nad sylabami – jak w śpiewniku.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

import numpy as np

from ..audio import AudioState
from ..chords_db import short_name, CHORDS_BY_NAME, string_number
from ..feedback import Feedback
from ..lyrics import Lyrics
from ..progress import Progress
from ..rhythm import SPEED_LABELS, RhythmSession
from ..songs import CATEGORIES, HIDDEN, SONGS, SongSession, is_custom, songs_in
from . import common as C
from . import theme as T
from .chord_diagram import draw_chord_diagram
from . import song_editor as ED
from .text import TextRenderer

ROW_Y0, ROW_H = 132, 50
LIST_TOP, LIST_BOTTOM = ROW_Y0, 634          # widoczna (przewijana) część listy
BTN_BUILD = (34, 644, 316, 688)               # „+ Zbuduj piosenkę" (na samym dole listy)
RESTORE = (34, 60, 316, 84)                   # „przywróć usunięte" (w nagłówku listy)
SEG_CAT = (34, 88, 316, 120)
BTN_START = (1076, 36, 1232, 84)
BTN_RESTART = (1076, 36, 1148, 84)       # pauza: od początku (piktogram ⏮)
BTN_RESUME = (1160, 36, 1232, 84)        # pauza: wznów od miejsca zatrzymania (▶)
LISTEN_RESTART = (906, 36, 978, 84)      # odsłuch w pauzie: od początku
LISTEN_RESUME = (992, 36, 1064, 84)      # odsłuch w pauzie: dalej
ROW_RESTART = (888, 476, 1212, 512)      # panel pauzy: wiersze też są przyciskami
ROW_RESUME = (888, 522, 1212, 558)
BTN_LISTEN = (906, 36, 1064, 84)
STRUM = (730, 108, 1232, 176)          # pasek bicia
TIMELINE = (380, 186, 1232, 300)
ART_NOW = (380, 330, 240, 266)
ART_NEXT = (664, 360, 160, 200)
PANEL = (868, 322, 1232, 596)
SEG_MODE = (888, 362, 1212, 394)
SEG_SPEED = (888, 404, 1212, 436)
BTN_YT = (888, 548, 1046, 584)
BTN_LYRICS = (1056, 548, 1212, 584)
MODES = ["W tempie z biciem", "Krok po kroku"]

SLOT_COLORS = {          # wynik pola bicia → (tło, kolor strzałki)
    "ok": (T.GOOD, T.ON_INK),
    "early": (T.WARN, T.ON_INK),
    "late": (T.WARN, T.ON_INK),
    "miss": (T.BAD_BG, T.BAD),
    "extra": (T.BAD, T.ON_INK),
}


def short(name: str) -> str:
    return short_name(name)


def _seg_rects(rect, n: int) -> list[tuple[int, int, int, int]]:
    x0, y0, x1, y1 = rect
    w = (x1 - x0 - 8) / n
    return [(int(x0 + 4 + i * w), y0, int(x0 + 4 + (i + 1) * w), y1) for i in range(n)]


@dataclass
class SongModel:
    song_idx: int
    session: SongSession | RhythmSession | None
    record: bool = False
    preview: tuple[int, int] | None = None    # odsłuch: (numer taktu, numer uderzenia)
    preview_direct: bool = False              # odsłuch gra takty z tekstu (numer = numer taktu)
    listen_paused: bool = False               # odsłuch zatrzymany (pauza)
    reset_pending: bool = False               # „wyzeruj zagrane" – czeka na 2. kliknięcie
    listening: bool = False
    category: int = 0                         # 0 = polskie, 1 = zagraniczne
    mode: int = 0                             # 0 = w tempie z biciem, 1 = czekam na akord
    speed_idx: int = 0                        # tempo: 60% / 80% / 100%
    lyrics: Lyrics | None = None              # tekst z pliku (jeśli jest)
    speaker: bool = False                     # dźwięk z głośników (nie ze słuchawek)
    scroll: float = 0.0                       # przewinięcie listy piosenek (punkty)
    pending_delete: str | None = None         # × kliknięte raz – czeka na „Usuń?"
    edit: "ED.SongDraft | None" = None        # otwarty edytor „Zbuduj piosenkę"
    note: str = ""
    note_until: float = 0.0

    def steps(self) -> list[tuple[str, str]]:
        s = self.session
        if s is not None and s.state != "idle" and getattr(s, "steps", None):
            return s.steps                    # w trakcie gry (części „do Dalej" się dokładają)
        if self.lyrics is not None:
            return self.lyrics.steps
        return SONGS[self.song_idx].steps()

    def labels(self) -> list[str]:
        steps = self.steps()
        if self.lyrics is not None and len(self.lyrics.labels) == len(steps):
            return self.lyrics.labels
        return [short(c) for _, c in steps]

    def current_loop(self, now: float):
        """Część „aż do Dalej", która teraz się powtarza (albo None)."""
        s = self.session
        if s is None or not self.active() or not getattr(s, "loops", None):
            return None
        return s.current_loop(now) if isinstance(s, RhythmSession) else s.current_loop()

    def active(self) -> bool:
        s = self.session
        return s is not None and s.state in ("countdown", "playing")

    def paused(self) -> bool:
        return self.session is not None and self.session.state == "paused"

    def preview_index(self) -> int | None:
        """Który takt piosenki gra teraz odsłuch (albo None)."""
        if not ((self.listening or self.listen_paused) and self.preview is not None):
            return None
        bar = self.preview[0]
        if self.preview_direct:
            return min(bar, len(self.steps()) - 1)
        return bar % len(SONGS[self.song_idx].sections[0][1])

    def index(self, now: float) -> int:
        """Numer bieżącego taktu / akordu."""
        s = self.session
        n = len(self.steps())
        if s is None or s.state == "idle":
            return 0
        if s.state == "done":
            return n
        if s.state == "paused":
            return min(s.resume_bar if isinstance(s, RhythmSession) else s.index, n - 1)
        if isinstance(s, RhythmSession):
            return min(max(0, s.bar_index(now)), n - 1)
        return min(s.index, n - 1)


class SongsView:
    def __init__(self, text: TextRenderer):
        self.text = text
        self._key = None
        self._layer = None
        self.strip = C.ScrollStrip()               # lista piosenek (płynne przewijanie)

    # ------------------------------------------------------------ klikanie
    def hit(self, x: int, y: int, m: SongModel) -> C.Hit | None:
        lx0, _, lx1, _ = C.LIST_CARD
        if m.edit is not None:                    # edytor zajmuje główną kartę
            if x > lx1:
                return ED.hit(x, y, m.edit)
            return None
        if C.inside(x, y, C.RESET_LINK):
            return C.Hit("reset_played")
        for i, r in enumerate(_seg_rects(SEG_CAT, len(CATEGORIES))):
            if C.inside(x, y, r):
                return C.Hit("category", i)
        order = songs_in(m.category)
        hidden = [i for i in songs_in(m.category, with_hidden=True) if SONGS[i].id in HIDDEN]
        if hidden and C.inside(x, y, RESTORE):
            return C.Hit("restore")
        if C.inside(x, y, BTN_BUILD):
            return C.Hit("build")
        if not (LIST_TOP <= y < LIST_BOTTOM):
            order = []                            # poza widoczną częścią listy
        for k, i in enumerate(order):
            ry = ROW_Y0 + k * ROW_H - m.scroll
            if i == m.song_idx and not m.active():
                if C.inside(x, y, _del_rect(ry)):
                    return C.Hit("delete_song", SONGS[i].id)
                if is_custom(SONGS[i].id) and C.inside(x, y, _edit_rect(ry)):
                    return C.Hit("edit_song", SONGS[i].id)
            if lx0 + 10 <= x <= lx1 - 10 and ry <= y < ry + ROW_H:
                return C.Hit("select", i)
        if m.paused():
            if C.inside(x, y, BTN_RESTART) or C.inside(x, y, ROW_RESTART):
                return C.Hit("restart")
            if C.inside(x, y, BTN_RESUME) or C.inside(x, y, ROW_RESUME):
                return C.Hit("resume")
        elif C.inside(x, y, BTN_START):
            return C.Hit("start")
        if m.active() and m.current_loop(time.monotonic()) is not None \
                and C.inside(x, y, BTN_LISTEN):
            return C.Hit("next_part")
        if m.listen_paused:
            if C.inside(x, y, LISTEN_RESTART):
                return C.Hit("listen_restart")
            if C.inside(x, y, LISTEN_RESUME):
                return C.Hit("listen_resume")
        elif C.inside(x, y, BTN_LISTEN):
            return C.Hit("listen")
        if not m.active():
            for i, r in enumerate(_seg_rects(SEG_MODE, len(MODES))):
                if C.inside(x, y, r):
                    return C.Hit("mode", i)
            if m.mode == 0:
                for i, r in enumerate(_seg_rects(SEG_SPEED, len(SPEED_LABELS))):
                    if C.inside(x, y, r):
                        return C.Hit("speed", i)
            if C.inside(x, y, BTN_YT):
                return C.Hit("youtube")
            if C.inside(x, y, BTN_LYRICS):
                return C.Hit("lyrics")
        return None

    # ------------------------------------------------------------ rysowanie
    def render(self, m: SongModel, st: AudioState, fb: Feedback, progress: Progress,
               levels: list[float]) -> np.ndarray:
        s = m.session
        state = s.state if s is not None else "idle"
        if m.edit is not None:                    # „Zbuduj piosenkę": edytor
            img = C.base_two_cards().copy()
            self._draw_list(img, m, progress)
            self._draw_rows(img, m, progress)
            ED.draw(img, self.text, m.edit)
            C.heard_bar(img, self.text, fb, st, levels)
            self._key = None
            return img
        key = (m.song_idx, m.category, state, len(progress.sessions), m.listening, m.mode,
               m.speed_idx, m.lyrics is not None, type(s).__name__, m.listen_paused,
               m.pending_delete, m.reset_pending, len(SONGS), len(HIDDEN), SONGS[m.song_idx].title)
        if key != self._key or self._layer is None:
            img = C.base_two_cards().copy()
            self._draw_list(img, m, progress)
            self._draw_header(img, m, progress)
            self._key, self._layer = key, img
        img = self._layer.copy()
        now = time.monotonic()
        self._draw_rows(img, m, progress)
        order = songs_in(m.category)
        if m.song_idx in order:
            ry = ROW_Y0 + order.index(m.song_idx) * ROW_H - m.scroll
            if LIST_TOP <= ry and ry + ROW_H <= LIST_BOTTOM:
                C.list_eq(img, ry, ROW_H, levels, now)
        if m.note and now < m.note_until:
            self.text.put(img, m.note, (C.LIST_CARD[0] + 24, BTN_BUILD[1] - 22), size=12,
                          color=T.WARN, weight="semibold")
        lp = m.current_loop(now)
        if lp is not None:                         # część „aż do Dalej": przycisk Dalej
            C.pill(img, self.text, BTN_LISTEN, "Dalej",
                   icon=lambda im, cx, cy, c: T.icon_play(im, cx, cy, 7, c), size=16)
            self.text.put(img, "powtarzam – Dalej (Enter) idzie dalej",
                          ((BTN_LISTEN[0] + BTN_LISTEN[2]) // 2, BTN_LISTEN[3] + 6), size=10,
                          color=T.ACCENT, anchor="mt", weight="semibold")
        self._draw_strum(img, m, now)
        if m.lyrics is not None:
            self._draw_lyrics(img, m, now)
        else:
            self._draw_timeline(img, m, now)
        self._draw_stage(img, m, now)
        self._draw_panel(img, m, progress, now)
        title = sub = None
        if s is not None and s.state in ("countdown", "playing"):
            steps = m.steps()
            i = m.index(now)
            cur = m.labels()[i] if steps else ""
            if isinstance(s, RhythmSession):
                if s.state == "countdown":
                    title, sub = "Przygotuj się – odliczanie", f"pierwszy akord: {cur}"
                else:
                    nxt = m.labels()[i + 1] if i + 1 < len(steps) else None
                    title = f"Teraz {cur}" + (f"  →  następny {nxt}" if nxt else "  (ostatni takt)")
            else:
                title, sub = _guide_title(s, cur, now)
        if m.listening:
            title = "Odsłuch: posłuchaj akordów i bicia"
            sub = "mikrofon wraca po zakończeniu odsłuchu"
        if fb.state == "muted":
            title = sub = None                     # wyciszony mikrofon – to najważniejsze
        C.heard_bar(img, self.text, fb, st, levels, title=title, sub=sub)
        return img

    # --- lista
    def _draw_list(self, img, m: SongModel, progress: Progress) -> None:
        done_ids = played_ids(progress)
        t = self.text
        order = songs_in(m.category)
        n_done = len(done_ids & {SONGS[i].id for i in order})
        hidden = [i for i in songs_in(m.category, with_hidden=True) if SONGS[i].id in HIDDEN]
        C.list_header(img, t, "Piosenki", f"{len(order)} utworów  •  zagrane {n_done}")
        if hidden:                                 # nadpisujemy podpis linkiem „przywróć"
            x0 = C.LIST_CARD[0] + 24
            T.rrect(img, x0 - 4, RESTORE[1], RESTORE[2], RESTORE[3], 6, T.CARD)
            t.put(img, f"{len(order)} utworów  •  przywróć usunięte ({len(hidden)})",
                  (x0, RESTORE[1] + 4), size=13, color=T.ACCENT, weight="medium")
        C.segmented(img, t, SEG_CAT, CATEGORIES, m.category, size=13)
        if done_ids:                               # wyzeruj zagrane (2 kliknięcia)
            C.reset_link(img, t, m.reset_pending, "wyzeruj zagrane")
        self._draw_list_foot(img, m)

    def _draw_rows(self, img, m: SongModel, progress: Progress) -> None:
        """Wiersze listy przez „taśmę" (rysowane raz, przewijanie tylko przesuwa wycinek)."""
        t = self.text
        order = songs_in(m.category)
        done_ids = played_ids(progress)
        active = m.active()
        key = (tuple(order), m.song_idx, frozenset(done_ids), m.pending_delete, active,
               tuple(SONGS[i].title for i in order))

        def draw_all(rows) -> None:
            for k, i in enumerate(order):
                song = SONGS[i]
                ry = k * ROW_H
                sel = i == m.song_idx
                sub = f"{song.artist}  •  {' '.join(short(c) for c in song.chord_set())}"
                C.list_row(rows, t, ry, ROW_H, k + 1, song.title, sub, sel,
                           song.id in done_ids and not sel, two_lines=True)
                if sel and not active:
                    # przy zaznaczonej piosence: ✎ (tylko Twoje) i × (usuń)
                    if is_custom(song.id):
                        a, b, c, e = _edit_rect(ry)
                        T.icon_pencil(rows, (a + c) / 2, (b + e) / 2, 6, T.MUTED, 1)
                    a, b, c, e = _del_rect(ry)
                    if m.pending_delete == song.id:
                        T.rrect(rows, a - 26, b, c, e, 10, T.BAD_BG)
                        t.put(rows, "Usuń?", ((a - 26 + c) // 2, (b + e) // 2), size=11,
                              color=T.BAD, anchor="mm", weight="bold")
                    else:
                        T.icon_close(rows, (a + c) / 2, (b + e) / 2, 5, T.MUTED, 2)

        self.strip.ensure(key, len(order) * ROW_H, draw_all)
        x0, _, x1, _ = C.LIST_CARD
        self.strip.blit(img, x0, LIST_TOP, LIST_BOTTOM, m.scroll)
        C.scrollbar(img, x1 - 6, LIST_TOP, LIST_BOTTOM, len(order) * ROW_H, m.scroll)

    def _draw_list_foot(self, img, m: SongModel) -> None:
        t = self.text
        # na samym dole: zbuduj własną piosenkę
        C.pill(img, t, BTN_BUILD, "Zbuduj piosenkę",
               icon=lambda im, cx, cy, c: _plus(im, cx, cy, c), primary=False, size=14)

    def _draw_header(self, img, m: SongModel, progress: Progress) -> None:
        t = self.text
        song = SONGS[m.song_idx]
        meta = f"Piosenka  •  {song.level}  •  {len(m.steps())} taktów"
        best = [x.hits / x.total for x in progress.sessions_for(song.id, "bicie") if x.total]
        if best:
            meta += f"  •  najlepsze bicie {max(best):.0%}"
        if m.lyrics is not None:
            meta += "  •  z tekstem"
        t.put(img, meta, (380, 38), size=14, color=T.MUTED, weight="medium")
        t.put(img, t.fit(song.title, 510, 40, "bold"), (377, 58), size=40, color=T.TEXT,
              weight="bold")
        sub = song.artist + (f"  •  {song.note}" if song.note else "")
        t.put(img, t.fit(sub, 335, 16, "medium"), (380, 110), size=16, color=T.MUTED,
              weight="medium")
        x = 380
        for c in song.chord_set():
            label = short(c)
            w = max(34, t.size(label, 13, weight="semibold")[0] + 20)
            if x + w > STRUM[0] - 10:
                break
            T.rrect(img, x, 140, x + w, 166, 13, T.LIGHT)
            t.put(img, label, (x + w // 2, 153), size=13, color=T.TEXT, anchor="mm",
                  weight="semibold")
            x += w + 8
        if m.paused():
            _pause_pair(img, BTN_RESTART, BTN_RESUME, primary=True)
        elif m.active():
            C.pill(img, t, BTN_START, "Stop",
                   icon=lambda im, cx, cy, c: T.icon_stop(im, cx, cy, 6, c), primary=False)
        else:
            C.pill(img, t, BTN_START, "Graj",
                   icon=lambda im, cx, cy, c: T.icon_play(im, cx, cy, 8, c))
        if m.listen_paused:
            _pause_pair(img, LISTEN_RESTART, LISTEN_RESUME, primary=False)
        elif m.listening:
            C.pill(img, t, BTN_LISTEN, "Pauza",
                   icon=lambda im, cx, cy, c: _icon_pause(im, cx, cy, 7, c), primary=False,
                   size=16)
        else:
            C.pill(img, t, BTN_LISTEN, "Posłuchaj",
                   icon=lambda im, cx, cy, c: T.icon_speaker(im, cx, cy, 8, c, 2), primary=False,
                   size=16)

    # --- bicie
    def _draw_strum(self, img, m: SongModel, now: float) -> None:
        t = self.text
        song = SONGS[m.song_idx]
        st = song.strum
        s = m.session
        x0, y0, x1, y1 = STRUM
        rs = s if isinstance(s, RhythmSession) and s.state in ("countdown", "playing") else None
        beat = "ćwierćnuta z kropką" if st.meter == "6/8" else "ćwierćnuta"
        if rs is not None:
            label = f"Bicie  •  {st.meter}  •  {rs.bpm} BPM ({SPEED_LABELS[m.speed_idx]} tempa)"
        else:
            label = f"Bicie  •  {st.meter}  •  ok. {st.bpm} BPM ({beat})"
        t.put(img, label, (x0, y0 - 2), size=12, color=T.MUTED, weight="semibold")
        n = len(st.pattern)
        gap = 6
        w = min(52, (x1 - x0 - gap * (n - 1)) // n)
        cur, results = -1, [None] * n
        gs = s if isinstance(s, SongSession) and s.state == "playing" else None
        if m.listening and m.preview:
            cur = m.preview[1]
        elif gs is not None:
            cur = gs.slot()
            results = ["ok" if k in gs.strokes[:gs.stroke] else None for k in range(n)]
            if not gs.chord_ok and now - gs.wrong_at < 2.5:
                results[cur] = "miss"
        elif rs is not None and rs.state == "playing":
            bi = rs.bar_index(now)
            if 0 <= bi < len(rs.bars):
                cur = rs.slot_index(now)
                results = rs.bars[bi].slots
        for k, ch in enumerate(st.pattern):
            bx = x0 + k * (w + gap)
            by0, by1 = y0 + 20, y1
            res = results[k]
            active = k == cur
            bg, fg = T.LIGHT, T.TEXT
            if res in SLOT_COLORS:
                bg, fg = SLOT_COLORS[res]
            if active:
                bg, fg = T.INK, T.ON_INK
            T.rrect(img, bx, by0, bx + w, by1, 12, bg)
            if active and res in SLOT_COLORS:          # wynik widać też pod kursorem
                T.rrect(img, bx + 6, by1 - 7, bx + w - 6, by1 - 3, 2, SLOT_COLORS[res][0])
            on_beat = st.meter == "6/8" or k % 2 == 0
            cnt_col = fg if (active or res in SLOT_COLORS) else (T.TEXT if on_beat else T.MUTED)
            t.put(img, st.counts[k], (bx + w // 2, by0 + 6), size=11, color=cnt_col, anchor="mt",
                  weight="bold" if on_beat else "medium")
            cx, cy = bx + w // 2, by0 + 34
            if ch == "D":
                _arrow(img, cx, cy, 11, down=True, color=fg)
            elif ch == "U":
                _arrow(img, cx, cy, 9, down=False,
                       color=fg if (active or res in SLOT_COLORS) else T.MUTED)
            else:
                C.circle(img, (cx, cy), 3 if res == "extra" else 2,
                         fg if res == "extra" else T.FAINT)

    # --- oś akordów (gdy nie ma tekstu)
    def _draw_timeline(self, img, m: SongModel, now: float) -> None:
        t = self.text
        song = SONGS[m.song_idx]
        s = m.session
        steps = m.steps()
        labels = m.labels()
        idx = m.index(now)
        done_all = s is not None and s.state == "done"
        if m.preview_index() is not None:
            idx, done_all = m.preview_index(), False
        x0, y0, x1, y1 = TIMELINE
        self._progress_bar(img, m, idx, done_all)
        cy = y0 + 70
        x = x0
        start = max(0, idx - 2)
        rs = s if isinstance(s, RhythmSession) else None
        for i in range(start, len(steps)):
            if x > x1 - 60:
                break
            chord = labels[i]
            if i == idx and not done_all:
                w, h = 92, 64
                pulse = isinstance(s, SongSession) and s.state == "playing" and \
                    now - s.last_hit_at < 0.3
                bg = T.GOOD if pulse else (T.ACCENT if m.listening else T.INK)
                T.rrect(img, x, cy - h // 2, x + w, cy + h // 2, 16, bg)
                t.put(img, chord, (x + w // 2, cy), size=24, color=T.ON_INK, anchor="mm",
                      weight="bold")
            else:
                w, h = 64, 48
                past = (i < idx or done_all) and not m.listening and s is not None \
                    and s.state != "idle"
                T.rrect(img, x, cy - h // 2, x + w, cy + h // 2, 14, T.LIGHT)
                t.put(img, chord, (x + w // 2, cy), size=17, color=T.FAINT if past else T.TEXT,
                      anchor="mm", weight="semibold")
                if past:
                    ok = rs.bars[i].chord_ok if rs is not None and i < len(rs.bars) else True
                    if ok:
                        T.icon_check(img, x + w - 12, cy - h // 2 + 11, 3, T.GOOD, 2)
                    else:
                        T.icon_close(img, x + w - 12, cy - h // 2 + 11, 3, T.BAD, 2)
            x += w + 10

    def _progress_bar(self, img, m: SongModel, idx: int, done_all: bool) -> None:
        t = self.text
        x0, y0, x1, _ = TIMELINE
        steps = m.steps()
        n = max(1, len(steps))
        T.rrect(img, x0, y0, x1, y0 + 6, 3, T.TRACK)
        prog = (n if done_all else idx) / n
        if prog > 0:
            T.rrect(img, x0, y0, x0 + int((x1 - x0) * prog), y0 + 6, 3, T.INK)
        if m.lyrics is not None:
            return
        k = 0
        for name, chords, rep in SONGS[m.song_idx].sections:
            sx = x0 + int((x1 - x0) * k / n)
            t.put(img, name, (sx, y0 + 14), size=12, color=T.MUTED, weight="semibold")
            k += len(chords) * rep

    # --- tekst z akordami nad sylabami
    def _draw_lyrics(self, img, m: SongModel, now: float) -> None:
        t = self.text
        ly = m.lyrics
        s = m.session
        x0, y0, x1, y1 = TIMELINE
        idx = m.index(now)
        done_all = s is not None and s.state == "done"
        follow = s is not None and s.state in ("countdown", "playing", "paused")
        if m.preview_index() is not None:       # odsłuch: tekst idzie za muzyką
            idx, done_all, follow = m.preview_index(), False, True
        self._progress_bar(img, m, idx, done_all)
        li = ly.line_for_bar(idx)
        line = ly.lines[li] if ly.lines else None
        if line is None:
            return
        if line.section:
            t.put(img, line.section, (x1, y0 + 12), size=12, color=T.MUTED, anchor="rt",
                  weight="semibold")
        self._lyric_line(img, line, x0, y0 + 16, x1 - 90, 22, 15, idx if follow else -1)
        if li + 1 < len(ly.lines):
            nxt = ly.lines[li + 1]
            self._lyric_line(img, nxt, x0, y0 + 66, x1, 15, 12, -1, dim=True)

    def _lyric_line(self, img, line, x, y, max_x, size, csize, cur_bar: int,
                    dim: bool = False) -> None:
        """Linia tekstu z akordami nad sylabami; bieżący akord podświetlony."""
        t = self.text
        while True:                                 # zmniejszamy czcionkę, aż się zmieści
            widths, twidths = [], []
            for g in line.segments:
                tw = t.size(g.text, size, weight="medium")[0] if g.text else 0
                cw = t.size(g.chord, csize, weight="bold")[0] + 5 if g.chord else 0
                widths.append(max(tw, cw))
                twidths.append(tw)
            if x + sum(widths) <= max_x or size <= 12:
                break
            size, csize = size - 2, max(10, csize - 1)
        cx = x
        cur_seg = max((g.bar for g in line.segments if g.bar is not None and g.bar <= cur_bar),
                      default=None) if cur_bar >= 0 else None
        segs = line.segments
        for k, (g, w, tw) in enumerate(zip(segs, widths, twidths)):
            # słowo rozcięte szerokim akordem: łącznik jak w śpiewnikach („ci – szy")
            nxt = segs[k + 1].text if k + 1 < len(segs) else ""
            if (g.text and nxt and w - tw > 3 and g.text[-1].isalpha() and nxt[0].isalpha()
                    and cx + w <= max_x):
                t.put(img, "-", (cx + (tw + w) // 2, y + csize + 8), size=size,
                      color=T.FAINT, anchor="mt", weight="medium")
            if g.chord:
                here = g.bar is not None and g.bar == cur_seg
                col = T.MUTED if dim else T.ACCENT
                if here:
                    cw = t.size(g.chord, csize, weight="bold")[0]
                    T.rrect(img, cx - 5, y - 2, cx + cw + 5, y + csize + 6, 7, T.INK)
                    col = T.ON_INK
                t.put(img, g.chord, (cx, y), size=csize, color=col, weight="bold")
            if g.text:
                t.put(img, t.fit(g.text, max(10, max_x - cx), size, "medium") if cx + w > max_x
                      else g.text, (cx, y + csize + 8), size=size,
                      color=T.MUTED if dim else T.TEXT, weight="medium")
            cx += w
            if cx > max_x:
                break

    # --- diagramy
    def _draw_stage(self, img, m: SongModel, now: float) -> None:
        t = self.text
        song = SONGS[m.song_idx]
        steps = m.steps()
        labels = m.labels()
        if not steps:
            return
        idx = min(m.index(now), len(steps) - 1)
        if m.preview_index() is not None:
            idx = m.preview_index()
        x, y, w, h = ART_NOW
        cur = steps[idx][1]
        t.put(img, "TERAZ", (x, y - 26), size=12, color=T.MUTED, weight="semibold")
        t.put(img, labels[idx], (x + w, y - 32), size=22, color=T.TEXT, anchor="rt",
              weight="bold")
        if cur in CHORDS_BY_NAME:
            draw_chord_diagram(img, CHORDS_BY_NAME[cur], x, y, w, h, t)
        else:
            T.rrect(img, x, y, x + w, y + h, 18, T.LIGHT)
            for k, line in enumerate(C.wrap_px(t, f"Chwytu {labels[idx]} nie ma w aplikacji – "
                                                  "zagraj go ze swojego śpiewnika.", w - 30, 14)):
                t.put(img, line, (x + 15, y + 20 + 21 * k), size=14, color=T.MUTED)
        nxt_i = next((i for i in range(idx + 1, len(steps)) if labels[i] != labels[idx]), None)
        if nxt_i is not None:
            nxt = steps[nxt_i][1]
            x2, y2, w2, h2 = ART_NEXT
            t.put(img, "NASTĘPNY", (x2, y2 - 24), size=12, color=T.MUTED, weight="semibold")
            if nxt in CHORDS_BY_NAME:
                draw_chord_diagram(img, CHORDS_BY_NAME[nxt], x2, y2, w2, h2, t)
                T.dim(img, x2 - 4, y2 - 4, x2 + w2 + 4, y2 + h2 + 20, T.CARD, 0.45)
            t.put(img, labels[nxt_i], (x2 + w2, y2 - 30), size=17, color=T.MUTED, anchor="rt",
                  weight="bold")
            T.icon_chevron(img, 642, y + h // 2, 8, "right", T.MUTED, 3)

    # --- panel po prawej
    def _draw_panel(self, img, m: SongModel, progress: Progress, now: float) -> None:
        x0, y0, x1, y1 = PANEL
        T.rrect(img, x0, y0, x1, y1, 22, T.LIGHT)
        s = m.session
        if s is None or s.state == "idle":
            self._panel_idle(img, m, progress)
        elif s.state == "paused":
            self._panel_paused(img, m, s)
        elif isinstance(s, RhythmSession):
            if s.state == "done":
                self._panel_rhythm_done(img, m, s)
            else:
                self._panel_rhythm(img, m, s, now)
        elif s.state == "playing":
            self._panel_wait(img, s, now)
        else:
            self._panel_wait_done(img, m, s)

    def _panel_idle(self, img, m: SongModel, progress: Progress) -> None:
        t = self.text
        x0, y0, x1, y1 = PANEL
        song = SONGS[m.song_idx]
        t.put(img, "Jak grać", (x0 + 22, y0 + 12), size=16, color=T.TEXT, weight="bold")
        C.segmented(img, t, SEG_MODE, MODES, m.mode, size=12)
        if m.mode == 0:
            C.segmented(img, t, SEG_SPEED, [f"tempo {s}" for s in SPEED_LABELS], m.speed_idx,
                        size=12)
            txt = ("Piosenka idzie sama z metronomem. Graj bicie ze strzałek – pokażę, które "
                   "uderzenia są w rytm, i podpowiem, co poprawić.")
            ty = SEG_SPEED[3] + 12
        else:
            txt = ("Bez tempa. Pokazuję po kolei każde uderzenie (↓ w dół, ↑ w górę) i czekam, "
                   "aż je zagrasz. Na nowym akordzie najpierw sprawdzam, czy brzmi dobrze.")
            ty = SEG_MODE[3] + 14
        for line in C.wrap_px(t, txt, x1 - x0 - 44, 13)[:4]:
            t.put(img, line, (x0 + 22, ty), size=13, color=T.MUTED)
            ty += 19
        # dodatkowe informacje – jedna pod drugą, pod opisem (nic na siebie nie wchodzi)
        notes: list[tuple[str, tuple]] = []
        if m.listening and m.preview is not None:
            notes.append((f"Odsłuch: takt {m.preview[0] + 1}  •  uderzenie {m.preview[1] + 1}",
                          T.ACCENT))
        if m.speaker and m.mode == 0:
            notes.append(("Głośniki: metronom tylko odlicza – lepiej w słuchawkach", T.WARN))
        prev = [p for p in progress.sessions_for(song.id, "bicie") if p.total]
        if prev and m.mode == 0:
            best = max(prev, key=lambda p: p.accuracy)
            notes.append((f"Najlepiej: {best.accuracy:.0%} w rytm  •  {best.bpm} BPM", T.TEXT))
        ty += 4
        for text, col in notes:
            if ty + 14 > BTN_YT[1] - 4:
                break
            C.circle(img, (x0 + 26, ty + 8), 3, col)
            t.put(img, t.fit(text, x1 - x0 - 58, 12, "medium"), (x0 + 36, ty), size=12,
                  color=col, weight="medium")
            ty += 18
        C.pill(img, t, BTN_YT, "YouTube ↗",
               icon=lambda im, cx, cy, c: T.icon_play(im, cx, cy, 6, c), primary=False, size=13)
        C.pill(img, t, BTN_LYRICS, "Edytuj tekst" if m.lyrics is not None else "Dodaj tekst",
               icon=lambda im, cx, cy, c: T.icon_pencil(im, cx, cy, 6, c, 1), primary=False,
               size=13)

    def _panel_paused(self, img, m: SongModel, s) -> None:
        """Pauza: gdzie jesteś i co dalej (legenda dwóch piktogramów u góry)."""
        t = self.text
        x0, y0, x1, y1 = PANEL
        n = len(m.steps())
        i = m.index(0.0)
        t.put(img, "Pauza", (x0 + 22, y0 + 16), size=17, color=T.TEXT, weight="bold")
        t.put(img, m.steps()[i][0] if n else "", (x1 - 22, y0 + 18), size=13, color=T.MUTED,
              anchor="rt", weight="semibold")
        # duży znak pauzy i miejsce zatrzymania
        cx0, cy0 = x0 + 56, y0 + 92
        C.circle(img, (cx0, cy0), 32, T.CARD_2)
        T.rrect(img, cx0 - 10, cy0 - 13, cx0 - 4, cy0 + 13, 3, T.TEXT)
        T.rrect(img, cx0 + 4, cy0 - 13, cx0 + 10, cy0 + 13, 3, T.TEXT)
        if isinstance(s, RhythmSession):
            where, unit = f"takt {i + 1}", f"z {n}"
        else:
            where, unit = f"akord {i + 1}", f"z {n}  •  uderzenie {s.stroke + 1}/{len(s.strokes)}"
        t.put(img, where, (x0 + 104, y0 + 66), size=28, color=T.TEXT, weight="bold")
        t.put(img, unit, (x0 + 106, y0 + 102), size=13, color=T.MUTED)
        if isinstance(s, RhythmSession):
            played = s.bars[:s.resume_bar]
            if played:
                st = s.stats(played)
                t.put(img, f"do tej pory {st['rhythm']:.0%} uderzeń w rytm", (x0 + 106, y0 + 122),
                      size=12, color=T.MUTED)
        # dwa wiersze-przyciski (to samo co piktogramy u góry)
        for rect, label, first in ((ROW_RESTART, "na początek (zacznij od nowa)", True),
                                   (ROW_RESUME, f"dalej – od miejsca zatrzymania ({where})", False)):
            rx0, ry0, rx1, ry1 = rect
            T.rrect(img, rx0, ry0, rx1, ry1, 14, T.CARD_2)
            bx0 = rx0 + 4
            T.rrect(img, bx0, ry0 + 4, bx0 + 40, ry1 - 4, 11, T.LIGHT if first else T.INK)
            cy = (ry0 + ry1) / 2
            if first:
                T.icon_to_start(img, bx0 + 20, cy, 7, T.TEXT)
            else:
                T.icon_play(img, bx0 + 21, cy, 7, T.ON_INK)
            t.put(img, t.fit(label, rx1 - bx0 - 60, 14, "medium"), (bx0 + 54, cy), size=14,
                  color=T.TEXT, anchor="lm", weight="medium")
        t.put(img, "Spacja – dalej  •  R – na początek", ((x0 + x1) // 2, y1 - 24), size=12,
              color=T.FAINT, anchor="mt")

    def _panel_rhythm(self, img, m: SongModel, s: RhythmSession, now: float) -> None:
        t = self.text
        x0, y0, x1, y1 = PANEL
        cx = (x0 + x1) // 2
        steps = m.steps()
        left = s.count_in(now)
        if left is not None:
            t.put(img, "Odliczanie", (cx, y0 + 30), size=16, color=T.MUTED, anchor="mt",
                  weight="medium")
            t.put(img, str(left), (cx, y0 + 64), size=96, color=T.TEXT, anchor="mt", weight="bold")
            t.put(img, "zacznij grać na „raz” po odliczaniu", (cx, y0 + 196), size=13,
                  color=T.MUTED, anchor="mt")
            return
        bi = min(max(0, s.bar_index(now)), len(steps) - 1)
        t.put(img, steps[bi][0], (x0 + 22, y0 + 18), size=14, color=T.MUTED, weight="semibold")
        t.put(img, f"takt {bi + 1} / {len(steps)}", (x1 - 22, y0 + 18), size=14, color=T.MUTED,
              anchor="rt", weight="semibold")
        played = s.played_bars(now)
        st = s.stats(played) if played else None
        # duże liczby: rytm i akordy
        rhythm = f"{st['rhythm']:.0%}" if st else "–"
        chords = f"{st['chords_ok']}/{st['bars']}" if st else "–"
        t.put(img, rhythm, (x0 + 100, y0 + 50), size=40, color=T.TEXT, anchor="mt", weight="bold")
        t.put(img, "uderzeń w rytm", (x0 + 100, y0 + 98), size=12, color=T.MUTED, anchor="mt")
        t.put(img, chords, (x1 - 90, y0 + 50), size=40, color=T.TEXT, anchor="mt", weight="bold")
        t.put(img, "taktów z dobrym akordem", (x1 - 90, y0 + 98), size=12, color=T.MUTED,
              anchor="mt")
        # wskaźnik: za wcześnie ← w rytm → za późno (ostatnie 2 takty)
        recent = played[-2:]
        offs = [o for b in recent for o in b.offsets]
        gx0, gx1, gy = x0 + 40, x1 - 40, y0 + 146
        T.rrect(img, gx0, gy - 3, gx1, gy + 3, 3, T.TRACK)
        gm = (gx0 + gx1) // 2
        T.rrect(img, gm - 30, gy - 3, gm + 30, gy + 3, 3, T.GOOD_BG)
        t.put(img, "za wcześnie", (gx0, gy + 10), size=11, color=T.FAINT)
        t.put(img, "za późno", (gx1, gy + 10), size=11, color=T.FAINT, anchor="rt")
        t.put(img, "w rytm", (gm, gy + 10), size=11, color=T.GOOD, anchor="mt", weight="semibold")
        if offs:
            mean = sum(offs) / len(offs)
            px = gm + int(np.clip(mean / (0.5 * s.slot_s), -1, 1) * (gx1 - gm))
            col = T.GOOD if abs(mean) <= s.ok_tol else T.WARN
            C.circle(img, (px, gy), 8, col)
        # podpowiedź trenera (z ostatnich 4 taktów)
        hints = s.hints(played[-4:], limit=1) if len(played) >= 2 else \
            ["Patrz na podświetlone pole bicia i graj razem z kliknięciem."]
        y = y0 + 184
        for line in C.wrap_px(t, hints[0], x1 - x0 - 44, 13)[:4]:
            t.put(img, line, (x0 + 22, y), size=13, color=T.TEXT, weight="medium")
            y += 19
        t.put(img, "Spacja – stop", (cx, y1 - 26), size=12, color=T.FAINT, anchor="mt")

    def _panel_rhythm_done(self, img, m: SongModel, s: RhythmSession) -> None:
        t = self.text
        x0, y0, x1, y1 = PANEL
        cx = (x0 + x1) // 2
        st = s.stats()
        t.put(img, "Koniec piosenki!", (x0 + 22, y0 + 18), size=17, color=T.GOOD, weight="bold")
        if m.record:
            T.rrect(img, x1 - 140, y0 + 14, x1 - 22, y0 + 42, 14, T.GOOD_BG)
            t.put(img, "Nowy rekord!", (x1 - 81, y0 + 28), size=13, color=T.GOOD, anchor="mm",
                  weight="bold")
        t.put(img, f"{st['rhythm']:.0%}", (x0 + 100, y0 + 52), size=44, color=T.TEXT,
              anchor="mt", weight="bold")
        t.put(img, "uderzeń w rytm", (x0 + 100, y0 + 104), size=12, color=T.MUTED, anchor="mt")
        t.put(img, f"{st['chords_ok']}/{st['bars']}", (x1 - 90, y0 + 52), size=44,
              color=T.TEXT, anchor="mt", weight="bold")
        t.put(img, "dobrych akordów", (x1 - 90, y0 + 104), size=12, color=T.MUTED, anchor="mt")
        t.put(img, f"trafione {st['hit']}/{st['strums']}  •  pominięte {st['miss']}  •  "
                   f"w pauzach {st['extra']}", (cx, y0 + 130), size=12, color=T.MUTED,
              anchor="mt")
        y = y0 + 158
        for h in s.hints():
            for k, line in enumerate(C.wrap_px(t, h, x1 - x0 - 58, 13)[:3]):
                if k == 0:
                    C.circle(img, (x0 + 28, y + 9), 3, T.ACCENT)
                t.put(img, line, (x0 + 40, y), size=13, color=T.TEXT)
                y += 18
            y += 6
        t.put(img, "Spacja – jeszcze raz", (cx, y1 - 26), size=12, color=T.FAINT, anchor="mt")

    def _panel_wait(self, img, s: SongSession, now: float) -> None:
        """Krok po kroku: które uderzenie teraz, czy akord brzmi dobrze, jak to zrobić."""
        t = self.text
        x0, y0, x1, y1 = PANEL
        cx = (x0 + x1) // 2
        cur = s.current[1] if s.current else ""
        label = short(cur)
        t.put(img, s.current[0] if s.current else "", (x0 + 22, y0 + 18), size=14,
              color=T.MUTED, weight="semibold")
        t.put(img, f"akord {s.index + 1} / {len(s.steps)}", (x1 - 22, y0 + 18), size=14,
              color=T.MUTED, anchor="rt", weight="semibold")
        down = s.stroke_dir() == "D"
        flash = now - s.last_hit_at < 0.25
        ax, ay = x0 + 74, y0 + 104
        C.circle(img, (ax, ay), 44, T.GOOD if flash else T.INK)
        _big_arrow(img, ax, ay, 26, down, T.ON_INK)
        t.put(img, "Uderz", (x0 + 136, y0 + 64), size=15, color=T.MUTED, weight="medium")
        t.put(img, "W DÓŁ" if down else "W GÓRĘ", (x0 + 134, y0 + 82), size=38, color=T.TEXT,
              weight="bold")
        t.put(img, f"uderzenie {s.stroke + 1} z {len(s.strokes)}  •  bicie "
                   f"{s.song.strum.text}", (x0 + 136, y0 + 128), size=12, color=T.MUTED)
        # stan akordu
        y = y0 + 168
        if s.chord_ok:
            T.icon_check(img, x0 + 30, y + 9, 5, T.GOOD, 2)
            msg, col = f"{label} brzmi dobrze – graj dalej bicie", T.GOOD
        elif s.checking():
            msg, col = f"Sprawdzam, czy to {label}…", T.TEXT
        elif now - s.wrong_at < 2.5:
            T.icon_close(img, x0 + 30, y + 9, 4, T.BAD, 2)
            msg, col = f"To nie brzmiało jak {label} – popraw palce i uderz jeszcze raz", T.BAD
        else:
            msg, col = f"Złap {label} – po pierwszym uderzeniu sprawdzę, czy brzmi dobrze", T.WARN
        for k, line in enumerate(C.wrap_px(t, msg, x1 - x0 - 70, 13)[:2]):
            t.put(img, line, (x0 + 44, y + k * 18), size=13, color=col, weight="semibold")
        # wskazówka, jak zrobić to uderzenie
        y = y0 + 208
        tip = C.wrap_px(t, stroke_tip(s, cur), x1 - x0 - 44, 13)[:3]
        for line in tip:
            t.put(img, line, (x0 + 22, y), size=13, color=T.MUTED)
            y += 18
        if len(tip) < 3:
            t.put(img, "Spacja – stop", (cx, y1 - 22), size=12, color=T.FAINT, anchor="mt")

    def _panel_wait_done(self, img, m: SongModel, s: SongSession) -> None:
        t = self.text
        x0, y0, x1, y1 = PANEL
        cx = (x0 + x1) // 2
        t.put(img, "Ukończone!", (x0 + 22, y0 + 18), size=17, color=T.GOOD, weight="bold")
        if m.record:
            T.rrect(img, x1 - 150, y0 + 14, x1 - 22, y0 + 42, 14, T.GOOD_BG)
            t.put(img, "bez poprawek!", (x1 - 86, y0 + 28), size=13, color=T.GOOD, anchor="mm",
                  weight="bold")
        t.put(img, str(s.strokes_done), (cx, y0 + 52), size=48, color=T.TEXT, anchor="mt",
              weight="bold")
        t.put(img, f"zagranych uderzeń  •  {len(s.steps)} akordów", (cx, y0 + 108), size=13,
              color=T.MUTED, anchor="mt")
        t.put(img, "poprawki akordu: " + (str(s.retries) if s.retries else "żadnych"),
              (cx, y0 + 134), size=14, color=T.TEXT if s.retries else T.GOOD, anchor="mt",
              weight="semibold")
        sl = s.slowest_change()
        if sl and sl[2] > 0:
            a, b, _ = sl
            t.put(img, f"najdłużej szła zmiana {short(a)} → {short(b)}", (cx, y0 + 166),
                  size=13, color=T.MUTED, anchor="mt")
            t.put(img, "przećwicz ją w zakładce Ćwiczenia", (cx, y0 + 186), size=12,
                  color=T.FAINT, anchor="mt")
        t.put(img, "Gdy bicie idzie płynnie – spróbuj trybu", (cx, y0 + 214), size=13,
              color=T.TEXT, anchor="mt", weight="medium")
        t.put(img, "„W tempie z biciem” (tempo 60%).", (cx, y0 + 232), size=13,
              color=T.TEXT, anchor="mt", weight="medium")
        t.put(img, "Spacja – jeszcze raz", (cx, y1 - 22), size=12, color=T.FAINT, anchor="mt")


def stroke_tip(s: SongSession, chord: str) -> str:
    """Krótka podpowiedź, jak wykonać bieżące uderzenie."""
    parts = []
    if s.rest_before():
        parts.append("Przed tym uderzeniem pauza (·) – ręka mija struny.")
    if s.stroke_dir() == "D":
        shape = CHORDS_BY_NAME.get(chord)
        first = next((i for i, f in enumerate(shape.frets) if f is not None), 0) if shape else 0
        if first > 0:
            parts.append(f"W dół od struny {string_number(first)} do cienkiej – grubszych "
                         f"nie zahaczaj. Luźny nadgarstek.")
        else:
            parts.append("W dół od grubej struny do cienkiej – luźny nadgarstek, kostka "
                         "lekko pod kątem.")
    else:
        parts.append("W górę – lżej i szybciej; wystarczy zahaczyć 3–4 cienkie struny.")
    return " ".join(parts)


def _guide_title(s: SongSession, cur: str, now: float) -> tuple[str, str]:
    arrow = "↓ w dół" if s.stroke_dir() == "D" else "↑ w górę"
    if not s.chord_ok and now - s.wrong_at < 2.5:
        return f"To nie brzmi jak {cur} – popraw chwyt", "sprawdź palce na diagramie i uderz jeszcze raz"
    if not s.chord_ok:
        return f"Złap {cur} i uderz {arrow}", "czekam na Ciebie – bez pośpiechu"
    return (f"Uderz {arrow}  ({s.stroke + 1}/{len(s.strokes)})",
            "czekam, aż zagrasz – potem pokażę kolejne uderzenie")


def played_ids(progress: Progress) -> set[str]:
    """Piosenki zagrane od ostatniego „wyzeruj zagrane"."""
    return {s.item_id for s in progress.sessions
            if s.kind in ("piosenka", "bicie") and not s.wyzerowana}


def _del_rect(ry: int) -> tuple[int, int, int, int]:
    x1 = C.LIST_CARD[2]
    return (x1 - 50, ry + 10, x1 - 18, ry + ROW_H - 10)


def _edit_rect(ry: int) -> tuple[int, int, int, int]:
    x1 = C.LIST_CARD[2]
    return (x1 - 86, ry + 10, x1 - 54, ry + ROW_H - 10)


def _plus(img, cx, cy, color) -> None:
    from . import draw as cv2
    cv2.line(img, (cx - 6, cy), (cx + 6, cy), color, 2, cv2.LINE_AA)
    cv2.line(img, (cx, cy - 6), (cx, cy + 6), color, 2, cv2.LINE_AA)


def _icon_pause(img, cx, cy, s, color) -> None:
    T.rrect(img, cx - s * 0.85, cy - s, cx - s * 0.25, cy + s, s * 0.2, color)
    T.rrect(img, cx + s * 0.25, cy - s, cx + s * 0.85, cy + s, s * 0.2, color)


def _pause_pair(img, r_restart, r_resume, primary: bool) -> None:
    """Dwa piktogramy po pauzie: ⏮ od początku  •  ▶ dalej od miejsca zatrzymania."""
    x0, y0, x1, y1 = r_restart
    T.rrect(img, x0, y0, x1, y1, 16, T.LIGHT)
    T.icon_to_start(img, (x0 + x1) / 2, (y0 + y1) / 2, 10, T.TEXT)
    x0, y0, x1, y1 = r_resume
    T.rrect(img, x0, y0, x1, y1, 16, T.INK if primary else T.LIGHT)
    T.icon_play(img, (x0 + x1) / 2 + 2, (y0 + y1) / 2, 10, T.ON_INK if primary else T.TEXT)


def _big_arrow(img, cx: int, cy: int, s: int, down: bool, color) -> None:
    from . import draw as cv2
    d = 1 if down else -1
    cv2.line(img, (cx, cy - d * s), (cx, cy + d * (s - 6)), color, 5, cv2.LINE_AA)
    pts = np.array([[cx - 14, cy + d * (s - 14)], [cx, cy + d * (s + 2)],
                    [cx + 14, cy + d * (s - 14)]], np.float64)
    cv2.fillPoly(img, [pts], color, cv2.LINE_AA)


def _arrow(img, cx: int, cy: int, s: int, down: bool, color) -> None:
    """Strzałka bicia: w dół (mocniej) albo w górę."""
    from . import draw as cv2
    d = 1 if down else -1
    cv2.line(img, (cx, cy - d * s), (cx, cy + d * s), color, 2, cv2.LINE_AA)
    pts = np.array([[cx - 6, cy + d * (s - 6)], [cx, cy + d * (s + 1)], [cx + 6, cy + d * (s - 6)]],
                   np.float64)
    cv2.fillPoly(img, [pts], color, cv2.LINE_AA)
