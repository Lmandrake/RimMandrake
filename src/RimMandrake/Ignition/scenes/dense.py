"""dense.py -- one dense live scenario of Ignition: several member scenes staged on ONE stage map, in ONE session, on ONE
clock (design/concepts/Ignition/version/live_plan.md).

Why: the owner's order of 2026-12-03 ("dense overlapping minimal live test scenarios as a prerequisite before any live
testing"). A member scene (sc_<name>.py) keeps its own staging, timeline, readings and check rows unchanged; this module
runs the members side by side:

  - every member stages its own station on the same stage map (the station allocator keeps the margins);
  - every member's aliases are namespaced "<tag>_<alias>" in the session, so two members may both say "fire";
  - every member runs in its own thread against a MemberSession; its K.play(s, n) asks the CLOCK for n ticks and waits;
  - the clock plays the real game only when every member is waiting or done, up to the earliest tick that one asks for,
    so each member reads and acts at exactly the local ticks it reads and acts at when it runs alone;
  - all real calls go through one lock: the bridge sees one call at a time, and the game is paused between runs;
  - after the last member, the session plays its judged run, then each member decides its own rows from its own readings.

A dense module (dn_<name>.py) names MEMBERS (the member scene modules), SCENARIO, and optionally MAP (a stage save big
enough for every member's station) and NEEDS_MODS. Its rows are the members' rows, each id prefixed "<member>:".

The live tests stage each dn_<name>.py in its bay of Ignition's quiet range (scenes/range_scenes.py, run by
python3 src/RimMandrake/Utils/range_live.py rehearse|visit Ignition). run(module) below stages a dense module on its own
stage map; only the walk uses it (northstar/walk_turn_north.py, run by scene.py accept).

Promises (tests: selftest_ignition_scenes.py, DenseTests):
  P1 each member reads every key it reads alone, at the same local tick it reads it alone;
  P2 no two members share a session alias; a member's reads and acts name only its own aliases (or the map / statics);
  P3 a member that raises does not stop the others: its unread keys decide UNMEASURED rows, and the raise is reported;
  P4 the real game is never run while a member is between two of its calls (one lock; the clock waits for all).
"""
import importlib
import json
import os
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import common as K  # noqa: E402

SETTLE_TICKS = 1   # the settle run before the judged run: it takes the corpse links of pawns that died in the last step
MAX_GAP = 120000   # hang guard of one clock step (ticks): 4 x the longest member timeline (sc_hot_wall's 30000)
STALL_S = 1800     # hang guard (wall s) of members that neither ask for ticks nor end: live pass 3 (2026-12-03) held a
                   # staging 64 min with the game paused; measured in pass 2: longest wait between two clock runs 12.7 s
                   # (dn_calm_air), staging and finish about 80 s, plus one 25 s def read: well under a tenth of this
PROGRESS = False   # True in a live run (run()): one flushed line per member step, so a stall shows in minutes


DENSE_SIZE = 200  # the dense stage map's side: room for four stations of up to 56 x 96 cells with margin 8 between them


def dense_save(game):
    """-> the stage save of the dense scenarios on a game: stage_map.py make <game> --kind settlement --size 200
    --save RM_Stage_<Game>_dense."""
    return "RM_Stage_%s_dense" % game


def member_modules(module):
    return [importlib.import_module(name) for name in module.MEMBERS]


def tag_of(member):
    """The alias prefix of a member: its scene id without 'sc_' (letters, digits, _ only)."""
    return member.SCENE[3:] if member.SCENE.startswith("sc_") else member.SCENE


def _say(line):
    if PROGRESS:
        print(line, flush=True)


