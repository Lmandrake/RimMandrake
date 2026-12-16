#!/usr/bin/env python3
"""selftest_mod_built.py: the promises of design/specs/2026-12-03-mod-built-check/boundary.md, one test of each name
(item RIMMANDRAKE_GATE_LOOKS_AND_LIVE_ON_MOD_BUILT_CARD_PASSED_UNBUILT).

The real code (mod_built.py; report_cards.reread_met, read_states, live_gate; maturation's Stage 3 exit and build_facts;
judge_beside.main; maturation_dispatch.launch_card_look) against a throwaway git repository that holds one small built
mod (FixMod) and one other mod. Each fault is planted as a commit on top of the built one and read at that commit; the
built commit reads BUILT. Offline: no game, bridge, model or landing.

    python3 src/RimMandrake/rimflow/selftest_mod_built.py      exit 0 all pass, 1 a failure
"""
import contextlib
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ.setdefault("RM_UNDER_SELFTEST", "1")     # control.db_path: a store of its own, never the live one
_TMP = tempfile.mkdtemp(prefix="selftest_mod_built_")
os.environ["RM_CONTROL_DB"] = os.path.join(_TMP, "control.sqlite")
os.environ["RM_DISPATCHER_STATE"] = os.path.join(_TMP, "dispatcher_state")
os.environ["RM_MATURATION_DISPATCH_DIR"] = os.path.join(_TMP, "maturation_dispatch")
os.environ["RM_CARDS_LOOK_STORE"] = os.path.join(_TMP, "looks")
os.environ["RM_REFUSAL_DIR"] = os.path.join(_TMP, "refusals")
os.environ["RM_OPS_WATCH_DIR"] = os.path.join(_TMP, "ops")
os.environ["RM_STAGE_LAND"] = "0"
for _k in ("RM_MODLEDGER_WRITER", "RM_MODLEDGER_TOKEN", "RM_ROLE_UNIT"):
    os.environ.pop(_k, None)

import control as _CONTROL           # noqa: E402
_CONTROL.init(os.environ["RM_CONTROL_DB"])
import mod_built as MB               # noqa: E402
import report_cards as RC            # noqa: E402
# These promises are about the mod-built reading: the offline stage check of the planted mod (which has no scenes) is
# planted GREEN; its own promises are in selftest_report_cards.py and Utils/selftest_stage_check.py.
RC.stage_check = lambda root, mod: {"state": "GREEN", "why": "planted: the offline stage check reads GREEN", "path": ""}
RC.rehearsal_read = lambda root, mod, plan: {"state": "OK", "why": ["planted complete rehearsal"]}
_REAL_READ = MB.read                 # selftest_maturation.stub_built replaces it in other selftests' processes

MOD = "FixMod"
SRC = "src/RimMandrake/FixMod"
CON = "design/concepts/FixMod"
FIRE_CS = "class RM_Fire { void TickFire() {} void WetCell() {} int fieldA; }\n"
CSPROJ = '<Project Sdk="Microsoft.NET.Sdk"></Project>\n'
DLL = b"MZ fixture dll"
FIRE_PATCH = (
    '<Patch><Operation Class="PatchOperationAdd">'
    '<xpath>Defs/ThingDef[defName="WoodLog"]</xpath>'
    '<value><flammability>1</flammability></value></Operation></Patch>\n'
)
PAGE_ROWS = [
    ("bar_fire", "bar Fire spreads", "fire spreads", "built", "Game/Fire.cs:TickFire,WetCell; Patches/Fire.xml"),
    ("r2", "bar Smoke rises", "smoke rises", "built (look UNREAD: a live view)", "RM_Fire in Game/Fire.cs"),
    ("c_wind", "contract Wind", "wind read", "partial: no gust bound", "RM_OtherThing (the other mod)"),
    ("p1", "plan Scope", "a staged look", "UNREAD: needs the game", "scenes/sc_fire.py"),
]


def sha(b):
    return hashlib.sha256(b).hexdigest()


def page(rows=None, head="| row id | source | effect | state | where |"):
    L = ["# FixMod 0.1.0: build state", "", "Prose for people.", "", head, "|---|---|---|---|---|"]
    L += ["| %s |" % " | ".join(r) for r in (PAGE_ROWS if rows is None else rows)]
    return "\n".join(L) + "\n"


def stamp(fire_cs=FIRE_CS, dll=DLL):
    return "# project: RimMandrake/FixMod/Source/FixMod.csproj\n# dll: %s\n%s Game/Fire.cs\n" % (
        sha(dll), sha(fire_cs.encode()))


BASE = {
    SRC + "/Patches/Fire.xml": FIRE_PATCH,
    SRC + "/About/About.xml": "<ModMetaData><packageId>mandrake.rm.fixmod</packageId></ModMetaData>\n",
    SRC + "/Source/FixMod.csproj": CSPROJ,
    SRC + "/Source/Game/Fire.cs": FIRE_CS,
    SRC + "/Assemblies/FixMod.dll": DLL,
    SRC + "/Assemblies/FixMod.dll.srchash": stamp(),
    SRC + "/Defs/Things.xml": "<Defs><ThingDef><defName>RM_FixThing</defName></ThingDef></Defs>\n",
    SRC + "/validation.py": "def sc_fire():\n    pass\n",
    SRC + "/scenes/sc_fire.py": "# scene\n",
    "src/RimMandrake/OtherMod/Source/X.cs": "class RM_OtherThing {}\n",
    CON + "/contracts.md": "# contracts\n\n| Contract | read |\n| --- | --- |\n| **Wind** | read the wind |\n",
    CON + "/version/locked_bars.json": json.dumps({"mod": MOD, "version": "0.1.0", "ids": ["fire", "smoke"]}),
    CON + "/version/test_table.json": json.dumps({"mod": MOD, "version": "0.1.0", "bars": [
        {"id": "fire", "name": "Fire spreads", "decides": ["sc_fire"]},
        {"id": "smoke", "name": "Smoke rises", "decides": ["T_K", "LOOK8"]}], "tests": {
        "sc_fire": {"id": "sc_fire", "kind": "live_minimal", "stage": "6", "file": SRC + "/validation.py",
                    "command": "python3 %s/scenes/sc_fire.py --game <free game>" % SRC},
        "T_K": {"id": "T_K", "kind": "offline", "stage": "2", "file": SRC + "/validation.py"},
        "LOOK8": {"id": "LOOK8", "kind": "look", "stage": "8", "file": "(his walk)"}}}),
    CON + "/version/runtime_surface.md": "# surface\n\n## `RimMandrake.FixMod.RM_Fire` (a comp)\n\n| field | meaning |\n"
                                         "|---|---|\n| `fieldA` | an int |\n",
}


def git(root, *args):
    p = subprocess.run(["git", "-C", root] + list(args), capture_output=True, text=True, timeout=120)
    if p.returncode != 0:
        raise RuntimeError("git %s: %s" % (" ".join(args), p.stderr))
    return p.stdout.strip()


