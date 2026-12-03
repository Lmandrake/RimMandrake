#!/usr/bin/env python3
"""Offline selftest of designer_stage.py's feed of his old BARE rulings into a Designer's packet: one test per promise
on design/specs/2026-12-03-designer-old-rulings-feed/boundary.md, each named after it.
Item: RIMMANDRAKE_FEED_DESIGNER_BARE_OLD_RULINGS_OF_ITS_SUBJECT.

    python3 src/RimMandrake/rimflow/selftest_designer_old_rulings.py                 every test; exit 0 PASS, 1 FAILED
    python3 src/RimMandrake/rimflow/selftest_designer_old_rulings.py --only t_x ...  those alone
"""
import csv
import io
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import designer_stage as DS  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
CENSUS = "design/specs/2026-11-30-old-rulings-census"
TMP = tempfile.mkdtemp(prefix="selftest_designer_old_rulings_")
FAILS = []
HEAD = "Old rulings of his that no design carries yet"

TWILIGHT = "design/Jawa/worldbuilding/biomes/the_twilight_deep_river_pass_2026-09-27.md"
FREEZE = "design/Jawa/worldbuilding/biomes/_freeze_rulings_2026-09-07.md"
# The census page's table "Bare rulings to read first" (one_page.md): each first reader and the rows it names. A link
# there gives the first line of a range (R5 "lines 125-130"); the row's own line is inside that range.
FIRST_READERS = {
    "FlowWorks": [(TWILIGHT, 391), (FREEZE, 547)],
    "Pyrelands": [(FREEZE, 177), (FREEZE, 126)],
    "Ignition": [(FREEZE, 267), (FREEZE, 296)],
}
COLS = ["file", "line", "date", "words", "subject", "amends", "home", "home_place", "status", "note"]


def check(ok, what, got=None):
    print("%s %s%s" % ("ok  " if ok else "FAIL", what, "" if ok or got is None else "  got: %r" % (got,)))
    if not ok:
        FAILS.append(what)


def write(rel, text):
    p = os.path.join(TMP, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)
    return p


def rows_csv(rows):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLS)
    w.writeheader()
    for r in rows:
        w.writerow(dict({c: "" for c in COLS}, **r))
    return buf.getvalue()


def row(line, words, status="BARE", amends="", f="design/Jawa/x.md", subject="water", note=""):
    return {"file": f, "line": str(line), "date": "2026-09-07", "words": words, "subject": subject, "amends": amends,
            "status": status, "note": note}


def fixture(rows, readers=None):
    shutil.rmtree(os.path.join(TMP, CENSUS), ignore_errors=True)
    write(CENSUS + "/rulings.csv", rows_csv(rows))
    if readers is not None:
        write(CENSUS + "/readers.json", json.dumps(readers))


def concept(name, record=None, tree=None):
    d = os.path.join(TMP, "design", "concepts", name)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d, exist_ok=True)
    if record is not None:
        write(os.path.relpath(os.path.join(d, "record.json"), TMP), json.dumps(record))
    if tree is not None:
        write(os.path.relpath(os.path.join(d, "tree.json"), TMP), json.dumps(tree))
    return d


def st(name, **kw):
    s = {"mod": name, "stage": 0, "item": "ITEM_" + name.upper()}
    s.update(kw)
    return s


def section(d, s, repo=TMP):
    return "\n".join(DS.old_rulings_section(repo, d, s))


def t_first_readers_listed():
    """The acceptance test: the real packet of each first reader on the census page carries the rows that page names
    for it, in full, read from the real rulings.csv and readers.json."""
    for mod, want in FIRST_READERS.items():
        d = os.path.join(ROOT, "design", "concepts", mod)
        s = DS.read_json(os.path.join(d, "stage.json"), {}) or {}
        s = dict(s, stage=0, running={"run": "selftest"})
        sec = section(d, s, repo=ROOT)
        for f, line in want:
            check("- %s:%d " % (f, line) in sec, "%s: its packet section lists %s:%d" % (mod, os.path.basename(f), line),
                  sec[:900])
        check("UNMEASURED" not in sec, "%s: the real census reads (no UNMEASURED)" % mod, sec[:400])
    d = os.path.join(ROOT, "design", "concepts", "FlowWorks")
    # stage 3: stage 0 adds the built-items section, a ledger fold of about 10 s that this check does not read
    s = dict(DS.read_json(os.path.join(d, "stage.json"), {}) or {}, stage=3, running={"run": "selftest"})
    p = DS.packet(d, s, {}, None, repo=ROOT)
    check(HEAD in p and "breach at default, and this should be ported to normal river tiles too!" in p
          and "tar is **not made in the Pyrelands**" in p,
          "the FlowWorks packet carries the Twilight river ruling and R26 ash-churn in his words", p[-1500:])


