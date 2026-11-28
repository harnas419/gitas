"""Test „Rozpoznaj automatycznie" (Chwyty): kolejne chwyty z syntetycznej gitary, sztuczny zegar.

Uruchom:  uv run python tests/test_auto_chord.py
"""

import time

import numpy as np

CLOCK = [1000.0]
time.monotonic = lambda: CLOCK[0]

from gitara import guitar_synth as G  # noqa: E402
from gitara.audio import AudioAnalyzer, AudioState  # noqa: E402
from gitara.chords_db import CHORDS_BY_NAME  # noqa: E402
from gitara.config import AudioConfig  # noqa: E402
from gitara.feedback import AutoChord  # noqa: E402

SEQ = ["C", "G", "Am", "Em", "D", "E", "A", "Dm", "F (łatwy)", "G7", "E7", "A7", "D7", "C7"]


def timeline(seq, gap=2.5, singles=()):
    rng = np.random.default_rng(7)
    notes = []
    for k, ch in enumerate(seq):
        notes += G.strum_notes(CHORDS_BY_NAME[ch], 0.5 + k * gap, "D", rng=rng)
    notes += [G.Note(t, s, m, 1.0, 0.45) for t, s, m in singles]
    total = 0.5 + len(seq) * gap + 1.0 if seq else 5.0
    y = G.render(notes, total) * 0.25
    y = y + np.random.default_rng(4).normal(0, 2e-4, y.size).astype(np.float32)
    cfg = AudioConfig()
    an, st, auto = AudioAnalyzer(cfg), AudioState(ready=True), AutoChord()
    sr, win, hop = G.SR, int(cfg.window_s * G.SR), int(cfg.hop_s * G.SR)
    shown = []                       # (czas, chwyt) przy każdej zmianie
    for end in range(win, y.size, hop):
        CLOCK[0] = 1000.0 + end / sr
        st = an.analyze(y[end - win:end], sr, st, new_samples=hop, end_time=CLOCK[0])
        if auto.update(st, CLOCK[0]):
            shown.append((round(end / sr, 2), auto.current))
    return shown


def run() -> int:
    fails = 0

    def check(ok, msg):
        nonlocal fails
        fails += not ok
        print(f"  {'OK ' if ok else 'ZLE'} {msg}")

    shown = timeline(SEQ)
    names = [n for _, n in shown]
    hit = sum(1 for k, ch in enumerate(SEQ) if any(
        n == ch and 0.5 + k * 2.5 <= t < 0.5 + (k + 1) * 2.5 for t, n in shown))
    check(hit >= len(SEQ) - 2, f"rozpoznane po kolei: {hit}/{len(SEQ)} → {names}")
    check(len(shown) <= len(SEQ) + 1, f"bez przeskakiwania podczas wybrzmiewania ({len(shown)} zmian)")
    if shown:
        lag = [t - (0.5 + k * 2.5) for t, n in shown for k, ch in enumerate(SEQ)
               if n == ch and 0.5 + k * 2.5 <= t < 0.5 + (k + 1) * 2.5]
        check(max(lag) < 1.2, f"reakcja po uderzeniu: najwolniej {max(lag):.2f} s")
    for s, m, name in ((1, 45, "A"), (0, 40, "E"), (2, 50, "D"), (4, 59, "H"), (3, 55, "G")):
        shown = timeline([], singles=[(1.0, s, m)])
        check(not shown, f"sama struna {name} niczego nie przełącza: {shown}")
    print("WYNIK:", "wszystko OK" if fails == 0 else f"{fails} błędów")
    return fails


if __name__ == "__main__":
    raise SystemExit(run())
