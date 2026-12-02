#!/usr/bin/env python3
"""Programmatic scanner, coverage checker, and counter for the Ignition absorb census.

Usage:
    python3 design/specs/2026-12-01-ignition-absorb-census/census.py scan
    python3 design/specs/2026-12-01-ignition-absorb-census/census.py count
    python3 design/specs/2026-12-01-ignition-absorb-census/census.py coverage
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
TSV_PATH = HERE / "census.tsv"

KEYWORDS = [
    "smoke", "smog", "soot", "haze", "fume", "gas", "vapour", "vapor",
    "miasma", "spore cloud", "wind", "gale", "gust", "breeze", "storm",
    "draft", "draught", "updraft", "plume", "ash", "ember", "cinder",
    "fire", "burn", "ignite", "ignition", "flame", "blast wave", "shock",
    "whoosh", "choke", "cough", "suffocat", "breath", "lung", "mask",
    "vent", "geyser", "chimney", "steam", "scald", "spark", "smoulder",
    "smolder",
]

KEYWORD_RE = re.compile(
    r"(?i)\b(" + "|".join(re.escape(k) for k in KEYWORDS) + r")"
)

VALID_AREAS = {"code", "defs", "design"}
VALID_STATES = {
    "built and running",
    "built and off",
    "designed",
    "only promised in text",
}
VALID_KINDS = {"source", "transport", "harm", "look", "tool", "weather", "text"}
VALID_CLASSES = {"ABSORB", "DECLARE", "READS", "STAYS", "HIS", "PENDING"}

# Directories excluded from src/ mod scanning (tooling/tests/decompile/build output)
SRC_EXCLUDED_TOP = {
    "rimflow", "Utils", "bridgetools", "RimDefDump", "LoadTracer", "NullTexTrace",
}
SRC_EXCLUDED_SEGMENTS = {
    "obj", "bin", ".vs", "Tests", "Selftests", "selftests", "in_game",
}

# Design directories excluded (evidence/logs/walk records/this census itself)
DESIGN_EXCLUDED_PREFIXES = (
    "design/specs/2026-12-01-ignition-absorb-census/",
    "design/validation_walks/",
)


def is_in_scope_code(rel: str) -> bool:
    if not rel.endswith(".cs"):
        return False
    parts = rel.split("/")
    if len(parts) < 3 or parts[0] != "src":
        return False
    if parts[1] not in {"RimMandrake", "RimStarWars", "RimUtinni"}:
        return False
    if parts[1] == "RimMandrake" and parts[2] in SRC_EXCLUDED_TOP:
        return False
    if any(seg in SRC_EXCLUDED_SEGMENTS for seg in parts[3:]):
        return False
    return True


def is_in_scope_defs(rel: str) -> bool:
    if not rel.endswith(".xml"):
        return False
    parts = rel.split("/")
    if len(parts) < 3 or parts[0] != "src":
        return False
    if parts[1] not in {"RimMandrake", "RimStarWars", "RimUtinni"}:
        return False
    if parts[1] == "RimMandrake" and parts[2] in SRC_EXCLUDED_TOP:
        return False
    if parts[-1] in {"About.xml", "LoadFolders.xml"}:
        return False
    if any(seg in SRC_EXCLUDED_SEGMENTS for seg in parts[3:]):
        return False
    return True


def is_in_scope_design(rel: str) -> bool:
    if not (rel.endswith(".md") or rel.endswith(".txt")):
        return False
    if not rel.startswith("design/"):
        return False
    for pref in DESIGN_EXCLUDED_PREFIXES:
        if rel.startswith(pref):
            return False
    parts = rel.split("/")
    if "in_game" in parts or "evidence" in parts or "art" in parts:
        return False
    return True


def tracked_files() -> list[str]:
    out = subprocess.check_output(
        ["git", "ls-files"], cwd=REPO_ROOT, text=True
    )
    return [line.strip() for line in out.splitlines() if line.strip()]


def cmd_coverage() -> int:
    files = tracked_files()
    buckets = {"code": [], "defs": [], "design": []}
    for rel in files:
        if is_in_scope_code(rel):
            buckets["code"].append(rel)
        elif is_in_scope_defs(rel):
            buckets["defs"].append(rel)
        elif is_in_scope_design(rel):
            buckets["design"].append(rel)

    for name, items in buckets.items():
        missing = [r for r in items if not (REPO_ROOT / r).exists()]
        print(f"{name}: tracked={len(items)}, present={len(items) - len(missing)}, missing={len(missing)}")
        if missing:
            for m in missing[:10]:
                print(f"  MISSING: {m}")
    return 0


def cmd_scan(area_filter: str | None, out_json: str | None) -> int:
    files = tracked_files()
    buckets = {"code": [], "defs": [], "design": []}
    for rel in files:
        if is_in_scope_code(rel):
            buckets["code"].append(rel)
        elif is_in_scope_defs(rel):
            buckets["defs"].append(rel)
        elif is_in_scope_design(rel):
            buckets["design"].append(rel)

    results = {}
    for area in ("code", "defs", "design"):
        if area_filter and area != area_filter:
            continue
        file_hits = []
        total_line_hits = 0
        unreadable = 0
        for rel in buckets[area]:
            p = REPO_ROOT / rel
            if not p.exists():
                unreadable += 1
                continue
            try:
                text = p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                unreadable += 1
                continue
            matched_lines = []
            matched_kws = Counter()
            for lineno, line in enumerate(text.splitlines(), 1):
                found = KEYWORD_RE.findall(line)
                if found:
                    matched_lines.append((lineno, line.strip()[:160]))
                    for kw in found:
                        matched_kws[kw.lower()] += 1
            if matched_lines:
                total_line_hits += len(matched_lines)
                file_hits.append({
                    "path": rel,
                    "hit_lines": len(matched_lines),
                    "top_kws": dict(matched_kws.most_common(8)),
                    "sample": matched_lines[:3],
                })
        results[area] = {
            "files_tracked": len(buckets[area]),
            "files_unreadable": unreadable,
            "files_with_hits": len(file_hits),
            "total_line_hits": total_line_hits,
            "files": file_hits,
        }
        print(
            f"[{area}] tracked={len(buckets[area])} unreadable={unreadable} "
            f"files_with_hits={len(file_hits)} total_line_hits={total_line_hits}"
        )

    if out_json:
        Path(out_json).write_text(json.dumps(results, indent=2), encoding="utf-8")
    return 0


CONTRACT_RE = re.compile(r"\[([A-Za-z0-9_-]+)\]")


def cmd_count(strict: bool = False) -> int:
    if not TSV_PATH.exists():
        print("UNMEASURED: census.tsv not found", file=sys.stderr)
        return 2
    rows = []
    errors = []
    seen_ids = set()
    with TSV_PATH.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f, delimiter="\t")
        for idx, row in enumerate(reader, 2):
            rows.append(row)
            rid = (row.get("id") or "").strip()
            if not rid or rid in seen_ids:
                errors.append(f"line {idx}: bad or duplicate id '{rid}'")
            seen_ids.add(rid)
            if row.get("area") not in VALID_AREAS:
                errors.append(f"line {idx} ({rid}): invalid area '{row.get('area')}'")
            if row.get("state_today") not in VALID_STATES:
                errors.append(f"line {idx} ({rid}): invalid state_today '{row.get('state_today')}'")
            if row.get("kind") not in VALID_KINDS:
                errors.append(f"line {idx} ({rid}): invalid kind '{row.get('kind')}'")
            if row.get("class") not in VALID_CLASSES:
                errors.append(f"line {idx} ({rid}): invalid class '{row.get('class')}'")
            if strict and row.get("class") == "PENDING":
                errors.append(f"line {idx} ({rid}): class is still PENDING")
            where = (row.get("where") or "").strip()
            rel_path = where.split(":")[0]
            if not rel_path or not (REPO_ROOT / rel_path).exists():
                errors.append(f"line {idx} ({rid}): missing path '{rel_path}'")

    print(f"MEASURED total_rows={len(rows)} validation_errors={len(errors)}")
    if errors:
        for e in errors[:25]:
            print(f"  ERROR: {e}")

    by_area = Counter(r["area"] for r in rows)
    by_state = Counter(r["state_today"] for r in rows)
    by_kind = Counter(r["kind"] for r in rows)
    by_class = Counter(r["class"] for r in rows)
    by_mod = Counter(r["mod_or_biome"] for r in rows)

    print("\nBy area:")
    for k, v in sorted(by_area.items()):
        print(f"  {k}: {v}")
    print("\nBy state_today:")
    for k, v in sorted(by_state.items()):
        print(f"  {k}: {v}")
    print("\nBy kind:")
    for k, v in sorted(by_kind.items()):
        print(f"  {k}: {v}")
    print("\nBy class:")
    for k in ("ABSORB", "DECLARE", "READS", "STAYS", "HIS", "PENDING"):
        if by_class[k]:
            print(f"  {k}: {by_class[k]}")

    print("\nArea x Class:")
    classes_present = [c for c in ("ABSORB", "DECLARE", "READS", "STAYS", "HIS", "PENDING") if by_class[c]]
    print("  area    " + " ".join(f"{c:>8}" for c in classes_present) + "    TOTAL")
    for area in ("code", "defs", "design"):
        sub = Counter(r["class"] for r in rows if r["area"] == area)
        print(f"  {area:<7} " + " ".join(f"{sub[c]:>8}" for c in classes_present) + f" {by_area[area]:>8}")

    print("\nState x Class:")
    for st in ("built and running", "built and off", "designed", "only promised in text"):
        sub = Counter(r["class"] for r in rows if r["state_today"] == st)
        print(f"  {st:<22} " + " ".join(f"{sub[c]:>8}" for c in classes_present) + f" {by_state[st]:>8}")

    contract_rows: dict[str, list[str]] = defaultdict(list)
    untagged_dr = []
    for r in rows:
        if r["class"] in ("DECLARE", "READS"):
            tags = CONTRACT_RE.findall(r.get("contract_or_detail") or "")
            if not tags:
                untagged_dr.append(r["id"])
            for t in set(tags):
                contract_rows[t].append(r["id"])
    print("\nContracts across DECLARE + READS rows:")
    for c, rids in sorted(contract_rows.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        sample = ", ".join(rids[:8]) + (f" ... (+{len(rids) - 8})" if len(rids) > 8 else "")
        print(f"  {c}: {len(rids)} rows ({sample})")
    if untagged_dr:
        print(f"  UNTAGGED DECLARE/READS: {len(untagged_dr)} ({', '.join(untagged_dr[:15])})")

    his_groups: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        if r["class"] == "HIS":
            m = re.search(r"(HIS-\d+)", r.get("contract_or_detail") or "")
            key = m.group(1) if m else "HIS-OTHER"
            his_groups[key].append(r)
    print(f"\nHIS forks ({sum(len(v) for v in his_groups.values())} rows across {len(his_groups)} forks):")
    for k in sorted(his_groups):
        rids = [r["id"] for r in his_groups[k]]
        print(f"  {k}: {len(rids)} rows -> {', '.join(rids)}")

    ek_rows = [r for r in rows if r["mod_or_biome"] == "ExplosiveKnockback"]
    print(f"\nExplosiveKnockback rows ({len(ek_rows)}):")
    for r in ek_rows:
        print(f"  {r['id']} [{r['area']}] [{r['state_today']}] [{r['class']}] {r['where']} :: {r['contract_or_detail'][:100]}")

    print(f"\nUnique mods/biomes/areas: {len(by_mod)}")
    for k, v in by_mod.most_common():
        print(f"  {k}: {v}")

    return 1 if errors else 0


def main() -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("coverage")
    p_scan = sub.add_parser("scan")
    p_scan.add_argument("--area", choices=["code", "defs", "design"], default=None)
    p_scan.add_argument("--out", default=None)
    p_count = sub.add_parser("count")
    p_count.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    if args.cmd == "coverage":
        return cmd_coverage()
    if args.cmd == "scan":
        return cmd_scan(args.area, args.out)
    if args.cmd == "count":
        return cmd_count(strict=args.strict)
    return 64


if __name__ == "__main__":
    raise SystemExit(main())
