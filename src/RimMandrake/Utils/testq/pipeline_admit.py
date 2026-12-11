"""testq/pipeline_admit.py - what SteveDesktop's test queue refuses, and the pipeline record readers.

The owner, 2026-11-17 about 11:00 AM PST: "Drop 11-14 limits, old rule. Clear its limitations. We are remeasuring it for
a brand new pipeline." His card of 2026-11-14 (spec question 18c, "Pipeline tests only") is dropped (item
RIMMANDRAKE_DROP_STEVEDESKTOP_PIPELINE_ONLY_LIMIT): any mod's token-free test, proof chain, --full sweep or --item
selection may be submitted and filled whatever its pipeline stage.

  refusal(mod, selector, requested_by) -> None (admitted) or a refusal record, checked by testq submit before anything
  else, and by fill, sweep and the fault-window rerun (fault_monitor.rerun_job).

The host work switch (rimflow/host_work_switch.py) refuses a test job of a mod that is not live on SteveDesktop; a live
mod's job passes (owner, by card 2026-11-25 11:02 PM PST; live_mod, switch_refusal).

The owner's game work pause (rimflow/list_dispatch.json game_work_pause, the ticket lane's own setting) binds the jobs the
lane queues by itself, the idle filler and the fault-window rerun: while it is on, they queue a job only for a mod in its
advancing list (game_pause_refusal; testq.pause_refusal; item RIMMANDRAKE_BIND_FILLER_TO_GAME_PAUSE_SCARLANDS_RAN_ANYWAY).
A job that a pipeline run or a person submits is not this rule's.

One refusal stays: a mod on the owner's hold (src/RimMandrake/rimflow/mod_owner_hold.json, his 2026-11-16 hold on the
biome mods other than Pyrelands; he or the Conductor lifts it, owner 2026-11-19). An unreadable hold list refuses every test: nothing is queued that
cannot be proved unheld. Ops jobs are not tests and are never refused: the requesters in OPS_REQUESTERS (the
brake-release canary, the steward's repair wake). The machine-safety brakes (fault_monitor, the outage pause,
brake_release) live in their own modules and are not this file's.

standing() / qualifying() only READ the pipeline record (design/concepts/<Mod>/version/stage_record.json, VERSION.json
and the `testq` blocks of test_table.json's stage-6 entries): testq_blocks.py and coverage.pipeline_mods use them to find
the chains a locked bar names. They admit and refuse nothing.
"""
import json
import os
import sys

PAST_BLIND = ("in_game", "pre_human", "his_walk", "passed")    # maturation.STAGES after blind_challenge
BAR_STAGES = ("6",)                                            # a test-table entry the game decides (spec Stage 6)
KINDS = ("chains", "rows", "proofs")
OPS_REQUESTERS = ("Operations.canary", "BENCH.steward-wake")   # brake_release.BY; steward.py's repair wake
CLAUSE = "owner_hold"
CRITERION = ("a mod on the owner's hold (rimflow/mod_owner_hold.json) is not tested on SteveDesktop until he or the "
             "Conductor lifts it (owner 2026-11-16, 2026-11-19)")


def repo_root():
    return os.environ.get("TESTQ_PIPELINE_ROOT") or os.path.abspath(
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", ".."))


def _moh():
    """rimflow/mod_owner_hold.py, loaded by its path. Never put rimflow on sys.path here: rimflow has its own
    repeat_guard.py, and testq's `import repeat_guard` then got it (no .hold), so the repeat guard failed open."""
    m = sys.modules.get("mod_owner_hold")
    if m is not None:
        return m
    import importlib.util
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "rimflow", "mod_owner_hold.py")
    spec = importlib.util.spec_from_file_location("mod_owner_hold", os.path.abspath(p))
    m = importlib.util.module_from_spec(spec)
    sys.modules["mod_owner_hold"] = m
    spec.loader.exec_module(m)
    return m


