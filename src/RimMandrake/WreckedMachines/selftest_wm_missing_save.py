#!/usr/bin/env python3
"""Selftest: a save that play or the maker has not yet made spoils a scene (UNMEASURED); it never fails it. No game, no bridge.

The danger it guards: scenes of from_saves_of_play load a save the range does not make (wm_whole_journey_start, made by play at
the first visit; RM_WM_OLD_SAVE_BEFORE_THE_MOD, made by the maker chain). Before they exist the load answers "no such save". Read
as an ordinary expectation failure, that is a FAIL of the mod's bar; the rule "spoiled is not failed" (the four rules of a live
scene) makes it UNMEASURED, a reading about the instrument. Seen 2026-12-12: sc_whole_journey read FAIL for a missing save.

Cases: a refused load raises ExpectationFailed whose text starts "UNMEASURED:" and names the save, in _whole_start, in
_foreign_save, and through scene_old_save (passing ignoreModCompatibility=True); a load that succeeds raises nothing. Each case
is red on a planted fault in a copy of validation.py. Run: python3 src/RimMandrake/WreckedMachines/selftest_wm_missing_save.py
"""
import contextlib
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
import selftest_wm_scenes as WS  # noqa: E402


class T(object):
    session = object()

    def __init__(self, ok, naming_ok=True):
        self.ok, self.naming_ok, self.calls = ok, naming_ok, []

    def _guard(self):
        return True

    @contextlib.contextmanager
    def component(self, _name, **_kw):
        yield

    def bridge_call(self, tool, **args):
        self.calls.append((tool, args))
        if tool == "jawa/static_call" and args.get("method") == "Loaded":
            return {"success": True, "result": "LOADED version 0.1.0 | lines 1"}
        if tool == "rimworld/load_game_ready":
            return {"success": True} if self.ok else {"success": False, "message": "No save named %s" % args.get("saveName")}
        if tool == "jawa/name_colony":
            return {"success": self.naming_ok}
        return {"success": True}


def checks(mod):
    out = []
    for label, want_save, want_ignore, call in (
        ("whole_start", mod.WHOLE_START_SAVE, None, lambda t: mod._whole_start(t, "sc_whole_journey")),
        ("foreign_save", mod.OLD_SAVE_NAME, True,
         lambda t: mod._foreign_save(t, mod.OLD_SAVE_NAME, "make it first", ignoreModCompatibility=True)),
        ("old_save_scene", mod.OLD_SAVE_NAME, True,
         lambda t: dict(mod.suite.chains)["scene_old_save"](t)),
    ):
        t = T(False)
        try:
            call(t)
            out.append((label + "_refused_is_unmeasured", False, "raised nothing"))
        except AttributeError as exc:
            out.append((label + "_refused_is_unmeasured", False, "no such function: %s" % exc))
        except mod.ExpectationFailed as exc:
            text = str(exc)
            sent = [a for tool, a in t.calls if tool == "rimworld/load_game_ready"]
            call_ok = (len(sent) == 1 and sent[0].get("saveName") == want_save
                       and (want_ignore is None or sent[0].get("ignoreModCompatibility") is want_ignore))
            ok = text.startswith("UNMEASURED:") and (want_save in text) and call_ok
            out.append((label + "_refused_is_unmeasured", ok, text[:100]))
        except Exception as exc:  # noqa: BLE001
            out.append((label + "_refused_is_unmeasured", False, "%s: %s" % (type(exc).__name__, str(exc)[:80])))
    t = T(True)
    try:
        mod._foreign_save(t, mod.OLD_SAVE_NAME, "make it first", ignoreModCompatibility=True)
        sent = [a for tool, a in t.calls if tool == "rimworld/load_game_ready"]
        out.append(("foreign_save_loaded_raises_nothing", len(sent) == 1 and sent[0].get("ignoreModCompatibility") is True
                    and sent[0].get("saveName") == mod.OLD_SAVE_NAME, str(sent)))
        # a save of play with an unnamed player faction opens Dialog_NamePlayerFactionAndSettlement at 4.3 game days, which
        # pauses the game: both journey runs read 'the range clock stopped' (ArchSmall rehearsal 2026-12-14, tick 258200)
        tools = [tool for tool, _ in t.calls]
        named = "jawa/name_colony" in tools and tools.index("jawa/name_colony") > tools.index("rimworld/load_game_ready")
        out.append(("foreign_save_colony_named_after_the_load", named, str(tools)))
        t = T(False)
        try:
            mod._foreign_save(t, mod.OLD_SAVE_NAME, "make it first")
        except Exception:  # noqa: BLE001
            pass
        out.append(("refused_load_names_nothing", "jawa/name_colony" not in [tool for tool, _ in t.calls], str(t.calls)[:120]))
        # the journeys' controls read every state-changing call play could not make; naming the colony is the OK a player
        # gives the naming prompt, so it is no such call (both journey controls read it FAIL, ArchSmall rehearsal 2026-12-14)
        rec = mod._CallRecorder(object())
        rec.__dict__["calls"].append(("jawa/name_colony", {"factionName": "Journey Colony", "settlementName": "Journey Home"}))
        tt = T(True)
        tt.session = rec
        out.append(("naming_is_a_play_act", mod._state_calls(tt) == [], str(mod._state_calls(tt))[:120]))
    except Exception as exc:  # noqa: BLE001
        out.append(("foreign_save_loaded_raises_nothing", False, "%s: %s" % (type(exc).__name__, str(exc)[:80])))
    t = T(True)
    mod._foreign_save(t, mod.WHOLE_START_SAVE, mod.WHOLE_START_MAKER)
    tools = [tool for tool, _ in t.calls]
    sent = [args["saveName"] for tool, args in t.calls if tool == "rimworld/load_game_ready"]
    named = sent == [mod.WHOLE_START_SAVE] and "jawa/name_colony" in tools[tools.index("rimworld/load_game_ready") + 1:]
    out.append(("whole_start_colony_named_after_the_load", named, str(tools)))

    name = "wm_unnamed_colony"
    t = T(True, naming_ok=False)
    try:
        mod._foreign_save(t, name, "make it first")
    except mod.ExpectationFailed as exc:
        detail = str(exc)
        ok = detail.startswith("UNMEASURED:") and name in detail
        out.append(("refused_naming_is_unmeasured", ok, detail))
    else:
        out.append(("refused_naming_is_unmeasured", False, "raised nothing"))
    return out


