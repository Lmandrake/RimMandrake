#!/usr/bin/env python3
"""selftest_owed_view.py - the owed view's block of waits that name the Conductor (owed.named_waits, owed.view).

Item RIMMANDRAKE_SHOW_CONDUCTOR_THE_WAITS_THAT_NAME_IT_TWENTY_TWO_UNSEEN; page
design/specs/2026-11-24-owed-view-named-waits/boundary.md (each t_ function is one promise of it, by name). Offline: plain
objects, no ledger. Seen red on the base (no named_waits).
"""
import os
import sys
from types import SimpleNamespace as NS

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.dont_write_bytecode = True
from rimflow import owed as O  # noqa: E402

NOW = O.model.iso_epoch("2026-11-24T08:00:00Z")


def item(iid, **kw):
    d = dict(id=iid, title="title of " + iid, owner=O.model.canonical("BENCH"), open=True, kind="task", caused_by=None,
             blocked=False, blocked_reason=None, wait_until="2026-11-30T08:00:00Z",
             wait_reason="the Conductor reads the page and decides", state="doing", created_at="2026-11-20T08:00:00Z")
    d.update(kw)
    return NS(**d)


def world(*items):
    return NS(items={i.id: i for i in items})


def ids(*items):
    return [i.id for i in O.named_waits(world(*items), "BENCH", NOW)]


def t_a_wait_that_names_the_conductor_is_in_the_view():
    a, b = item("A_LATER"), item("B_SOONER", wait_until="2026-11-25T08:00:00Z")
    assert ids(a, b) == ["B_SOONER", "A_LATER"], "the soonest date first"
    out = O.view(world(a, b), "BENCH", NOW, show_all=True)
    assert out[0].startswith("OWED 0") and out[0].endswith("2 waits name you"), out[0]
    k = next(n for n, x in enumerate(out) if x.startswith("YOURS BY A WAIT (2)"))
    rows = out[k + 1:]
    assert len(rows) == 2, rows
    for row, it in zip(rows, (b, a)):
        assert all(s in row for s in (it.wait_until[:10], it.id, it.title, it.wait_reason)), row


def t_only_an_open_wait_of_this_seat_that_names_the_conductor():
    assert ids(item("NO_NAME", wait_reason="the 7-day reading ends")) == []
    assert ids(item("CLOSED", open=False)) == []
    assert ids(item("OTHER_SEAT", owner="OWNER")) == []
    assert ids(item("OWED", kind="owed")) == [], "an owed item is in the view already"
    assert ids(item("STANDING", kind="standing")) == [], "a standing notice asks nothing"
    assert ids(item("NO_WAIT", wait_until=None)) == []
    assert ids(item("NO_REASON", wait_reason=None)) == []


def t_a_passed_date_is_said():
    p = item("PASSED", wait_until="2026-11-21T08:00:00Z")
    assert ids(p) == ["PASSED"]
    assert "PASSED 2026-11-21" in "\n".join(x for x in O.view(world(p), "BENCH", NOW, show_all=True) if "title of" in x)


def t_the_first_line_says_the_count_even_when_the_lines_are_cut():
    many = [item("OWED_%03d" % n, kind="owed", wait_until=None, wait_reason=None) for n in range(60)]
    wait = item("W_ONE")
    alone = world(wait)
    banner = O.banner(alone, "BENCH", NOW)
    assert banner.endswith("1 wait names you") and banner == O.view(alone, "BENCH", NOW)[0], banner
    out = O.view(world(*(many + [wait])), "BENCH", NOW)
    assert len(out) <= O.MAX_LINES and out[0].endswith("1 wait names you") and "--all" in out[-1], (len(out), out[0])
    empty = world(item("X", wait_until=None))
    assert O.banner(empty, "BENCH", NOW) == O.view(empty, "BENCH", NOW)[0] == "OWED 0 (actionable 0, waiting 0)"


# ---- design/specs/2026-11-29-conductor-waits-taken-by-run/boundary.md ----------------------------------------------

def t_a_negated_mention_is_not_a_conductor_wait():
    for r in ("a kind C hunt; nothing waits for the Conductor", "nobody waits for the Conductor here",
              "the pipeline closes it, not the Conductor"):
        assert not O.names_conductor(r), r
        assert ids(item("NEG", wait_reason=r)) == [], r
    for r in ("the Conductor reads the page", "nobody but the Conductor may lift it", "no run yet; the Conductor decides"):
        assert O.names_conductor(r), r


def t_a_window_act_note_keeps_the_wait_for_the_window():
    w_at = "2026-11-22T08:00:00Z"
    win = item("WIN", wait_until="2026-11-23T08:00:00Z", wait_at=w_at,
               window_note=("2026-11-22T09:00:00Z", "WINDOW ACT: looser bar: the bar loses its long-play words"))
    stale = item("STALE_NOTE", wait_until="2026-11-23T08:00:00Z", wait_at=w_at,
                 window_note=("2026-11-21T09:00:00Z", "WINDOW ACT: an earlier wait"))
    run = item("RUN", wait_until="2026-11-23T08:00:00Z", wait_at=w_at, window_note=None)
    assert O.window_act(win) and not O.window_act(stale) and not O.window_act(run)
    out = O.view(world(win, stale, run), "BENCH", NOW, show_all=True)
    k = next(n for n, x in enumerate(out) if x.startswith("YOURS BY A WAIT (3)"))
    assert "1 window act" in out[k], out[k]
    line = {x.split()[2]: x for x in out[k + 1:k + 4]}
    assert "WINDOW ACT" in line["WIN"] and "a run takes it" in line["RUN"] and "a run takes it" in line["STALE_NOTE"], line


