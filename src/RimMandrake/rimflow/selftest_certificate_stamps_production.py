#!/usr/bin/env python3
"""selftest_certificate_stamps_production.py: a certificate stamp covers the production code a test runs, not only the
files it declares (RIMMANDRAKE_STAMP_CERTIFICATE_WITH_PRODUCTION_CODE_NOT_ONLY_READS).

The instance, FlowWorks 2026-12-05: judge_certificate.test_build hashed a test's `reads` and `file` alone. 32 C# SelfTest
rows that decide a bar declared only SelfTest .cs and 45 Python bar deciders declared only their own file, so after a production change their
old PASS still read ran_on_this_build, and the certificate could pass a stale PASS at the blind exit.

Cases (page: design/specs/2026-12-06-certificate-stamps-production/boundary.md), each on a fixture mod in a temp folder:
  test-build-counts-the-test-program      a row that declares only SelfTest .cs is stale after a change of a production
                                          file its Exe project compiles directly or through project references, and after a
                                          change of the project file. Uncompiled files leave its stamp unchanged.
  test-build-counts-source-without-project  with no .csproj above a declared SelfTest .cs (part of a tree copied), a
                                          change of any .cs under the nearest Source folder stales it.
  test-build-keeps-a-production-declaration  a test that declares a production file is not staled by another file of
                                          the mod; a declared .cs of a shipped (Library) project adds nothing.
  test-build-stamps-the-mod-for-test-files  a test that declares only test files is stale after any change of its mod
                                          folder (Defs, Source); a media file (absent in a slim clone) changes nothing.
  test-build-skips-media-in-declared-dirs a test that declares a mod or general folder in reads skips media files (a
                                          slim clone and full clone give one id), while an explicit Textures/Sounds read
                                          still hashes media.
  test-build-skips-the-certificates-own-records  a test that declares a folder holding the certificate's own
                                          records (version/evidence/red_seen.json, version/test_table.json) is not staled
                                          by a write to them, so a `certificate --run` that replays a red proof leaves its
                                          own stamps fresh (RIMMANDRAKE_REPAIR_WRECKEDMACHINES_FORM_REFUSAL_AT_THE_RUN_TWO:
                                          WreckedMachines' T_ONBOARDING_COMPLETE read evidence/, 2026-12-10); another file
                                          in that folder, and a record named in reads itself, still stale it.
  certify-memo-ends-with-the-call         a certify() call reads each file once, and a second call after a change sees
                                          the change (the memo lives for one call).
  run-offline-stamps-the-build-at-start  a change during a successful run leaves its stamp stale.
  run-offline-batches-only-lists          tests whose commands differ only in --only run as one command with the union
                                          of the lists; each is stamped with its own command, its build and "batch".
  run-offline-batch-red-runs-each-alone   a batch that exits non-zero leaves each member to run alone and be read alone.

    python3 src/RimMandrake/rimflow/selftest_certificate_stamps_production.py
"""
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import judge_certificate as JC     # noqa: E402

FAILS = []
MOD = "src/RimMandrake/Fix"
EXE = """<Project Sdk="Microsoft.NET.Sdk">
  <!-- <Compile Include="..\\RM_Commented.cs" /> -->
  <PropertyGroup><OutputType>Exe</OutputType><EnableDefaultCompileItems>false</EnableDefaultCompileItems></PropertyGroup>
  <ItemGroup>
    <Compile Include="..\\RM_Stock.cs" />
    <Compile Include="..\\Kernel\\*.cs" />
    <Compile Include="StockChecks.cs" />
    <Compile Include="Program.cs" />
    <ProjectReference Include="Dependencies/ChecksSupport.csproj" />
  </ItemGroup>
</Project>
"""
LIB = """<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup><EnableDefaultCompileItems>false</EnableDefaultCompileItems></PropertyGroup>
  <ItemGroup><Compile Include="RM_Stock.cs" /><Compile Include="RM_Other.cs" /></ItemGroup>
</Project>
"""
FILES = {
    "About/About.xml": "<ModMetaData/>",
    "Source/RM_Fix.csproj": LIB,
    "Source/RM_Stock.cs": "class Stock {}",
    "Source/RM_Other.cs": "class Other {}",
    "Source/RM_Commented.cs": "class Commented {}",
    "Source/Kernel/RM_Kernel.cs": "class Kernel {}",
    "Source/SelfTest/Fix.SelfTest.csproj": EXE,
    "Source/SelfTest/StockChecks.cs": "class StockChecks { Stock s; }",
    "Source/SelfTest/Program.cs": "class Program {}",
    "Source/SelfTest/Dependencies/ChecksSupport.csproj": """<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup><EnableDefaultCompileItems>false</EnableDefaultCompileItems></PropertyGroup>
  <ItemGroup><ProjectReference Include="Leaf/Leaf.csproj" /></ItemGroup>
</Project>
""",
    "Source/SelfTest/Dependencies/Leaf/Leaf.csproj": '<Project Sdk="Microsoft.NET.Sdk" />',
    "Source/SelfTest/Dependencies/Leaf/Leaf.cs": "class Leaf {}",
    "Defs/Things.xml": "<Defs/>",
    "Textures/a.png": "png",
    "Sounds/a.wav": "wav",
    "selftest_fix_defs.py": "print('ok')",
}
CS_ROW = {"file": MOD + "/selftest_fix_cs.py", "reads": [MOD + "/Source/SelfTest/StockChecks.cs"]}
PY_ROW = {"file": MOD + "/selftest_fix_defs.py", "reads": [MOD + "/selftest_fix_defs.py"]}
NARROW_ROW = {"file": MOD + "/selftest_fix_defs.py", "reads": [MOD + "/Source/RM_Stock.cs", MOD + "/Defs/Things.xml"]}


