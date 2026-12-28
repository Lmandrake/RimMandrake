#!/usr/bin/env python3
"""selftest_tidal_lock_guard.py -- offline proof for TIDAL_LOCK_FIX_PRESET_NAME_WAS_MISSING.

    python3 src/RimMandrake/Utils/selftest_tidal_lock_guard.py

No game, no bridge. Checks:
  1. the guard is wired: both C# files in the mod csproj, the kernel in the C# SelfTest csproj (which compiles the
     REAL RM_TidalLockPresetKernel.cs and sweeps its truth table), the setting
     tidalLockPresetGuard defaults on, is saved, and has a checkbox; the guard writes the line the readers parse.
  1b. the truth table is RUN: selftest_sun_heat.py builds and runs the C# SelfTest, and its tidal lock preset guard
     case must print PASS and the child must exit 0. A build that broke, a crash or no such line is a FAIL; a run the machine stopped before the
     table (no dotnet, rsync ENOMEM, WSL could not launch the exe, the inner cap) is UNMEASURED. Neither is ever a pass.
  1c. that routing is run, not assumed: kernel() and main() of a private copy of this file meet a stubbed subprocess.run,
     and source mutants of the copy (the unmeasured block deleted, the cap, stderr, exit code, summary) must each go red.
  2. harvest_log.py's `tidallock` check fires on a MOVING SUN line and on nothing else.
  3. tidal_lock_readback.py parses and judges the guard's line (locked, restored, unlocked, absent).
  4. the remake runbook's S13/G12 name the dev start save of record (canon.yml planet.start_savegame), and the
     PAINT-made originals that loaded unlocked are named only as gone.
  1c. every type/member the guard reaches by AccessTools.TypeByName resolves in the real workshop Alien Worlds and
     Worldbuilder 1.6 DLLs (dnfile metadata), with five misnaming mutants caught.
  5. the live proof file can measure A1: a live-site line loads a fixture save (that save, when the Saves folder is
     readable, reads TidallyLocked with NO worldPresetName), live-mods names CreatureBehaviors, the stager is told the
     three workshop packageIds A1 reads, and the proof line runs the readback with --expect-restored. Without these the
     round ran A1 20 times on a game with no Alien Worlds and no save loaded and measured nothing (2026-11-03).
"""
import contextlib
import io
import os
import re
import subprocess
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
SRC = os.path.join(REPO, "src", "RimMandrake", "CreatureBehaviors", "Source")
FAILS = []


def check(ok, what):
    print(("PASS  " if ok else "FAIL  ") + what)
    if not ok:
        FAILS.append(what)


def read(*p):
    with open(os.path.join(*p), encoding="utf-8-sig") as fh:
        return fh.read()


def wiring():
    proj = read(SRC, "RM_CreatureBehaviors.csproj")
    check('<Compile Include="RM_TidalLockPresetKernel.cs" />' in proj and '<Compile Include="RM_TidalLockPresetGuard.cs" />' in proj,
          "mod csproj compiles the kernel and the guard")
    st = read(SRC, "SelfTest", "RimMandrakeCreatureBehaviors.SunHeat.SelfTest.csproj")
    check('<Compile Include="..\\RM_TidalLockPresetKernel.cs" />' in st, "C# SelfTest compiles the real kernel")
    prog = read(SRC, "SelfTest", "Program.cs")
    check("RM_TidalLockPresetKernel.PresetToRestore" in prog, "C# SelfTest sweeps PresetToRestore")
    mod = read(SRC, "RM_CreatureBehaviorsMod.cs")
    check("public static bool tidalLockPresetGuard = true;" in mod, "setting tidalLockPresetGuard defaults on")
    check('Scribe_Values.Look(ref tidalLockPresetGuard, "tidalLockPresetGuard", true);' in mod, "setting is saved, default on")
    check("ref tidalLockPresetGuard," in mod, "setting has a checkbox")
    check('"tidalLockPresetGuard"' in mod.split("Group(list, \"Pinned sun and false shade\"")[1].split("\n")[0],
          "setting is in its settings group (reset/search)")
    guard = read(SRC, "RM_TidalLockPresetGuard.cs")
    check('LinePrefix = "[RM CreatureBehaviors] planet lock at load: "' in guard, "guard writes the parsed line prefix")
    for field in ('"saved="', '" preset="', '" backend="', '" current="', '" lockPatches="', '" action="', "MOVING SUN"):
        check(field in guard, "guard line carries %s" % field)
    check("priority = Priority.Last" in guard, "load postfix runs after Alien Worlds' PostSaveLoadHook")
    check("LoadSaveMode.LoadingVars" in guard, "saved planet type captured while loading vars")


