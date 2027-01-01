#!/usr/bin/env python3
"""selftest_flight_frames - the flapping-bird judge (flight_frames.py) on hand-made series. No game, no picture.

RIMMANDRAKE_BUILD_FLIGHT_PROBES_STATE_AND_FRAME_NO_PICTURES and RIMMANDRAKE_CLASSIFY_FLIGHT_FRAME_GAPS_OFF_CAMERA. Ten
checks:
  1. a full flight passes (the series is read through the track names that scene_cond.flight() records);
  2. a skipped state fails;
  3. a flip-book that repeats one frame fails;
  4. a frame held for the wrong number of ticks fails;
  5. a landing that keeps a flying picture fails;
  6. a bird still in the air at the limit is not judged (and does not spoil another bird's pass);
  7. "no bird took off" is an allowed miss;
  8. the asset audit names a missing texture;
  9. an unavailable frame read is not a wrong frame (the probe's `unbound`: the body node was not built, off camera);
 10. a flight whose frames were never seen for one whole loop is not judged.
Checks 2 to 5 and 8 are planted faults: each must be seen red. The hold pattern below is written out by hand from the
game's code (frame 0 for 1 tick, each middle frame for tpf ticks, the last frame for 3*tpf-1), not computed by the
module under test. Exit 0 all pass, 1 a failure.

    python3 src/RimMandrake/Utils/selftest_flight_frames.py
"""
import copy
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import flight_frames as F  # noqa: E402
import scene_cond  # noqa: E402

FAILS = []
PREFIX = "Things/Pawn/Animal/Chicken/Chicken_Flying_"
CHICKEN = {"prefix": PREFIX, "frames": 8, "tpf": 2}
# one loop of the Chicken fly animation (8 frames, 2 ticks a frame, 18 ticks), anim tick 0..17
LOOP_TPF2 = [0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 7, 7, 7]
# the same 8 frames at 3 ticks a frame (27 ticks): what a wrong tpf would show
LOOP_TPF3 = [0] + [1] * 3 + [2] * 3 + [3] * 3 + [4] * 3 + [5] * 3 + [6] * 3 + [7] * 8


def check(ok, what, detail=""):
    print("%s %s%s" % ("ok  " if ok else "FAIL", what, (": " + str(detail)) if detail and not ok else ""))
    if not ok:
        FAILS.append(what)


def row(tick, state, lerp=0, anim="", start=-99999, graphic="", texpath="", facing="east"):
    return {"tick": tick, "state": state, "lerp": lerp, "height": 0.0 if state == "Grounded" else 0.5, "anim": anim, "start": start, "graphic": graphic,
            "texpath": texpath, "facing": facing}


def flight(t0=100, ground_before=5, flying=60, ground_after=4, loop=LOOP_TPF2, anim="ChickenFlyEast", prefix=PREFIX):
    """A whole natural flight: Grounded, TakingOff lerp 0..49, Flying, Landing lerp 0..49, Grounded."""
    rows, t = [], t0
    for _ in range(ground_before):
        rows.append(row(t, "Grounded"))
        t += 1
    start = t
    plan = [("TakingOff", i) for i in range(50)] + [("Flying", 0)] * flying + [("Landing", i) for i in range(50)]
    for state, lerp in plan + [("Grounded", 0)]:        # the first Grounded row still carries the animation
        i = loop[(t - start) % len(loop)]
        rows.append(row(t, state, lerp, anim, start, "%s_%d" % (anim, i), "%s%d_east" % (prefix, i + 1)))
        t += 1
    for _ in range(ground_after - 1):
        rows.append(row(t, "Grounded"))
        t += 1
    return rows


def codes(v):
    return sorted({f["code"] for f in v["faults"]})


def t_a_full_flight_passes():
    """a full flight passes, read through the names that c.flight() records (male and female prefixes)"""
    good = flight()
    tracks = scene_cond.flight("thing:Chicken101")
    names = [t.name for t in tracks]
    frames = [(r["tick"], {t.name: {"st": "ok", "v": r[f]} for t, f in zip(tracks, F.FIELDS)}, {}) for r in good]
    probes_ok = all(isinstance(t, scene_cond.ProbeTrack) and t.probe["pawn"] == "Chicken101" for t in tracks) \
        and sorted(t.probe["p"] for t in tracks) == sorted(F.PROBE_OF[f] for f in F.FIELDS + F.CONTEXT) \
        and {(t.probe["p"], t.probe.get("f")) for t in tracks} >= {("pawn.pos", "x"), ("pawn.pos", "z"),
                                                                 ("pawn.anim.in_view", None)}
    v1 = F.judge_bird(F.series_from_frames(frames, "Chicken101"), CHICKEN)
    fem_prefix = "Things/Pawn/Animal/Chicken/Chicken_f_Flying_"
    dimorphic = dict(CHICKEN, female=fem_prefix)
    vf = F.judge_bird(flight(anim="ChickenFlyFem", prefix=fem_prefix), dimorphic)
    mixed = flight(anim="ChickenFlyFem", prefix=fem_prefix)
    for r in mixed:
        if r["state"] == "Flying":
            r["texpath"] = r["texpath"].replace(fem_prefix, PREFIX)
    vm = F.judge_bird(mixed, dimorphic)
    check(probes_ok and len(set(names)) == len(F.FIELDS) + len(F.CONTEXT) and v1["verdict"] == F.PASS and F.outcome({"b": v1}) == "SUCCESS"
          and vf["verdict"] == F.PASS and vm["verdict"] == F.FAIL and "TEXPATH" in codes(vm),
          "a full flight passes", (names, v1["verdict"], vf["verdict"], vf["faults"][:2], codes(vm)))