def ok(cond, what):
    print("  %s %s" % ("PASS" if cond else "FAIL", what))
    if not cond:
        FAILS.append(what)


def fixture(files=FILES):
    d = tempfile.mkdtemp(prefix="stamps_production_")
    for rel, text in files.items():
        p = os.path.join(d, MOD, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)
    return d


def touch(d, rel, extra="// changed\n"):
    with open(os.path.join(d, MOD, rel), "a", encoding="utf-8") as f:
        f.write(extra)


def moves(d, row, rel):
    a = JC.test_build(d, row)
    touch(d, rel)
    return a != JC.test_build(d, row)


def t_test_build_counts_the_test_program():
    d = fixture()
    try:
        ok(moves(d, CS_ROW, "Source/RM_Stock.cs"), "a compiled production file (by name) stales the C# row")
        ok(moves(d, CS_ROW, "Source/Kernel/RM_Kernel.cs"), "a compiled production file (by glob) stales the C# row")
        ok(moves(d, CS_ROW, "Source/SelfTest/Dependencies/Leaf/Leaf.cs"),
           "a source file reached through two ProjectReferences stales the C# row")
        ok(moves(d, CS_ROW, "Source/SelfTest/Program.cs"), "the runner the exe links stales the C# row")
        ok(moves(d, CS_ROW, "Source/SelfTest/Fix.SelfTest.csproj"), "the test project file stales the C# row")
        ok(not moves(d, CS_ROW, "Source/RM_Other.cs"), "a production file the test program does not compile does not")
        ok(not moves(d, CS_ROW, "Source/RM_Commented.cs"), "a Compile line inside an XML comment compiles nothing")
    finally:
        shutil.rmtree(d)


def t_test_build_counts_source_without_project():
    files = {k: v for k, v in FILES.items() if not k.endswith(".csproj")}
    d = fixture(files)
    try:
        ok(moves(d, CS_ROW, "Source/RM_Other.cs"), "with no .csproj above it, any .cs under Source stales a SelfTest row")
        ok(not moves(d, CS_ROW, "Defs/Things.xml"), "and a file that is not C# does not")
    finally:
        shutil.rmtree(d)


def t_test_build_keeps_a_production_declaration():
    d = fixture()
    try:
        ok(moves(d, NARROW_ROW, "Source/RM_Stock.cs"), "a declared production file stales its test")
        ok(not moves(d, NARROW_ROW, "Source/RM_Other.cs"),
           "a .cs of the shipped project it does not declare does not (no Library expansion)")
        ok(not moves(d, NARROW_ROW, "Source/SelfTest/Program.cs"), "nor a SelfTest file it does not declare")
    finally:
        shutil.rmtree(d)


