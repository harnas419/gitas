"""Piosenki → „Zbuduj piosenkę": edytor z klocków (jak w Scratchu), w spokojnych szarościach.

Piosenka to stos klocków-części: Wstęp, Zwrotka, Przed refrenem, Refren, Przejście, Solo,
Zakończenie. Każdy klocek:
  - ma w środku akordy (klik w akord z palety = dopisz do zaznaczonego klocka),
  - mówi, ile razy go powtórzyć („− 2× +") albo „∞ do Dalej" – wtedy w czasie gry część
    kręci się w kółko, dopóki nie naciśniesz „Dalej",
  - da się przesunąć (˄ ˅), skopiować (⧉) i usunąć (×).
Klik w akord w klocku zaznacza go – wtedy ‹ › przesuwa, „usuń akord" kasuje.

Bicie budujesz sam: wybierasz metrum (4/4, 3/4, 6/8) i klikasz pola – każde kliknięcie
zmienia pole: ↓ (w dół) → ↑ (w górę) → · (pauza). „Wzór" wstawia gotowe bicie.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field

import numpy as np

from ..chords_db import short_name, CHORDS
from ..songs import CATEGORIES, METER_PRESETS, METER_SLOTS, METERS, PART_TYPES
from . import common as C
from . import theme as T
from .text import TextRenderer

MAX_PARTS, MAX_PART_CHORDS, MAX_REPEAT = 24, 24, 16
X0, X1 = 380, 1232
ED_CANCEL = (906, 36, 1064, 84)
ED_SAVE = (1076, 36, 1232, 84)
ED_TITLE = (377, 46, 880, 94)
ED_ARTIST = (380, 98, 880, 120)
SEG_CAT_ED = (906, 96, 1232, 124)               # kategoria – pod przyciskami
PARTS_Y, PARTS_H = 160, 28                      # „+ Zwrotka"…
PAL_Y, PAL_H, PAL_COLS, PAL_GAP = 214, 26, 13, 6  # akordy (jeden poziom: do 26 chwytów)
PAL_LEVELS = ["Podstawowe", "Średnie", "Pro"]
# poziom chwytów w palecie – lekkie zakładki tekstowe w linii podpisu „Akordy"
PAL_LEVEL_RECTS = [(X1 - 250, PAL_Y - 22, X1 - 150, PAL_Y - 4),
                   (X1 - 140, PAL_Y - 22, X1 - 62, PAL_Y - 4),
                   (X1 - 52, PAL_Y - 22, X1, PAL_Y - 4)]
PAL_SEARCH_BTN = (X1 - 290, PAL_Y - 24, X1 - 260, PAL_Y - 2)     # lupa przy palecie
PAL_SEARCH_FIELD = (X1 - 340, PAL_Y - 25, X1, PAL_Y - 1)
STRUM_Y = 302                                   # bicie: metrum • pola • wzór • tempo
SEG_METER = (X0, STRUM_Y, 548, STRUM_Y + 34)
SLOT_X0, SLOT_W, SLOT_GAP = 562, 34, 6
BTN_PATTERN = (896, STRUM_Y, 976, STRUM_Y + 34)
TEMPO_MINUS, TEMPO_PLUS = (1004, STRUM_Y + 17), (1112, STRUM_Y + 17)
VIEW_TOP, VIEW_BOTTOM = 366, 606                # przewijany stos klocków
HEAD_H, TILE_W, TILE_H, TILE_GAP, FOOT_H, BLOCK_GAP = 36, 56, 34, 8, 28, 8
LABEL = 11                                      # rozmiar podpisów sekcji


@dataclass
class SongDraft:
    song_id: str | None = None           # None = nowa piosenka
    tytul: str = "Moja piosenka"
    wykonawca: str = ""
    kategoria: int = 0
    parts: list[dict] = field(default_factory=list)   # [{typ, chwyty, powtorz}] (0 = do Dalej)
    meter: str = "4/4"
    pattern: str = METER_PRESETS["4/4"][0]            # D = ↓, U = ↑, - = pauza
    preset_i: int = 0
    bpm: int = 80
    sel_part: int | None = None
    sel_chord: int | None = None
    pending_delete: int | None = None
    scroll: float = 0.0
    note: str = ""
    pal_level: int = 0                   # które chwyty widać w palecie
    search: str | None = None            # lupa nad paletą (None = schowana)

    def total_chords(self) -> int:
        return sum(len(p["chwyty"]) for p in self.parts)

    def as_dict(self, song_id: str) -> dict:
        parts = [{"typ": p["typ"], "chwyty": list(p["chwyty"]), "powtorz": int(p["powtorz"])}
                 for p in self.parts if p["chwyty"]]
        return {"id": song_id, "tytul": self.tytul, "wykonawca": self.wykonawca,
                "kategoria": ["polskie", "zagraniczne", "kolędy"][self.kategoria],
                "czesci": parts, "bicie": self.pattern, "metrum": self.meter, "bpm": self.bpm}


def short(name: str) -> str:
    return short_name(name)


def counts(meter: str) -> list[str]:
    if meter == "6/8":
        return [str(i + 1) for i in range(6)]
    return [c for b in range(METER_SLOTS[meter] // 2) for c in (str(b + 1), "i")]


# ---------------------------------------------------------------- geometria
def part_buttons() -> list[tuple[str, tuple[int, int, int, int]]]:
    n = len(PART_TYPES)
    w = (X1 - X0 - 6 * (n - 1)) / n
    return [(typ, (int(X0 + i * (w + 6)), PARTS_Y, int(X0 + i * (w + 6) + w), PARTS_Y + PARTS_H))
            for i, typ in enumerate(PART_TYPES)]


def pal_tabs() -> list[int]:
    """Zakładki poziomów w palecie (tylko z widocznymi chwytami; w Pierwszych krokach brak)."""
    from ..chords_db import get_mode, visible_levels
    return [] if get_mode() == 0 else visible_levels()


def palette_rects(level: int = 0, search: str | None = None
                  ) -> list[tuple[str, tuple[int, int, int, int]]]:
    from . import chord_list as CL
    w = (X1 - X0 - PAL_GAP * (PAL_COLS - 1)) / PAL_COLS
    out = []
    from ..chords_db import get_mode, visible_chords
    if search is not None and search.strip():
        items = [CHORDS[i] for i in CL.search_results(search)]
    elif get_mode() == 0:                          # Pierwsze kroki: wszystkie 14 naraz
        items = visible_chords()
    else:
        lv = level if level in pal_tabs() else (pal_tabs() or [0])[0]
        items = [c for c in visible_chords() if c.level == lv]
    for i, c in enumerate(items[:PAL_COLS * 2]):
        r, k = divmod(i, PAL_COLS)
        xa = X0 + k * (w + PAL_GAP)
        ya = PAL_Y + r * (PAL_H + PAL_GAP)
        out.append((c.name, (int(xa), ya, int(xa + w), ya + PAL_H)))
    return out


def slot_rects(d: SongDraft) -> list[tuple[int, int, int, int]]:
    return [(SLOT_X0 + k * (SLOT_W + SLOT_GAP), STRUM_Y, SLOT_X0 + k * (SLOT_W + SLOT_GAP) + SLOT_W,
             STRUM_Y + 34) for k in range(len(d.pattern))]


def _per_row() -> int:
    return (X1 - X0 - 32 + TILE_GAP) // (TILE_W + TILE_GAP)


def _block_height(p: dict, selected: bool) -> int:
    rows = max(1, (len(p["chwyty"]) + _per_row() - 1) // _per_row())
    return HEAD_H + 4 + rows * (TILE_H + TILE_GAP) + (FOOT_H + 6 if selected else 6)


def layout(d: SongDraft) -> list[dict]:
    """Położenie klocków (w punktach ekranu, po przewinięciu)."""
    out = []
    y = VIEW_TOP - d.scroll
    for i, p in enumerate(d.parts):
        sel = i == d.sel_part
        h = _block_height(p, sel)
        ctrl = {}
        x = X1 - 10
        for name in ("del", "dup", "down", "up"):
            ctrl[name] = (x - 26, int(y + 6), x, int(y + HEAD_H - 6))
            x -= 30
        x -= 14
        ctrl["loop"] = (x - 92, int(y + 7), x, int(y + HEAD_H - 7))
        x -= 104
        ctrl["plus"] = (x - 22, int(y + 7), x, int(y + HEAD_H - 7))
        x -= 22
        ctrl["count"] = (x - 34, int(y + 7), x, int(y + HEAD_H - 7))
        x -= 34
        ctrl["minus"] = (x - 22, int(y + 7), x, int(y + HEAD_H - 7))
        tiles = []
        for k in range(len(p["chwyty"])):
            r, c = divmod(k, _per_row())
            tx = X0 + 20 + c * (TILE_W + TILE_GAP)
            ty = y + HEAD_H + 2 + r * (TILE_H + TILE_GAP)
            tiles.append((int(tx), int(ty), int(tx + TILE_W), int(ty + TILE_H)))
        foot = {}
        if sel:
            fy = int(y + h - FOOT_H - 4)
            foot = {"cleft": (X0 + 20, fy, X0 + 50, fy + 24),
                    "cright": (X0 + 56, fy, X0 + 86, fy + 24),
                    "cdel": (X0 + 92, fy, X0 + 196, fy + 24)}
        out.append({"i": i, "rect": (X0, int(y), X1, int(y + h)),
                    "head": (X0, int(y), X1, int(y + HEAD_H)), "ctrl": ctrl, "tiles": tiles,
                    "foot": foot})
        y += h + BLOCK_GAP
    return out


def content_height(d: SongDraft) -> float:
    return sum(_block_height(p, i == d.sel_part) + BLOCK_GAP for i, p in enumerate(d.parts)) + 30


# ---------------------------------------------------------------- klikanie
def hit(x: int, y: int, d: SongDraft) -> C.Hit | None:
    for rect, act in ((ED_SAVE, "ed_save"), (ED_CANCEL, "ed_cancel"), (ED_TITLE, "ed_title"),
                      (ED_ARTIST, "ed_artist"), (BTN_PATTERN, "ed_pattern")):
        if C.inside(x, y, rect):
            return C.Hit(act)
    for i, r in enumerate(C.seg_rects(SEG_CAT_ED, len(CATEGORIES))):
        if C.inside(x, y, r):
            return C.Hit("ed_cat", i)
    for typ, r in part_buttons():
        if C.inside(x, y, r):
            return C.Hit("ed_part", typ)
    if d.search is not None:
        fx0, fy0, fx1, fy1 = PAL_SEARCH_FIELD
        if C.inside(x, y, (fx1 - 30, fy0, fx1, fy1)):
            return C.Hit("search_close")
        if C.inside(x, y, PAL_SEARCH_FIELD):
            return C.Hit("noop")
    else:
        if C.inside(x, y, PAL_SEARCH_BTN):
            return C.Hit("search_open")
        for i in pal_tabs():
            if C.inside(x, y, PAL_LEVEL_RECTS[i]):
                return C.Hit("ed_pal_level", i)
    for name, r in palette_rects(d.pal_level, d.search):
        if C.inside(x, y, r):
            return C.Hit("ed_add", name)
    for i, r in enumerate(C.seg_rects(SEG_METER, len(METERS))):
        if C.inside(x, y, r):
            return C.Hit("ed_meter", METERS[i])
    for k, r in enumerate(slot_rects(d)):
        if C.inside(x, y, r):
            return C.Hit("ed_slot", k)
    for (cx, cy), dv in ((TEMPO_MINUS, -5), (TEMPO_PLUS, 5)):
        if (x - cx) ** 2 + (y - cy) ** 2 <= 16 ** 2:
            return C.Hit("ed_bpm", dv)
    if not (VIEW_TOP <= y < VIEW_BOTTOM):
        return None
    for b in layout(d):
        i = b["i"]
        for name, r in b["ctrl"].items():
            if C.inside(x, y, r):
                return C.Hit("ed_" + name, i)
        for name, r in b["foot"].items():
            if C.inside(x, y, r):
                return C.Hit("ed_" + name, i)
        for k, r in enumerate(b["tiles"]):
            if C.inside(x, y, r):
                return C.Hit("ed_tile", (i, k))
        if C.inside(x, y, b["rect"]):
            return C.Hit("ed_block", i)
    return None


# ---------------------------------------------------------------- zmiany
def apply(d: SongDraft, a: str, idx) -> None:
    """Zmiany w klockach i biciu (bez okienek – te robi aplikacja)."""
    d.note = ""
    if a != "ed_del":
        d.pending_delete = None
    if a == "ed_pal_level":
        d.pal_level = int(idx)
        return
    if a == "ed_part":
        if len(d.parts) >= MAX_PARTS:
            d.note = f"Najwyżej {MAX_PARTS} części"
            return
        at = d.sel_part + 1 if d.sel_part is not None else len(d.parts)
        d.parts.insert(at, {"typ": idx, "chwyty": [], "powtorz": 1})
        d.sel_part, d.sel_chord = at, None
        _show(d, at)
    elif a == "ed_add":
        if not d.parts:
            d.parts.append({"typ": "Zwrotka", "chwyty": [], "powtorz": 1})
        if d.sel_part is None:
            d.sel_part = len(d.parts) - 1
        p = d.parts[d.sel_part]
        if len(p["chwyty"]) >= MAX_PART_CHORDS:
            d.note = f"W jednej części najwyżej {MAX_PART_CHORDS} akordów"
            return
        at = d.sel_chord + 1 if d.sel_chord is not None else len(p["chwyty"])
        p["chwyty"].insert(at, idx)
        if d.sel_chord is not None:
            d.sel_chord = at
        _show(d, d.sel_part)
    elif a == "ed_block":
        if d.sel_part == idx and d.sel_chord is None:
            d.sel_part = None
        else:
            d.sel_part, d.sel_chord = idx, None
    elif a == "ed_tile":
        i, k = idx
        d.sel_part, d.sel_chord = (i, None) if (d.sel_part, d.sel_chord) == (i, k) else (i, k)
    elif a in ("ed_minus", "ed_plus", "ed_count"):
        p = d.parts[idx]
        n = p["powtorz"] or p.get("_n", 1)
        step = 1 if a == "ed_plus" else -1 if a == "ed_minus" else 0
        p["powtorz"] = int(np.clip(n + step, 1, MAX_REPEAT))
        d.sel_part = idx
    elif a == "ed_loop":
        p = d.parts[idx]
        if p["powtorz"] == 0:
            p["powtorz"] = p.pop("_n", 1)
        else:
            p["_n"], p["powtorz"] = p["powtorz"], 0
        d.sel_part = idx
    elif a in ("ed_up", "ed_down"):
        j = idx + (-1 if a == "ed_up" else 1)
        if 0 <= j < len(d.parts):
            d.parts[idx], d.parts[j] = d.parts[j], d.parts[idx]
            d.sel_part, d.sel_chord = j, None
    elif a == "ed_dup":
        if len(d.parts) < MAX_PARTS:
            d.parts.insert(idx + 1, copy.deepcopy(d.parts[idx]))
            d.sel_part, d.sel_chord = idx + 1, None
            _show(d, idx + 1)
    elif a == "ed_del":
        if d.parts[idx]["chwyty"] and d.pending_delete != idx:
            d.pending_delete = idx                 # pierwsze kliknięcie: „Usuń?"
            return
        del d.parts[idx]
        d.pending_delete = None
        d.sel_part, d.sel_chord = (min(idx, len(d.parts) - 1) if d.parts else None), None
    elif a in ("ed_cleft", "ed_cright") and d.sel_chord is not None:
        ch = d.parts[idx]["chwyty"]
        k = d.sel_chord
        j = k + (-1 if a == "ed_cleft" else 1)
        if 0 <= j < len(ch):
            ch[k], ch[j] = ch[j], ch[k]
            d.sel_chord = j
    elif a == "ed_cdel" and d.sel_chord is not None:
        ch = d.parts[idx]["chwyty"]
        del ch[d.sel_chord]
        d.sel_chord = min(d.sel_chord, len(ch) - 1) if ch else None
    elif a == "ed_meter":
        if idx != d.meter:
            d.meter, d.preset_i = idx, 0
            d.pattern = METER_PRESETS[idx][0]
    elif a == "ed_slot":
        k = int(idx)
        nxt = {"D": "U", "U": "-", "-": "D"}[d.pattern[k]]      # ↓ → ↑ → · → ↓
        d.pattern = d.pattern[:k] + nxt + d.pattern[k + 1:]
    elif a == "ed_pattern":
        presets = METER_PRESETS[d.meter]
        d.preset_i = (d.preset_i + 1) % len(presets) if d.pattern in presets else 0
        d.pattern = presets[d.preset_i]
    elif a == "ed_cat":
        d.kategoria = int(idx)
    elif a == "ed_bpm":
        d.bpm = int(np.clip(d.bpm + int(idx), 40, 200))
    d.scroll = C.clamp_scroll(d.scroll, content_height(d), VIEW_BOTTOM - VIEW_TOP)


def _show(d: SongDraft, i: int) -> None:
    """Przewiń tak, żeby było widać klocek i."""
    top = sum(_block_height(p, k == d.sel_part) + BLOCK_GAP for k, p in enumerate(d.parts[:i]))
    h = _block_height(d.parts[i], i == d.sel_part)
    d.scroll = C.scroll_to_show(d.scroll, top, top + h, VIEW_BOTTOM - VIEW_TOP)


# ---------------------------------------------------------------- rysowanie
def _label(img, t: TextRenderer, text: str, y: int) -> None:
    t.put(img, text.upper(), (X0, y), size=LABEL, color=T.FAINT, weight="semibold")


def draw(img, t: TextRenderer, d: SongDraft) -> None:
    n = d.total_chords()
    t.put(img, ("Edytujesz swoją piosenkę" if d.song_id else "Nowa piosenka") +
          f"  •  {len(d.parts)} części  •  {n} akordów", (380, 24), size=13, color=T.MUTED,
          weight="medium")
    tw, _ = t.put(img, t.fit(d.tytul, ED_TITLE[2] - 420, 34, "bold"), (377, ED_TITLE[1]),
                  size=34, color=T.TEXT, weight="bold")
    T.icon_pencil(img, 377 + tw + 18, ED_TITLE[1] + 24, 8, T.FAINT, 1)
    aw, _ = t.put(img, d.wykonawca or "dodaj wykonawcę", (380, ED_ARTIST[1] + 2), size=14,
                  color=T.MUTED if d.wykonawca else T.FAINT, weight="medium")
    T.icon_pencil(img, 380 + aw + 14, ED_ARTIST[1] + 11, 6, T.FAINT, 1)
    C.pill(img, t, ED_CANCEL, "Anuluj", primary=False, size=15)
    C.pill(img, t, ED_SAVE, "Zapisz",
           icon=lambda im, cx, cy, c: T.icon_check(im, cx, cy, 5, c, 2), size=16)
    C.segmented(img, t, SEG_CAT_ED, CATEGORIES, d.kategoria, size=11)
    if d.note:
        t.put(img, d.note, (X1, PARTS_Y - 22), size=12, color=T.WARN, anchor="rt",
              weight="semibold")
    # dodaj część
    _label(img, t, "Dodaj część", PARTS_Y - 18)
    for typ, (a, b, c, e) in part_buttons():
        T.rrect(img, a, b, c, e, 10, T.LIGHT)
        t.put(img, t.fit("+ " + typ, c - a - 10, 13, "medium"), ((a + c) // 2, (b + e) // 2),
              size=13, color=T.TEXT, anchor="mm", weight="medium")
    # akordy
    _label(img, t, "Akordy – dopisują się do zaznaczonej części", PAL_Y - 18)
    from . import chord_list as CL
    import time as _time
    if d.search is not None:
        CL.draw_search_field(img, t, PAL_SEARCH_FIELD, d.search, _time.monotonic(), size=12)
        if d.search.strip() and not palette_rects(d.pal_level, d.search):
            t.put(img, "Nie ma takiego chwytu – spróbuj np. Am, fis, sus, barré", (X0, PAL_Y + 4),
                  size=13, color=T.MUTED)
    else:
        a, b, c, e = PAL_SEARCH_BTN
        T.icon_search(img, (a + c) / 2, (b + e) / 2, 5, T.MUTED, 1.5)
        tabs = pal_tabs()
        cur = d.pal_level if d.pal_level in tabs else (tabs or [0])[0]
        for i in tabs:
            a, b, c, e = PAL_LEVEL_RECTS[i]
            on = i == cur
            if on:
                T.rrect(img, a, b, c, e, (e - b) // 2, T.LIGHT)
            t.put(img, PAL_LEVELS[i], ((a + c) // 2, (b + e) // 2), size=12,
                  color=T.TEXT if on else T.MUTED, anchor="mm",
                  weight="semibold" if on else "medium")
    for name, (a, b, c, e) in palette_rects(d.pal_level, d.search):
        T.rrect(img, a, b, c, e, PAL_H // 2, T.LIGHT)
        label = name.replace(" (łatwy)", " łatw.").replace(" (barré)", " bar.")
        t.put(img, t.fit(label, c - a - 6, 13, "semibold"), ((a + c) // 2, (b + e) // 2),
              size=13, color=T.TEXT, anchor="mm", weight="semibold")
    # bicie
    _label(img, t, "Bicie – kliknij pole: ↓ → ↑ → pauza", STRUM_Y - 18)
    C.segmented(img, t, SEG_METER, METERS, METERS.index(d.meter), size=12)
    cnt = counts(d.meter)
    for k, (a, b, c, e) in enumerate(slot_rects(d)):
        ch = d.pattern[k]
        T.rrect(img, a, b, c, e, 9, T.INK if ch != "-" else T.LIGHT)
        fg = T.ON_INK if ch != "-" else T.FAINT
        t.put(img, cnt[k], ((a + c) // 2, b + 3), size=9, color=fg if ch != "-" else T.MUTED,
              anchor="mt", weight="semibold")
        cx, cy = (a + c) / 2, b + 23
        if ch == "D":
            _arrow(img, cx, cy, 6, True, fg)
        elif ch == "U":
            _arrow(img, cx, cy, 6, False, fg)
        else:
            C.circle(img, (cx, cy), 2, T.FAINT)
    a, b, c, e = BTN_PATTERN
    T.rrect(img, a, b, c, e, 12, T.LIGHT)
    t.put(img, "wzór ↻", ((a + c) // 2, (b + e) // 2), size=12, color=T.TEXT, anchor="mm",
          weight="semibold")
    C.round_button(img, TEMPO_MINUS, 14, "minus")
    C.round_button(img, TEMPO_PLUS, 14, "plus")
    t.put(img, f"{d.bpm} BPM", ((TEMPO_MINUS[0] + TEMPO_PLUS[0]) // 2, TEMPO_MINUS[1]), size=13,
          color=T.TEXT, anchor="mm", weight="semibold")
    # części (przewijany stos)
    _label(img, t, "Układ piosenki", VIEW_TOP - 18)
    stack = img.copy()
    _draw_stack(stack, t, d)
    C.paste_region(img, stack, X0 - 4, VIEW_TOP, X1 + 4, VIEW_BOTTOM)
    C.scrollbar(img, X1 + 12, VIEW_TOP, VIEW_BOTTOM, content_height(d), d.scroll)


def _arrow(img, cx, cy, s, down: bool, color) -> None:
    from . import draw as cv2
    dd = 1 if down else -1
    cv2.line(img, (cx, cy - dd * s), (cx, cy + dd * s), color, 2, cv2.LINE_AA)
    pts = np.array([[cx - 4, cy + dd * (s - 4)], [cx, cy + dd * (s + 1)],
                    [cx + 4, cy + dd * (s - 4)]], np.float64)
    cv2.fillPoly(img, [pts], color, cv2.LINE_AA)


def _draw_stack(img, t: TextRenderer, d: SongDraft) -> None:
    from . import draw as cv2
    if not d.parts:
        T.rrect_outline(img, X0, VIEW_TOP + 4, X1, VIEW_TOP + 74, 14, T.LINE, 1)
        t.put(img, "Dodaj pierwszą część (np. „+ Zwrotka”), a potem klikaj akordy",
              ((X0 + X1) // 2, VIEW_TOP + 39), size=14, color=T.MUTED, anchor="mm")
        return
    for b in layout(d):
        i, p = b["i"], d.parts[b["i"]]
        x0, y0, x1, y1 = b["rect"]
        if y1 < VIEW_TOP - 10 or y0 > VIEW_BOTTOM + 10:
            continue
        sel = i == d.sel_part
        rep = p["powtorz"]
        # spokojna karta: cienki pasek z lewej (biały = zaznaczona część)
        T.rrect(img, x0, y0, x1, y1, 12, T.CARD_2)
        if sel:
            T.rrect_outline(img, x0, y0, x1, y1, 12, T.FAINT, 1)
        T.rrect(img, x0 + 6, y0 + 8, x0 + 9, y1 - 8, 1.5, T.INK if sel else T.TRACK)
        tw, _ = t.put(img, p["typ"], (x0 + 20, y0 + HEAD_H // 2), size=15, color=T.TEXT,
                      anchor="lm", weight="semibold")
        if rep == 0:
            info = "∞ powtarzaj aż do Dalej"
        else:
            info = f"{rep}×" if rep > 1 else ""
        if info:
            t.put(img, info, (x0 + 32 + tw, y0 + HEAD_H // 2), size=12, color=T.MUTED,
                  anchor="lm", weight="medium")
        ctrl = b["ctrl"]
        # powtórzenia: − 2× +
        for name in ("minus", "plus"):
            a, bb, c, e = ctrl[name]
            cx, cy = (a + c) / 2, (bb + e) / 2
            C.circle(img, (cx, cy), 10, T.LIGHT)
            fg = T.TEXT if rep else T.FAINT
            cv2.line(img, (cx - 4, cy), (cx + 4, cy), fg, 2, cv2.LINE_AA)
            if name == "plus":
                cv2.line(img, (cx, cy - 4), (cx, cy + 4), fg, 2, cv2.LINE_AA)
        a, bb, c, e = ctrl["count"]
        t.put(img, f"{rep}×" if rep else "–", ((a + c) // 2, (bb + e) // 2), size=13,
              color=T.TEXT if rep else T.FAINT, anchor="mm", weight="semibold")
        a, bb, c, e = ctrl["loop"]
        T.rrect(img, a, bb, c, e, 10, T.INK if rep == 0 else T.LIGHT)
        t.put(img, "∞ do Dalej", ((a + c) // 2, (bb + e) // 2), size=12,
              color=T.ON_INK if rep == 0 else T.MUTED, anchor="mm", weight="semibold")
        for name in ("up", "down", "dup", "del"):
            a, bb, c, e = ctrl[name]
            cx, cy = (a + c) / 2, (bb + e) / 2
            if name == "del" and d.pending_delete == i:
                T.rrect(img, a - 30, bb, c, e, 8, T.BAD_BG)
                t.put(img, "Usuń?", ((a - 30 + c) // 2, (bb + e) // 2), size=11, color=T.BAD,
                      anchor="mm", weight="bold")
                continue
            if name == "dup":                      # dwie kartki = kopiuj
                T.rrect_outline(img, cx - 6, cy - 6, cx + 2, cy + 2, 2, T.MUTED, 1)
                T.rrect_outline(img, cx - 2, cy - 2, cx + 6, cy + 6, 2, T.MUTED, 1)
            elif name == "del":
                T.icon_close(img, cx, cy, 4.5, T.MUTED, 2)
            else:
                T.icon_chevron(img, cx, cy, 5, name, T.MUTED, 2)
        if not p["chwyty"]:
            t.put(img, "kliknij akordy powyżej – dopiszą się tutaj" if sel else
                  "pusta część – zaznacz ją i klikaj akordy",
                  (x0 + 20, y0 + HEAD_H + 8), size=12, color=T.FAINT)
        for k, (a, bb, c, e) in enumerate(b["tiles"]):
            lab = short(p["chwyty"][k])
            on = sel and d.sel_chord == k
            T.rrect(img, a, bb, c, e, 9, T.INK if on else T.LIGHT)
            t.put(img, lab, ((a + c) // 2, (bb + e) // 2), size=15 if len(lab) <= 3 else 12,
                  color=T.ON_INK if on else T.TEXT, anchor="mm", weight="semibold")
        if b["foot"]:
            ok = d.sel_chord is not None
            for name, (a, bb, c, e) in b["foot"].items():
                T.rrect(img, a, bb, c, e, 8, T.LIGHT)
                fg = T.TEXT if ok else T.FAINT
                if name == "cdel":
                    t.put(img, "usuń akord", ((a + c) // 2, (bb + e) // 2), size=12, color=fg,
                          anchor="mm", weight="medium")
                else:
                    T.icon_chevron(img, (a + c) / 2, (bb + e) / 2, 5,
                                   "left" if name == "cleft" else "right", fg, 2)
            t.put(img, "zaznaczony akord – ‹ › przesuwa" if ok else
                  "kliknij akord, żeby go przesunąć albo usunąć",
                  (b["foot"]["cdel"][2] + 12, b["foot"]["cdel"][1] + 12), size=11,
                  color=T.FAINT, anchor="lm")
