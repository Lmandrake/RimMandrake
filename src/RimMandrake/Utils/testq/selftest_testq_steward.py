#!/usr/bin/env python3
"""selftest_testq_steward.py - the SteveDesktop lane steward and its heartbeat watcher (steward.py,
STEVE_STEWARD_BUILD_NO_LLM_OWNER; design/RimMandrake/work_allocation_framework_2026-10-26.md section 6).

A temp queue, a temp ledger (RIMFLOW_LEDGER / RIMFLOW_ITEMS, the steward's own item filed in it), a temp pulse state
(RM_PULSE_STATE), push off (TESTQ_INGEST_PUSH=0); the clock is passed in, rimflow is the real CLI. Proves the three
acceptance injections of section 8 and the states around them:
  a brake          BRAKED is a fault: T+10 spawns one BENCH item (needs offline) and a failed steve:lane record, T+30
                   raises it, T+120 with no claim tells Operations (one steve.* told row naming the item; no item for
                   OWNER, nothing needs=owner: STEWARD_RUNG_FIX_ASKS_THE_WRONG_GROWNUP); each rung once
  recovery         only a DONE job with its canary on, after the incident began, ends it: steve:lane ok, a note on the
                   item. RUNNING, then INVALID/CANARY, keeps it open with its clock running; the day brake and
                   EXHAUSTED freeze it; a reboot after a proof starts a fresh clock; an item a seat started is left
                   to that seat; the impact clock never pauses; a claim pauses one incident for at most 2 h
  no duplicate     a second incident while the item is open notes it instead of spawning another
  an abandoned claim  a claim's live lease freezes the clock; the lease lapsing (45 min) resumes it
  pauses           a pause with an expiry never escalates before it expires; one without becomes a fault at 60 min;
                   an auto pause (a red canary) is a fault at once; a quarantine and a HARNESS-class brake escalate at once
  quiet states     EXHAUSTED and the day budget are not faults; a ready job is not one for 5 min
  a ghost item     a rung is published the pass it is written; the wake session runs in another clone, so an item
                   that clone cannot see is published and pulled for, held, and only then woken on, with a brief that
                   says so and never tells it to claim or file the id (TESTQSTEWARD_FIX_ESCALATES_TO_A_GHOST)
  a stopped tick   the watcher sees steward.json go stale, restarts the tick timer ONCE, then escalates; a fresh
                   steward pass recovers it
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

FIXTURE_ROOT = Path(__file__).resolve().parents[2] / "rimflow/fixtures/settings"

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
sys.path.append(os.path.dirname(HERE))
import time_budget  # noqa: E402
CLI = os.path.join(REPO, "src", "RimMandrake", "rimflow", "cli.py")
STEWARD_ITEM = "STEVE_STEWARD_BUILD_NO_LLM_OWNER"
FAILS = []


def check(ok, msg):
    print(("ok    " if ok else "FAIL  ") + msg)
    if not ok:
        FAILS.append(msg)


def t_incident_lifecycle(W, step, finished, events, now):
    def fault(reason):
        return W._st("BRAKED", reason, 0, at_once=True)

    reason = "filler brake on NewTestMod: worker pull failed"
    real_state = W.lane_state
    W.lane_state = lambda *a: fault(reason)
    try:
        first = step(now)["incident"]["item"]
        finished("DONE", None, now + 1)
        W.lane_state = lambda *a: W._st("EXHAUSTED", "nothing to fill", settled=True)
        end = step(now + 2)
        it = W.world()[1].items[first]
        check(end["incident"] is None and it.open and it.blocked_kind == "external"
              and "worker pull failed" in (it.blocked_reason or ""),
              "cause recovery leaves the ticket on an external wait naming the cause")
        W.lane_state = lambda *a: fault(reason)
        n_spawn = len(events("spawn"))
        again = step(now + 100)["incident"]
        it = W.world()[1].items[first]
        check(again["item"] == first and again["since"] == W.iso(now + 100) and not it.blocked
              and len(events("spawn")) == n_spawn and events("note")[-1]["id"] == first,
              "return lifts the wait and notes the same ticket with a new incident")
    finally:
        W.lane_state = real_state


def t_a_lane_cause_ticket_seen_in_two_incidents_gets_one_work_run(W):
    """lane_ticket.incidents / offer over fake ledger events of one cause ticket (RIMMANDRAKE_OFFER_TWICE_SEEN_LANE_CAUSE_
    NOTHING_WORKS_IT). The ticket lane's own use of it is tested in rimflow/selftest_list_dispatch.py, by the same name."""
    LT = W.LT
    key, wait = "STEVE_LANE_UNSTICK_IDLE_UNOWNED_IDLEEMPTY_YVBFTB", LT.WAIT + "IDLEEMPTY_YVBFTB (x)"

    def ts(n):
        return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(1_799_000_000 + n))

    def incident(n, t0, over=True):
        ev = ([{"event": "spawn", "name": key, "title": "alarm 1", "ts": ts(t0)}] if n == 1 else
              [{"event": "unblock", "id": key, "reason": "steward: lane cause returned", "ts": ts(t0)},
               {"event": "note", "id": key, "text": "steward: lane IDLE_EMPTY again (alarm %d)" % n, "ts": ts(t0 + 5)}])
        if over:
            ev += [{"event": "note", "id": key, "text": "steward: SteveDesktop lane proven again: job J%d" % n, "ts": ts(t0 + 100)},
                   {"event": "block", "id": key, "reason": wait, "ts": ts(t0 + 110)}]
        return ev

    one = incident(1, 0)
    two = one + incident(2, 1000)
    three = two + incident(3, 2000)

    def word(ev, runs=()):
        return LT.offer(LT.incidents(ev), list(runs))[0]
    ended2 = LT.incidents(two)["ended"]
    check(word(two) == "offer", "two ended incidents and no live one are offered to the ticket lane")
    check(word(one) == "blocked", "one ended incident stays blocked by the steward")
    check(word(two + incident(3, 2000, over=False)) == "live" and word(one + incident(2, 1000, over=False)) == "live",
          "a live incident stays with the steward, however many incidents ended before")
    check(word(incident(1, 0, over=False)) == "live" and word(two + incident(1, 2000, over=False)) == "live",
          "an unclosed spawn (first ticket or a copy's spawn) is a live incident, never offered")
    check(word(two, [ended2[-1]["at"] + 30]) == "spent", "the one Work run spends the offer for the same two incidents")
    check(word(three, [ended2[-1]["at"] + 30]) == "offer", "a third ended incident makes one more offer")
    check(word(two[:2] + [dict(two[2], ts="no")] + two[3:]) == "could_not_look" and word(None) == "could_not_look",
          "a record that cannot be read reads could not look, never zero incidents")
    check([e["alarm"] for e in ended2] == ["alarm 1", "steward: lane IDLE_EMPTY again (alarm 2)"]
          and "J2" in ended2[1]["recovery"], "each ended incident keeps its alarm text and its recovery")


def t_cause_identity(W, step, now):
    real_state = W.lane_state
    try:
        prev_rec = W.T.read_json(W.path("steward.json"))
        prior, prev_t = prev_rec["incident"], prev_rec["epoch"]
        for state, reason in (("BRAKED", "filler brake on NewTestMod: canary failed"),
                              ("PAUSED", "filler brake on NewTestMod: canary failed")):
            W.lane_state = lambda *a: W._st(state, reason, 0, at_once=True)
            inc = step(now)["incident"]
            delta = int(now - prev_t)
            check(inc["item"] and inc["item"] != prior["item"] and prior["unowned_s"] > 0
                  and inc["unowned_s"] >= prior["unowned_s"] + delta - 1,
                  "another %s fault gets a distinct ticket without resetting the ladder (prior %s + %ds -> %s)"
                  % (state, prior["unowned_s"], delta, inc["unowned_s"]))
            prior, prev_t, now = inc, now, now + 60
    finally:
        W.lane_state = real_state


def t_one_lane_cause_seen_twice_gets_one_cause_id_and_a_work_run(W, T, step, finished, events, reset, now):
    """2026-11-26 to 2026-11-29 (RIMMANDRAKE_JOIN_STEVE_LANE_IDLE_ITEMS_SEVEN_EACH_WAIT_ALONE): six IDLE_EMPTY items, each
    read '1 ended incident of this cause'. The companion hold names two commit hashes, whose letters entered the key
    (OZEBWL, KOPGNV, VZXQQD, JASQLS: one cause); a pick names its mod and chains (YVBFTB, HBVIWH: one race). A cause is
    its words, not its parameters: job ids, hashes, times, numbers, and the names of mods, chains and machines."""
    LT = W.LT
    hold = "filler held: companion hold: sources at origin/main hash %s, the stager last saw %s"
    a, b = hold % ("4c4a4a6fd567", "5d8b37cb0ad0"), hold % ("9b703cbcd01c", "446a1fe3eb49")
    check(LT.cause_key("IDLE_EMPTY", a) == LT.cause_key("IDLE_EMPTY", b),
          "one companion hold at two commits is one cause key: %s %s"
          % (LT.cause_key("IDLE_EMPTY", a), LT.cause_key("IDLE_EMPTY", b)))
    facts = "filler held: host facts hold: %s: could not look: the host facts are -2 min old"
    check(LT.cause_key("IDLE_EMPTY", facts % "Pyrelands") == LT.cause_key("IDLE_EMPTY", facts % "TerminalBiomes"),
          "one host-facts hold of two mods is one cause key")
    param_a = "filler brake on Pyrelands: J20261129T075426Z-92b2e6 failed at 2026-11-29T07:54:26Z after 12 min"
    param_b = "filler brake on TerminalBiomes: J20261201T140211Z-ab12cd failed at 2026-12-01T14:02:11 after 47 min"
    check(LT.cause_key("BRAKED", param_a) == LT.cause_key("BRAKED", param_b),
          "job ids, ISO times, numbers and mod names are dropped from cause_key: %s %s"
          % (LT.cause_key("BRAKED", param_a), LT.cause_key("BRAKED", param_b)))
    check(len({LT.cause_key("IDLE_EMPTY", a), LT.cause_key("IDLE_EMPTY", facts % "Pyrelands"),
               LT.cause_key("BRAKED", a)}) == 3, "another cause or another state is still another key (cause-identity)")
    real_plan, real_state = T.fill_plan, W.lane_state
    try:
        keys = []
        for mod, chains, seen_doc in (
            ("Mock", ["toggle_river_steam"], None),
            ("Mock2", ["proofs", "ground_deep_ash"], None),
            ("Mock3", ["deep_heat"], {"Mock3": {"verdict": "exhausted", "epoch": now - 60, "at": W.iso(now - 60)}}),
        ):
            reset()
            if seen_doc is not None:
                W.S.dump(seen_doc, T.q("fill_seen.json"))
            elif os.path.exists(T.q("fill_seen.json")):
                os.remove(T.q("fill_seen.json"))
            T.fill_plan = lambda *x, _c=chains, **k: {"verdict": "pick", "pick": list(_c), "text": "would queue"}
            ls = W.lane_state(now, [mod])
            keys.append((ls["reason"], LT.cause_key(ls["state"], getattr(W, "cause_of", lambda x: x["reason"])(ls)), ls["fault_at"]))
        if os.path.exists(T.q("fill_seen.json")):
            os.remove(T.q("fill_seen.json"))
        check(keys[0][1] == keys[1][1] == keys[2][1] and keys[0][0] != keys[1][0] and keys[0][2] == 0 and keys[2][2] > now,
              "unqueued picks and an unseen pick of other mods and chains share one cause key: %s" % keys)
        T.fill_plan = real_plan
        reset()
        W.lane_state = lambda *x: W._st("IDLE_EMPTY", a, 0, at_once=True)
        first = step(now)["incident"]["item"]
        finished("DONE", None, now + 1)
        W.lane_state = lambda *x: W._st("EXHAUSTED", "nothing to fill", settled=True)
        step(now + 2)
        n_spawn = len(events("spawn"))
        W.lane_state = lambda *x: W._st("IDLE_EMPTY", b, 0, at_once=True)
        again = step(now + 100)["incident"]["item"]
        finished("DONE", None, now + 101)
        W.lane_state = lambda *x: W._st("EXHAUSTED", "nothing to fill", settled=True)
        step(now + 102)
        check(again == first and len(events("spawn")) == n_spawn,
              "the second companion hold at another commit notes the same ticket (%s, then %s)" % (first, again))
        import glob
        every = [json.loads(x) for f in glob.glob(os.path.join(os.path.dirname(os.environ["RIMFLOW_LEDGER"]), "events",
                                                               "*.jsonl")) for x in open(f) if x.strip()]
        mine = sorted((e for e in every if (e.get("id") or e.get("name")) == first), key=lambda e: e.get("tsn") or 0)
        word, why = LT.offer(LT.incidents(mine), [])
        check(word == "offer", "two ended incidents of that one cause offer a Work run: %s (%s)" % (word, why))
        # production spawns while the lane already RUNs a job again (no proof yet): the title must still name the cause
        reset()
        facts_r = facts % "Pyrelands"
        W.lane_state = lambda *x: W._st("IDLE_EMPTY", facts_r, 0)
        step(now + 200)
        W.lane_state = lambda *x: W._st("RUNNING", "running J20261129T075426Z-92b2e6", jobs=["J1"], settled=True)
        step(now + 200 + W.L1_S + 5)
        sp = [e for e in events("spawn") if "IDLE_UNOWNED" in (e.get("name") or "") and e.get("name") != first]
        check(sp and "host facts hold" in sp[-1].get("title", ""),
              "the ticket's title names its cause, not the RUNNING line: %s" % (sp[-1].get("title") if sp else None))
        finished("DONE", None, now + 200 + W.L1_S + 6)
        W.lane_state = lambda *x: W._st("EXHAUSTED", "nothing to fill", settled=True)
        step(now + 200 + W.L1_S + 7)
        # the pass itself files a pick under cause_of: two picks of other chains, through the real lane_state, one ticket
        W.lane_state = real_state
        picked, spawns = [], []
        for chains, t0 in ((["toggle_river_steam"], now + 1000), (["proofs", "ground_deep_ash"], now + 2000)):
            reset()
            if os.path.exists(T.q("fill_seen.json")):
                os.remove(T.q("fill_seen.json"))
            T.fill_plan = lambda *x, _c=chains, **k: {"verdict": "pick", "pick": list(_c), "text": "would queue"}
            n_notes = len([e for e in events("note") if e.get("id") == picked[0]]) if picked else 0
            step(t0)
            if picked:
                it_pre = W.world()[1].items[picked[0]]
                notes_pre = len([e for e in events("note") if e.get("id") == picked[0]])
                check(it_pre.blocked and notes_pre == n_notes,
                      "returning cause stays on its external wait with no new note before L1_S")
            picked.append((step(t0 + W.L1_S + 5)["incident"] or {}).get("item"))
            if len(picked) == 2:
                it_post = W.world()[1].items[picked[0]]
                notes_post = len([e for e in events("note") if e.get("id") == picked[0]])
                check(not it_post.blocked and notes_post == n_notes + 1,
                      "returning cause lifts its wait and notes the ticket once unowned_s reaches L1_S")
            spawns.append(len(events("spawn")))
            finished("DONE", None, t0 + W.L1_S + 6)
            W.lane_state = lambda *x: W._st("EXHAUSTED", "nothing to fill", settled=True)
            step(t0 + W.L1_S + 7)
            W.lane_state = real_state
        check(picked[0] and picked[1] == picked[0] and spawns[1] == spawns[0],
              "the pass files two picks of other chains on one ticket: %s spawns %s" % (picked, spawns))
    finally:
        T.fill_plan, W.lane_state = real_plan, real_state
        reset()


