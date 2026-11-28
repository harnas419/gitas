"""Ćwiczenia zmian chwytów.

Dwa tryby:
  ChangeDrill    – „Zmiany na czas": program pokazuje akord, łapiesz go i uderzasz;
                   gdy go usłyszy, od razu pokazuje następny. Mierzymy czas każdej zmiany.
  MetronomeDrill – „Z metronomem": akord zmienia się co takt (np. co 4 uderzenia).
                   Sprawdzamy, czy w każdym takcie zagrałeś właściwy akord i jak szybko.

Obie klasy dostają tylko informację „czy teraz słychać docelowy akord" (update),
więc da się je testować bez mikrofonu.
"""

from __future__ import annotations

import random as _random
from dataclasses import dataclass, field, replace

HITS_NEEDED = 2          # tyle kolejnych analiz z trafieniem = akord zaliczony (~0,12 s)


@dataclass(frozen=True)
class Exercise:
    id: str
    title: str
    chords: tuple[str, ...]
    level: str                     # "łatwe" | "średnie" | "trudne"
    desc: str
    random: bool = False           # „Losowe chwyty": kolejność losowana przy każdym starcie


EXERCISES: list[Exercise] = [
    Exercise("em-g", "Em ↔ G", ("Em", "G"), "łatwe",
             "Palce 2 i 3 przesuwają się o jedną strunę – dobry start."),
    Exercise("em-c", "Em ↔ C", ("Em", "C"), "łatwe",
             "Najprostsza przesiadka na C."),
    Exercise("am-c", "Am ↔ C", ("Am", "C"), "łatwe",
             "Palce 1 i 2 zostają na miejscu – przesuwasz tylko serdeczny."),
    Exercise("e-am", "E ↔ Am", ("E", "Am"), "łatwe",
             "Ten sam kształt, tylko o jedną strunę niżej."),
    Exercise("g-c", "G ↔ C", ("G", "C"), "średnie",
             "Klasyczna zmiana z setek piosenek."),
    Exercise("d-a", "D ↔ A", ("D", "A"), "średnie",
             "Pilnuj, żeby w D nie grać dwóch grubych strun."),
    Exercise("am-dm", "Am ↔ Dm", ("Am", "Dm"), "średnie",
             "Dwa akordy molowe – częsta para w balladach."),
    Exercise("g-d", "G ↔ D", ("G", "D"), "średnie",
             "Szybka zmiana kształtu całej dłoni."),
    Exercise("c-f", "C ↔ F (łatwy)", ("C", "F (łatwy)"), "średnie",
             "Przygotowanie do pełnego barré."),
    Exercise("g-c-d", "G → C → D", ("G", "C", "D"), "średnie",
             "Trzy akordy, na których zagrasz mnóstwo piosenek."),
    Exercise("em-c-g-d", "Em → C → G → D", ("Em", "C", "G", "D"), "średnie",
             "Popularna progresja rockowa."),
    Exercise("c-g-am-f", "C → G → Am → F", ("C", "G", "Am", "F (łatwy)"), "trudne",
             "Słynna progresja „czterech akordów” z wielu przebojów."),
    Exercise("am-c-d-f", "Am → C → D → F", ("Am", "C", "D", "F (łatwy)"), "trudne",
             "Ballada w molu – dużo ruchu palców."),
    Exercise("e-a-d", "E → A → D", ("E", "A", "D"), "średnie",
             "Bluesowo-rockowe trio."),
]
RANDOM_COUNT = 10                # tyle chwytów w ćwiczeniu „Losowe chwyty"
# do losowania można wybrać dowolne chwyty z bazy (wszystkie poziomy);
# domyślnie podstawowe
from .chords_db import CHORDS as _CHORDS  # noqa: E402