def t_only_bare_rows():
    """A CARRIED, SLEEPS or REPLACED row that names the subject is not listed; a BARE one is."""
    fixture([row(10, "the weir holds", "BARE"), row(11, "the weir is carried", "CARRIED"),
             row(12, "the weir sleeps", "SLEEPS"), row(13, "the weir was replaced", "REPLACED")],
            {"Alpha": {"terms": ["weir"]}})
    sec = section(concept("Alpha"), st("Alpha"))
    check("x.md:10 " in sec and "x.md:11 " not in sec and "x.md:12 " not in sec and "x.md:13 " not in sec,
          "only the BARE row is listed", sec)


def t_whole_word_terms():
    """A term matches whole words and their plain endings (s, es, ed, ing), never inside another word, in the words,
    amends, note or the source file's name."""
    fixture([row(1, "Very Star Wars"), row(2, "a target"), row(3, "tar is made"), row(4, "pumping out"),
             row(5, "x", amends="tar pumping depletion"), row(6, "x", note="the breached weir"),
             row(7, "x", f="design/Jawa/tar_pits_deep_design.md")],
            {"Alpha": {"terms": ["tar", "pump", "breach"]}})
    sec = section(concept("Alpha"), st("Alpha"))
    check(":1 " not in sec and ":2 " not in sec, "'tar' does not match Star Wars or target", sec)
    check(all(":%d " % n in sec for n in (3, 4, 5, 6, 7)), "whole words, endings, amends, note and file name match",
          sec)


def t_names_fallback():
    """A mod with no readers.json entry is matched by its names (folder, stage.json mod and aliases), and the section
    says so; a name of four letters or fewer matches nothing."""
    fixture([row(1, "the Miasma breeds wardens"), row(2, "the Rot spreads"), row(3, "unrelated")], {})
    sec = section(concept("Miasma"), st("RimMandrake/Miasma"))
    check(":1 " in sec and ":3 " not in sec, "the mod's own name matches", sec)
    check("no entry" in sec, "the section says readers.json has no entry for the mod", sec)
    sec = section(concept("TheRot"), st("TheRot", aliases=["Rot"]))
    check(":2 " not in sec, "a name of four letters or fewer matches nothing", sec)


def t_cited_rows_counted_not_listed():
    """A row cited as <file>:<line> in record.json or tree.json is counted, not listed in full; an uncited one is
    listed in full; a citation of line 10 does not cite line 100."""
    fixture([row(10, "the weir holds"), row(100, "the weir breaks"), row(11, "the weir floods")],
            {"Alpha": {"terms": ["weir"]}})
    d = concept("Alpha", record={"old_rulings_reviewed": [{"source": "design/Jawa/x.md:10", "home": "leaf w"}]},
                tree={"leaves": [{"source": "design/Jawa/x.md:11"}]})
    sec = section(d, st("Alpha"))
    check("- design/Jawa/x.md:100 " in sec, "the uncited row 100 is listed in full", sec)
    check("- design/Jawa/x.md:10 " not in sec and "- design/Jawa/x.md:11 " not in sec,
          "the cited rows 10 (record.json) and 11 (tree.json) are not listed in full", sec)
    check("2 of 3" in sec, "the section counts 2 of 3 cited", sec)
    d = concept("Alpha", record={"decisions": [
        {"text": "Still need to read design/Jawa/x.md:10", "source": "log.md#L1"},
        {"source": ["log.md#L2", "design/Jawa/x.md:100"]},
    ]}, tree={"leaves": [{"source": "design/Jawa/x.md:11"}]})
    sec = section(d, st("Alpha"))
    check("- design/Jawa/x.md:10 " in sec and "- design/Jawa/x.md:100 " not in sec and "2 of 3" in sec,
          "a prose reminder leaves the ruling listed and an exact source in a list counts", sec)


