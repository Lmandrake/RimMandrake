#!/usr/bin/env python3
"""selftest_later_stage_exit: the promises of design/specs/2026-12-07-later-stage-exit-deferral/boundary.md,
one test per promise, each named as the promise is. Item RIMMANDRAKE_FIX_BLIND_EXIT_COUNTS_LATER_STAGE_PROBLEM_AS_OPEN
(owner ruling 2026-12-06: a thing that only a later stage can decide never holds an earlier stage back). No game, no
network; every file is in a temp root."""
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.append(os.path.join(HERE, "..", "Utils"))
import selftest_own_dirs  # noqa: E402

TMP = selftest_own_dirs.own_dir_for_run("later_stage_exit", redirect_tmp=False)
os.environ["RM_DISPATCHER_STATE"] = os.path.join(TMP, "_dispatcher")
import maturation as M  # noqa: E402

M.BM.check_visit = lambda root, mod, n, tt, savegame: {"read": True, "rerun": [], "rows": {}, "walk_why": []}

FAILS = []
MOD = "LMod"
SHA = "65926ef481"
ITEM_S6 = "RIMMANDRAKE_SHOW_LMOD_SCENES_BOTH_WAYS_LIVE"
ITEM_S8 = "RIMMANDRAKE_WALK_LMOD_BEAST_LOOK_ON_HIS_WALK"
FIXER = "rm-detached-bench-judge-lmod-1"
READER = "rm-detached-bench-reader-lmod-2"

TT = {
    "version": "0.1.0",
    "tests": {
        "T_OFF": {"kind": "offline", "stage": "4-5", "command": "python3 t_off.py"},
        "sc_live": {"kind": "live_minimal", "stage": "6", "command": "python3 sc_live.py"},
        "sc_walk": {"kind": "live_minimal", "stage": "6", "command": "python3 sc_walk.py"},
        "sc_mixed": {"kind": "live_minimal", "stage": "6", "command": "python3 sc_mixed.py"},
        "LOOK_STAGE8": {"kind": "look", "stage": "8", "command": "owner walk"},
    },
    "bars": [
        {"id": "b_off", "proves_at": "4-5", "decides": ["T_OFF"], "offline_decides": ["T_OFF"]},
        {"id": "b_live", "proves_at": "6", "decides": ["sc_live"], "offline_decides": []},
        {"id": "b_walk", "proves_at": "8", "decides": ["sc_walk", "LOOK_STAGE8"], "offline_decides": []},
    ],
}

TT_SIMPLE6 = {
    "version": "0.1.0",
    "tests": {
        "T_OFF": {"kind": "offline", "stage": "4-5", "command": "python3 t_off.py"},
        "sc_live": {"kind": "live_minimal", "stage": "6", "command": "python3 sc_live.py"},
    },
    "bars": [
        {"id": "b_off", "proves_at": "4-5", "decides": ["T_OFF"], "offline_decides": ["T_OFF"]},
        {"id": "b_live", "proves_at": "6", "decides": ["sc_live"], "offline_decides": []},
    ],
}


def check(ok, name, got=""):
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, "" if ok else "  got: %r" % (got,)))
    if not ok:
        FAILS.append(name)


def put(root, rel, data):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(data if isinstance(data, str) else json.dumps(data, indent=2))
    return p


def lines(rows):
    return "".join(json.dumps(r) + "\n" for r in rows)


def write_ledger(root, events):
    put(root, "infrastructure/state/ledger/events/BENCH.jsonl", lines(events))


def open_event(item_id, title="LMod later stage work", tsn=1796603574845264883, needs="game-up", caused_by="PARENT_JOB"):
    return {"seat": "BENCH", "event": "file", "id": item_id, "title": title, "kind": "task", "needs": needs,
            "caused_by": caused_by, "ts": "2026-12-07T00:32:54Z", "tsn": tsn}


