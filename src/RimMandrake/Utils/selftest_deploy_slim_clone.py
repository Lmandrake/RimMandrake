#!/usr/bin/env python3
"""Selftest: deploy_custom_mods.py on a slim clone (no media on disk) brings the media back before it plans.

Why (RIMMANDRAKE_LOAD_FLOWWORKS_WALK_SAVE_ON_ARCHBIG_HE_WAITS, 2026-11-29): a detached helper's slim clone ran
`maturation.py game-repair FlowWorks`; the plan read 3530 deployed textures as files "the repo does not ship" and the
repair it offered was `--apply --prune`, which would have deleted them from the game. A slim clone is a fault of form,
so the deploy tool repairs it itself (scratch_clone.shape full) and says so.

    python3 src/RimMandrake/Utils/selftest_deploy_slim_clone.py
"""
import io
import json
import os
import subprocess
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import deploy_custom_mods as D                                  # noqa: E402
import scratch_clone as S                                       # noqa: E402

FAILS = []


def check(name, ok, detail=""):
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  -- " + detail) if detail and not ok else ""))
    if not ok:
        FAILS.append(name)


def git(repo, *a):
    subprocess.run(["git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@t", *a],
                   check=True, capture_output=True, text=True)


def make_repo(root):
    os.makedirs(os.path.join(root, "Mod", "Textures"))
    for rel, text in (("Mod/About.xml", "<x/>"), ("Mod/Textures/a.png", "PNG")):
        with open(os.path.join(root, rel), "w") as fh:
            fh.write(text)
    git(root, "init", "-q")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "seed")


def t_a_slim_clone_is_made_full_before_the_plan():
    with tempfile.TemporaryDirectory() as tmp:
        slim = os.path.join(tmp, "slim")
        make_repo(slim)
        S.shape(slim, slim=True)
        png = os.path.join(slim, "Mod", "Textures", "a.png")
        check("planted: the slim clone holds no png on disk", not os.path.exists(png))
        widen = getattr(D, "widen_slim_clone", None)
        check("deploy_custom_mods has widen_slim_clone", widen is not None)
        if widen:
            note = widen(slim)
            check("a slim clone is made full and the png is back", os.path.exists(png) and not S.is_slim(slim), str(note))
            check("the repair says what it did", bool(note) and "slim" in note, str(note))
            full = os.path.join(tmp, "full")
            make_repo(full)
            check("a full clone is left alone (no note)", widen(full) is None)

    # main() calls the repair before anything else, so no plan or --apply ever reads a slim tree.
    called = []

    class Sentinel(Exception):
        pass

    def spy(root):
        called.append(root)
        raise Sentinel()

    if hasattr(D, "widen_slim_clone"):
        real, argv, dirs = D.widen_slim_clone, sys.argv, (D._MODS, D._CONFIG)
        with tempfile.TemporaryDirectory() as g:
            D._MODS, D._CONFIG = [g], [game_config(g)]
            D.widen_slim_clone, sys.argv = spy, ["deploy_custom_mods.py"]
            try:
                D.main()
            except Sentinel:
                pass
            except SystemExit:
                pass
            finally:
                D.widen_slim_clone, sys.argv = real, argv
                D._MODS, D._CONFIG = dirs
    check("main() runs the slim repair on the repo root before it plans", called == [D.ROOT], str(called))


def game_config(g):
    p = os.path.join(g, "ModsConfig.xml")
    with open(p, "w") as fh:
        fh.write("<ModsConfigData><activeMods></activeMods></ModsConfigData>\n")
    return p


def main_in(clone, src, argv, first_existing=None):
    """main() with ROOT = clone, SRC_ROOT = src and temp game folders; every exit and error is swallowed."""
    keep = D.ROOT, D.SRC_ROOT, sys.argv, D._MODS, D._CONFIG, D.first_existing
    with tempfile.TemporaryDirectory() as g:
        D.ROOT, D.SRC_ROOT, sys.argv = clone, src, ["deploy_custom_mods.py"] + argv
        D._MODS, D._CONFIG = [g], [game_config(g)]
        if first_existing:
            D.first_existing = first_existing
        try:
            return D.main()
        except (SystemExit, Exception):     # noqa: BLE001 - the clone's shape is the reading, not the plan
            pass
        finally:
            D.ROOT, D.SRC_ROOT, sys.argv, D._MODS, D._CONFIG, D.first_existing = keep


