#!/usr/bin/env python3
"""selftest_mutation_census.py: the promises of design/specs/2026-12-05-game-side-mutation-census/boundary.md, one test
of each name (item RIMMANDRAKE_NAME_GAME_SIDE_FILES_NO_OFFLINE_TEST_CATCHES_TEN_FAULTS_GREEN).

The real code (mutation_census.py; report_cards.main `show`) against a throwaway git repository that holds one small
mod (FixMod): one game-side file that its offline check reads (Read.cs), one that no check reads (Unread.cs), a pure
kernel, a test file and a generated file. Offline: no game, dotnet, model or landing; the scratch copies live in the
throwaway folder.

    python3 src/RimMandrake/rimflow/selftest_mutation_census.py      exit 0 all pass, 1 a failure
"""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import traceback
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mutation_census as MC        # noqa: E402

_TMP = tempfile.mkdtemp(prefix="selftest_mutation_census_")
os.environ.setdefault("RM_UNDER_SELFTEST", "1")     # control.db_path: a store of its own, never the live one
os.environ["RM_CONTROL_DB"] = os.path.join(_TMP, "control.sqlite")
MOD = "FixMod"
SRC = "src/RimMandrake/FixMod/Source"

READ_CS = """using Verse;
namespace RimMandrake.FixMod {
    public static class Read {
        public static bool Lit(int a, int b, bool c) { return a == b && c; }
    }
}
"""
UNREAD_CS = """using RimWorld;
namespace RimMandrake.FixMod {
    // a comment with == and true that is no site
    public static class Unread {
        public static bool Gone(int x, int y) { var s = "x != y"; return x != y || x >= 3; }
    }
}
"""
CHECK_PY = """import sys
t = open("src/RimMandrake/FixMod/Source/Game/Read.cs").read()
ok = "return a == b && c;" in t
print("PASS [read]" if ok else "FAIL [read]: Lit no longer reads a == b && c")
sys.exit(0 if ok else 1)
"""
# a check that reads a compile error on Read.cs when Read.cs changes (a plant that does not compile)
CHECK_CS_PY = """import sys
t = open("src/RimMandrake/FixMod/Source/Game/Read.cs").read()
if "return a == b && c;" not in t:
    print("src/RimMandrake/FixMod/Source/Game/Read.cs(4,60): error CS0019: Operator cannot be applied")
    sys.exit(1)
print("PASS [compiles]")
"""
TABLE = {"mod": MOD, "tests": {
    "T_READ": {"id": "T_READ", "kind": "offline", "stage": "3", "file": "src/RimMandrake/FixMod/check.py",
               "command": "python3 src/RimMandrake/FixMod/check.py",
               "reads": ["src/RimMandrake/FixMod/Source/Game/Read.cs"]},
    "T_READ_PART": {"id": "T_READ_PART", "kind": "offline", "stage": "3",
                    "command": "python3 src/RimMandrake/FixMod/check.py --only read"},
    "T_PY": {"id": "T_PY", "kind": "offline", "stage": "3", "file": "src/RimMandrake/FixMod/other_check.py"},
    "T_LIVE": {"id": "T_LIVE", "kind": "live", "stage": "6", "command": "python3 scene.py run x"},
}}


def git(root, *args):
    p = subprocess.run(["git", "-C", root] + list(args), capture_output=True, text=True)
    assert p.returncode == 0, (args, p.stderr)
    return p.stdout.strip()


def write(root, rel, text):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="") as fh:
        fh.write(text)


