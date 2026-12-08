#!/usr/bin/env python3
"""selftest_climb_for_stuck_runs: each promise of design/specs/2026-12-07-one-decider/climb_boundary.md
(RIMMANDRAKE_BUILD_CLIMB_FOR_STUCK_CODEX_AND_GEMINI_RUNS; the user's decision of 2026-12-07: "escalation as one
consequence of certain failure signatures").

Runs the real ladder (left_open_continue.ladder_step, effort.py's route table) on fake run ends. No game, no launch, no
account plan (the `usable` line is a fake), no live state: the lane part runs on a temp lane record with fake doors.
"""
import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(HERE, "..", "Utils")
TMP = tempfile.mkdtemp(prefix="selftest_climb_for_stuck_runs_")
os.environ["RM_DISPATCHER_STATE"] = os.path.join(TMP, "state")
os.environ["RM_CONDUCTOR_LOG"] = os.path.join(TMP, "conductor.md")
os.environ.setdefault("RM_UNDER_SELFTEST", "1")
sys.path.insert(0, HERE)
sys.path.insert(1, UTILS)
import selftest_maturation as _SM  # noqa: E402  # a ledger and run records of its own: no live state
_SM.own_world(tempfile.mkdtemp(prefix="climb_world_"))
os.environ["RM_DISPATCHER_STATE"] = os.path.join(TMP, "state")
import effort as EF  # noqa: E402
import left_open_continue as LOC  # noqa: E402

BAD = []
ITEM = "RIMMANDRAKE_CLIMB_SELFTEST_ITEM_ONE"
PROVIDERS = ("claude", "codex", "gemini")
START = {"claude": ("sonnet", "high"), "codex": ("gpt-6.1-sol", "high"), "gemini": ("gemini-4-neon-high", "high")}
ALL_USABLE = lambda p: True  # noqa: E731


def check(name, ok, got=""):
    print("%s %s%s" % ("PASS" if ok else "FAIL", name, "" if ok else "  got: %s" % (str(got)[:600],)))
    if not ok:
        BAD.append(name)


def run_rec(provider, model=None, effort=None, **more):
    m, e = START[provider]
    return dict({"unit": "rm-%s-job-1" % provider, "item": ITEM, "provider": provider, "model": model or m,
                 "effort": effort or e}, **more)


def end(provider, rec=None, **facts):
    """-> the hand-off record that the writer of a run's end gives (its evidence, in the one fixed spelling)."""
    rec = rec or run_rec(provider)
    ev = LOC.end_evidence(rec["unit"], facts.pop("ended_by", "done"), rec["provider"], rec["model"], rec["effort"],
                          **facts)
    return {"writer": "whole_jobs", "ticket": ITEM, "about": "run:" + rec["unit"], "evidence": ev}


def decide(provider, rec=None, tried=None, usable=ALL_USABLE, **facts):
    rec = rec or run_rec(provider)
    return LOC.climb_for_end(end(provider, rec, **facts), rec, tried=tried, usable=usable)


# ---------------------------------------------------------------- the route table

def t_every_route_has_its_rung_in_the_one_table():
    import gemini_lane as GL
    check("effort.py names Claude, Codex and Gemini", tuple(EF.PROVIDERS) == PROVIDERS, EF.PROVIDERS)
    models = {
        "claude": ("sonnet", "opus"),
        "codex": ("gpt-6.1-sol", "gpt-6.2-sol"),
        "gemini": ("gemini-4-neon-high", "gemini-4-carbon-high"),
    }
    for provider, names in models.items():
        for rung, model in enumerate(names, 1):
            launched = EF.launch_model(provider, rung, "high")
            resolved = EF.rung_of(provider, model)
            check("%s rung %d launches and recognizes %s" % (provider, rung, model),
                  launched == model and resolved == rung, (launched, resolved))
    check("Fable 5.2 is rung 3 and the only model there", EF.rung_of("claude", "claude-fable-5-2") == 3
          and EF.launch_model("codex", 3) is None and EF.launch_model("gemini", 3) is None)
    check("the Gemini default of the lane is the rung-1 model", EF.launch_model("gemini", 1, "high") == GL.DEFAULT_MODEL,
          EF.launch_model("gemini", 1, "high"))
    ids = [EF.launch_model("gemini", r, e) for r in (1, 2) for e in EF.route_efforts("gemini", r)]
    check("each Gemini id that the climb can name is a model that agy lists", ids and all(
        i in GL.KNOWN_MODELS for i in ids), ids)
    check("an unknown model has no rung: no step is guessed", EF.rung_of("codex", "gpt-0") is None
          and EF.rung_of("claude", None) is None and EF.route_key("gemini", "gemini-9-x-high", "high") is None)
    check("the same route reads one key whatever its spelling", EF.route_key("codex", None, None) == EF.route_key(
        "codex", "inherit", "high") == "codex/gpt-6.1-sol/high"
          and EF.route_key("gemini", "gemini-4-neon-high", None) == "gemini/gemini-4-neon/high",
          (EF.route_key("codex", None, None), EF.route_key("gemini", "gemini-4-neon-high", None)))


# ---------------------------------------------------------------- the signatures