KERNEL_CASE = "tidal lock preset guard: restores only a locked save with no preset on Worldbuilder"


from unmeasured_exit import UNMEASURED_PHRASE  # noqa: E402  the runner reads the same one
BUILD_BROKE = re.compile(r"\berror (CS|MSB)\d+|Build FAILED")
# What the machine says when the exe never got to run. Read only on the LAST line (stderr follows stdout there), so an
# interop retry that succeeded earlier cannot hide a real crash after it.
ENV_MARKS = ("env/build failure", "UtilAcceptVsock", UNMEASURED_PHRASE)
UNMEASURED_KERNEL = []
KERNEL_WHAT = "C# SelfTest RAN the PresetToRestore truth table and it passed"


def kernel_verdict(out, timed_out=False, returncode=0):
    """Output and exit status of selftest_sun_heat.py -> "pass" | "fail" | "unmeasured"."""
    lines = out.splitlines()
    passed = [l for l in lines if l.startswith("PASS ") and KERNEL_CASE in l]
    failed = [l for l in lines if l.startswith("FAIL ") and KERNEL_CASE in l]
    if failed or len(passed) > 1:
        return "fail"
    if passed:
        return "fail" if returncode else "pass"
    if BUILD_BROKE.search(out):
        return "fail"
    last = out.strip().splitlines()[-1] if out.strip() else ""
    return "unmeasured" if timed_out or any(m in last for m in ENV_MARKS) else "fail"


def kernel_verdicts():
    """The cases that decide whether a night's red is the code or the machine."""
    ok = "PASS  %s\n" % KERNEL_CASE
    env = "staged build of X failed (rc=23) - env/build failure, not a selftest verdict"
    vsock = "<3>WSL (1 - ) ERROR: UtilAcceptVsock:273: accept4 failed 110"
    for want, out, timed, what in (
            ("pass", ok, False, "the case printed PASS"),
            ("pass", vsock + "\nretry\n" + ok, False, "an interop retry that recovered is still the case's PASS"),
            ("fail", "FAIL  %s\n" % KERNEL_CASE, False, "the case printed FAIL"),
            ("fail", ok + ok, False, "the case printed twice"),
            ("fail", ok + "FAIL  %s\n" % KERNEL_CASE, False, "a PASS beside a FAIL"),
            ("fail", "Build succeeded.\nPASS  other case\n", False, "the table ran and the case is gone"),
            ("fail", "", False, "no output at all, no reason given"),
            ("fail", "x.cs(1,1): error CS1002: ; expected\n" + env, False, "a compile error wearing the env line"),
            ("fail", vsock + "\nretry\nUnhandled exception. Boom", False, "a crash after a recovered interop retry"),
            ("unmeasured", "rsync failed (23)\n" + env, False, "rsync ENOMEM in the stage (the night of 2026-11-03)"),
            ("unmeasured", "Build succeeded.\n" + vsock, False, "WSL never launched the exe"),
            ("unmeasured", "dotnet.exe not found; " + UNMEASURED_PHRASE, False, "no toolchain"),
            ("unmeasured", "", True, "the inner cap fired")):
        check(kernel_verdict(out, timed) == want, "kernel verdict %s: %s" % (want, what))
    sun = read(HERE, "selftest_sun_heat.py")
    check("run_interop(cmd" in sun or "run_interop_captured(cmd" in sun,
          "selftest_sun_heat.py launches dotnet run through winbuild.run_interop or run_interop_captured (retries WSL's launch)")


