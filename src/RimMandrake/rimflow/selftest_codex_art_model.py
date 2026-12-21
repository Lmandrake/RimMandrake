#!/usr/bin/env python3
"""Selftest: every Codex ART job runs on the art model of the control store (codex_art_model.py; role codex-art, seeded
gpt-6.3-astra). His order, S20261221T071816Z-3ee5, 2026-12-20 11:18 PM PST: "I want to really utilize the creativity of CODEX
here and leverage the awesome abilities of the recently released Astra, so please utilize that model when calling Codex for
art." Item RIMMANDRAKE_CODEX_ART_RUNS_ON_GPT_6_3_ASTRA_BY.

Danger guarded: an art route that names (or inherits) the floor model draws a weaker picture than he ordered, and nothing in
the picture says so. This test goes RED when a Codex art call goes out on any model but the store's art model, and GREEN when
a non-art call keeps the model it was given (the floor stays Sol).

  store     the seeded role is gpt-6.3-astra; a change in the store reaches the next read (no copy in code)
  call      agent_runner.run of kind art passes the art model to the door, whatever model it was given; other kinds keep theirs
  picture   artpipe/imagecall.call (the art daemon) always passes --model <art model>; a job that names Sol does not lower it
  whole     whole_jobs.art_job_files writes model.txt and kind.txt for an art ticket and nothing for another
  routes    no hand-script route (the files that build a codex_image argv) holds a model literal of its own
  ladder    the climb never reaches the art model (it is on no rung)
  mutants   each decision is mutated in a shadow copy of its file, and this test run against the copy goes red

Temp store only: never the live control store, never a live Codex call.
"""
import argparse
import ast
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)                     # src/RimMandrake
UTILS = os.path.join(ROOT, "Utils")
SHADOW = os.environ.get("RM_SELFTEST_SHADOW")        # a mutant run: its mutated files come first on the path
TMP = tempfile.mkdtemp(prefix="selftest-codex-art-model-")
DB = os.path.join(TMP, "c.db")
os.environ.update(RM_CONTROL_DB=DB, RM_HOST="Archmagi", RM_UNDER_SELFTEST="1", RM_PIPE_ROOT=TMP,
                  RM_OPS_WATCH_DIR=os.path.join(TMP, "ops"), RM_CONTROL_TICK_UNIT="")
for k in ("RM_CODEX_KIND", "RM_ACCOUNT_PLAN_DIR", "RM_CONTROL_SNAPSHOT", "RM_CONTROL_UNSEEDED", "CODEX_MODEL"):
    os.environ.pop(k, None)
for p in (os.path.join(UTILS, "artpipe"), UTILS, HERE):
    sys.path.insert(0, p)
if SHADOW:
    sys.path.insert(0, SHADOW)

import agent_runner as AR  # noqa: E402  (first: a mutant copy of it must be the one that other modules find)
if SHADOW:
    sys.path.insert(0, SHADOW)
import control as C  # noqa: E402
import control_settings as CS  # noqa: E402
import codex_art_model as CAM  # noqa: E402
import effort as EF  # noqa: E402
import imagecall  # noqa: E402
import role_models as RM  # noqa: E402
import whole_jobs as WJ  # noqa: E402
import codex_lane as CL  # noqa: E402
import json  # noqa: E402

ASTRA, SOL = "gpt-6.3-astra", "gpt-6.1-sol"
FAILS = []


def check(ok, msg, got=None):
    print("%s %s%s" % ("ok  " if ok else "FAIL", msg, "" if ok or got is None else "  (got %r)" % (got,)))
    if not ok:
        FAILS.append(msg)


def meter():
    return {"codex.week_used_pct": {"m": "MEASURED", "v": 10.0}, "codex.hours_to_reset": {"m": "MEASURED", "v": 100.0}}


def door_result(**kw):
    door = AR.dispatch_door.load("door_agent")
    return door.AgentResult("ANSWERED", door.D.EXIT["ANSWERED"], **kw)


def model_of_call(kind, model):
    """-> the model agent_runner.run passes to the door for a job of `kind` that was given `model`."""
    seen = {}

    def call(prompt, cwd, **kw):
        seen.update(kw)
        return door_result(text="done")
    with tempfile.TemporaryDirectory() as d:
        AR.run(d, "p", Path(d) / "last", Path(d) / "events", Path(d) / "spend", call=call, meter=meter(), model=model,
               kind=kind)
    return seen.get("model")