def t_each_signature_climbs_one_step_for_every_provider():
    for provider in PROVIDERS:
        for name, facts in (("the outcome check failed", {"check": "fails"}),
                            ("a filing refusal has no answer", {"refused": ["RIMMANDRAKE_SOME_FILING"]}),
                            ("a reader's significant finding is still there", {"finding": ["src/x.py"]})):
            d = decide(provider, **facts)
            check("%s: %s climbs one step" % (provider, name), d.get("act") == "climb" and d.get("step") == "effort"
                  and d.get("provider") == provider, d)
    d = decide("codex", check="fails")
    check("a Codex end climbs to the next effort on the same model", d.get("effort") == "xhigh"
          and d.get("model") == "gpt-6.1-sol" and d.get("tried") == ["codex/gpt-6.1-sol/high", "codex/gpt-6.1-sol/xhigh"], d)
    d = decide("gemini", check="fails")
    check("a Gemini end climbs to the next effort of the same model, named as agy names it",
          d.get("model") == "gemini-4-neon-xhigh" and d.get("effort") == "xhigh", d)
    d = decide("claude", check="fails")
    check("a Claude end climbs as the Claude ladder always did: Sonnet to xhigh", d.get("model") == "sonnet"
          and d.get("effort") == "xhigh", d)


def t_a_non_signature_never_climbs():
    cases = (("a red test during the work", {}),
             ("a kill by the system", {"ended_by": "killed", "check": "fails"}),
             ("a hang guard", {"ended_by": "hang guard", "check": "fails"}),
             ("a program that is missing", {"ended_by": "error: agy: command not found", "check": "fails"}),
             ("a sign-in fault", {"ended_by": "error: not signed in", "check": "fails"}),
             ("a wrong check", {"check": "wrong: the check names a file that no run makes"}),
             ("a check that could not look", {"check": "COULD NOT LOOK"}),
             ("a check that holds", {"check": "holds"}),
             ("a stop by a person", {"ended_by": "stop order", "check": "fails", "refused": ["RIMMANDRAKE_X"]}))
    for provider in PROVIDERS:
        for name, facts in cases:
            d = decide(provider, **facts)
            check("%s: %s climbs nothing" % (provider, name), d.get("act") == "none", d)
    d = decide("codex", run_rec("codex", env={"RM_CONTROL_STAGE": "blind_challenge"}), check="fails")
    check("a blind judge does not climb", d.get("act") == "none" and "blind" in d.get("why", ""), d)
    d = decide("codex", run_rec("codex", model="gpt-0"), check="fails")
    check("a model with no rung does not climb: no step is guessed", d.get("act") == "none", d)


# ---------------------------------------------------------------- the order of the steps, and no route twice

def climb_all(provider, usable=ALL_USABLE):
    """Climb from one start route until the Conductor: -> (steps, the rec at each end)."""
    rec, tried, steps = run_rec(provider), None, []
    for _ in range(40):
        d = decide(provider, rec, tried=tried, usable=usable, check="fails")
        if d.get("act") != "climb":
            return steps, d
        steps.append(d)
        tried = d["tried"]
        rec = run_rec(d["provider"], model=d["model"], effort=d["effort"])
        provider = d["provider"]
    return steps, {"act": "loop"}


def t_the_steps_come_in_order_and_no_route_is_tried_twice():
    for start in PROVIDERS:
        steps, last = climb_all(start)
        kinds = [s["step"] for s in steps]
        keys = [EF.route_key(s["provider"], s["model"], s["effort"]) for s in steps]
        check("%s: the job climbs to the Conductor in a finite number of steps" % start, last.get("act") == "conductor",
              last)
        check("%s: no route is tried twice" % start, len(set(keys)) == len(keys) and
              (not steps or EF.route_key(start, *START[start]) not in keys), keys)
        rung_of_step = [EF.rung_of(s["provider"], s["model"]) for s in steps]
        check("%s: the rung never goes down" % start, rung_of_step == sorted(rung_of_step), rung_of_step)
        check("%s: effort first, then another provider on the same rung, then a model on the next rung" % start,
              kinds[0] == "effort" and kinds.index("provider") < kinds.index("model") and "model" in kinds, kinds)
        check("%s: every route of every rung was tried before the Conductor" % start,
              {EF.route_key(p, *EF.route_start(p, r)) for p in PROVIDERS for r in (1, 2) if EF.route_start(p, r)}
              <= set(keys) | {EF.route_key(start, *START[start])}, keys)
        check("%s: the last step is Fable 5.2 and nothing climbs after it" % start,
              steps[-1]["model"] == "claude-fable-5-2", steps[-1:] )
        check("%s: the Conductor gets the list of the routes tried" % start,
              last.get("tried") == [EF.route_key(start, *START[start])] + keys and "tried" in last.get("why", ""), last)


