#!/usr/bin/env python3
"""selftest_close_repaired_in_run.py — promises of design/specs/2026-12-01-close-repaired-in-run/boundary.md.

Item: RIMMANDRAKE_REPAIR_REFUSED_CLOSE_IN_SAME_RUN_NOT_COLD_CLOSE_FIX.
Offline simulation: pure list_dispatch.decide / closing_run_hold / brief_text calls and list_effect.same_run_refusal /
run_hold / tick on a throwaway ledger and state folder. No live ledger, no /proc, no models, no games.
"""
import datetime as dt
import os
import sys
import tempfile
import types
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

sys.dont_write_bytecode = True
os.environ["RM_UNDER_SELFTEST"] = "1"

import form_fault as FF  # noqa: E402
import list_dispatch as LD  # noqa: E402
import list_effect as LE  # noqa: E402
import model as LM  # noqa: E402

NOW = 1_800_000_000.0
CFG = {
    "enabled": True,
    "max_live": 2,
    "max_runs_per_item": 2,
    "max_never_started": 3,
    "max_chain_depth": 2,
    "opus_cap_usd": 12,
    "sonnet_cap_usd": 5,
    "seat": "BENCH",
}

GUARD_REFUSAL = (
    "close refused (an owed criterion): close: A has not earned its close at f7c41cab4e: guard this fix died 1 "
    "time(s), so it closes only with a class guard test shown failing on the instance; repair: verify the criterion"
)
LIVE_LINE_REFUSAL = (
    "close refused (an operational item needs its live line): close: A needs a live line: it is an Operations alarm; "
    "repair: close with --live naming what must stay alive"
)
UNKNOWN_REFUSAL = "close refused (a cause this tool does not know): mysterious gate error"

FAILS = []


def chk(cond, msg):
    ok = False
    try:
        ok = bool(cond() if callable(cond) else cond)
    except Exception as e:  # noqa: BLE001
        msg = "%s (raised %s: %s)" % (msg, type(e).__name__, e)
    print(("ok   " if ok else "FAIL ") + msg)
    if not ok:
        FAILS.append(msg)


def make_item(**kw):
    d = {
        "state": "doing",
        "effect": "path-has:led/done.md::OK",
        "verdict": "holds",
        "out": "OK",
        "events": 5,
        "title": "Repair refused close in the same run",
        "kind": "task",
        "filed": NOW - 3600,
        "depth": 0,
        "mod_work": {"mod": None},
        "home": "pipeline:workshop",
    }
    d.update(kw)
    return d


def make_state(why=GUARD_REFUSAL, effect="path-has:led/done.md::OK", events=5, attempts=None):
    s = {"close_refused": {"fp": [effect, events], "why": why, "at": NOW - 300}}
    if attempts is not None:
        s["attempts"] = list(attempts)
    return {"items": {"A": s}}


_UNSET = object()


def run_decide(items, st=None, runs=_UNSET, recent=None):
    st = st if st is not None else {"items": {}}
    facts = {"items": items, "runs": {} if runs is _UNSET else runs, "other_live": 0}
    if recent is not None:
        facts["recent"] = LD.PR_could_not_look(recent) if isinstance(recent, str) else recent
    with patch.object(LD, "claude_pause_reason", return_value=None):
        rows, launches = LD.decide(dict(CFG), st, facts, NOW, account=(True, ""))
    return {r["item"]: r for r in rows}, launches, st


