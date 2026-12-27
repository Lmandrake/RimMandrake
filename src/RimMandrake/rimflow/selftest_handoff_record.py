#!/usr/bin/env python3
"""selftest_handoff_record.py - the promises of handoff_record.py, one test each, by the promise's name.

Page: design/specs/2026-12-06-pipeline-integration/boundary.md. Item RIMMANDRAKE_BUILD_HANDOFF_FORM_ONE_WRITER_ONE_TABLE.
Every test writes only a temporary journal and a temporary Conductor log; the real table handoff_routes.json is read,
and a copy of it is changed where a test needs a live writer. Exit 0 all pass; 1 a test failed (named).
"""
import contextlib
import copy
import io
import datetime as dt
import json
import os
import shutil
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import handoff_record as H  # noqa: E402

TABLE = H.load_routes()
T0 = dt.datetime(2026, 12, 7, 10, 0, tzinfo=dt.timezone.utc)
FAILS = []
TMP = tempfile.mkdtemp(prefix="selftest_handoff_record_")


os.environ["RM_CONDUCTOR_LOG"] = os.path.join(TMP, "conductor_log.md")   # the bridge's lines, never the real log
os.environ.pop("RM_HANDOFF_WRITERS", None)


def jpath(name):
    """A journal of its own folder: the writer state file sits beside the journal, so no two tests share one."""
    d = os.path.join(TMP, name)
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, "handoffs.jsonl")


def no_ledger(iid):
    return "open"


def rec(**kw):
    r = {"writer": "list_dispatch", "ticket": "T_ONE_TWO", "kind": "work runs ended, check still fails",
         "outcome": "failed", "reason": "fix-unknown", "ticket_state": "open"}
    r.update(kw)
    return r


def w(path, at_min=0, table=None, **kw):
    return H.write(rec(**kw), path=path, table=table or TABLE, now=T0 + dt.timedelta(minutes=at_min),
                   state_of=no_ledger)


def no_since(table=None):
    """A copy of the table with no `writers_since`: a test that counts lines at T0 (before the real shadow start)."""
    t = copy.deepcopy(table or TABLE)
    t.pop("writers_since", None)
    return t


def live_table(*writers):
    t = copy.deepcopy(TABLE)
    for x in writers:
        t["writers"][x] = "live"
    return t


def run(fn):
    name = fn.__name__[2:]
    try:
        fn()
        print("PASS %s" % name)
    except Exception as e:                       # noqa: BLE001  an error in a test is that test's failure, by name
        FAILS.append(name)
        print("FAIL %s: %s: %s" % (name, type(e).__name__, e))


# ---- the form --------------------------------------------------------------------------------------------------------

def t_a_missing_field_is_repaired_or_refused_by_name():
    p = jpath("form")
    for field in ("writer", "kind", "outcome"):
        try:
            w(p, **{field: None})
        except H.Refused as e:
            assert field in str(e), "the refusal does not name %s: %s" % (field, e)
        else:
            raise AssertionError("a record with no %s was written" % field)
    try:
        w(p, reason=None)
    except H.Refused as e:
        assert "reason" in str(e)
    else:
        raise AssertionError("a failed record with no reason was written")
    try:
        w(p, ticket=None)
    except H.Refused as e:
        assert "about" in str(e)
    else:
        raise AssertionError("a record with neither ticket nor about was written")
    try:
        w(p, reason="no-such-reason")
    except H.Refused as e:
        assert "no-such-reason" in str(e)
    else:
        raise AssertionError("an unknown reason was written")
    r, what = H.write(rec(ticket_state=None, at="not a time", to="Conductor", repeats=7, **{"try": 7}),
                      path=p, table=TABLE,
                      now=T0, state_of=lambda i: "open")
    assert what == "new" and r["ticket_state"] == "open", "ticket_state was not read from the ledger"
    assert r["at"] == H.iso(T0), "a bad `at` was not replaced by the time of writing"
    assert r["try"] == 1 and r["to"] == "list_dispatch", "the writer's own to/try were taken"
    assert r["repeats"] == 0, "the writer's own repeats count was taken"
    r2, _ = w(p, outcome="alarm", reason=None, kind="a run long on one check", ticket="T_ALARM_ONE")
    assert r2["reason"] == "-" and r2["to"] == "Conductor", "an alarm with no reason was not written with '-'"


def t_a_closed_ticket_routes_to_nobody():
    p = jpath("closed")
    for st in H.CLOSED:
        r, _ = w(p, ticket="T_CLOSED_" + st.upper(), ticket_state=st)
        assert r["to"] == "nobody", "a record about a %s ticket went to %s" % (st, r["to"])
    r, _ = w(p, ticket="T_CLOSED_CLONE", ticket_state="done", kind="clone kept, not returned", reason="clone-kept",
             about="clone:/clones/T-17")
    assert r["to"] == "detached_helper", "a kept clone of a closed ticket was silenced (%s)" % r["to"]


def t_a_branch_of_a_closed_ticket_keeps_its_route():
    r, _ = w(jpath("closed_branch"), writer="outside_review_lander", ticket_state="done",
             kind="outside-review branch not landed", outcome="refused", reason="independent",
             about="branch:outside-review/X")
    assert r["to"] == "list_dispatch", "a branch of a closed ticket was silenced"


def t_a_role_alarm_on_a_closed_ticket_still_reaches_the_conductor():
    """2026-12-26: the ledger ticket of the role Operations was closed, so each alarm that Operations was down went to
    nobody for 25 h. An alarm about a thing that ends with its ticket still goes to nobody."""
    import dispatcher as DISP
    real, path = H.shadow_write, jpath("closed_role")
    H.shadow_write = lambda raw, **k: real(raw, path=path, state_of=lambda _: "done", **k)
    try:
        kinds = ("role:Operations:stop_failed", "role:Operations:not_running",
                 "role:Conductor:not_running", "helper_lost:abc")
        records = {k: DISP._shadow_escalation({"kind": k, "ticket": "T_ROLE_NOTES"}, "down", T0) for k in kinds}
    finally:
        H.shadow_write = real
    said = {k: record["to"] for k, record in records.items()}
    assert said == {"role:Operations:stop_failed": "Conductor", "role:Operations:not_running": "Conductor",
                    "role:Conductor:not_running": "Conductor", "helper_lost:abc": "nobody"}, said
    subjects = {k: records[k]["about"] for k in kinds[:-1]}
    assert subjects == {"role:Operations:stop_failed": "role:Operations",
                        "role:Operations:not_running": "role:Operations",
                        "role:Conductor:not_running": "role:Conductor"}, subjects