def t_a_skipped_state_fails():
    """a skipped state fails: the bird drops from Flying straight to Grounded (Landing never happens)"""
    s2 = flight()
    for r in s2:
        if r["state"] == "Landing":
            r["state"], r["lerp"] = "Flying", 0
    v2 = F.judge_bird(s2, CHICKEN)
    check(v2["verdict"] == F.FAIL and "STATE_SKIP" in codes(v2) and F.outcome({"b": v2}) == "MOD FAILURE",
          "a skipped state fails", (v2["verdict"], codes(v2)))


def t_a_flip_book_that_repeats_one_frame_fails():
    """a flip-book that repeats one frame fails (the animation shows frame 0 on every tick)"""
    s3 = flight()
    for r in s3:
        if r["anim"]:
            r["graphic"], r["texpath"] = r["anim"] + "_0", PREFIX + "1_east"
    v3 = F.judge_bird(s3, CHICKEN)
    check(v3["verdict"] == F.FAIL and "FROZEN" in codes(v3), "a flip-book that repeats one frame fails", codes(v3))


def t_a_frame_held_for_the_wrong_number_of_ticks_fails():
    """a frame held for the wrong number of ticks fails (3 ticks a frame where the def says 2); every frame is shown"""
    s4 = flight(loop=LOOP_TPF3)
    v4 = F.judge_bird(s4, CHICKEN)
    check(v4["verdict"] == F.FAIL and "FRAME" in codes(v4) and "FROZEN" not in codes(v4),
          "a frame held for the wrong number of ticks fails", codes(v4))


def t_a_landing_that_keeps_a_flying_picture_fails():
    """a landing that keeps a flying picture fails (the animation is never cleared on the ground)"""
    s5 = flight()
    last_air = max(i for i, r in enumerate(s5) if r["anim"])
    for r in s5[last_air + 1:]:
        r.update(anim=s5[last_air]["anim"], start=s5[last_air]["start"], graphic=s5[last_air]["graphic"],
                 texpath=s5[last_air]["texpath"])
    v5 = F.judge_bird(s5, CHICKEN)
    check(v5["verdict"] == F.FAIL and "LANDED_FLYING" in codes(v5), "a landing that keeps a flying picture fails", codes(v5))


    late = flight()
    first_grounded = max(i for i, r in enumerate(late) if r["anim"])
    late[first_grounded + 2].update(graphic=late[first_grounded]["graphic"],
                                    texpath=late[first_grounded]["texpath"])
    verdict = F.judge_bird(late, CHICKEN)
    check(verdict["verdict"] == F.FAIL and "LANDED_FLYING" in codes(verdict),
          "a flying picture that returns on the third grounded tick fails", verdict)


def t_a_bird_still_in_the_air_at_the_limit_is_not_judged():
    """a bird still in the air at the limit is not judged, and is no miss: alone, the run has no reading; beside a
    bird that passed, the run is a SUCCESS"""
    s6 = [r for r in flight() if r["tick"] < 100 + 5 + 50 + 30]
    v6 = F.judge_bird(s6, CHICKEN)
    check(v6["verdict"] == F.NOT_JUDGED and not v6["faults"] and F.outcome({"a": v6}) == "COULD NOT LOOK"
          and F.outcome({"a": v6, "b": F.judge_bird(flight(), CHICKEN)}) == "SUCCESS", "a bird still in the air at the limit is not judged",
          (v6["verdict"], v6.get("flights")))


