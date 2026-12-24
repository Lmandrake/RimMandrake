#!/usr/bin/env python3
"""Find second numeric homes in live instructions, without matching unrelated numbers."""
import argparse
import ast
import functools
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
GUIDING_DOCUMENTS = (
    "CLAUDE.md", "GUIDING_PRINCIPLES.md", "PURPOSE.md", "infrastructure/agents/CHARTER.md",
    "infrastructure/agents/Agent_Policy.md", "design/RimMandrake/standing_rulings.md",
    "design/RimMandrake/biome_rulings.md", "design/RimMandrake/delegation_policy.md",
)
# This rollout switch belongs to the check's software version. The root reconciliation turns it on.
CHECK_GUIDING_DOCUMENTS = False
BRIEF_POINTER = (
    "\nOperational numbers live in the control store. Before using a context, retry, judge or presence limit, "
    "read its current value with `./pipe settings <setting-name>`. "
    "The names and commands are in `design/specs/2026-12-08-steering-numbers/inventory.md`. "
    "Use the store value; the inventory records earlier values. Never copy a spend figure into a brief.\n"
)
NUMBER = r"(?:\d[\d,_]*(?:\.\d+)?\s*[kKmM]?|one|two|three|four|five|six|seven|eight|nine|ten|twenty|thirty|forty|second|third|fourth)"
CONSTANTS = {
    "judge_beside.py": ("MAX_ROOM_REPAIRS", "MAX_FAULT_RETAKES", "FIXER_CONTEXT_ESCAPE_TOKENS"),
    "coverage_judge.py": ("NOT_COVERED_LIMIT", "JUDGE_RUNS_MAX", "JUDGE_SPEND_MAX", "JUDGE_FAULT_LIMIT", "ROW_REASK_MAX", "MALFORMED_LIMIT"),
    "left_open_continue.py": ("RESUME_WHOLE_MAX_TOKENS", "CHECKPOINT_RESUME_MAX_TOKENS"),
    "codex_lane.py": ("GEMINI_TRIES",),
    "maturation_dispatch.py": ("WHOLE_JOB_MAX_FAILS", "LOOK_CAL_TRIES", "REPAIR_LAUNCH_MOST", "FAULT_REPAIRS_MOST", "INGAME_CONTINUE_ON_CAP"),
    "maturation.py": ("CYCLE_LIMIT",),
    "owner_interaction.py": ("WINDOW_S",),
    "model.py": ("BRIDGE_STALE_SECONDS",),
    "refusal_contract.py": ("MALFORMED_ALARM_AT",),
}
# Match policy subjects, not numerical equality. Both changed values and written-out counts fail.
SUBJECTS = (
    ("owner away duration", rf"(?:{NUMBER}\s*[- ]?(?:min(?:ute)?s?)\b.*\b(?:AFK|away|OWNER hold)|(?:AFK|away|OWNER hold).*?{NUMBER}\s*[- ]?min(?:ute)?s?\b)"),
    ("holder context line", rf"(?:natural boundary after|holder.*?ceiling.*?|hand.over (?:at|after).*?){NUMBER}\s*(?:tokens|k\b)"),
    ("coverage refused looks", rf"(?:at the\s+{NUMBER}\s+`?not_covered|\bthe\s+{NUMBER}\s+`?not_covered`?\s+verdict stops judging\b|{NUMBER}\s+judge runs?\b|(?:judge )?spend (?:past|over)\s+{NUMBER}\s*x)"),
    ("restart context line", rf"context is (?:over|above)\s+{NUMBER}\s*(?:tokens)?"),
)


@functools.lru_cache(maxsize=4)
def _declaration_patterns(names):
    # Covers new subjects when the author names a declared setting, including table cells.
    return tuple((name, re.compile(rf"(?<![\w.]){re.escape(name)}`?\s*(?:=|:|\|)\s*`?{NUMBER}(?![\w.])", re.I))
                 for name in names)


def text_faults(text, declarations=()):
    """Return policy instructions with a literal value; command pointers contain no such value."""
    faults = []
    declared = _declaration_patterns(tuple(declarations))
    for line_no, line in enumerate(text.splitlines(), 1):
        # An explicit measured/historical quotation is evidence, never a current instruction.
        if re.match(r"\s*>|\s*(?:MEASURED|Historical|Recorded value):", line):
            continue
        if "control_settings.py settings" in line:
            faults.append((line_no, "invalid settings command; use ./pipe settings"))
        for subject, pattern in SUBJECTS:
            if re.search(pattern, line, re.I):
                faults.append((line_no, subject))
        for name, pattern in declared:
            if pattern.search(line):
                faults.append((line_no, name))
    return faults


