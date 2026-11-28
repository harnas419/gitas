"""Test trybu „W tempie z biciem": syntetyczna gitara gra bicie, sztuczny zegar,
prawdziwa analiza dźwięku (wykrywanie uderzeń) + ocena RhythmSession.

Uruchom:  uv run python tests/test_rhythm.py
"""

import time

import numpy as np

CLOCK = [1000.0]
time.monotonic = lambda: CLOCK[0]

from gitara import guitar_synth as G  # noqa: E402
from gitara.audio import AudioAnalyzer, AudioState  # noqa: E402
from gitara.chords_db import CHORDS_BY_NAME  # noqa: E402
from gitara.config import AudioConfig  # noqa: E402
from gitara.feedback import is_hit  # noqa: E402
from gitara.rhythm import RhythmSession  # noqa: E402
from gitara.songs import SONGS_BY_ID  # noqa: E402

T0 = 1000.0       # zegar w chwili startu nagrania


def play(song_id, speed=0.6, shift=0.0, skip_up=False, extra_rest=False, wrong_chord=None,
         jitter=0.012):
    song = SONGS_BY_ID[song_id]
    rs = RhythmSession(song, song.steps()[:6], speed)
    start = 0.5                                    # pierwsze kliknięcie odliczania (s nagrania)
    rs.start(T0 + start)
    rng = np.random.default_rng(5)
    notes = []
    for b, (_, ch) in enumerate(rs.steps):
        shape = CHORDS_BY_NAME[wrong_chord or ch]
        for k, c in enumerate(rs.pattern):
            t = (rs.song_t0 - T0) + (b * rs.n + k) * rs.slot_s + shift + rng.normal(0, jitter)
            if c == "D" or (c == "U" and not skip_up):
                notes += G.strum_notes(shape, t, c, rng=rng)
            elif c == "-" and extra_rest and k == 1:
                notes += G.strum_notes(shape, t, "D", rng=rng)
    total = (rs.song_t0 - T0) + len(rs.steps) * rs.bar_s + 1.0
    y = G.render(notes, total) * 0.25
    y = y + np.random.default_rng(4).normal(0, 2e-4, y.size).astype(np.float32)
    cfg = AudioConfig()
    an, st = AudioAnalyzer(cfg), AudioState(ready=True)
    sr, win, hop = G.SR, int(cfg.window_s * G.SR), int(cfg.hop_s * G.SR)
    seen = 0.0
    for end in range(win, y.size, hop):
        CLOCK[0] = T0 + end / sr
        st = an.analyze(y[end - win:end], sr, st, new_samples=hop, end_time=CLOCK[0])
        st.ready = True
        on = []
        if st.onset_at > seen:
            on, seen = [st.onset_at], st.onset_at
        bi = min(max(0, rs.bar_index(CLOCK[0])), len(rs.steps) - 1)
        heard = is_hit(CHORDS_BY_NAME[rs.steps[bi][1]], st)
        rs.update(CLOCK[0], heard, on)
    return rs


def run() -> int:
    fails = 0

    def check(ok, msg):
        nonlocal fails
        fails += not ok
        print(f"  {'OK ' if ok else 'ZLE'} {msg}")

    rs = play("nie-ma-fal")
    s = rs.stats()
    check(rs.state == "done", "piosenka dochodzi do końca sama (bez czekania)")
    check(s["rhythm"] >= 0.85 and s["chords_ok"] >= 5,
          f"równe bicie: {s['rhythm']:.0%} w rytm, akordy {s['chords_ok']}/{s['bars']}, "
          f"średnio {s['mean_offset'] * 1000:+.0f} ms  → {rs.hints()[0]}")
    rs = play("nie-ma-fal", shift=0.11)
    s = rs.stats()
    check(s["late"] > s["ok"] and any("Spóźniasz" in h for h in rs.hints()),
          f"spóźnione o 110 ms: {s['ok']} w rytm, {s['late']} za późno → {rs.hints()[:2]}")
    rs = play("nie-ma-fal", shift=-0.11)
    check(any("Spieszysz" in h for h in rs.hints()), f"za wcześnie: {rs.hints()[:2]}")
    rs = play("nie-ma-fal", skip_up=True)
    s = rs.stats()
    check(s["miss_u"] > 0.8 and any("w górę" in h for h in rs.hints()),
          f"bez ruchów w górę: pominięte ↑ {s['miss_u']:.0%} → {rs.hints()[:2]}")
    rs = play("nie-ma-fal", extra_rest=True)
    s = rs.stats()
    check(s["extra"] >= 4 and any("pauzach" in h for h in rs.hints()),
          f"uderzenia w pauzie: {s['extra']} → {rs.hints()[:2]}")
    rs = play("nie-ma-fal", wrong_chord="D")
    s = rs.stats()
    check(s["chords_ok"] <= 1, f"zły akord przez całą piosenkę: dobre akordy {s['chords_ok']}/6")
    rs = play("perfect", speed=0.8)
    s = rs.stats()
    check(s["rhythm"] >= 0.8, f"6/8 (Perfect, 80%): {s['rhythm']:.0%} w rytm")
    # pauza i wznowienie od miejsca zatrzymania (sama logika, bez dźwięku)
    song = SONGS_BY_ID["nie-ma-fal"]
    rs = RhythmSession(song, song.steps()[:6], 0.6)
    rs.start(0.0)

    def strum_bars(a, b):
        for bar in range(a, b):
            for k, c in enumerate(rs.pattern):
                if c != "-":
                    t = rs.song_t0 + (bar * rs.n + k) * rs.slot_s
                    rs.update(t, True, [t])
    strum_bars(0, 3)
    t_pause = rs.song_t0 + 3.4 * rs.bar_s
    rs.update(t_pause, True)
    rs.pause(t_pause)
    kept = [list(b.slots) for b in rs.bars[:3]]
    check(rs.state == "paused" and rs.resume_bar == 3, f"pauza w takcie {rs.resume_bar + 1}")
    rs.resume(100.0)                       # po przerwie, nowe kliknięcie odliczania
    check(rs.count_in(100.0) is not None and rs.bar_index(rs.play_start) == 3,
          "wznowienie: odliczanie, potem od taktu 4")
    rs.update(100.2, None, [100.2])        # uderzenie w czasie odliczania – nie liczy się
    strum_bars(3, 6)
    rs.update(rs.song_t0 + 6 * rs.bar_s + 1, True)
    s = rs.stats()
    check(rs.state == "done" and [list(b.slots) for b in rs.bars[:3]] == kept
          and s["ok"] == s["strums"], f"po wznowieniu dograne do końca: {s['ok']}/{s['strums']}")
    print("WYNIK:", "wszystko OK" if fails == 0 else f"{fails} błędów")
    return fails


if __name__ == "__main__":
    raise SystemExit(run())