def t_a_provider_under_its_line_is_skipped_and_not_counted_as_tried():
    no_codex = lambda p: p != "codex"  # noqa: E731
    steps, last = climb_all("gemini", usable=no_codex)
    keys = [EF.route_key(s["provider"], s["model"], s["effort"]) for s in steps]
    check("a provider under its line is never a step", not any(k.startswith("codex/") for k in keys), keys)
    check("the job still reaches the Conductor with the other routes", last.get("act") == "conductor", last)
    check("a skipped provider is not on the tried list that the Conductor gets",
          not any(k.startswith("codex/") for k in last.get("tried") or []), last.get("tried"))
    # the line lifts: the same job, with the tried list so far, may now use Codex
    rec = run_rec("gemini", effort="xhigh")
    d = decide("gemini", rec, tried=["gemini/gemini-4-neon/high", "gemini/gemini-4-neon/xhigh"], check="fails")
    check("a provider over its line is a step again", d.get("step") == "provider" and d.get("provider") == "codex", d)
    d = decide("gemini", rec, tried=["gemini/gemini-4-neon/high", "gemini/gemini-4-neon/xhigh"], usable=no_codex,
               check="fails")
    check("with Codex under its line the same end steps to Claude on the same rung",
          d.get("step") == "provider" and d.get("provider") == "claude" and d.get("model") == "sonnet", d)
    check("a line that cannot be read does not skip the provider", LOC.provider_usable("codex", reader=lambda a: (
        2, "COULD NOT LOOK: codex reads ESTIMATE")) is True)
    check("a line that says NO skips the provider", LOC.provider_usable("codex", reader=lambda a: (1, "NO: codex has 20% left")) is False)


def t_a_job_that_tried_every_step_is_one_record_to_the_conductor():
    steps, last = climb_all("codex")
    check("the end of the ladder is act conductor with the list", last.get("act") == "conductor" and last.get("tried"), last)
    log = os.path.join(TMP, "conductor_once.md")
    rec = run_rec("codex")
    for _ in range(2):
        LOC.climb_conductor(rec, last, 1_800_000_000.0, log_path=log)
    text = open(log, encoding="utf-8").read() if os.path.exists(log) else ""
    check("one line reaches the Conductor, with the tried list, once per job", text.count("EFFORT LADDER") == 1
          and "codex/gpt-6.1-sol/high" in text and ITEM in text, text)


# ---------------------------------------------------------------- the writer states the facts; the lane carries them

def t_the_writer_states_each_fact_the_climb_reads():
    ev = LOC.end_evidence("rm-codex-job-7", "done", "codex", "gpt-6.1-sol", "high", check="fails",
                          refused=["RIMMANDRAKE_A", "RIMMANDRAKE_B"], finding=["src/a.py"])
    f = LOC.end_facts(ev)
    check("the evidence reads back as the facts that were written", f.get("check") == "fails"
          and f.get("refused") == ["RIMMANDRAKE_A", "RIMMANDRAKE_B"] and f.get("finding") == ["src/a.py"]
          and f.get("route") == "codex/gpt-6.1-sol/high" and f.get("ended_by") == "done", f)
    f = LOC.end_facts(LOC.end_evidence("rm-gemini-job-2", "killed", "gemini", "gemini-4-neon-high", "high"))
    check("a fact that was not written reads as not read, never as a failure", f.get("check") == "not read"
          and f.get("refused") == [] and f.get("finding") == [], f)
    f = LOC.end_facts("run:rm-x; exit: success (exited 0); LEFT OPEN: yes")
    check("an old record with none of the fields climbs nothing", LOC.end_signature(f)[0] is None, f)
    import whole_jobs as WJ
    log = os.path.join(TMP, "whole_log.md")
    os.environ["RM_HANDOFF_JOURNAL"] = os.path.join(TMP, "handoffs.jsonl")
    rec = {"request": {"provider": "codex", "model": "gpt-6.1-sol", "effort": "high"}, "unit": "rm-codex-job-9",
           "host": WJ.ARCH}
    ended = WJ.record_end(ITEM, rec, {"outcome": "done", "state": "whole_returned", "why": "ok", "result_path": "-"},
                          {"result": "success", "ended_at": 1_800_000_000.0}, 1_800_000_000.0, path=log,
                          check=("fails", "the check names a red test"))
    ev = (ended.get("handoff") or {}).get("evidence", "")
    check("whole_jobs.record_end writes the route and the check into its hand-off record",
          "route: codex/gpt-6.1-sol/high" in ev and "check: fails" in ev, ended)


def lane_rec(provider, model, effort, **more):
    req = {"provider": provider, "model": model, "effort": effort, "brief": "the brief", "sandbox": None, "paths": [],
           "account": provider, "preferred": None}
    return dict({"state": "whole_returned", "request": req, "queued_at": 1.0, "direct": True, "whole": True,
                 "unit": "rm-%s-job-3" % provider, "attempt": "a-3", "voids": 0}, **more)


def fakes(tried=None, **over):
    calls = {"orders": [], "claude": [], "conductor": [], "queued": []}
    fx = {"usable": ALL_USABLE, "enabled": lambda: True,
          "provider_order": lambda iid, frm, to, why: calls["orders"].append((iid, frm, to, why)) or (0, "ok"),
          "to_claude": lambda iid, why: calls["claude"].append((iid, why)) or (0, "ok"),
          "conductor": lambda rec, last, now: calls["conductor"].append(last)}
    fx.update(over)
    return fx, calls