def kernel():
    """Build and run the C# SelfTest (it compiles the real RM_TidalLockPresetKernel.cs) and require its sweep to pass."""
    timed_out = False
    returncode = 0
    try:
        res = subprocess.run([sys.executable, os.path.join(HERE, "selftest_sun_heat.py")],
                             capture_output=True, text=True, timeout=480)
        out = res.stdout + "\n" + res.stderr
        returncode = res.returncode
    except subprocess.TimeoutExpired:
        out, timed_out = "", True
    verdict = kernel_verdict(out, timed_out, returncode)
    what = KERNEL_WHAT
    if verdict == "unmeasured":
        UNMEASURED_KERNEL.append(what)
        print("%s: the machine stopped the C# SelfTest before its table; tail: %r" % (UNMEASURED_PHRASE, out.strip()[-400:]))
        return
    for l in out.splitlines():
        if l.startswith("FAIL ") and KERNEL_CASE in l:
            print("      " + l[:400])
    check(verdict == "pass", what)
    if verdict != "pass":
        print("      (C# SelfTest did not pass; child exit %s; tail: %r)" % (returncode, out.strip()[-400:]))


LOCKED_OK = ("[RM CreatureBehaviors] planet lock at load: saved=TidallyLocked preset=(none) backend=Worldbuilder "
             "current=TidallyLocked lockPatches=True action=restored")
LOCKED_PRESET = ("[RM CreatureBehaviors] planet lock at load: saved=TidallyLocked preset=TidallyLocked backend=Worldbuilder "
                 "current=TidallyLocked lockPatches=True action=none")
MOVING = ("[RM CreatureBehaviors] planet lock at load: saved=TidallyLocked preset=(none) backend=Worldbuilder "
          "current=Default lockPatches=False action=off -- MOVING SUN: the save is tidally locked, the loaded planet is not")
QUICKTEST = ("[RM CreatureBehaviors] planet lock at load: saved=(none) preset=(none) backend=Worldbuilder "
             "current=Default lockPatches=False action=none")


def harvest():
    import harvest_log
    rows = [c for c in harvest_log.CHECKS if c[0] == "tidallock"]
    check(len(rows) == 1 and rows[0][3] == 0, "harvest_log has one tidallock check, baseline 0")
    if not rows:
        return
    rx = re.compile(rows[0][2])
    lines = [LOCKED_OK, LOCKED_PRESET, MOVING, QUICKTEST, "Loading game from file X with mods:", "sun rises"]
    check(harvest_log.count(lines, rx) == 1, "tidallock counts the MOVING SUN line only (1 of 6 synthetic lines)")
    check(harvest_log.count([MOVING], rx) == 1 and harvest_log.count([LOCKED_OK, QUICKTEST], rx) == 0,
          "tidallock: unlocked locked-save is red, a restored load and a quicktest world are not")


def readback():
    import tidal_lock_readback as r
    d = r.parse_line(LOCKED_OK)
    check(d == {"saved": "TidallyLocked", "preset": "(none)", "backend": "Worldbuilder", "current": "TidallyLocked",
                "lockPatches": "True", "action": "restored"}, "readback parses every field of the guard line")
    check(r.parse_line("Loading game from file X") is None, "readback ignores other lines")
    check(r.judge_line(d, expect_restored=True)[0] == r.PASS, "restored + locked passes --expect-restored")
    check(r.judge_line(r.parse_line(LOCKED_PRESET), expect_restored=False)[0] == r.PASS, "locked save with preset passes")
    check(r.judge_line(r.parse_line(LOCKED_PRESET), expect_restored=True)[0] == r.FAIL,
          "--expect-restored fails a load the guard did not have to fix (wrong fixture loaded)")
    check(r.judge_line(r.parse_line(MOVING))[0] == r.FAIL, "unlocked load fails")
    check(r.judge_line(r.parse_line(QUICKTEST))[0] == r.FAIL, "a Default planet fails (not locked)")
    check(r.judge_line(None)[0] == r.UNMEASURED, "no guard line is UNMEASURED, not a pass")
    import tempfile
    with tempfile.NamedTemporaryFile("w", suffix=".log", delete=False, encoding="utf-8") as fh:
        fh.write(MOVING + "\nnoise\n" + LOCKED_OK + "\nmore noise\n")
    try:
        check(r.last_load_line(fh.name) == d, "readback takes the LAST load line in the log")
        check(r.main(["--log", fh.name, "--no-bridge", "--expect-restored"]) == r.PASS, "main --no-bridge exits 0 on a locked log")
    finally:
        os.unlink(fh.name)
    bridge(r)