def t_a_repeat_on_a_closed_ticket_leaves_the_receiver_inbox():
    p = jpath("closed_repeat")
    t = live_table("list_dispatch")
    first, _ = w(p, table=t)
    assert len(H.inbox("list_dispatch", path=p, now=T0, table=t)) == 1
    repeat, what = w(p, 1, table=t, ticket_state="done", evidence="run:closed")
    assert what == "repeat" and repeat["key"] == first["key"] and repeat["repeats"] == 1
    stored = H.state(H.read_events(p))[first["key"]]
    assert stored["to"] == "nobody" and stored["route_row"] == "closed-ticket", stored
    assert repeat["to"] == stored["to"] and repeat["ticket_state"] == stored["ticket_state"]
    assert H.inbox("list_dispatch", path=p, now=T0, table=t) == []


def t_a_repeat_of_an_unsettled_record_adds_to_repeats():
    p = jpath("repeat")
    a, w1 = w(p, kind="check holds, close refused: owed criterion", reason="close-refused", next_act="add criterion C2")
    b, w2 = w(p, 5, kind="check holds, close refused: owed criterion", reason="close-refused",
              next_act="show guard G failing", evidence="refusal:102")
    assert (w1, w2) == ("new", "repeat") and b["key"] == a["key"], "the repeat wrote a new record"
    s = H.state(H.read_events(p))[a["key"]]
    assert s["repeats"] == 1, "repeats is %s, want 1" % s["repeats"]
    assert "show guard G failing" in s["next_act"] and s["evidence"] == "refusal:102", \
        "the repeat's newer repair or evidence was lost: %s / %s" % (s["next_act"], s["evidence"])
    assert len([e for e in H.read_events(p) if e["ev"] == "record"]) == 1


def t_two_subjects_are_two_cases():
    p = jpath("subjects")
    a, _ = w(p, kind="clone kept, not returned", reason="clone-kept", about="clone:/clones/T-17")
    b, what = w(p, kind="clone kept, not returned", reason="clone-kept", about="clone:/clones/T-18")
    assert what == "new" and a["key"] != b["key"], "a second clone of one ticket was merged into the first"
    assert b["try"] == 1, "the second clone's first failure is try %s" % b["try"]


def t_a_record_after_a_settled_one_gets_the_next_try():
    p = jpath("try")
    a, _ = w(p, evidence="run:r1")
    assert a["try"] == 1 and a["route_row"] == "fix-unknown-first"
    H.settle(a["key"], "list_dispatch", "launched run r2", path=p, now=T0)
    b, what = w(p, 10, evidence="run:r2")
    assert what == "new" and b["try"] == 2 and b["route_row"] == "fix-unknown-consult", (b["try"], b["route_row"])
    H.settle(b["key"], "list_dispatch", "launched a consult", path=p, now=T0)
    c, _ = w(p, 20, evidence="run:r3")
    assert c["try"] == 3 and c["route_row"] == "fix-unknown-pilot", (c["try"], c["route_row"])


def t_try_starts_again_after_a_close():
    p = jpath("episode")
    for n in range(2):
        r, _ = w(p, n * 10, evidence="run:old%d" % n)
        H.settle(r["key"], "list_dispatch", "launched", path=p, now=T0)
    w(p, 30, writer="rimflow_close", kind="ticket closed", outcome="done", reason=None, ticket_state="done")
    r, _ = w(p, 40, evidence="run:new")
    assert r["try"] == 1, "the first failure after the ticket closed and reopened is try %s" % r["try"]


def t_a_ticket_close_settles_its_pending_close_refusal():
    p = jpath("close_settles_refusal")
    refusal, _ = w(p, writer="rimflow_close", kind="close refused (a guard)",
                   outcome="refused", reason="close-refused")
    assert [r["key"] for r in H.inbox("list_dispatch", path=p, now=T0)] == [refusal["key"]]

    w(p, 1, writer="rimflow_close", kind="ticket closed", outcome="done", reason=None, ticket_state="done")

    stored = H.state(H.read_events(p))[refusal["key"]]
    assert stored["settled"], stored
    assert H.inbox("list_dispatch", path=p, now=T0 + dt.timedelta(minutes=1)) == []


def t_two_reports_of_one_run_are_one_try():
    p = jpath("onerun")
    a, _ = w(p, writer="work_bundle", kind="bundle refused or stopped", outcome="refused", evidence="run:bundle-31")
    b, _ = w(p, 1, kind="work runs ended, check still fails", evidence="run:bundle-31")
    assert b["try"] == a["try"] == 1, "one run reported twice counted as try %s" % b["try"]


def t_a_key_is_unique_and_settle_takes_only_a_key():
    p = jpath("keys")
    a, _ = w(p, kind="check holds, close refused: owed criterion", reason="close-refused")
    H.settle(a["key"], "list_dispatch", "close-fix run launched", path=p, now=T0)
    b, _ = w(p, 5, kind="check holds, close refused: owed criterion", reason="close-refused")
    assert a["key"] != b["key"], "two records of one case share a key"
    assert H.settle(a["key"], "list_dispatch", "late", path=p, now=T0)[1] == "already"
    assert not H.state(H.read_events(p))[b["key"]]["settled"], "settling the old record settled the new one"
    try:
        H.settle(H.case_of(b), "list_dispatch", "x", path=p)
    except H.Refused:
        pass
    else:
        raise AssertionError("settle accepted a case instead of a key")


def t_only_the_receiver_or_the_conductor_settles():
    p = jpath("owner_of_settle")
    a, _ = w(p)
    try:
        H.settle(a["key"], "list_effect", "not mine", path=p)
    except H.Refused as e:
        assert "list_dispatch" in str(e)
    else:
        raise AssertionError("another program settled the record")
    assert H.settle(a["key"], "Conductor", "read it", path=p)[1] == "settled"


# ---- the table -------------------------------------------------------------------------------------------------------