def t_one_ssh_outage_is_one_cause_and_ends_when_ssh_answers(W, T, step, events, reset, running, now):
    """STEVE_LANE_UNSTICK_OFFLINE_UNOWNED_UNREACHABLE_JUHUEY. 2026-12-22: one hang of Guardian's Linux gave three cause
    keys and two tickets, because the key read ssh's last error, which changes from probe to probe. 2026-12-07: Guardian
    rebooted and answered after 8 min, the game work pause held the lane, and 38 h later the first job that ran opened an
    UNREACHABLE ticket for that reboot."""
    LT, S = W.LT, W.S
    real_plan = T.fill_plan
    paused = lambda *a, **k: {"verdict": "game_paused", "text": "game work is paused"}

    def ssh(down, err, probe):
        S.dump({"down_since": W.iso(down) if down else None, "last_probe": probe, "last_error": err}, T.q("ssh_state.json"))

    def fresh():
        reset()
        if os.path.exists(T.q("steward.json")):
            os.remove(T.q("steward.json"))

    errs = ("ssh timed out after 180 s: worker.py outbox",
            "ssh: connect to host 100.115.10.14 port 22: Connection timed out",
            "ssh timed out after 60 s: worker.py status")
    try:
        fresh()
        T.fill_plan = paused
        n_spawn, items, keys = len(events("spawn")), [], set()
        for err, t in ((errs[0], now), (errs[1], now + 400), (errs[1], now + 700), (errs[2], now + 1300)):
            ssh(now, err, t)
            rec = step(t)
            keys.add(rec["incident"]["key"])
            items.append(rec["incident"]["item"])
        item = items[-1]
        check(len(keys) == 1 and len(events("spawn")) == n_spawn + 1 and item and items[-2] == item,
              "one ssh outage with three ssh errors is one cause key and one ticket: %s %s" % (sorted(keys), items))
        title = [e for e in events("spawn") if e.get("name") == item][-1].get("title", "")
        check("Connection timed out" in title, "the ticket's title still names the ssh error: %s" % title)
        # a job that RUNs again is no recovery proof, although ssh answers
        ssh(None, None, now + 1500)
        running(now + 1500)
        rec = step(now + 1500)
        check(rec["state"] == "RUNNING" and (rec["incident"] or {}).get("item") == item,
              "ssh answers and a job runs: the incident stays until a DONE job or a settled lane: %s" % rec["incident"])
        shutil.rmtree(T.q("running"), ignore_errors=True)
        T.ensure_dirs()
        rec = step(now + 1560)
        it = W.world()[1].items[item]
        mine = [e for e in events("note") if e.get("id") == item]
        check(rec["state"] == "GAME_PAUSED" and rec["incident"] is None and it.open and it.blocked
              and "proven again: ssh" in mine[-1].get("text", ""),
              "ssh answers and the lane is settled: the incident ends and its ticket waits on the cause: %s" % rec["incident"])
        inc = LT.incidents([{"event": "spawn", "ts": W.iso(now), "title": title},
                            {"event": "note", "ts": W.iso(now), "text": mine[-1]["text"]},
                            {"event": "block", "ts": W.iso(now), "reason": it.blocked_reason}])
        check(len(inc.get("ended", [])) == 1 and inc["ended"][0]["recovery"] == mine[-1]["text"],
              "the ticket's record reads that end as one ended incident with its recovery: %s" % inc)
        # the 2026-12-07 shape: 8 min down, then a paused lane, then a job a day later
        fresh()
        T.fill_plan = paused
        n_spawn, t = len(events("spawn")), now + 5000
        ssh(t, errs[1], t)
        step(t), step(t + 420)
        ssh(None, None, t + 470)
        first = step(t + 470)["incident"]
        running(t + 90000)
        step(t + 90000)
        step(t + 90000 + W.L1_S)
        check(first is None and len(events("spawn")) == n_spawn,
              "a short outage before a pause opens no ticket when a job runs a day later: %s" % first)
        # what does not end it: no reading of ssh after the outage began, or another cause's incident
        for what, state, probe in (("no ssh reading", "UNREACHABLE", None),
                                   ("an ssh reading older than the outage", "UNREACHABLE", t - 60),
                                   ("another cause", "BRAKED", t + 60)):
            fresh()
            T.fill_plan = paused
            if probe is not None:
                ssh(None, None, probe)
            S.dump({"epoch": t, "state": state, "fault": True, "to_retire": [], "last_item": None, "incident": {
                "state": state, "since": W.iso(t), "unowned_s": 60, "level": 0, "item": None, "told": None}},
                T.q("steward.json"))
            rec = step(t + 120)
            check(rec["state"] == "GAME_PAUSED" and rec["incident"] is not None, "%s: the incident stays" % what)
        # ssh answers while the lane is unsettled (a pending READY job, not yet a fault): the incident stays
        fresh()
        T.fill_plan = paused
        ssh(None, None, t + 60)
        job = S.make_job("Mock", {"chains": ["c1"]}, "guard", "BENCH", "abc1234")
        job["submitted"] = W.iso(t + 90)
        S.dump(job, T.q("pending", job["id"] + ".json"))
        S.dump({"epoch": t, "state": "UNREACHABLE", "fault": True, "to_retire": [], "last_item": None, "incident": {
            "state": "UNREACHABLE", "since": W.iso(t), "unowned_s": 60, "level": 0, "item": None, "told": None}},
            T.q("steward.json"))
        rec = step(t + 120)
        check(rec["state"] == "READY" and not rec["fault"] and rec["incident"] is not None,
              "ssh answers while the lane is READY (unsettled): the incident stays: %s" % rec["incident"])
    finally:
        T.fill_plan = real_plan
        fresh()


def t_the_watcher_ages_steward_json_from_its_write(W, T, now):
    """2026-11-28 23:34:05 PST on Archmagi: the steward wrote steward.json at 23:33:57 and the watcher read it 275 s old;
    in the 60 s between two ticks it read 336 s, cried STALE_HEARTBEAT and restarted the tick timer (about 26 a day,
    STEVE_LANE_UNSTICK_STALLED_UNOWNED_STALEHEARTBEAT_CDHWKZ_R2). The record's epoch is the START of a pass that takes
    minutes (fill_plan of every mod); the heartbeat is the write."""
    real_state = W.lane_state

    def slow(*x):
        time.sleep(1.2)
        return W._st("EXHAUSTED", "nothing to fill", settled=True)
    try:
        W.lane_state = slow
        rec = W.steward_pass(now=now, mods=["Mock"])
        check(rec and rec.get("written", 0) - rec["epoch"] >= 1.0,
              "steward.json says when it was written, after the pass's own minutes: %s" % (rec or {}).get("written"))
        W.S.dump(dict(rec, epoch=now, written=now + 240), T.q("steward.json"))
        W.S.dump({"first_seen": now, "incident": None}, T.q("steward_watch.json"))
        w = W.watch_pass(now=now + 400)
        check(w["incident"] is None and w["age_s"] == 160,
              "a pass that began 400 s ago and wrote 160 s ago is no stale heartbeat between two ticks: %s" % w)
        W.S.dump(dict(rec, epoch=now, written=now + 240), T.q("steward.json"))
        w = W.watch_pass(now=now + 240 + W.STALE_S + 60)
        check(w["incident"] and w["incident"]["state"] == "STALE_HEARTBEAT",
              "a write older than STALE_S is still a stale heartbeat")
        W.S.dump({"epoch": now}, T.q("steward.json"))
        w = W.watch_pass(now=now + W.STALE_S + 60)
        check(w["incident"] and w["age_s"] == W.STALE_S + 60, "an old record with no write stamp ages from its epoch")
    finally:
        W.lane_state = real_state
        W.S.dump({"first_seen": now, "incident": None}, T.q("steward_watch.json"))


def t_the_steward_outwaits_a_watcher_pass(W, now, udir):
    """2026-12-07 07:50:10-07:52:34 PST on Archmagi: a watcher pass held steward.lock 2 min 23 s; the tick's steward
    step waited LOCK_WAIT_S (30 s), skipped, and wrote no heartbeat; the next tick ran 10 min, so the watcher cried
    STALE_HEARTBEAT on a gap its own pass made (844 s; STEVE_LANE_UNSTICK_STALLED_UNOWNED_STALEHEARTBEAT_CDHWKZ_R3).
    The steward's pass waits out any watcher pass; the watcher still skips a held lock and looks again next beat."""
    import threading
    watch_unit = open(os.path.join(udir, "testq-steward-watch.service")).read()
    kill_s = int(watch_unit.split("TimeoutStartSec=")[1].split()[0])
    check((getattr(W, "STEWARD_LOCK_WAIT_S", None) or 0) > kill_s,
          "the steward waits for the lock longer than systemd lets a watcher pass live (%s s): %s"
          % (kill_s, getattr(W, "STEWARD_LOCK_WAIT_S", None)))
    real = W.LOCK_WAIT_S, getattr(W, "STEWARD_LOCK_WAIT_S", None)
    fd = W.lock_open()
    try:
        W.LOCK_WAIT_S = 0.3  # budget: fixture
        W.STEWARD_LOCK_WAIT_S = 10  # budget: fixture
        t_w = time.monotonic()
        w_got = W.watch_pass(now=now)
        dt_w = time.monotonic() - t_w
        check(w_got is None and dt_w < 2.0,
              "the watcher skips after LOCK_WAIT_S while another pass holds the lock (%.2f s)" % dt_w)
        threading.Timer(1.0, fd.close).start()      # a watcher pass longer than LOCK_WAIT_S ends
        t0 = time.monotonic()
        rec = W.steward_pass(now=now, mods=["Mock"])
        check(rec is not None and time.monotonic() - t0 >= 0.9,
              "a steward pass waits out a watcher pass longer than LOCK_WAIT_S and writes its heartbeat: %s"
              % (rec or {}).get("written"))
    finally:
        fd.close()
        W.LOCK_WAIT_S, W.STEWARD_LOCK_WAIT_S = real


def t_tick_unit_absent(W):
    """A machine with no testq-tick.timer unit (SteveDesktop: the tick runs on Archmagi) is an unknown state, never
    TICK_STOPPED. systemd answers `is-active` of a missing unit with "inactive" (exit 4), so the word alone is a false
    fault: a helper's `testq.py steward` on SteveDesktop filed STEVE_LANE_UNSTICK_STALLED_UNOWNED_TICKSTOPPED_INFPUH
    on 2026-11-26 (STEVE_LANE_MONITOR_PAUSE_FINDINGS)."""
    real = W.subprocess.run

    def fake(load, active):
        def run(argv, **kw):
            if "is-active" in argv:
                out, rc = active + "\n", (4 if load == "not-found" else (0 if active == "active" else 3))
            else:
                out, rc = "LoadState=%s\nActiveState=%s\n" % (load, active), 0
            return subprocess.CompletedProcess(argv, rc, out, "")
        return run
    try:
        for load, active, want in (("not-found", "inactive", None), ("loaded", "inactive", "inactive"),
                                   ("loaded", "active", "active"), ("loaded", "failed", "failed")):
            W.subprocess.run = fake(load, active)
            got = W.tick_timer_state()
            check(got == want, "tick_timer_state with LoadState=%s ActiveState=%s -> %r (want %r)"
                  % (load, active, got, want))
    finally:
        W.subprocess.run = real


