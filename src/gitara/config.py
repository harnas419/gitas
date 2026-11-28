"""Wspólne ustawienia aplikacji. Zmieniaj tutaj, a nie w modułach."""

import os
from dataclasses import dataclass, field
from pathlib import Path

# Katalog główny projektu (…/gitara), niezależnie od miejsca uruchomienia.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
# Postępy i teksty piosenek. Wersja do wysłania (samodzielna Gitas.app) ustawia GITAS_DATA_DIR
# na ~/Library/Application Support/Gitas – w środku aplikacji nie wolno nic zapisywać.
DATA_DIR = Path(os.environ["GITAS_DATA_DIR"]) if os.environ.get("GITAS_DATA_DIR") \
    else PROJECT_ROOT / "dane"
MODELS_DIR = PROJECT_ROOT / "models"
HAND_MODEL_PATH = MODELS_DIR / "hand_landmarker.task"
HAND_MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
    "hand_landmarker/float16/latest/hand_landmarker.task"
)


@dataclass
class CameraConfig:
    index: int = 0          # 0 = zwykle wbudowana kamera FaceTime
    width: int = 1280
    height: int = 720
    fps: int = 30


@dataclass
class HandsConfig:
    num_hands: int = 2
    min_detection_confidence: float = 0.5
    min_presence_confidence: float = 0.5
    min_tracking_confidence: float = 0.5


@dataclass
class AudioConfig:
    device: int | str | None = None   # None = domyślny mikrofon systemu
    analysis_sr: int = 22050          # do tej częstotliwości przeliczamy sygnał przed analizą
    window_s: float = 0.6             # ile ostatnich sekund analizujemy (chromagram)
    level_window_s: float = 0.08      # okno do paska głośności (szybka reakcja)
    hop_s: float = 0.06               # co ile sekund nowa analiza (szybciej = żywszy stroik)
    gate_db: float = -50.0            # poniżej tego poziomu uznajemy, że jest cisza
    tuner_gate_db: float = -66.0      # stroik słucha także cichszych, wybrzmiewających strun


@dataclass
class AppConfig:
    camera: CameraConfig = field(default_factory=CameraConfig)
    hands: HandsConfig = field(default_factory=HandsConfig)
    audio: AudioConfig = field(default_factory=AudioConfig)
    mirror: bool = True               # podgląd jak w lustrze (domyślnie)
    fretting_hand: str = "left"       # ręka na gryfie: "left" (praworęczni) lub "right"
    window_name: str = "Gitara - nauka (etap 1)"
