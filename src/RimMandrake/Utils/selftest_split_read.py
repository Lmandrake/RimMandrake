#!/usr/bin/env python3
"""selftest_split_read -- one read error of a range scene loses only the bars of its own step (split_read.py;
design/specs/2026-12-15-scene-telemetry/boundary.md §Range). Each split reader gets a planted raise in one step and must
still read the bars of its other steps. No socket, no game.

    python3 src/RimMandrake/Utils/selftest_split_read.py [--only <test>]
"""
import argparse
import contextlib
import copy
import importlib.util
import os
import subprocess
import sys
import tempfile
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
for _p in (HERE, HERE / "modcheck", ROOT / "src/RimMandrake/CreatureBehaviors", ROOT / "src/RimMandrake/LeaningScrub"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import split_read as SR  # noqa: E402
import scene_modcheck as M  # noqa: E402
import scene_range as R  # noqa: E402

FAILURES = []


def check(name, cond, detail=""):
    print("  %s %s  %s" % ("ok  " if cond else "FAIL", name, "" if cond else str(detail)[:600]))
    if not cond:
        FAILURES.append(name)


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@contextlib.contextmanager
def patched(obj, **values):
    old = {k: getattr(obj, k) for k in values}
    for k, v in values.items():
        setattr(obj, k, v)
    try:
        yield
    finally:
        for k, v in old.items():
            setattr(obj, k, v)


def boom(*_a, **_k):
    raise RuntimeError("planted read error")


def t_a_step_that_raises_is_its_own():
    split = SR.Split()
    a = split.run("a", boom)
    b = split.run("b", lambda: {"x": 1})
    check("the raised step returns None and is recorded", a is None and split.error("a")["why"].startswith(
        "RuntimeError: planted"), split.errors)
    check("the next step still runs", b == {"x": 1})
    check("a later step names the error it began after", split.after("b") == ["a"], split.after("b"))
    split.run("c", lambda: 1, fresh=True)
    check("a fresh step names no earlier error", split.after("c") == [])


def t_a_poisoning_fault_still_stops():
    class Poisoned(Exception):
        pass
    for exc in (Poisoned("range gone"), RuntimeError("SITE: the map was lost"), KeyboardInterrupt()):
        split = SR.Split()
        try:
            split.run("a", lambda exc=exc: (_ for _ in ()).throw(exc))
            stopped = False
        except BaseException as got:  # noqa: BLE001
            stopped = got is exc
        check("%s stops the scene" % type(exc).__name__, stopped)
    check("scene_range.Poisoned is a stop", SR.stops(R.Poisoned("SITE: x")))


def t_a_site_stop_keeps_the_finished_steps():
    split = SR.Split(keep_on_site=True)
    ran = []
    a = split.run("a", lambda: {"bar_a": 1})
    b = split.run("b", lambda: (_ for _ in ()).throw(RuntimeError("SITE: a hostile lord on map 0")))
    c = split.run("c", lambda: ran.append("c") or {"bar_c": 1})
    check("the step before the SITE stop keeps its reading", a == {"bar_a": 1}, a)
    check("the SITE step and every later step return nothing", b is None and c is None, (b, c))
    check("no step runs after the SITE stop", ran == [], ran)
    check("the SITE error is the scene's one read error", [e["step"] for e in split.errors] == ["b"]
          and split.errors[0]["text"].startswith("SITE:"), split.errors)
    check("a later bar is unread with the SITE error", split.unread("bar_c")["evidence"]["read_error"]["step"] == "b")
    readings = {"bar_b": split.unread("bar_b", "b"), "bar_c": split.unread("bar_c", "c")}
    skipped = readings["bar_c"]
    check("a named skipped step adds no fault", SR.read_errors(readings) == split.errors, SR.read_errors(readings))
    check("the skipped bar names the SITE stop", skipped["value"] == "UNMEASURED"
          and "skipped" in skipped["evidence"]["why"] and skipped["evidence"]["read_error"] == split.error("b"), skipped)
    check("scene_range classes the kept error SITE", R.fault_class(split.errors[0]["text"]) == ("SITE", "named"))
    for exc in (KeyboardInterrupt(), type("Poisoned", (Exception,), {})("SITE: range gone")):
        kept = SR.Split(keep_on_site=True)
        try:
            kept.run("a", lambda exc=exc: (_ for _ in ()).throw(exc))
            stopped = False
        except BaseException as got:  # noqa: BLE001
            stopped = got is exc
        check("%s still raises with keep_on_site" % type(exc).__name__, stopped)


def t_an_unread_bar_carries_its_error():
    split = SR.Split()
    split.run("a", lambda: 1)
    split.run("b", boom)
    split.run("c", lambda: 1)
    gone = split.unread("bar_b", "b")
    check("an unread bar is UNMEASURED with the error as evidence", gone["value"] == "UNMEASURED"
          and gone["evidence"]["read_error"]["step"] == "b" and "planted" in gone["evidence"]["why"], gone)
    readings = {"bar_a": dict(value="PASS", evidence={"k": 1}), "bar_b": gone, "bar_c": dict(value="FAIL", evidence={"k": 2})}
    split.mark(readings, {"bar_a": "a", "bar_b": "b", "bar_c": "c"})
    check("a bar read before the error is not marked", "read_after_error" not in readings["bar_a"]["evidence"], readings)
    check("a bar read after the error names it", readings["bar_c"]["evidence"].get("read_after_error") == ["b"], readings)
    check("the value of a later bar stands", readings["bar_c"]["value"] == "FAIL")
    loose = {"x": dict(value="PASS", evidence={"k": 1})}
    split.mark(loose)
    check("without steps the scene's errors are named, not placed", loose["x"]["evidence"].get("scene_read_errors") == ["b"],
          loose)
    check("read_errors finds the error once", [e["step"] for e in SR.read_errors(readings)] == ["b"])


def _run_scene(module, scene_runs, deciders, staged, raise_on):
    calls = []

    def read_chain(validation, session, row, live=False, confine_to=None):
        calls.append(("read", row["run"]))
        if row["run"] == raise_on:
            raise RuntimeError("planted bridge error in " + row["run"])
        return dict(components=[dict(name="r", verdict="PASS", detail="")], maps_made=False, windows_closed=[])

    with patched(M, read_chain=read_chain, home_map=lambda s: {"tile": 1, "mapId": 0},
                 loaded_maps=lambda s: [{"tile": 1, "mapId": 0}],
                 go_home=lambda s, h, k: calls.append(("home",)), go_away=lambda s, h: None), \
            patched(module, SCENES=scene_runs, bar_runs=lambda: deciders):
        return module.read(object(), staged), calls


def t_directsun_run_that_raises_loses_only_its_bars():
    D = _load("src/RimMandrake/CreatureBehaviors/direct_sun_range_scenes.py", "ds_range_split")
    runs = {"scene": ("sc_one", "sc_two", "sc_three")}
    deciders = {"bar_one": ["sc_one"], "bar_two": ["sc_two"], "bar_three": ["sc_three"], "bar_both": ["sc_one", "sc_three"]}
    staged = {"name": "scene", "runs": {r: dict(run=r, chain="c", anchor=[0, 0], record=[]) for r in runs["scene"]}}
    with patched(D, plants=lambda: {}):
        out, calls = _run_scene(D, runs, deciders, staged, "sc_two")
    check("the raising run's bar is UNMEASURED with its error", out["bar_two"]["value"] == "UNMEASURED"
          and "planted bridge error" in out["bar_two"]["evidence"]["read_error"]["why"], out["bar_two"])
    check("the runs before and after it still read", out["bar_one"]["value"] == "PASS" and out["bar_three"]["value"] == "PASS"
          and out["bar_both"]["value"] == "PASS", out)
    check("the run after the error names it", out["bar_three"]["evidence"].get("read_after_error") == ["sc_two"], out["bar_three"])
    check("every run went home, the raising one too", calls.count(("home",)) == 3, calls)


def t_wrecked_run_that_raises_goes_home():
    W = _load("src/RimMandrake/WreckedMachines/range_scenes.py", "wm_range_split")
    runs = {"scene": ("sc_a", "sc_b")}
    deciders = {"bar_a": ["sc_a"], "bar_b": ["sc_b"]}
    staged = {"name": "scene", "runs": {r: dict(run=r, chain="c", anchor=[0, 0], record=[]) for r in runs["scene"]}}
    with patched(W, OTHER_LIST={}, _pin=lambda s, r: None):
        out, calls = _run_scene(W, runs, deciders, staged, "sc_a")
    check("the raising run's bar is UNMEASURED", out["bar_a"]["value"] == "UNMEASURED"
          and out["bar_a"]["evidence"]["read_error"]["step"] == "sc_a", out["bar_a"])
    check("the next run still reads", out["bar_b"]["value"] == "PASS" and ("read", "sc_b") in calls, out)
    check("a run that raised goes home", calls.index(("home",)) == 1, calls)


def t_wrecked_repin_timeout_is_local():
    W = _load("src/RimMandrake/WreckedMachines/range_scenes.py", "wm_repin_split")
    runs = {"scene": ("sc_before", "sc_repair_on_machine", "sc_repair_cancelled")}
    deciders = {run: [run] for run in runs["scene"]}
    staged = {"name": "scene", "runs": {r: dict(run=r, chain="c", anchor=[0, 0], record=[], rect=[i, 0, 1, 1])
                                       for i, r in enumerate(runs["scene"])}}

    def pin(session, rect):
        if rect[0] == 1:
            raise TimeoutError("planted re-pin timeout")

    with patched(W, OTHER_LIST={}, _pin=pin):
        out, calls = _run_scene(W, runs, deciders, staged, None)
    failed = out["sc_repair_on_machine"]
    check("only the timed-out sub-bay goes unread", failed["value"] == "UNMEASURED"
          and "planted re-pin timeout" in failed["evidence"]["read_error"]["why"], out)
    check("the preceding run stands and the next names the re-pin error",
          out["sc_before"]["value"] == out["sc_repair_cancelled"]["value"] == "PASS"
          and out["sc_repair_cancelled"]["evidence"].get("read_after_error") == ["sc_repair_on_machine.pin"]
          and ("read", "sc_repair_cancelled") in calls, out)


def t_utilitycreatures_keeps_claims_before_the_error():
    U = _load("src/RimMandrake/UtilityCreatures/range_scenes.py", "uc_range_split")
    V = U.V

    class FakeScene(object):
        def __init__(self, name, session, rect=None):
            self.claims = {}

    def reader(scene, state, mark):
        scene.claims["x.first"] = {"verdict": "PASS", "evidence": "read"}
        raise RuntimeError("planted bridge error")

    bars = {"bar_first": ("x.first",), "bar_second": ("x.second",)}
    with patched(U, RangeScene=FakeScene, READERS={"scene": reader}, BARS={"scene": bars}, SUPPORT_LOG={}), \
            patched(V, _log_mark=lambda s: 0, _static=lambda *a: "", _settings_reset=lambda *a: None,
                    _kv=lambda text: {f: "1" for f in V.SETTINGS_FIELDS}, _call=lambda *a, **k: {}):
        out = U.read(object(), {"name": "scene", "cast_nids": [], "state": {}})
    check("a claim made before the error stands", out["bar_first"]["value"] == "PASS", out)
    check("a bar still owed is UNMEASURED and names the error", out["bar_second"]["value"] == "UNMEASURED"
          and "planted bridge error" in out["bar_second"]["evidence"]["read_error"]["why"], out["bar_second"])


def t_leaningscrub_runway_part_that_raises():
    import saved_range as S
    ripple = types.ModuleType("ripple_range")
    ripple.read = boom
    stall = types.ModuleType("stall_forms_range")
    stall.read = lambda session, part: {"stall_bar": dict(value="PASS", evidence={"read": 1})}
    ecology = types.SimpleNamespace(read=lambda session, part: {"eco_bar": dict(value="PASS", evidence={"read": 1})})
    bars = ["eco_bar", "ripple_bar", "stall_bar"]
    saved = {k: sys.modules.get(k) for k in ("ripple_range", "stall_forms_range")}
    sys.modules.update(ripple_range=ripple, stall_forms_range=stall)
    try:
        with patched(S, _module=lambda name: ecology, _on_stall=lambda s, st: contextlib.nullcontext(),
                     _scene=lambda name: {"bars": bars}, deferred_readings=lambda b: {},
                     owner_flight_readings=lambda name, b, rows: rows):
            out = S._read(object(), {"scene": "runway_ecology", "parts": {"ecology": {}, "ripple": {}, "stall": {}}})
    finally:
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v
    check("ecology and stall still read", out["eco_bar"]["value"] == "PASS" and out["stall_bar"]["value"] == "PASS", out)
    check("the ripple bar names the error", out["ripple_bar"]["value"] == "UNMEASURED"
          and out["ripple_bar"]["evidence"]["read_error"]["step"] == "ripple", out["ripple_bar"])
    check("the part after the error names it", out["stall_bar"]["evidence"].get("read_after_error") == ["ripple"], out)


def t_leaningscrub_home_part_that_raises():
    import home_scene_range as H
    reloads = []

    class Port(object):
        def __init__(self, session, rect):
            pass

        def save(self, name):
            pass

        def reload(self, name):
            reloads.append(name)

    first = types.SimpleNamespace(BARS=("h_first",), read=boom)
    second = types.SimpleNamespace(BARS=("h_second",), read=lambda s, part: {"h_second": dict(value="PASS", evidence={"r": 1})})
    with patched(H, Port=Port, MODULES={"first": first, "second": second}):
        out = H.read(object(), {"rect": [0, 0, 1, 1], "map": 1, "parts": {"first": {}, "second": {}}})
    check("the part after a raising part reads from the save loaded back", out["h_second"]["value"] == "PASS"
          and len(reloads) == 3, (out, reloads))
    check("a fresh part is not marked after the error", "read_after_error" not in out["h_second"]["evidence"], out)
    check("the raising part's bar names its error", out["h_first"]["evidence"]["read_error"]["step"] == "home.first", out)


def t_home_reload_failure_is_local():
    import home_scene_range as H
    reads, reloads = [], []

    class Port:
        def __init__(self, session, rect):
            pass

        def save(self, name):
            pass

        def reload(self, name):
            reloads.append(name)
            if len(reloads) == 2:
                raise RuntimeError("planted reload fault")

    def read(session, part):
        reads.append(part)
        return {part: dict(value="PASS", evidence={})}

    parts = {key: key for key in ("routes", "workload", "wind", "growth", "islands")}
    modules = {key: types.SimpleNamespace(BARS=(key,), read=read) for key in parts}
    with patched(H, Port=Port, MODULES=modules):
        out = H.read(object(), dict(rect=[0, 0, 1, 1], map=1, parts=parts))
    check("only the failed reload skips its reader and the final restore runs",
          reads == ["routes", "wind", "growth", "islands"] and len(reloads) == 6, (reads, reloads))
    check("the failed reload belongs to workload alone", out["workload"]["value"] == "UNMEASURED"
          and out["workload"]["evidence"]["read_error"]["step"] == "home.workload"
          and all(out[key]["value"] == "PASS" for key in reads), out)


def _unit(module, cls, method):
    import unittest
    case = getattr(__import__(module), cls)(method)
    result = unittest.TestResult()
    if hasattr(case, "setUpClass"):
        type(case).setUpClass()
    case.run(result)
    return result


def t_leaningscrub_weather_group_that_raises():
    r = _unit("selftest_weather_plain_range", "StageProtocolTests", "test_a_group_that_raises_loses_only_its_own_bars")
    check("a raising weather group loses only its own bars", r.wasSuccessful(), r.failures + r.errors)


def t_leaningscrub_sweetline_family_that_raises():
    r = _unit("selftest_sweetline_range", "Sweetline", "test_a_family_that_raises_any_error_loses_only_its_own_bars")
    check("a sweetline family that raises any error loses only its own bars", r.wasSuccessful(), r.failures + r.errors)


class _Game(object):
    def __init__(self):
        self.calls = []

    def build(self, bays): pass
    def load(self, save): pass
    def quiet(self, scene=None): pass
    def snapshot(self): return dict(fires=[], hostiles=[], downed=[], things=[], errors=[], weather="Clear")
    def advance(self, ticks): pass
    def save(self, save): return {"save": save, "confirmed": True}
    def stage(self, scene, bay): return scene

    def read(self, scene, staged):
        split = SR.Split()
        split.run("left", boom)
        out = {"a": split.unread("a", "left"), "b": dict(value="PASS", evidence={"r": 1})}
        return split.mark(out, {"a": "left", "b": "right"})


def t_a_step_error_is_a_rehearsal_fault():
    spec = dict(mod="Example", null_ticks=120, scenes=[dict(name="quiet", bars=["a", "b"], disturbs=["none"], size=[20, 20],
                                                            interferers=["fire"])])
    out = R.rehearse(_Game(), copy.deepcopy(spec), "same")
    row = out["scenes"]["quiet"]
    check("the other bar of the scene is read", row["readings"]["b"]["value"] == "PASS", row)
    faults = [f for f in out["fault_list"] if f["phase"] == "read"]
    check("the step's error is one read fault with its cause text", len(faults) == 1 and "planted read error" in faults[0]["why"]
          and "failure_text" in faults[0].get("reading", {}), out["fault_list"])
    check("the scene is not COMPLETE", out["state"] != "COMPLETE", out["state"])


def t_the_census_reads_split_declarations():
    with tempfile.TemporaryDirectory() as root:
        os.makedirs(os.path.join(root, "design/concepts/Mod/version"))
        os.makedirs(os.path.join(root, "src/RimMandrake/Mod"))
        for name, body in (("whole.py", "def read(s, st): pass\n"), ("split.py", 'SPLIT_READ = "run by run"\n'),
                           ("some.py", "SPLIT_READ = {'s_some': 'parts'}\n"), ("core.py", "a, SPLIT_READ = 1, CORE.X\n"),
                           ("empty.py", 'SPLIT_READ = ""\n'), ("shared.py", 'SPLIT_READ = "member by member"\n'),
                           ("reexport.py", "import shared as _core\nstage, read = _core.stage, _core.read\n")):
            Path(root, "src/RimMandrake/Mod", name).write_text(body)
        scenes = [dict(name=n, bars=["x", "y"], module="src/RimMandrake/Mod/%s.py" % m)
                  for n, m in (("s_whole", "whole"), ("s_split", "split"), ("s_some", "some"), ("s_other", "some"),
                               ("s_core", "core"), ("s_empty", "empty"), ("s_reexport", "reexport"))]
        Path(root, "design/concepts/Mod/version/range.json").write_text(__import__("json").dumps(dict(scenes=scenes)))
        out = subprocess.check_output([sys.executable, str(HERE / "modcheck/first_fault_census.py"), root], text=True)
    check("whole, a dict that leaves the scene out, and an empty reason stay whole (3 of 7); a re-exported read of a "
          "split core is split", "with 2+ bars: 7; of those one raise in read() leaves all unread: 3" in out, out)


def t_a_forwarding_wrapper_counts_and_a_kept_flag_does_not():
    with tempfile.TemporaryDirectory() as root:
        folder = os.path.join(root, "src", "RimMandrake", "Sample")
        os.makedirs(folder)
        Path(folder, "validation.py").write_text(
            "import contextlib\n"
            "@contextlib.contextmanager\ndef _comp(t, name, **kw):\n    with t.component(name, **kw) as tt:\n        yield tt\n"
            "@contextlib.contextmanager\ndef _keep(t, name, independent=False, **kw):\n"
            "    with t.component(name, **kw) as tt:\n        yield tt\n"
            '@suite.chain("a")\ndef a(t):\n    with _comp(t, "A"): pass\n    with _comp(t, "B", independent=True): pass\n'
            '@suite.chain("b")\ndef b(t):\n    with _keep(t, "A"): pass\n    with _keep(t, "B", independent=True): pass\n')
        out = subprocess.check_output([sys.executable, str(HERE / "modcheck/first_fault_census.py"), root], text=True)
    check("a forwarding wrapper's rows count and its flag runs; a wrapper that keeps the flag does not",
          "with 2+ rows: 2; of those stop at the first FAIL (no independent row): 1" in out
          and "still scored after a first-row FAIL (independent): 1" in out, out)


def t_each_split_reader_loses_only_the_raised_steps_bars():
    for reader in (t_directsun_run_that_raises_loses_only_its_bars, t_wrecked_run_that_raises_goes_home,
                   t_utilitycreatures_keeps_claims_before_the_error, t_leaningscrub_runway_part_that_raises,
                   t_home_reload_failure_is_local, t_wrecked_repin_timeout_is_local,
                   t_leaningscrub_home_part_that_raises, t_leaningscrub_weather_group_that_raises,
                   t_leaningscrub_sweetline_family_that_raises):
        reader()


def t_only_rejects_an_unknown_test():
    name = "t_a_step_that_raises_is_its_own_typo"
    run = subprocess.run([sys.executable, __file__, "--only", name], capture_output=True, text=True)
    check("an unknown test fails and names the selector", run.returncode != 0 and name in run.stderr
          and "all passed" not in run.stdout, (run.returncode, run.stdout, run.stderr))


TESTS = (t_only_rejects_an_unknown_test,
         t_a_step_that_raises_is_its_own, t_a_poisoning_fault_still_stops, t_a_site_stop_keeps_the_finished_steps, t_an_unread_bar_carries_its_error,
         t_a_step_error_is_a_rehearsal_fault, t_each_split_reader_loses_only_the_raised_steps_bars,
         t_the_census_reads_split_declarations, t_a_forwarding_wrapper_counts_and_a_kept_flag_does_not)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", choices=[fn.__name__ for fn in TESTS])
    only = parser.parse_args(argv).only
    for fn in TESTS:
        if only and fn.__name__ != only:
            continue
        print(fn.__name__)
        fn()
    print("FAIL: %s" % FAILURES if FAILURES else "all passed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
