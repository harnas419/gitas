"""Test zakładki „Własne": własny układ chwytów grany w pętli (bez mikrofonu).

Uruchom:  uv run python tests/test_loop.py
"""

from gitara.loop import LoopSession


def run() -> int:
    fails = 0

    def check(ok, msg):
        nonlocal fails
        fails += not ok
        print(f"  {'OK ' if ok else 'ZLE'} {msg}")

    # czekam na akord: każdy usłyszany chwyt = następny, po ostatnim wraca pierwszy
    s = LoopSession(["Em", "C", "G", "D"], mode=0)
    s.start(0.0)
    t, seen = 0.0, []
    for _ in range(9):
        seen.append(s.current())
        for _ in range(2):
            t += 0.07
            ev = s.update(t, True)
    check(seen == ["Em", "C", "G", "D", "Em", "C", "G", "D", "Em"], f"pętla: {seen}")
    check(s.loops == 2 and s.current() == "C", f"pętla nr {s.loops + 1}, teraz {s.current()}")
    for _ in range(20):                    # bez trafienia stoi w miejscu
        t += 0.07
        s.update(t, False)
    check(s.current() == "C", "bez trafienia czeka na tym samym chwycie")

    # metronom: chwyt co takt, w kółko; nietrafione takty liczone
    s = LoopSession(["Am", "F (łatwy)", "C"], mode=1, bpm=60, beats=4)
    s.start(0.0, t0=0.0)
    targets = []
    for bar in range(7):
        for b in range(4):
            tt = (4 + bar * 4 + b) * 1.0 + 0.05
            s.update(tt, bar != 3)
            if b == 0:
                targets.append(s.current())
    check(targets == ["Am", "F (łatwy)", "C", "Am", "F (łatwy)", "C", "Am"],
          f"metronom: chwyt co takt w pętli: {targets}")
    check(s.bar_hits == [True, True, True, False, True, True], f"trafione takty: {s.bar_hits}")
    # pauza: „czekam na akord" – po wznowieniu ten sam chwyt, licznik nie rusza się w pauzie
    s = LoopSession(["Em", "C", "G"], mode=0)
    s.start(0.0)
    s.update(0.1, True), s.update(0.2, True)           # Em zaliczone → C
    s.pause()
    for k in range(10):
        s.update(1 + k * 0.1, True)
    check(s.state == "paused" and s.current() == "C", f"w pauzie stoi na C: {s.current()}")
    s.resume(5.0)
    check(s.state == "running" and s.current() == "C", "wznowienie od tego samego chwytu (C)")

    # pauza z metronomem: nowe odliczanie, potem ten sam takt jeszcze raz i dalej w pętli
    s = LoopSession(["Am", "F (łatwy)", "C"], mode=1, bpm=60, beats=4)
    s.start(0.0, t0=0.0)
    for k in range(40):                                 # odliczanie 4 s + 1,5 taktu
        s.update(k * 0.25, True)
    check(s.current() == "F (łatwy)", f"przed pauzą: {s.current()}")
    s.pause()
    s.update(50.0, True)
    check(s.current() == "F (łatwy)", "pauza zatrzymuje metronomową pętlę")
    s.resume(100.0, t0=100.0)
    left = s.countdown_left(100.1)
    seq = []
    for k in range(1, 60):
        tt = 100.0 + k * 0.25
        s.update(tt, True)
        if k % 16 == 0:
            seq.append(s.current())
    check(left == 4, f"po wznowieniu odliczanie od 4: {left}")
    check(seq == ["F (łatwy)", "C", "Am"], f"po odliczaniu: ten sam takt i dalej: {seq}")

    print("WYNIK:", "wszystko OK" if fails == 0 else f"{fails} błędów")
    return fails


if __name__ == "__main__":
    raise SystemExit(run())
