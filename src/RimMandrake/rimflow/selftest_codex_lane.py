#!/usr/bin/env python3
"""selftest_codex_lane.py: the promises of design/specs/2026-11-27-codex-lane/boundary.md, one test each.

Item RIMMANDRAKE_BUILD_CODEX_LANE_WHEN_CLAUDE_ROOM_IS_SHORT. Every test drives the real codex_lane functions and the
real list_dispatch.tick with a fake notice, a fake Codex advice, a fake Codex, a fake check and fake launchers. No test
reads the live account plan, sends a Codex job or starts a unit.
"""
import json
import os
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

os.environ.setdefault("RM_UNDER_SELFTEST", "1")
_TMP = tempfile.mkdtemp(prefix="selftest_codex_lane_")
os.environ["RM_LIST_DISPATCH_DIR"] = os.path.join(_TMP, "list_dispatch")
os.environ["RM_DISPATCHER_STATE"] = os.path.join(_TMP, "dispatcher")   # the tick's dead-run chore reads every run
# record of the state folder: on the live one, 58,000 opens a run on Archmagi (census 2026-11-28, wsl_move.md)
os.environ["RM_OPS_WATCH_DIR"] = os.path.join(_TMP, "ops_watch")   # a refused Codex call appends to codex_refusals.jsonl there

# --at REV: codex_lane.py as that commit held it (the class guard of OPS_WORKER_CLONE_POOL_RESTORE_HMOQ_PBAL: red at
# a9dfcca074^, where a tick that voided a killed unit's try kept its clone)
if "--at" in sys.argv[:-1]:
    import subprocess as _sp
    _old = _sp.run(["git", "show", "%s:src/RimMandrake/rimflow/codex_lane.py" % sys.argv[sys.argv.index("--at") + 1]],
                   cwd=REPO, capture_output=True, check=True).stdout
    _at = os.path.join(_TMP, "at")
    os.makedirs(_at)
    with open(os.path.join(_at, "codex_lane.py"), "wb") as _f:
        _f.write(_old.replace(b'HERE = os.path.dirname(os.path.abspath(__file__))', ('HERE = %r' % HERE).encode()))
    sys.path.insert(0, _at)

import codex_lane as CL  # noqa: E402
import fresh_reader as FR  # noqa: E402
import list_dispatch as LD  # noqa: E402

NOW = 1795800000.0
CHECK = "cmd:python3 src/RimMandrake/rimflow/selftest_some_tool.py"


def notice(why="system live at 79% (line 5%): it stays. Next: none (no account can take over: it waits for a reset)",
           state="none", account_end=False, age_s=60, now=NOW, **more):
    import account_plan as AP
    return dict({"state": state, "at": AP.iso(now - age_s), "account": "system", "line": 5, "pct_left": 79.0,
                 "why": why, "drain": False, "account_end": account_end}, **more)


AMPLE = notice(why="system live at 79% (line 5%): it stays. Next: lukas at about 3 PM PST")
OK_ADV = {"state": "OK", "why": "yes: codex has 80% left, over its 25% line"}


def item(**kw):
    d = {"state": "open", "effect": CHECK, "verdict": "fails", "out": "FAIL t_x", "title": "Fix the tool",
         "mod_work": {"mod": None}, "mod": None, "off": False, "held": False, "blocked": False, "wait_until": None,
         "claimed": None, "home": "pipeline:tools", "events": 3, "depth": 0, "needs": "offline"}
    d.update(kw)
    return d


def cfg(**lane):
    c = LD.load_cfg()
    c["codex_lane"] = dict(c.get("codex_lane") or {}, enabled=True, **lane)
    c["hosts"] = {}
    return c


def facts(items):
    return {"items": items, "runs": {}, "other_live": 0, "systems": None, "onboard": None, "load": 1.0,
            "cores": 14, "recent": None, "hosts": {}, "pool": None}


class Fx(object):
    """The fakes of one tick: what was launched, sent and noted."""
    def __init__(self, room=None, adv=None):
        self.claude, self.codex, self.landers, self.notes = [], [], [], []
        self.room = room if room is not None else notice()
        self.adv = adv if adv is not None else OK_ADV

    def tick_fx(self, items):
        return {"facts": lambda st: facts(items), "account": lambda: (True, ""),
                "launch": lambda *a, **k: (self.claude.append(a[0]) or (0, "DETACHED u-%s" % a[0], "u-%s" % a[0])),
                "codex_notice": lambda: self.room, "codex_advice": lambda: self.adv,
                "codex_launch": lambda iid, job: (self.codex.append(iid) or (0, "ok", "rm-codex-lane-%s" % iid)),
                "codex_alive": lambda unit: True,
                "patch_check": lambda path: (True, ""),
                "codex_lander": lambda iid, brief: (self.landers.append((iid, brief)) or (0, "DETACHED l", "l-" + iid)),
                "need": lambda *a, **k: None}


def fresh_state():
    d = os.environ["RM_LIST_DISPATCH_DIR"]
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)


def tick(items, fxo, **lane):
    fresh_state()
    return LD.tick(cfg(**lane), True, fx=fxo.tick_fx(items), now=NOW)


# ---- the promises ---------------------------------------------------------------------------------------------------

def t_room_short_sends_a_proven_ticket_to_codex():
    for why, kw in (("no account can take over", {}),
                    ("the fleet is stopped", {"state": "stop", "why": "hard stop"}),
                    ("the live account is at its line", {"state": "soft", "account_end": True, "why": "at its line"})):
        fxo = Fx(room=notice(**kw))
        rd = tick({"A": item()}, fxo)
        assert fxo.codex == ["A"], (why, fxo.codex, rd["items"])
        assert fxo.claude == [], (why, "the Claude lane launched it too", fxo.claude)
        assert rd["items"]["A"]["decision"] == "codex_sent", (why, rd["items"]["A"])
    # a dry tick sends nothing and says what it would do
    fresh_state()
    fxo = Fx()
    rd = LD.tick(cfg(), False, fx=fxo.tick_fx({"A": item()}), now=NOW)
    assert fxo.codex == [] and rd["items"]["A"]["decision"] == "would_codex", rd["items"]["A"]
    # the same item, check by an acceptance script
    fxo = Fx()
    tick({"B": item(effect="cmd:python3 design/specs/x/thing_accept.py")}, fxo)
    assert fxo.codex == ["B"], fxo.codex
    # the room reading is what the account plan writes: the phrase it matches stays in account_plan.py
    with open(os.path.join(REPO, "src", "RimMandrake", "Utils", "account_plan.py"), encoding="utf-8") as f:
        assert CL.NO_TAKEOVER in f.read(), "account_plan.py no longer says %r: codex_lane.room reads it" % CL.NO_TAKEOVER


def t_a_fresh_reader_ticket_stays_with_the_claude_lane():
    sha = "da73cbc922e6053502f6a73143b74ef8d1bec958"
    paths = ["src/RimMandrake/rimflow/codex_lane.py", "src/RimMandrake/rimflow/selftest_codex_lane.py"]
    iid = FR.ticket_id(sha)
    reader = item(title=FR.title(sha, paths, "another run"), effect=FR.effect(sha, paths))
    fxo = Fx()
    # The Claude lane's brief for a reader ticket reads each page's states (fresh_reader.pages), and the real read RUNS
    # the tests file it names: here that is this file, which would run itself without end (368 copies and an OOM kill
    # in a publish's tree check, 2026-11-28). So the page read is faked, and the test says it was asked.
    asked, real = [], FR.pages
    FR.pages = lambda ps, runner=None: asked.append(list(ps)) or {}
    try:
        tick({iid: reader}, fxo)
    finally:
        FR.pages = real
    assert fxo.codex == [] and fxo.claude == [iid], (fxo.codex, fxo.claude)
    assert asked == [paths], "the reader brief read the pages through fresh_reader.pages once: %r" % (asked,)


def t_a_member_of_a_live_bundle_or_run_is_never_sent():
    """RIMMANDRAKE_KEEP_CODEX_LANE_OFF_LIVE_BUNDLE_MEMBERS: on 2026-11-27 the lane sent four members of the live bundle
    WB-cause-RIMMANDRAKE-ORDER-TEN-SLOW-ACTION-FIXES-PAGE-FILED-NONE-20261127-185008 to Codex while the bundle's run
    worked them; two implementations of each landed on the same files."""
    for why, runs in (("a live bundle's member", {"A": {"bundle": "WB-x", "live": []}}),
                      ("a live run's item", {"A": {"live": ["rm-detached-a"]}}),
                      ("the runs could not be read", None)):
        fxo = Fx()
        items = {"A": item()}

        def fx_facts(st, items=items, runs=runs):
            f = facts(items)
            f["runs"] = runs
            return f
        tf = fxo.tick_fx(items)
        tf["facts"] = fx_facts
        fresh_state()
        LD.tick(cfg(), True, fx=tf, now=NOW)
        assert fxo.codex == [], (why, "sent to Codex", fxo.codex)


def t_codex_room_sends_whatever_the_claude_room():
    """His order by card, 2026-12-01 about 9:24 AM PST: "For CODEX, BURN BABY BURN! We should have been using it harder."
    The lane sent only while the Claude room was short; an ample room, or a notice that could not be read, now sends
    too. Codex's own leave line (his codex share is left) is the only room that decides a send."""
    for room in (AMPLE, notice(age_s=3600), {}, None, notice(could_not_look=True)):
        fxo = Fx(room=room if room is not None else {})
        if room is None:
            fxo.room = None
        rd = tick({"A": item()}, fxo)
        assert fxo.codex == ["A"], ("Codex has room and the lane sent nothing", room, fxo.codex, rd["items"]["A"])
        assert fxo.claude == [], (room, "the Claude lane launched it too", fxo.claude)
    st, _w = CL.room(AMPLE, NOW)
    assert st == CL.AMPLE, st
    st, w = CL.room(notice(age_s=3600), NOW)
    assert st == CL.COULD_NOT_LOOK and "min" in w, (st, w)


def t_a_mod_ticket_is_never_sent():
    cases = {"M1": item(mod_work={"mod": "FlowWorks"}), "M2": item(mod="FlowWorks"),
             "M3": item(home="mod:FlowWorks"), "M4": item(mod_work={"mod": None, "unreadable": "no mod list"})}
    for iid, it in cases.items():
        fxo = Fx()
        tick({iid: it}, fxo)
        assert fxo.codex == [], (iid, fxo.codex)
    ok, why = CL.eligible(item(home="mod:FlowWorks"), CL.check_rx(cfg()), NOW)
    assert not ok and "mod" in why, why
    # and the other tickets the lane never offers: a check that is not a test, a parked one, a game check
    for it in (item(effect="path-has:design/x.md::y"), item(blocked=True), item(wait_until=NOW + 3600),
               item(needs="game-up"), item(off=True), item(verdict="holds"), item(claimed="doing under X")):
        assert not CL.eligible(it, CL.check_rx(cfg()), NOW)[0], it


