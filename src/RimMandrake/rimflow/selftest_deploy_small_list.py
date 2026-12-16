#!/usr/bin/env python3
"""selftest_deploy_small_list.py -- the promises of design/specs/2026-11-29-deploy-small-list-mods/boundary.md, one check
each, by name.

Item RIMMANDRAKE_DEPLOY_SMALL_LIST_MODS_BEFORE_VISIT_ASH_FIX_NEVER_REACHED_GAME. On 2026-11-29 at 12:13 AM PST FlowWorks
visit 14 reran sc_canal_fire on an ArchBig whose Pyrelands DLL (inside Baroque Biomes, on the FlowWorks small list) was
older than main: the visit's deploy read and deployed `--mod FlowWorks` alone.
Fixtures only: a temp source tree, a fake game folder, a fake deploy tool (MATURATION_DEPLOY_PLAN) that compares and
copies between them, and fake game operations. The real game, bridge, ledger and Mods folders are never touched. Two
checks read the real tree read-only: the FlowWorks list, and the paths of the Pyrelands fix commit cffdcdf2a8.

    python3 src/RimMandrake/rimflow/selftest_deploy_small_list.py      exit 0: every check passes
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_match as BM    # noqa: E402
import maturation as M      # noqa: E402

REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
GIT_ROOT = os.environ.get("SELFTEST_GIT_ROOT") or REPO     # the red reading on main runs a copy with no .git
FIX = "cffdcdf2a843d0a6824ed0f61dd78ad5cd38e273"          # the Pyrelands ash fix that never reached ArchBig
DLL = "Biomes/Pyrelands/Assemblies/FireEcologyHook.dll"
FAILS = []

FAKE_TOOL = r'''#!/usr/bin/env python3
"""A stand-in for deploy_custom_mods.py over a fake game folder: --mod/--with name a source folder, --compose biomes the
composed Baroque Biomes (the shell at its root, each member under Biomes/<member>). --apply copies what differs; a DLL is
not written while the game runs (FAKE_GAME/RUNNING) or when FAKE_LOCKED names it, and then the exit is 1."""
import json, os, shutil, sys
src, mods = os.environ["FAKE_SRC"], os.path.join(os.environ["FAKE_GAME"], "Mods")
with open(os.path.join(os.environ["FAKE_GAME"], "calls.log"), "a") as f:
    f.write(" ".join(sys.argv[1:]) + "\n")
a, targets = sys.argv[1:], []
for i, x in enumerate(a):
    if x in ("--mod", "--with"):
        targets.append((a[i + 1], {"": os.path.join(src, a[i + 1])}))
    if x == "--compose":
        man = json.load(open(os.path.join(src, "Biomes.compose.json")))
        parts = {"": os.path.join(src, man["shell"]["source"])}
        parts.update({("Biomes/_Kits/" if e.get("group") == "engine" else "Biomes/") + e["key"]: os.path.join(
            src, e["source"]) for e in man["entries"]})
        targets.insert(0, (man["target"], parts))


def files(parts):
    out = {}
    for pre, d in parts.items():
        for r, _, fs in os.walk(d):
            for n in fs:
                rel = os.path.relpath(os.path.join(r, n), d).replace(os.sep, "/")
                out[(pre + "/" + rel) if pre else rel] = os.path.join(r, n)
    return out


drift, failed = False, False
for name, parts in targets:
    print(name)
    for rel, p in sorted(files(parts).items()):
        g = os.path.join(mods, name, rel)
        if os.path.isfile(g) and open(g, "rb").read() == open(p, "rb").read():
            continue
        drift = True
        if "--apply" not in a:
            print("    %s  %s" % ("~" if os.path.isfile(g) else "+", rel))
            continue
        locked = rel.endswith(".dll") and (os.path.exists(os.path.join(os.environ["FAKE_GAME"], "RUNNING"))
                                           or rel in os.environ.get("FAKE_LOCKED", "").split(","))
        if locked or (rel.endswith(".srchash") and rel[:-8] in os.environ.get("FAKE_LOCKED", "").split(",")):
            print("  ! FAILED to write %s: [Errno 13] Permission denied (locked by the running game)" % rel)
            failed = True
            continue
        os.makedirs(os.path.dirname(g), exist_ok=True)
        shutil.copyfile(p, g)
if "--apply" in a:
    print("  ! file(s) NOT written" if failed else "Deployed.")
    sys.exit(1 if failed else 0)
print("Drift found. Re-run with --apply to deploy." if drift else "Everything in sync.")
sys.exit(1 if drift else 0)
'''


def check(cond, what):
    print(("PASS " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def safe(fn, what):
    try:
        cond = fn()
    except Exception as e:  # noqa: BLE001  on the base a missing name is a FAIL, never a crash
        cond, what = False, "%s (raised %s: %s)" % (what, type(e).__name__, str(e)[:200])
    check(bool(cond), what)


def put(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w" if isinstance(data, str) else "wb") as f:
        f.write(data)


def about(pid, deps=()):
    return ("<ModMetaData><packageId>%s</packageId><modDependencies>%s</modDependencies></ModMetaData>"
            % (pid, "".join("<li><packageId>%s</packageId></li>" % d for d in deps)))


class FakeGame:
    """game_instance's operations over the fake game folder: RUNNING exists while the game is up."""

    def __init__(self, game_dir, up):
        self.run_file, self.log = os.path.join(game_dir, "RUNNING"), []
        if up:
            put(self.run_file, "")

    @property
    def up(self):
        return os.path.exists(self.run_file)

    def running(self, name=None):
        return self.up

    def hold_refusal(self, name, despite=None):
        return None

    def pids(self, name=None):
        return [4242] if self.up else []

    def alive(self, pids):
        return [p for p in pids if p == 4242] if self.up else []

    def stop(self, pid_=None, force=False, name=None, purpose=None, despite=None, seat=None):
        self.log.append("stop")
        os.remove(self.run_file)
        return 0, "taskkill /PID 4242"

    def launch(self, name=None, wait=False, despite=None, **kw):
        self.log.append("launch")
        put(self.run_file, "")
        return 0, "started game %s, pid 4243" % name