def t_no_bird_took_off_is_an_allowed_miss():
    """"no bird took off" is an allowed miss; zero ticks or zero birds is COULD NOT LOOK, never RANDOM MISS"""
    s7 = [row(t, "Grounded") for t in range(100, 400)]
    v7 = F.judge_bird(s7, CHICKEN)
    ve = F.judge_bird([], CHICKEN)
    with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as tf:
        empty_trace = tf.name
    try:
        cli_no_path = F.main(["judge"])
        cli_no_pawns = F.main(["judge", empty_trace])
        cli_bad_spec = F.main(["judge", empty_trace, "RM_Skiralim"])
    finally:
        os.unlink(empty_trace)
    check(v7["verdict"] == F.NO_FLIGHT and F.outcome({"a": v7, "b": copy.deepcopy(v7)}) == "RANDOM MISS"
          and ve["verdict"] == F.NOT_JUDGED and F.outcome({"a": ve}) == "COULD NOT LOOK"
          and F.outcome({}) == "COULD NOT LOOK"
          and cli_no_path == 2 and cli_no_pawns == 2 and cli_bad_spec == 2,
          "\"no bird took off\" is an allowed miss",
          (v7["verdict"], ve["verdict"], F.outcome({}), cli_no_path, cli_no_pawns, cli_bad_spec))


def t_a_second_coat_flies_in_its_own_frames():
    """a flier in a second coat passes in that coat's own frames (RM_CoatFlight.cs), a flight that changes coat in the air
    or flies in an unlisted coat fails, and kind_of reads the coats of a real flyer of ours"""
    coat = "Things/Pawn/Animal/Chicken/ChickenVariant_Flying_"
    two = dict(CHICKEN, coats=[coat])
    own = F.judge_bird(flight(anim="ChickenFlyEast_Coat0", prefix=coat), two)
    first = F.judge_bird(flight(), two)
    unlisted = F.judge_bird(flight(anim="ChickenFlyEast_Coat0", prefix=coat), CHICKEN)
    rows = flight(anim="ChickenFlyEast_Coat0", prefix=coat)
    for r in rows:
        if r["state"] == "Flying":
            r["texpath"] = r["texpath"].replace(coat, PREFIX)
    changed = F.judge_bird(rows, two)
    real = F.kind_of("RSW_Shyrack") or {}
    check(own["verdict"] == F.PASS and first["verdict"] == F.PASS
          and changed["verdict"] == F.FAIL and "TEXPATH" in codes(changed)
          and unlisted["verdict"] == F.FAIL and "TEXPATH" in codes(unlisted)
          and real.get("coats") == ["swanimals/Shyrack/ShyrackVariant_Flying_"],
          "a second coat flies in its own frames",
          (own["faults"][:1], first["faults"][:1], codes(changed), codes(unlisted), real.get("coats")))


def t_the_asset_audit_names_a_missing_texture():
    """the asset audit names a missing texture (planted, male and female sets), passes the full set, and passes a real flyer of ours"""
    with tempfile.TemporaryDirectory() as tmp:
        kind = {"prefix": "Things/Pawn/Animal/RM_Test/RM_Test_Flying_",
                "female": "Things/Pawn/Animal/RM_Test/RM_Test_f_Flying_", "frames": 4, "tpf": 3}
        for prefix in (kind["prefix"], kind["female"]):
            for i in range(1, 5):
                for d in ("east", "north", "south"):
                    p = os.path.join(tmp, "%s%d_%s.png" % (prefix, i, d))
                    os.makedirs(os.path.dirname(p), exist_ok=True)
                    open(p, "wb").close()
        full = F.audit(kind, [tmp])
        os.remove(os.path.join(tmp, kind["prefix"] + "3_north.png"))
        os.remove(os.path.join(tmp, kind["female"] + "2_south.png"))
        miss = F.audit(kind, [tmp])
    sparse_miss = _audit_in_a_clone_without_pictures(kind)
    real = F.kind_of("RM_Skiralim")
    real_miss = F.audit(real, F.textures_roots(real["mod"])) if real else ["RM_Skiralim not found"]
    want = ["Things/Pawn/Animal/RM_Test/RM_Test_Flying_3_north.png",
            "Things/Pawn/Animal/RM_Test/RM_Test_f_Flying_2_south.png"]
    check(full == [] and miss == want and sparse_miss == want and real_miss == [],
          "the asset audit names a missing texture", (full, miss, sparse_miss, real_miss))


def _audit_in_a_clone_without_pictures(kind):
    """A helper's pool clone is a slim checkout: every committed PNG is skip-worktree, not on disk
    (scratch_clone.py --slim). A committed frame is no missing frame there; a frame never committed still is."""
    import subprocess
    with tempfile.TemporaryDirectory() as repo:
        def git(*a):
            subprocess.run(["git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@t"] + list(a),
                           check=True, capture_output=True)
        git("init", "-q")
        tex = os.path.join(repo, "Mod", "Textures")
        for prefix, skip in ((kind["prefix"], (3, "north")), (kind.get("female"), (2, "south"))):
            if not prefix:
                continue
            for i in range(1, kind["frames"] + 1):
                for d in ("east", "north", "south"):
                    if (i, d) == skip:
                        continue
                    p = os.path.join(tex, "%s%d_%s.png" % (prefix, i, d))
                    os.makedirs(os.path.dirname(p), exist_ok=True)
                    open(p, "wb").close()
        open(os.path.join(repo, "a.txt"), "w").close()
        git("add", ".")
        git("commit", "-q", "-m", "t")
        git("sparse-checkout", "set", "--no-cone", "/*", "!*.png")
        return F.audit(kind, F.textures_roots(os.path.join(repo, "Mod")))


