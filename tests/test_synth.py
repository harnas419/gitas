"""Test syntezatora: czy podglądy brzmią jak właściwe akordy i czy struny są nastrojone.

Uruchom:  uv run python tests/test_synth.py
"""

import sys

import numpy as np

from gitara.audio import AudioAnalyzer, AudioState
from gitara.chords_db import CHORDS, OPEN_STRINGS
from gitara.config import AudioConfig
from gitara.feedback import evaluate, is_hit
from gitara.guitar_synth import SR, Note, chord_preview, render, song_preview
from gitara.songs import SONGS
from gitara.tuner import read

fails = 0


def check(ok, msg):
    global fails
    fails += not ok
    print(f"  {'OK ' if ok else 'ZLE'} {msg}")


def analyze_at(y, t, cfg, an=None, st=None):
    win = int(cfg.window_s * SR)
    an = an or AudioAnalyzer(cfg)
    st = st or AudioState(ready=True)
    for dt in (0.0, 0.06):
        s0 = int((t + dt) * SR)
        st = an.analyze(y[s0:s0 + win], SR, st)
    st.ready = True
    return st


cfg = AudioConfig()
print("Podgląd każdego chwytu brzmi jak ten chwyt (pierwsze uderzenie):")
# Ocena bierze najlepszą chwilę uderzenia (jak w aplikacji). Klasyczne akordy (dur, moll,
# 7, m7) muszą przejść zawsze; przy bogatszych (sus, 6, dim…) syntezator czasem gra jeden
# dźwięk za cicho – dopuszczamy kilka wyjątków i wypisujemy je.
from gitara.feedback import LENIENT_QUALITIES  # noqa: E402
from gitara.theory import TEMPLATES_BY_NAME  # noqa: E402
bad, rich_bad = [], []
for shape in CHORDS:
    y, _ = chord_preview(shape)
    sts = [analyze_at(y, t, cfg) for t in (0.1, 0.25, 0.4)]
    good = any(evaluate(shape, st, True).state == "good" for st in sts)
    hit = any(is_hit(shape, st) for st in sts)
    if not (good and hit):
        rich = TEMPLATES_BY_NAME[shape.template].quality not in LENIENT_QUALITIES
        (rich_bad if rich else bad).append(shape.name)
check(not bad, f"klasyczne akordy: błędy {bad or 'brak'}")
check(len(rich_bad) <= 4, f"bogatsze akordy: niezaliczone {len(rich_bad)}/{len(CHORDS)} "
      f"{rich_bad or ''}")

print("Pojedyncze struny z syntezatora – stroik:")
devs = []
for i, m in enumerate(OPEN_STRINGS):
    y = render([Note(0.05, i, m, 1.0, 0.55)], 2.0)
    st = analyze_at(y, 0.4, cfg)
    if st.tuner_freq is None:
        devs.append(None)
        continue
    devs.append(round(read(st.tuner_freq).cents, 1))
check(all(d is not None and abs(d) < 3 for d in devs), f"odchyłki strun E A D G H e: {devs} ct")

print("Podgląd piosenek: każdy takt brzmi jak swój akord:")
from gitara.chords_db import CHORDS_BY_NAME  # noqa: E402
bad = []
for song in SONGS:
    y, chords, t0 = song_preview(song)
    bar = song.strum.bar_s
    for b, name in enumerate(chords):
        an, st = AudioAnalyzer(cfg), AudioState(ready=True)
        st = analyze_at(y, t0 + b * bar + bar * 0.3, cfg, an, st)
        if not is_hit(CHORDS_BY_NAME[name], st):
            bad.append(f"{song.id}#{b}:{name}")
n_bars = sum(len(song_preview(s)[1]) for s in SONGS)
# 1% zapasu: pojedyncze akordy przejściowe (np. A7 tuż po A w „Mizernej") w syntezatorze
# bywają na granicy z innym akordem – na prawdziwej gitarze sprawdza to test_feedback_synth
check(len(bad) <= max(1, n_bars // 100), f"błędy: {bad or 'brak'} (na {n_bars} taktów)")

print("WYNIK:", "wszystko OK" if fails == 0 else f"{fails} błędów")
sys.exit(1 if fails else 0)
