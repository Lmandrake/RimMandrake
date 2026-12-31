#!/usr/bin/env python3
"""selftest: what each machine refuses to start now, for the screen (machine_limits.py; page
design/specs/2026-12-30-machine-limits/boundary.md, one t_ function for each promise). Every gate is a stand-in here:
no load, no store, no ssh.

    python3 src/RimMandrake/rimflow/selftest_machine_limits.py
"""
import ast
import itertools
import json
import os
import subprocess
import sys
import types
from unittest.mock import patch

os.environ.setdefault("RM_UNDER_SELFTEST", "1")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "Utils")]
import account_plan as AP  # noqa: E402
import control as C  # noqa: E402
import host_work_switch as HWS  # noqa: E402
import machine_closed as MC  # noqa: E402
import machine_limits as M  # noqa: E402
import machine_line as ML  # noqa: E402
import sign_words as W  # noqa: E402

FAILS = []
CALM, FULL = {"load1": 1.0, "load5": 1.0, "load15": 1.0, "cores": 10}, {"load1": 40.0, "load5": 40.0, "load15": 40.0, "cores": 10}


def check(name, ok, detail=""):
    print(("ok    " if ok else "FAIL  ") + name + ("" if ok else ": " + str(detail)[:500]))
    if not ok:
        FAILS.append(name)


def broken(*_a, **_k):
    raise OSError("planted")


def here(reading=CALM, closed=None, switch=None, gate=(AP.OK, "yes", "decider"), **patches):
    with patch.object(ML, "read_local", lambda: reading), patch.object(ML, "lane_cfg", lambda: {"machine_load_per_core": 1.25}), \
            patch.object(MC, "launch_refusal", lambda *a: closed), patch.object(HWS, "switched", lambda *a: switch), \
            patch.object(AP, "launch_gate", lambda *a, **k: gate):
        with patch.multiple(M, **patches) if patches else patch.object(M, "NO_RUNS", M.NO_RUNS):
            return M.here()


def signs(got):
    return [r["sign"] for r in got["limits"]]


def t_a_machine_says_each_refusal_of_its_gates():
    got = here()
    check("a machine that refuses nothing has no limit", got == {"limits": [], "could_not_look": []}, got)
    for name, kw, want, words in (("the load line", dict(reading=FULL), "FULL", "40.0"), ("a closed machine", dict(closed="Guardian is closed"), "CLOSED", "Guardian is closed"),
                                  ("a work switch", dict(switch="pipeline improvements only"), "PIPELINE ONLY", "pipeline improvements only"),
                                  ("a drain of its account", dict(gate=(AP.NO, "NO: draining", "decider")), "NO NEW WORK", "draining")):
        got = here(**kw)
        check("%s refuses: the sign is %s and it says why" % (name, want), signs(got) == [want] and words in got["limits"][0]["what"] and not got["could_not_look"], got)
    got = here(reading=FULL, closed="x", switch="y", gate=(AP.NO, "NO: z", "decider"))
    check("each refusal has its own limit", signs(got) == ["FULL", "CLOSED", "PIPELINE ONLY", "NO NEW WORK"], got)


def t_a_gate_that_cannot_look_is_said_and_never_no_limit():
    got = here(reading={"could_not_look": "planted"})
    check("a load that cannot be read is said and refuses nothing", not got["limits"] and "planted" in got["could_not_look"][0], got)
    got = here(closed=MC._unreadable_text("planted"), switch=HWS.UNREADABLE + " (planted)")
    check("a hold and a switch that cannot be read are said", not got["limits"] and len(got["could_not_look"]) == 2, got)
    got = here(gate=(AP.COULD_NOT_LOOK, "COULD NOT LOOK: an old notice", "follower"))
    check("a following machine with an old notice starts nothing, and says that it could not look", signs(got) == ["NO NEW WORK"] and got["could_not_look"], got)
    got = here(gate=(AP.COULD_NOT_LOOK, "COULD NOT LOOK: planted", "decider"))
    check("the deciding machine with no account reading is could not look only", not got["limits"] and got["could_not_look"], got)
    with patch.object(ML, "hand_hold", broken):
        got = here(closed="Guardian is closed")
    check("one gate that breaks is said by name, and the others are still asked", signs(got) == ["CLOSED"] and "load line" in got["could_not_look"][0], got)


