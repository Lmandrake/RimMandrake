#!/usr/bin/env python3
"""one_home.py: what a biome is, stands on its Truestore page and nowhere else, and no place takes another place's mark.

    python3 src/RimMandrake/Utils/one_home.py check                       the live tree (runs at ./publish)
    python3 src/RimMandrake/Utils/one_home.py concept <Mod> <folder>      a builder's concept folder (HanSolo harness/truestore_door.py)
                                                                          --marks-only: a copy of a concept with no reading record
    python3 src/RimMandrake/Utils/one_home.py read <Mod> <folder>         record that the concept was read against the page as it is now

Exit 0: green. 1: red, each finding with its repair. 2: could not look, with the cause.
Data: design/truestore/one_home.json (places, marks, live_beside). Page and promises:
design/specs/2026-12-28-one-home-for-a-biome/boundary.md; tests: selftest_one_home.py.
"""
import argparse
import datetime
import fnmatch
import hashlib
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import truestore  # noqa: E402
import truestore_page as TP  # noqa: E402

DATA = TP.PAGES + "/one_home.json"
RECORD = "TRUESTORE_READ.json"
# Under design/, but not design of the world: records of work, art references and the Truestore itself.
NOT_DESIGN = (TP.PAGES + "/", "design/specs/", "design/plans/", "design/validation_walks/", "design/shipped_texts/",
              "design/RimStarWars/canon_references/", "design/sound_archive/", "design/RimMandrake/mod_archive/")
# What a run of a mod's tests left and its tools read (saves, tables, logs): a record, not a page. Its .md files are judged.
RECORDS = re.compile(r"design/concepts/[^/]+/(version|look_cells)/.*(?<!\.md)$")
MEDIA = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tga", ".dds", ".psd", ".wav", ".ogg", ".mp3", ".mp4")
HIS_WORDS = re.compile(r"(?:^|/)his_words/|(?:^|/)(?:WORDS|ANSWERS)|_WORDS")
DENIES = re.compile(r"\b(not|no|never|none|nothing|without|nor|neither|cannot|isn't|free of|instead of|rather than)\b", re.I)
SENTENCE = re.compile(r"(?<=[.!?:;])[\"”*)]*\s+(?=[\"“*(]*[A-Z])")
# Pointer pages use a bare Read line or the link labels used by the live stubs.
BIOME_LINK = rf"`{re.escape(TP.PAGES)}/biome_[a-z_]+\.md`"
POINTER_LINE = re.compile(
    rf"Read (?:`?{re.escape(TP.PAGES)}/biome_[a-z_]+\.md`?)\."
    r"|# [^:]+(?:: [^:]+)*: (?:read the Truestore|this page only points)"
    rf"|- What is true of it: {BIOME_LINK}, and his own words in `{re.escape(TP.PAGES)}/his_words/biome_[a-z_]+\.md`\."
    r"|What is true of the four seas stands on these pages and nowhere else in the design tree:"
    rf"|{BIOME_LINK}(?:(?:, | and ){BIOME_LINK})*\."
    r"|-(?: Its code| Code): `src/RimMandrake/[\w/]+/`\.?"
    r"|- What its builder works from: `concepts/\w+/` in the HanSolo repo \(`~/hansolo`\)\."
    r"|- The builders' pages: HanSolo `concepts/\w+/` \(`VISION\.md`, `BARS\.md`\)"
    r"|- The design that stood here: `\./old-designs show design/concepts/\w+/design\.md`\."
    r" It is history: take no fact from it that the Truestore does not hold\."
    r"|- `TheChill_design\.md` stays beside this page, because `src/RimMandrake/TerminalBiomes/validation\.py` reads it"
    r"|- Old design pages: `\./old-designs find <word>`"
)
CLAUSE = re.compile(
    r"\s+(?:but|yet)\s+|,\s+and\s+|\s+and\s+(?=(?:no|never|the|there|it|they|we)\b)", re.I
)


class CouldNotLook(Exception):
    pass