class Tree:
    """A source tree with FlowWorks, GimmeSomeSlack and Baroque Biomes (its shell and Pyrelands) on the FlowWorks small
    list, and a game folder whose Pyrelands DLL and stamp are the old build."""

    def __init__(self, up=False, locked=""):
        self.root = tempfile.mkdtemp(prefix="deploy_small_list_")
        s = os.path.join(self.root, "src", "RimMandrake")
        put(os.path.join(s, "FlowWorks", "About", "About.xml"), about("mandrake.rm.flowworks", ["mandrake.rm.gimmesomeslack"]))
        put(os.path.join(s, "FlowWorks", "Defs", "a.xml"), "<Defs/>")
        put(os.path.join(s, "GimmeSomeSlack", "About", "About.xml"), about("mandrake.rm.gimmesomeslack"))
        put(os.path.join(s, "Pyrelands", "About", "About.xml"), about("mandrake.rm.pyrelands"))
        put(os.path.join(s, "Pyrelands", "Assemblies", "FireEcologyHook.dll"), b"MZ new build")
        put(os.path.join(s, "Pyrelands", "Assemblies", "FireEcologyHook.dll.srchash"), "src new\n")
        put(os.path.join(s, "BiomesShell", "Assemblies", "RimMandrake.Biomes.dll"), b"MZ shell")
        put(os.path.join(s, "BiomesShell", "Assemblies", "RimMandrake.Biomes.dll.srchash"), "shell\n")
        put(os.path.join(s, "BiomesShell", "About", "About.txt"), "the composed About is built from the manifest")
        put(os.path.join(s, "Biomes.compose.json"), json.dumps({
            "compose_wave": 1, "target": "RimMandrake.Biomes", "shell": {"source": "BiomesShell"},
            "about": {"packageId": "mandrake.rm.biomes"}, "entries": [
                {"key": "Pyrelands", "source": "Pyrelands", "wave": 1},
                {"key": "Warscar", "source": "Scarlands", "wave": 0},           # a key that is not its source folder
                {"key": "Kit", "source": "Kit", "wave": 1, "group": "engine"}]}))   # an engine: Biomes/_Kits/<key>
        for src_name, pid in (("Scarlands", "mandrake.rm.scarlands"), ("Kit", "mandrake.rm.kit")):
            put(os.path.join(s, src_name, "About", "About.xml"), about(pid))
            put(os.path.join(s, src_name, "Assemblies", src_name + ".dll"), b"MZ " + src_name.encode())
            put(os.path.join(s, src_name, "Assemblies", src_name + ".dll.srchash"), src_name + "\n")
        put(os.path.join(self.root, "design", "concepts", "FlowWorks", "version", "small_list.json"),
            json.dumps({"mod": "FlowWorks", "tier": "flowworks_list", "also": {}}))
        self.game = os.path.join(self.root, "game")
        self.mods = os.path.join(self.game, "Mods")
        for name in ("FlowWorks", "GimmeSomeSlack"):
            shutil.copytree(os.path.join(s, name), os.path.join(self.mods, name))
        b = os.path.join(self.mods, "RimMandrake.Biomes")
        shutil.copytree(os.path.join(s, "BiomesShell"), b)
        put(os.path.join(b, "About", "About.xml"), about("mandrake.rm.biomes"))
        put(os.path.join(s, "BiomesShell", "About", "About.xml"), about("mandrake.rm.biomes"))   # shell About: same bytes
        shutil.copytree(os.path.join(s, "Pyrelands"), os.path.join(b, "Biomes", "Pyrelands"))
        shutil.copytree(os.path.join(s, "Scarlands"), os.path.join(b, "Biomes", "Warscar"))
        shutil.copytree(os.path.join(s, "Kit"), os.path.join(b, "Biomes", "_Kits", "Kit"))
        put(os.path.join(b, DLL), b"MZ old build")                    # the stale DLL of the event
        put(os.path.join(b, DLL + ".srchash"), "src old\n")
        put(os.path.join(self.game, "ModsConfig.xml"),
            "<ModsConfigData><activeMods><li>ludeon.rimworld</li><li>mandrake.rm.gimmesomeslack</li>"
            "<li>mandrake.rm.flowworks</li><li>mandrake.rm.biomes</li></activeMods></ModsConfigData>")
        put(os.path.join(self.game, "Version.txt"), "1.6.4871 rev590\n")
        tool = os.path.join(self.root, "fake_deploy.py")
        put(tool, FAKE_TOOL)
        self.env = {"MATURATION_DEPLOY_PLAN": "%s %s" % (sys.executable, tool), "FAKE_SRC": s, "FAKE_GAME": self.game,
                    "FAKE_LOCKED": locked}
        self.was = {k: os.environ.get(k) for k in self.env}
        os.environ.update(self.env)
        self.gi = FakeGame(self.game, up)

    def calls(self):
        p = os.path.join(self.game, "calls.log")
        return open(p).read().splitlines() if os.path.exists(p) else []

    def deployed_dll(self):
        with open(os.path.join(self.mods, "RimMandrake.Biomes", DLL), "rb") as f:
            return f.read()

    def close(self):
        for k, v in self.was.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        shutil.rmtree(self.root, ignore_errors=True)


