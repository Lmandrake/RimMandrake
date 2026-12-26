#!/usr/bin/env python3
r"""Selftest: rmpaths.py is the one data root, and no code names the old D:\Luke\dev\_<dir> layout.

Owner, 2026-10-19: *"stop putting things in Luke\dev\_(filename) directories ... dev is my special
directory for Lodestar-managed projects"*. The dirs moved to the data root on 2026-10-20; this keeps
a new hard-wired `/mnt/d/Luke/dev/_rmscratch` (or any sibling) from growing back.

    python3 src/RimMandrake/Utils/selftest_rmpaths.py
"""
from contextlib import nullcontext, redirect_stdout
import io
import os
import re
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, HERE)
from rule_prose import is_rule_prose, warning  # noqa: E402
import rmpaths  # noqa: E402

FAILS = []


def check(name, cond, detail=""):
    print(("ok    " if cond else "FAIL  ") + name + ("" if cond else "\n        " + detail))
    if not cond:
        FAILS.append(name)


def resolve(env, lodestar=""):
    rmpaths._resolve.cache_clear()
    return rmpaths._resolve(env, lodestar)


check("env wins", resolve("/x/data") == "/x/data")
try:
    resolve("/mnt/d/Luke/dev/_rmscratch")
    check("a root inside Luke/dev is refused", False, "accepted")
except rmpaths.RmDataRootUnset:
    check("a root inside Luke/dev is refused", True)
check("windows translation", rmpaths.to_win("/mnt/d/ClaudeWork/rimmandrake/scratch/a") ==
      "D:\\ClaudeWork\\rimmandrake\\scratch\\a")
try:
    rmpaths.rm_path("_rmscratch")
    check("old-style _name refused", False, "accepted")
except ValueError:
    check("old-style _name refused", True)
rmpaths._resolve.cache_clear()
if os.path.isfile(rmpaths.AGENT_STORAGE) or os.environ.get(rmpaths.ENV_VAR):
    r = str(rmpaths.rm_data_root())
    check("live root resolves outside dev", "luke/dev" not in r.replace("\\", "/").lower(), r)