def t_a_run_that_stops_before_the_plan_never_widens():
    """selftest_modcheck_deploy_closure.py runs main() as a parse-only probe that exits at first_existing; a refused flag
    combination exits at argparse. Neither may widen the clone (2026-12-02: the probe flipped a slim clone)."""
    with tempfile.TemporaryDirectory() as tmp:
        clone = os.path.join(tmp, "clone")
        make_repo(clone)
        S.shape(clone, slim=True)
        src = os.path.join(clone, "src")

        def probe(*a):
            sys.exit("PARSE_OK")
        main_in(clone, src, [], first_existing=probe)
        check("a parse-only probe leaves the slim clone slim", S.is_slim(clone))
        main_in(clone, src, ["--gate", "--apply"])
        check("a refused flag combination leaves the slim clone slim", S.is_slim(clone))
        with patch.object(D, "widen_slim_clone", wraps=D.widen_slim_clone) as widen:
            main_in(clone, src, [])
        check("planted reach: the same clone and source runs the media repair", widen.call_count == 1)


def t_a_gate_plan_never_widens():
    """--gate compares *.dll alone (2026-12-02: selftest_game_hold_split_install.py's --gate plans flipped a slim clone)."""
    with tempfile.TemporaryDirectory() as tmp:
        clone = os.path.join(tmp, "clone")
        make_repo(clone)
        S.shape(clone, slim=True)
        with (patch.object(D, "widen_slim_clone", wraps=D.widen_slim_clone) as widen,
              patch.object(D, "_run", wraps=D._run) as run):
            rc = main_in(clone, os.path.join(clone, "src"), ["--gate"])
        check("the gate completes planning", run.call_count == 1 and rc == 0)
        check("the gate never calls the media repair", widen.call_count == 0)
        check("a --gate plan leaves the slim clone slim", S.is_slim(clone))
        with patch.object(D, "widen_slim_clone", wraps=D.widen_slim_clone) as widen:
            main_in(clone, os.path.join(clone, "src"), [])
        check("planted reach: the same clone with a full plan runs the media repair", widen.call_count == 1)


def t_composed_gate_skips_media():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        src = root / "src"
        tier = src / D.SRC_TIERS[0]
        mod = tier / "Biome"
        files = ("About/About.xml", "Assemblies/Member.dll", "Textures/a.png", "Sounds/a.wav")
        for rel in files:
            path = mod / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("<ModMetaData><packageId>t.biome</packageId></ModMetaData>")
        Path(D.biomes_compose.manifest_path(src)).write_text(json.dumps({
            "target": "Composed", "compose_wave": 1,
            "entries": [{"key": "Biome", "source": "Biome", "wave": 1, "label": "Biome"}],
            "shell": {"source": "Shell", "assemblies": []},
            "about": {"name": "Composed", "packageId": "t.composed", "author": "test",
                      "supportedVersions": ["1.6"], "description": "test"},
        }))
        with (patch.object(D.biomes_compose, "scratch_dir", return_value=tmp),
              patch.object(D.shutil, "copy2", wraps=D.shutil.copy2) as copy):
            rc = main_in(str(root), str(src), ["--compose", "biomes", "--gate"])
        copied = [Path(call.args[0]).relative_to(mod).as_posix() for call in copy.call_args_list]
        check("composed gate finds the undeployed member DLL", rc == 1 and "Assemblies/Member.dll" in copied)
        check("composed gate copies no media", copied == ["Assemblies/Member.dll"], str(copied))


