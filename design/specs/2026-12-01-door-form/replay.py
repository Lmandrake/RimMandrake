#!/usr/bin/env python3
"""Replay the recorded refusal verdicts. The census does not include the original candidate trees."""
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
UTILS = ROOT / "src/RimMandrake/Utils"
sys.path.insert(0, str(UTILS))
import publish
import shared_lists

CENSUS = ROOT / "design/specs/2026-11-29-one-control-store/refusals_7d.md"
FORM_EXAMPLES = {
    "selftest_modledger_tree.py": "FAIL VIEW_STALE ledger/views/state.md:0",
    "selftest_calibration_rows_current.py": "FAIL a family's file carries no generated field",
    "selftest_no_bare_cuts.py": "FAIL no bare cut of stored text",
    "selftest_standin_shadowed.py": "FAIL real tree: no dead shadowed stand-in left",
    "selftest_biome_twins_retired.py": "FAIL no twin name in C# code",
}
BEHAVIOUR_EXAMPLES = {
    "selftest_proof_restore_check.py": "FAIL repo: no restore-leak outside the filed baseline",
    "selftest_static_game_state.py": "FAIL static state leaks across a reload",
    "selftest_settings_screens.py": "FAIL a setting has no resettable section",
}


def rows():
    with CENSUS.open(encoding="utf-8") as source:
        for row in csv.reader(source, delimiter="|"):
            if len(row) == 6 and row[1].strip().startswith("11-"):
                yield [field.strip() for field in row[1:4]]


def classify(kind, evidence, checks):
    names = evidence.split(", ")
    if kind == "behaviour test":
        reds = [name for name in names if name in checks and name != "selftest_boundary_check.py"
                and publish.form_diagnostics(checks[name], FORM_EXAMPLES.get(name, "FAIL wrong result"))[1]]
        return "refuse" if reds else "unresolved"
    if kind in ("untested promise", "mixed lint, page, stale file"):
        return "continue" if checks["boundary_check.py"]["form"] else "refuse"
    if kind in ("push race limit", "publish lock"):
        return "retry"
    if kind == "conflict":
        return "retry (overlap unknown)"
    if kind == "stale generated file":
        check = checks[evidence]
        return "repair or advise" if publish.form_diagnostics(check, FORM_EXAMPLES[evidence])[0] else "refuse"
    if kind == "form lint":
        if evidence in BEHAVIOUR_EXAMPLES:
            return "refuse" if publish.form_diagnostics(checks[evidence], BEHAVIOUR_EXAMPLES[evidence])[1] else "continue"
        if all(publish.form_diagnostics(checks.get(name, {}), FORM_EXAMPLES.get(name, "FAIL lint"))[0]
               for name in names):
            return "continue"
    return "unresolved"


def main():
    tree = json.loads((ROOT / publish.TREE_CHECKS).read_text(encoding="utf-8"))
    pipeline = shared_lists.need_pipeline_tests(str(ROOT))
    checks = {Path(row["test"]).name: row for row in pipeline["tests"] + tree["checks"]}
    counts = defaultdict(Counter)
    for _, kind, evidence in rows():
        counts[kind][classify(kind, evidence, checks)] += 1
    assert sum(c.total() for c in counts.values()) == 337
    assert counts["behaviour test"] == {"refuse": 11}
    for kind, outcomes in counts.items():
        print(f"{kind} ({outcomes.total()}): " + ", ".join(f"{n} {how}" for how, n in sorted(outcomes.items())))
    print("Total (337): " + ", ".join(
        f"{n} {how}" for how, n in sorted(sum(counts.values(), Counter()).items())))


if __name__ == "__main__":
    main()
