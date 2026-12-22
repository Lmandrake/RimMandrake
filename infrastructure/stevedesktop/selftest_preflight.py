#!/usr/bin/env python3
"""selftest_preflight.py - preflight.py (RIMMANDRAKE_TESTQ_PREFLIGHT_REFUSE_BEFORE_THE_GAME) against the REAL modset_builder.

Cases: no marker; mid-swap valid (live == tier_md5: no refusal, marker untouched); marker whose before-copy is gone
(the 2026-11-12 stale marker) -> moved aside + noted, fix off -> refusal; live list neither tier nor before-copy (the
2026-11-06 case); stale marker with live == before-copy (not a refusal); a DLL that no longer matches its C# (temp git
repo); a proofs clause without its `live-proof` line; TESTQ_PREFLIGHT=0; and the worker: a refusal ends the job
REFUSED/PREFLIGHT with no attempt spawned. Each is meant to fail with the check removed (see MUTANT below).
"""
import contextlib
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
RUNNER = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(RUNNER, "src", "RimMandrake", "Utils", "testq"))
import preflight as P  # noqa: E402
import schema as S  # noqa: E402

FAILS = []


def check(ok, what):
    print(("PASS " if ok else "FAIL ") + what)
    if not ok:
        FAILS.append(what)


def md5(path):
    return hashlib.md5(open(path, "rb").read()).hexdigest()


def tier_job(tier="pyrelands"):
    return {"id": "J1", "item": "X", "mod": "RM_Pyrelands", "profile": "tier:" + tier, "source_sha": "0" * 40,
            "selector": {"chains": ["a"]}}


MB = P.load_modset_builder(RUNNER)
check(MB is not None, "real modset_builder imports")


def world(kind):
    """-> (config, backups) for a swap scenario."""
    t = tempfile.mkdtemp(prefix="pf_world_")
    bk = os.path.join(t, "backups")
    os.makedirs(bk)
    cfg = os.path.join(t, "ModsConfig.xml")
    owner = "<ModsConfigData><activeMods><li>ludeon.rimworld</li><li>owner.mod</li></activeMods></ModsConfigData>"
    tierl = "<ModsConfigData><activeMods><li>ludeon.rimworld</li><li>tier.mod</li></activeMods></ModsConfigData>"
    other = "<ModsConfigData><activeMods><li>ludeon.rimworld</li><li>hand.edited</li></activeMods></ModsConfigData>"
    before = os.path.join(bk, "ModsConfig.before-tier-x.xml")
    open(before, "w").write(owner)
    tpath = os.path.join(t, "tier.xml")
    open(tpath, "w").write(tierl)
    marker = {"tier": "x", "before": os.path.basename(before), "md5": md5(before), "tier_md5": md5(tpath)}
    if kind == "none":
        os.remove(before)
        return cfg_w(cfg, owner), bk
    open(os.path.join(bk, MB.SWAP_MARKER), "w").write(json.dumps(marker))
    if kind == "mid":
        return cfg_w(cfg, tierl), bk
    if kind == "stale_owner_back":
        return cfg_w(cfg, owner), bk
    if kind == "before_gone":
        os.remove(before)
        return cfg_w(cfg, other), bk
    if kind == "neither":
        return cfg_w(cfg, other), bk
    raise ValueError(kind)


def cfg_w(cfg, text):
    open(cfg, "w").write(text)
    return cfg


def run_swap(kind, env=None):
    cfg, bk = world(kind)
    r = P.check_swap_marker(tier_job(), MB, cfg, bk, fix=(env or {}).get("fix", True))
    return r, bk