def t_steward_does_not_cry_idle_empty_on_a_chain_the_filler_drops(W, T, reset, now):
    """2026-11-26: the filler said `FlowWorks no longer declares proofs; not ranked` and queued nothing (exhausted), while
    the steward read fill_plan's pick [proofs] and raised IDLE_EMPTY `fill would queue FlowWorks: proofs but nothing is
    pending (the fill failed?)`, escalated two levels and woke a paid session over a lane that owed nothing. The REAL
    fill_plan runs here (no lambda): history holds only a chain modcheck no longer declares."""
    import gaps
    import selftest_testq as ST
    saved = (T.QHOME, T.bad_selection, gaps.probe, gaps.owed_items)
    tmp = tempfile.mkdtemp(prefix="rf_steward_undecl_")
    try:
        reset()
        ST._undeclared_fixture(T, gaps, tmp, ["renamed_away_zz"], {"X_OWES": ["renamed_away_zz"]})
        ls = W.lane_state(now, ["FlowWorks"])
        check(not (ls["state"] == "IDLE_EMPTY" and ls["reason"].startswith("fill would queue")),
              "a chain the filler drops is not `fill would queue` (no false IDLE_EMPTY); state=%s fault_at=%s: %s"
              % (ls["state"], ls["fault_at"], ls["reason"][:120]))
        check(ls["state"] == "EXHAUSTED" and ls["fault_at"] is None,
              "the lane the filler calls exhausted reads EXHAUSTED, not a fault: %s %s" % (ls["state"], ls["fault_at"]))
    finally:
        T.QHOME, T.bad_selection, gaps.probe, gaps.owed_items = saved
        shutil.rmtree(tmp, ignore_errors=True)
        reset()


def t_pick_the_filler_has_not_seen(W, T, reset, now):
    """2026-11-26 12:52, 2026-11-27 11:56 and 18:03 (STEVE_LANE_UNSTICK_IDLE_UNOWNED_IDLEEMPTY_YVBFTB): the filler's pass
    said `FlowWorks: no owed work ... no fill`; the steward's forecast, minutes later in the same tick, saw the pick
    toggle_river_steam and raised IDLE_EMPTY `fill would queue ... (the fill failed?)` at once. The next tick's filler
    queued it. A pick that the filler has had no pass to see is not a failed fill; one that the filler chose and did not
    queue is. The filler's own record (fill_seen.json) tells the two apart."""
    import argparse
    real = T.fill_plan
    pick = {"verdict": "pick", "pick": ["toggle_river_steam"], "text": "would queue toggle_river_steam"}
    try:
        reset()
        T.fill_plan = lambda *a, **k: {"verdict": "exhausted", "text": "Mock: no owed work; no fill"}
        rc = T.fill_once(argparse.Namespace(mod="Mock", n=4, cap=200))
        seen = (T.read_json(T.q("fill_seen.json")) or {}).get("Mock") or {}
        check(rc == 0 and seen.get("verdict") == "exhausted" and seen.get("epoch"),
              "the filler records its verdict and the start of its pass: %s" % seen)
        T.fill_plan = lambda *a, **k: dict(pick)
        S = W.S
        S.dump({"Mock": {"verdict": "exhausted", "epoch": now - 60, "at": W.iso(now - 60)}}, T.q("fill_seen.json"))
        ls = W.lane_state(now, ["Mock"])
        check(ls["state"] == "IDLE_EMPTY" and ls["fault_at"] is not None and ls["fault_at"] > now
              and ls["reason"].startswith("fill would queue"),
              "a pick the filler has not yet had a pass to see is not a fault yet: fault_at=%s now=%s: %s"
              % (ls["fault_at"], now, ls["reason"][:160]))
        S.dump({"Mock": {"verdict": "exhausted", "epoch": now - W.FILL_PASS_GRACE_S - 1,
                         "at": W.iso(now - W.FILL_PASS_GRACE_S - 1)}}, T.q("fill_seen.json"))
        ls = W.lane_state(now, ["Mock"])
        check(ls["fault_at"] is not None and ls["fault_at"] <= now,
              "a filler that has run no pass for the grace is a fault: fault_at=%s now=%s" % (ls["fault_at"], now))
        S.dump({"Mock": {"verdict": "pick", "epoch": now - 60, "at": W.iso(now - 60)}}, T.q("fill_seen.json"))
        ls = W.lane_state(now, ["Mock"])
        check(ls["state"] == "IDLE_EMPTY" and ls["fault_at"] == 0,
              "a pick the filler chose and did not queue is `the fill failed?` at once: %s" % ls["fault_at"])
        os.remove(T.q("fill_seen.json"))
        ls = W.lane_state(now, ["Mock"])
        check(ls["fault_at"] == 0, "with no filler record the pick is a fault at once, as before: %s" % ls["fault_at"])
    finally:
        T.fill_plan = real
        if os.path.exists(T.q("fill_seen.json")):
            os.remove(T.q("fill_seen.json"))
        reset()


def t_pick_of_a_mod_the_filler_did_not_walk_this_tick(W, T, reset, now):
    """2026-11-29 07:48:34Z (STEVE_LANE_UNSTICK_IDLE_UNOWNED_IDLEEMPTY_HBVIWH_R2): `pipe on mod:Pyrelands` landed at
    07:44:33Z, mid-tick. The fill loop's mod list was read before it (Pyrelands held: not walked); the steward's list was
    read after it (Pyrelands planned: a pick). Pyrelands' fill_seen record was from before its hold, so the steward read
    `the fill failed?` at once; the next tick's filler queued the pick at 07:54. A record older than the last steward
    pass was not written by this tick's filler: that pick is unseen, a fault only FILL_PASS_GRACE_S after the steward
    first saw it unwalked (the clock rides on steward.json), never at once. A pick the filler wrote since stays a fault
    at once."""
    S = W.S
    real = T.fill_plan
    sj = T.q("steward.json")
    saved = T.read_json(sj)
    try:
        reset()
        T.fill_plan = lambda *a, **k: {"verdict": "pick", "pick": ["ground_deep_ash"], "text": "would queue ground_deep_ash"}
        S.dump({"epoch": now - 600, "written": now - 400, "state": "EXHAUSTED", "fault": False}, sj)
        S.dump({"Mock": {"verdict": "pick", "epoch": now - 2 * 86400, "at": W.iso(now - 2 * 86400)}}, T.q("fill_seen.json"))
        ls = W.lane_state(now, ["Mock"], T.read_json(sj))
        check(ls["state"] == "IDLE_EMPTY" and ls["fault_at"] is not None and ls["fault_at"] > now,
              "HBVIWH_R2: a pick of a mod this tick's filler did not walk (its record predates the last steward pass) "
              "is no fault at once: fault_at=%s now=%s: %s" % (ls["fault_at"], now, ls["reason"][:200]))
        check((ls.get("unwalked") or {}).get("Mock") == now,
              "HBVIWH_R2: the steward starts the unwalked clock the pass it first sees it: %s" % ls.get("unwalked"))
        S.dump({"epoch": now - 600, "written": now - 400, "state": "IDLE_EMPTY", "fault": False,
                "unwalked": {"Mock": now - W.FILL_PASS_GRACE_S - 1}}, sj)
        ls = W.lane_state(now, ["Mock"], T.read_json(sj))
        check(ls["fault_at"] is not None and ls["fault_at"] <= now,
              "HBVIWH_R2: a mod the filler has not walked for the grace is a fault (the filler left its loop): "
              "fault_at=%s now=%s" % (ls["fault_at"], now))
        S.dump({"Mock": {"verdict": "pick", "epoch": now - 120, "at": W.iso(now - 120)}}, T.q("fill_seen.json"))
        ls = W.lane_state(now, ["Mock"], T.read_json(sj))
        check(ls["fault_at"] == 0 and not ls.get("unwalked"),
              "HBVIWH_R2: a pick the filler wrote since the last steward pass and did not queue is a fault at once: "
              "%s %s" % (ls["fault_at"], ls.get("unwalked")))
        rec = W.steward_pass(now=now + 5, mods=["Mock"])
        S.dump({"Mock": {"verdict": "pick", "epoch": now - 2 * 86400, "at": W.iso(now - 2 * 86400)}}, T.q("fill_seen.json"))
        rec = W.steward_pass(now=now + 400, mods=["Mock"])
        check(rec and (rec.get("unwalked") or {}).get("Mock") == now + 400,
              "HBVIWH_R2: the steward pass writes the unwalked clock into steward.json: %s" % (rec or {}).get("unwalked"))

        first = now + 400
        mixed = first + W.FILL_PASS_GRACE_S - 100
        seen = T.read_json(T.q("fill_seen.json"))
        seen["Mock2"] = {"verdict": "pick", "epoch": mixed - 60}
        S.dump(seen, T.q("fill_seen.json"))
        rec = W.steward_pass(now=mixed, mods=["Mock2", "Mock"])
        check(rec["fault"] and rec.get("unwalked", {}).get("Mock") == first,
              "a fresh failed pick faults immediately and preserves the other mod's unwalked clock")
        ls = W.lane_state(mixed + 101, ["Mock"], rec)
        check(ls["fault_at"] == first + W.FILL_PASS_GRACE_S,
              "after the fresh failed pick clears, the unwalked mod faults at its original deadline")
    finally:
        T.fill_plan = real
        for f in ("fill_seen.json", "steward.json"):
            if os.path.exists(T.q(f)):
                os.remove(T.q(f))
        if saved is not None:
            S.dump(saved, sj)
        reset()


def t_an_already_imported_testq_stops_the_run_before_it_deletes():
    """A harness that imports steward (so testq) first leaves QHOME on the queue of ITS environment, not the temp one:
    reset() then deletes that queue's records. 2026-12-22: it deleted every done record of the live queue."""
    if os.environ.get("RM_STEWARD_SELFTEST_CHILD"):
        return
    with tempfile.TemporaryDirectory(prefix="rf_decoy_") as decoy:
        kept = os.path.join(decoy, "done", "J20260101T000000Z-aaaaaa.json")
        os.makedirs(os.path.dirname(kept))
        with open(kept, "w") as f:
            f.write("{}")
        code = ("import sys; sys.path.insert(0, %r); import testq, selftest_testq_steward as ST; sys.exit(ST.main())"
                % HERE)
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=time_budget.CALL_S,
                           env=dict(os.environ, TESTQ_QUEUE=decoy, RM_STEWARD_SELFTEST_CHILD="1"))
        check(os.path.exists(kept) and r.returncode != 0 and "not the temp one" in r.stderr,
              "testq imported first: the run stops and the other queue keeps its record (rc %s, kept %s)"
              % (r.returncode, os.path.exists(kept)))


def t_dump_syncs_before_the_rename(S, tmp):
    """The crash of 2026-12-25 came seconds after steward.json's rename: the name was on the disk, the bytes were not."""
    calls, real = [], (os.fsync, os.replace)
    p = os.path.join(tmp, "durable.json")

    def fsync(fd):
        calls.append(("fsync", os.fstat(fd).st_size))
        return real[0](fd)

    def replace(a, b):
        calls.append(("replace", os.path.getsize(a)))
        return real[1](a, b)
    try:
        os.fsync, os.replace = fsync, replace
        S.dump({"a": "x" * 500}, p)
    finally:
        os.fsync, os.replace = real
    size = os.path.getsize(p)
    check(calls == [("fsync", size), ("replace", size)], "schema.dump: every byte synced, then renamed: %s" % calls)


def reboot_runner(W, T, now):
    """-> (run, restarts, undo): run() stages one watch pass after a boot, on the temp queue, systemd and the boot stubbed."""
    S, restarts, real = W.S, [], (W.restart_tick, W.tick_run_start, W.boot_epoch)
    W.restart_tick = lambda: restarts.append(1) or "exit 0"
    day0 = now - 5210395

    def run(name, want_stale, boot, tick=None, write=None, last_write=None, inc=None):
        """WRITE: seconds since the readable steward.json's write, None = the file is torn (NUL bytes)."""
        restarts.clear()
        wst = {"first_seen": day0, "epoch": now - boot - 60, "incident": inc}
        if last_write is not None:
            wst["last_write"] = now - last_write
        S.dump(wst, T.q("steward_watch.json"))
        if write is None:
            with open(T.q("steward.json"), "wb") as f:
                f.write(b"\0" * 900)
        else:
            S.dump({"epoch": now - write, "written": now - write, "state": "READY", "fault": False}, T.q("steward.json"))
        W.boot_epoch = lambda: now - boot
        W.tick_run_start = lambda: W.NOT_RUNNING if tick is None else now - tick
        n0 = len(open(T.q("steward.jsonl")).readlines()) if os.path.exists(T.q("steward.jsonl")) else 0
        try:
            got, died = W.watch_pass(now=now), None
        except Exception as e:  # noqa: BLE001  the defect under test may be a crash
            got, died = {}, e
        new = open(T.q("steward.jsonl")).read().splitlines()[n0:] if os.path.exists(T.q("steward.jsonl")) else []
        check(died is None and bool(got.get("incident")) == want_stale,
              "reboot, %s -> %s (got %s, died %s)" % (name, "stale" if want_stale else "not stale", got.get("incident"), died))
        return got, "\n".join(new)

    def undo():
        W.restart_tick, W.tick_run_start, W.boot_epoch = real
        for name in ("steward.json", "steward_watch.json"):
            os.remove(T.q(name))
    return run, restarts, undo


