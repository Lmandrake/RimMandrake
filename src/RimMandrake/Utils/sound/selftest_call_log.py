#!/usr/bin/env python3
"""selftest_call_log.py: the recording that is made from the calls of a live game (call_log.py), with an engine that gives each clip
back as it is, so no game and no Windows is needed."""
import contextlib
import io
import json
import re
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import call_log  # noqa: E402

R = call_log.RATE


class Plain:
    def play(self, x, line, place):
        return np.stack([x, x], 1)


def clip(folder, name, seconds=1.0, hz=440, loud=0.5):
    with wave.open(str(folder / (name + ".wav")), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(R)
        w.writeframes((loud * np.sin(2 * np.pi * hz * np.arange(int(seconds * R)) / R) * 32767).astype(np.int16).tobytes())
    return {name: str(folder / (name + ".wav"))}


def line(t, kind="call", x=0.0, z=0.0, **k):
    return {"t": t, "kind": kind, "def": "RM_A_Call", "who": "RM_A#1", "clip": "RM_A/c", "x": x, "z": z, "camx": 0.0, "camy": 20.0, "camz": 0.0,
            "outside": 0, "far": False, "near": 20.0, "volume": 0.5, "pitch": 1.0, "length": 1.0, **k}


def made(log, clips, seconds=4, loops=None, bed=None):
    return call_log.render(log, 0.0, seconds, clips, loops or {}, bed, {}, Plain(), np)


def level(out, a, b, side=None):
    part = out[int(a * R):int(b * R)]
    return float(np.sqrt(((part if side is None else part[:, side]) ** 2).mean()))


def t_a_call_stands_at_its_time(tmp):
    out, said = made([line(2.0)], clip(tmp, "c"))
    assert level(out, 0, 1.99) == 0 and level(out, 2.0, 2.99) > 0.1 and level(out, 3.01, 4) == 0
    assert len(said) == 1 and "RM_A#1" in said[0] and "2.00 s" in said[0]


def t_farther_is_softer_and_the_side_is_right(tmp):
    c = clip(tmp, "c")
    here, there = (level(made([line(1.0, x=x)], c)[0], 1, 2) for x in (0, 100))
    assert here > 3 * there > 0
    right = made([line(1.0, x=60)], c)[0]
    left = made([line(1.0, x=-60)], c)[0]
    assert level(right, 1, 2, 1) > 2 * level(right, 1, 2, 0) and level(left, 1, 2, 0) > 2 * level(left, 1, 2, 1)
    north = made([line(1.0, z=60)], c)[0]
    assert abs(level(north, 1, 2, 0) - level(north, 1, 2, 1)) < 1e-6


def t_a_dead_caller_stops(tmp):
    c = clip(tmp, "c")
    out = made([line(1.0), {"t": 1.4, "kind": "stopped", "who": "RM_A#1"}], c)[0]
    assert level(out, 1, 1.39) > 0.1 and level(out, 1.41, 4) == 0
    other = made([line(1.0), {"t": 1.4, "kind": "stopped", "who": "RM_A#2"}], c)[0]
    assert level(other, 1.41, 1.99) > 0.1


def t_a_call_at_the_end_is_cut_and_one_outside_is_left_out(tmp):
    out, said = made([line(3.5), line(4.0), line(-1.0)], clip(tmp, "c"))
    assert len(out) == 4 * R and level(out, 3.5, 4) > 0.1 and len(said) == 1


def t_a_clip_that_is_not_ours_is_named(tmp):
    out, said = made([line(1.0, clip="Core/Muffalo", **{"def": "Pawn_Muffalo_Call"})], clip(tmp, "c"))
    assert np.abs(out).max() == 0 and "NOT IN THE RECORDING" in said[0] and "Pawn_Muffalo_Call" in said[0]


def t_the_bed_falls_with_the_hush_and_comes_back(tmp):
    c = clip(tmp, "RM_Bed_1", seconds=8)
    log = [{"t": 0.0, "kind": "x"}, {"t": 2.0, "kind": "hush"}, {"t": 5.0, "kind": "hush-over"}]
    out = made(log, c, 8, {"RM_Bed": (0.5, 1.0)}, "RM_Bed")[0]
    assert level(out, 0, 2) > 0.1 and level(out, 3.05, 4.95) < 1e-4 and abs(level(out, 6.1, 8) - level(out, 0, 2)) < 0.01
    try:
        made(log, {}, 8, {"RM_Bed": (0.5, 1.0)}, "RM_Bed")
    except FileNotFoundError as e:
        assert "RM_Bed" in str(e)
    else:
        raise AssertionError("a bed with no clip made a recording without it")


def t_a_wind_follows_the_loudness_of_the_log(tmp):
    log = [{"t": float(t), "kind": "loop", "def": "RM_Wind", "loudness": v} for t, v in ((0, 0.1), (2, 0.1), (3, 1.0), (6, 1.0))]
    out = made(log, clip(tmp, "RM_Wind_1", seconds=6), 6, {"RM_Wind": (0.5, 1.0)})[0]
    assert 9 < level(out, 3.5, 5.5) / level(out, 0, 1.9) < 11


def t_a_moving_loop_sounds_only_while_it_moves(tmp):
    track = [line(t / 5, "moving", x=40 - 4 * t, voice=7, **{"def": "RM_Rumble"}) for t in range(5, 16)]
    out, said = made(track, clip(tmp, "c", seconds=0.5), 6)
    assert level(out, 0, 0.69) == 0 and level(out, 1.2, 3) > 0.05 and level(out, 3.6, 6) == 0 and len(said) == 1
    twice = call_log.moving(track + [dict(x, t=x["t"] + 4) for x in track], 0, 10)
    assert len(twice) == 2, sorted(twice)


def t_a_biome_that_writes_less_has_the_acoustics_of_the_game(tmp):
    """what a BiomeDef leaves out is what RM_BiomeAcoustics has in the game"""
    code = (HERE.parents[1] / "CreatureBehaviors/Source/Sound/RM_BiomeSoundExtension.cs").read_text(encoding="utf-8")
    game = {n: float(re.search(r"\b%s = ([0-9.]+)f" % n, code).group(1)) for n in ("echoSeconds", "echoDecay", "ringSeconds", "ringBright")}
    f = tmp / "b.xml"
    for inside in ("", "<modExtensions><li><acoustics><farDistance>50</farDistance></acoustics></li></modExtensions>"):
        f.write_text("<Defs><BiomeDef><defName>B</defName>%s</BiomeDef></Defs>" % inside)
        assert call_log.acoustics(f) == game, (call_log.acoustics(f), game)
    f.write_text("<Defs><BiomeDef><acoustics><ringSeconds>4</ringSeconds></acoustics></BiomeDef></Defs>")
    assert call_log.acoustics(f) == dict(game, ringSeconds=4.0)


def t_the_fullest_stretch(tmp):
    log = [{"t": 100.0, "kind": "loop"}] + [line(100.0 + t) for t in (5, 50, 55, 60, 90)]
    assert call_log.fullest(log, 20) == 147.0
    assert call_log.fullest(log[:1], 20) is None


def t_the_command_tells_an_empty_log_from_a_quiet_one(tmp):
    empty, quiet = tmp / "e.jsonl", tmp / "q.jsonl"
    empty.write_text("")
    quiet.write_text(json.dumps({"t": 1.0, "kind": "loop", "def": "w"}) + "\n")
    with contextlib.redirect_stderr(io.StringIO()) as err, contextlib.redirect_stdout(io.StringIO()) as out:
        assert call_log.main(["fullest", str(empty)]) == 1 and "empty" in err.getvalue()
        assert call_log.main(["fullest", str(quiet)]) == 1 and "no beast calls" in out.getvalue()
        assert call_log.main(["list", str(quiet)]) == 0
        assert call_log.main(["render", str(quiet)]) == 2


def main():
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("t_")]
    bad = 0
    for n, f in tests:
        with tempfile.TemporaryDirectory() as d:
            try:
                f(Path(d))
                print("PASS", n)
            except Exception as e:      # each test says its own fault
                bad += 1
                print("FAIL", n, type(e).__name__, e)
    print("%d of %d passed" % (len(tests) - bad, len(tests)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
