#!/usr/bin/env python3
"""trial_c_loss.py: trial C of design/specs/2026-11-29-one-week-of-mods/one_page.md section 5. The trial loses an
acknowledgement on purpose, at three points (the launch, the result, the stage move), and reads whether the pipeline
then repeats a stage move or loses a result. Item RIMMANDRAKE_RUN_LOSS_TRIAL_C_LOSE_RESULTS_IN_SCRATCH.

Every case runs the pipeline's own code (maturation_dispatch.tick, maturation_autonomy.gameonly_and_land,
list_dispatch._runs, land.sh, seat_sync.py) on a temp tree: a scratch bare origin, scratch state folders, a fake
launcher. No real mod, ledger, run record, control store or origin is read for a decision or written.

    python3 design/specs/2026-11-29-one-week-of-mods/trial_c/trial_c_loss.py [stage|launch|result ...]

Each case prints one line: CASE <name> | LOST: <the acknowledgement lost> | READ: <what the pipeline then did> |
<HELD | DOUBLED | LOST RESULT | OVERWRITTEN | UNMEASURED>. Exit 0 when every case ran (whatever it read), 1 when a case
could not run (its line says UNMEASURED and why)."""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
RF = os.path.join(REPO, "src", "RimMandrake", "rimflow")
UT = os.path.join(REPO, "src", "RimMandrake", "Utils")
sys.path[:0] = [RF, UT]
TMP = tempfile.mkdtemp(prefix="trial_c_")
# every state folder the code under trial reads or writes, in the temp tree (never the live ones)
os.environ.update(RM_MATURATION_DISPATCH_DIR=os.path.join(TMP, "_dispatch"),
                  RM_DISPATCHER_STATE=os.path.join(TMP, "_dispatcher"),
                  RM_REFUSAL_DIR=os.path.join(TMP, "_refusals"), RM_OPS_WATCH_DIR=os.path.join(TMP, "_ops"),
                  RM_WORK_BUNDLE_DIR=os.path.join(TMP, "_wb"), RM_CONDUCTOR_LOG=os.path.join(TMP, "conductor.log"),
                  RM_HANDOFF_JOURNAL=os.path.join(TMP, "handoff.jsonl"),
                  RM_DETACHED_POOL=os.path.join(TMP, "_pool"), RM_UNDER_SELFTEST="1")
# this trial is not a helper run's landing: land.sh's helper door (RM_ROLE_UNIT) would refuse scratch paths
for _k in ("RM_MODLEDGER_WRITER", "RM_MODLEDGER_TOKEN", "RM_ROLE_UNIT", "RM_DETACHED_UNIT"):
    os.environ.pop(_k, None)
for _d in ("_dispatch", "_dispatcher", "_refusals", "_ops", "_wb", "_pool"):
    os.makedirs(os.path.join(TMP, _d), exist_ok=True)

ROWS, FAULTS = [], []


def case(name, lost, read, verdict):
    line = "CASE %s | LOST: %s | READ: %s | %s" % (name, lost, read, verdict)
    ROWS.append({"case": name, "lost": lost, "read": read, "verdict": verdict})
    print(line, flush=True)


def git(cwd, *a, check=True):
    r = subprocess.run(["git", "-C", cwd] + list(a), capture_output=True, text=True, timeout=120)
    if check and r.returncode:
        raise RuntimeError("git %s: %s" % (" ".join(a), r.stderr.strip()))
    return r.stdout.strip()


