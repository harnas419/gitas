"""Syntezator gitary (lokalnie, bez nagrań): algorytm Karplusa-Stronga.

Struna = krótka linia opóźniająca pobudzona szumem; każdy obieg lekko wygładza i wycisza
sygnał – tak jak drgająca struna traci wysokie tony. Daje to zaskakująco naturalne
„szarpnięcie". Pętla jest kompilowana przez numba, więc całe piosenki liczą się w ułamku
sekundy.

Uderzenie w dół = struny od grubej do cienkiej (z odstępem kilkunastu ms),
w górę = kilka cienkich strun od cienkiej do grubej, ciszej i jaśniej.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numba import njit

from .chords_db import OPEN_STRINGS, ChordShape

SR = 44100


@njit(cache=True)
def _pluck(f0: float, sr: int, n: int, t60: float, bright: float, seed: int) -> np.ndarray:
    np.random.seed(seed)
    D = sr / f0 - 0.5                       # pętla uśredniająca dodaje pół próbki opóźnienia
    L = int(D) + 2
    exc = np.random.uniform(-1.0, 1.0, L)
    prev = 0.0
    for i in range(L):                      # filtr dolnoprzepustowy pobudzenia = barwa
        prev = bright * exc[i] + (1.0 - bright) * prev
        exc[i] = prev
    exc -= exc.mean()
    g = 10.0 ** (-3.0 / (t60 * f0))         # wygaszanie na jeden obieg (T60 w sekundach)
    out = np.zeros(n)
    for i in range(n):
        v = exc[i] if i < L else 0.0
        p = i - D
        if p >= 1.0:
            k = int(p)
            fr = p - k
            a1 = out[k] + fr * (out[k + 1] - out[k])
            a0 = out[k - 1] + fr * (out[k] - out[k - 1])
            v += g * 0.5 * (a1 + a0)
        out[i] = v
    return out


def midi_hz(m: float) -> float:
    return 440.0 * 2 ** ((m - 69) / 12)


@dataclass
class Note:
    t: float          # start [s]
    string: int       # 0 = gruba E … 5 = cienka e
    midi: int
    vel: float
    bright: float


def strum_notes(shape: ChordShape, t: float, direction: str = "D", vel: float = 1.0,
                spread: float = 0.012, rng: np.random.Generator | None = None) -> list[Note]:
    played = [(i, OPEN_STRINGS[i] + f) for i, f in enumerate(shape.frets) if f is not None]
    if direction == "U":
        played = played[::-1][:4]           # w górę: zwykle tylko cienkie struny
        vel *= 0.6
    out = []
    for k, (i, m) in enumerate(played):
        jitter = rng.normal(0, 0.002) if rng is not None else 0.0
        out.append(Note(t + k * spread + jitter, i, m, vel * (0.85 if direction == "U" else 1.0),
                        0.6 if direction == "U" else 0.42))
    return out


def render(notes: list[Note], total_s: float, sr: int = SR) -> np.ndarray:
    """Składa nuty w jeden sygnał. Ponowne uderzenie struny ucisza poprzednie drganie."""
    n_total = int(total_s * sr)
    out = np.zeros(n_total + sr, np.float64)
    by_string: dict[int, list[Note]] = {}
    for nt in notes:
        by_string.setdefault(nt.string, []).append(nt)
    seed = 1
    for s, lst in by_string.items():
        lst.sort(key=lambda x: x.t)
        for j, nt in enumerate(lst):
            end = lst[j + 1].t if j + 1 < len(lst) else total_s
            dur = min(max(0.05, end - nt.t) + 0.03, 5.0)
            n = int(dur * sr)
            t60 = 4.5 - 0.45 * s                     # grube struny brzmią dłużej
            y = _pluck(midi_hz(nt.midi), sr, n, t60, nt.bright, seed) * nt.vel
            seed += 1
            fade = min(n, int(0.03 * sr))
            y[-fade:] *= np.linspace(1, 0, fade)     # łagodne ucięcie przy ponownym uderzeniu
            a = int(nt.t * sr)
            b = min(len(out), a + n)
            out[a:b] += y[:b - a]
    out = out[:n_total]
    # lekka „pudłowa" barwa: łagodny filtr dolnoprzepustowy + miękkie ograniczenie głośności
    sm = np.convolve(out, np.array([0.25, 0.5, 0.25]), mode="same")
    peak = np.max(np.abs(sm)) + 1e-9
    return (np.tanh(1.6 * sm / peak) * 0.8).astype(np.float32)


# ------------------------------------------------------------------ gotowe podglądy
def chord_preview(shape: ChordShape) -> tuple[np.ndarray, list[tuple[float, int]]]:
    """Uderzenie – struna po strunie – uderzenie. Zwraca (dźwięk, [(czas, struna)] arpeggio)."""
    rng = np.random.default_rng(0)
    notes = strum_notes(shape, 0.05, "D", rng=rng)
    t = 1.5
    arp: list[tuple[float, int]] = []
    for i, f in enumerate(shape.frets):
        if f is None:
            continue
        notes.append(Note(t, i, OPEN_STRINGS[i] + f, 0.9, 0.45))
        arp.append((t, i))
        t += 0.32
    t += 0.25
    notes += strum_notes(shape, t, "D", rng=rng)
    total = t + 2.2
    return render(notes, total), arp


def song_preview(song, chords: list[str] | None = None) -> tuple[np.ndarray, list[str], float]:
    """Podgląd piosenki z jej biciem i w jej tempie: domyślnie akordy pierwszej części,
    albo podane akordy (np. takt po takcie z tekstu piosenki).
    Zwraca (dźwięk, akordy po kolei – jeden na takt, czas startu pierwszego taktu)."""
    from .chords_db import CHORDS_BY_NAME

    rng = np.random.default_rng(1)
    st = song.strum
    chords = list(chords) if chords else song.preview_steps()
    t0 = 0.15
    notes: list[Note] = []
    for b, name in enumerate(chords):
        shape = CHORDS_BY_NAME.get(name)
        if shape is None:                 # chwyt spoza aplikacji – ten takt bez dźwięku
            continue
        for k, c in enumerate(st.pattern):
            if c == "-":
                continue
            t = t0 + b * st.bar_s + k * st.slot_s + rng.normal(0, 0.004)
            accent = 1.0 if k == 0 else 0.85
            notes += strum_notes(shape, t, c, vel=accent, spread=0.010, rng=rng)
    # na koniec pierwszy akord jeszcze raz, żeby wybrzmiało
    end = t0 + len(chords) * st.bar_s
    last = next((c for c in chords if c in CHORDS_BY_NAME), None)
    if last is not None:
        notes += strum_notes(CHORDS_BY_NAME[last], end, "D", rng=rng)
    return render(notes, end + 2.5), chords, t0
