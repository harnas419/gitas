"""Ocena: czy zagrany akord brzmi jak wybrany chwyt – i co poprawić.

Porównujemy chromagram (12 dźwięków) z dźwiękami, które daje dany chwyt:
- brakujący dźwięk → któraś struna jest stłumiona albo za słabo dociśnięta,
- obcy, mocny dźwięk → grasz strunę, której nie powinno się grać, albo palec stoi na złym progu.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

import numpy as np

from .audio import AudioState
from .chords_db import ChordShape, string_name
from .theory import NOTE_NAMES, QUALITY_FAMILY, TEMPLATES_BY_NAME, hz_to_note, pl

GOOD_SCORE = 0.85
MISSING_LEVEL = 0.22    # dźwięk akordu słabszy niż 22% najmocniejszego = „brakuje"
EXTRA_LEVEL = 0.60      # dźwięk spoza akordu mocniejszy niż 60% = „obcy dźwięk"


@dataclass
class Feedback:
    state: str                      # "quiet" | "single" | "good" | "almost" | "wrong"
    title: str
    hints: list[str] = field(default_factory=list)
    score: float = 0.0              # podobieństwo do wybranego akordu (0..1)
    heard: str | None = None        # co program rozpoznał
    missing: list[int] = field(default_factory=list)
    extra: list[int] = field(default_factory=list)


def target_score(chroma: np.ndarray, shape: ChordShape) -> float:
    """Podobieństwo do akordu – liczone tylko z dźwięków, które chwyt naprawdę zawiera
    (np. C7 i Hm7b5 grane bez kwinty nie tracą punktów za brak kwinty)."""
    v = _shape_vector(shape)
    n = float(np.linalg.norm(chroma))
    return float(np.dot(chroma, v) / n) if n > 1e-9 else 0.0


_VEC_CACHE: dict[str, np.ndarray] = {}


def _shape_vector(shape: ChordShape) -> np.ndarray:
    v = _VEC_CACHE.get(shape.name)
    if v is None:
        v = TEMPLATES_BY_NAME[shape.template].vector.copy()
        mask = np.zeros(12, dtype=bool)
        mask[list(shape.pitch_classes())] = True
        v[~mask] = 0.0
        v /= np.linalg.norm(v)
        if TEMPLATES_BY_NAME[shape.template].quality not in LENIENT_QUALITIES:
            # bogatsze akordy: dźwięk grany na dwóch strunach brzmi mocniej – uwzględnij to
            counts = np.zeros(12, dtype=np.float32)
            for _, m in shape.played_midi():
                counts[m % 12] += 1.0
            counts /= np.linalg.norm(counts)
            v = 0.5 * v + 0.5 * counts
            v /= np.linalg.norm(v)
        _VEC_CACHE[shape.name] = v
    return v


def evaluate(shape: ChordShape, st: AudioState, fresh: bool) -> Feedback:
    return _evaluate(shape, st, fresh)


def _evaluate(shape: ChordShape, st: AudioState, fresh: bool) -> Feedback:
    if not fresh or not st.ready:
        return Feedback("quiet", f"Złap chwyt {shape.name} i uderz w struny")

    c = np.asarray(st.chroma, dtype=np.float32)
    if c.max() <= 0:
        return Feedback("quiet", f"Złap chwyt {shape.name} i uderz w struny")

    single_recent = time.monotonic() - st.last_single_at < 1.0 and st.chord is None
    if st.tuner_freq is not None or single_recent:
        note = hz_to_note(st.tuner_freq)[0] if st.tuner_freq else (st.note or "")
        return Feedback("single", f"Słyszę pojedynczy dźwięk {pl(note)}".strip(),
                        ["Żeby ocenić akord, uderz naraz wszystkie grane struny chwytu. "
                         "Pojedyncze struny sprawdzisz w stroiku (przycisk Stroik albo klawisz T)."])

    pcs = shape.pitch_classes()
    score = target_score(c, shape)
    heard = pl(st.chord) if st.chord else None
    missing = [pc for pc in sorted(pcs) if c[pc] < need_level(shape, pc)]
    extra = [pc for pc in range(12) if pc not in pcs and c[pc] > EXTRA_LEVEL]

    hints: list[str] = []
    for pc in missing:
        where = ", ".join(_string_desc(shape, i) for i in shape.strings_for_pc(pc))
        hints.append(f"Słabo słychać {pl(NOTE_NAMES[pc])} ({where}) – "
                     f"pewnie stłumiona albo za słabo dociśnięta.")
    for pc in extra:
        hints.append(f"Słychać obcy dźwięk {pl(NOTE_NAMES[pc])} – sprawdź, czy nie grasz struny "
                     f"oznaczonej X i czy palce stoją na właściwych progach.")

    same_chord = st.chord is not None and same_notes(st.chord, shape.template)
    if score >= GOOD_SCORE and not missing and (same_chord or st.chord is None or not extra):
        return Feedback("good", f"Brzmi dobrze! To jest {shape.name}", [], score, heard)

    if (st.chord is not None and not same_chord and st.chord_score > score + 0.05
            and score < GOOD_SCORE):
        return Feedback("wrong", f"Słyszę raczej {heard} – to nie {shape.name}",
                        hints[:2] or ["Sprawdź na diagramie, na których strunach i progach "
                                      "mają stać palce."], score, heard, missing, extra)

    return Feedback("almost", f"Prawie {shape.name} – popraw:", hints[:2] or
                    ["Uderz pewniej we wszystkie grane struny."], score, heard, missing, extra)


def _string_desc(shape: ChordShape, idx: int) -> str:
    return f"{string_name(idx)} {shape.describe_string(idx)}"


def is_hit(shape: ChordShape, st: AudioState) -> bool:
    """Szybki test do ćwiczeń i piosenek: czy TERAZ słychać ten akord.
    Luźniejszy niż pełna ocena (liczy się szybka reakcja), ale wymaga, żeby to był
    najlepiej pasujący akord i żeby nie był to pojedynczy dźwięk."""
    if not st.active or not st.ready or st.tuner_freq is not None:
        return False
    c = np.asarray(st.chroma, dtype=np.float32)
    if c.max() <= 0:
        return False
    score = target_score(c, shape)
    quality = TEMPLATES_BY_NAME[shape.template].quality
    if quality not in LENIENT_QUALITIES:
        # bogatsze akordy (sus, maj7, 6, dim…): sam „podobny" akord nie wystarczy –
        # muszą brzmieć wszystkie dźwięki chwytu
        return score >= GOOD_SCORE and _clean(shape, c)
    best = st.candidates[0].name if st.candidates else None
    best_ok = best is not None and (same_notes(best, shape.template) or (
        TEMPLATES_BY_NAME[best].root == TEMPLATES_BY_NAME[shape.template].root
        and _same_family(best, shape.template)))
    return score >= 0.9 or (score >= 0.8 and best_ok)


# Przy tych akordach szybka ocena jest łagodna (C ≈ C7, Am ≈ Am7) – tak jak od początku.
LENIENT_QUALITIES = {"", "m", "7", "m7"}


OVERTONE_NOTE_LEVEL = 0.33   # dźwięk bogatego akordu, który bywa też alikwotem (H w Cmaj7 to
                             # 3. harmoniczna E) – musi brzmieć wyraźniej, żeby się liczył


def need_level(shape: ChordShape, pc: int) -> float:
    """Jak głośny musi być dźwięk chwytu, żeby nie był „brakujący"."""
    if TEMPLATES_BY_NAME[shape.template].quality in LENIENT_QUALITIES | {"aug"}:
        return MISSING_LEVEL             # w zwiększonym każdy dźwięk jest tercją innego
    others = shape.pitch_classes() - {pc}
    if any((pc - iv) % 12 in others for iv in (7, 4)):     # 3. albo 5. harmoniczna innego
        return OVERTONE_NOTE_LEVEL
    return MISSING_LEVEL


