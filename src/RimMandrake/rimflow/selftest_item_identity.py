#!/usr/bin/env python3
"""The mod that an item names has one home (design/specs/2026-11-22-item-identity/boundary.md).

Item RIMMANDRAKE_GENERALIZE_PIPELINE_REPAIRS_INTO_FEW_PRINCIPLES, principle 2. The cases are the shapes on which the
three old readers disagreed on the 2026-11-22 ledger: a word of the mod's name (IMPERIAL), its initials (GSS), an
alias (HOSE), a title only, a tie.

    python3 src/RimMandrake/rimflow/selftest_item_identity.py        exit 0 all pass, 1 a promise is broken
"""
import importlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(HERE, "..", "Utils")
sys.path[:0] = [HERE, UTILS]

MODS = ["GraffitiImperial", "GimmeSomeSlack", "FlowWorks", "Cauldron", "Pyrelands", "PyrelandsMechanics",
        "ExplosiveKnockback", "MandrakePatches"]
# (id, title, the one answer)
CASES = [
    ("IMPERIAL_CAST_BINDING_1", "", "GraffitiImperial"),
    ("RIMMANDRAKE_PROVE_GSS_SWITCHBOARD", "", "GimmeSomeSlack"),
    ("HOSE_LEAK_TWIST", "t", "FlowWorks"),
    ("FW_PUMP_DRAW", "", "FlowWorks"),
    ("FLOW_WORKS_PUMP_1", "", "FlowWorks"),
    ("ODD_THING_ONE", "Cauldron soup broken", "Cauldron"),
    ("RIMMANDRAKE_LAY_SLACK_X", "Gimme Some Slack: the 21 close-fitting poses", "GimmeSomeSlack"),
    ("PYRELANDS_FINISH", "", "Pyrelands"),
    ("RIMMANDRAKE_DESIGN_KNOCKBACK_FIRST_TOUCH", "", "ExplosiveKnockback"),
    ("ALPHA_FIX_ONE", "t", None),
    ("RIMMANDRAKE_ANSWER_HIS_CARD", "Needs Mandrake: answer the patches card", None),
    ("RIMMANDRAKE_FIX_PATCHES_LOAD", "", "MandrakePatches"),
]
READERS = ("maturation_now", "rimflow_metrics", "fleet_mods")


def _one():
    try:
        return importlib.import_module("item_identity")
    except ImportError as e:
        return e


def t_one_answer():
    one, bad = _one(), []
    if isinstance(one, Exception):
        return ["rimflow/item_identity.py is missing (%s)" % one]
    for name in READERS:
        mod = importlib.import_module(name)
        if getattr(mod, "item_mod", None) is not one.item_mod:
            bad.append("%s does not ask item_identity.item_mod" % name)
    for f in ("mod_by_name",):
        if hasattr(importlib.import_module("fleet_mods"), f):
            bad.append("fleet_mods still has its own %s" % f)
    return bad


def t_id_before_title():
    one = _one()
    if isinstance(one, Exception):
        return ["rimflow/item_identity.py is missing"]
    bad = ["%s (title %r) -> %r, not %r" % (i, t, one.item_mod(i, MODS, t), want)
           for i, t, want in CASES if one.item_mod(i, MODS, t) != want]
    if one.item_mod("PYRELANDS_FINISH", MODS, "Cauldron soup") != "Pyrelands":
        bad.append("a title overrode the id")
    if one.item_mod("RIMMANDRAKE_LAY_SLACK_X", MODS) is not None:
        bad.append("an id that names no mod, with no title, named one")
    return bad


def t_a_tie_names_none():
    one = _one()
    if isinstance(one, Exception):
        return ["rimflow/item_identity.py is missing"]
    got = one.item_mod("RIMMANDRAKE_FIX_IT", ["AlphaBetaGamma", "AlphaBetaGrove"], "ABG broke")
    return [] if got is None else ["two mods with the initials ABG gave %r" % got]


