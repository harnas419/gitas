"""Baza chwytów gitarowych.

Zapis chwytu: lista 6 wartości od NAJGRUBSZEJ struny (E, nr 6) do NAJCIEŃSZEJ (e, nr 1):
  frets   – próg (0 = pusta struna, None = nie grać tej struny)
  fingers – palec (0 = żaden, 1 wskazujący, 2 środkowy, 3 serdeczny, 4 mały)
  barre   – (próg, od indeksu struny, do indeksu struny) dla chwytów barré
"""

from __future__ import annotations

from dataclasses import dataclass

from .theory import NOTE_NAMES, TEMPLATES_BY_NAME, pl

# Strój standardowy (MIDI), od grubej E do cienkiej e
OPEN_STRINGS = [40, 45, 50, 55, 59, 64]
STRING_LABELS = ["E", "A", "D", "G", "H", "e"]   # polskie nazwy strun (H = ang. B)


def string_number(idx: int) -> int:
    """Indeks w liście (0 = gruba E) → numer struny gitarowej (6 = gruba E, 1 = cienka e)."""
    return 6 - idx


def string_name(idx: int) -> str:
    return f"struna {string_number(idx)} ({STRING_LABELS[idx]})"


FINGER_NAMES = {1: "wskazujący", 2: "środkowy", 3: "serdeczny", 4: "mały"}


@dataclass(frozen=True)
class ChordShape:
    name: str                       # nazwa wyświetlana, np. "Am", "Hm", "F (łatwy)"
    template: str                   # nazwa szablonu do rozpoznawania dźwięku, np. "Am", "Bm"
    frets: tuple
    fingers: tuple
    barre: tuple | None = None      # (próg, od_struny_idx, do_struny_idx)
    tip: str = ""
    level: int = 0                  # 0 podstawowe, 1 średniozaawansowane, 2 profesjonalne

    def played_midi(self) -> list[tuple[int, int]]:
        """[(indeks struny, nuta MIDI)] dla granych strun."""
        return [(i, OPEN_STRINGS[i] + f) for i, f in enumerate(self.frets) if f is not None]

    def pitch_classes(self) -> set[int]:
        return {m % 12 for _, m in self.played_midi()}

    def strings_for_pc(self, pc: int) -> list[int]:
        return [i for i, m in self.played_midi() if m % 12 == pc]

    def chord_note_names(self) -> list[str]:
        t = TEMPLATES_BY_NAME[self.template]
        from .theory import CHORD_QUALITIES
        return [pl(NOTE_NAMES[(t.root + iv) % 12]) for iv in CHORD_QUALITIES[t.quality]["intervals"]]

    def describe_string(self, idx: int) -> str:
        f = self.frets[idx]
        if f is None:
            return "nie grać"
        if f == 0:
            return "pusta"
        return f"próg {f}"

    def instructions(self) -> list[tuple[int, str]]:
        """Lista (palec, opis) do wyświetlenia obok diagramu. Palec 0 = linia bez kropki."""
        out: list[tuple[int, str]] = []
        if self.barre:
            fret, a, b = self.barre
            out.append((1, f"wskazujący – barré: połóż płasko na strunach "
                           f"{string_number(b)}–{string_number(a)}, próg {fret}"))
        for finger in (1, 2, 3, 4):
            for i, (fr, fg) in enumerate(zip(self.frets, self.fingers)):
                if fg != finger or fr in (None, 0):
                    continue
                if self.barre and finger == 1 and fr == self.barre[0]:
                    continue  # już opisane jako barré
                out.append((finger, f"{FINGER_NAMES[finger]} → {string_name(i)}, próg {fr}"))
        muted = [string_number(i) for i, f in enumerate(self.frets) if f is None]
        opened = [string_number(i) for i, f in enumerate(self.frets) if f == 0]
        if muted:
            out.append((0, "Nie graj strun: " + ", ".join(map(str, muted)) + " (X)"))
        if opened:
            out.append((0, "Puste struny: " + ", ".join(map(str, opened)) + " (O)"))
        return out


