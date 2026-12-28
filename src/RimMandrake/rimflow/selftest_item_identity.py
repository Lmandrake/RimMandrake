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
READERS = ("rimflow_metrics",)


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
    tests = (t_one_answer, t_id_before_title, t_a_tie_names_none, t_one_alias_table, t_a_repeated_question_is_answered_once)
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