def bridge(r):
    """bridge_reads() against a stubbed client: the three answers decide the verdict, a failed read is never a pass."""
    import live_def_check
    real = live_def_check._bridge
    ok = lambda v: ({"success": True, "result": v}, None)
    absent = ({"success": False, "message": "Type not found: Worldbuilder.World_ExposeData_Patch"}, None)

    def run(cur, patched, preset):
        answers = {"get_Current": cur, "HasAnyPatches": patched, "get_WorldPresetName": preset}
        live_def_check._bridge = lambda tool, params, timeout, read_only_static=False: (
            answers[params["method"]] if read_only_static else (None, "exit 3: REFUSING 'jawa/static_call'"))
        try:
            return r.bridge_reads()[0]
        finally:
            live_def_check._bridge = real
    check(run(ok("TidallyLocked"), ok(True), ok("TidallyLocked")) == r.PASS, "bridge: locked + patched + preset passes")
    check(run(ok("TidallyLocked"), ok(True), absent) == r.PASS, "bridge: no Worldbuilder (type not found) passes on Current alone")
    check(run(ok("Default"), ok(False), ok("null")) == r.FAIL, "bridge: Default planet fails")
    check(run(ok("TidallyLocked"), ok(True), ok("null")) == r.FAIL, "bridge: locked now but no preset name (next save loses it) fails")
    check(run(ok("TidallyLocked"), ok(True), (None, "timeout")) == r.UNMEASURED, "bridge: a preset read that did not finish is UNMEASURED")
    check(run(ok("TidallyLocked"), ok(True), ({"success": False, "message": "Invoke threw"}, None)) == r.UNMEASURED,
          "bridge: a preset read that failed for another reason is UNMEASURED, not 'no Worldbuilder'")
    check(run((None, "no bridge"), ok(True), ok("TidallyLocked")) == r.UNMEASURED, "bridge: no answer is UNMEASURED")
    # RELENTLESS_LIVE_FIX_GAME_UP_NOTHING_MEASURED: the stub refuses an undeclared static call as the client does, so a
    # pass above also proves every read declares itself read-only (else the client's guard refused it, exit 3)


def runbook():
    import yaml  # noqa: canon.yml is YAML
    canon = yaml.safe_load(read(REPO, "infrastructure", "state", "canon.yml"))
    start = canon["planet"]["start_savegame"]
    start = start if isinstance(start, str) else (start.get("file") or start.get("name") or str(start))
    stem = os.path.basename(start).replace(".rws", "")
    rb = read(REPO, "design", "RimMandrake", "world_remake_2026-10-19", "06_remake_runbook.md")
    rows = {m.group(1): m.group(0) for m in re.finditer(r"^\| (S13|G12) \|.*$", rb, re.M)}
    check(set(rows) == {"S13", "G12"}, "runbook has rows S13 and G12")
    for k, row in rows.items():
        check(stem in row, "runbook %s names the dev start save of record %s" % (k, stem))
        check("TIDAL_LOCK_FIX_PRESET_NAME_WAS_MISSING" in row, "runbook %s cites the item" % k)


import sys as _sys; _sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from game_paths import LOCALLOW  # noqa: E402
SAVES = LOCALLOW + "/Saves"
WORKSHOP_NEEDS = ("7f.alienworlds", "7f.alienworlds.tidallylocked", "ferny.Worldbuilder")