def _hws():
    """rimflow/host_work_switch.py, loaded by its path (the same rule as _moh: rimflow never goes on sys.path here)."""
    m = sys.modules.get("host_work_switch")
    if m is not None:
        return m
    import importlib.util
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "rimflow", "host_work_switch.py")
    spec = importlib.util.spec_from_file_location("host_work_switch", os.path.abspath(p))
    m = importlib.util.module_from_spec(spec)
    sys.modules["host_work_switch"] = m
    spec.loader.exec_module(m)
    return m


def steve_switched():
    """-> the text of the host work switch on SteveDesktop (Claude work is pipeline improvements only), or None."""
    return _hws().switched("SteveDesktop")


def _control():
    """rimflow/control.py, loaded by its path under the name `control` (mod_owner_hold.load imports it by that name)."""
    m = sys.modules.get("control")
    if m is not None:
        return m
    import importlib.util
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "rimflow", "control.py")
    spec = importlib.util.spec_from_file_location("control", os.path.abspath(p))
    m = importlib.util.module_from_spec(spec)
    sys.modules["control"] = m
    spec.loader.exec_module(m)
    return m


def _omr():
    """rimflow/one_mod_rule.py (the one reader of the one-mod rule), loaded by its path after control (which it imports
    by that name)."""
    _control()
    m = sys.modules.get("one_mod_rule")
    if m is not None:
        return m
    import importlib.util
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "rimflow", "one_mod_rule.py")
    spec = importlib.util.spec_from_file_location("one_mod_rule", os.path.abspath(p))
    m = importlib.util.module_from_spec(spec)
    sys.modules["one_mod_rule"] = m
    spec.loader.exec_module(m)
    return m


def live_mod(mod):
    """-> (True, None) when MOD is live, else (False, why). A live mod is on the advancing list (the control store's
    mod_pipeline.advancing in `pipe queue` order and membership: the one-mod rule, his ruling of 9:28 AM PST 2026-12-02;
    a concept the tick discovers is not live until it is listed), is not on the owner's hold and is not switched off
    (`pipe off`): a mod `./pipe show` reads ON. Owner, by card 2026-11-25 11:02 PM PST: SteveDesktop's games take the test
    jobs of live mods. A state that cannot be read is not live, and the why says `could not look` with the cause."""
    if not (isinstance(mod, str) and mod.strip()):
        return False, "could not look: the job names no mod"
    moh = _moh()
    try:
        h = held_by_owner(mod)
    except moh.Unreadable as e:
        return False, "could not look: the owner-hold list or the control store cannot be read (%s)" % e
    if h:
        return False, "%s is not live: %s" % (mod, moh.status(h))
    try:
        listed = _control().known_mods(advancing_only=True)
    except Exception as e:      # noqa: BLE001 - a control.py that cannot load is could-not-look, never "not in the pipeline"
        return False, "could not look: the pipeline's mod list cannot be read (%s: %s)" % (type(e).__name__, e)
    if not listed:
        return False, "could not look: the pipeline's advancing list (rimflow/maturation_dispatch.json) is empty or unreadable"
    if _control().key(mod) not in listed:
        return False, "%s is not live: it is not on the advancing list (mod_pipeline.advancing: %s)" % (
            mod, ", ".join(listed))
    return True, None


def switch_text_for(mod):
    """-> why SteveDesktop's switch keeps test jobs of MOD off its games, or None when MOD's tests are admitted: no switch,
    or a switch with MOD live. An unreadable switch is its own text (could not look): nothing is admitted that cannot be shown allowed."""
    sw = steve_switched()
    if not sw:
        return None
    if sw.startswith(_hws().UNREADABLE):
        return sw
    live, why = live_mod(mod)
    return None if live else "%s; %s" % (sw, why)


