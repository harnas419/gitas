"""Piosenka „w tempie z biciem": nauka bicia zamiast wyścigu.

Piosenka idzie sama, takt po takcie, w wybranym tempie (z metronomem). Każdy takt to jeden
akord i jeden wzór bicia (np. ↓ · ↓↑ · ↑↓↑). Program:
  - pokazuje, które uderzenie wzoru jest TERAZ (kursor na pasku bicia),
  - z mikrofonu wyłapuje uderzenia w struny (nagły skok głośności – audio.py → onset_at)
    i przypisuje każde do najbliższego pola wzoru:
        w rytm (zielone), za wcześnie / za późno (żółte), uderzenie w pauzie (czerwone),
        a pola wzoru bez uderzenia – pominięte,
  - sprawdza, czy w takcie słychać właściwy akord,
  - na końcu podsumowuje i podpowiada, co poprawić (spieszysz się, gubisz ruchy w górę…).

Kierunku uderzenia (↓ czy ↑) mikrofon nie odróżni pewnie – oceniamy rytm i akordy, a kierunek
pokazują strzałki. Klasa nie dotyka sprzętu – dostaje czasy uderzeń i „czy słychać akord",
więc da się ją testować bez mikrofonu.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .songs import Song

SPEEDS = (0.6, 0.8, 1.0)          # tempo względem oryginału
SPEED_LABELS = ["60%", "80%", "100%"]
COUNT_IN_BARS = 1
CHORD_HITS_NEEDED = 2             # tyle analiz z trafieniem = akord w takcie zaliczony


@dataclass
class BarResult:
    chord: str
    slots: list[str | None]                 # na każde pole wzoru: wynik albo None (jeszcze nic)
    offsets: list[float] = field(default_factory=list)   # odchyłki trafionych uderzeń (s)
    chord_hits: int = 0

    @property
    def chord_ok(self) -> bool:
        return self.chord_hits >= CHORD_HITS_NEEDED


class RhythmSession:
    """Stany: idle → countdown (takt odliczania) → playing → done; pauza: paused."""

    def __init__(self, song: Song, steps: list[tuple[str, str]] | None = None,
                 speed: float = 0.6, loops: list[tuple[int, int]] | None = None):
        self.song = song
        self.steps = list(steps or song.steps())  # [(część, akord)] – jeden akord = jeden takt
        # części „aż do Dalej": pod koniec części doklejamy jej kolejne powtórzenie
        self.loops = [{"start": a, "end": b, "released": False} for a, b in (loops or [])]
        self.strum = song.strum
        self.pattern = self.strum.pattern
        self.n = len(self.pattern)
        self.speed = speed
        self.bpm = max(30, int(round(self.strum.bpm * speed)))
        per_beat = self.strum.per_beat
        self.beats_per_bar = self.n // per_beat
        self.beat_s = 60.0 / self.bpm
        self.slot_s = self.beat_s / per_beat
        self.bar_s = self.slot_s * self.n
        self.ok_tol = min(0.09, 0.3 * self.slot_s)     # do tylu sekund = „w rytm"
        self.state = "idle"
        self.t0 = 0.0                 # pierwsze kliknięcie odliczania
        self.song_t0 = 0.0            # początek pierwszego taktu piosenki
        self.finished_at = 0.0
        self.bars: list[BarResult] = []
        self._last_onset = -1.0
        self._cur = 0
        self.play_start = 0.0
        self.resume_bar = 0

    # ------------------------------------------------------------ czas
    def start(self, t0: float) -> None:
        self.t0 = t0
        self.song_t0 = t0 + COUNT_IN_BARS * self.bar_s
        self.play_start = self.song_t0        # kiedy zaczyna się granie (po odliczaniu)
        self.resume_bar = 0
        self.state = "countdown"
        self.bars = [BarResult(ch, [None] * self.n) for _, ch in self.steps]
        self._cur = 0
        self._last_onset = -1.0

    def stop(self) -> None:
        self.state = "idle"

    def pause(self, now: float) -> None:
        """Pauza: zapamiętujemy takt, w którym przerwałeś (wznowienie od jego początku)."""
        if self.state not in ("countdown", "playing"):
            return
        self.resume_bar = min(max(0, self.bar_index(now)), len(self.bars) - 1)
        self.state = "paused"

    def resume(self, t0: float) -> None:
        """Wznowienie od taktu z pauzy: jeden takt odliczania i gramy dalej.
        Wyniki taktów sprzed pauzy zostają, takt przerwany i dalsze liczymy od nowa."""
        b = self.resume_bar
        for bar in self.bars[b:]:
            bar.slots, bar.offsets, bar.chord_hits = [None] * self.n, [], 0
        self.play_start = t0 + COUNT_IN_BARS * self.bar_s
        self.song_t0 = self.play_start - b * self.bar_s
        self._cur = b
        self._last_onset = -1.0
        self.state = "countdown"

    def pos(self, now: float) -> float:
        """Pozycja w taktach od początku piosenki (ujemna = odliczanie)."""
        return (now - self.song_t0) / self.bar_s

    def bar_index(self, now: float) -> int:
        return int(self.pos(now) // 1)

    def slot_index(self, now: float) -> int:
        p = self.pos(now)
        return int((p - (p // 1)) * self.n)

    def count_in(self, now: float) -> int | None:
        """Odliczanie: ile uderzeń metronomu zostało (4, 3, 2, 1) albo None."""
        if self.state != "countdown":
            return None
        left = (self.play_start - now) / self.beat_s
        return max(1, int(left) + 1) if left > 0 else None

    def current(self, now: float) -> tuple[str, str] | None:
        i = min(max(0, self.bar_index(now)), len(self.steps) - 1)
        return self.steps[i] if self.steps else None

    # ------------------------------------------------------------ wejście
    def feed_onset(self, t: float) -> str | None:
        """Uderzenie w struny w chwili t (time.monotonic). Zwraca wynik pola albo None."""
        if self.state not in ("countdown", "playing") or t <= self._last_onset:
            return None
        self._last_onset = t
        if t < self.play_start - 0.5 * self.slot_s:
            return None                           # uderzenie w czasie odliczania
        rel = (t - self.song_t0) / self.slot_s
        k = int(round(rel))
        if k < 0 or k >= len(self.bars) * self.n:
            return None
        dev = (rel - k) * self.slot_s
        bar, slot = divmod(k, self.n)
        b = self.bars[bar]
        if self.pattern[slot] == "-":
            # pauza: liczymy jako błąd tylko wyraźne uderzenie, nie „rozmazane" sąsiednie
            if abs(dev) < 0.3 * self.slot_s and b.slots[slot] is None:
                b.slots[slot] = "extra"
                return "extra"
            return None
        if b.slots[slot] in ("ok", "early", "late"):
            return None                                   # to samo uderzenie drugi raz
        res = "ok" if abs(dev) <= self.ok_tol else ("early" if dev < 0 else "late")
        b.slots[slot] = res
        b.offsets.append(dev)
        return res

    def update(self, now: float, heard: bool | None, onsets: list[float] = ()) -> str | None:
        """Co klatkę. heard = czy w tej analizie słychać akord bieżącego taktu.
        Zwraca "bar" po skończonym takcie, "done" na końcu piosenki."""
        if self.state not in ("countdown", "playing"):
            return None
        for t in onsets:
            self.feed_onset(t)
        if self.state == "countdown" and now >= self.play_start - 0.5 * self.slot_s:
            self.state = "playing"
        if self.state != "playing":
            return None
        bi = self.bar_index(now)
        self._extend_loops(now, bi)
        event = None
        # pola, których czas minął (z zapasem na spóźnione uderzenie) → pominięte
        horizon = (now - self.song_t0) / self.slot_s - 0.5
        last_k = min(int(horizon), len(self.bars) * self.n - 1)
        for k in range(max(0, self._cur * self.n - self.n), last_k + 1):
            bar, slot = divmod(k, self.n)
            if self.pattern[slot] != "-" and self.bars[bar].slots[slot] is None:
                self.bars[bar].slots[slot] = "miss"
            elif self.pattern[slot] == "-" and self.bars[bar].slots[slot] is None:
                self.bars[bar].slots[slot] = "rest"
        if 0 <= bi < len(self.bars) and heard:
            self.bars[bi].chord_hits += 1
        if bi != self._cur and bi > self._cur:
            event = "bar"
            self._cur = bi
        if now >= self.song_t0 + len(self.bars) * self.bar_s + 0.5 * self.slot_s:
            for b in self.bars:
                b.slots = [("miss" if self.pattern[i] != "-" else "rest") if v is None else v
                           for i, v in enumerate(b.slots)]
            self.state = "done"
            self.finished_at = now
            return "done"
        return event

    # ------------------------------------------------------------ części „aż do Dalej"
    def current_loop(self, now: float) -> dict | None:
        bi = self.bar_index(now)
        return next((lp for lp in self.loops if not lp["released"]
                     and lp["start"] <= bi < lp["end"]), None)

    def release(self, now: float) -> bool:
        """„Dalej": ta część gra do końca i potem idziemy dalej."""
        lp = self.current_loop(now)
        if lp is None:
            return False
        lp["released"] = True
        return True

    def _extend_loops(self, now: float, bi: int) -> None:
        p = self.pos(now)
        for lp in self.loops:
            if lp["released"] or bi != lp["end"] - 1 or p - bi < 0.5:
                continue
            a, b = lp["start"], lp["end"]
            chunk = self.steps[a:b]
            self.steps[b:b] = chunk
            self.bars[b:b] = [BarResult(ch, [None] * self.n) for _, ch in chunk]
            for other in self.loops:
                if other is not lp and other["start"] >= b:
                    other["start"] += len(chunk)
                    other["end"] += len(chunk)
            lp["start"], lp["end"] = b, b + len(chunk)

    # ------------------------------------------------------------ wyniki
    def played_bars(self, now: float | None = None) -> list[BarResult]:
        if self.state == "done" or now is None:
            return self.bars
        return self.bars[:max(0, min(len(self.bars), self.bar_index(now)))]

    def stats(self, bars: list[BarResult] | None = None) -> dict:
        bars = self.bars if bars is None else bars
        strums = sum(1 for _ in bars for c in self.pattern if c != "-")
        cnt = {k: 0 for k in ("ok", "early", "late", "miss", "extra")}
        miss_d = miss_u = n_d = n_u = 0
        for b in bars:
            for i, v in enumerate(b.slots):
                if v in cnt:
                    cnt[v] += 1
                if self.pattern[i] == "D":
                    n_d += 1
                    miss_d += v == "miss"
                elif self.pattern[i] == "U":
                    n_u += 1
                    miss_u += v == "miss"
        offs = [o for b in bars for o in b.offsets]
        mean = sum(offs) / len(offs) if offs else 0.0
        chords_ok = sum(b.chord_ok for b in bars)
        return {
            "strums": strums, "ok": cnt["ok"], "early": cnt["early"], "late": cnt["late"],
            "miss": cnt["miss"], "extra": cnt["extra"],
            "hit": cnt["ok"] + cnt["early"] + cnt["late"],
            "rhythm": cnt["ok"] / strums if strums else 0.0,
            "mean_offset": mean, "miss_d": miss_d / n_d if n_d else 0.0,
            "miss_u": miss_u / n_u if n_u else 0.0,
            "bars": len(bars), "chords_ok": chords_ok,
        }

    def hints(self, bars: list[BarResult] | None = None, limit: int = 3) -> list[str]:
        """Podpowiedzi „jak trener": najważniejsze rzeczy do poprawy."""
        bars = self.bars if bars is None else bars
        if not bars:
            return []
        s = self.stats(bars)
        out: list[str] = []
        if s["hit"] < 0.25 * s["strums"]:
            out.append("Prawie nie słyszę uderzeń – graj bliżej mikrofonu albo trochę mocniej.")
            return out
        if s["miss_d"] > 0.3:
            out.append("Gubisz uderzenia w dół (↓) – to one trzymają rytm, nie odpuszczaj ich.")
        if s["miss_u"] > 0.4:
            out.append("Gubisz ruchy w górę (↑) – ręka wraca do góry i lekko zahacza cienkie "
                       "struny.")
        if s["extra"] > max(1, 0.15 * len(bars)):
            out.append("Uderzasz w pauzach (·) – tam ręka dalej się rusza, ale omija struny.")
        if s["hit"] >= 4:
            m = s["mean_offset"] * 1000
            if m < -45:
                out.append(f"Spieszysz się (średnio {abs(m):.0f} ms za wcześnie) – uderzaj "
                           f"razem z kliknięciem.")
            elif m > 45:
                out.append(f"Spóźniasz się (średnio {m:.0f} ms) – zacznij ruch ręki chwilę "
                           f"wcześniej.")
        bad = [(self.steps[i - 1][1], b.chord) for i, b in enumerate(bars)
               if i > 0 and not b.chord_ok and self.steps[i - 1][1] != b.chord]
        if bad and s["chords_ok"] < 0.8 * len(bars):
            a, b = max(set(bad), key=bad.count)
            out.append(f"Najtrudniej idzie zmiana {_short(a)} → {_short(b)} – przećwicz ją "
                       f"powoli albo zmniejsz tempo.")
        if not out:
            out.append("Świetnie – równe bicie i dobre akordy! Spróbuj szybszego tempa.")
        return out[:limit]


def _short(name: str) -> str:
    return name.replace(" (łatwy)", "")