LEVELS = ("Podstawowe", "Średniozaawansowane", "Profesjonalne")


def _c(name: str, template: str, frets: str, fingers: str, barre: tuple | None = None,
       tip: str = "", level: int = 0) -> ChordShape:
    """Zapis jak w śpiewniku: frets "x32010" (od grubej E), fingers "032010"."""
    fr = tuple(None if ch == "x" else int(ch) for ch in frets)
    fg = tuple(0 if ch in "x0" else int(ch) for ch in fingers)
    assert len(fr) == 6 and len(fg) == 6, name
    return ChordShape(name, template, fr, fg, barre, tip, level)


P, S, Z = 0, 1, 2   # poziomy: podstawowe, średniozaawansowane, profesjonalne

CHORDS: list[ChordShape] = [
    # ------------------------------------------------------------------ podstawowe
    _c("C", "C", "x32010", "x32010",
       tip="Uderzaj od struny 5 (A) w dół – grubej E nie graj."),
    _c("G", "G", "320003", "210003",
       tip="Grają wszystkie struny. Palce stawiaj na czubkach, żeby nie tłumić pustych strun."),
    _c("D", "D", "xx0232", "xx0132",
       tip="Uderzaj tylko 4 najcieńsze struny (od D w dół)."),
    _c("A", "A", "x02220", "x01230",
       tip="Trzy palce w jednym rzędzie na 2. progu – ściśnij je ciasno."),
    _c("E", "E", "022100", "023100",
       tip="Grają wszystkie struny – mocne, pełne brzmienie."),
    _c("Am", "Am", "x02210", "x02310",
       tip="Kształt jak E, tylko przesunięty o jedną strunę w dół."),
    _c("Em", "Em", "022000", "023000",
       tip="Najłatwiejszy akord – tylko dwa palce."),
    _c("Dm", "Dm", "xx0231", "xx0231",
       tip="Uderzaj tylko 4 najcieńsze struny."),
    _c("F (łatwy)", "F", "xx3211", "xx3211", barre=(1, 4, 5),
       tip="Uproszczone F: wskazujący przyciska naraz dwie najcieńsze struny."),
    _c("A7", "A7", "x02020", "x02030",
       tip="Jak A, ale struna 3 (G) zostaje pusta."),
    _c("D7", "D7", "xx0212", "xx0213",
       tip="Uderzaj tylko 4 najcieńsze struny."),
    _c("E7", "E7", "020100", "020100",
       tip="Jak E, ale struna 4 (D) zostaje pusta."),
    _c("G7", "G7", "320001", "320001",
       tip="Uwaga: inne palce niż w G – palec 1 na cienkiej e."),
    _c("C7", "C7", "x32310", "x32410",
       tip="Jak C plus mały palec na strunie 3 (G), próg 3."),
    _c("H7", "B7", "x21202", "x21304",
       tip="Cztery palce – częsty akord w tonacji E i e-moll. Grubej E nie graj."),
    _c("Em7", "Em7", "022030", "012030",
       tip="Jak Em plus serdeczny na strunie 2 (H), próg 3 – miękkie, ciepłe brzmienie."),
    _c("Am7", "Am7", "x02010", "x02010",
       tip="Jak Am, ale struna 3 (G) zostaje pusta."),
    _c("Cmaj7", "Cmaj7", "x32000", "x32000",
       tip="Jak C bez palca wskazującego – struna 2 (H) gra pusta."),
    _c("Fmaj7", "Fmaj7", "xx3210", "xx3210",
       tip="Łatwiejszy kuzyn F: bez barré, cienka e gra pusta."),
    _c("Asus2", "Asus2", "x02200", "x01200",
       tip="Jak A bez palca na strunie 2 (H) – jasne, „zawieszone” brzmienie."),
    _c("Asus4", "Asus4", "x02230", "x01230",
       tip="Jak A, ale na strunie 2 (H) próg 3. Często grane na zmianę z A."),
    _c("Dsus2", "Dsus2", "xx0230", "xx0130",
       tip="Jak D, ale cienka e gra pusta."),
    _c("Dsus4", "Dsus4", "xx0233", "xx0134",
       tip="Jak D, ale cienka e na 3. progu (mały palec). Ładnie przeplata się z D."),
    _c("Esus4", "Esus4", "022200", "023400",
       tip="Jak E, ale na strunie 3 (G) próg 2. Grają wszystkie struny."),
    _c("Cadd9", "Cadd9", "x32033", "x21034",
       tip="Dwa palce na 3. progu cienkich strun – brzmi świetnie przy zmianie z G."),
    # ------------------------------------------------------------------ średniozaawansowane
    _c("F", "F", "133211", "134211", barre=(1, 0, 5), level=S,
       tip="Pełne barré – trudne na początku. Kciuk za gryfem, palec 1 lekko na boku."),
    _c("Hm", "Bm", "x24432", "x13421", barre=(2, 1, 5), level=S,
       tip="Barré na 2. progu od struny 5. Gruba E nie gra."),
    _c("H", "B", "x24442", "x12341", barre=(2, 1, 5), level=S,
       tip="Barré na 2. progu od struny 5, trzy palce w rzędzie na 4. progu."),
    _c("B", "A#", "x13331", "x12341", barre=(1, 1, 5), level=S,
       tip="Polskie B (ang. B♭). Kształt jak H, tylko o jeden próg niżej."),
    _c("Fm", "Fm", "133111", "134111", barre=(1, 0, 5), level=S,
       tip="Jak F, ale bez środkowego palca – struna 3 gra z barré."),
    _c("Gm", "Gm", "355333", "134111", barre=(3, 0, 5), level=S,
       tip="Kształt Fm przesunięty na 3. próg."),
    _c("Cm", "Cm", "x35543", "x13421", barre=(3, 1, 5), level=S,
       tip="Kształt Hm przesunięty na 3. próg. Gruba E nie gra."),
    _c("F#m", "F#m", "244222", "134111", barre=(2, 0, 5), level=S,
       tip="Fis-moll: kształt Fm na 2. progu."),
    _c("F#", "F#", "244322", "134211", barre=(2, 0, 5), level=S,
       tip="Fis-dur: kształt F przesunięty na 2. próg."),
    _c("C#m", "C#m", "x46654", "x13421", barre=(4, 1, 5), level=S,
       tip="Cis-moll: kształt Hm na 4. progu. Częsty w tonacji E i A."),
    _c("Dm7", "Dm7", "xx0211", "xx0211", barre=(1, 4, 5), level=S,
       tip="Wskazujący płasko na dwóch cienkich strunach, środkowy na strunie 3."),
    _c("Hm7", "Bm7", "x20202", "x10203", level=S,
       tip="Bez barré: trzy palce na 2. progu, co druga struna pusta."),
    _c("Dmaj7", "Dmaj7", "xx0222", "xx0111", barre=(2, 3, 5), level=S,
       tip="Wskazujący płasko na trzech cienkich strunach, 2. próg."),
    _c("Amaj7", "Amaj7", "x02120", "x02130",
       level=S, tip="Jak A, ale struna 3 (G) na 1. progu."),
    _c("Emaj7", "Emaj7", "021100", "031200", level=S,
       tip="Jak E, ale struna 4 (D) na 1. progu."),
    _c("Gmaj7", "Gmaj7", "320002", "320001", level=S,
       tip="Jak G, ale cienka e na 2. progu (palec 1)."),
    _c("G6", "G6", "320000", "210000", level=S,
       tip="Jak G bez małego palca – cztery cienkie struny grają puste."),
    _c("A6", "A6", "x02222", "x01111", barre=(2, 2, 5), level=S,
       tip="Wskazujący płasko na czterech cienkich strunach, 2. próg."),
    _c("Gsus4", "Gsus4", "330013", "230014", level=S,
       tip="Jak G z dodanym C na strunie 2 – rozwiązuje się do G."),
    _c("Csus2", "Csus2", "x30013", "x30014", level=S,
       tip="Jak Cadd9, ale struna 4 (D) gra pusta."),
    _c("Csus4", "Csus4", "x33011", "x34011", barre=(1, 4, 5), level=S,
       tip="Jak C z małym palcem na strunie 4 (D), próg 3."),
    _c("G/H", "G", "x20003", "x10003", level=S,
       tip="G z basem H – gładkie przejście z C do Am albo z G do C."),
    _c("Am (barré)", "Am", "577555", "134111", barre=(5, 0, 5), level=S,
       tip="Am wyżej na gryfie: kształt Em z barré na 5. progu."),
    _c("A (barré)", "A", "577655", "134211", barre=(5, 0, 5), level=S,
       tip="A wyżej na gryfie: kształt E z barré na 5. progu."),
    # ------------------------------------------------------------------ profesjonalne
    _c("C#", "C#", "x46664", "x12341", barre=(4, 1, 5), level=Z,
       tip="Cis-dur: kształt H przesunięty na 4. próg."),
    _c("G#", "G#", "466544", "134211", barre=(4, 0, 5), level=Z,
       tip="Gis-dur (As): kształt F na 4. progu."),
    _c("G#m", "G#m", "466444", "134111", barre=(4, 0, 5), level=Z,
       tip="Gis-moll: kształt Fm na 4. progu."),
    _c("C (barré)", "C", "x35553", "x12341", barre=(3, 1, 5), level=Z,
       tip="C wyżej na gryfie: kształt A z barré na 3. progu."),
    _c("D (barré)", "D", "x57775", "x12341", barre=(5, 1, 5), level=Z,
       tip="D wyżej na gryfie: kształt A z barré na 5. progu."),
    _c("F#7", "F#7", "242322", "131211", barre=(2, 0, 5), level=Z,
       tip="Kształt E7 z barré na 2. progu."),
    _c("F#m7", "F#m7", "242222", "131111", barre=(2, 0, 5), level=Z,
       tip="Barré na 2. progu i tylko jeden palec na strunie 5."),
    _c("Gm7", "Gm7", "353333", "131111", barre=(3, 0, 5), level=Z,
       tip="Kształt Em7 z barré na 3. progu."),
    _c("Fm7", "Fm7", "131111", "131111", barre=(1, 0, 5), level=Z,
       tip="Barré na 1. progu i jeden palec na strunie 5."),
    _c("Cm7", "Cm7", "x35343", "x13121", barre=(3, 1, 5), level=Z,
       tip="Kształt Am7 z barré na 3. progu."),
    _c("C#m7", "C#m7", "x46454", "x13121", barre=(4, 1, 5), level=Z,
       tip="Kształt Am7 z barré na 4. progu."),
    _c("Bmaj7", "A#maj7", "x13231", "x13241", barre=(1, 1, 5), level=Z,
       tip="B♭maj7 (polskie B): kształt Amaj7 z barré na 1. progu."),
    _c("E6", "E6", "022120", "023140", level=Z,
       tip="Jak E z dodanym C# na strunie 2 – brzmienie z lat 50."),
    _c("Dm6", "Dm6", "xx0201", "xx0201", level=Z,
       tip="Jak Dm, ale struna 2 (H) gra pusta – mroczne, jazzowe brzmienie."),
    _c("E9", "E9", "020132", "020143", level=Z,
       tip="Funkowy akord: jak E7 z dwoma palcami na cienkich strunach."),
    _c("A7sus4", "A7sus4", "x02030", "x01040", level=Z,
       tip="Jak A7 z kwartą D na strunie 2 – napięcie, które chce wrócić do A."),
    _c("D7sus4", "D7sus4", "xx0213", "xx0214", level=Z,
       tip="Jak D7 z G na cienkiej e – rozwiąż do D7 albo D."),
    _c("E7sus4", "E7sus4", "020200", "020300", level=Z,
       tip="Jak E7 z A na strunie 3 (G). Grają wszystkie struny."),
    _c("Hdim", "Bdim", "x2343x", "x1243x", level=Z,
       tip="Zmniejszony: cztery środkowe struny, obie E nie grają."),
    _c("Cdim", "Cdim", "x3454x", "x1243x", level=Z,
       tip="Ten sam kształt co Hdim, o próg wyżej."),
    _c("Hm7b5", "Bm7b5", "x2323x", "x1324x", level=Z,
       tip="Półzmniejszony (H ø) – w molowych przejściach do E7 i Am."),
    _c("Adim7", "Adim7", "xx1212", "xx1324", level=Z,
       tip="Zmniejszony septymowy na czterech cienkich strunach – co 3 progi brzmi tak samo."),
    _c("Caug", "Caug", "x32110", "x32110", barre=(1, 3, 4), level=Z,
       tip="Zwiększony: jak C, ale struna 3 (G) na 1. progu. Napięcie przed F albo Am."),
    _c("Eaug", "Eaug", "032110", "032110", barre=(1, 3, 4), level=Z,
       tip="Zwiększony: kształt Caug z pustą grubą E."),
]