marker_of = lambda bk: os.path.join(bk, MB.SWAP_MARKER)  # noqa: E731
(r, bk) = run_swap("none")
check(r == (None, None), "no marker: nothing to do")
(r, bk) = run_swap("mid")
check(r == (None, None) and os.path.exists(marker_of(bk)), "mid-swap valid (live == tier list): no refusal, marker untouched")
(r, bk) = run_swap("stale_owner_back")
check(r == (None, None) and os.path.exists(marker_of(bk)), "stale marker but the owner's list is back: the real swap proceeds, no refusal")
(r, bk) = run_swap("before_gone")
check(r[0] is None and r[1] and "moved aside" in r[1] and not os.path.exists(marker_of(bk))
      and any(f.startswith(MB.SWAP_MARKER + ".stale-") for f in os.listdir(bk)),
      "before-copy gone (2026-11-12): marker moved aside to .stale-*, fix noted, no refusal")
(r, bk) = run_swap("neither")
check(r[0] is None and r[1] and not os.path.exists(marker_of(bk)), "live list neither tier nor before (2026-11-06): moved aside, noted")
(r, bk) = run_swap("before_gone", {"fix": False})
check(r[0] and "swap marker blocks" in r[0] and os.path.exists(marker_of(bk)), "fix off: refusal names the marker, marker left in place")
# an unreadable marker is also what take_before_copy refuses
cfg, bk = world("mid")
open(marker_of(bk), "w").write("{not json")
r = P.check_swap_marker(tier_job(), MB, cfg, bk, fix=True)
check(r[0] is None and r[1] and not os.path.exists(marker_of(bk)), "unreadable marker: moved aside")
# non-tier job: never looks
j = tier_job()
j["profile"] = "default"
cfg, bk = world("before_gone")
check(P.check_swap_marker(j, MB, cfg, bk) == (None, None) and os.path.exists(marker_of(bk)), "non-tier job: marker untouched")

# check(): whole-entry behaviour, env switches
cfg, bk = world("before_gone")
res = P.check(tier_job(), RUNNER, clone=tempfile.mkdtemp(), config=cfg, backups=bk, env={"TESTQ_PREFLIGHT": "0"})
check(res["refused"] == [] and os.path.exists(marker_of(bk)), "TESTQ_PREFLIGHT=0: nothing runs")
cfg, bk = world("before_gone")
res = P.check(tier_job(), RUNNER, clone=tempfile.mkdtemp(), config=cfg, backups=bk, env={"TESTQ_PREFLIGHT_MARKER_FIX": "0"})
check(any(n == "swap_marker" for n, _ in res["refused"]) and "swap_marker" in P.note_of(res), "marker fix off through check(): refused, named in note")
cfg, bk = world("before_gone")
res = P.check(tier_job(), RUNNER, clone=tempfile.mkdtemp(), config=cfg, backups=bk, env={})
check(not [x for x in res["refused"] if x[0] == "swap_marker"] and res["fixed"], "check(): marker fixed, listed in fixed")

# dll_current + proof_lines on a temp git repo
repo = tempfile.mkdtemp(prefix="pf_repo_")
G = ["git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@t"]


def git(*a):
    return subprocess.run(G + list(a), capture_output=True, text=True, check=True).stdout.strip()


git("init", "-q", "-b", "main")
md = os.path.join(repo, "src", "RimMandrake", "M")
os.makedirs(os.path.join(md, "About"))
os.makedirs(os.path.join(md, "Source"))
os.makedirs(os.path.join(md, "Assemblies"))
os.makedirs(os.path.join(repo, "infrastructure", "state", "live_proofs"))
open(os.path.join(md, "About", "About.xml"), "w").write("<ModMetaData><packageId>mandrake.x.m</packageId></ModMetaData>")
open(os.path.join(md, "Source", "A.cs"), "w").write("class A{}\n")
open(os.path.join(md, "Source", "M.csproj"), "w").write(
    '<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><AssemblyName>M</AssemblyName></PropertyGroup></Project>\n')
open(os.path.join(md, "Assemblies", "M.dll"), "wb").write(b"MZ")
open(os.path.join(repo, "infrastructure", "state", "live_proofs", "X.txt"), "w").write("live-proof P1: do thing\n")
sys.path.insert(0, os.path.join(RUNNER, "src", "RimMandrake", "Utils"))
import dll_source_stamp as D  # noqa: E402
sha = lambda b: hashlib.sha256(b).hexdigest()  # noqa: E731
STAMP = "src/RimMandrake/M/Assemblies/M.dll.srchash"
open(os.path.join(repo, STAMP), "w").write("# project: RimMandrake/M/Source/M.csproj\n# dll: %s\n%s A.cs\n" % (
    sha(b"MZ"), sha(b"class A{}\n")))
