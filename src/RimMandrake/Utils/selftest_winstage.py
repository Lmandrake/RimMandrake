r"""Shared by the dotnet-driven selftests: make a csproj reachable by Windows dotnet.exe.

dotnet.exe cannot build from an ext4 clone (`\wsl.localhost` UNC: obj state files unwritable,
MSB3101/MSB3030; a bare /home path converts to an invalid `\home\...`). From an ext4 clone this
stages the project through winbuild.stage_build (under D:\ClaudeWork\rimmandrake\build, or $WINBUILD_ROOT when
set) plus the whole src tree (the tests walk up from their exe to read shipped defs) and returns the
staged Windows path.

One stage per (csproj, source clone): `selftest_<csproj>_<8 hex of sha1(realpath of the clone root)>`.
The clone hash is what keeps parallel agents apart - a single stage per csproj let one clone's run
rsync --delete over another's and execute THEIR source (P-series review, 2026-10-11). Run this file
bare to check that two roots never share a stage.

Stages are never auto-pruned (~209 stages, 2.2G by 2026-10-10, and the per-clone hash multiplies
them: every throwaway clone leaves its own): prune stale ones by hand under D:\ClaudeWork\rimmandrake\build when
space matters - a `selftest_*_<hash>` dir whose clone is gone is dead. On the /mnt tree it returns the
plain D:-style path, as before.
"""
import sys as _rm_sys, pathlib as _rm_pl  # noqa: E401
_rm_sys.path.insert(0, str(_rm_pl.Path(__file__).resolve().parents[3] / "src" / "RimMandrake" / "Utils"))
from rmpaths import rm_path, rm_str, rm_win  # noqa: E402,F401  (data root: rmpaths.py)
import hashlib
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def stage_name_for(csproj, root):
    """Stage dir name for csproj built from the clone at root (unique per resolved root)."""
    base = re.sub(r"[^A-Za-z0-9_.-]", "_", os.path.splitext(os.path.basename(csproj))[0])
    tag = hashlib.sha1(os.path.realpath(root).encode("utf-8")).hexdigest()[:8]
    return "selftest_%s_%s" % (base, tag)


def windows_project_path(csproj, restage=True, whole_src=True, extra_dirs=()):
    """`restage=False` (a `--no-build` run, SELFTEST_FILTER_BUILD_SERIAL_DLL): reuse the stage the last call built
    instead of re-rsyncing and rebuilding it (~55 s); falls back to staging when that stage does not exist yet.
    `whole_src=False`: a test that reads no shipped file stages only what its csproj compiles, not the 3 GB src tree;
    one that reads a few adds them as `extra_dirs` (the whole tree alone costs more than the 240 s budget under load)."""
    p = os.path.abspath(csproj)
    rp = os.path.realpath(p)
    if rp.startswith("/mnt/") and len(rp) > 6 and rp[6] == "/":
        return "%s:\\%s" % (rp[5].upper(), rp[7:].replace("/", "\\"))
    import winbuild
    name = stage_name_for(p, winbuild.ROOT)
    stage = os.path.join(winbuild.BUILD_ROOT, name)
    if not restage and os.path.isfile(os.path.join(stage, os.path.relpath(os.path.realpath(p), winbuild.ROOT))):
        return winbuild.staged_win({"stage": stage}, p)
    rc, record = winbuild.stage_build(p, stage_name=name,
                                    extra_dirs=[os.path.join(winbuild.ROOT, "src")] if whole_src else list(extra_dirs))
    if rc:
        sys.exit("staged build of %s failed (rc=%d) - env/build failure, not a selftest verdict" % (p, rc))
    return winbuild.staged_win(record, p)