def t_a_parked_ticket_is_never_sent():
    # the shape the tick writes (start_check.block_facts): a block on an OPEN item is `waits_on` with `blocked` False.
    # 2026-11-30 2:01 AM PST: two such tickets went to Codex (RIMMANDRAKE_FILE_TICKET_WITH_ITS_BLOCK_LANE_TOOK_THREE_EARLY)
    cases = {"W1": item(waits_on=["RIMMANDRAKE_BUILD_THE_TABLE_FIRST"]), "W2": item(blocked=True),
             "W3": item(wait_until=NOW + 3600)}
    for iid, it in cases.items():
        ok, why = CL.eligible(it, CL.check_rx(cfg()), NOW)
        assert not ok and "parked" in why, (iid, why)
        fxo = Fx()
        tick({iid: it}, fxo)
        assert fxo.codex == [], (iid, "sent to Codex while parked", fxo.codex)
    # the real tick facts: a ticket blocked on an open item reads waits_on, blocked False (the shape tested above)
    import model as LM
    from rimflow import priority as PR
    a = LM.Item("A", 0)
    a.state, a.blocked, a.blocked_on, a.blocked_kind = "proposed", True, "B", "item"
    b = LM.Item("B", 1)
    b.state = "proposed"

    class W(object):
        items = {"A": a, "B": b}
    assert PR.block_holds(W, a, NOW)
    import start_check as SC
    assert SC.block_facts(W, a, NOW) == (["B"], False), SC.block_facts(W, a, NOW)
    # an unparked ticket still goes (a wait that has passed, an empty waits_on)
    assert CL.eligible(item(waits_on=[], wait_until=NOW - 60), CL.check_rx(cfg()), NOW)[0]


def t_a_parked_tickets_result_is_not_landed():
    tmp = tempfile.mkdtemp(dir=_TMP)
    job = _job(tmp)
    assert CL.work(job, _work_fx(tmp, "holds")[1])["state"] == "built"
    for park in ({"waits_on": ["RIMMANDRAKE_BUILD_THE_TABLE_FIRST"]}, {"blocked": True}, {"wait_until": NOW + 3600}):
        fresh_state()
        st = {"codex_lane": {"items": {"A": {"state": "sent", "job": job, "unit": "u", "at": NOW - 60}}}}
        LD._write(os.path.join(LD.sdir(), "state.json"), st)
        fxo = Fx()
        LD.tick(cfg(), True, fx=fxo.tick_fx({"A": item(**park)}), now=NOW)
        assert fxo.landers == [], (park, "a lander for a parked ticket", fxo.landers)
        assert fxo.codex == [], (park, fxo.codex)
        rec = LD._read(os.path.join(LD.sdir(), "state.json"), {})["codex_lane"]["items"]["A"]
        assert rec["state"] == "built", (park, rec)
        # unparked at a later tick: its one lander goes
        fxo2 = Fx()
        LD.tick(cfg(), True, fx=fxo2.tick_fx({"A": item()}), now=NOW + 600)
        assert len(fxo2.landers) == 1, (park, fxo2.landers)


def _job(tmp, effect=CHECK):
    job = os.path.join(tmp, "job")
    os.makedirs(job, exist_ok=True)
    with open(os.path.join(job, "job.json"), "w", encoding="utf-8") as f:
        json.dump({"item": "A", "effect": effect, "title": "Fix the tool", "out": "FAIL t_x"}, f)
    return job


def _work_fx(tmp, verdict, diff="diff --git a/x b/x\n+fix\n", gate=0, codex_err=False):
    clone = os.path.join(tmp, "clone")
    os.makedirs(clone, exist_ok=True)
    seen = {"notes": [], "codex": 0, "env": None}

    def codex(cwd, prompt, result, events, spend):
        seen["codex"] += 1
        seen["env"] = {k: os.environ.get(k) for k in CL.SANDBOX_KEYS}
        seen["prompt"] = prompt
        return {"is_error": codex_err, "result": "Codex TRANSPORT (no route)" if codex_err else "done"}
    return seen, {"gate": lambda: gate, "clone": lambda iid, job: clone, "codex": codex,
                  "diff": lambda c, p: (open(p, "w").write(diff), diff)[1],
                  "check": lambda effect, root: (verdict, "out of the check"),
                  "note": lambda iid, text: seen["notes"].append(text) or 0}


def t_a_result_that_fails_its_check_is_not_landed():
    tmp = tempfile.mkdtemp(dir=_TMP)
    job = _job(tmp)
    seen, wfx = _work_fx(tmp, "fails")
    res = CL.work(job, wfx)
    assert res["state"] == "failed" and "check" in res["why"], res
    assert seen["notes"] and "not landed" in seen["notes"][0], seen["notes"]
    # an empty diff is no result either
    tmp2 = tempfile.mkdtemp(dir=_TMP)
    res2 = CL.work(_job(tmp2), _work_fx(tmp2, "holds", diff="")[1])
    assert res2["state"] == "failed" and "nothing" in res2["why"], res2
    # the next tick reads the failed result: no lander, and the Claude lane takes the item again
    fresh_state()
    st = {"codex_lane": {"items": {"A": {"state": "sent", "job": job, "unit": "u", "at": NOW - 60}}}}
    LD._write(os.path.join(LD.sdir(), "state.json"), st)
    fxo = Fx()
    rd = LD.tick(cfg(), True, fx=fxo.tick_fx({"A": item()}), now=NOW)
    assert fxo.landers == [], fxo.landers
    assert fxo.codex == [] and fxo.claude == ["A"], (fxo.codex, fxo.claude, rd["items"]["A"])


def t_his_codex_share_is_left():
    for adv in ({"state": "LINE", "why": "NO: codex has 24% left, at or under its 25% line"},
                {"state": "UNMEASURED", "why": "COULD NOT LOOK: no timed pass has read codex"}):
        fxo = Fx(adv=adv)
        rd = tick({"A": item()}, fxo)
        assert fxo.codex == [], (adv, fxo.codex)
        assert fxo.claude == ["A"], (adv, fxo.claude, rd["items"]["A"])
    # the work unit asks the gate again at send time: a line reached meanwhile sends no job
    tmp = tempfile.mkdtemp(dir=_TMP)
    seen, wfx = _work_fx(tmp, "holds", gate=4)
    res = CL.work(_job(tmp), wfx)
    assert seen["codex"] == 0 and res["state"] == "void", (seen, res)
    # the lane's own gate: a blind line sends nothing, the line refuses, over the line goes
    import codex_advice
    real = codex_advice.advice
    try:
        for state, want in (("UNMEASURED", 2), ("OK", 0)):
            codex_advice.advice = lambda s=state: {"state": s, "why": "fake %s" % s}
            assert CL.gate() == want, (state, CL.gate())
        codex_advice.advice = lambda: {"state": "LINE", "why": "fake line"}
        real_rec = codex_advice._record
        codex_advice._record = lambda *a: None
        try:
            assert CL.gate() == codex_advice.EXIT_LINE
        finally:
            codex_advice._record = real_rec
    finally:
        codex_advice.advice = real
    # a review asks the same gate
    sent = []
    r = CL.review(["src/RimMandrake/rimflow/codex_lane.py"], {"gate": lambda: 4, "consult": lambda *a: sent.append(a)})
    assert r["state"] == "refused" and not sent, r


def t_an_ordered_ticket_waits_at_the_codex_line():
    reading = CL.plan(cfg(), {}, facts({"A": item(provider="codex"), "B": item()}), NOW,
                      (CL.AMPLE, ""), (False, "Codex is at its leave line"), (True, ""), lambda _: True)
    assert reading["send"] == [] and reading["take"] == ["A"], reading
    row, = reading["rows"]
    assert row["decision"] == "codex_order_waits" and "leave line" in row["why"], row


def t_a_failed_ticket_ordered_to_codex_stays_with_codex():
    failure = "its check still fails in Codex's clone"
    cst = {"items": {"A": {"state": "failed", "kind": "build", "why": failure}}}
    offered = facts({"A": item(provider="codex")})
    out = CL.plan(cfg(), cst, offered, NOW, (CL.AMPLE, ""), (True, ""), (True, ""), lambda _: False)
    assert out["take"] == ["A"] and not CL.take_out(offered, out["take"])["items"], out
    row, = out["rows"]
    assert row["decision"] == "codex_order_waits" and failure in row["why"], row
    assert out["send"] == [] and out["land"] == [], out


STALE_ADV = {"state": "UNMEASURED", "why": "COULD NOT LOOK: codex reads ESTIMATE (last reading 9.2 h old: a floor)"}


