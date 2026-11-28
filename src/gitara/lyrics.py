"""Tekst piosenki z akordami – z Twojego własnego pliku.

Tekstów piosenek nie dołączamy (są chronione prawem autorskim) – poza kolędami, których
teksty są w domenie publicznej (koledy.py). Tekst możesz wpisać np. ze swojego śpiewnika.
Każda piosenka ma swój plik: dane/teksty/<id piosenki>.txt
(przycisk „Tekst" w zakładce Piosenki tworzy go z gotowymi akordami i otwiera w edytorze).

Format (jak w śpiewnikach „ChordPro"):
    # Zwrotka                 ← nazwa części (linia zaczyna się od #)
    [Am]Pierwsze słowa [F]dalej tekst [C]i tak da[G]lej
    [Am:2]Ten akord trwa dwa takty
    // komentarz – program go pomija

Akord w nawiasie kwadratowym stoi tuż przed sylabą, na której go zmieniasz. Każdy akord to
jeden takt (jedno pełne bicie); [Am:2] = dwa takty. Można pisać po polsku: a = Am, e = Em,
d = Dm, h = Hm, H = H-dur. Gdy plik istnieje, piosenka idzie według akordów z tekstu.
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from .chords_db import CHORDS_BY_NAME
from .config import DATA_DIR
from .songs import Song

LYRICS_DIR = DATA_DIR / "teksty"
_CHORD_RE = re.compile(r"\[([^\]]+)\]")


@dataclass
class Segment:
    chord: str | None          # etykieta akordu (jak w pliku) albo None
    text: str
    bar: int | None = None     # numer taktu, w którym zaczyna się ten akord


@dataclass
class Line:
    section: str
    segments: list[Segment] = field(default_factory=list)

    @property
    def text(self) -> str:
        return "".join(s.text for s in self.segments)


@dataclass
class Lyrics:
    lines: list[Line]
    steps: list[tuple[str, str]]          # [(część, akord z bazy)] – takt po takcie
    labels: list[str]                     # etykieta akordu każdego taktu (jak w pliku)
    bar_line: list[int]                   # w której linii tekstu jest każdy takt

    def line_for_bar(self, bar: int) -> int:
        if not self.bar_line:
            return 0
        return self.bar_line[min(max(0, bar), len(self.bar_line) - 1)]


def normalize_chord(label: str) -> str | None:
    """Etykieta z pliku → nazwa chwytu z bazy (albo None, jeśli nie znamy takiego chwytu)."""
    c = label.strip()
    if not c:
        return None
    pl_minor = {"a": "Am", "e": "Em", "d": "Dm", "h": "Hm", "c": "Cm", "g": "Gm", "f": "Fm"}
    if c in pl_minor:
        c = pl_minor[c]
    elif len(c) >= 2 and c[0].islower() and c[1:] in ("7",):     # a7 → Am (uproszczenie)
        c = pl_minor.get(c[0], c)
    if c == "F":
        return "F (łatwy)"
    if c == "Bm":                       # angielskie Bm = nasze h (Hm); „B" po polsku to B-dur
        return "Hm"
    if c == "B7":                       # w śpiewnikach prawie zawsze chodzi o H7
        return "H7"
    if c in CHORDS_BY_NAME:
        return c
    if c.startswith("Bb") and "B" + c[2:] in CHORDS_BY_NAME:      # Bbmaj7 → Bmaj7 (polskie B)
        return "B" + c[2:]
    if c.startswith("B") and "H" + c[1:] in CHORDS_BY_NAME:       # ang. Bm7, Bdim → Hm7, Hdim
        return "H" + c[1:]
    c = re.sub(r"(add9|sus2|sus4|maj7|sus|add2|/.*)$", "", c)     # rzadkie warianty → podstawa
    if c == "F":
        return "F (łatwy)"
    if c in CHORDS_BY_NAME:
        return c
    if c.endswith("m7") and c[:-1] in CHORDS_BY_NAME:              # np. G#m7 → G#m
        return c[:-1]
    return None


def parse(text: str) -> Lyrics:
    lines: list[Line] = []
    steps: list[tuple[str, str]] = []
    labels: list[str] = []
    bar_line: list[int] = []
    section = ""
    for raw in text.splitlines():
        s = raw.rstrip()
        if s.strip().startswith("//"):
            continue
        if s.strip().startswith("#"):
            section = s.strip().lstrip("#").strip()
            continue
        if not s.strip():
            continue
        line = Line(section)
        pos = 0
        pending: str | None = None
        for m in _CHORD_RE.finditer(s):
            if m.start() > pos or pending is not None:
                line.segments.append(Segment(pending, s[pos:m.start()]))
            label = m.group(1).strip()
            pending = label
            pos = m.end()
        line.segments.append(Segment(pending, s[pos:]))
        line.segments = [g for g in line.segments if g.chord is not None or g.text]
        li = len(lines)
        for g in line.segments:
            if g.chord is None:
                continue
            name, _, n = g.chord.partition(":")
            g.chord = name.strip()
            try:
                bars = max(1, int(n)) if n else 1
            except ValueError:
                bars = 1
            g.bar = len(steps)
            chord = normalize_chord(g.chord) or ""
            for _ in range(bars):
                steps.append((section or "Piosenka", chord))
                labels.append(g.chord)
                bar_line.append(li)
        lines.append(line)
    return Lyrics(lines, steps, labels, bar_line)


def path_for(song: Song) -> Path:
    return LYRICS_DIR / f"{song.id}.txt"


def template(song: Song) -> str:
    head = [
        f"// {song.artist} – {song.title}",
        "// Wpisz tekst ze swojego śpiewnika. Akord w [nawiasie] stawiaj tuż przed sylabą,",
        "// na której go zmieniasz. Każdy akord = jeden takt bicia; [Am:2] = dwa takty.",
        "// Linie z # to nazwy części. Zapisz plik (⌘S) – Gitas sam wczyta zmiany.",
        "",
    ]
    body: list[str] = []
    for name, chords, rep in song.sections:
        for r in range(rep):
            body.append(f"# {name}" + (f" ({r + 1})" if rep > 1 else ""))
            per_line = 4 if len(chords) % 4 == 0 or len(chords) > 6 else len(chords)
            for i in range(0, len(chords), per_line):
                chunk = chords[i:i + per_line]
                body.append(" ".join(f"[{c.replace(' (łatwy)', '')}]tekst..." for c in chunk))
            body.append("")
    return "\n".join(head + body)


class LyricsStore:
    """Wczytuje pliki z tekstami i odświeża je, gdy zapiszesz zmiany w edytorze."""

    def __init__(self, folder: Path = LYRICS_DIR):
        self.folder = Path(folder)
        self._cache: dict[str, tuple[float, Lyrics | None]] = {}

    def get(self, song: Song) -> Lyrics | None:
        """Tekst z Twojego pliku, a gdy go nie ma – wbudowany (kolędy)."""
        p = self.folder / f"{song.id}.txt"
        try:
            mtime = p.stat().st_mtime
        except OSError:
            if not song.lyrics:
                self._cache.pop(song.id, None)
                return None
            hit = self._cache.get(song.id)
            if hit and hit[0] == -1.0:
                return hit[1]
            ly = parse(song.lyrics)
            self._cache[song.id] = (-1.0, ly if ly.steps else None)
            return self._cache[song.id][1]
        hit = self._cache.get(song.id)
        if hit and hit[0] == mtime:
            return hit[1]
        try:
            ly = parse(p.read_text(encoding="utf-8"))
            # plik z samymi „tekst..." (szablon jeszcze nieuzupełniony) = jakby tekstu nie było
            words = " ".join(ln.text for ln in ly.lines).replace("tekst...", "").strip()
            ly = ly if (ly.steps and words) else None
        except Exception:
            ly = None
        self._cache[song.id] = (mtime, ly)
        return ly

    def open_in_editor(self, song: Song) -> Path:
        """Tworzy plik z akordami (jeśli go nie ma) i otwiera go w TextEdit."""
        self.folder.mkdir(parents=True, exist_ok=True)
        p = self.folder / f"{song.id}.txt"
        if not p.exists():
            if song.lyrics:                     # kolęda: zaczynamy od wbudowanego tekstu
                text = (f"// {song.title} – Twoja wersja (usuń ten plik, żeby wrócić do "
                        f"wbudowanej)\n\n{song.lyrics}\n")
            else:
                text = template(song)
            p.write_text(text, encoding="utf-8")
        try:
            subprocess.Popen(["open", "-e", str(p)])
        except Exception:
            pass
        return p