def close_event(item_id, kind="close", tsn=1796609000000000000):
    return {"seat": "BENCH", "event": kind, "id": item_id, "ts": "2026-12-07T02:00:00Z", "tsn": tsn}


def make_blind(name, faults, *, problems_open=0, problems_later_stage=1, exit_met=True, ledger_events=None,
               fixes=None, reviews=None, tt=None):
    root = os.path.join(TMP, name)
    shutil.rmtree(root, ignore_errors=True)
    c = "design/concepts/%s/" % MOD
    cy = c + "version/blind_challenge/cycle_1/"
    put(root, c + "version/test_table.json", tt or TT_SIMPLE6)
    put(root, c + "version/VERSION.json", {"version": "0.1.0"})
    put(root, c + "version/stage_record.json", {
        "mod": MOD, "version": "0.1.0", "stage": "blind_challenge", "since": "2026-12-07T00:00:00Z",
        "cycles": {"total": 1, "visit": 1},
        "moves": [{"from": "offline_build", "to": "blind_challenge", "at": "2026-12-07T00:00:00Z"}],
    })
    put(root, c + "journal.md", "# journal\n")
    ls_line = ("problems_later_stage: %d\n" % problems_later_stage) if problems_later_stage is not None else ""
    put(root, cy + "SUMMARY.md",
        "# cycle 1\n\n## Exit\noffline_bars: {b_off: green}\nproblems_open: %d\n%sexit_met: %s\n\n## Owed\n- %s\n"
        % (problems_open, ls_line, "true" if exit_met else "false", ITEM_S6))
    put(root, cy + "lane2/reruns.jsonl", lines([{"test": "T_OFF", "command": "python3 t_off.py", "rc": 0, "result": "PASS"}]))
    put(root, cy + "lane2/faults.json", {"faults": faults})
    put(root, cy + "lane2/fixes.jsonl", lines(fixes or []))
    if reviews is not None:
        put(root, cy + "lane2/fix_reviews.jsonl", lines(reviews))
    put(root, cy + "lane1/lane1_rows.jsonl", lines([
        {"id": "L1_off", "kind": "fixed", "verdict": "PASS", "bars": ["b_off"]},
        {"id": "L1_live", "kind": "not_kernel", "verdict": "UNSETTLED", "bars": ["b_live"]},
    ]))
    put(root, cy + "tests_edited.json", {"edited": []})
    put(root, cy + "lane2/planted_results.jsonl", lines([
        {"baseline": True}, {"id": "PF_1", "caught": True, "tree_clean_after": True}, {"tree_clean_after": True},
    ]))
    if ledger_events is not None:
        write_ledger(root, ledger_events)
    return root


def later_fault(**kw):
    f = {
        "id": "RIMMANDRAKE_REPAIR_LMOD_SCENES_LOAD_WHAT_THEY_SAVE",
        "class": "Problem_stage6",
        "against": "scene",
        "bar": "b_live",
        "bars": ["b_live"],
        "decided_at": "6",
        "item": ITEM_S6,
        "plant": "PF_CALLER_LOAD_FORGETS_COMMAND",
        "smallest_fix": "landed at 0c88b13",
        "status": "DEFERRED_STAGE_6",
    }
    f.update(kw)
    return f


def row(test, verdict="PASS", **kw):
    r = {"test": test, "verdict": verdict, "site_checked": True, "site": {"open_sky": True}, "game": "archmagi",
         "mod_sha": SHA, "command": "python3 %s.py" % test}
    r.update(kw)
    return r


