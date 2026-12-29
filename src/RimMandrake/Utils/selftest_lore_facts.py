#!/usr/bin/env python3
"""Offline tests of lore_facts.py: one test for each promise on the records of the facts (design/specs/2026-12-28-lore-facts/
boundary.md), on a small tree made for the test, and one reading of the records of this repo. No model is needed: the search
for near facts then compares words, and says so."""
import contextlib
import io
import json
import os
import re
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lore_facts as F  # noqa: E402
import lore_index as LI  # noqa: E402
import truestore_page as TP  # noqa: E402
from lore_meaning import CouldNotLook  # noqa: E402

FAILS = []
CLAN = """# The clan

What is true now.

## People

- The clan has six founders. [STORY:3]
- PROPOSED: the oldest founder is Orvak. [STORY:4]

| day | meal |
|---|---|
| first | the blue fruit [STORY:5] |

## Keys

| key | file |
|---|---|
| STORY | `design/story.md` |
"""
SHIP = """# The ship

What is true now.

## Hull

- The hull of the ship is grey, and its engine burns tibanna gas. [STORY:6]

## Keys

| key | file |
|---|---|
| STORY | `design/story.md` |
"""
STORY = "# The story\n\nSix founders.\nOrvak is old.\nThe blue fruit.\nGrey hull, tibanna.\n"
WORDS = [{"id": "w1", "at": "2026-10-02T20:00:00Z", "kind": "card", "words": "Seven founders.", "subjects": ["clan"], "about": "founders"}]


def chk(ok, label):
    print(("ok   " if ok else "FAIL ") + label)
    if not ok:
        FAILS.append(label)