def t_a_stale_codex_reading_is_probed_at_the_next_tick():
    """RIMMANDRAKE_REFRESH_CODEX_READING_WHEN_STALE_LANE_SENT_NOTHING_NINE_HOURS: on 2026-11-30 the reading was 9.2 h
    old, the lane said COULD NOT LOOK at Codex's leave line and held 36 tickets until a hand gpt_consult call."""
    def run(items, adv_after, stale=True, probe_ok=True, apply=True, prior=None):
        fxo = Fx(adv=STALE_ADV)
        probes = []

        def probe():
            probes.append(1)
            if not probe_ok:
                raise RuntimeError("codex down")
            fxo.adv = adv_after
        f = fxo.tick_fx(items)
        f.update(codex_stale=lambda: stale, codex_probe=probe)
        fresh_state()
        if prior is not None:
            with open(os.path.join(os.environ["RM_LIST_DISPATCH_DIR"], "state.json"), "w") as fh:
                json.dump({"codex_lane": prior}, fh)
        rd = LD.tick(cfg(), apply, fx=f, now=NOW)
        return fxo, probes, rd
    # a ready ticket and a stale reading: one probe, the advice is read again, and the ticket goes to Codex
    fxo, probes, rd = run({"A": item()}, OK_ADV)
    assert probes == [1], ("the lane took no fresh reading", probes, rd["items"].get("A"))
    assert fxo.codex == ["A"], ("the fresh reading did not send the ready ticket", fxo.codex, rd["items"].get("A"))
    # the fresh reading says his line is reached: one probe, nothing is sent
    fxo, probes, rd = run({"A": item()}, {"state": "LINE", "why": "NO: codex has 24% left, at or under its 25% line"})
    assert probes == [1] and fxo.codex == [] and fxo.claude == ["A"], (probes, fxo.codex, fxo.claude)
    # no ticket ready: the stale reading is probed all the same, at this tick. RIMMANDRAKE_BURN_CODEX_LANE_FULL_RATE_IT_
    # SAT_IDLE_SEVEN_HOURS: on 2026-12-01 the lane read COULD NOT LOOK from 1:54 to 9:40 AM PST and never probed (its
    # state held no probe record), because no ticket was ready; a stale reading must cost at most one tick
    fxo, probes, rd = run({"A": item(verdict="holds")}, OK_ADV)
    assert probes == [1] and fxo.codex == [], ("a stale reading was not probed with no ticket ready", probes, fxo.codex)
    fxo, probes, rd = run({}, OK_ADV)
    assert probes == [1], ("a stale reading was not probed with no ticket at all", probes)
    # the Claude room does not decide the probe: an ample room probes too
    fxo = Fx(adv=STALE_ADV, room=AMPLE)
    f, probes = fxo.tick_fx({"A": item()}), []
    f.update(codex_stale=lambda: True, codex_probe=lambda: probes.append(1))
    fresh_state()
    LD.tick(cfg(), True, fx=f, now=NOW)
    assert probes == [1], ("a stale reading was not probed while the Claude room is ample", probes)
    # a blind advice whose meter is not stale (no plan, a broken reader): a probe cures nothing, so none is sent
    fxo, probes, rd = run({"A": item()}, OK_ADV, stale=False)
    assert probes == [] and fxo.codex == [], (probes, fxo.codex)
    # a blind advice for another cause (no plan file): a probe cures nothing, so none is sent
    fxo = Fx(adv={"state": "UNMEASURED", "why": "COULD NOT LOOK: NONE: no plan file at /x/plan.json; repair: ./acct init"})
    f, probes = fxo.tick_fx({"A": item()}), []
    f.update(codex_stale=lambda: True, codex_probe=lambda: probes.append(1))
    fresh_state()
    LD.tick(cfg(), True, fx=f, now=NOW)
    assert probes == [] and fxo.codex == [], ("a probe for a blindness it cannot cure", probes, fxo.codex)
    # the phrase the lane matches is the one account_plan.can_use writes for a reading that is not MEASURED
    with open(os.path.join(REPO, "src", "RimMandrake", "Utils", "account_plan.py"), encoding="utf-8") as fh:
        ap = fh.read()
    assert '"COULD NOT LOOK: %s reads %s (%s)"' in ap and '"MEASURED" if ok else "ESTIMATE"' in ap, \
        "account_plan.py no longer writes %r for a stale Codex reading: codex_lane.refresh reads it" % CL.READING_BLIND
    # a dry tick spends nothing
    fxo, probes, rd = run({"A": item()}, OK_ADV, apply=False)
    assert probes == [] and fxo.codex == [], (probes, fxo.codex)
    # a probe that fails sends nothing, and the next tick inside PROBE_SPACING_S sends no second probe
    fxo, probes, rd = run({"A": item()}, OK_ADV, probe_ok=False)
    assert probes == [1] and fxo.codex == [] and fxo.claude == ["A"], (probes, fxo.codex, fxo.claude)
    fxo, probes, rd = run({"A": item()}, OK_ADV, prior={"probe": {"at": NOW - 60, "ok": False}})
    assert probes == [] and fxo.codex == [], ("a second probe inside the spacing", probes)
    fxo, probes, rd = run({"A": item()}, OK_ADV, prior={"probe": {"at": NOW - CL.PROBE_SPACING_S - 1, "ok": False}})
    assert probes == [1] and fxo.codex == ["A"], ("no probe after the spacing", probes, fxo.codex)


def t_a_passing_result_gets_one_sonnet_lander():
    tmp = tempfile.mkdtemp(dir=_TMP)
    job = _job(tmp)
    seen, wfx = _work_fx(tmp, "holds")
    res = CL.work(job, wfx)
    assert res["state"] == "built", res
    fresh_state()
    st = {"codex_lane": {"items": {"A": {"state": "sent", "job": job, "unit": "u", "at": NOW - 60}}}}
    LD._write(os.path.join(LD.sdir(), "state.json"), st)
    fxo = Fx()
    rd = LD.tick(cfg(), True, fx=fxo.tick_fx({"A": item()}), now=NOW)
    assert len(fxo.landers) == 1 and fxo.claude == [] and fxo.codex == [], (fxo.landers, fxo.claude, fxo.codex)
    brief = fxo.landers[0][1]
    for want in (os.path.join(job, "patch.diff"), CHECK, "roles/code_review.md", "./publish"):
        assert want in brief, want
    assert rd["items"]["A"]["decision"] == "codex_landing", rd["items"]["A"]
    # the next tick launches no second lander
    fxo2 = Fx()
    LD.tick(cfg(), True, fx=fxo2.tick_fx({"A": item()}), now=NOW + 600)
    assert fxo2.landers == [], fxo2.landers
    assert CL.LANDER_MODEL == "sonnet"
    # a built result whose ticket closed meanwhile gets no lander
    fresh_state()
    st = {"codex_lane": {"items": {"A": {"state": "built", "job": job, "unit": "u", "at": NOW - 60}}}}
    LD._write(os.path.join(LD.sdir(), "state.json"), st)
    fxo3 = Fx()
    LD.tick(cfg(), True, fx=fxo3.tick_fx({}), now=NOW)
    assert fxo3.landers == [], fxo3.landers


def t_one_try_per_ticket():
    fresh_state()
    st = {"codex_lane": {"items": {"A": {"state": "failed", "job": "/nope", "at": NOW - 900}}}}
    LD._write(os.path.join(LD.sdir(), "state.json"), st)
    fxo = Fx()
    LD.tick(cfg(), True, fx=fxo.tick_fx({"A": item()}), now=NOW)
    assert fxo.codex == [] and fxo.claude == ["A"], (fxo.codex, fxo.claude)
    # a unit that died with no result: void, no try spent, sent again
    fresh_state()
    st = {"codex_lane": {"items": {"A": {"state": "sent", "job": os.path.join(_TMP, "none"), "unit": "dead",
                                         "at": NOW - 900}}}}
    LD._write(os.path.join(LD.sdir(), "state.json"), st)
    fxo = Fx()
    fx = fxo.tick_fx({"A": item()})
    fx["codex_alive"] = lambda unit: False
    LD.tick(cfg(), True, fx=fx, now=NOW)
    assert fxo.codex == [] and fxo.claude == [], ("voided this tick, sent next", fxo.codex, fxo.claude)
    fxo = Fx()
    LD.tick(cfg(), True, fx=fxo.tick_fx({"A": item()}), now=NOW + 600)
    assert fxo.codex == ["A"], fxo.codex
    # two system failures in a row: the lane stops trying and says so
    cst = {"items": {"A": {"state": "void", "voids": 2, "why": "unit gone"}}}
    out = CL.plan(cfg(), cst, facts({"A": item()}), NOW, (CL.SHORT, ""), (True, ""), (True, ""), lambda u: True)
    assert "A" not in out["send"] and "A" not in out["take"], out
    # max_live: a third ticket waits for a Codex slot and is not given to Claude
    fresh_state()
    fxo = Fx()
    rd = LD.tick(cfg(max_live=2), True, fx=fxo.tick_fx({"A": item(), "B": item(), "C": item()}), now=NOW)
    assert sorted(fxo.codex) == ["A", "B"] and fxo.claude == [], (fxo.codex, fxo.claude)
    assert rd["items"]["C"]["decision"] == "codex_waits", rd["items"]["C"]


def t_two_failed_launches_return_the_ticket_to_claude():
    fresh_state()
    fxo = Fx()
    fx = fxo.tick_fx({"A": item()})

    def refused_launch(iid, job):
        fxo.codex.append(iid)
        return 75, "unit start refused", None

    fx["codex_launch"] = refused_launch
    for n in range(2):
        now = NOW + 600 * n
        fxo.room = notice(now=now)
        rd = LD.tick(cfg(), True, fx=fx, now=now)
        assert rd["items"]["A"]["decision"] == "codex_launch_failed", rd["items"]["A"]
    now = NOW + 1200
    fxo.room = notice(now=now)
    rd = LD.tick(cfg(), True, fx=fx, now=now)
    assert fxo.codex == ["A", "A"] and fxo.claude == ["A"], (fxo.codex, fxo.claude)
    assert rd["counts"].get("codex_stopped") == 1, rd["counts"]


def t_the_codex_child_reads_no_real_state():
    tmp = tempfile.mkdtemp(dir=_TMP)
    job = _job(tmp)
    seen, wfx = _work_fx(tmp, "holds")
    CL.work(job, wfx)
    for k in CL.SANDBOX_KEYS:
        v = seen["env"].get(k)
        assert v and v.startswith(os.path.join(job, "sandbox")), (k, v)
    assert "./publish" in seen["prompt"] and "Never" in seen["prompt"], seen["prompt"][:400]
    # the scratch clone is made under the lane's seat, never UNKNOWN (seen on Archmagi 2026-11-27 12:51 PM PST)
    calls = []
    real = CL.subprocess.run
    try:
        class R(object):
            returncode, stdout, stderr = 1, "", "fake"
        CL.subprocess.run = lambda argv, **kw: calls.append(kw.get("env") or {}) or R()
        try:
            CL.make_clone("A", job)
        except RuntimeError:
            pass
    finally:
        CL.subprocess.run = real
    assert calls and calls[0].get("RM_SEAT") == "BENCH", calls


def t_review_goes_by_code_review_brief():
    sent, judged = [], []

    def consult(argv):
        sent.append(argv)
        out = argv[argv.index("--out") + 1]
        with open(out, "w", encoding="utf-8") as f:
            f.write('{"id": "x", "class": "polish"}\n')
        return 0, "[consult] receipt job 20261201-codex-77\n[consult] answered in 12s"
    r = CL.review(["src/RimMandrake/rimflow/codex_lane.py"],
                  {"gate": lambda: 0, "consult": consult, "lander": lambda iid, brief: judged.append(brief) or (0, "", "u"),
                   "jobs": os.path.join(_TMP, "reviews")})
    assert r["state"] == "judging", r
    argv = sent[0]
    files = [argv[i + 1] for i, a in enumerate(argv) if a == "-f"]
    assert "src/RimMandrake/rimflow/codex_lane.py" in files, files
    assert "design/specs/2026-11-27-codex-lane/boundary.md" in files, files
    with open(argv[argv.index("--prompt-file") + 1], encoding="utf-8") as f:
        prompt = f.read()
    assert "A Problem: a significant finding" in prompt, "the prompt carries roles/code_review.md"
    assert len(judged) == 1 and "code_review.md" in judged[0] and r["out"] in judged[0], judged
    # the judge marks each clean file by the job id gpt_consult's receipt names (code_review_status mark-clean
    # --gpt-job): the review folder's own name is no receipt, and every mark by it was refused
    assert "--gpt-job 20261201-codex-77" in judged[0], ("the judge is told a job id with no receipt", judged[0])


