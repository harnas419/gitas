"""Kamera: odczyt klatek w osobnym wątku, żeby główna pętla nigdy nie czekała na sprzęt."""

from __future__ import annotations

import threading
import time

import cv2
import numpy as np

from .config import CameraConfig


class CameraError(RuntimeError):
    pass


PERMISSION_HINT = (
    "Nie udało się pobrać obrazu z kamery.\n"
    "  • Sprawdź: Ustawienia systemowe → Prywatność i ochrona → Kamera →\n"
    "    włącz przełącznik przy aplikacji, z której uruchamiasz program (np. Terminal).\n"
    "  • Po zmianie uprawnień zamknij i otwórz Terminal ponownie.\n"
    "  • Upewnij się, że kamery nie używa inna aplikacja (FaceTime, Zoom, Photo Booth).\n"
    "  • Jeśli masz podłączonego iPhone'a (Continuity Camera), spróbuj: uv run gitara --camera 1"
)


class Camera:
    """Trzyma zawsze najnowszą klatkę. read() zwraca (numer_klatki, obraz BGR)."""

    def __init__(self, cfg: CameraConfig):
        self.cfg = cfg
        self._cap: cv2.VideoCapture | None = None
        self._frame: np.ndarray | None = None
        self._frame_id = 0
        self._lock = threading.Lock()
        self._running = False
        self._thread: threading.Thread | None = None
        self.capture_fps = 0.0
        self.resolution = (0, 0)

    def start(self, timeout_s: float = 8.0) -> None:
        cap = cv2.VideoCapture(self.cfg.index, cv2.CAP_AVFOUNDATION)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.cfg.width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.cfg.height)
        cap.set(cv2.CAP_PROP_FPS, self.cfg.fps)

        # Przy pierwszym uruchomieniu macOS pyta o zgodę – dajemy chwilę na kliknięcie.
        deadline = time.monotonic() + timeout_s
        ok, frame = False, None
        while time.monotonic() < deadline:
            if cap.isOpened():
                ok, frame = cap.read()
                if ok and frame is not None and frame.size:
                    break
            else:
                cap.release()
                time.sleep(0.5)
                cap = cv2.VideoCapture(self.cfg.index, cv2.CAP_AVFOUNDATION)
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.cfg.width)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.cfg.height)
            time.sleep(0.1)
        if not ok or frame is None:
            cap.release()
            raise CameraError(PERMISSION_HINT)

        self._cap = cap
        self._frame = frame
        self._frame_id = 1
        self.resolution = (frame.shape[1], frame.shape[0])
        self._running = True
        self._thread = threading.Thread(target=self._loop, name="camera", daemon=True)
        self._thread.start()

    def _loop(self) -> None:
        assert self._cap is not None
        last = time.monotonic()
        while self._running:
            ok, frame = self._cap.read()
            if not ok or frame is None:
                time.sleep(0.01)
                continue
            now = time.monotonic()
            dt = now - last
            last = now
            if dt > 0:
                inst = 1.0 / dt
                self.capture_fps = inst if self.capture_fps == 0 else 0.9 * self.capture_fps + 0.1 * inst
            with self._lock:
                self._frame = frame
                self._frame_id += 1

    def read(self) -> tuple[int, np.ndarray | None]:
        with self._lock:
            return self._frame_id, self._frame

    def stop(self) -> None:
        self._running = False
        if self._thread:
            self._thread.join(timeout=1.0)
        if self._cap:
            self._cap.release()


def list_cameras(max_index: int = 4) -> list[tuple[int, int, int]]:
    """Próbuje otworzyć kamery 0..max_index-1. Zwraca (indeks, szerokość, wysokość)."""
    found = []
    for i in range(max_index):
        cap = cv2.VideoCapture(i, cv2.CAP_AVFOUNDATION)
        if cap.isOpened():
            ok, frame = cap.read()
            if ok and frame is not None:
                found.append((i, frame.shape[1], frame.shape[0]))
        cap.release()
    return found
