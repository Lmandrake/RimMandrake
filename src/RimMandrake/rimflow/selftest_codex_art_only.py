#!/usr/bin/env python3
"""Selftest of the art-only Codex stop (codex_art_only.py; his order of 2026-12-20, S20261221T065703Z-a67b: "Please reserve
Codex for art generation for the time being, no using it for secondary code reviews etc. We need its generating capacity
for art this week."). Item RIMMANDRAKE_CODEX_IS_FOR_ART_GENERATION_ONLY_UNTIL_2026_12.

The stop is one control-store row (`pipe off all --provider codex --except-kind art`). The Codex door's callers and the
launcher read it as follows, and this test turns RED when a non-art Codex job starts under the stop and stays GREEN for an
art job:
  row      `pipe off ... --except-kind art` writes the kind list; `--except-kind` with no `--provider` is refused
  reader   codex_art_only.refusal: a job that makes or changes a picture goes; design/pipeline/other, a job that names no
           kind, and every question (door `ask`), kind art included, are refused (his order of 2026-12-22,
           S20261222T175228Z-733c: "PleasE ONLY use Codex for art, ok?")
  judging  a title or id that asks for a judgement makes no picture: refused at the launch and no graphics in the lane
  launch   control.blocked: a Codex launch of work "art" passes the stop; any other Codex launch is refused; Claude and
           Gemini launches are never held by it
  door     codex_advice.advice/gate (gpt_consult, fresh reads, the lane), account_plan.meter_answer (`./acct
           can-use codex`, the fresh reader's and ./tweak's route choice), agent_runner.stop_gate (role workers)
  routes   the router leaves a Codex order and picks another provider for a non-art offer; launch_providers.resolve falls
           from codex to claude; the Codex lane's per-ticket read is art for graphics and other for the rest
  lift     `pipe on all` ends it: every kind goes again
  mutants  each decision above is mutated in a shadow copy of its file, and this test run against the copy goes red

Temp store only: never the live control store, never a live Codex call.
"""
import argparse
import datetime
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
SHADOW = os.environ.get("RM_SELFTEST_SHADOW")        # a mutant run: its mutated files come first on the path
TMP = tempfile.mkdtemp(prefix="selftest-codex-art-only-")
DB = os.path.join(TMP, "c.db")
os.environ.update(RM_CONTROL_DB=DB, RM_CONTROL_UNSEEDED="1", RM_HOST="Archmagi", RM_UNDER_SELFTEST="1",
                  RM_OPS_WATCH_DIR=os.path.join(TMP, "ops"), RM_PIPE_ROOT=TMP, RM_CONTROL_TICK_UNIT="",
                  RM_MATURATION_DISPATCH_DIR=os.path.join(TMP, "md"), RM_CONTROL_CONCEPTS=os.path.join(TMP, "concepts"))
os.environ.pop("RM_CODEX_KIND", None)
os.environ.pop("RM_ACCOUNT_PLAN_DIR", None)
os.environ.pop("RM_CONTROL_SNAPSHOT", None)
for d in (os.environ["RM_MATURATION_DISPATCH_DIR"], os.environ["RM_CONTROL_CONCEPTS"]):
    os.makedirs(d, exist_ok=True)
for p in (os.path.join(UTILS, "artpipe"), UTILS, HERE):
    sys.path.insert(0, p)
if SHADOW:       # a mutant run: the mutated file is loaded by its path first, so no module that imports it finds the real one
    import importlib.util
    for _f in sorted(os.listdir(SHADOW)):
        if _f.endswith(".py"):
            _spec = importlib.util.spec_from_file_location(_f[:-3], os.path.join(SHADOW, _f))
            _mod = importlib.util.module_from_spec(_spec)
            sys.modules[_f[:-3]] = _mod
            _spec.loader.exec_module(_mod)

