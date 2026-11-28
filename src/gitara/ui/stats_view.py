"""Sekcja „Postępy": liczby, wykres czasu zmian, opanowane akordy, ostatnie sesje."""

from __future__ import annotations

from . import draw as cv2
import numpy as np

from ..chords_db import CHORDS, LEVELS, get_mode, visible_chords, visible_levels
from ..practice import EXERCISES
from ..progress import Progress
from . import common as C
from . import theme as T
from .text import TextRenderer

ROW_Y0, ROW_H = 96, 36
KPI_Y = (24, 124)
CHART = (380, 140, 1232, 440)
TILE_CHORDS = (380, 456, 800, 684)
TILE_RECENT = (816, 456, 1232, 684)


class StatsView:
    def __init__(self, text: TextRenderer):
        self.text = text
        self._key = None
        self._img = None

    def hit(self, x: int, y: int) -> C.Hit | None:
        lx0, _, lx1, _ = C.LIST_CARD
        for i in range(len(EXERCISES) + 1):
            ry = ROW_Y0 + i * ROW_H
            if lx0 + 10 <= x <= lx1 - 10 and ry <= y < ry + ROW_H:
                return C.Hit("select", i)
        return None

    def render(self, filt: int, progress: Progress) -> np.ndarray:
        key = (filt, len(progress.sessions), len(progress.chords_completed), get_mode())
        if key == self._key and self._img is not None:
            return self._img
        img = C.base_two_cards().copy()
        self._draw_list(img, filt, progress)
        self._draw_kpis(img, progress)
        self._draw_chart(img, filt, progress)
        self._draw_chords(img, progress)
        self._draw_recent(img, progress)
        self._key, self._img = key, img
        return img

    def _draw_list(self, img, filt: int, progress: Progress) -> None:
        C.list_header(img, self.text, "Postępy", f"{len(progress.sessions)} sesji zapisanych")
        rows = [("Wszystkie ćwiczenia", None)] + [(e.title, e.id) for e in EXERCISES]
        for i, (title, ex_id) in enumerate(rows):
            if ex_id is None:
                best = progress.best_change()
                sub = ""
            else:
                best = progress.best_avg(ex_id)
                sub = ""
            right = C.fmt_s(best, 1) if best else ""
            C.list_row(img, self.text, ROW_Y0 + i * ROW_H, ROW_H, i if i else None, title, sub,
                       i == filt, right=right)

    def _draw_kpis(self, img, p: Progress) -> None:
        t = self.text
        x0, x1 = CHART[0], CHART[2]
        y0, y1 = KPI_Y
        gap = 16
        w = (x1 - x0 - 3 * gap) // 4
        streak = p.streak_days()
        tiles = [
            ("Czas ćwiczeń", C.fmt_duration(p.total_time_s()) if p.sessions else "0 min"),
            ("Sesje", str(len(p.sessions))),
            ("Najszybsza zmiana", C.fmt_s(p.best_change())),
            ("Seria", f"{streak} " + ("dzień" if streak == 1 else "dni")),
        ]
        for i, (label, val) in enumerate(tiles):
            tx = x0 + i * (w + gap)
            T.rrect(img, tx, y0, tx + w, y1, 20, T.LIGHT)
            t.put(img, label, (tx + 18, y0 + 18), size=13, color=T.MUTED, weight="medium")
            t.put(img, val, (tx + 18, y0 + 44), size=30, color=T.TEXT, weight="bold")

    def _draw_chart(self, img, filt: int, p: Progress) -> None:
        t = self.text
        x0, y0, x1, y1 = CHART
        T.rrect(img, x0, y0, x1, y1, 22, T.LIGHT)
        ex = EXERCISES[filt - 1] if filt > 0 else None
        title = "Średni czas zmiany" + (f"  •  {ex.title}" if ex else "  •  wszystkie ćwiczenia")
        t.put(img, title, (x0 + 22, y0 + 18), size=16, color=T.TEXT, weight="semibold")
        t.put(img, "każda kropka to jedna sesja „Zmiany na czas”  •  niżej = szybciej",
              (x0 + 22, y0 + 42), size=12, color=T.MUTED)
        sessions = [s for s in p.sessions_for(ex.id if ex else None, "zmiany") if s.avg_change]
        sessions = sessions[-24:]
        px0, py0, px1, py1 = x0 + 64, y0 + 78, x1 - 28, y1 - 44
        if not sessions:
            t.put(img, "Brak danych – zrób pierwsze ćwiczenie w zakładce Ćwiczenia",
                  ((x0 + x1) // 2, (py0 + py1) // 2), size=15, color=T.MUTED, anchor="mm")
            return
        vals = [s.avg_change for s in sessions]
        top = max(2.0, max(vals) * 1.15)
        step = 0.5 if top <= 3 else 1.0
        v = 0.0
        while v <= top + 1e-9:
            yy = int(py1 - (py1 - py0) * v / top)
            cv2.line(img, (px0, yy), (px1, yy), T.TRACK, 1, cv2.LINE_AA)
            t.put(img, C.fmt_s(v, 1), (px0 - 10, yy), size=11, color=T.MUTED, anchor="rm")
            v += step
        n = len(vals)
        xs = [px0 + (px1 - px0) * (i / max(1, n - 1)) if n > 1 else (px0 + px1) / 2
              for i in range(n)]
        ys = [py1 - (py1 - py0) * (val / top) for val in vals]
        pts = np.array([[a, b] for a, b in zip(xs, ys)], np.float64)
        if n > 1:
            cv2.polylines(img, [pts], False, T.ACCENT, 2, cv2.LINE_AA)
        best_i = int(np.argmin(vals))
        for i, (a, b) in enumerate(pts):
            col = T.GOOD if i == best_i else T.ACCENT
            C.circle(img, (a, b), 6 if i in (best_i, n - 1) else 4, col)
        t.put(img, sessions[0].started[:10], (px0, py1 + 12), size=11, color=T.MUTED)
        if n > 1:
            t.put(img, sessions[-1].started[:10], (px1, py1 + 12), size=11, color=T.MUTED,
                  anchor="rt")
        if n > 1:
            diff = vals[0] - vals[-1]
            if diff > 0.02:
                msg, col = f"szybciej o {C.fmt_s(diff)} ({diff / vals[0]:.0%}) niż na początku", T.GOOD
            elif diff < -0.02:
                msg, col = f"wolniej o {C.fmt_s(-diff)} niż na początku – rozgrzej się", T.WARN
            else:
                msg, col = "równe tempo – czas przyspieszyć", T.MUTED
            t.put(img, msg, (x1 - 22, y0 + 18), size=13, color=col, anchor="rt",
                  weight="semibold")

    def _draw_chords(self, img, p: Progress) -> None:
        t = self.text
        x0, y0, x1, y1 = TILE_CHORDS
        T.rrect(img, x0, y0, x1, y1, 22, T.LIGHT)
        vis = visible_chords()                     # tylko chwyty z wybranego trybu
        done = [c for c in vis if c.name in p.chords_completed]
        t.put(img, "Opanowane akordy", (x0 + 22, y0 + 18), size=16, color=T.TEXT, weight="semibold")
        t.put(img, f"{len(done)} / {len(vis)}", (x1 - 22, y0 + 18), size=16, color=T.MUTED,
              anchor="rt", weight="semibold")
        y = y0 + 58                                # jeden wiersz na poziom: pasek + opanowane
        groups = ([("Pierwsze kroki", vis)] if get_mode() == 0 else
                  [(LEVELS[lv], [c for c in vis if c.level == lv]) for lv in visible_levels()])
        for name, items in groups:
            ok = [c.name for c in items if c.name in p.chords_completed]
            t.put(img, name, (x0 + 22, y), size=13, color=T.TEXT, weight="semibold")
            t.put(img, f"{len(ok)} / {len(items)}", (x1 - 22, y), size=13, color=T.MUTED,
                  anchor="rt", weight="semibold")
            bx0, bx1, by = x0 + 22, x1 - 22, y + 24
            T.rrect(img, bx0, by, bx1, by + 6, 3, T.TRACK)
            if ok:
                T.rrect(img, bx0, by, bx0 + max(6, (bx1 - bx0) * len(ok) / len(items)), by + 6,
                        3, T.GOOD)
            txt = ", ".join(ok) if ok else "jeszcze żaden – zalicz chwyt w zakładce Chwyty"
            t.put(img, t.fit(txt, bx1 - bx0, 11), (bx0, by + 13), size=11,
                  color=T.GOOD if ok else T.FAINT, weight="medium")
            y += 56

    def _draw_recent(self, img, p: Progress) -> None:
        t = self.text
        x0, y0, x1, y1 = TILE_RECENT
        T.rrect(img, x0, y0, x1, y1, 22, T.LIGHT)
        t.put(img, "Ostatnie sesje", (x0 + 22, y0 + 18), size=16, color=T.TEXT, weight="semibold")
        if not p.sessions:
            t.put(img, "tu pojawi się historia Twoich ćwiczeń", (x0 + 22, y0 + 56), size=13,
                  color=T.MUTED)
            return
        y = y0 + 54
        kinds = {"zmiany": "zmiany", "metronom": "metronom", "piosenka": "piosenka",
                 "bicie": "piosenka z biciem"}
        for s in p.sessions[-5:][::-1]:
            if s.kind == "zmiany":
                res = f"śr. {C.fmt_s(s.avg_change)}"
            elif s.kind == "metronom":
                res = f"{s.hits}/{s.total}  •  {s.bpm} BPM"
            elif s.kind == "bicie":
                res = f"{s.accuracy:.0%} w rytm  •  {s.bpm} BPM"
            else:
                res = C.fmt_duration(s.duration_s)
            t.put(img, s.started[5:10].replace("-", "."), (x0 + 22, y), size=12, color=T.FAINT,
                  weight="medium")
            t.put(img, t.fit(s.title, 150, 13, "semibold"), (x0 + 70, y), size=13,
                  color=T.TEXT, weight="semibold")
            t.put(img, kinds.get(s.kind, s.kind), (x0 + 70, y + 17), size=11, color=T.MUTED)
            t.put(img, res, (x1 - 22, y + 6), size=13, color=T.TEXT, anchor="rt", weight="medium")
            y += 34
