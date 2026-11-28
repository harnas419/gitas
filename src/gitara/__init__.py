"""Gitara – lokalna aplikacja do nauki gry na gitarze (macOS, offline).

Moduły:
  config.py   – ustawienia
  camera.py   – kamera (wątek odczytu klatek)
  hands.py    – wykrywanie dłoni (MediaPipe)
  audio.py    – mikrofon i analiza dźwięku (wątki w tle)
  theory.py   – nuty, akordy, dopasowanie chromagramu
  ui/         – rysowanie nakładek i napisów
  chords_db.py – baza chwytów (progi, palce, barré, opisy)
  feedback.py – ocena: czy akord brzmi jak wybrany chwyt, co poprawić
  tuner.py    – stroik
  learn_app.py – główna aplikacja: chwyty + ocena + stroik (tylko mikrofon)
  app.py      – wersja z kamerą (etap 1)
"""


def main() -> None:
    """uv run gitara – chwyty + ocena z mikrofonu + stroik (bez kamery)."""
    import sys

    from .learn_app import main as _main

    sys.exit(_main())


def main_kamera() -> None:
    """uv run gitara-kamera – wersja z kamerą (etap 1, wykrywanie dłoni)."""
    import sys

    from .app import main as _main

    sys.exit(_main())
