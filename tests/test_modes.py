"""Test trybów (menu „Poziom"): Pierwsze kroki / Początkujący / Średni / Pro.

Uruchom:  uv run python tests/test_modes.py
"""

import sys
import tempfile
import time

import gitara.learn_app as L
from gitara import chords_db as D
from gitara.audio import AudioState
from gitara.metronome import Metronome
from gitara.player import Player
from gitara.practice import EXERCISES
from gitara.progress import Progress
from gitara.songs import SONGS, song_visible, songs_in
from gitara.tuner import Tuner
from gitara.ui import chord_list as CL
from gitara.ui import draw as DR
from gitara.ui import practice_view as PV
from gitara.ui import song_editor as ED
from gitara.ui.shell import LEVEL_BTN, LEVEL_MENU, LEVEL_ROW_H, TOP, Shell

FAILS = []


def ok(cond, msg):
    print(("  OK  " if cond else "  ZLE ") + msg)
    if not cond:
        FAILS.append(msg)


print("Zasady trybów:")
builtin = [s for s in SONGS if not s.id.startswith("wlasna-")]
needed = set().union(*(set(s.chord_set()) for s in builtin if s.min_mode == 0))
ok(needed == set(D.FIRST_STEPS), f"Pierwsze kroki = chwyty piosenek z listy: {sorted(needed)}")
sets = [D.visible_names(m) for m in range(4)]
ok(all(sets[i] < sets[i + 1] for i in range(3)), f"tryby zawierają poprzednie {[len(x) for x in sets]}")
ok(sets[1] >= {c.name for c in D.CHORDS if c.level == 0}, "Początkujący: wszystkie podstawowe")
ok(sets[2] >= {c.name for c in D.CHORDS if c.level <= 1}, "Średni: podstawowe + średnie")
ok(len(sets[3]) == len(D.CHORDS), "Pro: wszystkie")
hidden0 = [s.title for s in builtin if not song_visible(s, 0)]
ok(hidden0 == [], f"w Pierwszych krokach widać wszystkie piosenki z listy: {hidden0 or 'tak'}")

print("Aplikacja:")
DR.set_scale(2.0)
data = tempfile.mkdtemp() + "/p.json"
a = L.parse_args(["--data", data, "--section", "1"])
app = L.App(a, Progress(a.data), Metronome(), Player())
app.popup_changed -= 5
shell, tuner, st = Shell(), Tuner(), AudioState(ready=True)
ok(D.get_mode() == 0, "nowy użytkownik zaczyna od „Pierwsze kroki”")


def frame():
    fb = app.tick(time.monotonic(), st, False, tuner)
    return app.render(shell, st, fb, tuner, [])


def click(x, y):
    app.click(shell, x, y)


for sec in range(5):                     # każda zakładka rysuje się w każdym trybie
    for m in range(4):
        app.set_level(m)
        app.go_section(sec)
        frame()
ok(True, "wszystkie zakładki rysują się w każdym trybie")

app.set_level(0)
app.go_section(0)
rows = [D.CHORDS[v].name for k, v, _, _ in CL.entries(34) if k == "row"]
ok(set(rows) == set(D.FIRST_STEPS), f"Chwyty w Pierwszych krokach: {len(rows)}")
ok(CL.search_results("cadd") == [], "lupa nie znajduje ukrytych chwytów (Cadd9)")
seen = set()
for _ in range(40):
    app.move(1)
    seen.add(D.CHORDS[app.chord].name)
ok(seen == set(D.FIRST_STEPS), "strzałki chodzą tylko po widocznych chwytach")
ok(all(PV.chip_names(0)), "pigułki filtru = widoczne chwyty")
ok(set(PV.chip_names(0)) == set(D.FIRST_STEPS), "filtr losowania: tylko Pierwsze kroki")
ok(all(D.is_visible(c) for c in app.effective_pool()), "losowanie tylko z widocznych")
ok(all(e.random or all(D.is_visible(c) for c in e.chords) for e in EXERCISES),
   "ćwiczenia tylko z widocznymi chwytami")
ok(any(SONGS[i].id == "far-from-any-road" for i in songs_in(1)),
   "Far From Any Road widoczne w Pierwszych krokach")
ok(set(c.name for c in __import__("gitara.chords_db", fromlist=["x"]).visible_chords())
   >= {n for n, _ in ED.palette_rects(0)}, "paleta edytora tylko z widocznych")

# wybór trybu pigułką obok logo
click((LEVEL_BTN[0] + LEVEL_BTN[2]) / 2, (LEVEL_BTN[1] + LEVEL_BTN[3]) / 2)
ok(app.level_menu, "klik w pigułkę rozwija listę trybów")
frame()
click((LEVEL_MENU[0] + LEVEL_MENU[2]) / 2, LEVEL_MENU[1] + 8 + 3.5 * LEVEL_ROW_H)
ok(D.get_mode() == 3 and not app.level_menu, "wybór „Pro” z listy")
app.set_level(1)
app2 = L.App(a, Progress(a.data), Metronome(), Player())
ok(D.get_mode() == 1, "tryb zapamiętany po ponownym uruchomieniu")

# chwyt wybrany w Pro, potem tryb niżej – zaznaczenie przechodzi na widoczny
app.set_level(3)
app.chord = [c.name for c in D.CHORDS].index("Hm7b5")
app.set_level(0)
ok(D.is_visible(D.CHORDS[app.chord].name), f"po zmianie trybu chwyt: {D.CHORDS[app.chord].name}")
_ = TOP
print("WYNIK:", "wszystko OK" if not FAILS else f"{len(FAILS)} błędów")
sys.exit(1 if FAILS else 0)