def make_visit(name, rows, *, claims=None, tt=None, ledger_events=None, blind_faults=None, his_walk_owed=None,
               exit_met=True):
    root = os.path.join(TMP, name)
    shutil.rmtree(root, ignore_errors=True)
    c = "design/concepts/%s/" % MOD
    v = c + "version/in_game/visit_1/"
    use_tt = tt or TT
    put(root, c + "version/test_table.json", use_tt)
    put(root, c + "version/VERSION.json", {"version": "0.1.0"})
    put(root, c + "version/stage_record.json", {
        "mod": MOD, "version": "0.1.0", "stage": "in_game", "since": "2026-12-07T01:00:00Z",
        "cycles": {"total": 1 if blind_faults is not None else 0, "visit": 1 if blind_faults is not None else 0},
        "pre_human_arrivals": 1,
        "moves": [{"from": "blind_challenge", "to": "in_game", "at": "2026-12-07T01:00:00Z"}],
    })
    put(root, c + "journal.md", "# journal\n")
    if blind_faults is not None:
        cy = c + "version/blind_challenge/cycle_1/"
        put(root, cy + "SUMMARY.md", "# cycle 1\n\n## Exit\noffline_bars: {b_off: green}\nproblems_open: 0\n"
            "problems_later_stage: %d\nexit_met: true\n\n## Owed\n- %s\n" % (len(blind_faults), ITEM_S6))
        put(root, cy + "lane2/faults.json", {"faults": blind_faults})
    save = put(root, "saves/lmod.rws", "<?xml version=\"1.0\"?><savegame><meta/></savegame>")
    last = {}
    for r in rows:
        last[r["test"]] = "his_walk" if str(r.get("class") or "").upper() == "HIS_WALK" else r["verdict"].lower()
    claims = dict(last, **(claims or {}))
    hw_line = ("his_walk_owed: %d\n" % his_walk_owed) if his_walk_owed is not None else ""
    put(root, v + "SUMMARY.md", "# visit 1\n\n## Exit\n```\ningame_rows: {%s}\n%sstrange_open: 0\nsavegame: %s\n"
        "exit_met: %s\n```\n" % (", ".join("%s: %s" % kv for kv in sorted(claims.items())), hw_line, save,
                                 "true" if exit_met else "false"))
    put(root, v + "rows.jsonl", lines(rows))
    put(root, v + "strange.jsonl", "")
    if ledger_events is not None:
        write_ledger(root, ledger_events)
    return root


# ---- the promises ----------------------------------------------------------------------------------------------------

def t_blind_later_stage_problem_with_open_item_reads_met():
    root = make_blind("blind_met", [later_fault()], ledger_events=[open_event(ITEM_S6)])
    ex = M.read_exit(root, MOD, 1)
    check(ex["state"] == "met" and ex["checks"].get("problems_open") == 0,
          "one Problem_stage6 with open item and plant reads met", ex)
    ls = ex["checks"].get("problems_later_stage") or []
    check(len(ls) == 1 and ls[0]["item"] == ITEM_S6 and ls[0]["plant"] == "PF_CALLER_LOAD_FORGETS_COMMAND",
          "reading records the later-stage Problem, item and plant", ls)

    # omitting problems_later_stage from the Exit block when problems_open is 0 still reads met
    root_omit = make_blind("blind_omit_key", [later_fault()], problems_later_stage=None,
                           ledger_events=[open_event(ITEM_S6)])
    ex_omit = M.read_exit(root_omit, MOD, 1)
    check(ex_omit["state"] == "met", "omitting optional problems_later_stage key still reads met", ex_omit)

    # mismatched problems_later_stage count in the Exit block refuses
    root_bad = make_blind("blind_bad_count", [later_fault()], problems_later_stage=0,
                          ledger_events=[open_event(ITEM_S6)])
    ex_bad = M.read_exit(root_bad, MOD, 1)
    check(ex_bad["state"] == "not_met" and any("problems_later_stage" in w for w in ex_bad["why"]),
          "mismatched problems_later_stage in Exit block reads not_met", ex_bad)

    # paired with a FIXED mod Problem whose fresh reader is sound (even with judge exit_met: false)
    mod_fix_fault = {"id": "RIMMANDRAKE_FIX_LMOD_REFILL_MATH", "class": "Problem", "against": "mod",
                     "bars": ["b_live"], "status": "FIXED abc1234"}
    fx = [{"fault": "RIMMANDRAKE_FIX_LMOD_REFILL_MATH", "unit": FIXER, "sha": "abc1234",
           "red": {"cmd": "python3 t_off.py", "rc": 1}, "green": {"cmd": "python3 t_off.py", "rc": 0}}]
    rv = [{"fault": "RIMMANDRAKE_FIX_LMOD_REFILL_MATH", "reader": READER, "verdict": "sound",
           "why": "diff is minimal and before/after test covers it"}]
    root_both = make_blind("blind_with_mod_fix", [mod_fix_fault, later_fault()], exit_met=False,
                           ledger_events=[open_event(ITEM_S6)], fixes=fx, reviews=rv)
    ex_both = M.read_exit(root_both, MOD, 1)
    check(ex_both["state"] == "met", "FIXED mod Problem (reader sound) + Problem_stage6 reads met", ex_both)