def repair(t):
    return M.game_repair(t.root, "FlowWorks", "a", "visit", "selftest", game_ops=t.gi, companion=lambda game: (True, ""),
                         lock=M._STANDIN_LOCK)


def t_the_list_names_each_repo_mod():
    names = [m["mod"] for m in BM.list_repo_mods(REPO, "FlowWorks")]
    ok = all(n in names for n in ("FlowWorks", "GimmeSomeSlack", "MandrakePatches", "BiomesShell", "Pyrelands"))
    t = Tree()
    try:
        put(os.path.join(t.root, "design", "concepts", "FlowWorks", "version", "small_list.json"), "{not json")
        try:
            BM.list_repo_mods(t.root, "FlowWorks")
            bad_file = False
        except BM.ListUnreadable:
            bad_file = True
        try:
            BM.list_repo_mods(t.root, "FlowWorks", tier="no_such_tier_zz")
            bad_tier = False
        except BM.ListUnreadable:
            bad_tier = True
        lone = [m["mod"] for m in BM.list_repo_mods(t.root, "GimmeSomeSlack")] == ["GimmeSomeSlack"]
        put(os.path.join(t.root, "design", "concepts", "FlowWorks", "version", "small_list.json"),
            json.dumps({"mod": "FlowWorks", "tier": "flowworks_list", "also": {}}))
        put(os.path.join(t.root, "src", "RimMandrake", "Biomes.compose.json"), "{not json")
        try:
            BM.list_repo_mods(t.root, "FlowWorks")
            bad_compose = False      # a list with Baroque Biomes silently gone: the 2026-11-28 stale Pyrelands DLL
        except BM.ListUnreadable:
            bad_compose = True
        # polish of design/specs/2026-11-29-deploy-small-list-mods/polish.md: a src/<tier> folder that cannot be listed
        locked = os.path.join(t.root, "src", "RimMandrake")
        os.chmod(locked, 0)
        try:
            BM.list_repo_mods(t.root, "GimmeSomeSlack")
            bad_folder = False
        except BM.ListUnreadable:
            bad_folder = True
        finally:
            os.chmod(locked, 0o755)
    finally:
        t.close()
    return ok and bad_file and bad_tier and lone and bad_compose and bad_folder


