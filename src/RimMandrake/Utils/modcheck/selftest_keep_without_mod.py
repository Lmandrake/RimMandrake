#!/usr/bin/env python3
"""A chain that runs without its own mod (a maker of an old save: WreckedMachines make_old_save, on the tier
wreckedmachines_old_save_maker) declares @suite.chain(name, without_mod=True). On the caller's kept list
(MODCHECK_KEEP_MODLIST=1) a run whose every chain declares it does not require the mod's own packageId loaded;
every other run still does. The danger guarded: before this, runner.verify_loaded_list refused the maker on its own
tier ("not loaded: mandrake.rm.wreckedmachines", visit 1, 2026-12-13), so sc_old_save could never get its save; and a
loosened check that dropped the own id for any chain would let a scene run on a list without the mod it tests.
Offline: pure functions and a fresh Suite, no game."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

import runner as R  # noqa: E402
from suite import Suite  # noqa: E402

fails = []


def check(cond, why):
    if not cond:
        fails.append(why)


IDS = ["vanillaexpanded.vfefactory", "mandrake.rm.wreckedmachines"]
OWN = "mandrake.rm.wreckedmachines"

# the maker alone, on a kept list: the own id is not required
check(R.keep_want(IDS, OWN, ["make_old_save"], {"make_old_save"}, keep=True) == ["vanillaexpanded.vfefactory"],
      "a without_mod chain alone on a kept list still requires the mod's own id")
# a scene beside the maker: the own id is still required
check(R.keep_want(IDS, OWN, ["make_old_save", "scene_old_save"], {"make_old_save"}, keep=True) == IDS,
      "a scene run beside the maker no longer requires the mod's own id")
# a composed list (keep False) is never loosened
check(R.keep_want(IDS, OWN, ["make_old_save"], {"make_old_save"}, keep=False) == IDS,
      "a composed run dropped the own id")
# no chain declared: unchanged
check(R.keep_want(IDS, OWN, ["scene_x"], set(), keep=True) == IDS, "an undeclared chain dropped the own id")
check(R.keep_want(IDS, OWN, [], {"make_old_save"}, keep=True) == IDS, "an empty run dropped the own id")
# case: packageIds compare lower
check(R.keep_want(["Mandrake.RM.WreckedMachines"], OWN, ["m"], {"m"}, keep=True) == [], "the own id compared by case")

# the decorator records the declaration; a plain chain is not in the set
s = Suite("X")


@s.chain("maker", without_mod=True)
def maker(t):
    return None


@s.chain("scene")
def scene(t):
    return None


check(getattr(s, "without_mod_chains", set()) == {"maker"}, "suite.chain(without_mod=True) did not record the chain: %r"
      % getattr(s, "without_mod_chains", None))

# the WreckedMachines maker declares it, and no scene_ chain does
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "WreckedMachines"))
try:
    v = R.load_validation(os.path.join(os.path.dirname(os.path.dirname(HERE)), "WreckedMachines"))
    wm = getattr(v, "without_mod_chains", set())
    check("make_old_save" in wm, "WreckedMachines make_old_save does not declare without_mod")
    check(not any(n.startswith("scene_") for n in wm), "a WreckedMachines scene declares without_mod: %s" % sorted(wm))
except Exception as e:  # noqa: BLE001
    fails.append("could not load WreckedMachines validation.py: %s: %s" % (type(e).__name__, e))

if fails:
    print("selftest_keep_without_mod: FAIL\n  " + "\n  ".join(fails))
    sys.exit(1)
print("selftest_keep_without_mod: PASS")