import agent_runner as AR  # noqa: E402
import fresh_read_beside as FB  # noqa: E402
import tweak as TW  # noqa: E402
import control as C  # noqa: E402
import codex_art_only as CAO  # noqa: E402
import codex_advice as CA  # noqa: E402
import account_plan as AP  # noqa: E402
import launch_providers as LP  # noqa: E402
import work_router as WR  # noqa: E402
import codex_lane as CL  # noqa: E402
import gpt_consult as GC  # noqa: E402

FAILS = []


def check(ok, msg, got=None):
    print("%s %s%s" % ("ok  " if ok else "FAIL", msg, "" if ok or got is None else "  (got %r)" % (got,)))
    if not ok:
        FAILS.append(msg)


def pipe(*args):
    r = subprocess.run([sys.executable, os.path.join(HERE, "control.py")] + list(args), capture_output=True, text=True,
                       timeout=120, env=dict(os.environ))
    return r.returncode, (r.stdout + r.stderr).strip()


def spec(unit, **kw):
    return dict({"family": "probe", "unit": unit}, **kw)


def run():
    C.init(DB)
    check(CAO.refusal("other") is None, "no stop stands: a non-art Codex job goes")
    check(not AR_held("other"), "no stop stands: agent_runner.stop_gate lets a role worker through")

    rc, out = pipe("off", "all", "--except-kind", "art", "--why", "no provider named")
    check(rc != 0 and "--provider" in out, "--except-kind with no --provider is refused", (rc, out[:160]))
    rc, out = pipe("off", "all", "--provider", "codex", "--except-kind", "pictures", "--why", "bad kind")
    check(rc != 0, "an unknown kind is refused", (rc, out[:160]))
    future_day = (datetime.datetime.now() + datetime.timedelta(days=7)).strftime("%Y-%m-%d")
    rc, out = pipe("off", "all", "--provider", "codex", "--except-kind", "art", "--why", "Codex is for art generation only",
                   "--owner-said", "reserve Codex for art generation", "--until", future_day + " 23:59",
                   "--ages-out", "7d")
    check(rc == 0, "pipe off all --provider codex --except-kind art is written", (rc, out[:200]))
    row = CAO.stop_row()
    check(bool(row) and row["except_kind"] == ["art"], "the store holds the kind list", row)
    check(bool(row) and row["until"] > time.time() + 6.5 * 86400,
          "test stop expires ~7d from now (not a hardcoded calendar date)", row)

    # reader
    check(CAO.refusal("art", door="image") is None, "a drawing job: GO")
    check(CAO.refusal(None, door="image") is None, "a drawing job that names no kind: GO (the picture door decides)")
    check(CAO.refusal("art", door="agent") is None, "an agent's art job: GO")
    said = CAO.refusal("art", door="ask")
    check(bool(said) and "picture_judge.py" in said, "a question of kind art (a judging question): REFUSED, naming the judge", said)
    check(bool(CAO.refusal("art")), "a job of kind art that names no door is read as a question: REFUSED")
    for k in ("design", "pipeline", "other"):
        for d in ("ask", "agent"):
            check(bool(CAO.refusal(k, door=d)), "%s Codex job through %s: REFUSED" % (k, d), CAO.refusal(k, door=d))
    check(bool(CAO.refusal()), "a Codex job that names no kind is held as other")
    check(bool(CAO.refusal("code-review")), "an unknown kind word is held as other")
    os.environ["RM_CODEX_KIND"] = "art"
    check(CAO.refusal(door="agent") is None, "$RM_CODEX_KIND=art names the agent job's kind")
    check(bool(CAO.refusal()), "$RM_CODEX_KIND=art does not make a question art")
    os.environ.pop("RM_CODEX_KIND")

    # judging
    for t in ("Judge the sprites of the tank", "RIMMANDRAKE_GRADE_CANON_RENDERS_OF_FLYERS", "Rank the three redraws",
              "caption every picture of the sheet", "Review the art of the droids", "Check the sprites for halo"):
        check(CAO.judging(t), "judging: %r asks for a judgement" % t)
    for t in ("Redraw the sprites of the tank", "RIMMANDRAKE_REDRAW_FLYERS_FROM_CANON", "Judge and redraw the bantha",
              "Draw the graded tank", "", None, "RIMMANDRAKE_REVIEW_THEN_REPAINT_THE_HOSE"):
        check(not CAO.judging(t), "judging: %r is no pure judgement" % t)

    # launch
    b = C.blocked(spec("l1", family="codex_lane", provider="codex", work="art"))
    check(b is None, "launch: a Codex art run passes the stop", b)
    b = C.blocked(spec("l1j", family="codex_lane", provider="codex", work="art", item="RIMMANDRAKE_JUDGE_RENDERS_OF_FLYERS"))
    check(bool(b), "launch: a Codex run named art whose item judges is refused", b)
    b = C.blocked(spec("l1d", family="codex_lane", provider="codex", work="art", item="RIMMANDRAKE_REDRAW_FLYERS_FROM_CANON"))
    check(b is None, "launch: a Codex run named art whose item draws passes", b)
    for w in ("design", "pipeline", None):
        b = C.blocked(spec("l2", family="codex_lane", provider="codex", **({"work": w} if w else {})))
        check(bool(b), "launch: a Codex run of work %r is refused" % w, b)
    check(C.blocked(spec("l3", family="gemini_lane", provider="gemini")) is None, "launch: a Gemini run is never held")
    check(C.blocked(spec("l4", family="detached", model="sonnet")) is None, "launch: a Claude run is never held")
    check(bool(C.blocked(spec("l5", family="detached", model="gpt-6.1-sol"))), "launch: a run on a GPT model is Codex and held")

    # the door
    drawing = CA.advice(kind="art", door="image")
    check(drawing["state"] != "STOP", "codex_advice.advice(kind=art, door=image) is no STOP", drawing)
    check(CA.advice(kind="art", door="agent")["state"] != "STOP", "codex_advice.advice(kind=art, door=agent) is no STOP")
    check(CA.advice(kind="art")["state"] == "STOP", "codex_advice.advice(kind=art) of a question is STOP", CA.advice(kind="art"))
    check(CA.advice(kind="other")["state"] == "STOP", "codex_advice.advice(kind=other) is STOP", CA.advice(kind="other"))
    check(CA.advice()["state"] == "STOP", "codex_advice.advice() with no kind is STOP")
    check(CA.gate("selftest", kind="other") == CA.EXIT_LINE, "codex_advice.gate refuses a non-art job with exit 4")
    check(CA.gate("selftest", "a required rule", kind="other") == CA.EXIT_LINE, "a call marked --required is refused too")
    check(CA.gate("selftest", kind="art") == CA.EXIT_LINE, "codex_advice.gate refuses a question of kind art")
    check(CA.gate("selftest", kind="art", door="image") == 0, "codex_advice.gate lets a drawing job go")
    check(consult_refused("--kind", "art"), "gpt_consult --kind art sends nothing (the art_eval second look's old call)")
    check(consult_refused(), "gpt_consult with no kind sends nothing")
    import artpiped
    check(not artpiped.LeaveLine(say=lambda *_: None).held(), "the art daemon still claims picture jobs")
    rc, line = AP.meter_answer("codex", kind="other")
    check(rc == AP.NO and "held for art" in line, "./acct can-use codex answers NO for a non-art job", (rc, line))
    rc, line = AP.meter_answer("codex", kind="art", door="image")
    check("held for" not in line, "./acct can-use codex --kind art (a drawing job) is not the stop's NO", (rc, line))
    rc, line = AP.meter_answer("codex", kind="art")
    check(rc == AP.NO and "held for art" in line, "the plan's answer for a question of kind art is NO", (rc, line))
    check(not AR_held("art"), "agent_runner.stop_gate lets an art job through")
    check(AR_held("other"), "agent_runner.stop_gate holds a non-art role worker")

    # routes
    stop = CAO.stop_row()
    snap = {"codex_stop": stop}
    check(WR.codex_stop_for({"item": "X"}, snap) is not None, "router: a non-art offer meets the stop")
    check(WR.codex_stop_for({"item": "X", "picture": True}, snap) is None, "router: a picture offer does not")
    check(WR.codex_stop_for({"item": "X", "work": "design"}, snap) is not None, "router: a design offer meets the stop")
    check("art" in WR.codex_block({"stopped": "Codex is held for art jobs only"}, {}, 1, True),
          "router: codex_block names the stop for a stopped Codex meter")
    check(WR.codex_stop_for({"item": "X"}, {"codex_stop": None}) is None, "router: a snapshot with no stop holds nothing")
    cfg = {"build_provider": "codex"}
    check(LP.resolve("maturation.stage3_build", cfg) == "claude", "launch_providers.resolve: codex falls to claude",
          LP.resolve("maturation.stage3_build", cfg))
    check(CL.item_kind({"home": "game:art-sprites"}) == "art" and CL.item_kind({"title": "fix a parser"}) == "other",
          "codex lane: a graphics ticket is art, any other ticket is other")
    for t in ({"home": "game:art-sprites", "title": "Judge the sprites of the tank"},
              {"group": "art", "item": "RIMMANDRAKE_GRADE_RENDERS_OF_THE_TANK"},
              {"title": "Repair the grader", "effect": "cmd:python3 src/RimMandrake/Utils/artpipe/selftest_canon_check.py"}):
        check(CL.item_kind(t) == "other", "codex lane: %r makes no picture" % (t.get("title") or t.get("item")))
    check(CL.item_kind({"title": "x", "effect": "cmd:python3 check.py src/RimMandrake/Tank/Textures/tank.png"}) == "art",
          "codex lane: a ticket whose check reads a texture is art")
    ok, why = CL.share({"state": "STOP", "why": "held"})
    check(not ok and "held" in why, "codex lane: share() reads STOP as no room", (ok, why))

    # the gates that decide whether work may run at all read a one-provider stop as no stop of theirs
    check(FB.check_stops(["src/RimMandrake/Utils/codex_advice.py"]) is None,
          "fresh reader gate: a Codex-only stop does not refuse the read (it goes to another provider)")
    check(all(C.provider_scoped(r) for r in C.blocking(C.read(), ["all"])), "control.provider_scoped reads the row as one provider's")
    import sqlite3
    c = C.read()
    try:
        try:
            got = TW.control_read(".", "Graffiti", "offline_build", c, art_only=True)
        except Exception as e:  # noqa: BLE001
            got = "refused: %s" % e
    finally:
        c.close()
    check("OFF (all" not in str(got), "tweak gate: a Codex-only stop does not refuse the Tweak", got)

    # lift
    rc, out = pipe("on", "all", "--why", "selftest lift")
    check(rc == 0 and CAO.refusal("other") is None, "pipe on all ends the stop: a non-art job goes again", (rc, out[:160]))
    check(CA.advice(kind="other")["state"] != "STOP", "after the lift the door's answer is no STOP")
    check(LP.resolve("maturation.stage3_build", cfg) == "codex", "after the lift resolve picks codex again")
    shutil.rmtree(TMP, ignore_errors=True)