def fixture(name, check=CHECK_PY):
    root = os.path.join(_TMP, name)
    os.makedirs(root)
    git(root, "init", "-q")
    git(root, "config", "user.email", "selftest@example.invalid")
    git(root, "config", "user.name", "selftest")
    write(root, SRC + "/Game/Read.cs", READ_CS)
    write(root, SRC + "/Game/Unread.cs", UNREAD_CS)
    write(root, SRC + "/Kernel/Pure.cs", "namespace K { static class P { static bool F(int a) => a == 1; } }\n")
    write(root, SRC + "/SelfTest/Tests.cs", "using Verse;\nclass T { bool F(int a) => a == 1; }\n")
    write(root, SRC + "/Game/Generated/Gen.cs", "using Verse;\nclass G { bool F(int a) => a == 1; }\n")
    write(root, "src/RimMandrake/FixMod/check.py", check)
    write(root, "src/RimMandrake/FixMod/other_check.py", "print('PASS [other]')\n")
    write(root, "design/concepts/FixMod/version/test_table.json", json.dumps(TABLE, indent=1))
    write(root, "README.md", "fixture\n")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "fixture")
    return root


def snapshot(root):
    out = {}
    for d, _dirs, files in os.walk(root):
        if "/.git" in d + "/":
            continue
        for f in files:
            with open(os.path.join(d, f), "rb") as fh:
                out[os.path.relpath(os.path.join(d, f), root)] = fh.read()
    return out


def census(root, **kw):
    return MC.census(root, MOD, scratch=os.path.join(_TMP, "scratch"), **kw)


# ------------------------------------------------------------------ the tests, one per promise
def t_game_side_files_name_the_game():
    root = fixture("files")
    got = MC.game_side_files(root, "src/RimMandrake/FixMod")
    want = [SRC + "/Game/Read.cs", SRC + "/Game/Unread.cs"]
    return got == want, "game_side_files = %s" % got


def t_sites_skip_comments_strings_and_operator_declarations():
    t = ('#if A == B\n// x == y\n/* p != q */\nclass X {\n'
         ' public static bool operator ==(X a, X b) => a.v == b.v;\n'
         ' public static bool operator true(X a) => false;\n'
         ' void F() { var s = "a == b"; var v = @"q ""=="" r"; var i = $"{(k ? "m==" : "n")} || {j}";\n'
         ' var raw = """"a """ == b"""";\n'
         ' char c = \'\\\'\'; x >>= 1; y <<= 2; f = q => q >= 3; if (a && b) z = true; }\n}\n')
    got = [(op, t[off - 2:off + len(op) + 2]) for off, op in MC.sites(t)]
    ops = [op for op, _ in got]
    want = ["==", "false", ">=", "&&", "true"]     # == of a.v == b.v, false, >=, &&, true; nothing else
    return ops == want, "sites = %s" % got


def t_a_plant_flips_spread_sites():
    text = "".join("bool f%d(int a) { return a == %d; }\n" % (i, i) for i in range(9))
    p1, w1 = MC.plant(text, 3)
    p2, w2 = MC.plant(text, 3)
    lines = [w["line"] for w in w1]
    diff = [i for i, (a, b) in enumerate(zip(text, p1)) if a != b]
    ok = (p1 == p2 and w1 == w2 and lines == [2, 5, 8] and len(p1) == len(text) and len(diff) == 3
          and p1.count("!=") == 3 and MC.plant("int a;\n", 3) == ("int a;\n", []))
    return ok, "lines %s, %d bytes changed" % (lines, len(diff))


def t_offline_commands_drop_the_parts_of_a_whole():
    got = MC.offline_commands(TABLE)
    want = ["python3 src/RimMandrake/FixMod/check.py", "python3 src/RimMandrake/FixMod/other_check.py"]
    lone = MC.offline_commands({"tests": [{"kind": "offline", "command": "python3 t.py --only a"}]})
    return got == want and lone == ["python3 t.py --only a"], "commands = %s; lone = %s" % (got, lone)


