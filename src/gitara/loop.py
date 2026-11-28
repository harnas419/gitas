"""Zakładka „Własne": Twój własny układ chwytów grany w pętli.

Sam układasz kolejność chwytów (jak w piosence), a program prowadzi Cię przez nią w kółko:
  - „Czekam na akord" – następny chwyt pojawia się, gdy usłyszę bieżący (bez tempa),
  - „Z metronomem"   – chwyt zmienia się co takt (4 albo 2 uderzenia), w równym tempie.
Klasa dostaje tylko „czy teraz słychać bieżący chwyt", więc da się ją testować bez mikrofonu.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .practice import HITS_NEEDED

MAX_STEPS = 22                   # tyle chwytów mieści się w układzie (2 rzędy kafelków)
DEFAULT_STEPS = ["C", "G", "Am", "F (łatwy)"]


@dataclass
class LoopSession:
    steps: list[str]
    mode: int = 0                  # 0 = czekam na akord, 1 = z metronomem
    bpm: int = 60
    beats: int = 4                 # uderzeń metronomu na jeden chwyt
    count_in_beats: int = 4

    state: str = "idle"            # idle | countdown | running | paused
    started_at: float = 0.0
    t0: float = 0.0                # (metronom) czas pierwszego uderzenia odliczania
    step: int = 0                  # ile chwytów już minęło (rośnie w nieskończoność)
    prompt_at: float = 0.0         # (czekam) kiedy pokazano bieżący chwyt
    last_hit_at: float = 0.0
    times: list[float] = field(default_factory=list)     # (czekam) czasy zmian
    bar_hits: list[bool] = field(default_factory=list)   # (metronom) trafione takty
    _n: int = 0
    _first_at: float = 0.0
    _bar: int = -1
    _bar_done: bool = False
    beat_offset: float = 0.0       # (metronom) po wznowieniu: od którego uderzenia gramy dalej

    # ------------------------------------------------------------ sterowanie
    def start(self, now: float, t0: float | None = None) -> None:
        self.state = "countdown" if self.mode == 1 else "running"
        self.started_at = now
        self.t0 = t0 if t0 is not None else now
        self.step, self.times, self.bar_hits = 0, [], []
        self.prompt_at = now
        self._n, self._bar, self._bar_done = 0, -1, False
        self.beat_offset = 0.0

    def stop(self) -> None:
        self.state = "idle"

    def pause(self) -> None:
        """Stop w trakcie = pauza: zapamiętujemy, na którym chwycie jesteś."""
        if self.state in ("countdown", "running"):
            self.state = "paused"

    def resume(self, now: float, t0: float | None = None) -> None:
        """Dalej od chwytu, na którym zatrzymałeś (z metronomem: nowe odliczanie,
        potem ten sam takt jeszcze raz)."""
        if self.state != "paused":
            return
        self._n = 0
        if self.mode == 1:
            bar = max(0, self._bar)
            self.state = "countdown"
            self.t0 = t0 if t0 is not None else now
            self.beat_offset = bar * self.beats
            self.step, self._bar, self._bar_done = bar, bar, False
        else:
            self.state = "running"
            self.prompt_at = now

    @property
    def beat_s(self) -> float:
        return 60.0 / self.bpm

    def beat_pos(self, now: float) -> float:
        """(metronom) uderzenia od początku pierwszego taktu z chwytem (ujemne = odliczanie)."""
        return (now - self.t0) / self.beat_s - self.count_in_beats + self.beat_offset

    # ------------------------------------------------------------ co teraz
    def index(self) -> int:
        return self.step % len(self.steps) if self.steps else 0

    def current(self) -> str:
        return self.steps[self.index()] if self.steps else ""

    def next(self) -> str:
        return self.steps[(self.step + 1) % len(self.steps)] if self.steps else ""

    @property
    def loops(self) -> int:
        """Ile razy przeszedłeś cały układ."""
        return self.step // len(self.steps) if self.steps else 0

    # ------------------------------------------------------------ logika
    def update(self, now: float, heard: bool | None) -> str | None:
        """heard = czy w nowej analizie słychać bieżący chwyt (None = brak nowej analizy).
        Zwraca "next" przy zmianie chwytu, "loop" po całym przejściu układu."""
        if self.state in ("idle", "paused") or not self.steps:
            return None
        if self.mode == 1:
            return self._update_metronome(now, heard)
        if heard is None:
            return None
        if heard:
            if self._n == 0:
                self._first_at = now
            self._n += 1
        else:
            self._n = 0
        if self._n < HITS_NEEDED:
            return None
        self._n = 0
        self.times.append(max(0.0, self._first_at - self.prompt_at))
        self.last_hit_at = now
        self.step += 1
        self.prompt_at = now
        return "loop" if self.step % len(self.steps) == 0 else "next"

    def _update_metronome(self, now: float, heard: bool | None) -> str | None:
        bp = self.beat_pos(now)
        if self.state == "countdown":
            if bp < self.beat_offset - 0.5:
                return None
            self.state = "running"
        # okno taktu zaczyna się pół uderzenia wcześniej – można złapać chwyt „na raz"
        bar = int((bp + 0.5) // self.beats)
        event = None
        if bar != self._bar:
            if self._bar >= 0:
                self.bar_hits.append(self._bar_done)
            if self._bar >= 0 or bar > 0:
                event = "loop" if bar > 0 and bar % len(self.steps) == 0 else "next"
            self._bar, self._bar_done, self._n = bar, False, 0
            self.step = max(0, bar)
        if not self._bar_done and heard is not None:
            self._n = self._n + 1 if heard else 0
            if self._n >= HITS_NEEDED:
                self._bar_done = True
                self.last_hit_at = now
        return event

    def countdown_left(self, now: float) -> int | None:
        if self.state != "countdown":
            return None
        return max(1, int(self.beat_offset - self.beat_pos(now)) + 1)

    # ------------------------------------------------------------ wyniki
    @property
    def avg_change(self) -> float | None:
        t = self.times[1:] if len(self.times) > 1 else []
        return sum(t) / len(t) if t else None

    def accuracy(self) -> float | None:
        return sum(self.bar_hits) / len(self.bar_hits) if self.bar_hits else None