def switch_refusal(job):
    """-> a refusal record when JOB is a test job of a mod that is not live, bound for the SteveDesktop lane while
    SteveDesktop is switched (rimflow/host_work_switch.py), else None. A live mod's job passes: a commission, a fix, a guard
    (a pipeline run's or the idle filler's) and a stage-6 checks job. Also passing: a --proofs job (live-proof lines of a
    pipeline item), an Ops job, the Archmagi lane. A Claude run that builds or fixes a mod is not this file's: list_dispatch.switch_refuses."""
    job = job or {}
    if job.get("requested_by") in OPS_REQUESTERS or str(job.get("lane") or "stevedesktop") == "archmagi":
        return None     # lane "any" can land on SteveDesktop, so it is judged like the SteveDesktop lane
    if ((job.get("selector") or {}).get("proofs")):
        return None
    why = switch_text_for(job.get("mod"))
    if not why:
        return None
    r = _refuse(job.get("mod"), "test job of a mod that is not live, on SteveDesktop: " + why,
                "the switch is lifted or %s is live in the pipeline" % job.get("mod"),
                "submit it to the Archmagi lane (--lane archmagi), or as pipeline proof lines (--proofs)", "held")
    r["clause"] = "host_work_switch"
    return r


GAME_PAUSE_CLAUSE = "game_work_pause"
GAME_PAUSE_CRITERION = ("while the owner's game work pause is on, the test lane queues by itself (the idle filler, the "
                        "fault-window rerun) only jobs of a mod in its advancing list (rimflow/list_dispatch.json)")


def _ld():
    """rimflow/list_dispatch.py, loaded by its path: the ticket lane's own reader of the game work pause
    (_game_pause_setting). rimflow is on sys.path only while it loads, and sys.path is put back after (the rule of _moh:
    rimflow on testq's path once made `import repeat_guard` find rimflow's namesake)."""
    m = sys.modules.get("list_dispatch")
    if m is not None:
        return m
    import importlib.util
    d = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "rimflow"))
    saved = list(sys.path)
    sys.path.insert(0, d)       # its own `from settings_source import settings_path`
    try:
        spec = importlib.util.spec_from_file_location("list_dispatch", os.path.join(d, "list_dispatch.py"))
        m = importlib.util.module_from_spec(spec)
        sys.modules["list_dispatch"] = m
        spec.loader.exec_module(m)
    except BaseException:
        sys.modules.pop("list_dispatch", None)
        raise
    finally:
        sys.path[:] = saved
    return m


def game_pause_text_for(mod, path=None):
    """-> None when the game work pause lets the lane queue a job of MOD by itself (no pause setting, a pause that is
    off, or MOD in its advancing list), else why not. PATH: the settings file (None: list_dispatch.json). A pause that
    cannot be read admits nothing, and the text says `could not look` with the cause."""
    d = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "rimflow"))
    saved = list(sys.path)
    sys.path.append(d)      # the store read imports control_snapshot lazily; appended, so testq's own modules still win
    try:
        ld = _ld()
        s = ld._game_pause_setting(path)
    except Exception as e:      # noqa: BLE001 - could not look is never "the pause is off"
        return "could not look whether game work is paused: %s (%s: %s)" % (
            os.path.basename(path or "list_dispatch.json"), type(e).__name__, str(e)[:200])
    finally:
        sys.path[:] = saved
    if not s or not s["on"]:
        return None
    adv = s["advancing_mods"]
    if mod in adv:
        return None
    return "%s%s; %s is not an advancing mod (advancing: %s); lift: %s" % (
        ld.GAME_PAUSE_PREFIX, s.get("reason") or "no reason written", mod or "a job that names no mod",
        ", ".join(adv) or "none", ld.GAME_LIFT)