def source_faults(text, names):
    tree = ast.parse(text)
    faults = []
    for node in tree.body:
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for target in targets:
                if isinstance(target, ast.Name) and target.id in names:
                    # Even a module-level setting call freezes a value between dispatcher launches.
                    faults.append((node.lineno, target.id))
    return faults


def config_faults(name, data, declarations):
    faults = []
    if name == "list_dispatch.json":
        for key, row in data.get("kind_bundles", {}).items():
            if isinstance(row, dict) and "value" in row:
                faults.append("ticket_lane.kind_bundles." + key)
        if "alarm_load_per_core" in data:
            faults.append("ticket_lane.alarm_load_per_core")
        for key in ("gemini_max_live", "gemini_desktop_max_live", "gemini_guardian_max_live"):
            if key in data.get("codex_lane", {}):
                faults.append("ticket_lane." + key)
    elif name == "dispatcher_schedule.json":
        bench = data.get("seat_restart", {}).get("seats", {}).get("BENCH", {})
        for key in ("backstop_quiet_tokens", "backstop_quiet_idle_s"):
            if key in bench:
                faults.append("role_schedule.seat_restart.bench." + key)
    elif name == "testing_policy.json":
        for key, row in data.get("params", {}).items():
            if "testing." + key in declarations and "value" in row:
                faults.append("testing." + key)
    return faults


def check(root=ROOT, *, guiding=None, configs=True):
    import control_settings as S
    root = Path(root)
    faults = []
    paths = sorted((root / "src/RimMandrake/rimflow/roles").rglob("*.md"))
    if CHECK_GUIDING_DOCUMENTS if guiding is None else guiding:
        paths += [root / rel for rel in GUIDING_DOCUMENTS]
    for path in paths:
        for line, subject in text_faults(path.read_text(), S.DECLARATIONS):
            faults.append(f"{path.relative_to(root)}:{line}: {subject}: point at ./pipe settings")
    for name, constants in CONSTANTS.items():
        path = root / "src/RimMandrake/rimflow" / name
        text = path.read_text()
        for line, subject in source_faults(text, constants):
            faults.append(f"{path.relative_to(root)}:{line}: {subject}: read the store at the decision")
        # Python string constants carry generated briefs. Comments and measured code metadata do not.
        for node in ast.walk(ast.parse(text)):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                # Only actual instruction strings: a docstring is versioned implementation documentation.
                if "You are " in node.value or "- A full context" in node.value:
                    for line, subject in text_faults(node.value, S.DECLARATIONS):
                        faults.append(f"{path.relative_to(root)}:{node.lineno + line - 1}: {subject}")
    path = root / "src/RimMandrake/rimflow/report_cards.py"
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            for line, subject in text_faults(node.value, S.DECLARATIONS):
                faults.append(f"{path.relative_to(root)}:{node.lineno}: {subject}")
    path = root / "src/RimMandrake/rimflow/modledger.json"
    data = json.loads(path.read_text())
    for key in ("holder_context_ceiling_tokens", "packet_budget_tokens", "lease_idle_minutes"):
        if key in data:
            faults.append(f"{path.relative_to(root)}: {key}: remove the retired numeric source")
    # The publish invocation inspects real source files. Behaviour tests inspect explicit config fixtures.
    for name in (("list_dispatch.json", "dispatcher_schedule.json", "testing_policy.json") if configs else ()):
        path = root / "src/RimMandrake/rimflow" / name
        if not path.is_file():
            faults.append(f"{path.relative_to(root)}: missing settings source")
            continue
        for subject in config_faults(name, json.loads(path.read_text()), S.DECLARATIONS):
            faults.append(f"{path.relative_to(root)}: {subject}: remove the retired numeric source")
    return faults


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--guiding", action="store_true", default=None)
    ap.add_argument("--root", type=Path, default=ROOT)
    args = ap.parse_args(argv)
    faults = check(args.root, guiding=args.guiding)
    for fault in faults:
        print("FAIL " + fault)
    if not faults:
        print("PASS brief_numbers_have_one_home")
    return int(bool(faults))


if __name__ == "__main__":
    raise SystemExit(main())
