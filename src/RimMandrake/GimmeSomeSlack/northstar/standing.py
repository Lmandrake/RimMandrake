"""standing.py -- a Gimme Some Slack live scene on its standing saved map (the Conductor's night order of 2026-12-14, his words:
"we need to really, seriously move to saved maps that are tightly controlled for testing purposes for all future tests").

A scene that has a standing save does not build its site at each run: it LOADS `GSS_STAND_<scene>` (the calm site with the
scene's stage built on it once, quiet, storyteller off) and reads that the map holds the stage its keeper contract names
(design/concepts/GimmeSomeSlack/version/keeper_contracts.json, the one list of what each scene stages), then acts and reads.

    GSS_STANDING=use   (or --standing)        load GSS_STAND_<scene>; a save that is missing or does not hold its stage is
                                               UNMEASURED/SITE by name, never a silent rebuild
    GSS_STANDING=make  (or --make-standing)   build the stage on the map in hand (load the calm site first), frame the
                                               camera on the scene, save GSS_STAND_<scene>; then act and read as usual
    unset                                      the old path: build on the map in hand

The stage function is the scene's own build (scene_rows / validation_aerial), so `make` and the old path build the same thing.
Tests: selftest_gss_standing.py (a fake bridge: use skips the build, a save without its stage is UNMEASURED, make saves after the
build, the contracts name every standing scene).
"""
import json
import os

PREFIX = "GSS_STAND_"
HERE = os.path.dirname(os.path.abspath(__file__))
CONTRACTS = os.path.join(HERE, "..", "..", "..", "..", "design", "concepts", "GimmeSomeSlack", "version", "keeper_contracts.json")
USE, MAKE = "use", "make"


class NotStanding(Exception):
    """The standing save is missing or does not hold its stage: the scene reads UNMEASURED/SITE and stops."""


SETTLE_TICKS = 251


def mode():
    m = (os.environ.get("GSS_STANDING") or "").strip().lower()
    return m if m in (USE, MAKE) else ""


def contract(scene):
    with open(CONTRACTS, encoding="utf-8") as f:
        doc = json.load(f)
    c = (doc.get("scenes") or {}).get(scene)
    if not c:
        raise KeyError("no keeper contract for scene %r in %s" % (scene, CONTRACTS))
    return c


def missing(B, scene):
    """-> [what the current map lacks of the scene's stage], read by jawa/list_things inside the contract's rect."""
    c = contract(scene)
    x, z, w, h = c["rect"]
    out = []
    for s in c.get("stages") or []:
        want = s.get("count", 1)
        r = B.call("jawa/list_things", defName=s["def"], rect="%d,%d,%d,%d" % (x, z, w, h), limit=want + 200)
        got = len(r.get("things") or []) if r.get("success", True) else None
        if got is None or got < want:
            out.append("%s x%d: %s in %s" % (s["def"], want, "unread" if got is None else got, c["rect"]))
    return out


def _save_stamp(path):
    try:
        st = os.stat(path)
    except FileNotFoundError:
        return None
    return st.st_ino, st.st_mtime_ns, st.st_size


def begin(B, V, rows, scene, stage, m=None):
    """Run the scene's stage, or load its standing save in place of it. -> "built", "loaded" or "made".
    Raises NotStanding after writing the STANDING_<scene> row when the standing save cannot stand in for the build."""
    m = mode() if m is None else m
    name = PREFIX + scene
    if m == USE:
        r = B.call("rimworld/load_game_ready", saveName=name)
        if r.get("success") is False:
            V.row(rows, "STANDING_" + scene, "UNMEASURED", "SITE", {"save": name, "load": str(r)[:300]})
            raise NotStanding(name)
        lack = missing(B, scene)
        if lack:
            V.row(rows, "STANDING_" + scene, "UNMEASURED", "SITE", {"save": name, "missing": lack})
            raise NotStanding(name)
        # one aerial sweep: RM_MapComponent_Aerial rebuilds its shock-floor, fallen-wire and liquid caches from the loaded
        # things only on its 250-tick sweep or a grid change, so a read before it sees an empty cache (SF1_live_floor_sparks
        # read liveCells 0 of 4 twice at 2 ticks, 2026-12-15 ArchBig); a built scene gets the same from contactsDirty
        B.ticks(SETTLE_TICKS)
        return "loaded"
    stage()
    if m == MAKE:
        x, z, w, h = contract(scene)["rect"]
        B.call("rimworld/frame_cell_rect", x=x, z=z, width=w, height=h, paddingCells=1)
        lack = missing(B, scene)
        if lack:
            V.row(rows, "STANDING_" + scene, "FAIL", "HARNESS", {"save": name, "missing_after_build": lack,
                                                                  "why": "the contract names what the stage does not build"})
            raise NotStanding(name)
        path = os.path.join(V.SAVES, name + ".rws")
        previous = _save_stamp(path)
        reply = B.call("rimworld/save_game", saveName=name)
        refused = reply.get("success") is False
        current = _save_stamp(path) if not refused and V._wait_saved(name) else None
        if current is None or current == previous:
            V.row(rows, "STANDING_" + scene, "UNMEASURED", "HARNESS",
                  {"save": name, "why": "save refused" if refused else "no new or updated save file"})
            raise NotStanding(name)
        return "made"
    return "built"


def stand(B, V, rows, scene, stage, m=None):
    """begin(), with a NotStanding turned into False (its row is written): `if not stand(...): return`."""
    try:
        return begin(B, V, rows, scene, stage, m)
    except NotStanding:
        return False