class Clock(object):
    """The one game clock of the session. Members ask for ticks; the clock plays the real game to the earliest ask."""

    def __init__(self, real_run, lock, at_tick=None):
        self.real_run, self.lock = real_run, lock
        self.at_tick = at_tick   # f(now): called after each advance, with no member mid-call (the early-look save)
        self.cv = threading.Condition()
        self.now = 0
        self.state = {}        # tag -> "running" | ("waiting", target) | "done"
        self.log = []          # (now, tag, what): the order of the session, for the tests and the run folder
        self.stall_s = STALL_S
        self.moved = time.monotonic()   # the last time a member asked, ended or was resumed

    def join(self, tag):
        with self.cv:
            self.state[tag] = "running"
            self.moved = time.monotonic()

    def ask(self, tag, ticks):
        """A member plays `ticks` ticks of its own timeline: block until the game has reached its target."""
        ticks = int(ticks)
        with self.cv:
            target = self.now + max(0, ticks)
            self.state[tag] = ("waiting", target)
            self.moved = time.monotonic()
            self.cv.notify_all()
            while not (self.state[tag] == "running"):
                self.cv.wait(5)
        return target

    def leave(self, tag):
        with self.cv:
            self.state[tag] = "done"
            self.moved = time.monotonic()
            self.cv.notify_all()
        _say("MEMBER %s done at clock %d" % (tag, self.now))

    def drive(self):
        """The coordinator loop (the main thread). Returns when every member is done."""
        while True:
            with self.cv:
                while any(v == "running" for v in self.state.values()):
                    self.cv.wait(min(5.0, self.stall_s))
                    idle = time.monotonic() - self.moved
                    stuck = sorted(t for t, v in self.state.items() if v == "running")
                    if stuck and idle > self.stall_s:
                        raise RuntimeError("STALLED: member(s) %s did not ask for ticks or end in %.0f s at clock %d; the "
                                           "game did not advance (STALL_S hang guard)" % (", ".join(stuck), idle, self.now))
                waiting = {t: v[1] for t, v in self.state.items() if isinstance(v, tuple)}
                if not waiting:
                    return
                nxt = min(waiting.values())
            gap = nxt - self.now
            if gap > MAX_GAP:
                raise RuntimeError("a member asked for %d ticks in one step (hang guard %d)" % (gap, MAX_GAP))
            if gap > 0:
                with self.lock:
                    self.real_run(gap)
            if self.at_tick is not None:
                with self.lock:
                    self.at_tick(nxt)
            with self.cv:
                self.now = nxt
                for t, target in waiting.items():
                    if target == nxt:
                        self.state[t] = "running"
                        self.log.append((nxt, t, "resume"))
                self.moved = time.monotonic()
                self.cv.notify_all()
            _say("CLOCK %d (+%d) resumes %s" % (nxt, gap, ",".join(sorted(t for t, v in waiting.items() if v == nxt))))


class _Batch(object):
    def __init__(self, ms):
        self.ms, self.real = ms, None

    def __enter__(self):
        self.ms.lock.acquire()
        try:
            self.cm = self.ms.real.act.batch()
            self.real = self.cm.__enter__()
        except BaseException:
            self.ms.lock.release()   # P3: a batch that could not open never keeps the other members waiting
            raise
        return _Acts(self.ms, self.real)

    def __exit__(self, *x):
        try:
            return self.cm.__exit__(*x)
        finally:
            self.ms.lock.release()


class _Acts(object):
    """The act verbs of one member, its aliases namespaced. `under` is the real act object (s.act or a batch)."""

    def __init__(self, ms, under):
        self.ms, self.under = ms, under

    def job(self, pawn, job, target=None, cell=None, name=None):
        return self.ms.locked(lambda: self.under.job(self.ms.n(pawn), job, target=self.ms.n(target), cell=cell, name=name))

    def place(self, thing, at, stuff=None, rot=None, bind=None, name=None, style=None):
        if bind is not None:
            self.ms.own.add(bind)
        return self.ms.locked(lambda: self.under.place(thing, at, stuff=stuff, rot=rot, bind=self.ms.n(bind), name=name,
                                                       style=style))

    def damage(self, target, amount, kind="Blunt", name=None):
        return self.ms.locked(lambda: self.under.damage(self.ms.n(target), amount, kind=kind, name=name))

    def batch(self):
        return _Batch(self.ms)


