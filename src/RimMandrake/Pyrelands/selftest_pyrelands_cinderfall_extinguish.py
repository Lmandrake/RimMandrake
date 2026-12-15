#!/usr/bin/env python3
"""selftest_pyrelands_cinderfall_extinguish.py -- acceptance test for HARNESS_REPAIR_CAUSE_F6CADE57_3.

Sighting: testq J20261207T103522Z-ddd1a9 (Pyrelands 0.3.0 with Ignition 0.2.0, chains=cinderfall).
Four interlocked harness faults turned a normal cinderfall run into a colonist burn-down RESTART:
  1. JawaBenchEventTools.cs jawa/map_fire(action='extinguish') called bare Fire.Destroy() without
     DamageDefOf.Extinguish and without clearing RM_IgnitionMapComponent.fireEdge or airborne embers.
     With Ignition loaded, TickFire() treats bare Destroy() as a naturally shrunken flame and
     immediately respawns every cell in fireEdge.Fires (7005 extinguished -> 7017 burning 1000 ticks
     later under AshFall with 0 lightning strikes).
  2. Pyrelands/validation.py _sky_windows called _things(t, 'Fire', limit=FIRE_ROWS_KEPT-len(rows))
     (<=5) to sample diagnostic rows; _things() aborts on isCompleteList=False, turning any window
     with >5 fires into UNMEASURED before _extinguish() or health_profile stop runs.
  3. _sky() waited 4500 ticks before extinguishing leftover fires; _sky_lightning left weather locked
     to Cinderfall; and _ten_cinderfall/three_skies_from_noon ran _ten_noon_hour (up to 24h) without
     clearing weather to Clear or extinguishing fires, burning and downing Human75828 before
     skies_noon was saved.
  4. blackrain_wash_vs_clear_patch then called _load_site_save('skies_noon') unconditionally, going to
     the main menu before failing because skies_noon was never saved, stranding the game at Entry.

python3 src/RimMandrake/Pyrelands/selftest_pyrelands_cinderfall_extinguish.py   exit 0 PASS, 1 FAIL.
"""
import contextlib
import importlib.util
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from xml.sax.saxutils import quoteattr
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
EVENT_TOOLS = os.path.join(ROOT, "src", "RimMandrake", "bridgetools", "JawaBench.BridgeTools", "JawaBenchEventTools.cs")
VALIDATION = os.path.join(ROOT, "src", "RimMandrake", "Pyrelands", "validation.py")

FAILS = []


def check(name, ok, detail=""):
    if ok:
        print("  PASS  %s" % name)
    else:
        print("  FAIL  %s%s" % (name, " :: %s" % (detail,) if detail else ""))
        FAILS.append((name, detail))


def _load_validation(mod_name="pyre_val_cinderfall_ext"):
    utils = os.path.join(ROOT, "src", "RimMandrake", "Utils")
    if utils not in sys.path:
        sys.path.insert(0, utils)
    spec = importlib.util.spec_from_file_location(mod_name, VALIDATION)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_map_fire_extinguish_clears_ignition():
    text = open(EVENT_TOOLS, encoding="utf-8").read()
    m = re.search(r"public static async Task<object> MapFire\b.*?(?=\n\s*\[Tool\()", text, re.S)
    check("MapFire method found in JawaBenchEventTools.cs", m is not None)
    if not m:
        return
    body = m.group(0)
    check("MapFire extinguish routes Fire removal through DamageDefOf.Extinguish",
          "DamageDefOf.Extinguish" in body and "TakeDamage" in body,
          "bare f.Destroy() bypasses Ignition's Patch_Extinguish_Apply")
    check("MapFire extinguish clears Ignition fireEdge/embers in rect when Ignition is loaded",
          "RM_IgnitionMapComponent" in text and "fireEdge" in text and "embers" in text
          and ("ExtinguishIgnition" in body or "ClearIgnition" in body or "RM_IgnitionMapComponent" in body),
          "MapFire does not clear RM_IgnitionMapComponent.fireEdge and airborne embers")


