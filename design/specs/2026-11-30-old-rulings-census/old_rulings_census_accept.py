#!/usr/bin/env python3
"""old_rulings_census_accept.py - the outcome check of RIMMANDRAKE_CENSUS_OLD_RULINGS_EACH_CARRIED_TO_ITS_HOME.

The task is in infrastructure/state/items/RIMMANDRAKE_CENSUS_OLD_RULINGS_EACH_CARRIED_TO_ITS_HOME.md (section "## spec").
Read that section whole before you write a row. The name ends in _accept.py because the Codex lane takes only a ticket
whose check is a selftest or an acceptance script (codex_lane.py DEFAULT_RX).

It reads rulings.csv and one_page.md beside this file and exits 0 only when the census is whole:
  - rulings.csv has the header below and at least one row;
  - each row names a file that exists, a line in it, and words that the file holds at that line (the words may run on
    over the next lines; markdown marks and line breaks are ignored). A row whose note starts "Source <revision>. "
    reads its file at that git revision: the droid rows use the revision named in the droid file's redirect, and a
    REPLACED ruling whose words were later deleted from its file uses the last revision that held them;
  - each row has one status and one subject of the lists below; a CARRIED row names a home file that exists; a
    CONTRADICTED or REPLACED row says in its note what contradicts or replaces it;
  - each file that is a list of rulings (RULING_LISTS) has at least two rows;
  - the wind ruling R4 is a row, CARRIED, with the world definition as its home (a row whose answer is known);
  - one_page.md states "files in scope: N" and "files read: N", and N is the count of files in scope on this checkout.

Exit 0: the census holds. Exit 1: it does not, and each fault is printed. Exit 2: could not look (no repo, no git).
`--dir D` reads rulings.csv and one_page.md from D (the selfcheck uses it). `--selfcheck` exercises valid and invalid
censuses in a scratch folder and exits 0 only when the valid ones pass and every planted fault is caught.
"""
import argparse
import csv
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
HEADER = ["file", "line", "date", "words", "subject", "amends", "home", "home_place", "status", "note"]
STATUSES = {"CARRIED", "BARE", "CONTRADICTED", "REPLACED", "SLEEPS"}
SUBJECTS = {"world physics", "water", "biome", "creature", "faction", "history and lore", "ship and campaign",
            "technology", "art", "process"}
RULING_LISTS = [
    "design/Jawa/worldbuilding/biomes/_freeze_rulings_2026-09-07.md",
    "design/Jawa/droid_ruling.md",
    "design/Jawa/mods/mod_config_rulings.md",
    "design/Jawa/research_review/droid_and_saber_rulings.md",
    "design/RimMandrake/mod_audit/OWNER_RULINGS.md",
    "design/RimMandrake/world_remake_2026-10-19/13_owner_rulings_2026-10-19.md",
    "design/RimStarWars/canon_herd_lore/canon_herd_rulings.md",
]
WORLD_DEF = "design/Jawa/worldbuilding/ASHKARR_WORLD_DEFINITION.md"
R4_FILE = RULING_LISTS[0]
R4_WORDS = "inward radial at surface level"
DROID_ARCHIVE = ("design/Jawa/droid_ruling.md", "335f385a73")
SPAN = 12       # lines after the named line in which the words may end
MIN_WORDS = 20  # characters; a shorter quote matches too much
SOURCE_RX = re.compile(r"Source ([0-9a-f]{7,40})\. ")  # a note that names the revision its words are read at


