#!/usr/bin/env python3
"""selftest_launch_stamps_list.py - every launch gives the mod list the game's own <version> (game_instance.stamp_list).

Danger guarded: RimWorld resets a ModsConfig.xml stamped for another major.minor to Core + DLC and says so only in its
log. A HanSolo run's own script wrote a list stamped 1.6, and its full-list load never reached the bridge in 45 minutes
(FirstLanding-20261220T003459Z NOTES.md; RimMandrake lesson 20261206T074725Z). The lesson was learned twice as prose.

    python3 src/RimMandrake/Utils/selftest_launch_stamps_list.py

Each test runs on the real code (must pass), then on its planted fault (must go red). No game, list or Steam is
touched: lists and installs are temp folders, and launch's process, Steam and start calls are stubbed.
"""
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
TMP = tempfile.mkdtemp(prefix="st_launch_stamp_")

import game_instance as GI      # noqa: E402
import modlist_swap as MS       # noqa: E402

LIST = ('<?xml version="1.0" encoding="utf-8"?>\n<ModsConfigData>\n  <version>%s</version>\n  <activeMods>\n'
        '    <li>ludeon.rimworld</li>\n    <li>mandrake.rm.flowworks</li>\n  </activeMods>\n</ModsConfigData>\n')
GAME = "1.7.5028 rev893"


def site(stamp, game=GAME):
    d = tempfile.mkdtemp(dir=TMP)
    cfg = os.path.join(d, "ModsConfig.xml")
    with open(cfg, "w", encoding="utf-8") as f:
        f.write(LIST % stamp)
    inst = os.path.join(d, "install")
    os.makedirs(inst)
    if game is not None:
        with open(os.path.join(inst, "Version.txt"), "w") as f:
            f.write(game + "\n")
    return cfg, inst


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def t_a_list_stamped_for_another_major_minor_is_restamped_and_said():
    cfg, inst = site("1.6.4871 rev591")
    line = GI.stamp_list(cfg, inst)
    assert "<version>%s</version>" % GAME in read(cfg), read(cfg)
    assert "mandrake.rm.flowworks" in read(cfg), "the mods must stay"
    assert "restamped 1.6.4871 rev591 -> %s" % GAME in line, line


def t_a_list_of_the_same_major_minor_is_left_alone_and_silent():
    cfg, inst = site("1.7.4999 rev800")
    before = read(cfg)
    line = GI.stamp_list(cfg, inst)
    assert read(cfg) == before, "a list of the game's major.minor keeps its bytes (list_journal's md5)"
    assert line == "", line


def t_an_unreadable_game_version_keeps_the_list_and_says_could_not_look():
    cfg, inst = site("1.6", game=None)
    before = read(cfg)
    line = GI.stamp_list(cfg, inst)
    assert read(cfg) == before
    assert "COULD NOT LOOK" in line, line


def t_a_stamp_that_did_not_take_is_said_as_failed():
    cfg, inst = site("1.6")
    real = MS.stamp_live
    MS.stamp_live = lambda path, have=None: None      # the stamper wrote nothing
    try:
        line = GI.stamp_list(cfg, inst)
    finally:
        MS.stamp_live = real
    assert "FAILED" in line and "1.6" in line, line


def t_launch_of_a_named_game_and_of_game_a_stamps_before_the_start():
    saved = {k: getattr(GI, k) for k in ("pid", "hold_refusal", "session_guard", "_steam_running", "_launch_a",
                                         "prepare", "_need_appid", "version_guard", "_launch_named", "mods_config",
                                         "game_dir", "list_line")}
    seen = {}
    try:
        for game in ("a", "b"):
            cfg, inst = site("1.6")
            GI.pid = lambda name=None: None
            GI.hold_refusal = lambda name, despite=None: None
            GI.session_guard = lambda name: None
            GI._steam_running = lambda: True
            GI.prepare = lambda name=None: TMP
            GI._need_appid = lambda *a, **k: None
            GI.version_guard = lambda name: None
            GI.list_line = lambda name: "list x"
            GI.mods_config = lambda name=None, cfg=cfg: cfg
            GI.game_dir = lambda name=None, inst=inst: inst

            def started(*a, cfg=cfg):
                seen[game] = read(cfg)
                return 0, "started"
            GI._launch_a = lambda *a, s=started: s()
            GI._launch_named = lambda name, *a, s=started: s()
            rc, text = GI.launch(game)
            assert rc == 0, text
            assert "<version>%s</version>" % GAME in seen[game], "game %s started on an unstamped list" % game
            assert "restamped" in text, text
    finally:
        for k, v in saved.items():
            setattr(GI, k, v)


TESTS = [t_a_list_stamped_for_another_major_minor_is_restamped_and_said,
         t_a_list_of_the_same_major_minor_is_left_alone_and_silent,
         t_an_unreadable_game_version_keeps_the_list_and_says_could_not_look,
         t_a_stamp_that_did_not_take_is_said_as_failed,
         t_launch_of_a_named_game_and_of_game_a_stamps_before_the_start]


def patched(obj, name, value):
    old = getattr(obj, name)

    def undo():
        setattr(obj, name, old)
    setattr(obj, name, value)
    return undo


def always_stamp(path, have=None):
    import re
    text = re.sub(r"<version>[^<]*</version>", "<version>%s</version>" % have, read(path), count=1)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return have


# Each planted fault must turn the named test red.
PLANTS = [
    ("launch skips the stamp", t_launch_of_a_named_game_and_of_game_a_stamps_before_the_start,
     lambda: patched(GI, "launch_stamp", lambda name: "")),
    ("the stamper never writes", t_a_list_stamped_for_another_major_minor_is_restamped_and_said,
     lambda: patched(MS, "stamp_live", lambda path, have=None: None)),
    ("the stamper rewrites every list", t_a_list_of_the_same_major_minor_is_left_alone_and_silent,
     lambda: patched(MS, "stamp_live", always_stamp)),
]


def main():
    bad = 0
    for t in TESTS:
        try:
            t()
            print("PASS", t.__name__)
        except AssertionError as e:
            bad += 1
            print("FAIL", t.__name__, e)
    for what, t, plant in PLANTS:
        undo = plant()
        try:
            t()
            bad += 1
            print("FAIL plant not caught:", what, "->", t.__name__, "stayed green")
        except AssertionError:
            print("PASS plant caught:", what)
        finally:
            undo()
    shutil.rmtree(TMP, True)
    print("RESULT: %s (%d tests, %d plants)" % ("GREEN" if not bad else "RED %d" % bad, len(TESTS), len(PLANTS)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