REVIEW_PATHS = ["src/RimMandrake/rimflow/codex_lane.py", "design/specs/2026-11-27-codex-lane/boundary.md"]


def review_item(**kw):
    import shlex
    return item(title="Blind review of new machinery: %s (written by rm-detached-x)" % " ".join(REVIEW_PATHS),
                effect="cmd:" + shlex.join(["python3", "src/RimMandrake/rimflow/new_machinery_review.py", "holds"]
                                           + REVIEW_PATHS),
                out="DIRTY  src/RimMandrake/rimflow/codex_lane.py  (never marked clean)", **kw)


def t_the_lane_sends_at_the_burn_rate():
    """Item RIMMANDRAKE_BURN_CODEX_LANE_FULL_RATE_IT_SAT_IDLE_SEVEN_HOURS: Burn Mode read 13.8 Codex points an hour to
    use the week before its reset (2026-12-01 9:35 AM PST), and the lane held 2 Codex units at once. The shipped
    settings send 6 builds and 6 reviews in one tick; one past them waits for a slot; each count names its danger."""
    import shlex
    shipped = LD.load_cfg()     # a test process reads the named settings fixture (fixtures/settings), kept as shipped
    nb = int(shipped["codex_lane"].get("max_live", 2))
    nr = int(shipped["codex_lane"].get("max_live_reviews", 2))
    assert nb >= 6 and nr >= 6, ("the lane's counts are under the burn rate", nb, nr)
    items = {"B%02d" % i: item() for i in range(nb + 1)}
    for i in range(nr + 1):
        p = "src/RimMandrake/rimflow/tool_%02d.py" % i
        items["R%02d" % i] = item(title="Blind review of new machinery: %s (written by rm-x)" % p,
                                  effect="cmd:" + shlex.join(["python3", "src/RimMandrake/rimflow/new_machinery_review.py",
                                                              "holds", p]))
    fxo = Fx()
    rd = tick(items, fxo, max_live=nb, max_live_reviews=nr)
    sent_b = [i for i in fxo.codex if i.startswith("B")]
    sent_r = [i for i in fxo.codex if i.startswith("R")]
    assert len(sent_b) == nb and len(sent_r) == nr, (len(sent_b), len(sent_r), nb, nr)
    waits = [r for r in rd["items"].values() if r.get("decision") == "codex_waits"]
    assert len(waits) == 2 and all("slot" in r["why"] for r in waits), waits
    assert fxo.claude == [], ("a ticket past the slots went to Claude", fxo.claude)
    doc = shipped.get("_codex_lane_doc") or ""
    for want in ("max_live_reviews", "danger", "13.8 points an hour"):
        assert want in doc, ("the settings' doc lacks %r" % want)


def t_a_codex_review_of_new_machinery_ends_in_a_landed_result():
    """Item RIMMANDRAKE_BURN_CODEX_LANE_FULL_RATE_IT_SAT_IDLE_SEVEN_HOURS: a blind review ticket of new machinery
    (check `new_machinery_review.py holds`) went to Codex as a build, whose check reads review records that no build
    writes; 6 such tries ended `failed` (DIRTY ... never marked clean), and tickets whose paths hold no `selftest_`
    were never sent at all. Such a ticket goes by the review route: Codex reads the files, a Sonnet judge marks each
    clean file by the job's receipt, publishes the records and closes the ticket when its check holds."""
    # the tick sends it, as a review, though its check runs no selftest
    fxo = Fx()
    rd = tick({"R": review_item()}, fxo)
    assert fxo.codex == ["R"], ("a review ticket of new machinery was not sent", fxo.codex, rd["items"].get("R"))
    st = LD._read(os.path.join(LD.sdir(), "state.json"), {})
    rec = st["codex_lane"]["items"]["R"]
    assert rec.get("kind") == "review", rec
    with open(os.path.join(rec["job"], "job.json"), encoding="utf-8") as f:
        assert json.load(f).get("kind") == "review"
    # the work unit: no scratch clone, no build; one review by roles/code_review.md, with the receipt's job id
    sent = []

    def consult(argv):
        sent.append(argv)
        with open(argv[argv.index("--out") + 1], "w", encoding="utf-8") as f:
            f.write('{"id": "f1", "class": "polish", "file": "src/RimMandrake/rimflow/codex_lane.py"}\n')
        return 0, "[consult] receipt job codex-job-9\n[consult] answered in 30s"

    def no_clone(*a):
        raise AssertionError("a review made a scratch clone")
    res = CL.work(rec["job"], {"gate": lambda: 0, "consult": consult, "clone": no_clone,
                               "codex": no_clone, "note": lambda *a: 0})
    assert res["state"] == "built" and res.get("gpt_job") == "codex-job-9", res
    files = [sent[0][i + 1] for i, a in enumerate(sent[0]) if a == "-f"]
    assert set(REVIEW_PATHS) <= set(files), files
    with open(sent[0][sent[0].index("--prompt-file") + 1], encoding="utf-8") as f:
        assert "A Problem: a significant finding" in f.read()
    # a page under review brings the code its Code: line names and its tests; a code file brings its page and tests.
    # 2026-12-01 10:34 AM PST: a ticket that named only design/specs/2026-11-29-true-reading-ring/boundary.md sent the
    # page alone, and Codex answered "Only boundary.md was supplied. Please inline model.py, cli.py, and
    # selftest_true_reading_ring.py"
    page = "design/specs/2026-11-27-codex-lane/boundary.md"
    files = CL.review_files([page])
    for want in (page, "src/RimMandrake/rimflow/codex_lane.py", "src/RimMandrake/rimflow/selftest_codex_lane.py"):
        assert want in files, ("a page review lacks %s" % want, files)
    files = CL.review_files(["src/RimMandrake/rimflow/codex_lane.py"])
    for want in (page, "src/RimMandrake/rimflow/selftest_codex_lane.py"):
        assert want in files, ("a code review lacks %s" % want, files)
    # the next tick: one Sonnet judge whose brief marks clean by that job, publishes the records and closes
    fxo2 = Fx()
    LD.tick(cfg(), True, fx=fxo2.tick_fx({"R": review_item()}), now=NOW + 600)
    assert len(fxo2.landers) == 1, fxo2.landers
    brief = fxo2.landers[0][1]
    for want in ("mark-clean", "--gpt-job codex-job-9", res["findings"], "roles/code_review.md",
                 "infrastructure/state/code_review/", "list_effect.py check", " close R ", "fresh_reader.py file --fix",
                 "could not judge"):
        assert want in brief, ("the judge brief lacks %r" % want, brief)
    assert "git apply" not in brief, "a review has no patch to apply"
    # a Codex answer with no receipt id cannot be marked: the try is void, not a result
    tmp = tempfile.mkdtemp(dir=_TMP)
    job = _job(tmp)
    with open(os.path.join(job, "job.json"), "w", encoding="utf-8") as f:
        json.dump({"item": "R", "effect": review_item()["effect"], "title": review_item()["title"], "kind": "review"},
                  f)
    res = CL.work(job, {"gate": lambda: 0, "note": lambda *a: 0,
                        "consult": lambda argv: (open(argv[argv.index("--out") + 1], "w").close() or (0, "answered"))})
    assert res["state"] == "void", res
    # a review ticket whose old build try failed gets one review try; a failed review try is final
    for prior, want in (({"state": "failed", "job": "/nope", "at": NOW - 900}, ["R"]),
                        ({"state": "failed", "kind": "review", "job": "/nope", "at": NOW - 900}, [])):
        fresh_state()
        LD._write(os.path.join(LD.sdir(), "state.json"), {"codex_lane": {"items": {"R": prior}}})
        fxo3 = Fx()
        LD.tick(cfg(), True, fx=fxo3.tick_fx({"R": review_item()}), now=NOW)
        assert fxo3.codex == want, (prior, fxo3.codex)
    # his code review pause (list_dispatch.json code_review_pause, his card of 2026-11-29 'Pause until the reset', so
    # that the Claude account lasts): Codex reads the files, which spends no Claude; the Sonnet judge, which does,
    # waits until the pause lifts. Another switch (a game pause, a family off) sends nothing.
    paused = LD.PAUSE_PREFIX + "his card answer of 6:22 AM PST 2026-11-29: 'Pause until the reset'"
    fxo4 = Fx()
    tick({"R": review_item(off=paused)}, fxo4)
    assert fxo4.codex == ["R"], ("the code review pause held the Codex read, which spends no Claude", fxo4.codex)
    assert not CL.eligible(review_item(off="game work is paused: x"), CL.check_rx(cfg()), NOW)[0]
    assert not CL.eligible(item(off=paused), CL.check_rx(cfg()), NOW)[0], "a build is no review"
    fresh_state()
    st = {"codex_lane": {"items": {"R": {"state": "built", "kind": "review", "job": rec["job"], "unit": "u",
                                         "at": NOW - 60}}}}
    LD._write(os.path.join(LD.sdir(), "state.json"), st)
    fxo5 = Fx()
    rd = LD.tick(cfg(), True, fx=fxo5.tick_fx({"R": review_item(off=paused)}), now=NOW)
    assert fxo5.landers == [] and fxo5.claude == [], ("a judge started under his code review pause", fxo5.landers)
    assert rd["items"]["R"]["decision"] == "codex_built" and "pause" in rd["items"]["R"]["why"], rd["items"]["R"]
    fxo6 = Fx()
    LD.tick(cfg(), True, fx=fxo6.tick_fx({"R": review_item()}), now=NOW + 600)
    assert len(fxo6.landers) == 1, ("no judge once the pause lifted", fxo6.landers)
    # the tick's facts run the check of a review ticket that only the code review pause switches off, so the lane
    # reads it fails (list_dispatch.gather ran no check for an `off` ticket: on 2026-12-01 all 23 such tickets read
    # "its check does not fail now" and the lane sent nothing); any other switch, or a mod's review, runs none
    assert LD.runs_check(dict(review_item(), off=paused), False, None), "a paused review ticket's check is not run"
    for d, why in ((dict(review_item(), off="game work is paused: x"), "game pause"),
                   (dict(item(), off=paused), "a build under the review pause"),
                   (dict(review_item(), off=paused, mod_work={"mod": "FlowWorks"}), "a mod's review"),
                   (dict(review_item()), "a global pause")):
        assert not LD.runs_check(d, why == "a global pause", None), why
    assert LD.runs_check(dict(item()), False, None) and not LD.runs_check(dict(item()), False, "could not look")
    # a fresh reader ticket stays with the Claude lane (t_a_fresh_reader_ticket_stays_with_the_claude_lane); a review
    # ticket of one mod's work waits for that mod's pipeline
    assert not CL.eligible(review_item(home="mod:FlowWorks"), CL.check_rx(cfg()), NOW)[0]