def t_the_lane_requeues_the_job_on_the_next_route_and_keeps_the_list():
    import codex_lane as CL
    cst = {"items": {ITEM: lane_rec("codex", "gpt-6.1-sol", "high")}}
    ended = {"outcome": "done", "handoff": end("codex", check="fails")}
    fx, calls = fakes()
    row = CL.climb_routed(cst, ITEM, ended, 1000.0, fx)
    rec = cst["items"][ITEM]
    check("a Codex end with a failed check is queued again at xhigh, as a fresh whole job", rec["state"] == "queued"
          and rec["request"]["provider"] == "codex" and rec["request"]["effort"] == "xhigh"
          and rec["request"]["brief"] == "the brief" and (row or {}).get("act") == "climb", (rec, row))
    check("the job keeps the list of the routes tried", rec.get("routes_tried") == [
        "codex/gpt-6.1-sol/high", "codex/gpt-6.1-sol/xhigh"], rec.get("routes_tried"))
    # the next end, at xhigh, goes to another provider on the same rung
    cst["items"][ITEM] = dict(rec, state="whole_returned", unit="rm-codex-job-4")
    ended = {"outcome": "done", "handoff": end("codex", run_rec("codex", effort="xhigh"), check="fails")}
    row = CL.climb_routed(cst, ITEM, ended, 2000.0, fx)
    rec = cst["items"][ITEM]
    check("the second end goes to Gemini on the same rung, and the ticket's provider order follows",
          rec["request"]["provider"] == "gemini" and rec["request"]["model"] == "gemini-4-neon-high"
          and calls["orders"] and calls["orders"][-1][2] == "gemini", (rec["request"], calls["orders"]))
    check("the list grows by one route", len(rec.get("routes_tried") or []) == 3, rec.get("routes_tried"))
    # a Claude step hands the ticket back to the Claude lane with the route in its reason
    cst["items"][ITEM] = dict(rec, state="whole_returned", unit="rm-gemini-job-5", routes_tried=[
        "codex/gpt-6.1-sol/high", "codex/gpt-6.1-sol/xhigh", "gemini/gemini-4-neon/high", "gemini/gemini-4-neon/xhigh"])
    ended = {"outcome": "done", "handoff": end("gemini", run_rec("gemini", effort="xhigh"), check="fails")}
    row = CL.climb_routed(cst, ITEM, ended, 3000.0, fx)
    check("a Claude step is the ticket handed back to the Claude lane, the route said in the reason",
          calls["claude"] and "claude/sonnet/high" in calls["claude"][-1][1], (calls["claude"], row))


def _end_through_lane(cst, fx, now=None):
    """The real settle_and_climb on a whole job that ended well: -> (the ended record, the lane's reading)."""
    import codex_lane as CL
    os.environ["RM_HANDOFF_JOURNAL"] = os.path.join(TMP, "handoffs_lane.jsonl")
    ended = CL.settle_and_climb(cst, ITEM, {"state": "whole_returned", "outcome": "done", "why": "ok", "result_path": "-"},
                                {"result": "success", "ended_at": 1_800_000_000.0}, now or 1_800_000_000.0,
                                dict(fx, routed_files=lambda *a: None))
    return ended