class Repo:
    """A git repository with FixMod built: its code in one commit, its build state page in the next."""

    def __init__(self, name):
        self.root = os.path.join(_TMP, name)
        os.makedirs(self.root)
        git(self.root, "init", "-q", "-b", "main")
        git(self.root, "config", "user.email", "selftest@example.invalid")
        git(self.root, "config", "user.name", "selftest")
        self.put({k: v for k, v in BASE.items()})
        self.code = self.commit("the code")
        self.put({CON + "/version/build_state.md": page()})
        self.built = self.commit("the census")
        git(self.root, "update-ref", "refs/remotes/origin/main", self.built)

    def put(self, files):
        for rel, data in files.items():
            p = os.path.join(self.root, rel)
            if data is None:
                if os.path.exists(p):
                    os.remove(p)
                continue
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "wb") as f:
                f.write(data if isinstance(data, bytes) else data.encode())

    def commit(self, msg):
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "--allow-empty", "-m", msg)
        return git(self.root, "rev-parse", "HEAD")

    def plant(self, files, msg="planted fault"):
        """-> the reading at a new commit on top of the built one with files changed (None: removed); the work tree
        returns to the built commit."""
        git(self.root, "checkout", "-q", "--detach", self.built)
        self.put(files)
        c = self.commit(msg)
        r = MB.read(self.root, MOD, c)
        git(self.root, "checkout", "-q", "--detach", self.built)
        return r

    def read(self, rev=None):
        return MB.read(self.root, MOD, rev or self.built)


_REPO = []


def repo():
    if not _REPO:
        _REPO.append(Repo("fix"))
    return _REPO[0]


def faults(r):
    return " || ".join(w for w, _p in r.get("faults") or [])


def has(r, *words):
    f = faults(r)
    return r["state"] == MB.NOT_BUILT and all(w in f for w in words)


