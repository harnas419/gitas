"""Test oceny chwytów i stroika na syntetycznej gitarze (bez mikrofonu).

Uruchom:  uv run python tests/test_feedback_synth.py
"""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from test_audio_synth import SR, pluck, strum  # noqa: E402

from gitara.audio import AudioAnalyzer, AudioState  # noqa: E402
from gitara.chords_db import CHORDS, CHORDS_BY_NAME  # noqa: E402
from gitara.config import AudioConfig  # noqa: E402
from gitara.feedback import evaluate  # noqa: E402
from gitara.tuner import read  # noqa: E402

CFG = AudioConfig()
WIN = int(CFG.window_s * SR)


def analyze(y):
    an = AudioAnalyzer(CFG)
    st = AudioState(ready=True)
    for start in (0.05, 0.11, 0.17):
        s = int(start * SR)
        st = an.analyze(y[s:s + WIN], SR, st)
    st.ready = True
    return st


def run() -> int:
    fails = 0

    def check(ok, msg):
        nonlocal fails
        fails += not ok
        print(f"  {'OK ' if ok else 'ZLE'} {msg}")

    print("Każdy chwyt zagrany poprawnie → 'good':")
    for i, shape in enumerate(CHORDS):
        fb = evaluate(shape, analyze(strum(list(shape.frets), seed=i)), fresh=True)
        check(fb.state == "good", f"{shape.name:10s} -> {fb.state:6s} {fb.score:.2f} słyszę {fb.heard}")

    print("Am ze stłumionymi strunami dającymi E (4 i 1):")
    am = CHORDS_BY_NAME["Am"]
    frets = list(am.frets)
    frets[2] = None   # struna D (E3)
    frets[5] = None   # struna e (E4)
    fb = evaluate(am, analyze(strum(frets, seed=50)), fresh=True)
    check(fb.state != "good" and 4 in fb.missing, f"{fb.state}: {fb.title} | {fb.hints}")

    print("Gram G, a wybrany jest C:")
    fb = evaluate(CHORDS_BY_NAME["C"], analyze(strum(list(CHORDS_BY_NAME["G"].frets), seed=7)), True)
    check(fb.state == "wrong", f"{fb.state}: {fb.title}")

    print("Akordy nigdy nie włączają stroika (różne momenty wybrzmiewania):")
    false_hits = []
    for i, shape in enumerate(CHORDS):
        y = strum(list(shape.frets), dur=2.0, seed=100 + i)
        an, st = AudioAnalyzer(CFG), AudioState(ready=True)
        for start in np.arange(0.05, 1.3, 0.06):
            s0 = int(start * SR)
            st = an.analyze(y[s0:s0 + WIN], SR, st)
            if st.tuner_freq is not None:
                false_hits.append(f"{shape.name}@{start:.2f}s")
    check(not false_hits, f"fałszywe odczyty stroika: {false_hits or 'brak'}")

    print("Stroik (czysta matematyka):")
    for midi, detune, exp_str, exp_status in [(45, +20, 1, "high"), (40, -30, 0, "low"),
                                              (59, +2, 4, "ok"), (64, -8, 5, "low")]:
        f = 440 * 2 ** ((midi - 69 + detune / 100) / 12)
        r = read(f)
        check(r.string_idx == exp_str and r.status == exp_status and abs(r.cents - detune) < 0.5,
              f"{f:7.2f} Hz -> {r.string_label} {r.cents:+.1f} ct {r.status}: {r.advice}")

    print("Stroik z dźwięku (YIN na syntetycznej strunie):")
    for midi, detune in [(40, -25), (45, +20), (50, 0), (55, +10), (59, -12), (64, +6)]:
        rng = np.random.default_rng(midi)
        y = (0.1 * pluck(midi + detune / 100, 1.2, rng)).astype(np.float32)
        st = analyze(y)
        if st.tuner_freq is None:
            check(False, f"MIDI {midi}: brak odczytu")
            continue
        r = read(st.tuner_freq)
        # dokładność stroika: ±1 ct (syntetyczna struna ma lekką nieharmoniczność)
        check(r.string_idx == OPEN_IDX[midi] and abs(r.cents - detune) < 1.0,
              f"{r.string_label:15s} oczekiwane {detune:+d} ct, odczyt {r.cents:+.1f} ct")

    print("WYNIK:", "wszystko OK" if fails == 0 else f"{fails} błędów")
    return 1 if fails else 0


OPEN_IDX = {40: 0, 45: 1, 50: 2, 55: 3, 59: 4, 64: 5}

if __name__ == "__main__":
    sys.exit(run())
