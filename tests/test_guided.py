"""Test trybu „Krok po kroku" (Piosenki): program czeka na każde uderzenie i pilnuje akordu.
Syntetyczna gitara + prawdziwa analiza dźwięku, sztuczny zegar.

Uruchom:  uv run python tests/test_guided.py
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
from gitara.songs import SONGS_BY_ID, SongSession  # noqa: E402


def play(song_id, n_steps=4, gap=0.6, wrong_first=None, skip_last=False):
    """Gracz uderza wolno (co gap s) cały wzór bicia na każdym akordzie.
    wrong_first: najpierw raz uderza ten (zły) akord na kroku 1, potem poprawia."""
    song = SONGS_BY_ID[song_id]
    s = SongSession(song, song.steps()[:n_steps])
    rng = np.random.default_rng(3)
    notes, t = [], 0.8
    for k, (_, ch) in enumerate(s.steps):
        if wrong_first and k == 1:
            notes += G.strum_notes(CHORDS_BY_NAME[wrong_first], t, "D", rng=rng)
            t += 1.6
        for j, slot in enumerate(s.strokes):
            if skip_last and k == len(s.steps) - 1 and j == len(s.strokes) - 1:
                continue
            notes += G.strum_notes(CHORDS_BY_NAME[ch], t, s.pattern[slot], rng=rng)
            t += gap
        t += 0.8
    y = G.render(notes, t + 1.0) * 0.25
    y = y + np.random.default_rng(4).normal(0, 2e-4, y.size).astype(np.float32)
    cfg = AudioConfig()
    an, st = AudioAnalyzer(cfg), AudioState(ready=True)
    sr, win, hop = G.SR, int(cfg.window_s * G.SR), int(cfg.hop_s * G.SR)
    s.start(1000.0)
    seen, events = 0.0, []
    for end in range(win, y.size, hop):
        CLOCK[0] = 1000.0 + end / sr
        st = an.analyze(y[end - win:end], sr, st, new_samples=hop, end_time=CLOCK[0])
        st.ready = True
        on = []
        if st.onset_at > seen:
            on, seen = [st.onset_at], st.onset_at
        cur = s.current
        heard = is_hit(CHORDS_BY_NAME[cur[1]], st) if cur else None
        ev = s.update(CLOCK[0], heard, on)
        if ev:
            events.append(ev)
    return s, events


def run() -> int:
    fails = 0

    def check(ok, msg):
        nonlocal fails
        fails += not ok
        print(f"  {'OK ' if ok else 'ZLE'} {msg}")

    s, ev = play("nie-ma-fal")
    check(s.state == "done" and s.strokes_done == s.total_strokes and s.retries == 0,
          f"wolne, dobre granie: {s.strokes_done}/{s.total_strokes} uderzeń, poprawki "
          f"{s.retries}, stan {s.state}")
    s, ev = play("nie-ma-fal", wrong_first="D")
    check(s.state == "done" and s.retries >= 1 and "wrong" in ev,
          f"zły akord na 2. kroku → prośba o poprawkę, potem dalej: poprawki {s.retries}, "
          f"stan {s.state}")
    s, ev = play("nie-ma-fal", skip_last=True)
    check(s.state == "playing" and s.index == len(s.steps) - 1,
          f"bez ostatniego uderzenia piosenka czeka: akord {s.index + 1}/{len(s.steps)}, "
          f"uderzenie {s.stroke + 1}/{len(s.strokes)}")
    s, ev = play("perfect", n_steps=3)
    check(s.state == "done", f"6/8 (Perfect): {s.strokes_done}/{s.total_strokes}")
    print("WYNIK:", "wszystko OK" if fails == 0 else f"{fails} błędów")
    return fails


if __name__ == "__main__":
    raise SystemExit(run())