def worker_argv(model):
    """-> the argv the art daemon's worker script gets from imagecall.call for a job that names `model`."""
    out = Path(TMP) / "argv.txt"
    out.unlink(missing_ok=True)
    w = Path(TMP) / "worker.py"
    w.write_text("import sys\nopen(%r,'w').write('\\n'.join(sys.argv))\nprint('[image] VERDICT=ANSWERED KIND=answered exit=0',"
                 "file=sys.stderr)\n" % str(out))
    imagecall.call(w, "generate", "p", Path(TMP) / "o.png", 5, Path(TMP) / "s.json", Path(TMP) / "m.json", None, model,
                   "low", False)
    return out.read_text().split("\n") if out.exists() else []


def model_literals(path):
    """-> the string constants of a source file that name a GPT model (gpt-<digit>...)."""
    import re
    tree = ast.parse(open(path, encoding="utf-8").read())
    return [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)
            and re.match(r"^gpt-\d", n.value)]


def run():
    C.init(DB, seed_settings=True)

    # store
    check(CS.ROLE_SEEDS.get("codex-art") == (ASTRA, None), "the seed of role codex-art is gpt-6.3-astra", CS.ROLE_SEEDS.get("codex-art"))
    check(CAM.art_model() == ASTRA, "the store reads gpt-6.3-astra for Codex art", CAM.art_model())
    check(RM.pair_fault("codex-art", ASTRA, None) is None, "the store accepts gpt-6.3-astra for role codex-art")
    check(bool(RM.pair_fault("codex-art", "opus", None)), "the store refuses a Claude model for role codex-art")
    RM.set_role("codex-art", model_name="gpt-6.2-sol", why="selftest: a change in the store reaches the next read")
    check(CAM.art_model() == "gpt-6.2-sol" and model_of_call("art", None) == "gpt-6.2-sol",
          "a change in the store reaches the next art call (no copy in code)", (CAM.art_model(), model_of_call("art", None)))
    RM.set_role("codex-art", model_name="default", why="selftest: back to the seed")
    check(CAM.art_model() == ASTRA, "`default` restores the seed", CAM.art_model())
    check(CAM.model_for("art", SOL) == ASTRA and CAM.model_for("other", SOL) == SOL,
          "codex_art_model.model_for returns the art model for art and keeps model unchanged otherwise",
          (CAM.model_for("art", SOL), CAM.model_for("other", SOL)))
    missing_db = os.path.join(TMP, "missing.db")
    try:
        CAM.art_model(missing_db)
        check(False, "an unreadable store raises RoleUnreadable from codex_art_model.art_model")
    except RM.RoleUnreadable:
        check(True, "an unreadable store raises RoleUnreadable from codex_art_model.art_model")
    except Exception as exc:
        check(False, "an unreadable store raises RoleUnreadable from codex_art_model.art_model", exc)
    os.environ["RM_CONTROL_DB"] = missing_db
    try:
        try:
            worker_argv(SOL)
            check(False, "imagecall: an unreadable store raises RoleUnreadable and never runs the worker")
        except RM.RoleUnreadable:
            check(not (Path(TMP) / "argv.txt").exists(),
                  "imagecall: an unreadable store raises RoleUnreadable and never runs the worker")
        except Exception as exc:
            check(False, "imagecall: an unreadable store raises RoleUnreadable and never runs the worker", exc)
        called = []
        with tempfile.TemporaryDirectory() as d:
            res = AR.run(d, "p", Path(d) / "last", Path(d) / "events", Path(d) / "spend",
                         call=lambda *a, **kw: called.append(kw) or door_result(text="done"),
                         meter=meter(), model=SOL, kind="art")
        check(res["is_error"] and "RoleUnreadable" in res["result"] and not called,
              "agent_runner: an unreadable store fails an art call with RoleUnreadable and never calls the door",
              (res["is_error"], res["result"], called))
    finally:
        os.environ["RM_CONTROL_DB"] = DB

    # call
    for given in (None, SOL, "gpt-6.2-sol", "inherit", ASTRA):
        check(model_of_call("art", given) == ASTRA, "agent_runner: an art call given %r runs on the art model" % (given,),
              model_of_call("art", given))
    os.environ["RM_CODEX_KIND"] = "art"
    try:
        check(model_of_call(None, SOL) == ASTRA, "agent_runner: $RM_CODEX_KIND=art names the kind of a call that names none")
        check(CAM.is_art("other") is False and CAM.model_for("other", SOL) == SOL and model_of_call("other", SOL) == SOL,
              "an explicit non-art kind overrides $RM_CODEX_KIND=art",
              (CAM.is_art("other"), CAM.model_for("other", SOL), model_of_call("other", SOL)))
    finally:
        os.environ.pop("RM_CODEX_KIND", None)
    try:
        # no stop stands in the temp store: a non-art call goes, on the model it was given
        check(model_of_call("other", SOL) == SOL, "agent_runner: a non-art call keeps the model it was given (the floor)",
              model_of_call("other", SOL))
        check(model_of_call("design", None) is None, "agent_runner: a non-art call that names none names none (the door's floor)",
              model_of_call("design", None))
    except AR.Refused as exc:
        check(False, "a non-art call goes when no stop stands", str(exc))

    # picture
    for given in (None, SOL):
        argv = worker_argv(given)
        i = argv.index("--model") if "--model" in argv else -1
        check(i >= 0 and argv[i + 1] == ASTRA and argv.count("--model") == 1,
              "imagecall: a picture of a job that names %r goes with --model gpt-6.3-astra" % (given,), argv)

    # whole
    for kind_item, art in (({"title": "Chronicle pass 1 picture of span 09 made alone by Codex", "home": "game:art-sprites"}, True),
                           ({"title": "fix a parser", "home": "pipeline:x", "effect": "cmd:true"}, False)):
        job = Path(tempfile.mkdtemp(dir=TMP))
        got = WJ.art_job_files(job, kind_item, SOL)
        files = sorted(x.name for x in job.iterdir())
        check(got == (ASTRA if art else SOL) and files == (["kind.txt", "model.txt"] if art else []),
              "whole_jobs.art_job_files: %s ticket -> model %s, files %s" % ("an art" if art else "a non-art", got, files),
              (got, files))
        if art:
            check((job / "model.txt").read_text().strip() == ASTRA and (job / "kind.txt").read_text().strip() == "art",
                  "whole_jobs.art_job_files: model.txt names the art model and kind.txt names art")

    # launch: the control launch spec of a whole Codex job carries its kind, or the art-only stop (his order S20261221T065703Z-
    # a67b) refuses the art job like any other (seen 2026-12-20 11:56 PM PST: both Astra span jobs voided twice)
    def launch_spec(request):
        job = Path(tempfile.mkdtemp(dir=TMP))
        (job / "job.json").write_text(json.dumps(dict(request, direct=True, whole=True, provider="codex",
                                                      attempt="X-0123456789abcdef", mod=None)), encoding="utf-8")
        seen = {}

        class R:
            returncode, stdout, stderr, refused, why = 0, "", "", False, ""

        def fake(args, spec, **kw):
            seen.update(spec)
            return R()
        real = C.launch_unit
        C.launch_unit = fake
        try:
            CL.launch_work("X", str(job))
        finally:
            C.launch_unit = real
        return seen
    art_req = {"title": "Chronicle pass 1 picture of span 09 drawn again by Codex", "effect": "cmd:test -n chronicle/art/pass1/09/frame_sol.png"}
    other_req = {"title": "fix a parser", "effect": "cmd:true"}
    check(launch_spec(art_req).get("work") == "art", "launch: the control spec of an art whole job names work art",
          launch_spec(art_req))
    check(launch_spec(other_req).get("work") in (None, "other"), "launch: the control spec of a non-art whole job is not art",
          launch_spec(other_req))

    # routes
    for rel in ("Utils/art/facing_regen.py", "Utils/art/diagonal_front_back.py", "Utils/artpipe/imagecall.py",
                "FlowWorks/art_source/BridgeRedraw/bridge_redraw.py", "rimflow/whole_jobs.py", "rimflow/codex_art_model.py"):
        lits = model_literals(os.path.join(ROOT, rel))
        check(not lits, "%s holds no model literal of its own" % rel, lits)

    # ladder
    on_rungs = {e["codex"]["model"] for e in EF.RUNGS.values() if "codex" in e} | {e["codex"]["family"] for e in EF.RUNGS.values()
                                                                                 if "codex" in e}
    check(ASTRA not in on_rungs, "the climb never reaches the art model: it is on no rung", on_rungs)
    rm, eff, err = EF.resolve_model("codex", ASTRA, None)
    check(err is None and rm == ASTRA, "effort.resolve_model accepts gpt-6.3-astra for Codex", (rm, eff, err))


