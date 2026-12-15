#!/usr/bin/env python3
"""A stored list whose Workshop mods lost the game's RimWorld version is not written onto the game (temp dirs only).

Promise `a-list-that-lost-the-version-is-not-written` of design/specs/2026-12-03-game-version-guard/boundary.md.
Danger: a hand `modset_builder.py --restore-full` put the 1.6-era FULL.LATEST (79 Workshop mods with no 1.7) on ArchBig
at 2026-12-15T06:37:42Z and the version alarm rang (OPS_RIMWORLD_VERSION_OFF_RESTORE_WZOJ); the owner ruled 2026-11-24
that the full list is no longer needed. Both writers of FULL.LATEST ask game_version.list_refusal first."""
import json, os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

FAILS = []


def check(ok, msg):
    print(("ok   " if ok else "FAIL ") + msg)
    if not ok:
        FAILS.append(msg)


def _write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


def world(d):
    """A 1.7 game, a Workshop of three mods (one lost 1.7, one measured working, one declaring it), and two lists."""
    ws = os.path.join(d, "steamapps", "workshop", "content", "294100")
    _write(os.path.join(d, "steamapps", "workshop", "appworkshop_294100.acf"), "x")
    game = os.path.join(d, "game")
    _write(os.path.join(game, "Version.txt"), "1.7.5028 rev893\n")
    for wsid, pid, vers in (("1", "a.lost", "1.6"), ("2", "a.fine", "1.7"), ("3", "a.measured", "1.6")):
        _write(os.path.join(ws, wsid, "About", "About.xml"), "<ModMetaData><packageId>%s</packageId><supportedVersions>"
               "<li>%s</li></supportedVersions></ModMetaData>" % (pid, vers))
    wide, small = os.path.join(d, "FULL.xml"), os.path.join(d, "small.xml")
    for p, ids in ((wide, ("a.fine", "a.lost", "a.measured")), (small, ("a.fine", "a.measured"))):
        _write(p, "<ModsConfigData><version>1.6.4871 rev590</version><activeMods>%s</activeMods></ModsConfigData>"
               % "".join("<li>%s</li>" % i for i in ids))
    return ws, game, wide, small


def t_the_decider(GV, d):
    ws, game, wide, small = world(d)
    why = GV.list_refusal(wide, "ArchBig", game, workshop=ws)
    check(bool(why) and "a.lost" in why and "a.measured" not in why and "1.7" in why and "--despite-lost" in why,
          "a list that loads a Workshop mod that lost the game's version is refused, naming the mod and the way through "
          "(%s)" % why)
    check(GV.list_refusal(small, "ArchBig", game, workshop=ws) is None,
          "a list whose Workshop mods all hold the version (or are measured working on it) is not refused")
    why = GV.list_refusal(wide, "ArchBig", game, workshop=os.path.join(d, "nowhere"))
    check(bool(why) and "could not" in why.lower(), "a Workshop that cannot be read is a refusal with its reason (%s)" % why)
    why = GV.list_refusal(os.path.join(d, "missing.xml"), "ArchBig", game, workshop=ws)
    check(bool(why) and "could not" in why.lower(), "a list that cannot be read is a refusal with its reason (%s)" % why)


def t_modset_builder_restore_full(d):
    import modset_builder as MB
    import game_version as GV
    ws, game, wide, small = world(d)
    cfg = os.path.join(d, "live", "ModsConfig.xml")
    _write(cfg, "SMALL TIER")
    keep = (MB.FULL_BACKUP, MB.CONFIG, MB.BACKUPS, GV.list_refusal_here)
    MB.FULL_BACKUP, MB.CONFIG, MB.BACKUPS = wide, cfg, os.path.join(d, "bk")
    GV.list_refusal_here = lambda config, act="write": GV.list_refusal(config, "ArchBig", game, workshop=ws, act=act)
    try:
        try:
            MB.restore_full(despite=None)
            refused = False
        except MB.RestoreRefused as e:
            refused, msg = True, str(e)
        check(refused and "a.lost" in msg and open(cfg).read() == "SMALL TIER",
              "modset_builder --restore-full refuses a full list that lost the game's version and writes nothing")
        MB.restore_full(despite="test: the owner asked for his list")
        check(open(cfg).read() == open(wide).read(), "--despite-lost writes it, the reason given")
        MB.FULL_BACKUP = small
        _write(cfg, "SMALL TIER")
        MB.restore_full(despite=None)
        check(open(cfg).read() == open(small).read(), "a full list that holds the version is written as before")
    finally:
        MB.FULL_BACKUP, MB.CONFIG, MB.BACKUPS, GV.list_refusal_here = keep


def t_modlist_swap_restore(d):
    import modlist_swap as MS
    import game_version as GV
    ws, game, wide, small = world(d)
    live = os.path.join(d, "live2", "ModsConfig.xml")
    _write(live, "<ModsConfigData><activeMods><li>a.fine</li></activeMods></ModsConfigData>")
    before = open(live).read()
    keep = (MS.FULL, MS.LIVE, GV.list_refusal_here)
    MS.FULL, MS.LIVE = wide, live
    GV.list_refusal_here = lambda config, act="write": GV.list_refusal(config, "ArchBig", game, workshop=ws, act=act)
    try:
        try:
            MS.restore(True, despite=None)
            code = None
        except SystemExit as e:
            code = e.code
        check(code not in (None, 0) and "a.lost" in str(code) and open(live).read() == before,
              "modlist_swap --restore --apply refuses a full list that lost the game's version and writes nothing (%s)"
              % code)
    finally:
        MS.FULL, MS.LIVE, GV.list_refusal_here = keep


def main():
    with tempfile.TemporaryDirectory(prefix="full_lost_") as d:
        gvf = os.path.join(d, "game_versions.json")
        _write(gvf, json.dumps({"games": {}, "workshop_measured": {"1.7": {"a.measured": "test evidence"}}}))
        setting = os.path.join(d, "setting.props")
        _write(setting, "<Project><RimWorldExpectedVersion>1.7</RimWorldExpectedVersion>"
                        "<RimWorldReferenceVersion>1.6</RimWorldReferenceVersion></Project>")
        os.environ.update(RM_GAME_VERSIONS_FILE=gvf, RM_RIMWORLD_VERSION_FILE=setting,
                          RM_GAME_VERSION_CACHE=os.path.join(d, "ws_cache.json"))
        import game_version as GV
        for fn, args in ((t_the_decider, (GV,)), (t_modset_builder_restore_full, ()), (t_modlist_swap_restore, ())):
            print("-- " + fn.__name__)
            sub = tempfile.mkdtemp(dir=d)
            try:
                fn(*args, sub)
            except Exception as e:  # noqa: BLE001 - a crash in one case is its FAIL, the others still run
                check(False, "%s raised %s: %s" % (fn.__name__, type(e).__name__, e))
    print("%s selftest_full_list_lost_refused: %d failed" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
