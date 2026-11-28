"""Główna aplikacja (tylko mikrofon): Chwyty • Ćwiczenia • Piosenki • Postępy + stroik w okienku.

Pętla: co ~15–30 ms rysujemy ekran z bieżącym wynikiem analizy dźwięku
(analiza biegnie w wątku w tle – patrz audio.py). Logika ćwiczeń i piosenek
siedzi w practice.py / songs.py, zapis wyników w progress.py.
"""

from __future__ import annotations

import argparse
import random
import sys
import time
import urllib.parse
import webbrowser
from collections import deque
from pathlib import Path

import cv2
import numpy as np

from .audio import AudioState, MicListener
from .chords_db import (CHORDS, CHORDS_BY_NAME, MODES, get_mode, is_visible, set_mode,
                        visible_chords, visible_names)
from .config import AudioConfig
from .feedback import AutoChord, Feedback, StrumJudge, is_hit
from .guitar_synth import chord_preview, song_preview
from .macwin import FastDisplay, MacWindow, ask_text
from .metronome import Metronome
from .player import Player
from .practice import (EXERCISES, RANDOM_ALL, RANDOM_PRESETS, TRANSITION_MAX, ChangeDrill,
                       MetronomeDrill, pool_ok, random_exercise, refresh_exercises,
                       set_user_exercises,
                       transition_problem)
from .progress import DEFAULT_PATH, DRILL_KINDS, SONG_KINDS, Progress, Session, now_iso
from .loop import MAX_STEPS, LoopSession
from .lyrics import LyricsStore
from .metronome import output_is_speaker
from .rhythm import SPEEDS, RhythmSession
from .sfx import Sfx
from .songs import (HIDDEN, SONGS, SONGS_BY_ID, SongSession, is_custom, new_custom_id,
                    set_user_songs, songs_in)
from .theory import pl
from .tuner import Tuner
from .ui import common as UIC
from .ui import draw as D
from .ui.common import Hit
from .ui.practice_view import PracticeModel
from .ui.shell import APP_NAME, H, SECTIONS, TOP, W, Shell
from .ui.builder_view import BuilderModel
from .ui.songs_view import SongModel

WINDOW = "Gitas"
LEFT_KEYS = {63234, 2424832, 65361}
RIGHT_KEYS = {63235, 2555904, 65363}
UP_KEYS = {63232, 2490368, 65362}
DOWN_KEYS = {63233, 2621440, 65364}
POPUP_ANIM_S = 0.2
FRAME_DT_LIVELY = 1 / 20   # gra muzyka / ćwiczenie / stroik: 20 klatek na sekundę
FRAME_DT_IDLE = 1 / 6      # nic się nie dzieje: 6 klatek na sekundę (oszczędza baterię)
FRAME_DT_INPUT = 1 / 60    # tuż po przewinięciu / kliknięciu / klawiszu: płynnie (60 kl./s)
INPUT_FAST_S = 0.35        # tyle sekund po ruchu gładzika rysujemy w 60 kl./s
GOOD_HOLD_S = 0.4          # tyle sekund „Brzmi dobrze" = akord zaliczony


def parse_args(argv=None):
    p = argparse.ArgumentParser(prog="gitara", description="Nauka gry na gitarze")
    p.add_argument("--section", type=int, default=1, choices=[1, 2, 3, 4, 5],
                   help="sekcja na start: 1 Chwyty, 2 Ćwiczenia, 3 Piosenki, 4 Postępy")
    p.add_argument("--chord", default="C", help="akord na start, np. Am")
    p.add_argument("--audio-device", default=None, help="numer lub nazwa mikrofonu")
    p.add_argument("--list-audio", action="store_true", help="pokaż urządzenia audio i wyjdź")
    p.add_argument("--log-audio", action="store_true", help="wypisuj ocenę i stroik w terminalu")
    p.add_argument("--tuner", action="store_true", help="start z otwartym stroikiem")
    p.add_argument("--data", type=Path, default=DEFAULT_PATH, help="plik z postępami")
    # do testów automatycznych
    p.add_argument("--seconds", type=float, default=0, help="zakończ po N sekundach")
    p.add_argument("--screenshot", type=Path, default=None, help="na koniec zapisz ekran do pliku")
    p.add_argument("--no-window", action="store_true", help="bez okna (test)")
    p.add_argument("--autostart", action="store_true", help="od razu wystartuj ćwiczenie/piosenkę")
    return p.parse_args(argv)