def t_unreadable_is_unmeasured():
    """An absent or unreadable rulings.csv, a csv without its columns, or a readers.json that does not parse reads
    UNMEASURED with its cause, never "none"."""
    shutil.rmtree(os.path.join(TMP, CENSUS), ignore_errors=True)
    sec = section(concept("Alpha"), st("Alpha"))
    check("UNMEASURED" in sec and "none" not in sec.split("\n", 2)[-1], "an absent csv is UNMEASURED", sec)
    write(CENSUS + "/rulings.csv", "file,line\nx.md,1\n")
    write(CENSUS + "/readers.json", "{}")
    sec = section(concept("Alpha"), st("Alpha"))
    check("UNMEASURED" in sec and "status" in sec, "a csv without its columns is UNMEASURED and names the column", sec)
    fixture([row(1, "the weir")])
    write(CENSUS + "/readers.json", "{not json")
    sec = section(concept("Alpha"), st("Alpha"))
    check("UNMEASURED" in sec and "readers.json" in sec, "a readers.json that does not parse is UNMEASURED", sec)
    fixture([row(1, "the weir")])
    sec = section(concept("Alpha"), st("Alpha"))
    check("UNMEASURED" in sec and "readers.json" in sec, "an absent readers.json is UNMEASURED", sec)


def t_no_match_is_none():
    """A readable census with no BARE row on the subject says none, with the terms it looked for."""
    fixture([row(1, "the weir")], {"Alpha": {"terms": ["sluice"]}})
    sec = section(concept("Alpha"), st("Alpha"))
    check("- none:" in sec and "sluice" in sec and "UNMEASURED" not in sec, "no match reads none with its terms", sec)


def t_packet_carries_section():
    """packet() carries the section at every stage, with the instruction to give each ruling a home or say why it no
    longer holds."""
    fixture([row(1, "the weir holds")], {"Alpha": {"terms": ["weir"]}})
    d = concept("Alpha")
    for stage in DS.STAGES:
        p = DS.packet(d, st("Alpha", stage=stage, running={"run": "r"}), {}, None, repo=TMP)
        check(HEAD in p and "- design/Jawa/x.md:1 " in p, "stage %d: the packet carries the section" % stage, p[-700:])
        sec = p.partition(HEAD)[2]
        check("Give each one a home" in sec and "no_longer_holds" in sec and "old_rulings_reviewed" in sec,
              "stage %d: the packet says to give each a home or say why it no longer holds" % stage, sec)


def t_real_readers_are_wellformed():
    """Each entry of the real readers.json names a concept folder that exists and a non-empty list of terms, and each
    term matches at least one row of the real census (a term that matches nothing is a typo)."""
    rows, why = DS.census_rows(ROOT)
    check(rows is not None, "the real census reads", why)
    readers, why = DS.census_readers(ROOT)
    check(isinstance(readers, dict) and readers, "the real readers.json reads", why)
    for mod, ent in sorted((readers or {}).items()):
        if mod.startswith("_"):
            continue
        check(os.path.isdir(os.path.join(ROOT, "design", "concepts", mod)), "%s: a concept folder exists" % mod)
        terms = (ent or {}).get("terms") or []
        check(bool(terms), "%s: names terms" % mod, ent)
        for t in terms:
            check(any(DS.ruling_matches(r, [t]) for r in rows or []), "%s: term %r matches a census row" % (mod, t))


def main(argv):
    only = argv[argv.index("--only") + 1:] if "--only" in argv else None
    tests = (t_first_readers_listed, t_only_bare_rows, t_whole_word_terms, t_names_fallback,
             t_cited_rows_counted_not_listed, t_unreadable_is_unmeasured, t_no_match_is_none, t_packet_carries_section,
             t_real_readers_are_wellformed)
    unknown = sorted(set(only or ()) - {f.__name__ for f in tests})
    if unknown:     # a named test that is gone must not read as a pass
        print("selftest_designer_old_rulings: no test named %s" % ", ".join(unknown))
        shutil.rmtree(TMP, ignore_errors=True)
        return 2
    try:
        for f in tests:
            if only and f.__name__ not in only:
                continue
            print("--", f.__name__)
            try:
                f()
            except Exception as e:  # noqa: BLE001  a crash is a failure of that test, named
                check(False, "%s raised %s: %s" % (f.__name__, type(e).__name__, e))
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    print("selftest_designer_old_rulings: %s" % ("PASS" if not FAILS else "FAILED (%d)" % len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
