"""Piosenki: popularne utwory jako ciągi akordów (bez tekstów – tylko akordy i części utworu;
tekst możesz dopisać sam w pliku, patrz lyrics.py).

Dwa tryby gry:
  - „W tempie z biciem" (rhythm.py): piosenka idzie takt po takcie w tempie, a program
    sprawdza bicie (czy uderzasz w rytm) i akordy,
  - „Czekam na akord" (SongSession niżej): piosenka stoi na akordzie, dopóki go nie zagrasz.

Kategorie: polskie i zagraniczne. Polskie akordy pochodzą ze śpiewników w internecie
(spiewnik.wywrota.pl); tam, gdzie oryginał wymaga trudnych akordów z barré (fis, cis, B),
piosenka jest przeniesiona do łatwiejszej tonacji – w nocie jest, jak zagrać jak w oryginale.

Akordy są uproszczone do chwytów z bazy (np. Cadd9 → C, F → F (łatwy)), żeby dało się
je zagrać od razu. Tonacje są takie, w jakich zwykle gra się te utwory na gitarze.
"""

from __future__ import annotations

from dataclasses import dataclass

F = "F (łatwy)"


@dataclass(frozen=True)
class Strum:
    """Bicie: wzór na jeden takt. D = w dół, U = w górę, - = pauza (ręka idzie w powietrzu).
    W 4/4 jest 8 pól (ósemki: 1 i 2 i 3 i 4 i), w 3/4 – 6 pól (1 i 2 i 3 i),
    w 6/8 – 6 pól (1 2 3 4 5 6).
    bpm: w 4/4 i 3/4 ćwierćnuty na minutę, w 6/8 – „trójki" ósemek na minutę."""
    pattern: str
    meter: str = "4/4"
    bpm: int = 80

    @property
    def slot_s(self) -> float:
        return 60.0 / self.bpm / self.per_beat

    @property
    def per_beat(self) -> int:
        """Ile pól wzoru przypada na jedno uderzenie metronomu."""
        return 3 if self.meter == "6/8" else 2

    @property
    def bar_s(self) -> float:
        return self.slot_s * len(self.pattern)

    @property
    def counts(self) -> list[str]:
        if self.meter != "6/8":
            return [c for b in range(len(self.pattern) // 2) for c in (str(b + 1), "i")]
        return [str(i + 1) for i in range(len(self.pattern))]

    @property
    def text(self) -> str:
        return " ".join("↓" if c == "D" else "↑" if c == "U" else "·" for c in self.pattern)


OLD_FAITHFUL = "D-DU-UDU"     # najpopularniejsze bicie: ↓ · ↓↑ · ↑↓↑


@dataclass(frozen=True)
class Song:
    id: str
    title: str
    artist: str
    level: str
    sections: tuple[tuple[str, tuple[str, ...], int], ...]   # (nazwa części, akordy, powtórzenia)
    note: str = ""
    strum: Strum = Strum(OLD_FAITHFUL)
    category: str = "zagraniczne"          # "polskie" | "zagraniczne" | "kolędy"
    lyrics: str = ""                       # wbudowany tekst z akordami (tylko domena publiczna)
    min_mode: int = 0                      # od którego trybu widać piosenkę (0 = Pierwsze kroki)

    def preview_steps(self, max_bars: int = 8) -> list[str]:
        """Akordy do odsłuchu: pierwsza część utworu (powtarzana do ≥4 taktów), max max_bars."""
        first = list(self.sections[0][1])
        out = list(first)
        while len(out) < 4:
            out += first
        return out[:max_bars]

    def steps(self) -> list[tuple[str, str]]:
        """Spłaszczony ciąg: [(część, akord), …]. Część z powtórzeniem 0 („aż do Dalej")
        jest tu raz – powtarzanie robi sesja gry (loop_ranges)."""
        out = []
        for name, chords, rep in self.sections:
            for _ in range(max(1, rep)):
                out.extend((name, c) for c in chords)
        return out

    def loop_ranges(self) -> list[tuple[int, int]]:
        """Zakresy kroków (od, do) części powtarzanych „aż naciśniesz Dalej"."""
        out, k = [], 0
        for _, chords, rep in self.sections:
            n = len(chords) * max(1, rep)
            if rep == 0:
                out.append((k, k + n))
            k += n
        return out

    def chord_set(self) -> list[str]:
        seen: list[str] = []
        for _, chords, _ in self.sections:
            for c in chords:
                if c not in seen:
                    seen.append(c)
        return seen


SONGS: list[Song] = [
    Song("heavens-door", "Knockin' on Heaven's Door", "Bob Dylan", "łatwe", (
        ("Zwrotka", ("G", "D", "Am", "G", "D", "C"), 2),
        ("Refren", ("G", "D", "Am", "G", "D", "C"), 2),
    ), strum=Strum(OLD_FAITHFUL, "4/4", 69)),
    Song("zombie", "Zombie", "The Cranberries", "łatwe", (
        ("Zwrotka", ("Em", "C", "G", "D"), 2),
        ("Refren", ("Em", "C", "G", "D"), 2),
    ), strum=Strum(OLD_FAITHFUL, "4/4", 84)),
    Song("stand-by-me", "Stand By Me", "Ben E. King", "łatwe", (
        ("Zwrotka", ("G", "Em", "C", "D", "G"), 2),
        ("Refren", ("G", "Em", "C", "D", "G"), 1),
    ), note="w tonacji G", strum=Strum(OLD_FAITHFUL, "4/4", 118)),
    Song("perfect", "Perfect", "Ed Sheeran", "łatwe", (
        ("Zwrotka", ("G", "Em", "C", "D"), 2),
        ("Refren", ("Em", "C", "G", "D"), 2),
    ), note="oryginał z kapodastrem na 1. progu", strum=Strum("D-DUDU", "6/8", 63)),
    Song("bad-moon", "Bad Moon Rising", "Creedence Clearwater Revival", "łatwe", (
        ("Zwrotka", ("D", "A", "G", "D"), 2),
        ("Refren", ("G", "D", "A", "G", "D"), 1),
    ), strum=Strum("D-DUD-DU", "4/4", 90)),
    Song("sweet-home", "Sweet Home Alabama", "Lynyrd Skynyrd", "łatwe", (
        ("Riff", ("D", "C", "G"), 4),
    ), note="Cadd9 uproszczone do C", strum=Strum(OLD_FAITHFUL, "4/4", 98)),
    Song("let-it-be", "Let It Be", "The Beatles", "średnie", (
        ("Zwrotka", ("C", "G", "Am", F, "C", "G", F, "C"), 1),
        ("Refren", ("Am", "G", F, "C", "C", "G", F, "C"), 1),
    ), strum=Strum("D-D-D-DU", "4/4", 72)),
    Song("wish-you-were-here", "Wish You Were Here", "Pink Floyd", "średnie", (
        ("Zwrotka", ("C", "D", "Am", "G", "D", "C", "Am", "G"), 1),
    ), note="uproszczone akordy zwrotki", strum=Strum(OLD_FAITHFUL, "4/4", 60)),
    Song("hallelujah", "Hallelujah", "Leonard Cohen", "średnie", (
        ("Zwrotka", ("C", "Am", "C", "Am", F, "G", "C", "G"), 1),
        ("Zwrotka cd.", ("C", F, "G", "Am", F, "G", "E", "Am"), 1),
        ("Refren", (F, "Am", F, "C", "G", "C"), 1),
    ), strum=Strum("D-DUDU", "6/8", 60)),
    Song("rising-sun", "House of the Rising Sun", "The Animals", "średnie", (
        ("Zwrotka", ("Am", "C", "D", F, "Am", "C", "E", "E"), 1),
        ("Zwrotka cd.", ("Am", "C", "D", F, "Am", "E", "Am", "E"), 1),
    ), strum=Strum("D-DUDU", "6/8", 50)),
    Song("riptide", "Riptide", "Vance Joy", "średnie", (
        ("Zwrotka", ("Am", "G", "C"), 4),
    ), note="oryginał na ukulele / z kapodastrem", strum=Strum(OLD_FAITHFUL, "4/4", 101)),
    # akordy: guitartabs.cc + Hooktheory (a-moll, 4/4, 120 BPM; zwrotka i–V–iv,
    # refren III–VII–iv–VI); tekstu nie dołączamy (prawa autorskie)
    Song("far-from-any-road", "Far From Any Road", "The Handsome Family", "łatwe", (
        ("Zwrotka", ("Am", "E", "Dm", "Am"), 2),
        ("Refren", ("C", "G", "Dm", F), 1),
        ("Zwrotka", ("Am", "E", "Dm", "Am"), 2),
        ("Refren", ("C", "G", "Dm", F), 1),
    ), note="motyw z serialu True Detective, bez kapodastra",
        strum=Strum("D-D-D-DU", "4/4", 120)),
]

PL = "polskie"
SONGS += [
    # --- Dawid Podsiadło
    Song("trofea", "Trofea", "Dawid Podsiadło", "łatwe", (
        ("Zwrotka", (F, "Am", "Em", "G"), 2),
        ("Przed refrenem", (F, "C", "G", "Em", "Am", F, "C", "Am", "Dm", "E"), 1),
        ("Refren", ("C", "Dm", "Am", "G"), 2),
    ), strum=Strum(OLD_FAITHFUL, "4/4", 88), category=PL),
    Song("nie-ma-fal", "Nie ma fal", "Dawid Podsiadło", "łatwe", (
        ("Zwrotka", ("Em", "G", "C", "Am"), 2),
        ("Refren", ("Em", "G", "C", "Am"), 2),
    ), note="cztery akordy przez całą piosenkę", strum=Strum(OLD_FAITHFUL, "4/4", 100),
        category=PL),
    Song("najnowszy-klip", "Najnowszy klip", "Dawid Podsiadło", "łatwe", (
        ("Wstęp", (F, "Dm", "Am", "C"), 1),
        ("Zwrotka", (F, "Dm", "Am", "C"), 2),
    ), note="główna pętla akordów", strum=Strum(OLD_FAITHFUL, "4/4", 100), category=PL),
    Song("pastempomat", "Pastempomat", "Dawid Podsiadło", "średnie", (
        ("Zwrotka", (F, "C", "Em", "Am"), 2),
        ("Refren", (F, "C", "Am", "Em", F, "C", "Am", "Em"), 1),
    ), note="w C bez barré (oryginał: B F a d = kapodaster na 5. progu)",
        strum=Strum(OLD_FAITHFUL, "4/4", 95), category=PL),
    Song("malomiasteczkowy", "Małomiasteczkowy", "Dawid Podsiadło", "średnie", (
        ("Wstęp", ("Am", "G", "C", "D", "Em", "D"), 1),
        ("Zwrotka", ("D", "G", "D", "C"), 2),
        ("Refren", ("Em", "D", "G", "Am", "C", "Hm", "D"), 2),
    ), note="o ton niżej, bez fis i cis (jak w oryginale: kapodaster na 2. progu)",
        strum=Strum(OLD_FAITHFUL, "4/4", 110), category=PL),
    Song("w-dobra-strone", "W dobrą stronę", "Dawid Podsiadło", "średnie", (
        ("Wstęp", ("Am", "G", "D"), 2),
        ("Zwrotka", ("Hm", "D", "G", "Hm", "D", "G", "Hm"), 1),
        ("Refren", ("Am", "G", "D"), 4),
    ), note="o ton niżej, bez cis (jak w oryginale: kapodaster na 2. progu)",
        strum=Strum(OLD_FAITHFUL, "4/4", 110), category=PL),
    # --- klasyka przy ognisku
    Song("wehikul-czasu", "Wehikuł czasu", "Dżem", "łatwe", (
        ("Zwrotka", ("G", "D", "Em", "C", "G", "D", "C", "G"), 2),
        ("Refren", ("D", "Em", "C", "G", "D", "Em", "C"), 1),
    ), note="o ton niżej (jak w oryginale: kapodaster na 2. progu)",
        strum=Strum(OLD_FAITHFUL, "4/4", 76), category=PL),
    Song("whisky", "Whisky", "Dżem", "łatwe", (
        ("Wstęp", ("G", "C"), 2),
        ("Zwrotka", ("G", "C", "G", "C", "D", "C", "Em", "Am", "D", "C", "Em", "Am",
                     "D", "G", "C", "G"), 1),
    ), note="Cadd9 uproszczone do C", strum=Strum("D-DU-DU-", "4/4", 70), category=PL),
    Song("jolka", "Jolka, Jolka pamiętasz", "Budka Suflera", "średnie", (
        ("Zwrotka", ("D", "A", "Hm", "D", "A", "Hm", "D", "A", "Em", "Hm", "D", "A", "G", "G"), 1),
        ("Refren", ("Em", "D", "Em", "D", "Em", "D", "Hm", "G", "A"), 1),
    ), note="Dsus4 / Dsus2 uproszczone do D", strum=Strum("D-D-DUDU", "4/4", 72), category=PL),
    Song("autobiografia", "Autobiografia", "Perfect", "średnie", (
        ("Zwrotka", ("Em", "Am", "D", "Em", "Am", "D", "Em", "Am", "D", "Em", "Am", "Em"), 1),
        ("Refren", ("C", "D", "G", "C", "Hm", "Am", F, "C"), 2),
    ), note="a7 uproszczone do Am", strum=Strum(OLD_FAITHFUL, "4/4", 120), category=PL),
]


def _carol(d: dict) -> Song:
    """Kolęda z tekstu z akordami: części i akordy wyciągamy z samego tekstu."""
    import re

    sections: list[tuple[str, tuple[str, ...], int]] = []
    name, chords = "Kolęda", []
    for line in d["text"].strip().splitlines():
        if line.startswith("#"):
            if chords:
                sections.append((name, tuple(chords), 1))
            name, chords = line.lstrip("#").strip(), []
            continue
        for c in re.findall(r"\[([^\]]+)\]", line):
            chords.append(F if c == "F" else c)
    if chords:
        sections.append((name, tuple(chords), 1))
    return Song(d["id"], d["title"], d["origin"], "łatwe" if len(set(
        c for _, cs, _ in sections for c in cs)) <= 5 else "średnie", tuple(sections),
        note="tekst: domena publiczna", strum=Strum(d["pattern"], d["meter"], d["bpm"]),
        category="kolędy", lyrics=d["text"].strip())


def _load_carols() -> list[Song]:
    from .koledy import KOLEDY
    return [_carol(d) for d in KOLEDY]


SONGS += _load_carols()
SONGS_BY_ID = {s.id: s for s in SONGS}
CATEGORIES = ["Polskie", "Zagraniczne", "Kolędy"]
_CAT_KEYS = ["polskie", "zagraniczne", "kolędy"]


def song_visible(song: "Song", mode: int | None = None) -> bool:
    """Piosenkę widać, gdy tryb jest dość wysoki i znasz w nim wszystkie jej chwyty."""
    from .chords_db import get_mode, is_visible
    m = get_mode() if mode is None else mode
    return song.min_mode <= m and all(is_visible(c, m) for c in song.chord_set())


def songs_in(category: int, with_hidden: bool = False, all_modes: bool = False) -> list[int]:
    """Numery piosenek (w SONGS) z danej kategorii (0 = polskie, 1 = zagraniczne, 2 = kolędy).
    Ukryte (usunięte przez Ciebie) i te ponad wybrany tryb („Poziom") pomijamy."""
    want = _CAT_KEYS[category]
    return [i for i, s in enumerate(SONGS) if s.category == want
            and (with_hidden or s.id not in HIDDEN)
            and (all_modes or song_visible(s))]


# ---------------------------------------------------------------- Twoje piosenki
HIDDEN: set[str] = set()            # usunięte (ukryte) piosenki wbudowane – da się przywrócić
CUSTOM_PREFIX = "wlasna-"
METERS = ["4/4", "3/4", "6/8"]
METER_SLOTS = {"4/4": 8, "3/4": 6, "6/8": 6}   # pól bicia na takt
METER_PRESETS = {                               # gotowe wzory (przycisk „wzór") dla metrum
    "4/4": [OLD_FAITHFUL, "D-D-D-D-", "D-DUD-DU", "D-DUDUDU", "D---D---"],
    "3/4": ["D-D-D-", "D-DUDU", "D-D-DU", "D-----"],
    "6/8": ["D-DUDU", "D--D-U", "D-UD-U", "D--D--"],
}
STRUM_PRESETS = [                   # (opis, wzór, metrum) – do wyboru przy budowaniu piosenki
    ("↓ · ↓↑ · ↑↓↑", OLD_FAITHFUL, "4/4"),
    ("↓ · ↓ · ↓ · ↓ ·", "D-D-D-D-", "4/4"),
    ("↓ · ↓↑ ↓ · ↓↑", "D-DUD-DU", "4/4"),
    ("3/4: ↓ · ↓ · ↓ ·", "D-D-D-", "3/4"),
    ("6/8: ↓ · ↓↑↓↑", "D-DUDU", "6/8"),
]


def is_custom(song_id: str) -> bool:
    return song_id.startswith(CUSTOM_PREFIX)


PART_TYPES = ["Wstęp", "Zwrotka", "Przed refrenem", "Refren", "Przejście", "Solo",
              "Zakończenie"]                  # klocki do budowania piosenki


def custom_sections(d: dict) -> tuple:
    """Części Twojej piosenki: [{typ, chwyty, powtorz}] (powtorz 0 = aż do „Dalej")."""
    out = []
    parts = d.get("czesci")
    if not parts and d.get("chwyty"):                   # starszy zapis: jeden ciąg akordów
        parts = [{"typ": "Piosenka", "chwyty": d["chwyty"], "powtorz": 1}]
    count: dict[str, int] = {}
    for p in parts or []:
        chords = tuple(F if c == "F" else c for c in p.get("chwyty", []))
        if not chords:
            continue
        typ = p.get("typ") or "Część"
        count[typ] = count.get(typ, 0) + 1
        out.append((typ, chords, max(0, int(p.get("powtorz", 1)))))
    return tuple(out) or (("Piosenka", ("C",), 1),)


def custom_song(d: dict) -> Song:
    """Twoja piosenka (z ustawień) jako zwykła piosenka aplikacji."""
    return Song(d["id"], d.get("tytul") or "Moja piosenka", d.get("wykonawca") or "Twoja piosenka",
                "własna", custom_sections(d), note="zbudowana przez Ciebie",
                strum=Strum(d.get("bicie", OLD_FAITHFUL), d.get("metrum", "4/4"),
                            int(d.get("bpm", 80))),
                category=d.get("kategoria", "polskie"))


def set_user_songs(customs: list[dict], hidden: list[str]) -> None:
    """Wczytuje Twoje piosenki i listę ukrytych (z pliku z postępami)."""
    SONGS[:] = [s for s in SONGS if not is_custom(s.id)]
    for d in customs:
        if isinstance(d, dict) and d.get("id", "").startswith(CUSTOM_PREFIX) \
                and (d.get("chwyty") or d.get("czesci")):
            SONGS.append(custom_song(d))
    SONGS_BY_ID.clear()
    SONGS_BY_ID.update({s.id: s for s in SONGS})
    HIDDEN.clear()
    HIDDEN.update(h for h in hidden if h in SONGS_BY_ID)


def new_custom_id(customs: list[dict]) -> str:
    used = {d.get("id") for d in customs}
    k = 1
    while f"{CUSTOM_PREFIX}{k}" in used:
        k += 1
    return f"{CUSTOM_PREFIX}{k}"


class SongSession:
    """Tryb „Czekam na akord" – nauka krok po kroku, bez tempa.

    Dla każdego akordu piosenki program pokazuje po kolei KAŻDE uderzenie wzoru bicia
    (w dół ↓ albo w górę ↑) i czeka, aż je zagrasz (wykrywa uderzenie w struny).
    Pierwsze uderzenie na nowym akordzie musi brzmieć jak ten akord – jeśli nie, prosi
    o poprawkę i czeka dalej. Gdy zagrasz cały wzór, przechodzi do następnego akordu.
    Nic nie ucieka: żadne uderzenie nie zostanie pominięte.

    Kierunku uderzenia mikrofon nie rozpozna pewnie – pilnujesz go sam, patrząc na strzałkę."""

    CHORD_HITS = 2          # tyle analiz z trafieniem po uderzeniu = akord brzmi dobrze
    CHECK_S = 0.7           # tyle czekamy po uderzeniu na potwierdzenie akordu

    def __init__(self, song: Song, custom_steps: list[tuple[str, str]] | None = None,
                 loops: list[tuple[int, int]] | None = None):
        self.song = song
        self.steps = custom_steps or song.steps()
        # części „aż do Dalej": po ostatnim akordzie wracamy na początek części
        self.loops = [{"start": a, "end": b, "released": False} for a, b in (loops or [])]
        self.loop_count = 0
        self.pattern = song.strum.pattern
        self.strokes = [k for k, c in enumerate(self.pattern) if c != "-"]   # pola z uderzeniem
        self.state = "idle"            # idle | playing | paused | done
        self.index = 0                 # bieżący akord
        self.stroke = 0                # bieżące uderzenie we wzorze (numer w self.strokes)
        self.chord_ok = False          # akord bieżącego kroku już potwierdzony
        self.started_at = self.step_at = self.finished_at = 0.0
        self.times: list[float] = []   # ile trwało złapanie każdego akordu
        self.last_hit_at = 0.0         # ostatnie zaliczone uderzenie (do „mignięcia")
        self.wrong_at = 0.0            # ostatnie uderzenie z niewłaściwym akordem
        self.retries = 0               # ile razy trzeba było poprawić akord
        self.strokes_done = 0
        self._pending: float | None = None
        self._hits = 0
        self._last_onset = 0.0
        self.changes: list[tuple[str, str, float]] = []   # (z, na, ile trwało złapanie)
        self._timed = False
        self._prev_chord: str | None = None

    def start(self, now: float) -> None:
        self.state = "playing"
        self.index = self.stroke = 0
        self.chord_ok = False
        self.started_at = self.step_at = now
        self.times, self.retries, self.strokes_done = [], 0, 0
        self.changes, self._timed, self._prev_chord = [], False, None
        self._pending, self._hits = None, 0
        self._last_onset = now

    def stop(self) -> None:
        self.state = "idle"

    def pause(self, now: float) -> None:
        """Pauza: zostajemy na tym samym akordzie i uderzeniu."""
        if self.state == "playing":
            self.state = "paused"

    def resume(self, now: float) -> None:
        """Wznowienie w miejscu pauzy (akord sprawdzimy jeszcze raz – mogłeś zdjąć palce)."""
        self.state = "playing"
        self.chord_ok = False
        self._pending = None
        self._last_onset = now
        self.step_at = now

    @property
    def current(self) -> tuple[str, str] | None:
        return self.steps[self.index] if self.index < len(self.steps) else None

    @property
    def progress(self) -> float:
        return self.index / len(self.steps) if self.steps else 0.0

    @property
    def total_strokes(self) -> int:
        return len(self.steps) * len(self.strokes)

    def stroke_dir(self) -> str:
        """Kierunek bieżącego uderzenia: "D" albo "U"."""
        return self.pattern[self.strokes[self.stroke]] if self.strokes else "D"

    def slot(self) -> int:
        """Pole wzoru bicia z bieżącym uderzeniem."""
        return self.strokes[self.stroke] if self.strokes else 0

    def rest_before(self) -> bool:
        """Czy tuż przed bieżącym uderzeniem jest pauza (ręka mija struny)?"""
        k = self.slot()
        return k > 0 and self.pattern[k - 1] == "-"

    def checking(self) -> bool:
        return self._pending is not None

    def update(self, now: float, target_heard: bool | None, onsets=(),
               chord_known: bool = True) -> str | None:
        """Zwraca: "stroke" (zaliczone uderzenie), "wrong" (akord brzmi źle), "next" (następny
        akord), "done" (koniec piosenki) albo None."""
        if self.state != "playing":
            return None
        if not chord_known:
            self.chord_ok = True               # chwyt spoza aplikacji – sprawdzamy tylko bicie
        event = None
        for t in onsets:
            if t <= self._last_onset:
                continue
            self._last_onset = t
            if self.chord_ok:
                event = self._accept(now) or event
            else:
                self._pending, self._hits = t, 0   # sprawdzamy, czy to właściwy akord
        if self._pending is not None:
            if target_heard:
                self._hits += 1
            if self._hits >= self.CHORD_HITS:
                self._pending = None
                self.chord_ok = True
                if not self._timed:                    # po pauzie nie liczymy drugi raz
                    t = max(0.0, now - self.step_at)
                    self.times.append(t)
                    if self._prev_chord is not None:
                        self.changes.append((self._prev_chord, self.steps[self.index][1], t))
                    self._timed = True
                event = self._accept(now) or event
            elif now - self._pending > self.CHECK_S:
                self._pending = None
                self.retries += 1
                self.wrong_at = now
                event = "wrong"
        return event

    def _accept(self, now: float) -> str:
        self.strokes_done += 1
        self.last_hit_at = now
        self.stroke += 1
        if self.stroke < len(self.strokes):
            return "stroke"
        self.stroke = 0
        nxt = self.index + 1
        for lp in self.loops:
            if not lp["released"] and lp["start"] <= self.index < lp["end"] and nxt == lp["end"]:
                nxt = lp["start"]                  # jeszcze raz ta sama część
                self.loop_count += 1
        prev = self.index
        self.index = nxt
        self.chord_ok = False
        self.step_at = now
        self._timed = False
        self._prev_chord = self.steps[prev][1]
        if self.index >= len(self.steps):
            self.state = "done"
            self.finished_at = now
            return "done"
        if self.steps[self.index][1] == self.steps[prev][1]:
            self.chord_ok = True               # ten sam akord co przed chwilą – już sprawdzony
            self.times.append(0.0)
            self._timed = True
        return "next"

    def current_loop(self) -> dict | None:
        """Część „aż do Dalej", w której teraz jesteś (jeszcze nie zwolniona)."""
        return next((lp for lp in self.loops if not lp["released"]
                     and lp["start"] <= self.index < lp["end"]), None)

    def release(self, now: float = 0.0) -> bool:
        """„Dalej": skończ powtarzanie bieżącej części (po jej końcu gramy dalej)."""
        lp = self.current_loop()
        if lp is None:
            return False
        lp["released"] = True
        return True

    def slowest_change(self) -> tuple[str, str, float] | None:
        """Najdłuższe łapanie akordu (z, na, czas) – bez pierwszego akordu."""
        if not self.changes:
            return None
        return max(self.changes, key=lambda c: c[2])