def test_map_fire_clears_live_kernel_state(text=None):
    """Execute MapFire against real front and ember kernels in a minimal offline host."""
    text = Path(EVENT_TOOLS).read_text(encoding="utf-8") if text is None else text
    methods = re.search(r"private static string ExtinguishIgnitionFrontInRect\b.*?(?=\n\s*\[Tool\()", text, re.S)
    entry = re.search(r"public static async Task<object> MapFire\b.*?(?=\n\s*\[Tool\()", text, re.S)
    check("MapFire and its Ignition helper found for the behavior check", methods and entry)
    if not methods or not entry:
        return
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Utils")) if "winbuild" not in sys.modules else None
    import winbuild  # noqa: E402   # a lost WSL launch of dotnet.exe is retried there
    ignition = Path(ROOT) / "src/RimMandrake/Ignition/Source"
    fixture = Path(__file__).resolve().with_name("Source") / "SelfTest/BridgeExtinguishFixture.cs.txt"
    # A machine with no Linux dotnet (SteveDesktop: only C:\Program Files\dotnet) runs Windows dotnet.exe, which cannot read
    # the WSL ext4 tree: the sources are copied into a folder on the Windows build stage and named relatively there.
    dotnet = shutil.which("dotnet") or (os.path.expanduser("~/.dotnet/dotnet")
                                        if os.path.isfile(os.path.expanduser("~/.dotnet/dotnet")) else winbuild.dotnet_exe())
    on_windows = dotnet.endswith(".exe")
    stage = None
    if on_windows:
        sys.path.insert(0, os.path.join(ROOT, "src", "RimMandrake", "Utils"))
        from rmpaths import rm_str  # noqa: E402
        stage = Path(os.environ.get("WINBUILD_ROOT", rm_str("build")))
        stage.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="bridge_extinguish_", dir=stage) as tmp:
        project = Path(tmp) / "Fixture.csproj"
        door = Path(ROOT) / "src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchMainQueue.cs"   # ctx.OnMain
        sources = sorted((ignition / "Kernel").glob("*.cs")) + [ignition / "SelfTest/FakeWorld.cs", fixture, door]
        if on_windows:
            (Path(tmp) / "src").mkdir()
            for i, src in enumerate(sources):
                shutil.copyfile(src, Path(tmp) / "src" / ("%03d_%s" % (i, src.name)))
            includes = ["src\\*.txt"]   # the copied .cs files sit in the project folder: the SDK compiles them by default
        else:
            includes = [str(ignition / "Kernel/*.cs"), str(ignition / "SelfTest/FakeWorld.cs"), str(fixture), str(door)]
        project.write_text(
            '<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType>'
            '<TargetFramework>net8.0</TargetFramework><RollForward>Major</RollForward></PropertyGroup><ItemGroup>'
            + "".join("<Compile Include=%s />" % quoteattr(p) for p in includes)
            + "</ItemGroup></Project>", encoding="utf-8")
        (Path(tmp) / "Bridge.cs").write_text(
            "using System; using System.Collections; using System.Collections.Generic; using System.Linq; "
            "using System.Reflection; using System.Threading; using System.Threading.Tasks; "
            "using RimBridgeServer.Sdk; using JawaBench.BridgeTools; "
            "static partial class Bridge {\n" + methods.group() + "\n" + entry.group() + "\n}", encoding="utf-8")
        env = {
            **os.environ,
            "DOTNET_CLI_UI_LANGUAGE": "en-US",
            "DOTNET_SYSTEM_GLOBALIZATION_INVARIANT": "1",
            "DOTNET_ROLL_FORWARD": os.environ.get("DOTNET_ROLL_FORWARD", "Major"),
            "DOTNET_NOLOGO": "1",
        }
        proj_arg = winbuild.win(str(project)) if on_windows else str(project)
        result = winbuild.run_interop_captured([dotnet, "run", "--project", proj_arg], cwd=tmp, env=env, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
    check("MapFire removes the in-rect front and ember through the landing tick",
          result.returncode == 0 and "PASS: in-rect front and ember cleared through landing" in result.stdout,
          result.stdout)


class _FakeComp:
    def __init__(self, name):
        self.name = name
        self.verdict = "PASS"
        self.detail = ""
        self.surprises = None


class _FakeRunner:
    """Minimal fake runner exercising validation._things, _sky, _sky_windows, _sky_lightning, _ten_cinderfall."""

    def __init__(self, handler, start_hour=18.0, refuse_save=None):
        self.handler = handler
        self.session = None
        self.watch = None
        self.upstream_failed = False
        self.components = []
        self.calls = []
        self.anchor = (225, 225)
        self.hour = start_hour
        self.weather = "RM_FE_Weather_Cinderfall"
        self._why = None
        self.saved = set()
        self.refuse_save = refuse_save

    def bridge_call(self, tool, **kw):
        self.calls.append((tool, dict(kw)))
        if tool == "jawa/weather_set":
            if kw.get("weather"):
                self.weather = kw["weather"]
            elif kw.get("unlock"):
                self.weather = "Clear"
            return {"success": True}
        if tool == "rimworld/save_game":
            if kw.get("saveName") == self.refuse_save:
                return {"success": False, "error": "fixture refused save"}
            self.saved.add(kw.get("saveName"))
            return {"success": True}
        if tool == "jawa/map_info":
            return {"success": True, "sizeX": 250, "sizeZ": 250, "mapBiome": "RM_Pyrelands", "mapId": 1}
        if tool == "jawa/glow_at":
            return {"success": True, "hour": self.hour}
        if tool == "jawa/map_fire":
            return {"success": True, "firesExtinguished": 0}
        return self.handler(tool, kw)

    @contextlib.contextmanager
    def component(self, name, **kw):
        c = _FakeComp(name)
        self.components.append(c)
        try:
            yield self
        except Exception as e:
            c.verdict = "UNMEASURED" if type(e).__name__ == "_Unmeasured" else "FAIL"
            c.detail = str(e)
            if type(e).__name__ != "_Unmeasured":
                self.upstream_failed = True

    def screenshot(self, **kw):
        self.calls.append(("screenshot", dict(kw)))

    def _record(self, *a, **kw):
        pass


def test_sky_windows_allows_truncated_sample_and_keeps_strict_default():
    v = _load_validation("pyre_val_cf_1")

    # 1. Default _things() MUST still refuse truncated lists (do not weaken full-list guard).
    t_strict = _FakeRunner(lambda tool, kw: {
        "success": True, "things": [{"id": "Fire1"}], "countMatched": 12, "isCompleteList": False
    })
    saved_live = v._live
    v._live = lambda t: True
    strict_raised = False
    try:
        try:
            v._things(t_strict, "Fire", limit=5)
        except (v.ExpectationFailed, v._Unmeasured):
            strict_raised = True
    finally:
        v._live = saved_live
    check("_things(allow_truncated=False) still aborts on isCompleteList=False", strict_raised)

    # 2. _sky_lightning with >5 fires per window (isCompleteList=False, countMatched=12) MUST NOT abort.
    strikes_by_sky = {v.ASHFALL: [0] * v.SKY_WINDOWS, v.CINDERFALL: [1, 2] + [0] * (v.SKY_WINDOWS - 2)}
    fires_by_sky = {v.ASHFALL: [0] * v.SKY_WINDOWS, v.CINDERFALL: [12, 24] + [0] * (v.SKY_WINDOWS - 2)}
    state = {"window": 0, "calls": 0}

    def handle(tool, kw):
        if tool == "jawa/health_profile":
            act = kw.get("action")
            if act == "start":
                state["calls"] = 0
                return {"success": True, "profile": {"status": "running", "refused": [],
                                                     "methods": [{"method": kw.get("methods"), "calls": 0}]}}
            if act == "status":
                return {"success": True, "profile": {"status": "running", "refused": [],
                                                     "methods": [{"method": v.STRIKE_METHOD, "calls": state["calls"]}]}}
            return {"success": True, "profile": {"status": "stopped"}}
        if tool == "jawa/list_things":
            n = fires_by_sky[t.weather][state["window"] - 1]
            lim = kw.get("limit", 500)
            things = [{"id": "Fire%d" % i, "def": "Fire", "x": 10 + i, "z": 10} for i in range(min(n, lim))]
            return {"success": True, "things": things, "countMatched": n, "scanned": 1000,
                    "isCompleteList": n <= lim}
        return {"success": True}

    t = _FakeRunner(handle)
    # The decorated chain ends the storm through the session even when component calls are latched.
    t.session = t
    t.call = t.bridge_call
    extinguished_windows = []

    def fake_wait(runner, ticks, fast=None):
        runner.calls.append(("wait", {"ticks": ticks, "weather": runner.weather}))
        if ticks == v.SKY_WINDOW_TICKS:
            state["calls"] += strikes_by_sky[runner.weather][state["window"]]
            state["window"] += 1

    orig_sky = v._sky

    def wrap_sky(runner, w):
        state["window"] = 0
        return orig_sky(runner, w)

    orig_ext = v._extinguish

    def track_ext(runner):
        extinguished_windows.append((runner.weather, state["window"]))
        return orig_ext(runner)

    patched = {
        "_live": lambda r: True,
        "_pad": lambda r, pad: None,
        "_ten_cinderfall": lambda r: None,
        "_weather_pair": lambda *args: None,
        "_on_site": lambda r: None,
        "_vitals": lambda r: None,
        "_heat_guarded": lambda r: False,
        "_sky_def_leg": lambda r, c: None,
        "_isolate": lambda r: None,
        "_wait": fake_wait,
        "_sky": wrap_sky,
        "_extinguish": track_ext,
    }
    saved = {k: getattr(v, k) for k in patched}
    try:
        for k, fn in patched.items():
            setattr(v, k, fn)
        v.cinderfall(t)
        # Unlock alone leaves the storm current. One Clear transition still leaves it as lastWeather.
        weather_calls = [kw for tool, kw in t.calls if tool == "jawa/weather_set"]
        check("cinderfall ends the lightning lock and clears both weather slots",
              weather_calls[-3:] == [{"unlock": True}, {"weather": "Clear"}, {"weather": "Clear"}]
              and t.weather == "Clear", weather_calls)
    finally:
        for k, fn in saved.items():
            setattr(v, k, fn)

    comp = t.components[-1]
    check("cinderfall_lightning PASSES when a window has >5 fires (truncated diagnostic sample)",
          comp.verdict == "PASS", (comp.verdict, comp.detail))
    stops = [kw for tool, kw in t.calls if tool == "jawa/health_profile" and kw.get("action") == "stop"]
    check("cinderfall_lightning stops health_profile on both legs", len(stops) == 2, stops)
    cinder_win_ext = [w for sky, w in extinguished_windows if sky == v.CINDERFALL and w in (1, 2)]
    check("cinderfall_lightning extinguishes every burning window", cinder_win_ext == [1, 2], extinguished_windows)


def test_sky_extinguishes_before_settle_and_sky_windows_finally():
    v = _load_validation("pyre_val_cf_2")
    events = []
    t = _FakeRunner(lambda tool, kw: {"success": True})
    patched = {
        "_live": lambda r: True,
        "_wait": lambda r, n, fast=None: events.append(("wait", n)),
        "_extinguish": lambda r: events.append(("extinguish", r.weather)),
    }
    saved = {k: getattr(v, k) for k in patched}
    try:
        for k, fn in patched.items():
            setattr(v, k, fn)
        v._sky(t, v.ASHFALL)
    finally:
        for k, fn in saved.items():
            setattr(v, k, fn)
    check("_sky extinguishes BEFORE SKY_SETTLE_TICKS wait as well as after",
          events == [("extinguish", v.ASHFALL), ("wait", v.SKY_SETTLE_TICKS), ("extinguish", v.ASHFALL)],
          events)

    # _sky_windows must stop health_profile and extinguish even if _wait raises mid-loop
    events2 = []
    t2 = _FakeRunner(lambda tool, kw: {
        "success": True,
        "profile": {"status": "running", "refused": [], "methods": [{"method": v.STRIKE_METHOD, "calls": 0}]}
    })

    def boom(r, n, fast=None):
        raise RuntimeError("governor_stop")

    patched2 = {
        "_live": lambda r: True,
        "_wait": boom,
        "_extinguish": lambda r: events2.append("extinguish"),
    }
    saved2 = {k: getattr(v, k) for k in patched2}
    raised = False
    try:
        for k, fn in patched2.items():
            setattr(v, k, fn)
        try:
            v._sky_windows(t2)
        except RuntimeError:
            raised = True
    finally:
        for k, fn in saved2.items():
            setattr(v, k, fn)
    stopped = any(tool == "jawa/health_profile" and kw.get("action") == "stop" for tool, kw in t2.calls)
    check("_sky_windows finally stops health_profile and extinguishes on mid-loop abort",
          raised and stopped and "extinguish" in events2, (raised, stopped, events2))


def test_ten_cinderfall_clears_before_noon_and_guards_missing_save():
    v = _load_validation("pyre_val_cf_3")

    # Case A: entering three_skies_from_noon at hour 18.0 with weather stuck on Cinderfall.
    # Before the first wait of _ten_noon_hour, weather must be Clear and fires extinguished.
    first_wait_state = {}
    t = _FakeRunner(lambda tool, kw: {"success": True}, start_hour=18.0)

    def fake_wait(r, n, fast=None):
        if not first_wait_state:
            exts = [c for c in r.calls if c[0] == "jawa/map_fire" and c[1].get("action") == "extinguish"]
            first_wait_state["weather"] = r.weather
            first_wait_state["extinguished_before_wait"] = len(exts)
        r.hour = 10.5

    patched = {
        "_live": lambda r: True,
        "_wait": fake_wait,
        "_load_site_save": lambda r, name: r.calls.append(("load_site_save", {"name": name})),
        "_depth": lambda r, rect: 1.0 if r.weather == "Clear" else 0.2,
    }
    saved = {k: getattr(v, k) for k in patched}
    try:
        for k, fn in patched.items():
            setattr(v, k, fn)
        v._ten_cinderfall(t)
    finally:
        for k, fn in saved.items():
            setattr(v, k, fn)
    check("three_skies_from_noon sets Clear and extinguishes BEFORE _ten_noon_hour wait",
          first_wait_state.get("weather") == "Clear" and first_wait_state.get("extinguished_before_wait", 0) >= 1,
          first_wait_state)

    # Case B: if three_skies_from_noon aborts before saving skies_noon, blackrain_wash_vs_clear_patch
    # must NOT call _load_site_save('skies_noon') (which goes to main menu and strands the game at Entry).
    v2 = _load_validation("pyre_val_cf_4")
    load_calls = []
    t2 = _FakeRunner(lambda tool, kw: {"success": True}, start_hour=18.0)

    def fail_noon(r, lo=10, hi=14):
        raise v2.ExpectationFailed("simulated abort before save_game")

    patched2 = {
        "_live": lambda r: True,
        "_ten_noon_hour": fail_noon,
        "_load_site_save": lambda r, name: load_calls.append(name),
    }
    saved2 = {k: getattr(v2, k) for k in patched2}
    try:
        for k, fn in patched2.items():
            setattr(v2, k, fn)
        v2._ten_cinderfall(t2)
    finally:
        for k, fn in saved2.items():
            setattr(v2, k, fn)
    wash_comp = [c for c in t2.components if c.name == "blackrain_wash_vs_clear_patch"]
    check("blackrain_wash_vs_clear_patch skips _load_site_save('skies_noon') and marks UNMEASURED when unsaved",
          not load_calls and wash_comp and wash_comp[0].verdict == "UNMEASURED",
          (load_calls, [(c.name, c.verdict, c.detail) for c in t2.components]))


    # Case C: the save call is reached, but the bridge refuses it.
    t3 = _FakeRunner(lambda tool, kw: {"success": True}, start_hour=10.5, refuse_save="skies_noon")
    load_calls.clear()
    patched2["_ten_noon_hour"] = lambda r, *a: None
    try:
        for k, fn in patched2.items():
            setattr(v2, k, fn)
        v2._ten_cinderfall(t3)
    finally:
        for k, fn in saved2.items():
            setattr(v2, k, fn)
    verdicts = {c.name: c.verdict for c in t3.components}
    check("a refused skies_noon save leaves both legs UNMEASURED without a reload",
          ("rimworld/save_game", {"saveName": "skies_noon"}) in t3.calls
          and not load_calls and verdicts.get("three_skies_from_noon") == "UNMEASURED"
          and verdicts.get("blackrain_wash_vs_clear_patch") == "UNMEASURED",
          (load_calls, verdicts))


def test_negative_control_detector_intact():
    sys.path.insert(0, os.path.join(ROOT, "src", "RimMandrake", "Utils", "testq"))
    import retest
    sighting = {
        "outcome": "DONE",
        "rows": [
            {"chain": "cinderfall", "row": "cinderfall_distinct", "verdict": "PASS", "validity": None, "detail": ""},
            {"chain": "cinderfall", "row": "three_skies_from_noon", "verdict": "UNMEASURED", "validity": "invalid",
             "detail": "UNMEASURED: RESTART (damage to the test, not a verdict): Human75828 was downed during the row"},
        ],
    }
    ok, why = retest.repaired_by(sighting, "HARNESS_REPAIR_CAUSE_F6CADE57_3")
    check("negative control: sighting with RESTART downed still fails retest.repaired_by", not ok, (ok, why))


def main():
    test_map_fire_extinguish_clears_ignition()
    test_map_fire_clears_live_kernel_state()
    test_sky_windows_allows_truncated_sample_and_keeps_strict_default()
    test_sky_extinguishes_before_settle_and_sky_windows_finally()
    test_ten_cinderfall_clears_before_noon_and_guards_missing_save()
    test_negative_control_detector_intact()
    print("selftest_pyrelands_cinderfall_extinguish: %s (%d failure(s))" % (
        "PASS" if not FAILS else "FAIL", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    raise SystemExit(main())