CHORDS_BY_NAME = {c.name: c for c in CHORDS}


# ------------------------------------------------------------------ tryby (poziom gry)
# Wybierasz je w menu „Poziom" (pasek menu macOS) albo pigułką obok logo. Wszystko, co
# wymaga chwytów spoza trybu (chwyty, piosenki, ćwiczenia), jest wtedy niewidoczne.
MODES = ("Pierwsze kroki", "Początkujący", "Średni", "Pro")
MODE_DESC = ("14 chwytów potrzebnych do piosenek z listy",
             "wszystkie podstawowe chwyty",
             "podstawowe i średniozaawansowane",
             "wszystkie chwyty i piosenki")
# Pierwsze kroki: dokładnie te chwyty, których używają piosenki z listy (bez tych, które
# mają wyższy próg – Song.min_mode). Sprawdza to test test_modes.py.
FIRST_STEPS = ("C", "G", "D", "A", "E", "Am", "Em", "Dm", "F (łatwy)", "A7", "D7", "E7",
               "G7", "Hm")
_mode = [3]
_visible_cache: dict[int, frozenset] = {}


def get_mode() -> int:
    return _mode[0]


def set_mode(mode: int) -> None:
    _mode[0] = max(0, min(len(MODES) - 1, int(mode)))


def visible_names(mode: int | None = None) -> frozenset:
    """Chwyty widoczne w danym trybie (kolejne tryby zawierają poprzednie)."""
    m = get_mode() if mode is None else mode
    if m not in _visible_cache:
        names = set(FIRST_STEPS)
        for c in CHORDS:
            if m >= 3 or (m >= 1 and c.level <= m - 1):
                names.add(c.name)
        _visible_cache[m] = frozenset(names)
    return _visible_cache[m]


