#!/usr/bin/env python3
"""Offline selftest for sync_mod_state.py. Uses temp dirs and stubbed process checks."""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sync_mod_state as sms  # noqa: E402

FAILS = []
PASSED = 0


def check(name, cond, detail=""):
    global PASSED
    if cond:
        PASSED += 1
        print("  ok   %s" % name)
    else:
        FAILS.append(name)
        print("  FAIL %s%s" % (name, (": " + detail) if detail else ""))


@contextlib.contextmanager
def patched_env(root: Path, running=False):
    saved = (sms.LOCALLOW, sms.MODSCONFIG, sms.LASTPLAYED, sms.SAVES,
             sms.VERSION_TXT, sms.MOD_ROOTS, sms.game_is_running, sys.argv)
    cfg = root / "Config"
    cfg.mkdir(parents=True, exist_ok=True)
    saves = root / "Saves"
    saves.mkdir(parents=True, exist_ok=True)
    mods = root / "Mods"
    mods.mkdir(parents=True, exist_ok=True)
    sms.LOCALLOW = str(root)
    sms.MODSCONFIG = str(cfg / "ModsConfig.xml")
    sms.LASTPLAYED = str(cfg / "LastPlayedVersion.txt")
    sms.SAVES = str(saves)
    sms.VERSION_TXT = str(root / "Version.txt")
    sms.MOD_ROOTS = [str(mods)]
    sms.game_is_running = lambda: running
    try:
        yield cfg, saves, mods
    finally:
        (sms.LOCALLOW, sms.MODSCONFIG, sms.LASTPLAYED, sms.SAVES,
         sms.VERSION_TXT, sms.MOD_ROOTS, sms.game_is_running, sys.argv) = saved


def run_cli(args):
    sys.argv = ["sync_mod_state.py"] + list(args)
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            rc = sms.main()
    except SystemExit as e:
        rc = e.code if isinstance(e.code, int) else 1
        if isinstance(e.code, str):
            buf.write(e.code + "\n")
    except Exception as e:
        rc = -1
        buf.write("%s: %s\n" % (type(e).__name__, e))
    return rc, buf.getvalue()


def write_mod(mods_dir: Path, folder: str, pid: str, name: str, steam_id: str = ""):
    about = mods_dir / folder / "About"
    about.mkdir(parents=True, exist_ok=True)
    sid_xml = "<steamAppId>%s</steamAppId>" % steam_id if steam_id else ""
    (about / "About.xml").write_text(
        "<ModMetaData><modDependencies><li><packageId>dep.other</packageId></li></modDependencies>"
        "<packageId>%s</packageId><name>%s</name>%s</ModMetaData>\n" % (pid, name, sid_xml),
        encoding="utf-8",
    )


