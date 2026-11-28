"""Metronom: kliknięcia generowane w strumieniu wyjściowym karty dźwiękowej.

Klik jest „wstawiany" dokładnie w odpowiednią próbkę, więc rytm jest równy niezależnie
od tego, jak szybko rysuje się ekran. Ekran liczy uderzenia z tego samego czasu startu
(time.monotonic), więc kropki metronomu na ekranie i dźwięk idą razem.
"""

from __future__ import annotations

import threading
import time

import numpy as np

SR = 44100


def _click(freq: float, dur: float = 0.035, amp: float = 0.45) -> np.ndarray:
    t = np.arange(int(dur * SR)) / SR
    env = np.exp(-t * 90)
    return (amp * env * np.sin(2 * np.pi * freq * t)).astype(np.float32)


CLICK_ACCENT = _click(2200)     # pierwsze uderzenie taktu
CLICK = _click(1500, amp=0.32)


def output_is_speaker(device=None) -> bool:
    """Czy dźwięk idzie z głośników komputera (a nie ze słuchawek)? Wtedy kliknięcia
    metronomu wpadają do mikrofonu i mylą wykrywanie uderzeń w struny."""
    try:
        import sounddevice as sd

        name = str(sd.query_devices(device, kind="output")["name"]).lower()
    except Exception:
        return False
    return any(w in name for w in ("speaker", "głośnik", "glosnik", "built-in output"))


class Metronome:
    def __init__(self, device=None):
        self.device = device
        self.bpm = 60
        self.beats_per_bar = 4
        self.running = False
        self.t0 = 0.0                 # monotonic czas uderzenia nr 0
        self.volume = 1.0
        self._stream = None
        self._lock = threading.Lock()
        self._pos = 0                 # licznik próbek strumienia
        self._start_sample = 0
        self._spb = SR                # próbek na uderzenie
        self._active: list[tuple[np.ndarray, int]] = []   # (klik, przesunięcie)
        self._next_beat = 0
        self.available = True
        self.error: str | None = None

    # ------------------------------------------------------------ sterowanie
    def start(self, bpm: int, beats_per_bar: int = 4, lead_s: float = 0.25) -> float:
        """Startuje metronom; zwraca monotonic czas pierwszego uderzenia."""
        self._ensure_stream()
        with self._lock:
            self.bpm = bpm
            self.beats_per_bar = beats_per_bar
            self._spb = int(round(SR * 60.0 / bpm))
            self._start_sample = self._pos + int(lead_s * SR)
            self._next_beat = 0
            self._active = []
            self.t0 = time.monotonic() + lead_s + self._latency()
            self.running = True
        return self.t0

    def stop(self) -> None:
        with self._lock:
            self.running = False
            self._active = []

    def close(self) -> None:
        self.stop()
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:
                pass
            self._stream = None

    def beat_period(self) -> float:
        return 60.0 / self.bpm

    def beat_position(self, now: float | None = None) -> float:
        """Ile uderzeń minęło od startu (ułamkowo). Ujemne = przed pierwszym uderzeniem."""
        now = time.monotonic() if now is None else now
        return (now - self.t0) / self.beat_period()

    # ------------------------------------------------------------ dźwięk
    def _latency(self) -> float:
        try:
            return float(self._stream.latency) if self._stream is not None else 0.0
        except Exception:
            return 0.0

    def _ensure_stream(self) -> None:
        if self._stream is not None or not self.available:
            return
        try:
            import sounddevice as sd

            self._stream = sd.OutputStream(samplerate=SR, channels=1, dtype="float32",
                                           blocksize=256, device=self.device,
                                           callback=self._callback, latency="low")
            self._stream.start()
        except Exception as e:      # brak wyjścia audio → metronom tylko na ekranie
            self.available = False
            self.error = f"Metronom bez dźwięku: {e}"
            self._stream = None

    def _callback(self, outdata, frames, time_info, status):  # noqa: ARG002
        out = np.zeros(frames, np.float32)
        with self._lock:
            start = self._pos
            end = start + frames
            if self.running:
                # nowe kliki, które zaczynają się w tym bloku
                while True:
                    beat_sample = self._start_sample + self._next_beat * self._spb
                    if beat_sample >= end:
                        break
                    click = CLICK_ACCENT if self._next_beat % self.beats_per_bar == 0 else CLICK
                    self._active.append((click * self.volume, beat_sample))
                    self._next_beat += 1
            keep = []
            for click, at in self._active:
                a = max(at, start)
                b = min(at + len(click), end)
                if a < b:
                    out[a - start:b - start] += click[a - at:b - at]
                if at + len(click) > end:
                    keep.append((click, at))
            self._active = keep
            self._pos = end
        outdata[:, 0] = out