def t_a_reboot_is_no_stopped_steward(W, T, now):
    """2026-12-15 23:48:59 PST on Archmagi: the last write 442 s old, the boot 181 s ago, its first tick running for 60 s:
    a 382 s gap that the machine was mostly off for rang as a stopped steward
    (STEVE_LANE_UNSTICK_STALLED_UNOWNED_STALEHEARTBEAT_CDHWKZ_R3)."""
    with open("/proc/uptime", encoding="ascii") as f:
        up = float(f.read().split()[0])
    got = W.real_boot_epoch()
    check(got is not None and abs(time.time() - up - got) < 30, "boot_epoch reads this machine's boot: %s" % got)
    old_inc = {"state": "STALE_HEARTBEAT", "since": W.iso(now - 900),
               "unowned_s": 500, "level": 0, "item": None, "told": None, "restarted": "already"}
    run, restarts, undo = reboot_runner(W, T, now)
    try:
        run("2026-12-15: write 442 s old, boot 181 s ago, first tick running", False, 181, tick=60, write=442)
        run("the machine off for a day, the first tick not started yet", False, 100, write=86400)
        run("a long first tick after a day off", False, 1000, tick=880, write=86400)
        run("no tick since a boot 400 s ago", True, 400, write=600)
        run("a tick that dies each time: boot 900 s ago, this tick started 60 s ago", True, 900, tick=60, write=2000)
        got, log = run("an open incident is not over because the machine booted", True, 100, write=900, inc=dict(old_inc))
        check("recovered" not in log and (got.get("incident") or {}).get("unowned_s") == 500 and not restarts,
              "no write since the boot: the incident is kept as it is, not recovered: %s %s" % (got.get("incident"), log))
        got, log = run("an open incident ends on a real write", False, 100, write=20, inc=dict(old_inc))
        check('"recovered"' in log, "a write after the boot recovers it: %s" % log)
        run("a boot stamp ahead of the clock is no boot", True, -5000, write=900)
    finally:
        undo()


def t_an_unreadable_steward_json_has_no_made_up_age(W, T, now, tmp):
    """2026-12-25 18:56:37 PST: a crash tore steward.json, so the watcher aged it from the lane's first day: 5210395 s
    (60 days), and rungs 1 to 3 fired at once."""
    t_dump_syncs_before_the_rename(W.S, tmp)
    run, _restarts, undo = reboot_runner(W, T, now)
    try:
        # the watcher itself keeps the write it read: its own steward_watch.json carries it into the torn pass
        run("a good steward.json, written 20 s ago", False, 900000, write=20)
        kept = (T.read_json(T.q("steward_watch.json")) or {}).get("last_write")
        check(kept == now - 20, "the watcher saves the last write it read: %s (want %s)" % (kept, now - 20))
        with open(T.q("steward.json"), "wb") as f:
            f.write(b"\0" * 900)
        inc = W.watch_pass(now=now + 412).get("incident") or {}
        check(inc.get("state") == "STALE_HEARTBEAT" and inc.get("unowned_s") == 432,
              "then torn: the clock runs from the write the watcher saved, 432 s: %s" % inc)
        run("2026-12-25: steward.json torn, boot 228 s ago, first tick running", False, 228, tick=60, last_write=271)
        got, _ = run("torn with no boot near: the clock runs from the last write the watcher read", True, 900000, last_write=432)
        inc = got.get("incident") or {}
        check(inc.get("unowned_s") == 432, "a torn steward.json is 432 s unowned, not the lane's age: %s" % inc.get("unowned_s"))
        got, log = run("torn, no write on record", True, 400)
        inc = got.get("incident") or {}
        check(inc.get("unowned_s") == 400 and "5210395" not in log and "unknown" in log and got.get("age_s", 0) is None,
              "an unread write time is said to be unknown, never a number: %s %s" % (inc, log[-300:]))
    finally:
        undo()