def t_the_scratch_clone_is_freed_when_the_patch_is_saved():
    # a clone that stays holds staged files; the pool alarm calls it stranded after an hour (seen 2026-11-27 22:10)
    for verdict, diff in (("holds", "diff --git a/x b/x\n+fix\n"), ("fails", "diff --git a/x b/x\n+fix\n"),
                          ("holds", "")):
        tmp = tempfile.mkdtemp(dir=_TMP)
        job = _job(tmp)
        seen, wfx = _work_fx(tmp, verdict, diff=diff)
        clone = os.path.join(tmp, "cx-a-123")
        os.makedirs(os.path.join(clone, ".git"))
        wfx["clone"] = lambda iid, j, c=clone: c
        CL.work(job, wfx)
        assert not os.path.exists(clone), ("clone kept", verdict, bool(diff))
        if diff:
            assert os.path.isfile(os.path.join(job, "patch.diff")), "the patch must stay"
        assert CL.clone_of(job) == clone, ("the job folder names its clone", CL.clone_of(job))
    # a path that is no Codex scratch clone is never deleted
    other = os.path.join(tempfile.mkdtemp(dir=_TMP), "precious")
    os.makedirs(other)
    CL.free_clone(other)
    assert os.path.isdir(other), "free_clone deleted a path that is no cx- scratch clone"


def t_the_lane_starts_nothing_over_the_machine_line():
    """While the machine's load is at or over its line (list_dispatch.machine_load: the larger of the 1 and 5 minute
    loads against machine_load_per_core times the cores), the lane starts no Codex unit and no lander; the tickets stay
    the lane's and wait. A load that cannot be read is said and the lane goes on."""
    c = cfg()
    line = float(c["machine_load_per_core"]) * 14
    hot = dict(facts({"A": item()}), load=line)
    out = CL.plan(c, {}, hot, NOW, (CL.SHORT, "short"), (True, ""), (True, ""), lambda u: True)
    assert out["send"] == [] and "A" in out["take"], out
    row = [r for r in out["rows"] if r["item"] == "A"][0]
    assert row["decision"] == "codex_waits" and "line" in row["why"], row
    # a built result waits for its lander too
    cst = {"items": {"B": {"state": "built", "job": "/j", "unit": "u", "at": NOW - 60}}}
    out = CL.plan(c, cst, dict(facts({"B": item()}), load=line + 3), NOW, (CL.SHORT, ""), (True, ""), (True, ""),
                  lambda u: True)
    assert out["land"] == [] and "B" in out["take"], out
    assert [r for r in out["rows"] if r["item"] == "B"][0]["decision"] == "codex_built", out["rows"]
    # the tick: over the line, neither lane starts anything
    fresh_state()
    fxo = Fx()
    fx = fxo.tick_fx({"A": item()})
    fx["facts"] = lambda st: hot
    LD.tick(c, True, fx=fx, now=NOW)
    assert fxo.codex == [] and fxo.claude == [] and fxo.landers == [], (fxo.codex, fxo.claude, fxo.landers)
    # under the line it sends; a load that cannot be read is said on the row and the lane goes on
    for load, said in ((line - 0.5, False), (None, True)):
        out = CL.plan(c, {}, dict(facts({"A": item()}), load=load), NOW, (CL.SHORT, ""), (True, ""), (True, ""),
                      lambda u: True)
        assert out["send"] == ["A"], (load, out)
        row = [r for r in out["rows"] if r["item"] == "A"][0]
        assert bool(row.get("load_could_not_look")) == said, (load, row)


def t_a_job_that_names_its_sandbox_gets_it():
    # a Conductor's Codex job that must drive the GPU names danger-full-access in sandbox.txt; workspace-write hides
    # /dev/dxg (Archmagi 2026-12-01: droid_match wrote BLOCKED.md 'GPU access blocked by the operating system')
    import agent_runner as AR
    tmp = tempfile.mkdtemp(dir=_TMP)
    seen = []
    real = AR.run
    AR.run = lambda *a, **kw: seen.append(kw.get("sandbox")) or "ran"
    try:
        assert CL.job_sandbox(tmp) is None, "no sandbox.txt names no sandbox"
        CL.run_codex(tmp, "p", "r", "e", "s")
        with open(os.path.join(tmp, "sandbox.txt"), "w") as f:
            f.write("danger-full-access\n")
        CL.run_codex(tmp, "p", "r", "e", "s", sandbox=CL.job_sandbox(tmp))
        with open(os.path.join(tmp, "sandbox.txt"), "w") as f:
            f.write("full\n")
        try:
            CL.job_sandbox(tmp)
            raise AssertionError("an unknown sandbox name was taken")
        except ValueError as e:
            assert "full" in str(e) and "danger-full-access" in str(e), e
    finally:
        AR.run = real
    assert seen == ["workspace-write", "danger-full-access"], seen


def t_a_killed_units_clone_is_freed():
    # a unit killed before its result (seen 2026-11-30 2:30 AM PST, a hand stop): the tick that voids the try saves the
    # clone's diff in the job folder and frees the clone; one idle hour later the pool alarm rang on it (11:37Z)
    import subprocess
    tmp = tempfile.mkdtemp(dir=_TMP)
    job = _job(tmp)
    clone = os.path.join(tmp, "cx-a-456")
    subprocess.run(["git", "init", "-q", clone], check=True)
    subprocess.run(["git", "-C", clone, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty",
                    "-m", "base"], check=True)
    with open(os.path.join(clone, "half.py"), "w", encoding="utf-8") as f:
        f.write("half a fix\n")
    with open(os.path.join(job, "clone"), "w", encoding="utf-8") as f:
        f.write(clone)
    fresh_state()
    LD._write(os.path.join(LD.sdir(), "state.json"),
              {"codex_lane": {"items": {"A": {"state": "sent", "job": job, "unit": "dead", "at": NOW - 900}}}})
    fxo = Fx()
    fx = fxo.tick_fx({"A": item()})
    fx["codex_alive"] = lambda unit: False
    LD.tick(cfg(), True, fx=fx, now=NOW)
    assert not os.path.exists(clone), "the clone of a killed unit is kept: the pool alarm reads it stranded"
    with open(os.path.join(job, "patch.diff"), encoding="utf-8") as f:
        assert "half a fix" in f.read(), "the killed unit's diff must stay in the job folder"
    # a dry tick frees nothing
    clone2 = os.path.join(tmp, "cx-a-789")
    os.makedirs(os.path.join(clone2, ".git"))
    with open(os.path.join(job, "clone"), "w", encoding="utf-8") as f:
        f.write(clone2)
    fresh_state()
    LD._write(os.path.join(LD.sdir(), "state.json"),
              {"codex_lane": {"items": {"A": {"state": "sent", "job": job, "unit": "dead", "at": NOW - 900}}}})
    fx = Fx().tick_fx({"A": item()})
    fx["codex_alive"] = lambda unit: False
    LD.tick(cfg(), False, fx=fx, now=NOW)
    assert os.path.isdir(clone2), "a dry tick deleted a clone"


def t_a_hand_send_is_visible_to_the_next_tick():
    fresh_state()
    fxo = Fx()
    fx = fxo.tick_fx({"A": item()})
    result = CL.send("A", cfg=cfg(), fx=fx, now=NOW)
    assert result["decision"] == "codex_sent", result
    rd = LD.tick(cfg(), True, fx=fx, now=NOW + 1)
    assert rd["items"]["A"]["decision"] == "codex_live", rd["items"]["A"]
    assert fxo.codex == ["A"] and not fxo.claude and not fxo.landers


def t_a_hand_send_obeys_stops_orders_and_claims():
    for fields in ({"off": "item off"}, {"blocked": True}, {"claimed": "worker"}, {"provider": "claude"}):
        fresh_state()
        fxo = Fx()
        assert CL.send("A", cfg=cfg(), fx=fxo.tick_fx({"A": item(**fields)}), now=NOW)["decision"] == "refused"
        assert not fxo.codex, fields
    fresh_state()
    fxo = Fx()
    fx = fxo.tick_fx({"A": item()})
    CL.send("A", cfg=cfg(), fx=fx, now=NOW)
    assert CL.send("A", cfg=cfg(), fx=fx, now=NOW)["decision"] == "refused"
    assert fxo.codex == ["A"]


def t_a_whole_item_owns_its_proof_and_landing():
    tmp = tempfile.mkdtemp(dir=_TMP)
    job = _job(tmp)
    path = os.path.join(job, "job.json")
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(dict(data, whole=True, brief="Read the whole item", sandbox="danger-full-access"), f)
    prompts = []
    wfx = {"gate": lambda: 0, "clone": lambda *a: tmp,
           "codex": lambda clone, prompt, *a, **kw: prompts.append((prompt, kw)) or {"result": "done"},
           "diff": lambda *a: (_ for _ in ()).throw(AssertionError("whole job made a patch")),
           "free": lambda *a: (_ for _ in ()).throw(AssertionError("whole job dropped its clone")),
           "note": lambda *a: None}
    res = CL.work(job, wfx)
    assert res["state"] == "whole_returned", res
    prompt, kw = prompts[0]
    assert "Read the whole item" in prompt and "./publish" in prompt and "Never run ./publish" not in prompt
    assert kw["sandbox"] == "danger-full-access"