class MemberSession(object):
    """What a member scene sees as `s`: the real session, its aliases namespaced, its runs on the shared clock."""

    def __init__(self, real, tag, clock, lock, before=None, margin=None):
        self.real, self.tag, self.clock, self.lock = real, tag, clock, lock
        self.before, self.margin = before, margin   # the staging turn of the member before; the scenario's margin
        self.staged = threading.Event()             # set once this member has staged (or ended)
        self.own = set()          # the member's own aliases (unprefixed)
        self.reads_at = []        # (local tick, key-ish) of every read: P1's evidence
        self.local = 0

    @property
    def run_dir(self):
        return getattr(self.real, "run_dir", None)

    @property
    def act(self):
        return _Acts(self, self.real.act)

    def locked(self, fn):
        with self.lock:            # an RLock: a call inside the member's own batch re-enters it
            return fn()

    def n(self, alias):
        """Translate an owned alias and pass through the scene library's non-alias targets."""
        if isinstance(alias, str):
            base = alias.split("[", 1)[0]          # a group element: "metal[5]" -> "<tag>_metal[5]"
            if base in self.own:
                return "%s_%s" % (self.tag, alias)
            import scene                           # a scene imports scene only (scene.prepare_accept, IMPORTS_OLD_LAYER):
            names = scene.names                    # scene_names reaches clockgate, so it is read through scene
            if alias not in names.WHOLE and not alias.startswith(names.NAMED):
                raise ValueError("member %s does not own alias %r" % (self.tag, alias))
        return alias

    def stage(self, station=None, cast=None, things=None, terrain=None):
        def ren(group):
            if not group:
                return group
            self.own.update(group.keys())
            return {self.n(a): spec for a, spec in group.items()}
        cast2, things2, terrain2 = ren(cast), ren(things), ren(terrain)
        if isinstance(station, dict) and self.margin is not None:
            station = dict(station, margin=max(int(station.get("margin", 0)), int(self.margin)))
        if self.before is not None:      # the members stage in MEMBERS order: the allocator places them first-fit, row by
            self.before.wait()           # row from the map's low corner, so the first member is the most upwind (+x wind)
        _say("STAGING %s" % self.tag)
        try:
                got = self.locked(lambda: self.real.stage(station=station, cast=cast2, things=things2, terrain=terrain2))
        finally:
            self.staged.set()
        _say("STAGED %s" % self.tag)
        back = K_dict(got)
        out = {}
        for a in self.own:
            if self.n(a) in back:
                out[a] = back[self.n(a)]
        return out

    def read(self, target, path):
        self.reads_at.append((self.clock.now, str(path)))
        return self.locked(lambda: self.real.read(self.n(target), path))

    def read_many(self, reads=None, rect=None, path=None):
        self.reads_at.append((self.clock.now, "many:%s" % (path or len(reads or []))))
        rs = [(self.n(t), p) for t, p in (reads or [])] if reads is not None else None
        if rect is not None:
            return self.locked(lambda: self.real.read_many(reads=rs, rect=rect, path=path))
        return self.locked(lambda: self.real.read_many(reads=rs))

    def shot(self, rect=None, name=None, **k):
        return self.locked(lambda: self.real.shot(rect=rect, name="%s_%s" % (self.tag, name), **k))

    def run(self, until=None, limit=None, **k):
        ticks = until if isinstance(until, int) else getattr(until, "ticks", 60)
        self.local += int(ticks)
        self.clock.ask(self.tag, int(ticks))
        return None


def K_dict(got):
    try:
        return dict(got or {})
    except (TypeError, ValueError):
        return {}


def _contract_of(members):
    """The session contract: the union of the members' standard contracts, each anchor namespaced."""
    claims, anchors = [], []
    real = K.standard_contract
    for m in members:
        seen = {}

        def rec(claim, anchs, ticks=60, _seen=seen):
            _seen["claim"], _seen["anchors"] = claim, list(anchs)
            return None
        K.standard_contract = rec
        try:
            m.contract()
        finally:
            K.standard_contract = real
        claims.append("%s: %s" % (m.SCENE, seen.get("claim", "")))
        anchors += ["%s_%s" % (tag_of(m), a) for a in seen.get("anchors", [])]
    return "; ".join(claims), anchors