def live_proof_file(text=None, saves=SAVES):
    """The live_proofs file -> list of what is missing for A1 to measure (empty = measurable)."""
    # the round's OWN parsers, so this reads the file exactly as the live round does
    sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "rimflow"))
    import proof_lines as R
    if text is None:
        text = read(REPO, "infrastructure", "state", "live_proofs", "TIDAL_LOCK_FIX_PRESET_NAME_WAS_MISSING.txt")
    gaps = []
    lines = text.splitlines()
    proofs = [m for m in (R.PROOF_LINE.match(l) for l in lines) if m]
    sites = [m for m in (R.SITE_LINE.match(l) for l in lines) if m]
    cmd = lambda m: m.group("cmd1") or m.group("cmd2")
    cid = lambda m: m.group("cid1") or m.group("cid2")
    a1 = [cmd(m) for m in proofs if cid(m) == "A1"]
    if not (len(a1) == 1 and "tidal_lock_readback.py" in a1[0] and "--expect-restored" in a1[0]):
        gaps.append("proof: one live-proof A1 running tidal_lock_readback.py --expect-restored")
    site = [cmd(m) for m in sites if cid(m) == "A1"]
    save = re.search(r"live_site\.py\s+--save\s+(\S+)", site[0]) if len(site) == 1 else None
    if not save:
        gaps.append("site: one live-site A1 that loads a save (live_site.py --save NAME)")
    elif os.path.isdir(saves):
        path = os.path.join(saves, save.group(1) + ".rws")
        try:
            with open(path, encoding="utf-8", errors="replace") as fh:
                head = fh.read()  # whole file: worldPresetName sits past 6 MB in the canon start save
        except OSError:
            head = None
        if head is None:
            gaps.append("site: the save %s is not in the Saves folder" % save.group(1))
        else:
            t = re.search(r"<alienWorldsFrameworkPlanetType>\s*([^<\s]*)", head)
            if not (t and t.group(1) == "TidallyLocked"):
                gaps.append("site: %s does not read alienWorldsFrameworkPlanetType TidallyLocked" % save.group(1))
            if re.search(r"<worldPresetName>\s*[^<\s]", head):
                gaps.append("site: %s carries a worldPresetName, so the guard has nothing to restore" % save.group(1))
    else:
        print("NOTE  Saves folder unreadable here: the fixture's shape is not checked")
    if "CreatureBehaviors" not in R.live_mods(text):
        gaps.append("mods: live-mods names CreatureBehaviors")
    comments = "\n".join(l for l in lines if l.lstrip().startswith("#"))
    for pid in WORKSHOP_NEEDS:
        if not re.search(r"(?<![\w.])%s(?![\w.])" % re.escape(pid), comments):
            gaps.append("stager: the load note names %s" % pid)
    return gaps


def live_proofs():
    gaps = live_proof_file()
    check(not gaps, "live proof file can measure A1%s" % ("" if not gaps else ": missing " + "; ".join(gaps)))
    good = read(REPO, "infrastructure", "state", "live_proofs", "TIDAL_LOCK_FIX_PRESET_NAME_WAS_MISSING.txt")
    # the instrument sees: each mutant of the real file must be caught
    mutants = {
        "no live-site": "\n".join(l for l in good.splitlines() if not l.startswith("live-site")),
        "site loads a quicktest": good.replace("--save rm_proof_atmosphere", "--biome TemperateForest"),
        "site loads a save with a preset": good.replace("rm_proof_atmosphere", "ASHKARR_DEV_START_2026-10-20_PARITY_QUIET_R3"),
        "site loads a missing save": good.replace("rm_proof_atmosphere", "rm_no_such_save_xyz"),
        "no live-mods": "\n".join(l for l in good.splitlines() if not l.startswith("live-mods")),
        "no Worldbuilder in the note": good.replace("ferny.Worldbuilder", "ferny.Other"),
        "no tidallylocked in the note": good.replace("7f.alienworlds.tidallylocked", "7f.other"),
        "proof without --expect-restored": good.replace(" --expect-restored", ""),
    }
    for name, text in mutants.items():
        g = live_proof_file(text)
        if name in ("site loads a save with a preset", "site loads a missing save") and not os.path.isdir(SAVES):
            print("NOTE  mutant not checkable without the Saves folder: %s" % name)
            continue
        check(bool(g), "live proof mutant caught: %s" % name)