def load(root):
    try:
        with open(os.path.join(root, DATA), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        raise CouldNotLook("%s cannot be read: %s" % (DATA, e)) from e


def read(path):
    try:
        with open(path, encoding="utf-8-sig") as f:
            return f.read()
    except (OSError, UnicodeDecodeError) as e:
        raise CouldNotLook("%s cannot be read: %s" % (path, e)) from e


def sentences(text):
    """-> [(line number of its paragraph, sentence)]. A wrapped paragraph or bullet is one text; a table row is one too."""
    out, block, start = [], [], 0

    def end():
        out.extend((start, s) for s in SENTENCE.split(" ".join(block)) if s.strip())
        block.clear()
    for n, line in enumerate(text.split("\n"), 1):
        s = line.strip()
        if block and (not s or re.match(r"([-*#|>]|\d+\.)\s?", s)):
            end()
        if s:
            start = start if block else n
            block.append(s)
    if block:
        end()
    return out


def wrong_marks(data, page, text):
    """-> [(line, sentence, mark)]: each sentence about the place of `page` that claims a mark of another place."""
    marks = [(m, re.compile(m["words"], re.I), re.compile("|".join(map(re.escape, data["places"][m["belongs_to"]]["names"])), re.I))
             for m in data["marks"] if page in m["not_in"]]
    out = []
    for n, s in sentences(text) if marks else []:
        plain = TP.POINTER.sub("", s)
        if re.search(r"\bOPEN\b", plain):
            continue
        clauses = [clause for clause in CLAUSE.split(plain) if not DENIES.search(clause)]
        out += [(n, plain.strip(), m) for m, words, owner in marks
                if not owner.search(plain) and any(words.search(clause) for clause in clauses)]
    return out


def mark_finding(where, n, s, mark, data):
    return "%s:%d claims %s, the mark of %s:\n    %s\n    the truth: %s (%s/%s)\n    REPAIR: say what is true there, or name %s in the sentence" % (
        where, n, mark["name"], data["places"][mark["belongs_to"]]["names"][0], s, mark["truth"], TP.PAGES, mark["page"],
        data["places"][mark["belongs_to"]]["names"][0])


def tracked(root):
    r = subprocess.run(["git", "-C", root, "ls-files", "-z", "design"], capture_output=True, text=True, timeout=120)     # budget: danger=a hung git holds a landing; longest=1s
    if r.returncode:
        raise CouldNotLook("git ls-files: " + r.stderr.strip())
    return [f for f in r.stdout.split("\0") if f and os.path.isfile(os.path.join(root, f)) and not f.lower().endswith(MEDIA)]


def check(root):
    """-> [finding] for the live tree."""
    data, found = load(root), []
    for m in data["marks"]:
        if m["truth"] not in read(os.path.join(root, TP.PAGES, m["page"])):
            found.append("%s: the mark `%s` rests on a sentence that %s/%s no longer holds: %s\n    REPAIR: read the page and correct the mark" % (
                DATA, m["name"], TP.PAGES, m["page"], m["truth"]))
    paths = {p: re.compile(v["paths"], re.I) for p, v in data["places"].items()}
    files, rows = tracked(root), data["live_beside"]
    used = set()
    for f in files:
        if f.startswith(NOT_DESIGN) or RECORDS.match(f) or HIS_WORDS.search(f):
            continue
        homes = [p for p, rx in paths.items() if rx.search(f[len("design/"):])]
        if not homes:
            continue
        row = next((r for r in rows if fnmatch.fnmatchcase(f, r["path"]) and r.get("why", "").strip()), None)
        if row is None:
            found.append("%s: a design file of a biome outside its one home\n    REPAIR: put each true fact on %s/%s, then remove the file; "
                         "a file that a program reads, or a build spec that is still to be built, gets a row with its reason in %s" % (
                             f, TP.PAGES, homes[0] + ".md", DATA))
            continue
        used.add(row["path"])
        if row["why"] == "pointer" and any(
            not POINTER_LINE.fullmatch(line.strip())
            for line in read(os.path.join(root, f)).splitlines() if line.strip()
        ):
            found.append("%s: this page only points at %s/%s.md, and it holds more\n    REPAIR: put each true fact on that page and cut it here" % (f, TP.PAGES, homes[0]))
        if f.endswith(".md"):
            text = read(os.path.join(root, f))
            found += [mark_finding(f, *hit, data) for p in homes for hit in wrong_marks(data, p, text)]
    found += ["%s: the row `%s` matches no file\n    REPAIR: remove the row" % (DATA, r["path"])
              for r in rows if r["path"] not in used and not any(fnmatch.fnmatchcase(f, r["path"]) for f in files)]
    found += ["%s: the biome page %s has no row in `places`\n    REPAIR: add its names and the words of its paths" % (DATA, os.path.basename(p))
              for p in TP.page_files(root) if os.path.basename(p).startswith("biome_") and os.path.basename(p)[:-3] not in data["places"]]
    for p in data["places"]:
        page = "%s/%s.md" % (TP.PAGES, p)
        found += [mark_finding(page, *hit, data) for hit in wrong_marks(data, p, read(os.path.join(root, page)))]
    for page in TP.page_files(root):
        for path in TP.parse(page)[0].values():
            if not path.startswith((TP.OLD, "/", "~")) and not TP.stands(root, path):
                found.append("%s cites %s, which is not in the live tree\n    REPAIR: python3 src/RimMandrake/Utils/truestore_page.py retire %s" % (
                    os.path.relpath(page, root), path, path))
    return found


def biome_pages(mod, root):
    pages = [os.path.basename(p) for p in truestore.pages_for(mod, root=root)]
    return [p for p in pages if p.startswith("biome_")]


def statements(root, page):
    """-> {hash: sentence} of the statements of a page that are not PROPOSED; a pointer that moved changes none."""
    try:
        rows = TP.parse(os.path.join(root, TP.PAGES, page))[1]
    except TP.CouldNotLook as e:
        raise CouldNotLook(str(e)) from e
    texts = [" ".join(TP.POINTER.sub("", s).split()) for _, s, _ in rows]
    return {hashlib.sha256(t.encode("utf-8")).hexdigest()[:12]: t for t in texts if not t.lstrip("*").startswith("PROPOSED")}


def concept(mod, folder, root):
    """-> (findings about marks, findings about the reading, {page: statements})."""
    data = load(root)
    if not os.path.isdir(folder):
        raise CouldNotLook("no concept folder %s" % folder)
    pages = biome_pages(mod, root)
    names = sorted(n for n in os.listdir(folder) if n.endswith(".md") and not HIS_WORDS.search(n)) if pages else []
    marks = []
    for n in names:
        text, hits = read(os.path.join(folder, n)), []
        for p in pages:
            hits.append(wrong_marks(data, p[:-3], text))
        # a concept of several places (TerminalBiomes) is red only for what none of them may claim
        marks += [mark_finding(n, *hit, data) for hit in hits[0] if all(any(h[0] == hit[0] and h[2] is hit[2] for h in other) for other in hits)]
    now = {p: statements(root, p) for p in pages}
    if not pages:
        return [], [], {}
    try:
        with open(os.path.join(folder, RECORD), encoding="utf-8") as f:
            then = json.load(f)["pages"]
    except FileNotFoundError:
        return marks, ["%s: no record that VISION.md and BARS.md were read against %s" % (mod, ", ".join(pages))], now
    except (OSError, ValueError, KeyError) as e:
        raise CouldNotLook("%s cannot be read: %s" % (RECORD, e)) from e
    late = []
    for p in pages:
        old = then.get(p, {})
        late += ["%s now says: %s" % (p, t) for h, t in now[p].items() if h not in old]
        late += ["%s no longer says: %s" % (p, t) for h, t in old.items() if h not in now[p]]
    return marks, late, now


def told(findings, head):
    print("RED: %s; the first: %s" % (head, findings[0].splitlines()[0]))
    for f in findings:
        print("- " + f)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("verb", choices=("check", "concept", "read"))
    ap.add_argument("mod", nargs="?")
    ap.add_argument("folder", nargs="?")
    ap.add_argument("--root", default=TP.REPO)
    ap.add_argument("--marks-only", action="store_true")
    a = ap.parse_args(argv)
    try:
        if a.verb == "check":
            found = check(a.root)
            if found:
                told(found, "%d finding(s): a biome has one home, its Truestore page, and keeps its own mark" % len(found))
                return 1
            print("HOLDS: each biome has one home, and no place claims another's mark")
            return 0
        if not (a.mod and a.folder):
            ap.error("%s needs <Mod> <folder>" % a.verb)
        marks, late, now = concept(a.mod, a.folder, a.root)
        late = [] if a.marks_only else late
        if not now:
            print("%s is about no biome: nothing to compare" % a.mod)
            return 0
        if marks:
            told(marks, "the concept of %s gives it another place's mark" % a.mod)
        if a.verb == "read":
            if marks:
                return 1
            with open(os.path.join(a.folder, RECORD), "w", encoding="utf-8") as f:
                json.dump({"read": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "pages": now}, f, indent=1, ensure_ascii=False)
                f.write("\n")
            print("recorded: %s was read against %s" % (a.mod, ", ".join(now)))
            return 0
        if late:
            told(late, "the concept of %s was not read against the Truestore as it is now" % a.mod)
            print("REPAIR: read VISION.md, BARS.md and the design pages in %s beside these lines, correct them, then run\n    python3 %s read %s %s" % (
                a.folder, os.path.join(HERE, "one_home.py"), a.mod, a.folder))
        if marks or late:
            return 1
        print("HOLDS: the concept of %s agrees with %s" % (a.mod, ", ".join(now)))
        return 0
    except (CouldNotLook, TP.CouldNotLook) as e:
        print("COULD NOT LOOK: %s" % e)
        return 2


if __name__ == "__main__":
    sys.exit(main())
