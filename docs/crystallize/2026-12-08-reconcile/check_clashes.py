#!/usr/bin/env python3
"""Acceptance check for RIMMANDRAKE_SETTLE_DOC_CLASHES_MOVE_AUTHORITY_TO_DELEGATION (Part 1 of 4).

Counts how many of the 25 non-pipeline clash situations in
`docs/crystallize/2026-12-08-reconcile/clashes.jsonl` still hold two disagreeing
texts in the eight guiding documents without being listed for the Conductor, and
checks the two false-line fixes and the consolidation of who-decides rules into
`design/RimMandrake/delegation_policy.md`.

Usage:
    python3 docs/crystallize/2026-12-08-reconcile/check_clashes.py [--ref <git-ref|WORKTREE>] [--verbose]
    python3 docs/crystallize/2026-12-08-reconcile/check_clashes.py --selftest
"""
import argparse
import json
import os
import re
import subprocess
import sys
from collections import defaultdict
from unittest.mock import mock_open, patch

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
CLASHES_PATH = os.path.join(HERE, "clashes.jsonl")
UNRESOLVED_REL = "docs/crystallize/2026-12-08-reconcile/unresolved_clashes_for_conductor.md"

# Baseline right before Part 1 (after RIMMANDRAKE_APPLY_FIVE_PIPELINE_RULINGS_FOURTEEN_DOC_CLASHES).
PRE_PART1_REF = "75bf94b103f"

# The 8 clash rows (1-based line numbers in clashes.jsonl) with no newer side in clashes.jsonl
# and no user ruling: preserved with both texts in the guiding documents and listed for the Conductor.
EXPECTED_NON_PIPELINE_SITUATIONS = 25
NO_NEWER_SIDE_ROWS = frozenset((24, 25, 26, 32, 41, 42, 44, 48))

# No-newer-side rows that were later ruled (Evidence-for-Ask, recorded in UNRESOLVED_REL §Rulings).
# A ruled row passes only when its two disagreeing texts are no longer both present AND each
# (file, clause) the ruling wrote is present, so deleting both sides cannot pass for a ruling.
RULED_ROWS = {
    24: [("infrastructure/agents/CHARTER.md",
          "Put an idea for a mod's next version on that mod's next-version list")],
    25: [("CLAUDE.md", "A one-line fix owes no page.")],
    26: [("CLAUDE.md", "Pause for the user only with concrete evidence against the obvious answer that shows "
                       "the user would answer much better than the Conductor."),
         ("design/RimMandrake/delegation_policy.md",
          "would give a much better answer than the Conductor's. Put that evidence on the ask")],
    32: [("design/RimMandrake/biome_rulings.md",
          "only the user, or the Conductor as a recorded act with its evidence")],
    41: [("CLAUDE.md", "Send the formal design pass of commissioned work, a concept that the pipeline will build, to the Designer")],
    42: [("infrastructure/agents/Agent_Policy.md",
          "the read-only built-ins (`Explore`, `web-fetch`) may do read-only lookups")],
    44: [("infrastructure/agents/Agent_Policy.md", "is a fresh escalation (§Effort), not a rerun")],
    48: [("infrastructure/agents/Agent_Policy.md",
          "The Conductor window starts each long wait in the background")],
}

# For rows where a side was edited by the pipeline-rulings commit (75bf94b103f) or reformatted into
# bullets during consolidation without removing the disagreeing clause, match the core clash clause(s).
CLAUSE_OVERRIDES = {
    (26, "a"): [
        "A question reaches the user only with evidence that the user is required",
        "the user's insight, ability, knowledge or judgment would give a better answer than the Conductor's.",
    ],
    (28, "b"): (
        "The user's six acts, the user's holds and the account lines bind the direct line as before. "
        "So do the machine-safety brakes: the load line of a machine, the disk floor and the spend stop of a run."
    ),
    (32, "b"): ("overturn a ruling", "overturning a ruling"),
}

# Row 26 Side A moved from standing_rulings.md to delegation_policy.md §1 during consolidation,
# keeping both disagreeing texts in place for the Conductor.
ALT_FILES = {
    (26, "a"): ["design/RimMandrake/standing_rulings.md", "design/RimMandrake/delegation_policy.md"],
}

