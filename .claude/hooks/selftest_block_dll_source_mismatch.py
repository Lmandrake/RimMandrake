#!/usr/bin/env python3
"""Selftest for block_dll_source_mismatch.py — run after ANY change to it or
to src/RimMandrake/Utils/dll_source_stamp.py.

Builds a throwaway git repo (a bare "remote" + a working clone) with one fake
mod project ("TestMod") shaped exactly like a real one — a csproj, one .cs
file, a committed "DLL" (just bytes; no real MSBuild involved) and a matching
.srchash sidecar — then feeds the hook real `git push` commands against it and
checks the verdict, same shape as selftest_block_shared_tree_merge.py.

    python3 .claude/hooks/selftest_block_dll_source_mismatch.py
"""
import atexit
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
HOOK = os.path.join(HERE, "block_dll_source_mismatch.py")
REPO = os.path.dirname(os.path.dirname(HERE))  # .claude/hooks -> .claude -> repo root
REAL_CHECKER = os.path.join(REPO, "src", "RimMandrake", "Utils", "dll_source_stamp.py")

DENY, ALLOW = "deny", "allow"

CSPROJ = """<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <TargetFramework>net472</TargetFramework>
    <EnableDefaultCompileItems>false</EnableDefaultCompileItems>
    <OutputPath>..\\Assemblies\\</OutputPath>
  </PropertyGroup>
  <ItemGroup>
    <Compile Include="Foo.cs" />
  </ItemGroup>
</Project>
"""

FOO_V1 = "// TestMod Foo.cs v1\n"
FOO_V2 = "// TestMod Foo.cs v2 -- edited, NOT rebuilt\n"


def verdict(cmd, cwd):
    r = subprocess.run([sys.executable, HOOK], capture_output=True, text=True,
                       input=json.dumps({"tool_input": {"command": cmd},
                                         "cwd": cwd}))
    if r.returncode != 0:
        return "error(%d)" % r.returncode
    return DENY if '"deny"' in r.stdout else ALLOW


def stamp_for(foo_text, dll_bytes):
    h = hashlib.sha256(foo_text.encode("utf-8")).hexdigest()
    dh = hashlib.sha256(dll_bytes).hexdigest()
    return "# project: TestMod/Source/TestMod.csproj\n# dll: %s\n%s Foo.cs\n" % (dh, h)


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="\n") as f:
        f.write(text)


def write_bytes(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)


def paths(work):
    src = os.path.join(work, "src", "TestMod", "Source")
    asm = os.path.join(work, "src", "TestMod", "Assemblies")
    return {
        "csproj": os.path.join(src, "TestMod.csproj"),
        "foo": os.path.join(src, "Foo.cs"),
        "dll": os.path.join(asm, "TestMod.dll"),
        "stamp": os.path.join(asm, "TestMod.dll.srchash"),
    }


