"""Wykrywanie dłoni (MediaPipe Hand Landmarker, działa lokalnie, bez internetu).

Ważne o lustrze: klasyfikator lewa/prawa w MediaPipe Tasks działa poprawnie na
obrazie NIElustrzanym (tak jak widzi kamera – sprawdzone na żywo z gitarą).
Dlatego zawsze podajemy mu obraz w orientacji kamery, a potem przeliczamy
współrzędne na to, co faktycznie widać na ekranie. Dzięki temu „lewa" zawsze
znaczy Twoją prawdziwą lewą rękę – niezależnie od przełącznika M.

Gdy widać dwie dłonie, stronę ustalamy z geometrii (osoba zwrócona do kamery:
w widoku lustrzanym jej lewa ręka jest po lewej stronie obrazu). Przy gitarze
ręce się nie krzyżują, a klasyfikator potrafi się mylić, gdy dłoń obejmuje gryf.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass

os.environ.setdefault("GLOG_minloglevel", "2")
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")

import cv2  # noqa: E402
import mediapipe as mp  # noqa: E402
import numpy as np  # noqa: E402
from mediapipe.tasks.python import BaseOptions, vision  # noqa: E402

from .config import HAND_MODEL_PATH, HAND_MODEL_URL, HandsConfig  # noqa: E402

# Indeksy punktów MediaPipe (21 punktów na dłoń)
WRIST = 0
THUMB_TIP, INDEX_TIP, MIDDLE_TIP, RING_TIP, PINKY_TIP = 4, 8, 12, 16, 20

# Numeracja palców jak w nutach/tabulaturach gitarowych (ręka na gryfie)
FINGER_TIPS = {
    1: INDEX_TIP,   # wskazujący
    2: MIDDLE_TIP,  # środkowy
    3: RING_TIP,    # serdeczny
    4: PINKY_TIP,   # mały
}
THUMB_LABEL = "K"   # kciuk

# Połączenia szkieletu dłoni (pary indeksów)
HAND_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 4),          # kciuk
    (0, 5), (5, 6), (6, 7), (7, 8),          # wskazujący
    (5, 9), (9, 10), (10, 11), (11, 12),     # środkowy
    (9, 13), (13, 14), (14, 15), (15, 16),   # serdeczny
    (13, 17), (0, 17), (17, 18), (18, 19), (19, 20),  # mały + nadgarstek
]


@dataclass
class Hand:
    side: str              # "left" / "right" – prawdziwa ręka osoby
    score: float           # pewność rozpoznania strony (0..1)
    points: np.ndarray     # (21, 2) piksele na wyświetlanym obrazie
    depth: np.ndarray      # (21,) względna głębokość z MediaPipe (mniejsza = bliżej kamery)

    def tip(self, finger: int) -> tuple[int, int]:
        x, y = self.points[FINGER_TIPS[finger]]
        return int(x), int(y)


def _hand_size(hand: Hand) -> float:
    mn, mx = hand.points.min(axis=0), hand.points.max(axis=0)
    return float(np.hypot(*(mx - mn)))


def _drop_duplicates(hands: list[Hand]) -> list[Hand]:
    """MediaPipe czasem zwraca tę samą dłoń dwa razy (np. gdy obejmuje gryf).
    Jeśli dwie dłonie prawie się pokrywają, zostawiamy pewniejszą."""
    if len(hands) < 2:
        return hands
    a, b = hands[0], hands[1]
    dist = float(np.mean(np.linalg.norm(a.points - b.points, axis=1)))
    if dist < 0.35 * min(_hand_size(a), _hand_size(b)):
        return [a if a.score >= b.score else b]
    return hands


class HandTracker:
    def __init__(self, cfg: HandsConfig):
        if not HAND_MODEL_PATH.exists():
            raise FileNotFoundError(
                f"Brak modelu dłoni: {HAND_MODEL_PATH}\n"
                f"Pobierz go jednorazowo (potem wszystko działa offline):\n"
                f'  curl -L -o "{HAND_MODEL_PATH}" {HAND_MODEL_URL}'
            )
        options = vision.HandLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(HAND_MODEL_PATH)),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=cfg.num_hands,
            min_hand_detection_confidence=cfg.min_detection_confidence,
            min_hand_presence_confidence=cfg.min_presence_confidence,
            min_tracking_confidence=cfg.min_tracking_confidence,
        )
        self._landmarker = vision.HandLandmarker.create_from_options(options)
        self._last_ts = 0
        self.last_inference_ms = 0.0

    def process(self, display_bgr: np.ndarray, display_is_mirrored: bool) -> list[Hand]:
        """display_bgr – obraz dokładnie taki, jaki pokazujemy na ekranie."""
        h, w = display_bgr.shape[:2]
        camera_view = cv2.flip(display_bgr, 1) if display_is_mirrored else display_bgr
        rgb = cv2.cvtColor(camera_view, cv2.COLOR_BGR2RGB)
        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)

        ts = int(time.monotonic() * 1000)
        if ts <= self._last_ts:          # znaczniki czasu muszą rosnąć
            ts = self._last_ts + 1
        self._last_ts = ts

        t0 = time.perf_counter()
        result = self._landmarker.detect_for_video(image, ts)
        self.last_inference_ms = (time.perf_counter() - t0) * 1000

        hands: list[Hand] = []
        for landmarks, handedness in zip(result.hand_landmarks, result.handedness):
            xs = np.array([lm.x for lm in landmarks], dtype=np.float32)
            ys = np.array([lm.y for lm in landmarks], dtype=np.float32)
            zs = np.array([lm.z for lm in landmarks], dtype=np.float32)
            if display_is_mirrored:
                xs = 1.0 - xs        # z powrotem do układu wyświetlanego obrazu
            pts = np.stack([xs * w, ys * h], axis=1)
            cat = handedness[0]
            side = "left" if cat.category_name.lower() == "left" else "right"
            hands.append(Hand(side=side, score=float(cat.score), points=pts, depth=zs))

        hands = _drop_duplicates(hands)
        if len(hands) == 2:
            # lewa ręka osoby: po lewej w lustrze, po prawej w widoku kamery
            cx = [float(np.mean(hd.points[:, 0])) for hd in hands]
            left_idx = int(np.argmin(cx)) if display_is_mirrored else int(np.argmax(cx))
            for i, hd in enumerate(hands):
                hd.side = "left" if i == left_idx else "right"
        return hands

    def close(self) -> None:
        self._landmarker.close()