def _clean(shape: ChordShape, c: np.ndarray) -> bool:
    c = c / (c.max() + 1e-9)
    pcs = shape.pitch_classes()
    return (all(c[p] >= need_level(shape, p) for p in pcs)
            and not any(c[p] > EXTRA_LEVEL for p in range(12) if p not in pcs))


def _same_family(a: str, b: str) -> bool:
    """C i C7, Am i Am7 traktujemy jak ten sam akord (alikwoty potrafią „dodać" septymę)."""
    qa, qb = TEMPLATES_BY_NAME[a].quality, TEMPLATES_BY_NAME[b].quality
    return QUALITY_FAMILY.get(qa, qa) == QUALITY_FAMILY.get(qb, qb)


def template_pcs(name: str) -> frozenset:
    t = TEMPLATES_BY_NAME[name]
    return frozenset(i for i in range(12) if t.vector[i] > 0)


def same_notes(a: str, b: str) -> bool:
    """Te same dźwięki pod inną nazwą (np. Asus2 = Esus4, G6 = Em7, C6 = Am7)."""
    return a == b or template_pcs(a) == template_pcs(b)


# ---------------------------------------------------------------- jedno uderzenie = jedna ocena
_RANK = {"single": 0, "wrong": 1, "almost": 2, "good": 3}
SETTLE_S = 0.2               # tuż po uderzeniu w oknie analizy jest jeszcze poprzedni dźwięk
DECIDE_S = 1.5               # ocenę uderzenia ustalamy w tym czasie; potem już się nie zmienia
HOLD_AFTER_SOUND_S = 3.0     # tyle po wybrzmieniu nadal widać ocenę ostatniego uderzenia


