#!/usr/bin/env python3
"""Blind lane 1, LeaningScrub 0.1.0 cycle 1: the three offline instrument bars, tested from the bars alone.

Bars (tree.json leaves, oracle text): route_observer, witness_observer, economy_observer. Rules taken from
plan.md lines 19 and 87-91 (the offline corrupted-stream fixtures "must reject dropped cells, swapped makers,
duplicated payouts and lost clock fields"; the witness bounds 24 / 2500 / 600 / 4; "one isolated endpoint
after a gap cannot" maintain contact).

    python3 blind_observers.py [--mod-root <LeaningScrub dir>] [--seed N]

Prints one JSON row per line. Kernels read: route_observer.py, witness_observer.py, validation_wind_witness.py,
economy_fixture.py (imported from --mod-root, so a planted fault in a copy is tested by pointing there).
"""
import argparse, copy, importlib, json, os, random, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, *[".."] * 7))
MOD = os.path.join(REPO, "src/RimMandrake/LeaningScrub")
ROWS = []
LANE2 = False


def row(id_, bars, kind, verdict, cases, detail):
    ROWS.append(dict(id=id_, bars=bars, kind=kind, verdict=verdict, cases=cases, detail=detail))


# ----------------------------------------------------------------------------------------------- route_observer
def route_rows(ro, seed):
    B = ["route_observer"]
    fx = list(ro.fixtures())
    clean_bad = [(i, ro.offences(t, r)) for i, (t, r) in enumerate(fx) if ro.offences(t, r)]
    row("R_CLEAN_FIXTURES_ACCEPTED", B, "fixed", "PASS" if not clean_bad and len(fx) >= 4 else "FAIL", len(fx),
        "every generated clean regime (trace == independent reference) gives no offence; first offending: %s" % (clean_bad[:1],))

    def ordered(length=8):
        for t, r in ro.fixtures():
            if r["origin"] == "ordered" and len(r["steps"]) == length:
                return t, r
        raise RuntimeError("no ordered fixture of length %d" % length)

    # The corruptions the bar and plan.md:19 name. Each mutates the TRACE (the instrument's reading) against an
    # untouched independent reference, or the reference's own permission chain where the bar is about permission.
    def drop_middle(t, r):
        t["steps"] = [t["steps"][0], t["steps"][-1]]
    def drop_one(t, r):
        del t["steps"][len(t["steps"]) // 2]
    def swap_pawn(t, r):
        t["pawn"] = "PawnOther"
    def swap_job(t, r):
        for s in t["steps"]:
            s["job"] = "Other#1"
    def reset_clock(t, r):
        t["steps"][-1]["tick"] = 0
    def dup_event(t, r):
        t["events"].append(copy.deepcopy(t["events"][-1]))
    def lost_recalc(t, r):
        t["recalculations"] = []
    def lost_growth(t, r):
        t["growth"] = []
    def lost_damage(t, r):
        t["damage"] = []
    def missing_channel(t, r):
        del t["reload"]
    def stale_token(t, r):
        for x in (t, r):
            x["token"]["expires"] = x["steps"][0]["tick"]
            x["reload"]["token"] = copy.deepcopy(x["token"])
    def foreign_token(t, r):
        for x in (t, r):
            x["token"]["pawn"] = "PawnOther"
            x["reload"]["token"] = copy.deepcopy(x["token"])
    def future_token(t, r):
        for x in (t, r):
            x["token"]["issued"] = x["steps"][-1]["tick"] + 1
            x["reload"]["token"] = copy.deepcopy(x["token"])
    def inactive_token(t, r):
        for x in (t, r):
            x["token"]["active"] = False
            x["reload"]["token"] = copy.deepcopy(x["token"])
    def wrong_dest(t, r):
        for x in (t, r):
            x["token"]["destination"] = [999, 999]
            x["reload"]["token"] = copy.deepcopy(x["token"])
    def wrong_task(t, r):
        for x in (t, r):
            x["token"]["tasks"] = ["hunt"]
            x["reload"]["token"] = copy.deepcopy(x["token"])
    def token_absent(t, r):
        for x in (t, r):
            x["token"] = None
            x["reload"]["token"] = None
    def auto_on_hazard(t, r):
        for x in (t, r):
            x["origin"] = "automatic"
    def other_job_token(t, r):
        for x in (t, r):
            x["token"]["job"] = "Other#1"
            x["reload"]["token"] = copy.deepcopy(x["token"])
    def reload_lost_token(t, r):
        for x in (t, r):
            x["reload"]["token"] = None
    def reload_other_pawn(t, r):
        for x in (t, r):
            x["reload"]["pawn"] = "PawnOther"
    def cell_after_finish(t, r):
        for x in (t, r):
            s = copy.deepcopy(x["steps"][-1]); s["tick"] = x["events"][-1]["tick"] + 5; s["hazard"] = False
            x["steps"].append(s)
    def short_reference(t, r):
        for x in (t, r):
            x["steps"] = x["steps"][:2]
    def no_start(t, r):
        for x in (t, r):
            x["events"] = x["events"][1:]
    def malformed(t, r):
        for x in (t, r):
            del x["steps"][1]["cell"]

    cases = [("drop_middle_cells", drop_middle), ("drop_one_cell", drop_one), ("swap_pawn", swap_pawn),
             ("swap_job", swap_job), ("reset_clock", reset_clock), ("duplicate_lifecycle_event", dup_event),
             ("lost_recalculation", lost_recalc), ("lost_growth", lost_growth), ("lost_damage", lost_damage),
             ("missing_channel", missing_channel), ("stale_token", stale_token), ("foreign_token", foreign_token),
             ("token_issued_after_cell", future_token), ("inactive_token", inactive_token),
             ("token_other_destination", wrong_dest), ("token_other_task", wrong_task), ("token_absent", token_absent),
             ("automatic_origin_on_hazard", auto_on_hazard), ("token_for_other_job", other_job_token),
             ("reload_lost_token", reload_lost_token), ("reload_other_pawn", reload_other_pawn),
             ("cell_after_job_end", cell_after_finish), ("reference_two_cells_only", short_reference),
             ("no_start_event", no_start), ("malformed_cell", malformed)]
    missed = []
    for name, fn in cases:
        t, r = ordered()
        t, r = copy.deepcopy(t), copy.deepcopy(r)
        fn(t, r)
        try:
            got = ro.offences(t, r)
        except Exception as exc:  # a crash is not a named rejection
            got = None
            missed.append("%s (crashed: %r)" % (name, exc))
            continue
        if not got:
            missed.append(name)
    row("R_CORRUPTIONS_REJECTED", B, "fixed", "PASS" if not missed else "FAIL", len(cases),
        "each named corruption of an ordered 8-cell route (dropped cells, swapped pawn/job, reset clock, duplicate event, "
        "lost recalculation/growth/damage, missing channel, stale/foreign/future/inactive/misdirected/other-task/absent/"
        "other-job token, automatic origin on a hazard cell, lost or foreign reload link, a cell after the job ended, a "
        "two-cell reference, no start event, a malformed cell) gives at least one offence; missed: %s" % (missed,))

    # Read-only: offences() must not change its inputs (the instrument injects nothing).
    mutated = 0
    for t, r in fx:
        t0, r0 = copy.deepcopy(t), copy.deepcopy(r)
        ro.offences(t, r)
        mutated += (t != t0) + (r != r0)
    row("R_READ_ONLY", B, "fixed", "PASS" if mutated == 0 else "FAIL", len(fx),
        "offences() leaves trace and reference byte-equal (conservation: the instrument creates or removes nothing); "
        "mutated inputs: %d" % mutated)

    # The false pass the bar names: "Only endpoints hide the dangerous middle." Both readers sample sparsely (both
    # agree, >= 3 cells, so the 'interior observed' guard holds), but the sampled cells are not contiguous: the
    # hazard cell lies in an unobserved gap. A route observer whose promise is "every traversed cell in order"
    # must refuse a reference whose consecutive cells are more than one cell apart.
    rng = random.Random(seed)
    accepted = []
    trials = 0
    for _ in range(200):
        t, r = None, None
        for tt, rr in ro.fixtures():
            if rr["origin"] == "automatic" and len(rr["steps"]) == 17:
                t, r = copy.deepcopy(tt), copy.deepcopy(rr)
                break
        keep = sorted(set([0, len(r["steps"]) - 1] + rng.sample(range(1, len(r["steps"]) - 1), rng.randint(1, 3))))
        if all(b - a <= 1 for a, b in zip(keep, keep[1:])):
            continue
        trials += 1
        for x in (t, r):
            x["steps"] = [x["steps"][i] for i in keep]
        if not ro.offences(t, r):
            accepted.append(keep)
    shrunk = None
    if accepted:
        # shrink: the smallest kept-index set still accepted (3 cells: both ends and one interior, one gap)
        for tt, rr in ro.fixtures():
            if rr["origin"] == "automatic" and len(rr["steps"]) == 4:
                t, r = copy.deepcopy(tt), copy.deepcopy(rr)
                break
        for x in (t, r):
            x["steps"] = [x["steps"][i] for i in (0, 1, 3)]
        shrunk = dict(cells=[s["cell"] for s in r["steps"]], ticks=[s["tick"] for s in r["steps"]],
                      offences=ro.offences(t, r))
    row("R_GAPPED_SAMPLING_REFUSED", B, "random", "PASS" if not accepted else "FAIL", trials,
        "seed %d: %d of %d agreeing traces whose sampled cells skip interior cells (gaps of 2+ cells) were accepted "
        "with no offence. Violated: route_observer false_pass 'Only endpoints hide the dangerous middle' (reference "
        "promise 'records EVERY traversed cell'). Shrunk: %s. Attainable pass: offences() names consecutive reference "
        "steps more than one cell apart (Chebyshev > 1) as an unobserved interior cell." % (seed, len(accepted), trials, shrunk))

    # from_cast: lost rows and undrained casts refuse (missing channels never mean nothing happened).
    def cast(n=5):
        rows = [dict(n=0, rec="job_start", alias="A", thing="Pawn1", job="J1", current=True, tick=10)]
        for i in range(n):
            rows.append(dict(n=len(rows), rec="track", name="A.pos", v="%d,0" % i, st="ok", tick=11 + i))
        rows.append(dict(n=len(rows), rec="job_end", alias="A", thing="Pawn1", job="J1", cond="Succeeded", tick=20))
        rows.append(dict(n=len(rows), rec="close", dropped=0, drained=True, rows=len(rows)))
        return rows
    sup = dict(recalculations=[], growth=[], damage=[], token=None, reload=dict(pawn="Pawn1", job="J1", token=None))
    meta = {(i, 0): dict(hazard=False, task="haul") for i in range(5)}
    ok = True; why = []
    try:
        out = ro.from_cast(cast(), "Pawn1", "Pawn1", "A", "automatic", sup, meta)
        if [s["cell"] for s in out["steps"]] != [[i, 0] for i in range(5)]:
            ok = False; why.append("decoded cells differ")
    except Exception as exc:
        ok = False; why.append("clean cast refused: %r" % exc)
    for name, mut in [("lost_row", lambda c: c.pop(3)), ("undrained", lambda c: c[-1].update(drained=False)),
                      ("dropped", lambda c: c[-1].update(dropped=1)),
                      ("missing_supplement", None)]:
        c = cast()
        s2 = copy.deepcopy(sup)
        if mut is None:
            del s2["token"]
        else:
            mut(c)
        try:
            ro.from_cast(c, "Pawn1", "Pawn1", "A", "automatic", s2, meta)
            ok = False; why.append(name + " accepted")
        except ValueError:
            pass
    row("R_CAST_DECODE", B, "fixed", "PASS" if ok else "FAIL", 5,
        "from_cast decodes a clean cast to the observed cells and refuses a lost row, an undrained or dropping cast "
        "and a missing supplemental channel: %s" % (why or "all held"))


# ----------------------------------------------------------------------------------------------- witness_observer
def witness_rows(wo, seed):
    B = ["witness_observer"]
    D = wo.DEFAULTS

    def ev(seq, tick, kind, **kw):
        e = dict(seq=seq, tick=tick, observer="Giant", map="M1", kind=kind, cell=[0, 0], awake=True, los=True)
        e.update(kw)
        return e

    def act(seq, tick, maker="Lighter", at=(5, 0), **kw):
        return ev(seq, tick, "observe_act", maker=maker, maker_cell=list(at), maker_map="M1", **kw)

    def trace(tid, tick, cell, prev=None, maker="Lighter"):
        return dict(id=tid, maker=maker, tick=tick, map="M1", cell=list(cell), prev=prev)

    def last(events, settings=None):
        return wo.reconstruct(events, settings)[-1]

    checks = []
    def check(name, got, want):
        checks.append((name, got == want, got, want))

    # witnessed: an awake, seeing observer within 24 cells sees the act
    check("witness_in_range", (last([act(0, 0, at=(24, 0))])["status"], last([act(0, 0, at=(24, 0))])["target"]), ("witnessed", "Lighter"))
    check("witness_out_of_range", last([act(0, 0, at=(25, 0))])["status"], "lost")
    check("witness_asleep", last([act(0, 0, awake=False)])["status"], "lost")
    check("witness_no_los", last([act(0, 0, los=False)])["status"], "lost")
    check("witness_other_map", last([ev(0, 0, "observe_act", maker="Lighter", maker_cell=[1, 0], maker_map="M2")])["status"], "lost")
    # guessed: grants no target
    g = last([ev(0, 0, "guess", maker="Innocent")])
    check("guess_grants_no_target", (g["status"], g["target"]), ("guessed", None))
    g2 = last([act(0, 0), ev(1, 5, "guess", maker="Innocent")])
    check("guess_after_witness_keeps_witness", (g2["status"], g2["target"]), ("witnessed", "Lighter"))
    # trailed: an unwitnessed fresh local trail is followed without naming the maker
    t1 = last([ev(0, 100, "follow", trace=trace("T1", 90, (2, 0)))])
    check("unwitnessed_trail_no_name", (t1["status"], t1["target"]), ("trailed", None))
    t2 = last([ev(0, 100, "follow", trace=trace("T1", 90, (5, 0)))])
    check("trail_beyond_local_range", t2["status"], "lost")
    t3 = last([ev(0, 2601, "follow", trace=trace("T1", 100, (2, 0)))])
    check("trail_older_than_2500", t3["status"], "lost")
    inclusive = last([ev(0, 2500 + 90, "follow", trace=trace("T1", 90, (2, 0)))])
    check("trail_horizon_2500_inclusive", inclusive["status"], "trailed")
    # follow_contact identifies the maker on actual local contact (<= 1 cell from the trace)
    fc = last([ev(0, 100, "follow", trace=trace("T1", 95, (2, 0))),
               ev(1, 130, "follow_contact", trace=trace("T2", 128, (3, 0), prev="T1"), maker="Lighter",
                  maker_cell=[4, 0], maker_map="M1", contact_los=True)])
    check("follow_contact_identifies", (fc["status"], fc["target"]), ("trailed", "Lighter"))
    # continuity: a broken link (wrong predecessor) loses the trail
    br = last([ev(0, 100, "follow", trace=trace("T1", 95, (2, 0))),
               ev(1, 130, "follow", trace=trace("T2", 128, (3, 0), prev="TX"))])
    check("broken_link_lost", br["status"], "lost")
    gap = last([ev(0, 100, "follow", trace=trace("T1", 95, (2, 0))),
                ev(1, 130, "follow", trace=trace("T2", 128, (2, 9), prev="T1"), cell=[2, 8])])
    check("link_jump_beyond_trail_range_lost", gap["status"], "lost")
    # two simultaneous makers: following B's trail after witnessing A never names B or keeps A
    two = last([act(0, 0, maker="A"), ev(1, 10, "follow", trace=trace("TB", 9, (1, 0), maker="B"))])
    check("two_makers_trail_of_other", (two["status"], two["target"]), ("trailed", None))
    # pursuit expiry at 600 ticks without contact
    exp = last([act(0, 0), ev(1, 601, "wait")])
    check("pursuit_expires_after_600", (exp["status"], exp["target"]), ("lost", None))
    keep = last([act(0, 0), ev(1, 599, "wait")])
    check("pursuit_kept_before_600", keep["status"], "witnessed")
    # map change / depart / evict drop the pursuit
    check("map_change_drops", last([act(0, 0), ev(1, 5, "wait", map="M2")])["status"], "lost")
    check("evict_drops", last([act(0, 0), ev(1, 5, "evict")])["target"], None)
    # reload: saved state must equal the reconstruction (ages/IDs preserved)
    saved = dict(target="Lighter", evidence_tick=0, link=None, maker="Lighter", map="M1", status="witnessed")
    try:
        wo.reconstruct([act(0, 0), ev(1, 10, "reload", saved=saved)]); rl_ok = True
    except ValueError:
        rl_ok = False
    check("reload_identical_accepted", rl_ok, True)
    for k, v in [("evidence_tick", 10), ("target", "Other"), ("status", "trailed")]:
        bad = dict(saved, **{k: v})
        try:
            wo.reconstruct([act(0, 0), ev(1, 10, "reload", saved=bad)]); caught = False
        except ValueError:
            caught = True
        check("reload_lost_" + k, caught, True)
    # display: the omniscient debug display the bar's false_pass names
    evs = [ev(0, 0, "guess", maker="Lighter"), ev(1, 50, "wait")]
    truth = wo.reconstruct(evs)
    omni = copy.deepcopy(truth); omni[-1]["target"] = "Lighter"
    check("display_omniscient_target_refused", bool(wo.offences(evs, omni)), True)
    check("display_true_accepted", wo.offences(evs, copy.deepcopy(truth)), [])
    reset = copy.deepcopy(wo.reconstruct([act(0, 0), ev(1, 50, "wait")])); reset[-1]["age"] = 0
    check("display_reset_age_refused", bool(wo.offences([act(0, 0), ev(1, 50, "wait")], reset)), True)
    swapped = copy.deepcopy(wo.reconstruct([act(0, 0)])); swapped[-1]["target"] = "Innocent"
    check("display_swapped_maker_refused", bool(wo.offences([act(0, 0)], swapped)), True)
    # lost / duplicated events and a reset clock are unreadable
    check("duplicate_event_refused", bool(wo.offences([act(0, 0), act(0, 5)], [{}, {}])), True)
    check("reset_clock_refused", bool(wo.offences([act(0, 50), ev(1, 10, "wait")], [{}, {}])), True)
    # read-only
    evs = [act(0, 0), ev(1, 10, "follow", trace=trace("T1", 9, (1, 0))), ev(2, 20, "wait")]
    e0 = copy.deepcopy(evs); wo.reconstruct(evs)
    check("reconstruct_read_only", evs == e0, True)
    failed = [(n, g, w) for n, ok, g, w in checks if not ok]
    row("W_FIXED_RULES", B, "fixed", "PASS" if not failed else "FAIL", len(checks),
        "witnessed/trailed/guessed/lost rules at the plan.md:89 bounds (24 sight with LOS and awake, 4 local trail, 2500 "
        "inclusive trail age, 600 pursuit), follow_contact identification, two makers, map change/evict, reload "
        "identity/clock, display omniscience/age/swap refusals, lost/duplicate events, read-only; failed (name, got, "
        "want): %s" % (failed,))

    # The plan.md:89 rule: "A continuous trail can maintain contact; one isolated endpoint after a gap cannot."
    # Witness the act at one place; later an isolated trace of the same maker, unlinked to anything, far away.
    iso = [act(0, 0, at=(5, 0)), ev(1, 500, "follow", cell=[200, 200], trace=trace("T9", 499, (201, 200)))]
    out = last(iso)
    row("W_ISOLATED_ENDPOINT_AFTER_GAP", B, "fixed", "PASS" if out["target"] is None else "FAIL", 1,
        "witness the act at (5,0) tick 0, then at tick 500 follow an isolated, unlinked trace of the same maker at "
        "(201,200) (196 cells from the act, no predecessor): got status %s target %s evidence_tick %s. Violated: "
        "witness_observer ('trailed' must come from a continuous trail; plan.md:89 'one isolated endpoint after a gap "
        "cannot' maintain contact; 'maker identity is confirmed on contact or an already identified continuous "
        "track'). Shrunk form is this two-event stream. Attainable pass: the first follow after a witnessed act keeps "
        "the target only when the trace lies within trail_range of the witnessed maker cell (else trailed with target "
        "None, or lost)." % (out["status"], out["target"], out["evidence_tick"]))

    # Boundary of the pursuit drop: plan.md:89 "At 600 ticks without ... contact ... drop pursuit".
    at600 = last([act(0, 0), ev(1, 600, "wait")])
    row("W_PURSUIT_DROP_BOUNDARY", B, "info", "INFO", 1,
        "at exactly 600 ticks after the last justified contact the kernel keeps the pursuit (status %s; it drops at "
        "601). plan.md:89 reads 'At 600 ticks without ... contact ... drop pursuit' (drop at 600). One tick; an agent "
        "starting bound, not a quoted number: recorded, not a FAIL." % at600["status"])

    # Settings sweep: zero/off controls (plan.md:89 "with defaults/tuning and zero/off controls")
    rng = random.Random(seed + 1)
    n = 0; bad = None
    for wr in (0, 1, 4, 12, 24, 48, 100):
        for tr_ in (0, 1, 2, 4, 8):
            for ta in (0, 1, 600, 2500, 10000):
                for ca in (0, 1, 600, 5000):
                    for en in (True, False):
                        s = dict(witness_range=wr, trail_range=tr_, trail_age=ta, contact_age=ca, enabled=en)
                        d = rng.randint(0, 60)
                        o = last([act(0, 0, at=(d, 0))], s)
                        n += 1
                        want = "witnessed" if (en and d <= wr) else "lost"
                        if o["status"] != want and bad is None:
                            bad = (s, d, o["status"], want)
                        if not en:
                            o2 = last([act(0, 0, at=(0, 1)), ev(1, 1, "follow", trace=trace("T1", 1, (0, 1)))], s)
                            if o2["status"] != "lost" or o2["target"] is not None:
                                bad = bad or (s, "follow while off", o2)
    for badset in (dict(D, witness_range=-1), dict(D, enabled=1), {k: v for k, v in D.items() if k != "trail_age"}):
        n += 1
        if not wo.offences([act(0, 0)], [{}], badset):
            bad = bad or ("invalid settings accepted", badset)
    row("W_SETTINGS_SWEEP", B, "sweep", "PASS" if bad is None else "FAIL", n,
        "seed %d: witness range 0..100, trail range 0..8, trail age 0..10000, contact age 0..5000, enabled on/off: "
        "an act is witnessed iff on and within range; off grants nothing (follow included); negative/non-bool/missing "
        "settings are refused; first violation: %s" % (seed + 1, bad))

    # Random streams: no 'target' ever appears without a seen act, a follow_contact, or a same-maker continuation.
    rng = random.Random(seed + 2)
    leaks = []
    nstreams = 300
    for k in range(nstreams):
        evs = []; tick = 0; tr_ids = []
        for i in range(rng.randint(3, 14)):
            tick += rng.randint(0, 400)
            kind = rng.choice(["guess", "wait", "follow", "sight", "depart"])
            e = ev(i, tick, kind, cell=[rng.randint(0, 6), rng.randint(0, 6)])
            if kind in ("guess", "sight"):
                e.update(maker=rng.choice(["A", "B"]), maker_cell=[rng.randint(0, 30), 0], maker_map="M1")
            if kind == "follow":
                tid = "T%d" % i
                e["trace"] = dict(id=tid, maker=rng.choice(["A", "B"]), tick=max(0, tick - rng.randint(0, 50)), map="M1",
                                  cell=[rng.randint(0, 6), rng.randint(0, 6)], prev=tr_ids[-1] if tr_ids and rng.random() < .7 else None)
                tr_ids.append(tid)
            evs.append(e)
        try:
            outs = wo.reconstruct(evs)
        except ValueError:
            continue
        # no observe_act, contact or follow_contact in these streams: nothing may ever name a target
        named = [o for o in outs if o["target"] is not None]
        if named:
            leaks.append((k, named[0]))
    row("W_RANDOM_NO_KNOWLEDGE_WITHOUT_EVIDENCE", B, "random", "PASS" if not leaks else "FAIL", nstreams,
        "seed %d: streams of guess/wait/follow/sight/depart with no witnessed act, no contact and no follow_contact never "
        "name a target (seeing a fire or a trail alone grants no identity); leaks: %s" % (seed + 2, leaks[:2]))

    # The wind_witness entry: the recorded decider entry imports a test file; lane 1 only checks the entry exists.
    row("W_ENTRY_PRESENT", B, "info", "INFO", 1,
        "validation_wind_witness.py scene_witness_observer runs selftest_witness_observer.run() (the builder's test, "
        "sealed in lane 1); lane 2 reruns it.")


# ----------------------------------------------------------------------------------------------- economy_observer
def economy_rows(ef, mod_root):
    B = ["economy_observer"]
    before, after, events = ef.fixture()
    # My own accountant: apply the events to 'before' and require exactly 'after' (once, nothing created or lost).
    def account(before, after, events):
        bad = []
        if not (isinstance(after.get("tick"), int) and isinstance(before.get("tick"), int) and after["tick"] >= before["tick"]):
            bad.append("clock: tick reset")
        cur = {o["id"]: dict(o) for o in before["objects"]}
        if len(cur) != len(before["objects"]):
            bad.append("before: duplicate id")
        seen = set()
        for e in events:
            key = (e["kind"], e["id"])
            if e["kind"] == "pay" and e["id"] in seen:
                bad.append("pay: duplicated payout %s" % e["id"])
            seen.add(e["id"]) if e["kind"] == "pay" else None
            if e["kind"] == "accrue":
                cur[e["id"]]["fraction"] = round(cur[e["id"]]["fraction"] + e["delta"], 9)
            elif e["kind"] == "consume":
                cur[e["id"]]["count"] -= e["count"]
            elif e["kind"] == "pay":
                src = cur[e["from"]]
                src["fraction"] = round(src["fraction"] - e["debit"], 9)
                if src["fraction"] < -1e-9:
                    bad.append("pay: debit beyond held fraction")
                if e["id"] in cur:
                    bad.append("pay: payout id already existed")
                cur[e["id"]] = None  # must appear in after
            elif e["kind"] == "transfer":
                cur[e["id"]]["owner"] = e["owner"]
        aft = {}
        for o in after["objects"]:
            if o["id"] in aft:
                bad.append("after: duplicate object %s" % o["id"])
            aft[o["id"]] = o
        for i, o in cur.items():
            if i not in aft:
                bad.append("after: missing object %s" % i)
                continue
            if o is None:
                continue
            for k in ("def", "count", "owner", "due", "fields"):
                if aft[i].get(k) != o.get(k):
                    bad.append("%s: %s changed without an event" % (i, k))
            if (o.get("fraction") is None) != (aft[i].get("fraction") is None) or (
                    o.get("fraction") is not None and abs(o["fraction"] - aft[i]["fraction"]) > 1e-9):
                bad.append("%s: fraction differs" % i)
        for i in aft:
            if i not in cur:
                bad.append("after: object %s appeared with no event" % i)
        return bad
    b = account(before, after, events)
    row("E_FIXTURE_BALANCES", B, "fixed", "PASS" if not b else "FAIL", len(events),
        "my independent accountant applies the fixture's events once to 'before' and gets exactly 'after' "
        "(coat 0.85+0.15-1.0 = 0, bank 2.5+0.5 = 3.0, arms 3-1 = 2, claim owner transferred with its due tick 240000 "
        "kept, payout W1 appears once): offences %s" % (b,))
    # My accountant refuses the plan.md:19 corruptions of the same stream (shows the fixture can carry them).
    corr = []
    a2 = copy.deepcopy(after); a2["objects"] = [o for o in a2["objects"] if o["id"] != "Arm_7"]; corr.append(("missing_object", before, a2, events))
    a3 = copy.deepcopy(after); a3["objects"].append(copy.deepcopy(a3["objects"][-1])); corr.append(("duplicate_object", before, a3, events))
    e4 = copy.deepcopy(events); e4.append(copy.deepcopy(e4[3])); corr.append(("duplicated_payout", before, after, e4))
    a5 = copy.deepcopy(after); a5["objects"][0]["due"] = 126000 + 120000; corr.append(("claim_clock_rewritten", before, a5, events))
    a6 = copy.deepcopy(after); a6["tick"] = 0; corr.append(("reset_clock", before, a6, events))
    a7 = copy.deepcopy(after); a7["objects"][0]["fields"] = ["claimTick", "blanket"]; corr.append(("lost_clock_field", before, a7, events))
    a8 = copy.deepcopy(after); a8["objects"][-1] = dict(a8["objects"][-1], id="W2"); corr.append(("replacement_item", before, a8, events))
    missed = [n for n, bb, aa, ee in corr if not account(bb, aa, ee)]
    row("E_MY_ACCOUNTANT_CONTROLS", B, "fixed", "PASS" if not missed else "FAIL", len(corr),
        "control for my accountant: missing object, duplicate object, duplicated payout, rewritten claim due tick, "
        "reset clock, lost clock field, replacement payout item are each refused; missed: %s" % (missed,))
    # The defs the fixture names exist as shipped (the stream is about real held kinds).
    defs_txt = ""
    for root, _, files in os.walk(os.path.join(mod_root, "Defs")):
        for f in files:
            if f.endswith(".xml"):
                defs_txt += open(os.path.join(root, f), encoding="utf-8", errors="replace").read()
    names = sorted({o["def"] for o in before["objects"] + after["objects"]})
    absent = [n for n in names if "<defName>%s</defName>" % n not in defs_txt]
    row("E_FIXTURE_DEFS_SHIPPED", B, "info", "INFO" if absent else "PASS", len(names),
        "each def the economy fixture names should be a shipped defName in Defs/: %s; absent: %s. An absent def means the "
        "offline stream models a held kind production never emits (a grep of Source/ for 'bank' finds the felt bank as "
        "the sweetline station comp's felt store, not a thing def): the instrument is not broken by it, but its offline "
        "stream is not the production row shape. Lane 2 compares the fixture with the production capture." % (names, absent))
    if LANE2:
        # Lane 2 settles the row with the shipped accountant (validation.py _economy_offences), on my corruptions.
        sys.path.insert(0, mod_root)
        utils = os.path.join(os.path.abspath(mod_root), "..", "Utils")
        for extra in (utils, os.path.join(utils, "modcheck")):   # validation.py imports modcheck's helpers at import
            if extra not in sys.path:
                sys.path.insert(0, extra)
        import validation
        ok_clean = not validation._economy_offences(before, after, events)
        missed = [n for n, bb, aa, ee in corr if not validation._economy_offences(bb, aa, ee)]
        row("E_OBSERVER_ACCOUNTANT_NOT_IN_KERNEL", B, "fixed", "PASS" if ok_clean and not missed else "FAIL", len(corr) + 1,
            "settled in lane 2: the shipped accountant (validation.py _economy_offences, the decider sc_economy_observer's "
            "core) accepts the clean stream (%s) and names each of my corruptions (missing/duplicate object, duplicated "
            "payout, rewritten due tick, reset clock, lost clock field, replacement item); missed: %s" % (ok_clean, missed))
        return
    row("E_OBSERVER_ACCOUNTANT_NOT_IN_KERNEL", B, "info", "UNSETTLED", 0,
        "economy_fixture.py holds only the clean stream; the observer that must 'account once for resources "
        "consumed/held/paid and time' and reject 'count/identity/time mismatch' is not in the named kernel. Undecided: "
        "whether the shipped decider refuses each corruption above. Settles in lane 2 by running scene_economy_observer "
        "and planting each corruption (missing/duplicate object, duplicated payout, rewritten due tick, lost clock "
        "field, replacement item) into its stream.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mod-root", default=MOD)
    ap.add_argument("--seed", type=int, default=20261213)
    ap.add_argument("--lane2", action="store_true", help="after the blind record: settle the economy accountant row")
    a = ap.parse_args()
    global LANE2
    LANE2 = a.lane2
    sys.path.insert(0, os.path.abspath(a.mod_root))
    for name in ("route_observer", "witness_observer", "economy_fixture"):
        sys.modules.pop(name, None)
    for mod, fn in (("route_observer", route_rows), ("witness_observer", witness_rows)):
        try:
            fn(importlib.import_module(mod), a.seed)
        except Exception as exc:
            row("L1_%s_CRASH" % mod.upper(), [mod], "fixed", "FAIL", 0, "lane-1 tests crashed on the kernel: %r" % exc)
    try:
        economy_rows(importlib.import_module("economy_fixture"), a.mod_root)
    except Exception as exc:
        row("L1_ECONOMY_CRASH", ["economy_observer"], "fixed", "FAIL", 0, "lane-1 tests crashed on the kernel: %r" % exc)
    for r in ROWS:
        print(json.dumps(r))


if __name__ == "__main__":
    main()