def AR_held(kind):
    try:
        AR.stop_gate(kind)
    except AR.Held:
        return True
    return False


def consult_refused(*argv):
    """gpt_consult is refused before its door is asked: a stub door that would answer is never reached."""
    asked = []
    real, GC.door = GC.door, types.SimpleNamespace(resolve_side=lambda *_: "linux", ask=lambda *a, **k: asked.append(a))
    try:
        rc = GC.main(["Which of these two pictures is better?", *argv])
    finally:
        GC.door = real
    return rc == CA.EXIT_LINE and not asked


# ---- the mutants: one decision each, in a shadow copy of its file; this test run against it must go RED
P_RF, P_UT = "rimflow/", "Utils/"
MUTANTS = [
    ("the reader lets every kind through", P_RF + "codex_art_only.py",
     'if row is None or k in row["except_kind"]:', 'if True:'),
    ("the reader refuses art too", P_RF + "codex_art_only.py",
     'if row is None or k in row["except_kind"]:', 'if row is None or k not in row["except_kind"]:'),
    ("the launcher passes every kind", P_RF + "control.py",
     "return isinstance(kinds, list) and kind in kinds", "return True"),
    ("the launcher refuses art", P_RF + "control.py",
     "and (provider != run_provider(spec) or except_kind_passes(r, spec)))", "and (provider != run_provider(spec)))"),
    ("the gate lets a non-art job go", P_UT + "codex_advice.py", 'if adv["state"] == "STOP":', 'if False:'),
    ("a question of kind art is art", P_RF + "codex_art_only.py",
     'if k not in C.JOB_KINDS or (k == "art" and door == "ask"):', "if k not in C.JOB_KINDS:"),
    ("the picture door makes no picture", P_RF + "codex_art_only.py", 'if door == "image":', "if False:"),
    ("nothing is judging", P_RF + "codex_art_only.py", "return bool(_JUDGING_RX.match(words)) and", "return False and"),
    ("the launcher passes a judging item named art", P_RF + "control.py",
     'if codex_art_only.judging((spec or {}).get("item")):', "if False:"),
    ("the consult calls itself a drawing", P_UT + "gpt_consult.py",
     'codex_advice.gate("gpt_consult", a.required, kind=a.kind)',
     'codex_advice.gate("gpt_consult", a.required, kind=a.kind, door="image")'),
    ("can-use codex reads no stop", P_UT + "account_plan.py", "    held = codex_stop_answer(a, kind, door) if stop else None\n    if held:",
     "    held = None\n    if held:"),
    ("the role worker gate reads no stop", P_UT + "agent_runner.py", "    if why:\n        raise Held(why)", "    if False:\n        raise Held(why)"),
    ("resolve keeps codex", P_RF + "launch_providers.py", 'if codex_art_only.refusal("other"):', "if False:"),
    ("the router offers Codex to a non-art job", P_RF + "work_router.py",
     "return stop if stop and offer_kind(offer) not in (stop.get(\"except_kind\") or ()) else None",
     "return None"),
    ("the fresh reader gate reads a Codex-only stop as a full stop", P_RF + "fresh_read_beside.py",
     "if not control.provider_scoped(r)]", "if True]"),
    ("the Tweak gate reads a Codex-only stop as a full stop", P_RF + "tweak.py",
     "        if C.provider_scoped(row):      #", "        if False:      #"),
]


def mutants():
    root = os.path.dirname(HERE)
    bad = []
    for name, rel, old, new in MUTANTS:
        src = os.path.join(root, rel)
        text = open(src, encoding="utf-8").read()
        if text.count(old) != 1:
            bad.append("%s: the mutated line is not in %s exactly once (%d)" % (name, rel, text.count(old)))
            continue
        shadow = tempfile.mkdtemp(prefix="selftest-codex-art-only-shadow-")
        try:
            with open(os.path.join(shadow, os.path.basename(rel)), "w", encoding="utf-8") as f:
                f.write(text.replace(old, new))
            r = subprocess.run([sys.executable, os.path.abspath(__file__), "--run"], capture_output=True, text=True,
                               timeout=300, env=dict(os.environ, RM_SELFTEST_SHADOW=shadow))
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
    bad = mutants()
    for b in bad:
        print("FAIL " + b)
    FAILS.extend(bad)
    print("\n%d fault(s)" % len(FAILS) if FAILS else "\nall ok: a non-art Codex job is refused under the stop; an art job goes")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