WHO_DECIDES_POINTER_SECTIONS = [
    ("design/RimMandrake/standing_rulings.md", "## The Conductor speaks with the owner's authority", 3),
    ("design/RimMandrake/standing_rulings.md", "## Only six acts stay his; the Conductor may do the rest, mindfully", 3),
    ("design/RimMandrake/standing_rulings.md", "## The Conductor has no closed sources", 3),
    ("design/RimMandrake/standing_rulings.md", "### Evidence-for-Ask", 3),
    ("design/RimMandrake/standing_rulings.md", "## Owner authority on the ledger — one field per kind of authority", 3),
    ("infrastructure/agents/CHARTER.md", "## 🔴 The Conductor speaks with the owner's authority", 3),
]


def load_file(ref, rel_path, overrides=None):
    if overrides and rel_path in overrides:
        return overrides[rel_path]
    if ref == "WORKTREE":
        full = os.path.join(REPO, rel_path)
        if not os.path.exists(full):
            return None
        with open(full, encoding="utf-8") as fh:
            return fh.read()
    proc = subprocess.run(
        ["git", "-C", REPO, "show", f"{ref}:{rel_path}"],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        return None
    return proc.stdout


def norm_text(text):
    """Collapse whitespace and markdown bold/bullet noise while preserving sentence punctuation."""
    s = text.replace("\u2018", "'").replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"')
    s = re.sub(r"\*\*((?:(?!\*\*).)+)\*\*", r"\1", s)
    s = re.sub(r"^\s*-\s+", "", s.strip())
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def clause_in_text(clause, file_text):
    """Check whether `clause` appears in `file_text`.
    - str: single required substring
    - list: all substrings must appear
    - tuple: any substring suffices
    """
    if not file_text:
        return False
    if isinstance(clause, list):
        return all(clause_in_text(c, file_text) for c in clause)
    if isinstance(clause, tuple):
        return any(clause_in_text(c, file_text) for c in clause)
    nc = norm_text(clause)
    nf = norm_text(file_text)
    if nc in nf:
        return True
    # Also try stripping leading markdown list dashes inside multi-bullet excerpts
    nc_nobullet = re.sub(r"\s+-\s+", " ", nc)
    nf_nobullet = re.sub(r"\s+-\s+", " ", nf)
    return nc_nobullet in nf_nobullet


def extract_section_body(file_text, heading):
    """Return non-empty lines under `heading` up to the next heading of equal or higher level."""
    if not file_text:
        return None
    lines = file_text.splitlines()
    level = len(heading) - len(heading.lstrip("#"))
    in_sec = False
    body = []
    for ln in lines:
        s = ln.strip()
        if not in_sec:
            if s == heading:
                in_sec = True
            continue
        if s.startswith("#"):
            cur_level = len(s) - len(s.lstrip("#"))
            if cur_level <= level:
                break
        if s and not s.startswith("Ledger:"):
            body.append(s)
    return body if in_sec else None


def evaluate(ref="WORKTREE", overrides=None, verbose=False):
    with open(CLASHES_PATH, encoding="utf-8") as fh:
        all_rows = [json.loads(ln) for ln in fh if ln.strip()]

    cache = {}

    def get_file(rel):
        if rel not in cache:
            cache[rel] = load_file(ref, rel, overrides=overrides)
        return cache[rel]

    unresolved_doc = get_file(UNRESOLVED_REL) or ""

    by_cluster = defaultdict(list)
    for rno, row in enumerate(all_rows, 1):
        if not row.get("pipeline"):
            by_cluster[row["cluster"]].append((rno, row))

    unsettled_situations = []
    conductor_listed_rows = []
    conductor_missing_rows = []
    ruled_rows = []
    ruled_faults = []
    settled_rows_count = 0

    for cluster, items in by_cluster.items():
        cluster_still_disagree_unlisted = []
        for rno, row in items:
            clause_a = CLAUSE_OVERRIDES.get((rno, "a"), row["a"]["text"])
            clause_b = CLAUSE_OVERRIDES.get((rno, "b"), row["b"]["text"])
            files_a = ALT_FILES.get((rno, "a"), [row["a"]["file"]])
            files_b = ALT_FILES.get((rno, "b"), [row["b"]["file"]])

            has_a = any(clause_in_text(clause_a, get_file(f)) for f in files_a)
            has_b = any(clause_in_text(clause_b, get_file(f)) for f in files_b)
            both_present = has_a and has_b

            if rno in RULED_ROWS:
                ruled_missing = [(f, c) for f, c in RULED_ROWS[rno] if not clause_in_text(c, get_file(f))]
                listed = f"Row {rno}" in unresolved_doc
                if both_present or ruled_missing or not listed:
                    ruled_faults.append((rno, cluster, both_present, ruled_missing, listed))
                    cluster_still_disagree_unlisted.append((rno, "ruled row not applied", has_a, has_b))
                else:
                    ruled_rows.append((rno, cluster))
            elif rno in NO_NEWER_SIDE_ROWS:
                # Check if both sides are listed in unresolved_clashes_for_conductor.md
                listed_a = clause_in_text(clause_a, unresolved_doc)
                listed_b = clause_in_text(clause_b, unresolved_doc)
                if both_present and listed_a and listed_b:
                    conductor_listed_rows.append((rno, cluster))
                else:
                    conductor_missing_rows.append((rno, cluster, both_present, listed_a, listed_b))
                    cluster_still_disagree_unlisted.append(
                        (rno, "no-newer-side not preserved+listed", has_a, has_b, listed_a, listed_b)
                    )
            else:
                if both_present:
                    cluster_still_disagree_unlisted.append((rno, "both disagreeing texts still present", has_a, has_b))
                else:
                    settled_rows_count += 1

        if cluster_still_disagree_unlisted:
            unsettled_situations.append((cluster, cluster_still_disagree_unlisted))
            if verbose:
                print(f"  UNSETTLED [{cluster}]: {cluster_still_disagree_unlisted}")

    # Check the two false lines
    claude_txt = get_file("CLAUDE.md") or ""
    sr_txt = get_file("design/RimMandrake/standing_rulings.md") or ""
    ap_txt = get_file("infrastructure/agents/Agent_Policy.md") or ""
    dp_txt = get_file("design/RimMandrake/delegation_policy.md") or ""
    ch_txt = get_file("infrastructure/agents/CHARTER.md") or ""

    false_line_faults = []
    if "other four acts" in claude_txt or "other five acts" not in claude_txt:
        false_line_faults.append("CLAUDE.md real-stop line does not say 'other five acts'")
    if "Each entry has the user's words" in sr_txt:
        false_line_faults.append("standing_rulings.md still says 'Each entry has the user's words'")

    # Check who-decides consolidation into delegation_policy.md
    consolidation_faults = []
    for n in range(1, 7):
        if f"\n## {n}. " not in dp_txt:
            consolidation_faults.append(f"delegation_policy.md missing §{n} heading")
    for token, label in [
        ("CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM", "Conductor authority ruling"),
        ("RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS", "Six-acts Conductor ruling"),
        ("RIMMANDRAKE_ENACT_EVIDENCE_FOR_ASK_VERSION_ASKED_EVERY_TIME", "Evidence-for-Ask ruling"),
        ("--owner-said", "ledger authority fields"),
        ("--by-card", "ledger authority fields"),
        ("--conductor-decision", "Conductor gate advance"),
        ("The Conductor has no closed sources", "Conductor has no closed sources"),
        ("weekly card of due Pre-Design Concepts", "three card kinds"),
    ]:
        if token not in dp_txt:
            consolidation_faults.append(f"delegation_policy.md missing {label} ({token})")

    for rel, heading, max_lines in WHO_DECIDES_POINTER_SECTIONS:
        body = extract_section_body(get_file(rel), heading)
        if body is None:
            consolidation_faults.append(f"{rel} missing pointer heading {heading!r}")
        elif len(body) > max_lines or not any("delegation_policy.md" in ln for ln in body):
            consolidation_faults.append(
                f"{rel} {heading!r} is not a pointer-only section (lines={len(body)})"
            )

    charter_decisions = extract_section_body(ch_txt, "## Decisions") or []
    if any("RIMMANDRAKE_ENACT_EVIDENCE_FOR_ASK_VERSION_ASKED_EVERY_TIME" in ln for ln in charter_decisions):
        consolidation_faults.append("CHARTER.md ## Decisions still duplicates Evidence-for-Ask full text")
    if not any("delegation_policy.md" in ln for ln in charter_decisions):
        consolidation_faults.append("CHARTER.md ## Decisions does not point to delegation_policy.md")

    if "Cards on design, process and art picks are mostly real choices" in ap_txt:
        consolidation_faults.append("Agent_Policy.md still carries the overruled delegated-pick card license")

    inventory_faults = []
    if len(by_cluster) != EXPECTED_NON_PIPELINE_SITUATIONS:
        inventory_faults.append(f"expected {EXPECTED_NON_PIPELINE_SITUATIONS} non-pipeline situations, found {len(by_cluster)}")
    present_rows = {rno for items in by_cluster.values() for rno, _ in items}
    absent_rows = NO_NEWER_SIDE_ROWS - present_rows
    if absent_rows:
        inventory_faults.append(f"missing required no-newer-side rows: {sorted(absent_rows)}")

    ok = (
        not inventory_faults
        and len(unsettled_situations) == 0
        and len(conductor_missing_rows) == 0
        and len(ruled_faults) == 0
        and len(false_line_faults) == 0
        and len(consolidation_faults) == 0
    )

    return {
        "ref": ref,
        "total_non_pipeline_situations": len(by_cluster),
        "inventory_faults": inventory_faults,
        "unsettled_situations": unsettled_situations,
        "settled_rows_count": settled_rows_count,
        "conductor_listed_rows": conductor_listed_rows,
        "conductor_missing_rows": conductor_missing_rows,
        "ruled_rows": ruled_rows,
        "ruled_faults": ruled_faults,
        "false_line_faults": false_line_faults,
        "consolidation_faults": consolidation_faults,
        "ok": ok,
    }


def run_selftest():
    fails = []

    def check(cond, msg):
        if not cond:
            fails.append(msg)
        else:
            print(f"ok   {msg}")

    # 1. Pre-Part-1 baseline must report all 25 clash situations RED.
    pre = evaluate(ref=PRE_PART1_REF)
    check(pre["total_non_pipeline_situations"] == 25, "clashes.jsonl holds 25 non-pipeline clash situations")
    check(len(pre["unsettled_situations"]) == 25, f"baseline {PRE_PART1_REF} counts 25 unsettled situations (got {len(pre['unsettled_situations'])})")
    check(not pre["ok"], f"baseline {PRE_PART1_REF} verdict is RED")

    # 2. Current working tree must be GREEN (0 unsettled, 8/8 listed for Conductor, 0 false lines, 0 consolidation faults).
    cur = evaluate(ref="WORKTREE")
    check(len(cur["unsettled_situations"]) == 0, f"worktree counts 0 unsettled situations (got {len(cur['unsettled_situations'])})")
    check(len(cur["conductor_listed_rows"]) + len(cur["ruled_rows"]) == 8,
          f"worktree lists or rules all 8 no-newer-side items (listed {len(cur['conductor_listed_rows'])}, ruled {len(cur['ruled_rows'])})")
    check(not cur["false_line_faults"], f"worktree fixes both false lines (faults={cur['false_line_faults']})")
    check(not cur["consolidation_faults"], f"worktree consolidates who-decides into delegation_policy.md (faults={cur['consolidation_faults']})")
    check(cur["ok"], "worktree verdict is GREEN")

    # 3. Planted regression: restoring an old clashing text in PURPOSE.md must go RED.
    # Row 46's CLAUDE.md side left CLAUDE.md when the root file shrank to pointers, so the plant
    # restores both sides: the old PURPOSE.md and row 46's CLAUDE.md text appended to the worktree copy.
    old_purpose = load_file(PRE_PART1_REF, "PURPOSE.md")
    with open(CLASHES_PATH, encoding="utf-8") as fh:
        row46 = [json.loads(ln) for ln in fh if ln.strip()][45]
    wt_claude = load_file("WORKTREE", "CLAUDE.md") or ""
    planted_clash = evaluate(ref="WORKTREE", overrides={
        "PURPOSE.md": old_purpose,
        "CLAUDE.md": wt_claude + "\n- " + row46["b"]["text"] + "\n",
    })
    check(len(planted_clash["unsettled_situations"]) == 1 and not planted_clash["ok"],
          "planted clash in PURPOSE.md is caught (RED, 1 unsettled situation)")

    # 4. Planted regression: removing unresolved_clashes_for_conductor.md (the list and the rulings record) must go RED.
    planted_unlist = evaluate(ref="WORKTREE", overrides={UNRESOLVED_REL: ""})
    check(len(planted_unlist["conductor_missing_rows"]) + len(planted_unlist["ruled_faults"]) == 8 and not planted_unlist["ok"],
          "planted omission of unresolved_clashes_for_conductor.md is caught (RED, 8 missing or unrecorded)")

    # 4b. Planted regressions on the rulings: the losing text restored, or the ruled text deleted, must go RED.
    if RULED_ROWS:
        rno = min(RULED_ROWS)
        f, c = RULED_ROWS[rno][0]
        wt = load_file("WORKTREE", f)
        gone = evaluate(ref="WORKTREE", overrides={f: wt.replace(c, "")})
        check(any(r[0] == rno for r in gone["ruled_faults"]) and not gone["ok"],
              f"planted deletion of row {rno}'s ruled text is caught (RED)")
        pre_doc = load_file(PRE_PART1_REF, "CLAUDE.md")
        back = evaluate(ref="WORKTREE", overrides={"CLAUDE.md": pre_doc})
        check(not back["ok"], "planted return of the pre-ruling CLAUDE.md is caught (RED)")

    # 5. Planted regression: restoring full text of who-decides in standing_rulings.md must go RED.
    old_sr = load_file(PRE_PART1_REF, "design/RimMandrake/standing_rulings.md")
    planted_sr = evaluate(ref="WORKTREE", overrides={"design/RimMandrake/standing_rulings.md": old_sr})
    check(bool(planted_sr["consolidation_faults"]) and not planted_sr["ok"],
          "planted full-text copy in standing_rulings.md is caught (RED)")

    real_open = open
    empty = mock_open(read_data="")
    with patch(__name__ + ".open", create=True,
               side_effect=lambda path, *args, **kw: (empty if path == CLASHES_PATH else real_open)(path, *args, **kw)):
        check(not evaluate(ref="WORKTREE")["ok"], "an empty clash inventory cannot pass")

    if fails:
        print(f"FAIL check_clashes --selftest: {len(fails)} failure(s)")
        for f in fails:
            print("  -", f)
        return 1
    print("PASS check_clashes --selftest")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ref", default="WORKTREE", help="git ref or WORKTREE (default)")
    ap.add_argument("--verbose", action="store_true", help="print details of each unsettled clash")
    ap.add_argument("--selftest", action="store_true", help="run self-verification including planted regressions")
    args = ap.parse_args(argv)

    if args.selftest:
        return run_selftest()

    res = evaluate(ref=args.ref, verbose=args.verbose)
    print(f"ref: {res['ref']}")
    for fault in res["inventory_faults"]:
        print(f"  INVENTORY: {fault}")
    print(
        f"non-pipeline clash situations still holding two disagreeing texts (unsettled or unlisted): "
        f"{len(res['unsettled_situations'])} / {res['total_non_pipeline_situations']} (target 0)"
    )
    print(
        f"no-newer-side clash items preserved in docs and listed for Conductor: "
        f"{len(res['conductor_listed_rows'])} / {len(NO_NEWER_SIDE_ROWS)}"
    )
    print(f"no-newer-side clash items ruled and applied: {len(res['ruled_rows'])} / {len(RULED_ROWS)}")
    for f in res["ruled_faults"]:
        print("  RULED NOT APPLIED:", f)
    print(f"false-line faults: {len(res['false_line_faults'])}")
    for f in res["false_line_faults"]:
        print("  FALSE_LINE:", f)
    print(f"who-decides consolidation faults: {len(res['consolidation_faults'])}")
    for f in res["consolidation_faults"]:
        print("  CONSOLIDATION:", f)
    print("VERDICT:", "GREEN" if res["ok"] else "RED")
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
