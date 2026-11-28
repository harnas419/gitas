"""Odtwarzacz podglądów (akord, piosenka) przez wyjście dźwięku komputera.

Po zakończeniu odtwarzania przez chwilę (TAIL_S) aplikacja dalej nie słucha mikrofonu,
żeby nie ocenić dźwięku, który sama zagrała (z głośników).
"""

from __future__ import annotations

import threading
import time

import numpy as np

SR = 44100
TAIL_S = 0.8


class Player:
    def __init__(self, device=None):
        self.device = device
        self._stream = None
        self._lock = threading.Lock()
        self._buf = np.zeros(0, np.float32)
        self._pos = 0
        self.started_at = 0.0
        self.ends_at = 0.0
        self.tag: str | None = None          # co gra, np. "chord:Am" albo "song:zombie"
        self.available = True
        self.error: str | None = None

    def _ensure_stream(self) -> None:
        if self._stream is not None or not self.available:
            return
        try:
            import sounddevice as sd

            self._stream = sd.OutputStream(samplerate=SR, channels=1, dtype="float32",
                                           blocksize=512, device=self.device,
                                           callback=self._callback)
            self._stream.start()
        except Exception as e:
            self.available = False
            self.error = f"Brak wyjścia dźwięku: {e}"

    def _callback(self, outdata, frames, time_info, status):  # noqa: ARG002
        with self._lock:
            a = self._pos
            b = min(len(self._buf), a + frames)
            chunk = self._buf[a:b]
            self._pos = b
        outdata[:, 0] = 0.0
        outdata[:len(chunk), 0] = chunk

    def play(self, y: np.ndarray, tag: str, start_s: float = 0.0) -> None:
        """Gra dźwięk y; start_s > 0 = od tego miejsca (np. wznowienie po pauzie)."""
        self._ensure_stream()
        latency = 0.0
        try:
            latency = float(self._stream.latency) if self._stream is not None else 0.0
        except Exception:
            pass
        start = int(max(0.0, start_s) * SR)
        buf = y.astype(np.float32)
        if start > 0:
            fade = min(int(0.01 * SR), len(buf) - start)
            buf = buf.copy()
            if fade > 0:                           # łagodne wejście – bez trzasku
                buf[start:start + fade] *= np.linspace(0, 1, fade, dtype=np.float32)
        with self._lock:
            self._buf = buf
            self._pos = min(start, len(buf))
            self.tag = tag
        # position() liczy od początku całego nagrania, także po wznowieniu
        self.started_at = time.monotonic() + latency - start / SR
        self.ends_at = self.started_at + len(y) / SR

    def stop(self) -> None:
        with self._lock:
            self._buf = np.zeros(0, np.float32)
            self._pos = 0
        if self.tag is not None:
            self.ends_at = min(self.ends_at, time.monotonic())
        self.tag = None

    def playing(self, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        if self.tag is not None and now >= self.ends_at:
            self.tag = None
        return self.tag is not None

    def mic_muted(self, now: float | None = None) -> bool:
        """Czy ignorować mikrofon (gra podgląd albo przed chwilą skończył)."""
        now = time.monotonic() if now is None else now
        return now < self.ends_at + TAIL_S and self.ends_at > 0

    def position(self, now: float | None = None) -> float:
        now = time.monotonic() if now is None else now
        return max(0.0, now - self.started_at)

    def close(self) -> None:
        self.stop()
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:
                pass
            self._stream = None