def game_pause_refusal(job, path=None):
    """-> a refusal record when the game work pause holds JOB's mod (game_pause_text_for), else None. Only the jobs the lane
    queues by itself ask here (testq.pause_refusal); an Ops job is not a test and is never refused."""
    job = job or {}
    if job.get("requested_by") in OPS_REQUESTERS:
        return None
    why = game_pause_text_for(job.get("mod"), path)
    if not why:
        return None
    mod = job.get("mod")
    r = _refuse(mod, why, "the pause is lifted, or %s is in its advancing list" % mod,
                "the owner or the Conductor lifts the pause or names %s as advancing (list_dispatch.py pause game)" % mod,
                "held")
    r.update(clause=GAME_PAUSE_CLAUSE, criterion=GAME_PAUSE_CRITERION,
             criterion_why="the owner's game work pause (rimflow/list_dispatch.json game_work_pause), the ticket lane's own")
    return r


def _holds():
    """-> mod_owner_hold.load() (RM_OWNER_HOLD_FILE or the repo's list); raises mod_owner_hold.Unreadable."""
    return _moh().load()


def held_by_owner(mod):
    """-> the owner's hold on MOD (any path spelling), or None. Raises mod_owner_hold.Unreadable."""
    return _holds().get(_moh().key(mod))


def _vdir(root, mod):
    return os.path.join(root, "design", "concepts", mod, "version")


def _read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f), None
    except OSError:
        return None, "no file"
    except ValueError:
        return None, "unreadable JSON"


def standing(mod, root=None):
    """-> (entry or None, why not): entry = {"version", "stage", "chains", "rows", "proofs"} when MOD's locked version
    stands past the blind challenge. A reader of the record; it decides no admission."""
    root = root or repo_root()
    d = _vdir(root, mod)
    rel = "design/concepts/%s/version/" % mod
    rec, err = _read(os.path.join(d, "stage_record.json"))
    if rec is None:
        return None, "%sstage_record.json: %s (the mod has no pipeline record)" % (rel, err)
    ver, err = _read(os.path.join(d, "VERSION.json"))
    if ver is None:
        return None, "%sVERSION.json: %s" % (rel, err)
    stage, v = rec.get("stage"), ver.get("version")
    if stage not in PAST_BLIND:
        return None, "%s %s stands at %s, not past the blind offline challenge" % (mod, rec.get("version"), stage)
    if ver.get("state") != "locked":
        return None, "%s %s is not locked (VERSION.json state %s)" % (mod, v, ver.get("state"))
    if rec.get("version") != v:
        return None, "the stage record is for %s, VERSION.json names %s" % (rec.get("version"), v)
    tt, err = _read(os.path.join(d, "test_table.json"))
    if tt is None:
        return None, "%stest_table.json: %s" % (rel, err)
    if tt.get("version") not in (None, v):
        return None, "test_table.json is for %s, not %s" % (tt.get("version"), v)
    out = {"version": v, "stage": stage}
    for k in KINDS:
        out[k] = set()
    for t in (tt.get("tests") or {}).values():
        if isinstance(t, dict) and str(t.get("stage")) in BAR_STAGES:
            for k in KINDS:
                out[k] |= set((t.get("testq") or {}).get(k) or [])
    return out, None


def qualifying(root=None):
    """-> {mod: entry} for every mod version the pipeline record shows past the blind challenge (see standing)."""
    root = root or repo_root()
    base = os.path.join(root, "design", "concepts")
    try:
        mods = sorted(os.listdir(base))
    except OSError:
        return {}
    out = {}
    for m in mods:
        e, _ = standing(m, root)
        if e:
            out[m] = e
    return out


def _refuse(mod, observed, would_pass, fix, why):
    r = {"clause": CLAUSE, "criterion": CRITERION, "mod": mod, "observed": observed, "would_pass": would_pass,
         "smallest_fix": {"what": fix, "attainable": "owner" if why == "held" else "yes", "cost": "owner"
                          if why == "held" else "edit"}, "criterion_verdict": "sound",
         "criterion_why": "the owner's hold of 2026-11-16 (design/RimMandrake/standing_rulings.md, Owner hold)"}
    r["text"] = "%s; it runs once %s (smallest fix: %s)" % (observed, would_pass, fix)
    return r


