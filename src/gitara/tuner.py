"""Stroik: z wysokości dźwięku (Hz) wylicza najbliższą strunę i odchyłkę w centach.

100 centów = 1 półton. ±5 ct ucho praktycznie nie odróżnia – uznajemy za nastrojone.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

import numpy as np

from .chords_db import OPEN_STRINGS, STRING_LABELS, string_number
from .theory import hz_to_note, pl

A4 = 440.0
IN_TUNE_CENTS = 5.0
CLOSE_CENTS = 15.0


def midi_to_hz(m: float) -> float:
    return A4 * 2 ** ((m - 69) / 12)


STRING_FREQS = [midi_to_hz(m) for m in OPEN_STRINGS]   # E2 A2 D3 G3 H3 E4


@dataclass
class TunerReading:
    freq: float
    note: str              # najbliższa nuta chromatyczna, np. "A2"
    string_idx: int | None  # najbliższa struna (None, gdy dźwięk daleko od pustych strun)
    cents: float           # odchyłka od tej struny (albo od najbliższej nuty, gdy string_idx=None)
    status: str            # "ok", "low", "high"

    @property
    def advice(self) -> str:
        if self.status == "ok":
            return "Nastrojona!"
        if self.status == "low":
            return "Za nisko → napnij strunę (dokręć klucz)"
        return "Za wysoko → poluzuj strunę"

    @property
    def string_label(self) -> str:
        if self.string_idx is None:
            return ""
        return f"struna {string_number(self.string_idx)} ({STRING_LABELS[self.string_idx]})"


def read(freq: float) -> TunerReading:
    cents_to = [1200 * np.log2(freq / f) for f in STRING_FREQS]
    idx = int(np.argmin(np.abs(cents_to)))
    note, note_cents = hz_to_note(freq)
    if abs(cents_to[idx]) <= 350:          # do ~3,5 półtonu od struny – stroimy tę strunę
        cents = float(cents_to[idx])
        string_idx: int | None = idx
    else:
        cents, string_idx = float(note_cents), None
    if abs(cents) <= IN_TUNE_CENTS:
        status = "ok"
    else:
        status = "low" if cents < 0 else "high"
    return TunerReading(freq, pl(note), string_idx, cents, status)


class Tuner:
    """Wygładza odczyty (wskazówka nie skacze) i pamięta, które struny już nastrojono."""

    def __init__(self):
        self.reading: TunerReading | None = None
        self.smooth_cents = 0.0
        self.updated_at = 0.0
        self.tuned: set[int] = set()
        self._ok_since: float | None = None

    def update(self, freq: float | None) -> None:
        now = time.monotonic()
        if freq is None:
            self._ok_since = None
            return
        r = read(freq)
        same = (self.reading is not None and r.string_idx == self.reading.string_idx
                and r.note == self.reading.note and now - self.updated_at < 0.5)
        self.smooth_cents = 0.6 * self.smooth_cents + 0.4 * r.cents if same else r.cents
        r.cents = self.smooth_cents
        r.status = "ok" if abs(r.cents) <= IN_TUNE_CENTS else ("low" if r.cents < 0 else "high")
        self.reading = r
        self.updated_at = now
        # struna „zaliczona", gdy trzyma strój przez 0,6 s
        if r.status == "ok" and r.string_idx is not None:
            if self._ok_since is None:
                self._ok_since = now
            elif now - self._ok_since > 0.6:
                self.tuned.add(r.string_idx)
        else:
            self._ok_since = None
            if r.string_idx is not None and abs(r.cents) > CLOSE_CENTS:
                self.tuned.discard(r.string_idx)

    def age(self) -> float:
        return time.monotonic() - self.updated_at if self.reading else 1e9