def main():
    tmp = tempfile.mkdtemp(prefix="rf_steward_")
    try:
        queue, items = os.path.join(tmp, "queue"), os.path.join(tmp, "items")
        led = os.path.join(tmp, "ledger", "events.jsonl")
        pulse = os.path.join(tmp, "pulse")
        for d in (queue, items, os.path.dirname(led), pulse):
            os.makedirs(d)
        open(led, "w").close()
        for k in ("RIMFLOW_SEAT", "CLAUDE_PROJECT_DIR", "TESTQ_FILL_MODS"):
            os.environ.pop(k, None)
        # RIMMANDRAKE_FIX_ALARM_RECEIVER_TRUSTS_RETIRED_RELENTLESS_POOL: the real routes table has no drainer for BENCH
        # offline now the Relentless pool is retired; the ladder's filing runs against a fixture table that has one
        real_routes = str(FIXTURE_ROOT / "rimflow/alarm_routes.json")
        with open(real_routes, encoding="utf-8") as f:
            routes = json.load(f)
        routes["drainers"] = [{"by": "fixture", "seat": "BENCH", "needs": ["offline"]}]
        with open(os.path.join(tmp, "routes.json"), "w", encoding="utf-8") as f:
            json.dump(routes, f)
        os.environ["RIMFLOW_ROUTES"] = os.path.join(tmp, "routes.json")
        ops = os.path.join(tmp, "ops_watch")      # the told ledger the T+120 rung writes (never the real one)
        os.makedirs(ops)
        os.environ.update(TESTQ_QUEUE=queue, RIMFLOW_LEDGER=led, RIMFLOW_ITEMS=items, TESTQ_INGEST_PUSH="0",
                          RM_PULSE_STATE=pulse, RM_OPS_WATCH_DIR=ops)
        sys.path.insert(0, HERE)
        import schema as S
        import testq as T
        if T.QHOME != queue:        # everything below writes and deletes in T.QHOME: stop, never a recorded FAIL
            raise SystemExit("selftest stopped: testq was imported first and its queue %s is not the temp one" % T.QHOME)
        import steward as W
        t_an_already_imported_testq_stops_the_run_before_it_deletes()
        t_tick_unit_absent(W)
        W.tick_timer_state = lambda: "active"      # the real one asks this machine's systemd
        W.tick_run_start = lambda: W.NOT_RUNNING   # the real one asks this machine's systemd: a live tick would excuse a stale case
        W.real_boot_epoch, W.boot_epoch = W.boot_epoch, lambda: None    # this machine's boot: a fresh one would excuse a stale case

        def cli(*a, seat="BENCH"):
            r = subprocess.run([sys.executable, CLI] + list(a) + ["--seat", seat], capture_output=True, text=True,
                               timeout=120)
            return r.returncode, r.stdout + r.stderr

        rc, out = cli("file", STEWARD_ITEM, "--for", "BENCH", "--title", "the steward")
        check(rc == 0, "the steward's item is filed in the temp ledger: %s" % out[-200:])
        shard = os.path.join(tmp, "ledger", "events", "RUNNER.jsonl")

        def events(verb=None):
            try:
                evs = [json.loads(x) for x in open(shard)]
            except OSError:
                return []
            if verb == "drop":      # RUNNER may not drop: the steward's retirements are its BENCH hat
                try:
                    evs += [json.loads(x) for x in open(os.path.join(os.path.dirname(shard), "BENCH.jsonl"))]
                except OSError:
                    pass
            return [e for e in evs if verb is None or e.get("event") == verb]

        def pulses():
            try:
                return [json.loads(x) for x in open(os.path.join(pulse, "failures.jsonl"))]
            except OSError:
                return []

        def reset():
            for d in T.STATES:
                shutil.rmtree(T.q(d), ignore_errors=True)
            for f in ("paused.json", "fill.stop", "quarantine.json", "ssh_state.json"):
                if os.path.exists(T.q(f)):
                    os.remove(T.q(f))
            T.ensure_dirs()

        def filler(outcome, cause, at):
            job = S.make_job("Mock", {"chains": ["c1"]}, "guard", T.FILLER, "abc1234")
            job["submitted"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(at))
            res = {"schema": S.RESULT_SCHEMA, "job": job["id"], "attempt": job["id"] + ".a1", "outcome": outcome,
                   "cause": cause, "rows": [], "counts": {}, "runner_sha": "def5678", "artifacts": [], "note": "x"}
            S.dump({"job": job, "result": res, "attempts": [res["attempt"]], "finished": S.utcnow()},
                   T.q("done", job["id"] + ".json"))
            return job

        def finished(outcome, cause, at, canary=True):
            """A stevedesktop job's done record finished at AT (a hand submission, not a filler)."""
            job = S.make_job("Mock", {"chains": ["c1"]}, "guard", "BENCH", "abc1234", canary=canary)
            res = {"schema": S.RESULT_SCHEMA, "job": job["id"], "attempt": job["id"] + ".a1", "outcome": outcome,
                   "cause": cause, "rows": [], "counts": {}, "runner_sha": "def5678", "artifacts": [], "note": "x",
                   "finished": W.iso(at)}
            S.dump({"job": job, "result": res, "attempts": [res["attempt"]], "finished": W.iso(at)},
                   T.q("done", job["id"] + ".json"))
            return job

        def running(at):
            job = S.make_job("Mock", {"chains": ["c1"]}, "guard", "BENCH", "abc1234")
            S.dump({"job": job, "attempt": job["id"] + ".a1", "sent": S.utcnow(), "attempts": [job["id"] + ".a1"],
                    "auto_retries": 0, "cancel": False}, T.q("running", job["id"] + ".json"))
            return job

        def step(t):
            return W.steward_pass(now=t, mods=["Mock"])

        base = time.time() - 60
        wakes = []
        real_launch_wake = W.launch_wake
        wake_ends = ["0", "a session that worked"]      # what the next launched run leaves behind: exit, log

        def fake_launch(clone, brief, logp, budget, max_s):
            wakes.append((clone, open(brief).read(), budget, max_s))
            if wake_ends[0] is not None:
                with open(W.exit_path(logp), "w") as f:
                    f.write(wake_ends[0] + "\n")
            with open(logp, "w") as f:
                f.write(wake_ends[1])
            return True, "ok"
        W.launch_wake = fake_launch
        W.wake_active = lambda: False
        login = [(True, "")]
        W.wake_login = lambda: login[0]
        acct = [None]                       # the account plan's answer to a new run (None: nothing refused)
        W.wake_account = lambda now: acct[0]
        clog = os.path.join(tmp, "conductor_log.md")
        os.environ["TESTQ_CONDUCTOR_LOG"] = clog
        # the wake clone is a separate clone, as in production: its shards hold only what a pull brought it
        wclone = os.path.join(tmp, "wakeclone")
        wevents = os.path.join(wclone, "infrastructure", "state", "ledger", "events")
        os.makedirs(os.path.join(wclone, ".git"))
        os.makedirs(wevents)
        os.environ["TESTQ_WAKE_CLONE"] = wclone
        published = []

        def sync_clone(clone):
            shutil.copy(shard, os.path.join(wevents, "RUNNER.jsonl"))
            return "pulled"
        selftest_real_pull = W.pull_wake_clone
        W.pull_wake_clone = sync_clone
        W.publish = lambda: published.append(1) or "pushed"
        # ------------------------------------------------ a brake (MOD-class: the normal clock)
        reset()
        j1, j2 = filler("INVALID", "GAME_DIED", base - 3600), filler("INVALID", "HANG", base - 1800)
        ls = W.lane_state(base, ["Mock"])
        check(ls["state"] == "BRAKED" and ls["fault_at"] == 0 and not ls["at_once"] and j1["id"] in ls["jobs"],
              "two non-DONE filler jobs: BRAKED, a fault, with the job ids: %s" % ls)
        rec = step(base)
        check(rec["incident"] and rec["incident"]["level"] == 0 and not events("spawn"),
              "first braked pass opens an incident, escalates nothing: %s" % rec["incident"])
        rec = step(base + 300)
        check(rec["incident"]["unowned_s"] == 300 and not events("spawn"), "T+5 min: clock 300 s, no item yet")
        rec = step(base + 600)
        sp = events("spawn")
        item = rec["incident"]["item"]
        check(rec["incident"]["level"] == 1 and len(sp) == 1 and W.world()[0].read_name(sp[0]["for"]) == "BENCH" and
              sp[0].get("needs") == "offline" and sp[0]["name"] == item and item.startswith(
                  "STEVE_LANE_UNSTICK_BRAKED_UNOWNED_") and j1["id"] in sp[0].get("title", ""),
              "T+10: one BENCH item, needs offline, naming the state and a job: %s" % sp)
        pl = pulses()
        check(pl and pl[-1]["task"] == "steve:lane" and pl[-1]["status"] == "failed" and
              pl[-1]["cause"].startswith("BRAKED"), "T+10: steve:lane failed --cause BRAKED: %s" % pl[-1:])
        step(base + 900)
        check(len(events("spawn")) == 1, "T+15: still one item (no duplicate)")
        rec = step(base + 1800)
        rz = events("raise")
        check(rec["incident"]["level"] == 2 and len(rz) == 1 and rz[0]["id"] == item, "T+30: the item is raised")
        check(len(published) >= 2, "each rung is published the pass it is written: %d" % len(published))
        check(len(wakes) == 1 and "RUNBOOK.md" in wakes[0][1] and T.q("steward.json") in wakes[0][1] and
              item in wakes[0][1] and wakes[0][2] == "5" and wakes[0][3] == 2700 and
              (T.read_json(T.q("wake.json")) or {}).get("item") == item,
              "T+30 unanswered: ONE capped wake session, its brief names the state, item and RUNBOOK")
        model, wd = W.world()
        check(wd.items[item].raised is not None, "T+30: the ledger shows it raised")
        step(base + 3600)
        rec = step(base + 7200)
        sp = events("spawn")
        told = [json.loads(x) for x in open(os.path.join(ops, "told.jsonl"), encoding="utf-8") if x.strip()]
        IN = W._incident_mod()
        rt = IN.route_of(IN.load_table(), told[0]["metric"]) if told else None
        check(rec["incident"]["level"] == 3 and len(sp) == 1 and rec["incident"].get("told") and
              not any(e.get("for") == "OWNER" or e.get("needs") == "owner" for e in sp) and len(told) == 1 and
              told[0]["metric"] == W.STEVE_RUNG_KIND and told[0]["item"] == item and
              rt and rt["route"] == "role" and rt["reader"] == "Operations" and "owner_item" not in rec["incident"] and
              not told[0]["why"].startswith("IN PERSON"),
              "T+120 with no claim: one told row for Operations naming the item, no OWNER item, no needs=owner: "
              "%s %s %s" % (sp[1:], told, rt))
        step(base + 9000)
        check(len(wakes) == 1, "one wake per incident")
        check(len(events("spawn")) == 1 and len(events("raise")) == 1 and
              sum(1 for x in open(os.path.join(ops, "told.jsonl"), encoding="utf-8") if x.strip()) == 1,
              "past T+120: nothing more is written")
        # ------------------------------------------------ recovery
        notes0 = len(events("note"))
        # STEWARD_FIX_ENDS_ON_GREEN_NOT_RUNNING: RUNNING, then INVALID/CANARY, keeps the incident open, clock running
        u0 = step(base + 9050)["incident"]["unowned_s"]
        rj = running(base + 9100)
        rec = step(base + 9100)
        check(rec["state"] == "RUNNING" and rec["incident"] is not None and rec["incident"]["unowned_s"] == u0 + 50,
              "RUNNING is not recovery: the incident stays open and its clock runs: %s" % rec["incident"])
        rec = step(base + 9400)
        check(rec["incident"] and rec["incident"]["unowned_s"] == u0 + 350, "RUNNING 5 min more: the clock ran 300 s")
        os.remove(T.q("running", rj["id"] + ".json"))
        finished("INVALID", "CANARY", base + 9450)
        rec = step(base + 9500)
        check(rec["incident"] is not None and pulses()[-1]["status"] != "ok",
              "a run that ends INVALID/CANARY keeps the incident open: %s" % rec["state"])
        finished("DONE", None, base + 9520, canary=False)
        rec = step(base + 9530)
        check(rec["incident"] is not None, "a DONE job with its canary OFF is not proof")
        check(rec["incident"]["impact_s"] == int(base + 9530 - S.parse_ts(rec["incident"]["since"])),
              "the impact clock is now minus since, never paused: %s" % rec["incident"].get("impact_s"))
        finished("DONE", None, base + 9560)
        running(base + 9600)
        rec = step(base + 9600)
        check(rec["state"] == "RUNNING" and rec["incident"] is None and rec["last_item"] == item,
              "a DONE job with its canary on ends the incident and keeps the item for the next one")
        check("DONE with its canary on" in events("note")[-1].get("text", ""), "the recovery note names the proof")
        reset()
        check(pulses()[-1]["status"] == "ok", "recovery records steve:lane ok")
        check(len(events("note")) == notes0 + 1 and events("note")[-1]["id"] == item, "recovery notes the item")
        dropped = sorted(e["id"] for e in events("drop"))
        parked = W.world()[1].items[item]
        check(item not in dropped and parked.open and parked.blocked_kind == "external",
              "recovery parks the open item the incident spawned: %s" % dropped)
        # ------------------------------------------------ the next incident
        reset()
        filler("INVALID", "HANG", base), filler("INVALID", "HANG", base)
        step(base + 10000)
        rec = step(base + 10600)
        check(rec["incident"]["item"] != item and len(events("spawn")) == 2,
              "a different cause after recovery opens its own item")
        item = rec["incident"]["item"]
        rec = step(base + 10700)
        check(rec["incident"]["item"] == item and len(events("spawn")) == 2, "while the item is open, never a second one")
        # ------------------------------------------------ an abandoned claim: a live lease freezes the clock
        rc, out = cli("claim", item)
        check(rc == 0, "BENCH claims the item: %s" % out[-160:])
        model, wd = W.world()
        lease = wd.items[item].lease or {}
        exp = model.epoch(lease.get("expires"))
        check(exp and W.claim_holds(item, exp - 60), "a live lease holds the clock")
        check(not W.claim_holds(item, exp + 60), "a lapsed lease does not")
        t0 = exp - 1200
        a = step(t0)["incident"]["unowned_s"]
        b = step(t0 + 600)["incident"]["unowned_s"]
        check(a == b, "while the lease is live the clock does not move (%d -> %d)" % (a, b))
        c1 = step(exp + 10)["incident"]["unowned_s"]
        c = step(exp + 610)["incident"]["unowned_s"]
        check(c1 == b + 10 and c == c1 + 600, "the lease lapsed: only the time after expiry is charged (%d -> %d -> %d)"
              % (b, c1, c))
        check(W.claim_cover(item, exp - 100, exp + 100) == 100 and W.claim_cover(item, exp + 5, exp + 50) == 0
              and W.claim_cover(item, exp - 50, exp - 10) == 40, "claim_cover counts only the seconds under the lease")
        # STEWARD_FIX_ENDS_ON_GREEN_NOT_RUNNING: a claim pauses one incident for at most 2 h in all
        cap_inc = {"item": item, "claim_paused_s": 0}
        real_cc = W.claim_cover
        W.claim_cover = lambda i, a, b, w=None: int(b - a)          # a lease renewed forever
        try:
            paid = [W.capped_cover(cap_inc, k * 3600, (k + 1) * 3600) for k in range(3)]
            check(paid == [3600, 3600, 0] and cap_inc["claim_paused_s"] == W.CLAIM_HOLD_S,
                  "the claim pause is capped at 2 h per incident: %s" % paid)
            sj = T.read_json(T.q("steward.json"))
            sj["incident"]["claim_paused_s"] = W.CLAIM_HOLD_S - 200
            S.dump(sj, T.q("steward.json"))
            u1 = sj["incident"]["unowned_s"]
            rec = step(sj["epoch"] + 600)
            check(rec["incident"]["unowned_s"] == u1 + 400 and rec["incident"]["claim_paused_s"] == W.CLAIM_HOLD_S,
                  "past the cap a live claim no longer stops the clock: %d -> %d" % (u1, rec["incident"]["unowned_s"]))
        finally:
            W.claim_cover = real_cc
        check(W.claim_holds(item, exp - 60) and not W.claim_pauses(cap_inc, exp - 60),
              "a live lease no longer pauses an incident that spent its 2 h (no L3 hold, no wake hold)")

        inc = {"state": "BRAKED", "level": 2, "item": item, "unowned_s": 1800}
        check(W.maybe_wake(dict(inc), {"reason": "r"}, exp + 700).startswith("skipped: cooldown") and len(wakes) == 1,
              "a second incident inside the cooldown: no wake")
        check(W.maybe_wake(dict(inc), {"reason": "r"}, exp - 60) is None, "a live claim: no wake")
        open(T.q("wake.stop"), "w").close()
        check(W.maybe_wake(dict(inc), {"reason": "r"}, exp + 20000) is None, "wake.stop: no wake")
        os.remove(T.q("wake.stop"))
        W.wake_active = lambda: True
        check(W.maybe_wake(dict(inc), {"reason": "r"}, exp + 20000).startswith("skipped: a wake session"),
              "one already running: no second")
        W.wake_active = lambda: False
        check(W.maybe_wake(dict(inc), {"reason": "r"}, exp + 20000).startswith("started") and len(wakes) == 2,
              "after the cooldown a new incident may wake again")

        # ------------------------------------------------ a ghost: the wake clone cannot see the item
        check(W.wake_clone_sees(wclone, item), "the pulled clone sees the spawn")
        check(not W.wake_clone_sees(wclone, item + "X"), "a longer name is not the item")
        ghost = "STEVE_LANE_UNSTICK_BRAKED_UNOWNED_0G05"
        with open(os.path.join(wevents, "BENCH.jsonl"), "w") as f:
            f.write(json.dumps({"event": "note", "id": ghost, "text": ghost}) + "\n")
        check(not W.wake_clone_sees(wclone, ghost), "a note naming it does not make the item exist")
        os.remove(os.path.join(wevents, "BENCH.jsonl"))
        pulls, n_wakes = [], len(wakes)

        def stuck(clone):
            pulls.append(clone)
            return "pull failed: dirty"
        W.pull_wake_clone = stuck
        W.publish = lambda: "publish stopped: pull --rebase failed"
        os.remove(T.q("wake.json"))
        real_claim_holds, W.claim_holds = W.claim_holds, lambda *a: False
        ginc = {"state": "BRAKED", "level": 2, "item": ghost, "unowned_s": 1800}
        t0 = exp + 40000
        check(W.maybe_wake(ginc, {"reason": "r"}, t0) is None and "wake" not in ginc and len(wakes) == n_wakes
              and pulls == [wclone], "an unseen item holds the wake, and the pass tried to reach it")
        held = [json.loads(x) for x in open(T.q("steward.jsonl")) if '"wake_held"' in x]
        check(len(held) == 1 and "publish stopped" in held[0]["why"] and "pull failed" in held[0]["why"],
              "the hold is logged with why: %s" % held)
        check(W.maybe_wake(ginc, {"reason": "r"}, t0 + 599) is None and len(wakes) == n_wakes,
              "still held inside the window")
        check(W.maybe_wake(ginc, {"reason": "r"}, t0 + 600).startswith("started") and len(wakes) == n_wakes + 1,
              "the hold is bounded: a stuck publish still wakes (F27F's session is what fixed it)")
        gb = wakes[-1][1]
        check(ghost in gb and "NOT in this clone" in gb and T.REPO in gb and "publish stopped" in gb
              and "cli.py claim" not in gb, "the late brief says the item is unpublished, and gives no claim line")
        n_held = len([x for x in open(T.q("steward.jsonl")) if '"wake_held"' in x])
        check(n_held == 1, "one hold line per incident, not one per pass")
        W.pull_wake_clone = sync_clone
        os.remove(T.q("wake.json"))
        ginc = {"state": "BRAKED", "level": 2, "item": item, "unowned_s": 1800}
        check(W.maybe_wake(ginc, {"reason": "r"}, t0 + 700).startswith("started") and "cli.py claim" in wakes[-1][1],
              "a seen item gets the ordinary claim brief")
        # ------------------------------------------------ a wake that dies (OPS_ALARM_RETRY_AFTER_AUTH_DEATH)
        DEATH = "Failed to authenticate: OAuth session expired and could not be refreshed\n"
        notes = []
        real_rimflow = W.rimflow
        W.rimflow = lambda *a: notes.append(a) or (0, "")

        def clog_lines():
            return open(clog).read().count("RAISE FIRST") if os.path.exists(clog) else 0

        def wake_rec():
            return T.read_json(T.q("wake.json")) or {}

        def journal(event):
            return [json.loads(x) for x in open(T.q("steward.jsonl")) if '"%s"' % event in x]
        n_wakes, t1 = len(wakes), t0 + 800
        os.remove(T.q("wake.json"))
        # the account line: a wake is a new Claude run, so the account plan's gate holds it as it holds every launch
        # (RIMMANDRAKE_CENSUS_WORK_STARTERS_EACH_READS_WHAT_BINDS_IT: the census found the wake blind to it)
        acct[0] = "refused: the account plan: the account x is draining"
        ainc = {"state": "BRAKED", "level": 2, "item": item, "unowned_s": 1800}
        check(W.maybe_wake(ainc, {"reason": "r"}, t1) is None and len(wakes) == n_wakes
              and not os.path.exists(T.q("wake.json")), "the account plan refuses a new run: no wake, no cooldown spent")
        check(W.maybe_wake(ainc, {"reason": "r"}, t1 + 60) is None and len(journal("wake_account_held")) == 1,
              "the account hold is said once")
        acct[0] = None
        winc = {"state": "BRAKED", "level": 2, "item": item, "unowned_s": 1800}
        wake_ends[:] = ["1", DEATH]
        check(W.maybe_wake(winc, {"reason": "r"}, t1).startswith("started"), "the wake starts")
        check(W.settle_wake(winc, t1 + 60, src="steward-watch") is None and not wake_rec().get("outcome"),
              "the other pass leaves it to the one that launched it")
        W.wake_active = lambda: True
        check(W.settle_wake(winc, t1 + 60) is None and winc["wake"].startswith("started"), "a running wake is not judged")
        W.wake_active = lambda: False
        login[0] = (False, "auth status says not logged in")
        check(W.settle_wake(winc, t1 + 120) == "auth", "the 73-byte log of 20261030T085851Z is an auth death")
        check("wake" not in winc and winc["wake_retries"] == 1, "`started` no longer stands, and a retry is owed")
        check(not wake_rec().get("epoch"), "a dead wake spent no cooldown")
        def died():
            return [n for n in notes if n[0] == "note" and n[1] == item and "died" in n[-1]]
        check(len(died()) == 1 and "OAuth session expired" in died()[0][-1], "the item is told")
        check(journal("wake_result")[-1]["result"] == "auth", "the journal is told")
        check(clog_lines() == 1, "the Conductor log is told")
        check(W.settle_wake(winc, t1 + 180) is None and len(died()) == 1 and clog_lines() == 1, "told once")
        check(W.maybe_wake(winc, {"reason": "r"}, t1 + 180) is None and len(wakes) == n_wakes + 1,
              "login dead: no launch")
        check(W.maybe_wake(winc, {"reason": "r"}, t1 + 240) is None and len(journal("wake_login_held")) == 1,
              "the hold is said once")
        login[0] = (None, "no reading")
        wake_ends[:] = ["0", "a session that worked"]
        check(W.maybe_wake(winc, {"reason": "r"}, t1 + 300).startswith("started") and len(wakes) == n_wakes + 2,
              "the login back (or unread, which holds nothing): the wake retries at once, no cooldown")
        login[0] = (True, "")
        check(W.settle_wake(winc, t1 + 400) == "ok" and winc["wake"].startswith("started") and len(died()) == 1
              and wake_rec().get("epoch"), "a run that worked changes nothing and keeps its cooldown")
        n_wakes = len(wakes)
        # the retries are bounded
        os.remove(T.q("wake.json"))
        winc = {"state": "BRAKED", "level": 2, "item": item, "unowned_s": 1800, "wake_retries": 2}
        wake_ends[:] = ["1", DEATH]
        W.maybe_wake(winc, {"reason": "r"}, t1)
        check(W.settle_wake(winc, t1 + 60) == "auth" and "died" in winc["wake"] and
              str(W.maybe_wake(winc, {"reason": "r"}, t1 + 120)).startswith("skipped: cooldown") and wake_rec().get("epoch"),
              "a-dead-wake-is-tried-after-its-cooldown: out of quick retries, the incident waits out its cooldown")
        check(str(W.maybe_wake(winc, {"reason": "r"}, t1 + 20000)).startswith("started"),
              "a-dead-wake-is-tried-after-its-cooldown: past the cooldown it wakes again")
        # a death of another kind is told and not retried; a session past its cap leaves no exit file
        for k, ends, text in ((1, ["3", "Exceeded USD budget"], "exit 3"), (2, [None, "half a session"], "killed at its cap")):
            os.remove(T.q("wake.json"))
            winc = {"state": "BRAKED", "level": 2, "item": item, "unowned_s": 1800}
            wake_ends[:] = ends
            W.maybe_wake(winc, {"reason": "r"}, t1 + k)
            check(W.settle_wake(winc, t1 + 60) == "died" and text in winc["wake"] and wake_rec().get("epoch"),
                  "%s: told, and its cooldown stands" % text)
            check(winc["wake"].startswith("skipped:") == (ends[0] is None),
                  "a-dead-wake-is-tried-after-its-cooldown: %s: only a wake killed from outside is tried again" % text)
        # long output that quotes the error is a session that ran, not an auth death
        os.remove(T.q("wake.json"))
        winc = {"state": "BRAKED", "level": 2, "item": item, "unowned_s": 1800}
        wake_ends[:] = ["0", "x" * 500 + DEATH]
        W.maybe_wake(winc, {"reason": "r"}, t1 + 3)
        check(W.settle_wake(winc, t1 + 60) == "ok", "a long log quoting the error is not an auth death")
        # the wake.json of a run started before this code has no exit file to read: never a false alarm
        rec = dict(wake_rec())
        rec.pop("exit"), rec.pop("outcome")
        S.dump(rec, T.q("wake.json"))
        n = clog_lines()
        check(W.settle_wake(None, t1 + 90) is None and clog_lines() == n, "an older wake.json is left alone")
        # a died wake whose incident has gone is still told, through a real pass's settle
        os.remove(T.q("wake.json"))
        wake_ends[:] = ["1", DEATH]
        W.maybe_wake({"state": "BRAKED", "level": 2, "item": item, "unowned_s": 1800}, {"reason": "r"}, t1 + 4)
        n = clog_lines()
        check(W.settle_wake(None, t1 + 60) == "auth" and clog_lines() == n + 1, "no incident left: still told")
        # the real launcher's command: the session's real exit code reaches the file, past the redirect
        fake = os.path.join(tmp, "fake_claude")
        with open(fake, "w") as f:
            f.write("#!/bin/bash\necho said \"$1\"\nexit 7\n")
        os.chmod(fake, 0o755)
        brief_f, log_f = os.path.join(tmp, "b.md"), os.path.join(tmp, "l.log")
        with open(brief_f, "w") as f:
            f.write("hi")
        seen = {}
        real_run = W.subprocess.run
        __import__("rmpaths").rm_data_root()       # resolved before the stub: with a cold cache (a reboot) it runs a helper itself

        def grab(argv, **k):
            seen["argv"] = argv
            return real_run(["true"], capture_output=True, text=True)
        W.subprocess.run, os.environ["TESTQ_WAKE_CLAUDE"] = grab, fake
        check(real_launch_wake(tmp, brief_f, log_f, "5", 60)[0], "the launcher goes")
        W.subprocess.run = real_run
        del os.environ["TESTQ_WAKE_CLAUDE"]
        subprocess.run(seen["argv"][seen["argv"].index("/bin/bash"):], timeout=30)
        check(open(W.exit_path(log_f)).read().strip() == "7" and "said" in open(log_f).read(),
              "the unit records the session's own exit code")
        # Exercise the real watchdog and shell for both a signal and the ordinary exit it used to look like.
        cool = int(os.environ.get("TESTQ_WAKE_COOLDOWN_S", "14400"))
        for end, retry in (("kill -TERM $$", True), ("exit 241", False)):
            with open(fake, "w") as f:
                f.write("#!/bin/bash\necho partial output\n%s\n" % end)
            subprocess.run(seen["argv"][seen["argv"].index("/bin/bash"):], timeout=30)
            winc = {"state": "BRAKED", "level": 2, "item": item, "unowned_s": 1800, "wake": "started"}
            S.dump({"ts": W.iso(t1), "epoch": t1, "item": item, "log": log_f, "exit": W.exit_path(log_f)}, T.q("wake.json"))
            W.settle_wake(winc, t1 + 60)
            settled = winc["wake"]
            n_wakes = len(wakes)
            W.maybe_wake(winc, {"reason": "r"}, t1 + cool - 1)
            waited = len(wakes) == n_wakes
            wake_ends[:] = ["0", "a session that worked"]
            W.maybe_wake(winc, {"reason": "r"}, t1 + cool)
            check(waited and len(wakes) == n_wakes + int(retry),
                  "a-dead-wake-is-tried-after-its-cooldown: %s: %s" % (end, settled))
        W.rimflow = real_rimflow
        wake_ends[:] = ["0", "a session that worked"]
        os.remove(T.q("wake.json"))

        W.claim_holds = real_claim_holds
        W.publish = lambda: published.append(1) or "pushed"
        # the real pull, on a real origin: a behind clone catches up; a blocked one reports it
        ogit, wgit = os.path.join(tmp, "o"), os.path.join(tmp, "w")

        def git(cwd, *a):
            return subprocess.run(["git", "-C", cwd, "-c", "user.name=t", "-c", "user.email=t@t"] + list(a),
                                  capture_output=True, text=True, timeout=60)
        os.makedirs(ogit)
        git(ogit, "init", "-q", "-b", "main")
        rel = os.path.join("infrastructure", "state", "ledger", "events")
        os.makedirs(os.path.join(ogit, rel))
        open(os.path.join(ogit, rel, "RUNNER.jsonl"), "w").close()
        git(ogit, "add", "."), git(ogit, "commit", "-q", "-m", "a")
        subprocess.run(["git", "clone", "-q", ogit, wgit], check=True, timeout=60)
        with open(os.path.join(ogit, rel, "RUNNER.jsonl"), "w") as f:
            f.write(json.dumps({"event": "spawn", "name": ghost}) + "\n")
        git(ogit, "add", "."), git(ogit, "commit", "-q", "-m", "b")
        os.environ["TESTQ_INGEST_PUSH"] = "1"
        check(not W.wake_clone_sees(wgit, ghost) and selftest_real_pull(wgit) == "pulled" and W.wake_clone_sees(wgit, ghost),
              "a real behind clone is fast-forwarded and then sees the spawn")
        git(ogit, "commit", "-q", "--allow-empty", "-m", "c")
        git(wgit, "commit", "-q", "--allow-empty", "-m", "diverged")
        check(selftest_real_pull(wgit).startswith("pull failed"), "a diverged clone refuses, it is never merged")
        os.environ["TESTQ_INGEST_PUSH"] = "0"

        class It:
            open, owner, lease = True, "BENCH", None

        it = It()
        it.claim_ts = model.stamp(base)
        fake = (model, type("Wd", (), {"items": {"X": it}})())
        check(W.claim_holds("X", base + 3600, fake) and not W.claim_holds("X", base + 7300, fake),
              "a claim with no lease holds the clock 2 h, then not")
        # ------------------------------------------------ pauses
        reset()
        S.dump({"since": S.utcnow(), "job": None, "outcome": None, "cause": None, "reason": "owner moving the box",
                "until": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(base + 4 * 3600))}, T.q("paused.json"))
        ls = W.lane_state(base, ["Mock"])
        check(ls["state"] == "PAUSED" and ls["fault_at"] == S.parse_ts(time.strftime(
            "%Y-%m-%dT%H:%M:%SZ", time.gmtime(base + 4 * 3600))), "a pause with an expiry is a fault only after it")
        r = T.main(["pause", "--reason", "x"])
        check(r == 0 and T.paused()["reason"] == "x", "a second hand pause replaces the end of the first (lane_stop.py)")
        os.remove(T.q("paused.json"))
        T.main(["pause", "--reason", "looking at it"])
        pz = T.paused()
        ls = W.lane_state(time.time(), ["Mock"])
        check(pz and S.parse_ts(pz["until"]) - S.parse_ts(pz["since"]) >= 2 * 3600 - 2 and ls["fault_at"] == S.parse_ts(pz["until"]),
              "testq pause with no --hours: it ends by itself in the default hours: %s" % ls)
        os.remove(T.q("paused.json"))
        T.main(["pause", "--reason", "rebooting", "--hours", "2"])
        pz = T.paused()
        check(pz["until"] and abs(S.parse_ts(pz["until"]) - time.time() - 7200) < 120, "pause --hours 2 sets until")
        S.dump({"since": S.utcnow(), "job": "J1", "attempt": "J1.a1", "outcome": "INVALID", "cause": "CANARY",
                "reason": "red canary", "note": "n"}, T.q("paused.json"))
        ls = W.lane_state(base, ["Mock"])
        check(ls["state"] == "PAUSED" and ls["fault_at"] == 0, "an auto pause (red canary) is a fault at once")
        open(T.q("quarantine.json"), "w").write('{"reason": "flapping"}')
        ls = W.lane_state(base, ["Mock"])
        check(ls["state"] == "QUARANTINE" and ls["at_once"], "a quarantine escalates at once")
        reset()
        filler("REFUSED", "DEPLOY", base), filler("INVALID", "HANG", base)
        check(W.lane_state(base, ["Mock"])["at_once"], "a brake with a HARNESS-class (DEPLOY) failure: at once")
        S.dump({"down_since": S.utcnow(), "last_probe": base, "last_error": "timeout"}, T.q("ssh_state.json"))
        check(W.lane_state(base, ["Mock"])["state"] == "UNREACHABLE", "ssh down: UNREACHABLE")
        S.dump({"since": W.iso(base), "until": W.iso(base + 7200), "reason": "owner swapping a disk"},
               T.q("paused.json"))
        ls = W.lane_state(base, ["Mock"])
        check(ls["state"] == "UNREACHABLE" and ls["fault_at"] == S.parse_ts(W.iso(base + 7200)),
              "ssh down inside an intentional pause: a fault only when the pause ends")
        # STEVE_STEWARD_FIX_PLANNED_OUTAGE_CRIED_WOLF: a manual pause with no until covers its 60 min; an auto pause,
        # an expired pause or a torn one covers nothing
        S.dump({"since": W.iso(base - 600), "until": None, "reason": "BIOS visit"}, T.q("paused.json"))
        ls = W.lane_state(base, ["Mock"])
        check(ls["state"] == "UNREACHABLE" and ls["fault_at"] == S.parse_ts(W.iso(base - 600)) + W.MANUAL_PAUSE_S,
              "ssh down inside a manual pause with no until: a fault only at since + 60 min: %s" % ls)
        S.dump({"since": W.iso(base - 600), "until": W.iso(base + 7200), "outcome": "INVALID", "job": "J1",
                "reason": "auto"}, T.q("paused.json"))
        check(W.lane_state(base, ["Mock"])["fault_at"] == 0, "ssh down under an auto pause: a fault at once")
        S.dump({"since": W.iso(base - 7200), "until": W.iso(base - 60), "reason": "done"}, T.q("paused.json"))
        check(W.lane_state(base, ["Mock"])["fault_at"] == 0, "ssh down after the pause expired: a fault at once")
        S.dump({"since": "yesterday", "reason": "torn"}, T.q("paused.json"))
        check(W.lane_state(base, ["Mock"])["fault_at"] == 0, "ssh down under a torn pause: a fault at once")
        # ------------------------------------------------ quiet states
        reset()
        ls = W.lane_state(base, ["Mock"])
        check(ls["state"] == "IDLE_EMPTY" and ls["fault_at"] == 0, "an empty queue with nothing selectable: "
              "IDLE_EMPTY, a fault (an evidence gap): %s" % ls["reason"])
        t_steward_does_not_cry_idle_empty_on_a_chain_the_filler_drops(W, T, reset, base)
        t_pick_the_filler_has_not_seen(W, T, reset, base)
        t_pick_of_a_mod_the_filler_did_not_walk_this_tick(W, T, reset, base)
        real = T.fill_plan
        try:
            T.fill_plan = lambda *a, **k: {"verdict": "exhausted", "text": "nothing to fill"}
            ls = W.lane_state(base, ["Mock"])
            check(ls["state"] == "EXHAUSTED" and ls["fault_at"] is None, "EXHAUSTED is not a fault")
            T.fill_plan = lambda *a, **k: {"verdict": "cap", "text": "cap: 200 filler jobs today (cap 200)"}
            ls = W.lane_state(base, ["Mock"])
            check(ls["state"] == "BRAKED" and ls["fault_at"] is None, "the day job backstop is a brake, not a fault")
            # ---------------------------------------- a settled lane ends an incident (..._OFFLINE_UNOWNED_2DEB)
            kept = T.read_json(T.q("steward.json"))
            t0 = base + 500000
            stale = {"state": "UNREACHABLE", "since": W.iso(t0 - 9000), "unowned_s": 4200, "level": 0, "item": None,
                     "told": None}
            S.dump({"ts": W.iso(t0 - 60), "epoch": t0 - 60, "state": "UNREACHABLE", "fault": True, "reason": "x",
                    "jobs": [], "incident": dict(stale), "last_item": None, "to_retire": [], "since": W.iso(t0 - 60)},
                   T.q("steward.json"))
            spawns = len(events("spawn"))
            rec = step(t0)
            check(rec["state"] == "BRAKED" and not rec["fault"] and rec["incident"] is not None
                  and rec["incident"]["unowned_s"] == 4200, "the day brake is not proof: the incident stays, frozen")
            finished("DONE", None, t0 + 10)
            rec = step(t0 + 20)
            check(rec["incident"] is None, "a DONE+canary job after it began ends the old incident")
            S.dump({"down_since": S.utcnow(), "last_probe": t0, "last_error": "timeout"}, T.q("ssh_state.json"))
            step(t0 + 60)
            rec = step(t0 + 360)
            check(rec["incident"]["unowned_s"] == 300 and len(events("spawn")) == spawns,
                  "a reboot after it starts a fresh clock, no rung: %s" % rec["incident"])
            os.remove(T.q("ssh_state.json"))
            T.fill_plan = lambda *a, **k: {"verdict": "exhausted", "text": "nothing to fill"}
            rec = step(t0 + 420)
            check(rec["state"] == "EXHAUSTED" and rec["incident"] is not None, "EXHAUSTED is not proof either")
            finished("DONE", None, t0 + 430)
            rec = step(t0 + 440)
            check(rec["state"] == "EXHAUSTED" and rec["incident"] is None, "EXHAUSTED plus a DONE+canary ends it")
            # an item a seat started, with no claim (the relentless supervisor), is left to that seat
            held = "STEVE_LANE_UNSTICK_OFFLINE_UNOWNED_BEEF"
            rc, out = W.rimflow("spawn", "--from", W.STEWARD_ITEM, "--for", "BENCH", "--needs", "offline",
                                "--name", held, "--title", "x")
            import ingest
            st = subprocess.run([sys.executable, ingest.CLI, "start", held, "--why", "selftest"], capture_output=True,
                                text=True, timeout=120, env=dict(os.environ, RIMFLOW_SEAT="BENCH",
                                                                 CLAUDE_PROJECT_DIR=ingest.REPO))
            check(rc == 0 and st.returncode == 0, "a started item: %s %s" % (out[-120:], st.stderr[-160:]))
            prev = T.read_json(T.q("steward.json"))
            prev["to_retire"] = [held]
            S.dump(prev, T.q("steward.json"))
            drops = len(events("drop"))
            rec = step(t0 + 480)
            check(rec["to_retire"] == [held] and len(events("drop")) == drops, "a started item is not retired")
            W.drop_as_bench(held, "selftest done")
            S.dump(kept, T.q("steward.json"))
        finally:
            T.fill_plan = real
        job = S.make_job("Mock", {"chains": ["c1"]}, "guard", "BENCH", "abc1234")
        S.dump(job, T.q("pending", job["id"] + ".json"))
        ls = W.lane_state(S.parse_ts(job["submitted"]) + 60, ["Mock"])
        check(ls["state"] == "READY" and ls["fault_at"] == S.parse_ts(job["submitted"]) + 300,
              "a ready job is a fault only after 5 min not admitted")
        # ------------------------------------------------ the tick TIMER stopped (2026-10-28 05:04: an agent stopped
        # every rm-*/testq-* timer for a cutover and never restarted them; the steward, run by hand, blamed the fill)
        W.tick_timer_state = lambda: "inactive"
        ls = W.lane_state(S.parse_ts(job["submitted"]) + 60, ["Mock"])
        check(ls["state"] == "TICK_STOPPED" and ls["fault_at"] == 0 and ls["at_once"]
              and "testq-tick.timer" in ls["reason"] and "systemctl --user start" in ls["reason"],
              "a stopped tick timer outranks READY: TICK_STOPPED, a fault at once, naming the fix: %s" % ls["reason"])
        os.remove(T.q("pending", job["id"] + ".json"))
        ls = W.lane_state(base, ["Mock"])
        check(ls["state"] == "TICK_STOPPED", "an empty queue with a stopped tick is TICK_STOPPED, not IDLE_EMPTY "
              "'the fill failed?': %s" % ls["state"])
        check(W.TAG.get("TICK_STOPPED") == "STALLED", "TICK_STOPPED has a pulse tag")
        W.tick_timer_state = lambda: None          # no systemd here (the dispatch clone, a test box): no verdict
        check(W.lane_state(base, ["Mock"])["state"] == "IDLE_EMPTY", "an unknown timer state changes nothing")
        W.tick_timer_state = lambda: "active"
        # review r1: RUNNING and an intentional pause both outrank a stopped tick (header: only RUNNING ends an incident)
        reset()
        W.tick_timer_state = lambda: "inactive"
        S.dump({"since": S.utcnow(), "job": None, "outcome": None, "cause": None, "reason": "cutover",
                "until": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(base + 4 * 3600))}, T.q("paused.json"))
        ls = W.lane_state(base, ["Mock"])
        check(ls["state"] == "PAUSED" and ls["fault_at"] != 0, "a future-expiry pause outranks a stopped tick: %s"
              % ls["state"])
        os.remove(T.q("paused.json"))
        running(base)
        check(W.lane_state(base, ["Mock"])["state"] == "RUNNING", "a running job outranks a stopped tick")
        reset()
        W.tick_timer_state = lambda: "active"
        # ------------------------------------------------ a stopped tick: the watcher
        reset()
        restarts = []
        W.restart_tick = lambda: restarts.append(1) or "exit 0"
        running(base)
        open_inc = (T.read_json(T.q("steward.json")) or {}).get("incident")
        if open_inc:                                # only a DONE+canary job after it began ends the steward's incident
            finished("DONE", None, S.parse_ts(open_inc["since"]) + 1)
        rec = step(base)
        check(rec["incident"] is None, "the steward's incident is proven over before the watcher block")
        n_spawn = len(events("spawn"))
        w0 = W.watch_pass(now=base + 120)
        check(w0["incident"] is None, "a fresh steward.json: no incident")
        w1 = W.watch_pass(now=base + 400)
        check(w1["incident"] and w1["incident"]["state"] == "STALE_HEARTBEAT" and len(restarts) == 1,
              "steward.json 400 s old: STALE_HEARTBEAT, the tick timer restarted once")
        W.watch_pass(now=base + 460)
        check(len(restarts) == 1 and len(events("spawn")) == n_spawn, "still stale: no second restart, not yet T+10")
        w3 = W.watch_pass(now=base + 700)
        sp = events("spawn")
        check(w3["incident"]["level"] == 1 and len(restarts) == 1 and pulses()[-1]["status"] == "failed",
              "stale past T+10 after the restart failed: escalated (item %s)" % w3["incident"].get("item"))
        check(len(sp) == n_spawn or sp[-1]["name"].startswith("STEVE_LANE_UNSTICK_STALLED_"),
              "the watcher's item names the stall (or refreshes the open one)")
        step(base + 760)
        w4 = W.watch_pass(now=base + 780)
        check(w4["incident"] is None and pulses()[-1]["status"] == "ok", "a fresh steward pass: the watcher recovers")
        j = [json.loads(x) for x in open(T.q("steward.jsonl"))]
        check(any(e["event"] == "restart" for e in j) and any(e["event"] == "state" for e in j),
              "steward.jsonl holds state changes and the restart")
        class Lz:
            open, owner = True, "BENCH"
            lease = {"expires": model.stamp(base + 1000), "released": model.stamp(base + 50)}
            claim_ts = model.stamp(base)

        fz = (model, type("Wd", (), {"items": {"Z": Lz()}})())
        check(W.claim_cover("Z", int(base), int(base) + 60, fz) == 50, "a released lease covers up to its release stamp")
        # ------------------------------------------------ review r2: watcher recovery, refused raise, lock, dup
        reset()
        S.dump({"epoch": base + 1000, "incident": {"state": "BRAKED", "level": 1, "unowned_s": 700, "item": item},
                "state": "BRAKED", "fault": True}, T.q("steward.json"))
        S.dump({"first_seen": base, "incident": {"state": "STALE_HEARTBEAT", "level": 0, "unowned_s": 400,
                                                 "item": None}}, T.q("steward_watch.json"))
        W.failreport(False, "BRAKED: x")
        n = len(pulses())
        W.watch_pass(now=base + 1010)
        check(pulses()[-1]["status"] == "failed" and len(pulses()) == n,
              "the heartbeat is fresh but the steward still holds a fault incident: the watcher does not clear the row")
        rc, out = cli("file", "STEVE_COVER_PROBE_ITEM", "--for", "BENCH", "--title", "cover probe")
        rc, out = cli("claim", "STEVE_COVER_PROBE_ITEM")
        c0 = model.epoch(W.world()[1].items["STEVE_COVER_PROBE_ITEM"].claim_ts)
        cov1 = W.claim_cover("STEVE_COVER_PROBE_ITEM", c0, c0 + 7200)
        time.sleep(3)
        rc, out = cli("close", "STEVE_COVER_PROBE_ITEM", "--reason", "probe done", "--no-code", "a probe")
        cov2 = W.claim_cover("STEVE_COVER_PROBE_ITEM", c0, c0 + 7200)
        check(cov1 > 1000 and 1 <= cov2 <= 20 and W.claim_cover("STEVE_COVER_PROBE_ITEM", c0 + 5000, c0 + 6000) == 0,
              "closing the item keeps the cover earned before it (live %d, closed %d): %s" % (cov1, cov2, out[-100:]))
        rc, out = cli("file", "STEVE_CLOSED_UNDER_ITEM", "--for", "BENCH", "--title", "closed under")
        rc, out = cli("close", "STEVE_CLOSED_UNDER_ITEM", "--reason", "x", "--no-code", "a probe")
        inc = {"state": "BRAKED", "since": "x", "unowned_s": 700, "level": 1, "item": "STEVE_CLOSED_UNDER_ITEM",
               "told": None}
        sp_n = len(events("spawn"))
        W.escalate(inc, {"reason": "fixture item closed", "jobs": []}, base + 5, "STEVE_CLOSED_UNDER_ITEM")
        check(inc["item"] != "STEVE_CLOSED_UNDER_ITEM" and inc["level"] >= 1 and W.item_open(inc["item"], W.world()),
              "an item closed at level 1 under a continuing fault is replaced: %s" % inc)
        real_rf = W.rimflow
        W.rimflow = lambda *a: (1, "rimflow: only an open item can be raised")
        inc = {"state": "BRAKED", "since": "x", "unowned_s": 2000, "level": 1, "item": item, "told": None}
        W.escalate(inc, {"reason": "r", "jobs": []}, base + 5, item)
        check(inc["level"] == 1 and inc.get("error"), "a refused raise is not recorded as level 2")
        W.rimflow = real_rf
        # T2 (ALARMS_REWIRE_OFF_RETIRED_BENCH): the L1 item goes only to a seat somebody picks up
        check(W.nobody_for(W.ALARM_SEAT, "offline") is None and W.nobody_for("BENCH", "live"),
              "T2: the steward's L1 seat has a drainer (fixture); a needs=live BENCH item would have no receiver")
        os.environ["RIMFLOW_ROUTES"] = real_routes
        nobody_real = W.nobody_for(W.ALARM_SEAT, "offline")
        os.environ["RIMFLOW_ROUTES"] = os.path.join(tmp, "routes.json")
        check(nobody_real is None,      # RIMMANDRAKE_NAME_RECEIVER_FOR_SEAT_ALARMS_PENDING_WITH_NONE
              "T2: on the real table the Conductor seat receives the steward's BENCH offline item: %s" % nobody_real)
        real_nf, real_ol = W.nobody_for, W.open_lane_item
        W.nobody_for, W.open_lane_item = (lambda s, n: "nobody drains %s" % s), (lambda w, now: None)
        inc = {"state": "BRAKED", "since": "x", "unowned_s": 700, "level": 0, "item": None, "told": None}
        sp_n = len(events("spawn"))
        W.escalate(inc, {"reason": "fixture without receiver", "jobs": []}, base + 5, "STEVE_CLOSED_UNDER_ITEM")
        W.nobody_for, W.open_lane_item = real_nf, real_ol
        check(len(events("spawn")) == sp_n and inc["level"] == 0 and "no receiver: nobody drains BENCH" in str(inc.get("error")),
              "T2: with no receiver the L1 spawn is refused, the reason is on the incident, the rung is retried: %s" % inc)
        # OPS_STEVE_UNSTICK_UNCLAIMED_A00D: a skip is not the incident's one wake
        n_wakes = len(wakes)
        last_wake = base + 40000
        S.dump({"ts": W.iso(last_wake), "epoch": last_wake}, T.q("wake.json"))
        cool = int(os.environ.get("TESTQ_WAKE_COOLDOWN_S", "14400"))
        winc = {"state": "BRAKED", "level": 3, "item": item, "told": None, "unowned_s": 9000}
        W.reach_wake_clone, real_reach = (lambda c, i: None), W.reach_wake_clone
        said = W.maybe_wake(winc, {"reason": "r"}, last_wake + 60)
        check(said.startswith("skipped: cooldown") and len(wakes) == n_wakes, "A00D: inside the cooldown it skips: %s" % said)
        said = W.maybe_wake(winc, {"reason": "r"}, last_wake + cool + 60)
        check(said.startswith("started") and len(wakes) == n_wakes + 1,
              "A00D: the same incident wakes once the cooldown ends: %s" % said)
        check(W.maybe_wake(winc, {"reason": "r"}, last_wake + 3 * cool) is None and len(wakes) == n_wakes + 1,
              "A00D: a wake that started is still the one wake of its incident")
        W.reach_wake_clone = real_reach
        # OPS_STEVE_UNSTICK_UNCLAIMED_A00D: a rung never lands on an item its holder walked away from
        left = "STEVE_LANE_UNSTICK_BRAKED_UNOWNED_000A"  # sorts before any mintable hex (digits-only is refused): open_lane_item takes the first
        check(W.rimflow("spawn", "--from", W.STEWARD_ITEM, "--for", "BENCH", "--needs", "offline", "--name", left,
                        "--title", "left behind")[0] == 0 and cli("claim", left)[0] == 0 and
              subprocess.run([sys.executable, ingest.CLI, "start", left, "--why", "selftest"], capture_output=True,
                             text=True, timeout=120, env=dict(os.environ, RIMFLOW_SEAT="BENCH",
                                                              CLAUDE_PROJECT_DIR=ingest.REPO)).returncode == 0,
              "A00D: a claimed, started item")
        fresh, later = time.time(), time.time() + 3 * W.CLAIM_HOLD_S
        w = W.world()
        check(w[1].items[left].state == "doing" and not W.abandoned(left, fresh, w) and W.abandoned(left, later, w),
              "A00D: abandoned once the claim lapsed, not while it holds")
        n_sp = len(events("spawn"))
        check(W.open_lane_item(w, fresh) == left and W.open_lane_item(w, later) != left,
              "A00D: the lost-steward.json search skips a left item: %s" % W.open_lane_item(w, fresh))
        inc = {"state": "BRAKED", "since": "x", "unowned_s": 700, "level": 0, "item": None, "told": None}
        W.escalate(inc, {"reason": "r", "jobs": []}, fresh, left)
        check(inc["item"] == left and len(events("spawn")) == n_sp, "A00D: a live holder keeps the item: %s" % inc)
        inc = {"state": "BRAKED", "since": "x", "unowned_s": 700, "level": 0, "item": None, "told": None}
        W.escalate(inc, {"reason": "r", "jobs": []}, later, left)
        sp = events("spawn")
        check(inc["level"] == 1 and inc["item"] != left and len(sp) == n_sp + 1 and sp[-1]["name"] == inc["item"] and
              W.world()[0].read_name(sp[-1]["for"]) == W.ALARM_SEAT and sp[-1].get("needs") == "offline",
              "A00D: a new fault mints a fresh item relentless can drain: %s" % inc)
        fresh_item = inc["item"]
        inc = {"state": "BRAKED", "since": "x", "unowned_s": 700, "level": 1, "item": left, "told": None}
        W.escalate(inc, {"reason": "r", "jobs": []}, later, None)
        check(inc["item"] == fresh_item and inc["level"] == 1, "A00D: a rung already on a left item moves off it: %s" % inc)
        # OPS_STEVE_UNSTICK_UNCLAIMED_ETBS: Operations' told row is no item to drain, so L3 keeps a drainable one
        told_n = lambda: sum(1 for x in open(os.path.join(os.environ["RM_OPS_WATCH_DIR"], "told.jsonl"),
                                             encoding="utf-8") if x.strip())
        n_sp, n_up, n_told = len(events("spawn")), len(events("raise")), told_n()
        inc = {"state": "BRAKED", "since": "x", "unowned_s": 8000, "level": 3, "item": left, "told": "x"}
        W.escalate(inc, {"reason": "r", "jobs": []}, fresh, None)
        check(inc["item"] == left and inc["level"] == 3 and len(events("raise")) == n_up,
              "ETBS: a live holder at L3 keeps the item: %s" % inc)
        W.escalate(inc, {"reason": "r", "jobs": []}, later, None)
        check(inc["item"] == fresh_item and inc["level"] == 3 and inc["told"] == "x" and told_n() == n_told and
              len(events("spawn")) == n_sp and len(events("raise")) == n_up + 1,
              "ETBS: a left item at L3 moves to a raised drainable item, no second told row: %s" % inc)
        W.escalate(inc, {"reason": "r", "jobs": []}, later, None)
        check(len(events("raise")) == n_up + 1, "ETBS: settled at L3, the next pass adds nothing: %s" % inc)
        real_drop, real_pb = W.drop_as_bench, W.publish_bench
        dropped = []
        W.drop_as_bench, W.publish_bench = (lambda i, r: dropped.append(i) or (0, "ok")), (lambda: "pushed")
        check(W.retire([left], "w", fresh) == [left] and not dropped, "A00D: retire leaves an item with a live holder")
        check(W.retire([left], "w", later) == [] and dropped == [left], "A00D: retire drops a left item")
        W.drop_as_bench, W.publish_bench = real_drop, real_pb
        for it_id in (left, fresh_item):
            cli("drop", it_id, "--reason", "selftest", "--why", "selftest")
        reset()
        fd = W.lock_open()
        real_waits = W.LOCK_WAIT_S, W.STEWARD_LOCK_WAIT_S
        try:
            W.LOCK_WAIT_S = W.STEWARD_LOCK_WAIT_S = 0.3  # budget: fixture
            check(W.steward_pass(now=base + 20000, mods=["Mock"]) is None, "a concurrent pass is refused by the lock")
        finally:
            fd.close()
        W.LOCK_WAIT_S, W.STEWARD_LOCK_WAIT_S = real_waits
        # a spawn that landed but whose incident never reached disk: the next pass finds the open item, no duplicate
        filler("INVALID", "HANG", base), filler("INVALID", "HANG", base)
        step(base + 30000)
        step(base + 30700)
        n1 = len(events("spawn"))
        os.remove(T.q("steward.json"))
        step(base + 31000)
        step(base + 31700)
        check(len(events("spawn")) == n1, "a lost steward.json does not mint a second item while one is open")
        # OPS_STEVE_UNSTICK_VHRP: a torn ledger shard (NULs after an unclean stop) once killed the steward AND its
        # watcher inside escalate() before either wrote its heartbeat, for 87 min; both must keep writing
        torn = os.path.join(tmp, "ledger", "events", "TORN.jsonl")
        with open(torn, "w") as f:
            f.write("\0" * 64 + "\n")
        try:
            W.world()
            check(False, "VHRP control: the torn shard makes the ledger unreadable")
        except W.LedgerUnreadable:
            check(True, "VHRP control: the torn shard makes the ledger unreadable")
        sj0 = T.read_json(T.q("steward.json")) or {}
        inc0 = dict(sj0.get("incident") or {}, item=None, level=0, error=None, unowned_s=W.L1_S + 60)
        S.dump(dict(sj0, incident=inc0), T.q("steward.json"))
        n_sp = len(events("spawn"))
        try:
            rec = step(base + 32000)
            died = None
        except Exception as e:      # noqa: BLE001 -- the defect under test
            rec, died = None, e
        sj = T.read_json(T.q("steward.json")) or {}
        inc = sj.get("incident") or {}
        check(died is None and sj.get("epoch") == base + 32000 and sj.get("fault") is True,
              "VHRP: a torn ledger does not stop the steward writing steward.json: %s %s" % (died, sj.get("state")))
        check(str(inc.get("error") or "").startswith(W.LEDGER_ERR) and not inc.get("item")
              and len(events("spawn")) == n_sp,
              "VHRP: the blind ladder is on the incident, no item claimed: %s" % inc.get("error"))
        S.dump(dict(sj, written=None, epoch=base + 32000 - 2 * W.STALE_S - 400), T.q("steward.json"))
        real_rt = W.restart_tick
        W.restart_tick = lambda: "exit 0"
        try:
            S.dump({"first_seen": base, "epoch": base + 32000, "incident": {
                "state": "STALE_HEARTBEAT", "since": W.iso(base + 31000), "unowned_s": 0, "level": 0, "item": None,
                "told": None, "restarted": "already"}}, T.q("steward_watch.json"))
            try:
                wst, died = W.watch_pass(now=base + 32000 + W.L1_S), None
            except Exception as e:  # noqa: BLE001
                wst, died = None, e
        finally:
            W.restart_tick = real_rt
        wj = T.read_json(T.q("steward_watch.json")) or {}
        check(died is None and wj.get("epoch") == base + 32000 + W.L1_S
              and str((wj.get("incident") or {}).get("error") or "").startswith(W.LEDGER_ERR),
              "VHRP: the watcher writes steward_watch.json with its blind ladder: %s %s" % (died, wj.get("incident")))
        # a fault pass whose incident already holds an item reads claim_cover (capped_cover) before escalate()
        S.dump(dict(sj, written=None, epoch=base + 32050, fault=True, incident=dict(inc, item="VHRP_PROBE_ITEM", level=1,
                                                                       error=None)), T.q("steward.json"))
        try:
            step(base + 32100)
            died = None
        except Exception as e:      # noqa: BLE001
            died = e
        sj = T.read_json(T.q("steward.json")) or {}
        check(died is None and sj.get("epoch") == base + 32100,
              "VHRP: a fault pass with an incident item writes steward.json on a torn ledger: %s" % died)
        # retire() replays the ledger per item: it must hand the items back, not raise
        try:
            left, died = W.retire(["VHRP_PROBE_ITEM"], "w", base + 32150), None
        except Exception as e:      # noqa: BLE001
            left, died = None, e
        check(died is None and left == ["VHRP_PROBE_ITEM"],
              "VHRP: retire keeps its items on a torn ledger: %s %s" % (died, left))
        # the watcher's retire of a recovered incident's items runs before steward_watch.json is written
        S.dump(dict(sj, written=None, epoch=base + 32190), T.q("steward.json"))
        S.dump({"first_seen": base, "epoch": base + 32100, "incident": None, "to_retire": ["VHRP_PROBE_ITEM"]},
               T.q("steward_watch.json"))
        try:
            W.watch_pass(now=base + 32200)
            died = None
        except Exception as e:      # noqa: BLE001
            died = e
        wj = T.read_json(T.q("steward_watch.json")) or {}
        check(died is None and wj.get("epoch") == base + 32200 and wj.get("to_retire") == ["VHRP_PROBE_ITEM"],
              "VHRP: a watch pass with items to retire writes steward_watch.json on a torn ledger: %s %s"
              % (died, wj.get("to_retire")))
        # level >= 2 with an item and no wake yet: maybe_wake reads claim_pauses (the ledger) before either heartbeat
        winc = {"state": "PAUSED", "since": W.iso(base + 31000), "unowned_s": W.L3_S - 60, "level": 2,
                "item": "VHRP_PROBE_ITEM", "told": None, "wake": None, "error": None}
        n_wake = len(journal("wake"))
        try:
            got, died = W.maybe_wake(dict(winc), {"reason": "r", "jobs": []}, base + 32210), None
        except Exception as e:      # noqa: BLE001
            got, died = None, e
        check(died is None and got is None and len(journal("wake")) == n_wake,
              "VHRP: maybe_wake on a torn ledger neither raises nor wakes: %s %s" % (died, got))
        S.dump(dict(sj, written=None, epoch=base + 32220, fault=True, incident=dict(inc, **{k: winc[k] for k in
                                                                            ("item", "level", "wake", "error")})),
               T.q("steward.json"))
        try:
            step(base + 32230)
            died = None
        except Exception as e:      # noqa: BLE001
            died = e
        sj = T.read_json(T.q("steward.json")) or {}
        check(died is None and sj.get("epoch") == base + 32230 and (sj.get("incident") or {}).get("level") == 2,
              "VHRP: a level-2 fault pass holding an item writes steward.json on a torn ledger: %s" % died)
        S.dump(dict(sj, written=None, epoch=base + 32230 - 2 * W.STALE_S - 400), T.q("steward.json"))
        S.dump({"first_seen": base, "epoch": base + 32230, "incident": dict(
            winc, state="STALE_HEARTBEAT", unowned_s=0, restarted="already")}, T.q("steward_watch.json"))
        try:
            W.watch_pass(now=base + 32240)
            died = None
        except Exception as e:      # noqa: BLE001
            died = e
        wj = T.read_json(T.q("steward_watch.json")) or {}
        check(died is None and wj.get("epoch") == base + 32240 and (wj.get("incident") or {}).get("level") == 2,
              "VHRP: a level-2 watch pass holding an item writes steward_watch.json on a torn ledger: %s" % died)
        os.remove(torn)
        S.dump({"first_seen": base, "epoch": base + 32000, "incident": None}, T.q("steward_watch.json"))
        rec = step(base + 32700)
        inc = (rec or {}).get("incident") or {}
        check(not inc.get("error") and inc.get("item") and inc.get("level", 0) >= 1,
              "VHRP: a readable ledger again lets the ladder climb and clears the error: %s" % inc)
        reset()
        os.remove(T.q("steward.json"))
        t_incident_lifecycle(W, step, finished, events, base + 40000)
        t_cause_identity(W, step, base + 40200)
        t_a_lane_cause_ticket_seen_in_two_incidents_gets_one_work_run(W)
        t_one_lane_cause_seen_twice_gets_one_cause_id_and_a_work_run(W, T, step, finished, events, reset, base + 40400)
        t_one_ssh_outage_is_one_cause_and_ends_when_ssh_answers(W, T, step, events, reset, running, base + 60000)
        W.restart_tick = lambda: "exit 0"
        t_the_watcher_ages_steward_json_from_its_write(W, T, base + 40600)
        # ------------------------------------------------ units
        # the unit texts live in Utils/systemd/ since 76bd31f806 (testq.UNITS is gone: one home for every unit text)
        udir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "systemd")
        t_the_steward_outwaits_a_watcher_pass(W, base + 40800, udir)
        t_a_reboot_is_no_stopped_steward(W, T, base + 41000)
        t_an_unreadable_steward_json_has_no_made_up_age(W, T, base + 41200, tmp)
        UNITS = {n: open(os.path.join(udir, n)).read() for n in os.listdir(udir)
                 if n.startswith("testq-") and os.path.isfile(os.path.join(udir, n))}     # testq-.service.d is a folder of drop-ins
        units = UNITS.get("testq-tick.service", "")
        order = [units.find(x) for x in ("testq.py tick", "testq.py fill", "testq.py steward", "ingest.py")]
        check(all(o > 0 for o in order) and order == sorted(order), "tick service: tick, fill, steward, ingest")
        check("testq-steward-watch.timer" in UNITS and "steward-watch" in UNITS.get("testq-steward-watch.service", "")
              and "pull" not in UNITS.get("testq-steward-watch.service", "pull"), "the watcher has its own timer and never pulls")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("ALL PASS" if not FAILS else "%d FAILED" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
