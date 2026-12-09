#!/usr/bin/env python3
"""Acceptance check for RIMMANDRAKE_RECONCILE_GUIDING_DOCUMENTS_ONE_HOME_PER_RULE.

Measures two things over the eight guiding documents:
1. Rules from docs/crystallize/2026-12-08-reconcile/overlaps.jsonl (outside pipeline:true rows
   and explicitly preserved no-newer-side clash rows) that still stand as full text in two or
   more guiding documents (over 200 at parent d47be91c51b, target 0).
2. Provenance markers in design/RimMandrake/standing_rulings.md (and the other seven guiding
   documents): prose ISO dates (target 0), Ledger: lines (target 0), owner heading tails (target 0),
   italic user-quote lines (target 0), plus raw map.md ISO date count split into prose vs live paths.

Usage:
    python3 docs/crystallize/2026-12-08-reconcile/check_reconcile.py [--ref <sha|WORKTREE>] [--base <sha>] [--verbose] [--selftest]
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

STOPWORDS = frozenset({
    "the", "and", "for", "with", "that", "this", "from", "not", "are", "its", "his",
    "her", "user", "file", "rule", "each", "one", "only", "when", "does", "all", "any",
    "into", "also", "that", "have", "has", "was", "were", "will", "can", "may", "must",
    "but", "than", "then", "they", "them", "their", "what", "which", "who", "how",
    "more", "other", "same", "such", "use", "uses", "used", "read", "reads", "write",
    "writes", "written", "line", "lines", "run", "runs", "work", "works", "mod", "mods",
    "check", "checks", "see", "full", "text", "page", "section", "doc", "docs",
})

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
    "for ",
)

sys.path.insert(0, HERE)
from check_clashes import RULED_ROWS  # noqa: E402  (same folder; one record of which clash rows are ruled)

# Overlap index (0-based in overlaps.jsonl) -> the no-newer-side clash row (1-based in clashes.jsonl,
# check_clashes.py NO_NEWER_SIDE_ROWS) whose two texts it carries. While that row is unruled both
# texts are preserved for the Conductor, so the overlap is exempt; once the row is ruled
# (check_clashes.py RULED_ROWS) the overlap is an ordinary rule and counts like any other.
PRESERVED_CLASH_OVERLAPS = {56: 25, 143: 24, 152: 26, 204: 48}

# The commit whose CLAUDE.md kept ruled clash rows 25 and 26 as full text (selftest plant).
STALE_EXEMPTION_REF = "69b00355072f"


def norm_words(text):
    return [w for w in re.findall(r"[a-z0-9_]+", text.lower()) if len(w) >= 3 and w not in STOPWORDS]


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


def read_doc(path, ref="WORKTREE"):
    if ref == "WORKTREE":
        with open(os.path.join(REPO, path), encoding="utf-8") as fh:
            return fh.read()
    return subprocess.check_output(["git", "-C", REPO, "show", f"{ref}:{path}"], text=True)


def extract_units(text, is_root=False):
    """Return list of (heading, unit_lines) where each unit is one bullet/sub-bullet/table-row/paragraph.

    Skips fenced code blocks in CLAUDE.md (CLI/folder cheat-sheet tables) and pointer lines.
    """
    units = []
    cur_head = "(top)"
    cur_unit = []
    in_fence = False

    def flush():
        nonlocal cur_unit
        if cur_unit:
            units.append((cur_head, cur_unit))
            cur_unit = []

    for ln in text.splitlines():
        s = ln.strip()
        if s.startswith("```"):
            flush()
            in_fence = not in_fence
            continue
        if in_fence and is_root:
            continue
        if ln.startswith("## ") or (is_root and ln.startswith("### ")):
            flush()
            cur_head = s
            continue
        if not s:
            flush()
            continue
        if is_pointer_line(ln, is_root=is_root):
            flush()
            continue
        # Start a new unit on EVERY bullet (including indented sub-bullets), numbered item, or table row
        if re.match(r"^\s*(?:[-*]|\d+\.)\s+", ln) or s.startswith("|"):
            flush()
            cur_unit = [ln]
        else:
            cur_unit.append(ln)
    flush()
    return units


def base_heading_map(lines, is_root=False):
    """Map 1-based line number -> heading string."""
    mp = {}
    head = "(top)"
    for idx, ln in enumerate(lines, 1):
        if ln.startswith("## ") or (is_root and ln.startswith("### ")):
            head = ln.strip()
        mp[idx] = head
    return mp


def split_base_chunks(base_lines, lnos, is_root=False):
    """Group non-pointer base home lines into per-bullet (heading, lines) chunks."""
    hmap = base_heading_map(base_lines, is_root=is_root)
    chunks = []
    cur = []
    cur_head = "(top)"
    prev_lno = None
    for lno in sorted(set(lnos)):
        if not (1 <= lno <= len(base_lines)):
            continue
        bl = base_lines[lno - 1]
        if is_pointer_line(bl, is_root=is_root):
            if cur:
                chunks.append((cur_head, cur))
                cur = []
            prev_lno = None
            continue
        is_new_bullet = bool(re.match(r"^\s*(?:[-*]|\d+\.)\s+", bl) or bl.strip().startswith("|"))
        if cur and (is_new_bullet or (prev_lno is not None and lno - prev_lno > 2) or hmap[lno] != cur_head):
            chunks.append((cur_head, cur))
            cur = [bl]
            cur_head = hmap[lno]
        else:
            if not cur:
                cur_head = hmap[lno]
            cur.append(bl)
        prev_lno = lno
    if cur:
        chunks.append((cur_head, cur))
    return chunks


# Untouched pipeline:pending sections in CLAUDE.md and standing_rulings.md
# (owned by RIMMANDRAKE_APPLY_FIVE_PIPELINE_RULINGS_FOURTEEN_DOC_CLASHES)
PIPELINE_CLAUDE_HEADS = frozenset({
    "### A fast add takes one small idea of the user's to the game",
    "### Each mod version gets one blind round, on new tests only",
    "### A stage is a report card; a run does not end for a stage",
    "### A small change can land after an offline check",
    "### The test is built with the item; the live tests come last",
    "### A fresh judge may judge beside the live game",
})

PIPELINE_SR_HEADS = frozenset({
    "## A fast add takes one small idea of his to the game",
    "## One blind round per mod version, new tests only",
    "## A fresh judge beside the live game",
    "## A stage is a report card; one run completes the cards; judges are started beside it",
    "## A small change can land after an offline check",
    "## The test is built with the item; the live tests come last",
})


def rule_present_in_doc(
    base_chunks, cur_units, rule_desc_tokens, fn="", skip_pipeline_sections=False
):
    """Return list of matched unit token sets when the substantive full text of any on-topic
    base chunk still stands in a unit of cur_units, else empty list."""
    is_root = (fn == "CLAUDE.md")
    is_sr = (fn == "design/RimMandrake/standing_rulings.md")
    matched_units = []
    for bhead, chunk in base_chunks:
        cleaned = [l for l in chunk if len(norm_words(l)) >= 3]
        if not cleaned:
            continue
        rule_tokens = set()
        for l in cleaned:
            rule_tokens.update(norm_words(l))
        if len(rule_tokens) < 4:
            continue
        # Ignore mis-anchored overlaps.jsonl lines that share zero content words with row["rule"]
        if rule_desc_tokens and not (rule_tokens & rule_desc_tokens):
            continue
        min_shared = 5 if len(rule_tokens) >= 6 else len(rule_tokens)
        for uhead, u_lines in cur_units:
            if skip_pipeline_sections:
                if is_root and uhead in PIPELINE_CLAUDE_HEADS:
                    continue
                if is_sr and uhead in PIPELINE_SR_HEADS:
                    continue
            u_tokens = set()
            for sl in u_lines:
                u_tokens.update(norm_words(sl))
            if not u_tokens:
                continue
            shared = len(rule_tokens & u_tokens)
            same_head = (uhead == bhead)
            # Same-heading unit matches at >=0.65; cross-heading match needs >=0.80 and >=6 tokens
            if same_head:
                if shared >= min_shared and (shared / len(rule_tokens)) >= 0.65:
                    matched_units.append(u_tokens)
                    break
            else:
                if shared >= max(6, min_shared) and (shared / len(rule_tokens)) >= 0.80:
                    matched_units.append(u_tokens)
                    break
    return matched_units


def has_cross_file_overlap(file_units_map):
    """True if at least one pair of matched units across two files genuinely overlaps
    (>=2 shared content tokens and >=20% containment of the shorter unit), separating true
    cross-file duplication from two disjoint halves of a bundled overlaps.jsonl row."""
    files = list(file_units_map.keys())
    for i in range(len(files)):
        for j in range(i + 1, len(files)):
            for u1 in file_units_map[files[i]]:
                for u2 in file_units_map[files[j]]:
                    sh = len(u1 & u2)
                    denom = min(len(u1), len(u2))
                    if sh >= 2 and denom > 0 and (sh / denom) >= 0.20:
                        return True
    return False


def check_overlaps(base_sha, ref="WORKTREE", texts_override=None, verbose=False):
    base_lines = {}
    cur_units = {}
    for fn in GUIDING:
        raw_base = read_doc(fn, ref=base_sha)
        base_lines[fn] = raw_base.splitlines()
        cur_text = texts_override[fn] if (texts_override and fn in texts_override) else read_doc(fn, ref=ref)
        cur_units[fn] = extract_units(cur_text, is_root=(fn == "CLAUDE.md"))

    ovs_path = os.path.join(HERE, "overlaps.jsonl")
    with open(ovs_path, encoding="utf-8") as fh:
        ovs = [json.loads(line) for line in fh if line.strip()]

    non_pipe_hits = []
    pipe_hits = []
    preserved_hits = []
    for idx, row in enumerate(ovs):
        if row.get("owner") == "fits none":
            continue
        is_pipe = bool(row.get("pipeline"))
        by_file = {}
        for h in row["homes"]:
            fn, lno = h.rsplit(":", 1)
            by_file.setdefault(fn, []).append(int(lno))
        owner = row["owner"]
        rule_desc_tokens = set(norm_words(row.get("rule", "")))
        file_units = {}
        for fn, lnos in by_file.items():
            if fn not in base_lines:
                continue
            is_root = (fn == "CLAUDE.md")
            bchunks = split_base_chunks(base_lines[fn], lnos, is_root=is_root)
            munits = (
                rule_present_in_doc(
                    bchunks,
                    cur_units[fn],
                    rule_desc_tokens,
                    fn=fn,
                    skip_pipeline_sections=(not is_pipe and ref != base_sha),
                )
                if bchunks
                else []
            )
            if munits:
                file_units[fn] = munits
        files_full = list(file_units.keys())
        if len(files_full) >= 2 and has_cross_file_overlap(file_units):
            if row.get("pipeline"):
                pipe_hits.append((idx, row["rule"], owner, files_full))
            elif PRESERVED_CLASH_OVERLAPS.get(idx) is not None and PRESERVED_CLASH_OVERLAPS[idx] not in RULED_ROWS:
                preserved_hits.append((idx, row["rule"], owner, files_full))
            else:
                non_pipe_hits.append((idx, row["rule"], owner, files_full))
                if verbose:
                    print(f"  OVERLAP [{idx}] owner={owner} files={files_full} :: {row['rule']}")
    return non_pipe_hits, pipe_hits, preserved_hits, len(ovs)


def count_dates(path, ref="WORKTREE", text_override=None):
    text = text_override if text_override is not None else read_doc(path, ref=ref)
    raw = len(DATE_RAW_RX.findall(text))
    prose_dates = []
    live_path_dates = []
    for lno, ln in enumerate(text.splitlines(), 1):
        for m in DATE_RAW_RX.finditer(ln):
            start, end = m.start(), m.end()
            in_live_path = False
            for bm in BACKTICK_PATH_RX.finditer(ln):
                if bm.start() <= start and end <= bm.end():
                    tok = bm.group(0).strip("`").split()[0]
                    cand = tok.rstrip(".,;:")
                    if cand.startswith("~"):
                        full = os.path.expanduser(cand)
                    elif re.match(r"^[A-Za-z]:\\", cand):
                        full = "/mnt/" + cand[0].lower() + "/" + cand[3:].replace("\\", "/")
                    else:
                        full = os.path.join(REPO, cand)
                    # A path outside the repo (Windows drive, home-relative, absolute) names another
                    # machine's disk as often as this one's (D:\ClaudeWork on Archmagi is absent on
                    # SteveDesktop; ~/dev/Dispatch exists on Archmagi only): a date inside such a path
                    # is a file name, never provenance, so the verdict must not depend on the host.
                    outside_repo = bool(re.match(r"^[A-Za-z]:\\", cand)) or cand.startswith(("~", "/"))
                    if outside_repo or os.path.exists(full):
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


def evaluate(base_sha, ref="WORKTREE", texts_override=None, verbose=False):
    non_pipe, pipe, preserved, total_ovs = check_overlaps(
        base_sha, ref=ref, texts_override=texts_override, verbose=verbose
    )
    sr = count_dates(
        "design/RimMandrake/standing_rulings.md",
        ref=ref,
        text_override=(texts_override.get("design/RimMandrake/standing_rulings.md") if texts_override else None),
    )
    other_prose = {}
    for fn in GUIDING:
        if fn == "design/RimMandrake/standing_rulings.md":
            continue
        info = count_dates(fn, ref=ref, text_override=(texts_override.get(fn) if texts_override else None))
        if info["prose_dates"] or info["ledger_lines"] or info["owner_heads"] or info["italic_quotes"]:
            other_prose[fn] = info
    ok = (
        len(non_pipe) == 0
        and len(sr["prose_dates"]) == 0
        and sr["ledger_lines"] == 0
        and sr["owner_heads"] == 0
        and sr["italic_quotes"] == 0
        and not other_prose
    )
    return {
        "ok": ok,
        "non_pipe": non_pipe,
        "pipe": pipe,
        "preserved": preserved,
        "total_ovs": total_ovs,
        "sr": sr,
        "other_prose": other_prose,
    }


def run_selftest(base_sha):
    fails = []

    def chk(cond, msg):
        if cond:
            print(f"ok   {msg}")
        else:
            print(f"FAIL {msg}")
            fails.append(msg)

    base = evaluate(base_sha, ref=base_sha)
    chk(not base["ok"], f"baseline {base_sha} is RED")
    chk(len(base["non_pipe"]) >= 200, f"baseline {base_sha} has >=200 non-pipeline overlaps (got {len(base['non_pipe'])})")
    chk(base["sr"]["raw_dates"] == 205, f"baseline {base_sha} standing_rulings raw_dates == 205 (got {base['sr']['raw_dates']})")

    cur = evaluate(base_sha, ref="WORKTREE")
    chk(cur["ok"], f"WORKTREE is GREEN (non_pipe={len(cur['non_pipe'])}, prose_dates={len(cur['sr']['prose_dates'])})")

    # Plant a full-text duplicate of Every DLC is assumed back into CLAUDE.md
    cur_texts = {fn: read_doc(fn, ref="WORKTREE") for fn in GUIDING}
    mut_dup = dict(cur_texts)
    mut_dup["CLAUDE.md"] += (
        "\n### Every DLC is assumed (planted)\n"
        "- Every RimWorld DLC is always present: in design, in shipping and in every test mod list. "
        "Never build, test, guard or report anything for a game without a DLC.\n"
    )
    r_dup = evaluate(base_sha, ref="WORKTREE", texts_override=mut_dup)
    chk(not r_dup["ok"] and len(r_dup["non_pipe"]) >= 1, "planted full-text duplicate turns check RED")

    # Plant a prose date back into standing_rulings.md
    mut_date = dict(cur_texts)
    mut_date["design/RimMandrake/standing_rulings.md"] += "\n- Ruled on 2026-11-19 by card.\n"
    r_date = evaluate(base_sha, ref="WORKTREE", texts_override=mut_date)
    chk(not r_date["ok"] and len(r_date["sr"]["prose_dates"]) == 1, "planted prose date turns check RED")

    # Plant a Ledger: line back into standing_rulings.md
    mut_led = dict(cur_texts)
    mut_led["design/RimMandrake/standing_rulings.md"] += "\nLedger: RIMMANDRAKE_FAKE_ITEM\n"
    r_led = evaluate(base_sha, ref="WORKTREE", texts_override=mut_led)
    chk(not r_led["ok"] and r_led["sr"]["ledger_lines"] == 1, "planted Ledger: line turns check RED")

    # A date inside a backticked Windows-drive path is a file name on any host; a bare date beside it is not
    mut_win = dict(cur_texts)
    mut_win["design/RimMandrake/standing_rulings.md"] += (
        "\n- Its report is `Q:\\NoSuchHost\\run_2026-10-20\\a.json`.\n"
    )
    r_win = evaluate(base_sha, ref="WORKTREE", texts_override=mut_win)
    chk(r_win["ok"], "a date inside a Windows path on no local disk stays GREEN")
    mut_win["design/RimMandrake/standing_rulings.md"] += "\n- Ruled on 2026-11-19.\n"
    r_win2 = evaluate(base_sha, ref="WORKTREE", texts_override=mut_win)
    chk(not r_win2["ok"] and len(r_win2["sr"]["prose_dates"]) == 1, "a prose date beside a Windows path still turns check RED")

    # A home-relative or absolute path names a disk outside the repo, present on one host and absent on
    # another (`~/dev/Dispatch/...` exists on Archmagi only): a date inside it is a file name on any host.
    mut_home = dict(cur_texts)
    mut_home["design/RimMandrake/standing_rulings.md"] += (
        "\n- Its page is `~/no_such_dir_fresh_read/specs/2026-11-23-x/boundary.md` and its log is "
        "`/no_such_root_fresh_read/run_2026-10-21/a.log`.\n"
    )
    r_home = evaluate(base_sha, ref="WORKTREE", texts_override=mut_home)
    chk(r_home["ok"] and len(r_home["sr"]["live_path_dates"]) == len(cur["sr"]["live_path_dates"]) + 2,
        "dates inside a home or absolute path on no local disk stay GREEN")

    # A preserved clash overlap is exempt only while its clash row is unruled: the CLAUDE.md of 69b00355
    # kept the "code with no page" rule (overlap 56, clash row 25, ruled) as full text beside standing_rulings.md.
    ruled_ovs = sorted(i for i, r in PRESERVED_CLASH_OVERLAPS.items() if r in RULED_ROWS)
    mut_ruled = dict(cur_texts)
    mut_ruled["CLAUDE.md"] = read_doc("CLAUDE.md", ref=STALE_EXEMPTION_REF)
    r_ruled = evaluate(base_sha, ref="WORKTREE", texts_override=mut_ruled)
    hit = {h[0] for h in r_ruled["non_pipe"]}
    chk(56 in ruled_ovs and 56 in hit and not r_ruled["ok"],
        f"a ruled clash's overlap is not exempt (ruled overlaps {ruled_ovs}, counted {sorted(hit & set(ruled_ovs))})")

    print("SELFTEST:", "PASS" if not fails else f"FAIL ({len(fails)})")
    return 0 if not fails else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base", default=DEFAULT_BASE, help="parent SHA for baseline overlap lines")
    ap.add_argument("--ref", default="WORKTREE", help="git ref or WORKTREE (default)")
    ap.add_argument("--verbose", action="store_true", help="print every remaining overlap and prose date")
    ap.add_argument("--selftest", action="store_true", help="verify baseline RED, worktree GREEN, and planted faults")
    args = ap.parse_args(argv)

    if args.selftest:
        return run_selftest(args.base)

    res = evaluate(args.base, ref=args.ref, verbose=args.verbose)
    sr = res["sr"]
    print(f"ref: {args.ref}")
    print(f"overlaps (non-pipeline, 2+ files full text): {len(res['non_pipe'])} / {res['total_ovs'] - 20} (target 0)")
    n_unruled = sum(1 for r in PRESERVED_CLASH_OVERLAPS.values() if r not in RULED_ROWS)
    print(f"overlaps (preserved no-newer-side clashes):  {len(res['preserved'])} / {n_unruled} unruled")
    print(f"overlaps (pipeline:pending, left alone):     {len(res['pipe'])} / 20")
    print(
        f"standing_rulings.md provenance: raw_dates={sr['raw_dates']} "
        f"(prose_dates={len(sr['prose_dates'])}, live_path_dates={len(sr['live_path_dates'])}), "
        f"ledger_lines={sr['ledger_lines']}, owner_heads={sr['owner_heads']}, italic_quotes={sr['italic_quotes']}"
    )
    if args.verbose and sr["prose_dates"]:
        for lno, d, snippet in sr["prose_dates"][:30]:
            print(f"  SR_DATE L{lno}: {d} :: {snippet}")
    for fn, info in res["other_prose"].items():
        print(
            f"other provenance in {fn}: prose_dates={len(info['prose_dates'])}, "
            f"ledger={info['ledger_lines']}, owner_heads={info['owner_heads']}, italic_quotes={info['italic_quotes']}"
        )
    print("VERDICT:", "GREEN" if res["ok"] else "RED")
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
