"""Test „jedno uderzenie = jedna ocena" i rozpoznawania akordu A (sztuczny zegar, bez mikrofonu).

Uruchom:  uv run python tests/test_strum_judge.py
"""

import time

import numpy as np

CLOCK = [1000.0]
time.monotonic = lambda: CLOCK[0]          # analiza i ocena liczą czas z tego zegara

from gitara import guitar_synth as G  # noqa: E402
from gitara.audio import AudioAnalyzer, AudioState  # noqa: E402
from gitara.chords_db import CHORDS_BY_NAME  # noqa: E402
from gitara.config import AudioConfig  # noqa: E402
from gitara.feedback import StrumJudge, evaluate  # noqa: E402


def timeline(target, strums=(), singles=(), total=5.0, vels=None):
    rng = np.random.default_rng(3)
    notes = []
    for t, ch, d in strums:
        notes += G.strum_notes(CHORDS_BY_NAME[ch], t, d, rng=rng)
    for n in notes:
        n.vel *= (vels or {}).get(n.string, 1.0)
    notes += [G.Note(t, s, m, 1.0, 0.45) for t, s, m in singles]
    y = G.render(notes, total) * 0.25
    y = y + np.random.default_rng(4).normal(0, 2e-4, y.size).astype(np.float32)
    cfg = AudioConfig()
    an, st, judge = AudioAnalyzer(cfg), AudioState(ready=True), StrumJudge()
    sr, win, hop = G.SR, int(cfg.window_s * G.SR), int(cfg.hop_s * G.SR)
    shape = CHORDS_BY_NAME[target]
    raw, out = "", ""
    for end in range(win, y.size, hop):
        CLOCK[0] = 1000.0 + end / sr
        st = an.analyze(y[end - win:end], sr, st, new_samples=hop)
        st.ready = True
        fresh = st.active or CLOCK[0] - st.last_sound_at < 1.5
        raw += evaluate(shape, st, fresh).state[0]
        out += judge.update(shape, st, fresh, CLOCK[0]).state[0]
    return raw, out


def run() -> int:
    fails = 0

    def check(ok, msg):
        nonlocal fails
        fails += not ok
        print(f"  {'OK ' if ok else 'ZLE'} {msg}")

    # akord A z mocną struną A i cichymi pozostałymi – to akord, nie „pojedyncza struna A2"
    for bal in (1.0, 0.4, 0.25):
        raw, out = timeline("A", [(0.7, "A", "D")], vels={2: bal, 3: bal, 4: bal, 5: bal})
        check("s" not in raw and "g" in out, f"A (pozostałe struny ×{bal}) bez „pojedynczego”: {out}")
    # wybrzmiewanie nie psuje dobrej oceny; nowe uderzenie innego akordu – tak
    raw, out = timeline("A", [(0.7, "A", "D"), (4.0, "D", "D")], total=7.0)
    mid, end = out[10:45], out[-20:]
    check(set(mid) == {"g"} and set(end) == {"w"}, f"A potem D: {out}")
    # bicie D D U U… na jednym chwycie: po pierwszym uderzeniu stale „dobrze”
    raw, out = timeline("A", [(0.7 + i * 0.5, "A", d) for i, d in enumerate("DDUUDUDDUUDU")],
                        total=8.0)
    check(set(out[8:]) == {"g"}, f"bicie na A: {out}")
    # pojedyncza struna to nadal pojedyncza struna
    raw, out = timeline("A", singles=[(0.7, 1, 45)], total=4.0)
    check(out.endswith("s" * 20), f"sama struna A: {out}")
    print("WYNIK:", "wszystko OK" if fails == 0 else f"{fails} błędów")
    return fails


if __name__ == "__main__":
    raise SystemExit(run())