def t_the_plan_reads_every_repo_mod_of_the_list():
    t = Tree()
    try:
        st = M.deploy_state(t.root, "FlowWorks")
        composed = (st["state"] == "drift" and any(DLL in x for x in st["loaded"]) and "--compose biomes" in st["fix"]
                    and "--with FlowWorks" in st["fix"] and "--with GimmeSomeSlack" in st["fix"])
        # no compose file: nothing is composed, so each repo mod (the shell too) is a plain --mod (WreckedMachines' list)
        os.remove(os.path.join(t.root, "src", "RimMandrake", "Biomes.compose.json"))
        args, _ = M.list_deploy_args(t.root, "FlowWorks")
        plain = (args is not None and "--compose" not in args and sorted(
            a for i, a in enumerate(args) if i and args[i - 1] == "--mod") == ["BiomesShell", "FlowWorks", "GimmeSomeSlack"])
        return composed and plain
    finally:
        t.close()


def t_a_list_mod_dll_deploys_with_the_game_down():
    t = Tree(up=True)
    try:
        res = repair(t)
        again = M.deploy_state(t.root, "FlowWorks")
        return (res["state"] == "ok" and t.gi.log == ["stop", "launch"] and t.deployed_dll() == b"MZ new build"
                and again["state"] == "current" and t.gi.up)
    finally:
        t.close()


def t_an_unwritten_file_never_reads_done():
    t = Tree(up=False, locked=DLL)
    try:
        res = repair(t)
        return (res["state"] == "fail" and "FireEcologyHook.dll" in res["text"] and "FAILED to write" in res["text"]
                and t.deployed_dll() == b"MZ old build")
    finally:
        t.close()


def t_a_list_mod_change_makes_the_deploy_stale():
    paths = M.deploy_paths(REPO, "FlowWorks")
    rc = subprocess.run(["git", "-C", GIT_ROOT, "diff", "--quiet", FIX + "^", FIX, "--"] + paths,
                        capture_output=True, timeout=600).returncode     # budget: class=call
    return "src/RimMandrake/Pyrelands" in paths and "src/RimMandrake/FlowWorks" in paths and rc == 1


def t_a_row_records_each_list_mod():
    t = Tree()
    try:
        kw = dict(tier="flowworks_list", mods_dir=t.mods, config=os.path.join(t.game, "ModsConfig.xml"),
                  version_txt=os.path.join(t.game, "Version.txt"), host="selftest", mod_sha="abc1234")
        before = BM.identity(t.root, "FlowWorks", **kw)
        lb = before.get("list_builds") or {}
        stale = (lb.get("Pyrelands") or {}).get("current") is False and lb.get("GimmeSomeSlack", {}).get("current") is True \
            and lb.get("BiomesShell", {}).get("current") is True and before.get("list_stale") == ["Pyrelands"] \
            and lb.get("Scarlands", {}).get("current") is True and lb.get("Kit", {}).get("current") is True
        shutil.copyfile(os.path.join(t.root, "src", "RimMandrake", "Pyrelands", "Assemblies", "FireEcologyHook.dll"),
                        os.path.join(t.mods, "RimMandrake.Biomes", DLL))
        # the stamp alone moved, the DLL is old: a deploy onto a running game
        mixed = BM.identity(t.root, "FlowWorks", **kw)["list_builds"]["Pyrelands"]["current"] is True
        put(os.path.join(t.mods, "RimMandrake.Biomes", DLL), b"MZ old build")
        put(os.path.join(t.mods, "RimMandrake.Biomes", DLL + ".srchash"), "src new\n")
        dll_only = BM.identity(t.root, "FlowWorks", **kw)["list_builds"]["Pyrelands"]["current"] is False
        shutil.rmtree(os.path.join(t.mods, "GimmeSomeSlack"))
        gone = BM.identity(t.root, "FlowWorks", **kw)["list_builds"]["GimmeSomeSlack"]
        unread = gone["current"] is None and gone["pid"] == "mandrake.rm.gimmesomeslack" and bool(gone["why"])
        return stale and not mixed and dll_only and unread
    finally:
        t.close()