def t_test_build_stamps_the_mod_for_test_files():
    d = fixture()
    try:
        ok(moves(d, PY_ROW, "Defs/Things.xml"), "a test that declares only itself is staled by a def of its mod")
        ok(moves(d, PY_ROW, "Source/RM_Other.cs"), "and by a C# file of its mod")
        ok(not moves(d, PY_ROW, "Textures/a.png"), "a media file changes nothing")
        a = JC.test_build(d, PY_ROW)
        os.remove(os.path.join(d, MOD, "Textures/a.png"))
        ok(a == JC.test_build(d, PY_ROW), "a slim clone (media absent) gives the same id as a full one")
        out = {"file": "src/RimMandrake/Utils/selftest_x.py", "reads": ["src/RimMandrake/Utils/selftest_x.py"]}
        ok(JC.test_paths(d, out) == ["src/RimMandrake/Utils/selftest_x.py"],
           "a test in no mod folder (no About.xml above it) declares what it declares")
    finally:
        shutil.rmtree(d)


def t_test_build_skips_media_in_declared_dirs():
    d = fixture()
    try:
        dir_row = {"file": MOD + "/selftest_fix_defs.py", "reads": [MOD]}
        defs_row = {"file": MOD + "/selftest_fix_defs.py", "reads": [MOD + "/Defs"]}
        tex_row = {"file": MOD + "/selftest_fix_defs.py", "reads": [MOD + "/Textures"]}
        ok(moves(d, dir_row, "Defs/Things.xml"), "a declared mod folder is staled by a def change")
        ok(not moves(d, dir_row, "Textures/a.png"), "a media edit inside a declared mod folder changes nothing")
        sounds_row = {"file": MOD + "/selftest_fix_defs.py", "reads": [MOD + "/Sounds"]}
        mod_stamp = JC.test_build(d, dir_row)
        ok(moves(d, sounds_row, "Sounds/a.wav"), "an explicit Sounds/ read still hashes media changes")
        ok(JC.test_build(d, dir_row) == mod_stamp, "a sound edit inside a declared mod folder changes nothing")
        full_id = JC.test_build(d, dir_row)
        full_blob = JC.test_blob(d, {"file": MOD})
        ok(moves(d, tex_row, "Textures/a.png"), "an explicit Textures/ read still hashes media changes")
        ok(JC.test_build(d, defs_row) == JC.build_id(d, [MOD + "/Defs", MOD + "/selftest_fix_defs.py"]),
           "a declared folder without media keeps the same build_id format")
        os.remove(os.path.join(d, MOD, "Textures/a.png"))
        os.remove(os.path.join(d, MOD, "Sounds/a.wav"))
        ok(full_id == JC.test_build(d, dir_row),
           "a slim clone (media absent) gives the same test_build as a full clone for a declared mod folder")
        ok(full_blob == JC.test_blob(d, {"file": MOD}),
           "a slim clone (media absent) gives the same dir test_blob as a full clone")
    finally:
        shutil.rmtree(d)


def t_test_build_skips_the_certificates_own_records():
    d = fixture()
    try:
        ver = os.path.join(d, "design", "concepts", "Fix", "version")
        os.makedirs(os.path.join(ver, "evidence", "art"))
        for rel, text in (("evidence/red_seen.json", "{}"), ("evidence/art/a.md", "kept"), ("test_table.json", "{}")):
            with open(os.path.join(ver, rel), "w", encoding="utf-8") as f:
                f.write(text)
        row = {"file": MOD + "/selftest_fix_defs.py", "reads": [MOD + "/Defs", "design/concepts/Fix/version/evidence"]}
        ver_row = {"file": MOD + "/selftest_fix_defs.py", "reads": [MOD + "/Defs", "design/concepts/Fix/version"]}
        named = {"file": MOD + "/selftest_fix_defs.py", "reads": ["design/concepts/Fix/version/evidence/red_seen.json"]}

        def moved(r, rel):
            a = JC.test_build(d, r)
            with open(os.path.join(ver, rel), "a", encoding="utf-8") as f:
                f.write("\n")
            return a != JC.test_build(d, r)
        ok(not moved(row, "evidence/red_seen.json"),
           "a red_seen.json write does not stale a test that declares the evidence folder")
        ok(not moved(ver_row, "test_table.json"), "a test_table.json write does not stale a test that declares version/")
        ok(moved(row, "evidence/art/a.md"), "another file in the declared evidence folder still stales it")
        ok(moved(named, "evidence/red_seen.json"), "a record named in reads itself still stales its test")
    finally:
        shutil.rmtree(d)


def table(d, tests, bars):
    p = os.path.join(d, "design", "concepts", "Fix", "version", "test_table.json")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump({"tests": tests, "bars": bars}, f)
    return p


