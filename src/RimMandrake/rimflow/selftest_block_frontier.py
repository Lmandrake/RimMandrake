#!/usr/bin/env python3
"""Selftest: `block --on X --until built|validated|done` and the block frontier (RIM-1).

    python3 src/RimMandrake/rimflow/selftest_block_frontier.py

What it pins:
  * `until` is folded by replay into `item.blocked_until` and cleared with the flag;
  * the frontier names an item whose blocker reached the asked level, and only then;
  * a DROPPED or SUPERSEDED blocker is named `confirm` and NEVER released;
  * nothing in the frontier lifts a block (the item stays `blocked`, `rank()` still skips it);
  * the CLI refuses a self/cyclic wait and a dead target, warns on an unfiled one, and prints the
    "blocker reached requested level (L)" / "blocker dropped, confirm" lines in `next` and `why`;
  * a default block (`--until done`) is written WITHOUT the field, byte-compatible;
Design: design/2026-10-25-rimflow-block-release.md.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
CLI = os.path.join(HERE, "cli.py")
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.dirname(HERE))
from rimflow import model, priority                              # noqa: E402

PASS, FAIL = [], []
CTX = {}


def case(name, fn):
    try:
        fn()
        PASS.append(name)
        print("ok    %s" % name)
    except AssertionError as e:
        FAIL.append(name)
        print("FAIL  %s\n        %s" % (name, e))
    except Exception as e:                                       # noqa: BLE001
        FAIL.append(name)
        print("FAIL  %s\n        unexpected %s: %s" % (name, type(e).__name__, e))


_N = [0]


def ev(**kw):
    _N[0] += 1
    kw.setdefault("ts", "2026-10-25T00:%02d:%02dZ" % (_N[0] // 60, _N[0] % 60))
    return kw


def filed(iid, for_="FOUNDRY"):
    return ev(seat="BENCH", event="file", id=iid, title="t", kind="task", **{"for": for_})


def world(*extra):
    base = [filed("WAITER_A"), filed("BLOCKER_B"), filed("BLOCKER_C")]
    return model.replay(base + list(extra), strict=True)


def kinds(w, **kw):
    return {(f[0].id, f[1]) for f in priority.block_frontier(w, **kw)}


IMPL = dict(seat="FOUNDRY", event="implemented", id="BLOCKER_B", sha="598dec613",
            ref="origin/main", needs="bridge", criteria=[{"id": "O1", "level": "L0", "text": "x"},
                                         {"id": "A1", "level": "L1", "text": "y"},
                                         {"id": "A4", "level": "L4", "text": "z"}])


# --------------------------------------------------------------------------
def t_until_is_folded_and_cleared():
    w = world(ev(seat="FOUNDRY", event="block", id="WAITER_A", reason="r", on="BLOCKER_B",
                 until="built"))
    a = w.items["WAITER_A"]
    assert a.blocked and a.blocked_on == "BLOCKER_B" and a.blocked_until == "built"
    w = world(ev(seat="FOUNDRY", event="block", id="WAITER_A", reason="r", on="BLOCKER_B",
                 until="built"), ev(seat="FOUNDRY", event="unblock", id="WAITER_A"))
    a = w.items["WAITER_A"]
    assert not a.blocked and a.blocked_on is None and a.blocked_until is None


def t_until_vocabulary_and_on_required():
    for bad, needle in ((dict(until="shipped", on="BLOCKER_B"), "--until must be"),
                        (dict(until="built"), "give --on")):
        try:
            model.validate(ev(seat="FOUNDRY", event="block", id="WAITER_A", reason="r", **bad))
        except model.SchemaError as e:
            assert needle in str(e), e
        else:
            raise AssertionError("accepted %r" % bad)


def t_default_level_is_done():
    blk = ev(seat="FOUNDRY", event="block", id="WAITER_A", reason="r", on="BLOCKER_B")
    w = world(blk, ev(**IMPL))
    assert w.items["BLOCKER_B"].state == "built"
    assert not kinds(w), "a default (done) block must not fire on built"
    w = world(blk, ev(seat="FOUNDRY", event="close", id="BLOCKER_B", sha="598dec613"))
    assert kinds(w) == {("WAITER_A", "satisfied")}


def t_built_level_fires_on_built_and_validated_not_before():
    blk = ev(seat="FOUNDRY", event="block", id="WAITER_A", reason="r", on="BLOCKER_B",
             until="built")
    assert not kinds(world(blk)), "fired while the blocker was still proposed"
    w = world(blk, ev(**IMPL))
    assert kinds(w) == {("WAITER_A", "satisfied")}
    vblk = dict(blk, until="validated", ts="2026-10-25T00:00:59Z")
    w = world(vblk, ev(**IMPL))
    assert not kinds(w), "`until validated` fired on built"
    w = world(vblk, ev(**IMPL), ev(seat="FOUNDRY", event="verify", id="BLOCKER_B",
                                   result="pass", config="min-13", criterion="A1", level="L1"))
    assert w.items["BLOCKER_B"].state == "validated" and kinds(w) == {("WAITER_A", "satisfied")}


def t_dropped_or_superseded_blocker_is_confirm_never_released():
    """A dropped blocker (no --release-dependents) is `confirm`, never released. A superseded one whose chain cannot end
    (no successor filed, or a cycle) is `confirm` too (RIMFLOW_FIX_BLOCKS_LIFT_ON_CLOSE: a resolvable successor is
    followed instead: t_superseded_blocker_follows_its_successor)."""
    blk = ev(seat="FOUNDRY", event="block", id="WAITER_A", reason="r", on="BLOCKER_B",
             until="built")
    for end in ([ev(seat="FOUNDRY", event="drop", id="BLOCKER_B", reason="no")],
                [ev(seat="FOUNDRY", event="supersede", id="BLOCKER_B", by="NEVER_FILED_X")],
                [ev(seat="FOUNDRY", event="supersede", id="BLOCKER_B", by="BLOCKER_C"),
                 ev(seat="FOUNDRY", event="supersede", id="BLOCKER_C", by="BLOCKER_B")]):
        w = model.replay([filed("WAITER_A"), filed("BLOCKER_B"), filed("BLOCKER_C"), blk] + end, strict=False)
        assert kinds(w) == {("WAITER_A", "confirm")}, kinds(w)
        a = w.items["WAITER_A"]
        assert a.blocked, "a dead blocker released its dependent"
        assert a not in priority.rank(w, "FOUNDRY"), "rank() offered a still-blocked item"
        line = priority.frontier_line(*priority.block_frontier(w)[0])
        assert line.startswith("blocker %s, confirm: WAITER_A" % w.items["BLOCKER_B"].state), line
        assert "NOT released" in line, line


def claimed(iid):
    return ev(seat="FOUNDRY", event="claim", id=iid)


def t_superseded_blocker_follows_its_successor():
    """RIMFLOW_FIX_BLOCKS_LIFT_ON_CLOSE: a superseded blocker's edges follow `superseded_by`. The dependent keeps waiting
    while the successor is open and is offered at the next read once the successor closes."""
    base = [claimed("WAITER_A"), ev(seat="FOUNDRY", event="block", id="WAITER_A", reason="r", on="BLOCKER_B"),
            ev(seat="FOUNDRY", event="supersede", id="BLOCKER_B", by="BLOCKER_C")]
    w = world(*base)
    a = w.items["WAITER_A"]
    assert kinds(w) == set(), kinds(w)
    assert priority.block_holds(w, a, 0) and a not in priority.rank(w, "FOUNDRY")
    assert priority.wait_edge(w, a) == "BLOCKER_C", priority.wait_edge(w, a)
    w = world(*(base + [ev(seat="FOUNDRY", event="close", id="BLOCKER_C", sha="598dec613")]))
    a = w.items["WAITER_A"]
    assert not priority.block_holds(w, a, 0), "the successor closed and the block still holds"
    assert a in priority.rank(w, "FOUNDRY"), "the dependent is not offered after its successor closed"
    assert "via successor BLOCKER_C done" in priority.release_reason(w, a, 0)
    assert kinds(w, on="BLOCKER_C") == {("WAITER_A", "satisfied")}, "close of the successor does not announce it"


def t_supersession_cycle_and_missing_successor_never_release():
    for end, word in (([ev(seat="FOUNDRY", event="supersede", id="BLOCKER_B", by="BLOCKER_C"),
                        ev(seat="FOUNDRY", event="supersede", id="BLOCKER_C", by="BLOCKER_B")], "supersession cycle"),
                      ([ev(seat="FOUNDRY", event="supersede", id="BLOCKER_B", by="NEVER_FILED_X")], "never been filed")):
        w = model.replay([filed("WAITER_A"), filed("BLOCKER_B"), filed("BLOCKER_C"),
                          ev(seat="FOUNDRY", event="block", id="WAITER_A", reason="r", on="BLOCKER_B")] + end,
                         strict=False)
        b, why = priority.follow(w, "BLOCKER_B")
        assert b is None and word in why, (b, why)
        a = w.items["WAITER_A"]
        assert priority.block_holds(w, a, 0), "an unending chain released its dependent"
        d = " ".join(priority.block_diagnostics(w, a))
        assert word in d, d


def t_dropped_with_release_dependents_releases():
    w = world(claimed("WAITER_A"), ev(seat="FOUNDRY", event="block", id="WAITER_A", reason="r", on="BLOCKER_B"),
              ev(seat="FOUNDRY", event="drop", id="BLOCKER_B", reason="no", release_dependents=True))
    a = w.items["WAITER_A"]
    assert not priority.block_holds(w, a, 0) and a in priority.rank(w, "FOUNDRY")
    assert kinds(w) == {("WAITER_A", "satisfied")}, kinds(w)
    assert "dependents released" in priority.frontier_line(*priority.block_frontier(w)[0])


def t_close_lifts_only_dependents_with_no_other_open_blocker():
    """Acceptance (redesign_final §5 row 04): closing a repair makes each dependent with no other open blocker offerable
    at the next read; one that also waits on a still-open item stays held."""
    w = model.replay([filed("WAITER_A"), filed("WAITER_D"), filed("BLOCKER_B"), filed("BLOCKER_C"),
                      claimed("WAITER_A"), claimed("WAITER_D"),
                      ev(seat="FOUNDRY", event="block", id="WAITER_A", reason="r", on="BLOCKER_B"),
                      ev(seat="FOUNDRY", event="block", id="WAITER_D", reason="r", on="BLOCKER_B",
                         also_on=["BLOCKER_C"]),
                      ev(seat="FOUNDRY", event="close", id="BLOCKER_B", sha="598dec613")], strict=True)
    assert priority.block_holds(w, w.items["WAITER_D"], 0)
    ranked = priority.rank(w, "FOUNDRY")
    assert w.items["WAITER_A"] in ranked, "sole-blocker dependent not offered after its repair closed"
    assert w.items["WAITER_D"] not in ranked, "a dependent with another open blocker was offered"


def t_multi_blocker_frontier_and_diagnostics_honor_also_on():
    """Multi-blocker waits (`--on B` + `also_on=[C]`): frontier, wait_edge and diagnostics read every blocker in
    block_ons(), not only the first `blocked_on`."""
    base = [filed("WAITER_D"), filed("BLOCKER_B"), filed("BLOCKER_C"),
            ev(seat="FOUNDRY", event="block", id="WAITER_D", reason="r", on="BLOCKER_B", also_on=["BLOCKER_C"])]
    # First blocker closes while second is still open: NOT satisfied yet, wait_edge points at the open second blocker
    w = model.replay(base + [ev(seat="FOUNDRY", event="close", id="BLOCKER_B", sha="598dec613")], strict=True)
    d = w.items["WAITER_D"]
    assert priority.frontier_entry(w, d) is None, "partial close falsely satisfied multi-blocker: %r" % (priority.frontier_entry(w, d),)
    assert not kinds(w), "block_frontier falsely announced partial multi-blocker: %r" % (kinds(w),)
    assert priority.wait_edge(w, d) == "BLOCKER_C", priority.wait_edge(w, d)
    # Second blocker closes: NOW satisfied, and closing BLOCKER_C announces WAITER_D via `on="BLOCKER_C"`
    w2 = model.replay(base + [ev(seat="FOUNDRY", event="close", id="BLOCKER_B", sha="598dec613"),
                              ev(seat="FOUNDRY", event="close", id="BLOCKER_C", sha="598dec613")], strict=True)
    assert kinds(w2) == {("WAITER_D", "satisfied")}, kinds(w2)
    assert kinds(w2, on="BLOCKER_C") == {("WAITER_D", "satisfied")}, "close of also_on blocker did not announce dependent"
    # Second blocker dropped without release_dependents while first is still open: DEAD -> confirm
    w3 = model.replay(base + [ev(seat="FOUNDRY", event="drop", id="BLOCKER_C", reason="no")], strict=True)
    fe = priority.frontier_entry(w3, w3.items["WAITER_D"])
    assert fe is not None and fe[0] == "confirm" and fe[1].id == "BLOCKER_C", fe
    assert kinds(w3, on="BLOCKER_C") == {("WAITER_D", "confirm")}, kinds(w3, on="BLOCKER_C")
    # Unfiled also_on blocker: never satisfied even when first closes, and flagged by block_diagnostics
    w4 = model.replay([filed("WAITER_D"), filed("BLOCKER_B"),
                       ev(seat="FOUNDRY", event="block", id="WAITER_D", reason="r", on="BLOCKER_B",
                          also_on=["NEVER_FILED_Z"]),
                       ev(seat="FOUNDRY", event="close", id="BLOCKER_B", sha="598dec613")], strict=False)
    assert priority.frontier_entry(w4, w4.items["WAITER_D"]) is None
    diag = " ".join(priority.block_diagnostics(w4, w4.items["WAITER_D"]))
    assert "NEVER_FILED_Z" in diag and "never been filed" in diag, diag


def t_cycle_through_second_blocker_is_diagnosed():
    w = model.replay([filed("WAITER_A"), filed("BLOCKER_B"), filed("BLOCKER_C"),
                      ev(seat="FOUNDRY", event="block", id="WAITER_A", reason="r", on="BLOCKER_B"),
                      ev(seat="FOUNDRY", event="block", id="BLOCKER_B", reason="r", on="BLOCKER_C",
                         also_on=["WAITER_A"])], strict=False)
    diag = "\n".join(priority.block_diagnostics(w, w.items["WAITER_A"]))
    assert "wait CYCLE: WAITER_A -> BLOCKER_B -> WAITER_A" in diag, diag


def t_satisfied_is_announced_never_applied():
    w = world(ev(seat="FOUNDRY", event="block", id="WAITER_A", reason="r", on="BLOCKER_B"),
              ev(seat="FOUNDRY", event="close", id="BLOCKER_B", sha="598dec613"))
    a = w.items["WAITER_A"]
    assert a.blocked and a not in priority.rank(w, "FOUNDRY")
    line = priority.frontier_line(*priority.block_frontier(w)[0])
    assert line.startswith("blocker reached requested level (done): WAITER_A"), line
    why = "\n".join(priority.why_not(w, "FOUNDRY", "WAITER_A"))
    assert "blocker reached requested level (done): WAITER_A" in why, why


def t_seat_and_closed_dependents_filtered():
    w = world(ev(seat="FOUNDRY", event="block", id="WAITER_A", reason="r", on="BLOCKER_B"),
              ev(seat="FOUNDRY", event="close", id="BLOCKER_B", sha="598dec613"))
    assert not kinds(w, seat="BENCH") and kinds(w, seat="FOUNDRY")
    w = world(ev(seat="FOUNDRY", event="block", id="WAITER_A", reason="r", on="BLOCKER_B"),
              ev(seat="FOUNDRY", event="close", id="BLOCKER_B", sha="598dec613"),
              ev(seat="FOUNDRY", event="close", id="WAITER_A", sha="598dec613"))
    assert not kinds(w), "a closed dependent is not on the frontier"


def t_unfiled_target_is_skipped_by_the_reader():
    w = world(ev(seat="FOUNDRY", event="block", id="WAITER_A", reason="r", on="NEVER_FILED_Z"))
    assert w.items["WAITER_A"].blocked and not kinds(w)


def t_seventh_entry_is_never_hidden_and_kinds_alternate():
    base = [filed("WAITER_%02d" % n) for n in range(9)] + [filed("DEAD_X"), filed("DONE_Y")]
    evs = base + [ev(seat="BENCH", event="drop", id="DEAD_X", reason="no"),
                  ev(seat="BENCH", event="close", id="DONE_Y", sha="598dec613")]
    for n in range(9):
        evs.append(ev(seat="FOUNDRY", event="block", id="WAITER_%02d" % n, reason="r",
                      on="DEAD_X" if n < 7 else "DONE_Y"))
    w = model.replay(evs, strict=True)
    fr = priority.block_frontier(w, seat="FOUNDRY")
    assert len(fr) == 9, len(fr)
    assert [f[1] for f in fr[:4]] == ["confirm", "satisfied", "confirm", "satisfied"], \
        "7 confirms starved the satisfied entries: %r" % [f[1] for f in fr]
    shown = {f[0].id for f in fr[:priority.FRONTIER_FULL]}
    more = priority.frontier_overflow(fr, priority.FRONTIER_FULL)
    for f in fr:
        assert f[0].id in shown or f[0].id in more, "%s hidden: %s" % (f[0].id, more)


def t_frontier_is_current_state_regression_withdraws():
    blk = ev(seat="FOUNDRY", event="block", id="WAITER_A", reason="r", on="BLOCKER_B",
             until="built")
    w = world(blk, ev(**IMPL))
    assert kinds(w)
    w = world(blk, ev(**IMPL), ev(seat="FOUNDRY", event="claim", id="BLOCKER_B"),
              ev(seat="FOUNDRY", event="start", id="BLOCKER_B"))
    assert w.items["BLOCKER_B"].state == "doing", w.items["BLOCKER_B"].state
    assert not kinds(w), "a blocker that regressed still shows as reached"


def t_read_time_diagnostics_flag_merged_cycles_and_unfiled():
    # two clones each wrote one half of a cycle; both events stand, both are flagged
    w = world(ev(seat="FOUNDRY", event="block", id="WAITER_A", reason="r", on="BLOCKER_B"),
              ev(seat="FOUNDRY", event="block", id="BLOCKER_B", reason="r", on="WAITER_A"),
              ev(seat="FOUNDRY", event="block", id="BLOCKER_C", reason="r", on="NEVER_FILED_Z"))
    assert w.items["WAITER_A"].blocked and w.items["BLOCKER_B"].blocked, "an event was refused"
    why = "\n".join(priority.why_not(w, "FOUNDRY", "WAITER_A"))
    assert "wait CYCLE: WAITER_A -> BLOCKER_B -> WAITER_A" in why, why
    why = "\n".join(priority.why_not(w, "FOUNDRY", "BLOCKER_C"))
    assert "never been filed" in why, why
    # cycle through a superseded blocker: A waits on B, B superseded by C, C waits on A
    w2 = world(ev(seat="FOUNDRY", event="block", id="WAITER_A", reason="r", on="BLOCKER_B"),
               ev(seat="FOUNDRY", event="supersede", id="BLOCKER_B", by="BLOCKER_C"),
               ev(seat="FOUNDRY", event="block", id="BLOCKER_C", reason="r", on="WAITER_A"))
    why_a = "\n".join(priority.why_not(w2, "FOUNDRY", "WAITER_A"))
    assert "wait CYCLE: WAITER_A -> BLOCKER_C -> WAITER_A" in why_a, why_a
    # direct self-cycle through a superseded blocker: A waits on B, B superseded by A
    w3 = world(ev(seat="FOUNDRY", event="block", id="WAITER_A", reason="r", on="BLOCKER_B"),
               ev(seat="FOUNDRY", event="supersede", id="BLOCKER_B", by="WAITER_A"))
    why_self = "\n".join(priority.why_not(w3, "FOUNDRY", "WAITER_A"))
    assert "wait CYCLE: WAITER_A -> WAITER_A" in why_self, why_self


# ---- CLI ------------------------------------------------------------------
def env(seat="FOUNDRY"):
    e = {k: v for k, v in os.environ.items()
         if k not in ("RIMFLOW_SEAT", "AGENT_SEAT", "CLAUDE_SESSION_ID", "RM_ROLE_UNIT")}  # a role launch would stamp role_unit
    e["RIMFLOW_LEDGER"] = os.path.join(CTX["led"], "events.jsonl")
    e["RIMFLOW_ITEMS"] = os.path.join(CTX["led"], "items")
    e["RIMFLOW_PROBE"] = "no-reading"
    e["RIMFLOW_SEAT"] = seat
    return e


def run(*args, **kw):
    p = subprocess.run([sys.executable, kw.get("cli", CLI)] + list(args), capture_output=True,
                       cwd=REPO, env=env(kw.get("seat", "FOUNDRY")))
    return p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")


def ok(*args, **kw):
    rc, out, err = run(*args, **kw)
    assert rc == 0, "`%s` exited %d: %s %s" % (" ".join(args), rc, out[-500:], err[-500:])
    return out


def refused(needle, *args):
    rc, out, err = run(*args)
    assert rc != 0, "`%s` was accepted: %s" % (" ".join(args), out[-300:])
    assert needle in out + err, "refused without saying %r: %s %s" % (needle, out, err)


def ledger_events():
    model.EVENTS = os.path.join(CTX["led"], "events.jsonl")
    return model.read()


def setup_cli():
    CTX["root"] = tempfile.mkdtemp(prefix="rimflow_block_frontier_")
    CTX["led"] = os.path.join(CTX["root"], "ledger")
    os.makedirs(os.path.join(CTX["led"], "items"))
    for iid in ("FRONTIER_WAITER_A_PROBE_FIXTURE", "FRONTIER_BLOCKER_B_PROBE_FIXTURE", "FRONTIER_BLOCKER_C_PROBE_FIXTURE", "FRONTIER_WAITER_D_PROBE_FIXTURE"):
        ok("file", iid, "--for", "FOUNDRY", "--title", "t " + iid)


def t_cli_refuses_self_cycle_unfiled_and_dead_targets():
    refused("cycle refused", "block", "FRONTIER_WAITER_A_PROBE_FIXTURE", "--reason", "r", "--on", "FRONTIER_WAITER_A_PROBE_FIXTURE")
    ok("block", "FRONTIER_BLOCKER_B_PROBE_FIXTURE", "--reason", "r", "--on", "FRONTIER_BLOCKER_C_PROBE_FIXTURE")
    ok("block", "FRONTIER_BLOCKER_C_PROBE_FIXTURE", "--reason", "r", "--on", "FRONTIER_WAITER_A_PROBE_FIXTURE")
    refused("cycle refused: FRONTIER_WAITER_A_PROBE_FIXTURE -> FRONTIER_BLOCKER_B_PROBE_FIXTURE -> FRONTIER_BLOCKER_C_PROBE_FIXTURE -> FRONTIER_WAITER_A_PROBE_FIXTURE",
            "block", "FRONTIER_WAITER_A_PROBE_FIXTURE", "--reason", "r", "--on", "FRONTIER_BLOCKER_B_PROBE_FIXTURE")
    ok("unblock", "FRONTIER_BLOCKER_B_PROBE_FIXTURE")
    ok("unblock", "FRONTIER_BLOCKER_C_PROBE_FIXTURE")
    rc, out, err = run("block", "FRONTIER_WAITER_A_PROBE_FIXTURE", "--reason", "r",
                       "--on", "NOPE_NOT_FILED")
    assert rc == 0 and "never been filed" in err, (rc, out, err)   # warned, not refused
    ok("unblock", "FRONTIER_WAITER_A_PROBE_FIXTURE")
    refused("give --on", "block", "FRONTIER_WAITER_A_PROBE_FIXTURE", "--reason", "r", "--until", "built")


def t_cli_kind_other_names_no_lift_event_and_is_refused():
    """RIMFLOW_SYNC_STORE_LEDGER_DIFF_NIGHTLY: a block that names no lift event is refused at write, written or implied;
    each way of naming one is taken; an old `other` block still replays, holds, and lifts by `unblock`."""
    fix = "FRONTIER_WAITER_A_PROBE_FIXTURE"
    before = len(ledger_events())
    refused("names no lift event", "block", fix, "--reason", "r")
    refused("names no lift event", "block", fix, "--reason", "r", "--kind", "other")
    assert len(ledger_events()) == before, "a refused block still wrote an event"
    for extra in (("--kind", "owner"), ("--kind", "judge"), ("--kind", "live"), ("--kind", "external"),
                  ("--kind", "time", "--lift-at", "2099-01-01"), ("--on", "FRONTIER_BLOCKER_B_PROBE_FIXTURE")):
        ok("block", fix, "--reason", "r", *extra)
        ok("unblock", fix)
    w = world(ev(seat="FOUNDRY", event="block", id="WAITER_A", reason="old bare block"))
    it = w.items["WAITER_A"]
    assert priority.block_kind(it) == "other" and priority.block_holds(w, it, time.time()), "an old `other` block must still hold"
    w = world(ev(seat="FOUNDRY", event="block", id="WAITER_A", reason="old bare block"),
              ev(seat="FOUNDRY", event="unblock", id="WAITER_A"))
    assert not w.items["WAITER_A"].blocked, "`unblock` must still lift an old `other` block"


def t_cli_default_block_writes_no_until_field():
    ok("block", "FRONTIER_WAITER_A_PROBE_FIXTURE", "--reason", "waits", "--on", "FRONTIER_BLOCKER_B_PROBE_FIXTURE")
    ok("block", "FRONTIER_WAITER_D_PROBE_FIXTURE", "--reason", "waits", "--on", "FRONTIER_BLOCKER_C_PROBE_FIXTURE",
       "--until", "done")
    ok("block", "FRONTIER_WAITER_D_PROBE_FIXTURE", "--reason", "waits built", "--on", "FRONTIER_BLOCKER_C_PROBE_FIXTURE",
       "--until", "built")
    blocks = [e for e in ledger_events() if e.get("event") == "block"]
    assert "until" not in blocks[-3] and "until" not in blocks[-2], blocks[-3:]
    assert blocks[-1].get("until") == "built", blocks[-1]


def t_cli_drop_with_dependents_is_refused_until_the_dropper_answers():
    """Clause (c): a drop while open items wait on it is refused at write, unless --successor or
    --release-dependents --why says what happens to them. No automatic retry."""
    n = len(ledger_events())
    refused("1 open item(s) wait on FRONTIER_BLOCKER_B_PROBE_FIXTURE: FRONTIER_WAITER_A_PROBE_FIXTURE",
            "drop", "FRONTIER_BLOCKER_B_PROBE_FIXTURE", "--reason", "abandoned")
    refused("needs --why", "drop", "FRONTIER_BLOCKER_B_PROBE_FIXTURE", "--reason", "abandoned", "--release-dependents")
    refused("give one", "drop", "FRONTIER_BLOCKER_B_PROBE_FIXTURE", "--reason", "abandoned", "--release-dependents",
            "--why", "w", "--successor", "FRONTIER_BLOCKER_C_PROBE_FIXTURE")
    refused("never been filed", "drop", "FRONTIER_BLOCKER_B_PROBE_FIXTURE", "--reason", "abandoned",
            "--successor", "NOPE_NOT_FILED")
    assert len(ledger_events()) == n, "a refused drop wrote the ledger"
    assert model.replay(ledger_events()).items["FRONTIER_BLOCKER_B_PROBE_FIXTURE"].state != "dropped"


def t_cli_drop_names_confirm_and_next_repeats_it():
    out = ok("drop", "FRONTIER_BLOCKER_B_PROBE_FIXTURE", "--reason", "abandoned", "--release-dependents",
             "--why", "A can run without it")
    assert "blocker dropped, dependents released: FRONTIER_WAITER_A_PROBE_FIXTURE" in out, out
    assert "released 1 dependent(s): FRONTIER_WAITER_A_PROBE_FIXTURE" in out, out
    nxt = ok("next", "--peek")
    assert "blocker dropped, dependents released: FRONTIER_WAITER_A_PROBE_FIXTURE" in nxt, nxt
    why = ok("why", "FRONTIER_WAITER_A_PROBE_FIXTURE")
    assert "blocker dropped, dependents released: FRONTIER_WAITER_A_PROBE_FIXTURE" in why, why
    w = model.replay(ledger_events())
    a = w.items["FRONTIER_WAITER_A_PROBE_FIXTURE"]
    assert a.blocked and not priority.block_holds(w, a, time.time()), "release must be read-time, not a write on A"
    # a dead target is WARNED and shown as confirm at once, never refused
    rc, out, err = run("block", "FRONTIER_WAITER_A_PROBE_FIXTURE", "--reason", "r2", "--on",
                       "FRONTIER_BLOCKER_B_PROBE_FIXTURE")
    assert rc == 0 and "will never deliver" in err, (rc, out, err)
    assert "replaces the current block: on FRONTIER_BLOCKER_B_PROBE_FIXTURE (until done)" in out, out
    assert "already ended: blocker dropped, dependents released: FRONTIER_WAITER_A_PROBE_FIXTURE" in out, out


def t_cli_drop_successor_repoints_dependents():
    ok("file", "FRONTIER_OLD_E_PROBE_FIXTURE", "--for", "FOUNDRY", "--title", "t")
    ok("file", "FRONTIER_NEW_F_PROBE_FIXTURE", "--for", "FOUNDRY", "--title", "t")
    ok("file", "FRONTIER_WAITER_G_PROBE_FIXTURE", "--for", "FOUNDRY", "--title", "t")
    ok("block", "FRONTIER_WAITER_G_PROBE_FIXTURE", "--reason", "r", "--on", "FRONTIER_OLD_E_PROBE_FIXTURE")
    out = ok("drop", "FRONTIER_OLD_E_PROBE_FIXTURE", "--reason", "replaced", "--successor", "FRONTIER_NEW_F_PROBE_FIXTURE")
    assert "re-pointed to FRONTIER_NEW_F_PROBE_FIXTURE: 1 dependent(s): FRONTIER_WAITER_G_PROBE_FIXTURE" in out, out
    w = model.replay(ledger_events())
    assert w.items["FRONTIER_OLD_E_PROBE_FIXTURE"].superseded_by == "FRONTIER_NEW_F_PROBE_FIXTURE"
    assert priority.block_holds(w, w.items["FRONTIER_WAITER_G_PROBE_FIXTURE"], time.time()), "successor still open: must hold"
    ok("close", "FRONTIER_NEW_F_PROBE_FIXTURE", "--no-code", "a fixture")
    w = model.replay(ledger_events())
    assert not priority.block_holds(w, w.items["FRONTIER_WAITER_G_PROBE_FIXTURE"], time.time()), "successor closed: must lift"


def t_cli_supersession_cycle_and_self_are_refused():
    """Clause (b) at write: supersede/drop --successor/block refuse a chain that can never end."""
    ok("file", "FRONTIER_CYC_P_PROBE_FIXTURE", "--for", "FOUNDRY", "--title", "t")
    ok("file", "FRONTIER_CYC_Q_PROBE_FIXTURE", "--for", "FOUNDRY", "--title", "t")
    refused("cannot supersede itself", "supersede", "FRONTIER_CYC_P_PROBE_FIXTURE", "--by", "FRONTIER_CYC_P_PROBE_FIXTURE")
    refused("never been filed", "supersede", "FRONTIER_CYC_P_PROBE_FIXTURE", "--by", "NOPE_NOT_FILED")
    ok("supersede", "FRONTIER_CYC_P_PROBE_FIXTURE", "--by", "FRONTIER_CYC_Q_PROBE_FIXTURE")
    refused("supersession cycle refused", "supersede", "FRONTIER_CYC_Q_PROBE_FIXTURE", "--by", "FRONTIER_CYC_P_PROBE_FIXTURE")
    refused("supersession cycle refused", "drop", "FRONTIER_CYC_Q_PROBE_FIXTURE", "--reason", "r",
            "--successor", "FRONTIER_CYC_P_PROBE_FIXTURE")
    w = model.replay(ledger_events())
    assert w.items["FRONTIER_CYC_Q_PROBE_FIXTURE"].state not in ("superseded", "dropped")
    # a block on P follows to Q; Q waiting on P's chain is a cycle
    refused("cycle refused", "block", "FRONTIER_CYC_Q_PROBE_FIXTURE", "--reason", "r", "--on", "FRONTIER_CYC_P_PROBE_FIXTURE")


def t_cli_close_names_satisfied_and_bench_lists_it():
    out = ok("close", "FRONTIER_BLOCKER_C_PROBE_FIXTURE", "--no-code", "a fixture")
    assert "blocker reached requested level (built): FRONTIER_WAITER_D_PROBE_FIXTURE" in out, out
    bench = ok("next", "--bench", seat="BENCH")
    assert "BLOCKERS ENDED" in bench and "blocker reached requested level (built): FRONTIER_WAITER_D_PROBE_FIXTURE" in bench, bench
    assert "blocker dropped, dependents released: FRONTIER_WAITER_A_PROBE_FIXTURE" in bench, bench


def t_cli_already_satisfied_typed_cycle_is_accepted():
    """A is built and waits on B; `block B --on A --until built` closes no live loop."""
    a, b = "FRONTIER_TYPED_A_PROBE_FIXTURE", "FRONTIER_TYPED_B_PROBE_FIXTURE"
    ok("file", a, "--for", "FOUNDRY", "--title", "t")
    ok("file", b, "--for", "FOUNDRY", "--title", "t")
    sha = subprocess.check_output(("git", "log", "-n1", "--format=%H", "origin/main", "--", "src/RimMandrake/Utils/lessons.py"),
                                  cwd=REPO).decode().strip()     # a code commit: a ledger-only sha is refused
    crit = os.path.join(CTX["root"], "crit.txt")
    with open(crit, "w") as fh:
        fh.write("O1 L0: compiles\nA1 L1: defs resolve\n")
    rc, out, err = run("implemented", a, "--sha", sha[:12], "--criteria-file", crit)
    assert rc == 0, (out, err)
    ok("block", a, "--reason", "waits on b", "--on", b)
    out = ok("block", b, "--reason", "waits on a built", "--on", a, "--until", "built")
    assert "already ended: blocker reached requested level (built): %s" % b in out, out
    refused("cycle refused", "block", b, "--reason", "x", "--on", a)   # until done: live loop


def t_cli_seventh_entry_visible_in_next():
    dead = "FRONTIER_SEVEN_DEAD_PROBE_FIXTURE"
    ok("file", dead, "--for", "BENCH", "--title", "t")
    ids = ["FRONTIER_SEVEN_%s_PROBE_FIXTURE" % c for c in "ABCDEFGH"]
    for i in ids:
        ok("file", i, "--for", "BENCH", "--title", "t", seat="BENCH")
        ok("block", i, "--reason", "r", "--on", dead, seat="BENCH")
    ok("drop", dead, "--reason", "abandoned", "--release-dependents", "--why", "fixture", seat="BENCH")
    nxt = ok("next", "--peek", seat="BENCH")
    for i in ids:
        assert i in nxt, "%s hidden from `next`:\n%s" % (i, nxt)
    bench = ok("next", "--bench", seat="BENCH")
    for i in ids:
        assert i in bench, "%s hidden from `next --bench`" % i


if __name__ == "__main__":
    for name, fn in sorted((k, v) for k, v in globals().items()
                           if k.startswith("t_") and not k.startswith("t_cli")):
        case(name, fn)
    try:
        setup_cli()
        for fn in (t_cli_refuses_self_cycle_unfiled_and_dead_targets,
                   t_cli_kind_other_names_no_lift_event_and_is_refused,
                   t_cli_default_block_writes_no_until_field,
                   t_cli_drop_with_dependents_is_refused_until_the_dropper_answers,
                   t_cli_drop_names_confirm_and_next_repeats_it,
                   t_cli_drop_successor_repoints_dependents,
                   t_cli_supersession_cycle_and_self_are_refused,
                   t_cli_close_names_satisfied_and_bench_lists_it,
                   t_cli_already_satisfied_typed_cycle_is_accepted,
                   t_cli_seventh_entry_visible_in_next):
            case(fn.__name__, fn)
    finally:
        shutil.rmtree(CTX.get("root", "/nonexistent-rimflow-bf"), ignore_errors=True)
    print("\n%d/%d passed" % (len(PASS), len(PASS) + len(FAIL)))
    sys.exit(1 if FAIL else 0)
