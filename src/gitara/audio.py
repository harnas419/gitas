"""Dźwięk: nasłuch mikrofonu i analiza (głośność, nuta, akord) w osobnych wątkach.

- MicListener   – odbiera próbki z mikrofonu (wątek sounddevice) i co ~0.1 s
                  uruchamia analizę we własnym wątku. Główna pętla obrazu tylko
                  odczytuje gotowy wynik (AudioState), więc nic się nie zacina.
- AudioAnalyzer – czysta analiza sygnału, bez sprzętu (łatwo ją testować).
"""

from __future__ import annotations

import threading
import time
import warnings
from dataclasses import dataclass, field, replace

import numpy as np

from .config import AudioConfig
from .theory import ChordMatch, NOTE_NAMES, hz_to_note, match_chord

SILENCE_DB = -100.0
MIN_CHORD_SCORE = 0.70   # poniżej tej pewności nie pokazujemy akordu
OFF_HARMONIC_LEVEL = 0.07   # pik spoza alikwotów silniejszy niż 7% (−23 dB) = to nie jedna struna
ONSET_RATIO = 2.5           # skok energii ≥ 2,5× (≈ 4 dB) w kilka ms = nowe uderzenie
ONSET_REFRACTORY_S = 0.12   # dwa uderzenia nie mogą być bliżej siebie


def _install_cqt_filter_cache() -> None:
    """librosa przy KAŻDYM wywołaniu cqt od nowa buduje filtry (~80% czasu analizy).
    Nasze parametry są stałe, więc filtry liczymy raz i zapamiętujemy – analiza jest
    kilka razy szybsza, a wynik identyczny (mniej pracy procesora = dłużej na baterii)."""
    from librosa.core import constantq as cq

    orig = cq.__dict__.get("__vqt_filter_fft")
    if orig is None or getattr(orig, "_gitara_cached", False):
        return
    memo: dict = {}

    def _k(v):
        return v.tobytes() if isinstance(v, np.ndarray) else repr(v)

    def cached(sr, freqs, *args, **kwargs):
        key = (float(sr), _k(np.asarray(freqs)), tuple(_k(a) for a in args),
               tuple((k, _k(v)) for k, v in sorted(kwargs.items())))
        hit = memo.get(key)
        if hit is None:
            hit = memo[key] = orig(sr, freqs, *args, **kwargs)
        basis, n_fft, lengths = hit
        # kopie: librosa potem skaluje filtry „w miejscu"
        return basis.copy(), n_fft, np.array(lengths, copy=True)

    cached._gitara_cached = True
    cq.__dict__["__vqt_filter_fft"] = cached


def rms_db(y: np.ndarray) -> float:
    if y.size == 0:
        return SILENCE_DB
    rms = float(np.sqrt(np.mean(np.square(y, dtype=np.float64))))
    return 20.0 * np.log10(rms) if rms > 1e-10 else SILENCE_DB


@dataclass
class AudioState:
    level_db: float = SILENCE_DB      # bieżąca głośność (dBFS, 0 = maksimum)
    peak_db: float = SILENCE_DB       # szczyt z wolnym opadaniem
    active: bool = False              # czy coś gra (powyżej bramki)
    note: str | None = None           # np. "A2"
    note_freq: float | None = None
    note_cents: float = 0.0
    tuner_freq: float | None = None   # stabilna wysokość pojedynczego dźwięku (do stroika)
    last_single_at: float = 0.0       # kiedy ostatnio słychać było pojedynczy dźwięk
    dominant_pc: str | None = None    # dominująca klasa dźwięku z chromagramu, np. "A"
    chord: str | None = None          # stabilny wynik, np. "Am"
    chord_score: float = 0.0
    candidates: list[ChordMatch] = field(default_factory=list)
    chroma: np.ndarray = field(default_factory=lambda: np.zeros(12, np.float32))
    analysis_ms: float = 0.0
    updated_at: float = 0.0           # time.monotonic() ostatniej analizy
    last_sound_at: float = 0.0        # kiedy ostatnio coś grało
    onset_at: float = 0.0             # kiedy ostatnio uderzono w struny (nowe uderzenie)
    error: str | None = None
    ready: bool = False               # False dopóki librosa się „rozgrzewa" (kompilacja)
    device_name: str = ""
    samplerate: int = 0