def t_certify_memo_ends_with_the_call():
    d = fixture()
    try:
        row = dict(PY_ROW, kind="offline", command="python3 %s/selftest_fix_defs.py" % MOD)
        row["runs_today"] = {"ran": True, "rc": 0, "result": "PASS", "build": JC.test_build(d, row),
                             "command": row["command"]}
        table(d, {"T_A": row, "T_B": dict(row)}, [{"id": "B1", "proves_at": "2", "offline_decides": ["T_A", "T_B"],
                                                   "decides": ["T_A", "T_B"]}])
        opened = []
        real = JC._sha256_file
        JC._sha256_file = lambda p: (opened.append(p), real(p))[1]
        try:
            v1 = JC.certify(d, "Fix")
        finally:
            JC._sha256_file = real
        ran = [r for r in v1["rows"] if r["clause"] == "ran_on_this_build"]
        ok(ran and all(r["status"] == "PASS" for r in ran), "a fresh stamp reads ran_on_this_build")
        ok(len(opened) == len(set(opened)), "one certify call opens each file once (%d opens, %d files)"
           % (len(opened), len(set(opened))))
        ok(JC._scope is None, "the memo ends with the call")
        touch(d, "Defs/Things.xml", "<!-- x -->\n")
        v2 = JC.certify(d, "Fix")
        ran = [r for r in v2["rows"] if r["clause"] == "ran_on_this_build"]
        ok(ran and all(r["status"] == "REFUSED" for r in ran), "the next call sees the def change: the stamps are stale")
    finally:
        shutil.rmtree(d)


class R:
    def __init__(self, rc, out=""):
        self.returncode, self.stdout, self.stderr = rc, out, ""


def t_run_offline_stamps_the_build_at_start():
    d = fixture()
    try:
        row = dict(CS_ROW, kind="offline", command="python3 %s/selftest_fix_cs.py" % MOD)
        with open(os.path.join(d, row["file"]), "w", encoding="utf-8") as f:
            f.write("print('ok')")
        p = table(d, {"T_A": row}, [{"id": "B1", "proves_at": "2", "offline_decides": ["T_A"],
                                    "decides": ["T_A"]}])
        before = JC.test_build(d, row)

        def runner(command, **kwargs):
            touch(d, "Source/RM_Stock.cs")
            return R(0)

        JC.run_offline(d, "Fix", runner=runner)
        with open(p, encoding="utf-8") as f:
            stamp = json.load(f)["tests"]["T_A"]["runs_today"]
        ok(stamp["result"] == "PASS" and stamp["build"] == before,
           "a successful run stamps the build from before the runner changed the source")
        verdict = JC.certify(d, "Fix")
        ran = [r["status"] for r in verdict["rows"] if r["clause"] == "ran_on_this_build"]
        ok(ran == ["REFUSED"], "certify refuses the stamp after the source changes during the run")
    finally:
        shutil.rmtree(d)


def batch_fixture(d):
    base = "python3 %s/selftest_fix_cs.py" % MOD
    with open(os.path.join(d, MOD, "selftest_fix_cs.py"), "w") as f:
        f.write("print('ok')")
    tests = {
        "T_ONE": dict(CS_ROW, kind="offline", command=base + " --only Stock*,Lake*"),
        "T_TWO": dict(CS_ROW, kind="offline", command=base + " --only Lake*,Pond*",
                      reads=CS_ROW["reads"] + [MOD + "/Defs/Things.xml"]),
        "T_LONE": dict(PY_ROW, kind="offline", command="python3 %s/selftest_fix_defs.py" % MOD),
    }
    return table(d, tests, [{"id": "B1", "proves_at": "2", "offline_decides": list(tests), "decides": list(tests)}])


def t_run_offline_batches_only_lists():
    d = fixture()
    try:
        p = batch_fixture(d)
        calls = []
        s = JC.run_offline(d, "Fix", runner=lambda c, **k: (calls.append(c), R(0, "90 case(s) ran"))[1])
        tests = json.load(open(p))["tests"]
        union = [c for c in calls if "--only" in c]
        ok(len(union) == 1 and "Stock*,Lake*,Pond*" in union[0], "one run of the union of the --only lists: %s" % calls)
        ok(len(calls) == 2, "the test with no --only runs alone: two runs in all (%d)" % len(calls))
        one, two = tests["T_ONE"]["runs_today"], tests["T_TWO"]["runs_today"]
        ok(one["result"] == two["result"] == "PASS" and one["batch"] == two["batch"] == union[0],
           "each member is stamped PASS with the batch that ran")
        for tid, stamp in (("T_ONE", one), ("T_TWO", two)):
            ok(stamp["command"] == tests[tid]["command"] and stamp["build"] == JC.test_build(d, tests[tid]),
               "%s has its own command and build, so certify reads it ran_on_this_build" % tid)
        ok(s["ran"] == 3 and not s["failed"], "the summary counts each test once: %s" % s)
        calls.clear()
        JC.run_offline(d, "Fix", runner=lambda c, **k: (calls.append(c), R(0))[1], resume=True)
        ok(calls == [], "a resumed run keeps the batched stamps green: nothing runs again (%s)" % calls)
    finally:
        shutil.rmtree(d)