def t_blind_later_stage_problem_without_open_item_reads_not_met():
    cases = [
        ("no_item", later_fault(item=""), [open_event(ITEM_S6)], "no item"),
        ("bad_item", later_fault(item="yes"), [open_event(ITEM_S6)], "malformed item"),
        ("unfiled_item", later_fault(), [], "unfiled item"),
        ("closed_item", later_fault(), [open_event(ITEM_S6), close_event(ITEM_S6, "close")], "closed item"),
        ("dropped_item", later_fault(), [open_event(ITEM_S6), close_event(ITEM_S6, "drop")], "dropped item"),
        ("no_plant_scene", later_fault(plant=""), [open_event(ITEM_S6)], "scene fault with no plant"),
    ]
    for tag, f, evs, label in cases:
        root = make_blind("blind_" + tag, [f], problems_later_stage=None, ledger_events=evs)
        ex = M.read_exit(root, MOD, 1)
        check(ex["state"] == "not_met", "%s reads not_met" % label, ex)


def t_blind_offline_decidable_problem_reads_not_met():
    cases = [
        ("offline_bar", later_fault(bar="b_off", bars=["b_off"]), "offline bar (proves_at 4-5)"),
        ("mixed_bars", later_fault(bar="b_live", bars=["b_live", "b_off"]), "mixed Stage-6 and offline bars"),
        ("no_bars", later_fault(bar="", bars=[]), "no bars"),
        ("unknown_bar", later_fault(bar="b_ghost", bars=["b_ghost"]), "bar absent from test_table"),
        ("offline_check", later_fault(check="T_OFF"), "offline check named"),
        ("plain_problem", {"id": "RIMMANDRAKE_PLAIN_OPEN_PROBLEM", "class": "Problem", "against": "scene",
                           "bars": ["b_live"], "item": ITEM_S6, "plant": "PF_X", "status": "PENDING"},
         "plain Problem without later-stage class or decided_at"),
    ]
    for tag, f, label in cases:
        root = make_blind("blind_" + tag, [f], problems_later_stage=None, ledger_events=[open_event(ITEM_S6)])
        ex = M.read_exit(root, MOD, 1)
        check(ex["state"] == "not_met", "%s reads not_met" % label, ex)