git("add", "-A")
git("commit", "-q", "-m", "base")
base = git("rev-parse", "HEAD")
job = {"id": "J2", "item": "X", "mod": "M", "profile": "default", "source_sha": base, "selector": {"chains": ["a"]}}
r = P.check_dll_current(job, repo)
check(r == (None, None), "dll_current: DLL matches its source -> no refusal (got %r)" % (r,))
open(os.path.join(md, "Source", "A.cs"), "w").write("class A{int x;}\n")
git("commit", "-q", "-am", "edit source, no rebuild")
job2 = dict(job, source_sha=git("rev-parse", "HEAD"))
r = P.check_dll_current(job2, repo)
check(r[0] and "older than its source" in r[0], "dll_current: edited C# without a rebuild -> refusal")
git("revert", "--no-edit", "HEAD")
open(os.path.join(md, "Source", "B.cs"), "w").write("class B{}\n")
git("add", "-A")
git("commit", "-q", "-m", "new source file")
r = P.check_dll_current(dict(job, source_sha=git("rev-parse", "HEAD")), repo)
check(r[0] and "older than its source" in r[0], "dll_current: new .cs file compiled but not in the stamp -> refusal")
r = P.check(dict(job2), RUNNER, clone=repo, config=os.path.join(tempfile.mkdtemp(), "none"), backups=tempfile.mkdtemp(), env={})
check(any(n == "dll_current" for n, _ in r["refused"]), "check(): dll_current refusal reaches the result")

# proof_lines
pj = {"id": "J3", "item": "X", "mod": "M", "profile": "default", "source_sha": base,
      "selector": {"proofs": ["P1"]}}
check(P.check_proof_lines(pj, repo) is None, "proof_lines: clause with its line -> ok")
pj2 = dict(pj, selector={"proofs": ["P1", "P9"]})
w = P.check_proof_lines(pj2, repo)
check(w and "P9" in w, "proof_lines: missing clause named")
check(P.check_proof_lines(dict(pj, item="NOPE"), repo), "proof_lines: no proofs file -> refusal")
check(P.check_proof_lines(job, repo) is None, "proof_lines: a chains job is not checked")


# audio_driver (RIMMANDRAKE_DISABLE_STEVE_SONIC_STUDIO_DRIVER_SOUND_IS_UNUSED): the Sonic Studio driver's silent return is refused
class Out:
    def __init__(self, rc, out, err=""):
        self.returncode, self.stdout, self.stderr = rc, out, err


def fake_runner(reg, sc):
    return lambda argv, **kw: reg if argv[0].endswith("reg.exe") else sc


REG4 = Out(0, "\nHKEY_LOCAL_MACHINE\\SYSTEM\\CurrentControlSet\\Services\\AVoluteSS3Vad\n    Start    REG_DWORD    0x4\n\n")
REG3 = Out(0, REG4.stdout.replace("0x4", "0x3"))
REGNONE = Out(1, "", "ERROR: The system was unable to find the specified registry key or value.\n")
SCSTOP = Out(1062, "\nSERVICE_NAME: AVoluteSS3Vad\n        TYPE               : 1  KERNEL_DRIVER\n        STATE              : 1  STOPPED\n")
SCRUN = Out(0, SCSTOP.stdout.replace("1  STOPPED", "4  RUNNING"))
SCNONE = Out(1060, "[SC] EnumQueryServicesStatus:OpenService FAILED 1060:\n\nThe specified service does not exist as an installed service.\n")
check(P.read_driver(runner=fake_runner(REG4, SCSTOP)) == (4, "STOPPED"), "read_driver: Start=4, STOPPED")
check(P.read_driver(runner=fake_runner(REG3, SCRUN)) == (3, "RUNNING"), "read_driver: Start=3, RUNNING")
check(P.read_driver(runner=fake_runner(REGNONE, SCNONE)) == (None, "ABSENT"), "read_driver: no such service")
for bad, what in ((Out(5, "", "Access is denied."), "reg.exe error"), (Out(0, "garbage"), "reg.exe no Start line")):
    try:
        P.read_driver(runner=fake_runner(bad, SCSTOP))
        check(False, "read_driver raises on " + what)
    except ValueError:
        check(True, "read_driver raises on " + what)