class App:
    def __init__(self, a: argparse.Namespace, progress: Progress, metronome: Metronome,
                 player: Player | None = None):
        self.a = a
        self.progress = progress
        self.metronome = metronome
        self.player = player or Player()
        self._chord_cache: dict[str, tuple] = {}
        self._song_cache: dict[tuple, tuple] = {}
        self._preview: tuple | None = None    # (piosenka, akordy, start, takty = takty tekstu?)
        self._listen_pos = 0.0                 # gdzie zatrzymano odsłuch (s)
        self._layout_preview: tuple = ([], 0.0, 1.0)
        self.section = a.section - 1
        names = [c.name.lower() for c in CHORDS]
        self.chord = names.index(a.chord.lower()) if a.chord.lower() in names else 0
        self.chord_scroll = 0.0              # przewinięcie listy chwytów (Chwyty)
        self.chord_search: str | None = None # wyszukiwarka w Chwytach (None = schowana)
        self._scrolled_for = -1              # dla którego chwytu ostatnio przewinęliśmy listę
        self.good_since: float | None = None
        self.judge = StrumJudge()           # jedna ocena na całe uderzenie (bez „migania")
        self.sfx = Sfx()                    # delikatne „dzyń" przy dobrym akordzie
        self._ding_key = None               # chwyt, dla którego pilnujemy „dzyń"
        self._ding_armed = True             # czy wolno zadzwonić (raz za dobrze złapany chwyt)
        self.chord_auto = False             # Chwyty: „Rozpoznaj automatycznie"
        self.tuner: Tuner | None = None     # stroik (ustawiany w main)
        self.auto = AutoChord()
        # ćwiczenia
        self.custom_transitions: list[dict] = [
            d for d in progress.settings.get("wlasne_przejscia", [])
            if isinstance(d, dict) and isinstance(d.get("id"), str)]
        # tryb („Poziom"): Pierwsze kroki / Początkujący / Średni / Pro
        set_mode(int(progress.settings.get("poziom", 0)))
        if not is_visible(CHORDS[self.chord].name):
            self.chord = 0                    # C – widać w każdym trybie
        self.level_menu = False               # rozwinięta lista trybów (pigułka przy logo)
        set_user_exercises(self.custom_transitions)
        self.pm = PracticeModel(ex_idx=0, mode=0, bpm=60, beats=4, drill=None)
        if "losowe_chwyty" in progress.settings:   # Twój wybór (także pusty po „Resetuj")
            saved = set(progress.settings.get("losowe_chwyty") or [])
            self.pm.pool = tuple(c for c in RANDOM_ALL if c in saved)
        self.reroll_random()
        self.pm.hints = bool(progress.settings.get("cwiczenia_podpowiedzi", True))
        # piosenki
        # Twoje piosenki i usunięte (ukryte) wbudowane – z pliku z postępami
        self.custom_songs: list[dict] = [d for d in progress.settings.get("wlasne_piosenki", [])
                                         if isinstance(d, dict)]
        set_user_songs(self.custom_songs, progress.settings.get("ukryte_piosenki", []))
        self.sm = SongModel(song_idx=songs_in(0)[0], session=None)
        self.lyrics = LyricsStore()           # teksty piosenek z dane/teksty/*.txt
        self._lyrics_check = 0.0
        self._onset_seen = 0.0                # ostatnie uderzenie już przekazane do piosenki
        self.speaker_out = output_is_speaker()  # metronom z głośników myli mikrofon
        self.sm.speaker = self.speaker_out
        # postępy
        self.stats_filter = 0
        # własny układ chwytów (zakładka „Własne") – zapamiętywany w pliku z postępami
        saved = [c for c in progress.settings.get("wlasny_uklad", []) if c in CHORDS_BY_NAME]
        self.bm = BuilderModel()
        if "wlasny_uklad" in progress.settings:
            self.bm.steps = saved[:MAX_STEPS]
        self.bm.hints = bool(progress.settings.get("wlasny_podpowiedzi", True))
        ust = progress.settings.get("wlasny_ustawienia")
        if isinstance(ust, list) and len(ust) == 3:
            self.bm.mode, self.bm.bpm, self.bm.beats = int(ust[0]), int(ust[1]), int(ust[2])
        self.bm.saved = [d for d in progress.settings.get("wlasne_uklady", [])
                         if isinstance(d, dict) and d.get("chwyty")]
        slot = progress.settings.get("wlasny_slot")
        self.bm.slot = slot if isinstance(slot, int) and 0 <= slot < len(self.bm.saved) else None
        # stroik
        self.tuner_open = a.tuner
        self.popup_changed = time.monotonic() - (POPUP_ANIM_S if a.tuner else 0)
        self.quit = False
        # mikrofon wyciszony (klawisz M albo kwadrat w prawym dolnym rogu)
        self.mic_off = False
        self.warn_until = 0.0               # do kiedy pokazać ostrzeżenie „mikrofon wyciszony"
        self._warn_since: float | None = None

    # ------------------------------------------------------------ stroik
    def set_tuner(self, open_: bool) -> None:
        if open_ != self.tuner_open:
            self.tuner_open = open_
            self.popup_changed = time.monotonic()

    def busy(self, now: float) -> bool:
        """Czy coś trwa w czasie (ćwiczenie, piosenka, metronom, odsłuch)?"""
        d = self.pm.drill
        if d is not None and getattr(d, "state", "idle") not in ("idle", "done"):
            return True
        if self.sm.active() or self.bm.running():
            return True
        return bool(self.metronome.running) or self.player.playing(now)

    def lively(self, now: float, st: AudioState) -> bool:
        """Czy ekran się teraz zmienia (wtedy rysujemy płynnie, inaczej – rzadko)."""
        return (self.busy(now) or self.tuner_open
                or now - self.popup_changed < POPUP_ANIM_S + 0.1
                or (not self.mic_off and (st.active or now - st.last_sound_at < 3.5)))

    def popup_t(self) -> float:
        k = min(1.0, (time.monotonic() - self.popup_changed) / POPUP_ANIM_S)
        return k if self.tuner_open else 1.0 - k

    # ------------------------------------------------------------ sterowanie
    def stop_all(self) -> None:
        self.player.stop()
        if self.pm.drill is not None and self.pm.drill.state not in ("idle", "done"):
            self.pm.drill.stop()
        self.metronome.stop()
        self.metronome.volume = 1.0
        if self.sm.active():
            self.sm.session.stop()
        self.sm.listen_paused = False
        if self.bm.running():
            self.bm.session.stop()
        self.bm.listen_paused = False

    def go_section(self, i: int) -> None:
        if i != self.section:
            self.stop_all()
            self.section = i

    def move(self, d: int) -> None:
        """Poprzedni / następny element listy w bieżącej sekcji."""
        self.stop_all()
        if self.section == 0:
            self.chord_auto = False
            vis = self._visible_chord_idx()           # tylko chwyty z wybranego trybu
            k = vis.index(self.chord) if self.chord in vis else -1
            self.chord = vis[(k + d) % len(vis)]
            self.good_since = None
        elif self.section == 1:
            self.pm.ex_idx = (self.pm.ex_idx + d) % len(EXERCISES)
            self.pm.drill, self.pm.record = None, False
            self.reroll_random()
        elif self.section == 2:
            if self.sm.edit is not None:
                return
            order = songs_in(self.sm.category)
            k = order.index(self.sm.song_idx) if self.sm.song_idx in order else 0
            self.select_song(order[(k + d) % len(order)])
        elif self.section == 3:
            if self.bm.steps and not self.bm.running():
                i = self.bm.selected if self.bm.selected is not None else (-1 if d > 0 else 0)
                self.bm.selected = (i + d) % len(self.bm.steps)
        else:
            self.stats_filter = (self.stats_filter + d) % (len(EXERCISES) + 1)

    def toggle_start(self) -> None:
        now = time.monotonic()
        self.player.stop()
        if self.section == 1:
            d = self.pm.drill
            if d is not None and d.state not in ("idle", "done"):
                self.stop_all()
                return
            if EXERCISES[self.pm.ex_idx].random and \
                    not pool_ok(tuple(c for c in self.pm.pool if is_visible(c))):
                return                               # za mało zaznaczonych – panel podpowiada
            if (EXERCISES[self.pm.ex_idx].random and d is not None
                    and d.exercise is self.pm.custom):
                self.reroll_random()                 # kolejne podejście = nowe losowanie
            ex = self.pm.exercise()
            self.pm.record = False
            self._warn_if_muted(now)
            if ex.random:
                # „Losowe chwyty": dokładnie 10 chwytów (pierwszy + 9 zmian), potem koniec
                n = len(ex.chords)
                if self.pm.mode == 0:
                    self.pm.drill = ChangeDrill(ex, n_changes=n - 1)
                    self.pm.drill.start(now)
                else:
                    drill = MetronomeDrill(ex, bpm=self.pm.bpm, beats_per_chord=self.pm.beats,
                                           bars=n)
                    drill.start(self.metronome.start(self.pm.bpm, beats_per_bar=self.pm.beats))
                    self.pm.drill = drill
            elif self.pm.mode == 0:
                self.pm.drill = ChangeDrill(ex)
                self.pm.drill.start(now)
            else:
                drill = MetronomeDrill(ex, bpm=self.pm.bpm, beats_per_chord=self.pm.beats)
                t0 = self.metronome.start(self.pm.bpm, beats_per_bar=self.pm.beats)
                drill.start(t0)
                self.pm.drill = drill
        elif self.section == 3:
            b = self.bm
            if b.paused():                          # spacja w pauzie = dalej
                self.resume_layout()
                return
            if b.running():                         # Stop = pauza (potem ⏮ od początku / ▶ dalej)
                b.session.pause()
                self.metronome.stop()
                self.metronome.volume = 1.0
                return
            if not b.steps:
                return
            self._warn_if_muted(now)
            self.judge.reset()
            self.player.stop()
            b.listen_paused = False
            b.session = LoopSession(list(b.steps), mode=b.mode, bpm=b.bpm, beats=b.beats)
            t0 = self.metronome.start(b.bpm, beats_per_bar=b.beats) if b.mode == 1 else None
            b.session.start(now, t0)
        elif self.section == 2:
            s = self.sm.session
            if self.sm.active():                    # Stop = pauza (potem: od początku / wznów)
                s.pause(now)
                self.metronome.stop()
                self.metronome.volume = 1.0
                return
            if s is not None and s.state == "paused":
                self.resume_song()
                return
            self.start_song()

    def resume_layout(self) -> None:
        """Własne: dalej od chwytu, na którym zatrzymałeś."""
        b = self.bm
        if not b.paused():
            return
        now = time.monotonic()
        self._warn_if_muted(now)
        self.judge.reset()
        t0 = self.metronome.start(b.bpm, beats_per_bar=b.beats) if b.mode == 1 else None
        b.session.resume(now, t0)

    def reset_layout(self) -> None:
        """⏮ przy pauzie: koniec ćwiczenia – znów przycisk „Start"."""
        b = self.bm
        if b.session is not None:
            b.session.stop()
        self.metronome.stop()
        self.metronome.volume = 1.0
        self.judge.reset()

    def _warn_if_muted(self, now: float) -> None:
        if self.mic_off:
            self.warn_until = now + 4.0       # upomnienie przy starcie z wyciszonym mikrofonem

    def resume_song(self) -> None:
        """Wznów piosenkę od miejsca, w którym ją zatrzymałeś."""
        s = self.sm.session
        if s is None or s.state != "paused":
            return
        now = time.monotonic()
        self.player.stop()
        self._warn_if_muted(now)
        self._onset_seen = now
        self.judge.reset()
        if isinstance(s, RhythmSession):
            self.metronome.volume = 1.0
            s.resume(self.metronome.start(s.bpm, beats_per_bar=s.beats_per_bar))
        else:
            s.resume(now)

    def start_song(self) -> None:
        """Piosenka od początku."""
        now = time.monotonic()
        self.player.stop()
        self.metronome.stop()
        self._warn_if_muted(now)
        self.sm.session = None                 # porzucamy ewentualną pauzę
        self.sm.listen_paused = False
        song = SONGS[self.sm.song_idx]
        self.refresh_lyrics(force=True)
        steps = self.sm.steps()
        self.sm.record = False
        self._onset_seen = now
        self.judge.reset()
        if self.sm.mode == 0:
            loops = song.loop_ranges() if self.sm.lyrics is None else None
            rs = RhythmSession(song, steps, SPEEDS[self.sm.speed_idx], loops=loops)
            self.metronome.volume = 1.0
            t0 = self.metronome.start(rs.bpm, beats_per_bar=rs.beats_per_bar)
            rs.start(t0)
            self.sm.session = rs
        else:
            loops = song.loop_ranges() if self.sm.lyrics is None else None
            self.sm.session = SongSession(song, custom_steps=steps, loops=loops)
            self.sm.session.start(now)

    def next_part(self) -> None:
        """„Dalej": skończ powtarzanie części „aż do Dalej" i graj dalej."""
        s = self.sm.session
        if s is not None and self.sm.active() and hasattr(s, "release"):
            s.release(time.monotonic())

    def reset_song(self) -> None:
        """⏮ przy pauzie piosenki: powrót na początek – wygląd jak przed graniem („Graj")."""
        self.metronome.stop()
        self.metronome.volume = 1.0
        self.sm.session, self.sm.record = None, False
        self.judge.reset()

    def reset_listen(self) -> None:
        """⏮ przy pauzie odsłuchu: powrót na początek – znów przycisk „Posłuchaj"."""
        self.player.stop()
        self.sm.listen_paused = False
        self.sm.preview = None
        self._listen_pos = 0.0

    def select_song(self, idx: int) -> None:
        from .ui.songs_view import LIST_BOTTOM, LIST_TOP, ROW_H
        self.stop_all()
        self.sm.song_idx, self.sm.session, self.sm.record = idx, None, False
        self.sm.pending_delete = None
        order = songs_in(self.sm.category)
        view = LIST_BOTTOM - LIST_TOP
        if idx in order:                       # przewiń listę tak, żeby było widać zaznaczoną
            k = order.index(idx)
            self.sm.scroll = UIC.scroll_to_show(self.sm.scroll, k * ROW_H, (k + 1) * ROW_H, view)
        self.sm.scroll = UIC.clamp_scroll(self.sm.scroll, len(order) * ROW_H, view)
        self.refresh_lyrics(force=True)

    def refresh_lyrics(self, force: bool = False) -> None:
        """Wczytuje tekst piosenki z pliku (co pół sekundy – widać zmiany z edytora)."""
        now = time.monotonic()
        if force or now - self._lyrics_check > 0.5:
            self._lyrics_check = now
            s = self.sm.session
            if not self.sm.active() and not (s is not None and s.state == "paused"):
                # w trakcie gry i pauzy nie podmieniamy taktów
                self.sm.lyrics = self.lyrics.get(SONGS[self.sm.song_idx])

    def _confirm(self, name: str, window_s: float = 3.0) -> bool:
        """Drugie kliknięcie w ciągu kilku sekund = potwierdzenie (np. „wyzeruj")."""
        now = time.monotonic()
        pend = getattr(self, "_pending_confirm", {})
        self._pending_confirm = pend
        if now < pend.get(name, 0.0):
            pend[name] = 0.0
            return True
        pend[name] = now + window_s
        return False

    # ------------------------------------------------------------ własne przejścia
    def _save_transitions(self) -> None:
        self.progress.set_setting("wlasne_przejscia", self.custom_transitions)
        set_user_exercises(self.custom_transitions)

    def _transition_hit(self, a: str, idx) -> None:
        from .ui.practice_view import LIST_BOTTOM, LIST_TOP, ROW_H, TransitionDraft
        pm = self.pm
        if a == "tr_new":
            self.stop_all()
            pm.edit = TransitionDraft()
            return
        if a == "tr_edit":
            d = next((d for d in self.custom_transitions if d["id"] == idx), None)
            if d is not None:
                self.stop_all()
                pm.edit = TransitionDraft(chords=list(d["chwyty"]), edit_id=idx)
            return
        if a == "tr_delete":
            if pm.pending_delete != idx:
                pm.pending_delete = idx              # pierwsze kliknięcie: „Usuń?"
                return
            pm.pending_delete = None
            self.custom_transitions = [d for d in self.custom_transitions if d["id"] != idx]
            self._save_transitions()
            pm.ex_idx = min(pm.ex_idx, len(EXERCISES) - 1)
            pm.drill, pm.record = None, False
            self.reroll_random()
            return
        d = pm.edit
        if d is None:
            return
        d.note = ""
        if a == "tr_cancel":
            pm.edit = None
        elif a == "tr_level":
            d.level = int(idx)
        elif a == "tr_remove":
            if 0 <= int(idx) < len(d.chords):
                d.chords.pop(int(idx))
        elif a == "tr_add":
            if len(d.chords) >= TRANSITION_MAX:
                d.note = f"Najwyżej {TRANSITION_MAX} chwyty – usuń któryś (klik w kafelek)"
            elif d.chords and d.chords[-1] == idx:
                d.note = f"{idx} już jest na końcu – wybierz inny chwyt"
            else:
                d.chords.append(idx)
                if d.search is not None:
                    d.search = ""                    # po dodaniu: można od razu szukać dalej
        elif a == "tr_save":
            problem = transition_problem(d.chords)
            if problem:
                d.note = problem
                return
            if d.edit_id is not None:
                for item in self.custom_transitions:
                    if item["id"] == d.edit_id:
                        item["chwyty"] = list(d.chords)
                ex_id = d.edit_id
            else:
                n = 1 + max([int(x["id"].split("-")[-1]) for x in self.custom_transitions
                             if x["id"].split("-")[-1].isdigit()] or [0])
                ex_id = f"przejscie-{n}"
                self.custom_transitions.append({"id": ex_id, "chwyty": list(d.chords)})
            self._save_transitions()
            pm.edit = None
            pm.ex_idx = next(i for i, e in enumerate(EXERCISES) if e.id == ex_id)
            pm.drill, pm.record = None, False
            pm.scroll = UIC.clamp_scroll(
                UIC.scroll_to_show(pm.scroll, pm.ex_idx * ROW_H, (pm.ex_idx + 1) * ROW_H,
                                   LIST_BOTTOM - LIST_TOP),
                len(EXERCISES) * ROW_H, LIST_BOTTOM - LIST_TOP)
            self.reroll_random()

    def reroll_random(self) -> None:
        """Nowa losowa kolejność chwytów (pokazana od razu jako „teraz / następny")."""
        ex = EXERCISES[self.pm.ex_idx]
        self.pm.custom = random_exercise(ex, pool=self.effective_pool()) if ex.random else None

    def effective_pool(self) -> tuple:
        """Pula losowania ograniczona do chwytów z wybranego trybu (gdy po zmianie trybu
        z Twojego wyboru zostało za mało – wszystkie widoczne)."""
        pool = tuple(c for c in self.pm.pool if is_visible(c))
        if not pool_ok(pool):
            pool = tuple(c.name for c in visible_chords())
        return pool

    def _visible_chord_idx(self) -> list[int]:
        vis = visible_names()
        return [i for i, c in enumerate(CHORDS) if c.name in vis]

    # ------------------------------------------------------------ tryb (menu „Poziom")
    def set_level(self, mode: int) -> None:
        """Pierwsze kroki / Początkujący / Średni / Pro: chowa wszystko ponad poziom."""
        mode = max(0, min(len(MODES) - 1, int(mode)))
        self.level_menu = False
        if mode == get_mode():
            return
        self.stop_all()
        set_mode(mode)
        self.progress.set_setting("poziom", mode)
        self._apply_level()

    def _apply_level(self) -> None:
        """Po zmianie trybu: zaznaczone elementy, które zniknęły, zamieniamy na widoczne."""
        # Ćwiczenia (lista przeliczona; zostajemy na tym samym ćwiczeniu, jeśli widać)
        ex_id = EXERCISES[self.pm.ex_idx].id if self.pm.ex_idx < len(EXERCISES) else None
        refresh_exercises()
        self.pm.ex_idx = next((i for i, e in enumerate(EXERCISES) if e.id == ex_id), 0)
        self.pm.drill, self.pm.record, self.pm.edit, self.pm.scroll = None, False, None, 0.0
        self.reroll_random()
        # Chwyty
        if not is_visible(CHORDS[self.chord].name):
            self.chord = self._visible_chord_idx()[0]
        self.chord_scroll, self._scrolled_for = 0.0, -1
        self.auto.reset()
        # Piosenki
        order = songs_in(self.sm.category)
        if self.sm.song_idx not in order and order:
            self.select_song(order[0])
        self.sm.scroll = 0.0
        if self.sm.edit is not None:
            self.sm.edit.search = None
        # Własne
        self.bm.chord_scroll = 0.0

    def set_pool(self, chords) -> bool:
        """Filtr „Losowe chwyty": nowa pula (zapisywana – pamięta się po zamknięciu)."""
        pool = tuple(c for c in RANDOM_ALL if c in set(chords))
        self.pm.pool = pool           # zapisujemy też niepełny wybór (np. po „Resetuj")
        self.progress.set_setting("losowe_chwyty", list(pool))
        self.pm.drill, self.pm.record = None, False
        self.reroll_random()
        return pool_ok(tuple(c for c in pool if is_visible(c)))

    def set_mode(self, mode: int) -> None:
        if mode != self.pm.mode:
            self.stop_all()
            self.pm.mode = mode
            self.pm.drill, self.pm.record = None, False

    def change_bpm(self, d: int) -> None:
        if self.pm.drill is not None and self.pm.drill.state not in ("idle", "done"):
            return
        self.pm.bpm = int(np.clip(self.pm.bpm + d, 30, 200))

    def on_hit(self, hit: Hit, area: str) -> None:
        if area == "top":
            if hit.action == "section":
                self.go_section(hit.index)
            elif hit.action == "tuner":
                self.set_tuner(True)
            elif hit.action == "level_menu":
                self.level_menu = not self.level_menu
            return
        a = hit.action
        if self.section == 0:
            if a != "reset_done":
                self._reset_pending_until = 0.0
            if a == "noop":
                return
            if a == "search_open":
                self.chord_search = ""
                self._search_changed()
            elif a == "search_close":
                self.chord_search = None
                self._search_changed()
            elif a == "reset_done":
                now = time.monotonic()
                if now < getattr(self, "_reset_pending_until", 0.0):   # drugie kliknięcie
                    self.progress.reset_chords()
                    self._reset_pending_until = 0.0
                else:
                    self._reset_pending_until = now + 3.0
            elif a == "auto":
                self.set_auto(not self.chord_auto)
            elif a == "select":
                self.player.stop()
                self.chord_auto = False
                self.chord, self.good_since = hit.index, None
            elif a == "shuffle":
                self.player.stop()
                self.chord_auto = False
                self.chord = random.choice([i for i in self._visible_chord_idx()
                                            if i != self.chord])
                self.good_since = None
            elif a == "listen":
                self.listen_chord()
            elif a == "prev":
                self.move(-1)
            elif a == "next":
                self.move(1)
            elif a == "practice":
                name = CHORDS[self.chord].name
                idx = next((i for i, e in enumerate(EXERCISES) if name in e.chords
                            and not e.random), 0)
                self.pm.ex_idx, self.pm.drill = idx, None
                self.go_section(1)
        elif self.section == 1:
            pm = self.pm
            if a != "reset_results":
                pm.reset_pending = False
            if a != "tr_delete":
                pm.pending_delete = None
            if a == "noop":
                return
            if a in ("search_open", "search_close"):
                tgt = pm.edit if pm.edit is not None else pm
                tgt.search = "" if a == "search_open" else None
                return
            if a == "reset_results":
                if self._confirm("cwiczenia"):
                    self.progress.reset_results(DRILL_KINDS)
                    pm.reset_pending = False
                else:
                    pm.reset_pending = self.progress.has_results(DRILL_KINDS)
                return
            if a.startswith("tr_"):
                self._transition_hit(a, hit.index)
                return
            if a == "hints":                       # oko: schowaj / pokaż diagramy
                self.pm.hints = not self.pm.hints
                self.progress.set_setting("cwiczenia_podpowiedzi", self.pm.hints)
            elif a == "pool":
                sel = set(self.pm.pool)
                sel ^= {hit.index}
                self.set_pool(sel)                 # może być chwilowo za mało – panel podpowie
            elif a == "pool_reset":
                self.set_pool(())                  # „Resetuj": odznacz wszystkie
            elif a == "pool_level":
                self.pm.filter_level = int(hit.index)
            elif a == "pool_preset":
                self.set_pool(RANDOM_PRESETS[hit.index])
            elif a == "select":
                self.stop_all()
                self.pm.ex_idx, self.pm.drill, self.pm.record = hit.index, None, False
                self.pm.edit = None
                self.reroll_random()
            elif a == "mode":
                self.set_mode(hit.index)
            elif a == "beats":
                self.stop_all()
                self.pm.beats, self.pm.drill = int(hit.index), None
            elif a == "bpm":
                self.change_bpm(int(hit.index))
            elif a == "start":
                self.toggle_start()
        elif self.section == 2:
            if a != "reset_played":
                self.sm.reset_pending = False
            if a == "reset_played":                # „wyzeruj zagrane" (2 kliknięcia)
                if self._confirm("piosenki"):
                    self.progress.reset_results(SONG_KINDS)
                    self.sm.reset_pending = False
                else:
                    self.sm.reset_pending = self.progress.has_results(SONG_KINDS)
                return
            if a in ("noop", "search_open", "search_close") and self.sm.edit is not None:
                self.sm.edit.search = "" if a == "search_open" else (
                    None if a == "search_close" else self.sm.edit.search)
                return
            if a in ("build", "edit_song", "delete_song", "restore", "page") or a.startswith("ed_"):
                self._songs_edit_hit(hit)
                return
            self.sm.pending_delete = None
            if a == "select":
                self.select_song(hit.index)
            elif a == "category":
                if hit.index != self.sm.category:
                    self.sm.category = hit.index
                    if hit.index == 2:
                        self.sm.mode = 1     # kolędy: akord zmienia się co sylabę – krok po kroku
                    self.select_song(songs_in(hit.index)[0])
            elif a == "mode":
                self.stop_all()
                self.sm.mode, self.sm.session = hit.index, None
            elif a == "speed":
                self.stop_all()
                self.sm.speed_idx, self.sm.session = hit.index, None
            elif a == "lyrics":
                self.stop_all()
                self.lyrics.open_in_editor(SONGS[self.sm.song_idx])
                self.refresh_lyrics(force=True)
            elif a == "start":
                self.toggle_start()
            elif a == "next_part":
                self.next_part()
            elif a == "restart":
                self.reset_song()
            elif a == "listen_restart":
                self.reset_listen()
            elif a == "listen_resume":
                self.listen_resume()
            elif a == "resume":
                self.resume_song()
            elif a == "listen":
                self.listen_song()
            elif a == "youtube":
                song = SONGS[self.sm.song_idx]
                q = urllib.parse.quote_plus(f"{song.artist} {song.title}")
                webbrowser.open(f"https://www.youtube.com/results?search_query={q}")
        elif self.section == 3:
            self._builder_hit(hit)
        else:
            if a == "select":
                self.stats_filter = hit.index

    # ------------------------------------------------------------ własny układ
    def _builder_hit(self, hit: Hit) -> None:
        b, a = self.bm, hit.action
        if a != "delete_saved":
            b.pending_delete = None
        if a == "listtab":
            b.list_tab = int(hit.index)
            return
        if a == "noop":
            return
        if a in ("search_open", "search_close"):
            b.search = "" if a == "search_open" else None
            self._search_changed()
            return
        if a == "page":
            return
        if a in ("save", "save_new", "load", "delete_saved", "rename_saved"):
            if not b.running():
                self._builder_saved(a, hit.index)
            return
        if a == "start":
            self.toggle_start()
            return
        if a == "hints":
            b.hints = not b.hints
            self.progress.set_setting("wlasny_podpowiedzi", b.hints)
            return
        if a == "restart":
            self.reset_layout()
            return
        if a == "resume":
            self.resume_layout()
            return
        if a == "listen":
            self.listen_layout()
            return
        if a == "listen_resume":
            self.listen_layout_resume()
            return
        if a == "listen_restart":
            self.reset_layout_listen()
            return
        if (self.player.tag == "layout" or b.listen_paused) and a not in ("listtab", "page"):
            self.player.stop()                     # zmiana układu / start – koniec odsłuchu
            b.listen_paused = False
        if b.running():
            return
        changed = False
        if a == "add" and len(b.steps) < MAX_STEPS:
            at = (b.selected + 1) if b.selected is not None else len(b.steps)
            b.steps.insert(at, hit.index)
            b.selected = at if b.selected is not None else None
            changed = True
        elif a == "tile":
            b.selected = None if b.selected == hit.index else hit.index
        elif a in ("left", "right") and b.selected is not None:
            j = b.selected + (-1 if a == "left" else 1)
            if 0 <= j < len(b.steps):
                b.steps[b.selected], b.steps[j] = b.steps[j], b.steps[b.selected]
                b.selected = j
                changed = True
        elif a == "delete" and b.selected is not None:
            del b.steps[b.selected]
            b.selected = min(b.selected, len(b.steps) - 1) if b.steps else None
            changed = True
        elif a == "clear":
            b.steps, b.selected = [], None
            b.slot = None                      # od zera = nowy układ (nie nadpisze zapisanego)
            self.progress.settings["wlasny_slot"] = None
            changed = True
        elif a == "mode":
            b.mode = hit.index
        elif a == "beats":
            b.beats = int(hit.index)
        elif a == "bpm":
            b.bpm = int(np.clip(b.bpm + int(hit.index), 30, 200))
        if changed:
            self.progress.set_setting("wlasny_uklad", list(b.steps))
        if a in ("mode", "beats", "bpm"):
            self.progress.set_setting("wlasny_ustawienia", [b.mode, b.bpm, b.beats])

    # ------------------------------------------------------------ Twoje piosenki
    def _save_user_songs(self) -> None:
        set_user_songs(self.custom_songs, sorted(HIDDEN))
        self.progress.settings["wlasne_piosenki"] = self.custom_songs
        self.progress.set_setting("ukryte_piosenki", sorted(HIDDEN))

    def _songs_edit_hit(self, hit: Hit) -> None:
        """Piosenki: zbuduj / edytuj / usuń / przywróć + przyciski edytora."""
        from .ui import song_editor as ED
        from .ui.song_editor import SongDraft
        m, a = self.sm, hit.action
        if a != "delete_song":
            m.pending_delete = None
        if a == "page":
            return
        if a == "build":
            self.stop_all()
            name = ask_text("Nowa piosenka", "Jak nazywa się Twoja piosenka?", "Moja piosenka",
                            ok="Dalej")
            if not name:
                return
            m.edit = SongDraft(tytul=name[:60], kategoria=m.category,
                               parts=[{"typ": "Zwrotka", "chwyty": [], "powtorz": 1}], sel_part=0)
            return
        if a == "edit_song":
            d = next((x for x in self.custom_songs if x.get("id") == hit.index), None)
            if d is None:
                return
            self.stop_all()
            from .songs import METER_PRESETS, METER_SLOTS
            meter = d.get("metrum") if d.get("metrum") in METER_SLOTS else "4/4"
            pattern = str(d.get("bicie", ""))
            if len(pattern) != METER_SLOTS[meter] or set(pattern) - set("DU-"):
                pattern = METER_PRESETS[meter][0]
            cats = ["polskie", "zagraniczne", "kolędy"]
            parts = d.get("czesci") or [{"typ": "Zwrotka", "chwyty": d.get("chwyty", []),
                                         "powtorz": 1}]
            parts = [{"typ": p.get("typ", "Zwrotka"),
                      "chwyty": [c for c in p.get("chwyty", []) if c in CHORDS_BY_NAME],
                      "powtorz": int(p.get("powtorz", 1))} for p in parts]
            m.edit = SongDraft(song_id=d["id"], tytul=d.get("tytul", ""),
                               wykonawca=d.get("wykonawca", ""),
                               kategoria=cats.index(d.get("kategoria", "polskie"))
                               if d.get("kategoria") in cats else 0,
                               parts=parts, meter=meter, pattern=pattern,
                               bpm=int(d.get("bpm", 80)))
            return
        if a == "delete_song":
            sid = hit.index
            if m.pending_delete != sid:
                m.pending_delete = sid               # pierwsze kliknięcie: „Usuń?"
                return
            m.pending_delete = None
            cat = SONGS_BY_ID[sid].category if sid in SONGS_BY_ID else None
            if len(songs_in(m.category)) <= 1:
                m.note, m.note_until = "Musi zostać choć jedna piosenka", time.monotonic() + 2.5
                return
            self.stop_all()
            if is_custom(sid):
                self.custom_songs = [d for d in self.custom_songs if d.get("id") != sid]
            else:
                HIDDEN.add(sid)                      # wbudowaną tylko chowamy – da się przywrócić
            self._save_user_songs()
            order = songs_in(m.category)
            self.select_song(order[0])
            return
        if a == "restore":
            for i in songs_in(m.category, with_hidden=True):
                HIDDEN.discard(SONGS[i].id)
            self._save_user_songs()
            self.select_song(m.song_idx if m.song_idx < len(SONGS) else songs_in(m.category)[0])
            return
        d = m.edit
        if d is None:
            return
        if a == "ed_cancel":
            m.edit = None
        elif a == "ed_title":
            name = ask_text("Nazwa piosenki", "Nowa nazwa:", d.tytul)
            if name:
                d.tytul = name[:60]
        elif a == "ed_artist":
            name = ask_text("Wykonawca", "Kto wykonuje tę piosenkę? (możesz zostawić puste)",
                            d.wykonawca)
            if name is not None:
                d.wykonawca = name[:60]
        elif a == "ed_save":
            if d.total_chords() < 2:
                d.note = "Dodaj co najmniej 2 akordy"
                return
            if "D" not in d.pattern and "U" not in d.pattern:
                d.note = "Bicie musi mieć choć jedno uderzenie"
                return
            sid = d.song_id or new_custom_id(self.custom_songs)
            data = d.as_dict(sid)
            if d.song_id is None:
                self.custom_songs = self.custom_songs + [data]
            else:
                self.custom_songs = [data if x.get("id") == sid else x for x in self.custom_songs]
            self._save_user_songs()
            self._song_cache = {k: v for k, v in self._song_cache.items() if k[0] != sid}
            m.edit = None
            m.category = d.kategoria
            self.select_song(SONGS.index(SONGS_BY_ID[sid]))
        else:
            ED.apply(d, a, hit.index)              # klocki, akordy, bicie, tempo, kategoria

    def _layout_song(self):
        """Twój układ jako „piosenka" do odsłuchu: jeden chwyt = jeden takt bicia."""
        from .songs import OLD_FAITHFUL, Song, Strum
        b = self.bm
        bpm = b.bpm if b.mode == 1 else 80
        pattern = OLD_FAITHFUL if b.beats == 4 or b.mode == 0 else "D-DU"
        return Song("wlasny-uklad", "Mój układ", "", "", (("Układ", tuple(b.steps), 1),),
                    strum=Strum(pattern, "4/4", bpm))

    def listen_layout(self) -> None:
        """Posłuchaj: syntezator gra Twój układ (głośniki / słuchawki), kafelek po kafelku.
        W trakcie – pauza (potem ⏮ od początku albo ▶ dalej od tego samego chwytu)."""
        b = self.bm
        now = time.monotonic()
        if self.player.playing(now) and self.player.tag == "layout":
            b.preview = self.layout_preview_pos(now)
            self._layout_listen_bar = b.preview or 0
            b.listen_paused = True
            self.player.stop()
            return
        if b.listen_paused:
            self.listen_layout_resume()
            return
        self._play_layout(0)

    def listen_layout_resume(self) -> None:
        """Odsłuch układu dalej – od początku chwytu, na którym go zatrzymałeś."""
        if not self.bm.listen_paused:
            return self._play_layout(0)
        self._play_layout(getattr(self, "_layout_listen_bar", 0))

    def reset_layout_listen(self) -> None:
        """⏮ przy pauzie odsłuchu: powrót na początek – znów przycisk „Posłuchaj"."""
        self.player.stop()
        self.bm.listen_paused = False
        self.bm.preview = None
        self._layout_listen_bar = 0

    def _play_layout(self, bar: int) -> None:
        b = self.bm
        b.listen_paused = False
        if not b.steps or b.running():
            return
        song = self._layout_song()
        key = ("wlasny-uklad", tuple(b.steps), song.strum.bpm, song.strum.pattern)
        if key not in self._song_cache:
            self._song_cache[key] = song_preview(song, list(b.steps))
        y, chords, t0 = self._song_cache[key]
        self._layout_preview = (chords, t0, song.strum.bar_s)
        bar = min(max(0, bar), max(0, len(chords) - 1))
        start = max(0.0, t0 + bar * song.strum.bar_s - 0.05) if bar else 0.0
        self.player.play(y, "layout", start_s=start)

    def layout_preview_pos(self, now: float) -> int | None:
        if not (self.player.playing(now) and self.player.tag == "layout"):
            return None
        chords, t0, bar_s = self._layout_preview
        pos = self.player.position(now) - t0
        if pos < 0:
            return 0
        bar = int(pos // bar_s)
        return bar if bar < len(chords) else None

    def _builder_saved(self, a: str, idx) -> None:
        """Zapisane układy: zapisz (nowy / zmiany), wczytaj, usuń (2 kliknięcia)."""
        from .ui.builder_view import MAX_SAVED, SAVED_BOTTOM, SAVED_H, SAVED_Y0
        b = self.bm
        now = time.monotonic()

        def note(text: str) -> None:
            b.note, b.note_until = text, now + 1.8

        if a in ("save", "save_new"):
            if not b.steps:
                return note("Pusty układ – najpierw dodaj chwyty")
            if a == "save" and b.slot is not None and b.slot < len(b.saved):
                d = b.as_dict()
                d["nazwa"] = b.saved[b.slot].get("nazwa", d["nazwa"])   # nazwa zostaje
                b.saved[b.slot] = d                   # zmiany we wczytanym układzie
                note("Zapisano zmiany ✓")
            else:
                if len(b.saved) >= MAX_SAVED:
                    b.list_tab = 1
                    return note(f"Lista pełna ({MAX_SAVED}) – usuń któryś układ")
                d = b.as_dict()
                name = ask_text("Zapisz układ", "Nazwij swój układ chwytów:", d["nazwa"])
                if not name:
                    return                            # Anuluj – nic nie zapisujemy
                d["nazwa"] = name[:60]
                b.saved.append(d)
                b.slot = len(b.saved) - 1
                b.scroll = UIC.clamp_scroll(len(b.saved) * SAVED_H, len(b.saved) * SAVED_H,
                                            SAVED_BOTTOM - SAVED_Y0)    # pokaż nowy na dole
                note("Zapisano ✓")
        elif a == "rename_saved" and 0 <= idx < len(b.saved):
            old = b.saved[idx].get("nazwa", "")
            name = ask_text("Zmień nazwę", "Nowa nazwa układu:", old)
            if not name:
                return
            b.saved[idx]["nazwa"] = name[:60]
        elif a == "load" and 0 <= idx < len(b.saved):
            d = b.saved[idx]
            b.steps = [c for c in d.get("chwyty", []) if c in CHORDS_BY_NAME][:MAX_STEPS]
            b.mode = int(d.get("tryb", 0))
            b.bpm = int(d.get("bpm", 60))
            b.beats = int(d.get("co", 4))
            b.slot, b.selected, b.session = idx, None, None
            self.progress.settings["wlasny_uklad"] = list(b.steps)
            self.progress.settings["wlasny_ustawienia"] = [b.mode, b.bpm, b.beats]
        elif a == "delete_saved" and 0 <= idx < len(b.saved):
            if b.pending_delete != idx:
                b.pending_delete = idx                # pierwsze kliknięcie: „Usuń?"
                return
            del b.saved[idx]
            b.pending_delete = None
            b.scroll = UIC.clamp_scroll(b.scroll, len(b.saved) * SAVED_H, SAVED_BOTTOM - SAVED_Y0)
            if b.slot == idx:
                b.slot = None
            elif b.slot is not None and b.slot > idx:
                b.slot -= 1
        self.progress.settings["wlasne_uklady"] = b.saved
        self.progress.set_setting("wlasny_slot", b.slot)

    # ------------------------------------------------------------ wyszukiwarka chwytów
    def _search_target(self):
        """(obiekt, nazwa pola, co robi Enter) dla aktywnej lupy w bieżącej zakładce."""
        if self.tuner_open:
            return None
        if self.section == 0:
            return self, "chord_search", self._search_enter_chords
        if self.section == 1:
            if self.pm.edit is not None:
                return self.pm.edit, "search", self._search_enter_transition
            if self.pm.exercise().random:
                return self.pm, "search", self._search_enter_pool
        if self.section == 2 and self.sm.edit is not None:
            return self.sm.edit, "search", self._search_enter_palette
        if self.section == 3 and self.bm.list_tab == 0:
            return self.bm, "search", self._search_enter_builder
        return None

    def _search_key(self, k: int) -> bool:
        """Klawisz trafia do pola wyszukiwania, gdy lupa jest otwarta. True = obsłużony."""
        from .ui import chord_list as CL
        tgt = self._search_target()
        if tgt is None or getattr(tgt[0], tgt[1], None) is None:
            return False
        obj, attr, enter = tgt
        q = getattr(obj, attr)
        if k == 27:                                     # Esc – zamknij wyszukiwanie
            setattr(obj, attr, None)
            self._search_changed()
            return True
        if k in (13, 10, 3):                            # Enter – pierwszy wynik
            res = CL.search_results(q)
            if q.strip() and res:
                enter(CHORDS[res[0]].name)
            return True
        nq = CL.add_char(q, k)
        if nq is None:
            return False
        setattr(obj, attr, nq)
        self._search_changed()
        return True

    def _search_changed(self) -> None:
        """Nowy tekst wyszukiwania – listy wracają na górę."""
        self.chord_scroll = 0.0
        self.bm.chord_scroll = 0.0
        self._scrolled_for = self.chord

    def _search_enter_chords(self, name: str) -> None:
        self.on_hit(Hit("select", next(i for i, c in enumerate(CHORDS) if c.name == name)),
                    "view")

    def _search_enter_builder(self, name: str) -> None:
        self._builder_hit(Hit("add", name))

    def _search_enter_pool(self, name: str) -> None:
        self.on_hit(Hit("pool", name), "view")

    def _search_enter_palette(self, name: str) -> None:
        self._songs_edit_hit(Hit("ed_add", name))

    def _search_enter_transition(self, name: str) -> None:
        self.on_hit(Hit("tr_add", name), "view")

    def on_key(self, key: int) -> None:
        k = key & 0xFF if key < 256 else -1
        if k != -1 and self._search_key(k):
            return
        if k in (ord("q"), ord("Q")):
            self.quit = True
        elif k == 27 and self.level_menu:               # Esc zamyka listę trybów
            self.level_menu = False
        elif k == 27:                                   # Esc
            if self.tuner_open:
                self.set_tuner(False)
            elif self.section == 2 and self.sm.edit is not None:
                self.sm.edit = None                     # zamknij edytor piosenki
            elif self.section == 1 and self.pm.edit is not None:
                self.pm.edit = None                     # zamknij edytor przejścia
            else:
                self.stop_all()
        elif self.section == 2 and self.sm.edit is not None and k not in (ord("q"), ord("Q")):
            return                                      # w edytorze piosenki skróty nie działają
        elif self.section == 1 and self.pm.edit is not None and k not in (ord("q"), ord("Q")):
            return                                      # w edytorze przejścia też nie
        elif k in (ord("t"), ord("T")):
            self.set_tuner(not self.tuner_open)
        elif k in (ord("m"), ord("M"), ord("w"), ord("W")):
            self.toggle_mic()
        elif k in (ord("1"), ord("2"), ord("3"), ord("4"), ord("5")):
            self.go_section(k - ord("1"))
        elif k == ord(" "):
            self.toggle_start()
        elif k in (ord("z"), ord("Z")) and self.section == 1:
            self.set_mode(1 - self.pm.mode)
        elif k in (ord("z"), ord("Z")) and self.section == 2 and not self.sm.active():
            self.on_hit(Hit("mode", 1 - self.sm.mode), "view")
        elif k in (ord("+"), ord("=")) and self.section == 1:
            self.change_bpm(5)
        elif k in (ord("-"), ord("_")) and self.section == 1:
            self.change_bpm(-5)
        elif k in (ord("+"), ord("="), ord("-"), ord("_")) and self.section == 2:
            if not self.sm.active():
                d = 1 if k in (ord("+"), ord("=")) else -1
                self.sm.speed_idx = int(np.clip(self.sm.speed_idx + d, 0, len(SPEEDS) - 1))
                self.sm.session = None
        elif k in (13, ord("d"), ord("D")) and self.section == 2 and self.sm.active():
            self.next_part()                           # Enter / D = „Dalej"
        elif k in (ord("r"), ord("R")) and self.tuner_open:
            if self.tuner is not None:
                self.tuner.tuned.clear()               # stroik: wyczyść ptaszki
        elif k in (ord("r"), ord("R")) and self.section == 2 and self.sm.session is not None \
                and self.sm.session.state == "paused":
            self.reset_song()                          # Piosenki, pauza: od początku
        elif k in (ord("r"), ord("R")) and self.section == 0:
            self.set_auto(not self.chord_auto)         # Chwyty: rozpoznawanie automatyczne
        elif k in (ord("h"), ord("H")) and self.section == 1:
            self.on_hit(Hit("hints"), "view")          # Ćwiczenia: schowaj / pokaż podpowiedzi
        elif k in (ord("h"), ord("H")) and self.section == 3:
            self._builder_hit(Hit("hints"))            # Własne: schowaj / pokaż podpowiedzi
        elif k in (8, 127) and self.section == 3:      # Backspace: usuń zaznaczony / ostatni
            if self.bm.steps and not self.bm.running():
                if self.bm.selected is None:
                    self.bm.selected = len(self.bm.steps) - 1
                self._builder_hit(Hit("delete"))
        elif k in (ord("+"), ord("="), ord("-"), ord("_")) and self.section == 3:
            if not self.bm.running():
                self._builder_hit(Hit("bpm", 5 if k in (ord("+"), ord("=")) else -5))
        elif k in (ord("l"), ord("L")) and self.section == 0:
            self.on_hit(Hit("shuffle"), "view")
        elif k in (ord("p"), ord("P")):
            if self.section == 0:
                self.listen_chord()
            elif self.section == 2:
                self.listen_song()
            elif self.section == 3:
                self.listen_layout()
        elif key in LEFT_KEYS or key in UP_KEYS:
            self.move(-1)
        elif key in RIGHT_KEYS or key in DOWN_KEYS:
            self.move(1)

    def set_auto(self, on: bool) -> None:
        """Włącza/wyłącza automatyczne rozpoznawanie chwytu w sekcji Chwyty."""
        self.player.stop()
        self.chord_auto = on
        self.auto.reset()
        self.good_since = None
        self.judge.reset()

    def toggle_mic(self) -> None:
        self.mic_off = not self.mic_off
        self.good_since = None

    # ------------------------------------------------------------ podglądy dźwięku
    def listen_chord(self) -> None:
        name = CHORDS[self.chord].name
        if self.player.playing() and self.player.tag == f"chord:{name}":
            self.player.stop()
            return
        if name not in self._chord_cache:
            self._chord_cache[name] = chord_preview(CHORDS[self.chord])
        y, _ = self._chord_cache[name]
        self.player.play(y, f"chord:{name}")

    def listen_song(self) -> None:
        """Posłuchaj: start, a w trakcie – pauza (potem ⏮ od początku albo ▶ dalej)."""
        song = SONGS[self.sm.song_idx]
        now = time.monotonic()
        if self.player.playing(now) and self.player.tag == f"song:{song.id}":
            self._listen_pos = self.player.position(now)
            self.sm.preview = self.song_preview_pos(now) or self.sm.preview
            self.sm.listen_paused = True
            self.player.stop()
            return
        if self.sm.listen_paused:
            self.listen_resume()
            return
        self.listen_restart()

    def listen_resume(self) -> None:
        """Odsłuch dalej – od początku taktu, w którym go zatrzymałeś."""
        if not self.sm.listen_paused or self._preview is None:
            return self.listen_restart()
        song = SONGS[self.sm.song_idx]
        _, played, t0, _ = self._preview
        bar = max(0, int((self._listen_pos - t0) // song.strum.bar_s))
        self._play_preview(start_s=max(0.0, t0 + bar * song.strum.bar_s - 0.05))

    def listen_restart(self) -> None:
        self._play_preview(start_s=0.0)

    def _play_preview(self, start_s: float) -> None:
        song = SONGS[self.sm.song_idx]
        if self.sm.active():
            self.stop_all()
        self.sm.listen_paused = False
        self.refresh_lyrics(force=True)
        chords, direct = None, False
        if self.sm.lyrics is not None:
            # z tekstem: gramy pierwszą zwrotkę (+ refren) takt po takcie – tekst idzie za muzyką
            secs: list[str] = []
            chords = []
            for sec, ch in self.sm.lyrics.steps:
                if sec not in secs:
                    if len(secs) == 2:
                        break
                    secs.append(sec)
                chords.append(ch)
            chords, direct = chords[:48], True
        key = (song.id, tuple(chords) if chords else None)
        if key not in self._song_cache:
            self._song_cache[key] = song_preview(song, chords)
        y, played, t0 = self._song_cache[key]
        self._preview = (song.id, played, t0, direct)
        self.sm.preview_direct = direct
        self.player.play(y, f"song:{song.id}", start_s=start_s)

    def chord_active_string(self, now: float) -> int | None:
        name = CHORDS[self.chord].name
        if not (self.player.playing(now) and self.player.tag == f"chord:{name}"):
            return None
        pos = self.player.position(now)
        _, arp = self._chord_cache[name]
        cur = None
        for t, s in arp:
            if pos >= t:
                cur = s
        if cur is not None and arp and pos > arp[-1][0] + 0.45:
            return None                              # arpeggio skończone
        return cur

    def song_preview_pos(self, now: float) -> tuple[int, int] | None:
        song = SONGS[self.sm.song_idx]
        if not (self.player.playing(now) and self.player.tag == f"song:{song.id}"):
            return None
        if self._preview is None or self._preview[0] != song.id:
            return None
        _, chords, t0, _ = self._preview
        pos = self.player.position(now) - t0
        if pos < 0:
            return (0, -1)
        bar = int(pos // song.strum.bar_s)
        if bar >= len(chords):
            return None
        return bar, int((pos % song.strum.bar_s) // song.strum.slot_s)

    # ------------------------------------------------------------ logika co klatkę
    def target_chord(self, now: float) -> str:
        if self.section == 1:
            d = self.pm.drill
            ex = self.pm.exercise()
            if isinstance(d, ChangeDrill) and d.state in ("first", "running"):
                return d.target
            if isinstance(d, MetronomeDrill) and d.state in ("countdown", "running"):
                return d.target(now)
            return ex.chords[0]
        if self.section == 2:
            steps = self.sm.steps()
            if not steps:
                return SONGS[self.sm.song_idx].steps()[0][1]
            return steps[min(self.sm.index(now), len(steps) - 1)][1]
        if self.section == 3:
            b = self.bm
            if b.running():
                return b.session.current()
            if b.steps:
                return b.steps[b.selected if b.selected is not None else 0]
        return CHORDS[self.chord].name

    def tick(self, now: float, st: AudioState, new_analysis: bool, tuner: Tuner):
        if self.section == 2:
            self.refresh_lyrics()
        target = self.target_chord(now)
        shape = CHORDS_BY_NAME.get(target)
        if shape is None:          # chwyt z tekstu, którego nie ma w bazie – nie oceniamy go
            label = self.sm.labels()[min(self.sm.index(now), len(self.sm.labels()) - 1)]
            self._song_tick(now, st, None, unknown=True)
            return Feedback("quiet", f"Chwyt {label} – zagraj go ze swojego śpiewnika",
                            ["Tego chwytu nie ma w aplikacji, więc go nie oceniam."])
        if self.mic_off:
            self.good_since = None
            self.judge.reset()
            if self.section == 1 and self.pm.drill is not None:
                self.pm.drill.update(now, None)
            if self.section == 3 and self.bm.running():
                self.bm.session.update(now, None)      # metronom idzie dalej także bez mikrofonu
            s = self.sm.session
            if self.section == 2 and isinstance(s, RhythmSession) and s.update(now, None) == "done":
                self.metronome.stop()
                self.metronome.volume = 1.0
                self._save_rhythm(s)
            return Feedback("muted", "Mikrofon wyciszony",
                            ["Naciśnij M albo kliknij kwadrat z mikrofonem, żeby znów słuchać."])
        if self.player.mic_muted(now):
            # gra podgląd – nie oceniamy dźwięku, który aplikacja sama odtwarza
            self.good_since = None
            self.judge.reset()
            return Feedback("quiet", f"Odtwarzam przykład – posłuchaj, jak brzmi {shape.name}",
                            ["Mikrofon wróci zaraz po zakończeniu odsłuchu."])
        if self.section == 0 and self.chord_auto:
            if new_analysis and self.auto.update(st, now):
                self.chord = next(i for i, c in enumerate(CHORDS) if c.name == self.auto.current)
                self.good_since = None
                self.judge.reset()
                shape = CHORDS[self.chord]
            if self.auto.unknown is not None and now - st.last_sound_at < 1.5:
                name = pl(self.auto.unknown)
                return Feedback("quiet", f"Słyszę {name} – tego chwytu nie ma w aplikacji",
                                ["Rozpoznaję chwyty z listy po lewej."], heard=name)
            if self.auto.current is None:
                heard_name = pl(st.chord) if st.chord else None
                if st.tuner_freq is not None:
                    return Feedback("single", "Słyszę pojedynczą strunę",
                                    ["Uderz naraz we wszystkie struny chwytu."], heard=st.note)
                title = (f"Słyszę coś jak {heard_name}… uderz jeszcze raz" if heard_name
                         else "Zagraj pierwszy chwyt – rozpoznam go")
                return Feedback("quiet", title, ["Złap akord i uderz we wszystkie grane struny."],
                                heard=heard_name)
        heard = is_hit(shape, st) if new_analysis else None
        if self.section == 1 and self.pm.drill is not None:
            d = self.pm.drill
            before = _drill_score(d)
            ev = d.update(now, heard)
            if _drill_score(d) > before:
                self.sfx.ding()                        # trafiony akord w ćwiczeniu
            if ev == "done":
                self._save_drill(self.pm.drill, now)
                self.metronome.stop()
        elif self.section == 2 and self.sm.session is not None:
            self._song_tick(now, st, heard)
        elif self.section == 3 and self.bm.running():
            self.bm.session.update(now, heard)
        fresh = st.active or (now - st.last_sound_at) < 1.5
        fb = self.judge.update(shape, st, fresh, now, echo_after=self.sfx.last_at)
        if self.section == 0:
            # „dzyń" tylko RAZ za dobrze złapany chwyt (nie w automatycznym rozpoznawaniu).
            # Znowu zadzwoni dopiero po zmianie chwytu, po złym uderzeniu albo po chwili ciszy –
            # dalsze dobre uderzenia (i podwójnie wykryte jedno uderzenie) już nie dzwonią.
            if self._ding_key != shape.name:
                self._ding_key, self._ding_armed = shape.name, True
            if fb.state in ("almost", "wrong", "single"):
                self._ding_armed = True
            elif fb.state == "quiet" and now - st.last_sound_at > 1.5:
                self._ding_armed = True
            if fb.state == "good":
                if self._ding_armed and not self.chord_auto:
                    self._ding_armed = False
                    self.sfx.ding()
                if self.good_since is None:
                    self.good_since = now
                elif now - self.good_since > GOOD_HOLD_S:
                    self.progress.complete_chord(shape.name)
            else:
                self.good_since = None
        return fb

    def _save_drill(self, d, now: float) -> None:
        ex = d.exercise
        if isinstance(d, ChangeDrill):
            prev = self.progress.best_avg(ex.id)
            sess = Session("zmiany", ex.id, ex.title, now_iso(), d.finished_at - d.started_at,
                           list(d.times), len(d.ok_times), len(d.times))
            self.pm.record = d.avg is not None and (prev is None or d.avg < prev)
        else:
            prev = self.progress.best_bpm(ex.id)
            dur = (d.bars * d.beats_per_chord + d.count_in_beats) * d.beat_s
            sess = Session("metronom", ex.id, ex.title, now_iso(), dur, list(d.results),
                           d.hits, d.bars, d.bpm)
            self.pm.record = sess.accuracy >= 0.75 and (prev is None or d.bpm > prev)
        self.progress.add_session(sess)

    def _song_tick(self, now: float, st: AudioState, heard: bool | None,
                   unknown: bool = False) -> None:
        s = self.sm.session
        if s is None or self.mic_off:
            return
        onsets = []
        if st.onset_at > self._onset_seen:
            onsets = [st.onset_at]
            self._onset_seen = st.onset_at
        if isinstance(s, RhythmSession):
            if unknown and s.state == "playing":
                bi = s.bar_index(now)
                if 0 <= bi < len(s.bars):           # nieznany chwyt: liczymy tylko bicie
                    s.bars[bi].chord_hits = max(s.bars[bi].chord_hits, 99)
            was = s.state
            ev = s.update(now, heard, onsets)
            if was == "countdown" and s.state == "playing" and self.speaker_out:
                self.metronome.volume = 0.0        # z głośników klik myliłby mikrofon
            if ev == "done":
                self.metronome.stop()
                self.metronome.volume = 1.0
                self._save_rhythm(s)
            return
        if s.update(now, heard, onsets, chord_known=not unknown) == "done":
            self._save_song(s)

    def _save_rhythm(self, s: RhythmSession) -> None:
        st = s.stats()
        prev = [x.accuracy for x in self.progress.sessions_for(s.song.id, "bicie") if x.total]
        acc = st["ok"] / st["strums"] if st["strums"] else 0.0
        self.sm.record = bool(prev) and acc > max(prev)
        offs = [round(o, 4) for b in s.bars for o in b.offsets]
        self.progress.add_session(Session("bicie", s.song.id, s.song.title, now_iso(),
                                          s.finished_at - s.t0, offs, st["ok"], st["strums"],
                                          s.bpm))

    def _save_song(self, s: SongSession) -> None:
        dur = s.finished_at - s.started_at
        self.sm.record = s.retries == 0            # „rekord" = cała piosenka bez poprawek
        # hits = zagrane uderzenia, total = uderzenia + poprawki akordu
        self.progress.add_session(Session("piosenka", s.song.id, s.song.title, now_iso(), dur,
                                          list(s.times[1:]), s.strokes_done,
                                          s.strokes_done + s.retries))

    # ------------------------------------------------------------ rysowanie
    def render(self, shell: Shell, st: AudioState, fb, tuner: Tuner, levels: list[float]):
        now = time.monotonic()
        if self.section == 0:
            name = CHORDS[self.chord].name
            if self.chord != self._scrolled_for:     # nowy chwyt (strzałki, losuj, auto) – pokaż go
                from .ui import chord_list as CL
                from .ui.chords_view import LIST_BOTTOM, LIST_TOP, ROW_H
                self.chord_scroll = CL.scroll_to(self.chord, self.chord_scroll, ROW_H,
                                                 LIST_BOTTOM - LIST_TOP, self.chord_search)
                self._scrolled_for = self.chord
            listening = self.player.playing(now) and self.player.tag == f"chord:{name}"
            view = shell.chords.render(self.chord, st, fb, self.progress.chords_completed, levels,
                                       listening, self.chord_active_string(now),
                                       auto=self.chord_auto,
                                       auto_found=self.auto.current is not None,
                                       scroll=self.chord_scroll,
                                       reset_pending=now < getattr(self, "_reset_pending_until",
                                                                   0.0),
                                       search=self.chord_search)
        elif self.section == 1:
            view = shell.practice.render(self.pm, st, fb, self.progress, levels)
        elif self.section == 2:
            if not self.sm.listen_paused:          # w pauzie odsłuchu zostaje miejsce zatrzymania
                self.sm.preview = self.song_preview_pos(now)
            self.sm.listening = (not self.sm.listen_paused) and self.sm.preview is not None
            view = shell.songs.render(self.sm, st, fb, self.progress, levels)
        elif self.section == 3:
            if not self.bm.listen_paused:          # w pauzie zostaje podświetlony chwyt zatrzymania
                self.bm.preview = self.layout_preview_pos(now)
            self.bm.listening = self.player.playing(now) and self.player.tag == "layout"
            view = shell.builder.render(self.bm, st, fb, levels)
        else:
            view = shell.stats.render(self.stats_filter, self.progress)
        return shell.compose(self.section, view, tuner, st, self.popup_t(), self.warning(now),
                             level_open=self.level_menu)

    def warning(self, now: float) -> tuple[str, str, float] | None:
        """Upomnienie: grasz (albo właśnie zacząłeś), a mikrofon jest wyciszony."""
        show = (self.mic_off and self.section != 4
                and ((self.busy(now) and not self.player.playing(now)) or now < self.warn_until))
        if not show:
            self._warn_since = None
            return None
        if self._warn_since is None:
            self._warn_since = now
        return ("Mikrofon wyciszony", "Nie słyszę, co grasz  •  M – włącz",
                now - self._warn_since)

    def scroll(self, shell: Shell, x: float, y: float, dy: float) -> None:
        """Przewijanie gładzikiem / kółkiem: listy (Piosenki, zapisane układy), edytor piosenki."""
        if self.tuner_open or y < TOP:
            return
        vy = y - TOP
        lx1 = UIC.LIST_CARD[2]
        if self.section == 1 and x <= lx1:
            from .ui.practice_view import LIST_BOTTOM as PB, LIST_TOP as PT, ROW_H as PR
            self.pm.scroll = UIC.clamp_scroll(self.pm.scroll - dy, len(EXERCISES) * PR, PB - PT)
            return
        if self.section == 0 and x <= lx1:
            from .ui import chord_list as CL
            from .ui.chords_view import LIST_BOTTOM, LIST_TOP, ROW_H
            self.chord_scroll = UIC.clamp_scroll(self.chord_scroll - dy,
                                                 CL.content_height(ROW_H, self.chord_search),
                                                 LIST_BOTTOM - LIST_TOP)
            return
        if self.section == 2:
            m = self.sm
            if m.edit is not None and x > lx1:
                from .ui import song_editor as ED
                m.edit.scroll = UIC.clamp_scroll(m.edit.scroll - dy, ED.content_height(m.edit),
                                                 ED.VIEW_BOTTOM - ED.VIEW_TOP)
            elif x <= lx1:
                from .ui.songs_view import LIST_BOTTOM, LIST_TOP, ROW_H
                n = len(songs_in(m.category))
                m.scroll = UIC.clamp_scroll(m.scroll - dy, n * ROW_H, LIST_BOTTOM - LIST_TOP)
        elif self.section == 3 and x <= lx1 and self.bm.list_tab == 0:
            from .ui import chord_list as CL
            from .ui.builder_view import CHORDS_BOTTOM, ROW_H, ROW_Y0
            self.bm.chord_scroll = UIC.clamp_scroll(self.bm.chord_scroll - dy,
                                                    CL.content_height(ROW_H, self.bm.search),
                                                    CHORDS_BOTTOM - ROW_Y0)
        elif self.section == 3 and x <= lx1 and self.bm.list_tab == 1:
            from .ui.builder_view import SAVED_BOTTOM, SAVED_H, SAVED_Y0
            b = self.bm
            b.scroll = UIC.clamp_scroll(b.scroll - dy, len(b.saved) * SAVED_H,
                                        SAVED_BOTTOM - SAVED_Y0)

    def click(self, shell: Shell, x: int, y: int) -> None:
        if self.level_menu:                    # rozwinięta lista trybów: wybór albo zamknięcie
            hit = shell.hit_level_menu(x, y)
            if hit.action == "level":
                self.set_level(int(hit.index))
            self.level_menu = False
            return
        if self.tuner_open:
            if shell.popup.hit_close(x, y):
                self.set_tuner(False)
            return
        if y < TOP:
            hit = shell.hit_top(x, y)
            if hit:
                self.on_hit(hit, "top")
            return
        vy = y - TOP
        if self.section in (0, 1, 2, 3) and UIC.inside(x, vy, UIC.MIC_BTN):
            self.toggle_mic()                  # kwadrat w prawym dolnym rogu
            return
        if self.section == 0:
            hit = shell.chords.hit(x, vy, self.chord_scroll,
                                   len(self.progress.chords_completed), self.chord_search)
        elif self.section == 1:
            hit = shell.practice.hit(x, vy, self.pm)
        elif self.section == 2:
            hit = shell.songs.hit(x, vy, self.sm)
        elif self.section == 3:
            hit = shell.builder.hit(x, vy, self.bm)
        else:
            hit = shell.stats.hit(x, vy)
        if hit:
            self.on_hit(hit, "view")


def _drill_score(d) -> int:
    """Ile akordów w ćwiczeniu już trafiono (do „dzyń" przy każdym trafieniu)."""
    if isinstance(d, ChangeDrill):
        return len(d.ok_times) + (1 if d.state in ("running", "done") else 0)
    if isinstance(d, MetronomeDrill):
        return sum(1 for r in d.results if r is not None)
    return 0


def log_line(app: "App", st: AudioState, fb, now: float) -> str:
    """Jedna linia diagnostyki do Terminala (--log-audio)."""
    from .theory import NOTE_NAMES, pl

    c = np.asarray(st.chroma)
    top = [f"{pl(NOTE_NAMES[i])} {c[i]:.0%}" for i in np.argsort(c)[::-1][:4] if c[i] > 0.15]
    cands = ", ".join(f"{pl(x.name)} {x.score:.0%}" for x in st.candidates[:3])
    miss = ",".join(pl(NOTE_NAMES[p]) for p in fb.missing) or "-"
    one = f" · pojedynczy dźwięk {st.note or ''} {st.tuner_freq:.1f} Hz" if st.tuner_freq else ""
    return (f"[{time.strftime('%H:%M:%S')}] {SECTIONS[app.section]} · cel {app.target_chord(now)}"
            f" · {fb.state} {fb.score:.0%} · głośność {st.level_db:.0f} dB"
            f" · najmocniejsze: {' '.join(top) or '-'} · podobne: {cands or '-'}"
            f" · brakuje: {miss}{one}")


def main(argv=None) -> int:
    a = parse_args(argv)
    # Jeden wątek OpenCV: rysowanie i tak trwa kilka ms, a budzenie 10 rdzeni na każdą
    # drobną operację kosztowało więcej prądu niż samo rysowanie.
    cv2.setNumThreads(1)
    if a.list_audio:
        import sounddevice as sd
        print(sd.query_devices())
        return 0

    cfg = AudioConfig()
    if a.audio_device is not None:
        cfg.device = int(a.audio_device) if str(a.audio_device).isdigit() else a.audio_device

    print("Uruchamiam mikrofon…")
    mic = MicListener(cfg)
    try:
        mic.start()
    except Exception as e:
        print(f"Nie udało się uruchomić mikrofonu: {e}\n"
              "Sprawdź: Ustawienia systemowe → Prywatność i ochrona → Mikrofon → Terminal",
              file=sys.stderr)
        return 2
    print(f"  mikrofon: {mic.state.device_name} ({mic.sr} Hz)")

    progress = Progress(a.data)
    metronome = Metronome()
    player = Player()
    app = App(a, progress, metronome, player)
    # ostrość: rysujemy w prawdziwych pikselach ekranu (Retina = 2 piksele na punkt)
    D.set_scale(MacWindow.screen_scale() if not a.no_window else 1.0)
    ui = {"shell": Shell()}
    tuner = Tuner()
    app.tuner = tuner
    levels: deque[float] = deque(maxlen=80)

    input_at = [0.0]                   # kiedy ostatnio klawisz/klik – wtedy rysujemy od razu

    def on_scroll(x, y, dy):                           # gładzik / kółko myszy
        input_at[0] = time.monotonic()
        app.scroll(ui["shell"], x, y, dy)

    def on_mouse(event, x, y, flags, param):  # noqa: ARG001
        if event == cv2.EVENT_LBUTTONDOWN:                 # piksele → punkty
            input_at[0] = time.monotonic()
            app.click(ui["shell"], x / D.SCALE, y / D.SCALE)

    if not a.no_window:
        cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(WINDOW, W, H)
        cv2.setMouseCallback(WINDOW, on_mouse)
    print("Gotowe. Sekcje: 1 Chwyty, 2 Ćwiczenia, 3 Piosenki, 4 Własne, 5 Postępy. "
          "T – stroik, spacja – start/stop, Q – wyjście.")
    if a.autostart:
        app.toggle_start()

    macwin = MacWindow(WINDOW, APP_NAME)
    macwin.level_titles = list(MODES)             # menu „Poziom" w pasku menu macOS
    fast = FastDisplay()
    mac_ready = False
    last_scale_check = 0.0
    t_start = time.monotonic()
    frame = None
    last_analysis = 0.0
    last_log_t = 0.0
    last_draw = -1.0
    shown_size = None
    visible = True
    try:
        while not app.quit:
            now = time.monotonic()
            # Okno schowane (Dock, ⌘H, zasłonięte): nie rysujemy, a mikrofon odpoczywa,
            # chyba że trwa ćwiczenie albo piosenka.
            if mac_ready:
                visible = macwin.visible()
            mic.paused = app.mic_off or (not visible and not app.busy(now))
            st = mic.state
            new_analysis = st.updated_at != last_analysis
            if new_analysis:
                last_analysis = st.updated_at
                tuner.update(None if (player.mic_muted(now) or app.mic_off) else st.tuner_freq)
                levels.append(float(np.clip((st.level_db + 68) / 50, 0, 1)))
            fb = app.tick(now, st, new_analysis, tuner)
            if mac_ready and now - last_scale_check > 0.5:
                last_scale_check = now
                s = macwin.pixel_scale(W, H)
                if s is not None and abs(s - D.SCALE) > 0.01:
                    D.set_scale(s)                     # okno zmieniło rozmiar – rysuj ostro
                    UIC._base_cache.clear()
                    ui["shell"] = Shell()
                    last_draw = -1.0

            # Ile klatek na sekundę: płynnie, gdy coś się dzieje; rzadko, gdy nic.
            lively = app.lively(now, st) or now - input_at[0] < 1.0
            frame_dt = FRAME_DT_LIVELY if lively else FRAME_DT_IDLE
            fast_input = now - input_at[0] < INPUT_FAST_S
            if fast_input:
                frame_dt = FRAME_DT_INPUT            # przewijanie: każda klatka się liczy
            draw = (visible or a.no_window) and (now - last_draw >= frame_dt
                                                 or input_at[0] > last_draw)
            if draw:
                last_draw = now
                frame = app.render(ui["shell"], st, fb, tuner, list(levels))

            if a.log_audio and new_analysis and st.active and now - last_log_t >= 0.5:
                last_log_t = now
                print(log_line(app, st, fb, now), flush=True)

            # czekamy do następnej klatki (albo krócej, gdy liczy się czas reakcji)
            # (najwyżej co ~60 ms zaglądamy do wyniku analizy – nowy dźwięk = od razu płynnie)
            wait_s = min(last_draw + frame_dt - time.monotonic(), 0.06)
            if app.busy(now):
                wait_s = min(wait_s, 0.015)         # ćwiczenia/piosenki: szybka reakcja na dźwięk
            if fast_input:
                wait_s = min(wait_s, 0.006)         # zdarzenia gładzika odbieramy na bieżąco
            elif not visible:
                wait_s = 0.25
            wait_ms = int(max(1, min(250, wait_s * 1000)))
            if not a.no_window:
                if draw:
                    size = frame.shape[:2]
                    if not fast.ok or size != shown_size:
                        cv2.imshow(WINDOW, frame)   # OpenCV musi znać rozmiar (myszka)
                        shown_size = size
                    if fast.ok:
                        fast.show(frame)
                key = cv2.waitKeyEx(wait_ms)
                if not mac_ready:
                    mac_ready = macwin.setup()      # przyciski okna i menu macOS
                    if mac_ready:
                        fast.attach(macwin.window)
                        macwin.install_scroll(on_scroll, W, H)
                if key != -1:
                    input_at[0] = time.monotonic()
                    app.on_key(key)
                if mac_ready:
                    lv = macwin.poll_level()          # wybór w menu „Poziom"
                    if lv is not None:
                        input_at[0] = time.monotonic()
                        app.set_level(lv)
                    macwin.show_level(get_mode())     # ptaszek przy aktywnym trybie
                if mac_ready:
                    # czerwony przycisk albo ⌘Q kończą; żółty (Dock) i ⌘H – nie
                    if macwin.closed() or macwin.quit_requested():
                        break
                elif cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
                    break
            else:
                time.sleep(wait_ms / 1000)
            if a.seconds and time.monotonic() - t_start > a.seconds:
                break
    except KeyboardInterrupt:
        pass
    finally:
        if a.screenshot is not None and frame is not None:
            cv2.imwrite(str(a.screenshot), frame)
            print(f"Zapisano {a.screenshot}")
        metronome.close()
        player.close()
        mic.stop()
        cv2.destroyAllWindows()
    return 0
