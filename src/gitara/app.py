"""Główna pętla: kamera → dłonie → (dźwięk z wątku w tle) → nakładki → okno."""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import cv2

from .audio import MicListener
from .camera import Camera, CameraError, list_cameras
from .config import PROJECT_ROOT, AppConfig
from .hands import HandTracker
from .ui.overlay import Overlay
from .ui.overlay import PANEL_W


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="gitara", description="Nauka gry na gitarze – etap 1")
    p.add_argument("--camera", type=int, default=0, help="numer kamery (0 = wbudowana FaceTime)")
    p.add_argument("--width", type=int, default=1280)
    p.add_argument("--height", type=int, default=720)
    p.add_argument("--no-mirror", action="store_true", help="start bez odbicia lustrzanego")
    p.add_argument("--fretting-hand", choices=["left", "right"], default="left",
                   help="ręka na gryfie (left = gitarzyści praworęczni)")
    p.add_argument("--audio-device", default=None, help="numer lub nazwa mikrofonu")
    p.add_argument("--no-audio", action="store_true", help="wyłącz mikrofon")
    p.add_argument("--list-cameras", action="store_true", help="pokaż dostępne kamery i wyjdź")
    p.add_argument("--list-audio", action="store_true", help="pokaż urządzenia audio i wyjdź")
    # do testów automatycznych
    p.add_argument("--frames", type=int, default=0, help="zakończ po N klatkach (0 = bez limitu)")
    p.add_argument("--screenshot", type=Path, default=None,
                   help="na koniec zapisz klatkę (tę z największą liczbą wykrytych dłoni)")
    p.add_argument("--log-audio", action="store_true", help="wypisuj wykryte nuty/akordy w terminalu")
    p.add_argument("--no-window", action="store_true", help="bez okna (test)")
    return p.parse_args(argv)


def build_config(a: argparse.Namespace) -> AppConfig:
    cfg = AppConfig()
    cfg.camera.index = a.camera
    cfg.camera.width, cfg.camera.height = a.width, a.height
    cfg.mirror = not a.no_mirror
    cfg.fretting_hand = a.fretting_hand
    if a.audio_device is not None:
        cfg.audio.device = int(a.audio_device) if str(a.audio_device).isdigit() else a.audio_device
    return cfg