def cli(argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = MB.main(argv)
    return rc, out.getvalue()


# ------------------------------------------------------------------ the tests, one per promise
def t_check_exits_by_state():
    R = repo()
    good = R.read()
    rc0, out0 = cli(["check", MOD, "--root", R.root, "--rev", R.built])
    bad = R.plant({CON + "/version/build_state.md": page(PAGE_ROWS + [("x9", "plan Scope", "x", "not built", "-")])})
    rc1, out1 = cli(["check", MOD, "--root", R.root, "--rev", bad["rev"]])
    rc2, out2 = cli(["check", "NoSuchMod", "--root", R.root])
    rc3, _ = cli(["check", MOD, "--root", R.root, "--rev", "deadbeefdeadbeef"])
    rc4, _ = cli(["check", MOD, "--root", _TMP])        # not a git repository
    rc5, _ = cli(["check", "../etc", "--root", R.root])
    ok = (good["state"] == MB.BUILT and rc0 == 0 and out0.startswith("BUILT") and rc1 == 1
          and "FAULT row x9" in out1 and "| path to pass: " in out1 and rc2 == 2 and "COULD NOT LOOK" in out2
          and rc3 == 2 and rc4 == 2 and rc5 == 2)
    return ok, (good, rc0, out0[:300], rc1, out1[:300], rc2, out2[:200], rc3, rc4, rc5)


def t_a_page_is_owed():
    R = repo()
    gone = R.plant({CON + "/version/build_state.md": None})
    prose = R.plant({CON + "/version/build_state.md": "# build state\n\nEverything is built.\n"})
    return (has(gone, "build_state.md is absent") and has(prose, "holds no table"),
            (faults(gone), faults(prose)))


def t_a_page_older_than_the_code_is_stale():
    R = repo()
    git(R.root, "checkout", "-q", "--detach", R.built)
    R.put({SRC + "/Defs/Things.xml": "<Defs><ThingDef><defName>RM_FixThing</defName></ThingDef><ThingDef>"
                                     "<defName>RM_Two</defName></ThingDef></Defs>\n"})
    later = R.commit("a def after the census")
    stale = MB.read(R.root, MOD, later)
    R.put({CON + "/version/build_state.md": page() + "\nRead again after the new def.\n"})
    fresh = MB.read(R.root, MOD, R.commit("the census again"))
    git(R.root, "checkout", "-q", "--detach", R.built)
    before = MB.read(R.root, MOD, R.code)       # the code commit alone: no page yet
    patch = R.plant({SRC + "/Patches/Fire.xml": FIRE_PATCH.replace("WoodLog", "Steel")},
                    "redirect the fire patch after the census")
    return (has(patch, "is older than the change %s" % patch["rev"][:10]) and len(patch["faults"]) == 1
            and has(stale, "is older than the change %s" % later[:10]) and len(stale["faults"]) == 1
            and fresh["state"] == MB.BUILT and has(before, "is absent"), (faults(stale), faults(fresh), faults(before), patch["state"], faults(patch)))


def t_a_change_to_the_offline_tests_leaves_the_page_fresh():
    """A commit that changes only Source/SelfTest (the mod's offline test project) changes no effect's built state, so
    the census stays fresh; a commit that also changes the mod's own code beside it is still stale. Measured 2026-12-07:
    six Ignition commits that only added offline cases (58ef976856..8b7014ff88) stopped its blind look as a stale page."""
    R = repo()
    case = {SRC + "/Source/SelfTest/FixMod.SelfTest.csproj": CSPROJ,     # its own project, as each mod's is
            SRC + "/Source/SelfTest/FireTests.cs": "// a new offline case\nclass FireTests {}\n"}
    tests_only = R.plant(case, "a new offline case")
    both = R.plant(dict(case, **{SRC + "/Patches/Fire.xml": FIRE_PATCH.replace("WoodLog", "Steel")}),
                   "an offline case and a patch")
    fire_cs = FIRE_CS.replace("int fieldA;", "int fieldA = 1;")
    rebuilt_dll = b"MZ rebuilt fixture dll"
    both_source = R.plant({
        **case,
        SRC + "/Source/Game/Fire.cs": fire_cs,
        SRC + "/Assemblies/FixMod.dll": rebuilt_dll,
        SRC + "/Assemblies/FixMod.dll.srchash": stamp(fire_cs, rebuilt_dll),
    }, "an offline case and rebuilt production code")
    return (tests_only["state"] == MB.BUILT
            and has(both, "is older than the change %s" % both["rev"][:10])
            and has(both_source, "is older than the change %s" % both_source["rev"][:10])
            and len(both_source["faults"]) == 1,
            (tests_only["state"], faults(tests_only), faults(both), both_source["state"], faults(both_source)))


EXE_CSPROJ = '<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType></PropertyGroup></Project>\n'


def t_a_change_to_a_sibling_test_project_leaves_the_page_fresh():
    """A Source/<dir> whose own project is an Exe (FlowWorks' Source/Replay hose replay, Source/SelfTestTrench, a
    SelfTestFuzz) never ships: the shipped mod is a library. A change only there leaves the census fresh; a change in a
    sibling library project (RustCathedral's Source/Hum) is production and stales it. Measured 2026-12-11: the one-line
    Replay.Sources.props fix of the red selftest_hose_replay.py staled FlowWorks' build_state."""
    R = repo()
    replay = {SRC + "/Source/Replay/FixMod.Replay.csproj": EXE_CSPROJ,
              SRC + "/Source/Replay/Replay.Sources.props": "<Project><ItemGroup /></Project>\n"}
    tests_only = R.plant(replay, "the replay compiles one more core")
    library = R.plant({SRC + "/Source/Hum/FixMod.Hum.csproj": CSPROJ, SRC + "/Source/Hum/Hum.cs": "class Hum {}\n"},
                      "a second shipped library")
    at = R.plant(replay, "the replay again")
    cc = MB.code_changes_at(R.root, MOD, at["rev"], [SRC + "/Source/Replay/Replay.Sources.props",
                                                       SRC + "/Source/Game/Fire.cs"])
    return (tests_only["state"] == MB.BUILT and has(library, "is older than the change %s" % library["rev"][:10])
            and cc == [SRC + "/Source/Game/Fire.cs"],
            (tests_only["state"], faults(tests_only), faults(library), cc))


def t_a_not_built_row_is_red():
    R = repo()
    nb = R.plant({CON + "/version/build_state.md": page(PAGE_ROWS + [("ash", "plan Ash", "ash buries", "not built",
                                                                       "Game/Ash.cs")])})
    bare = R.plant({CON + "/version/build_state.md": page(PAGE_ROWS + [("q", "plan Ash", "x", "partial", "-")])})
    odd = R.plant({CON + "/version/build_state.md": page(PAGE_ROWS + [("z", "plan Ash", "x", "maybe", "-")])})
    return (has(nb, "row ash", "is not built") and "Ash.cs" not in faults(nb)
            and has(bare, "row q is partial and does not name what is missing") and has(odd, "row z: the state 'maybe'"),
            (faults(nb), faults(bare), faults(odd)))


def t_every_locked_bar_has_a_row():
    R = repo()
    miss = R.plant({CON + "/version/build_state.md": page([r for r in PAGE_ROWS if r[0] != "r2"])})
    by_id = R.plant({CON + "/version/build_state.md": page([("smoke", "plan Smoke", "s", "built", "Game/Fire.cs")]
                                                           + [r for r in PAGE_ROWS if r[0] != "r2"])})
    return (has(miss, "locked bar smoke (Smoke rises) has no row") and "fire" not in faults(miss)
            and by_id["state"] == MB.BUILT, (faults(miss), faults(by_id)))


def t_every_contract_has_a_row():
    R = repo()
    miss = R.plant({CON + "/version/build_state.md": page([r for r in PAGE_ROWS if r[0] != "c_wind"])})
    return has(miss, "contract Wind of contracts.md has no row") and len(miss["faults"]) == 1, faults(miss)


def t_a_where_resolves():
    R = repo()

    def where(w):
        rows = [r if r[0] != "bar_fire" else r[:4] + (w,) for r in PAGE_ROWS]
        return R.plant({CON + "/version/build_state.md": page(rows)})
    nofile = where("Game/Nope.cs:TickFire")
    nosym = where("Game/Fire.cs:TickFire,Ghost")
    spaced = where("Game/Fire.cs:TickFire, WetCell, Ghost2")
    elsewhere = where("Game/Fire.cs:RM_FixThing")        # a def name: in the mod's Defs, not in that file
    norm = where("RM_Nowhere and Game/Fire.cs")
    other = where("RM_OtherThing, RM_FixThing, scenes/sc_fire.py, Fire.cs, contracts.md")
    ok = (has(nofile, "row bar_fire: its where names Game/Nope.cs") and has(nosym, "Ghost is not a word in")
          and "TickFire" not in faults(nosym) and has(spaced, "Ghost2 is not a word in") and "WetCell" not in faults(spaced)
          and elsewhere["state"] == MB.BUILT
          and any("RM_FixThing is not in" in n for n in elsewhere["notes"])
          and has(norm, "RM_Nowhere is in no C# or XML file") and other["state"] == MB.BUILT)
    return ok, (faults(nofile), faults(nosym), faults(spaced), elsewhere["notes"], faults(norm), faults(other))


def t_about_and_package_id():
    R = repo()
    nopid = R.plant({SRC + "/About/About.xml": "<ModMetaData><name>x</name></ModMetaData>\n"})
    gone = R.plant({SRC + "/About/About.xml": None})
    broken = R.plant({SRC + "/About/About.xml": "<ModMetaData><packageId>x</ModMetaData>\n"})
    return (has(nopid, "has no packageId") and has(gone, "About.xml is absent") and has(broken, "does not parse"),
            (faults(nopid), faults(gone), faults(broken)))


def t_the_dll_matches_its_source():
    R = repo()
    src = R.plant({SRC + "/Source/Game/Fire.cs": FIRE_CS + "// changed without a rebuild\n"})
    nodll = R.plant({SRC + "/Assemblies/FixMod.dll": None, SRC + "/Assemblies/FixMod.dll.srchash": None})
    nostamp = R.plant({SRC + "/Assemblies/FixMod.dll.srchash": None})
    swapped = R.plant({SRC + "/Assemblies/FixMod.dll": b"MZ other bytes"})
    return (has(src, "FixMod.dll does not match its source (MISMATCH", "Game/Fire.cs")
            and has(nodll, "has no DLL under Assemblies/") and has(nostamp, "has no .srchash beside it")
            and has(swapped, "does not match its source"), (faults(src), faults(nodll), faults(nostamp), faults(swapped)))


def t_defs_parse():
    R = repo()
    bad = R.plant({SRC + "/Defs/Things.xml": "<Defs><ThingDef><defName>RM_FixThing</defName></Defs>\n"})
    patch = R.plant({SRC + "/Patches/Things.xml": "<Patch><Operation>\n"})
    return (has(bad, "Defs/Things.xml does not parse") and has(patch, "Patches/Things.xml does not parse"),
            (faults(bad), faults(patch)))


def t_each_bar_has_a_runnable_test_row():
    R = repo()
    tt = json.loads(BASE[CON + "/version/test_table.json"])
    t1 = json.loads(json.dumps(tt))
    t1["tests"]["sc_fire"]["file"] = SRC + "/gone.py"
    t2 = json.loads(json.dumps(tt))
    t2["tests"]["sc_fire"]["command"] = "python3 %s/scenes/sc_gone.py" % SRC
    t3 = json.loads(json.dumps(tt))
    t3["bars"][0]["decides"] = []
    t4 = json.loads(json.dumps(tt))
    t4["bars"][0]["decides"] = ["sc_ghost"]
    rs = [R.plant({CON + "/version/test_table.json": json.dumps(t)}) for t in (t1, t2, t3, t4)]
    return (has(rs[0], "the file", "gone.py", "of its test sc_fire is absent")
            and has(rs[1], "the command of sc_fire names", "sc_gone.py") and has(rs[2], "bar fire has no deciding test")
            and has(rs[3], "sc_ghost has no row") and "LOOK8" not in " ".join(faults(r) for r in rs),
            [faults(r) for r in rs])


def t_the_runtime_surface_is_present():
    R = repo()
    rs = BASE[CON + "/version/runtime_surface.md"]
    field = R.plant({CON + "/version/runtime_surface.md": rs + "| `fieldB` | a float |\n"})
    cls = R.plant({CON + "/version/runtime_surface.md": rs + "\n## `RimMandrake.FixMod.RM_CompGone` (a comp)\n"})
    gone = R.plant({CON + "/version/runtime_surface.md": None})
    in_patch = R.plant({CON + "/version/runtime_surface.md": rs + "| `GhostField` | a float |\n",
                        SRC + "/Patches/Things.xml": "<Patch><!-- GhostField --><GhostField/></Patch>\n"})
    outside_source = R.plant({CON + "/version/runtime_surface.md": rs + "| `GhostField` | a float |\n",
                              SRC + "/Scratch.cs": "class Scratch { float GhostField; }\n"})
    return (has(field, "promises fieldB") and len(field["faults"]) == 1 and has(cls, "promises RM_CompGone")
            and gone["state"] == MB.BUILT and has(in_patch, "promises GhostField")
            and has(outside_source, "promises GhostField"),
            (faults(field), faults(cls), faults(gone), faults(in_patch)))


def t_form_faults_are_repaired_with_a_note():
    R = repo()
    rows = [("bar_fire", "bar Fire spreads", "fire spreads", "Built", "Game/Fire.cs:TickFire"),
            ("r2", "bar Smoke rises", "smoke", "unread: a live view", "RM_Fire")] + PAGE_ROWS[2:]
    text = page(rows, head="| Row ID | Source | Effect | State | Where |")
    r = R.plant({CON + "/version/build_state.md": text})
    nb = R.plant({CON + "/version/build_state.md": page(PAGE_ROWS + [("u", "plan Ash", "x", "NOT_BUILT: later",
                                                                      "-")])})
    # repair writes the canonical words into the working file and leaves every other byte
    work = os.path.join(_TMP, "repair")
    p = os.path.join(work, "design", "concepts", MOD, MB.PAGE)
    os.makedirs(os.path.dirname(p))
    with open(p, "w") as f:
        f.write(text)
    rc1, out1 = cli(["repair", MOD, "--root", work])
    with open(p) as f:
        new = f.read()
    rc2, out2 = cli(["repair", MOD, "--root", work])
    crlf = text.replace("\n", "\r\n").replace("| Row ID |", "|  Row ID  |")
    with open(p, "w", newline="") as f:
        f.write(crlf)
    cli(["repair", MOD, "--root", work])
    with open(p, newline="") as f:
        new_crlf = f.read()
    want_crlf = crlf.replace("|  Row ID  | Source | Effect | State | Where |",
                             "|  row id  | source | effect | state | where |")
    want_crlf = want_crlf.replace("| Built |", "| built |").replace("| unread: a live view |", "| UNREAD: a live view |")
    want = text.replace("| Row ID | Source | Effect | State | Where |", "| row id | source | effect | state | where |")
    want = want.replace("| Built |", "| built |").replace("| unread: a live view |", "| UNREAD: a live view |")
    ok = (r["state"] == MB.BUILT and any("header cell" in n for n in r["notes"])
          and any("'Built' read as 'built'" in n for n in r["notes"]) and has(nb, "row u", "is not built")
          and rc1 == 0 and new == want and rc2 == 0 and "NOTHING TO REPAIR" in out2 and new_crlf == want_crlf)
    return ok, (r["state"], r["notes"], faults(nb), rc1, out1, new[-400:], rc2, out2)


def _planted(state):
    return {"state": state, "faults": [("planted fault", "planted path")] if state == MB.NOT_BUILT else [],
            "notes": [], "why": "planted %s" % state}


def t_the_offline_build_exit_reads_it():
    import maturation as M
    a = RC.reread_met(_TMP, MOD, "offline_build", built=_planted(MB.NOT_BUILT))
    b = RC.reread_met(_TMP, MOD, "offline_build", built=_planted(MB.CNL))
    ok = a["met"] is False and "planted path" in a["why"] and b["met"] is None
    # the Stage 3 exit and build_facts, on the fixture of selftest_stage_three_needs_runtime (a mod with its DLL)
    import selftest_stage_three_needs_runtime as S3
    root = S3.concept_root()
    try:
        S3.code_mod(root)
        S3.write(root, "src/RimMandrake/%s/Assemblies/RM_X.dll" % S3.MOD, "MZ")
        MB.read = lambda *_a, **_k: _planted(MB.NOT_BUILT)
        f = M.build_facts(root, S3.MOD)
        res = M.evaluate(root, S3.MOD, "blind_challenge", by="selftest", why="mod built")
        cl = [x for x in res["verdict"]["refusals"] if x["clause"] == "mod_built"]
        text, _f = M.brief_text(root, S3.MOD)
        MB.read = lambda *_a, **_k: _planted(MB.BUILT)
        f2 = M.build_facts(root, S3.MOD)
        ok = ok and (cl and "planted path" in cl[0]["smallest_fix"]["what"] and f.get("owed") == "build"
                     and "mod_built" in (f.get("build_refusals") or []) and "mod_built" in (M.refused_ids(f) or [])
                     and "The census beside the build" in text and "mod_built" not in (f2.get("build_refusals") or []))
        return ok, (a, b, cl[:1], f.get("owed"), f.get("build_refusals"), f2.get("build_refusals"))
    finally:
        MB.read = _REAL_READ
        shutil.rmtree(root, ignore_errors=True)


def t_show_names_the_reading_on_the_offline_card():
    rec = {"version": "0.1.0", "stage": "blind_challenge", "cards": {"offline_build": {
        "card": "offline_build", "by": "program", "commit": "a" * 40, "at": "x", "version": "0.1.0"}}}
    tt = {"tests": {}}
    real = RC.git_head
    try:
        RC.git_head = lambda _root: "a" * 40
        good = RC.read_states(_TMP, MOD, rec=rec, tt=tt, built=_planted(MB.BUILT))
        bad = RC.read_states(_TMP, MOD, rec=rec, tt=tt, built=_planted(MB.NOT_BUILT))
        blind = RC.read_states(_TMP, MOD, rec=rec, tt=tt, built=_planted(MB.CNL))
    finally:
        RC.git_head = real
    ob = lambda s: s["offline_build"]     # noqa: E731
    ok = (ob(good)[0] == RC.COMPLETE and "mod-built BUILT" in ob(good)[1] and ob(bad)[0] == RC.OPEN
          and "mod-built NOT BUILT" in ob(bad)[1] and "planted path" in ob(bad)[1] and ob(blind)[0] == RC.CNL
          and "mod-built COULD NOT LOOK" in ob(blind)[1] and bad["blind_challenge"] == good["blind_challenge"])
    return ok, (ob(good), ob(bad), ob(blind))


def t_the_live_gate_refuses_an_unbuilt_mod():
    open_states = {c: (RC.COMPLETE, "planted") for c in RC.CARDS}
    open_states["_met"] = {}
    plan = lambda _m: {"state": "OK", "runs": {"sc_fire": "front"}}     # noqa: E731
    g_ok = RC.live_gate(_TMP, MOD, fast_add=False, check="sc_fire", fx_states=lambda _m: open_states, fx_plan=plan,
                        fx_built=lambda _m: _planted(MB.BUILT))
    g_no = RC.live_gate(_TMP, MOD, fast_add=False, check="sc_fire", fx_states=lambda _m: open_states, fx_plan=plan,
                        fx_built=lambda _m: _planted(MB.NOT_BUILT))
    g_cnl = RC.live_gate(_TMP, MOD, fast_add=False, check="sc_fire", fx_states=lambda _m: open_states, fx_plan=plan,
                         fx_built=lambda _m: _planted(MB.CNL))
    asked = []
    g_fa = RC.live_gate(_TMP, MOD, fast_add=True, check="sc_fire", fx_plan=plan,
                        fx_built=lambda _m: asked.append(1) or _planted(MB.NOT_BUILT))
    ok = (g_ok["state"] == RC.GATE_OPEN and g_no["state"] == RC.GATE_REFUSED and "planted path" in g_no["path"]
          and "mod_built.py check %s" % MOD in g_no["path"] and "mod-built NOT BUILT" in g_no["why"][0]
          and g_cnl["state"] == RC.CNL and g_fa["state"] == RC.GATE_OPEN and not asked)
    return ok, (g_ok, g_no, g_cnl, g_fa)


def t_a_look_starts_only_on_a_built_mod():
    import judge_beside as JB
    import maturation_dispatch as MD
    R = repo()
    calls = []

    def runner(*a, **k):
        calls.append(a)
        raise OSError("RUNNER CALLED")
    git(R.root, "checkout", "-q", "--detach", R.built)
    R.put({CON + "/version/build_state.md": page(PAGE_ROWS + [("x9", "plan Scope", "x", "not built", "-")])})
    bad = R.commit("an unbuilt row")
    git(R.root, "update-ref", "refs/remotes/origin/main", bad)
    blocked = _CONTROL.blocked
    _CONTROL.blocked = lambda *_a, **_k: None      # the advancing list and holds are not what this test reads
    try:
        rc_l, why_l, unit_l = MD.launch_card_look(R.root, MOD, "opus", 1, 1000.0, 0.0, runner=runner)
        # The published bad commit remains an ancestor of the now-built branch tip.
        R.put({CON + "/version/build_state.md": page()})
        restored = R.commit("restore the built census")
        git(R.root, "update-ref", "refs/remotes/origin/main", restored)
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            rc_bad = JB.main(["look", MOD, "blind_round", "--sha", bad], root=R.root, runner=runner)
            rc_live = JB.main(["look", MOD, "live_game", "--sha", bad], root=R.root, runner=runner)
        text = err.getvalue()
        n_after_refusals = len(calls)
        err2 = io.StringIO()
        with contextlib.redirect_stderr(err2):
            JB.main(["look", MOD, "blind_round", "--sha", restored], root=R.root, runner=runner)
    finally:
        _CONTROL.blocked = blocked
    ok = (rc_bad == 2 and rc_live == 2 and text.count("mod-built NOT BUILT") == 2 and "path to pass" in text
          and n_after_refusals == 0 and rc_l == 2 and unit_l is None and "mod-built NOT BUILT" in why_l
          and "mod-built" not in err2.getvalue() and "Look could not finish" in err2.getvalue())
    return ok, (rc_bad, rc_live, text[:600], n_after_refusals, rc_l, why_l[:300], err2.getvalue()[:300])


HOME_MOD = "HomeMod"
HCON = "design/concepts/HomeMod"


def _home_files(home):
    """HomeMod: a mod with no folder of its own, whose code lives in FixMod's folder (code_home.json names it)."""
    fs = {HCON + "/code_home.json": home if isinstance(home, str) else json.dumps(home)}
    for rel in ("version/locked_bars.json", "version/test_table.json", "version/runtime_surface.md"):
        fs[HCON + "/" + rel] = BASE[CON + "/" + rel].replace('"mod": "FixMod"', '"mod": "HomeMod"')
    return fs


def t_a_code_home_names_the_folders():
    """A mod built in another mod's folder (DirectSun in Creature Behaviors) reads its code from the folders that
    design/concepts/<Mod>/code_home.json names; `only` narrows what makes its census stale; a malformed or absent home
    is a fault with its path to pass, never a pass (item RIMMANDRAKE_READ_MOD_CODE_HOME_DIRECTSUN_HAS_NO_FOLDER)."""
    R = repo()
    git(R.root, "checkout", "-q", "--detach", R.built)
    home = {"mod": HOME_MOD, "homes": [{"folder": SRC, "only": [SRC + "/Source/Game", SRC + "/Defs"]}]}
    R.put(_home_files(home))
    R.commit("HomeMod's code home and version files")
    R.put({HCON + "/version/build_state.md": page()})
    built = R.commit("HomeMod's census")
    good = MB.read(R.root, HOME_MOD, built)
    R.put({SRC + "/Patches/Fire.xml": FIRE_PATCH.replace("WoodLog", "Steel")})
    outside = MB.read(R.root, HOME_MOD, R.commit("a FixMod patch outside HomeMod's only"))
    R.put({SRC + "/Defs/Things.xml": "<Defs><ThingDef><defName>RM_FixThing</defName></ThingDef><ThingDef>"
                                     "<defName>RM_Two</defName></ThingDef></Defs>\n"})
    inside = MB.read(R.root, HOME_MOD, R.commit("a def inside HomeMod's only"))
    git(R.root, "checkout", "-q", "--detach", built)
    R.put(_home_files({"mod": HOME_MOD, "homes": [{"folder": "src/RimMandrake/NoSuchMod"}]}))
    gone = MB.read(R.root, HOME_MOD, R.commit("a home that does not exist"))
    git(R.root, "checkout", "-q", "--detach", built)
    R.put(_home_files("{not json"))
    bad = MB.read(R.root, HOME_MOD, R.commit("a home that does not parse"))
    git(R.root, "checkout", "-q", "--detach", built)
    R.put(_home_files({"mod": HOME_MOD, "homes": [{"folder": SRC, "only": ["src/RimMandrake/OtherMod/Source"]}]}))
    astray = MB.read(R.root, HOME_MOD, R.commit("an only outside its folder"))
    git(R.root, "checkout", "-q", "--detach", R.built)
    dflt = MB.code_homes(MOD, lambda rel: None, lambda rel: rel == SRC)
    ok = (good["state"] == MB.BUILT and outside["state"] == MB.BUILT
          and has(inside, "is older than the change") and has(gone, "code_home.json", "NoSuchMod")
          and has(bad, "code_home.json") and has(astray, "code_home.json", "OtherMod")
          and dflt == ([{"folder": SRC, "only": None}], None))
    return ok, (good["state"], faults(good), outside["state"], faults(outside), faults(inside), faults(gone),
                faults(bad), faults(astray), dflt)


def t_a_judge_loop_fix_keeps_the_page_fresh():
    """A judge-loop fix that changes code updates build_state.md in the same commit, and mod_built counts a new blind
    judge's sealed PASS validation of judge-loop fix commit(s) as the independent read; a code change outside a judge
    loop still reads NOT BUILT (item RIMMANDRAKE_FIX_JUDGE_FIX_LEAVES_BUILD_STATE_STALE_REPAIR_RUN_EACH_TIME)."""
    import judge_beside as JB
    R = repo()
    git(R.root, "checkout", "-q", "--detach", R.built)
    fire_v2 = FIRE_CS.replace("int fieldA;", "int fieldA = 2;")
    dll_v2 = b"MZ fixture dll v2"
    R.put({
        SRC + "/Source/Game/Fire.cs": fire_v2,
        SRC + "/Assemblies/FixMod.dll": dll_v2,
        SRC + "/Assemblies/FixMod.dll.srchash": stamp(fire_v2, dll_v2),
    })
    fix_sha = R.commit("judge-loop fix without build_state")
    unval = MB.read(R.root, MOD, fix_sha)
    refuse = {"look_id": "LOOK-FixMod-blind_round-1-r1", "mod": MOD, "kind": "blind_round",
              "verdict": "REFUSE", "commit": R.built, "void": False, "sealed": True,
              "sealed_at": "2026-12-07T02:00:00Z", "writer": "JUDGE.LOOK-FixMod-blind_round-1-r1"}
    refuse["seal_sha256"] = JB._seal_digest(refuse)
    passed = {"look_id": "LOOK-FixMod-blind_round-1-r2", "mod": MOD, "kind": "blind_round",
              "verdict": "PASS", "commit": fix_sha, "void": False, "sealed": True,
              "sealed_at": "2026-12-07T02:05:00Z", "writer": "JUDGE.LOOK-FixMod-blind_round-1-r2"}
    passed["seal_sha256"] = JB._seal_digest(passed)
    loop_rec = {"kind": "judge_loop", "look_kind": "blind_round", "mod": MOD, "commit": fix_sha,
                "cause": "validated", "looks": [refuse["look_id"], passed["look_id"]],
                "repairs": [{"kind": "mod_fault", "commit": fix_sha, "baseline": R.built,
                             "look_id": refuse["look_id"]}]}
    verdicts_rel = CON + "/" + JB.SEALED_REL.replace("\\", "/")
    R.put({verdicts_rel: "\n".join(json.dumps(x, sort_keys=True) for x in (refuse, passed, loop_rec)) + "\n"})
    val_sha = R.commit("publish sealed validation")
    val_read = MB.read(R.root, MOD, val_sha)
    # Code change outside a judge loop after the validated fix still reads NOT BUILT
    fire_v3 = FIRE_CS.replace("int fieldA;", "int fieldA = 3;")
    dll_v3 = b"MZ fixture dll v3"
    R.put({
        SRC + "/Source/Game/Fire.cs": fire_v3,
        SRC + "/Assemblies/FixMod.dll": dll_v3,
        SRC + "/Assemblies/FixMod.dll.srchash": stamp(fire_v3, dll_v3),
    })
    outside_read = MB.read(R.root, MOD, R.commit("outside code change"))
    # Same-judge PASS does not count as an independent validation
    git(R.root, "checkout", "-q", "--detach", fix_sha)
    same = dict(passed, look_id=refuse["look_id"], writer="JUDGE." + refuse["look_id"])
    same["seal_sha256"] = JB._seal_digest(same)
    R.put({verdicts_rel: "\n".join(json.dumps(x, sort_keys=True) for x in (refuse, same, loop_rec)) + "\n"})
    same_read = MB.read(R.root, MOD, R.commit("same judge pass"))
    # Two refusals from successive looks, two recorded fixes, and a fresh judge's PASS at the final fix.
    git(R.root, "checkout", "-q", "--detach", fix_sha)
    R.put({
        SRC + "/Source/Game/Fire.cs": fire_v3,
        SRC + "/Assemblies/FixMod.dll": dll_v3,
        SRC + "/Assemblies/FixMod.dll.srchash": stamp(fire_v3, dll_v3),
    })
    second_fix = R.commit("second judge-loop fix")
    second_refuse = dict(refuse, look_id=passed["look_id"], writer=passed["writer"], commit=fix_sha,
                         sealed_at=passed["sealed_at"])
    second_refuse["seal_sha256"] = JB._seal_digest(second_refuse)
    final_id = "LOOK-FixMod-blind_round-1-r3"
    final_pass = dict(passed, look_id=final_id, writer="JUDGE." + final_id, commit=second_fix,
                      sealed_at="2026-12-07T02:10:00Z")
    final_pass["seal_sha256"] = JB._seal_digest(final_pass)
    multi_loop = dict(loop_rec, commit=second_fix, looks=[refuse["look_id"], second_refuse["look_id"], final_id],
                      repairs=loop_rec["repairs"] + [{"kind": "mod_fault", "commit": second_fix,
                                                     "baseline": fix_sha, "look_id": second_refuse["look_id"]}])
    R.put({verdicts_rel: "\n".join(json.dumps(x, sort_keys=True)
                                  for x in (refuse, second_refuse, final_pass, multi_loop)) + "\n"})
    multi_read = MB.read(R.root, MOD, R.commit("publish validation of both repairs"))
    git(R.root, "checkout", "-q", "--detach", R.built)
    # Helper checks used by judge_beside.run_card_remediation
    cc_prod = MB.code_changes_at(R.root, MOD, R.built, [SRC + "/Source/Game/Fire.cs", SRC + "/Source/SelfTest/T.cs"])
    cc_test = MB.code_changes_at(R.root, MOD, R.built, [SRC + "/Source/SelfTest/T.cs"])
    ok = (has(unval, "is older than the change")
          and val_read["state"] == MB.BUILT
          and any("judge-loop validation:" in n for n in val_read["notes"])
          and has(outside_read, "is older than the change")
          and has(same_read, "is older than the change")
          and multi_read["state"] == MB.BUILT
          and any("judge-loop validation:" in n for n in multi_read["notes"])
          and cc_prod == [SRC + "/Source/Game/Fire.cs"] and cc_test == []
          and MB.page_not_older_than_code(R.root, MOD, R.built) is True
          and MB.page_not_older_than_code(R.root, MOD, fix_sha) is False)
    return ok, (faults(unval), val_read["state"], val_read["notes"], faults(outside_read), faults(same_read),
                multi_read["state"], faults(multi_read), cc_prod, cc_test)


def t_remediation_refuses_stale_census_before_validation():
    from contextlib import ExitStack
    from unittest.mock import patch
    import judge_beside as JB

    results = {}
    for test_only in (False, True):
        r = Repo("remediation-test" if test_only else "remediation-production")
        test_path = SRC + "/Source/SelfTest/Regression.cs"
        edits = {test_path: "class Regression {}\n"}
        if not test_only:
            # An earlier census edit appears in the diff, but predates the final code change.
            r.put({CON + "/version/build_state.md": page() + "\nAn earlier census.\n"})
            r.commit("census before the fix")
            edits[SRC + "/Defs/Things.xml"] = "<Defs/>\n"
        r.put(edits)
        fixed = r.commit("published fixture repair")
        git(r.root, "update-ref", "refs/remotes/origin/main", fixed)
        refusal = {"look_id": "initial", "version": "0.1.0", "verdict": "REFUSE", "starts_fix": True,
                   "scope": ["fire"], "commit": r.built}
        validated = []

        def inspect(pin, prep, room, scope):
            if pin == r.built:
                return refusal
            validated.append(pin)
            return {"look_id": "validator", "verdict": "PASS", "scope": scope, "commit": pin}

        def loop(root, mod, kind, pin, scope, room, brief, bars, judge, *, mod_fixer_fn, **kwargs):
            packet = {"scope": scope}
            judge(packet=packet, commit=pin)
            fix = mod_fixer_fn(refusal={"clause": "fire"}, commit=pin,
                               launch={"clone": root, "cwd": root, "env": {}, "argv": [], "session_id": "fixture"})
            judge(packet=packet, commit=fix["commit"])
            return {"stopped": False, "needs_conductor": None, "alarms": [], "neutral_reads": []}

        answer = {"commit": fixed, "published_from": r.root, "test_id": test_path,
                  "test_command": "fixture", "red_rc": 1, "green_rc": 0}
        with ExitStack() as stack:
            for name, replacement in {
                "prepare": dict(return_value=None), "valid_seal": dict(return_value=True),
                "read_sealed_verdicts": dict(return_value=[]), "run_judge_loop": dict(side_effect=loop),
                "_judge_process": dict(return_value=None), "_json_answer": dict(return_value=answer),
                "verify_mod_fix": dict(return_value=None),
            }.items():
                stack.enter_context(patch.object(JB, name, **replacement))
            out = JB.run_card_remediation(r.root, MOD, "blind_round", r.built, "opus", None, inspect,
                                          fixer_clone=r.root)
        results[test_only] = (out, validated)
    refused, attempts = results[False]
    passed, accepted = results[True]
    return (refused["verdict"] == "STOPPED" and "older than the code change" in refused["loop"].get("why", "")
            and not attempts and passed["verdict"] == "PASS" and accepted == [passed["commit"]]), results


def t_a_path_check_starts_one_git_process():
    """The page's promise of that name. `Tree.exists` answered each path with a `git cat-file -e` process of its own:
    1,333 of the 1,451 git processes of one Dispatch tick (2026-12-07). It answers from one `git cat-file --batch-check`,
    and gives the answer that `cat-file -e` gives for a file, a folder, an absent path, a folder named with a trailing
    slash and a name git cannot resolve."""
    R = repo()
    paths = [SRC + "/About/About.xml", SRC + "/Source", SRC + "/Source/", CON + "/version/test_table.json", "no/such/file.py",
             SRC + "/About/About.xml/x", "src/RimMandrake/Fix Mod/with space", SRC + "/Source/Game/Fire.cs^{tree}", ""]
    t = MB.Tree(R.root, R.built)
    want = {}
    for p in paths:
        r = subprocess.run(["git", "-C", R.root, "cat-file", "-e", "%s:%s" % (R.built, p.rstrip("/"))], capture_output=True)
        want[p] = r.returncode == 0
    spawned = []
    real_run, real_popen = subprocess.run, subprocess.Popen
    subprocess.run = lambda *a, **k: (spawned.append(a[0][3:5] if a and len(a[0]) > 4 else a), real_run(*a, **k))[1]
    subprocess.Popen = lambda *a, **k: (spawned.append(a[0][3:5] if a and len(a[0]) > 4 else a), real_popen(*a, **k))[1]
    try:
        got = {p: t.exists(p) for p in paths}
        again = {p: t.exists(p) for p in paths}
    finally:
        subprocess.run, subprocess.Popen = real_run, real_popen
        t.close()
    return got == want and again == want and len(spawned) <= 1 and any(want.values()) and not all(want.values()), (
        got, want, spawned)


def t_a_commit_is_resolved_in_the_batch_reader():
    """The page's promise of that name. `_resolve_commit` started one `git rev-parse` for each judge-loop repair and
    verdict record it read: 4 processes on each 60 s Dispatch tick that read ExplosiveKnockback at pre_human, 17 for one
    DirectSun read (measured 2026-12-16, waste read 34). It answers from the view's one `git cat-file --batch-check`,
    asks each name once, and gives the answer `git rev-parse --verify --quiet <sha>^{commit}` gives for a full, short and
    upper-case commit sha, a tree sha, an absent sha and a string that is not a sha."""
    R = repo()
    tree_sha = git(R.root, "rev-parse", R.built + "^{tree}")
    specs = [R.built, R.built[:7], R.built.upper(), R.code, tree_sha, "deadbeefdeadbeef", "HEAD", "", None, R.built]
    want = {}
    for s in specs:
        r = subprocess.run(["git", "-C", R.root, "rev-parse", "--verify", "--quiet", "%s^{commit}" % s],
                           capture_output=True, text=True)
        ok_form = isinstance(s, str) and len(s) >= 7 and all(c in "0123456789abcdefABCDEF" for c in s)
        want[s] = r.stdout.strip().lower() if (ok_form and r.returncode == 0) else None
    t = MB.Tree(R.root, R.built)
    spawned = []
    real_run, real_popen = subprocess.run, subprocess.Popen
    subprocess.run = lambda *a, **k: (spawned.append(a[0][3:5] if a and len(a[0]) > 4 else a), real_run(*a, **k))[1]
    subprocess.Popen = lambda *a, **k: (spawned.append(a[0][3:5] if a and len(a[0]) > 4 else a), real_popen(*a, **k))[1]
    try:
        got = {s: MB._resolve_commit(t, s) for s in specs}
        again = {s: MB._resolve_commit(t, s) for s in specs}
    finally:
        subprocess.run, subprocess.Popen = real_run, real_popen
        t.close()
    return (got == want and again == want and len(spawned) <= 1 and want[R.built] == R.built
            and want[tree_sha] is None and want["deadbeefdeadbeef"] is None), (got, want, spawned)


def t_a_listed_folder_is_not_listed_again():
    """The page's promise of that name. `Tree.files(<home>/Source)` started a `git ls-tree` of its own after
    `Tree.files(<home>)` had listed the whole home: 7 of DirectSun's 14 ls-tree processes, 1 of ExplosiveKnockback's 2
    on each Dispatch tick at pre_human (measured 2026-12-16, waste read 34). A folder under a listed folder is answered
    from that listing, with the same paths in the same order as its own `git ls-tree -r --name-only`."""
    R = repo()
    sub = [SRC + "/Source", SRC + "/Source/", SRC + "/Source/Game", SRC + "/About/About.xml", SRC + "/Sour", SRC + "/no"]
    want = {}
    for q in sub:
        want[q] = [ln for ln in git(R.root, "ls-tree", "-r", "--name-only", R.built, "--", q).splitlines() if ln]
    t = MB.Tree(R.root, R.built)
    spawned = []
    real_run = subprocess.run
    subprocess.run = lambda *a, **k: (spawned.append(a[0][3:5]), real_run(*a, **k))[1]
    try:
        whole = t.files(SRC)
        got = {q: t.files(q) for q in sub}
    finally:
        subprocess.run = real_run
        t.close()
    return got == want and len(spawned) == 1 and bool(whole) and bool(want[SRC + "/Source"]), (got, want, spawned)


def _planted_table(source=None, reads=None):
    """FixMod's table with one planted input fault: bar `fire` names `source`, check T_K reads `reads`."""
    tt = json.loads(BASE[CON + "/version/test_table.json"])
    if source:
        tt["bars"][0]["source"] = source
    if reads:
        tt["tests"]["T_K"]["reads"] = reads
    return json.dumps(tt)


def t_a_look_room_is_built_dry_before_a_look_launches():
    import form_fault as FF
    import judge_beside as JB
    import maturation_dispatch as MD
    R = repo()
    git(R.root, "checkout", "-q", "--detach", R.built)
    calls = []

    def runner(*a, **k):
        calls.append(a)
        raise OSError("RUNNER CALLED")
    blocked = _CONTROL.blocked
    _CONTROL.blocked = lambda *_a, **_k: None
    out = []
    try:
        for label, table in (("source", _planted_table(source="nosuch.json")),
                             ("reads", _planted_table(reads=["design/nothing/here.py"]))):
            R.put({CON + "/version/test_table.json": table})
            bad = R.commit("a table that names no file: " + label)
            git(R.root, "update-ref", "refs/remotes/origin/main", bad)
            rc_l, why_l, unit_l = MD.launch_card_look(R.root, MOD, "opus", 1, 1000.0, 0.0, runner=runner)
            rcs, errors = [], []
            for kind in ("blind_round", "live_game", "code_fix", "repaired_check", "art", "walk_brief"):
                err = io.StringIO()
                with contextlib.redirect_stderr(err):
                    rcs.append(JB.main(["look", MOD, kind, "--sha", bad], root=R.root, runner=runner))
                errors.append(err.getvalue())
            out.append((label, rc_l, unit_l, why_l, rcs, errors))
        missing_file = "design/nothing/validation.py"
        table = json.loads(BASE[CON + "/version/test_table.json"])
        table["tests"]["T_K"]["file"] = missing_file
        R.put({CON + "/version/test_table.json": json.dumps(table)})
        bad_file = R.commit("a check whose file does not exist")
        git(R.root, "update-ref", "refs/remotes/origin/main", bad_file)
        file_error = io.StringIO()
        with contextlib.redirect_stderr(file_error):
            file_rc = JB.main(["look", MOD, "code_fix", "--sha", bad_file], root=R.root, runner=runner)
        # a sound table builds the room dry and is not refused by it
        R.put({CON + "/version/test_table.json": BASE[CON + "/version/test_table.json"]})
        good = R.commit("the sound table")
        git(R.root, "update-ref", "refs/remotes/origin/main", good)
        dry = JB.dry_room_faults(R.root, MOD, "blind_round", good)
    finally:
        _CONTROL.blocked = blocked
    want = {"source": ("fire", "nosuch.json", CON + "/nosuch.json"),
            "reads": ("smoke", "design/nothing/here.py", "design/nothing/here.py")}
    file_text = file_error.getvalue()
    file_repair = file_text.partition("REPAIR:")[2].splitlines()
    ok = (not calls and dry == [] and file_rc == 2 and FF.fault_class(file_text) == "form"
          and "bar smoke" in file_text and "check T_K file" in file_text and missing_file in file_text
          and bool(file_repair) and CON + "/version/test_table.json" in file_repair[0])
    for label, rc_l, unit_l, why_l, rcs, errors in out:
        ident, value, path = want[label]
        for text in [why_l, *errors]:
            ok = ok and text.count("REPAIR:") >= 1 and ident in text and value in text and path in text
            ok = ok and CON + "/version/test_table.json" in text.split("REPAIR:", 1)[1]
            ok = ok and FF.fault_class(text) == "form"
        ok = ok and rc_l == 2 and unit_l is None and why_l.startswith(FF.FORM_HEAD) and set(rcs) == {2}
    # a refused-for-form launch books no failed try; a failure of substance still does
    ok = ok and MD.card_look_refusal_spends(why_l) is False and MD.card_look_refusal_spends("judge service exited 1")
    return ok, (file_rc, file_text[:400], calls, dry,
                [(l, r, u, w[:400], rc, [e[:400] for e in errors]) for l, r, u, w, rc, errors in out])


def main():
    tests = (t_check_exits_by_state, t_a_page_is_owed, t_a_page_older_than_the_code_is_stale,
             t_a_change_to_the_offline_tests_leaves_the_page_fresh,
             t_a_change_to_a_sibling_test_project_leaves_the_page_fresh, t_a_not_built_row_is_red,
             t_every_locked_bar_has_a_row, t_every_contract_has_a_row, t_a_where_resolves, t_about_and_package_id,
             t_the_dll_matches_its_source, t_defs_parse, t_each_bar_has_a_runnable_test_row,
             t_the_runtime_surface_is_present, t_form_faults_are_repaired_with_a_note,
             t_the_offline_build_exit_reads_it, t_show_names_the_reading_on_the_offline_card,
             t_the_live_gate_refuses_an_unbuilt_mod, t_a_look_starts_only_on_a_built_mod,
             t_a_code_home_names_the_folders, t_a_judge_loop_fix_keeps_the_page_fresh,
             t_remediation_refuses_stale_census_before_validation, t_a_path_check_starts_one_git_process,
             t_a_commit_is_resolved_in_the_batch_reader, t_a_listed_folder_is_not_listed_again,
             t_a_look_room_is_built_dry_before_a_look_launches)
    failed = 0
    for t in tests:
        try:
            ok, detail = t()
        except Exception:     # noqa: BLE001  a crash is this test's FAIL
            ok, detail = False, traceback.format_exc()[-1500:]
        print("%-6s %s%s" % ("ok" if ok else "FAIL", t.__name__, "" if ok else "  " + str(detail)[:1500]))
        failed += 0 if ok else 1
    print("%d of %d tests failed" % (failed, len(tests)))
    shutil.rmtree(_TMP, ignore_errors=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