def t_a_narrow_row_comes_before_its_general_row():
    rows = TABLE["rows"]
    idx = {r["id"]: n for n, r in enumerate(rows)}

    def narrower(a, b):          # every record that a matches, b also matches: a is narrower
        ma, mb = a.get("match", {}), b.get("match", {})
        for f in ("outcome", "reason", "kind", "writer"):
            if f in mb and not (f in ma and set(ma[f]) <= set(mb[f])):
                return False
        if "try_min" in mb and ma.get("try_min", 1) < mb["try_min"]:
            return False
        if "try_max" in mb and ma.get("try_max", 10 ** 6) > mb["try_max"]:
            return False
        order = {"open": 2, "any": 1}
        if "ticket" in mb and order.get(ma.get("ticket"), 0) < order.get(mb["ticket"], 3) and ma.get("ticket") != mb["ticket"]:
            return False
        return ma != mb
    for i, a in enumerate(rows):
        for b in rows[:i]:
            assert a["match"] != b["match"], "row %s duplicates row %s" % (a["id"], b["id"])
            if narrower(a, b):
                assert idx[a["id"]] < idx[b["id"]], "row %s is narrower than %s but comes after it" % (a["id"], b["id"])
    assert idx["fix-unknown-pilot"] < idx["fix-unknown-consult"] < idx["fix-unknown-first"]
    assert idx["clone-kept-third"] < idx["clone-kept"]
    assert idx["close-fix-failed"] < idx["close-refused-first"]
    assert idx["operations-refused"] < idx["elsewhere"]


def t_every_reason_in_the_list_has_a_row():
    for reason in TABLE["reasons"]:
        r = {"writer": "list_dispatch", "ticket": "T_R", "ticket_state": "open", "kind": "work runs ended, check still fails",
             "outcome": "failed", "reason": reason, "try": 1, "about": None}
        to, act, row = H.route(r, TABLE)
        assert row not in ("gap",), "reason %s has no row" % reason


def t_the_table_is_whole():
    ids = [r["id"] for r in TABLE["rows"]]
    assert len(ids) == len(set(ids)), "two rows share an id"
    for r in TABLE["rows"]:
        assert r["to"] in TABLE["receivers"] + [H.WRITER_ITSELF], "row %s sends to %r, not a receiver" % (r["id"], r["to"])
        for k in r["match"].get("kind", []):
            assert k in TABLE["kinds"], "row %s names kind %r that is not in the kind list" % (r["id"], k)
        for k in r["match"].get("reason", []):
            assert k in TABLE["reasons"], "row %s names reason %r that is not in the reason list" % (r["id"], k)
        for k in r["match"].get("writer", []):
            assert k in TABLE["writers"], "row %s names writer %r that is not in the writer list" % (r["id"], k)
    assert all(v in ("shadow", "live") for v in TABLE["writers"].values())


def t_each_example_of_section_3_routes_as_written():
    # (record, to) - the twenty examples of design.md §3, with the fields the page gives them
    ex = [
        (dict(writer="work_bundle", kind="bundle refused or stopped", outcome="refused", reason="fix-unknown"), "list_dispatch"),
        (dict(writer="detached_helper", kind="clone kept, not returned", outcome="failed", reason="clone-kept",
              about="clone:/c/T"), "detached_helper"),
        (dict(writer="detached_helper", kind="run ended: killed by a pipe stop", outcome="failed",
              reason="killed-by-stop"), "list_dispatch"),
        (dict(writer="list_dispatch", kind="shape run ended, still no check and no route", outcome="failed",
              reason="fix-unknown"), "list_dispatch"),
        (dict(writer="detached_helper", kind="run ended: outcome unknown (no exit read)", outcome="failed",
              reason="no-result"), "run_end_class"),
        (dict(writer="list_effect", kind="check holds, close refused: nothing to publish (already closed)",
              outcome="refused", reason="already-closed", ticket_state="done"), "nobody"),
        (dict(writer="list_dispatch", kind="run ended with no LEFT OPEN note, check fails", outcome="failed",
              reason="fix-unknown"), "list_dispatch"),
        (dict(writer="whole_jobs", kind="job ended: done", outcome="done", reason=None), "nobody"),
        (dict(writer="list_effect", kind="check holds, close refused: owed criterion", outcome="refused",
              reason="close-refused"), "list_dispatch"),
        (dict(writer="list_dispatch", kind="work runs ended, check still fails", outcome="failed",
              reason="fix-unknown", **{"try": 2}), "list_dispatch"),
        (dict(writer="list_dispatch", kind="no outcome check and no route", outcome="refused",
              reason="launch-failed"), "work_router"),
        (dict(writer="list_dispatch", kind="close-fix run ended, close still refused (guard)", outcome="refused",
              reason="close-refused"), "Conductor"),
        (dict(writer="detached_helper", kind="run ended: killed, cause unknown, no result", outcome="failed",
              reason="killed-system"), "list_dispatch"),
        (dict(writer="maturation_dispatch", kind="a run long on one check", outcome="alarm", reason=None), "Conductor"),
        (dict(writer="incident", ticket=None, about="incident:work_belt-20261122081203",
              kind="incident unacked: disk.pool or seat dirt", outcome="alarm", reason="unacked"), "Operations"),
        (dict(writer="incident", ticket=None, about="incident:maturation-20261121225203",
              kind="incident unacked: maturation (other)", outcome="alarm", reason="unacked"), "Operations"),
        (dict(writer="incident", ticket=None, about="incident:timers-20261120004117",
              kind="incident unacked: timers failed", outcome="alarm", reason="unacked"), "Operations"),
        (dict(writer="outside_review_lander", kind="outside-review branch not landed", outcome="refused",
              reason="independent", about="branch:outside-review/X"), "list_dispatch"),
        (dict(writer="seat_restart", ticket=None, about="seat:BENCH",
              kind="seat restart held: background command running", outcome="refused", reason="files-held"),
         "seat_restart"),
        (dict(writer="maturation_rescue", ticket=None, about="mod:Pyrelands", kind="rescue proposed", outcome="alarm",
              reason=None), "Conductor"),
    ]
    for n, (fields, want) in enumerate(ex, 1):
        r = {"ticket": "T_EXAMPLE", "ticket_state": "open", "try": 1}
        r.update(fields)
        norm, _ = H.normalise(r, TABLE, now=T0, state_of=no_ledger)
        norm["try"] = r.get("try", 1)
        to, act, row = H.route(norm, TABLE)
        assert to == want, "example %d routes to %s (row %s), the page says %s" % (n, to, row, want)
    # the narrow cases the page names beside the examples
    for t, want in ((3, "Operations"), (1, "detached_helper")):
        r = {"writer": "detached_helper", "ticket": "T", "ticket_state": "open", "kind": "clone kept, not returned",
             "outcome": "failed", "reason": "clone-kept", "about": "clone:/c/T", "try": t}
        assert H.route(r, TABLE)[0] == want
    r = {"writer": "Operations", "ticket": "T_OPERATIONS", "ticket_state": "open",
         "about": "incident:timers-1", "try": 1, "kind": "incident read", "outcome": "refused", "reason": "no-tool"}
    to, _, row = H.route(r, TABLE)
    assert (to, row) == ("Conductor", "operations-refused"), (to, row)


