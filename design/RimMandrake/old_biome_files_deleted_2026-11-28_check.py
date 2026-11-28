#!/usr/bin/env python3
"""Check the deletion of the old biome design files (RIMMANDRAKE_DELETE_OLD_BIOME_DESIGN_FILES_HIS_CARD_SAYS_NOW).

    python3 design/RimMandrake/old_biome_files_deleted_2026-11-28_check.py [--list]

Reads the record page `design/RimMandrake/old_biome_files_deleted_2026-11-28.md` and checks three things:

  1. ABSENT+PINNED  each row of "## Deleted" is absent from the working tree, and present at the commit that the row names.
  2. NO LIVE REF    no live tracked file names a deleted path (its file name, alone or with any directory prefix).
                    Files of a record kind are not searched (RECORD_KINDS below; the brief's step 5 names closed items,
                    handoffs, history files and lessons). Two other classes are listed, not counted:
                      - item prose under infrastructure/state/items/ is written only through rimflow: it counts as
                        repaired when the item's ledger carries a note that names the record page;
                      - mod source under src/ (C#, defs, patches, mod scripts): a .cs edit needs a rebuild of a held
                        mod, and a def or script edit re-opens the checks that read it, so the record page lists these
                        files and they are repaired when the mod next changes them.
  3. PAGES KEPT     each choices page listed under "## Choices page hashes" is present with that sha256.

Exit 0: all three hold. Exit 1: one fails (each failure printed). Exit 2: could not look (no record page, git failed).
"""
import hashlib
import os
import re
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
RECORD = "design/RimMandrake/old_biome_files_deleted_2026-11-28.md"
MARK = "old_biome_files_deleted_2026-11-28"

# Record kinds: kept as written, never repointed. A path here was true when it was written.
RECORD_KINDS = [
    r"^infrastructure/state/items/closed/", r"^infrastructure/state/handoffs/", r"^infrastructure/state/lessons/",
    r"^infrastructure/state/ledger/", r"^infrastructure/state/(rescued|delegated|art_rulings|code_review|art|art_eval)/",
    r"^conversations/", r"^Transient/", r"history", r"\.decisions\.json$", r"/fixtures/",
    r"^design/concepts/[^/]+/rewrite_choices\.md$",            # the choices pages: not edited (brief step 6)
    r"^design/concepts/[^/]+/old_text_carried_2026-11-28\.md$",  # the carries: they name their source
    r"^design/RimMandrake/old_biome_files_deleted_2026-11-28",   # this record and its check
    r"/version/previous/", r"/exam_runs/", r"/blind_challenge/", r"/record\.json$", r"/census\.json$",
    r"^design/concepts/[^/]+/cleanse/",                        # cleanse runs: the pipeline's record (the pages say so)
    r"^design/concepts/[^/]+/(log\.md|stage\d_[^/]*|edge_argument[^/]*|source_audit[^/]*|source_review\.json)$",
    r"^design/RimMandrake/designer_codex_2026-11-09/",          # a Designer run's record, his answers included
    r"^design/RimMandrake/hugethings_codex_2026-11-09/",
    r"^design/RimMandrake/mod_audit/",                         # an audit's records
    r"^design/RimMandrake/biome_recheck_",                     # the second reader's row checks
    r"^infrastructure/state/art/", r"^infrastructure/artpipe/_art_lists/",
    r"^design/Jawa/worldbuilding/review/round2/",              # a past art review round (a gated sheet: not re-edited)
]
ITEM_PROSE = r"^infrastructure/state/items/[^/]+\.md$"
MOD_SOURCE = r"^src/(?!RimMandrake/(Utils|rimflow)/)"


def git(*args):
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True)
    if r.returncode != 0:
        raise RuntimeError("git %s: %s" % (" ".join(args), r.stderr.decode(errors="replace").strip()))
    return r.stdout


def table(text, heading):
    m = re.search(r"^## " + re.escape(heading) + r"\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    if not m:
        return None
    rows = []
    for line in m.group(1).splitlines():
        if line.startswith("|") and not line.startswith("|---"):
            cells = [c.strip().strip("`") for c in line.strip("|").split("|")]
            rows.append(cells)
    return rows[1:]  # drop the header row


def main():
    listing = "--list" in sys.argv
    try:
        text = open(os.path.join(ROOT, RECORD), encoding="utf-8").read()
    except OSError as e:
        print("COULD NOT LOOK: no record page (%s)" % e)
        return 2
    deleted = table(text, "Deleted")
    hashes = table(text, "Choices page hashes, measured before the deletion")
    if not deleted or not hashes:
        print("COULD NOT LOOK: the record page has no Deleted table or no hash table")
        return 2
    fails = []
    # 1. absent from the tree, present at the named commit
    for _biome, path, commit, _page in deleted:
        if os.path.exists(os.path.join(ROOT, path)):
            fails.append("1 PRESENT in the tree: " + path)
        try:
            git("cat-file", "-e", "%s:%s" % (commit, path))
        except RuntimeError:
            fails.append("1 NOT AT its commit %s: %s" % (commit[:10], path))
    # 2. no live reference
    names = sorted({os.path.basename(p) for _b, p, _c, _g in deleted}, key=len, reverse=True)
    rx = re.compile(r"(?<![\w.-])(" + "|".join(re.escape(n) for n in names) + r")(?![\w-])")
    try:
        out = subprocess.run(["git", "grep", "-l", "-I", "-F", *sum((["-e", n] for n in names), [])],
                             cwd=ROOT, capture_output=True)
        if out.returncode not in (0, 1):
            raise RuntimeError(out.stderr.decode(errors="replace"))
        files = out.stdout.decode().split()
    except RuntimeError as e:
        print("COULD NOT LOOK: git grep failed (%s)" % e)
        return 2
    notes = None
    live, items, mods = [], [], []
    for f in files:
        if any(re.search(k, f) for k in RECORD_KINDS):
            continue
        try:
            body = open(os.path.join(ROOT, f), encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        # A line that names the record page pins the path to its commit: it is not a dead reference.
        if not any(rx.search(line) and MARK not in line for line in body.splitlines()):
            continue
        if re.search(ITEM_PROSE, f):
            if notes is None:
                notes = ""
                evdir = os.path.join(ROOT, "infrastructure/state/ledger/events")
                for fn in os.listdir(evdir):
                    if fn.endswith(".jsonl"):
                        for line in open(os.path.join(evdir, fn), encoding="utf-8", errors="replace"):
                            if MARK in line:
                                notes += line
            item = os.path.basename(f)[:-3]
            if '"%s"' % item not in notes:
                fails.append("2 ITEM without a repair note: " + f)
            items.append(f)
        elif re.search(MOD_SOURCE, f):
            mods.append(f)
        else:
            fails.append("2 LIVE file names a deleted path: " + f)
            live.append(f)
    # 3. choices pages unchanged
    for path, digest in hashes:
        try:
            now = hashlib.sha256(open(os.path.join(ROOT, path), "rb").read()).hexdigest()
        except OSError:
            fails.append("3 MISSING choices page: " + path)
            continue
        if now != digest:
            fails.append("3 CHANGED choices page: " + path)
    for f in fails:
        print("FAIL " + f)
    print("listed, not counted: %d item prose files (repaired by note), %d mod source files (repaired when the mod "
          "next changes them)" % (len(items), len(mods)))
    if listing:
        for f in mods:
            print("mod-source " + f)
    print("%s: %d deleted rows, %d live files naming a deleted path, %d choices pages"
          % ("FAIL" if fails else "PASS", len(deleted), len(live), len(hashes)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