class Tree:
    """A small Truestore of two pages whose facts are records."""

    def __enter__(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = self.folder.name
        self.was = os.environ.get("RM_LORE_HOME")
        os.environ["RM_LORE_HOME"] = os.path.join(self.root, "no-models")
        self.write("design/story.md", STORY)
        self.write(LI.WORDS + "/words.jsonl", "".join(json.dumps(r) + "\n" for r in WORDS))
        self.write(LI.NAMES + "/names.jsonl", json.dumps({"name": "Orvak", "kind": "person", "names": ["Orvak"], "what": "x"}) + "\n")
        for page, text in (("clan.md", CLAN), ("ship.md", SHIP)):
            self.write(LI.PAGES + "/" + page, text)
            TP.pin(self.page(page), self.root)
        self.first = [F.adopt(self.root, p) for p in ("clan.md", "ship.md")]
        return self

    def __exit__(self, *a):
        os.environ.pop("RM_LORE_HOME")
        if self.was is not None:
            os.environ["RM_LORE_HOME"] = self.was
        self.folder.cleanup()

    def page(self, name):
        return os.path.join(self.root, LI.PAGES, name)

    def write(self, name, text):
        path = os.path.join(self.root, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)

    def text(self, name):
        with open(os.path.join(self.root, name), encoding="utf-8") as fh:
            return fh.read()

    def run(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            try:
                rc = F.main(list(args), self.root)
            except CouldNotLook as e:
                rc = 2
                print("COULD NOT LOOK: %s" % e)
        return rc, out.getvalue()

    def twice(self, *args):
        """The two runs of a writer: the second gives the word of the first."""
        rc, out = self.run(*args)
        word = re.search(r"--seen (\w+)$", out.strip())
        return self.run(*args, "--seen", word.group(1)) if word else (rc, out)

    def facts(self, page):
        return [r for r in F.read(self.root, page) if F.is_fact(r)]


def t_a_page_is_the_print_of_its_records():
    with Tree() as t:
        chk(F.printed(F.read(t.root, "clan.md")) == CLAN, "the page prints again byte for byte")
        got = t.facts("clan.md")
        chk([r["mark"] for r in got] == ["RULED", "PROPOSED", "RULED"] and got[1]["about"] == ["Orvak"] and got[2]["as"] == "plain",
            "each statement and each table row is one record, with its mark and its things: %r" % got)
        chk(t.run("check")[0] == 0, "the check is green")


def t_a_hand_edit_is_red_until_it_is_taken_in():
    with Tree() as t:
        t.write(LI.PAGES + "/clan.md", CLAN.replace("six founders", "nine founders"))
        rc, out = t.run("check")
        chk(rc == 1 and "page line 7 was written by hand" in out and "./lore fact adopt clan.md" in out, "the check names the line and the repair: %s" % out)
        chk(any("written by hand" in r["text"] for r in TP.findings(t.page("clan.md"), t.root)[0]), "truestore_page.py check is red too")
        try:
            TP.pin(t.page("clan.md"), t.root)
            chk(False, "the pin of a hand edit is refused")
        except TP.CouldNotLook as e:
            chk("./lore fact adopt clan.md" in str(e), "the pin of a hand edit is refused")
        rc, out = t.twice("adopt", "clan.md")
        first = t.facts("clan.md")[0]
        chk(rc == 0 and first["says"].startswith("The clan has nine") and first["replaces"][0]["says"] == "The clan has six founders. [STORY:3]", "adopt takes it in, and the record holds the text that it replaced: %s" % out)
        chk(t.run("check")[0] == 0 and not TP.findings(t.page("clan.md"), t.root)[0], "and all is green")


def t_a_new_fact_is_shown_its_neighbours_first():
    with Tree() as t:
        new = ("add", "ship.md", "--under", "Hull", "The clan has founders, and six of them sleep in the hull.", "--from", "design/story.md:3")
        before = t.text(LI.PAGES + "/ship.md")
        rc, out = t.run(*new)
        chk(rc == 1 and "clan.md:7" in out and "NOT WRITTEN YET" in out and t.text(LI.PAGES + "/ship.md") == before, "the first run shows the fact of the other page and writes nothing: %s" % out)
        chk("COULD NOT LOOK by meaning" in out, "without the models it says that it compared words only")
        rc, out = t.run(*new, "--seen", "abcdef")
        chk(rc == 1 and t.text(LI.PAGES + "/ship.md") == before, "a made-up word does not pass")
        rc, out = t.twice(*new)
        chk(rc == 0 and "six of them sleep in the hull. [STORY:3]\n\n## Keys" in t.text(LI.PAGES + "/ship.md"), "the second run writes it under its heading: %s" % out)
        chk(t.run("check")[0] == 0 and not TP.findings(t.page("ship.md"), t.root)[0], "the page is printed and pinned")


def t_a_second_copy_is_refused():
    with Tree() as t:
        rc, out = t.twice("add", "clan.md", "--under", "People", "The ship's hull is grey, and the engine of the ship burns tibanna gas.", "--from", "design/story.md:6")
        chk(rc == 1 and "ship.md:7" in out and "says it already" in out and t.text(LI.PAGES + "/clan.md") == CLAN, "the same fact in the same words is refused on every page: %s" % out)
        rc, out = t.twice("add", "clan.md", "--under", "People", "The clan has eight founders. ", "--from", "design/story.md:3")
        chk("says it already" not in out, "another number is another fact")


def t_a_new_ruling_replaces_the_old_record():
    with Tree() as t:
        rc, out = t.twice("replace", "clan.md:7", "The clan has seven founders.", "--his", "w1")
        row = t.facts("clan.md")[0]
        chk(rc == 0 and row["his"] == ["w1"] and row["date"] == "2026-10-02", "the record names his words and their day: %r %s" % (row, out))
        chk(row["replaces"][0]["says"].startswith("The clan has six"), "it holds the text that it replaced")
        page = t.text(LI.PAGES + "/clan.md")
        chk("six founders" not in page and "| HISWORDS | `design/truestore/his_words/words.jsonl` |" in page and "seven founders. [HISWORDS:1]" in page, "the page says the new one alone, with its source")
        old = [r for r in LI.fact_rows("clan.md", t.text(F.FACTS + "/clan.jsonl")) if r[1] == "OLD"]
        chk(len(old) == 1 and "six founders" in old[0][5], "./lore knows the replaced text as OLD only")
        rc, out = t.twice("replace", "clan.md:8", "PROPOSED: it is not known at all which one of them came into this world before every other. [STORY:4]")
        chk(rc == 0 and t.facts("clan.md")[1]["id"] == "clan:oldest-founder-orvak" and len(t.facts("clan.md")[1]["replaces"]) == 1, "a text with quite other words keeps the record too: %s" % out)
        rc, _ = t.run("drop", "clan.md:8", "--why", "he cut the name")
        chk(rc == 0 and "before every other" not in t.text(LI.PAGES + "/clan.md") and F.dropped(t.root)[0]["why"] == "he cut the name", "a dropped fact is kept with its reason")


def t_one_fact_on_two_pages_changes_on_both():
    with Tree() as t:
        ship, clan = LI.PAGES + "/ship.md", LI.PAGES + "/clan.md"
        t.write(ship, t.text(ship).replace("| STORY |", "| S |").replace("[STORY:", "[S:"))
        t.run("adopt", "ship.md")
        rc, out = t.run("also", "ship.md", "--under", "Hull", "clan.md:7")
        chk(rc == 0 and "- The clan has six founders. [S:3]\n" in t.text(ship), "a fact is printed on a second page, under the keys of that page: %s" % out)
        rc, out = t.twice("replace", "ship.md:8", "The clan has seven founders.", "--his", "w1")
        chk(rc == 0 and "THE SAME FACT, changed with it: clan.md:7" in out and all("seven founders. [HISWORDS:1]" in t.text(p) and "six founders" not in t.text(p) for p in (ship, clan)),
            "a new ruling given on one page changes both: %s" % out)
        chk(t.run("check")[0] == 0 and not any(TP.findings(t.page(p), t.root)[0] for p in ("ship.md", "clan.md")), "both are printed and pinned")
        t.write(ship, t.text(ship).replace("has seven founders", "has eight founders"))
        rc, out = t.twice("adopt", "ship.md")
        chk(rc == 0 and "has eight founders" in t.text(clan), "a hand edit that is taken in changes both: %s" % out)
        before = {n: t.text(n) for n in (ship, clan, F.FACTS + "/ship.jsonl", F.FACTS + "/clan.jsonl", F.TIED)}
        write = F.write
        F.write = lambda root, page, rows, old: write(root, page, rows, old) if page == "ship.md" else (_ for _ in ()).throw(CouldNotLook("the disk is full"))
        try:
            rc, out = t.twice("replace", "ship.md:8", "The clan has nine founders. [S:3]")
        finally:
            F.write = write
        chk(rc == 2 and before == {n: t.text(n) for n in before}, "when the second page cannot be written, the first is as it was: %s" % out)
        rc, out = t.twice("replace", "ship.md:8", "The ship knew only five founders. [S:3]", "--here-only")
        chk(rc == 0 and "eight founders" in t.text(clan) and F.tied(t.root) == [], "--here-only leaves the other page, and the two are no longer one: %s" % out)
        t.run("tie", "ship.md:8", "clan.md:7")
        rc, out = t.run("drop", "clan.md:7", "--why", "x")
        chk(rc == 0 and "founders" not in t.text(ship) and len(F.dropped(t.root)) == 2, "a fact that is dropped goes from both: %s" % out)


def t_a_name_follows_the_fact_that_it_rests_on():
    with Tree() as t:
        row = {"name": "Orvak", "kind": "person", "names": ["Orvak"], "what": "The first of six.", "from": [{"page": "clan.md", "words": "clan has six founders"}, {"page": "ship.md", "words": "hull of the ship"}],
               "links": [{"rel": "part of", "to": "the clan", "page": "clan.md", "words": "six founders"}]}
        t.write(LI.NAMES + "/names.jsonl", json.dumps(row) + "\n")
        rc, out = t.twice("replace", "clan.md:7", "The clan has seven founders.", "--his", "w1")
        got = json.loads(t.text(LI.NAMES + "/names.jsonl"))
        chk(rc == 0 and got["from"][0]["words"] == got["links"][0]["words"] == "The clan has seven founders." and got["from"][1] == row["from"][1],
            "the row of a name rests on the new words: %r" % got)
        chk("Orvak: The first of six." in out and "names.jsonl" in out, "and the writer reads what the row says: %s" % out)


def t_a_fact_with_no_source_is_refused():
    with Tree() as t:
        rc, out = t.run("add", "clan.md", "--under", "People", "They sing at noon.")
        chk(rc == 1 and "names its source" in out, "no source: %s" % out)
        rc, out = t.run("add", "clan.md", "--under", "People", "They sing at noon.", "--his", "w9")
        chk(rc == 2 and "w9" in out and t.text(LI.PAGES + "/clan.md") == CLAN, "an id that does not stand in his words: %s" % out)


def t_an_open_fact_keeps_its_questions():
    with Tree() as t:
        t.write("design/truestore/names/asked.jsonl", json.dumps({"page": "clan.md", "says": "OPEN: who cooks for the clan.", "asked": ["a", "b", "c"], "at": "2026-12-28"}) + "\n")
        new = ("add", "clan.md", "--under", "People", "OPEN: who cooks for the clan.", "--from", "design/story.md:3")
        chk(t.twice(*new)[0] == 0, "a fact that says OPEN and was asked is written")
        rc, out = t.twice("replace", t.facts("clan.md")[-1]["id"], "OPEN: who cooks for the clan at noon. [STORY:3]")
        chk(rc == 0 and "OPEN: who cooks for the clan at noon." in t.text("design/truestore/names/asked.jsonl"), "reworded, it keeps the questions: %s" % out)
        rc, out = t.twice("add", "clan.md", "--under", "People", "OPEN: which bird the scouts ride.", "--from", "design/story.md:3")
        chk(rc == 2 and "./lore was not asked" in out and "which bird" not in t.text(LI.PAGES + "/clan.md"), "one that was never asked is refused: %s" % out)


def t_a_write_that_fails_changes_nothing():
    with Tree() as t:
        before = {n: t.text(n) for n in (LI.PAGES + "/clan.md", LI.PAGES + "/clan.lock.json", F.FACTS + "/clan.jsonl")}
        rc, out = t.twice("replace", "clan.md:7", "The clan has seven founders.", "--from", "design/story.md:99")
        chk(rc == 2 and before == {n: t.text(n) for n in before}, "a source line that is not there: page, lock and records stand as they were: %s" % out)


def t_the_records_of_this_repo_print_its_pages():
    if not os.path.isdir(os.path.join(TP.REPO, F.FACTS)):
        chk(False, "COULD NOT LOOK: this tree holds no %s" % F.FACTS)
        return
    found = F.faults(TP.REPO)
    chk(not found, "each page of this repo is the print of its records: %s" % "\n     ".join(found))


def t_a_fact_on_line_three_is_indexed():
    rows = [{"line": "# The clan"}, {"line": ""}, {
        "id": "clan:orvak", "mark": "RULED", "says": "Orvak lives. [STORY:4]", "about": ["Orvak"], "date": "",
        "replaces": [{"says": "Orvak left. [STORY:4]", "until": "2026-12-28"}]},
        {"line": "## Keys"}, {"key": "STORY", "file": "design/story.md"}]
    found = LI.fact_rows("clan.md", "\n".join(map(json.dumps, rows)))
    chk([(r[0], r[1]) for r in found] == [(3, "OLD"), (3, "RULED")] and found[-1][7]["rests"] == ["design/story.md:4"],
        "a fact on line three and its history are indexed at their source line: %r" % found)


def t_an_exact_short_copy_is_refused():
    with Tree() as t:
        rc, out = t.twice("add", "clan.md", "--under", "People", "Orvak lives.", "--from", "design/story.md:4")
        chk(rc == 0, "the first short fact is written: %s" % out)
        rc, out = t.twice("add", "ship.md", "--under", "Hull", "Orvak lives.", "--from", "design/story.md:4")
        chk(rc == 1 and "says it already" in out and t.text(LI.PAGES + "/ship.md") == SHIP, "the short duplicate is refused: %s" % out)


def t_failed_tied_drop_leaves_no_new_drop_record():
    with Tree() as t:
        rc, out = t.run("also", "ship.md", "--under", "Hull", "clan.md:7")
        chk(rc == 0, "the tied drop fixture is written: %s" % out)
        paths = [p for page in ("clan.md", "ship.md") for p in F._files(t.root, page)]
        paths.append(os.path.join(t.root, F.TIED))
        before = {p: t.text(p) for p in paths}
        write = F.write

        def fail_second(root, page, rows, old):
            if page == "ship.md":
                raise CouldNotLook("the disk is full")
            return write(root, page, rows, old)

        with patch.object(F, "write", side_effect=fail_second):
            rc, out = t.run("drop", "clan.md:7", "--why", "cut")
        chk(rc == 2 and before == {p: t.text(p) for p in paths} and not os.path.exists(os.path.join(t.root, F.DROPPED)),
            "a failed tied drop restores both pages, their locks and records, and leaves no drop record: %s" % out)


def main():
    for fn in (t_a_page_is_the_print_of_its_records, t_a_hand_edit_is_red_until_it_is_taken_in, t_a_new_fact_is_shown_its_neighbours_first,
               t_a_second_copy_is_refused, t_a_new_ruling_replaces_the_old_record, t_one_fact_on_two_pages_changes_on_both, t_a_name_follows_the_fact_that_it_rests_on, t_a_fact_with_no_source_is_refused,
               t_an_open_fact_keeps_its_questions, t_a_write_that_fails_changes_nothing, t_the_records_of_this_repo_print_its_pages,
               t_a_fact_on_line_three_is_indexed, t_an_exact_short_copy_is_refused,
               t_failed_tied_drop_leaves_no_new_drop_record):
        print("--", fn.__name__)
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            chk(False, "%s raised %s: %s" % (fn.__name__, type(e).__name__, e))
    print("selftest_lore_facts: %s" % ("PASS" if not FAILS else "%d FAILED: %s" % (len(FAILS), "; ".join(FAILS))))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