def _whole_job_fixture(tmp):
    """A whole job folder and a real cx- clone under a scratch root, its origin a local bare repo; a fake systemctl
    lists no job unit. -> (job, clone, remote, env)."""
    import subprocess

    def git(cwd, *args):
        return subprocess.check_output(["git", *args], cwd=cwd, stderr=subprocess.PIPE, text=True).strip()
    pool = os.path.join(tmp, "scratch")
    clone = os.path.join(pool, "BENCH", "cx-a-whole-%d" % int(time.time() * 1000))
    os.makedirs(os.path.dirname(clone))
    remote = os.path.join(tmp, "remote.git")
    git(tmp, "init", "-q", "--bare", "-b", "main", remote)
    git(tmp, "clone", "-q", remote, clone)
    git(clone, "config", "user.name", "Lane test")
    git(clone, "config", "user.email", "lane-test@example.invalid")
    with open(os.path.join(clone, "tracked"), "w") as f:
        f.write("landed\n")
    git(clone, "add", "tracked")
    git(clone, "commit", "-qm", "landed")
    git(clone, "push", "-q", "origin", "main")
    job = _job(tmp)
    path = os.path.join(job, "job.json")
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(dict(data, whole=True, brief="Read the whole item"), f)
    bin_dir = os.path.join(tmp, "bin")
    os.makedirs(bin_dir)
    with open(os.path.join(bin_dir, "systemctl"), "w") as f:
        f.write("#!/bin/sh\nexit 0\n")
    os.chmod(os.path.join(bin_dir, "systemctl"), 0o755)
    env = {"RM_SCRATCH_ROOT": pool, "RM_RUNS_ROOT": os.path.join(tmp, "runs"), "SCRATCH_REAP_SCAN": tmp,
           "PATH": bin_dir + os.pathsep + os.environ["PATH"]}
    return job, clone, git, env


def t_a_whole_runs_clone_returns_with_its_work_saved():
    # SteveDesktop, 2026-12-03: five ended whole jobs kept 13.5 GB of cx- clones for the reaper's 24 h, and the pool
    # read SHORT (LIVE_RESTORE_RM_POOL_ROOM); one of them (cx-rimmandrake-build-kind-bundles) held no work at all
    from unittest.mock import patch
    import scratch_reap
    real_walk = scratch_reap.Borrows._walk

    def fixture_walk(tops):
        root = os.path.realpath(tmp)
        assert all(os.path.commonpath((os.path.realpath(top), root)) == root for top in tops), \
            "whole-job fixture must not scan live borrower roots: %r" % tops
        return real_walk(tops)

    for case in ("clean", "work", "unsafe"):
        tmp = tempfile.mkdtemp(dir=_TMP)
        job, clone, git, env = _whole_job_fixture(tmp)
        commit = None
        if case == "work":      # a commit no remote has, and a file it never committed
            with open(os.path.join(clone, "tracked"), "w") as f:
                f.write("committed locally\n")
            git(clone, "commit", "-qam", "local")
            commit = git(clone, "rev-parse", "HEAD")
            with open(os.path.join(clone, "new"), "w") as f:
                f.write("untracked\n")
        if case == "unsafe":    # a Git operation in progress: the clone is not safe to take
            open(os.path.join(clone, ".git", "MERGE_HEAD"), "w").close()
        wfx = {"gate": lambda: 0, "clone": lambda *a, c=clone: c, "codex": lambda *a, **kw: {"result": "done"},
               "free": lambda *a: (_ for _ in ()).throw(AssertionError("a whole job's clone went with no save")),
               "note": lambda *a: None}
        with patch.dict(os.environ, env), patch.object(scratch_reap.Borrows, "_walk", side_effect=fixture_walk):
            res = CL.work(job, wfx)
        with open(os.path.join(job, "result.json"), encoding="utf-8") as f:
            saved = json.load(f)
        got = saved.get("clone_return") or {}
        assert res["state"] == "whole_returned" and got == res.get("clone_return"), (case, res, saved)
        if case == "unsafe":
            assert got.get("status") == "kept" and "Git operation" in got.get("reason", ""), (case, got)
            assert os.path.isdir(clone), "an unsafe clone was taken"
            continue
        assert got.get("status") == "freed" and not os.path.exists(clone), (case, got)
        if case == "clean":
            assert "bundle" not in got, ("a clean clone needs no bundle", got)
        else:
            bundle = got.get("bundle") or ""
            assert commit in git(tmp, "bundle", "list-heads", os.path.join(bundle, "commits.bundle")), got
            assert os.path.isfile(os.path.join(bundle, "untracked.tar")), got
    # a return that fails in a way it did not plan for still writes the result, and keeps the clone
    tmp = tempfile.mkdtemp(dir=_TMP)
    job, clone, git, env = _whole_job_fixture(tmp)
    wfx = {"gate": lambda: 0, "clone": lambda *a, c=clone: c, "codex": lambda *a, **kw: {"result": "done"},
           "return_clone": lambda *a: {}["no such key"], "note": lambda *a: None}
    with patch.dict(os.environ, env):
        res = CL.work(job, wfx)
    assert res["state"] == "whole_returned" and res["clone_return"]["status"] == "kept", res
    assert "KeyError" in res["clone_return"]["reason"] and os.path.isdir(clone), res
    assert os.path.isfile(os.path.join(job, "result.json")), "the result was not written"


def t_a_built_patch_goes_to_an_open_claude_host():
    fresh_state()
    job = tempfile.mkdtemp(dir=_TMP)
    with open(os.path.join(job, "patch.diff"), "w", encoding="utf-8") as f:
        f.write("checked patch")
    cst = {"items": {"A": {"state": "built", "job": job, "unit": "built"}}}
    ff = dict(facts({"A": item()}), hosts={"SteveDesktop": {"live": 0, "left": 39, "gate": True, "pool_more": 2}})
    c = cfg()
    c["hosts"] = {"SteveDesktop": {"max_live": 6}}
    out = CL.plan(c, cst, ff, NOW, (CL.SHORT, ""), (True, ""), (False, "at line"), lambda u: False)
    assert out["land"] == ["A"], out
    sent = []
    fx = {"patch_check": lambda path: (True, ""),
          "put_file": lambda host, name, text: ("/remote/" + text, None),
          "codex_remote_lander": lambda iid, brief, host, acct: (sent.append((host, brief)) or (0, "", "lander"))}
    CL.execute(c, cst, out, ff, NOW, fx)
    assert sent and sent[0][0] == "SteveDesktop" and "/remote/checked patch" in sent[0][1], sent


def t_a_stale_patch_returns_to_codex_before_landing():
    fresh_state()
    job = tempfile.mkdtemp(dir=_TMP)
    with open(os.path.join(job, "patch.diff"), "w", encoding="utf-8") as f:
        f.write("stale patch")
    for flag, expected in ((False, "void_seen"), (None, "built")):
        cst = {"items": {"A": {"state": "built", "job": job, "unit": "built"}}}
        ff = facts({"A": item()})
        out = CL.plan(cfg(), cst, ff, NOW, (CL.SHORT, ""), (True, ""), (True, ""), lambda u: False)
        called = []
        CL.execute(cfg(), cst, out, ff, NOW, {"patch_check": lambda path: (flag, "patch does not apply"),
                                               "codex_lander": lambda *a: called.append(a) or (0, "", "lander")})
        assert not called and cst["items"]["A"]["state"] == expected, (out, cst, called)
        if flag is False:
            retry = CL.plan(cfg(), cst, ff, NOW + 1, (CL.SHORT, ""), (True, ""), (True, ""), lambda u: False)
            assert retry["send"] == ["A"], retry


def t_codex_send_goes_to_stevedesktop_over_load():
    fresh_state()
    off_host = {"live": 0, "gate": True, "left": 39, "pool_more": 2,
                "codex": {"tools": True, "load": 1, "cores": 18, "pool": True}}
    fxo = Fx()
    c = cfg()
    c["hosts"] = {"SteveDesktop": {"max_live": 6}}
    c["codex_lane"]["whole_first"] = True
    hot = dict(facts({"A": item()}), load=90, hosts={"SteveDesktop": off_host})
    fx = fxo.tick_fx({"A": item()})
    fx["facts"] = lambda st: hot
    fx["codex_policy"] = lambda: ({"rev": 1}, None)
    remote = []
    fx["codex_remote_launch"] = lambda name, packet: remote.append((name, packet)) or (0, "ok", "remote-unit")
    fx["codex_remote_read"] = lambda *a: None
    reading = LD.tick(c, True, fx=fx, now=NOW)
    assert "SteveDesktop" in reading["items"]["A"]["why"], reading["items"]["A"]
    assert len(remote) == 1 and remote[0][1]["whole"] and not fxo.codex and not fxo.claude, remote
    another = LD.tick(c, True, fx=fx, now=NOW + 1)
    assert another["items"]["A"]["decision"] == "codex_live" and len(remote) == 1, another["items"]["A"]


def t_a_burst_of_codex_sends_spreads_over_both_machines():
    # seen 2026-12-13: after the Codex reset at about 11:27 AM PST, 21 plan rows went to Archmagi at 11:30 AM; Archmagi
    # then read 1.29 per CPU (its line 1.25) while SteveDesktop read 0.18 (codex_host.place sent work there only when
    # Archmagi was already over its line, and counted nothing it placed earlier in the tick). Item
    # RIMMANDRAKE_REPAIR_ROUTER_MODEL_ITS_LAUNCHER_REFUSES_AND_CODEX_BURST.
    fresh_state()
    off_host = {"live": 0, "gate": True, "left": 39, "pool_more": 30,
                "codex": {"tools": True, "load": 1, "cores": 18, "pool": True}}
    fxo = Fx()
    c = cfg(max_live=21)
    c["hosts"] = {"SteveDesktop": {"max_live": 6}}
    c["codex_lane"]["whole_first"] = True
    items = {"T%02d" % n: item() for n in range(21)}
    calm = dict(facts(items), load=1, cores=14, hosts={"SteveDesktop": off_host})
    fx = fxo.tick_fx(items)
    fx["facts"] = lambda st: calm
    fx["codex_policy"] = lambda: ({"rev": 1}, None)
    remote = []
    fx["codex_remote_launch"] = lambda name, packet: remote.append((name, packet)) or (0, "ok", "remote-unit")
    fx["codex_remote_read"] = lambda *a: None
    LD.tick(c, True, fx=fx, now=NOW)
    sent = len(remote) + len(fxo.codex)
    assert sent == 21, (len(remote), len(fxo.codex))
    assert remote and fxo.codex, "all 21 went to one machine: %d SteveDesktop, %d Archmagi" % (len(remote), len(fxo.codex))