def _lane(tmp, attempts):
    d = os.path.join(tmp, "lane")
    os.makedirs(d, exist_ok=True)
    import json
    with open(os.path.join(d, "state.json"), "w") as f:
        json.dump({"items": {k: {"attempts": v} for k, v in attempts.items()}}, f)
    return d


def t_take_check_reads_red_on_a_passed_conductor_wait():
    import tempfile
    tmp = tempfile.mkdtemp(prefix="owed_take_")
    late = item("LATE", wait_until="2026-11-23T08:00:00Z", wait_at="2026-11-22T08:00:00Z", window_note=None)
    ahead = item("AHEAD", wait_at="2026-11-22T08:00:00Z", window_note=None)
    win = item("WIN", wait_until="2026-11-23T08:00:00Z", wait_at="2026-11-22T08:00:00Z",
               window_note=("2026-11-22T09:00:00Z", "WINDOW ACT: user acts: a live flight test"))
    took = item("TOOK", wait_until="2026-11-23T08:00:00Z", wait_at="2026-11-22T08:00:00Z", window_note=None)
    t_took = O.model.iso_epoch("2026-11-23T09:00:00Z")
    st = {"TOOK": [{"at": t_took, "unit": "u1", "failed": None}], "LATE": [{"at": t_took - 86400 * 3, "unit": "u0"}]}
    assert [i.id for i in O.take_late(world(late, ahead, win, took), st, "BENCH", NOW)] == ["LATE"]
    assert O.take_late(world(ahead, win, took), st, "BENCH", NOW) == []
    d = _lane(tmp, st)
    rc = O.take_check_main(world=world(late, took), lane_dir=d, now=NOW)
    assert rc == 1, rc
    assert O.take_check_main(world=world(took), lane_dir=d, now=NOW) == 0
    assert O.take_check_main(world=world(took), lane_dir=os.path.join(tmp, "absent"), now=NOW) == 2, "could not look"
    voided = item("VOIDED", wait_until="2026-11-23T08:00:00Z", wait_at="2026-11-22T08:00:00Z", window_note=None)
    st_void = {"VOIDED": [{"at": t_took, "unit": "u_void", "failed": None, "void": "killed"}]}
    assert [i.id for i in O.take_late(world(voided), st_void, "BENCH", NOW)] == ["VOIDED"], "voided attempt spends nothing"
    other = item("OTHER_SEAT_LATE", owner="OWNER", wait_until="2026-11-23T08:00:00Z")
    assert sorted(i.id for i in O.take_late(world(other, late), {}, None, NOW)) == ["LATE", "OTHER_SEAT_LATE"], \
        "the take check (seat None) reads every seat's wait, as the lane's take row does"
    import inspect
    assert inspect.signature(O.take_check_main).parameters["seat"].default is None, "take_check.py reads every seat"
    saved_led, saved_ev = os.environ.get("RIMFLOW_LEDGER"), O.model.EVENTS
    try:
        os.environ["RIMFLOW_LEDGER"] = os.path.join(tmp, "no_ledger_here", "events.jsonl")
        assert O.take_check_main(world=None, lane_dir=d, now=NOW) == 2, "missing ledger is could-not-look (2), never 0"
        hp = os.path.join(tmp, "handoff.md")
        with open(hp, "w") as f:
            f.write("# HANDOFF\n- `RIMMANDRAKE_OWED_ACT_TEST` — proposed; NEXT: tell him\n")
        assert O.check_pointers_main(hp) == 2, "check-pointers with missing ledger is could-not-look (2), never 1"
        import subprocess
        r = subprocess.run([sys.executable, O.__file__], env=dict(os.environ), capture_output=True, text=True, timeout=30)
        assert r.returncode == 2 and "OWED 0" not in r.stdout, (r.returncode, r.stdout, r.stderr)
    finally:
        O.model.EVENTS = saved_ev
        if saved_led is None:
            os.environ.pop("RIMFLOW_LEDGER", None)
        else:
            os.environ["RIMFLOW_LEDGER"] = saved_led


def main():
    failed = 0
    for t in (t_a_wait_that_names_the_conductor_is_in_the_view, t_only_an_open_wait_of_this_seat_that_names_the_conductor,
              t_a_passed_date_is_said, t_the_first_line_says_the_count_even_when_the_lines_are_cut,
              t_a_negated_mention_is_not_a_conductor_wait, t_a_window_act_note_keeps_the_wait_for_the_window,
              t_take_check_reads_red_on_a_passed_conductor_wait):
        try:
            t()
            print("PASS", t.__name__)
        except Exception as e:  # noqa: BLE001
            failed += 1
            print("FAIL", t.__name__, "%s: %s" % (type(e).__name__, str(e)[:300]))
    print("selftest_owed_view: %s" % ("PASS" if not failed else "FAIL (%d)" % failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
