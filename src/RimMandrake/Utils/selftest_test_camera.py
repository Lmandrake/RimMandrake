#!/usr/bin/env python3
"""Selftest of test_camera.py and the staging points that call it, on fakes: no game, no bridge.

Page: design/specs/2026-12-07-test-camera/boundary.md (each promise a-b-c has the check t_a_b_c here). The scene library's
own promise (the-camera-goes-to-the-staged-site) is checked in selftest_scene_conversion.py, on its fake game. Owner,
2026-12-07: "May I ask that the automated tests simply point the camera where the tests are, just for my sanity"."""
import contextlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RM = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "modcheck"))
sys.path.insert(0, os.path.join(RM, "FlowWorks", "northstar"))
import test_camera as TC                            # noqa: E402

JUMP = TC.JUMP


def must(ok, what):
    if not ok:
        raise AssertionError(what)


class Recorder(object):
    """A bridge that answers every call {"success": True} (lists empty) and logs it; `jump` plants the camera's reply."""

    def __init__(self, jump="ok"):
        self.log, self.jump = [], jump

    def call(self, tool, **kw):
        self.log.append((tool, dict(kw)))
        if tool == JUMP and self.jump == "raise":
            raise RuntimeError("the bridge went away")
        if tool == JUMP and self.jump == "refuse":
            return {"success": False, "message": "no current map"}
        if tool == "jawa/list_pawns":
            return {"success": True, "pawns": [], "truncated": 0}
        if tool == "jawa/list_things":
            return {"success": True, "things": []}
        if tool == "jawa/get_roof_batch":
            return {"success": True, "roofs": []}
        return {"success": True}

    def probe(self, cmd, wait_s=20.0, answer=False):
        return {"pawns": []}            # no free colonist: validation_core.reveal returns early

    def ticks(self, n):
        self.log.append(("ticks", {"n": n}))

    def jumps(self):
        return [(i, (a["x"], a["z"])) for i, (t, a) in enumerate(self.log) if t == JUMP]


def t_a_jump_never_raises():
    """point() goes to the centre of a cell, a rect, a text or a list; a raising or refusing bridge and a site with no cell
    each give (False, a note), never an exception."""
    for where, want in (((10, 20), (10, 20)), ((10, 20, 6, 4), (13, 22)), ("Soil:10,20,6,4;Wall:30,30,0", (20, 25)),
                        ([(0, 0), (8, 8)], (4, 4)), ([(5, 5, 2, 2), "9,9"], (7, 7))):
        must(TC.centre(where) == want, "centre(%r) = %r, want %r" % (where, TC.centre(where), want))
    must(TC.centre("0,0,250,250") is None and TC.centre("0,0,0,0") is None and TC.centre(None) is None,
         "a map-wide, a zero-size or no rect gave a site")
    for how in ("raise", "refuse"):
        B = Recorder(jump=how)
        ok, note = TC.point(B.call, (10, 20))
        must(ok is False and note.startswith("camera not pointed at 10,20"), "%s: %r %r" % (how, ok, note))
    ok, note = TC.point(Recorder().call, None)
    must(ok is False and "no site cell" in note, note)
    ok, note = TC.point(Recorder().call, (10, 20, 6, 4))
    must(ok is True and note == "camera on 13,22", note)


def t_unparseable_site_is_a_note():
    B = Recorder()
    ok, note = TC.point(B.call, "9" * 5000 + ",1")
    must(ok is False and note.startswith("camera not pointed") and not B.log, note)


def t_concept_scene_aim_ignores_distant_reads():
    import concept_scenes as CS
    B = Recorder()
    S = CS._Stage(B, {}, "sc_camera_read")
    S.call("jawa/build_batch", ops="Wall:60,60", faction="player")
    S.call("jawa/list_things", rect="180,180,10,10")
    S.ticks(5)
    must([cell for _i, cell in B.jumps()] == [(60, 60)], "a distant read changed the site: %s" % B.jumps())


def t_a_prepared_site_gets_the_camera():
    """validation_core.prepare_site puts the camera on its rect after the prep; a jump that raises or is refused leaves the
    site's verdict, its rows and the scope's preconditions as they are, and writes one SITE note."""
    import validation_core as V
    site = (5, 5, 20, 10)
    B = Recorder()
    rows = []
    must(V.prepare_site(B, site, rows, "cam_site") is True and not rows, "the site was not prepared: %s" % rows)
    j = B.jumps()
    staged = [i for i, (t, _a) in enumerate(B.log) if t in ("jawa/destroy_batch", "jawa/set_terrain_batch")]
    must(len(j) == 1 and j[0][1] == (15, 10) and j[0][0] > max(staged),
         "prepare_site's jumps %s (want one, to 15,10, after the last staging call %s)" % (j, max(staged)))
    for how in ("raise", "refuse"):
        del V.SITE_NOTES[:]
        rows = []
        with V.scope("camera_%s" % how):
            ok = V.prepare_site(V.Guarded(Recorder(jump=how)), site, rows, "cam_%s" % how)
            pending = V.PRE.pending()
        notes = [n for n in V.SITE_NOTES if n["id"] == "cam_%s_camera" % how]
        must(ok is True and not rows and not pending, "a jump that %ss changed the site: ok %r rows %s pending %s" % (how, ok, rows, pending))
        must(len(notes) == 1 and "camera not pointed" in notes[0]["detail"], "a jump that %ss left notes %s" % (how, V.SITE_NOTES))