def t_ingame_stage_owes_blind_later_stage_item():
    # Stage 6 debts & brief carry the blind cycle's later-stage Problem, item and plant
    root = make_visit("s6_owes_open", [row("sc_live")], tt=TT_SIMPLE6,
                      ledger_events=[open_event(ITEM_S6)], blind_faults=[later_fault()])
    debts = M.ingame_debts(root, MOD)
    lsp = debts.get("later_stage_problems") or []
    check(len(lsp) == 1 and lsp[0]["item"] == ITEM_S6 and lsp[0]["plant"] == "PF_CALLER_LOAD_FORGETS_COMMAND"
          and "sc_live" in lsp[0]["checks"], "ingame_debts lists the later-stage Problem, item, plant and check", debts)
    check(any(it["id"] == ITEM_S6 for it in debts.get("items") or []),
          "ingame_debts items includes the named open item regardless of caused_by", debts.get("items"))
    brief, _ = M.ingame_brief_text(root, MOD)
    check(ITEM_S6 in brief and "PF_CALLER_LOAD_FORGETS_COMMAND" in brief
          and "RIMMANDRAKE_REPAIR_LMOD_SCENES_LOAD_WHAT_THEY_SAVE" in brief,
          "ingame_brief_text carries the later-stage Problem, item and plant under Owed", brief[:400])

    # While the handed-over item is still open, Stage 6 visit 1 reads not_met
    ex_open = M.read_ingame_exit(root, MOD, 1)
    check(ex_open["state"] == "not_met" and any(ITEM_S6 in w for w in ex_open["why"]),
          "Stage 6 reads not_met while blind later-stage item stays open", ex_open)

    # Once Stage 6 closes the item, Stage 6 reads met
    write_ledger(root, [open_event(ITEM_S6), close_event(ITEM_S6, "close")])
    ex_closed = M.read_ingame_exit(root, MOD, 1)
    check(ex_closed["state"] == "met", "Stage 6 reads met once the handed-over item is closed", ex_closed)


def t_ingame_his_walk_bar_with_open_item_reads_met():
    tt_hw = {
        "version": "0.1.0",
        "tests": {
            "sc_live": {"kind": "live_minimal", "stage": "6", "command": "python3 sc_live.py"},
            "sc_walk": {"kind": "live_minimal", "stage": "6", "command": "python3 sc_walk.py"},
            "LOOK_STAGE8": {"kind": "look", "stage": "8", "command": "owner walk"},
        },
        "bars": [
            {"id": "b_live", "proves_at": "6", "decides": ["sc_live"]},
            {"id": "b_walk", "proves_at": "8", "decides": ["sc_walk", "LOOK_STAGE8"]},
        ],
    }
    walk_row = {"test": "sc_walk", "verdict": "UNMEASURED", "class": "HIS_WALK", "decided_at": "8",
                "item": ITEM_S8, "why": "only the user's walk decides b_walk"}
    root = make_visit("s6_hw_met", [row("sc_live"), walk_row], tt=tt_hw, ledger_events=[open_event(ITEM_S8)],
                      his_walk_owed=1)
    ex = M.read_ingame_exit(root, MOD, 1)
    check(ex["state"] == "met" and ex["lines"]["sc_walk"]["count"] == "his_walk" and not ex.get("undecided_bars"),
          "Stage-8-only check classed HIS_WALK with open item reads met and leaves no undecided bar", ex)
    hw = ex.get("his_walk_deferred") or []
    check(len(hw) == 1 and hw[0]["test"] == "sc_walk" and hw[0]["item"] == ITEM_S8 and hw[0]["bars"] == ["b_walk"],
          "reading records deferred walk check, bar and item", hw)

    # build_match rerun listing the deferred walk check does not block Stage 6
    old_cv = M.BM.check_visit
    try:
        M.BM.check_visit = lambda root_, mod_, n_, tt_, sg_: {
            "read": True, "rerun": ["sc_walk"], "rows": {"sc_walk": {"why": "no mod_hash"}}, "walk_why": []}
        ex_bm = M.read_ingame_exit(root, MOD, 1)
        check(ex_bm["state"] == "met", "build_match rerun on a HIS_WALK-deferred check does not hold Stage 6", ex_bm)
    finally:
        M.BM.check_visit = old_cv

    # unmeasured claim in ingame_rows also works; mismatched his_walk_owed refuses
    root_unm = make_visit("s6_hw_unm", [row("sc_live"), walk_row], claims={"sc_walk": "unmeasured"}, tt=tt_hw,
                          ledger_events=[open_event(ITEM_S8)])
    check(M.read_ingame_exit(root_unm, MOD, 1)["state"] == "met",
          "unmeasured claim in ingame_rows for HIS_WALK check reads met")
    root_bad_hw = make_visit("s6_hw_bad_cnt", [row("sc_live"), walk_row], tt=tt_hw,
                             ledger_events=[open_event(ITEM_S8)], his_walk_owed=0)
    ex_bad_hw = M.read_ingame_exit(root_bad_hw, MOD, 1)
    check(ex_bad_hw["state"] == "not_met" and any("his_walk_owed" in w for w in ex_bad_hw["why"]),
          "mismatched his_walk_owed count in Exit block reads not_met", ex_bad_hw)

    # render_walk_brief carries the deferred bar and item; read_walk_brief enforces naming it
    wb = M.render_walk_brief(root, MOD)
    check("b_walk" in wb and ITEM_S8 in wb, "render_walk_brief carries the deferred walk bar and item", wb)
    put(root, "design/concepts/%s/version/walk_brief/arrival_1.md" % MOD, wb)
    rb_ok = M.read_walk_brief(root, MOD, M.load(root, MOD))
    check(not rb_ok["why"], "read_walk_brief accepts walk brief naming the deferred bar", rb_ok)
    put(root, "design/concepts/%s/version/walk_brief/arrival_1.md" % MOD,
        "# walk\n\nwritten_by: program\n\n## What to open\nsave\n\n## What changed since his last look\nx\n\n"
        "## Known, not fixed: you need not report these\nnone\n\n## What I noticed first\nx\n")
    rb_miss = M.read_walk_brief(root, MOD, M.load(root, MOD))
    check(any("b_walk" in w for w in rb_miss["why"]),
          "read_walk_brief refuses walk brief that omits the deferred walk bar", rb_miss)