# ---- the mutants: one decision each, in a shadow copy of its file; this test run against it must go RED
MUTANTS = [
    ("agent_runner leaves an art call on the model it was given", "Utils/agent_runner.py",
     "        model = CAM.model_for(kind, model)\n", "        pass\n"),
    ("imagecall passes the job's own model", "Utils/artpipe/imagecall.py",
     'cmd += ["--model", codex_art_model.art_model()]', 'cmd += ["--model", model or "gpt-6.1-sol"]'),
    ("imagecall passes no model", "Utils/artpipe/imagecall.py",
     'cmd += ["--model", codex_art_model.art_model()]', 'cmd += []'),
    ("the launch spec names no kind", "rimflow/codex_lane.py",
     '    if item_kind(request) == "art":     # the art-only', '    if False:     # the art-only'),
    ("the whole job keeps the model it was sent with", "rimflow/whole_jobs.py",
     "    if CL.item_kind(item) != CAM.KIND:\n        return model\n", "    return model\n"),
    ("the reader names a model of its own", "rimflow/codex_art_model.py",
     "    return RM.model(ROLE, p)", '    return "gpt-6.1-sol"'),
    ("the kind test never says art", "rimflow/codex_art_model.py",
     '    return str(kind or os.environ.get("RM_CODEX_KIND") or "").strip().lower() == KIND', "    return False"),
    ("the seed is the floor", "rimflow/control_settings.py",
     '"codex-art": ("gpt-6.3-astra", None)', '"codex-art": ("gpt-6.2-sol", None)'),
    ("the climb gets the art model", "rimflow/effort.py",
     '"codex": {"family": "gpt-6.2-sol", "start": "high", "top": "xhigh", "model": "gpt-6.2-sol"},',
     '"codex": {"family": "gpt-6.3-astra", "start": "high", "top": "xhigh", "model": "gpt-6.3-astra"},'),
    ("the reader swallows RoleUnreadable", "rimflow/codex_art_model.py",
     "    return RM.model(ROLE, p)",
     "    try:\n        return RM.model(ROLE, p)\n    except RM.RoleUnreadable:\n        return None"),
    ("imagecall swallows RoleUnreadable", "Utils/artpipe/imagecall.py",
     '    cmd += ["--model", codex_art_model.art_model()]',
     '    try:\n        cmd += ["--model", codex_art_model.art_model()]\n    except Exception:\n        pass'),
    ("model_for returns the job's own model", "rimflow/codex_art_model.py",
     "    return art_model(p) if is_art(kind) else model", "    return model"),
    ("is_art lets $RM_CODEX_KIND override an explicit kind", "rimflow/codex_art_model.py",
     '    return str(kind or os.environ.get("RM_CODEX_KIND") or "").strip().lower() == KIND',
     '    return str(os.environ.get("RM_CODEX_KIND") or kind or "").strip().lower() == KIND'),
]


