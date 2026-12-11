#!/usr/bin/env python3
"""selftest_mod_build_past_lane_switch.py: `pipe off family:list_dispatch` stops ticket launching, not a mod's own
build or repair. list_dispatch._off asks only the families it is given; the default still asks the lane's family.

    python3 src/RimMandrake/rimflow/selftest_mod_build_past_lane_switch.py
"""
import os
import sys
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import control as C  # noqa: E402
import list_dispatch as LD  # noqa: E402

FAILS = []


def check(ok, what):
    print(("ok    " if ok else "FAIL  ") + what)
    if not ok:
        FAILS.append(what)


def main():
    asked = []

    def blocked(spec, p=None, now=None):
        asked.append(spec["family"])
        return "OFF (family:list_dispatch, test)" if spec["family"] == LD.FAMILY else None

    with patch.object(C, "blocked", blocked), patch.object(LD, "_game_paused", lambda i, w: (None, None)), \
            patch.object(LD, "_paused_class", lambda i, w: (None, None)):
        why, cnl = LD._off("X_ITEM", "SomeMod", {})
        check(bool(why) and "family:list_dispatch" in why and cnl is None, "the default asks the lane's family: a ticket reads off (%r)" % why)
        del asked[:]
        why, cnl = LD._off("X_ITEM", "SomeMod", {}, families=("detached",))
        check(why is None and cnl is None, "mod work asks only 'detached': the lane's family switch does not refuse it (%r)" % why)
        check(asked == ["detached"], "only the given family was asked (%r)" % asked)

    def blocked_mod(spec, p=None, now=None):
        return "OFF (mod:SomeMod, test)" if spec.get("mod") == "SomeMod" else None

    with patch.object(C, "blocked", blocked_mod):
        why, _ = LD._off("X_ITEM", "SomeMod", {}, families=("detached",))
        check(bool(why) and "mod:SomeMod" in why, "a mod's own switch still refuses its build (%r)" % why)
    print("%d failure(s)" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