# ---- the stage move ---------------------------------------------------------------------------------------------
def stage_cases():
    import selftest_tick_game_only_exit as G   # its _root(): a pilot mod at offline_build, sent from Stage 6, with
    #                                            two open road-back items that need the game (the game-only exit)
    import maturation as M
    import maturation_autonomy as A
    import maturation_dispatch as MD
    os.environ.pop("RM_STAGE_LAND", None)      # G sets it to 0 for its own tests; the tick's real sync runs here
    LAND = os.path.join(UT, "land.sh")
    SEAT = os.path.join(UT, "seat_sync.py")
    rel = "design/concepts/%s/%s" % (G.PILOT, M.RECORD)

    def world():
        """-> (origin, tick clone): a bare origin and the tick's clone of it, holding G._root()'s tree."""
        root, _ = G._root()
        base = tempfile.mkdtemp(prefix="stage_", dir=TMP)
        origin = os.path.join(base, "origin.git")
        git(base, "init", "-q", "--bare", "-b", "main", origin)
        git(root, "init", "-q", "-b", "main")
        git(root, "config", "user.email", "trial@example.invalid")
        git(root, "config", "user.name", "trial")
        with open(os.path.join(root, ".gitignore"), "w") as f:
            f.write("design/concepts/*/.stage_move.lock\n")
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "base")
        git(root, "remote", "add", "origin", origin)
        git(root, "push", "-q", "origin", "main")
        git(root, "fetch", "-q", "origin")
        git(root, "branch", "-q", "-u", "origin/main")
        return origin, root

    def origin_moves(origin):
        """-> [(from, to, at)] of the record on origin's main, None when it cannot be read."""
        r = subprocess.run(["git", "--git-dir", origin, "show", "main:" + rel], capture_output=True, text=True)
        return [(m.get("from"), m.get("to"), m.get("at")) for m in json.loads(r.stdout).get("moves") or []] \
            if r.returncode == 0 else None

    def landings(origin):
        """-> how many commits on origin's main changed the record (the base commit included)."""
        return len(subprocess.run(["git", "--git-dir", origin, "log", "--format=%h", "main", "--", rel],
                                  capture_output=True, text=True).stdout.split())

    def verdict(before, after, again):
        if after == before and "landed again" not in again:
            return "HELD"
        if after and before and len(after) > len(before):
            return "DOUBLED"
        return "OVERWRITTEN" if after != before else "LANDED TWICE, SAME RECORD"

    def local_stage(root):
        return (M.load(root, G.PILOT) or {}).get("stage")

    def land_then_lose(root, lost_how):
        """The real land.sh -m, then its acknowledgement lost: 'raise' (land.sh's exit read as a failure, so
        _move_and_land puts the files back) or 'kill' (the tick dies after the push: no put-back, no sync)."""
        def land(subject, paths):
            env = dict(os.environ, LAND_REPO=root, LAND_SYNC="0" if lost_how == "kill" else "1")
            p = subprocess.run([LAND, "-m", subject] + list(paths), cwd=root, capture_output=True, text=True,
                               timeout=300, env=env)
            if p.returncode:
                raise RuntimeError("land.sh itself failed (rc %d): %s" % (p.returncode, p.stderr.strip()[-300:]))
            if lost_how == "kill":
                raise SystemExit("the tick was killed after the push")     # not an Exception: no put-back runs
            raise RuntimeError("land.sh's acknowledgement lost after the push")
        return land

    def act(root, land):
        """The tick's game-only exit, planned at offline_build (as the tick plans it from its reading)."""
        return A.gameonly_and_land(root, G.PILOT, [G.LIVE_A, G.LIVE_B], now=100, land=land, stage="offline_build")

    def replay(root):
        """The next tick, which lost its own memory of the act (its state.json is written only at the tick's end):
        it plans the same act again from what its clone reads, and lands it by the act's own default landing (land.sh,
        as the timer's tick does)."""
        try:
            return "landed again: %s" % act(root, None)
        except A.MovedMeanwhile as e:
            return "MovedMeanwhile (%s)" % str(e)[:90]
        except Exception as e:  # noqa: BLE001
            return "refused: %s: %s" % (type(e).__name__, str(e)[:120])

    # S1: land.sh pushed, its exit read as a failure; the tick's clone syncs (seat_sync), then the act is replayed
    origin, root = world()
    try:
        act(root, land_then_lose(root, "raise"))
    except RuntimeError:
        pass
    after_loss = (origin_moves(origin), local_stage(root))
    synced = MD.sync_clone(root)
    again = replay(root)
    mv = origin_moves(origin)
    case("stage_ack_lost_then_sync", "land.sh pushed the move, then its exit read as a failure; the files were put "
         "back to offline_build",
         "origin moves after the loss %s, clone read %s; the tick's sync_clone said %r; the replayed act: %s; origin moves now %s"
         % (after_loss[0], after_loss[1], synced, again, mv),
         verdict(after_loss[0], mv, again) + " (record landings on origin: %d)" % landings(origin))

    # S2: the tick is killed after the push (no put-back, no land.sh sync): the next tick syncs, then replays
    origin, root = world()
    try:
        act(root, land_then_lose(root, "kill"))
    except SystemExit:
        pass
    after_loss = (origin_moves(origin), local_stage(root), git(root, "status", "--porcelain"))
    synced = MD.sync_clone(root)
    head_ok = git(root, "rev-parse", "HEAD") == git(root, "rev-parse", "origin/main")
    again = replay(root)
    mv = origin_moves(origin)
    case("stage_tick_killed_after_push", "the tick died after land.sh's push (files left moved, the clone not synced)",
         "origin moves %s, clone read %s, dirty %r; the tick's sync_clone said %r, clone level with origin: %s; the replayed act: "
         "%s; origin moves now %s" % (after_loss[0], after_loss[1], after_loss[2].replace("\n", "; "), synced, head_ok,
                                      again, mv),
         verdict(after_loss[0], mv, again) + " (record landings on origin: %d)" % landings(origin))

    # S3: as S1, but the clone's sync is refused (a local commit not on origin), so the tick reads the old stage
    origin, root = world()
    with open(os.path.join(root, "unlanded.txt"), "w") as f:
        f.write("a local commit that is not on origin\n")
    git(root, "add", "unlanded.txt")
    git(root, "commit", "-q", "-m", "unlanded local commit")
    try:
        act(root, land_then_lose(root, "raise"))
    except RuntimeError:
        pass
    after_loss = origin_moves(origin)
    synced = MD.sync_clone(root)
    stale = local_stage(root)
    again = replay(root)
    mv = origin_moves(origin)
    case("stage_ack_lost_sync_refused", "land.sh pushed the move, its exit read as a failure, and the clone's sync "
         "was refused (a local commit not on origin)",
         "origin moves after the loss %s; the tick's sync_clone said %r; the clone read %s; the replayed act: %s; origin moves now "
         "%s" % (after_loss, synced, stale, again, mv),
         verdict(after_loss, mv, again) + " (record landings on origin: %d)" % landings(origin))

    # S4: as S3, and between the loss and the replay a run's clone lands the next move of the record (the visit's
    # road back, in_game -> in_game, made with maturation.advance's own write and landed by ./publish's way: a commit
    # pushed on top of origin). The stale tick then replays its own move.
    origin, root = world()
    with open(os.path.join(root, "unlanded.txt"), "w") as f:
        f.write("a local commit that is not on origin\n")
    git(root, "add", "unlanded.txt")
    git(root, "commit", "-q", "-m", "unlanded local commit")
    try:
        act(root, land_then_lose(root, "raise"))
    except RuntimeError:
        pass
    run_clone = os.path.join(os.path.dirname(origin), "run_clone")
    git(os.path.dirname(origin), "clone", "-q", origin, run_clone)
    git(run_clone, "config", "user.email", "trial@example.invalid")
    git(run_clone, "config", "user.name", "trial")
    rec = M.load(run_clone, G.PILOT)
    res = {"ok": True, "verdict": {"passed": []}, "revision": (rec["stage"], rec.get("version"), len(rec["moves"]))}
    wrote = M._write_advance(run_clone, G.PILOT, "in_game", "BENCH", "trial: the run's road back opens the next visit",
                             res)
    git(run_clone, "add", "-A", "design")
    git(run_clone, "commit", "-q", "-m", "the run's own move")
    git(run_clone, "push", "-q", "origin", "main")
    with_run = origin_moves(origin)
    synced = MD.sync_clone(root)
    again = replay(root)
    mv = origin_moves(origin)
    lost = [m for m in with_run if m not in (mv or [])]
    case("stage_other_move_between_loss_and_stale_replay", "land.sh pushed the tick's move and its exit read as a "
         "failure; the clone's sync was refused; then a run's clone landed the next move (in_game -> in_game)",
         "origin moves with the run's move %s; the tick's sync_clone said %r; the replayed act: %s; origin moves now "
         "%s; moves gone from origin's record: %s" % (with_run, (synced or "")[-160:], again, mv, lost),
         ("LOST STAGE MOVE" if lost else verdict(with_run, mv, again)) + " (record landings on origin: %d; the run's "
         "write ok: %s)" % (landings(origin), wrote.get("ok")))