# ---- delivery --------------------------------------------------------------------------------------------------------

def t_a_shadow_writer_delivers_nothing():
    p = jpath("shadow")
    w(p)
    assert H.inbox("list_dispatch", path=p, now=T0, table=TABLE) == [], "a shadow writer's record was delivered"
    t = live_table("list_dispatch")
    got = H.inbox("list_dispatch", path=p, now=T0, table=t)
    assert len(got) == 1 and got[0]["to"] == "list_dispatch", "a live writer's record was not delivered"


def t_a_late_record_gives_one_conductor_entry_per_receiver():
    p = jpath("late")
    t = live_table("list_dispatch", "detached_helper")
    for n in range(3):
        w(p, table=t, ticket="T_LATE_%d" % n, evidence="run:x%d" % n)
    w(p, table=t, ticket="T_STOPPED", kind="run ended: killed by a pipe stop", writer="detached_helper",
      reason="killed-by-stop")
    # A stopped receiver must be reported after the boundary's 24-hour default.
    early = T0 + dt.timedelta(hours=23)
    assert H.inbox("Conductor", path=p, now=early, table=t) == [], "a record before 24 hours reached the Conductor"
    later = T0 + dt.timedelta(hours=25)
    cond = H.inbox("Conductor", path=p, now=later, table=t)
    assert len(cond) == 1 and cond[0]["receiver"] == "list_dispatch" and cond[0]["count"] == 3, \
        "the Conductor's inbox holds %r" % [(c.get("key"), c.get("count")) for c in cond]
    own = H.inbox("list_dispatch", path=p, now=later, table=t)
    assert len(own) == 4 and sum(1 for r in own if r["overdue"]) == 3, "late records left their own inbox"
    assert not any(r["overdue"] for r in own if r["route_row"] == "killed-by-stop"), "a wait on a pipe stop went late"
    assert H.inbox("Conductor", path=p, now=T0, table=t) == [], "a record before its limit reached the Conductor"


def t_the_text_inbox_prints_the_overdue_receiver_summary():
    p = jpath("late_text")
    t = live_table("list_dispatch")
    w(p, table=t)
    later = T0 + dt.timedelta(hours=t["inbox_limit_h"]["default"] + 1)
    output = io.StringIO()
    with patch.object(H, "load_routes", return_value=t), patch.object(H, "utcnow", return_value=later):
        with contextlib.redirect_stdout(output):
            assert H.main(["inbox", "Conductor", "--journal", p]) == 0
    assert "list_dispatch did not act on 1 record(s)" in output.getvalue(), output.getvalue()


def t_the_bridge_writes_a_conductor_line():
    p, log = jpath("bridge"), os.path.join(TMP, "conductor.md")
    t = live_table("rimflow_close")
    H.write(rec(writer="rimflow_close", kind="close-fix run ended, close still refused (guard)", reason="close-refused",
                outcome="refused"), path=p, table=t, now=T0, state_of=no_ledger, conductor_log=log)
    with open(log, encoding="utf-8") as f:
        lines = [line for line in f if "NEEDS CONDUCTOR (handoff rimflow_close): T_ONE_TWO " in line]
    assert len(lines) == 1, "expected one bridge line, got %r" % lines
    t["writers"]["rimflow_close"] = "shadow"
    H.write(rec(writer="rimflow_close", ticket="T_SHADOWED", kind="close-fix run ended, close still refused (guard)",
                reason="close-refused", outcome="refused"), path=p, table=t, now=T0, state_of=no_ledger,
            conductor_log=log)
    assert "T_SHADOWED" not in open(log).read(), "a shadow writer's record was bridged"


def t_a_test_never_writes_the_live_journal():
    os.environ.setdefault("RM_UNDER_SELFTEST", "1")
    try:
        H.write(rec(), path=H.LIVE_JOURNAL, table=TABLE, now=T0, state_of=no_ledger)
    except H.TestWroteLiveJournal:
        pass
    else:
        raise AssertionError("a test process wrote the live journal")


def t_a_line_that_does_not_parse_is_could_not_look():
    p = jpath("torn")
    w(p)
    with open(p, "a") as f:
        f.write("{not json\n")
    try:
        H.inbox("list_dispatch", path=p, now=T0, table=TABLE)
    except H.CouldNotLook:
        pass
    else:
        raise AssertionError("a journal line that does not parse was skipped")
    assert H.read_events(jpath("absent")) == [], "an absent journal did not read as empty"


def t_the_census_reads_each_writer():
    p = jpath("census")
    old = [{"writer": "outside_review_lander", "first": "outside-review/X is not landed", "ts": T0},
           {"writer": "outside_review_lander", "first": "outside-review/X is not landed, again", "ts": T0},
           {"writer": "list_effect", "first": "an old line with no record", "ts": T0}]
    w(p, writer="outside_review_lander", kind="outside-review branch not landed", outcome="refused",
      reason="independent", text="outside-review/X is not landed")
    w(p, 1, writer="outside_review_lander", kind="outside-review branch not landed", outcome="refused",
      reason="independent", text="outside-review/X is not landed, again")
    w(p, writer="maturation_rescue", ticket=None, about="mod:Pyrelands", kind="rescue proposed", outcome="alarm",
      reason=None, text="RESCUE PROPOSED: Pyrelands")
    w(p, writer="whole_jobs", kind="job ended: done", outcome="done", reason=None)
    c = H.census(days=7, path=p, now=T0 + dt.timedelta(hours=1), table=no_since(),
                 lines=old + [{"writer": "maturation_rescue", "first": "RESCUE PROPOSED: Pyrelands", "ts": T0}])
    got = {k: c[k]["verdict"] for k in ("outside_review_lander", "list_effect", "maturation_rescue", "whole_jobs", "pager")}
    want = {"outside_review_lander": "both", "list_effect": "old", "maturation_rescue": "cutover", "whole_jobs": "form",
            "pager": "none"}
    assert got == want, "census verdicts %r, want %r" % (got, want)
    # --check: a verdict outside form/cutover/none, or a writer still in shadow, keeps it from holding (ticket 9)
    bad = H.census_check(c)
    assert "outside_review_lander (both, shadow)" in bad and "pager (shadow)" in bad, bad
    assert not [b for b in bad if b.startswith(("rimflow_close", "incident"))], bad