def t_explicit_tier_records_also_only_mod():
    t = Tree()
    try:
        src = os.path.join(t.root, "src", "RimMandrake", "Extra")
        dep = os.path.join(t.mods, "Extra")
        put(os.path.join(src, "About", "About.xml"), about("test.extra"))
        put(os.path.join(src, "Assemblies", "Extra.dll"), b"MZ new")
        put(os.path.join(src, "Assemblies", "Extra.dll.srchash"), "new")
        shutil.copytree(src, dep)
        put(os.path.join(dep, "Assemblies", "Extra.dll"), b"MZ old")
        put(os.path.join(t.root, "design", "concepts", "FlowWorks", "version", "small_list.json"),
            json.dumps({"tier": "flowworks_list", "also": {"test.extra": "the scene reads it"}}))
        config = os.path.join(t.game, "ModsConfig.xml")
        with open(config) as f:
            active = f.read()
        put(config, active.replace("</activeMods>", "<li>test.extra</li></activeMods>"))
        row = BM.identity(t.root, "FlowWorks", tier="flowworks_list", mods_dir=t.mods,
                          config=config, version_txt=os.path.join(t.game, "Version.txt"), host="selftest", mod_sha="abc1234")
        extra = row["list_builds"].get("Extra", {})
        return extra.get("current") is False and extra.get("deployed_folder") == dep and "Extra" in row["list_stale"]
    finally:
        t.close()


def t_a_row_on_a_stale_list_mod_does_not_count():
    am = ["ludeon.rimworld", "mandrake.rm.flowworks", "mandrake.rm.biomes"]
    walk = {"game_build": "1.6.4871 rev590", "mod_hash": "sha256:" + "0" * 64, "active_mods": am}
    row = {"test": "sc_canal_fire", "mod_hash": walk["mod_hash"], "game_build": walk["game_build"], "active_mods": am,
           "tier": "flowworks_list", "list_builds": {"Pyrelands": {"current": True, "why": "ok"}}}
    tiers = lambda t: (am, None)       # noqa: E731
    good, _ = BM.judge_row("sc_canal_fire", {"tier": "flowworks_list"}, row, walk, tiers)
    stale = dict(row, list_builds={"Pyrelands": {"current": False, "why": "its deployed .srchash differs"}})
    bad, why = BM.judge_row("sc_canal_fire", {"tier": "flowworks_list"}, stale, walk, tiers)
    blind = dict(row, list_builds={"Pyrelands": {"current": None, "why": "could not be read"}})
    blind_counts, _ = BM.judge_row("sc_canal_fire", {"tier": "flowworks_list"}, blind, walk, tiers)
    old = {k: v for k, v in row.items() if k != "list_builds"}
    old_counts, _ = BM.judge_row("sc_canal_fire", {"tier": "flowworks_list"}, old, walk, tiers)
    return good and not bad and "Pyrelands" in why and not blind_counts and old_counts