def t_same_run_refusal_returns_form_refusal_with_path_to_pass():
    fn = getattr(LE, "same_run_refusal", None)
    chk(callable(fn), "list_effect exposes same_run_refusal(iid, said)")
    if not callable(fn):
        return

    cases = (
        ("guard inside has not earned its close",
         LE.NOTHING_TO_PUBLISH + "\nclose: A has not earned its close at deadbeef: guard this fix died 2 time(s)",
         ("REFUSED (form):", "REPAIR:", "cli.py guard A", "cli.py close A", "same run")),
        ("missing live line",
         "close: A needs a live line: it is an Operations alarm",
         ("REFUSED (form):", "REPAIR:", "--live", "cli.py close A", "same run")),
        ("failing live line",
         "close: A: the live line does not hold: unit=rm-foo.timer is inactive",
         ("REFUSED (form):", "REPAIR:", "--live", "cli.py close A", "same run")),
        ("unaccounted card work",
         "close refused: A was decided by card, and the card's picked option states work this close does not account for",
         ("REFUSED (form):", "REPAIR:", "done in", "cli.py close A", "same run")),
        ("unbuilt remainder",
         "close: A names unbuilt parts without --remainder or --no-remainder",
         ("REFUSED (form):", "REPAIR:", "--remainder", "cli.py close A", "same run")),
        ("unpublished sha",
         "close: deadbeef (--sha) is a local commit that origin/main does not contain.",
         ("REFUSED (form):", "REPAIR:", "./publish", "cli.py close A", "same run")),
        ("owed criterion",
         "close: A has not earned its close at deadbeef: criterion C1 still owes pass",
         ("REFUSED (form):", "REPAIR:", "cli.py verify A", "cli.py close A", "same run")),
    )
    for label, raw, tokens in cases:
        out = fn("A", raw)
        rep = FF.repair_of(out) if out else None
        chk(bool(out) and bool(rep) and LE.NOTHING_TO_PUBLISH not in out and all(tok in out for tok in tokens),
            "%s -> form_fault refusal with REPAIR path (%r)" % (label, (out or "")[:140]))

    chk(fn("A", UNKNOWN_REFUSAL) is None, "unknown refusal cause returns None (no fabricated repair)")
    chk(fn("A", "") is None and fn("A", None) is None, "empty or None input returns None without raising")

    # Every CLOSE_CAUSES entry formatted by refusal_line must round-trip through run_can_repair and refusal_cause
    # (including causes containing parentheses like `(--sha)`).
    for raw_label, raw_msg in (
        ("guard", "close: A failed guard check"),
        ("live line", "close: A needs a live line: it is an Operations alarm"),
        ("card", "close refused: A was decided by card, unaccounted work"),
        ("remainder", "close: A names unbuilt parts without --remainder"),
        ("unpublished sha", "close: deadbeef (--sha) is a local commit that origin/main does not contain."),
        ("owed criterion", "close: A has not earned its close at deadbeef: criterion C1 still owes pass"),
    ):
        line = LE.refusal_line(raw_msg)
        cause = LE.run_can_repair(line)
        chk(bool(cause) and cause in LE.RUN_REPAIRS and LE.refusal_cause(line) == cause,
            "refusal_line -> run_can_repair/refusal_cause round-trip for %s (cause=%r, line=%r)"
            % (raw_label, cause, line[:120]))

    # Real cli.py _close_gate output includes boilerplate `"lifts a fail, a guard and a missing pass, recorded."`;
    # an owed-criterion or --sha refusal inside _close_gate must NOT be misclassified as `"a guard"`.
    real_owed = (
        "close: A has not earned its close at deadbeef:\n"
        "  owed      still owes C1 L2\n\n"
        "A criterion passes with `rimflow verify A --criterion <C> --result pass --config <cfg> --evidence <path>`; "
        "a fail needs a pass after it (`rimflow close A --sha deadbeef --evidence \"<what ran and its result>\"` "
        "records one with the close). His word on this close (--owner-said, --by-card), or the Conductor window's act "
        "(--per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why \"<the act and reason>\"), "
        "lifts a fail, a guard and a missing pass, recorded. An owed criterion is a fact that no word lifts."
    )
    owed_out = fn("A", real_owed)
    owed_wrapped = fn("A", LE.refusal_line(real_owed))
    chk(bool(owed_out) and "cli.py verify A" in owed_out and "cli.py guard A" not in owed_out,
        "real cli.py _close_gate owed-criterion output maps to verify, never guard (%r)" % ((owed_out or "")[:180],))
    chk(bool(owed_wrapped) and "cli.py verify A" in owed_wrapped and "cli.py guard A" not in owed_wrapped,
        "refusal_line-wrapped _close_gate owed-criterion output maps to verify, never guard (%r)"
        % ((owed_wrapped or "")[:180],))

    real_sha_in_gate = real_owed.replace("  owed      still owes C1 L2",
                                         "  sha       deadbeef touches nothing but the ledger: name the commit")
    sha_out = fn("A", real_sha_in_gate)
    chk(bool(sha_out) and "./publish" in sha_out and "cli.py guard A" not in sha_out,
        "real cli.py _close_gate ledger-only --sha output maps to --sha/publish, never guard (%r)"
        % ((sha_out or "")[:180],))

    real_guard_in_gate = real_owed.replace(
        "  owed      still owes C1 L2",
        "  guard     this fix died 1 time(s), so it closes only with a class guard test shown failing on the instance",
    )
    for raw, expected in ((real_guard_in_gate, "a guard"),
                          (real_sha_in_gate, "the close commit (--sha) is missing, unpublished or wrong")):
        cause = LE.run_can_repair(LE.refusal_line(raw))
        chk(cause == expected, "wrapped close names the actual repair cause: expected %r, got %r" % (expected, cause))
    guard_out = fn("A", real_guard_in_gate)
    chk(bool(guard_out) and "cli.py guard A" in guard_out,
        "real cli.py _close_gate guard output still maps to cli.py guard (%r)" % ((guard_out or "")[:180],))