def t_a_red_baseline_reads_new_labels():
    base = {"rc": 1, "labels": ["FAIL [timing]"]}
    same = MC.reads_red(base, {"rc": 1, "labels": ["FAIL [timing]"]})
    new = MC.reads_red(base, {"rc": 1, "labels": ["FAIL [timing]", "FAIL [plume]"]})
    blind = MC.reads_red({"rc": 1, "labels": []}, {"rc": 1, "labels": ["FAIL [x]"]})
    green = MC.reads_red({"rc": 0, "labels": []}, {"rc": 2, "labels": []})
    hung = MC.reads_red({"rc": 0, "labels": []}, {"rc": None, "labels": [], "timed_out": True})
    hung_red = MC.reads_red({"rc": 1, "labels": []}, {"rc": None, "labels": [], "timed_out": True})
    labels = MC.fail_labels("FAIL [a/b]: cost 0.1\nFAIL: test_x (m.C)\nERROR: test_y (m.C)\nok FAIL inside\n"
                            "FAIL [game_smoke:room] (rc=82):\nFAIL [kernels] (rc=1):\n")
    ok = (same is False and new is True and blind is None and green is True and hung is True
          and hung_red is True
          and labels == {"FAIL [a/b]", "FAIL: test_x (m.C)", "ERROR: test_y (m.C)", "FAIL [game_smoke:room]",
                         "FAIL [kernels]"})
    return ok, ("same %s new %s blind %s green %s hung %s hung on red %s labels %s"
                % (same, new, blind, green, hung, hung_red, labels))


def t_a_compile_error_on_the_plant_is_invalid():
    root = fixture("invalid", check=CHECK_CS_PY)
    rec = census(root)
    p = {x["id"]: x for x in rec.get("plants", [])}
    ok = (rec.get("state") == "READ" and p.get("Read.cs", {}).get("reading") == MC.INVALID
          and p.get("Unread.cs", {}).get("reading") == MC.SURVIVED and rec["files"][SRC + "/Game/Read.cs"] == MC.INVALID
          and rec["unguarded"] == [SRC + "/Game/Unread.cs"])
    return ok, "plants %s" % {k: (v.get("reading"), v.get("why")) for k, v in p.items()}


def t_the_census_names_the_unread_file_and_not_the_read_one():
    root = fixture("names")
    before = snapshot(root)
    rec = census(root)
    after = snapshot(root)
    ok = (rec.get("state") == "READ" and rec["unguarded"] == [SRC + "/Game/Unread.cs"]
          and rec["files"] == {SRC + "/Game/Read.cs": MC.GUARDED, SRC + "/Game/Unread.cs": MC.UNGUARDED}
          and before == after and not os.listdir(os.path.join(_TMP, "scratch")))
    return ok, "state %s unguarded %s files %s clone unchanged %s" % (
        rec.get("state"), rec.get("unguarded"), rec.get("files"), before == after)


def t_given_faults_are_the_plants():
    root = fixture("faults")
    fdir = os.path.join(_TMP, "faults_dir")
    os.makedirs(fdir)
    for fid, rel, old, new in (("R1", "Game/Read.cs", "a == b && c", "a != b && c"),
                               ("R2", "Game/Read.cs", "public static class Read", "public static class Read /* r2 */"),
                               ("U1", "Game/Unread.cs", "x >= 3", "x < 3")):
        p = os.path.join(root, SRC, rel)
        orig = open(p).read()
        with open(p, "w") as fh:
            fh.write(orig.replace(old, new))
        d = subprocess.run(["git", "-C", root, "diff", "--", SRC + "/" + rel], capture_output=True, text=True).stdout
        with open(p, "w") as fh:
            fh.write(orig)
        with open(os.path.join(fdir, fid + ".diff"), "w") as fh:
            fh.write(d)
    rec = census(root, faults=[fdir])
    p = {x["id"]: x.get("reading") for x in rec.get("plants", [])}
    ok = (rec.get("mode") == "faults" and p == {"R1": MC.RED, "R2": MC.SURVIVED, "U1": MC.SURVIVED}
          and rec["files"].get(SRC + "/Game/Read.cs") == MC.GUARDED
          and rec["unguarded"] == [SRC + "/Game/Unread.cs"] and git(root, "status", "--porcelain") == "")
    return ok, "plants %s unguarded %s" % (p, rec.get("unguarded"))