def t_a_stale_list_mate_the_check_does_not_read_keeps_the_row():
    """Ignition visit 1, 2026-12-04: a GimmeSomeSlack change (on Ignition's list for the bridge, read by no Ignition check)
    sent all 10 passed rows back. In the Tree, FlowWorks depends on GimmeSomeSlack and not on Pyrelands."""
    am = ["ludeon.rimworld", "mandrake.rm.flowworks", "mandrake.rm.biomes"]
    walk = {"game_build": "1.6.4871 rev590", "mod_hash": "sha256:" + "0" * 64, "active_mods": am}
    tiers = lambda t: (am, None)       # noqa: E731
    pyre_old = {"Pyrelands": {"current": False, "why": "its deployed .srchash differs"}}
    row = {"mod_hash": walk["mod_hash"], "game_build": walk["game_build"], "active_mods": am, "tier": "flowworks_list"}
    own = {"tier": "flowworks_list", "reads": ["src/RimMandrake/FlowWorks/Defs/a.xml"]}
    tests = {"sc_own": own, "sc_pyre": dict(own, reads=own["reads"] + ["src/RimMandrake/Pyrelands/Patches/x.xml"]),
             "sc_above": dict(own, reads=own["reads"] + ["src/RimStarWars/"]),
             "sc_beside": dict(own), "sc_blank": {"tier": "flowworks_list"}}
    t = Tree()
    try:
        put(os.path.join(t.root, "src", "RimStarWars", "Mate", "About", "About.xml"), about("test.rsw.mate"))
        put(os.path.join(t.root, "design", "concepts", "FlowWorks", "version", "exercises.json"),
            json.dumps({"checks": {"sc_beside": ["src/RimMandrake/Pyrelands/"]}}))
        reader = getattr(BM, "visit_relation", None)        # the parent has none: its rows are judged as before
        rel = reader(t.root, "FlowWorks", list(tests.items()), {}) if reader else {}

        def counts(test, builds, relation=rel):
            return BM.judge_row(test, tests[test], dict(row, list_builds=builds), walk, tiers, relation)
        kept, why = counts("sc_own", pyre_old)
        reads_it = not counts("sc_pyre", pyre_old)[0]                   # the check reads the list-mate
        above = not counts("sc_above", {"Mate": {"current": False, "why": "differs"}})[0]   # path above list-mate
        beside = not counts("sc_beside", pyre_old)[0]                   # declared beside the table
        blank = not counts("sc_blank", pyre_old)[0]                     # declares nothing: no readable relation
        needed = not counts("sc_own", {"GimmeSomeSlack": {"current": False, "why": "differs"}})[0]   # FlowWorks needs it
        blind = not counts("sc_own", {"Pyrelands": {"current": None, "why": "could not be read"}})[0]
        unread = not counts("sc_own", pyre_old, None)[0]                 # no relation read at all
        put(os.path.join(t.root, "design", "concepts", "FlowWorks", "version", "exercises.json"), "{not json")
        bad_decl = not counts("sc_own", pyre_old, reader(t.root, "FlowWorks", list(tests.items()), {}) if reader
                              else {})[0]
        return (kept and "Pyrelands" in why and reads_it and above and beside and blank and needed and blind
                and unread and bad_decl)
    finally:
        t.close()


def t_the_name_search_is_one_pass():
    calls, done = [], []

    def runner(argv, **kw):
        # the repo does not change between the two searches: the second replays the first's output, so the whole-repo
        # git grep runs once (it took 1.6 s to 1.9 s a run on the Work Desktop, 2026-12-16); the argv is still recorded
        calls.append(list(argv))
        if not done:
            done.append(subprocess.run(argv, **kw))
        return done[0]
    real = "RM_Abyss/Things/Building/FoldLamp"         # named by a texPath in src/RimMandrake/Abyss
    got, why = M._named_in_repo([real, "no/such/texture_zz"], runner=runner)
    many, _ = M._named_in_repo(["no/such/texture_%d" % i for i in range(3000)] + [real], runner=runner)
    return why is None and got == {real} and many == {real} and len(calls) == 2 and len(calls[0]) == len(calls[1])


def t_the_brief_deploys_the_list():
    live = M.LIVE_IN_RUN_RULE % {"mod": "FlowWorks"}
    import maturation_autonomy as AUT
    driver = "\n".join(M.bridge_rules("selftest", "FlowWorks", "BENCH"))
    holder = AUT.live_rules("selftest", "FlowWorks", "BENCH")
    return ("maturation.py game-repair FlowWorks" in live and "deploy_custom_mods.py --mod FlowWorks --apply" not in live
            and all(x.count("game-repair FlowWorks --game") == 1 and "deploy_custom_mods.py --mod" not in x
                    for x in (driver, holder)))


def main():
    safe(t_the_list_names_each_repo_mod, "the-list-names-each-repo-mod")
    safe(t_the_plan_reads_every_repo_mod_of_the_list, "the-plan-reads-every-repo-mod-of-the-list")
    safe(t_a_list_mod_dll_deploys_with_the_game_down, "a-list-mod-dll-deploys-with-the-game-down")
    safe(t_an_unwritten_file_never_reads_done, "an-unwritten-file-never-reads-done")
    safe(t_a_list_mod_change_makes_the_deploy_stale, "a-list-mod-change-makes-the-deploy-stale")
    safe(t_a_row_records_each_list_mod, "a-row-records-each-list-mod")
    safe(t_explicit_tier_records_also_only_mod, "explicit-tier-records-also-only-mod")
    safe(t_a_row_on_a_stale_list_mod_does_not_count, "a-row-on-a-stale-list-mod-does-not-count")
    safe(t_a_stale_list_mate_the_check_does_not_read_keeps_the_row,
         "a-stale-list-mate-the-check-does-not-read-keeps-the-row")
    safe(t_the_name_search_is_one_pass, "the-name-search-is-one-pass")
    safe(t_the_brief_deploys_the_list, "the-brief-deploys-the-list")
    print("%d of 11 checks pass" % (11 - len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