def _off_camera(rows, ticks, st="unbound"):
    """Frame reads as the probe gives them for a pawn that was not drawn (off camera): status `unbound`, no value.
    st="ok" plants the old probe's blank strings instead, which are a wrong frame."""
    frames = []
    for r in rows:
        values = {F.track_name("Bird1", f): {"st": "ok", "v": r[f]} for f in F.FIELDS}
        values[F.track_name("Bird1", "in_view")] = {"st": "ok", "v": r["tick"] not in ticks}
        if r["tick"] in ticks:
            for f in ("graphic", "texpath"):
                values[F.track_name("Bird1", f)] = {"st": st, "v": "" if st == "ok" else None}
        frames.append((r["tick"], values, {}))
    return F.series_from_frames(frames, "Bird1")


def t_an_unavailable_frame_read_is_not_a_wrong_frame():
    """an unavailable frame read is not a wrong frame: frames off camera for 15 of each 18 ticks of one loop, and for
    a long stretch, judge PASS on the frames that were seen; the same ticks as blank ok strings are FRAME"""
    good = flight(flying=120)
    t0 = min(r["tick"] for r in good if r["anim"])
    # one whole loop sees only its last frame (anim ticks 15..17): a judge that counts unseen ticks reads FROZEN
    dark = set(range(t0 + 36, t0 + 36 + 15)) | set(range(t0 + 100, t0 + 160))
    v = F.judge_bird(_off_camera(good, dark), CHICKEN)
    fl = v["flights"][0]
    blank = F.judge_bird(_off_camera(good, dark, st="ok"), CHICKEN)
    check(v["verdict"] == F.PASS and not v["faults"] and fl.get("frames_unavailable") == len(dark)
          and fl.get("frames_unavailable_in_view") == 0
          and blank["verdict"] == F.FAIL and "FRAME" in codes(blank),
          "an unavailable frame read is not a wrong frame", (v["verdict"], codes(v), fl, codes(blank)))


def t_a_flight_never_seen_for_one_loop_is_not_judged():
    """a flight whose frames were never seen for one whole loop is not judged (COULD NOT LOOK), and a state fault in
    that flight still fails it"""
    good = flight()
    air = {r["tick"] for r in good if r["anim"]}
    v = F.judge_bird(_off_camera(good, air), CHICKEN)
    gappy = {t for t in air if t % 10}                  # never 18 seen ticks in a row
    vg = F.judge_bird(_off_camera(good, gappy), CHICKEN)
    wrong = copy.deepcopy(good)
    seen = next(r for r in wrong if r["state"] == "Flying")
    seen["graphic"] = "WrongFrame"
    vw = F.judge_bird(_off_camera(wrong, air - {seen["tick"]}), CHICKEN)
    check(vw["verdict"] == F.FAIL and "FRAME" in codes(vw),
          "one wrong visible frame fails even without a whole visible loop", vw)
    skip = flight()
    for r in skip:
        if r["state"] == "Landing":
            r["state"], r["lerp"] = "Flying", 0
    vs = F.judge_bird(_off_camera(skip, air), CHICKEN)
    check(v["verdict"] == F.NOT_JUDGED and F.outcome({"b": v}) == "COULD NOT LOOK"
          and vg["verdict"] == F.NOT_JUDGED and vs["verdict"] == F.FAIL and "STATE_SKIP" in codes(vs),
          "a flight never seen for one whole loop is not judged", (v["verdict"], v["flights"], vg["verdict"], codes(vs)))


def main():
    t_a_full_flight_passes()
    t_a_second_coat_flies_in_its_own_frames()
    t_a_skipped_state_fails()
    t_a_flip_book_that_repeats_one_frame_fails()
    t_a_frame_held_for_the_wrong_number_of_ticks_fails()
    t_a_landing_that_keeps_a_flying_picture_fails()
    t_a_bird_still_in_the_air_at_the_limit_is_not_judged()
    t_no_bird_took_off_is_an_allowed_miss()
    t_the_asset_audit_names_a_missing_texture()
    t_an_unavailable_frame_read_is_not_a_wrong_frame()
    t_a_flight_never_seen_for_one_loop_is_not_judged()
    print("flight frames selftest: %s" % ("FAIL %d" % len(FAILS) if FAILS else "11 checks passed"))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