WORKSHOP = os.environ.get("RM_WORKSHOP_ROOT", "/mnt/c/Program Files (x86)/Steam/steamapps/workshop/content/294100")
# the 1.6 assemblies the game loads: Alien Worlds (7f.alienworlds) and Worldbuilder (ferny.Worldbuilder)
THIRD_PARTY_DLLS = ("3626210061/1.6/Assemblies/AlienWorlds.dll", "3522102833/1.6/Assemblies/Worldbuilder.dll")
REFLECT_RE = re.compile(r'AccessTools\.(Field|Property|Method)\(AccessTools\.TypeByName\("([^"]+)"\),\s*"([^"]+)"')


def third_party_members():
    """{"Ns.Type": set of field and method names} read from the real workshop DLLs' metadata, or None if unreadable."""
    try:
        import dnfile
    except ImportError:
        return None
    types = {}
    for rel in THIRD_PARTY_DLLS:
        path = os.path.join(WORKSHOP, rel)
        if not os.path.isfile(path):
            return None
        pe = dnfile.dnPE(path)
        for t in pe.net.mdtables.TypeDef:
            names = types.setdefault("%s.%s" % (t.TypeNamespace, t.TypeName), set())
            names.update(str(f.row.Name) for f in t.FieldList if f.row)
            names.update(str(m.row.Name) for m in t.MethodList if m.row)
    return types


def unresolved(guard, types):
    """The guard's AccessTools.TypeByName reflections that name no such type/member in the real DLLs ([] = all resolve)."""
    refs = REFLECT_RE.findall(guard)
    if not refs:
        return ["no AccessTools.TypeByName reflection found in the guard"]
    bad = []
    for kind, typ, member in refs:
        want = {"Field": member, "Method": member, "Property": "get_" + member}[kind]
        if typ not in types:
            bad.append("type %s" % typ)
        elif want not in types[typ]:
            bad.append("%s.%s" % (typ, want))
    return bad


def reflected_names():
    """Every type/member the guard reaches by name resolves in the shipped Alien Worlds / Worldbuilder 1.6 DLLs.
    A wrong name makes AccessTools return null and the guard a SILENT no-op on the full list (Conductor triage
    2026-11-03 suspected exactly this for AlienWorlds.PlanetTypeManager)."""
    types = third_party_members()
    check(types is not None, "workshop DLLs readable by dnfile under %s (unreadable is a FAIL, never a pass)" % WORKSHOP)
    if types is None:
        return
    guard = read(SRC, "RM_TidalLockPresetGuard.cs")
    bad = unresolved(guard, types)
    check(not bad, "every guard reflection resolves in the real DLLs%s" % ("" if not bad else ": " + ", ".join(bad)))
    check(len(REFLECT_RE.findall(guard)) >= 5, "guard reflects the 5 third-party members (current, Current, UpdateActive, backend, WorldPresetName)")
    mutants = {
        "wrong namespace": guard.replace('"AlienWorlds.PlanetTypeManager"', '"AlienWorldsFramework.PlanetTypeManager"', 1),
        "wrong field": guard.replace('"current")', '"curent")', 1),
        "wrong property": guard.replace('"WorldPresetName")', '"PresetName")', 1),
        "wrong method": guard.replace('"UpdateActive"', '"UpdateActives"', 1),
        "wrong backend type": guard.replace('"AlienWorlds.AlienWorldsFramework"', '"AlienWorlds.Framework"', 1),
    }
    for name, text in mutants.items():
        check(text != guard and bool(unresolved(text, types)), "reflection mutant caught: %s" % name)


def main():
    wiring()
    reflected_names()
    kernel_verdicts()
    kernel_routing()
    kernel()
    harvest()
    readback()
    runbook()
    live_proofs()
    print("%s: %d failed" % ("FAIL" if FAILS else "UNMEASURED" if UNMEASURED_KERNEL else "PASS", len(FAILS)))
    return 1 if FAILS else 0