def t_the_record_round_trips():
    root = fixture("record")
    none = MC.card_line(root, MOD)
    record = os.path.join(root, "design", "concepts", MOD, "version", "mutation_census.json")
    out = io.StringIO()
    utils = os.path.join(os.path.dirname(HERE), "Utils")
    with (
        mock.patch.object(MC, "REPO", root),
        mock.patch.object(sys, "path", [utils] + sys.path),
        mock.patch.dict(os.environ, {"RM_DATA_ROOT": _TMP}),
        contextlib.redirect_stdout(out),
    ):
        rc = MC.main(["run", MOD, "--write"])
    if rc != 0 or not os.path.isfile(record):
        return False, "run --write returned %s, record exists %s: %s" % (rc, os.path.isfile(record), out.getvalue())
    line = MC.card_line(root, MOD)
    git(root, "add", "-A")
    git(root, "commit", "-qm", "record")
    still = MC.card_line(root, MOD)
    write(root, SRC + "/Game/Unread.cs", UNREAD_CS + "// later\n")
    git(root, "commit", "-qam", "later")
    moved = MC.card_line(root, MOD)
    ok = ("none recorded" in none and "1 of 2 game-side files" in line and "Unread.cs" in line
          and "1 guarded" in line and "changed since" in moved and "changed since" not in still)
    return ok, "none=%r line=%r moved=%r" % (none, line, moved)


def t_show_prints_the_census_line():
    import report_cards as RC
    root = fixture("show")
    states = {c: (RC.COMPLETE, "fixture") for c in RC.CARDS}
    old_repo, old_read = RC.REPO, RC.read_states
    RC.REPO, RC.read_states = root, (lambda r, m, **k: states)
    try:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = RC.main(["show", MOD])
    finally:
        RC.REPO, RC.read_states = old_repo, old_read
    out = buf.getvalue().splitlines()
    idx = [i for i, x in enumerate(out) if "game-side census" in x]
    ok = rc == 0 and len(idx) == 1 and out[idx[0] - 1].startswith(RC.CARD_NAME["offline_build"])
    return ok, "rc %s out %s" % (rc, out)


def t_the_copy_holds_the_sibling_folders_the_mod_build_reads():
    # FlowWorks 2026-12-09: its C# test program compiles ..\..\..\_Shared\StylePicker\*.cs and its targets file reads
    # ../../LuminousPigment/Source and ../../Cauldron/Source; a copy without them failed 96 of 145 baseline commands, so
    # every file read COULD NOT LOOK
    check = (
        'import os, sys\n'
        'for parts in (("src", "RimMandrake", "Shared", "Lib", "Pick.cs"),\n'
        '              ("src", "RimMandrake", "Other", "Source", "Bridge.cs")):\n'
        '    open(os.path.join(*parts)).read()\n'
        't = open("src/RimMandrake/FixMod/Source/Game/Read.cs").read()\n'
        'ok = "return a == b && c;" in t\n'
        'print("PASS [read]" if ok else "FAIL [read]: Lit no longer reads a == b && c")\n'
        'sys.exit(0 if ok else 1)\n'
    )
    root = fixture("siblings", check=check)
    write(root, SRC + "/SelfTest/FixMod.SelfTest.csproj",
          '<Project><ItemGroup><Compile Include="..\\..\\..\\Shared\\Lib\\*.cs" /></ItemGroup></Project>\n')
    write(root, SRC + "/SelfTest/Harness.targets",
          '<Project><Target Name="X"><!-- File.ReadAllText(Path.Combine(Source, "../../Other/Source")) --></Target></Project>\n')
    write(root, "src/RimMandrake/Shared/Lib/Pick.cs", "class Pick {}\n")
    write(root, "src/RimMandrake/Other/Source/Bridge.cs", "class Bridge {}\n")
    write(root, "src/RimMandrake/Other/Textures/big.png", "x")
    tt = json.load(open(os.path.join(root, "design/concepts/FixMod/version/test_table.json")))
    git(root, "add", "-A")
    git(root, "commit", "-qm", "siblings")
    roots = MC.copy_roots(tt, "src/RimMandrake/FixMod", MOD)
    rec = census(root)      # its check opens both sibling files in the copy: a copy without them reads COULD NOT LOOK
    ok = ("src" in roots and rec.get("state") == "READ" and rec["files"].get(SRC + "/Game/Read.cs") == MC.GUARDED
          and rec["unguarded"] == [SRC + "/Game/Unread.cs"])
    return ok, "roots %s state %s files %s" % (roots, rec.get("state"), rec.get("files"))