def root():
    r = subprocess.run(["git", "-C", HERE, "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if r.returncode != 0:
        print("COULD NOT LOOK: not a git checkout: %s" % r.stderr.strip()[-200:])
        sys.exit(2)
    return r.stdout.strip()


def scope(top):
    r = subprocess.run(["git", "-C", top, "ls-files", "design/Jawa"], capture_output=True, text=True)
    if r.returncode != 0:
        print("COULD NOT LOOK: git ls-files failed: %s" % r.stderr.strip()[-200:])
        sys.exit(2)
    files = {f for f in r.stdout.splitlines() if f.endswith(".md")}
    files.update(f for f in RULING_LISTS if os.path.exists(os.path.join(top, f)))
    return files


def norm(s):
    return re.sub(r"\s+", " ", re.sub(r"[*_`>#|]", " ", s)).strip().lower()


def source_lines(top, path, revision):
    if revision:
        result = subprocess.run(["git", "-C", top, "show", "%s:%s" % (revision, path)],
                                capture_output=True, text=True, encoding="utf-8", errors="replace")
        if result.returncode != 0:
            raise OSError("could not read %s:%s" % (revision, path))
        return result.stdout.splitlines()
    with open(os.path.join(top, path), encoding="utf-8", errors="replace") as f:
        return f.read().splitlines()


def check(top, d):
    faults = []
    csv_path, page_path = os.path.join(d, "rulings.csv"), os.path.join(d, "one_page.md")
    if not os.path.exists(csv_path):
        return ["rulings.csv is absent in %s" % d]
    with open(csv_path, newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))
    if not rows or rows[0] != HEADER:
        return ["rulings.csv: the header must be exactly %s" % ",".join(HEADER)]
    body = rows[1:]
    if not body:
        faults.append("rulings.csv has no row")
    per_file, r4_ok, cache = {}, False, {}
    for n, row in enumerate(body, start=2):
        if len(row) != len(HEADER):
            faults.append("row %d: %d fields, not %d" % (n, len(row), len(HEADER)))
            continue
        r = dict(zip(HEADER, (x.strip() for x in row)))
        path = os.path.join(top, r["file"])
        if not os.path.isfile(path):
            faults.append("row %d: no such file: %s" % (n, r["file"]))
            continue
        m = SOURCE_RX.match(r["note"])
        revision = m.group(1) if m else None
        source = (r["file"], revision)
        if source not in cache:
            try:
                cache[source] = source_lines(top, *source)
            except OSError as error:
                faults.append("row %d: %s" % (n, error))
                continue
        lines = cache[source]
        if not r["line"].isdigit() or not (1 <= int(r["line"]) <= len(lines)):
            faults.append("row %d: line %r is not a line of %s" % (n, r["line"], r["file"]))
            continue
        words = norm(r["words"])
        if len(words) < MIN_WORDS:
            faults.append("row %d: the words are under %d characters" % (n, MIN_WORDS))
        elif words not in norm(" ".join(lines[int(r["line"]) - 1:int(r["line"]) - 1 + SPAN])):
            faults.append("row %d: %s line %s does not hold the words %r" % (n, r["file"], r["line"], r["words"][:60]))
        if r["status"] not in STATUSES:
            faults.append("row %d: status %r is not one of %s" % (n, r["status"], sorted(STATUSES)))
        if r["subject"] not in SUBJECTS:
            faults.append("row %d: subject %r is not one of %s" % (n, r["subject"], sorted(SUBJECTS)))
        if r["status"] == "CARRIED" and not os.path.isfile(os.path.join(top, r["home"])):
            faults.append("row %d: CARRIED, and its home is not a file: %r" % (n, r["home"]))
        if r["status"] in ("CONTRADICTED", "REPLACED") and not r["note"]:
            faults.append("row %d: %s, and the note does not say by what" % (n, r["status"]))
        per_file[r["file"]] = per_file.get(r["file"], 0) + 1
        if r["file"] == R4_FILE and R4_WORDS in words and r["status"] == "CARRIED" and r["home"] == WORLD_DEF:
            r4_ok = True
    for f in RULING_LISTS:
        if os.path.exists(os.path.join(top, f)) and per_file.get(f, 0) < 2:
            faults.append("%s is a list of rulings and has %d row(s), under 2" % (f, per_file.get(f, 0)))
    if not r4_ok:
        faults.append("the wind ruling R4 (%s, words %r) is not a CARRIED row with home %s" % (R4_FILE, R4_WORDS, WORLD_DEF))
    want = len(scope(top))
    if not os.path.exists(page_path):
        faults.append("one_page.md is absent in %s" % d)
    else:
        page = open(page_path, encoding="utf-8").read()
        for key in ("files in scope", "files read"):
            m = re.search(r"%s:\s*\**\s*(\d+)" % key, page, re.I)
            if not m:
                faults.append("one_page.md does not state '%s: N'" % key)
            elif int(m.group(1)) != want:
                faults.append("one_page.md: %s is %s, and this checkout has %d files in scope" % (key, m.group(1), want))
    return faults


def selfcheck(top):
    with open(os.path.join(top, R4_FILE), encoding="utf-8") as f:
        lines = f.read().splitlines()
    r4_line = next(i for i, l in enumerate(lines, start=1) if "inward radial at surface" in l.lower())

    def first(path):    # two real (line, words) pairs of a file: its first two lines of 30+ characters
        with open(os.path.join(top, path), encoding="utf-8", errors="replace") as f:
            ls = f.read().splitlines()
        return [(i, l) for i, l in enumerate(ls, start=1) if len(norm(l)) >= 30][:2]

    good = [[R4_FILE, str(r4_line), "2026-09-07", lines[r4_line - 1], "world physics", "", WORLD_DEF, "2c", "CARRIED", ""]]
    for f in RULING_LISTS:
        if os.path.exists(os.path.join(top, f)):
            for i, l in first(f):
                good.append([f, str(i), "", l, "process", "", "", "", "BARE", ""])
    n = len(scope(top))
    page = "files in scope: %d\nfiles read: %d\n" % (n, n)

    def run(rows, page_text):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "rulings.csv"), "w", newline="", encoding="utf-8") as f:
                csv.writer(f).writerows([HEADER] + rows)
            if page_text is not None:
                open(os.path.join(d, "one_page.md"), "w", encoding="utf-8").write(page_text)
            return check(top, d)

    cases = [("the good census passes", good, page, False)]
    droid, revision = DROID_ARCHIVE
    source_note = "Source %s. Archived ruling." % revision
    archived = [r for r in good if r[0] != droid] + [
        [droid, "32", "2026-08-13", "JDS droids are all seriously battle droids, and it's totally ok if they blow up when downed and cannot be captured by Jawa.",
         "technology", "", "", "", "BARE", source_note],
        [droid, "82", "2026-08-13", "KotOR droids are capturable and have lots of buildable upgrade parts.",
         "technology", "", "", "", "BARE", source_note],
    ]
    cases.append(("genuine rulings in the revision named by the droid stub pass", archived, page, False))
    bad_archive = [list(r) for r in archived]
    bad_archive[-1][3] = "words that even the archived file does not hold"
    cases.append(("a false quote in the archived droid list is caught", bad_archive, page, True))
    old_world = source_lines(top, WORLD_DEF, revision)
    old_line = next(i for i, l in enumerate(old_world, start=1) if len(norm(l)) >= 30)
    deleted = [WORLD_DEF, str(old_line), "", old_world[old_line - 1], "process", "", "", "", "REPLACED",
               "Source %s. Replaced later; the words left the file." % revision]
    cases.append(("words read at the revision a note names pass", good + [deleted], page, False))
    bad = [list(r) for r in deleted]; bad[9] = "Source 0000000000. Replaced later."
    cases.append(("a note naming a revision that git lacks is caught", good + [bad], page, True))
    bad = [list(r) for r in deleted]; bad[3] = "words that this revision of the file never held at all"
    cases.append(("a false quote at a named revision is caught", good + [bad], page, True))
    bad = [list(r) for r in good]; bad[1][3] = "words that this file does not hold at this line at all"
    cases.append(("words that the file does not hold are caught", bad, page, True))
    bad = [list(r) for r in good]; bad[1][8] = "FINE"
    cases.append(("a status outside the list is caught", bad, page, True))
    cases.append(("a census without the wind ruling is caught", good[1:], page, True))
    cases.append(("a wrong count of files read is caught", good, "files in scope: %d\nfiles read: %d\n" % (n, n - 1), True))
    bad = [list(r) for r in good]; bad[0][6] = "design/no_such_home.md"
    cases.append(("a CARRIED row with no home file is caught", bad, page, True))
    ok = True
    for name, rows, page_text, want_fault in cases:
        faults = run(rows, page_text)
        good_case = bool(faults) == want_fault
        ok = ok and good_case
        print("%s  %s%s" % ("ok  " if good_case else "FAIL", name, "" if good_case else ": " + "; ".join(faults[:3])))
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=HERE)
    ap.add_argument("--selfcheck", action="store_true")
    a = ap.parse_args()
    top = root()
    if a.selfcheck:
        return selfcheck(top)
    faults = check(top, a.dir)
    for x in faults[:60]:
        print("FAULT: " + x)
    if len(faults) > 60:
        print("... and %d more" % (len(faults) - 60))
    print("the census %s (%d fault(s))" % ("does not hold" if faults else "HOLDS", len(faults)))
    return 1 if faults else 0


if __name__ == "__main__":
    sys.exit(main())
