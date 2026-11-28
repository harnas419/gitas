"""Przewijana lista chwytów podzielona na poziomy (Podstawowe / Średniozaawansowane /
Profesjonalne) i wyszukiwarka chwytów (lupa). Używają jej „Chwyty", „Własne",
filtr losowych chwytów w „Ćwiczeniach" i paleta w edytorze piosenek."""

from __future__ import annotations

from ..chords_db import CHORDS, LEVELS, ChordShape, get_mode, visible_names
from ..theory import CHORD_QUALITIES, NOTE_NAMES, TEMPLATES_BY_NAME, pl
from . import common as C
from . import theme as T
from .text import TextRenderer

HEAD_H = 32                      # nagłówek poziomu
SEARCH_CHARS = set("abcdefghijklmnopqrstuvwxyz0123456789#/()+ -")


def chord_subtitle(shape: ChordShape) -> str:
    tpl = TEMPLATES_BY_NAME[shape.template]
    root = "B" if tpl.root == 10 else pl(NOTE_NAMES[tpl.root])   # polskie B (ang. B♭)
    q = CHORD_QUALITIES[tpl.quality]["name"]
    return f"{root} {q}" if q.startswith("z ") else f"{root}-{q}"


# ------------------------------------------------------------------ wyszukiwanie
def normalize_query(q: str) -> str:
    """„fis" → „f#", „cism" → „c#m" (polskie nazwy), małe litery, bez spacji na brzegach."""
    q = q.strip().lower()
    for root in "cdfga":
        if q.startswith(root + "is"):
            q = root + "#" + q[3:]
    return q


def matches(c: ChordShape, query: str | None) -> bool:
    q = normalize_query(query or "")
    if not q:
        return True
    name = c.name.lower()
    if name.startswith(q) or (len(q) >= 2 and q in name):
        return True
    return len(q) >= 3 and q in chord_subtitle(c).lower()


def search_results(query: str | None) -> list[int]:
    """Indeksy pasujących chwytów: najpierw te, których nazwa zaczyna się od wpisanego
    tekstu (dokładne trafienie na samej górze), potem reszta – w kolejności poziomów."""
    q = normalize_query(query or "")
    vis = visible_names()                      # chwyty ponad wybrany tryb są niewidoczne
    idx = [i for i, c in enumerate(CHORDS) if c.name in vis and matches(c, q)]
    if not q:
        return idx
    return sorted(idx, key=lambda i: (CHORDS[i].name.lower() != q,
                                      not CHORDS[i].name.lower().startswith(q)))


def add_char(query: str, key: int) -> str | None:
    """Klawisz w polu wyszukiwania → nowy tekst (None = to nie był znak do wpisania)."""
    if key in (8, 127):
        return query[:-1]
    if 32 <= key < 127 and chr(key).lower() in SEARCH_CHARS and len(query) < 14:
        return query + chr(key)
    return None


# ------------------------------------------------------------------ lista
def entries(row_h: int, query: str | None = None) -> list[tuple[str, int, float, int]]:
    """[(rodzaj, wartość, y w treści, numer)]: ("head", poziom, …), ("row", indeks, …)
    albo ("empty", 0, …) gdy nic nie pasuje do wyszukiwania."""
    out, y = [], 0.0
    keep = set(search_results(query))
    for lv in range(len(LEVELS)):
        idx = [i for i, c in enumerate(CHORDS) if c.level == lv and i in keep]
        if not idx:
            continue
        if get_mode() == 0 and lv > 0:          # Pierwsze kroki: jedna lista, bez podziału
            for i in idx:
                out.append(("row", i, y, sum(1 for e in out if e[0] == "row") + 1))
                y += row_h
            continue
        out.append(("head", lv if get_mode() else -1, y, 0))
        y += HEAD_H
        for k, i in enumerate(idx):
            out.append(("row", i, y, k + 1))
            y += row_h
    if not out:
        out.append(("empty", 0, 0.0, 0))
    return out


def content_height(row_h: int, query: str | None = None) -> float:
    last = entries(row_h, query)[-1]
    return last[2] + (row_h if last[0] == "row" else HEAD_H if last[0] == "head" else 60) + 6


def row_top(idx: int, row_h: int, query: str | None = None) -> float | None:
    for kind, v, y, _ in entries(row_h, query):
        if kind == "row" and v == idx:
            return y
    return None


def scroll_to(idx: int, scroll: float, row_h: int, view_h: float,
              query: str | None = None) -> float:
    """Przewinięcie, przy którym chwyt idx jest widoczny (razem z nagłówkiem poziomu,
    gdy to pierwszy chwyt poziomu)."""
    y = row_top(idx, row_h, query)
    if y is None:
        return scroll
    top = y
    for kind, v, ey, _ in entries(row_h, query):
        if kind == "head" and ey + HEAD_H == y:
            top = ey
    s = C.scroll_to_show(scroll, top, y + row_h, view_h)
    return C.clamp_scroll(s, content_height(row_h, query), view_h)