def t_one_alias_table():
    one = _one()
    if isinstance(one, Exception):
        return ["rimflow/item_identity.py is missing"]
    bad = [] if one.ALIASES.get("HOSE") == "FlowWorks" else ["ALIASES lacks HOSE -> FlowWorks"]
    for name in READERS:
        if "ALIASES" in vars(importlib.import_module(name)):
            bad.append("%s keeps its own ALIASES" % name)
    return bad


def t_a_run_is_on_its_recorded_stage():
    """A recorded stage decides; prose that names other stages (a journal heading in the run's time, its own notes)
    places nothing. A run with no recorded stage is on no stage."""
    import datetime as dt
    mn = importlib.import_module("maturation_now")
    now = 1_800_000_000.0
    rec = {"unit": "u1", "item": "RIMMANDRAKE_FIX_FOOMOD_X", "model": "opus", "at": now - 3000, "ended": now - 2000,
           "status": "finished", "result": "success (exited 0)", "out": "/nonexistent"}
    staged = dict(rec, unit="u2", env={"RM_CONTROL_MOD": "FooMod", "RM_CONTROL_STAGE": "in_game"})
    hand = dict(rec, unit="u3")
    hist = [(dt.datetime.fromtimestamp(now - 4000, dt.timezone.utc), "Stage 1 finished"),
            (dt.datetime.fromtimestamp(now - 2500, dt.timezone.utc), "Stage 3 begins")]
    notes = [{"id": "RIMMANDRAKE_FIX_FOOMOD_X", "role_unit": u, "text": "Stages 4 and 5 next"} for u in ("u2", "u3")]
    got = mn.runs_for_mods(["FooMod"], [staged, hand], notes, {"FooMod": {"history": hist}}, now,
                           spend=lambda r: ("UNMEASURED", None, "UNMEASURED"))["FooMod"]
    by = {r["unit"]: r["stages"] for r in got}
    bad = []
    if by.get("u2") != ["6"]:
        bad.append("a run launched at in_game is placed on %r, not ['6']" % by.get("u2"))
    if by.get("u3") != []:
        bad.append("a run with no recorded stage is placed on %r from prose, not on none" % by.get("u3"))
    if hasattr(mn, "stages_named") and "stages_named(" in open(mn.__file__).read().split("def runs_for_mods", 1)[1] \
            .split("\ndef ", 1)[0]:
        bad.append("runs_for_mods still reads stages from prose (stages_named)")
    return bad


def t_a_run_is_placed_by_its_record_or_its_id_never_its_title():
    """RIMMANDRAKE_FIX_PASSED_MOD_BADGE_HELPER_WAS_TOOL_REPAIR: a title that names a mod (the example of a pipeline-tool
    fault) places no run, and a run that the ticket lane launched is on no mod, whatever its record's RM_CONTROL_MOD says."""
    mn = importlib.import_module("maturation_now")
    now = 1_800_000_000.0
    base = {"unit": "u1", "item": "RIMMANDRAKE_FIX_HAND_ACT_CLOCK", "model": "opus", "at": now - 600, "status": "running",
            "live_state": "running", "out": "/nonexistent"}
    spend = lambda r: ("UNMEASURED", None, "UNMEASURED")      # noqa: E731
    title = {"RIMMANDRAKE_FIX_HAND_ACT_CLOCK": "the ExplosiveKnockback pass read as UTC"}
    cases = {"no record, title only": dict(base),
             "lane launch, word tie recorded": dict(base, next_act_owner="list_dispatch",
                                                    env={"RM_CONTROL_MOD": "ExplosiveKnockback"})}
    bad = []
    for what, rec in cases.items():
        got = mn.runs_for_mods(["ExplosiveKnockback"], [rec], [], {}, now, spend=spend, titles=title)["ExplosiveKnockback"]
        if got:
            bad.append("%s: the run is placed on ExplosiveKnockback" % what)
    own = dict(base, item="RIMMANDRAKE_ADVANCE_X", next_act_owner="maturation_dispatch",
               env={"RM_CONTROL_MOD": "ExplosiveKnockback", "RM_CONTROL_STAGE": "offline_build"})
    if not mn.runs_for_mods(["ExplosiveKnockback"], [own], [], {}, now, spend=spend)["ExplosiveKnockback"]:
        bad.append("a run of a mod's own stage is not placed on the mod")
    return bad