def main(argv: list[str] | None = None) -> int:
    a = parse_args(argv)

    if a.list_cameras:
        cams = list_cameras()
        if not cams:
            print("Nie znaleziono kamer (albo brak uprawnień dla Terminala).")
        for i, w, h in cams:
            print(f"  kamera {i}: {w}×{h}")
        return 0
    if a.list_audio:
        import sounddevice as sd
        print(sd.query_devices())
        return 0

    cfg = build_config(a)

    print("Uruchamiam kamerę…")
    cam = Camera(cfg.camera)
    try:
        cam.start()
    except CameraError as e:
        print(e, file=sys.stderr)
        return 2
    print(f"  kamera {cfg.camera.index}: {cam.resolution[0]}×{cam.resolution[1]}")

    print("Ładuję model dłoni (MediaPipe)…")
    try:
        tracker = HandTracker(cfg.hands)
    except FileNotFoundError as e:
        print(e, file=sys.stderr)
        cam.stop()
        return 3

    mic = None
    if not a.no_audio:
        print("Uruchamiam mikrofon…")
        try:
            mic = MicListener(cfg.audio)
            mic.start()
            print(f"  mikrofon: {mic.state.device_name} ({mic.sr} Hz)")
        except Exception as e:  # brak mikrofonu nie blokuje reszty
            print(f"  Nie udało się uruchomić mikrofonu: {e}", file=sys.stderr)
            mic = None

    overlay = Overlay()
    mirror = cfg.mirror
    fretting = cfg.fretting_hand
    shots_dir = PROJECT_ROOT / "zrzuty"

    if not a.no_window:
        cv2.namedWindow(cfg.window_name, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(cfg.window_name, cam.resolution[0], cam.resolution[1])
    print("Gotowe. Klawisze: M – lustro, H – zamień rękę, C – chromagram, S – zrzut ekranu, Q – wyjście")

    fps = 0.0
    last_t = time.perf_counter()
    last_id = -1
    processed = 0
    display = None
    best_frame, best_hands = None, -1
    last_logged = None
    try:
        while True:
            fid, raw = cam.read()
            if raw is None or fid == last_id:
                # nowa klatka jeszcze nie przyszła – obsłuż okno i spróbuj za chwilę
                if not a.no_window:
                    key = cv2.waitKey(2) & 0xFF
                    if _handle_key(key) == "quit":
                        break
                else:
                    time.sleep(0.002)
                continue
            last_id = fid

            display = cv2.flip(raw, 1) if mirror else raw.copy()
            hands = tracker.process(display, display_is_mirrored=mirror)

            now = time.perf_counter()
            dt = now - last_t
            last_t = now
            if dt > 0:
                fps = 1 / dt if fps == 0 else 0.9 * fps + 0.1 / dt

            panel_x = display.shape[1] - int(PANEL_W * display.shape[0] / 720) if mic else None
            overlay.draw_hands(display, hands, fretting, right_limit=panel_x)
            if mic is not None:
                overlay.draw_audio(display, mic.state, cfg.audio.gate_db)
            overlay.draw_status(display, fps, cam.capture_fps, tracker.last_inference_ms,
                                mirror, fretting, len(hands))
            overlay.draw_legend(display)
            overlay.draw_help(display)

            processed += 1
            if a.screenshot is not None and len(hands) >= best_hands:
                best_frame, best_hands = display.copy(), len(hands)
            if a.log_audio and mic is not None:
                st = mic.state
                cur = (st.chord, st.note) if st.active else None
                if cur != last_logged and cur is not None:
                    print(f"[audio] {time.strftime('%H:%M:%S')} poziom {st.level_db:.0f} dB · "
                          f"akord {st.chord or '—'} ({st.chord_score:.0%}) · nuta {st.note or '—'}",
                          flush=True)
                last_logged = cur
            if not a.no_window:
                cv2.imshow(cfg.window_name, display)
                key = cv2.waitKey(1) & 0xFF
                action = _handle_key(key)
                if action == "quit":
                    break
                elif action == "mirror":
                    mirror = not mirror
                elif action == "hand":
                    fretting = "right" if fretting == "left" else "left"
                elif action == "chroma":
                    overlay.show_chroma = not overlay.show_chroma
                elif action == "shot":
                    shots_dir.mkdir(exist_ok=True)
                    path = shots_dir / time.strftime("zrzut_%Y%m%d_%H%M%S.png")
                    cv2.imwrite(str(path), display)
                    print(f"Zapisano {path}")
                if cv2.getWindowProperty(cfg.window_name, cv2.WND_PROP_VISIBLE) < 1:
                    break
            if a.frames and processed >= a.frames:
                break
    except KeyboardInterrupt:
        pass
    finally:
        if a.screenshot is not None and best_frame is not None:
            cv2.imwrite(str(a.screenshot), best_frame)
            print(f"Zapisano {a.screenshot} (wykryte dłonie: {best_hands})")
        print(f"Koniec. Średnie FPS ≈ {fps:.1f}")
        if mic is not None:
            mic.stop()
        cam.stop()
        tracker.close()
        cv2.destroyAllWindows()
    return 0


def _handle_key(key: int) -> str | None:
    if key in (ord("q"), ord("Q"), 27):
        return "quit"
    if key in (ord("m"), ord("M")):
        return "mirror"
    if key in (ord("h"), ord("H")):
        return "hand"
    if key in (ord("c"), ord("C")):
        return "chroma"
    if key in (ord("s"), ord("S")):
        return "shot"
    return None