# A Windows-form root under POSIX python (live 2026-11-26: AGENT_STORAGE_ROOT='D:\\ClaudeWork' in a WSL shell made the
# root the RELATIVE path 'D:\\ClaudeWork/rimmandrake'; game_lock then wrote an ArchSmall claim into that folder inside the
# clone, a lock no other process reads). POSIX translates a drive path to /mnt/<d>/...; a relative root is refused.
if not rmpaths.IS_WIN:
    check("posix: a drive-form env root becomes /mnt/<d>",
          resolve("D:\\ClaudeWork\\rimmandrake") == "/mnt/d/ClaudeWork/rimmandrake", resolve("D:\\ClaudeWork\\rimmandrake"))
    check("posix: a drive-form helper answer becomes /mnt/<d>",
          rmpaths._check("D:\\ClaudeWork/rimmandrake") == "/mnt/d/ClaudeWork/rimmandrake")
    try:
        resolve("scratch/rimmandrake")
        check("posix: a relative root is refused", False, "accepted")
    except rmpaths.RmDataRootUnset:
        check("posix: a relative root is refused", True)
    if os.path.isfile(rmpaths.AGENT_STORAGE):
        # the live shape: Lodestar's helper abspaths the raw value against cwd, so the env goes in translated
        _keep = {k: os.environ.get(k) for k in (rmpaths.CACHE_ENV, rmpaths.LODESTAR_ENV)}
        os.environ[rmpaths.CACHE_ENV] = ""
        os.environ[rmpaths.LODESTAR_ENV] = "D:\\ClaudeWork"
        try:
            got = resolve("", "D:\\ClaudeWork")
        except rmpaths.RmDataRootUnset as e:
            got = "refused: %s" % e
        finally:
            for k, v in _keep.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        check("posix: a drive-form AGENT_STORAGE_ROOT reaches the helper as /mnt/<d>",
              got == "/mnt/d/ClaudeWork/rimmandrake", got)

    # Split Lodestar installs keep machines.md in a separate data root (LODESTAR_DATA_ROOT or
    # ~/.config/lodestar/data-root, overridable via LODESTAR_DATA_ROOT_POINTER) rather than ~/dev/Lodestar.
    # _cache_key() must follow that data root so rmpaths hits its ext4 cache instead of spawning agent_storage.py.
    import tempfile
    with tempfile.TemporaryDirectory(prefix="rmpaths-cache-") as td:
        code_dir = os.path.join(td, "Lodestar")
        data_dir = os.path.join(td, "private-lodestar")
        os.makedirs(code_dir)
        os.makedirs(data_dir)
        machines = os.path.join(data_dir, "machines.md")
        with open(machines, "w", encoding="utf-8") as fh:
            fh.write("| Key | Storage |\n")
        pointer = os.path.join(td, "data-root")
        with open(pointer, "w", encoding="utf-8") as fh:
            fh.write("# split store\n%s\n" % data_dir)
        calls = os.path.join(td, "helper-calls.log")
        helper = os.path.join(td, "agent_storage.py")
        target_root = os.path.join(td, "rimmandrake-root")
        with open(helper, "w", encoding="utf-8") as fh:
            fh.write(
                "with open(%r, 'a', encoding='utf-8') as f: f.write('1\\n')\n"
                "print(%r)\n" % (calls, target_root)
            )
        cache = os.path.join(td, "rmpaths_root.json")
        with patch.object(rmpaths, "AGENT_STORAGE", helper), patch.dict(os.environ, {
            rmpaths.CACHE_ENV: cache,
            "LODESTAR_DATA_ROOT_POINTER": pointer,
        }):
            os.environ.pop("LODESTAR_ROOT", None)
            os.environ.pop("LODESTAR_DATA_ROOT", None)
            got1 = resolve("", "")
            got2 = resolve("", "")
            count_pointer = len(open(calls, encoding="utf-8").read().splitlines()) if os.path.exists(calls) else 0
            check("posix: cache hits via LODESTAR_DATA_ROOT_POINTER for split Lodestar data root",
                  got1 == target_root and got2 == target_root and count_pointer == 1,
                  "got=(%r, %r) calls=%d key=%r" % (got1, got2, count_pointer, rmpaths._cache_key()))
            with open(machines, "a", encoding="utf-8") as fh:
                fh.write("| archmagi | /mnt/d/ClaudeWork |\n")
            got3 = resolve("", "")
            count_edit = len(open(calls, encoding="utf-8").read().splitlines())
            check("posix: editing split machines.md invalidates cache",
                  got3 == target_root and count_edit == 2,
                  "got=%r calls=%d" % (got3, count_edit))
            os.environ["LODESTAR_ROOT"] = code_dir
            os.environ["LODESTAR_DATA_ROOT"] = data_dir
            os.environ.pop("LODESTAR_DATA_ROOT_POINTER", None)
            got4 = resolve("", "")
            count_env = len(open(calls, encoding="utf-8").read().splitlines())
            check("posix: LODESTAR_DATA_ROOT reuses the same cache key as the pointer to that data root",
                  got4 == target_root and count_env == 2,
                  "got=%r calls=%d" % (got4, count_env))
            os.environ.pop("LODESTAR_DATA_ROOT", None)
            check("posix: explicit LODESTAR_ROOT without machines.md ignores pointer and does not cache",
                  rmpaths._cache_key() is None, repr(rmpaths._cache_key()))
rmpaths._resolve.cache_clear()

# Windows python with both names emptied by the shell (live 2026-12-11, Archmagi: .claude/settings.json's WSLENV names
# RM_DATA_ROOT/p, the WSL shell does not set it, and an unset name in WSLENV removes python.exe's inherited Windows value:
# python.exe read None and every northstar reload died RmDataRootUnset). The same names are read from the user's Windows
# environment (HKCU\Environment), where the machine sets them; with none there either it still refuses by name.
registry = {}
hkcu = object()


def query_registry(key, name):
    if key != (hkcu, "Environment") or name not in registry:
        raise FileNotFoundError(name)
    return registry[name]