def _routed(source, stub):
    """Run main() of a private copy of this file with subprocess.run stubbed and every other step off, so the answer is
    what kernel() and main() themselves route, and this run's own FAILS and UNMEASURED_KERNEL stay untouched."""
    ns = {"__name__": "tidal_guard_copy", "__file__": os.path.abspath(__file__)}
    exec(compile(source, "tidal_guard_copy", "exec"), ns)
    ns["subprocess"] = types.SimpleNamespace(run=stub, TimeoutExpired=subprocess.TimeoutExpired)
    for step in ("wiring", "reflected_names", "kernel_verdicts", "kernel_routing", "harvest", "readback", "runbook", "live_proofs"):
        ns[step] = lambda: None
    shown = io.StringIO()
    with contextlib.redirect_stdout(shown):
        rc = ns["main"]()
    return ns, shown.getvalue(), rc


def _route_problems(source, stdout, stderr, cap, want, returncode=0):
    """Why the copy from `source` routed this stubbed C# run wrongly; empty when it answered `want`."""
    calls = []

    def stub(cmd, **kw):
        calls.append((cmd, kw))
        if cap:
            raise subprocess.TimeoutExpired(cmd, kw.get("timeout"))
        return types.SimpleNamespace(stdout=stdout, stderr=stderr, returncode=returncode)

    try:
        ns, shown, rc = _routed(source, stub)
    except Exception as e:  # noqa: BLE001 - an escaped TimeoutExpired or a broken copy is a wrong answer, not a crash
        return ["raised %r" % e]
    lines = shown.splitlines()
    problems = []

    def need(ok, why):
        if not ok:
            problems.append(why)
    need(len(calls) == 1, "kernel() launched %d times" % len(calls))
    if calls:
        cmd, kw = calls[0]
        need(cmd[-1].endswith("selftest_sun_heat.py"), "kernel() ran %r" % cmd[-1])
        need(kw.get("capture_output") and kw.get("text") and kw.get("timeout"), "kernel() run is not captured and capped")
    fail_line, pass_line = "FAIL  " + KERNEL_WHAT, "PASS  " + KERNEL_WHAT
    stated = {"unmeasured": ([], [KERNEL_WHAT], "UNMEASURED: 0 failed", 0),
              "pass": ([], [], "PASS: 0 failed", 0),
              "fail": ([KERNEL_WHAT], [], "FAIL: 1 failed", 1)}[want]
    need(ns["FAILS"] == stated[0], "FAILS is %r" % ns["FAILS"])
    need(ns["UNMEASURED_KERNEL"] == stated[1], "UNMEASURED_KERNEL is %r" % ns["UNMEASURED_KERNEL"])
    need(lines[-1:] == [stated[2]], "summary is %r" % lines[-1:])
    need(rc == stated[3], "exit %r" % rc)
    need((UNMEASURED_PHRASE in shown) == (want == "unmeasured"), "phrase printed: %s" % (UNMEASURED_PHRASE in shown))
    need(lines.count(pass_line) == (1 if want == "pass" else 0), "C# PASS line x%d" % lines.count(pass_line))
    need(lines.count(fail_line) == (1 if want == "fail" else 0), "C# FAIL line x%d" % lines.count(fail_line))
    return problems