RANDOM_ALL = tuple(c.name for c in _CHORDS)
# „barré" = palec wskazujący przyciska co najmniej 4 struny (F (łatwy) i Dm7 się nie liczą)
BARRE = tuple(c.name for c in _CHORDS if c.barre and c.barre[2] - c.barre[1] >= 3)
LEVEL_POOLS = tuple(tuple(c.name for c in _CHORDS if c.level == lv) for lv in range(3))
RANDOM_POOL = LEVEL_POOLS[0]
RANDOM_PRESETS = {                 # szybkie zestawy w filtrze
    "Podstawowe": LEVEL_POOLS[0],
    "Bez barré": tuple(c for c in RANDOM_ALL if c not in BARRE),
    "Wszystkie": RANDOM_ALL,
}
EXERCISES.insert(0, Exercise(
    "losowe", "Losowe chwyty", RANDOM_ALL, "różne",
    f"{RANDOM_COUNT} losowych chwytów – za każdym razem w innej kolejności.", random=True))
EXERCISES_BY_ID = {e.id: e for e in EXERCISES}
BASE_EXERCISES = list(EXERCISES)          # wbudowane (bez Twoich przejść)
TRANSITION_MIN, TRANSITION_MAX = 2, 4     # własne przejście: 2–4 chwyty (w kółko)
CUSTOM_PREFIX = "przejscie-"


def is_custom_exercise(ex_id: str) -> bool:
    return ex_id.startswith(CUSTOM_PREFIX)


def transition_title(chords) -> str:
    from .chords_db import short_name

    names = [short_name(c) for c in chords]
    return " ↔ ".join(names) if len(names) == 2 else " → ".join(names)


def custom_exercise(d: dict) -> Exercise:
    chords = tuple(d["chwyty"])
    return Exercise(d["id"], transition_title(chords), chords, "własne",
                    "Twoje własne przejście – chwyty grasz po kolei, w kółko.")


_USER_ITEMS: list[dict] = []


def refresh_exercises() -> None:
    """Po zmianie trybu: przelicz, które ćwiczenia widać."""
    set_user_exercises(list(_USER_ITEMS))


def set_user_exercises(items: list[dict]) -> None:
    """Wbudowane ćwiczenia + Twoje przejścia (na końcu listy). Lista EXERCISES zmienia się
    w miejscu, więc wszystkie moduły widzą nową wersję."""
    from .chords_db import CHORDS_BY_NAME

    from .chords_db import is_visible

    _USER_ITEMS[:] = list(items)
    custom = []
    for d in items:
        ch = [c for c in d.get("chwyty", []) if c in CHORDS_BY_NAME]
        if isinstance(d.get("id"), str) and TRANSITION_MIN <= len(ch) <= TRANSITION_MAX:
            custom.append(custom_exercise({"id": d["id"], "chwyty": ch}))
    # ćwiczenia ponad wybrany tryb („Poziom") są niewidoczne; losowe – zawsze
    EXERCISES[:] = [e for e in BASE_EXERCISES + custom
                    if e.random or all(is_visible(c) for c in e.chords)]
    EXERCISES_BY_ID.clear()
    EXERCISES_BY_ID.update({e.id: e for e in EXERCISES})


def too_similar(a: str, b: str) -> bool:
    """Dwa chwyty, między którymi zmiany nie da się sprawdzić: te same dźwięki
    (Asus2 / Esus4) albo ta sama podstawa i „rodzina" (A i A7, C i Cmaj7)."""
    from .chords_db import CHORDS_BY_NAME
    from .theory import QUALITY_FAMILY, TEMPLATES_BY_NAME

    x, y = CHORDS_BY_NAME[a], CHORDS_BY_NAME[b]
    if x.pitch_classes() == y.pitch_classes():
        return True
    tx, ty = TEMPLATES_BY_NAME[x.template], TEMPLATES_BY_NAME[y.template]
    return tx.root == ty.root and QUALITY_FAMILY[tx.quality] == QUALITY_FAMILY[ty.quality]