try:
    P.read_driver(runner=fake_runner(REG4, Out(0, "nothing")))
    check(False, "read_driver raises on sc.exe with no STATE")
except ValueError:
    check(True, "read_driver raises on sc.exe with no STATE")
check([P.driver_verdict(*x) for x in ((4, "STOPPED"), (None, "ABSENT"), (3, "RUNNING"), (4, "RUNNING"), (3, "STOPPED"), (None, "STOPPED"))]
      == ["OFF", "ABSENT", "LOADED", "LOADED", "ENABLED", "ENABLED"], "driver_verdict table")
check(P.check_audio_driver(lambda: (4, "STOPPED")) == (None, None), "audio_driver: off -> no refusal")
check(P.check_audio_driver(lambda: (None, "ABSENT")) == (None, None), "audio_driver: no such driver (Archmagi) -> no refusal")
r = P.check_audio_driver(lambda: (3, "RUNNING"))
check(r[0] and "LOADED" in r[0] and "/d 4" in r[0], "audio_driver: loaded -> refusal naming the cure")
r = P.check_audio_driver(lambda: (3, "STOPPED"))
check(r[0] and "re-enabled" in r[0], "audio_driver: re-enabled, not yet loaded -> refusal")


def blind():
    raise OSError("no interop")


r = P.check_audio_driver(blind)
check(r[0] is None and r[1] and "cannot read" in r[1], "audio_driver: unreadable -> skipped, never refused")
nojob = {"id": "J2", "item": "X", "mod": "RM_Nothing", "profile": "full", "source_sha": "0" * 40, "selector": {"chains": ["a"]}}
noclone = tempfile.mkdtemp()
res = P.check(nojob, RUNNER, clone=noclone, env={}, audio_read=lambda: (3, "RUNNING"))
check(any(n == "audio_driver" for n, _ in res["refused"]) and "audio_driver" in P.note_of(res), "check(): a loaded driver is refused, named in note")
res = P.check(nojob, RUNNER, clone=noclone, env={"TESTQ_PREFLIGHT_AUDIO_DRIVER": "0"}, audio_read=lambda: (3, "RUNNING"))
check(not [x for x in res["refused"] if x[0] == "audio_driver"], "TESTQ_PREFLIGHT_AUDIO_DRIVER=0: the driver check does not run")
res = P.check(nojob, RUNNER, clone=noclone, env={}, audio_read=lambda: (4, "STOPPED"))
check(not [x for x in res["refused"] if x[0] == "audio_driver"], "check(): driver off -> no audio_driver refusal")
res = P.check(nojob, RUNNER, clone=noclone, env={}, audio_read=blind)
check(any(s.startswith("audio_driver: cannot read") for s in res["skipped"]), "check(): unreadable driver state is listed in skipped")

# rimbridge_version (HARNESS_REPAIR_CAUSE_4C678AD7, 2026-12-07): Steve1 and Steve2 cut over to RimWorld 1.7 with local
# Mods/3727949765 still on RimBridgeServer 2.3.0 (supportedVersions 1.6 only); get_ui_layout timed out on every
# Dialog_NewFactionSpawning modal in Pyrelands. A local brrainz.rimbridgeserver that lacks the game's version is refused.
def fake_game(version_text=None, rb_versions=None, rb_vdirs=(), folder="3727949765"):
    d = tempfile.mkdtemp(prefix="pf_game_")
    if version_text is not None:
        open(os.path.join(d, "Version.txt"), "w").write(version_text + "\n")
    mods = os.path.join(d, "Mods")
    os.makedirs(mods, exist_ok=True)
    if rb_versions is not None:
        rb = os.path.join(mods, folder)
        os.makedirs(os.path.join(rb, "About"), exist_ok=True)
        sv = "".join("<li>%s</li>" % v for v in rb_versions)
        open(os.path.join(rb, "About", "About.xml"), "w").write(
            "<ModMetaData><packageId>brrainz.rimbridgeserver</packageId><modVersion>2.3.0</modVersion>"
            "<supportedVersions>%s</supportedVersions></ModMetaData>" % sv)
        for vd in rb_vdirs:
            os.makedirs(os.path.join(rb, vd), exist_ok=True)
    return d