# ---- the launch ---------------------------------------------------------------------------------------------------
FAKE_DH_REC = """#!/usr/bin/env python3
import json, os, sys
argv = sys.argv[1:]
with open(os.environ["FAKE_DH_LOG"], "a") as f:
    f.write(json.dumps(argv) + "\\n")
n = len(open(os.environ["FAKE_DH_LOG"]).readlines())
unit = "rm-detached-bench-trialc-%d" % n
item = argv[argv.index("--item") + 1] if "--item" in argv else (argv[2] if len(argv) > 2 else "?")
d = os.path.join(os.environ["RM_DISPATCHER_STATE"], "detached")
os.makedirs(d, exist_ok=True)
with open(os.path.join(d, unit + ".json"), "w") as f:   # the record a real launch writes before systemd-run
    json.dump({"unit": unit, "status": "running", "item": item, "seat": "BENCH",
               "at": float(os.environ["TRIAL_C_NOW"]), "env": {"RM_CONTROL_MOD": os.environ.get("TRIAL_C_MOD", "")}}, f)
print("DETACHED " + unit)
"""


def launch_cases():
    import selftest_maturation as SM
    import selftest_maturation_dispatch as SMD
    import maturation as M
    import maturation_dispatch as MD
    import role_launch as RL
    import detached_helper as DH
    root = tempfile.mkdtemp(prefix="launch_", dir=TMP)
    SM.isolate(root)
    SM.own_world(os.path.join(root, "_world"))
    os.environ["RM_DISPATCHER_STATE"] = os.path.join(root, "_dispatcher")   # the run records the tick reads
    mod = "GimmeSomeSlack"
    for rel in SMD.COPY:
        r = subprocess.run(["git", "-C", REPO, "show", "%s:design/concepts/%s/%s" % (SMD.BLIND_SHA, mod, rel)],
                           capture_output=True, timeout=60)
        if r.returncode == 0:
            dst = os.path.join(root, "design", "concepts", mod, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with open(dst, "wb") as f:
                f.write(r.stdout)
    SM.certify_fixture(root, [mod])
    cal = os.path.join(root, "_look_calibration.json")
    import refusal_contract as RCON
    with open(cal, "w") as f:
        json.dump({"families": {fam: {"brief": [], "hash": RCON.brief_hash([]), "status": "CALIBRATED"}
                                for fam in MD.LOOK_CAL_FAMILIES}}, f)
    fake, log = os.path.join(root, "fake_dh.py"), os.path.join(root, "fake_dh.log")
    with open(fake, "w") as f:
        f.write(FAKE_DH_REC)
    open(log, "w").close()
    sd = os.path.join(root, "state")
    os.environ.update(MATURATION_DETACHED_HELPER=fake, FAKE_DH_LOG=log, MATURATION_CLOCK=str(SMD.BLIND_CLOCK),
                      MATURATION_BRIEF_DIR=os.path.join(root, "briefs"), RM_MATURATION_DISPATCH_DIR=sd,
                      RM_JUDGE_CALIBRATION=cal, TRIAL_C_MOD=mod, TRIAL_C_NOW=str(SMD.BLIND_CLOCK))
    units = {}      # unit -> "active" | "inactive": what systemd would say of each run's unit
    RL.unit_state = lambda u, runner=None: units.get(u, "inactive")
    cfg = dict(SMD.load_cfg(), advancing=[mod], blind_auto_cycles_per_visit=1)
    fx = {"autonomy": False, "convergence": SMD.no_convergence, "repair_launch": SMD.REPAIRED_IN_PLACE,
          "account": lambda: (True, "trial account"), "known": lambda: set(),
          "conductor_log": os.environ["RM_CONDUCTOR_LOG"], "rescue": {"conductor_log": os.environ["RM_CONDUCTOR_LOG"]},
          "shortfall": {"conductor_log": os.environ["RM_CONDUCTOR_LOG"]},
          "file": lambda item, title, why: (True, "filed %s" % item),
          "launch": lambda m, cap, item, **kw: M.launch_mod(root, m, RL.weighted_to_list_usd(cap), item, model="opus",
                                                            seat="BENCH", **kw),
          "look_cal": lambda fams, key, code=None: (1, "trial: no real look calibration", None),
          "cert_rerun": lambda m, key: (0, "STARTED rm-cert-rerun-trial", "rm-cert-rerun-trial"),
          # the tick's own fact gathering (maturation_now over the run records), as the timer runs it
          "facts": lambda: MD.gather(root, cfg)}

    def launches():
        with open(log) as f:
            return [json.loads(x) for x in f if x.strip()]

    def tick(at):
        os.environ["TRIAL_C_NOW"] = str(SMD.BLIND_CLOCK + at)
        rd = MD.tick(root, cfg, True, fx=fx, now=SMD.BLIND_CLOCK + at, page=False)
        return rd["mods"][mod]["decision"], str(rd["mods"][mod].get("why"))[:110]

    def recs():
        return sorted(x for x in os.listdir(DH.runs_dir()) if x.endswith(".json")) if os.path.isdir(DH.runs_dir()) else []

    state = os.path.join(sd, "state.json")
    d0 = tick(0)
    if len(launches()) != 1:
        case("launch_setup", "-", "the first tick did not launch one judge (%s; launches %d)" % (d0, len(launches())),
             "UNMEASURED")
        FAULTS.append("launch_setup")
        return
    unit = "rm-detached-bench-trialc-1"
    units[unit] = "active"
    book = json.load(open(state))["mods"][mod].get("blind_auto")
    # L1: the tick's book of the launch is lost (killed before its one state write): the next tick, run live
    os.remove(state)
    d1 = tick(120)
    case("launch_book_lost_run_live", "the tick's own book of the judge it launched (state.json, written once at the "
         "tick's end; the book held %s)" % [(x.get("cycle"), x.get("unit")) for x in book or []],
         "next tick, the run's record and unit live: %s (%s); launches %d" % (d1[0], d1[1], len(launches())),
         "HELD" if len(launches()) == 1 else "DOUBLED LAUNCH")
    # L2: the same, and the run has ended without writing its cycle record (its result lost)
    units[unit] = "inactive"
    rp = DH.record_path(unit)
    r = json.load(open(rp))
    r.update(status="finished", result="success", ended=SMD.BLIND_CLOCK + 600)
    with open(rp, "w") as f:
        json.dump(r, f)
    if os.path.exists(state):
        os.remove(state)
    d2 = tick(3600)
    case("launch_book_lost_run_ended_no_result", "the tick's book of the launch, and the run's result (it ended "
         "success with no cycle_1 folder)",
         "next tick: %s (%s); launches %d" % (d2[0], d2[1], len(launches())),
         "HELD, RESULT LOST LOUDLY" if len(launches()) == 1 and d2[0] in ("hand_run_seen", "stopped") else
         "DOUBLED LAUNCH" if len(launches()) > 1 else "HELD (%s)" % d2[0])
    # L3: the book AND the run record lost while the unit runs (beyond the design: the record is made O_EXCL before
    # systemd-run and replaced whole; losing it means losing the file itself)
    units[unit] = "active"
    os.remove(rp)
    if os.path.exists(state):
        os.remove(state)
    d3 = tick(3700)
    case("launch_book_and_record_lost", "the tick's book and the run's record file (the unit still running)",
         "next tick: %s (%s); launches %d; records now %s" % (d3[0], d3[1], len(launches()), recs()),
         "DOUBLED LAUNCH" if len(launches()) > 1 else "HELD")


# ---- the result ---------------------------------------------------------------------------------------------------
def result_cases():
    import detached_helper as DH
    import list_dispatch as LD
    import run_host
    import failure_class as FC
    os.environ["RM_DISPATCHER_STATE"] = os.path.join(TMP, "_result_state")
    os.makedirs(os.path.join(TMP, "_result_state"), exist_ok=True)
    item, unit, now = "RIMMANDRAKE_TRIAL_C_REMOTE_ITEM", "rm-detached-bench-trialc-remote-1", 1797000000.0
    host_rec = {"unit": unit, "status": "finished", "result": "success", "ended": now - 30, "outcome": "SUCCESS",
                "rc": 0, "note": "LEFT OPEN: trial"}
    calls = []

    def fake_remote_status(rec, runner=None, now=None):       # the host's own reading: the run ended success
        calls.append(rec.get("unit"))
        return "finished", dict(host_rec)
    run_host.remote_status = fake_remote_status
    os.makedirs(DH.runs_dir(), exist_ok=True)

    def plant():
        DH.write_record({"unit": unit, "status": "running", "item": item, "host": "stevedesktop", "seat": "BENCH",
                         "at": now - 3600, "next_act_owner": LD.FAMILY})
    for mode in ("no cache", "record cache"):
        plant()
        cache = None if mode == "no cache" else {}
        run1, _ = LD._runs({item}, now, 600, cache=cache)
        att = [{"unit": unit, "at": now - 3600, "kind": "work"}]
        LD.void_by_system(att, run1.get(item) or {}, now)
        first = {"system": (run1.get(item) or {}).get("system"), "void": att[0].get("void")}
        stored = DH.read_record(unit) or {}
        run2, _ = LD._runs({item}, now + 60, 600, cache=cache)
        LD.void_by_system(att, run2.get(item) or {}, now + 60)
        fc = FC.of_run(stored)
        counted = LD.spent(att)
        case("result_remote_success_first_seen_%s" % mode.replace(" ", "_"),
             "nothing: a SteveDesktop lane run ended success on its host; Archmagi's Workshop tick sees the end for the "
             "first time (list_dispatch._runs, %s)" % mode,
             "first tick: system=%r, the attempt's void=%r; the record now on disk: status %r, host_end %r, "
             "failure_class %s; second tick: system=%r; the attempt counts: %s"
             % (first["system"], first["void"], stored.get("status"), (stored.get("host_end") or {}).get("result"),
                fc.word, (run2.get(item) or {}).get("system"), bool(counted)),
             "LOST RESULT (a success read as a system end, the attempt voided for good)" if first["void"] else "HELD")


if __name__ == "__main__":
    want = sys.argv[1:] or ["stage", "launch", "result"]
    for name, fn in (("stage", stage_cases), ("launch", globals().get("launch_cases")),
                     ("result", globals().get("result_cases"))):
        if name not in want:
            continue
        if fn is None:
            case(name, "-", "this section is not written yet", "UNMEASURED")
            FAULTS.append(name)
            continue
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            case(name, "-", "the section raised %s: %s" % (type(e).__name__, str(e)[:200]), "UNMEASURED")
            FAULTS.append(name)
    out = os.environ.get("TRIAL_C_OUT")
    if out:
        with open(out, "w") as f:
            json.dump(ROWS, f, indent=1)
    sys.exit(1 if FAULTS else 0)