def transition_problem(chords) -> str | None:
    """Co jest nie tak z własnym przejściem (None = można zapisać)."""
    chords = list(chords)
    if len(chords) < TRANSITION_MIN:
        return "Wybierz co najmniej 2 chwyty"
    pairs = list(zip(chords, chords[1:] + chords[:1]))      # w kółko: ostatni → pierwszy
    for a, b in pairs:
        if too_similar(a, b):
            if a == b:
                return f"{a} dwa razy z rzędu – to nie jest zmiana chwytu"
            return f"{a} i {b} brzmią prawie tak samo – nie sprawdzę tej zmiany"
    return None


def pool_ok(pool) -> bool:
    """Z puli da się losować: każdy chwyt ma w puli „partnera" o innej podstawie i innych
    dźwiękach (np. C i G; samo Asus2 + Esus4 nie wystarczy – to te same dźwięki)."""
    pool = list(pool)
    return len(pool) >= 2 and all(any(_different(a, b) for b in pool) for a in pool)


def _different(a: str, b: str) -> bool:
    """Inna podstawa i inne dźwięki (Asus2 i Esus4 to te same dźwięki – zmiana byłaby
    „za darmo")."""
    from .chords_db import CHORDS_BY_NAME

    return a[0] != b[0] and CHORDS_BY_NAME[a].pitch_classes() != CHORDS_BY_NAME[b].pitch_classes()


def random_exercise(ex: Exercise, n: int = RANDOM_COUNT, rng=None,
                    pool=None) -> Exercise:
    """Konkretne „Losowe chwyty": n chwytów z puli (wybranej w filtrze). Dwa kolejne chwyty
    mają różną podstawę (np. nigdy A → A7: brzmią prawie tak samo, więc zmiana
    „zaliczyłaby się" sama)."""
    rng = rng or _random
    pool = tuple(pool) if pool and pool_ok(pool) else RANDOM_POOL
    seq: list[str] = []
    while len(seq) < n:
        c = rng.choice(pool)
        if not seq or _different(seq[-1], c):
            seq.append(c)
    return replace(ex, chords=tuple(seq))


class _HitCounter:
    """Liczy kolejne trafienia; pamięta, kiedy akord zabrzmiał po raz pierwszy w serii
    (od tego momentu liczymy czas zmiany – potwierdzenie przychodzi chwilę później)."""

    def __init__(self):
        self.n = 0
        self.first_at = 0.0

    def feed(self, hit: bool, now: float) -> bool:
        if hit:
            if self.n == 0:
                self.first_at = now
            self.n += 1
        else:
            self.n = 0
        return self.n >= HITS_NEEDED

    def reset(self) -> None:
        self.n = 0


@dataclass
class ChangeDrill:
    exercise: Exercise
    n_changes: int = 10
    countdown_s: float = 3.0
    timeout_s: float = 8.0

    state: str = "idle"            # idle | countdown | first | running | done
    started_at: float = 0.0
    prompt_at: float = 0.0
    step: int = 0                  # numer akordu w ciągu (0 = pierwszy, nieliczony)
    times: list[float | None] = field(default_factory=list)
    last_result_at: float = 0.0
    finished_at: float = 0.0
    _hits: _HitCounter = field(default_factory=_HitCounter)

    def chord_at(self, step: int) -> str:
        ch = self.exercise.chords
        return ch[step % len(ch)]

    @property
    def target(self) -> str:
        return self.chord_at(self.step)

    @property
    def next_chord(self) -> str:
        return self.chord_at(self.step + 1)

    def start(self, now: float) -> None:
        self.state = "countdown"
        self.started_at = now
        self.step = 0
        self.times = []
        self._hits.reset()

    def stop(self) -> None:
        self.state = "idle"

    def countdown_left(self, now: float) -> float:
        return max(0.0, self.countdown_s - (now - self.started_at))

    def current_elapsed(self, now: float) -> float:
        return now - self.prompt_at if self.state == "running" else 0.0

    def update(self, now: float, target_heard: bool | None) -> str | None:
        """Wywoływane co klatkę; target_heard=None gdy nie było nowej analizy dźwięku.
        Zwraca "change" przy zaliczonej zmianie, "miss" przy przekroczeniu czasu,
        "done" na koniec ćwiczenia."""
        if self.state == "countdown":
            if now - self.started_at >= self.countdown_s:
                self.state = "first"
                self._hits.reset()
            return None
        if self.state not in ("first", "running"):
            return None
        if self.state == "running" and now - self.prompt_at > self.timeout_s:
            self.times.append(None)
            return self._advance(now, "miss")
        if target_heard is None:
            return None
        if self._hits.feed(target_heard, now):
            if self.state == "first":
                self.state = "running"
                self.step = 1
                self.prompt_at = now
                self._hits.reset()
                return None
            self.times.append(max(0.0, self._hits.first_at - self.prompt_at))
            return self._advance(now, "change")
        return None

    def _advance(self, now: float, what: str) -> str:
        self.last_result_at = now
        self._hits.reset()
        if len(self.times) >= self.n_changes:
            self.state = "done"
            self.finished_at = now
            return "done"
        self.step += 1
        self.prompt_at = now
        return what

    # wyniki
    @property
    def ok_times(self) -> list[float]:
        return [t for t in self.times if t is not None]

    @property
    def avg(self) -> float | None:
        ok = self.ok_times
        return sum(ok) / len(ok) if ok else None

    @property
    def best(self) -> float | None:
        return min(self.ok_times) if self.ok_times else None

    @property
    def misses(self) -> int:
        return sum(1 for t in self.times if t is None)


