#!/usr/bin/env python3
"""selftest_loader_version_follows_reference.py - each reader that picks a mod's version folders the way the game's
loader does (LoadFolders.xml <vX.Y>, else the root, Common and the newest version folder up to X.Y) takes X.Y from the
one setting, RimWorldReferenceVersion in src/Directory.Build.props (game_version.reference()), never from a literal.

Before 2026-12-04 each of these held its own "1.6". The games moved to 1.7 that day and the mods' defs are still checked
against 1.6 (game_paths.game_data); when the reference moves, a reader with its own literal would go on reading the 1.6
folders of every Workshop mod that ships 1.7 ones, and say nothing (RIMMANDRAKE_CENSUS_RESIDUAL_ONE_SIX_IN_EVERY_AREA_HE_ASKED).
Each row runs in a fresh process on a fake machine whose setting names the reference.
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
FAILS = []

# module (relative to Utils) -> code that prints the major.minor the reader uses
ROWS = {
    "modcheck/patch_targets": "import patch_targets as M; print(M.VERSION)",
    "def_index_build": "import def_index_build as M; print('%d.%d' % M.GAME_VERSION)",
    "genome_scan": "import genome_scan as M; print(M.GAME_VERSION)",
    "costlist_resolve_check": "import costlist_resolve_check as M; print(M.VER)",
    "northstar_driver/biome_preflight": None,       # no constant: its load_folder_roots is read on a fake mod below
}


def check(ok, msg):
    print(("ok   " if ok else "FAIL ") + msg)
    if not ok:
        FAILS.append(msg)


def machine(tmp, ref):
    base = tempfile.mkdtemp(dir=tmp)
    steam = os.path.join(base, "steamapps")
    game = os.path.join(steam, "common", "RimWorld")
    os.makedirs(os.path.join(game, "Data", "Core"))
    os.makedirs(os.path.join(game, "Mods"))
    with open(os.path.join(game, "Version.txt"), "w") as f:
        f.write("%s.9999 rev1\n" % ref)
    props = os.path.join(base, "setting.props")
    with open(props, "w") as f:
        f.write("<Project><RimWorldExpectedVersion>1.7</RimWorldExpectedVersion>"
                "<RimWorldReferenceVersion>%s</RimWorldReferenceVersion></Project>" % ref)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("RM_GAME_", "GABP_"))}
    env.update(RM_STEAMAPPS=steam, RM_INSTANCES_ROOT=os.path.join(base, "instances"),
               RM_GAME_BACKUPS_ROOT=os.path.join(base, "storage"), RM_RIMWORLD_VERSION_FILE=props,
               RM_GAME_VERSIONS_FILE=os.path.join(base, "game_versions.json"), PYTHONDONTWRITEBYTECODE="1")
    return base, env


def run(code, sub, env):
    path = os.path.join(HERE, os.path.dirname(sub)) if "/" in sub else HERE
    r = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, %r); sys.path.insert(0, %r)\n%s"
                        % (HERE, path, code)], env=env, capture_output=True, text=True, timeout=120)
    return (r.stdout.strip().splitlines() or [""])[-1], r.stderr.strip()[-300:]


def harmony_lint_reads_the_reference_install(tmp):
    """lint_harmony_targets indexes the game assemblies of the install that game_paths.game_data() picks (the reference
    version's), never a fixed Steam path: Steam's install read 1.7 from 2026-12-03 and holds no RimWorldWin64_Data, so
    the lint read UNMEASURED with 838 targets unresolved (measured 2026-12-04)."""
    base, env = machine(tmp, "1.6")
    steam_game = os.path.join(base, "steamapps", "common", "RimWorld")
    with open(os.path.join(steam_game, "Version.txt"), "w") as f:
        f.write("1.7.5028 rev893\n")              # game a moved to 1.7: no RimWorldWin64_Data
    b = os.path.join(base, "instances", "b", "game")
    managed = os.path.join(b, "RimWorldWin64_Data", "Managed")
    os.makedirs(managed)
    os.makedirs(os.path.join(b, "Data", "Core"))
    open(os.path.join(managed, "Assembly-CSharp.dll"), "w").close()
    with open(os.path.join(b, "Version.txt"), "w") as f:
        f.write("1.6.4871 rev590\n")
    got, err = run("import lint_harmony_targets as M; print(os.path.dirname(M.default_dlls('/nonexistent')[0]))".replace(
        "import lint", "import os; import lint"), "lint_harmony_targets", env)
    check(os.path.normpath(got) == os.path.normpath(managed),
          "lint_harmony_targets indexes the reference (1.6) install's Managed folder, not Steam's 1.7 one (got %r; %s)"
          % (got, err))


def main():
    tmp = tempfile.mkdtemp(prefix="loader_ver_")
    for ref in ("1.6", "1.7"):
        base, env = machine(tmp, ref)
        mod = os.path.join(base, "SomeWorkshopMod")
        for v in ("1.6", "1.7"):
            os.makedirs(os.path.join(mod, v, "Defs"))
        with open(os.path.join(mod, "LoadFolders.xml"), "w") as f:
            f.write("<loadFolders><v1.6><li>/</li><li>1.6</li></v1.6><v1.7><li>/</li><li>1.7</li></v1.7></loadFolders>")
        for sub, code in ROWS.items():
            if code is None:
                code = ("import biome_preflight as M; import os; "
                        "print(','.join(sorted(os.path.basename(r) for r in M.load_folder_roots(%r) if r != %r)))" % (mod, mod))
            got, err = run(code, sub, env)
            check(got == ref, "%s reads the %s folders when the reference is %s (got %r; %s)" % (sub, ref, ref, got, err))
    harmony_lint_reads_the_reference_install(tmp)
    print(("PASS" if not FAILS else "FAIL") + " selftest_loader_version_follows_reference: %d failed" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
