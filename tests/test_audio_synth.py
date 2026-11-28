"""Test analizy dźwięku na syntetycznych akordach gitarowych (bez mikrofonu).

Uruchom:  uv run python tests/test_audio_synth.py
"""

import sys
import time
import zlib

import numpy as np

from gitara.audio import AudioAnalyzer, AudioState
from gitara.config import AudioConfig

SR = 44100
OPEN_STRINGS = [40, 45, 50, 55, 59, 64]  # E2 A2 D3 G3 B3 E4 (MIDI)

# Chwyty: progi od najgrubszej struny (E) do najcieńszej, None = struna nie grana
VOICINGS = {
    "C": [None, 3, 2, 0, 1, 0],
    "G": [3, 2, 0, 0, 0, 3],
    "D": [None, None, 0, 2, 3, 2],
    "Am": [None, 0, 2, 2, 1, 0],
    "Em": [0, 2, 2, 0, 0, 0],
    "E": [0, 2, 2, 1, 0, 0],
    "A": [None, 0, 2, 2, 2, 0],
    "F": [1, 3, 3, 2, 1, 1],
}


def pluck(midi: int, dur: float, rng: np.random.Generator) -> np.ndarray:
    f0 = 440.0 * 2 ** ((midi - 69) / 12)
    t = np.arange(int(dur * SR)) / SR
    y = np.zeros_like(t)
    for n in range(1, 12):
        fn = n * f0 * np.sqrt(1 + 0.0001 * n * n)   # lekka nieharmoniczność struny
        if fn > SR / 2:
            break
        amp = (1.0 / n ** 1.1) * rng.uniform(0.6, 1.0)
        decay = 1.2 + 0.6 * n
        y += amp * np.exp(-decay * t) * np.sin(2 * np.pi * fn * t + rng.uniform(0, 6.28))
    return y


def strum(frets, dur=1.2, seed=0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    out = np.zeros(int(dur * SR))
    for i, fr in enumerate(frets):
        if fr is None:
            continue
        s = pluck(OPEN_STRINGS[i] + fr, dur, rng)
        off = int(i * 0.012 * SR)  # uderzenie w dół, 12 ms między strunami
        out[off:] += s[: len(out) - off]
    out += rng.normal(0, 0.003, len(out))         # szum tła
    return (0.15 * out / np.abs(out).max()).astype(np.float32)


def run() -> int:
    cfg = AudioConfig()
    win = int(cfg.window_s * SR)
    fails = 0
    times = []
    print("Akordy:")
    for name, frets in VOICINGS.items():
        y = strum(frets, seed=zlib.crc32(name.encode()) % 1000)   # stałe dane w każdym uruchomieniu
        an = AudioAnalyzer(cfg)
        st = AudioState()
        # dwie kolejne analizy (stabilizacja wyniku wymaga 2 zgodnych)
        for start in (0.05, 0.15):
            s = int(start * SR)
            t0 = time.perf_counter()
            st = an.analyze(y[s:s + win], SR, st)
            times.append((time.perf_counter() - t0) * 1000)
        cands = ", ".join(f"{c.name} {c.score:.2f}" for c in st.candidates)
        ok = st.chord == name
        fails += not ok
        print(f"  {'OK ' if ok else 'ZLE'} {name:3s} -> {st.chord!s:5s} [{cands}]")

    print("Pojedyncze nuty:")
    for midi, expect in [(45, "A2"), (40, "E2"), (55, "G3"), (64, "E4")]:
        rng = np.random.default_rng(1)
        y = (0.1 * pluck(midi, 1.0, rng)).astype(np.float32)
        an = AudioAnalyzer(cfg)
        st = an.analyze(y[int(0.05 * SR):int(0.05 * SR) + win], SR, AudioState())
        ok = st.note == expect and st.chord is None
        fails += not ok
        print(f"  {'OK ' if ok else 'ZLE'} {expect} -> {st.note} ({st.note_freq or 0:.1f} Hz, "
              f"{st.note_cents:+.0f} ct), akord: {st.chord}")

    print("Cisza:")
    an = AudioAnalyzer(cfg)
    st = an.analyze(np.random.default_rng(2).normal(0, 1e-4, win).astype(np.float32), SR, AudioState())
    ok = not st.active
    fails += not ok
    print(f"  {'OK ' if ok else 'ZLE'} aktywny={st.active} poziom={st.level_db:.0f} dB")

    print("Głośny szum (nie może dać akordu):")
    an = AudioAnalyzer(cfg)
    noise = np.random.default_rng(3).normal(0, 0.05, win).astype(np.float32)
    st = an.analyze(noise, SR, AudioState())
    st = an.analyze(noise, SR, st)
    ok = st.active and st.chord is None
    fails += not ok
    print(f"  {'OK ' if ok else 'ZLE'} aktywny={st.active} akord={st.chord}")

    print(f"Czas analizy: mediana {np.median(times[2:]):.1f} ms, max {np.max(times[2:]):.1f} ms "
          f"(pierwsza {times[0]:.0f} ms – kompilacja)")
    print("WYNIK:", "wszystko OK" if fails == 0 else f"{fails} błędów")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(run())
