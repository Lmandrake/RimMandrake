#!/usr/bin/env python3
"""A list written for a game carries that game's major.minor version, or the game throws the list away.

RimWorld resets a ModsConfig.xml whose <version> has another major.minor than the running game to Core + DLC, and writes
that reset to disk: "Mods config data is from version 1.6.4871 rev591 while we are running 1.7.5028 rev893. Resetting."
(ArchBig's first RimWorld 1.7 load, 2026-12-03 15:25 PST). write_config kept the stamp of the file it rewrote, and the
reset repair put a 1.6-stamped before-copy back first, so every tier written for the 1.7 game was reset again.
write_config now stamps the version of the game that reads the list when the major.minor differs. Temp dirs only.
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import modset_builder as mb  # noqa: E402

FAILS = []
OLD = ('<?xml version="1.0" encoding="utf-8"?>\n<ModsConfigData>\n  <version>%s</version>\n  <activeMods>\n'
       '    <li>ludeon.rimworld</li>\n  </activeMods>\n</ModsConfigData>\n')
PIDS = ["brrainz.harmony", "ludeon.rimworld", "ray1203.simplecamerasetting"]


def check(ok, msg):
    print(("ok    " if ok else "FAIL  ") + msg)
    if not ok:
        FAILS.append(msg)


def written(file_version, game_version):
    d = tempfile.mkdtemp(prefix="mb_stamp_")
    cfg = os.path.join(d, "ModsConfig.xml")
    with open(cfg, "w", encoding="utf-8") as f:
        f.write(OLD % file_version)
    keep_cfg, keep_ver = mb.CONFIG, getattr(mb, "game_version", None)
    mb.CONFIG = cfg
    mb.game_version = lambda: game_version
    try:
        mb.write_config(PIDS, cfg)
    finally:
        mb.CONFIG = keep_cfg
        if keep_ver is None:
            del mb.game_version
        else:
            mb.game_version = keep_ver
    import xml.etree.ElementTree as ET
    root = ET.parse(cfg).getroot()
    return root.findtext("version"), [li.text for li in root.find("activeMods")]


def swapped(file_version, game_version):
    """modlist_swap.swap copies a stored list (ModsConfig.MINIMAL.xml reads 1.6.4871 rev590) over the live one: the copy
    carries the version of the game that reads it, as write_config's list does (2026-12-04: Steve1 on 1.7 reset the
    1.6-stamped MINIMAL list to Core and came up with no bridge)."""
    import modlist_swap as ms
    d = tempfile.mkdtemp(prefix="ms_stamp_")
    src, live = os.path.join(d, "ModsConfig.MINIMAL.xml"), os.path.join(d, "ModsConfig.xml")
    for path, ver in ((src, file_version), (live, "1.7.5028 rev893")):
        with open(path, "w", encoding="utf-8") as f:
            f.write((OLD % ver).replace("<li>ludeon.rimworld</li>", "<li>ludeon.rimworld</li><li>%s</li>" % (
                "ray1203.simplecamerasetting" if path == src else "x.y")))
    keep = ms.LIVE, ms.STORE, getattr(mb, "game_version")
    ms.LIVE, ms.STORE = live, d
    mb.game_version = lambda: game_version
    try:
        ms.swap(src, True)
    finally:
        ms.LIVE, ms.STORE, mb.game_version = keep
    import xml.etree.ElementTree as ET
    return ET.parse(live).getroot().findtext("version")


def enabled_from_old_config():
    import xml.etree.ElementTree as ET
    from unittest.mock import patch

    import modlist_swap as ms

    with tempfile.TemporaryDirectory(prefix="ms_enable_stamp_") as d:
        live = os.path.join(d, "ModsConfig.xml")
        with open(live, "w", encoding="utf-8") as f:
            f.write(OLD % "1.6.4871 rev590")
        requested = "mandrake.rm.foo"
        with patch.multiple(ms, LIVE=live, STORE=d, FULL=os.path.join(d, "full.xml")), \
                patch.object(ms, "is_mod_folder", return_value=False), \
                patch.object(mb, "package_closure", return_value=([requested], [])), \
                patch.object(mb, "game_version", return_value="1.7.5028 rev893"):
            rc = ms.enable([requested], True)
        root = ET.parse(live).getroot()
        version = root.findtext("version")
        check(rc == 0 and requested in ms.mods(live) and version == "1.7.5028 rev893",
              "--enable --apply keeps the added mod on the next 1.7 load (exit %d, stamp %s)" % (rc, version))


def main():
    enabled_from_old_config()
    v = swapped("1.6.4871 rev590", "1.7.5028 rev893")
    check(v == "1.7.5028 rev893", "modlist_swap: a 1.6-stamped stored list swapped in for a 1.7 game reads 1.7 (%s)" % v)
    v = swapped("1.6.4871 rev590", None)
    check(v == "1.6.4871 rev590", "modlist_swap: a game version that cannot be read keeps the stored stamp (%s)" % v)
    v, mods = written("1.6.4871 rev591", "1.7.5028 rev893")
    check(v == "1.7.5028 rev893" and mods == PIDS, "a 1.6-stamped list written for a 1.7 game reads 1.7.5028 rev893 (%s)" % v)
    v, _ = written("1.6.4871 rev591", "1.6.4871 rev590")
    check(v == "1.6.4871 rev591", "the same major.minor keeps the file's own stamp, no churn (%s)" % v)
    v, _ = written("1.6.4871 rev591", None)
    check(v == "1.6.4871 rev591", "a game version that cannot be read keeps the file's stamp (%s)" % v)
    v, _ = written("1.7.5028 rev893", "1.6.4871 rev590")
    check(v == "1.6.4871 rev590", "a 1.7-stamped list written for a 1.6 game reads 1.6 (%s)" % v)
    print("%s selftest_modset_version_stamp: %d failed" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
