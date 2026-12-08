#!/usr/bin/env python3
"""Acceptance check for RIMMANDRAKE_RECONCILE_GUIDING_DOCUMENTS_ONE_HOME_PER_RULE.

Measures two things over the eight guiding documents:
1. Rules from docs/crystallize/2026-12-08-reconcile/overlaps.jsonl (outside pipeline:true rows)
   that still stand as full text in two or more guiding documents (over 200 at parent, target 0).
2. Provenance markers in design/RimMandrake/standing_rulings.md (and the other seven guiding
   documents): prose ISO dates (target 0), Ledger: lines (target 0), owner heading tails (target 0),
   italic user-quote lines (target 0), plus raw map.md ISO date count split into prose vs live paths.

Usage:
    python3 docs/crystallize/2026-12-08-reconcile/check_reconcile.py [--base <sha>] [--verbose]
"""
import argparse
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
DEFAULT_BASE = "d47be91c51b"

GUIDING = [
    "CLAUDE.md",
    "GUIDING_PRINCIPLES.md",
    "PURPOSE.md",
    "infrastructure/agents/CHARTER.md",
    "infrastructure/agents/Agent_Policy.md",
    "design/RimMandrake/standing_rulings.md",
    "design/RimMandrake/biome_rulings.md",
    "design/RimMandrake/delegation_policy.md",
]

DATE_RAW_RX = re.compile(r"20\d\d-\d\d-\d\d")
BACKTICK_PATH_RX = re.compile(r"`[^`\n]+`")
LEDGER_LINE_RX = re.compile(r"^\s*Ledger:\s*", re.MULTILINE)
OWNER_HEAD_RX = re.compile(r"^#{1,6}\s+.*\(owner\b", re.MULTILINE | re.IGNORECASE)
ITALIC_QUOTE_RX = re.compile(r'\*["“][^"”\n]{12,}["”]\*')

POINTER_CUES = (
    "full text:",
    "full rule:",
    "for this rule, read",
    "for the full",
    "see `",
    "read `",
    "read claude.md",
    "follow `",
    "detail:",
    "details:",
    "moved to",
    "lives in",
    "rules:",
    "policy:",
    "home:",
    "root line:",
    "pointer:",
)


def norm_words(text):
    return [w for w in re.findall(r"[a-z0-9_]+", text.lower()) if len(w) >= 3]


def is_pointer_line(line, is_root=False):
    s = line.strip()
    if not s or s.startswith("#") or re.fullmatch(r"[|\-: ]+", s):
        return True
    low = s.lower()
    has_ref = ("§" in s) or (".md" in low)
    if has_ref and any(cue in low for cue in POINTER_CUES) and len(s.split()) <= 55:
        return True
    if is_root and has_ref and len(s.split()) <= 55:
        return True
    return False


def line_present(base_line, cur_nonptr_lines):
    ws = set(norm_words(base_line))
    if len(ws) < 4:
        return False
    for cl in cur_nonptr_lines:
        cws = set(norm_words(cl))
        if not cws:
            continue
        if len(ws & cws) / len(ws) >= 0.65:
            return True
    return False


def check_overlaps(base_sha, verbose=False):
    base_lines = {}
    cur_nonptr = {}
    for fn in GUIDING:
        raw = subprocess.check_output(["git", "-C", REPO, "show", f"{base_sha}:{fn}"], text=True)
        base_lines[fn] = raw.splitlines()
        cur_text = open(os.path.join(REPO, fn), encoding="utf-8").read()
        is_root = (fn == "CLAUDE.md")
        cur_nonptr[fn] = [ln for ln in cur_text.splitlines() if not is_pointer_line(ln, is_root=is_root)]

    ovs_path = os.path.join(HERE, "overlaps.jsonl")
    with open(ovs_path, encoding="utf-8") as fh:
        ovs = [json.loads(line) for line in fh if line.strip()]

    non_pipe_hits = []
    pipe_hits = []
    for idx, row in enumerate(ovs):
        by_file = {}
        for h in row["homes"]:
            fn, lno = h.rsplit(":", 1)
            by_file.setdefault(fn, []).append(int(lno))
        owner = row["owner"]
        files_full = []
        for fn, lnos in by_file.items():
            if fn not in base_lines:
                continue
            is_root = (fn == "CLAUDE.md")
            matched = 0
            for lno in lnos:
                if 1 <= lno <= len(base_lines[fn]):
                    bl = base_lines[fn][lno - 1]
                    if not is_pointer_line(bl, is_root=is_root) and line_present(bl, cur_nonptr[fn]):
                        matched += 1
            if matched >= 1:
                files_full.append((fn, matched))
        if len(files_full) >= 2:
            if row.get("pipeline"):
                pipe_hits.append((idx, row["rule"], owner, files_full))
            else:
                non_pipe_hits.append((idx, row["rule"], owner, files_full))
                if verbose:
                    print(f"  OVERLAP [{idx}] owner={owner} files={files_full} :: {row['rule']}")
    return non_pipe_hits, pipe_hits, len(ovs)


