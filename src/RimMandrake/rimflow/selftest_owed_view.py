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


def t_a_dated_wait_that_names_the_conductor_is_the_windows():
    late = item("LATE", wait_until="2026-11-23T08:00:00Z")
    out = O.view(world(late), "BENCH", NOW, show_all=True)
    k = next(n for n, x in enumerate(out) if x.startswith("YOURS BY A WAIT (1)"))
    assert "no program starts it" in out[k] and "PASSED" in out[k + 1] and "LATE" in out[k + 1], out[k:k + 2]


def t_a_missing_ledger_is_could_not_look():
    import subprocess
    import tempfile
    tmp = tempfile.mkdtemp(prefix="owed_blind_")
    saved_led, saved_ev = os.environ.get("RIMFLOW_LEDGER"), O.model.EVENTS
    try:
        os.environ["RIMFLOW_LEDGER"] = os.path.join(tmp, "no_ledger_here", "events.jsonl")
        hp = os.path.join(tmp, "handoff.md")
        with open(hp, "w") as f:
            f.write("# HANDOFF\n- `RIMMANDRAKE_OWED_ACT_TEST` — proposed; NEXT: tell him\n")
        assert O.check_pointers_main(hp) == 2, "check-pointers with missing ledger is could-not-look (2), never 1"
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
              t_a_negated_mention_is_not_a_conductor_wait, t_a_dated_wait_that_names_the_conductor_is_the_windows,
              t_a_missing_ledger_is_could_not_look):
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