def t_a_source_outside_the_clone_never_widens_it():
    """A selftest points SRC_ROOT at a temporary repo; the clone that runs it must stay slim (2026-12-02: a Codex job
    clone on SteveDesktop went from 1.8 to 5.8 GB during its ./publish; selftest_deploy_hold.py flips a slim clone)."""
    with tempfile.TemporaryDirectory() as tmp:
        clone = os.path.join(tmp, "clone")
        make_repo(clone)
        S.shape(clone, slim=True)
        src = os.path.join(tmp, "elsewhere")
        os.makedirs(src)
        main_in(clone, src, [])
        check("a source outside the clone leaves the slim clone slim", S.is_slim(clone))
        with patch.object(D, "widen_slim_clone", wraps=D.widen_slim_clone) as widen:
            main_in(clone, os.path.join(clone, "src"), [])
        check("the clone's own source still runs the media repair", widen.call_count == 1)



def t_a_compose_run_widens_for_media_and_restores_slim():
    """biomes_compose.build copies member media from SRC_ROOT on disk, so a non-gate --compose biomes run in a slim
    clone must widen before staging and restore slim after; only --compose biomes --gate skips media and shape reads."""
    with tempfile.TemporaryDirectory() as tmp:
        # 1. --compose biomes --gate never inspects or changes the caller's sparse shape.
        root = Path(tmp, "gate_caller")
        src = root / "src"
        src.mkdir(parents=True)
        staged = Path(tmp, "staged", "Composed")
        staged.mkdir(parents=True)
        with patch.object(S, "is_slim", side_effect=AssertionError("composed gate inspected caller shape")), \
                patch.object(S, "shape", side_effect=AssertionError("composed gate changed caller shape")), \
                patch.object(D, "mod_dirs", return_value={}), patch.object(D, "load_holds", return_value=[]), \
                patch.object(D.biomes_compose, "folded_ids", return_value=[]), \
                patch.object(D.biomes_compose, "build", return_value=("Composed", str(staged), [])), \
                patch.object(D, "_run", return_value=0):
            rc = main_in(str(root), str(src), ["--compose", "biomes", "--gate"])
        check("composed --gate never inspects or changes the caller shape", rc == 0, str(rc))

        # 2. Real slim clone + real biomes_compose.build: --compose biomes plan and --apply --prune must widen so
        # member media are staged (no false drift, no deleted game textures) and then restore the clone to slim.
        clone, game = Path(tmp, "clone"), Path(tmp, "game")
        csrc = clone / "src"
        tier = csrc / D.SRC_TIERS[0]
        mod = tier / "BiomeA"
        (mod / "About").mkdir(parents=True)
        (mod / "About/About.xml").write_text("<ModMetaData><name>BiomeA</name><packageId>t.biomea</packageId></ModMetaData>")
        (mod / "Textures").mkdir()
        (mod / "Textures/rock.png").write_bytes(b"PNGDATA")
        (tier / "Shell/Assemblies").mkdir(parents=True)
        Path(D.biomes_compose.manifest_path(str(csrc))).write_text(json.dumps({
            "target": "Composed", "compose_wave": 1,
            "entries": [{"key": "BiomeA", "source": "BiomeA", "wave": 1, "label": "BiomeA"}],
            "shell": {"source": "Shell", "assemblies": []},
            "about": {"name": "Composed", "packageId": "t.composed", "author": "test",
                      "supportedVersions": ["1.6"], "description": "test"},
        }))
        git(str(clone), "init", "-q")
        git(str(clone), "add", ".")
        git(str(clone), "commit", "-qm", "seed")
        game.mkdir()
        cfg = game_config(str(game))
        with patch.multiple(D, ROOT=str(clone), SRC_ROOT=str(csrc), HOLD_FILE=str(csrc / "DEPLOY_HOLD.txt"),
                            _MODS=[str(game)], _CONFIG=[cfg]), \
                patch.object(D.biomes_compose, "scratch_dir", return_value=tmp), \
                patch.object(sys, "argv", ["deploy", "--compose", "biomes", "--apply"]):
            rc_seed = D.main()
        deployed_png = game / "Composed/Biomes/BiomeA/Textures/rock.png"
        check("seed compose deploy from full clone ships member media", rc_seed == 0 and deployed_png.exists(),
              str((rc_seed, deployed_png.exists())))

        S.shape(str(clone), slim=True)
        for argv in (["--compose", "biomes"], ["--compose", "biomes", "--apply", "--prune"]):
            with patch.multiple(D, ROOT=str(clone), SRC_ROOT=str(csrc), HOLD_FILE=str(csrc / "DEPLOY_HOLD.txt"),
                                _MODS=[str(game)], _CONFIG=[cfg]), \
                    patch.object(D.biomes_compose, "scratch_dir", return_value=tmp), \
                    patch.object(sys, "argv", ["deploy"] + argv):
                rc = D.main()
            check("slim %s sees member media with no false drift" % " ".join(argv), rc == 0, str(rc))
            check("slim %s keeps deployed member media" % " ".join(argv),
                  deployed_png.exists() and deployed_png.read_bytes() == b"PNGDATA")
            check("slim %s restores the clone to slim" % " ".join(argv),
                  S.is_slim(str(clone)) and not (mod / "Textures/rock.png").exists())

        # 3. Compose with ordinary --with sources also widens before media reads and restores the slim shape.
        staged.mkdir(parents=True, exist_ok=True)
        shape = {"slim": True}
        widened = []

        def widen(caller):
            widened.append(caller)
            shape["slim"] = False

        def restore(caller, slim):
            shape["slim"] = slim
            return caller

        def read_media(*args):
            assert not shape["slim"], "ordinary source media were read while slim"
            return 0

        with patch.object(S, "is_slim", side_effect=lambda caller: shape["slim"]), \
                patch.object(S, "shape", side_effect=restore), patch.object(D, "widen_slim_clone", side_effect=widen), \
                patch.object(D, "mod_dirs", return_value={"Extra": str(src / "Extra")}), \
                patch.object(D, "load_holds", return_value=[]), \
                patch.object(D.biomes_compose, "folded_ids", return_value=[]), \
                patch.object(D.biomes_compose, "build", return_value=("Composed", str(staged), [])), \
                patch.object(D, "_run", side_effect=read_media):
            rc = main_in(str(root), str(src), ["--compose", "biomes", "--with", "Extra"])
        check("compose with ordinary sources widens and restores the caller", rc == 0 and
              widened == [str(root)] and shape["slim"], str((rc, widened, shape)))


