"""Teoria muzyki: nazwy dźwięków, szablony akordów i rozpoznawanie akordu z chromagramu.

Chromagram = 12 liczb mówiących, ile energii jest w każdej z 12 klas dźwięków
(C, C#, D … B), bez względu na oktawę. Akord to zestaw klas, np. C-dur = C, E, G.
Porównujemy zmierzony chromagram z szablonami i wybieramy najbardziej podobny.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

# Interwały (w półtonach od prymy) dla rodzajów akordów.
# "weight" lekko faworyzuje proste akordy – alikwoty pojedynczych strun
# potrafią „udawać" septymę, a początkujący i tak grają głównie dur/moll.
CHORD_QUALITIES = {
    "":   {"intervals": (0, 4, 7), "weight": 1.00, "name": "dur"},
    "m":  {"intervals": (0, 3, 7), "weight": 1.00, "name": "moll"},
    "7":  {"intervals": (0, 4, 7, 10), "weight": 0.96, "name": "septymowy"},
    "m7": {"intervals": (0, 3, 7, 10), "weight": 0.95, "name": "moll septymowy"},
    "maj7": {"intervals": (0, 4, 7, 11), "weight": 0.94, "name": "wielki septymowy"},
    # rzadsze akordy (chwyty średniozaawansowane i profesjonalne) – trochę niższa waga,
    # żeby zwykłe dur/moll z alikwotami nie „udawały" ich
    "sus2": {"intervals": (0, 2, 7), "weight": 0.93, "name": "z sekundą (sus2)"},
    "sus4": {"intervals": (0, 5, 7), "weight": 0.93, "name": "z kwartą (sus4)"},
    "add9": {"intervals": (0, 4, 7, 2), "weight": 0.92, "name": "z dodaną noną (add9)"},
    "6":  {"intervals": (0, 4, 7, 9), "weight": 0.92, "name": "sekstowy"},
    "m6": {"intervals": (0, 3, 7, 9), "weight": 0.91, "name": "moll sekstowy"},
    "7sus4": {"intervals": (0, 5, 7, 10), "weight": 0.91, "name": "septymowy z kwartą"},
    "9":  {"intervals": (0, 4, 7, 10, 2), "weight": 0.91, "name": "nonowy"},
    "dim": {"intervals": (0, 3, 6), "weight": 0.92, "name": "zmniejszony"},
    "m7b5": {"intervals": (0, 3, 6, 10), "weight": 0.91, "name": "półzmniejszony"},
    "dim7": {"intervals": (0, 3, 6, 9), "weight": 0.90, "name": "zmniejszony septymowy"},
    "aug": {"intervals": (0, 4, 8), "weight": 0.92, "name": "zwiększony"},
}

# Rodziny brzmień: akordy z tej samej rodziny i z tą samą prymą traktujemy jak „ten sam"
# przy szybkiej ocenie (np. C i C7 – alikwoty potrafią „dodać" septymę).
QUALITY_FAMILY = {"": "dur", "7": "dur", "maj7": "dur", "6": "dur", "9": "dur", "add9": "dur",
                  "m": "moll", "m7": "moll", "m6": "moll",
                  "sus2": "sus", "sus4": "sus", "7sus4": "sus",
                  "dim": "dim", "m7b5": "dim", "dim7": "dim", "aug": "aug"}

# Podstawowe chwyty z planu nauki (etap 3) – nazwy zgodne z szablonami.
BASIC_CHORDS = ["C", "G", "D", "Am", "Em", "E", "A", "F"]


def pl(name: str) -> str:
    """Polskie nazewnictwo do wyświetlania: B → H (np. "B3" → "H3", "Bm" → "Hm").
    Krzyżyki zostają (A# to polskie B, ale pokazujemy A#, żeby nie było pomyłek)."""
    if name.startswith("B") and not name.startswith("Bb"):
        return "H" + name[1:]
    return name


def midi_to_name(midi: int) -> str:
    return f"{NOTE_NAMES[midi % 12]}{midi // 12 - 1}"


def hz_to_midi(freq: float) -> float:
    return 69.0 + 12.0 * np.log2(freq / 440.0)


def hz_to_note(freq: float) -> tuple[str, float]:
    """Zwraca (nazwa nuty z oktawą, odchyłka w centach)."""
    m = hz_to_midi(freq)
    nearest = int(round(m))
    return midi_to_name(nearest), (m - nearest) * 100.0


@dataclass(frozen=True)
class ChordTemplate:
    name: str          # np. "Am"
    root: int          # 0 = C
    quality: str       # "", "m", "7", …
    vector: np.ndarray  # (12,) znormalizowany szablon
    weight: float


def _build_templates() -> list[ChordTemplate]:
    out = []
    for root in range(12):
        for q, spec in CHORD_QUALITIES.items():
            v = np.zeros(12, dtype=np.float32)
            for i, iv in enumerate(spec["intervals"]):
                # pryma najmocniejsza, kwinta i tercja trochę słabiej, septyma najsłabiej
                v[(root + iv) % 12] = (1.0, 0.8, 0.9, 0.6, 0.55)[i]
            v /= np.linalg.norm(v)
            out.append(ChordTemplate(NOTE_NAMES[root] + q, root, q, v, spec["weight"]))
    return out


TEMPLATES = _build_templates()
TEMPLATES_BY_NAME = {t.name: t for t in TEMPLATES}


@dataclass
class ChordMatch:
    name: str
    score: float  # 0..1, podobieństwo kosinusowe (po wadze)


def match_chord(chroma: np.ndarray, top_k: int = 3) -> list[ChordMatch]:
    """Porównuje chromagram (12,) z szablonami; zwraca top_k najlepszych dopasowań."""
    c = np.asarray(chroma, dtype=np.float32)
    n = np.linalg.norm(c)
    if n < 1e-9:
        return []
    c = c / n
    scores = [(float(np.dot(c, t.vector)) * t.weight, t.name) for t in TEMPLATES]
    scores.sort(reverse=True)
    return [ChordMatch(name, s) for s, name in scores[:top_k]]


def chord_notes(name: str) -> list[str]:
    t = TEMPLATES_BY_NAME[name]
    spec = CHORD_QUALITIES[t.quality]
    return [NOTE_NAMES[(t.root + iv) % 12] for iv in spec["intervals"]]
