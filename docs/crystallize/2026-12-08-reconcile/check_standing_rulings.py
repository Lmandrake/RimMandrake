#!/usr/bin/env python3
"""Acceptance check for RIMMANDRAKE_CULL_STANDING_RULINGS_STALE_DUPLICATE_DANGEROUS_OUT (Part 2 of 4).

Counts words (42,965 at 938563f487), ISO dates (205 raw / 118 prose at 938563f487),
Ledger: lines (78 at 938563f487), owner heading tails, user quotes, and deleted
STALE/DANGEROUS/DUPLICATE markers in `design/RimMandrake/standing_rulings.md`, and
checks that `docs/crystallize/2026-12-08-reconcile/standing_rulings_triage.md` covers
all 91 baseline sections with valid classes.

Usage:
    python3 docs/crystallize/2026-12-08-reconcile/check_standing_rulings.py [--ref <git-ref|WORKTREE>] [--verbose]
    python3 docs/crystallize/2026-12-08-reconcile/check_standing_rulings.py --selftest
"""
import argparse
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
SR_REL = "design/RimMandrake/standing_rulings.md"
TRIAGE_REL = "docs/crystallize/2026-12-08-reconcile/standing_rulings_triage.md"
BASELINE_REF = "938563f487"

DATE_RX = re.compile(r"20\d\d-\d\d-\d\d")
BACKTICK_RX = re.compile(r"`[^`\n]+`")
LEDGER_RX = re.compile(r"^\s*Ledger:\s*", re.MULTILINE)
OWNER_HEAD_RX = re.compile(r"^#{1,6}\s+.*\(owner\b", re.MULTILINE | re.IGNORECASE)
ITALIC_QUOTE_RX = re.compile(r'\*["“][^"”\n]{12,}["”]\*')
BLOCKQUOTE_USER_RX = re.compile(r'^>\s*\*?["“]', re.MULTILINE)
VALID_CLASSES = frozenset(("DUPLICATE", "STALE", "DANGEROUS", "LIVE", "CANNOT TELL"))

# Specific STALE, DANGEROUS, and DUPLICATE lines triaged for deletion.
FORBIDDEN_FRAGMENTS = [
    ("STALE: DETERMINISM_ASSESSMENT.md missing", "DETERMINISM_ASSESSMENT.md"),
    ("STALE: OracleHttpClient already rebuilt", "Whoever rebuilds `OracleHttpClient`"),
    ("STALE: judge_calibration.json missing", "infrastructure/state/judge_calibration.json"),
    ("STALE: item_exam.py missing", "item_exam.py"),
    ("STALE: 5 min write-now deadline (now 6000 s)", "5 min by default"),
    ("STALE: closed calibration item ID", "RIMMANDRAKE_CALIBRATE_JUDGE_STOP_RULES_WORDS_UNTIL_RUN"),
    ("STALE: hardcoded steven/system/lukas order", "burns steven first inside its window"),
    ("STALE: hardcoded 20 minutes OWNER hold", "takeable 20 minutes after"),
    ("STALE: hardcoded 20 minutes hold refusal", "Until the 20 minutes end"),
    ("STALE: hardcoded 20 minutes hold list", "OWNER bridge hold's 20 minutes"),
    ("STALE: hardcoded 20 minutes not-refused", "its 20 minutes after"),
    ("STALE: raid_pause.json named as switch", "The switch is\n      `src/RimMandrake/rimflow/raid_pause.json`"),
    ("STALE: only late findings get second reader", "today only late findings get a second reader"),
    ("DANGEROUS: two-look mod judge rule", "That rule is one full inspection, then one check of the repairs"),
    ("DANGEROUS: other four acts", "user's other four acts"),
    ("DANGEROUS: superseded early-look never-waits bullet", "The pipeline never waits for the look. No stage reads it."),
    ("DUPLICATE: full Biome mechanics points", "Six switches are named \"Enable outside this biome\""),
    ("DUPLICATE: full Known work direct-line body", "Card answers, 2026-12-05"),
    ("DUPLICATE: uncited Test Pilot stub", "## The Test Pilot is a permanent way of working"),
    ("DUPLICATE: uncited A test is as strict stub", "## A test is as strict as the harm it guards"),
    ("PROVENANCE: His words subsection", "### His words,"),
    ("PROVENANCE: only-copy note", "this is the only copy"),
]