def t_ingame_his_walk_without_item_or_on_stage6_bar_reads_not_met():
    tt_hw = {
        "version": "0.1.0",
        "tests": {
            "sc_live": {"kind": "live_minimal", "stage": "6", "command": "python3 sc_live.py"},
            "sc_walk": {"kind": "live_minimal", "stage": "6", "command": "python3 sc_walk.py"},
            "sc_mixed": {"kind": "live_minimal", "stage": "6", "command": "python3 sc_mixed.py"},
            "sc_orphan": {"kind": "live_minimal", "stage": "6", "command": "python3 sc_orphan.py"},
        },
        "bars": [
            {"id": "b_live", "proves_at": "6", "decides": ["sc_live", "sc_mixed"]},
            {"id": "b_walk", "proves_at": "8", "decides": ["sc_walk", "sc_mixed"]},
        ],
    }
    base = [row("sc_live"), row("sc_mixed"), row("sc_orphan")]
    hw_ok = {"test": "sc_walk", "verdict": "UNMEASURED", "class": "HIS_WALK", "decided_at": "8", "item": ITEM_S8}

    # no item
    r1 = make_visit("hw_no_item", base + [dict(hw_ok, item="")], tt=tt_hw, ledger_events=[open_event(ITEM_S8)])
    check(M.read_ingame_exit(r1, MOD, 1)["state"] == "not_met", "HIS_WALK with no item reads not_met")

    # closed item
    r2 = make_visit("hw_closed_item", base + [hw_ok], tt=tt_hw,
                    ledger_events=[open_event(ITEM_S8), close_event(ITEM_S8, "close")])
    check(M.read_ingame_exit(r2, MOD, 1)["state"] == "not_met", "HIS_WALK with closed item reads not_met")

    # Stage 6 bar
    hw_s6 = {"test": "sc_live", "verdict": "UNMEASURED", "class": "HIS_WALK", "decided_at": "8", "item": ITEM_S8}
    r3 = make_visit("hw_s6_bar", [hw_s6, row("sc_walk"), row("sc_mixed"), row("sc_orphan")], tt=tt_hw,
                    ledger_events=[open_event(ITEM_S8)])
    check(M.read_ingame_exit(r3, MOD, 1)["state"] == "not_met", "HIS_WALK on a Stage-6 bar reads not_met")

    # mixed Stage 6 + Stage 8 bars
    hw_mix = {"test": "sc_mixed", "verdict": "UNMEASURED", "class": "HIS_WALK", "decided_at": "8", "item": ITEM_S8}
    r4 = make_visit("hw_mixed_bar", [row("sc_live"), row("sc_walk"), hw_mix, row("sc_orphan")], tt=tt_hw,
                    ledger_events=[open_event(ITEM_S8)])
    check(M.read_ingame_exit(r4, MOD, 1)["state"] == "not_met", "HIS_WALK on a mixed Stage-6/8 check reads not_met")

    # check deciding no bar
    hw_orp = {"test": "sc_orphan", "verdict": "UNMEASURED", "class": "HIS_WALK", "decided_at": "8", "item": ITEM_S8}
    r5 = make_visit("hw_no_bar", [row("sc_live"), row("sc_walk"), row("sc_mixed"), hw_orp], tt=tt_hw,
                    ledger_events=[open_event(ITEM_S8)])
    check(M.read_ingame_exit(r5, MOD, 1)["state"] == "not_met", "HIS_WALK on a check deciding no bar reads not_met")

    # earlier unfixed MOD FAIL
    r6 = make_visit("hw_earlier_mod", base + [row("sc_walk", "FAIL", **{"class": "MOD"}), hw_ok], tt=tt_hw,
                    ledger_events=[open_event(ITEM_S8)])
    check(M.read_ingame_exit(r6, MOD, 1)["state"] == "not_met", "HIS_WALK after unfixed MOD FAIL reads not_met")

    # claimed pass in the Exit block
    r7 = make_visit("hw_claim_pass", base + [hw_ok], claims={"sc_walk": "pass"}, tt=tt_hw,
                    ledger_events=[open_event(ITEM_S8)])
    check(M.read_ingame_exit(r7, MOD, 1)["state"] == "not_met", "HIS_WALK claimed pass in Exit block reads not_met")