def t_a_whole_send_the_host_refused_is_sent_again():
    # seen 2026-12-02 and 2026-12-03: five whole items sent to SteveDesktop met its disk floor before pickup (no unit
    # ever ran); the tick recorded each as whole_returned, a final state, so the tickets ordered to Codex sat open and
    # no program sent them again (RIMMANDRAKE_CLOSE_RETURNED_WHOLE_ITEMS_STILL_OPEN_THIRTY_SEVEN)
    tmp = tempfile.mkdtemp(dir=_TMP)
    job = _job(tmp)
    off_host = {"live": 0, "gate": True, "left": 39, "pool_more": 2,
                "codex": {"tools": True, "load": 1, "cores": 18, "pool": True}}
    c = cfg()
    c["hosts"] = {"SteveDesktop": {"max_live": 6}}
    c["codex_lane"]["whole_first"] = True
    hot = dict(facts({"A": item()}), load=90, hosts={"SteveDesktop": off_host})

    def run(refused, ticks):
        fresh_state()
        LD._write(os.path.join(LD.sdir(), "state.json"), {"codex_lane": {"items": {"A": {
            "state": "sent", "job": job, "unit": None, "at": NOW - 900, "kind": "build", "whole": True,
            "host": "SteveDesktop", "attempt": "A-1", "direct": False, "voids": 0}}}})
        fx = Fx().tick_fx({"A": item()})
        fx["facts"] = lambda st: hot
        fx["codex_policy"] = lambda: ({"rev": 1}, None)
        remote = []
        fx["codex_remote_launch"] = lambda name, packet: remote.append(name) or (0, "ok", "remote-unit")
        reply = {"alive": False, "refused": True, "why": "disk floor: 9.97 GB free"} if refused else \
            {"alive": False, "unit": "rm-codex-job-x"}
        fx["codex_remote_read"] = lambda *a: reply
        for k in range(ticks):
            LD.tick(c, True, fx=fx, now=NOW + k)
            fx["codex_remote_read"] = lambda *a: None
        return LD.saved_status("state.json")["codex_lane"]["items"]["A"], remote

    rec, remote = run(True, 1)
    assert rec["state"] != "whole_returned", "a send the host refused before pickup is final: %s" % rec
    assert int(rec.get("voids") or 0) == 0, "a host refusal spent a try: %s" % rec
    rec, remote = run(True, 2)
    assert remote == ["SteveDesktop"], "the refused whole send was not sent again: %s %s" % (remote, rec)
    # a whole unit that started and died may have published part of the work: it stays returned
    rec, remote = run(False, 2)
    assert rec["state"] == "whole_returned" and not remote, (rec, remote)


def t_codex_first_spills_only_compatible_work():
    fresh_state()
    c = cfg()
    c["codex_lane"].update(max_live=1, whole_first=True)
    fxo = Fx()
    inputs = {"FIRST": item(), "NEXT": item(), "PICTURE": item(title="Generate a picture"),
              "PINNED": item(provider="codex")}
    fx = fxo.tick_fx(inputs)
    result = LD.tick(c, True, fx=fx, now=NOW)
    assert fxo.codex == ["FIRST"] and fxo.claude == ["NEXT"], result["items"]
    for iid in ("PICTURE", "PINNED"):
        assert result["items"][iid]["decision"] == "codex_waits", result["items"][iid]


def t_a_codex_claim_holds_run_now():
    fresh_state()
    fxo = Fx()
    fx = fxo.tick_fx({"A": item()})
    assert CL.send("A", cfg=cfg(), fx=fx, now=NOW)["decision"] == "codex_sent"
    result = LD.tick(cfg(), True, fx=fx, now=NOW + 1, only=["A"])
    assert result["items"]["A"]["decision"] == "codex_claim" and not fxo.claude, result["items"]
    assert CL.claim_refusal("A") and CL.claim_refusal("OTHER") is None


def t_filtering_routed_claims_preserves_an_unreadable_ledger():
    lane_facts = CL.take_out(facts(None), ["RIMMANDRAKE_TEST_CLAIM"])
    rows, launches = LD.decide(cfg(), {}, lane_facts, NOW)
    assert len(rows) == 1 and rows[0]["decision"] == "blind" and rows[0].get("could_not_look"), rows
    assert launches == [], launches


def t_claude_saving_review_pause_admits_zero_claude_steps_but_honors_pipe_off():
    fresh = dict(title=FR.PREFIX + "tests.py at abcdef1 (made by a different run; the reader is never that run)",
                 effect="cmd:python3 src/RimMandrake/rimflow/fresh_reader.py holds abcdef1 tests.py")
    c = cfg()
    c["codex_lane"]["gemini"] = True
    paused = LD.PAUSE_PREFIX + "Claude room"
    for switch, wanted in ((paused, ["READ"]), ("OFF (item:READ)", []), ("game work is paused: owner", [])):
        fresh_state()
        fxo = Fx()
        fx = fxo.tick_fx({"READ": item(**fresh, off=switch)})
        fx["gemini_available"] = lambda: True
        fx["gemini_first"] = lambda: False      # today's read route; Gemini first's pacing: selftest_gemini_lane
        result = LD.tick(c, True, fx=fx, now=NOW)
        assert fxo.codex == wanted and not fxo.claude, result["items"]
        assert result["items"]["READ"]["decision"] == ("gemini_sent" if wanted else "off"), result["items"]
    with __import__("unittest.mock", fromlist=["patch"]).patch("control.blocked", return_value="OFF (item:READ)"):
        assert LD._off("READ", None, item(**fresh))[0] == "OFF (item:READ)"


def t_a_gemini_hand_send_keeps_its_pinned_model():
    fresh_state()
    fxo = Fx()
    fx = fxo.tick_fx({"A": item(provider="gemini")})
    refused = CL.send("A", provider="gemini", model="claude-opus", cfg=cfg(), fx=fx, now=NOW)
    assert refused["decision"] == "refused" and not fxo.codex, refused
    sent = CL.send("A", provider="gemini", model="gemini-4-neon-high", cfg=cfg(), fx=fx, now=NOW)
    assert sent["decision"] == "gemini_sent", sent
    rec = CL.saved_status()["items"]["A"]
    with open(os.path.join(rec["job"], "job.json"), encoding="utf-8") as f:
        packet = json.load(f)
    assert packet["provider"] == "gemini" and packet["model"] == "gemini-4-neon-high" and packet["whole"], packet
    rd = LD.tick(cfg(), True, fx=fx, now=NOW + 1)
    assert rd["items"]["A"]["decision"] == "gemini_live" and fxo.codex == ["A"] and not fxo.claude


def t_every_codex_unit_carries_the_machine_settings():
    """2026-12-02 on SteveDesktop: rm-codex-host-* units ran with an empty Environment; their ./publish made a second
    kept check tree (11 GB) because RM_TREECHECK_SLOTS=1 never reached them. A lane or host job gets the settings too."""
    import control as C
    from unittest.mock import patch
    seen = []

    class R:
        returncode, stdout, stderr, refused, why = 0, "", "", False, None

    def fake(args, spec, **k):
        seen.append(list(args))
        return R()
    saved = {k: os.environ.get(k) for k in ("RM_TREECHECK_SLOTS", "PUBLISH_TEXT_IN_SLOT")}
    job = tempfile.mkdtemp(prefix="cx_env_")
    try:
        os.environ.update(RM_TREECHECK_SLOTS="1", PUBLISH_TEXT_IN_SLOT="1")
        with open(os.path.join(job, "job.json"), "w") as f:
            json.dump({"item": "A", "attempt": "A-abc"}, f)        # a host job: no "direct"
        with patch.object(C, "launch_unit", fake):
            rc, _, unit = CL.launch_work("A", job, "rm-codex-host-abc")
        flat = " ".join(seen[-1]) if seen else ""
        assert rc == 0 and unit == "rm-codex-host-abc", (rc, unit)
        assert "--setenv RM_TREECHECK_SLOTS=1" in flat and "--setenv PUBLISH_TEXT_IN_SLOT=1" in flat, flat
    finally:
        shutil.rmtree(job, ignore_errors=True)
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def t_a_whole_job_unit_ends_its_end_step_without_systemds_default_cut():
    """2026-12-02 (twice), 12-05, 12-06 on Archmagi: 4 of 405 Gemini and Codex job units logged "State 'stop-post' timed out"
    at systemd's default TimeoutStopSec of 90 s: work-end (the end packet, a ledger write and a publish) is the unit's
    ExecStopPost. A stop step that holds a publish ran 584 s at most (detached_helper.STOP_S); 10 times is 5,840 s."""
    import control as C
    from unittest.mock import patch
    seen = []

    class R:
        returncode, stdout, stderr, refused, why = 0, "", "", False, None

    def fake(args, spec, **k):
        seen.append(list(args))
        return R()
    job = tempfile.mkdtemp(prefix="cx_stop_")
    try:
        with open(os.path.join(job, "job.json"), "w") as f:
            json.dump({"item": "A", "attempt": "A-abc", "direct": True, "title": "t", "provider": "gemini", "model": "gemini-4-neon-high"}, f)
        with patch.object(C, "launch_unit", fake):
            rc, _, unit = CL.launch_work("A", job, "rm-gemini-job-abc")
        args = seen[-1]
        assert rc == 0 and any(a.startswith("ExecStopPost=-") for a in args), args
        stop = [a for a in args if a.startswith("TimeoutStopSec=")]
        assert len(stop) == 1, ("the unit has an end step and no TimeoutStopSec of its own", args)
        assert float(stop[0].split("=", 1)[1]) >= 10 * 584, stop
        assert CL.WORK_END_STOP_S == float(stop[0].split("=", 1)[1]), (CL.WORK_END_STOP_S, stop)
    finally:
        shutil.rmtree(job, ignore_errors=True)


def t_same_second_sends_get_own_clone():
    """2026-12-08 3:47 AM to 6:20 AM PST: outside-review reads sent in one tick shared one clone name
    (cx-<first 30 characters>-<second>); all but one ended void ("destination path ... already exists") at each tick
    and were sent again, so Archmagi's four Gemini slots held reads that never ran."""
    names = []

    class R(object):
        returncode, stderr = 1, "no clone in a selftest"
        stdout = ""

    def fake_run(argv, **kw):
        names.append(argv[argv.index("--name") + 1])
        return R()
    saved_run, saved_time = CL.subprocess.run, CL.time.time
    CL.subprocess.run, CL.time.time = fake_run, (lambda: NOW)
    try:
        for iid, job in (("RIMMANDRAKE_READ_OUTSIDE_REVIEW_CODE_1ED3D518B591", "/jobs/a"),
                         ("RIMMANDRAKE_READ_OUTSIDE_REVIEW_CODE_12780921E9A8", "/jobs/b"),
                         ("RIMMANDRAKE_READ_OUTSIDE_REVIEW_CODE_1ED3D518B591", "/jobs/c")):
            try:
                CL.make_clone(iid, job)
            except RuntimeError:
                pass
    finally:
        CL.subprocess.run, CL.time.time = saved_run, saved_time
    assert len(names) == 3 and len(set(names)) == 3, "two sends of one second got one clone name: %s" % names
    assert all(n.startswith("cx-rimmandrake-read-outside-revie") for n in names), names