def kernel_routing():
    """kernel_verdict() is pure, so kernel_verdicts() cannot see kernel() ignore its answer: drive kernel() and main()
    themselves. Without its unmeasured block the night's alarm line returns while a healthy machine stays green."""
    ok = "PASS  %s\n" % KERNEL_CASE
    bad = "FAIL  %s\n" % KERNEL_CASE
    env = "staged build of X failed (rc=23) - env/build failure, not a selftest verdict\n"
    vsock = "<3>WSL (1 - ) ERROR: UtilAcceptVsock:273: accept4 failed 110\n"
    routes = (
        ("the night's rsync ENOMEM", "rsync failed (23)\n", env, False, "unmeasured"),
        ("WSL never launched the exe", "Build succeeded.\n", vsock, False, "unmeasured"),
        ("no toolchain", "", "dotnet.exe not found; %s\n" % UNMEASURED_PHRASE, False, "unmeasured"),
        ("the inner cap fired", "", "", True, "unmeasured"),
        ("the case printed PASS", ok, "", False, "pass"),
        ("a recovered interop retry", ok, vsock, False, "pass"),
        ("the case printed FAIL", bad, "", False, "fail"),
        ("a compile error wearing the env line", "x.cs(1,1): error CS1002: ; expected\n", env, False, "fail"),
        ("a crash with no table", "", "Unhandled exception. Boom\n", False, "fail"),
        ("the case is gone", "Build succeeded.\nPASS  other case\n", "", False, "fail"))
    source = read(os.path.abspath(__file__))
    before = len(FAILS)
    problems = _route_problems(source, ok, "Unhandled exception. Boom\n", False, "fail", returncode=1)
    check(not problems, "kernel routing fail: child crashed after PASS%s" %
          (" -> " + "; ".join(problems) if problems else ""))

    def wrong(text):
        return [name for name, out, err, cap, want in routes if _route_problems(text, out, err, cap, want)]
    for name, out, err, cap, want in routes:
        problems = _route_problems(source, out, err, cap, want)
        check(not problems, "kernel routing %s: %s%s" % (want, name, " -> " + "; ".join(problems) if problems else ""))
    verdict_line = 'check(verdict == "pass", what)'
    summary = '"FAIL" if FAILS else "UNMEASURED" if UNMEASURED_KERNEL else "PASS"'
    block = ('    if verdict == "unmeasured":\n        UNMEASURED_KERNEL.append(what)\n'
             '        print("%s: the machine stopped the C# SelfTest before its table; tail: %r" '
             '% (UNMEASURED_PHRASE, out.strip()[-400:]))\n        return\n')
    mutants = (
        ("kernel()'s unmeasured block deleted (the checker's mutant)", block, ""),
        ("the cap reads as no reason given", 'out, timed_out = "", True', 'out, timed_out = "", False'),
        ("kernel() does not catch the cap", "except subprocess.TimeoutExpired:", "except ZeroDivisionError:"),
        ("stderr is dropped", 'out = res.stdout + "\\n" + res.stderr', "out = res.stdout"),
        ("unmeasured is not recorded", "        UNMEASURED_KERNEL.append(what)\n", ""),
        ("the runner's phrase is not printed", "% (UNMEASURED_PHRASE, out.strip()[-400:])", '% ("stopped", out.strip()[-400:])'),
        ("a failing table passes", verdict_line, "check(True, what)"),
        ("a passing table fails", verdict_line, "check(False, what)"),
        ("kernel() runs another script", 'os.path.join(HERE, "selftest_sun_heat.py")', 'os.path.join(HERE, "selftest_other.py")'),
        ("kernel() has no cap", "capture_output=True, text=True, timeout=480", "capture_output=True, text=True"),
        ("main() skips kernel()", "    kernel()\n    harvest()", "    harvest()"),
        ("a failure exits 0", "return 1 if FAILS else 0", "return 0"),
        ("unmeasured exits 1", "return 1 if FAILS else 0", "return 1 if FAILS or UNMEASURED_KERNEL else 0"),
        ("the summary calls unmeasured a pass", summary, '"FAIL" if FAILS else "PASS"'),
        ("the summary calls unmeasured a fail", summary, '"FAIL" if FAILS or UNMEASURED_KERNEL else "PASS"'))
    for name, old, new in mutants:
        # The first occurrence only, and it must sit above this function: the table holds the same strings.
        real = source.find(old) != -1 and source.find(old) < source.find("def _routed(")
        caught = wrong(source.replace(old, new, 1)) if real else []
        check(bool(caught), "kernel routing mutant caught: %s" % name)
    # The strings the verdict waits for are written by other files; a reworded one would re-arm the alarm.
    marks = (("env/build failure", "selftest_winstage.py", "the stage's env line"),
             ('INTEROP_LAUNCH_FAILED = "UtilAcceptVsock"', "winbuild.py", "WSL's launch mark"))
    for mark, where, what in marks:
        check(mark in read(HERE, where), "kernel routing: %s still reads as ENV_MARKS expects, in %s" % (what, where))
    check(len(FAILS) == before, "kernel routing pinned: every stubbed run and every mutant answered as it must")


if __name__ == "__main__":
    sys.exit(main())
