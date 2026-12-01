#!/usr/bin/env python3
"""contradictions_accept.py - the outcome check of RIMMANDRAKE_HUNT_OLD_RULING_CONTRADICTIONS_IN_CODEX_FOR_HIS_CARD.

The task and the column meanings are in brief.md beside this file. Read it before you write a row.

It reads contradictions.csv and one_page.md beside this file and exits 0 only when the hunt's result is whole:
  - contradictions.csv has the header below and at least one row;
  - each row has an id, a kind (a, b or c), a subject of the census but process, a unique rank, a question, at least
    two sides (a and b; c is optional), and for each side: its file, its line, its date (YYYY-MM-DD or "undated") and
    the words, word for word, that the file holds at that line (the words may run on over the next lines; markdown
    marks, quote marks and line breaks are ignored; an ellipsis splits the words into parts that must come in order).
    A side whose rev is set reads its file at that git revision;
  - a side that names a census line (the line of rulings.csv of the census, header = line 1) names a census row of the
    same file whose line is within SPAN lines of the side's line;
  - kind a: two or more sides are census rows, and none of them is REPLACED;
    kind b: one side is a census row that is CARRIED, BARE or SLEEPS, and one side is a text of today (TODAY_TEXTS),
    read at the working tree, that names no census line;
    kind c: one side is a REPLACED census row, and one side is a text of today, read at the working tree;
  - each side has "if it wins" (one sentence) and "texts that change" filled in; later names a side or "none";
    recommend names a side; why is filled in;
  - the known case is a row: world definition section 4 item 6 ("connect the basins"), against freeze ruling R2 and
    against section 4 item 2 ("flow out of the Scald");
  - one_page.md names each row id, states "Contradictions: N" with N the row count, and has the headings
    "## Count" and "## Could not read".

Exit 0: the result holds. Exit 1: it does not, and each fault is printed. Exit 2: could not look (no repo, no census).
`--dir D` reads the two files from D. `--selfcheck` runs the check on a good result and on planted faults in a scratch
folder, and exits 0 only when the good one passes and each planted fault is caught for its own reason.
"""
import argparse
import csv
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SIDES = ("a", "b", "c")
SIDE_FIELDS = ("file", "rev", "line", "date", "words", "census")
HEADER = (["id", "kind", "subject", "rank", "question"]
          + ["%s_%s" % (s, f) for s in SIDES for f in SIDE_FIELDS]
          + ["later"] + ["if_%s_wins" % s for s in SIDES] + ["change_if_%s" % s for s in SIDES]
          + ["recommend", "why"])
KINDS = {"a", "b", "c"}
SUBJECTS = {"world physics", "water", "biome", "creature", "faction", "history and lore", "ship and campaign",
            "technology", "art"}
CENSUS = "design/specs/2026-11-30-old-rulings-census/rulings.csv"
WORLD_DEF = "design/Jawa/worldbuilding/ASHKARR_WORLD_DEFINITION.md"
FREEZE = "design/Jawa/worldbuilding/biomes/_freeze_rulings_2026-09-07.md"
TODAY_FILES = {WORLD_DEF, "infrastructure/state/canon.yml", "design/RimMandrake/biome_rulings.md",
               "GUIDING_PRINCIPLES.md"}
TODAY_RX = re.compile(r"^(design/Jawa/reconciled_lore/[^/]+\.md|design/concepts/[^/]+/design\.md)$")
SPAN = 12        # lines after the named line in which the words may end; also the census line drift allowed
MIN_WORDS = 20   # characters; a shorter quote matches too much
DATE_RX = re.compile(r"^(\d{4}-\d{2}-\d{2}|undated)$")
ELLIPSIS_RX = re.compile(r"\s*(?:…|\.\.\.|\[…\]|\[\.\.\.\])\s*")


def is_today(path):
    return path in TODAY_FILES or bool(TODAY_RX.match(path))