def t_another_machine_answers_for_itself():
    answer = lambda out, rc=0, err="": lambda *a, **k: types.SimpleNamespace(stdout=out, stderr=err, returncode=rc)
    row = M.row("x", "FULL", "s")
    asked, good = [], answer(json.dumps({"limits": [row], "could_not_look": []}), 0)
    got = M.ask_machine("g", run=lambda cmd, **k: asked.append(cmd) or good())
    check("another machine's own answer is taken whole", got == {"limits": [row], "could_not_look": []}, got)
    check("the other machine is asked over ssh by its alias, and runs this program itself",
          len(asked) == 1 and asked[0][0] == "ssh" and asked[0][-2] == "g" and asked[0][-1].endswith("/machine_limits.py --json"), asked)
    for name, run in (("no answer", answer("", 255, "no route to host")), ("a cut answer", answer('{"limits": [')), ("a hang", lambda *a, **k: (_ for _ in ()).throw(
            subprocess.TimeoutExpired("ssh", 60))), ("another shape", answer('{"limits": 3}'))):
        got = M.ask_machine("g", run=run)
        check("%s of another machine is could not look, never no limit" % name, not got["limits"] and got["could_not_look"], got)


def t_nomad_says_the_idle_fillers_last_answer():
    ok = {"at": 1000.0, "nomad": None, "nomad_lanes": 0}
    check("Nomad with room has no limit", M.filler(1100, ok) == {"limits": [], "could_not_look": []})
    got = M.filler(1100, dict(ok, nomad="Nomad's 5-minute load is 22.7, the line is under 10"))
    check("Nomad over the filler's line: no idle play, in the filler's words", signs(got) == ["NO IDLE PLAY"] and "22.7" in got["limits"][0]["what"], got)
    got = M.filler(1100, dict(ok, nomad="he uses Nomad now, and one lane plays there", nomad_lanes=1))
    check("one lane plays and no further one may: the sign says one", signs(got) == ["ONE IDLE PLAY"], got)
    for name, now, rec in (("an old tick", 1000 + 3601, ok), ("no tick", 1100, {}), ("a tick of older code that says nothing of Nomad", 1100, {"at": 1000.0}), ("a tick that could not look", 1100, dict(ok, nomad="COULD NOT LOOK at Nomad: ssh"))):
        got = M.filler(now, rec)
        check("Nomad, %s: could not look" % name, not got["limits"] and got["could_not_look"], got)
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "Utils", "idle_play"))
    import fill
    kept = {}
    looked = {}
    with patch.object(fill, "running", lambda n: False), patch.object(fill, "free", lambda ns: []), patch.object(fill, "nomad", lambda: {"load5": 22.7, "freeGB": 90, "idleS": 9e9}), \
            patch.object(fill, "rows", lambda: []), patch.object(fill, "write_json", lambda p, w: kept.update(w)), patch.object(fill, "home", lambda: "/nonexistent"), \
            patch("builtins.print"):
        fill.nomad_part([], looked)
        fill.stamp(0, looked)
    got = M.filler(kept["at"], kept)
    check("the filler's tick keeps the answer that this reads", signs(got) == ["NO IDLE PLAY"] and "22.7" in got["limits"][0]["what"], (kept, got))


def t_each_hold_but_all_is_listed():
    sw = lambda scope, layer="control", **x: dict(scope=scope, layer=layer, why="w " + scope, said=x.pop("said", None), until=x.pop("until", None), act="ct_1", extra=json.dumps(x))
    with patch.object(C, "switches", lambda now=None: [sw("all", provider="codex"), sw("mod:ColdStorage", "owner", said="hold it"), sw("family:idle_play", until=5.0),
                                                      sw("item:RIMMANDRAKE_A_B_C"), sw("role:builder"), sw("game:a")]):
        got = M.holds(1)
    check("each hold but `all`, with who and its end", [(r["scope"], r["who"], r["ends"], r["what"]) for r in got["rows"]] == [
        ("mod:ColdStorage", "Lukas", None, "hold it"), ("family:idle_play", "agent", 5.0, "w family:idle_play")] + [
        (x, "agent", None, "w " + x) for x in ("item:RIMMANDRAKE_A_B_C", "role:builder", "game:a")] and got["could_not_look"] is None, got)
    with patch.object(C, "switches", broken):
        got = M.holds(1)
    check("a store that cannot be read is said", got["could_not_look"] and not got["rows"], got)


def t_every_machine_of_the_plan_is_asked():
    mine, asked = {"limits": [M.row("read here", "FULL", "s")], "could_not_look": []}, []

    def ask(alias):
        asked.append(alias)
        return alias

    with patch.object(M.GN, "machine", lambda *a: "stevedesktop"), patch.object(M, "here", lambda: mine), \
            patch.object(M, "holds", lambda now: {}), patch.object(M, "filler", lambda now: "F"):
        got = M.every({"machines": {"stevedesktop": {"ssh": "self"}, "archmagi": {"ssh": "alias"}}}, 1, ask=ask)["machines"]
    check("each other machine of the plan is asked by its own alias, and Nomad by the filler", got.get("Archmagi") == "alias" and got.get("Nomad") == "F" and len(got) == 3, got)
    check("this machine keeps its own reading and is not asked over ssh", got.get("Guardian") == mine and asked == ["alias"], (got, asked))