@dataclass
class MetronomeDrill:
    exercise: Exercise
    bpm: int = 60
    beats_per_chord: int = 4
    bars: int = 8
    count_in_beats: int = 4

    state: str = "idle"            # idle | countdown | running | done
    t0: float = 0.0                # czas uderzenia nr 0 (z metronomu)
    results: list[float | None] = field(default_factory=list)   # opóźnienie w takcie / None
    _bar_done: bool = False
    _current_bar: int = -1
    _hits: _HitCounter = field(default_factory=_HitCounter)

    @property
    def beat_s(self) -> float:
        return 60.0 / self.bpm

    def start(self, t0: float) -> None:
        self.t0 = t0
        self.state = "countdown"
        self.results = []
        self._current_bar = -1
        self._bar_done = False
        self._hits.reset()

    def stop(self) -> None:
        self.state = "idle"

    def beat_pos(self, now: float) -> float:
        """Uderzenia od początku pierwszego taktu z akordem (ujemne = odliczanie)."""
        return (now - self.t0) / self.beat_s - self.count_in_beats

    def bar_at(self, now: float) -> int:
        # okno taktu zaczyna się pół uderzenia wcześniej – można złapać akord „na raz"
        return int((self.beat_pos(now) + 0.5) // self.beats_per_chord)

    def chord_for_bar(self, bar: int) -> str:
        ch = self.exercise.chords
        return ch[bar % len(ch)]

    def target(self, now: float) -> str:
        return self.chord_for_bar(max(0, self.bar_at(now)))

    def update(self, now: float, target_heard: bool | None) -> str | None:
        if self.state not in ("countdown", "running"):
            return None
        bp = self.beat_pos(now)
        if self.state == "countdown":
            if bp >= -0.5:
                self.state = "running"
            else:
                return None
        bar = self.bar_at(now)
        event = None
        if bar != self._current_bar:
            if self._current_bar >= 0 and not self._bar_done:
                self.results.append(None)              # takt bez trafienia
                event = "miss"
            self._current_bar = bar
            self._bar_done = False
            self._hits.reset()
            if bar >= self.bars:
                self.state = "done"
                return "done"
        if not self._bar_done and target_heard is not None and self._hits.feed(target_heard, now):
            bar_start_beat = bar * self.beats_per_chord
            first_bp = self.beat_pos(self._hits.first_at)
            self.results.append((first_bp - bar_start_beat) * self.beat_s)
            self._bar_done = True
            event = "hit"
        return event

    @property
    def hits(self) -> int:
        return sum(1 for r in self.results if r is not None)

    @property
    def avg_latency(self) -> float | None:
        ok = [r for r in self.results if r is not None]
        return sum(ok) / len(ok) if ok else None