def t_the_census_matches_a_repeat_inside_its_window():
    p = jpath("census_repeat_window")
    w(p, at_min=-8 * 24 * 60, text="outside the window")
    _, what = w(p, text="failure reported again")
    assert what == "repeat"
    lines = [{"writer": "list_dispatch", "first": "failure reported again", "ts": T0}]
    got = H.census(days=7, path=p, now=T0 + dt.timedelta(hours=1), table=no_since(), lines=lines)["list_dispatch"]
    assert got["verdict"] == "both" and got["matched"] == 1, got


def t_the_replay_checks_hold():
    # replay_check reads the counts of replay_counts: written rows, one planted fault each, then a clean set
    def row(kind, origin, to, ticket, state="open", what="new"):
        return ({"kind": kind, "origin": origin}, {"ticket": ticket, "to": to, "ticket_state": state}, what)
    clean = [row("job ended: done", "x", "nobody", "T1", "done"),
             row("bundle refused or stopped", "work bundle", "list_dispatch", "T2"),
             row("check holds, close refused: owed criterion", "rimflow close", "list_dispatch", "T3"),
             row("close-fix run ended, close still refused (guard)", "rimflow close", "Conductor", "T3"),
             row("no outcome check and no route", "ticket lane", "list_dispatch", "T4")]
    assert H.replay_check(H.replay_counts(clean)) == [], H.replay_check(H.replay_counts(clean))
    planted = [
        (row("job ended: done", "x", "Conductor", "T9", "done"), "5.1"),
        (row("bundle refused or stopped", "work bundle", "Conductor", "T9"), "5.2"),
        (row("check holds, close refused: owed criterion", "rimflow close", "Conductor", "T9"), "5.3"),
        (row("shape run ended, still no check and no route", "shape run", "Conductor", "T9"), "5.5"),
    ]
    for r, sec in planted:
        bad = H.replay_check(H.replay_counts(clean + [r]))
        assert any(b.startswith(sec) for b in bad), "a planted %s fault passed the replay check: %r" % (sec, bad)
    assert "--check" in open(H.__file__).read() and "replay_check(cnt)" in open(H.__file__).read()


def t_shadow_write_records_or_skips_safely():
    p = jpath("shadow_write")
    rec_out, what = H.shadow_write(
        {"writer": "overmeasure", "kind": "checks ran that no change touched", "outcome": "alarm",
         "ticket": "UNKNOWN_TICKET_ID", "text": "NEEDS CONDUCTOR (overmeasure): extra checks ran"},
        now=T0.timestamp(), path=p, table=TABLE, state_of=lambda iid: None)
    assert what == "new" and rec_out["ticket"] == "none" and rec_out["about"] == "run:overmeasure", rec_out
    assert rec_out["at"] == H.iso(T0), rec_out
    t_iso = T0 + dt.timedelta(minutes=5)
    iso_out, iso_what = H.shadow_write(
        {"writer": "overmeasure", "kind": "checks ran that no change touched", "outcome": "alarm",
         "about": "mod:Pyrelands", "text": "NEEDS CONDUCTOR (overmeasure): iso time"},
        now=H.iso(t_iso), path=p, table=TABLE, state_of=no_ledger)
    assert iso_what == "new" and iso_out["at"] == H.iso(t_iso), (iso_out, iso_what)
    os.environ.setdefault("RM_UNDER_SELFTEST", "1")
    skip_err = io.StringIO()
    with contextlib.redirect_stderr(skip_err):
        skipped, swhat = H.shadow_write(
            {"writer": "overmeasure", "kind": "checks ran that no change touched", "outcome": "alarm",
             "about": "run:overmeasure", "text": "NEEDS CONDUCTOR (overmeasure): live guard"},
            now=T0, path=H.LIVE_JOURNAL, table=TABLE, state_of=no_ledger)
    assert skipped is None and swhat == "test-skip" and not skip_err.getvalue(), (skipped, swhat, skip_err.getvalue())
    ref_err = io.StringIO()
    with contextlib.redirect_stderr(ref_err):
        bad_rec, bad_what = H.shadow_write(
            {"writer": "overmeasure", "kind": "checks ran that no change touched", "outcome": "failed",
             "about": "run:overmeasure"},
            now=T0, path=p, table=TABLE, state_of=no_ledger)
    assert bad_rec is None and bad_what == "error" and "reason" in ref_err.getvalue(), (bad_rec, bad_what, ref_err.getvalue())
    torn = jpath("shadow_write_torn")
    with open(torn, "w", encoding="utf-8") as f:
        f.write("{not json\n")
    io_err = io.StringIO()
    with contextlib.redirect_stderr(io_err):
        torn_rec, torn_what = H.shadow_write(
            {"writer": "overmeasure", "kind": "checks ran that no change touched", "outcome": "alarm",
             "about": "run:overmeasure"},
            now=T0, path=torn, table=TABLE, state_of=no_ledger)
    assert torn_rec is None and torn_what == "error" and io_err.getvalue(), (torn_rec, torn_what, io_err.getvalue())


# ---- each writer switches on its own evidence (design.md §7, Design Version 0.1.1) ----------------------------------------

S0 = dt.datetime(2026, 12, 7, 11, 35, 22, tzinfo=dt.timezone.utc)      # the table's writers_since


def no_evidence(writer):
    raise AssertionError("the replay was asked for %s, which is not silent" % writer)