def root():
    r = subprocess.run(["git", "-C", HERE, "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if r.returncode != 0:
        print("COULD NOT LOOK: not a git checkout: %s" % r.stderr.strip()[-200:])
        sys.exit(2)
    return r.stdout.strip()


def norm(s):
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    s = re.sub(r"[*_`>#|\"]", " ", s)
    return re.sub(r"\s+", " ", s).strip().lower()


def source_lines(top, path, rev, cache):
    key = (path, rev)
    if key not in cache:
        if rev:
            r = subprocess.run(["git", "-C", top, "show", "%s:%s" % (rev, path)],
                               capture_output=True, text=True, encoding="utf-8", errors="replace")
            cache[key] = r.stdout.splitlines() if r.returncode == 0 else None
        else:
            p = os.path.join(top, path)
            cache[key] = open(p, encoding="utf-8", errors="replace").read().splitlines() if os.path.isfile(p) else None
    return cache[key]


def holds(lines, line, words):
    """True when the words (in their ellipsis-split parts, in order) are at the line or run on from it."""
    window = norm(" ".join(lines[line - 1:line - 1 + SPAN]))
    pos = 0
    for part in [norm(p) for p in ELLIPSIS_RX.split(words)]:
        if not part:
            continue
        at = window.find(part, pos)
        if at < 0:
            return False
        pos = at + len(part)
    return True


def load_census(top):
    p = os.path.join(top, CENSUS)
    if not os.path.isfile(p):
        print("COULD NOT LOOK: the census %s is absent" % CENSUS)
        sys.exit(2)
    with open(p, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return {n: r for n, r in enumerate(rows, start=2)}


def check(top, d):
    faults, cache = [], {}
    census = load_census(top)
    csv_path, page_path = os.path.join(d, "contradictions.csv"), os.path.join(d, "one_page.md")
    if not os.path.exists(csv_path):
        return ["contradictions.csv is absent in %s" % d]
    with open(csv_path, newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))
    if not rows or rows[0] != HEADER:
        return ["contradictions.csv: the header must be exactly %s" % ",".join(HEADER)]
    body = rows[1:]
    if not body:
        faults.append("contradictions.csv has no row")
    ids, ranks, known = [], set(), False
    for n, row in enumerate(body, start=2):
        if len(row) != len(HEADER):
            faults.append("row %d: %d fields, not %d" % (n, len(row), len(HEADER)))
            continue
        r = dict(zip(HEADER, (x.strip() for x in row)))
        tag = "row %d (%s)" % (n, r["id"] or "no id")
        if not r["id"]:
            faults.append("%s: no id" % tag)
        elif r["id"] in ids:
            faults.append("%s: the id is used twice" % tag)
        ids.append(r["id"])
        if r["kind"] not in KINDS:
            faults.append("%s: kind %r is not a, b or c" % (tag, r["kind"]))
        if r["subject"] not in SUBJECTS:
            faults.append("%s: subject %r is not one of %s" % (tag, r["subject"], sorted(SUBJECTS)))
        if not r["rank"].isdigit() or r["rank"] in ranks:
            faults.append("%s: rank %r is not a number, or is used twice" % (tag, r["rank"]))
        ranks.add(r["rank"])
        if not r["question"]:
            faults.append("%s: no question" % tag)
        present, sides = [], {}
        for s in SIDES:
            v = {f: r["%s_%s" % (s, f)] for f in SIDE_FIELDS}
            if not any(v[f] for f in ("file", "line", "words")):
                if s in ("a", "b"):
                    faults.append("%s: side %s is empty; a contradiction has two sides or more" % (tag, s))
                continue
            present.append(s)
            sides[s] = v
            if not (v["file"] and v["line"] and v["words"]):
                faults.append("%s: side %s lacks its file, line or words" % (tag, s))
                continue
            lines = source_lines(top, v["file"], v["rev"], cache)
            if lines is None:
                faults.append("%s: side %s: cannot read %s%s" % (tag, s, v["file"], " at " + v["rev"] if v["rev"] else ""))
                continue
            if not v["line"].isdigit() or not 1 <= int(v["line"]) <= len(lines):
                faults.append("%s: side %s: line %r is not a line of %s" % (tag, s, v["line"], v["file"]))
                continue
            if len(norm(v["words"])) < MIN_WORDS:
                faults.append("%s: side %s: the words are under %d characters" % (tag, s, MIN_WORDS))
            elif not holds(lines, int(v["line"]), v["words"]):
                faults.append("%s: side %s: %s line %s does not hold the words %r"
                              % (tag, s, v["file"], v["line"], v["words"][:70]))
            if not DATE_RX.match(v["date"]):
                faults.append("%s: side %s: date %r is not YYYY-MM-DD or 'undated'" % (tag, s, v["date"]))
            v["status"] = None
            if v["census"]:
                c = census.get(int(v["census"])) if v["census"].isdigit() else None
                if c is None:
                    faults.append("%s: side %s: census line %r is not a row of the census" % (tag, s, v["census"]))
                elif c["file"] != v["file"] or abs(int(c["line"]) - int(v["line"])) > SPAN:
                    faults.append("%s: side %s: census line %s is %s:%s, not this side's %s:%s"
                                  % (tag, s, v["census"], c["file"], c["line"], v["file"], v["line"]))
                else:
                    v["status"] = c["status"]
            if not r["if_%s_wins" % s]:
                faults.append("%s: side %s has no 'if it wins' sentence" % (tag, s))
            if not r["change_if_%s" % s]:
                faults.append("%s: side %s does not name the texts that change if it wins" % (tag, s))
        statuses = [v.get("status") for v in sides.values()]
        today = [v for v in sides.values() if is_today(v["file"]) and not v["rev"]]
        if r["kind"] == "a":
            if len([x for x in statuses if x]) < 2 or "REPLACED" in statuses:
                faults.append("%s: kind a needs two census rows or more, none REPLACED (has %s)" % (tag, statuses))
        elif r["kind"] == "b":
            if not any(x in ("CARRIED", "BARE", "SLEEPS") for x in statuses):
                faults.append("%s: kind b needs a CARRIED, BARE or SLEEPS census row as a side" % tag)
            if not any(not v["census"] for v in today):
                faults.append("%s: kind b needs a text of today as a side, with no census line" % tag)
        elif r["kind"] == "c":
            if "REPLACED" not in statuses:
                faults.append("%s: kind c needs a REPLACED census row as a side" % tag)
            if not today:
                faults.append("%s: kind c needs a text of today as a side" % tag)
        if r["later"] not in present + ["none"]:
            faults.append("%s: later %r names no side present (or 'none')" % (tag, r["later"]))
        if r["recommend"] not in present:
            faults.append("%s: recommend %r names no side present" % (tag, r["recommend"]))
        if not r["why"]:
            faults.append("%s: no why" % tag)
        w = {s: (v["file"], norm(v["words"])) for s, v in sides.items()}
        if (any(f == WORLD_DEF and "connect the basins" in t for f, t in w.values())
                and any(f == FREEZE and ("rivers end where they end" in t or "strike the absolute" in t
                                         or "grey sea" in t) for f, t in w.values())
                and any(f == WORLD_DEF and "flow out of the scald" in t for f, t in w.values())):
            known = True
    if not known:
        faults.append("the known case is not a row: world definition section 4 item 6 ('connect the basins') against "
                      "freeze ruling R2 (%s) and section 4 item 2 ('flow OUT of the Scald')" % FREEZE)
    if not os.path.exists(page_path):
        faults.append("one_page.md is absent in %s" % d)
    else:
        page = open(page_path, encoding="utf-8").read()
        m = re.search(r"Contradictions:\s*\**\s*(\d+)", page)
        if not m or int(m.group(1)) != len(body):
            faults.append("one_page.md does not state 'Contradictions: %d'" % len(body))
        for h in ("## Count", "## Could not read"):
            if not re.search(r"^%s" % re.escape(h), page, re.M):
                faults.append("one_page.md has no heading %r" % h)
        for i in ids:
            if i and not re.search(r"(?<![\w-])%s(?![\w-])" % re.escape(i), page):
                faults.append("one_page.md does not name the row %s" % i)
    return faults


def selfcheck(top):
    census = load_census(top)
    wd = open(os.path.join(top, WORLD_DEF), encoding="utf-8").read().splitlines()
    fr = open(os.path.join(top, FREEZE), encoding="utf-8").read().splitlines()

    def find(lines, text):
        return next(i for i, l in enumerate(lines, start=1) if text in norm(l))

    def census_line(path, text):
        return str(next(n for n, c in census.items() if c["file"] == path and text in norm(c["words"])))

    i6, i2, r2 = find(wd, "connect the basins"), find(wd, "flow out of the scald"), find(fr, "strike the absolute")
    blank_c = [""] * len(SIDE_FIELDS)
    known = (["K1", "c", "water", "1", "Do the rivers connect the basins?"]
             + [WORLD_DEF, "", str(i6), "2026-08-19", "The rivers shouldn't connect the basins", census_line(WORLD_DEF, "connect the basins")]
             + [FREEZE, "", str(r2), "2026-09-07", 'strike the absolute "EVERY river dies in a sealed salt plain."', census_line(FREEZE, "strike the absolute")]
             + [WORLD_DEF, "", str(i2), "2026-09-07", "flow OUT of the Scald", ""]
             + ["b", "Rivers never join.", "Rivers end where they end.", "The Scald feeds rivers."]
             + ["the world definition", "the world definition", "the world definition", "b", "his later word"])
    carried = [(n, c) for n, c in census.items() if c["status"] == "CARRIED" and len(norm(c["words"])) >= MIN_WORDS
               and not c["note"].startswith("Source ")][:2]
    other = ["A1", "a", "biome", "2", "Which?"]
    for n, c in carried:
        other += [c["file"], "", c["line"], c["date"] or "undated", c["words"], str(n)]
    other += blank_c + ["none", "one", "two", ""] + ["x", "y", ""] + ["a", "why"]
    page = "Contradictions: 2\n\n## Count\n\nK1 A1\n\n## Could not read\n\nnone\n"

    def run(rows, page_text=page):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "contradictions.csv"), "w", newline="", encoding="utf-8") as f:
                csv.writer(f).writerows([HEADER] + rows)
            open(os.path.join(d, "one_page.md"), "w", encoding="utf-8").write(page_text)
            return check(top, d)

    def planted(field, value, row=0):
        rows = [list(known), list(other)]
        rows[row][HEADER.index(field)] = value
        return rows

    cases = [
        ("the good result passes", [known, other], page, None),
        ("a quote that is not at its file is caught", planted("b_words", "Rivers always reach the sea, said he."), page, "does not hold the words"),
        ("a quote at the wrong line is caught", planted("a_line", str(i6 + 60)), page, "does not hold the words"),
        ("a row with one side only is caught", [known, other[:HEADER.index("b_file")] + blank_c + other[HEADER.index("c_file"):]], page.replace("A1", "A1"), "side b is empty"),
        ("the known case missing is caught", [other], page.replace("Contradictions: 2", "Contradictions: 1"), "the known case is not a row"),
        ("a census line of another row is caught", planted("a_census", str(max(census)), row=1), page,
         "census line %d is" % max(census)),
        ("a kind a with a REPLACED side is caught", planted("kind", "a"), page, "kind a needs"),
        ("a bad date is caught", planted("a_date", "August"), page, "is not YYYY-MM-DD"),
        ("a page that skips a row is caught", [known, other], page.replace("K1 A1", "K1"), "does not name the row A1"),
    ]
    bad = 0
    for name, rows, page_text, want in cases:
        got = run(rows, page_text)
        ok = (not got) if want is None else any(want in g for g in got)
        print("%s  %s%s" % ("ok  " if ok else "FAIL", name, "" if ok else ": %s" % got[:3]))
        bad += not ok
    return bad


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dir", default=HERE)
    ap.add_argument("--selfcheck", action="store_true")
    a = ap.parse_args()
    top = root()
    if a.selfcheck:
        bad = selfcheck(top)
        print("SELFCHECK %s" % ("PASS" if not bad else "FAIL: %d case(s)" % bad))
        return 1 if bad else 0
    faults = check(top, a.dir)
    for f in faults:
        print("FAULT  " + f)
    print("HOLDS" if not faults else "DOES NOT HOLD: %d fault(s)" % len(faults))
    return 1 if faults else 0


if __name__ == "__main__":
    sys.exit(main())
