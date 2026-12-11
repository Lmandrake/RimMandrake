#!/usr/bin/env python3
"""selftest_certificate_reads_suffix.py: a certificate stamp of a check that declares whole folders moves only with the
files the check reads (RIMMANDRAKE_FIX_CERTIFICATE_RERUN_LOOPS_ON_OWN_COMMIT_IGNITION).

The instance, Ignition 2026-12-10: T_HANDOFF_CENSUS_OFFLINE declares whole tenant folders (Pyrelands, ExplosiveKnockback,
MandrakePatches, EnvironmentalHazards), but reads only their .cs and .xml. The stamp hashed every file of the folders, so each
commit of another seat to a Pyrelands .py file staled the certificate again after each zero-token rerun (four reruns in
36 minutes: 24eab834b7, e936ebd0a4, ef7f3cf62d, cb911b58e1), and the blind look never started.
A row may declare `reads_suffix` (a list of file endings): a folder in `reads` then hashes only files with these endings.

Cases, each on a fixture mod in a temp folder:
  two-ticks-on-an-unchanged-read-set   stamp at tick 1; a commit that changes only a .py file in a declared folder lands;
                                       tick 2 reads the same build, so no rerun is asked for. Red on the unchanged tree.
  a-declared-read-still-stales         a change of a .cs or .xml file in the folder, or of a file declared by name, changes
                                       the build (the rerun is still asked for).
  a-row-without-suffix-is-unchanged    a row with no `reads_suffix` still hashes every file of its folders.
  a-named-file-is-never-filtered       a file named in reads hashes whatever its ending.

    python3 src/RimMandrake/rimflow/selftest_certificate_reads_suffix.py
"""
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import judge_certificate as JC     # noqa: E402

FAILS = []
MOD = "src/RimMandrake/Fix"
TENANT = "src/RimMandrake/Tenant"
FILES = {
    MOD + "/About/About.xml": "<ModMetaData/>",
    MOD + "/selftest_census.py": "print('ok')",
    MOD + "/notes.txt": "notes",
    TENANT + "/Source/A.cs": "class A {}",
    TENANT + "/Defs/D.xml": "<Defs/>",
    TENANT + "/selftest_tenant.py": "print('t')",
    TENANT + "/validation.py": "x = 1",
}
ROW = {"file": MOD + "/selftest_census.py",
       "reads": [MOD + "/selftest_census.py", MOD + "/notes.txt", TENANT],
       "reads_suffix": [".cs", ".xml"]}


def ok(cond, what):
    print("  %s %s" % ("PASS" if cond else "FAIL", what))
    if not cond:
        FAILS.append(what)


def fixture():
    d = tempfile.mkdtemp(prefix="reads_suffix_")
    for rel, text in FILES.items():
        p = os.path.join(d, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)
    return d


def touch(d, rel):
    with open(os.path.join(d, rel), "a", encoding="utf-8") as f:
        f.write("\n# changed\n")


def moves(d, row, rel):
    a = JC.test_build(d, row)
    touch(d, rel)
    return a != JC.test_build(d, row)


def t_two_ticks_on_an_unchanged_read_set():
    d = fixture()
    try:
        stamp = JC.test_build(d, ROW)                       # tick 1: the rerun stamps this build
        touch(d, TENANT + "/validation.py")                 # another seat's commit: a .py file the check never reads
        touch(d, TENANT + "/selftest_tenant.py")
        ok(JC.test_build(d, ROW) == stamp, "tick 2 reads the stamped build: no second rerun for a change the check never reads")
    finally:
        shutil.rmtree(d)


def t_a_declared_read_still_stales():
    d = fixture()
    try:
        ok(moves(d, ROW, TENANT + "/Source/A.cs"), "a .cs file in a declared folder stales the stamp")
        ok(moves(d, ROW, TENANT + "/Defs/D.xml"), "an .xml file in a declared folder stales the stamp")
        ok(moves(d, ROW, MOD + "/notes.txt"), "a file named in reads stales it whatever its ending")
        ok(moves(d, ROW, MOD + "/selftest_census.py"), "the check's own file stales it")
    finally:
        shutil.rmtree(d)


def t_uses_the_declared_suffixes():
    d = fixture()
    try:
        row = dict(ROW, reads_suffix=[".py"])
        ok(moves(d, row, TENANT + "/validation.py"), "a declared .py suffix makes changes to .py files stale the stamp")
        ok(not moves(d, row, TENANT + "/Source/A.cs"), "with only .py declared, .cs changes leave the stamp unchanged")
    finally:
        shutil.rmtree(d)


def t_a_row_without_suffix_is_unchanged():
    d = fixture()
    try:
        row = {k: v for k, v in ROW.items() if k != "reads_suffix"}
        ok(moves(d, row, TENANT + "/validation.py"), "with no reads_suffix a .py file in a declared folder stales it")
    finally:
        shutil.rmtree(d)


def t_a_named_file_is_never_filtered():
    d = fixture()
    try:
        row = dict(ROW, reads=[TENANT + "/validation.py"], file=MOD + "/selftest_census.py")
        ok(moves(d, row, TENANT + "/validation.py"), "a .py file named in reads hashes though the suffix list leaves .py out")
    finally:
        shutil.rmtree(d)


def main():
    for t in (t_two_ticks_on_an_unchanged_read_set, t_a_declared_read_still_stales,
              t_uses_the_declared_suffixes, t_a_row_without_suffix_is_unchanged, t_a_named_file_is_never_filtered):
        print(t.__name__)
        t()
    print("CERT_READS_SUFFIX: %s" % ("FAIL (%d)" % len(FAILS) if FAILS else "PASS"))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