def t_the_copy_holds_all_of_src_with_media_linked():
    # FlowWorks 2026-12-09, after b208d8a9c7: 26 of the first 77 baseline commands still read rc 1 in the copy, because
    # tests read PNGs (selftest_hose_ports: Reel_PumpHookup.png) the copy left out, and Python tests read other mods
    # by path (os.path.join(HERE, "..", "GimmeSomeSlack", "Textures"); TerminalBiomes/About/About.xml)
    root = fixture("media")
    write(root, "src/RimMandrake/FixMod/Textures/Hose/Reel.png", "PNGBYTES")
    write(root, "src/RimMandrake/FixMod/pole_check.py",
          'import os\nHERE = os.path.dirname(__file__)\nTEX = os.path.join(HERE, "..", "Slack", "Textures")\n'
          'TB = os.path.join(os.path.dirname(HERE), "Biomes")\n')
    write(root, "src/RimMandrake/Slack/Textures/Pole.png", "POLE")
    write(root, "src/RimMandrake/Biomes/About/About.xml", "<ModMetaData/>")
    write(root, "src/RimMandrake/Unnamed/About/About.xml", "<ModMetaData/>")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "media")
    tt = json.load(open(os.path.join(root, "design/concepts/FixMod/version/test_table.json")))
    roots = MC.copy_roots(tt, "src/RimMandrake/FixMod", MOD)
    dest = os.path.join(_TMP, "media_copy")
    MC.make_copy(root, roots, dest)

    def read(rel):
        try:
            with open(os.path.join(dest, rel), encoding="utf-8") as fh:
                return fh.read()
        except OSError:
            return None
    got = {"own png": read("src/RimMandrake/FixMod/Textures/Hose/Reel.png"),
           "sibling png": read("src/RimMandrake/Slack/Textures/Pole.png"),
           "sibling about": read("src/RimMandrake/Biomes/About/About.xml"),
           "unnamed": read("src/RimMandrake/Unnamed/About/About.xml")}
    ok = (got == {"own png": "PNGBYTES", "sibling png": "POLE", "sibling about": "<ModMetaData/>",
                  "unnamed": "<ModMetaData/>"}
          and os.path.islink(os.path.join(dest, "src/RimMandrake/FixMod/Textures/Hose/Reel.png"))
          and not os.path.islink(os.path.join(dest, "src/RimMandrake/Biomes/About/About.xml")))
    return ok, "roots %s; read %s" % (roots, got)


def _git_snapshot(root):
    """-> {path under .git: (size, mtime_ns)}: what the census may not write in the clone's git dir."""
    out = {}
    for d, _dirs, files in os.walk(os.path.join(root, ".git")):
        for f in files:
            st = os.stat(os.path.join(d, f))
            out[os.path.relpath(os.path.join(d, f), root)] = (st.st_size, st.st_mtime_ns)
    return out


