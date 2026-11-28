"""Testy ćwiczeń, piosenek i zapisu postępów (bez mikrofonu, czas symulowany).

Uruchom:  uv run python tests/test_practice.py
"""

import sys
import tempfile
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from test_audio_synth import SR, strum  # noqa: E402

from gitara.audio import AudioAnalyzer, AudioState  # noqa: E402
from gitara.chords_db import CHORDS_BY_NAME  # noqa: E402
from gitara.config import AudioConfig  # noqa: E402
from gitara.feedback import is_hit  # noqa: E402
from gitara.practice import EXERCISES, EXERCISES_BY_ID, ChangeDrill, MetronomeDrill  # noqa: E402
from gitara.progress import Progress, Session, now_iso  # noqa: E402
from gitara.songs import SONGS_BY_ID, SongSession  # noqa: E402

fails = 0


def check(ok, msg):
    global fails
    fails += not ok
    print(f"  {'OK ' if ok else 'ZLE'} {msg}")


def test_change_drill():
    print("Zmiany na czas (G ↔ C, 4 zmiany):")
    d = ChangeDrill(EXERCISES_BY_ID["g-c"], n_changes=4, countdown_s=3)
    t = 0.0
    d.start(t)
    d.update(1.0, False)
    check(d.state == "countdown", "odliczanie trwa")
    t = 3.1
    d.update(t, None)
    check(d.state == "first" and d.target == "G", "po odliczaniu: złap pierwszy akord (G)")
    for k in range(2):
        t += 0.06
        d.update(t, True)
    check(d.state == "running" and d.target == "C", "G zagrane → teraz C, zegar startuje")
    planned = [1.2, 0.9, 1.5]
    for dur in planned:
        start = t
        while t + 0.06 - start < dur - 1e-9:
            t += 0.06
            d.update(t, False)
        t += 0.06                      # tu akord pierwszy raz zabrzmiał (≈ start + dur)
        d.update(t, True)
        t += 0.06                      # potwierdzenie
        ev = d.update(t, True)
    check(len(d.times) == 3 and all(abs(a - b) < 0.1 for a, b in zip(d.times, planned)),
          f"zmierzone czasy {[round(x, 2) for x in d.times]} ≈ {planned}")
    # czwarta zmiana – przekroczenie czasu
    while d.state == "running":
        t += 0.06
        ev = d.update(t, False)
    check(d.state == "done" and d.times[-1] is None and d.misses == 1, "brak trafienia po 8 s = pudło")
    check(abs(d.avg - sum(planned) / 3) < 0.1 and abs(d.best - 0.9) < 0.1,
          f"średnia {d.avg:.2f} s, najlepsza {d.best:.2f} s")
    del ev


def test_metronome_drill():
    print("Z metronomem (60 BPM, 4 uderzenia na akord, 4 takty):")
    d = MetronomeDrill(EXERCISES_BY_ID["am-c"], bpm=60, beats_per_chord=4, bars=4)
    d.start(t0=10.0)
    check(d.target(10.5) == "Am", "w odliczaniu pokazuje pierwszy akord")
    events = []
    t = 10.0
    # odliczanie 4 s, potem takty po 4 s: trafiamy w taktach 0, 1, 3 (2 pomijamy)
    hit_windows = {0: 14.3, 1: 18.6, 3: 26.2}
    while t < 31:
        t += 0.05
        bar = d.bar_at(t)
        heard = any(abs(t - hw) < 0.08 for b, hw in hit_windows.items() if b == bar)
        ev = d.update(t, heard)
        if ev:
            events.append(ev)
    check(d.state == "done", "ćwiczenie zakończone po 4 taktach")
    check(d.hits == 3 and d.results[2] is None, f"trafienia {d.hits}/4, takt 3 pominięty")
    lat = [round(r, 2) for r in d.results if r is not None]
    check(all(0 < x < 1 for x in lat), f"opóźnienia względem „raz” {lat} s")
    check(d.target(19.0) == "C" and d.target(23.0) == "Am", "akordy zmieniają się co takt")