def mutants():
    bad = []
    for name, rel, old, new in MUTANTS:
        src = os.path.join(ROOT, rel)
        text = open(src, encoding="utf-8").read()
        if text.count(old) != 1:
            bad.append("%s: the mutated line is not in %s exactly once (%d)" % (name, rel, text.count(old)))
            continue
        shadow = tempfile.mkdtemp(prefix="selftest-codex-art-model-shadow-")
        try:
            with open(os.path.join(shadow, os.path.basename(rel)), "w", encoding="utf-8") as f:
                f.write(text.replace(old, new))
            r = subprocess.run([sys.executable, os.path.abspath(__file__), "--run"], capture_output=True, text=True,
                               timeout=600, env=dict(os.environ, RM_SELFTEST_SHADOW=shadow))
            red = r.returncode != 0
            print("%s mutant: %s -> %s" % ("ok  " if red else "FAIL", name, "RED" if red else "STAYED GREEN"))
            if not red:
                bad.append("mutant stayed green: " + name)
        finally:
            shutil.rmtree(shadow, ignore_errors=True)
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="store_true", help="the checks only (a mutant run)")
    a = ap.parse_args()
    run()
    if a.run:
        return 1 if FAILS else 0
    FAILS.extend(mutants())
    print("\n%d fault(s)" % len(FAILS) if FAILS else "\nall ok: a Codex art job runs on the art model; a non-art job keeps its own")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