def t_active_closing_run_gets_refusal_back_never_cold_close_fix():
    # 1. Live detached run holds the item with close_refused recorded
    rows, launches, _ = run_decide(
        {"A": make_item()},
        st=make_state(GUARD_REFUSAL),
        runs={"A": {"live": ["rm-detached-bench-a-1"], "ended": []}},
    )
    r = rows["A"]
    chk(r["decision"] == "live" and launches == [],
        "live closing run: decision is live, no cold close_fix (%s, %s)" % (r["decision"], launches))
    chk(bool(r.get("close_repair")) and FF.REPAIR_HEAD in r["close_repair"] and "cli.py guard A" in r["close_repair"],
        "live closing run row carries structured close_repair with guard path (%r)" % r.get("close_repair"))
    chk("same run" in r["why"] and "guard" in r["why"],
        "live closing run why explains same-run repair (%s)" % r["why"])

    # 2. Live work bundle holds the item with close_refused recorded
    rows, launches, _ = run_decide(
        {"A": make_item()},
        st=make_state(LIVE_LINE_REFUSAL),
        runs={"A": {"live": [], "ended": [], "bundle": "WB-pipeline-workshop-20261201"}},
    )
    r = rows["A"]
    chk(r["decision"] == "in_bundle" and launches == [] and bool(r.get("close_repair")) and "--live" in r["close_repair"],
        "live bundle: decision is in_bundle with close_repair, no cold close_fix (%s, %s)" % (r["decision"], launches))

    # 3. Closing run holds the item via run_hold (live lease or lapsed lease without end note, even when attempts exist!)
    hold_why = "the launched run rm-detached-bench-a-1 took it at 2026-12-01T12:00:00Z; its lease lapsed and no note says it ended"
    rows, launches, _ = run_decide(
        {"A": make_item(run_hold=hold_why)},
        st=make_state(GUARD_REFUSAL, attempts=[{"at": NOW - 900, "unit": "rm-detached-bench-a-0", "kind": "work", "failed": None}]),
        runs={"A": {"live": [], "ended": ["rm-detached-bench-a-0"]}},
    )
    r = rows["A"]
    chk(r["decision"] == "live" and launches == [] and r.get("kind") != "close_fix",
        "run_hold active with close_refused: NEVER starts cold close_fix (%s, %s, kind=%s)"
        % (r["decision"], launches, r.get("kind")))
    chk(bool(r.get("close_repair")) and "cli.py guard A" in r["close_repair"],
        "run_hold active row carries close_repair for the closing run (%r)" % r.get("close_repair"))

    # 4. External live lease (claimed) holds the item with close_refused recorded
    rows, launches, _ = run_decide(
        {"A": make_item(claimed="doing under BENCH, whose lease is live to 2027-01-15T01:00:00Z")},
        st=make_state(LIVE_LINE_REFUSAL),
        runs={},
    )
    r = rows["A"]
    chk(r["decision"] == "live" and launches == [] and bool(r.get("close_repair")),
        "external claimed lease with close_refused: live with close_repair, no cold close_fix (%s, %s)"
        % (r["decision"], launches))

    # 5. list_effect.run_hold honors a live lease on open post-doing states (built, validated)
    future = dt.datetime.fromtimestamp(NOW + 1800, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for st_name in ("built", "validated"):
        fake_it = types.SimpleNamespace(
            state=st_name,
            lease={"expires": future, "role_unit": "rm-detached-bench-a-1", "seat": "BENCH"},
        )
        got = LE.run_hold(fake_it, NOW, set())
        chk(bool(got) and "rm-detached-bench-a-1" in got,
            "list_effect.run_hold honors live lease in state %s (%r)" % (st_name, got))


def t_unknown_or_unseen_closing_run_never_starts_cold_close_fix():
    # 1. run_hold_blind set while close_refused matches fp
    rows, launches, _ = run_decide(
        {"A": make_item(run_hold_blind="OSError: ledger events unreadable")},
        st=make_state(GUARD_REFUSAL),
        runs={},
    )
    r = rows["A"]
    chk(r["decision"] == "blind" and launches == [] and r.get("kind") != "close_fix",
        "run_hold_blind with close_refused: blind, no cold close_fix (%s, %s)" % (r["decision"], launches))

    # 2. runs_blind (facts["runs"] is None) while close_refused matches fp
    rows, launches, _ = run_decide(
        {"A": make_item()},
        st=make_state(GUARD_REFUSAL),
        runs=None,
        recent="the run-record folder could not be listed",
    )
    r = rows["A"]
    chk(r["decision"] == "blind" and launches == [] and r.get("kind") != "close_fix",
        "runs_blind with close_refused: blind, no cold close_fix (%s, %s)" % (r["decision"], launches))

    # 3. Prior lane closing run not yet seen in run["ended"] (even with a wait/block/hold present)
    rows, launches, _ = run_decide(
        {"A": make_item(held="HELD BY OWNER: unrelated")},
        st=make_state(GUARD_REFUSAL, attempts=[{"at": NOW - 400, "unit": "u-work-1", "kind": "work", "failed": None}]),
        runs={"A": {"live": [], "ended": []}},
    )
    r = rows["A"]
    chk(r["decision"] == "unseen" and launches == [] and r.get("kind") != "close_fix",
        "unseen closing run with close_refused: unseen, no cold close_fix (%s, %s)" % (r["decision"], launches))


def t_cold_close_fix_starts_only_after_closing_run_ended():
    # 1. Closing work run HAS ended -> one cold close_fix fallback starts
    rows, launches, _ = run_decide(
        {"A": make_item()},
        st=make_state(GUARD_REFUSAL, attempts=[{"at": NOW - 600, "unit": "u-work-1", "kind": "work", "failed": None}]),
        runs={"A": {"live": [], "ended": ["u-work-1"]}},
    )
    r = rows["A"]
    chk(r["decision"] == "launch" and launches == ["A"] and r.get("kind") == "close_fix",
        "after closing run ended: one cold close_fix fallback launches (%s, %s, kind=%s)"
        % (r["decision"], launches, r.get("kind")))
    chk(bool(r.get("close_repair")) and "cli.py guard A" in r["close_repair"],
        "cold close_fix fallback row carries close_repair (%r)" % r.get("close_repair"))
    chk("ended" in r["why"], "cold close_fix why explains the closing run has already ended (%s)" % r["why"])

    # 2. After one close_fix run ends and close still refuses -> stopped with Needs Conductor
    rows, launches, _ = run_decide(
        {"A": make_item()},
        st=make_state(GUARD_REFUSAL, attempts=[
            {"at": NOW - 900, "unit": "u-work-1", "kind": "work", "failed": None},
            {"at": NOW - 300, "unit": "u-fix-1", "kind": "close_fix", "failed": None},
        ]),
        runs={"A": {"live": [], "ended": ["u-work-1", "u-fix-1"]}},
    )
    r = rows["A"]
    chk(r["decision"] == "stopped" and launches == [] and bool(r.get("need")) and "guard" in str(r.get("need")),
        "after close_fix run ended and close still refuses: stopped with need (%s)" % r["decision"])

    # 3. Unknown refusal cause never launches cold close_fix
    rows, launches, _ = run_decide(
        {"A": make_item()},
        st=make_state(UNKNOWN_REFUSAL),
        runs={"A": {"live": [], "ended": ["u-work-1"]}},
    )
    chk(rows["A"]["decision"] == "close_refused" and launches == [],
        "unknown refusal stays close_refused with no launch (%s, %s)" % (rows["A"]["decision"], launches))

    # 4. --sha refusal (whose cause contains parentheses `(--sha)`) still launches cold close_fix after run ended
    sha_refusal = LE.refusal_line("close: deadbeef (--sha) is a local commit that origin/main does not contain.")
    rows, launches, _ = run_decide(
        {"A": make_item()},
        st=make_state(sha_refusal, attempts=[{"at": NOW - 600, "unit": "u-work-1", "kind": "work", "failed": None}]),
        runs={"A": {"live": [], "ended": ["u-work-1"]}},
    )
    chk(rows["A"]["decision"] == "launch" and launches == ["A"] and rows["A"].get("kind") == "close_fix",
        "after closing run ended on --sha refusal: cold close_fix launches (%s, %s, kind=%s)"
        % (rows["A"]["decision"], launches, rows["A"].get("kind")))

    # 5. gather() populates launch-gate facts (owner hold and chain_depth) for close_fix items whose check holds
    gate_evs = [
        {"id": "PAR", "event": "file", "for": "BENCH", "seat": "BENCH", "kind": "task",
         "title": "parent", "ts": "2026-11-22T00:00:00Z"},
        {"id": "A", "event": "file", "for": "BENCH", "seat": "BENCH", "kind": "task",
         "title": "SaltyBadlands close_fix gate check", "effect": "path-has:led/done.md::OK",
         "caused_by": "PAR", "role_unit": "u-par-2", "ts": "2026-11-22T01:00:00Z"},
    ]
    world = LM.replay(gate_evs)
    st_gate = {
        "items": {
            "PAR": {"attempts": [
                {"at": NOW - 3600, "unit": "u-par-1", "failed": None},
                {"at": NOW - 1800, "unit": "u-par-2", "failed": None},
            ]},
            "A": {
                "close_refused": {"fp": ["path-has:led/done.md::OK", len(world.items["A"].history)],
                                  "why": GUARD_REFUSAL, "at": NOW - 300},
                "attempts": [{"at": NOW - 600, "unit": "u-work-1", "kind": "work", "failed": None}],
            },
        }
    }
    with patch.object(LE, "_world", side_effect=lambda observe=None: LM.replay(gate_evs, observe=observe)), \
            patch.object(LM, "read", return_value=[]), \
            patch.object(LD, "_mods", return_value=["SaltyBadlands"]), \
            patch.object(LD, "_off", return_value=(None, None)), \
            patch.object(LD, "_paused", return_value=None), \
            patch.object(LD, "held_work", side_effect=lambda it, mods, items_dir:
                         "HELD BY OWNER: SaltyBadlands" if it.id == "A" else None), \
            patch.object(LD, "_pool", return_value=None), \
            patch.object(LD, "_clone_exists", return_value=False), \
            patch.object(LD, "_runs_kept", return_value=({"A": {"live": [], "ended": ["u-work-1"]}}, LD.PR_could_not_look("no"))), \
            patch.object(LD, "host_facts", return_value={}), \
            patch.object(LD, "readiness_texts", return_value={}), \
            patch.object(LD, "onboard_facts_safe", return_value={"homes": {}, "items": {}, "no_system": {}}), \
            patch.object(LD, "_read_next", return_value=None), \
            patch.object(LD, "claude_pause_reason", return_value=None):
        import probe_result as PR
        import work_bundle as WB
        with patch.object(LD, "load_now", return_value=PR.value(1.0)), \
                patch.object(WB, "all_bundles", return_value={}), \
                patch.object(WB, "refresh_remote", return_value=None):
            facts = LD.gather(
                st_gate, now=NOW, root=REPO,
                run_many=lambda texts, root, world=None, write=False: ({"path-has:led/done.md::OK": ("holds", "OK")}, {}),
            )
    a_facts = facts["items"]["A"]
    chk(bool(a_facts.get("held")) and a_facts.get("depth") == 2,
        "gather() populates held and chain depth on a close_fix item whose check holds (held=%r, depth=%r)"
        % (a_facts.get("held"), a_facts.get("depth")))
    with patch.object(LD, "claude_pause_reason", return_value=None):
        rows_g, launches_g = LD.decide(dict(CFG), st_gate, facts, NOW, account=(True, ""))
    r_g = {r["item"]: r for r in rows_g}["A"]
    chk(r_g["decision"] == "held" and launches_g == [],
        "gather -> decide obeys owner hold on close_fix item (%s, %s)" % (r_g["decision"], launches_g))
    facts["items"]["A"]["held"] = None
    with patch.object(LD, "claude_pause_reason", return_value=None):
        rows_c, launches_c = LD.decide(dict(CFG), st_gate, facts, NOW, account=(True, ""))
    r_c = {r["item"]: r for r in rows_c}["A"]
    chk(r_c["decision"] == "chain_stop" and launches_c == [],
        "gather -> decide obeys max_chain_depth on close_fix item (%s, %s)" % (r_c["decision"], launches_c))


def t_work_briefs_instruct_same_run_close_repair():
    it = make_item()
    work_brief = LD.brief_text("A", it, {"run_n": 1})
    chk("finish.py A" in work_brief, "Work brief uses the checked landing command")
    chk("refuses" in work_brief and "same run" in work_brief and "close" in work_brief.lower()
        and ("do NOT end" in work_brief or "do not end" in work_brief.lower()),
        "Work brief instructs repairing a refused close in the same run rather than ending")

    take_brief = LD.take_brief_text("A", it, {"run_n": 1, "take": "check decision"})
    chk("finish.py A" in take_brief, "Take brief uses the checked landing command")
    chk("refuses" in take_brief and "same run" in take_brief,
        "take_brief_text instructs same-run repair of a refused close")

    lc_brief = LD.lane_cause_brief_text("A", it, {"run_n": 1, "lane_cause": []})
    chk("finish.py A" in lc_brief, "Lane-cause brief uses the checked landing command")
    chk("refuses" in lc_brief and "same run" in lc_brief,
        "lane_cause_brief_text instructs same-run repair of a refused close")

    cf_row = {"run_n": 2, "kind": "close_fix", "close_fix": GUARD_REFUSAL,
              "close_repair": LE.same_run_refusal("A", GUARD_REFUSAL) if hasattr(LE, "same_run_refusal") else ""}
    cf_brief = LD.brief_text("A", it, cf_row)
    chk("ended" in cf_brief and "same run" in cf_brief and "class guard test" in cf_brief,
        "CLOSE_FIX brief states fallback after ended run and same-run repair on any further refusal")
    long_refusal = LIVE_LINE_REFUSAL.replace("; repair:", ("reading detail " * 110) + "; repair:")
    repair = LE.same_run_refusal("A", long_refusal)
    brief = LD.brief_text("A", it, dict(cf_row, close_fix=long_refusal, close_repair=repair))
    chk(FF.repair_of(brief) == FF.repair_of(repair) and FF.repair_of(repair),
        "CLOSE_FIX brief keeps the complete REPAIR line even when the refusal detail is long")


def t_list_effect_tick_records_same_run_repair_without_ringing():
    saved_env = {k: os.environ.get(k) for k in ("RIMFLOW_LEDGER", "RIMFLOW_ITEMS", "RM_LIST_EFFECT_DIR")}
    saved_lm = (LM.EVENTS, LM.ITEMS, LM.CLOSED)
    try:
        with tempfile.TemporaryDirectory(prefix="close_repair_le_") as td:
            root = os.path.join(td, "repo")
            items_dir = os.path.join(td, "items")
            state_dir = os.path.join(td, "state")
            ledger = os.path.join(td, "events.jsonl")
            os.makedirs(os.path.join(root, "led"), exist_ok=True)
            os.makedirs(items_dir, exist_ok=True)
            os.makedirs(state_dir, exist_ok=True)
            with open(os.path.join(root, "led", "done.md"), "w", encoding="utf-8") as f:
                f.write("OK\n")

            iid = "RIMMANDRAKE_TEST_SAME_RUN_CLOSE_REPAIR_TICK"
            ev = {
                "ts": "2026-12-01T20:00:00Z",
                "tsn": 1,
                "seat": "BENCH",
                "event": "file",
                "id": iid,
                "title": "Test same-run close repair in list_effect tick",
                "for": "BENCH",
                "kind": "task",
                "target": "v1",
                "effect": "path-has:led/done.md::OK",
                "effectSeen": "fails at filing",
            }
            import json
            with open(ledger, "w", encoding="utf-8") as f:
                f.write(json.dumps(ev) + "\n")

            os.environ["RIMFLOW_LEDGER"] = ledger
            os.environ["RIMFLOW_ITEMS"] = items_dir
            os.environ["RM_LIST_EFFECT_DIR"] = state_dir
            LM.EVENTS, LM.ITEMS, LM.CLOSED = ledger, items_dir, os.path.join(items_dir, "closed")

            needs = []
            raw = "close: %s needs a live line: it is an Operations alarm" % iid

            def fake_close(i, text, why, publish):
                return 2, LE.refusal_line(raw)

            fx = {
                "pause": lambda now: None,
                "blocked": lambda i: None,
                "close": fake_close,
                "need": lambda t, now: needs.append(t),
                "lane_takes": lambda it: True,
                "live_runs": lambda i: [],
                "bundle_of": lambda i: None,
                "events": lambda: [ev],
            }
            rd = LE.tick(apply=True, publish=False, root=root, fx=fx, now=NOW)
            row = rd["items"][iid]
            chk(row["decision"] == "close_refused" and not needs,
                "list_effect.tick records close_refused and rings no one on repairable lane refusal")
            chk(bool(row.get("close_repair")) and FF.FORM_HEAD in row["close_repair"]
                and FF.REPAIR_HEAD in row["close_repair"] and "--live" in row["close_repair"],
                "list_effect.tick attaches close_repair with REFUSED (form) and REPAIR (%r)" % row.get("close_repair"))
            chk("same run" in row["why"] and "list_dispatch" in row["why"] and "ended" in row["why"],
                "list_effect.tick why explains same-run repair first and list_dispatch fallback after run ended (%s)"
                % row["why"])

            # A --sha refusal must also be recognized as repairable (no Conductor ring, close_repair attached)
            iid_sha = "RIMMANDRAKE_TEST_SAME_RUN_SHA_REPAIR_TICK"
            ev_sha = dict(ev, tsn=2, id=iid_sha, title="Test --sha close repair in list_effect tick")
            iid_unlanded = "RIMMANDRAKE_TEST_WRITTEN_NOT_LANDED_TICK"
            ev_unlanded = dict(ev, tsn=3, id=iid_unlanded, title="Test exit 4 not treated as close_refused")
            with open(ledger, "a", encoding="utf-8") as f:
                f.write(json.dumps(ev_sha) + "\n")
                f.write(json.dumps(ev_unlanded) + "\n")
            needs2 = []

            def fake_close2(i, text, why, publish):
                if i == iid_sha:
                    return 2, LE.refusal_line("close: deadbeef (--sha) is a local commit that origin/main does not contain.")
                if i == iid_unlanded:
                    return LE.WRITTEN_NOT_LANDED, "closed at abcdef. WRITTEN, NOT PUBLISHED: push raced"
                return 2, LE.refusal_line(raw)

            fx2 = dict(fx, close=fake_close2, need=lambda t, now: needs2.append(t),
                       events=lambda: [ev, ev_sha, ev_unlanded])
            rd2 = LE.tick(apply=True, publish=False, root=root, fx=fx2, now=NOW + 60)
            row_sha = rd2["items"][iid_sha]
            chk(row_sha["decision"] == "close_refused" and not [n for n in needs2 if iid_sha in n]
                and bool(row_sha.get("close_repair")) and "./publish" in row_sha["close_repair"],
                "list_effect.tick treats --sha refusal as repairable with close_repair and no ring (needs=%r, repair=%r)"
                % (needs2, row_sha.get("close_repair")))
            row_un = rd2["items"][iid_unlanded]
            chk(row_un["decision"] == "closed_by_check" and not [n for n in needs2 if iid_unlanded in n]
                and "not landed" in row_un["why"],
                "list_effect.tick treats WRITTEN_NOT_LANDED (rc 4) as closed_by_check, not close_refused (row=%r, needs=%r)"
                % (row_un, needs2))
    finally:
        for k, v in saved_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        LM.EVENTS, LM.ITEMS, LM.CLOSED = saved_lm


def t_planted_faults_turn_checks_red():
    # Fault 1: closing_run_hold ignoring run_hold would let a live lease holder launch cold close_fix
    hold_fn = getattr(LD, "closing_run_hold", None)
    chk(callable(hold_fn), "list_dispatch exposes closing_run_hold")
    if not callable(hold_fn):
        return

    item_with_hold = make_item(run_hold="its lease is live to 2027-01-15T01:00:00Z (u-1)")
    st = make_state(GUARD_REFUSAL)

    def broken_hold(it, run, done, runs_blind, claimed=None, recent=None):
        live = run.get("bundle") or ", ".join(run.get("live") or [])
        if live:
            return ("in_bundle" if run.get("bundle") else "live"), live
        return None, None

    with patch.object(LD, "closing_run_hold", side_effect=broken_hold):
        rows, launches, _ = run_decide({"A": item_with_hold}, st=st, runs={})
    chk(rows["A"]["decision"] == "launch" and rows["A"].get("kind") == "close_fix" and launches == ["A"],
        "planted fault (ignoring run_hold) reproduces the bug: launches cold close_fix")

    # Real code catches it cleanly
    rows_real, launches_real, _ = run_decide({"A": item_with_hold}, st=st, runs={})
    chk(rows_real["A"]["decision"] == "live" and launches_real == [],
        "real code blocks cold close_fix while run_hold is active")

    # Fault 2: closing_run_hold ignoring run_hold_blind would launch cold close_fix when blind
    item_blind = make_item(run_hold_blind="OSError: cannot read lease")
    with patch.object(LD, "closing_run_hold", side_effect=broken_hold):
        rows_b, launches_b, _ = run_decide({"A": item_blind}, st=st, runs={})
    chk(rows_b["A"]["decision"] == "launch" and launches_b == ["A"],
        "planted fault (ignoring run_hold_blind) reproduces the bug: launches cold close_fix when blind")

    rows_b_real, launches_b_real, _ = run_decide({"A": item_blind}, st=st, runs={})
    chk(rows_b_real["A"]["decision"] == "blind" and launches_b_real == [],
        "real code returns blind instead of launching cold close_fix")

    # Fault 3: stripping REPAIR from same_run_refusal breaks form_fault.repair_of
    with patch.object(LE, "same_run_refusal", return_value="close refused: missing live line"):
        bad = LE.same_run_refusal("A", LIVE_LINE_REFUSAL)
    chk(FF.repair_of(bad) is None, "planted fault (dropping REPAIR:) fails form_fault.repair_of")
    good = LE.same_run_refusal("A", LIVE_LINE_REFUSAL)
    chk(FF.repair_of(good) is not None, "real same_run_refusal passes form_fault.repair_of")


def main():
    tests = (
        t_same_run_refusal_returns_form_refusal_with_path_to_pass,
        t_active_closing_run_gets_refusal_back_never_cold_close_fix,
        t_unknown_or_unseen_closing_run_never_starts_cold_close_fix,
        t_cold_close_fix_starts_only_after_closing_run_ended,
        t_work_briefs_instruct_same_run_close_repair,
        t_list_effect_tick_records_same_run_repair_without_ringing,
        t_planted_faults_turn_checks_red,
    )
    for fn in tests:
        fn()
    if FAILS:
        print("selftest_close_repaired_in_run: FAIL (%d fail)" % len(FAILS))
        return 1
    print("selftest_close_repaired_in_run: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