def count_dates(path):
    text = open(os.path.join(REPO, path), encoding="utf-8").read()
    raw = len(DATE_RAW_RX.findall(text))
    prose_dates = []
    live_path_dates = []
    for lno, ln in enumerate(text.splitlines(), 1):
        for m in DATE_RAW_RX.finditer(ln):
            start, end = m.start(), m.end()
            # Check if inside a backticked path that exists on disk
            in_live_path = False
            for bm in BACKTICK_PATH_RX.finditer(ln):
                if bm.start() <= start and end <= bm.end():
                    tok = bm.group(0).strip("`").split()[0]
                    # Strip leading/trailing punctuation or section refs
                    cand = tok.rstrip(".,;:")
                    if cand.startswith("~"):
                        full = os.path.expanduser(cand)
                    elif re.match(r"^[A-Za-z]:\\", cand):
                        full = "/mnt/" + cand[0].lower() + "/" + cand[3:].replace("\\", "/")
                    else:
                        full = os.path.join(REPO, cand)
                    if os.path.exists(full):
                        in_live_path = True
                    break
            if in_live_path:
                live_path_dates.append((lno, m.group(0), ln.strip()[:100]))
            else:
                prose_dates.append((lno, m.group(0), ln.strip()[:100]))
    ledger = len(LEDGER_LINE_RX.findall(text))
    owner_heads = len(OWNER_HEAD_RX.findall(text))
    italic_quotes = len(ITALIC_QUOTE_RX.findall(text))
    return {
        "raw_dates": raw,
        "prose_dates": prose_dates,
        "live_path_dates": live_path_dates,
        "ledger_lines": ledger,
        "owner_heads": owner_heads,
        "italic_quotes": italic_quotes,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base", default=DEFAULT_BASE, help="parent SHA for baseline overlap lines")
    ap.add_argument("--verbose", action="store_true", help="print every remaining overlap and prose date")
    args = ap.parse_args(argv)

    non_pipe_hits, pipe_hits, total_ovs = check_overlaps(args.base, verbose=args.verbose)
    sr = count_dates("design/RimMandrake/standing_rulings.md")
    other_prose = {}
    for fn in GUIDING:
        if fn == "design/RimMandrake/standing_rulings.md":
            continue
        info = count_dates(fn)
        if info["prose_dates"] or info["ledger_lines"] or info["owner_heads"] or info["italic_quotes"]:
            other_prose[fn] = info

    print(f"overlaps (non-pipeline, 2+ files full text): {len(non_pipe_hits)} / {total_ovs - 20} (target 0)")
    print(f"overlaps (pipeline:pending, left alone):     {len(pipe_hits)} / 20")
    print(
        f"standing_rulings.md provenance: raw_dates={sr['raw_dates']} "
        f"(prose_dates={len(sr['prose_dates'])}, live_path_dates={len(sr['live_path_dates'])}), "
        f"ledger_lines={sr['ledger_lines']}, owner_heads={sr['owner_heads']}, italic_quotes={sr['italic_quotes']}"
    )
    if args.verbose and sr["prose_dates"]:
        for lno, d, snippet in sr["prose_dates"][:30]:
            print(f"  SR_DATE L{lno}: {d} :: {snippet}")
    for fn, info in other_prose.items():
        print(
            f"other provenance in {fn}: prose_dates={len(info['prose_dates'])}, "
            f"ledger={info['ledger_lines']}, owner_heads={info['owner_heads']}, italic_quotes={info['italic_quotes']}"
        )

    ok = (
        len(non_pipe_hits) == 0
        and len(sr["prose_dates"]) == 0
        and sr["ledger_lines"] == 0
        and sr["owner_heads"] == 0
        and sr["italic_quotes"] == 0
        and not other_prose
    )
    print("VERDICT:", "GREEN" if ok else "RED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