def ld_line(at, text):
    return {"writer": "list_dispatch", "first": text, "ts": at}


def ld_rec(p, at, text, **kw):
    r = dict(writer="list_dispatch", text=text)
    r.update(kw)
    return H.write(rec(**r), path=p, table=TABLE, now=at, state_of=no_ledger)


def t_the_census_counts_each_writer_from_its_own_start():
    p = jpath("census_start")
    lines = [ld_line(S0 - dt.timedelta(hours=2), "a line written before the shadow commit landed"),
             ld_line(S0 + dt.timedelta(hours=1), "a line with its record")]
    ld_rec(p, S0 + dt.timedelta(hours=1), "a line with its record")
    v = H.census(path=p, now=S0 + dt.timedelta(hours=2), table=TABLE, lines=lines, states={"writers": {}})["list_dispatch"]
    assert v["verdict"] == "both" and v["old"] == 1 and v["start"] == H.iso(S0), v
    # a switch since starts the count again: the line with its record is now before the start
    st = {"writers": {"list_dispatch": {"state": "shadow", "since": H.iso(S0 + dt.timedelta(hours=1, minutes=30))}}}
    v2 = H.census(path=p, now=S0 + dt.timedelta(hours=2), table=TABLE, lines=lines, states=st)["list_dispatch"]
    assert v2["verdict"] == "none" and v2["events"] == 0, v2


REPAIRS = []


def fake_repair(writer, why):
    """file_repair's stand-in: no ledger is touched; the call is recorded."""
    REPAIRS.append(writer)
    return H.REPAIR_STEM % writer.upper(), "filed"


def _assess(p, now, lines, evidence=no_evidence, apply=True, repair=fake_repair):
    return {r["writer"]: r for r in H.assess(now=now, path=p, table=TABLE, lines=lines, apply=apply, evidence=evidence,
                                             repair=repair)}


def t_a_writer_with_enough_events_switches_and_one_unmatched_holds_only_it():
    p = jpath("assess_switch")
    lines = []
    for n in range(3):
        at = S0 + dt.timedelta(hours=n + 1)
        text = "NEEDS CONDUCTOR (list_dispatch): T_%d: work runs ended and the check still fails" % n
        lines.append(ld_line(at, text))
        ld_rec(p, at, text, ticket="T_ONE_TWO_%d" % n)
    at = S0 + dt.timedelta(hours=1)
    lines.append({"writer": "pager", "first": "PAGER: SENT critical:disk", "ts": at})          # no record: unmatched
    lines.append({"writer": "overmeasure", "first": "NEEDS CONDUCTOR (overmeasure): x", "ts": at})
    H.write({"writer": "overmeasure", "kind": "checks ran that no change touched", "outcome": "alarm",
             "about": "run:overmeasure", "text": "NEEDS CONDUCTOR (overmeasure): x"}, path=p, table=TABLE, now=at,
            state_of=no_ledger)
    rows = _assess(p, S0 + dt.timedelta(hours=5), lines)
    assert rows["list_dispatch"]["verdict"] == "switch" and rows["list_dispatch"]["acted"] == "switched to live", \
        rows["list_dispatch"]
    assert rows["pager"]["verdict"] == "hold" and "PAGER: SENT" in rows["pager"]["why"], rows["pager"]
    assert rows["overmeasure"]["verdict"] == "wait", rows["overmeasure"]
    held = [r for r in rows.values() if r["verdict"] == "hold"]
    assert [r["writer"] for r in held] == ["pager"], held
    tb = H.load_routes()
    assert H.live(tb, "list_dispatch", journal=p) and not H.live(tb, "pager", journal=p)
    recs = [r for r in H.state(H.read_events(p)).values() if r["writer"] == H.ASSESS_WRITER]
    kinds = sorted((r["about"], r["kind"], r["to"]) for r in recs)
    assert kinds == [("run:handoff_assess/list_dispatch", "writer switched to live", "nobody"),
                     ("run:handoff_assess/pager", "writer held in shadow, repair filed", "nobody")], kinds


def t_a_line_that_measure_leaves_unclassified_counts_by_its_tag():
    p = jpath("unclassified_tag")
    at = S0 + dt.timedelta(hours=1)
    now = at + dt.timedelta(hours=1)
    line = "NEEDS CONDUCTOR (list_dispatch): fixture message"
    measure = H._measure()
    log = os.path.join(TMP, "unclassified.log")
    incidents = os.path.join(TMP, "unclassified_incidents.jsonl")
    with open(log, "w", encoding="utf-8") as f:
        f.write("%s — %s\n" % (H.iso(at), line))
    with open(incidents, "w", encoding="utf-8"):
        pass
    with patch.dict(measure.SRC, conductor_log=log, incident_store=incidents, ledger=os.path.dirname(p)), \
            patch.object(H, "_measure", return_value=measure):
        classified, = measure.classify_log(measure.log_entries(S0, now))
        assert classified["component"] == "unclassified", classified
        census = H.census(path=p, now=now, table=TABLE)["list_dispatch"]
        assert census["old"] == 1 and any(line in entry for entry in census["unmatched"]), census
        rows = _assess(p, now, lines=None, apply=False)
        assert rows["list_dispatch"]["verdict"] == "hold" and line in rows["list_dispatch"]["why"], rows["list_dispatch"]
        assert H.replay(p, since=S0, until=now, table=TABLE) == []


