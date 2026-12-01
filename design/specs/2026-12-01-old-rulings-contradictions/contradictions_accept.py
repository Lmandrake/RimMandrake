#!/usr/bin/env python3
"""Check the contradiction register and owner cards against this checkout."""

import argparse
from collections import Counter
from copy import deepcopy
import csv
from datetime import date
from functools import lru_cache
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
# The hunt records where the contradictions were found before they were resolved.
HUNT_REVISION = "2f249f81a13"
CENSUS = "design/specs/2026-11-30-old-rulings-census/rulings.csv"
WORLD = "design/Jawa/worldbuilding/ASHKARR_WORLD_DEFINITION.md"
FREEZE = "design/Jawa/worldbuilding/biomes/_freeze_rulings_2026-09-07.md"
CURRENT_FILES = {
    WORLD, "infrastructure/state/canon.yml", "design/RimMandrake/biome_rulings.md",
    "GUIDING_PRINCIPLES.md",
} | {
    path.relative_to(ROOT).as_posix()
    for pattern in ("design/Jawa/reconciled_lore/**/*.md", "design/concepts/*/design.md")
    for path in ROOT.glob(pattern)
}
SUBJECTS = (
    "art", "biome", "creature", "faction", "history and lore", "ship and campaign",
    "technology", "water", "world physics",
)
KINDS = ("a", "b", "c")
ACTIVE = {"CARRIED", "BARE", "SLEEPS"}
ANCHOR_FIELDS = ("file", "line", "date", "source", "revision", "words")
OUTCOME_FIELDS = (
    "later_owner_word", "a_world", "b_world", "changes_if_a", "changes_if_b", "recommendation",
)
HEADER = ["id", "kind", "subject"]
for side in ("a", "b", "evidence"):
    if side != "evidence":
        HEADER.append(f"{side}_census")
    HEADER.extend(f"{side}_{field}" for field in ANCHOR_FIELDS)
HEADER.extend(OUTCOME_FIELDS)
MISSING_BASIN_CASE = "Missing the basin contradiction with R2 and the Scald outflow."


@lru_cache(maxsize=None)
def source_lines(path, revision):
    relative = Path(path)
    if relative.is_absolute() or ".." in relative.parts or ":" in path:
        raise ValueError(f"expected a repo-relative source path, got {path!r}")
    if revision:
        if not re.fullmatch(r"[0-9a-f]{7,40}", revision):
            raise ValueError(f"invalid revision {revision!r}")
        result = subprocess.run(
            ["git", "show", f"{revision}:{path}"], cwd=ROOT, capture_output=True,
            text=True, encoding="utf-8", check=True,
        )
        return result.stdout.splitlines()
    return (ROOT / relative).read_text(encoding="utf-8").splitlines()


def check_anchor(row, side):
    anchor = {field: row[f"{side}_{field}"] for field in ANCHOR_FIELDS}
    if side == "evidence" and not any(anchor.values()):
        return []
    missing = [field for field, value in anchor.items() if field != "revision" and not value.strip()]
    if missing:
        return [f"{side.upper()} is incomplete ({', '.join(missing)})"]
    try:
        if date.fromisoformat(anchor["date"]).isoformat() != anchor["date"]:
            raise ValueError(f"expected YYYY-MM-DD, got {anchor['date']!r}")
        lines = source_lines(anchor["file"], anchor["revision"] or HUNT_REVISION)
        line = int(anchor["line"])
        if not 1 <= line <= len(lines):
            raise ValueError(f"line {line} is outside {anchor['file']}")
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        return [f"{side.upper()}: {error}"]
    words = anchor["words"]
    first, separator, rest = words.partition("\n")
    source = lines[line - 1]
    if separator:
        # A quote that starts inside a line must include the rest of that line
        # before continuing. Preserve markup, punctuation and indentation.
        following = "\n".join(lines[line:line + words.count("\n")])
        matches = bool(first) and source.endswith(first) and following.startswith(rest)
    else:
        matches = first in source
    if not matches:
        return [f"{side.upper()} quote is not at {anchor['file']}:{line}"]
    return []


def census_refs(value, census):
    refs = value.split()
    if not all(ref.isdecimal() and 1 <= int(ref) <= len(census) for ref in refs):
        raise ValueError(f"bad census reference {value!r}")
    return [census[int(ref) - 1] for ref in refs]


def check_classification(row, census):
    try:
        left = census_refs(row["a_census"], census)
        right = census_refs(row["b_census"], census)
    except ValueError as error:
        return [str(error)]
    kind = row["kind"]
    a_current = row["a_file"] in CURRENT_FILES and not row["a_revision"]
    b_current = row["b_file"] in CURRENT_FILES and not row["b_revision"]
    left_statuses = {ref["status"] for ref in left}
    right_statuses = {ref["status"] for ref in right}
    faults = []
    if left and left[0]["file"] != row["a_file"]:
        faults.append("side A's first census reference points to a different file")
    if right and right[0]["file"] != row["b_file"]:
        faults.append("side B's first census reference points to a different file")
    if kind == "a" and not (
        left_statuses and right_statuses
        and left_statuses <= ACTIVE and right_statuses <= ACTIVE
        and all(ref["subject"] == row["subject"] for ref in left + right)
        and not (set(row["a_census"].split()) & set(row["b_census"].split()))
    ):
        faults.append("kind (a) needs distinct active census rulings of the same subject on both sides")
    if kind == "b" and not (
        left_statuses and left_statuses <= ACTIVE and b_current
        and any(ref["subject"] == row["subject"] for ref in left)
    ):
        faults.append("kind (b) needs an active census ruling and a current text")
    if kind == "c" and not (
        a_current and left_statuses == {"REPLACED"} and right_statuses
        and right_statuses <= ACTIVE and row["later_owner_word"].startswith("B ")
        and any(ref["subject"] == row["subject"] for ref in left)
        and row["a_date"] < row["b_date"]
    ):
        faults.append("kind (c) needs current wording of a replaced ruling and its later owner ruling")
    return faults