def t_the_copy_answers_git_from_the_clones_objects():
    # FlowWorks 2026-12-10: selftest_tank_art_edges reads `git show <rev>:<png>` and selftest_weir_looks `git rev-parse
    # --show-toplevel`; in a copy with no git both read rc 1 with no FAIL label, blind, so every plant read COULD NOT LOOK
    check = (
        'import os, subprocess, sys\n'
        'top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)\n'
        'old = subprocess.run(["git", "show", sys.argv[1] + ":README.md"], capture_output=True, text=True)\n'
        'if (top.returncode or os.path.realpath(top.stdout.strip()) != os.path.realpath(os.getcwd())\n'
        '        or old.stdout != "fixture\\n"):\n'
        '    print("wrong git root or history: %s %s %s" % (top.stdout, top.stderr, old.stderr)); sys.exit(1)\n'
        't = open("src/RimMandrake/FixMod/Source/Game/Read.cs").read()\n'
        'ok = "return a == b && c;" in t\n'
        'print("PASS [read]" if ok else "FAIL [read]: Lit no longer reads a == b && c")\n'
        'sys.exit(0 if ok else 1)\n'
    )
    root = fixture("gitcopy", check=check)
    first = git(root, "rev-parse", "HEAD")
    write(root, "README.md", "fixture, later\n")
    tt = dict(TABLE, tests={k: dict(v) for k, v in TABLE["tests"].items()})
    tt["tests"]["T_READ"]["command"] = "python3 src/RimMandrake/FixMod/check.py " + first
    tt["tests"].pop("T_READ_PART")
    write(root, "design/concepts/FixMod/version/test_table.json", json.dumps(tt, indent=1))
    git(root, "commit", "-qam", "later")
    before_git, before = _git_snapshot(root), snapshot(root)
    rec = census(root)
    ok = (rec.get("state") == "READ" and rec["files"].get(SRC + "/Game/Read.cs") == MC.GUARDED
          and rec["unguarded"] == [SRC + "/Game/Unread.cs"] and _git_snapshot(root) == before_git
          and snapshot(root) == before)
    return ok, "state %s files %s baseline %s clone git unchanged %s" % (
        rec.get("state"), rec.get("files"), {c: (b.get("rc"), b.get("tail")) for c, b in
                                             (rec.get("baseline") or {}).items()}, _git_snapshot(root) == before_git)


def t_the_copy_and_its_build_stage_are_under_the_storage_root():
    # in a /mnt/ tree winbuild builds in place: a FlowWorks stock run took 8-12 s from a copy on Archmagi's D: and about
    # 80 s from an ext4 tree, which rsyncs the stage onto D: each run (2026-12-10)
    probe = os.path.join(_TMP, "where.log")
    check = (
        'import os, sys\n'
        'open(%r, "a").write("%%s|%%s\\n" %% (os.getcwd(), os.environ.get("WINBUILD_ROOT")))\n'
        't = open("src/RimMandrake/FixMod/Source/Game/Read.cs").read()\n'
        'sys.exit(0 if "return a == b && c;" in t else 1)\n' % probe
    )
    root = fixture("where", check=check)
    data = os.path.join(_TMP, "data_root")
    utils = os.path.join(os.path.dirname(HERE), "Utils")
    with (
        mock.patch.dict(os.environ, {"RM_DATA_ROOT": data}),
        mock.patch.object(sys, "path", [utils] + sys.path),
    ):
        rec = MC.census(root, MOD)
    seen = [x.split("|") for x in open(probe).read().split()] if os.path.isfile(probe) else []
    home = os.path.join(data, "scratch", "mutation_census")
    ok = (rec.get("state") == "READ" and seen
          and all(os.path.dirname(cwd) == home and wb == os.path.join(cwd, "_winbuild") for cwd, wb in seen)
          and os.listdir(home) == [])
    return ok, "state %s seen %s left %s" % (rec.get("state"), seen[:2], os.listdir(home) if os.path.isdir(home)
                                              else None)