def t_a_concept_scene_aims_before_its_clock():
    """FlowWorks concept_scenes._Stage puts the camera on the cells it staged before the first clock, once; again after a
    load (on the cells staged after it, else the same site); again when the site moves; never over a scene's own framing;
    and a jump that raises leaves the scene's rows as they are."""
    import concept_scenes as CS
    B = Recorder()
    S = CS._Stage(B, {}, "sc_camera")
    S.reload = S.after_load(lambda: B.log.append(("rimworld/load_game_ready", {})))
    S.call("jawa/build_batch", ops="Wall:60,60;Wall:70,64,0", faction="player")
    S.call("jawa/flowworks_pulse", count=1, x=0, z=0, w=0, h=0)        # no site: a zero rect
    S.call("jawa/destroy_batch", rects="0,0,250,250", categories="All")   # no site: map-wide
    S.ticks(10)
    S.ticks(10)
    j = B.jumps()
    first_tick = next(i for i, (t, _a) in enumerate(B.log) if t == "ticks")
    must(len(j) == 1 and j[0][1] == (65, 62) and j[0][0] < first_tick, "before the clock: %s (first tick %d)" % (j, first_tick))
    S.reload()
    S.ticks(5)
    must([c for _i, c in B.jumps()] == [(65, 62), (65, 62)], "after a reload with nothing staged: %s" % B.jumps())
    S.call("jawa/spawn_pawn", kindDef="Colonist", x=120, z=120, faction="player", count=1)
    S.call("jawa/spawn_pawn", kindDef="Colonist", x=122, z=121, faction="player", count=1)
    S.ticks(5)
    must(B.jumps()[-1][1] == (121, 121) and len(B.jumps()) == 3, "the site moved: %s" % B.jumps())
    S.call("rimworld/frame_cell_rect", x=10, z=10, width=5, height=5)
    S.call("jawa/spawn_pawn", kindDef="Colonist", x=200, z=200, faction="player", count=1)
    S.ticks(5)
    must(len(B.jumps()) == 3, "the courtesy moved a camera the scene framed itself: %s" % B.jumps())
    must(len(S.r.get("camera") or []) == 3, "the receipt's camera notes: %s" % S.r.get("camera"))
    B = Recorder(jump="raise")
    S = CS._Stage(B, {}, "sc_camera_raise")
    S.call("jawa/build_batch", ops="Wall:60,60", faction="player")
    S.ticks(10)
    S.row("sc_camera_row", True, "read")
    must(S.done()["status"] == "PASS" and (S.r.get("camera") or [""])[0].startswith("camera not pointed"),
         "a raising jump: %s %s" % (S.r["status"], S.r.get("camera")))


def t_a_modcheck_chain_gets_the_camera_on_its_anchor():
    """modcheck runner.run_suite puts the camera on the anchor before each live chain's body, once per chain, and never for
    an offline chain; a jump that raises leaves the chain's verdicts as they are."""
    import runner
    from suite import Suite, PASS
    from selftest import _fake_session

    def play(jump):
        s = Suite("CameraT")
        seen = {}

        @s.chain("live_x")
        def live_x(t):
            seen["live_x"] = len(B.log)
            with t.component("c_live", beyond_toggle=True):
                pass

        @s.chain("off_x", offline=True)
        def off_x(t):
            seen["off_x"] = len(B.log)
            with t.component("c_off", beyond_toggle=True):
                pass
        B = Recorder(jump=jump)
        sess = _fake_session()
        sess.call = B.call
        with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
            res = runner.run_suite(s, sess, anchor=(57, 61))
        verdicts = sorted((c["name"], c["verdict"]) for ch in res["chains"] for c in ch["components"])
        notes = [r["call"] for ch in res["chains"] if ch["name"] == "live_x"
                 for r in ch["setup_records"] if str(r["call"]).startswith("camera ")]
        return B, seen, verdicts, notes
    B, seen, verdicts, notes = play("ok")
    must(notes == ["camera on 57,61"], "live chain camera notes: %r" % notes)
    j = B.jumps()
    must(len(j) == 1 and j[0][1] == (57, 61) and j[0][0] < seen["live_x"], "the live chain's jump: %s (body at %s)" % (j, seen))
    must(verdicts == [("c_live", PASS), ("c_off", PASS)], "verdicts %s" % verdicts)
    _B, _seen, raised, notes = play("raise")
    must(len(notes) == 1 and notes[0].startswith("camera not pointed at 57,61"),
         "live chain notes on a raising jump: %r" % notes)
    must(raised == verdicts, "a raising jump changed the verdicts: %s, want %s" % (raised, verdicts))


def main():
    checks = [t_a_jump_never_raises, t_unparseable_site_is_a_note, t_concept_scene_aim_ignores_distant_reads, t_a_prepared_site_gets_the_camera, t_a_concept_scene_aims_before_its_clock,
              t_a_modcheck_chain_gets_the_camera_on_its_anchor]
    good = 0
    for t in checks:
        try:
            t()
            good += 1
            print("ok    " + t.__name__)
        except Exception as e:  # noqa: BLE001 - a check that dies is a failure with its cause, never a skip
            print("FAIL  %s: %s: %s" % (t.__name__, type(e).__name__, str(e)[:400]))
    print("test camera: %d of %d checks passed" % (good, len(checks)))
    return 0 if good == len(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