class AudioAnalyzer:
    """Przyjmuje fragment sygnału (mono, float32) i zwraca analizę."""

    def __init__(self, cfg: AudioConfig):
        self.cfg = cfg
        self._prev_best: str | None = None
        self._stable: str | None = None
        self._stable_score = 0.0
        self._chroma_ema: np.ndarray | None = None

    # Waga oktaw (C2, C3, C4, C5, C6, C7): podstawy dźwięków gitary leżą nisko, a wysokie
    # oktawy to głównie alikwoty, które „rozmywają" akord (np. C# z alikwotów struny A w Am).
    OCTAVE_WEIGHTS = (1.0, 1.0, 1.0, 0.7, 0.45, 0.3)

    def chroma(self, y: np.ndarray, sr: int) -> np.ndarray:
        import librosa

        if not hasattr(self, "_cq2chroma"):
            _install_cqt_filter_cache()
            fmin = librosa.note_to_hz("C2")
            self._cq2chroma = librosa.filters.cq_to_chroma(
                n_input=216, bins_per_octave=36, n_chroma=12, fmin=fmin)
            self._oct_w = np.repeat(np.array(self.OCTAVE_WEIGHTS), 36)[:, None]
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")   # ostrzeżenia o krótkim sygnale są tu niegroźne
            cq = np.abs(librosa.cqt(y=y, sr=sr, hop_length=512, fmin=librosa.note_to_hz("C2"),
                                    n_bins=216, bins_per_octave=36, tuning=0.0))
        return (self._cq2chroma @ (cq * self._oct_w)).mean(axis=1).astype(np.float32)

    def pitch(self, y: np.ndarray, sr: int) -> tuple[float | None, float]:
        """Wysokość dźwięku (Hz) metodą YIN + rozrzut w centach (mały = stabilny ton)."""
        import librosa

        if y.size < 2048:
            return None, 1e9
        f0 = librosa.yin(y, fmin=70.0, fmax=1100.0, sr=sr, frame_length=2048, hop_length=512)
        f0 = f0[np.isfinite(f0)]
        if f0.size == 0:
            return None, 1e9
        med = float(np.median(f0))
        spread = float(np.std(1200.0 * np.log2(f0 / med)))
        return med, spread

    @staticmethod
    def refine_f0(y: np.ndarray, sr: int, f0: float, n_harm: int = 8) -> tuple[float, bool]:
        """Doprecyzowanie wysokości dźwięku (do stroika) i sprawdzenie, czy to JEDEN dźwięk.

        1) Dokładna częstotliwość: szukamy pików kolejnych harmonicznych w widmie o wysokiej
           rozdzielczości i interpolujemy ich położenie (~0,1 ct; sam YIN myli się o 1–3 ct).
        2) Czy to pojedyncza struna, a nie akord:
           - prawie cała energia (≥ 90%) leży na harmonicznych tej wysokości,
           - jest energia w samej podstawie (akord D „udaje" alikwoty brakującego D2),
           - harmoniczne zgadzają się co do wysokości.
        Zwraca (częstotliwość, czy_pojedynczy_dźwięk)."""
        n_fft = 1 << 16
        power = np.abs(np.fft.rfft(y * np.hanning(len(y)), n_fft)) ** 2 + 1e-20
        spec = np.sqrt(power)
        freqs = np.fft.rfftfreq(n_fft, 1 / sr)
        bin_hz = sr / n_fft
        ests, weights, peaks = [], [], []
        for k in range(1, n_harm + 1):
            fk = k * f0
            if fk > sr / 2 * 0.9:
                break
            lo = int(fk * 0.97 / bin_hz)
            hi = int(fk * 1.03 / bin_hz) + 1
            i = lo + int(np.argmax(spec[lo:hi]))
            peaks.append(spec[i])
            if i <= 0 or i >= len(spec) - 1:
                continue
            a, b, c = np.log(spec[i - 1:i + 2])
            denom = a - 2 * b + c
            delta = 0.5 * (a - c) / denom if denom != 0 else 0.0
            ests.append((i + delta) * bin_hz / k)
            weights.append(spec[i] / k)          # niższe harmoniczne ważniejsze
        if len(ests) < 2:
            return f0, False
        ests_a, w = np.array(ests), np.array(weights)
        with np.errstate(invalid="ignore", divide="ignore"):
            keep = np.abs(1200 * np.log2(ests_a / f0)) < 30   # odrzucamy przypadkowe piki
        keep &= np.isfinite(ests_a)
        if keep.sum() < 2:
            return f0, False
        f = float(np.average(ests_a[keep], weights=w[keep]))
        harm_spread = float(np.sqrt(np.average((1200 * np.log2(ests_a[keep] / f)) ** 2,
                                               weights=w[keep])))

        band = (freqs >= 0.8 * f) & (freqs <= (n_harm + 0.5) * f)
        on_harm = np.zeros_like(band)
        for k in range(1, n_harm + 1):
            on_harm |= np.abs(freqs - k * f) <= max(0.025 * k * f, 8.0)
        ratio = float(power[band & on_harm].sum() / power[band].sum())
        fundamental_ok = peaks[0] >= 0.1 * max(peaks)      # podstawa nie słabsza niż −20 dB
        single = (ratio >= 0.9 and fundamental_ok and harm_spread < 8.0
                  and not AudioAnalyzer._off_harmonic_peaks(spec, freqs, f))
        return f, single

    @staticmethod
    def _off_harmonic_peaks(spec: np.ndarray, freqs: np.ndarray, f: float) -> bool:
        """Czy w zakresie strun (70–700 Hz) są wyraźne piki, które NIE są alikwotami f?
        Tak bywa w akordach, których dźwięki prawie pokrywają się z alikwotami najniższej
        struny (np. A, Am) – wtedy to nie jest pojedyncza struna."""
        from scipy.signal import find_peaks

        band = (freqs >= 70) & (freqs <= 700)
        sb = spec[band]
        fb = freqs[band]
        if sb.size == 0:
            return False
        bin_hz = fb[1] - fb[0]
        top = float(sb.max())
        idx, _ = find_peaks(sb, height=OFF_HARMONIC_LEVEL * top, prominence=0.5 * OFF_HARMONIC_LEVEL * top,
                            distance=max(1, int(8 / bin_hz)))
        for i in idx:
            fp = fb[i]
            k = max(1, int(round(fp / f)))
            if abs(1200 * np.log2(fp / (k * f))) > 40:
                return True
        return False

    def _onset(self, y: np.ndarray, sr: int, new_samples: int) -> float | None:
        """Czy w najnowszym fragmencie sygnału jest nowe uderzenie? Zwraca, ile sekund temu
        (albo None). Szukamy nagłego skoku energii względem tego, co brzmiało chwilę wcześniej –
        wybrzmiewający akord tylko cichnie, a uderzenie (także w górę) daje ostry skok."""
        fr = 256
        n_new = max(fr, min(int(new_samples) + fr, len(y) // 2))
        ref = int(0.08 * sr)
        seg = y[-(n_new + ref):]
        n = len(seg) // fr
        if n < 6:
            return None
        e = np.square(seg[len(seg) - n * fr:].reshape(n, fr), dtype=np.float64).mean(axis=1) + 1e-12
        first = max(5, n - n_new // fr)
        gate = 10 ** (self.cfg.gate_db / 10)
        best, best_i = 0.0, -1
        for i in range(first, n):
            before = e[max(0, i - 12):i - 3]
            if before.size == 0 or e[i] < gate:
                continue
            r = e[i] / before.mean()
            if r > best:
                best, best_i = r, i
        if best < ONSET_RATIO:
            return None
        return (n - 1 - best_i) * fr / sr

    def _resample(self, y: np.ndarray, sr: int) -> np.ndarray:
        import librosa

        target = self.cfg.analysis_sr
        if sr != target:
            y = librosa.resample(y, orig_sr=sr, target_sr=target, res_type="soxr_hq")
        return y.astype(np.float32)

    def _single_pitch(self, ya: np.ndarray) -> float | None:
        """Dokładna wysokość, jeśli słychać dokładnie jeden dźwięk; inaczej None."""
        target = self.cfg.analysis_sr
        tail = ya[-int(0.35 * target):]
        f0, spread = self.pitch(tail, target)
        if f0 is None or spread >= 20.0:
            return None
        f_ref, single = self.refine_f0(tail, target, f0)
        return f_ref if single else None

    def analyze(self, y: np.ndarray, sr: int, state: AudioState,
                new_samples: int | None = None, end_time: float | None = None) -> AudioState:
        """end_time: kiedy (time.monotonic) mikrofon „usłyszał" ostatnią próbkę y –
        dzięki temu czas uderzenia w struny jest dokładny (ważne przy ocenie bicia)."""
        t0 = time.perf_counter()
        now = time.monotonic()
        if new_samples is None:
            new_samples = int(self.cfg.hop_s * sr)
        if end_time is None:
            end_time = now
        ago = self._onset(y, sr, new_samples)
        onset_at = state.onset_at
        if ago is not None and end_time - ago - state.onset_at > ONSET_REFRACTORY_S:
            onset_at = end_time - ago
        level_n = max(1, int(self.cfg.level_window_s * sr))
        level = rms_db(y[-level_n:])
        window_level = rms_db(y)
        peak = max(level, state.peak_db - 1.5)   # opada ~15 dB/s przy 10 analizach/s
        active = window_level > self.cfg.gate_db

        new = replace(state, level_db=level, peak_db=peak, active=active, updated_at=now,
                      tuner_freq=None, onset_at=onset_at)
        if not active:
            # Cisza: po chwili czyścimy wynik, żeby nie wisiał stary akord.
            if now - state.last_sound_at > 1.5:
                new = replace(new, note=None, note_freq=None, chord=None, chord_score=0.0,
                              candidates=[], dominant_pc=None)
                self._stable, self._prev_best, self._chroma_ema = None, None, None
            # Stroik działa też przy cichszym, wybrzmiewającym dźwięku (ma własne,
            # ostre kryteria „to jedna struna", więc szum go nie oszuka).
            if window_level > self.cfg.tuner_gate_db:
                ya = self._resample(y, sr)
                tf = self._single_pitch(ya)
                if tf is not None:
                    new = replace(new, tuner_freq=tf, last_single_at=now)
            return new

        target = self.cfg.analysis_sr
        ya = self._resample(y, sr)

        chroma = self.chroma(ya, target)
        # łagodne wygładzanie w czasie – mniej „skakania" wyniku
        if (self._chroma_ema is None or level > state.level_db + 9    # nowe uderzenie = reset
                or onset_at != state.onset_at):
            self._chroma_ema = chroma
        else:
            self._chroma_ema = 0.5 * self._chroma_ema + 0.5 * chroma
        c = self._chroma_ema
        c_norm = c / (c.max() + 1e-9)

        candidates = match_chord(c, top_k=3)
        best = candidates[0] if candidates else None
        # Szum i mowa dają „płaski" chromagram – wtedy nie zgadujemy akordu.
        peaky = float(c.max()) > 1.6 * float(c.mean() + 1e-9)
        if best is not None and (best.score < MIN_CHORD_SCORE or not peaky):
            best = None

        # Stabilizacja: zmieniamy wynik dopiero, gdy ten sam akord wygra 2× z rzędu
        # albo gdy jest bardzo pewny.
        if best is not None:
            if best.name == self._prev_best or best.score > 0.9:
                self._stable, self._stable_score = best.name, best.score
            elif best.name == self._stable:
                self._stable_score = best.score
            self._prev_best = best.name
        else:
            self._prev_best = None
            self._stable, self._stable_score = None, 0.0

        # Pojedyncza nuta: analizujemy ostatnie ~0.35 s. Wynik YIN przyjmujemy tylko,
        # gdy jest stabilny i zgadza się z dominującym dźwiękiem chromagramu
        # (przy akordach YIN potrafi „wymyślić" przypadkową nutę).
        top_pc = int(np.argmax(c))
        tail = ya[-int(0.35 * target):]
        f0, spread = self.pitch(tail, target)
        n_strong = int(np.sum(c_norm > 0.5))
        tuner_freq = None
        if f0 is not None and spread < 20.0 and n_strong <= 3:
            f_ref, single = self.refine_f0(tail, target, f0)
            if single:
                tuner_freq = f_ref
        note, cents = None, 0.0
        if f0 is not None and spread < 35.0:
            name, cents = hz_to_note(f0)
            if NOTE_NAMES.index(name.rstrip("-0123456789")) == top_pc:
                note = name
        if note is None:
            f0, cents = None, 0.0

        # Tryb „pojedyncza nuta": jeden wyraźnie dominujący dźwięk → nie zgadujemy akordu
        # (alikwoty jednej struny wyglądają w chromagramie jak trójdźwięk).
        if tuner_freq is not None or (note is not None and n_strong <= 1):
            self._stable, self._stable_score, self._prev_best = None, 0.0, None

        new = replace(
            new,
            last_sound_at=now,
            note=note, note_freq=f0, note_cents=cents, tuner_freq=tuner_freq,
            last_single_at=now if tuner_freq is not None else state.last_single_at,
            dominant_pc=NOTE_NAMES[top_pc] if peaky else None,
            chord=self._stable, chord_score=self._stable_score,
            candidates=candidates, chroma=c_norm.astype(np.float32),
        )
        new.analysis_ms = (time.perf_counter() - t0) * 1000
        return new


class MicListener:
    """Uruchamia mikrofon i analizę w tle. Odczyt wyniku: listener.state."""

    def __init__(self, cfg: AudioConfig):
        self.cfg = cfg
        self.analyzer = AudioAnalyzer(cfg)
        self._state = AudioState()
        self._lock = threading.Lock()
        self._running = False
        self._stream = None
        self._thread: threading.Thread | None = None
        self.sr = 0
        self._buf = np.zeros(1, np.float32)
        self._write = 0
        self._filled = 0
        self._nonzero_seen = False
        self._started_at = 0.0
        self._total = 0               # ile próbek przyszło od startu
        self._cb_time = 0.0           # kiedy przyszła ostatnia paczka próbek
        self.input_latency = 0.0      # opóźnienie mikrofonu (s)
        self._total_seen = 0          # … a ile z nich już przeanalizowaliśmy
        self.paused = False           # wyciszenie przez użytkownika: nie analizujemy dźwięku

    # --- wątek audio (sounddevice) ---
    def _callback(self, indata, frames, time_info, status):  # noqa: ARG002
        x = indata[:, 0]
        if not self._nonzero_seen and np.any(x):
            self._nonzero_seen = True
        n = len(x)
        size = len(self._buf)
        end = self._write + n
        if end <= size:
            self._buf[self._write:end] = x
        else:
            k = size - self._write
            self._buf[self._write:] = x[:k]
            self._buf[: n - k] = x[k:]
        self._write = end % size
        self._filled = min(size, self._filled + n)
        self._total += n
        self._cb_time = time.monotonic()

    def _snapshot(self, seconds: float) -> np.ndarray:
        n = min(int(seconds * self.sr), self._filled)
        if n <= 0:
            return np.zeros(0, np.float32)
        w = self._write
        if n <= w:
            return self._buf[w - n:w].copy()
        return np.concatenate([self._buf[len(self._buf) - (n - w):], self._buf[:w]])

    # --- wątek analizy ---
    def _loop(self) -> None:
        # Pierwsze wywołanie librosa kompiluje funkcje (numba) – robimy to tutaj, w tle,
        # na sztucznym dźwięku, żeby potem analiza była od razu szybka.
        try:
            t = np.arange(int(self.cfg.window_s * self.sr)) / self.sr
            tone = (0.1 * np.sin(2 * np.pi * 220.0 * t)).astype(np.float32)
            AudioAnalyzer(self.cfg).analyze(tone, self.sr, AudioState())
        except Exception as e:
            with self._lock:
                self._state = replace(self._state, error=f"Błąd przygotowania audio: {e}")
        with self._lock:
            self._state = replace(self._state, ready=True)
        while self._running:
            t0 = time.monotonic()
            if self.paused:
                with self._lock:
                    self._state = replace(self._state, active=False, level_db=SILENCE_DB,
                                          peak_db=SILENCE_DB, tuner_freq=None, chord=None,
                                          candidates=[], last_sound_at=0.0,
                                          updated_at=time.monotonic())
                time.sleep(self.cfg.hop_s)
                continue
            total = self._total
            end_time = self._cb_time - self.input_latency
            y = self._snapshot(self.cfg.window_s)
            fresh_n, self._total_seen = total - self._total_seen, total
            try:
                with self._lock:
                    prev = self._state
                new = self.analyzer.analyze(y, self.sr, prev, new_samples=fresh_n,
                                            end_time=end_time if self._cb_time else None)
                if not self._nonzero_seen and time.monotonic() - self._started_at > 2.5:
                    new.error = ("Mikrofon daje samą ciszę – sprawdź uprawnienia: Ustawienia "
                                 "systemowe → Prywatność i ochrona → Mikrofon → Terminal")
                else:
                    new.error = None
                with self._lock:
                    self._state = new
            except Exception as e:  # analiza nie może zabić aplikacji
                with self._lock:
                    self._state = replace(self._state, error=f"Błąd analizy audio: {e}")
            dt = time.monotonic() - t0
            time.sleep(max(0.0, self.cfg.hop_s - dt))

    def start(self) -> None:
        import sounddevice as sd

        info = sd.query_devices(self.cfg.device, kind="input")
        self.sr = int(info["default_samplerate"])
        self._buf = np.zeros(int(self.sr * max(2.0, self.cfg.window_s * 2)), np.float32)
        self._stream = sd.InputStream(
            device=self.cfg.device, channels=1, samplerate=self.sr,
            blocksize=1024, dtype="float32", callback=self._callback,
        )
        self._stream.start()
        try:
            self.input_latency = float(self._stream.latency)
        except Exception:
            self.input_latency = 0.0
        self._started_at = time.monotonic()
        self._state = replace(self._state, device_name=info["name"], samplerate=self.sr)
        self._running = True
        self._thread = threading.Thread(target=self._loop, name="audio-analysis", daemon=True)
        self._thread.start()

    @property
    def state(self) -> AudioState:
        with self._lock:
            return self._state

    def stop(self) -> None:
        self._running = False
        if self._thread:
            self._thread.join(timeout=1.0)
        if self._stream is not None:
            self._stream.stop()
            self._stream.close()