def collect_all(real, members, lock=None, real_run=None, margin=None, at_tick=None, collect=None):
    """Run every member's collect on one session and clock. -> {scene: (Reader, MemberSession, error or None)}, clock."""
    tags = [tag_of(m) for m in members]
    clash = [(a, b) for a in tags for b in tags if a != b and b.startswith(a + "_")]
    if clash or len(set(tags)) != len(tags):
        # P2: "<tag>_<alias>" must name one member's alias only (fresh read of 24a25f5b)
        raise ValueError("member tags that could make one session alias: %s" % (clash or tags))
    lock = lock or threading.RLock()
    rate = {"ticks": 0, "seconds": 0.0}

    def timed(gap):
        import time
        t0 = time.time()
        real.run(until=int(gap), limit=int(gap) + 60)
        rate["ticks"] += int(gap)
        rate["seconds"] += time.time() - t0
    clock = Clock(real_run or timed, lock, at_tick)
    clock.rate = rate
    out, threads, before = {}, [], None
    for m in members:
        tag = tag_of(m)
        ms = MemberSession(real, tag, clock, lock, before=before, margin=margin)
        before = ms.staged
        rd = K.Reader(ms)
        out[m.SCENE] = [rd, ms, None]
        clock.join(tag)

        def body(m=m, ms=ms, tag=tag):
            try:
                if collect is None:
                    m.collect(ms, out[m.SCENE][0])
                else:
                    collect(m, ms, out[m.SCENE][0])
            except Exception as e:   # P3: one member's fault is its own
                out[m.SCENE][2] = "%s: %s" % (type(e).__name__, e)
            finally:
                ms.staged.set()
                clock.leave(tag)
        th = threading.Thread(target=body, name=tag, daemon=True)
        threads.append(th)
    for th in threads:
        th.start()
    clock.drive()
    for th in threads:
        th.join(60)
    return out, clock


def decide_all(members, got):
    """-> {scene: rows}, every row id kept as the member wrote it."""
    per = {}
    for m in members:
        rd, ms, err = got[m.SCENE]
        rows = m.decide(rd.r)
        if err:
            rows = rows + [{"id": "member_ran", "verdict": "UNMEASURED", "text": "the member's collect raised %s" % err}]
        per[m.SCENE] = rows
    return per


def finish(s, con):
    """The session's end: one settle run, then the judged run. A pawn that died in the members' last clock step is relinked
    to its corpse at the start of the next run; the judge proves a link only from a tap in the same trace, so that link
    must fall in a run the judge does not read (live pass 1, 2026-12-03: COULD NOT LOOK, "alias ... has an unproved link")."""
    s.run(until=SETTLE_TICKS, limit=SETTLE_TICKS + 60)
    return K.final_run(s, con)


def save_early_look(s, early, now, kept, has_calm=False):
    """Save the early-look keeper once the clock reaches early['tick']. When the session holds calm, release it before
    saving so WeatherController (calm's forced weather) is not saved into the walk save (JawaBenchQuietSiteTools.cs:
    'Its forced weather is saved with the map: release before a save'), then reassert calm with clear=False so staged
    fires and stations stay intact for the rest of the run."""
    if not early or kept or now < early["tick"]:
        return
    released = False
    try:
        if has_calm:
            rel = s.raw("jawa/quiet_site", action="release")
            if isinstance(rel, dict) and rel.get("success") is False:
                raise RuntimeError("quiet_site release failed: %s" % (rel.get("message") or rel))
            released = True
        s.raw("rimworld/save_game", saveName=early["save"])
        kept.update(save=early["save"], tick=now)
    except Exception as e:   # the look is opportunistic: a failed save stops nothing
        kept.update(error="%s: %s" % (type(e).__name__, e), tick=now)
    finally:
        if released:
            s.raw("jawa/quiet_site", action="reassert", clear=False)