# ---- running Codex jobs stop at the line (page: ## Running Codex jobs stop at the line) -----------------------------

LINE_ADV = {"state": "LINE", "why": "NO: codex has 60% left, at or under its 61% line (line schedule)"}
BLIND_ADV = {"state": "UNMEASURED", "why": "COULD NOT LOOK: codex reads ESTIMATE (stale)"}


class Units(object):
    """The fake Codex units of both machines and the systemctl calls made on them."""
    def __init__(self, units):
        self.units, self.calls = units, []

    def fx(self, adv, enabled=True):
        def effect(verb, unit, machine):
            self.calls.append((verb, unit, machine))
            if unit not in self.units.get(machine, {}):
                return False, "Unit %s.service not found." % unit
            self.units[machine][unit] = "frozen" if verb == "freeze" else "running"
            return True, ""
        return {"facts": lambda st: facts({}), "account": lambda: (True, ""), "codex_notice": lambda: AMPLE,
                "codex_advice": lambda: adv, "codex_alive": lambda unit: True, "need": lambda *a, **k: None,
                "codex_units": lambda m: dict(self.units[m]), "unit_effect": effect,
                "machines": ("Archmagi", "SteveDesktop")}


def hold_tick(units, adv, enabled=True, fresh=True):
    if fresh:
        fresh_state()
    c = cfg()
    c["codex_lane"]["enabled"] = enabled
    LD.tick(c, True, fx=units.fx(adv), now=NOW)
    st = LD._read(os.path.join(os.environ["RM_LIST_DISPATCH_DIR"], "state.json"), {})
    return (st.get("codex_lane") or {}).get("line_frozen") or {}


def t_hold_a_running_codex_job_is_frozen_at_the_line():
    u = Units({"Archmagi": {"rm-codex-job-a": "running"}, "SteveDesktop": {"rm-codex-job-c": "running"}})
    held = hold_tick(u, LINE_ADV, enabled=False)     # the lane switched off holds the line too
    assert sorted(u.calls) == [("freeze", "rm-codex-job-a", "Archmagi"), ("freeze", "rm-codex-job-c", "SteveDesktop")], \
        u.calls
    assert sorted(held) == ["rm-codex-job-a", "rm-codex-job-c"] and held["rm-codex-job-c"]["machine"] == "SteveDesktop", held
    u.calls[:] = []
    hold_tick(u, LINE_ADV, fresh=False)
    assert u.calls == [], "a unit already frozen at the line is frozen again: %s" % u.calls
    tmp = tempfile.mkdtemp(dir=_TMP)
    for name, prov in (("g", "gemini"), ("c", "codex")):
        os.makedirs(os.path.join(tmp, name))
        with open(os.path.join(tmp, name, "job.json"), "w") as f:
            json.dump({"provider": prov}, f)
    text = "\n\n".join((
        "Id=rm-codex-lane-x-1.service\nActiveState=active\nFreezerState=running\nExecStart={ argv[]=/usr/bin/python3 "
        "/r/codex_lane.py work --job %s ; }" % os.path.join(tmp, "g"),
        "Id=rm-codex-lane-y-2.service\nActiveState=active\nFreezerState=running\nExecStart={ argv[]=/usr/bin/python3 "
        "/r/codex_lane.py work --job %s ; }" % os.path.join(tmp, "c"),
        "Id=rm-codex-job-d.service\nActiveState=inactive\nFreezerState=running\nExecStart=",
        "Id=rm-codex-job-e.service\nActiveState=active\nFreezerState=frozen\nExecStart="))
    got = CL.parse_units(text, True)
    assert got == {"rm-codex-lane-y-2": "running", "rm-codex-job-e": "frozen"}, got


def t_hold_a_job_frozen_at_the_line_is_thawed_over_it():
    u = Units({"Archmagi": {"rm-codex-job-a": "running", "rm-codex-job-gone": "running"},
               "SteveDesktop": {"rm-codex-job-c": "running"}})
    hold_tick(u, LINE_ADV)
    del u.units["Archmagi"]["rm-codex-job-gone"]          # the unit ended while frozen
    u.calls[:] = []
    held = hold_tick(u, OK_ADV, fresh=False)
    assert sorted(u.calls) == [("thaw", "rm-codex-job-a", "Archmagi"), ("thaw", "rm-codex-job-c", "SteveDesktop"),
                               ("thaw", "rm-codex-job-gone", "Archmagi")], u.calls
    assert held == {}, held
    assert u.units["Archmagi"]["rm-codex-job-a"] == "running", u.units


def t_hold_a_unit_frozen_by_another_is_left_to_it():
    u = Units({"Archmagi": {"rm-codex-job-a": "running", "rm-codex-job-b": "frozen"}, "SteveDesktop": {}})
    held = hold_tick(u, LINE_ADV)
    assert list(held) == ["rm-codex-job-a"], held
    u.calls[:] = []
    hold_tick(u, OK_ADV, fresh=False)
    assert u.calls == [("thaw", "rm-codex-job-a", "Archmagi")] and u.units["Archmagi"]["rm-codex-job-b"] == "frozen", \
        (u.calls, u.units)


def t_hold_a_blind_reading_freezes_and_thaws_nothing():
    u = Units({"Archmagi": {"rm-codex-job-a": "running"}, "SteveDesktop": {"rm-codex-job-c": "running"}})
    held = hold_tick(u, BLIND_ADV)
    assert u.calls == [] and held == {}, (u.calls, held)
    hold_tick(u, LINE_ADV, fresh=False)
    u.calls[:] = []
    held = hold_tick(u, BLIND_ADV, fresh=False)
    assert u.calls == [] and sorted(held) == ["rm-codex-job-a", "rm-codex-job-c"], (u.calls, held)


def t_a_codex_unit_is_not_thawed_at_the_line():
    import waiting_starts as WS
    calls = []

    def effect(verb, unit, machine):
        calls.append((verb, unit))
        return True, ""
    for at_line, want in ((True, [("thaw", "rm-detached-y")]),
                          (False, [("thaw", "rm-codex-job-x"), ("thaw", "rm-detached-y")])):
        calls[:] = []
        s = {"frozen": {u: {"at": NOW, "machine": "Archmagi"} for u in ("rm-codex-job-x", "rm-detached-y")},
             "running": {u: {"machine": "Archmagi"} for u in ("rm-codex-job-x", "rm-detached-y")},
             "waiting": {}, "events": []}
        WS.maintain(s, {"at": NOW, "machines": {"Archmagi": {}}}, {"enabled": False}, effect=effect,
                    codex_at_line=lambda: at_line)
        assert sorted(calls) == want, (at_line, calls)
        assert ("rm-codex-job-x" in s["frozen"]) == at_line, (at_line, s["frozen"])


def main():
    # the tests are listed here, in main(): code_review_status.py reads which tests main() runs from this list
    tests = (t_a_whole_job_unit_ends_its_end_step_without_systemds_default_cut, t_room_short_sends_a_proven_ticket_to_codex, t_a_fresh_reader_ticket_stays_with_the_claude_lane,
             t_a_member_of_a_live_bundle_or_run_is_never_sent, t_codex_room_sends_whatever_the_claude_room, t_a_mod_ticket_is_never_sent,
             t_a_parked_ticket_is_never_sent, t_a_parked_tickets_result_is_not_landed,
             t_a_result_that_fails_its_check_is_not_landed, t_his_codex_share_is_left,
             t_an_ordered_ticket_waits_at_the_codex_line, t_a_failed_ticket_ordered_to_codex_stays_with_codex,
             t_a_stale_codex_reading_is_probed_at_the_next_tick,
             t_a_passing_result_gets_one_sonnet_lander, t_one_try_per_ticket,
             t_two_failed_launches_return_the_ticket_to_claude, t_the_codex_child_reads_no_real_state,
             t_review_goes_by_code_review_brief, t_a_codex_review_of_new_machinery_ends_in_a_landed_result,
             t_the_lane_sends_at_the_burn_rate,
             t_the_scratch_clone_is_freed_when_the_patch_is_saved,
             t_the_lane_starts_nothing_over_the_machine_line, t_a_killed_units_clone_is_freed,
             t_a_job_that_names_its_sandbox_gets_it, t_a_hand_send_is_visible_to_the_next_tick,
             t_a_hand_send_obeys_stops_orders_and_claims, t_a_whole_item_owns_its_proof_and_landing,
             t_a_whole_runs_clone_returns_with_its_work_saved,
             t_a_built_patch_goes_to_an_open_claude_host, t_a_stale_patch_returns_to_codex_before_landing,
             t_codex_send_goes_to_stevedesktop_over_load, t_a_burst_of_codex_sends_spreads_over_both_machines,
             t_a_whole_send_the_host_refused_is_sent_again,
             t_codex_first_spills_only_compatible_work,
             t_a_codex_claim_holds_run_now, t_filtering_routed_claims_preserves_an_unreadable_ledger,
             t_claude_saving_review_pause_admits_zero_claude_steps_but_honors_pipe_off,
             t_a_gemini_hand_send_keeps_its_pinned_model, t_every_codex_unit_carries_the_machine_settings,
             t_same_second_sends_get_own_clone, t_hold_a_running_codex_job_is_frozen_at_the_line,
             t_hold_a_job_frozen_at_the_line_is_thawed_over_it, t_hold_a_unit_frozen_by_another_is_left_to_it,
             t_hold_a_blind_reading_freezes_and_thaws_nothing, t_a_codex_unit_is_not_thawed_at_the_line)
    bad = 0
    saved = {k: os.environ.get(k) for k in CL.SANDBOX_KEYS}
    try:
        for t in tests:
            try:
                t()
                print("PASS %s" % t.__name__)
            except Exception as e:  # noqa: BLE001 - each test reports its own failure
                bad += 1
                print("FAIL %s: %s: %s" % (t.__name__, type(e).__name__, e))
            finally:
                for k, v in saved.items():
                    if v is None:
                        os.environ.pop(k, None)
                    else:
                        os.environ[k] = v
    finally:
        shutil.rmtree(_TMP, ignore_errors=True)
    print("%d of %d pass" % (len(tests) - bad, len(tests)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