rb_stale = fake_game("1.7.5028 rev893", rb_versions=("1.6",), rb_vdirs=("1.6",))
rb_fresh = fake_game("1.7.5028 rev893", rb_versions=("1.6", "1.7"), rb_vdirs=("1.6", "1.7"))
rb_missing_vdir = fake_game("1.7.5028 rev893", rb_versions=("1.6", "1.7"), rb_vdirs=("1.6",))
rb_empty_versions = fake_game("1.7.5028 rev893", rb_versions=(), rb_vdirs=("1.7",))
rb_named = fake_game("1.7.5028 rev893", rb_versions=("1.6",), rb_vdirs=("1.6",), folder="RimBridgeServer")
rb_workshop = fake_game("1.7.5028 rev893", rb_versions=None)
rb_nover = fake_game(None, rb_versions=("1.6",), rb_vdirs=("1.6",))

r = P.check_rimbridge_version(RUNNER, game_dir=rb_stale)
check(r[0] and "brrainz.rimbridgeserver" in r[0] and "1.7" in r[0] and "sync_test_mods.py" in r[0],
      "rimbridge_version: 1.6-only RimBridgeServer on a 1.7 game -> refused naming the cure")
check(P.check_rimbridge_version(RUNNER, game_dir=rb_fresh) == (None, None),
      "rimbridge_version: 1.7 RimBridgeServer on a 1.7 game -> no refusal")
r = P.check_rimbridge_version(RUNNER, game_dir=rb_missing_vdir)
check(r[0] and "1.7" in r[0] and "sync_test_mods.py" in r[0],
      "rimbridge_version: 1.7 declared without 1.7/ folder when 1.6/ exists -> refused")
r = P.check_rimbridge_version(RUNNER, game_dir=rb_empty_versions)
check(r[0] and "missing RimWorld 1.7" in r[0],
      "rimbridge_version: explicitly empty supportedVersions is refused even with a matching directory")
r = P.check_rimbridge_version(RUNNER, game_dir=rb_named)
check(r[0] and "brrainz.rimbridgeserver" in r[0],
      "rimbridge_version: located by packageId even when folder name is not 3727949765")
r = P.check_rimbridge_version(RUNNER, game_dir=rb_workshop)
check(r[0] is None and r[1], "rimbridge_version: no local copy (Workshop game) -> skipped, never refused")
r = P.check_rimbridge_version(RUNNER, game_dir=rb_nover)
check(r[0] is None and r[1], "rimbridge_version: unreadable Version.txt -> skipped, never refused")
res = P.check(nojob, RUNNER, clone=noclone, env={}, audio_read=lambda: (4, "STOPPED"), game_dir=rb_stale)
check(any(n == "rimbridge_version" for n, _ in res["refused"]) and "rimbridge_version" in P.note_of(res),
      "check(): stale RimBridgeServer is refused, named in note")
res = P.check(nojob, RUNNER, clone=noclone, env={"TESTQ_PREFLIGHT_RIMBRIDGE_VERSION": "0"},
              audio_read=lambda: (4, "STOPPED"), game_dir=rb_stale)
check(not [x for x in res["refused"] if x[0] == "rimbridge_version"],
      "TESTQ_PREFLIGHT_RIMBRIDGE_VERSION=0: the RimBridgeServer check does not run")