ADVANCING_CLAUSE = "one_mod_rule"
ADVANCING_CRITERION = ("a test job of a mod that is not on the advancing list (mod_pipeline.advancing) is not queued "
                       "or started: his ruling of 9:28 AM PST 2026-12-02, only the mods on that list advance")


def advancing_refusal(job, p=None, pause_path=None):
    """-> a refusal record when JOB is a test job of a mod that is not on the advancing list, else None. The rule is
    read where every launch reads it, control.advancing_why (the one reader; P: a test's store). Ops jobs and --proofs jobs
    (a pipeline item's live-proof lines) pass. A store that cannot be read refuses: could not look is never "it advances".
    A ticket's own test (`item`, testq submit --for-item) follows the ticket lane's answer for that ticket: while the game
    work pause lets the lane queue the mod's work (game_pause_text_for None: the pause is off, or names the mod) the
    ticket's game work runs, so its test passes too. RIMMANDRAKE_PROVE_DOONIUM_PHRIKITE_ON_THEIR_OWN_MAPS_FOREST_SAYS_ZERO:
    the lane started that ticket under the owner's lift of 2026-12-10 05:05Z ("I lift mod restrictions and really any work
    restrictions"; the pause off), and this door then refused its two test jobs. PAUSE_PATH: a test's list_dispatch.json."""
    job = job or {}
    if job.get("requested_by") in OPS_REQUESTERS or (job.get("selector") or {}).get("proofs"):
        return None
    mod = job.get("mod")
    if job.get("item") and game_pause_text_for(mod, pause_path) is None:
        return None
    lift = "./pipe set mod_pipeline.advancing '[...]' --why ..."
    try:
        rule = _omr()
        lift = rule.ADVANCING_LIFT
        why = rule.advancing_why({"family": "testq", "mod": mod}, p=p)
    except Exception as e:      # noqa: BLE001 - could not look is never "it advances"
        why = "could not look at the advancing list (%s: %s)" % (type(e).__name__, e)
    if not why:
        return None
    r = _refuse(mod, "test job of a mod that is not advancing: " + why, "%s is on the advancing list" % mod,
                "the owner or the Conductor adds it: " + lift, "held")
    r.update(clause=ADVANCING_CLAUSE, criterion=ADVANCING_CRITERION,
             criterion_why="his ruling of 9:28 AM PST 2026-12-02 (design/specs/2026-12-02-noon-holds-off/boundary.md)")
    return r


def raid_refusal(mod, sel):
    """-> a refusal record when every chain that SEL names is a paused raid chain (rimflow/raid_pause.py), else None."""
    names = (sel or {}).get("chains") if isinstance(sel, dict) else None
    if not names:
        return None
    d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "rimflow")
    if d not in sys.path:
        sys.path.append(d)
    import raid_pause as RP
    what = [RP.chain_paused(mod, c) for c in names]
    if not all(what):
        return None
    return _refuse(mod, "%s: each chain named stages a raid (%s)" % (RP.WORD, "; ".join(what)),
                   "the raid pause is lifted (%s)" % RP.switch()["why"], "queue a chain that stages no raid", "raid")


def refusal(mod, sel, by, root=None):
    """-> None when the job may be queued, else a refusal record (fields of the refusal contract, plus `text`).
    SEL and ROOT are accepted for the callers' signature; no selection and no pipeline stage is refused."""
    if by in OPS_REQUESTERS:
        return None
    moh = _moh()
    raid = raid_refusal(mod, sel)
    if raid:
        return raid
    try:
        h = held_by_owner(mod)
    except moh.Unreadable as e:
        return _refuse(mod, "the owner-hold list cannot be read (%s)" % e, "the hold list reads",
                       "repair src/RimMandrake/rimflow/mod_owner_hold.json", "unreadable")
    if h:
        return _refuse(mod, moh.status(h), "the hold on %s is lifted" % h["mod"],
                       "he or the Conductor lifts it: %s" % (moh.LIFT % h["mod"]), "held")
    return None