def is_visible(name: str, mode: int | None = None) -> bool:
    return name in visible_names(mode)


def visible_chords(mode: int | None = None) -> list[ChordShape]:
    v = visible_names(mode)
    return [c for c in CHORDS if c.name in v]


def visible_levels(mode: int | None = None) -> list[int]:
    """Poziomy (0–2), w których jest choć jeden widoczny chwyt."""
    v = visible_names(mode)
    return sorted({c.level for c in CHORDS if c.name in v})


def short_name(name: str) -> str:
    """Krótka nazwa na kafelki i pigułki: „F (łatwy)" → „F", „Am (barré)" → „Am bar."."""
    return name.replace(" (łatwy)", "").replace(" (barré)", " bar.")


def chords_in_level(level: int) -> list[ChordShape]:
    return [c for c in CHORDS if c.level == level]


def _self_check() -> None:
    """Każdy chwyt może zawierać tylko dźwięki swojego akordu (np. C7 bywa grane bez kwinty)."""
    for c in CHORDS:
        t = TEMPLATES_BY_NAME[c.template]
        expected = {i for i in range(12) if t.vector[i] > 0}
        assert c.pitch_classes() <= expected, (c.name, c.pitch_classes(), expected)
        assert t.root in c.pitch_classes(), c.name


_self_check()
