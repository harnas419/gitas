"""Test własnych piosenek z części (klocków): powtórzenia i „∞ do Dalej" (bez mikrofonu).

Uruchom:  uv run python tests/test_song_parts.py
"""

from gitara.rhythm import RhythmSession
from gitara.songs import SongSession, custom_song

SONG = custom_song({"id": "wlasna-1", "tytul": "Test", "bicie": "D-D-D-", "metrum": "3/4",
                    "bpm": 90, "czesci": [
                        {"typ": "Wstęp", "chwyty": ["C", "G"], "powtorz": 1},
                        {"typ": "Refren", "chwyty": ["Am", "F"], "powtorz": 0},
                        {"typ": "Zakończenie", "chwyty": ["C"], "powtorz": 2}]})


def run() -> int:
    fails = 0

    def check(ok, msg):
        nonlocal fails
        fails += not ok
        print(f"  {'OK ' if ok else 'ZLE'} {msg}")

    check([c for _, c in SONG.steps()] == ["C", "G", "Am", "F (łatwy)", "C", "C"]
          and SONG.loop_ranges() == [(2, 4)], f"części → kroki {SONG.loop_ranges()}")

    # krok po kroku: refren w kółko, aż „Dalej"
    s = SongSession(SONG, loops=SONG.loop_ranges())
    s.start(0.0)
    t, seq = 0.0, []
    for k in range(40):
        if s.state != "playing":
            break
        if k == 6:
            s.release(t)
        seq.append(s.steps[s.index][1])
        for _ in range(len(s.strokes)):
            t += 0.3
            s.update(t, True, [t])
            for _ in range(2):
                t += 0.06
                s.update(t, True)
    check(seq == ["C", "G", "Am", "F (łatwy)", "Am", "F (łatwy)", "Am", "F (łatwy)", "C", "C"]
          and s.state == "done", f"krok po kroku: {seq}")

    # w tempie: refren dokleja się, dopóki nie ma „Dalej"
    r = RhythmSession(SONG, None, 1.0, loops=SONG.loop_ranges())
    r.start(0.0)
    t, seen = r.song_t0, []
    for _ in range(60):
        t += r.bar_s / 2
        r.update(t, True, [])
        b = r.bar_index(t)
        if 0 <= b < len(r.steps) and (not seen or seen[-1][0] != b):
            seen.append((b, r.steps[b][1]))
        if b == 7:
            r.release(t)
        if r.state == "done":
            break
    got = [c for _, c in seen]
    check(got == ["C", "G", "Am", "F (łatwy)", "Am", "F (łatwy)", "Am", "F (łatwy)", "C", "C"]
          and r.state == "done", f"w tempie: {got}")
    print("WYNIK:", "wszystko OK" if fails == 0 else f"{fails} błędów")
    return fails


if __name__ == "__main__":
    raise SystemExit(run())