def t_a_held_writer_starts_its_own_repair():
    # file_repair: a new writer files its ticket; an open one is noted; after a close the next number is filed
    calls = []

    def rf_of(ledger):
        def rf(*a):
            calls.append(a)
            if a[0] == "show":
                st = ledger.get(a[1])
                return (True, "%s   %s  row -" % (a[1], st)) if st else (False, "%s has never been filed." % a[1])
            if a[0] == "file":
                ok = ledger.get("_file_ok", True)
                return ok, "filed" if ok else "REFUSED: the ledger could not be written"
            return True, "noted"
        return rf
    base = H.REPAIR_STEM % "PAGER"
    assert H.file_repair("pager", "x", rf=rf_of({})) == (base, "filed"), calls
    filed = [c for c in calls if c[0] == "file"][0]
    assert "--effect" in filed and filed[filed.index("--effect") + 1].endswith("assess --writer pager --check"), filed
    assert "--publish" in filed and "--independent" in filed, filed
    assert H.file_repair("pager", "x", rf=rf_of({base: "open"})) == (base, "noted")
    assert H.file_repair("pager", "x", rf=rf_of({base: "done", base + "_2": "dropped"})) == (base + "_3", "filed")
    item, what = H.file_repair("pager", "x", rf=rf_of({"_file_ok": False}))
    assert item is None and what.startswith("could not file"), (item, what)
    # under test, the real rimflow is never called
    item, what = H.file_repair("pager", "x")
    assert item is None and "test" in what, (item, what)
    # assess: a hold whose ticket could not be filed goes to the Conductor
    p = jpath("assess_repair")
    lines = [{"writer": "pager", "first": "PAGER: SENT critical:disk", "ts": S0 + dt.timedelta(hours=1)}]
    rows = _assess(p, S0 + dt.timedelta(hours=2), lines, repair=lambda w_, y: (None, "could not file: no ledger"))
    assert rows["pager"]["acted"] == "hold recorded", rows["pager"]
    recs = [r for r in H.state(H.read_events(p)).values() if r["writer"] == H.ASSESS_WRITER]
    assert [(r["kind"], r["to"], r["ticket"]) for r in recs] == [(H.HOLD_KIND, "Conductor", "none")], recs
    # the repair ticket's check: 1 while the writer is held, 0 when it is not
    held = [{"writer": "pager", "verdict": "hold", "why": "x"}, {"writer": "hand", "verdict": "wait", "why": "y"}]
    with patch.object(H, "assess", lambda **k: held), contextlib.redirect_stdout(io.StringIO()):
        assert H.main(["assess", "--writer", "pager", "--check"]) == 1
        assert H.main(["assess", "--writer", "hand", "--check"]) == 0
        assert H.main(["assess", "--writer", "pager", "--check", "--apply"]) == 2


def t_a_rare_writer_and_a_silent_writer_switch_after_three_days():
    p = jpath("assess_rare")
    at = S0 + dt.timedelta(hours=1)
    text = "NEEDS CONDUCTOR (red_dispatch): T_RED_ONE: fix attempt ended, item still ready"
    lines = [{"writer": "red_dispatch", "first": text, "ts": at}]
    H.write({"writer": "red_dispatch", "kind": "fix attempt ended, red item still ready", "outcome": "failed",
             "reason": "fix-unknown", "ticket": "T_RED_ONE", "ticket_state": "open", "text": text},
            path=p, table=TABLE, now=at, state_of=no_ledger)
    asked = []

    def ev(writer):
        asked.append(writer)
        return (writer != "hand"), "the replay %s" % ("holds" if writer != "hand" else "routed a kind to a gap")
    early = _assess(p, S0 + dt.timedelta(days=2), lines, apply=False)
    assert early["red_dispatch"]["verdict"] == "wait" and early["pager"]["verdict"] == "wait", (early["red_dispatch"],
                                                                                               early["pager"])
    rows = _assess(p, S0 + dt.timedelta(days=3, minutes=1), lines, evidence=ev)
    assert rows["red_dispatch"]["verdict"] == "switch" and "rare" in rows["red_dispatch"]["why"], rows["red_dispatch"]
    assert rows["pager"]["verdict"] == "switch" and "silent" in rows["pager"]["why"], rows["pager"]
    assert rows["hand"]["verdict"] == "hold" and "gap" in rows["hand"]["why"], rows["hand"]
    assert "red_dispatch" not in asked and "pager" in asked, asked


def t_a_live_writer_whose_record_fails_goes_back_to_shadow():
    p = jpath("assess_back")
    tb = live_table()
    H.set_writer("list_dispatch", "live", "test: live", "selftest", now=S0, table=tb, journal=p)
    H.set_writer("work_bundle", "live", "test: live", "selftest", now=S0, table=tb, journal=p)
    H.set_writer("ops_watch", "live", "test: live", "selftest", now=S0, table=tb, journal=p)
    at = S0 + dt.timedelta(hours=1)
    r, _ = ld_rec(p, at, None, ticket="T_REFUSED_ONE")
    H.settle(r["key"], "list_dispatch", H.REFUSED_ACT + " the ticket names no unit", path=p, now=at)
    # work_bundle: a record that the table cannot route (a gap)
    t2 = copy.deepcopy(TABLE)
    t2["kinds"].append("a kind with no row")
    H.write({"writer": "work_bundle", "kind": "a kind with no row", "outcome": "alarm", "about": "run:work_bundle"},
            path=p, table=t2, now=at, state_of=no_ledger)
    lines = [{"writer": "ops_watch", "first": "ops_watch ALARM OPS_X: an old line whose record was not written",
              "ts": at}]
    del REPAIRS[:]
    rows = _assess(p, S0 + dt.timedelta(hours=3), lines)
    for w_ in ("list_dispatch", "work_bundle", "ops_watch"):
        assert rows[w_]["verdict"] == "back" and rows[w_]["acted"].startswith("switched to shadow; repair filed"), rows[w_]
        assert not H.live(TABLE, w_, journal=p), w_
    # a back starts the writer's repair, as a hold does (incident went back on 2026-12-08 and no ticket was filed)
    assert sorted(REPAIRS) == ["list_dispatch", "ops_watch", "work_bundle"], REPAIRS
    assert "refused by its receiver" in rows["list_dispatch"]["why"] and "gap" in rows["work_bundle"]["why"] \
        and "old line with no record" in rows["ops_watch"]["why"], rows
    assert rows["rimflow_close"]["verdict"] == "live", rows["rimflow_close"]
    # the one command: back to shadow by hand, then live again
    changed, rr = H.set_writer("list_dispatch", "live", "repaired", "selftest", now=S0 + dt.timedelta(hours=4),
                               journal=p)
    assert changed and H.live(TABLE, "list_dispatch", journal=p) and rr["kind"] == "writer switched to live"
    changed, rr = H.set_writer("list_dispatch", "shadow", "by hand", "selftest", now=S0 + dt.timedelta(hours=5),
                               journal=p)
    assert changed and not H.live(TABLE, "list_dispatch", journal=p) and rr["to"] == "Conductor", rr


