"""Krótkie efekty dźwiękowe – delikatne „dzyń", gdy zagrasz dobry akord.

Dźwięk jest krótki (~0,5 s) i wysoki jak dzwoneczek (G6), dobrany tak, żeby mikrofon nie
pomylił go z akordem. Gra w osobnym wątku i nie wycisza
oceny mikrofonu (w przeciwieństwie do odsłuchu przykładów).
"""

from __future__ import annotations

import threading
import time

import numpy as np

SR = 44100


def make_ding(volume: float = 0.16) -> np.ndarray:
    """„Dzyń" jak dzwoneczek: G6 (~1,6 kHz) z oktawą i lekkim „metalicznym" alikwotem.
    Sprawdzone na syntetycznej gitarze: sam dzwonek ani dzwonek na wybrzmiewającym akordzie
    nie zalicza żadnego chwytu (36 zmian z ćwiczeń + wszystkie chwyty)."""
    dur = 0.55
    t = np.arange(int(dur * SR)) / SR
    attack = np.minimum(1.0, t / 0.003)
    tone = (0.62 * np.sin(2 * np.pi * 1568.0 * t) * np.exp(-t / 0.22)     # G6
            + 0.26 * np.sin(2 * np.pi * 3136.0 * t) * np.exp(-t / 0.12)   # G7
            + 0.12 * np.sin(2 * np.pi * 4327.7 * t) * np.exp(-t / 0.05))  # dzwonkowy błysk
    y = volume * attack * tone
    fade = int(0.03 * SR)
    y[-fade:] *= np.linspace(1, 0, fade)
    return y.astype(np.float32)


class Sfx:
    def __init__(self, enabled: bool = True, device=None):
        self.enabled = enabled
        self.device = device
        self.ding_sound = make_ding()
        self._last = 0.0
        self.last_at = -10.0                 # kiedy ostatnio zadzwoniło (do pomijania „echa")
        self.count = 0                       # ile razy zadzwoniło (do testów)

    def ding(self) -> None:
        now = time.monotonic()
        if not self.enabled or now - self._last < 0.7:       # nigdy dwa dzwonki tuż po sobie
            return
        self._last = now
        self.last_at = now
        self.count += 1
        threading.Thread(target=self._play, args=(self.ding_sound,), daemon=True).start()

    def _play(self, y: np.ndarray) -> None:
        try:
            import sounddevice as sd

            sd.play(y, SR, device=self.device)
        except Exception:
            pass                             # brak wyjścia dźwięku – bez efektu