def t_a_deploy_command_returns_its_clone_slim():
    """Real plans/deploys need media while running, but must not leave 4 GB in every job clone."""
    cases = ([], ["--apply"], ["--pull", "ModA"], ["--mod", "Unknown"], ["--apply", "--prune"])
    for argv in cases:
        for initially_slim in (True, False):
            with tempfile.TemporaryDirectory() as tmp:
                clone, game = Path(tmp, "clone"), Path(tmp, "game")
                mod = clone / D.SRC_TIERS[0] / "ModA"
                media = mod / "Textures/a.png"
                media.parent.mkdir(parents=True)
                media.write_bytes(b"original media")
                (mod / "About").mkdir()
                (mod / "About/About.xml").write_text("<ModMetaData><packageId>test.mod</packageId></ModMetaData>")
                git(str(clone), "init", "-q")
                git(str(clone), "add", ".")
                git(str(clone), "commit", "-qm", "seed")
                import shutil
                shutil.copytree(mod, game / "ModA")
                cfg = game_config(str(game))
                if initially_slim:
                    S.shape(str(clone), slim=True)
                imported = argv == ["--pull", "ModA"]
                if imported:
                    (game / "ModA/Textures/a.png").write_bytes(b"imported media")
                with patch.multiple(D, ROOT=str(clone), SRC_ROOT=str(clone), HOLD_FILE=str(clone / "DEPLOY_HOLD.txt"),
                                    _MODS=[str(game)], _CONFIG=[cfg]), patch.object(sys, "argv", ["deploy"] + argv):
                    try:
                        if argv:
                            rc = D.main()
                        else:
                            output = io.StringIO()
                            with redirect_stdout(output):
                                rc = D.main()
                            notices = [line for line in output.getvalue().splitlines() if "was a slim clone" in line]
                            check("plan prints one widening notice only for a slim clone",
                                  len(notices) == int(initially_slim), output.getvalue())
                    except SystemExit as exc:
                        check("unknown target refuses", argv == ["--mod", "Unknown"] and bool(exc.code))
                    else:
                        check("media present during plan/apply/pull gives no false drift", rc == 0, str((argv, rc)))
                check("command restores its original shape", S.is_slim(str(clone)) == initially_slim, str(argv))
                check("game media survive pruning", (game / "ModA/Textures/a.png").read_bytes() ==
                      (b"imported media" if imported else b"original media"))
                if imported:
                    check("pull keeps imported media", media.read_bytes() == b"imported media")
                elif initially_slim:
                    check("unchanged media leave the slim worktree", not media.exists())
    # An exception after widening must also restore the original shape, without losing edits.
    with tempfile.TemporaryDirectory() as tmp:
        clone = str(Path(tmp, "clone"))
        make_repo(clone)
        S.shape(clone, slim=True)
        def broken_read():
            assert not S.is_slim(clone), "planner reached an incomplete media tree"
            Path(clone, "Mod/Textures/a.png").write_text("edited media")
            Path(clone, "Mod/Textures/new.png").write_text("new media")
            raise OSError("planted read failure")
        with patch.object(D, "mod_dirs", broken_read):
            main_in(clone, clone, [])
        check("exception restores slim shape", S.is_slim(clone))
        check("exception preserves edited media", Path(clone, "Mod/Textures/a.png").read_text() == "edited media")
        check("exception preserves untracked media", Path(clone, "Mod/Textures/new.png").read_text() == "new media")