def main():
    # 1. game_is_running() distinguishes non-zero exit from "not running"
    orig_run = sms.subprocess.run
    original_detector = sms.game_is_running
    try:
        def _fake(rc, out):
            return lambda *a, **kw: subprocess.CompletedProcess(a[0], rc, stdout=out, stderr="")

        sms.subprocess.run = _fake(1, "")
        got = sms.game_is_running()
        check("game_is_running returns None on non-zero tasklist rc",
              got is None, "got %r" % (got,))

        sms.subprocess.run = _fake(0, "RimWorldWin64.exe  1234 Console\n")
        check("game_is_running returns True when RimWorldWin64.exe is listed",
              sms.game_is_running() is True)

        sms.subprocess.run = _fake(0, "RimWorld.exe  5678 Console\n")
        check("game_is_running returns True when RimWorld 1.7 is listed",
              sms.game_is_running() is True)
        with tempfile.TemporaryDirectory() as tmp:
            with patched_env(Path(tmp)):
                # Exercise the real detector through --apply, before any file reads.
                sms.game_is_running = original_detector
                rc, out = run_cli(["--apply", "--saves", "none"])
                check("apply refuses a RimWorld 1.7 process before writing files",
                      rc != 0 and "RimWorld is RUNNING" in out, "rc=%s out=%r" % (rc, out))

        sms.subprocess.run = _fake(0, "explorer.exe  999 Console\n")
        check("game_is_running returns False when rc=0 and RimWorldWin64.exe absent",
              sms.game_is_running() is False)

        def _boom(*_a, **_kw):
            raise FileNotFoundError("no tasklist.exe")

        sms.subprocess.run = _boom
        check("game_is_running returns None when tasklist.exe raises OSError",
              sms.game_is_running() is None)
    finally:
        sms.subprocess.run = orig_run

    # 2. --apply succeeds when LastPlayedVersion.txt does not exist yet
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        with patched_env(root, running=False) as (cfg, _saves, mods):
            (root / "Version.txt").write_text("1.6.4871 rev591\n", encoding="utf-8")
            write_mod(mods, "Core", "ludeon.rimworld", "Core")
            (cfg / "ModsConfig.xml").write_text(
                "<ModsConfigData><version>1.6.4871 rev591</version>"
                "<activeMods><li>ludeon.rimworld</li></activeMods></ModsConfigData>\n",
                encoding="utf-8",
            )
            rc, out = run_cli(["--apply", "--saves", "none"])
            lp = cfg / "LastPlayedVersion.txt"
            check("apply creates missing LastPlayedVersion.txt without crashing",
                  rc == 0 and lp.exists() and lp.read_text(encoding="utf-8") == "1.6.4871",
                  "rc=%s out=%r" % (rc, out))

    # 3. dry-run leaves files untouched; --apply splices <meta> byte-exact, escapes &, and is idempotent
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        with patched_env(root, running=False) as (cfg, saves, mods):
            (root / "Version.txt").write_text("1.6.4871 rev590\n", encoding="utf-8")
            dd = root / "DefDump"
            dd.mkdir()
            (dd / "manifest.json").write_text(json.dumps({"gameVersion": "1.6.4871 rev591"}), encoding="utf-8")
            write_mod(mods, "Core", "ludeon.rimworld", "Core")
            write_mod(mods, "AmpMod", "acme.amp", "Rocks &amp; Sand", steam_id="42")
            mc_text = (
                "<ModsConfigData>\r\n"
                "\t<version>1.6.4871 rev590</version>\r\n"
                "\t<activeMods>\r\n\t\t<li>ludeon.rimworld</li>\r\n\t\t<li>acme.amp</li>\r\n\t</activeMods>\r\n"
                "</ModsConfigData>\r\n"
            )
            (cfg / "ModsConfig.xml").write_text(mc_text, encoding="utf-8")
            (cfg / "LastPlayedVersion.txt").write_text("1.6.4870", encoding="utf-8")
            tail_bytes = b"\r\n\t<game><raw>\xff\xfeopaque-tail</raw></game>\r\n</savegame>\r\n"
            save_bytes = (
                b"<?xml version=\"1.0\" encoding=\"utf-8\"?>\r\n<savegame>\r\n\t<meta>\r\n"
                b"\t\t<gameVersion>1.6.4871 rev590</gameVersion>\r\n"
                b"\t\t<modIds>\r\n\t\t\t<li>ludeon.rimworld</li>\r\n\t\t</modIds>\r\n"
                b"\t\t<modSteamIds>\r\n\t\t\t<li>0</li>\r\n\t\t</modSteamIds>\r\n"
                b"\t\t<modNames>\r\n\t\t\t<li>Core</li>\r\n\t\t</modNames>\r\n"
                b"\t</meta>" + tail_bytes
            )
            save_path = saves / "Colony1.rws"
            save_path.write_bytes(save_bytes)

            config_paths = [cfg / "ModsConfig.xml", cfg / "LastPlayedVersion.txt"]
            config_before = {path: path.read_bytes() for path in config_paths}
            rc_dry, _ = run_cli([])
            for path, original in config_before.items():
                check("dry-run leaves %s bytes unchanged" % path.name,
                      path.read_bytes() == original)
            check("dry-run leaves save bytes unchanged",
                  rc_dry == 0 and save_path.read_bytes() == save_bytes)

            rc_apply, out_apply = run_cli(["--apply", "--saves", "Colony1", "Colony1.rws"])
            after = save_path.read_bytes()
            check("duplicate save selectors preserve the original backup",
                  Path(str(save_path) + sms.BACKUP_SUFFIX).read_bytes() == save_bytes)
            check("apply prefers runtime rev591, escapes &, preserves tail bytes",
                  rc_apply == 0
                  and b"<gameVersion>1.6.4871 rev591</gameVersion>" in after
                  and b"<li>Rocks &amp; Sand</li>" in after
                  and b"<li>42</li>" in after
                  and after.endswith(tail_bytes),
                  "rc=%s out=%r" % (rc_apply, out_apply))

            rc_idem, out_idem = run_cli([])
            check("re-plan after apply reports nothing to do",
                  rc_idem == 0 and "Nothing to do" in out_idem, out_idem)

    # 4. --apply refuses to downgrade a higher rev already in a save
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        with patched_env(root, running=False) as (cfg, saves, mods):
            (root / "Version.txt").write_text("1.6.4871 rev590\n", encoding="utf-8")
            write_mod(mods, "Core", "ludeon.rimworld", "Core")
            (cfg / "ModsConfig.xml").write_text(
                "<ModsConfigData><version>1.6.4871 rev590</version>"
                "<activeMods><li>ludeon.rimworld</li></activeMods></ModsConfigData>\n",
                encoding="utf-8",
            )
            (cfg / "LastPlayedVersion.txt").write_text("1.6.4871", encoding="utf-8")
            save_path = saves / "Newer.rws"
            orig = (
                b"<savegame><meta><gameVersion>1.6.4871 rev591</gameVersion>"
                b"<modIds><li>ludeon.rimworld</li></modIds>"
                b"<modSteamIds><li>0</li></modSteamIds>"
                b"<modNames><li>Core</li></modNames></meta></savegame>"
            )
            save_path.write_bytes(orig)
            rc_down, out_down = run_cli(["--apply"])
            check("apply refuses rev downgrade and leaves save untouched",
                  rc_down != 0 and "REFUSING" in out_down and save_path.read_bytes() == orig,
                  "rc=%s out=%r" % (rc_down, out_down))

    # 5. refuses while RimWorld is running unless --force-running
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        with patched_env(root, running=True):
            rc_run, out_run = run_cli(["--saves", "none"])
            check("refuses while RimWorld is running",
                  rc_run != 0 and "RUNNING" in out_run, "rc=%s out=%r" % (rc_run, out_run))

    print("\n%s: %d passed, %d failed" % ("FAIL" if FAILS else "PASS", PASSED, len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