winreg = SimpleNamespace(
    HKEY_CURRENT_USER=hkcu,
    REG_SZ=1,
    REG_EXPAND_SZ=2,
    OpenKey=lambda hive, subkey: nullcontext((hive, subkey)),
    QueryValueEx=query_registry,
    ExpandEnvironmentStrings=lambda value: value.replace("%USERPROFILE%", r"C:\Users\Mandrake"),
)
with patch.object(rmpaths, "IS_WIN", True), patch.dict(sys.modules, winreg=winreg):
    for name, value, kind, expected in (
        ("RM_DATA_ROOT", r"D:\ClaudeWork\rimmandrake", winreg.REG_SZ, r"D:\ClaudeWork\rimmandrake"),
        ("AGENT_STORAGE_ROOT", r"D:\ClaudeWork", winreg.REG_SZ, r"D:\ClaudeWork\rimmandrake"),
        ("RM_DATA_ROOT", r"%USERPROFILE%\RimMandrake", winreg.REG_EXPAND_SZ, r"C:\Users\Mandrake\RimMandrake"),
    ):
        registry.clear()
        registry[name] = (value, kind)
        try:
            got = resolve("", "")
        except rmpaths.RmDataRootUnset as e:
            got = "refused: %s" % e
        check("windows: reads %s from HKCU (registry type %d)" % (name, kind),
              got.replace("/", "\\") == expected, got)
    registry.clear()
    try:
        resolve("", "")
        check("windows: no name anywhere is still refused by name", False, "accepted")
    except rmpaths.RmDataRootUnset as e:
        check("windows: no name anywhere is still refused by name", "RM_DATA_ROOT" in str(e), str(e))
rmpaths._resolve.cache_clear()

DEV = "/mnt/d/Luke/dev"
if os.path.isdir(DEV):
    left = sorted(n for n in os.listdir(DEV) if n.startswith("_"))
    check("no D:\\Luke\\dev\\_* dir is left", not left, ", ".join(left))

pat = r"Luke[/\\]+dev[/\\]+_(artpipe|artstore|obs|rmbuild|rmdashboard|rmscratch)"


def old_dir_grep(*pathspecs):
    """git grep's hits for the old dirs, and why it could not search (empty when it did: 0 = hits, 1 = none)."""
    run = subprocess.run(["git", "-C", ROOT, "grep", "-nIE", pat, "--", *pathspecs], capture_output=True, text=True)
    error = "" if run.returncode in (0, 1) else "git grep exit %d: %s" % (run.returncode, run.stderr.strip()[:800])
    return run.stdout.strip(), error


def tree_checks():
    out, error = old_dir_grep("src", "skills", "CLAUDE.md",
                              ":!*.md", ":!*.json", ":!*.jsonl", ":!*.log", ":!**/selftest_rmpaths.py")
    check("no code names D:\\Luke\\dev\\_<dir>", not out and not error, error or out[:800])
    # a skill's references/history.md is a dated design record of its day (35334f9a85), not guidance
    out, error = old_dir_grep("CLAUDE.md", "skills", ":!skills/*/references/history.md")
    strict = []
    for hit in out.splitlines():
        path, _, finding = hit.partition(":")
        if is_rule_prose(path):
            print(warning(path, f"old data root at line {finding[:160]}"))
        else:
            strict.append(hit)
    check("other skill paths and references name no old dir", not strict and not error, error or str(strict)[:800])


# a git that could not search (exit 128, nothing on stdout) is no reading of the tree, so neither check may pass on it
for code, stderr, red in ((128, "fatal: not a git repository", 2), (1, "", 0)):
    answer = SimpleNamespace(returncode=code, stdout="", stderr=stderr)
    said = io.StringIO()
    with patch.object(subprocess, "run", lambda *a, **k: answer), patch.object(sys.modules[__name__], "FAILS", []):
        with redirect_stdout(said):
            tree_checks()
        got = len(FAILS)
    check("git grep exit %d fails %d tree check(s)" % (code, red),
          got == red and (not red or said.getvalue().count(stderr) == red), said.getvalue())
tree_checks()

print("OK" if not FAILS else "%d failure(s)" % len(FAILS))
sys.exit(1 if FAILS else 0)