def t_briefs_carry_later_stage_class_and_exit_block():
    root_b = make_blind("brief_b", [later_fault()], ledger_events=[open_event(ITEM_S6)])
    btxt, _ = M.blind_brief_text(root_b, MOD)
    check(all(w in btxt for w in ("Problem_stage6", "problems_later_stage", "decided_at", "plant")),
          "blind_brief_text documents Problem_stage6, decided_at, plant and problems_later_stage")

    root_i = make_visit("brief_i", [row("sc_live")], tt=TT_SIMPLE6, ledger_events=[open_event(ITEM_S6)])
    itxt, _ = M.ingame_brief_text(root_i, MOD)
    check(all(w in itxt for w in ("HIS_WALK", "decided_at", "his_walk")),
          "ingame_brief_text documents HIS_WALK, decided_at and his_walk")


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    only = set(argv[argv.index("--only") + 1:]) if "--only" in argv else None
    tests = (
        t_blind_later_stage_problem_with_open_item_reads_met,
        t_blind_later_stage_problem_without_open_item_reads_not_met,
        t_blind_offline_decidable_problem_reads_not_met,
        t_ingame_stage_owes_blind_later_stage_item,
        t_ingame_his_walk_bar_with_open_item_reads_met,
        t_ingame_his_walk_without_item_or_on_stage6_bar_reads_not_met,
        t_briefs_carry_later_stage_class_and_exit_block,
    )
    for t in tests:
        if only is not None and t.__name__ not in only:
            continue
        print("== %s" % t.__name__)
        try:
            t()
        except Exception as e:  # noqa: BLE001
            check(False, "%s raised %s: %s" % (t.__name__, type(e).__name__, e))
    if FAILS:
        print("FAILED %d: %s" % (len(FAILS), "; ".join(FAILS[:8])))
        return 1
    print("PASS selftest_later_stage_exit")
    return 0


if __name__ == "__main__":
    sys.exit(main())