def _selftest():
    import tempfile
    fails = []

    def check(name, ok):
        print("%s  %s" % ("PASS" if ok else "FAIL", name))
        if not ok:
            fails.append(name)

    proj = "src/RimMandrake/FlowWorks/Source/SelfTest/RimMandrakeFlowWorks.SelfTest.csproj"
    with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
        na, nb = stage_name_for(proj, a), stage_name_for(proj, b)
        check("two clone roots get different stages (%s vs %s)" % (na, nb), na != nb)
        check("same root is stable", na == stage_name_for(proj, a + "/"))
        link = os.path.join(b, "link")
        os.symlink(a, link)
        check("a symlink to a root resolves to that root's stage", stage_name_for(proj, link) == na)
        check("one stage per csproj: other csproj, same root, differs",
              stage_name_for("x/Other.csproj", a) != na)
        check("name keeps the csproj stem and is path-safe",
              na.startswith("selftest_RimMandrakeFlowWorks.SelfTest_")
              and re.fullmatch(r"[A-Za-z0-9_.-]+", na) is not None)
    import subprocess
    import winbuild
    here = os.path.dirname(os.path.abspath(__file__))
    override_dir = os.path.join(rm_str("build"), "_winstage_override_probe")
    probe_env = dict(os.environ, WINBUILD_ROOT=override_dir)
    r = subprocess.run([sys.executable, "-c", "import winbuild; print(winbuild.BUILD_ROOT)"],
                       cwd=here, env=probe_env, capture_output=True, text=True, timeout=60)
    check("WINBUILD_ROOT override still decides the base dir",
          r.returncode == 0 and r.stdout.strip() == override_dir)
    check("default winbuild.BUILD_ROOT uses rmpaths build dir when WINBUILD_ROOT is unset",
          winbuild.BUILD_ROOT == os.environ.get("WINBUILD_ROOT", rm_str("build")))

    # windows_project_path: direct /mnt/<drive> and symlinks into /mnt/<drive> return the resolved Windows drive path
    orig_rp = os.path.realpath
    try:
        mnt_target = "/mnt/d/Luke/dev/RimMandrake/src/X/X.csproj"
        os.path.realpath = lambda p: mnt_target if p in (mnt_target, "/links/proj/X.csproj", "/home/mandrake/dev/X.csproj") else orig_rp(p)
        want_win = "D:\\Luke\\dev\\RimMandrake\\src\\X\\X.csproj"
        check("windows_project_path: /mnt/d path returns D:\\ path",
              windows_project_path(mnt_target) == want_win)
        check("windows_project_path: symlink with / at index 6 resolves to target drive, not symlink char",
              windows_project_path("/links/proj/X.csproj") == want_win)
        check("windows_project_path: ~/dev-style symlink into /mnt/d returns D:\\ path without staging",
              windows_project_path("/home/mandrake/dev/X.csproj") == want_win)
    finally:
        os.path.realpath = orig_rp

    # windows_project_path(restage=False): reuses an existing stage without calling stage_build
    with tempfile.TemporaryDirectory() as root, tempfile.TemporaryDirectory() as build_root:
        rel_proj = os.path.join("src", "M", "M.csproj")
        proj_abs = os.path.join(root, rel_proj)
        os.makedirs(os.path.dirname(proj_abs), exist_ok=True)
        open(proj_abs, "w").close()
        name = stage_name_for(proj_abs, root)
        staged_proj = os.path.join(build_root, name, rel_proj)
        os.makedirs(os.path.dirname(staged_proj), exist_ok=True)
        open(staged_proj, "w").close()
        orig_root, orig_broot = winbuild.ROOT, winbuild.BUILD_ROOT
        orig_sb, orig_sw = winbuild.stage_build, winbuild.staged_win
        called = []
        winbuild.ROOT, winbuild.BUILD_ROOT = os.path.realpath(root), build_root
        winbuild.stage_build = lambda *a, **k: (called.append(a) or (0, {"stage": os.path.join(build_root, name)}))
        winbuild.staged_win = lambda rec, rp: "STAGED:" + os.path.relpath(os.path.realpath(rp), winbuild.ROOT)
        try:
            got_reuse = windows_project_path(proj_abs, restage=False)
            check("windows_project_path(restage=False) reuses existing stage without calling stage_build",
                  got_reuse == "STAGED:" + rel_proj and not called)
            os.unlink(staged_proj)
            got_miss = windows_project_path(proj_abs, restage=False)
            check("windows_project_path(restage=False) stages when staged csproj is absent",
                  got_miss == "STAGED:" + rel_proj and len(called) == 1)
        finally:
            winbuild.ROOT, winbuild.BUILD_ROOT = orig_root, orig_broot
            winbuild.stage_build, winbuild.staged_win = orig_sb, orig_sw

    print("\n%s" % ("PASS: 0 failure(s)" if not fails else "FAIL: %d failure(s)" % len(fails)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(_selftest())