def run(module):
    """The walk's own stage map (`scene.py accept src/RimMandrake/Ignition/northstar/walk_turn_north.py [--game G]`).
    The live tests stage in the bays of the quiet range instead (scenes/range_scenes.py)."""
    import scene
    global PROGRESS
    PROGRESS = True
    members = member_modules(module)
    planted = scene.plant()
    game = scene.LAUNCH.get("game") or getattr(module, "GAME", K.GAME)
    mods = [K.S.MOD] + sorted({x for m in members for x in getattr(m, "NEEDS_MODS", [])} | set(getattr(module, "NEEDS_MODS", [])))
    needs = {"mods": mods, "map": dense_save(game) if getattr(module, "BIG_MAP", False) else K.stage_save(game),
             "calm": "standard"}
    if getattr(module, "DECLARED", None):
        needs["declared"] = list(module.DECLARED)
    if planted:
        feats = {getattr(m, "FEATURE", None) for m in members}
        if planted not in {"%s_off" % f for f in feats if f}:
            raise scene.Refused("BAD_ARGS", "this scenario plants only one of %s" % sorted("%s_off" % f for f in feats if f))
        needs["overlay"] = K.plant_overlay(planted[:-4])
    claim, anchors = _contract_of(members)
    con = K.standard_contract("%s: %s" % (module.SCENARIO, claim), anchors)
    with scene.open(game, contract=con, needs=needs) as s:
        early = getattr(module, "EARLY_LOOK", None)
        kept = {}

        def keep(now):
            save_early_look(s, early, now, kept, has_calm=bool(needs.get("calm")))
        got, clock = collect_all(s, members, margin=getattr(module, "MARGIN", None), at_tick=keep if early else None)
        finish(s, con)
        folder = s.run_dir
    per = decide_all(members, got)
    rows = []
    for m in members:
        for row in per[m.SCENE]:
            rows.append(dict(row, id="%s:%s" % (m.SCENE, row["id"])))
    with open(os.path.join(folder, "readings.json"), "w", encoding="utf-8") as f:
        # the tick cost of the scenario (build_state.md perf rows): game ticks played per wall second, reads excluded
        json.dump({"scenario": module.SCENARIO, "plant": planted, "clock": clock.log, "tick_rate": clock.rate,
                   "early_look": kept if early else None,
                   "members": {m.SCENE: {"bar": m.BAR, "error": got[m.SCENE][2], "origin": got[m.SCENE][0].origin, "readings": got[m.SCENE][0].r,
                                         "rows": per[m.SCENE], "verdict": K.verdict_of(per[m.SCENE])} for m in members}},
                  f, indent=1, default=str)
    for row in rows:
        print("%-10s %s  %s" % (row["verdict"], row["id"], row["text"]))
    for m in members:
        vs = [r["verdict"] for r in per[m.SCENE]]
        print("MEMBER %-18s bar=%-13s %s (%d of %d rows PASS)%s" % (m.SCENE, m.BAR, K.verdict_of(per[m.SCENE]),
              vs.count("PASS"), len(vs), " error: " + got[m.SCENE][2] if got[m.SCENE][2] else ""))
    if early:
        print("EARLY LOOK %s" % json.dumps(kept))
    r = clock.rate
    print("TICK RATE %s: %d ticks in %.1f s of play (%.0f ticks/s)" % (module.SCENARIO, r["ticks"], r["seconds"],
          r["ticks"] / r["seconds"] if r["seconds"] > 0 else 0.0))
    # Walk-only scenarios (walk_turn_north: all wk_* members decide no rows) pass checks=None so scene.judge judges
    # from the contract alone instead of refusing BAD_CHECKS on []; any non-empty rows (including a failed member's
    # UNMEASURED member_ran row) still pass through unchanged.
    v = scene.judge(folder, checks=rows or None)
    print(v)
    out = getattr(v, "outcome", None) or (v.get("outcome") if isinstance(v, dict) else None)
    sys.exit(0 if out == "SUCCESS" else 1)