rb_default = fake_game("1.6.4633", rb_versions=("1.6",), rb_vdirs=("1.6",))
with patch.dict(sys.modules, {"game_paths": SimpleNamespace(GAME_DIR=rb_default)}):
    res = P.check(nojob, RUNNER, clone=noclone, env={"TESTQ_MODS_DIR": os.path.join(rb_stale, "Mods")},
                  audio_read=lambda: (4, "STOPPED"))
check(any(n == "rimbridge_version" for n, _ in res["refused"]),
      "check(): TESTQ_MODS_DIR selects the stale 1.7 install over the compatible default install")

# display_sleep (HARNESS_REPAIR_CAUSE_4C678AD7_2, 2026-12-07): on RimWorld 1.7 (Waylith), Win32Platform.OnPowerSetting
# sets DisplayOff=true on GUID_CONSOLE_DISPLAY_STATE=0, which sets _occluded=true and skips FrameRenderer.CaptureFrame()
# (both OnGUI and screenshots) while OnUpdate keeps answering the bridge. SteveDesktop's 30-min VIDEOIDLE made
# rimworld/get_ui_layout time out on Dialog_NewFactionSpawning even with RimBridgeServer 2.8.0.
PCFG_0 = Out(0, "Power Scheme GUID: 381b4222 (Balanced)\n  Subgroup GUID: 7516b95f (Display)\n"
                "    Power Setting GUID: 3c0bc021 (Turn off display after)\n"
                "      GUID Alias: VIDEOIDLE\n"
                "    Current AC Power Setting Index: 0x00000000\n"
                "    Current DC Power Setting Index: 0x0000012c\n")
PCFG_1800 = Out(0, PCFG_0.stdout.replace("0x00000000", "0x00000708"))
check(P.read_display_timeout(runner=lambda argv, **kw: PCFG_0) == 0, "read_display_timeout: AC 0x0 -> 0 s")


def display_runner(argv, **kwargs):
    check(argv[1:] == ["/query", "SCHEME_CURRENT", "SUB_VIDEO", "VIDEOIDLE"],
          "read_display_timeout: queries VIDEOIDLE in the active scheme")
    return PCFG_1800


check(P.read_display_timeout(runner=display_runner) == 1800, "read_display_timeout: AC 0x708 -> 1800 s")
for bad, what in ((Out(1, "", "denied"), "powercfg exit 1"), (Out(0, "no index here"), "powercfg missing AC index")):
    try:
        P.read_display_timeout(runner=lambda argv, _b=bad, **kw: _b)
        check(False, "read_display_timeout raises on " + what)
    except ValueError:
        check(True, "read_display_timeout raises on " + what)
check(P.check_display_sleep(lambda: 0) == (None, None), "display_sleep: AC timeout 0 -> no refusal")
r = P.check_display_sleep(lambda: 1800)
check(r[0] and "VIDEOIDLE" in r[0] and "1800" in r[0] and "monitor-timeout-ac 0" in r[0],
      "display_sleep: AC timeout 1800 s -> refusal naming VIDEOIDLE and cure")
r = P.check_display_sleep(blind)
check(r[0] is None and r[1] and "cannot read" in r[1], "display_sleep: unreadable -> skipped, never refused")
res = P.check(nojob, RUNNER, clone=noclone, env={}, audio_read=lambda: (4, "STOPPED"),
              game_dir=rb_fresh, display_read=lambda: 1800, hostname="SteveDesktop")
check(any(n == "display_sleep" for n, _ in res["refused"]) and "display_sleep" in P.note_of(res),
      "check(): non-zero AC display timeout on SteveDesktop is refused, named in note")
res = P.check(nojob, RUNNER, clone=noclone, env={}, audio_read=lambda: (4, "STOPPED"),
              game_dir=rb_fresh, display_read=lambda: 0, hostname="SteveDesktop")
check(not [x for x in res["refused"] if x[0] == "display_sleep"],
      "check(): AC display timeout 0 on SteveDesktop -> no display_sleep refusal")