def sign_texts(code):
    """-> the fixed texts that `code` puts on a sign: in a `sign=` argument and in the second argument of row() and of sign_of(), each text and each
    name W.X, but nothing that is handed on to another call there."""
    out = []

    def texts(x):
        if isinstance(x, ast.Constant) and isinstance(x.value, str):
            out.append(x.value)
        elif isinstance(x, ast.Attribute) and getattr(x.value, "id", "") == "W":
            out.append(getattr(W, x.attr))
        elif not isinstance(x, (ast.Call, ast.Compare)):
            for y in ast.iter_child_nodes(x):
                texts(y)
    for n in ast.walk(ast.parse(code)):
        if isinstance(n, ast.Call):
            named = getattr(n.func, "id", getattr(n.func, "attr", ""))
            for part in [k.value for k in n.keywords if k.arg == "sign"] + (n.args[1:2] if named in ("row", "sign_of") else []):
                texts(part)
    return out


def t_a_sign_is_whole_plain_words():
    for bad in ("RES FOR AUDIO", "PAUSED AT RES", "NO AUTO SWITCH", "1 IDLE LANE ONLY", "NO NEW RUNS", "PINNED", "AT ITS LINE", "AUD ONLY", "ART/AUDIO ONLY",
                "NO NEW WORK NOW", "ONLY AUDIO...", "RES USED UP", "LINE USED UP", "PIN USED UP", "LANE USED UP", "AUD USED UP", "fable USED UP", "+", "+ +", "", None):
        check("refused on a sign: %r" % (bad,), bool(W.fault(bad)), W.fault(bad))
    for good in ("AUDIO ONLY", "ART ONLY", "NO DESIGN", "ART + AUDIO ONLY", "5-HOUR LIMIT", "NO IDLE PLAY", "FABLE USED UP", "USED UP"):
        check("a whole plain sign stands: %s" % good, W.fault(good) is None, W.fault(good))
    import account_limits as AL
    kinds = list(AP.job_kinds())
    check("each kind of work has its plain word", set(W.KINDS) == set(kinds), (W.KINDS, kinds))
    some = [list(s) for n in range(1, len(kinds) + 1) for s in itertools.combinations(kinds, n)]
    made = {AL.sign_of(s, W.STOPPED) for s in some} | {W.only(s) for s in some} | {W.only(["singing"]), W.none_of(["singing"])} | {
        W.model_used_up(m) for m in ("Fable", "Opus", "Sonnet only", "")}
    check("each set of kinds of work gives a sign of whole plain words", not [W.fault(s) for s in made if W.fault(s)], [W.fault(s) for s in made])
    check("one kind left, one kind refused, all refused", [AL.sign_of([k for k in kinds if k != "audio"], "x"), AL.sign_of(["other"], "x"), AL.sign_of(kinds, W.STOPPED)] == [
        "AUDIO ONLY", "NO GENERAL WORK", "STOPPED"])
    for f in (M.__file__, AL.__file__):
        with open(f, encoding="utf-8") as h:
            got = sign_texts(h.read())
        check("each sign that %s can give is whole plain words" % os.path.basename(f), len(got) >= 6 and not [s for s in got if W.fault(s)], [W.fault(s) for s in got])
    check("the look through the code finds a sign of the old form", [bool(W.fault(s)) for s in sign_texts('limit("x", sign="RES FOR %s" % k); row(a, "FULL", s)')] == [True, False])
    empty_got = {"kinds": [], "live": {AP.GN.show_machine(AP.GN.machine()): {}}, "accounts": {}, "could_not_look": {}}
    bad_machines = {"machines": {"Nomad": {"limits": [{"sign": "1 IDLE LANE ONLY"}], "could_not_look": []}},
                    "holds": {"rows": [], "could_not_look": None}}
    check("./acct limits --check names a sign of the old form", any("RES FOR AUDIO" in x for x in AL.unshown({**empty_got,
          "accounts": {"agy": [{"sign": "RES FOR AUDIO"}]}}, {"accounts": {"agy": {"kind": "meter"}}}, ask=None)))
    check("./acct limits --check names a machine sign of the old form", any("1 IDLE LANE ONLY" in x for x in AL.unshown(
          {**empty_got, **bad_machines}, {"accounts": {}}, ask=None)))
    with patch.object(AL, "gather", lambda p, f: dict(empty_got)), patch.object(M, "every", lambda p, now: bad_machines), patch("builtins.print"):
        rc = AL.main({"accounts": {}}, {"now": 1}, check=True)
    check("./acct limits --check loads machine signs before checking", rc == AP.NO, rc)


def main():
    for t in (t_a_machine_says_each_refusal_of_its_gates, t_a_gate_that_cannot_look_is_said_and_never_no_limit, t_another_machine_answers_for_itself,
              t_nomad_says_the_idle_fillers_last_answer, t_each_hold_but_all_is_listed, t_every_machine_of_the_plan_is_asked, t_a_sign_is_whole_plain_words):
        t()
    print("\nselftest_machine_limits: %d FAIL" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