def load_text(ref, rel, overrides=None):
    if overrides and rel in overrides:
        return overrides[rel]
    if ref == "WORKTREE":
        p = os.path.join(REPO, rel)
        return open(p, encoding="utf-8").read() if os.path.exists(p) else None
    r = subprocess.run(["git", "-C", REPO, "show", f"{ref}:{rel}"], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def is_live_path_date(line, start, end):
    for bm in BACKTICK_RX.finditer(line):
        if bm.start() <= start and end <= bm.end():
            tok = bm.group(0).strip("`").split()[0].rstrip(".,;:)")
            if os.path.exists(os.path.join(REPO, tok)) or tok.startswith("~/"):
                return True
            break
    return False


def check_triage(triage_text):
    if not triage_text:
        return False, "triage table missing", 0
    secs = set()
    rows = 0
    bad = []
    for i, ln in enumerate(triage_text.splitlines(), 1):
        if not ln.startswith("|") or ln.startswith("| #") or ln.startswith("|---"):
            continue
        parts = [p.strip() for p in ln.strip("|").split("|")]
        if len(parts) != 6:
            continue
        m = re.match(r"^(\d+)", parts[0])
        if not m:
            continue
        rows += 1
        secs.add(int(m.group(1)))
        if parts[3] not in VALID_CLASSES:
            bad.append(f"L{i}: invalid class {parts[3]!r}")
        if not parts[4]:
            bad.append(f"L{i}: missing evidence")
    missing = sorted(set(range(1, 92)) - secs)
    if missing:
        bad.append(f"missing baseline sections: {missing[:10]}")
    return (not bad and rows >= 91), ("; ".join(bad) if bad else f"{rows} rows covering {len(secs)}/91 sections"), rows


def evaluate(ref="WORKTREE", overrides=None, verbose=False):
    text = load_text(ref, SR_REL, overrides=overrides)
    if text is None:
        return {"ok": False, "error": f"{SR_REL} not found at {ref}"}
    triage_text = load_text(ref, TRIAGE_REL, overrides=overrides)
    triage_ok, triage_msg, triage_rows = check_triage(triage_text)

    words = len(text.split())
    lines = text.splitlines()
    raw_dates = 0
    prose_dates = []
    live_path_dates = []
    for lno, ln in enumerate(lines, 1):
        for m in DATE_RX.finditer(ln):
            raw_dates += 1
            if is_live_path_date(ln, m.start(), m.end()):
                live_path_dates.append((lno, m.group(0), ln.strip()[:90]))
            else:
                prose_dates.append((lno, m.group(0), ln.strip()[:90]))

    ledger_lines = [i for i, ln in enumerate(lines, 1) if LEDGER_RX.match(ln)]
    owner_heads = [i for i, ln in enumerate(lines, 1) if OWNER_HEAD_RX.match(ln)]
    italic_quotes = [(i, ln.strip()[:90]) for i, ln in enumerate(lines, 1) if ITALIC_QUOTE_RX.search(ln)]
    bq_quotes = [(i, ln.strip()[:90]) for i, ln in enumerate(lines, 1) if BLOCKQUOTE_USER_RX.match(ln)]

    flat = re.sub(r"\s+", " ", text)
    forbidden_hits = []
    for label, frag in FORBIDDEN_FRAGMENTS:
        if re.sub(r"\s+", " ", frag) in flat:
            forbidden_hits.append((label, frag))

    ok = (
        triage_ok
        and len(prose_dates) == 0
        and len(ledger_lines) == 0
        and len(owner_heads) == 0
        and len(italic_quotes) == 0
        and len(bq_quotes) == 0
        and len(forbidden_hits) == 0
    )
    if verbose:
        for lno, d, s in prose_dates[:20]:
            print(f"  PROSE_DATE L{lno}: {d} :: {s}")
        for lno in ledger_lines[:20]:
            print(f"  LEDGER L{lno}: {lines[lno - 1].strip()[:90]}")
        for lno in owner_heads:
            print(f"  OWNER_HEAD L{lno}: {lines[lno - 1].strip()[:90]}")
        for lno, s in (italic_quotes + bq_quotes)[:20]:
            print(f"  USER_QUOTE L{lno}: {s}")
        for label, _ in forbidden_hits:
            print(f"  FORBIDDEN: {label}")
    return {
        "ok": ok,
        "ref": ref,
        "words": words,
        "raw_dates": raw_dates,
        "prose_dates": len(prose_dates),
        "live_path_dates": len(live_path_dates),
        "ledger_lines": len(ledger_lines),
        "owner_heads": len(owner_heads),
        "user_quotes": len(italic_quotes) + len(bq_quotes),
        "forbidden_hits": len(forbidden_hits),
        "triage_ok": triage_ok,
        "triage_msg": triage_msg,
    }


def selftest():
    clean_sr = "# Standing rulings\n\n## Sample live rule\n\n- Do the thing (`design/specs/2026-11-13-maturation-pipeline.md`).\n- Scope: all runs.\n- Checked by: no check.\n- Root line: `CLAUDE.md` §Sample.\n"
    triage = "\n".join(f"| {i} | sec {i} | {i}-{i} | LIVE | verified | keep |" for i in range(1, 92))
    base = {SR_REL: clean_sr, TRIAGE_REL: triage}
    r0 = evaluate("WORKTREE", overrides=base)
    fails = []
    if not r0["ok"]:
        fails.append(f"clean fixture failed: {r0}")
    mutants = [
        ("prose date", {SR_REL: clean_sr + "\nRuled 2026-11-19.\n", TRIAGE_REL: triage}),
        ("Ledger line", {SR_REL: clean_sr + "\nLedger: ITEM_ONE\n", TRIAGE_REL: triage}),
        ("owner heading tail", {SR_REL: clean_sr + "\n## Rule (owner, 2026-10-25)\n", TRIAGE_REL: triage}),
        ("italic user quote", {SR_REL: clean_sr + '\n*"This is a user quote that must leave."*\n', TRIAGE_REL: triage}),
        ("blockquote user quote", {SR_REL: clean_sr + '\n> "This is a blockquoted user quote."\n', TRIAGE_REL: triage}),
        ("stale marker", {SR_REL: clean_sr + "\nSee `infrastructure/state/judge_calibration.json`.\n", TRIAGE_REL: triage}),
        ("dangerous marker", {SR_REL: clean_sr + "\nThe user's other four acts stay.\n", TRIAGE_REL: triage}),
        ("missing triage section", {SR_REL: clean_sr, TRIAGE_REL: "\n".join(f"| {i} | s | 1-1 | LIVE | e | k |" for i in range(1, 90))}),
    ]
    for name, ov in mutants:
        r = evaluate("WORKTREE", overrides=ov)
        if r["ok"]:
            fails.append(f"mutant not caught: {name}")
    if fails:
        print("FAIL check_standing_rulings --selftest:", "; ".join(fails))
        return 1
    print(f"PASS check_standing_rulings --selftest: clean fixture green, {len(mutants)}/{len(mutants)} planted faults caught")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ref", default="WORKTREE", help="git ref to inspect (or WORKTREE)")
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    r = evaluate(args.ref, verbose=args.verbose)
    if "error" in r:
        print("ERROR:", r["error"])
        return 2
    print(f"ref: {r['ref']}")
    print(f"words: {r['words']} (baseline {BASELINE_REF}: 42,965)")
    print(f"ISO dates: {r['raw_dates']} raw (prose={r['prose_dates']}, live_path={r['live_path_dates']}; baseline {BASELINE_REF}: 205 raw / 118 prose)")
    print(f"Ledger: lines: {r['ledger_lines']} (baseline {BASELINE_REF}: 78)")
    print(f"owner heading tails: {r['owner_heads']} | user quotes: {r['user_quotes']} | forbidden stale/dangerous/duplicate markers: {r['forbidden_hits']}")
    print(f"triage table: {'OK' if r['triage_ok'] else 'FAIL'} ({r['triage_msg']})")
    print("VERDICT:", "GREEN" if r["ok"] else "RED")
    return 0 if r["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