def hit(x: float, y: float, top: int, bottom: int, scroll: float, row_h: int,
        query: str | None = None) -> int | None:
    lx0, _, lx1, _ = C.LIST_CARD
    if not (lx0 + 10 <= x <= lx1 - 10 and top <= y < bottom):
        return None
    cy = y - top + scroll
    for kind, v, ey, _ in entries(row_h, query):
        if kind == "row" and ey <= cy < ey + row_h:
            return v
    return None


def draw(img, text: TextRenderer, top: int, bottom: int, scroll: float, row_h: int,
         row_fn, strip: C.ScrollStrip, key, query: str | None = None) -> None:
    """Rysuje listę przez „taśmę" (płynne przewijanie). row_fn(dst, y, idx, numer) rysuje
    jeden wiersz w punktach treści; key = wszystko, od czego zależy wygląd wierszy."""
    x0, _, x1, _ = C.LIST_CARD
    ents = entries(row_h, query)
    h = content_height(row_h, query)

    def draw_all(dst) -> None:
        for kind, v, y, num in ents:
            if kind == "head":
                vis = visible_names()
                n = (len(vis) if v < 0 else
                     sum(1 for c in CHORDS if c.level == v and c.name in vis))
                label = "PIERWSZE KROKI" if v < 0 else LEVELS[v].upper()
                text.put(dst, label, (x0 + 26, y + HEAD_H - 11), size=11,
                         color=T.MUTED, anchor="lm", weight="bold")
                text.put(dst, str(n), (x1 - 26, y + HEAD_H - 11), size=11, color=T.FAINT,
                         anchor="rm", weight="semibold")
                T.dotted_underline(dst, x0 + 26, x1 - 26, y + HEAD_H - 1, T.TRACK)
            elif kind == "empty":
                text.put(dst, "Nie ma takiego chwytu", (x0 + 26, y + 22), size=14,
                         color=T.MUTED, weight="semibold")
                text.put(dst, "spróbuj np. Am, sus, moll, barré", (x0 + 26, y + 44), size=12,
                         color=T.FAINT)
            else:
                row_fn(dst, y, v, num)

    strip.ensure((key, normalize_query(query or ""), get_mode()), h, draw_all)
    strip.blit(img, x0, top, bottom, scroll)
    C.scrollbar(img, x1 - 6, top, bottom, h, scroll)


# ------------------------------------------------------------------ pole wyszukiwania
def draw_search_button(img, rect, active: bool = False) -> None:
    """Okrągły przycisk z lupą."""
    a, b, c, d = rect
    k = (d - b) * 0.04                              # kółko odrobinę mniejsze niż obszar klikania
    T.rrect(img, a + k, b + k, c - k, d - k, (d - b - 2 * k) / 2, T.INK if active else T.LIGHT)
    T.icon_search(img, (a + c) / 2, (b + d) / 2, (d - b) * 0.25,
                  T.ON_INK if active else T.TEXT, 1.6)


def draw_search_field(img, text: TextRenderer, rect, query: str, now: float,
                      size: int = 14) -> tuple:
    """Pole „Szukaj chwytu…" z migającym kursorem. Zwraca prostokąt przycisku ×."""
    a, b, c, d = rect
    h = d - b
    T.rrect(img, a, b, c, d, h / 2, T.LIGHT)
    T.rrect_outline(img, a, b, c, d, h / 2, T.FAINT, 1)
    T.icon_search(img, a + h * 0.55, (b + d) / 2, h * 0.22, T.MUTED, 1.5)
    tx = a + h * 0.55 + h * 0.45
    cy = (b + d) / 2
    if query:
        w, _ = text.put(img, query, (tx, cy), size=size, color=T.TEXT, anchor="lm",
                        weight="semibold")
    else:
        text.put(img, "Szukaj chwytu…", (tx, cy), size=size, color=T.FAINT, anchor="lm")
        w = 0
    if int(now * 2) % 2 == 0:                      # migający kursor
        from . import draw as cv2
        cv2.line(img, (tx + w + 2, cy - size * 0.6), (tx + w + 2, cy + size * 0.6), T.ACCENT,
                 2, cv2.LINE_AA)
    xr = (c - h / 2 - h * 0.35, b, c, d)            # × = zamknij wyszukiwanie
    T.icon_close(img, c - h / 2, cy, h * 0.16, T.MUTED, 2)
    return xr