def t_a_badge_of_a_mod_with_no_live_run_names_the_next_step_and_who_takes_it():
    """RIMMANDRAKE_NAME_WHAT_A_WAITING_MOD_WAITS_FOR_PASSED_READ_STUCK: the badge of a mod with no live run is never the bare
    word 'waiting'. Passed, no scope page: rests (calm, not the orange of a wait); a page and no answer: the owner, naming
    the page; a build stage: the tick's reason; an unreadable reason: could not look. A hold reads held."""
    mn = importlib.import_module("maturation_now")

    def word(column, rest=None, waits="UNMEASURED (not given)", held=False):
        m = {"name": "FooMod", "column": column, "held": held, "runs": [], "waits_on": waits, "rest": rest}
        m["status"], m["status_what"] = mn.badge_of(m)
        return m, mn.status_word(m), mn.status_word(m, short=True)

    bad = []
    m, w, s = word("passed", {"pages": [], "answer": "", "err": None})
    if not (m["status"] == "rests" and "no scope page" in w and s != "waiting"
            and mn.STATUS["rests"][0] != mn.STATUS["waiting"][0]):
        bad.append("passed, no scope page: %r %r %r" % (m["status"], w, s))
    m, w, s = word("passed", {"pages": ["scope_proposal_0.3.0.md"], "answer": "", "err": None})
    if not (m["status"] == "waiting" and "owner" in w and "scope_proposal_0.3.0.md" in w):
        bad.append("passed, a page and no answer: %r %r" % (m["status"], w))
    m, w, s = word("3", None, "waiting: waiting, says the Dispatch tick (x): needs the card answered")
    if not (m["status"] == "waiting" and "needs the card answered" in w and s != "waiting"):
        bad.append("build stage: %r %r %r" % (m["status"], w, s))
    m, w, s = word("3", None, "UNMEASURED (mod_next: boom)")
    if "could not look" not in w or "mod_next" not in w:
        bad.append("unreadable reason: %r" % w)
    m, w, s = word("3", None, "held: x", held=True)
    if not (m["status"] == "held" and w == "held"):
        bad.append("held: %r %r" % (m["status"], w))
    return bad