def t_run_offline_batch_stamps_the_build_at_start():
    d = fixture()
    try:
        p = batch_fixture(d)
        with open(p, encoding="utf-8") as f:
            tests = json.load(f)["tests"]
        members = ("T_ONE", "T_TWO")
        before = {tid: JC.test_build(d, tests[tid]) for tid in members}

        def runner(command, **kwargs):
            if "Stock*,Lake*,Pond*" in command:
                touch(d, "Source/RM_Stock.cs")
            return R(0)

        JC.run_offline(d, "Fix", runner=runner)
        with open(p, encoding="utf-8") as f:
            tests = json.load(f)["tests"]
        for tid in members:
            stamp = tests[tid]["runs_today"]
            ok(stamp.get("batch") and stamp["result"] == "PASS" and stamp["build"] == before[tid],
               "%s stamps the build from before the successful batch changed the source" % tid)
            ok(stamp["build"] != JC.test_build(d, tests[tid]),
               "%s has a stale stamp after the source changes during the batch" % tid)
    finally:
        shutil.rmtree(d)


def t_run_offline_batch_red_runs_each_alone():
    d = fixture()
    try:
        p = batch_fixture(d)
        calls = []

        def runner(c, **k):
            calls.append(c)
            return R(1 if ("Pond" in c) else 0)
        s = JC.run_offline(d, "Fix", runner=runner)
        tests = json.load(open(p))["tests"]
        ok(len(calls) == 4, "a red batch, then each member alone, then the lone test: %d runs" % len(calls))
        ok(tests["T_ONE"]["runs_today"]["result"] == "PASS" and "batch" not in tests["T_ONE"]["runs_today"],
           "the member that passes alone is PASS on its own run")
        ok(tests["T_TWO"]["runs_today"]["result"] == "FAIL" and s["failed"] == ["T_TWO"],
           "the member that fails alone is the one failed: %s" % s["failed"])
    finally:
        shutil.rmtree(d)


def shared_fixture(d):
    base = "python3 %s/selftest_fix_cs.py" % MOD
    with open(os.path.join(d, MOD, "selftest_fix_cs.py"), "w") as f:
        f.write("print('ok')")
    tests = {
        "T_S1": dict(CS_ROW, kind="offline", command=base),
        "T_S2": dict(CS_ROW, kind="offline", command=base, reads=CS_ROW["reads"] + [MOD + "/Defs/Things.xml"]),
        "T_S3": dict(CS_ROW, kind="offline", command=base + " --aerial-only"),
        "T_S4": dict(CS_ROW, kind="offline", command=base + " --aerial-only"),
        "T_LONE": dict(PY_ROW, kind="offline", command="python3 %s/selftest_fix_defs.py" % MOD),
    }
    return table(d, tests, [{"id": "B1", "proves_at": "2", "offline_decides": list(tests), "decides": list(tests)}])


def t_run_offline_runs_a_shared_command_once():
    """Rows that name one command (no --only to batch) run it once; each row is stamped with its own build and command.
    Evidence: GimmeSomeSlack's table has 9 rows on one command and 10 on another; its rerun ran each 9 and 10 times
    (more than 5 min each) and was still running after an hour (2026-12-12)."""
    d = fixture()
    try:
        p = shared_fixture(d)
        calls = []
        s = JC.run_offline(d, "Fix", runner=lambda c, **k: (calls.append(c), R(0))[1])
        tests = json.load(open(p))["tests"]
        ok(len(calls) == 3 and len(set(calls)) == 3, "each distinct command runs once: %s" % calls)
        ok(s["ran"] == 5 and not s["failed"], "the summary still counts each test: %s" % s)
        for tid in ("T_S1", "T_S2", "T_S3", "T_S4", "T_LONE"):
            st = tests[tid]["runs_today"]
            ok(st["result"] == "PASS" and st["command"] == tests[tid]["command"]
               and st["build"] == JC.test_build(d, tests[tid]), "%s is stamped PASS with its own command and build" % tid)
        calls.clear()
        r = JC.run_offline(d, "Fix", runner=lambda c, **k: (calls.append(c), R(1))[1])
        tests = json.load(open(p))["tests"]
        ok(len(calls) == 3 and sorted(r["failed"]) == sorted(tests), "a red shared command runs once and fails each row: %s %s"
           % (calls, r["failed"]))
        ok(all(t["runs_today"]["result"] == "FAIL" for t in tests.values()), "each row is stamped FAIL")
    finally:
        shutil.rmtree(d)



