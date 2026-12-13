#!/usr/bin/env python3
"""A chain that runs without its own mod (a maker of an old save: WreckedMachines make_old_save, on the tier
wreckedmachines_old_save_maker) declares @suite.chain(name, without_mod=True). On the caller's kept list
(MODCHECK_KEEP_MODLIST=1) a run whose every chain declares it does not require the mod's own packageId loaded;
every other run still does. The danger guarded: before this, runner.verify_loaded_list refused the maker on its own
tier ("not loaded: mandrake.rm.wreckedmachines", visit 1, 2026-12-13), so sc_old_save could never get its save; and a
loosened check that dropped the own id for any chain would let a scene run on a list without the mod it tests.
Offline: pure functions and a fresh Suite, no game."""
import contextlib
import io
import os
import sys
import types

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
# case: packageIds compare lower on both sides (want ids and own id)
check(R.keep_want(["Mandrake.RM.WreckedMachines"], OWN, ["m"], {"m"}, keep=True) == [], "the own id compared by case")
check(R.keep_want(["mandrake.rm.wreckedmachines"], "Mandrake.RM.WreckedMachines", ["m"], {"m"}, keep=True) == [],
      "mixed-case own id compared by case")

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


# runner.run() wires keep_want + run_this.without_mod_chains into verify_loaded_list under MODCHECK_KEEP_MODLIST=1
class _ReachedSuite(Exception):
    pass


def _run_kept(running, targets=None):
    class _Bridge:
        def connect(self):
            pass

        def call(self, tool, args):
            if tool != "jawa/running_mods":
                raise AssertionError("unexpected bridge call: %s" % tool)
            return {"success": True, "packageIds": list(running)}

    fake_rb = types.ModuleType("rimbridge_client")
    fake_rb.resolve_endpoint = lambda *a, **k: ("h", 1, "t")
    fake_rb.RimBridge = lambda **k: _Bridge()
    fake_status = types.ModuleType("status")
    fake_status.record_run = lambda *a, **k: None
    mods_saved = {n: sys.modules.get(n) for n in ("rimbridge_client", "status")}
    sys.modules.update(rimbridge_client=fake_rb, status=fake_status)

    def _reached(*a, **k):
        raise _ReachedSuite()

    stubs = dict(prepare_live_list=lambda m, k: (list(IDS), None),
                 find_mod_dir=lambda m: "/nonexistent/" + m,
                 mod_package_id=lambda d: OWN,
                 load_validation=lambda d: s,
                 northstar_for=lambda m: ("walk", None),
                 visual_floor=lambda su, ns: {"bar": []},
                 refusal=lambda fl, **k: "",
                 ensure_playing_map=lambda *a, **k: "playing",
                 installed_ids=lambda *a, **k: None,
                 write_sheet=lambda m, su: "/tmp/unused.html",
                 ensure_test_profile=_reached)
    real = {n: getattr(R, n) for n in stubs}
    env_saved = {k: os.environ.get(k) for k in ("MODCHECK_KEEP_MODLIST", "WSLENV")}
    os.environ["MODCHECK_KEEP_MODLIST"] = "1"
    os.environ.pop("WSLENV", None)
    for n, f in stubs.items():
        setattr(R, n, f)
    res, reached = None, False
    try:
        with contextlib.redirect_stderr(io.StringIO()):
            res = R.run([("ToyMod", "X")], targets=targets)
    except _ReachedSuite:
        reached = True
    finally:
        for n, f in real.items():
            setattr(R, n, f)
        for n, m in mods_saved.items():
            if m is None:
                sys.modules.pop(n, None)
            else:
                sys.modules[n] = m
        for k, v in env_saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    return reached, (res or {}).get("ToyMod", {})


DEP_ONLY = ["vanillaexpanded.vfefactory"]
# targeted without_mod chain on a kept list without own mod: passes verify_loaded_list and reaches the suite
reached, rec = _run_kept(DEP_ONLY, targets={"ToyMod": {"chains": ["maker"]}})
check(reached, "runner.run() refused a targeted without_mod chain on a kept list without own mod: %r" % (rec,))
# targeted normal chain on the same list without own mod: refused stale_load naming own mod
reached, rec = _run_kept(DEP_ONLY, targets={"ToyMod": {"chains": ["scene"]}})
check(not reached and rec.get("unmeasured") == "stale_load" and OWN in rec.get("refused", ""),
      "runner.run() let a normal chain run on a kept list without own mod: reached=%r rec=%r" % (reached, rec))
# targeted maker + normal chain together: still refused stale_load naming own mod
reached, rec = _run_kept(DEP_ONLY, targets={"ToyMod": {"chains": ["maker", "scene"]}})
check(not reached and rec.get("unmeasured") == "stale_load" and OWN in rec.get("refused", ""),
      "runner.run() let maker+scene run on a kept list without own mod: reached=%r rec=%r" % (reached, rec))
# full (untargeted) run of a suite containing both maker and scene: still refused stale_load naming own mod
reached, rec = _run_kept(DEP_ONLY, targets=None)
check(not reached and rec.get("unmeasured") == "stale_load" and OWN in rec.get("refused", ""),
      "runner.run() let an untargeted suite run on a kept list without own mod: reached=%r rec=%r" % (reached, rec))
# targeted without_mod chain when another required dependency is absent: still refused naming the dependency
reached, rec = _run_kept(["ludeon.rimworld"], targets={"ToyMod": {"chains": ["maker"]}})
check(not reached and rec.get("unmeasured") == "stale_load" and "vanillaexpanded.vfefactory" in rec.get("refused", ""),
      "runner.run() let a without_mod chain run without its required dependency: reached=%r rec=%r" % (reached, rec))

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