def test_song():
    print("Piosenka krok po kroku czeka na każde uderzenie i właściwy akord:")
    s = SongSession(SONGS_BY_ID["zombie"])
    s.start(0.0)
    t = 0.0
    first = s.current[1]
    for _ in range(30):                  # długo nic → piosenka stoi
        t += 0.06
        s.update(t, False)
    check(s.index == 0 and s.current[1] == first, f"bez uderzeń stoi na {first}")
    t += 0.06
    s.update(t, False, [t])              # uderzenie złym akordem
    for _ in range(15):
        t += 0.06
        s.update(t, False)
    check(s.retries == 1 and s.stroke == 0, "zły akord → poprawka, uderzenie się nie liczy")
    s.update(t + 0.06, True, [t + 0.06])
    for _ in range(3):
        t += 0.06
        s.update(t + 0.06, True)
    before = (s.index, s.stroke)
    s.pause(t)
    t += 5
    s.update(t, True, [t])               # w pauzie nic się nie liczy
    s.resume(t)
    check(s.state == "playing" and (s.index, s.stroke) == before and not s.chord_ok,
          f"pauza i wznowienie w tym samym miejscu (akord {before[0] + 1}, uderzenie "
          f"{before[1] + 1}), akord sprawdzany od nowa")
    n = len(s.steps)
    guard = 0
    while s.state == "playing" and guard < 10000:
        guard += 1
        t += 0.3
        s.update(t, True, [t])           # uderzenie
        for _ in range(2):
            t += 0.06
            s.update(t, True)
    check(s.state == "done" and len(s.times) == n and s.strokes_done == s.total_strokes,
          f"przeszła wszystkie {n} akordów i {s.total_strokes} uderzeń")


def test_progress():
    print("Zapis postępów:")
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "postepy.json"
        p = Progress(path)
        p.complete_chord("Am")
        p.add_session(Session("zmiany", "g-c", "G ↔ C", now_iso(), 42.0, [1.2, None, 0.8], 2, 3))
        p.add_session(Session("zmiany", "g-c", "G ↔ C", now_iso(), 30.0, [0.7, 0.6], 2, 2))
        q = Progress(path)
        check(q.chords_completed == {"Am"} and len(q.sessions) == 2, "odczyt po zapisie")
        check(abs(q.best_avg("g-c") - 0.65) < 1e-9 and abs(q.best_change() - 0.6) < 1e-9,
              f"najlepsza średnia {q.best_avg('g-c')}, najlepsza zmiana {q.best_change()}")
        check(q.streak_days() == 1 and abs(q.total_time_s() - 72) < 1e-9, "seria dni i łączny czas")


def test_is_hit():
    print("Szybkie rozpoznanie akordu (wszystkie pary z ćwiczeń, syntetyczna gitara):")
    cfg = AudioConfig()
    win = int(cfg.window_s * SR)
    cache = {}

    def state(name):
        if name not in cache:
            y = strum(list(CHORDS_BY_NAME[name].frets), seed=len(name) * 7)
            an, st = AudioAnalyzer(cfg), AudioState(ready=True)
            for s0 in (0.05, 0.11):
                st = an.analyze(y[int(s0 * SR):int(s0 * SR) + win], SR, st)
            st.ready = True
            cache[name] = st
        return cache[name]

    wrong = []
    for ex in EXERCISES:
        if ex.random:
            continue                       # losowe: sprawdzamy niżej tylko sąsiednie pary
        for a in ex.chords:
            if not is_hit(CHORDS_BY_NAME[a], state(a)):
                wrong.append(f"{a} nie rozpoznany")
            for b in ex.chords:
                if b != a and is_hit(CHORDS_BY_NAME[b], state(a)):
                    wrong.append(f"{a} wzięty za {b}")
    check(not wrong, f"błędy: {sorted(set(wrong)) or 'brak'}")

    # „Losowe chwyty": kolejne chwyty nigdy nie są tak podobne, żeby zmiana zaliczyła się sama
    import random
    from gitara.practice import random_exercise
    rnd = random.Random(5)
    base = next(e for e in EXERCISES if e.random)
    bad = []
    for _ in range(40):
        seq = random_exercise(base, rng=rnd).chords
        check_len = len(seq) == 10
        for a, b in zip(seq, seq[1:]):
            if is_hit(CHORDS_BY_NAME[b], state(a)):
                bad.append(f"{a}→{b}")
        if not check_len:
            bad.append("zła długość")
    check(not bad, f"losowe chwyty: 40 losowań po 10, problemy: {sorted(set(bad)) or 'brak'}")


if __name__ == "__main__":
    t0 = time.time()
    test_change_drill()
    test_metronome_drill()
    test_song()
    test_progress()
    test_is_hit()
    print("WYNIK:", "wszystko OK" if fails == 0 else f"{fails} błędów")
    sys.exit(1 if fails else 0)