def t_a_cut_widen_is_repaired():
    """`timeout 60 deploy_custom_mods.py` was killed while git wrote the media (2027-01-01, Guardian): the files were on
    disk, the index still said `skip`, and each later "restored to slim" left 6 GB there. One picture was cut to 0 bytes."""
    with tempfile.TemporaryDirectory() as tmp:
        origin, clone = os.path.join(tmp, "origin"), os.path.join(tmp, "clone")
        make_repo(origin)
        tex = Path(origin, "Mod/Textures")
        for name in ("cut", "empty", "edited", "longer"):
            (tex / (name + ".png")).write_text("PICTURE " + name)
        git(origin, "add", "Mod")
        git(origin, "commit", "-qm", "more", "Mod")
        subprocess.run(["git", "clone", "-q", "--no-checkout", origin, clone], check=True, capture_output=True)
        S.shape(clone, slim=True)
        git(clone, "checkout", "-q")
        tex = Path(clone, "Mod/Textures")

        def cut():
            """What the kill leaves: media on disk that the index does not know, one of them half-written."""
            tex.mkdir(exist_ok=True)
            for name, text in (("a", "PNG"), ("cut", "PICT"), ("empty", ""), ("edited", "MINE"),
                               ("longer", "PICTURE longer and mine")):
                (tex / (name + ".png")).write_text(text)
                os.utime(tex / (name + ".png"), (1e9, 1e9))
        check("planted: the slim clone holds no media", not tex.exists())
        cut()
        S.shape(clone, slim=False)
        check("a half-written picture is whole again after the widen", (tex / "cut.png").read_text() == "PICTURE cut"
              and (tex / "empty.png").read_text() == "PICTURE empty", (tex / "cut.png").read_text())
        check("an edited picture is not touched", (tex / "edited.png").read_text() == "MINE"
              and (tex / "longer.png").read_text() == "PICTURE longer and mine")
        said = S.shape(clone, slim=True)
        left = sorted(x.name for x in tex.iterdir())
        check("the restore takes every unedited picture away", left == ["edited.png", "longer.png"], str(left))
        check("the restore says what it left", "2 media file(s) stay" in said, said)


def main():
    for t in (t_a_cut_widen_is_repaired, t_a_slim_clone_is_made_full_before_the_plan, t_a_run_that_stops_before_the_plan_never_widens,
              t_a_gate_plan_never_widens, t_composed_gate_skips_media, t_a_source_outside_the_clone_never_widens_it,
              t_a_deploy_command_returns_its_clone_slim, t_a_compose_run_widens_for_media_and_restores_slim):
        try:
            t()
        except Exception as e:  # noqa: BLE001 - a test that cannot run is a FAIL
            check("%s could not run" % t.__name__, False, "%s: %s" % (type(e).__name__, e))
    print("selftest_deploy_slim_clone: %s" % ("FAIL %d" % len(FAILS) if FAILS else "PASS"))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
