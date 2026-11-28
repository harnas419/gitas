"""Test bazy chwytów (poziomy, palce, barré) i rozróżniania chwytów na syntetycznej gitarze.

Uruchom:  uv run python tests/test_chords_db.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from test_audio_synth import strum  # noqa: E402
from test_feedback_synth import analyze  # noqa: E402

from gitara.chords_db import CHORDS, LEVELS  # noqa: E402
from gitara.feedback import LENIENT_QUALITIES, evaluate, is_hit  # noqa: E402
from gitara.theory import TEMPLATES_BY_NAME  # noqa: E402


def finger_problems(c) -> list[str]:
    bad, pos = [], {}
    for i, (f, g) in enumerate(zip(c.frets, c.fingers)):
        if (f not in (None, 0)) != (g > 0):
            bad.append(f"struna {i}: próg {f}, palec {g}")
        if g:
            pos.setdefault(g, set()).add(f)
    for g, fs in pos.items():
        if len(fs) > 1:
            bad.append(f"palec {g} na progach {sorted(fs)}")
    if c.barre:
        fr, a, b = c.barre
        if any(c.frets[i] is None or c.frets[i] < fr for i in range(a, b + 1)):
            bad.append("barré nad niegraną / niższą struną")
        if pos.get(1) != {fr}:
            bad.append("barré nie palcem 1")
    low = {g: min(fs) for g, fs in pos.items()}
    for a in low:
        for b in low:
            if a < b and low[a] > low[b]:
                bad.append(f"palec {a} wyżej niż palec {b}")
    return bad


def run() -> int:
    fails = 0

    def check(ok, msg):
        nonlocal fails
        fails += not ok
        print(f"  {'OK ' if ok else 'ZLE'} {msg}")

    counts = [sum(1 for c in CHORDS if c.level == lv) for lv in range(len(LEVELS))]
    check(len(CHORDS) >= 70 and min(counts) >= 20, f"chwyty na poziomach {counts}")
    check([c.level for c in CHORDS] == sorted(c.level for c in CHORDS),
          "lista ułożona poziomami (podstawowe → profesjonalne)")
    check(len({c.name for c in CHORDS}) == len(CHORDS), "nazwy bez powtórzeń")
    probs = {c.name: p for c in CHORDS if (p := finger_problems(c))}
    check(not probs, f"palce i barré: {probs or 'poprawne'}")

    print("Każdy chwyt zagrany poprawnie (dwa różne uderzenia) → zaliczony:")
    states = {}
    miss = []
    for i, c in enumerate(CHORDS):
        states[c.name] = [analyze(strum(list(c.frets), seed=s)) for s in (i, 300 + i)]
        for st in states[c.name]:
            if evaluate(c, st, True).state != "good" or not is_hit(c, st):
                miss.append(c.name)
    check(not miss, f"niezaliczone: {miss or 'brak'}")

    print("Nowe chwyty (sus, maj7, 6, dim…) nie zaliczają się innym akordem:")
    false = []
    for t in CHORDS:
        if TEMPLATES_BY_NAME[t.template].quality in LENIENT_QUALITIES:
            continue
        for p in CHORDS:
            pp, tp = p.pitch_classes(), t.pitch_classes()
            if pp == tp or tp < pp:          # te same dźwięki albo zagrany bogatszy akord
                continue
            if any(evaluate(t, st, True).state == "good" or is_hit(t, st) for st in states[p.name]):
                false.append(f"{t.name}←{p.name}")
    check(len(false) <= 2, f"fałszywe zaliczenia: {false or 'brak'}")
    print("WYNIK:", "wszystko OK" if fails == 0 else f"{fails} błędów")
    return fails


if __name__ == "__main__":
    raise SystemExit(run())