PLANTS = [
    ("a missing save fails the scene", 'raise ExpectationFailed("UNMEASURED: the save %s did not load', 'raise ExpectationFailed("the save %s did not load'),
    ("a missing save omits its name",
     'raise ExpectationFailed("UNMEASURED: the save %s did not load (%s); it is made by: %s" % (name, str(ld)[:120], made_by))',
     'raise ExpectationFailed("UNMEASURED: the save did not load; it is made by: %s" % made_by)'),
    ("a missing save is ignored", 'if t._guard() and not (ld or {}).get("success", False):', 'if False:'),
    ("scene_old_save bypasses _foreign_save",
     '_foreign_save(t, OLD_SAVE_NAME, OLD_SAVE_MAKER, ignoreModCompatibility=True)',
     't.bridge_call("rimworld/load_game_ready", saveName=OLD_SAVE_NAME, timeoutMs=240000)'),
    ("the colony is not named", '        named = t.bridge_call("jawa/name_colony"', '        named = {"success": True} or t.bridge_call("jawa/name_colony"'),
    ("the journey start colony is not named",
     '        named = t.bridge_call("jawa/name_colony"',
     '        if name == WHOLE_START_SAVE:\n            return ld\n        named = t.bridge_call("jawa/name_colony"'),
    ("refused colony naming is ignored", 'if named.get("success") is not True:', 'if False:'),
    ("naming counts as no play act", '    "jawa/name_colony": lambda a: True,\n', ''),
    ("the ignore flag is dropped", 'saveName=name, timeoutMs=240000, **load_args', 'saveName=name, timeoutMs=240000'),
]


def main():
    mod = WS.load()
    bad = 0
    for name, ok, reading in checks(mod):
        print("%s  %-40s %s" % ("PASS" if ok else "FAIL", name, reading))
        bad += 0 if ok else 1
    with open(os.path.join(HERE, "validation.py"), encoding="utf-8") as f:
        src = f.read()
    for label, old, new in PLANTS:
        if src.count(old) != 1:
            print("FAIL  plant %-34s planted text found %d times, want 1" % (label, src.count(old)))
            bad += 1
            continue
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "validation_planted.py")
            with open(p, "w", encoding="utf-8") as f:
                f.write(src.replace(old, new))
            red = [n for n, ok, _ in checks(WS.load(p)) if not ok]
        print("%s  plant %-34s red on %s" % ("PASS" if red else "FAIL", label, red or "nothing"))
        bad += 0 if red else 1
    print("selftest_wm_missing_save: %s" % ("FAIL" if bad else "PASS"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