def t_run_offline_shared_command_stamps_the_build_at_start():
    d = fixture()
    try:
        p = shared_fixture(d)
        with open(p, encoding="utf-8") as f:
            tests = json.load(f)["tests"]
        members = ("T_S1", "T_S2")
        before = {tid: JC.test_build(d, tests[tid]) for tid in members}
        shared_command = tests["T_S1"]["command"]

        def runner(command, **kwargs):
            if command == shared_command:
                touch(d, "Defs/Things.xml", "<!-- changed during the shared run -->")
            return R(0)

        JC.run_offline(d, "Fix", runner=runner)
        with open(p, encoding="utf-8") as f:
            tests = json.load(f)["tests"]
        for tid in members:
            stamp = tests[tid]["runs_today"]
            ok(stamp["result"] == "PASS" and stamp["build"] == before[tid],
               "%s stamps its build from before the shared command ran" % tid)
        ok(tests["T_S2"]["runs_today"]["build"] != JC.test_build(d, tests["T_S2"]),
           "T_S2 has a stale stamp after its declared def changes during the shared run")
    finally:
        shutil.rmtree(d)


def t_reads_suffix_two_ticks_unchanged():
    """A row that declares a folder and `reads_suffix` reads one stamp on two ticks when only a file with another ending
    changed in between; a file with a listed ending, or one named in reads, still moves it (the full cases, and the
    Ignition evidence, are in selftest_certificate_reads_suffix.py)."""
    d = fixture()
    try:
        row = {"file": MOD + "/selftest_fix_defs.py", "reads": [MOD + "/selftest_fix_defs.py", MOD + "/Source"],
               "reads_suffix": [".cs"]}
        stamp = JC.test_build(d, row)
        touch(d, "Source/notes.py")
        os.makedirs(os.path.join(d, MOD, "Source"), exist_ok=True)
        ok(JC.test_build(d, row) == stamp, "tick 2 reads tick 1's stamp after a change of a file the row never reads")
        ok(moves(d, row, "Source/RM_Stock.cs"), "a .cs file in the declared folder still stales it")
        ok(moves(d, row, "selftest_fix_defs.py"), "the row's own file still stales it")
    finally:
        shutil.rmtree(d)


def t_runner_reads_head_bytes():
    """In a runner clone the tick's test_build equals the stamp of a plain clone at HEAD, and as_run hashes the bytes on
    disk. The cases build a real runner clone with verified_pointer.py; they are in
    selftest_certificate_reads_head_in_runner.py, which this case runs whole."""
    import subprocess
    r = subprocess.run([sys.executable, os.path.join(HERE, "selftest_certificate_reads_head_in_runner.py")],
                       capture_output=True, text=True)
    ok(r.returncode == 0, "selftest_certificate_reads_head_in_runner.py passes (rc %d): %s"
       % (r.returncode, (r.stdout + r.stderr).strip().splitlines()[-1:] or "no output"))


def main():
    for t in (t_test_build_counts_the_test_program, t_test_build_counts_source_without_project,
              t_test_build_keeps_a_production_declaration, t_test_build_stamps_the_mod_for_test_files,
              t_test_build_skips_media_in_declared_dirs, t_test_build_skips_the_certificates_own_records, t_reads_suffix_two_ticks_unchanged,
              t_runner_reads_head_bytes,
              t_certify_memo_ends_with_the_call, t_run_offline_stamps_the_build_at_start,
              t_run_offline_batches_only_lists, t_run_offline_batch_stamps_the_build_at_start,
              t_run_offline_batch_red_runs_each_alone, t_run_offline_runs_a_shared_command_once,
              t_run_offline_shared_command_stamps_the_build_at_start):
        print(t.__name__[2:].replace("_", "-"))
        try:
            t()
        except Exception as e:      # noqa: BLE001  a case that raises is a FAIL with its cause, never a crash
            ok(False, "%s raised %s: %s" % (t.__name__[2:], type(e).__name__, e))
    print("%d FAIL" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