def t_the_daily_assessment_run_twice_changes_nothing_the_second_time():
    p = jpath("assess_twice")
    lines = [{"writer": "pager", "first": "PAGER: SENT critical:disk", "ts": S0 + dt.timedelta(hours=1)}]
    for n in range(3):
        at = S0 + dt.timedelta(hours=n + 1)
        text = "NEEDS CONDUCTOR (list_dispatch): T_%d: work runs ended and the check still fails" % n
        lines.append(ld_line(at, text))
        ld_rec(p, at, text, ticket="T_ONE_TWO_%d" % n)
    now = S0 + dt.timedelta(days=3, hours=1)
    ev = lambda w_: (True, "the replay holds")                                                # noqa: E731
    first = _assess(p, now, lines, evidence=ev)
    sp = H.writers_path(journal=p)
    j1, s1 = open(p).read(), open(sp).read()
    second = _assess(p, now + dt.timedelta(hours=1), lines, evidence=ev)
    assert open(p).read() == j1 and open(sp).read() == s1, "the second run changed the journal or the writer states"
    assert not any(r["acted"] for r in second.values()), [r for r in second.values() if r["acted"]]
    assert first["pager"]["acted"] == "hold recorded" and first["list_dispatch"]["acted"], first


def t_a_switch_is_data_and_delivers_only_what_it_wrote_live():
    p = jpath("switch_data")
    before, _ = ld_rec(p, S0 + dt.timedelta(hours=1), "written in shadow", ticket="T_BEFORE_ONE")
    assert H.old_line_owed(before, table=TABLE, journal=p), "a shadow writer's old line is owed"
    H.set_writer("list_dispatch", "live", "test", "selftest", now=S0 + dt.timedelta(hours=2), journal=p)
    after, _ = ld_rec(p, S0 + dt.timedelta(hours=3), "written live", ticket="T_AFTER_ONE")
    assert after["to"] == "list_dispatch" and not H.old_line_owed(after, table=TABLE, journal=p), after
    cond, _ = H.write(rec(writer="list_dispatch", kind="close-fix run ended, close still refused (guard)",
                          outcome="refused", reason="close-refused", ticket="T_COND_ONE"),
                      path=p, table=TABLE, now=S0 + dt.timedelta(hours=3), state_of=no_ledger)
    assert cond["to"] == "Conductor" and H.old_line_owed(cond, table=TABLE, journal=p), cond
    assert H.old_line_owed(None, table=TABLE, journal=p), "a record that was not written keeps its old line"
    got = [r["ticket"] for r in H.inbox("list_dispatch", path=p, now=S0 + dt.timedelta(hours=4), table=TABLE)]
    assert got == ["T_AFTER_ONE"], "inbox delivered %r, want only the record written live" % got
    with open(H.writers_path(journal=p), "w") as f:
        f.write("{torn")
    assert not H.live(TABLE, "list_dispatch", journal=p), "a torn state file must leave the table's start state"


def t_a_machine_failure_with_no_ticket_goes_to_the_conductor():
    # 2026-12-14: 5 ticket-less no-tool and launch-failed records sat a week in the work router's inbox, where "give the
    # ticket another machine" has no ticket to move and no program reads them
    for reason, kind, writer in (("no-tool", "provider job failed, no fallback", "whole_jobs"),
                                 ("launch-failed", "seat has no window", "dispatcher")):
        to, _act, row = H.route(dict(writer=writer, kind=kind, outcome="failed", reason=reason, ticket="none"), TABLE)
        assert (to, row) == ("Conductor", "elsewhere-no-ticket"), (reason, to, row)
        to, _act, row = H.route(dict(writer=writer, kind=kind, outcome="failed", reason=reason,
                                     ticket="RIMMANDRAKE_X_Y_Z", ticket_state="open"), TABLE)
        assert (to, row) == ("work_router", "elsewhere"), (reason, to, row)

def main():
    for fn in (
            t_a_missing_field_is_repaired_or_refused_by_name,
            t_a_closed_ticket_routes_to_nobody,
            t_a_branch_of_a_closed_ticket_keeps_its_route,
            t_a_role_alarm_on_a_closed_ticket_still_reaches_the_conductor,
            t_a_repeat_on_a_closed_ticket_leaves_the_receiver_inbox,
            t_a_repeat_of_an_unsettled_record_adds_to_repeats,
            t_two_subjects_are_two_cases,
            t_a_record_after_a_settled_one_gets_the_next_try,
            t_try_starts_again_after_a_close,
            t_a_ticket_close_settles_its_pending_close_refusal,
            t_two_reports_of_one_run_are_one_try,
            t_a_key_is_unique_and_settle_takes_only_a_key,
            t_only_the_receiver_or_the_conductor_settles,
            t_a_narrow_row_comes_before_its_general_row,
            t_a_machine_failure_with_no_ticket_goes_to_the_conductor,
            t_every_reason_in_the_list_has_a_row,
            t_the_table_is_whole,
            t_each_example_of_section_3_routes_as_written,
            t_a_shadow_writer_delivers_nothing,
            t_a_late_record_gives_one_conductor_entry_per_receiver,
            t_the_text_inbox_prints_the_overdue_receiver_summary,
            t_the_bridge_writes_a_conductor_line,
            t_a_test_never_writes_the_live_journal,
            t_a_line_that_does_not_parse_is_could_not_look,
            t_the_census_reads_each_writer,
            t_the_census_matches_a_repeat_inside_its_window,
            t_the_replay_checks_hold,
            t_shadow_write_records_or_skips_safely,
            t_the_census_counts_each_writer_from_its_own_start,
            t_a_writer_with_enough_events_switches_and_one_unmatched_holds_only_it,
            t_a_line_that_measure_leaves_unclassified_counts_by_its_tag,
            t_a_held_writer_starts_its_own_repair,
            t_a_rare_writer_and_a_silent_writer_switch_after_three_days,
            t_a_live_writer_whose_record_fails_goes_back_to_shadow,
            t_the_daily_assessment_run_twice_changes_nothing_the_second_time,
            t_a_switch_is_data_and_delivers_only_what_it_wrote_live,
    ):
        run(fn)
    shutil.rmtree(TMP, ignore_errors=True)
    if FAILS:
        print("FAILED: %s" % ", ".join(FAILS))
        return 1
    print("ALL PASS (%s)" % os.path.basename(__file__))
    return 0


if __name__ == "__main__":
    sys.exit(main())
