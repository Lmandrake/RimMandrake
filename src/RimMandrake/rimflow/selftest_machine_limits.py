#!/usr/bin/env python3
"""selftest: what each machine refuses to start now, for the screen (machine_limits.py; page
design/specs/2026-12-30-machine-limits/boundary.md, one t_ function for each promise). Every gate is a stand-in here:
no load, no store, no ssh.

    python3 src/RimMandrake/rimflow/selftest_machine_limits.py
"""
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
                                  ("a drain of its account", dict(gate=(AP.NO, "NO: draining", "decider")), "NO NEW RUNS", "draining")):
        got = here(**kw)
        check("%s refuses: the sign is %s and it says why" % (name, want), signs(got) == [want] and words in got["limits"][0]["what"] and not got["could_not_look"], got)
    got = here(reading=FULL, closed="x", switch="y", gate=(AP.NO, "NO: z", "decider"))
    check("each refusal has its own limit", signs(got) == ["FULL", "CLOSED", "PIPELINE ONLY", "NO NEW RUNS"], got)


def t_a_gate_that_cannot_look_is_said_and_never_no_limit():
    got = here(reading={"could_not_look": "planted"})
    check("a load that cannot be read is said and refuses nothing", not got["limits"] and "planted" in got["could_not_look"][0], got)
    got = here(closed=MC._unreadable_text("planted"), switch=HWS.UNREADABLE + " (planted)")
    check("a hold and a switch that cannot be read are said", not got["limits"] and len(got["could_not_look"]) == 2, got)
    got = here(gate=(AP.COULD_NOT_LOOK, "COULD NOT LOOK: an old notice", "follower"))
    check("a following machine with an old notice starts nothing, and says that it could not look", signs(got) == ["NO NEW RUNS"] and got["could_not_look"], got)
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
    check("one lane plays and no further one may: the sign says one", signs(got) == ["1 IDLE LANE ONLY"], got)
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


def main():
    for t in (t_a_machine_says_each_refusal_of_its_gates, t_a_gate_that_cannot_look_is_said_and_never_no_limit, t_another_machine_answers_for_itself,
              t_nomad_says_the_idle_fillers_last_answer, t_each_hold_but_all_is_listed, t_every_machine_of_the_plan_is_asked):
        t()
    print("\nselftest_machine_limits: %d FAIL" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