def is_basin_case(row):
    return (
        row["kind"] == "c" and row["subject"] == "water"
        and row["a_file"] == WORLD and "140" in row["a_census"].split()
        and "RIVERS DO NOT CONNECT THE BASINS" in row["a_words"]
        and "peter out into salt flats" in row["a_words"]
        and row["a_date"] == "2026-08-19" and row["a_line"] == "289"
        and row["b_file"] == FREEZE and row["b_line"] == "46"
        and row["b_date"] == "2026-09-07"
        and "strike the absolute" in row["b_words"]
        and "the Miasma's rivers-reach-the-Grey-Sea" in row["b_words"]
        and row["evidence_file"] == WORLD and row["evidence_line"] == "242"
        and "five Scald rivers" in row["evidence_words"]
        and "flow OUT of the Scald" in row["evidence_words"]
    )


def check_page(rows, page):
    faults = []
    kinds = Counter(row["kind"] for row in rows)
    subjects = Counter(row["subject"] for row in rows)
    for label, count in [
        *((f"Kind ({kind})", kinds[kind]) for kind in KINDS),
        *((subject, subjects[subject]) for subject in SUBJECTS),
        ("Total", len(rows)),
    ]:
        matches = re.findall(rf"^\| {re.escape(label)} \| (\d+) \|$", page, re.MULTILINE)
        if matches != [str(count)]:
            faults.append(f"one_page.md: expected one count of {count} for {label}")
    cards = re.findall(r"^### (.+\?)\n\n((?:- .+\n){2,})\n\[(OR-\d{2})\]$", page, re.MULTILINE)
    if [card[2] for card in cards] != [row["id"] for row in rows]:
        faults.append("one_page.md: each register row needs one card in order with at least two answers")
    if any(re.search(r"\bOR-\d+\b", q + answers) for q, answers, _ in cards):
        faults.append("one_page.md: put card IDs after the answers")
    if "## What I could not read\n" not in page:
        faults.append("one_page.md: add the read limitations section")
    return faults


def check(rows, page, census):
    faults = []
    seen = set()
    for number, row in enumerate(rows, 2):
        row_faults = []
        if not re.fullmatch(r"OR-\d{2}", row["id"]) or row["id"] in seen:
            row_faults.append(f"invalid or duplicate ID {row['id']!r}")
        seen.add(row["id"])
        if row["kind"] not in KINDS or row["subject"] not in SUBJECTS:
            row_faults.append("unknown kind or out-of-scope subject")
        for side in ("a", "b", "evidence"):
            row_faults.extend(check_anchor(row, side))
        for field in OUTCOME_FIELDS:
            if not row[field].strip():
                row_faults.append(f"empty {field}")
        row_faults.extend(check_classification(row, census))
        faults.extend(f"CSV row {number}: {fault}" for fault in row_faults)
    if sum(is_basin_case(row) for row in rows) != 1:
        faults.append(MISSING_BASIN_CASE)
    faults.extend(check_page(rows, page))
    return faults


def selfcheck(rows, page, census):
    for label, mutate, expected in (
        (
            "invented quote",
            lambda trial: trial[0].update(a_words="Words absent from that source."),
            "A quote is not at",
        ),
        (
            "genuine quote at the wrong line",
            lambda trial: trial[0].update(a_line=str(int(trial[0]["a_line"]) + 1)),
            "A quote is not at",
        ),
        (
            "one-sided row",
            lambda trial: trial[0].update({f"b_{field}": "" for field in ANCHOR_FIELDS}),
            "B is incomplete",
        ),
        (
            "missing basin case",
            lambda trial: trial.__setitem__(slice(None), [row for row in trial if not is_basin_case(row)]),
            MISSING_BASIN_CASE,
        ),
    ):
        trial = deepcopy(rows)
        mutate(trial)
        if not any(expected in fault for fault in check(trial, page, census)):
            print(f"FAIL selfcheck: {label}")
            return False
        print(f"PASS selfcheck: {label}")
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selfcheck", action="store_true", help="also exercise the planted faults")
    args = parser.parse_args()
    try:
        census = list(csv.DictReader(source_lines(CENSUS, HUNT_REVISION)))
        with (HERE / "contradictions.csv").open(encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle, strict=True)
            if reader.fieldnames != HEADER:
                raise ValueError("unexpected contradictions.csv header")
            rows = list(reader)
        if any(None in row or None in row.values() for row in rows):
            raise ValueError("a contradictions.csv row has the wrong number of fields")
        page = (HERE / "one_page.md").read_text(encoding="utf-8")
    except (OSError, ValueError, csv.Error, subprocess.CalledProcessError) as error:
        print(f"COULD NOT CHECK: {error}")
        return 2
    faults = check(rows, page, census)
    if args.selfcheck and not faults and not selfcheck(rows, page, census):
        faults.append("selfcheck did not catch a planted fault")
    for fault in faults:
        print(f"FAIL: {fault}")
    status = "DOES NOT HOLD" if faults else "HOLDS"
    print(f"The contradiction register {status} ({len(rows)} cards, {len(faults)} faults).")
    return int(bool(faults))


if __name__ == "__main__":
    sys.exit(main())
