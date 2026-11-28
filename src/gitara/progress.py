"""Zapis postępów (plik JSON w folderze projektu: dane/postepy.json).

Co zapisujemy:
  - zaliczone akordy (sekcja Chwyty),
  - każdą sesję ćwiczeń i piosenek: data, czas trwania, czasy zmian, trafienia, tempo.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

from .config import DATA_DIR

DEFAULT_PATH = DATA_DIR / "postepy.json"


@dataclass
class Session:
    kind: str                 # "zmiany" | "metronom" | "piosenka" | "bicie"
    item_id: str              # id ćwiczenia albo piosenki
    title: str
    started: str              # ISO data i czas
    duration_s: float
    changes: list[float | None] = field(default_factory=list)  # czasy zmian (None = nie trafiono)
    hits: int = 0
    total: int = 0
    bpm: int | None = None
    wyzerowana: bool = False  # „wyzeruj wyniki": nie liczy się do rekordów i ptaszków

    @property
    def ok_changes(self) -> list[float]:
        return [c for c in self.changes if c is not None]

    @property
    def avg_change(self) -> float | None:
        ok = self.ok_changes
        return sum(ok) / len(ok) if ok else None

    @property
    def best_change(self) -> float | None:
        ok = self.ok_changes
        return min(ok) if ok else None

    @property
    def accuracy(self) -> float:
        return self.hits / self.total if self.total else 0.0

    @property
    def day(self) -> date:
        return datetime.fromisoformat(self.started).date()


class Progress:
    def __init__(self, path: Path = DEFAULT_PATH):
        self.path = Path(path)
        self.chords_completed: set[str] = set()
        self.sessions: list[Session] = []
        self.settings: dict = {}          # ustawienia (np. wybrane chwyty do losowania)
        self.load()

    # ------------------------------------------------------------ zapis/odczyt
    def load(self) -> None:
        if not self.path.exists():
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            # uszkodzony plik – zachowujemy kopię i zaczynamy od nowa
            self.path.rename(self.path.with_suffix(f".uszkodzony-{int(time.time())}.json"))
            return
        self.chords_completed = set(data.get("chords_completed", []))
        self.sessions = [Session(**s) for s in data.get("sessions", [])]
        self.settings = dict(data.get("ustawienia", {}))

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "chords_completed": sorted(self.chords_completed),
            "sessions": [s.__dict__ for s in self.sessions],
            "ustawienia": self.settings,
        }
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, self.path)       # zapis „atomowy" – plik nigdy nie zostaje w połowie

    # ------------------------------------------------------------ dopisywanie
    def complete_chord(self, name: str) -> bool:
        if name in self.chords_completed:
            return False
        self.chords_completed.add(name)
        self.save()
        return True

    def reset_chords(self) -> None:
        """Wyzeruj zielone ptaszki przy chwytach (zaliczone akordy)."""
        self.chords_completed.clear()
        self.save()

    def set_setting(self, key: str, value) -> None:
        self.settings[key] = value
        self.save()

    def add_session(self, s: Session) -> None:
        self.sessions.append(s)
        self.save()

    # ------------------------------------------------------------ statystyki
    def sessions_for(self, item_id: str | None = None, kind: str | None = None) -> list[Session]:
        """Sesje liczone do wyników (bez wyzerowanych)."""
        return [s for s in self.sessions if not s.wyzerowana
                and (item_id is None or s.item_id == item_id) and (kind is None or s.kind == kind)]

    def reset_results(self, kinds: tuple[str, ...]) -> int:
        """Wyzeruj wyniki (piosenki: "piosenka", "bicie"; ćwiczenia: "zmiany", "metronom").
        Sesje zostają w pliku (czas ćwiczeń i seria dni w Postępach się nie zmieniają),
        ale nie liczą się już do rekordów, ptaszków i ostatnich wyników."""
        n = 0
        for s in self.sessions:
            if s.kind in kinds and not s.wyzerowana:
                s.wyzerowana = True
                n += 1
        if n:
            self.save()
        return n

    def has_results(self, kinds: tuple[str, ...]) -> bool:
        return any(s.kind in kinds and not s.wyzerowana for s in self.sessions)

    def best_avg(self, item_id: str, kind: str = "zmiany") -> float | None:
        vals = [s.avg_change for s in self.sessions_for(item_id, kind) if s.avg_change]
        return min(vals) if vals else None

    def last_avg(self, item_id: str, kind: str = "zmiany") -> float | None:
        for s in reversed(self.sessions_for(item_id, kind)):
            if s.avg_change:
                return s.avg_change
        return None

    def best_change(self) -> float | None:
        """Najszybsza pojedyncza zmiana z ćwiczeń „Zmiany na czas"."""
        vals = [s.best_change for s in self.sessions_for(None, "zmiany") if s.best_change]
        return min(vals) if vals else None

    def total_time_s(self) -> float:
        return sum(s.duration_s for s in self.sessions)

    def streak_days(self, today: date | None = None) -> int:
        """Ile dni z rzędu (do dziś albo do wczoraj) była jakakolwiek sesja."""
        days = {s.day for s in self.sessions}
        today = today or date.today()
        d = today if today in days else today - timedelta(days=1)
        n = 0
        while d in days:
            n += 1
            d -= timedelta(days=1)
        return n

    def songs_finished(self) -> int:
        return len({s.item_id for s in self.sessions
                    if s.kind in ("piosenka", "bicie") and not s.wyzerowana})

    def best_bpm(self, item_id: str) -> int | None:
        vals = [s.bpm for s in self.sessions_for(item_id, "metronom")
                if s.bpm and s.accuracy >= 0.75]
        return max(vals) if vals else None


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


SONG_KINDS = ("piosenka", "bicie")          # wyniki piosenek
DRILL_KINDS = ("zmiany", "metronom")        # wyniki ćwiczeń (przejścia chwytów)