def _git(cwd, *argv):
    import subprocess
    r = subprocess.run(["git", *argv], cwd=cwd, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if r.returncode:
        raise RuntimeError("git %s: %s" % (" ".join(argv), r.stderr.strip()))
    return r.stdout.strip()


def t_a_check_is_read_only_in_a_clone_that_holds_the_landed_commit():
    """The 2026-12-07 case: a job lands on origin; the dispatch clone is one commit behind. The check, read in the old
    clone, fails on old code. The climb must not read that as a failure of the work."""
    import code_review_status as CRS
    import codex_lane as CL
    import list_dispatch as LD
    root = tempfile.mkdtemp(prefix="stale_clone_", dir=TMP)
    origin, dispatch, job = (os.path.join(root, n) for n in ("origin.git", "dispatch", "job"))
    _git(root, "init", "--bare", "-b", "main", origin)
    _git(root, "clone", origin, dispatch)
    _git(dispatch, "config", "user.email", "t@t")
    _git(dispatch, "config", "user.name", "t")
    Path(dispatch, "seed.txt").write_text("seed\n")
    _git(dispatch, "checkout", "-B", "main")
    _git(dispatch, "add", "seed.txt")
    _git(dispatch, "commit", "-m", "seed")
    _git(dispatch, "push", "origin", "main")
    seed = _git(dispatch, "rev-parse", "HEAD")
    _git(root, "clone", origin, job)
    _git(job, "config", "user.email", "t@t")
    _git(job, "config", "user.name", "t")
    Path(job, "done.txt").write_text("the job's work\n")
    _git(job, "add", "done.txt")
    _git(job, "commit", "-m", "the job lands")
    _git(job, "push", "origin", "main")
    facts = {"items": {ITEM: {"effect": "cmd: test -f done.txt"}}}
    for name, over, want_text in (
            ("a clone that is behind", {}, "check: holds"),
            ("a clone that cannot be brought level", {"sync": lambda: (False, "REFUSED: a dirty file overlaps")},
             "COULD NOT LOOK")):
        _git(dispatch, "reset", "--hard", seed)         # the dispatch clone is behind the job's landing again
        fx, calls = fakes(**over)
        cst = {"items": {ITEM: lane_rec("codex", "gpt-6.1-sol", "high", state="sent")}}
        with (patch.object(LD, "REPO", dispatch), patch.object(CL, "hand_facts", return_value=facts),
              patch.object(CRS, "flag_dir", return_value=tempfile.mkdtemp(prefix="noflags_", dir=TMP))):
            ended = _end_through_lane(cst, fx)
        ev = (ended.get("handoff") or {}).get("evidence", "")
        check("%s: the job is not queued again as a failed job" % name,
              not calls["orders"] and not calls["claude"] and cst["items"][ITEM]["state"] == "whole_returned",
              (calls, cst["items"][ITEM]))
        check("%s: the record says %s" % (name, want_text), want_text in ev, ev)
    check("a clone that cannot be brought level names its cause on the record",
          "dirty file overlaps" in ev, ev)


def t_a_reader_flag_counts_for_a_run_only_when_it_names_a_file_of_that_run():
    import code_review_status as CRS
    flagdir = tempfile.mkdtemp(prefix="flags_", dir=TMP)
    when = "2026-01-01T00:00:00Z"
    flagged_at = 1_767_225_600.0
    for path in ("src/other_run_file.py", "src/mine.py"):
        CRS.append_records([{"event": "flag", "path": path, "why": "x", "ts": when, "seat": "BENCH", "sha256": None}],
                           shard="BENCH", rec_dir=flagdir)
    fx_end = {"end_check": lambda iid: ("holds", "")}
    for name, paths, started_at, want_climb in (
            ("a flag on a file that another run changed", ["src/unrelated.py"], flagged_at - 1, False),
            ("a flag on a file of the run", ["src/mine.py"], flagged_at - 1, True),
            ("a flag on a file of the run from before it started", ["src/mine.py"], flagged_at + 1, False),
            ("a run that names no file", [], flagged_at - 1, False)):
        fx, calls = fakes(**fx_end)
        rec = lane_rec("codex", "gpt-6.1-sol", "high", state="sent", at=started_at)
        rec["request"]["paths"] = paths
        cst = {"items": {ITEM: rec}}
        with patch.object(CRS, "flag_dir", return_value=flagdir):
            _end_through_lane(cst, fx)
        check("%s %s the climb" % (name, "starts" if want_climb else "does not start"),
              bool(calls["orders"]) == want_climb
              and cst["items"][ITEM]["state"] == ("queued" if want_climb else "whole_returned"),
              (calls, cst["items"][ITEM]))


def t_a_codex_step_passes_its_model_and_effort_to_the_provider():
    import run_codex_job as RCJ

    with tempfile.TemporaryDirectory(dir=TMP) as tmp:
        job = Path(tmp) / "job"
        clone = Path(tmp) / "clone"
        job.mkdir()
        clone.mkdir()
        inputs = {"item.txt": ITEM, "prompt.md": "Do the work.", "cwd.txt": str(clone), "whole.txt": "",
                  "model.txt": "gpt-6.2-sol", "effort.txt": "xhigh"}
        for name, value in inputs.items():
            (job / name).write_text(value + "\n", encoding="utf-8")
        with patch.object(RCJ.CL, "run_codex", return_value={"is_error": False}) as provider:
            RCJ.run(str(job), canary=lambda clone: {"ok": True})
        kwargs = provider.call_args.kwargs if provider.called else {}
        check("a climbed Codex job forwards the named model and effort",
              (kwargs.get("model"), kwargs.get("effort")) == ("gpt-6.2-sol", "xhigh"), kwargs)


def t_the_lane_climbs_nothing_for_a_non_signature_or_a_switch_that_is_off():
    import codex_lane as CL
    for name, ended, over in (("a killed run", {"outcome": "killed", "handoff": end("codex", ended_by="killed", check="fails")}, {}),
                              ("a run whose check holds", {"outcome": "done", "handoff": end("codex", check="holds")}, {}),
                              ("the switch off", {"outcome": "done", "handoff": end("codex", check="fails")},
                               {"enabled": lambda: False})):
        cst = {"items": {ITEM: lane_rec("codex", "gpt-6.1-sol", "high")}}
        fx, calls = fakes(**over)
        row = CL.climb_routed(cst, ITEM, ended, 1000.0, fx)
        check("%s: the job stays as it ended" % name, cst["items"][ITEM]["state"] == "whole_returned"
              and not calls["claude"] and not calls["orders"] and (row or {}).get("act") in (None, "none"), (cst, row))
    cst = {"items": {ITEM: lane_rec("codex", "gpt-6.1-sol", "high", routes_tried=[
        "codex/gpt-6.1-sol/high", "codex/gpt-6.1-sol/xhigh"])}}
    fx, calls = fakes(provider_order=lambda *a: (1, "refused"))
    row = CL.climb_routed(cst, ITEM, {"outcome": "done", "handoff": end("codex", run_rec("codex", effort="xhigh"),
                                                                        check="fails")}, 1000.0, fx)
    check("a climb that cannot be done leaves the job waiting with its reason and tells the Conductor once",
          cst["items"][ITEM]["state"] == "whole_returned" and "refused" in str(cst["items"][ITEM].get("climb_waits"))
          and len(calls["conductor"]) == 1, (cst, calls))


def t_the_climb_switch_turns_off_and_an_unreadable_one_is_not_on():
    import codex_lane as CL
    on, off = CL.climb_reading({"enabled": lambda: True}), CL.climb_reading({"enabled": lambda: False})
    check("the switch reads off when it says off", (on.kind, on.value, off.kind, off.value) == ("value", True, "value", False))

    def broken():
        raise OSError("no cfg")
    bad = CL.climb_reading({"enabled": broken})
    check("a switch that cannot be read is could-not-look with its cause, never on", bad.kind == "could_not_look"
          and "climb" in bad.cause, bad.kind)
    cst = {"items": {ITEM: lane_rec("codex", "gpt-6.1-sol", "high")}}
    fx, calls = fakes(enabled=broken)
    row = CL.climb_routed(cst, ITEM, {"outcome": "done", "handoff": end("codex", check="fails")}, 1.0, fx)
    check("with the switch unreadable the job keeps its end and the reason says why", cst["items"][ITEM]["state"] == "whole_returned"
          and row.get("act") == "none" and "could not be read" in row.get("why", ""), row)


def t_the_present_claude_ladder_is_unchanged():
    for model, effort, want in (("sonnet", "high", ("effort", "sonnet", "xhigh")),
                                ("sonnet", "xhigh", ("model", "opus", "high")),
                                ("opus", "xhigh", ("model", "claude-fable-5-2", "high")),
                                ("claude-fable-5-2", "high", ("conductor", "claude-fable-5-2", "high"))):
        got = LOC.ladder_step({"unit": "u", "item": ITEM, "model": model, "effort": effort}, "x")
        check("the Claude run %s at %s steps %s" % (model, effort, want[0]),
              got and (got["step"], got["model"], got["effort"]) == want, got)
    check("a model of no tier and a blind role still do not climb",
          LOC.ladder_step({"unit": "u", "item": ITEM, "model": None}, "x") is None
          and LOC.ladder_step({"unit": "u", "item": ITEM, "model": "opus", "env": {"RM_CONTROL_STAGE": "blind_challenge"}}, "x") is None)


def t_lane_starts_the_route_of_the_climb():
    import list_dispatch as LD
    import work_router as R

    cfg = LD.load_cfg()
    cfg["codex_lane"] = dict(cfg.get("codex_lane") or {}, enabled=True, climb=True)
    cfg["hosts"] = {}
    cfg["claude_pause"] = {"on": False}
    cfg["max_live"] = 6
    cfg["bundle_hold_h"] = 0
    st = {
        "items": {},
        "codex_lane": {
            "items": {
                ITEM: {
                    "state": "whole_returned",
                    "routes_tried": ["gemini/gemini-4-neon/high", "claude/opus/xhigh"],
                    "climb": {"at": 1000.0, "step": "model", "to": "claude/opus/xhigh", "why": "check failed"},
                }
            }
        },
    }
    it = {
        "state": "open", "effect": "cmd:python3 src/RimMandrake/rimflow/selftest_x.py",
        "verdict": "fails", "out": "FAIL", "title": "Fix it", "mod_work": {"mod": None},
        "off": False, "held": False, "blocked": False, "wait_until": None, "claimed": None,
        "home": "pipeline:tools", "events": 2, "depth": 0, "needs": "offline", "provider": "claude",
    }
    facts = {"items": {ITEM: it}, "runs": {}, "other_live": 0, "load": 1.0, "cores": 14}
    rows, launches = LD.decide(cfg, st, facts, 2000.0, account=(True, ""))
    row = next(r for r in rows if r["item"] == ITEM)
    check("lane_starts_the_route_of_the_climb: decide picks the climb's model and effort",
          launches == [ITEM] and row.get("model") == "opus" and row.get("effort") == "xhigh"
          and row.get("climb_route") == "claude/opus/xhigh", (launches, row))
    # Router plan also names the climb's model and effort.
    snap = {
        "at": 2000.0,
        "accounts": {"steven": {"provider": "Claude", "state": "MEASURED", "left": 80.0, "line": 20.0, "session": {}}},
        "machines": {R.ARCH: {"live_account": "steven", "free_slots": 4, "gate": True, "load_open": True}},
        "lanes": {"Codex": {"slots": {"build": 2}}},
        "offers": [{
            "item": ITEM, "needs": "offline", "provider_order": "claude",
            "routes_tried": ["gemini/gemini-4-neon/high", "claude/opus/xhigh"],
            "climb": {"at": 1000.0, "step": "model", "to": "claude/opus/xhigh", "why": "check failed"},
        }],
        "route_marks": [],
    }
    planned = R.plan(snap)
    check("lane_starts_the_route_of_the_climb: router plan names the climb's provider, model and effort",
          len(planned) == 1 and planned[0]["provider"] == "Claude" and planned[0].get("model") == "opus"
          and planned[0].get("effort") == "xhigh", planned)
    # Switch off: climb key false restores prior model pick.
    cfg_off = dict(cfg, codex_lane=dict(cfg["codex_lane"], climb=False))
    rows_off, launches_off = LD.decide(cfg_off, st, facts, 2000.0, account=(True, ""))
    row_off = next(r for r in rows_off if r["item"] == ITEM)
    check("lane_starts_the_route_of_the_climb: climb switch off restores pick_model",
          launches_off == [ITEM] and row_off.get("model") == "sonnet" and not row_off.get("effort"), row_off)
    # Rung 3 Fable climb resolves claude-fable-5-2 at high and falls back cleanly for cap.
    st_fable = {
        "items": {},
        "codex_lane": {
            "items": {
                ITEM: {
                    "state": "whole_returned",
                    "routes_tried": ["claude/opus/xhigh", "claude/fable/high"],
                    "climb": {"at": 1000.0, "step": "model", "to": "claude/fable/high", "why": "check failed"},
                }
            }
        },
    }
    rows_f, launches_f = LD.decide(cfg, st_fable, facts, 2000.0, account=(True, ""))
    check("lane_starts_the_route_of_the_climb: rung-3 climb selects claude-fable-5-2 at high",
          launches_f == [ITEM] and rows_f[0].get("model") == "claude-fable-5-2" and rows_f[0].get("effort") == "high",
          (launches_f, rows_f))
    # list_dispatch.launch forwards --effort when set and omits it when None.
    seen_argv = []

    class _FakeProc:
        returncode = 0
        stdout = "DETACHED u-fake-1\n"
        stderr = ""

    with patch.object(LD.subprocess, "run", lambda argv, **kw: seen_argv.append(list(argv)) or _FakeProc()):
        LD.launch(ITEM, "opus", 12, "brief", "BENCH", None, effort="xhigh")
        LD.launch(ITEM, "sonnet", 12, "brief", "BENCH", None)
    check("lane_starts_the_route_of_the_climb: launch passes --effort xhigh when named and omits it otherwise",
          len(seen_argv) == 2 and "--effort" in seen_argv[0]
          and seen_argv[0][seen_argv[0].index("--effort") + 1] == "xhigh"
          and "--effort" not in seen_argv[1], seen_argv)


def t_tried_route_is_never_repeated():
    import list_dispatch as LD
    import work_router as R

    cfg = LD.load_cfg()
    cfg["codex_lane"] = dict(cfg.get("codex_lane") or {}, enabled=True, climb=True)
    cfg["hosts"] = {}
    cfg["claude_pause"] = {"on": False}
    cfg["max_live"] = 6
    st = {
        "items": {},
        "codex_lane": {
            "items": {
                ITEM: {
                    "state": "whole_returned",
                    "routes_tried": ["claude/sonnet/high", "claude/opus/high"],
                }
            }
        },
    }
    it = {
        "state": "open", "effect": "cmd:python3 src/RimMandrake/rimflow/selftest_x.py",
        "verdict": "fails", "out": "FAIL", "title": "Fix it", "mod_work": {"mod": None},
        "off": False, "held": False, "blocked": False, "wait_until": None, "claimed": None,
        "home": "pipeline:tools", "events": 2, "depth": 0, "needs": "offline", "provider": "claude",
    }
    rows, launches = LD.decide(cfg, st, {"items": {ITEM: it}, "runs": {}, "other_live": 0, "load": 1.0, "cores": 14},
                               2000.0, account=(True, ""))
    check("tried_route_is_never_repeated: lane refuses to start a route in routes_tried",
          launches == [] and rows[0]["decision"] != "launch" and "tried" in (rows[0].get("why") or "").lower(),
          (launches, rows))
    snap = {
        "at": 2000.0,
        "accounts": {"steven": {"provider": "Claude", "state": "MEASURED", "left": 80.0, "line": 20.0, "session": {}}},
        "machines": {R.ARCH: {"live_account": "steven", "free_slots": 4, "gate": True, "load_open": True}},
        "lanes": {"Codex": {"slots": {"build": 2}}},
        "offers": [{
            "item": ITEM, "needs": "offline", "provider_order": "claude", "model": "opus",
            "routes_tried": ["claude/sonnet/high", "claude/opus/high"],
        }],
        "route_marks": [],
    }
    planned = R.plan(snap)
    check("tried_route_is_never_repeated: router refuses to route a ticket to a tried route",
          len(planned) == 1 and planned[0]["provider"] is None and "tried" in (planned[0].get("why") or "").lower(),
          planned)


def t_closed_named_route_is_a_wait_not_a_downgrade():
    import list_dispatch as LD
    import work_router as R

    # Router: named climb route claude/opus/high with account steven at its line -> waits, names steven, never downgrades.
    snap = {
        "at": 2000.0,
        "accounts": {
            "steven": {"provider": "Claude", "state": "MEASURED", "left": 20.0, "line": 20.0, "session": {}},
            "codex": {"provider": "Codex", "state": "MEASURED", "left": 80.0, "line": 25.0, "session": {}},
            "agy": {"provider": "Gemini", "state": "MEASURED", "left": 90.0, "line": 60.0, "session": {}},
        },
        "machines": {
            R.ARCH: {
                "live_account": "steven", "free_slots": 4, "gate": False,
                "gate_why": "steven is at its 20% line", "load_open": True, "gemini_account": "agy",
            }
        },
        "lanes": {"Codex": {"slots": {"build": 2}}},
        "offers": [{
            "item": ITEM, "needs": "offline", "test_proven": True,
            "routes_tried": ["gemini/gemini-4-neon/high", "claude/opus/high"],
            "climb": {"at": 1000.0, "step": "model", "to": "claude/opus/high", "why": "check failed"},
        }],
        "route_marks": [],
    }
    planned = R.plan(snap)
    check("closed_named_route_is_a_wait_not_a_downgrade: router waits naming steven, never picks Gemini or Codex",
          len(planned) == 1 and planned[0]["provider"] is None and "steven" in (planned[0].get("why") or ""),
          planned)
    # Lane: over machine load line -> waits with load reason, never downgrades.
    cfg = LD.load_cfg()
    cfg["codex_lane"] = dict(cfg.get("codex_lane") or {}, enabled=True, climb=True)
    cfg["hosts"] = {}
    cfg["claude_pause"] = {"on": False}
    cfg["machine_load_per_core"] = 1.0
    st = {
        "items": {},
        "codex_lane": {
            "items": {
                ITEM: {
                    "state": "whole_returned",
                    "routes_tried": ["gemini/gemini-4-neon/high", "claude/opus/high"],
                    "climb": {"at": 1000.0, "step": "model", "to": "claude/opus/high", "why": "check failed"},
                }
            }
        },
    }
    it = {
        "state": "open", "effect": "cmd:python3 src/RimMandrake/rimflow/selftest_x.py",
        "verdict": "fails", "out": "FAIL", "title": "Fix it", "mod_work": {"mod": None},
        "off": False, "held": False, "blocked": False, "wait_until": None, "claimed": None,
        "home": "pipeline:tools", "events": 2, "depth": 0, "needs": "offline", "provider": "claude",
    }
    rows, launches = LD.decide(cfg, st, {"items": {ITEM: it}, "runs": {}, "other_live": 0, "load": 20.0, "cores": 14},
                               2000.0, account=(True, ""))
    check("closed_named_route_is_a_wait_not_a_downgrade: lane waits over load line and does not downgrade",
          launches == [] and rows[0]["decision"] == "machine_load" and "claude/opus/high" in (rows[0].get("why") or ""),
          (launches, rows))


def t_ticket_without_climb_is_unchanged():
    import list_dispatch as LD

    cfg = LD.load_cfg()
    cfg["codex_lane"] = dict(cfg.get("codex_lane") or {}, enabled=True, climb=True)
    cfg["hosts"] = {}
    cfg["claude_pause"] = {"on": False}
    cfg["max_live"] = 6
    it_test = {
        "state": "open", "effect": "cmd:python3 src/RimMandrake/rimflow/selftest_x.py",
        "verdict": "fails", "out": "FAIL", "title": "Fix it", "mod_work": {"mod": None},
        "off": False, "held": False, "blocked": False, "wait_until": None, "claimed": None,
        "home": "pipeline:tools", "events": 2, "depth": 0, "needs": "offline", "provider": "claude",
    }
    rows, launches = LD.decide(cfg, {"items": {}}, {"items": {ITEM: it_test}, "runs": {}, "other_live": 0, "load": 1.0, "cores": 14},
                               2000.0, account=(True, ""))
    check("ticket_without_climb_is_unchanged: plain test ticket picks sonnet with no climb override",
          launches == [ITEM] and rows[0].get("model") == "sonnet" and rows[0].get("effort") is None
          and not rows[0].get("climb_route"), (launches, rows))


def main():
    for t in (t_every_route_has_its_rung_in_the_one_table, t_each_signature_climbs_one_step_for_every_provider,
              t_a_non_signature_never_climbs, t_the_steps_come_in_order_and_no_route_is_tried_twice,
              t_a_provider_under_its_line_is_skipped_and_not_counted_as_tried,
              t_a_job_that_tried_every_step_is_one_record_to_the_conductor,
              t_the_writer_states_each_fact_the_climb_reads,
              t_the_lane_requeues_the_job_on_the_next_route_and_keeps_the_list,
              t_a_codex_step_passes_its_model_and_effort_to_the_provider,
              t_the_lane_climbs_nothing_for_a_non_signature_or_a_switch_that_is_off,
              t_a_check_is_read_only_in_a_clone_that_holds_the_landed_commit,
              t_a_reader_flag_counts_for_a_run_only_when_it_names_a_file_of_that_run,
              t_the_climb_switch_turns_off_and_an_unreadable_one_is_not_on, t_the_present_claude_ladder_is_unchanged,
              t_lane_starts_the_route_of_the_climb, t_tried_route_is_never_repeated,
              t_closed_named_route_is_a_wait_not_a_downgrade, t_ticket_without_climb_is_unchanged):
        try:
            t()
        except Exception as e:  # noqa: BLE001  a test that crashes is red, by name
            check("%s ran" % t.__name__, False, "%s: %s" % (type(e).__name__, e))
    print("%s: %d failed" % ("RED" if BAD else "GREEN", len(BAD)))
    return 1 if BAD else 0


if __name__ == "__main__":
    sys.exit(main())