def t_a_waiting_mod_names_what_it_waits_for():
    """RIMMANDRAKE_NAME_WHAT_EACH_WAITING_MOD_WAITS_FOR_ON_PAGE (the user, 2026-12-07: "Everything else says Waits its step.
    I don't even know what that means... Waits for... what?"): for each decision the Dispatch tick can write, the real
    chain (a tick row, mod_next.next_for, maturation_now) gives a badge that names the thing the mod waits for. It is
    never "waits: its step". The chain is the real one; only the stores are fixtures."""
    import re
    import time
    mn = importlib.import_module("maturation_now")
    mnx = importlib.import_module("mod_next")
    aut = importlib.import_module("maturation_autonomy")
    rimflow = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(rimflow, "maturation_dispatch.py"), encoding="utf-8") as f:
        src = f.read()
    # every decision the tick writes: put("<decision>", ...) and row.update(decision="<decision>"), and the wait set
    decisions = sorted(set(re.findall(r'put\("([a-z_]+)"', src)) | set(re.findall(r'decision="([a-z_]+)"', src))
                       | set(aut.WAIT) | set(aut.PLANNED))
    now = time.time()
    bad = []

    def chain(dec, extra_rows=None, row_extra=None):
        row = {"decision": dec, "why": "the tick's words for %s" % dec, "live": []}
        row.update(row_extra or {})
        if dec == "slots_full":
            row["why"] = "3 live runs on advancing mods, the most is 2"
        mods = {"FooMod": row}
        mods.update(extra_rows or {})
        reading = {"at": now - 30, "at_pac": "8:00 AM PST", "mods": mods}
        src_ = {"holds": lambda: {}, "blocked": lambda spec: None, "pause": lambda n: {},
                "reading": lambda: (reading, "/fx/reading.json", None), "stage": lambda root, mod: "offline_build",
                "gate": lambda root, mod: {}}
        r = mnx.next_for("/fx", "FooMod", now=now, gate=False, src=src_)
        m = {"name": "FooMod", "column": "3", "held": False, "runs": []}
        m.update(mn.wait_fields(r))
        m["status"], m["status_what"] = mn.badge_of(m)
        return m, mn.status_word(m), mn.status_word(m, short=True)

    for dec in decisions:
        if dec in ("owner_hold", "owner", "rested"):
            continue        # a hold, an owner step and a rest have their own words
        m, long_, short = chain(dec)
        if "its step" in short or "its step" in long_:
            bad.append("%s: still says its step (%r / %r)" % (dec, short, long_))
        if short == "waits: tick":
            bad.append("%s: vague badge 'waits: tick' (%r)" % (dec, long_))
        if dec not in getattr(mn, "TICK_WAIT", {}):
            bad.append("%s: no row in maturation_now.TICK_WAIT (add what a mod in this decision waits for)" % dec)
        if short.strip() in ("", "waiting"):
            bad.append("%s: badge %r does not name the thing" % (dec, short))
    # RIMMANDRAKE_RESTORE_FLOWWORKS_AND_IGNITION_CARDS_ON_MATURATION_PAGE: a tick launch names what the tick is doing
    # (Ignition read 'waits: tick' while its certificate rerun ran, 2026-12-07 7:59 AM PST), never 'waits: tick'
    launch_cases = [
        ("certificate rerun", "cert rerun", "certificate"),
        ("game copy deploy", "game deploy", "deploy"),
        ("builder", "builder", "builder"),
        ("builder (gemini whole job)", "builder", "builder"),
        ("builder on red deciders", "red-test fix", "red deciders"),
        ("blind_judge", "blind judge", "blind judge"),
        ("live_driver", "live driver", "driver"),
        ("steward", "steward", "steward"),
        ("fixer", "fixer", "fixer"),
        ("holder", "holder", "holder"),
        ("pilot", "pilot", "Pilot"),
        ("run", "starts a run", "run"),
    ] + [(act, "", "") for act in aut.ACTS]
    for dec in ("launch", "launched", "would_launch"):
        for kind, want_short, want_long in launch_cases:
            m, long_, short = chain(dec, None, {
                "klass": "launch",
                "launch": {"kind": kind, "model": "none", "cap_tokens": 0, "rule": "fx"},
                "why": "the tick chose a run",
            })
            if short == "waits: tick" or short.strip() in ("", "waiting", "could not look"):
                bad.append("%s launch kind %r: vague badge %r (%r)" % (dec, kind, short, long_))
            if want_short and want_short not in short:
                bad.append("%s launch kind %r: short %r lacks %r" % (dec, kind, short, want_short))
            if want_long and want_long not in long_:
                bad.append("%s launch kind %r: long %r lacks %r" % (dec, kind, long_, want_long))
    # an older launched cert-rerun reading with no launch dict still names the certificate rerun from its unit/why
    m, long_, short = chain("launched", None, {
        "klass": "launch", "unit": "rm-cert-rerun-ignition-1796659000",
        "why": "STARTED rm-cert-rerun-ignition-1796659000: certificate Ignition --run, zero tokens",
    })
    if "cert rerun" not in short or short == "waits: tick":
        bad.append("launched cert rerun without launch dict: %r / %r" % (short, long_))
    # an unknown launch kind names itself rather than falling back to 'waits: tick'
    m, long_, short = chain("launched", None, {
        "klass": "launch", "launch": {"kind": "brand_new_act"}, "why": "STARTED x",
    })
    if "brand new act" not in short or short == "waits: tick":
        bad.append("unknown launch kind: %r / %r" % (short, long_))
    # a mod absent from the Dispatch tick's list is a hand step, never 'waits: tick'
    reading = {"at": now - 30, "at_pac": "8:00 AM PST", "mods": {}}
    src_un = {"holds": lambda: {}, "blocked": lambda spec: None, "pause": lambda n: {},
              "reading": lambda: (reading, "/fx/reading.json", None), "stage": lambda root, mod: "offline_build",
              "gate": lambda root, mod: {}}
    r_un = mnx.next_for("/fx", "FooMod", now=now, gate=False, src=src_un)
    m_un = {"name": "FooMod", "column": "3", "held": False, "runs": []}
    m_un.update(mn.wait_fields(r_un))
    m_un["status"], m_un["status_what"] = mn.badge_of(m_un)
    s_un = mn.status_word(m_un, short=True)
    if s_un == "waits: tick" or "hand step" not in s_un:
        bad.append("unlisted mod: %r" % s_un)
    # prose mentioning 'tick' with no tick decision reads could not look, never 'waits: tick'
    m_tk = {"name": "FooMod", "column": "3", "held": False, "runs": [], "waits_on": "waiting: the tick is busy"}
    m_tk["status"], m_tk["status_what"] = mn.badge_of(m_tk)
    if mn.status_word(m_tk, short=True) != "could not look":
        bad.append("prose with 'tick' and no decision: %r" % mn.status_word(m_tk, short=True))
    # the three of 2026-12-07, with the facts the page reads
    m, long_, short = chain("slots_full", {"Ign": {"decision": "live", "why": "x", "live": ["rm-x"]},
                                           "Flow": {"decision": "live", "why": "y", "live": ["rm-y"]}})
    if short != "waits: a free run slot" or "Flow, Ign" not in long_ or "3 live runs" not in long_:
        bad.append("slots_full: %r / %r" % (short, long_))
    m, long_, short = chain("driver_busy")
    if short != "waits: a free game" or "free game" not in long_:
        bad.append("driver_busy: %r / %r" % (short, long_))
    m, long_, short = chain("stopped", None, {"klass": "paused"})
    if "Conductor" not in short or "stopped" not in short or "the Conductor" not in long_[:60]:
        bad.append("stopped: %r / %r" % (short, long_))
    # a decision the table lacks still names itself; a wait whose decision was not read says could not look
    m, long_, short = chain("brand_new_decision")
    if "brand new decision" not in short or "its step" in short:
        bad.append("an unlisted decision: %r" % short)
    m = {"name": "FooMod", "column": "3", "held": False, "runs": [], "waits_on": "waiting: some words that name nothing"}
    m["status"], m["status_what"] = mn.badge_of(m)
    short, long_ = mn.status_word(m, short=True), mn.status_word(m)
    if short != "could not look" or "could not look" not in long_ or "some words that name nothing" not in long_:
        bad.append("no decision read: %r / %r" % (short, long_))
    return bad