class StrumJudge:
    """Ocena całego uderzenia zamiast „co klatkę".

    Gdy akord wybrzmiewa, cienkie struny cichną szybciej niż grube – chromagram się zmienia
    i surowa ocena potrafi przeskoczyć z „dobrze" na „prawie", „źle" albo „pojedynczy dźwięk",
    choć nic nie robisz. Dlatego:
      - przez pierwsze ~0,2 s po uderzeniu czekamy (w analizie jest jeszcze poprzedni dźwięk),
      - do ~1,5 s po uderzeniu zapamiętujemy NAJLEPSZĄ ocenę (dobrze > prawie > źle);
        „pojedynczy dźwięk" wygrywa tylko, gdy słychać go wyraźnie (kilka analiz z rzędu),
      - potem ocena jest zamrożona aż do następnego uderzenia albo zmiany chwytu,
      - po wybrzmieniu wynik wisi jeszcze kilka sekund i znika."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self._shape: str | None = None
        self._onset = -1.0
        self._best: Feedback | None = None
        self._last: Feedback | None = None
        self._singles = 0

    def update(self, shape: ChordShape, st: AudioState, fresh: bool, now: float,
               echo_after: float | None = None) -> Feedback:
        """echo_after: kiedy aplikacja zagrała swój dźwięk („dzyń") – uderzenie wykryte
        zaraz potem to echo dzwonka, a nie nowe uderzenie w struny."""
        raw = evaluate(shape, st, fresh)
        if shape.name != self._shape:
            self.reset()
            self._shape = shape.name
        echo = echo_after is not None and 0 <= st.onset_at - echo_after < 0.6
        if st.onset_at != self._onset and not echo:     # nowe uderzenie
            self._onset, self._best, self._singles = st.onset_at, None, 0

        if raw.state == "quiet":
            if self._best is not None and now - st.last_sound_at < HOLD_AFTER_SOUND_S:
                return self._best
            self._best = self._last = None
            return raw
        if st.onset_at <= 0:                           # nie wiemy, kiedy uderzono – jak dawniej
            self._last = raw
            return raw

        t = now - self._onset                          # od uderzenia w struny (nie od „dzyń")
        self._singles = self._singles + 1 if raw.state == "single" else 0
        if t < SETTLE_S:
            return self._last if self._last is not None else raw
        best = self._best
        if best is None:
            best = raw
        elif t <= DECIDE_S:
            if raw.state == "single":
                if self._singles >= 2:
                    best = raw                         # wyraźnie jedna struna
            elif best.state == "single" or _RANK[raw.state] > _RANK[best.state]:
                best = raw                             # lepsza ocena tego samego uderzenia
            elif raw.state == best.state and raw.state != "good":
                best = raw                             # ta sama ocena – świeższe podpowiedzi
        self._best = self._last = best
        return best


# ---------------------------------------------------------------- automatyczne rozpoznawanie
AUTO_MIN_SCORE = 0.80        # tak pewny musi być rozpoznany akord
AUTO_CONFIRM = 2             # tyle analiz z rzędu z tym samym akordem = pokazujemy go
AUTO_WINDOW_S = 1.5          # bierzemy pod uwagę tylko świeże uderzenie (nie wybrzmiewanie)
AUTO_SETTLE_S = 0.35         # tyle po uderzeniu czekamy – pojedyncza struna zdąży się „zdradzić”
EXT_LEVEL = 0.30             # tak głośny (wzgl. najgłośniejszego) musi być dodatkowy dźwięk,
                             # żeby zamiast G pokazać np. G6 (alikwoty dają zwykle ~0,2)
RICH_QUALITIES = {"add9", "6", "m6", "7sus4", "9", "m7b5", "dim7"}
OVERTONES = (7, 4, 10)       # 3., 5. i 7. harmoniczna: kwinta, tercja wielka, septyma wyżej


def _maybe_overtone(pc: int, base: frozenset) -> bool:
    """Czy ten dźwięk może być tylko alikwotem dźwięków akordu (np. H w akordzie C
    to 3. harmoniczna E) – wtedy nie dowodzi bogatszego akordu."""
    return any((pc - iv) % 12 in base for iv in OVERTONES)


def _simplify(tpl: str, c: np.ndarray, known: set) -> str:
    """Bogaty akord, którego „dodatkowe" dźwięki są słabe albo mogą być alikwotami
    → prostszy akord z bazy (np. E9, w którym F# to tylko alikwot struny H → E7)."""
    if TEMPLATES_BY_NAME[tpl].quality not in RICH_QUALITIES:
        return tpl                       # dur/moll/7/m7/maj7 rozpoznajemy jak dotąd
    full, root = template_pcs(tpl), TEMPLATES_BY_NAME[tpl].root
    best, best_key = tpl, None
    for name in known:
        pcs = template_pcs(name)
        if not pcs < full or len(pcs) < 3:
            continue
        if not all(c[p] < EXT_LEVEL or _maybe_overtone(p, pcs) for p in full - pcs):
            continue
        key = (len(pcs), int(TEMPLATES_BY_NAME[name].root == root),
               float(sum(c[p] for p in pcs)))
        if best_key is None or key > best_key:
            best, best_key = name, key
    return best


def refine_template(tpl: str, chroma) -> str:
    """Rozpoznawanie lekko faworyzuje proste akordy (G zamiast G6). Jeśli dodatkowe
    dźwięki bogatszego akordu z bazy wyraźnie brzmią i nie mogą być alikwotami –
    wybierz ten bogatszy (np. Em + wyraźne C = Cmaj7)."""
    from .chords_db import visible_chords

    CHORDS = visible_chords()          # tylko chwyty z wybranego trybu („Poziom")

    if tpl not in TEMPLATES_BY_NAME or chroma is None:
        return tpl
    c = np.asarray(chroma, dtype=np.float32)
    if c.max() <= 0:
        return tpl
    c = c / c.max()
    tpl = _simplify(tpl, c, {ch.template for ch in CHORDS})
    base, root = template_pcs(tpl), TEMPLATES_BY_NAME[tpl].root
    best, best_key = tpl, (len(base), 1, 0.0)
    for name in {ch.template for ch in CHORDS}:
        pcs = template_pcs(name)
        if not base < pcs or any(c[p] < EXT_LEVEL or _maybe_overtone(p, base)
                                 for p in pcs - base):
            continue
        key = (len(pcs), int(TEMPLATES_BY_NAME[name].root == root),
               float(sum(c[p] for p in pcs)))
        if key > best_key:
            best, best_key = name, key
    return best


def shape_for_template(tpl: str, prefer: str | None = None) -> str | None:
    """Rozpoznany akord (szablon, np. "Am7") → chwyt z bazy (np. "Am"), albo None."""
    from .chords_db import visible_chords

    CHORDS = visible_chords()          # tylko chwyty z wybranego trybu („Poziom")

    if tpl not in TEMPLATES_BY_NAME:
        return None
    from .chords_db import CHORDS_BY_NAME

    if prefer in CHORDS_BY_NAME and same_notes(CHORDS_BY_NAME[prefer].template, tpl):
        return prefer                    # ten sam akord pod inną nazwą – nie przeskakuj
    exact = [c.name for c in CHORDS if c.template == tpl]
    if exact:
        return exact[0]
    alias = [c.name for c in CHORDS if same_notes(c.template, tpl)]
    if alias:
        return alias[0]
    root = TEMPLATES_BY_NAME[tpl].root
    fam = [c for c in CHORDS if TEMPLATES_BY_NAME[c.template].root == root
           and _same_family(c.template, tpl)]
    if not fam:
        return None
    fam.sort(key=lambda c: TEMPLATES_BY_NAME[c.template].quality not in ("", "m"))  # trójdźwięk
    return fam[0].name


class AutoChord:
    """Zgaduje, jaki chwyt trzymasz: słucha świeżych uderzeń i gdy kilka analiz z rzędu
    wskazuje ten sam akord, przełącza widok na ten chwyt. Wybrzmiewanie i pojedyncze
    struny nie zmieniają wyniku."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.current: str | None = None       # pokazywany chwyt (nazwa z bazy)
        self.unknown: str | None = None       # słyszę akord, którego nie ma w bazie
        self._cand: str | None = None
        self._n = 0

    def update(self, st: AudioState, now: float) -> bool:
        """Wołaj po każdej nowej analizie. Zwraca True, gdy zmienił się rozpoznany chwyt."""
        age = now - st.onset_at
        fresh = st.onset_at <= 0 or AUTO_SETTLE_S <= age <= AUTO_WINDOW_S
        # pojedyncza struna od ostatniego uderzenia = to nie akord (alikwoty jednej struny
        # brzmią jak trójdźwięk, a „pojedynczość" widać dopiero po chwili)
        single = st.tuner_freq is not None or (st.onset_at > 0 and st.last_single_at >= st.onset_at)
        # akord: wynik stabilny, a gdy go nie ma – najlepsze dopasowanie (analiza czasem
        # chowa akord, w którym jeden dźwięk mocno dominuje, np. A z głośną struną A)
        tpl, score = st.chord, st.chord_score
        if tpl is None and st.candidates:
            tpl, score = st.candidates[0].name, st.candidates[0].score
        if not st.active or tpl is None or single or not fresh or score < AUTO_MIN_SCORE:
            self._n = 0
            return False
        name = shape_for_template(refine_template(tpl, st.chroma), prefer=self.current)
        if name is None:
            self.unknown = tpl
            self._n = 0
            return False
        self.unknown = None
        if name == self._cand:
            self._n += 1
        else:
            self._cand, self._n = name, 1
        if self._n >= AUTO_CONFIRM and name != self.current:
            self.current = name
            return True
        return False