def main():
    tmp = tempfile.mkdtemp()
    atexit.register(shutil.rmtree, tmp, True)  # also on a crash mid-setup, not just the happy end
    remote = os.path.join(tmp, "remote.git")
    work = os.path.join(tmp, "work")

    subprocess.run(["git", "init", "-q", "--bare", remote], check=True)
    subprocess.run(["git", "init", "-q", "-b", "main", work], check=True)

    def g(*a):
        return subprocess.run(["git", *a], cwd=work, check=True, capture_output=True)

    g("-c", "user.name=t", "-c", "user.email=t@t", "config", "user.name", "t")
    g("config", "user.email", "t@t")
    g("remote", "add", "origin", remote)

    # The hook shells out to a real dll_source_stamp.py at
    # <repo-root>/src/RimMandrake/Utils/dll_source_stamp.py — put the real,
    # current one there (not committed; the hook reads it straight off disk).
    checker_dst = os.path.join(work, "src", "RimMandrake", "Utils", "dll_source_stamp.py")
    os.makedirs(os.path.dirname(checker_dst), exist_ok=True)
    shutil.copyfile(REAL_CHECKER, checker_dst)

    p = paths(work)
    write(p["csproj"], CSPROJ)
    write(p["foo"], FOO_V1)
    write_bytes(p["dll"], b"FAKE-DLL-BYTES-V1")
    write(p["stamp"], stamp_for(FOO_V1, b"FAKE-DLL-BYTES-V1"))
    g("add", "src")
    g("commit", "-q", "-m", "base: matching TestMod stamp")
    g("push", "-q", "-u", "origin", "main")

    results = []

    def check(name, want, cmd="git push"):
        got = verdict(cmd, work)
        results.append((name, want, got, cmd))

    # 1. Matching stamp, an unrelated change riding along -> allow.
    write(os.path.join(work, "README.md"), "unrelated\n")
    g("add", "README.md")
    g("commit", "-q", "-m", "unrelated change, stamp still matches")
    check("matching stamp -> allow", ALLOW)
    g("push", "-q")  # advance origin/main for real, keep it as the new base

    # 1b. A range that touches no C#, csproj, DLL or stamp cannot change any stamp's
    #     verdict, so check_range computes no stamp at all (tail_profile REPORT.md
    #     2026-12-16: all 121 stamps cost 0.64-0.90 s per push on Archmagi).
    sys.path.insert(0, os.path.dirname(REAL_CHECKER))
    import dll_source_stamp as D
    computed = []
    real_recompute = D.recompute_stamp
    D.recompute_stamp = lambda *a: (computed.append(a[2]), real_recompute(*a))[1]
    cat = D.BatchCat(work)
    try:
        rc = D.check_range(cat, "HEAD~1", "HEAD", work)
        results.append(("no C#/DLL path in the range -> no stamp computed", "0 0",
                        "%d %d" % (rc, len(computed)), "check_range HEAD~1..HEAD (README only)"))
        computed.clear()
        write(p["foo"], FOO_V2)
        g("add", "src")
        g("commit", "-q", "-m", "edit without rebuild (1b)")
        tip = g("rev-parse", "HEAD").stdout.decode().strip()
        rc = D.check_range(cat, tip + "~1", tip, work)   # shas: BatchCat caches by "<rev>:<path>"
        results.append(("a range editing a .cs still computes the stamp and refuses", "1 True",
                        "%d %s" % (rc, bool(computed)), "check_range HEAD~1..HEAD (Foo.cs)"))
    finally:
        cat.close()
        D.recompute_stamp = real_recompute
        g("reset", "-q", "--hard", "origin/main")

    # 2. Source edited, DLL/stamp NOT rebuilt -> deny.
    write(p["foo"], FOO_V2)
    g("add", "src")
    g("commit", "-q", "-m", "edit without rebuild")
    check("source edited without rebuild -> deny", DENY)
    g("reset", "-q", "--hard", "origin/main")  # discard the bad commit locally

    # 2b. Compiled .cs renamed away to a non-.cs suffix without rebuilding -> deny.
    #     Without --no-renames, `git diff --name-only` emits only the destination
    #     (.cs.bak), which no stamp reads, and the range skipped the check.
    g("mv", "src/TestMod/Source/Foo.cs", "src/TestMod/Source/Foo.cs.bak")
    g("commit", "-q", "-m", "rename compiled .cs to .cs.bak without rebuild")
    check("compiled .cs renamed to .cs.bak without rebuild -> deny", DENY)
    g("reset", "-q", "--hard", "origin/main")

    # 3. DLL bytes changed, .srchash NOT touched -> deny.
    write_bytes(p["dll"], b"FAKE-DLL-BYTES-V2-NO-STAMP-UPDATE")
    g("add", "src")
    g("commit", "-q", "-m", "dll changed, stamp not regenerated")
    check("DLL changed without stamp -> deny", DENY)
    g("reset", "-q", "--hard", "origin/main")

    # 3b. DLL rebuilt via the real toolchain (source unchanged, stamp's own
    #     "# dll:" line regenerated to match the new bytes) -> allow. This is
    #     the BIOME_CONFIG_ERROR_TRIAGE_1 legitimate-catch-up shape: fixing a
    #     stale DLL whose stamp already matched source. It must stay allowed
    #     — the "# dll:" line is what lets case 3 (above) be told apart from
    #     this one, instead of collapsing the two into one indistinguishable
    #     diff shape the way the pre-2026-09-29 stamp format did.
    new_dll = b"FAKE-DLL-BYTES-V2-PROPERLY-REBUILT"
    write_bytes(p["dll"], new_dll)
    write(p["stamp"], stamp_for(FOO_V1, new_dll))
    g("add", "src")
    g("commit", "-q", "-m", "dll rebuilt, stamp regenerated to match (legitimate catch-up)")
    check("DLL rebuilt with matching stamp regen -> allow", ALLOW)
    g("reset", "-q", "--hard", "origin/main")

    # 3c. DLL bytes changed AND its .srchash deleted -> deny.
    #     A deleted stamp is absent at b and must not satisfy the paired-stamp check.
    write_bytes(p["dll"], b"FAKE-DLL-BYTES-V2-STAMP-DELETED")
    g("rm", "-q", "src/TestMod/Assemblies/TestMod.dll.srchash")
    g("add", "src/TestMod/Assemblies/TestMod.dll")
    g("commit", "-q", "-m", "dll changed and stamp deleted")
    check("DLL changed and stamp deleted -> deny", DENY)
    g("reset", "-q", "--hard", "origin/main")

    # 4b. ART_LEDGER_SEAT_DEFAULT_1: `git push origin <sha>:main` publishes <sha>,
    #     not HEAD. A clean HEAD must not launder a bad pushed commit.
    write(p["foo"], FOO_V1 + "// edited again, NOT rebuilt\n")
    g("add", "src")
    g("commit", "-q", "-m", "bad commit pushed by sha")
    bad_sha = g("rev-parse", "HEAD").stdout.decode().strip()
    g("reset", "-q", "--hard", "origin/main")
    check("bad commit pushed by explicit sha, clean HEAD -> deny", DENY,
          cmd="git push origin %s:main" % bad_sha)
    check("explicit HEAD:main refspec, clean HEAD -> allow", ALLOW,
          cmd="git push origin HEAD:main")
    # 4c. `git -c k=v -C <repo> push` from outside the repo: the -C scan used to stop
    #     at the `-c` value, check the wrong directory, and fail open.
    results.append(("-c k=v before -C, run from outside the repo -> deny", DENY,
                    verdict("git -c core.pager=cat -C %s push origin %s:main" % (work, bad_sha), tmp),
                    "git -c core.pager=cat -C <work> push origin <bad>:main"))

    # 4. A mismatch already on origin/main (pre-existing) must not block a
    #    LATER, unrelated push that does not touch it.
    write(p["foo"], FOO_V2)  # same edit as case 2, but this time really pushed
    g("add", "src")
    g("commit", "-q", "-m", "pre-existing mismatch, landed directly (bypassing the hook, as test setup)")
    g("push", "-q")
    write(os.path.join(work, "README2.md"), "also unrelated\n")
    g("add", "README2.md")
    g("commit", "-q", "-m", "unrelated on top of the pre-existing mismatch")
    check("pre-existing mismatch outside the range -> allow", ALLOW)
    g("push", "-q")

    # 4d. Pre-existing mismatch on origin/main must also allow a later push that
    #     touches the mismatched project's csproj harmlessly (a csproj edit always runs the
    #     full check), exercising result_a.status == result_b.status == MISMATCH.
    write(p["csproj"], CSPROJ + "<!-- a comment -->\n")
    g("add", "src")
    g("commit", "-q", "-m", "harmless csproj edit on top of the pre-existing mismatch")
    check("pre-existing mismatch + harmless csproj edit (full check) -> allow", ALLOW)
    g("push", "-q")

    # 6. RIMMANDRAKE_SKIP_DLL_STAMPS_ONLY_OFF_THEIR_REAL_INPUTS: the skip reads each stamp's real inputs (its
    #    recorded compile paths, the stamp, the DLL, the csproj, Directory.Build.*), not a suffix list. A project
    #    that compiles a non-.cs file it names (here Gen.txt), edited without a rebuild, must run the full check.
    import time as _time
    g("reset", "-q", "--hard", "origin/main")
    gen_v1 = "// generated input v1\n"
    write(p["csproj"], CSPROJ.replace('<Compile Include="Foo.cs" />',
                                      '<Compile Include="Foo.cs" />\n    <Compile Include="Gen.txt" />'))
    write(os.path.join(work, "src", "TestMod", "Source", "Gen.txt"), gen_v1)
    write(p["foo"], FOO_V1)
    dll6 = b"FAKE-DLL-BYTES-V6"
    write_bytes(p["dll"], dll6)
    hs = lambda t: hashlib.sha256(t.encode("utf-8")).hexdigest()  # noqa: E731
    write(p["stamp"], "# project: TestMod/Source/TestMod.csproj\n# dll: %s\n%s Foo.cs\n%s Gen.txt\n"
          % (hashlib.sha256(dll6).hexdigest(), hs(FOO_V1), hs(gen_v1)))
    g("add", "-A", "src/TestMod")
    g("commit", "-q", "-m", "TestMod compiles Gen.txt; stamp matches")
    g("push", "-q")
    write(os.path.join(work, "src", "TestMod", "Source", "Gen.txt"), "// generated input v2, NOT rebuilt\n")
    g("add", "src/TestMod/Source/Gen.txt")
    g("commit", "-q", "-m", "edit a non-.cs compiled file without rebuild")
    check("a non-.cs file the csproj compiles, edited without rebuild -> deny", DENY)
    g("reset", "-q", "--hard", "origin/main")
    write(os.path.join(work, "src", "TestMod", "Source", "notes.txt"), "not compiled\n")
    write(os.path.join(work, "docs.md"), "unrelated\n")
    g("add", "src/TestMod/Source/notes.txt", "docs.md")
    g("commit", "-q", "-m", "files no stamp reads")
    computed.clear()
    D.recompute_stamp = lambda *a: (computed.append(a[2]), real_recompute(*a))[1]
    cat = D.BatchCat(work)
    try:
        t0 = _time.monotonic()
        rc = D.check_range(cat, "HEAD~1", "HEAD", work)
        dt = _time.monotonic() - t0
    finally:
        cat.close()
        D.recompute_stamp = real_recompute
    print("MEASURE skip path on the fixture: %.3f s" % dt)
    results.append(("files no stamp reads (even in the project dir) -> no stamp computed", "0 0",
                    "%d %d" % (rc, len(computed)), "check_range HEAD~1..HEAD (notes.txt, docs.md)"))
    check("files no stamp reads -> allow", ALLOW)
    g("reset", "-q", "--hard", "origin/main")

    # 6b. Directory.Build.* under src/ is a real stamp input (can alter @(Compile) or default items),
    #     so adding/editing one must run the full check rather than skipping.
    write(os.path.join(work, "src", "TestMod", "Directory.Build.props"), "<Project />\n")
    g("add", "src/TestMod/Directory.Build.props")
    g("commit", "-q", "-m", "add Directory.Build.props")
    computed.clear()
    D.recompute_stamp = lambda *a: (computed.append(a[2]), real_recompute(*a))[1]
    cat = D.BatchCat(work)
    try:
        rc = D.check_range(cat, "HEAD~1", "HEAD", work)
    finally:
        cat.close()
        D.recompute_stamp = real_recompute
    results.append(("Directory.Build.props change runs the full check (not skipped)", "0 True",
                    "%d %s" % (rc, bool(computed)), "check_range HEAD~1..HEAD (Directory.Build.props)"))
    g("reset", "-q", "--hard", "origin/main")

    # 7. A default-glob project (no EnableDefaultCompileItems=false) compiles every .cs in its folder, so a NEW .cs
    #    added there without a rebuild is a stamp input though no stamp lists it yet -> deny.
    glob_src = os.path.join(work, "src", "GlobMod", "Source")
    write(os.path.join(glob_src, "GlobMod.csproj"), CSPROJ.replace(
        "    <EnableDefaultCompileItems>false</EnableDefaultCompileItems>\n", "").replace(
        '    <Compile Include="Foo.cs" />\n', ""))
    write(os.path.join(glob_src, "A.cs"), "// GlobMod A\n")
    gdll = b"FAKE-GLOBMOD-DLL"
    write_bytes(os.path.join(work, "src", "GlobMod", "Assemblies", "GlobMod.dll"), gdll)
    write(os.path.join(work, "src", "GlobMod", "Assemblies", "GlobMod.dll.srchash"),
          "# project: GlobMod/Source/GlobMod.csproj\n# dll: %s\n%s A.cs\n"
          % (hashlib.sha256(gdll).hexdigest(), hashlib.sha256(b"// GlobMod A\n").hexdigest()))
    g("add", "src/GlobMod")
    g("commit", "-q", "-m", "GlobMod: default-glob project, stamp matches")
    g("push", "-q")
    write(os.path.join(glob_src, "B.cs"), "// GlobMod B, NOT rebuilt\n")
    g("add", "src/GlobMod/Source/B.cs")
    g("commit", "-q", "-m", "new .cs in a default-glob project without rebuild")
    check("a new .cs in a default-glob project, without rebuild -> deny", DENY)
    g("reset", "-q", "--hard", "origin/main")
    write(os.path.join(glob_src, "Sub", "B.cs"), "// GlobMod Sub/B, NOT rebuilt\n")
    g("add", "src/GlobMod/Source/Sub/B.cs")
    g("commit", "-q", "-m", "new nested .cs in a default-glob project without rebuild")
    check("a new nested .cs in a default-glob project, without rebuild -> deny", DENY)
    g("reset", "-q", "--hard", "origin/main")

    # 7b. A NEW DLL under Assemblies/ with no stamp is no stamp's input, yet the full check reads it (STAMP_MISSING).
    write_bytes(os.path.join(work, "src", "NewMod", "Assemblies", "NewMod.dll"), b"FAKE-NEWMOD-DLL")
    g("add", "src/NewMod")
    g("commit", "-q", "-m", "a new DLL with no stamp")
    check("a new DLL with no stamp -> deny", DENY)
    g("reset", "-q", "--hard", "origin/main")

    # 7c. Deleting a .srchash alone (without changing its DLL) leaves the stamp absent at b, so
    #     stamp_inputs(b) does not list it; range_touches_stamp_inputs must still run the full check
    #     (via .srchash) rather than skipping (GlobMod remains at b to be checked). check_range exits 0
    #     because STAMP_MISSING only reports a DLL that changed in the range without its stamp.
    g("rm", "-q", "src/TestMod/Assemblies/TestMod.dll.srchash")
    g("commit", "-q", "-m", "delete TestMod.dll.srchash alone")
    computed.clear()
    D.recompute_stamp = lambda *a: (computed.append(a[2]), real_recompute(*a))[1]
    cat = D.BatchCat(work)
    try:
        rc = D.check_range(cat, "HEAD~1", "HEAD", work)
    finally:
        cat.close()
        D.recompute_stamp = real_recompute
    results.append(("deleting a .srchash alone still runs the full check (not skipped)", "0 True",
                    "%d %s" % (rc, bool(computed)), "check_range HEAD~1..HEAD (rm TestMod.dll.srchash)"))
    g("reset", "-q", "--hard", "origin/main")

    # 8. The skip returns at once for a range outside src/; that holds only while every stamp input of the REAL
    #    repo lies under src/ (a compile path that climbs out of src/ would be skipped). Read the repo's stamps.
    real_cat = D.BatchCat(REPO)
    try:
        real_paths, _ = D.stamp_inputs(real_cat, "HEAD", REPO)
    finally:
        real_cat.close()
    outside = sorted(x for x in real_paths if not x.startswith("src/"))
    results.append(("every stamp input of the real repo lies under src/", "[]", str(outside[:5]),
                    "stamp_inputs(HEAD) over %d paths" % len(real_paths)))

    # 5. A non-push git command is never touched by this hook.
    check("non-push command -> allow", ALLOW, cmd="git status")
    check("non-push, non-git command -> allow", ALLOW, cmd="echo hi")

    bad = 0
    for name, want, got, cmd in results:
        ok = want == got
        if not ok:
            bad += 1
        print("%s  want=%-5s got=%-5s  %-55s (%s)" %
              ("PASS" if ok else "FAIL", want, got, name, cmd))
    print("%d/%d passed" % (len(results) - bad, len(results)))

    shutil.rmtree(tmp, ignore_errors=True)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