def t_a_stopped_census_leaves_no_copy():
    # Archmagi 2026-12-10: five census copies of killed runs (`systemctl stop` sends SIGTERM) sat on D:, 700 MB each
    import signal
    import time
    check = ('import sys, time\nif "--slow" in sys.argv: time.sleep(120)\nsys.exit(0)\n')
    root = fixture("stopped", check=check)
    tt = dict(TABLE, tests={"T_SLOW": {"id": "T_SLOW", "kind": "offline", "stage": "3",
                                       "command": "python3 src/RimMandrake/FixMod/check.py --slow"}})
    write(root, "design/concepts/FixMod/version/test_table.json", json.dumps(tt, indent=1))
    git(root, "commit", "-qam", "slow")
    scratch = os.path.join(_TMP, "stopped_scratch")
    code = ("import sys; sys.path.insert(0, %r); sys.path.insert(0, %r); import mutation_census as MC; MC.REPO = %r; "
            "sys.exit(MC.main(['run', %r, '--scratch', %r]))"
            % (HERE, os.path.join(os.path.dirname(HERE), "Utils"), root, MOD, scratch))
    p = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                         env=dict(os.environ, RM_DATA_ROOT=os.path.join(_TMP, "stopped_data")))
    deadline = time.time() + 60
    while time.time() < deadline and not (os.path.isdir(scratch) and os.listdir(scratch)):
        time.sleep(0.2)
    made = os.path.isdir(scratch) and bool(os.listdir(scratch))
    time.sleep(1)
    p.send_signal(signal.SIGTERM)
    try:
        out, _ = p.communicate(timeout=60)
    except subprocess.TimeoutExpired:
        p.kill()
        out, _ = p.communicate()
    build = os.path.join(_TMP, "stopped_data", "scratch", "mutation_census")
    left = (os.listdir(scratch) if os.path.isdir(scratch) else []) + (os.listdir(build) if os.path.isdir(build) else [])
    ok = made and p.returncode != 0 and left == []
    return ok, "copy made %s rc %s left %s out %s" % (made, p.returncode, left, out[-300:])


def t_a_blind_baseline_stops_the_census_before_any_plant():
    # Archmagi 2026-12-10: 7 of FlowWorks' 145 baseline commands were blind (red with no FAIL label, or past the hang
    # guard), so every plant could only read COULD NOT LOOK; the census ran 1.5 hours on its first plant of 250
    root = fixture("blind")
    write(root, "src/RimMandrake/FixMod/other_check.py", "import sys\nprint('no such file')\nsys.exit(1)\n")
    git(root, "commit", "-qam", "blind")
    rec = census(root)
    ok = (rec.get("state") == MC.CNL and "python3 src/RimMandrake/FixMod/other_check.py" in (rec.get("why") or "")
          and not any(p.get("reading") for p in rec.get("plants", [])) and "baseline" in rec
          and not [x for x in os.listdir(os.path.join(_TMP, "scratch")) if x.startswith(MOD + "-")])
    return ok, "state %s why %s readings %s scratch %s" % (rec.get("state"), rec.get("why"),
                                                          [p.get("reading") for p in rec.get("plants", [])],
                                                          os.listdir(os.path.join(_TMP, "scratch")))


def main():
    tests = (t_game_side_files_name_the_game, t_sites_skip_comments_strings_and_operator_declarations,
             t_a_plant_flips_spread_sites, t_offline_commands_drop_the_parts_of_a_whole,
             t_a_red_baseline_reads_new_labels, t_a_compile_error_on_the_plant_is_invalid,
             t_the_census_names_the_unread_file_and_not_the_read_one, t_given_faults_are_the_plants,
             t_the_record_round_trips, t_show_prints_the_census_line,
             t_the_copy_holds_the_sibling_folders_the_mod_build_reads,
             t_the_copy_holds_all_of_src_with_media_linked, t_the_copy_answers_git_from_the_clones_objects,
             t_the_copy_and_its_build_stage_are_under_the_storage_root, t_a_stopped_census_leaves_no_copy,
             t_a_blind_baseline_stops_the_census_before_any_plant)
    failed = 0
    try:
        for t in tests:
            try:
                ok, why = t()
            except Exception:       # noqa: BLE001  a crash is a failure, named
                ok, why = False, traceback.format_exc()
            failed += 0 if ok else 1
            print("%s %s: %s" % ("PASS" if ok else "FAIL", t.__name__[2:].replace("_", "-"), why if not ok else "ok"))
    finally:
        shutil.rmtree(_TMP, ignore_errors=True)
    print("selftest_mutation_census: %d of %d failed" % (failed, len(tests)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