def _plain_named_mod(II, words, mods, words_too=True):
    """The rule as written before 2026-12-07 (no kept answer): the reference that the kept one must equal."""
    import re
    def tokens(folder):
        ws = re.findall(r"[A-Z][a-z0-9]*|[a-z0-9]+", folder)
        out = {folder.upper().replace("_", ""): 100 + len(folder)}
        ini = "".join(w[0] for w in ws).upper()
        if len(ini) >= 3:
            out.setdefault(ini, len(ini))
        for w in ws if words_too else ():
            if len(w) >= 7:
                out.setdefault(w.upper(), len(w))
        for a, m in II.ALIASES.items():
            if m == folder:
                out.setdefault(a, len(a))
        return out
    cands = {"".join(words[i:i + n]) for i in range(len(words)) for n in (1, 2, 3) if i + n <= len(words)}
    score = {}
    for f in mods:
        s = max([v for k, v in tokens(f).items() if k in cands] or [0])
        if s:
            score[f] = s
    if not score:
        return False, None
    top = max(score.values())
    win = [f for f, s in score.items() if s == top]
    return True, (win[0] if len(win) == 1 else None)


def t_a_repeated_question_is_answered_once():
    """The page's promise of that name: named_mod keeps its answer for the same words and the same mods (46,000 asks of one
    Dispatch tick, 2026-12-07) and gives what the rule gives: on the cases above, on every id and title of the ledger and
    with the mods in another order; and mod_tokens hands out a copy, so a caller that edits it changes no later answer."""
    II = _one()
    bad = []
    II._named_mod.cache_clear()
    II._tokens.cache_clear()
    II.named_mod(["HOSE"], ["FlowWorks"])
    first = II._named_mod.cache_info()
    II.named_mod(("HOSE",), ("FlowWorks",))
    again = II._named_mod.cache_info()
    if again.hits != first.hits + 1 or again.misses != first.misses:
        bad.append("named_mod recomputed an equivalent question")

    II._tokens.cache_clear()
    II.mod_tokens("FlowWorks")
    first = II._tokens.cache_info()
    II.mod_tokens("FlowWorks")
    again = II._tokens.cache_info()
    if again.hits != first.hits + 1 or again.misses != first.misses:
        bad.append("mod_tokens recomputed the same folder's token table")

    mods_sets = [MODS, list(reversed(MODS)), MODS[:3], [], ["Alpha", "AlphaBeta", "AlphaBetaGamma"]]
    words_sets = [[w for w in str(i).upper().split("_") if w] for i, _, _ in CASES]
    try:
        import model
        evs = model.read()
        seen = {}
        for e in evs:
            iid = e.get("id") or e.get("name")
            if iid and iid not in seen:
                seen[iid] = str(e.get("title") or "")
        for iid, title in list(seen.items())[:3000]:
            words_sets.append([w for w in iid.upper().split("_") if w])
            if title:
                import re
                words_sets.append(re.findall(r"[A-Z0-9]+", title.upper()))
    except Exception as e:      # noqa: BLE001  the ledger is a bonus: the cases above still decide
        print("note: the ledger was not read for this test (%s: %s)" % (type(e).__name__, e))
    n = 0
    for mods in mods_sets:
        for words in words_sets:
            for wt in (True, False):
                n += 1
                got = II.named_mod(words, mods, wt)
                again = II.named_mod(list(words), tuple(mods), wt)
                want = _plain_named_mod(II, words, mods, wt)
                if got != want or again != want:
                    bad.append("%s %s %s: kept %s, the rule %s" % (words, mods[:2], wt, got, want))
                    if len(bad) > 3:
                        return bad
    tok = II.mod_tokens("GimmeSomeSlack")
    tok["PLANTED"] = 1
    if "PLANTED" in II.mod_tokens("GimmeSomeSlack") or II.named_mod(["PLANTED"], ["GimmeSomeSlack"]) != (False, None):
        bad.append("mod_tokens handed out the kept dict: an edit to it changed a later answer")
    if n < 100:
        bad.append("only %d asks were compared" % n)
    return bad


def main():
    tests = (t_one_answer, t_id_before_title, t_a_tie_names_none, t_one_alias_table, t_a_run_is_on_its_recorded_stage,
             t_a_run_is_placed_by_its_record_or_its_id_never_its_title,
             t_a_badge_of_a_mod_with_no_live_run_names_the_next_step_and_who_takes_it,
             t_a_waiting_mod_names_what_it_waits_for, t_a_repeated_question_is_answered_once)
    fails = 0
    for t in tests:
        bad = t()
        for b in bad:
            print("FAIL  %s: %s" % (t.__name__, b))
        if not bad:
            print("PASS  %s" % t.__name__)
        fails += bool(bad)
    print("%d of %d pass" % (len(tests) - fails, len(tests)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