res = P.check(nojob, RUNNER, clone=noclone, env={"TESTQ_PREFLIGHT_DISPLAY_SLEEP": "0"},
              audio_read=lambda: (4, "STOPPED"), game_dir=rb_fresh, display_read=lambda: 1800, hostname="SteveDesktop")
check(not [x for x in res["refused"] if x[0] == "display_sleep"],
      "TESTQ_PREFLIGHT_DISPLAY_SLEEP=0: the display_sleep check does not run")
res = P.check(nojob, RUNNER, clone=noclone, env={}, audio_read=lambda: (4, "STOPPED"),
              game_dir=rb_fresh, display_read=blind, hostname="SteveDesktop")
check(any(s.startswith("display_sleep: cannot read") for s in res["skipped"]),
      "check(): unreadable display timeout is listed in skipped")
res = P.check(nojob, RUNNER, clone=noclone, env={}, audio_read=lambda: (4, "STOPPED"),
              game_dir=rb_fresh, hostname="Archmagi")
check(not [x for x in res["refused"] if x[0] == "display_sleep"]
      and any(s.startswith("display_sleep: not Guardian") for s in res["skipped"]),
      "check(): non-SteveDesktop host skips display_sleep so Archmagi desk policy never blocks worker selftests")
res = P.check(nojob, RUNNER, clone=noclone, env={"TESTQ_PREFLIGHT_DISPLAY_SLEEP": "1"},
              audio_read=lambda: (4, "STOPPED"), game_dir=rb_fresh, display_read=lambda: 1800, hostname="Archmagi")
check(any(n == "display_sleep" for n, _ in res["refused"]),
      "TESTQ_PREFLIGHT_DISPLAY_SLEEP=1: runs display_sleep check even off SteveDesktop")

# worker: a refusal is a finished REFUSED/PREFLIGHT attempt, nothing spawned
check("PREFLIGHT" in S.CAUSES, "schema CAUSES has PREFLIGHT")
import worker as W  # noqa: E402
w_home = tempfile.mkdtemp(prefix="pf_worker_")
w_job = S.validate_job(dict(S.DEFAULTS, schema=S.JOB_SCHEMA, id=S.new_job_id(), item="X", mod="M",
                            selector={"chains": ["a"]}, purpose="fix", requested_by="BENCH", source_sha=base))
w_spawned = []
w_out = io.StringIO()
with patch.dict(os.environ, {"TESTQ_SKIP_PULL": "1"}), \
        patch.object(W, "HOME", w_home), patch.object(W, "CLONE", repo), \
        patch.object(W, "PF", P), \
        patch.object(W, "deferred_hold", return_value=None), \
        patch.object(W, "repair_reset_list", return_value=None), \
        patch.object(W, "preflight_job", return_value={"refused": [("dll_current", "stale DLL")], "fixed": [], "skipped": []}), \
        patch.object(W, "spawn", side_effect=lambda aid, d: w_spawned.append(aid)), \
        patch.object(sys, "stdin", io.StringIO(json.dumps(w_job))), \
        contextlib.redirect_stdout(w_out):
    w_rc = W.cmd_start(False)
w_reply = json.loads(w_out.getvalue().strip())
w_aid = w_reply.get("attempt", "")
w_res = W.read_json(os.path.join(w_home, "attempts", w_aid, "result.json")) or {}
w_box = W.read_json(os.path.join(w_home, "outbox", w_aid + ".json")) or {}
check(w_rc == 0 and w_reply.get("state") == "finished" and w_reply.get("outcome") == "REFUSED"
      and w_reply.get("cause") == "PREFLIGHT" and not w_spawned
      and not os.path.exists(os.path.join(w_home, "current"))
      and w_res.get("outcome") == "REFUSED" and w_res.get("cause") == "PREFLIGHT"
      and "dll_current" in w_res.get("note", "") and w_box == w_res,
      "worker.cmd_start refuses REFUSED/PREFLIGHT before spawning (got %r, spawned=%r)" % (w_reply, w_spawned))
print("\n%d failed" % len(FAILS))
sys.exit(1 if FAILS else 0)
