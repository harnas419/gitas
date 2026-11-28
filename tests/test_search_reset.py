"""Test wyszukiwarki chwytów (lupa), resetów wyników i własnych przejść w Ćwiczeniach –
klikanie i pisanie jak użytkownik (bez okna i bez mikrofonu, dane w folderze tymczasowym).

Uruchom:  uv run python tests/test_search_reset.py
"""

import sys
import tempfile
import time

SP = tempfile.mkdtemp()
FAILS = []
import gitara.learn_app as L
from gitara.ui import draw as D
from gitara.ui.shell import Shell, TOP
from gitara.ui import chords_view as CV, builder_view as BV, practice_view as PV, songs_view as SV
from gitara.ui import song_editor as ED, common as UIC
from gitara.audio import AudioState
from gitara.tuner import Tuner
from gitara.progress import Progress, Session, now_iso
from gitara.metronome import Metronome
from gitara.player import Player
from gitara.practice import EXERCISES
from gitara.chords_db import CHORDS
D.set_scale(2.0)
answers = []
L.ask_text = lambda title, msg, default="", **k: answers.pop(0) if answers else default
a = L.parse_args(["--data", f"{SP}/p_all.json", "--section", "1"])
p = Progress(a.data)
p.add_session(Session("zmiany", "em-g", "Em ↔ G", now_iso(), 30, [1.2, 0.9], 2, 2))
p.add_session(Session("bicie", L.SONGS[0].id, "x", now_iso(), 60, [], 8, 10, 80))
app = L.App(a, p, Metronome(), Player()); app.popup_changed -= 5
app.set_level(3)                      # tryb Pro: wyszukiwanie po wszystkich 73 chwytach
shell, tuner, st = Shell(), Tuner(), AudioState(ready=True)
def c(r):
    x0, y0, x1, y1 = r; app.click(shell, (x0 + x1) / 2, (y0 + y1) / 2 + TOP)
def typ(text):
    for ch in text: app.on_key(ord(ch))
def shot(name):
    fb = app.tick(time.monotonic(), st, False, tuner)
    app.render(shell, st, fb, tuner, [])      # rysowanie nie może się wywrócić


def ok(cond, msg):
    print(("  OK  " if cond else "  ZLE ") + msg)
    if not cond:
        FAILS.append(msg)
# --- Chwyty: lupa
app.go_section(0); shot("n_chwyty")
c(CV.SEARCH_BTN); typ("fis"); shot("n_chwyty_search")
ok(app.chord_search == "fis", f"pole: {app.chord_search!r}")
app.on_key(13); ok(CHORDS[app.chord].name == "F#", f"Enter → {CHORDS[app.chord].name}")
app.on_key(ord("1")); ok(app.section == 0 and app.chord_search == "fis1", "cyfra trafia do pola, nie zmienia zakładki")
app.on_key(8); app.on_key(27); ok(app.chord_search is None, "Esc zamyka lupę")
typ("2"); ok(app.section == 1, "po zamknięciu skróty znowu działają")
# --- Własne: lupa + Enter dodaje
app.go_section(3); app.bm.list_tab = 0
c(BV.SEARCH_BTN); typ("sus"); n0 = len(app.bm.steps); app.on_key(13)
ok(len(app.bm.steps) == n0 + 1, f"Własne: Enter dodał {app.bm.steps[-1]}"); shot("n_wlasne_search")
app.on_key(27)
# --- Ćwiczenia: reset + filtr z lupą + własne przejście
app.go_section(1); app.pm.ex_idx = 0; app.reroll_random(); shot("n_cw_base")
c(UIC.RESET_LINK); ok(app.pm.reset_pending, "1. klik: wyzerować?"); shot("n_cw_reset_pending")
c(UIC.RESET_LINK); ok(not p.has_results(("zmiany", "metronom")), "2. klik: wyniki ćwiczeń wyzerowane")
ok(len(p.sessions) == 2, "sesje zostały w pliku (czas ćwiczeń w Postępach)")
c(PV.F_SEARCH_BTN); typ("am"); shot("n_cw_filter_search")
names = [n for n, _ in PV.chip_rects(0, app.pm.search)]; ok(names[:2] == ["Am", "Am7"], f"filtr: {names[:5]}")
app.on_key(27)
c(PV.BTN_NEW_TR); ok(app.pm.edit is not None, "edytor przejścia otwarty")
chips = dict(PV.tr_chip_rects(app.pm.edit)); c(chips["C"]); c(chips["G"]); c(chips["Am"])
c(PV.TR_SEARCH_BTN); typ("fma"); app.on_key(13)
ok(app.pm.edit.chords == ["C", "G", "Am", "Fmaj7"], f"przejście: {app.pm.edit.chords}")
shot("n_cw_editor")
c(dict(PV.tr_chip_rects(app.pm.edit)).get("Fmaj7", (0, 0, 0, 0)))
ok("Najwyżej" in app.pm.edit.note, f"5. chwyt odrzucony: {app.pm.edit.note}")
app.on_key(27)                        # zamyka lupę
c(PV.tr_slot_rects()[3]); app.pm.edit.search = None
c(dict(PV.tr_chip_rects(app.pm.edit))["F (łatwy)"])
c(PV.TR_SAVE)
ex = EXERCISES[app.pm.ex_idx]
ok(ex.title == "C → G → Am → F" and app.pm.edit is None, f"zapisane: {ex.title} ({ex.id})")
shot("n_cw_saved")
app2 = L.App(a, Progress(a.data), Metronome(), Player())
ok(any(e.id == ex.id for e in EXERCISES), "po ponownym uruchomieniu przejście jest na liście")
# podobne chwyty odrzucone
c(PV.BTN_NEW_TR); ch = dict(PV.tr_chip_rects(app.pm.edit)); c(ch["A"]); c(ch["A7"]); c(PV.TR_SAVE)
ok(app.pm.edit is not None and "prawie tak samo" in app.pm.edit.note, f"A + A7: {app.pm.edit.note}")
shot("n_cw_editor_warn"); c(PV.TR_CANCEL)
# usuń (2 kliknięcia)
i = app.pm.ex_idx; ry = PV.LIST_TOP + i * PV.ROW_H - app.pm.scroll
c(PV._ex_del_rect(ry)); shot("n_cw_delete_pending"); c(PV._ex_del_rect(ry))
ok(not any(e.id == ex.id for e in EXERCISES), "usunięte po 2 kliknięciach")
# --- Piosenki: wyzeruj zagrane
app.go_section(2); shot("n_songs_before")
c(UIC.RESET_LINK); c(UIC.RESET_LINK)
ok(not SV.played_ids(p), "piosenki: zagrane wyzerowane")
# --- edytor piosenki: lupa w palecie
answers[:] = ["Test lupy"]; c(SV.BTN_BUILD)
c(ED.PAL_SEARCH_BTN); typ("hm7"); app.on_key(13)
part = app.sm.edit.parts[app.sm.edit.sel_part or 0]
ok("Hm7" in part["chwyty"] or "Hm7b5" in part["chwyty"], f"paleta: {part['chwyty']}")
shot("n_editor_pal_search")

print("WYNIK:", "wszystko OK" if not FAILS else f"{len(FAILS)} błędów")
sys.exit(1 if FAILS else 0)
