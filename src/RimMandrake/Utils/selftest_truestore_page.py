#!/usr/bin/env python3
"""Offline tests of truestore_page.py: one test for each promise in its docstring, on a small tree made for the test."""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import truestore_page  # noqa: E402

PAGE = """# A page

- The clan has six founders. [LORE:2]
- The faith has nine gods, and none is evil. [LORE:3-4] [LORE:2]

## Keys

| key | file |
|---|---|
| LORE | `design/lore.md` |
"""
LORE = ["# Lore", "Six founders.", "Nine gods.", "No god is evil.", "The end."]


class CanonPage(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = folder.name
        os.makedirs(os.path.join(self.root, truestore_page.PAGES))
        self.page = os.path.join(self.root, truestore_page.PAGES, "clan.md")
        self.write_page(PAGE)
        self.write_lore(LORE)
        self.assertEqual(self.run_tool("pin", self.page)[0], 0)

    def write_page(self, text):
        with open(self.page, "w", encoding="utf-8") as f:
            f.write(text)

    def write_lore(self, lines):
        with open(os.path.join(self.root, "design", "lore.md"), "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")

    def run_tool(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = truestore_page.main([*args, "--root", self.root])
        return code, out.getvalue()

    def test_untouched_is_green(self):
        code, out = self.run_tool("check")
        self.assertEqual(code, 0, out)
        self.assertIn("2 statements, 3 pointers, 0 red, 0 moved", out)

    def test_an_edited_line_is_red_and_names_the_statement(self):
        self.write_lore(["# Lore", "Five founders."] + LORE[2:])
        code, out = self.run_tool("check")
        self.assertEqual(code, 1)
        self.assertIn("the cited line has changed", out)
        self.assertIn("The clan has six founders.", out)
        self.assertIn("now:    Five founders.", out)

    def test_an_edit_inside_a_cited_range_is_red(self):
        self.write_lore(LORE[:3] + ["One god is evil."] + LORE[4:])
        self.assertEqual(self.run_tool("check")[0], 1)

    def test_a_removed_line_is_red(self):
        self.write_lore([LORE[0]] + LORE[2:])
        code, out = self.run_tool("check")
        self.assertEqual(code, 1)
        self.assertIn("The clan has six founders.", out)

    def test_a_path_that_now_reads_old_designs_is_no_change(self):
        # 2026-12-28: a landing put "old-designs:" before the paths of retired pages in a file of his words; 12 statements went red
        lore = LORE[:1] + ["Six founders (`design/a.md`)."] + LORE[2:]
        self.write_lore(lore)
        self.assertEqual(self.run_tool("pin", self.page)[0], 0)
        self.write_lore([line.replace("`design/a.md`", "`old-designs:design/a.md`") for line in lore])
        code, out = self.run_tool("check")
        self.assertEqual(code, 0, out)
        self.write_lore([line.replace("`design/a.md`", "X/`design/a.md`") for line in lore])
        self.assertEqual(self.run_tool("check")[0], 0)
        self.assertEqual(self.run_tool("pin", self.page)[0], 0)     # and no text "moved"
        self.write_lore([line.replace("Six", "Five").replace("`design/a.md`", "`old-designs:design/a.md`") for line in lore])
        self.assertEqual(self.run_tool("check")[0], 1)

    def test_a_file_cut_short_is_red(self):
        self.write_lore(LORE[:1])
        code, out = self.run_tool("check")
        self.assertEqual(code, 1)
        self.assertIn("has 1 lines", out)

    def test_a_moved_line_is_green_with_its_new_number(self):
        self.write_lore(["New first line."] + LORE)
        code, out = self.run_tool("check")
        self.assertEqual(code, 0, out)
        self.assertIn("LORE:2: the text is whole and now starts at line 3", out)

    def test_a_pin_of_a_line_that_moved_is_refused_and_names_its_new_place(self):
        # 2026-12-24: a pin after a two-word edit elsewhere on the page took the four lines above the moved text as the source
        self.write_lore(["New first line."] + LORE)
        with open(truestore_page.lock_path(self.page), encoding="utf-8") as f:
            before = f.read()
        code, out = self.run_tool("pin", self.page)
        self.assertEqual(code, 2, out)
        self.assertIn("LORE:3", out)
        with open(truestore_page.lock_path(self.page), encoding="utf-8") as f:
            self.assertEqual(f.read(), before)
        # Fixing line 3 and only the first moved pointer on line 4 must still refuse the stale [LORE:2] on line 4
        partial = PAGE.replace("- The clan has six founders. [LORE:2]", "- The clan has six founders. [LORE:3]").replace(
            "[LORE:3-4]", "[LORE:4-5]")
        self.write_page(partial)
        code, out = self.run_tool("pin", self.page)
        self.assertEqual(code, 2, out)
        self.assertIn("LORE:3", out)
        with open(truestore_page.lock_path(self.page), encoding="utf-8") as f:
            self.assertEqual(f.read(), before)
        self.write_page(PAGE.replace("[LORE:3-4]", "[LORE:4-5]").replace("[LORE:2]", "[LORE:3]"))
        self.assertEqual(self.run_tool("pin", self.page)[0], 0)
        self.assertIn("0 red, 0 moved", self.run_tool("check")[1])

    def test_a_pin_of_a_range_that_moved_is_refused_and_names_its_new_place(self):
        self.write_lore(["New first line."] + LORE)
        self.write_page(PAGE.replace("[LORE:2]", "[LORE:3]"))
        lock = truestore_page.lock_path(self.page)
        with open(lock, "rb") as f:
            before = f.read()

        code, out = self.run_tool("pin", self.page)

        self.assertEqual(code, 2, out)
        self.assertIn("write [LORE:4-5]", out)
        with open(lock, "rb") as f:
            self.assertEqual(f.read(), before)

    def test_a_pin_of_a_line_that_moved_off_blank_or_past_eof_names_its_new_place(self):
        # Moving onto a blank line at the old line number still gives the moved pointer
        self.write_lore([LORE[0], ""] + LORE[1:])
        code, out = self.run_tool("pin", self.page)
        self.assertEqual(code, 2, out)
        self.assertIn("LORE:3", out)
        # Moving up so the old line number is past EOF still gives the moved pointer
        self.write_lore(LORE)
        self.write_page(PAGE.replace("[LORE:3-4] [LORE:2]", "[LORE:5]"))
        self.assertEqual(self.run_tool("pin", self.page)[0], 0)
        self.write_lore(LORE[1:])
        self.write_page(PAGE.replace("[LORE:3-4] [LORE:2]", "[LORE:5]").replace("[LORE:2]", "[LORE:1]"))
        code, out = self.run_tool("pin", self.page)
        self.assertEqual(code, 2, out)
        self.assertIn("LORE:4", out)
        # Updating adjacent moved pointers ([LORE:2] [LORE:3] -> [LORE:3] [LORE:4]) is allowed
        self.write_lore(LORE)
        self.write_page(PAGE.replace("[LORE:3-4] [LORE:2]", "[LORE:2] [LORE:3]"))
        self.assertEqual(self.run_tool("pin", self.page)[0], 0)
        self.write_lore(["New first line."] + LORE)
        self.write_page(PAGE.replace("[LORE:3-4] [LORE:2]", "[LORE:3] [LORE:4]").replace("[LORE:2]", "[LORE:3]"))
        self.assertEqual(self.run_tool("pin", self.page)[0], 0)

    def test_a_reworded_statement_may_cite_the_line_that_now_stands_there(self):
        self.write_lore(["New first line.", "Seven founders."] + LORE)
        self.write_page(PAGE.replace("six founders", "seven founders"))
        self.assertEqual(self.run_tool("pin", self.page)[0], 2)
        self.write_page(PAGE.replace("six founders", "seven founders").replace("[LORE:3-4] [LORE:2]", "[LORE:5-6]"))
        self.assertEqual(self.run_tool("pin", self.page)[0], 0)

    def test_a_reworded_statement_is_red(self):
        self.write_page(PAGE.replace("six founders", "five founders"))
        code, out = self.run_tool("check")
        self.assertEqual(code, 1)
        self.assertIn("added or reworded since the pin", out)

    def test_a_statement_that_cites_nothing_is_red_and_cannot_be_pinned(self):
        self.write_page(PAGE.replace(" [LORE:2]\n- The", "\n- The"))
        self.assertEqual(self.run_tool("check")[0], 1)
        self.assertEqual(self.run_tool("pin", self.page)[0], 2)

    def test_a_ruled_line_whose_source_holds_no_words_of_his_is_red(self):
        # 2026-12-24: the ship "that made this world" stood RULED on an agent's paraphrase headed "Owner's ruling"
        said = os.path.join(self.root, "design", "said.jsonl")
        with open(said, "w", encoding="utf-8") as f:
            f.write('{"words": "Six founders."}\n{"text": "an agent wrote this note", "ownerSaid": ""}\n')
        self.write_lore(["# Lore", "Owner's ruling: six founders.", 'He said: "Nine gods."'])
        page = """# A page

%s

- The clan has six founders. [LORE:2]
- The faith has nine gods. [LORE:3]
- The founders are six. [SAID:1]
- An agent said so. [SAID:2]
- One line of two holds his words. [LORE:2] [SAID:1]
- PROPOSED: the clan has a flag. [LORE:2]
- DELEGATED: the clan has a flag. [LORE:2]
- BUILT: the clan has a flag. [LORE:2]
- OPEN, his to design: the flag. [LORE:2]

## Keys

| LORE | `design/lore.md` |
| SAID | `design/said.jsonl` |
"""
        self.write_page(page % truestore_page.HIS_WORDS_ONLY)
        self.assertEqual(self.run_tool("pin", self.page)[0], 0)
        code, out = self.run_tool("check")
        self.assertEqual(code, 1, out)
        self.assertIn("9 statements, 10 pointers, 2 red", out)
        self.assertIn("no cited line holds his own words: The clan has six founders.", out)
        self.assertIn("no cited line holds his own words: An agent said so.", out)
        self.write_page(page % "Each line is a statement.")     # a page that makes no such promise is not held to it
        self.assertEqual(self.run_tool("check")[0], 0)

    def test_a_missing_source_file_is_red(self):
        os.remove(os.path.join(self.root, "design", "lore.md"))
        code, out = self.run_tool("check")
        self.assertEqual(code, 1)
        self.assertIn("the source file is gone", out)

    def test_a_report_beside_the_pages_is_not_a_page(self):
        with open(os.path.join(self.root, truestore_page.PAGES, "REPORT.md"), "w", encoding="utf-8") as f:
            f.write("# A report\n\n- It cites nothing, and it has no key table.\n")
        code, out = self.run_tool("check")
        self.assertEqual(code, 0, out)

    def test_a_missing_page_or_lock_is_could_not_look(self):
        lock = truestore_page.lock_path(self.page)
        os.rename(self.page, self.page + ".away")
        self.assertEqual(self.run_tool("check")[0], 2)
        os.rename(self.page + ".away", self.page)
        os.remove(lock)
        self.assertEqual(self.run_tool("check", self.page)[0], 2)
        self.assertEqual(self.run_tool("check")[0], 2)      # no page is pinned: never green

    def test_an_unpinned_page_beside_a_pinned_page_is_could_not_look(self):
        other = os.path.join(self.root, truestore_page.PAGES, "faith.md")
        with open(other, "w", encoding="utf-8") as f:
            f.write(PAGE)
        code, out = self.run_tool("check")
        self.assertEqual(code, 2, out)
        self.assertIn("the lock cannot be read", out)

    def test_a_pin_of_a_line_that_is_not_there_is_refused(self):
        self.write_page(PAGE.replace("[LORE:3-4]", "[LORE:3-40]"))
        self.assertEqual(self.run_tool("pin", self.page)[0], 2)

    def git(self, folder, *args):
        subprocess.run(["git", "-C", folder, "-c", "user.name=t", "-c", "user.email=t@t", *args], check=True, capture_output=True)

    def test_a_source_in_another_repo_is_read_at_its_origin_main(self):
        # Archmagi 2026-12-23: ~/hansolo stood behind its origin, and `check` told four true pages as red ("is gone")
        origin, old = os.path.join(self.root, "origin"), os.path.join(self.root, "old")
        os.makedirs(origin)
        self.git(origin, "init", "-q", "-b", "main")
        with open(os.path.join(origin, "stale.md"), "w", encoding="utf-8") as f:
            f.write("The stone sleeps.\n")
        self.git(origin, "add", "stale.md")
        self.git(origin, "commit", "-q", "-m", "start")
        self.git(self.root, "clone", "-q", origin, old)
        def land(name, text):
            with open(os.path.join(origin, name), "w", encoding="utf-8") as f:
                f.write(text)
            self.git(origin, "add", name)
            self.git(origin, "commit", "-q", "-m", name)
            self.git(old, "fetch", "-q")
        land("deep.md", "The tree walks.\n")
        land("stale.md", "The stone wakes.\n")
        self.write_page(
            "# A page\n\n"
            "- The tree walks. [DEEP:1]\n"
            "- The stone wakes. [STALE:1]\n\n"
            "## Keys\n\n"
            "| DEEP | `%s/deep.md` |\n"
            "| STALE | `%s/stale.md` |\n" % (old, old)
        )
        code, out = self.run_tool("pin", self.page)
        self.assertEqual(code, 0, out)
        self.assertEqual(self.run_tool("check")[0], 0)
        shown = self.run_tool("show", self.page)[1]
        self.assertIn("DEEP:1  The tree walks.", shown)
        self.assertIn("STALE:1  The stone wakes.", shown)
        land("deep.md", "The tree stands.\n")
        self.assertEqual(self.run_tool("check")[0], 1)
        self.assertEqual(self.run_tool("pin", self.page)[0], 0)
        self.assertEqual(self.run_tool("check")[0], 0)
        land("stale.md", "The stone breaks.\n")
        self.assertEqual(self.run_tool("check")[0], 1)

    def test_a_hansolo_path_of_another_machine_is_read_in_this_machines_clone(self):
        # Monolith 2026-12-29: the pages cite HanSolo by Archmagi's path (/home/<user>/hansolo/concepts/...), and on the Mac
        # every `./lore fact` write stopped: "COULD NOT LOOK: this machine has no repo that holds" that path
        origin, here = os.path.join(self.root, "solo_origin"), os.path.join(self.root, "solo_here")
        os.makedirs(os.path.join(origin, "concepts", "Faces"))
        self.git(origin, "init", "-q", "-b", "main")
        with open(os.path.join(origin, "concepts", "Faces", "ANSWERS.md"), "w", encoding="utf-8") as f:
            f.write("The mask is old.\n")
        with open(os.path.join(origin, "concepts", "Faces", "OLD.md"), "w", encoding="utf-8") as f:
            f.write("The mask was clay.\n")
        self.git(origin, "add", "concepts")
        self.git(origin, "commit", "-q", "-m", "start")
        self.git(origin, "tag", "old-designs")
        self.git(origin, "rm", "-q", "concepts/Faces/OLD.md")
        self.git(origin, "commit", "-q", "-m", "retired")
        self.git(self.root, "clone", "-q", origin, here)
        with open(os.path.join(here, "concepts", "Faces", "ANSWERS.md"), "w", encoding="utf-8") as f:
            f.write("A draft that never landed.\n")
        elsewhere = os.path.join(self.root, "another_machine", "hansolo", "concepts", "Faces", "ANSWERS.md")
        elsewhere_old = os.path.join(self.root, "another_machine", "hansolo", "concepts", "Faces", "OLD.md")
        self.write_page(
            "# A page\n\n"
            "- The mask is old. [FACE:1]\n"
            "- The mask was clay. [OLD:1]\n\n"
            "## Keys\n\n"
            "| FACE | `%s` |\n"
            "| OLD | `old-designs:%s` |\n" % (elsewhere, elsewhere_old)
        )
        old_home = os.environ.get("HANSOLO_HOME")
        os.environ["HANSOLO_HOME"] = here
        self.addCleanup(lambda: os.environ.pop("HANSOLO_HOME") if old_home is None else os.environ.update(HANSOLO_HOME=old_home))
        code, out = self.run_tool("pin", self.page)
        self.assertEqual(code, 0, out)
        self.assertEqual(self.run_tool("check")[0], 0)
        shown = self.run_tool("show", self.page)[1]
        self.assertIn("FACE:1  The mask is old.", shown)
        self.assertIn("OLD:1  The mask was clay.", shown)
        with open(os.path.join(origin, "concepts", "Faces", "ANSWERS.md"), "w", encoding="utf-8") as f:
            f.write("The mask is new.\n")
        self.git(origin, "commit", "-q", "-am", "edit")
        self.git(here, "fetch", "-q")
        self.assertEqual(self.run_tool("check")[0], 1)

    def test_a_source_in_this_repo_is_read_from_disk_even_with_origin_main(self):
        origin = os.path.join(self.root, "origin_this")
        work = os.path.join(self.root, "work_this")
        os.makedirs(os.path.join(origin, truestore_page.PAGES))
        with open(os.path.join(origin, "design", "lore.md"), "w", encoding="utf-8") as f:
            f.write("\n".join(LORE) + "\n")
        with open(os.path.join(origin, truestore_page.PAGES, "clan.md"), "w", encoding="utf-8") as f:
            f.write(PAGE)
        self.git(origin, "init", "-q", "-b", "main")
        self.git(origin, "add", ".")
        self.git(origin, "commit", "-q", "-m", "start")
        self.git(self.root, "clone", "-q", origin, work)
        self.root = work
        self.page = os.path.join(work, truestore_page.PAGES, "clan.md")
        code, out = self.run_tool("pin", self.page)
        self.assertEqual(code, 0, out)
        self.assertEqual(self.run_tool("check")[0], 0)
        self.write_lore(["# Lore", "Five founders."] + LORE[2:])
        code, out = self.run_tool("check")
        self.assertEqual(code, 1, out)
        self.assertIn("now:    Five founders.", out)

    def test_a_cited_ticket_that_closed_or_reopened_stays_green(self):
        # 2026-12-28: a close moved a cited ticket's text to items/closed/, two pages went red, and main was red with them
        live, closed = ("infrastructure/state/items/%sTHE_CLAN_1.md" % part for part in ("", "closed/"))
        self.write_page(PAGE.replace("design/lore.md", live))
        for path in (live, closed):
            os.makedirs(os.path.dirname(os.path.join(self.root, path)), exist_ok=True)
        with open(os.path.join(self.root, live), "w", encoding="utf-8") as f:
            f.write("\n".join(LORE) + "\n")
        self.assertEqual(self.run_tool("pin", self.page)[0], 0)
        os.rename(os.path.join(self.root, live), os.path.join(self.root, closed))
        code, out = self.run_tool("check")
        self.assertEqual(code, 0, out)
        self.assertIn("0 red, 0 moved", out)
        self.assertIn("LORE:2  Six founders.", self.run_tool("show", self.page)[1])
        self.assertEqual(self.run_tool("pin", self.page)[0], 0)
        with open(truestore_page.lock_path(self.page), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["repairs"], [])       # a close is no repair of the page
        self.write_page(PAGE.replace("design/lore.md", closed))
        self.assertEqual(self.run_tool("pin", self.page)[0], 0)
        os.rename(os.path.join(self.root, closed), os.path.join(self.root, live))
        self.assertEqual(self.run_tool("check")[0], 0)          # a reopened ticket goes back
        with open(os.path.join(self.root, live), "w", encoding="utf-8") as f:
            f.write("\n".join(["# Lore", "Five founders."] + LORE[2:]) + "\n")
        code, out = self.run_tool("check")
        self.assertEqual(code, 1, out)
        self.assertIn("now:    Five founders.", out)
        os.remove(os.path.join(self.root, live))
        code, out = self.run_tool("check")
        self.assertEqual(code, 1, out)
        self.assertIn("the source file is gone: " + closed, out)

    def retired(self, folder, name, text):
        """A repo at `folder` whose tag old-designs holds `name`, and whose live tree lost it."""
        full = os.path.join(folder, name)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        self.git(folder, "init", "-q", "-b", "main")
        with open(full, "w", encoding="utf-8") as f:
            f.write(text)
        self.git(folder, "add", name)
        self.git(folder, "commit", "-q", "-m", "old")
        self.git(folder, "tag", "old-designs")
        self.git(folder, "rm", "-q", name)
        self.git(folder, "commit", "-q", "-m", "retired")

    def test_a_key_may_name_a_file_that_was_retired_into_the_tag(self):
        text = "\n".join(LORE) + "\n"
        self.retired(self.root, "design/lore.md", text)
        self.assertEqual(self.run_tool("check")[0], 1)          # the live key: the file is gone
        code, out = self.run_tool("retire", "design/lore.md")
        self.assertEqual(code, 0, out)
        with open(self.page, encoding="utf-8") as f:
            self.assertIn("| LORE | `old-designs:design/lore.md` |", f.read())
        code, out = self.run_tool("check")
        self.assertEqual(code, 0, out)
        self.assertIn("LORE:2  Six founders.", self.run_tool("show", self.page)[1])
        self.assertEqual(self.run_tool("pin", self.page)[0], 0)
        with open(truestore_page.lock_path(self.page), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["repairs"], [])       # a retired source is no repair of the page
        # the landing check reads the landed commit; a retired source is read at the tag there too
        self.assertEqual(truestore_page.findings(self.page, self.root, read=self.nothing_landed)[0], [])
        self.write_page(PAGE.replace("`design/lore.md`", "`old-designs:design/other.md`"))
        self.assertEqual(self.run_tool("check")[0], 1)          # not at the tag: red

    def nothing_landed(self, path):
        raise FileNotFoundError(path)

    def test_a_retired_file_of_another_repo_is_read_at_the_tag_of_that_repo(self):
        other = os.path.join(self.root, "solo")
        self.retired(other, "concepts/deep.md", "The tree walks.\n")
        self.write_page("# A page\n\n- The tree walks. [DEEP:1]\n\n## Keys\n\n| DEEP | `old-designs:%s/concepts/deep.md` |\n" % other)
        code, out = self.run_tool("pin", self.page)
        self.assertEqual(code, 0, out)
        self.assertEqual(self.run_tool("check")[0], 0)

    def test_retire_refuses_a_file_whose_cited_text_is_not_at_the_tag(self):
        self.retired(self.root, "design/lore.md", "# Lore\nFive founders.\nNine gods.\nNo god is evil.\n")
        with open(self.page, encoding="utf-8") as f:
            before = f.read()
        code, out = self.run_tool("retire", "design/lore.md")
        self.assertEqual(code, 1, out)
        self.assertIn("The clan has six founders.", out)
        with open(self.page, encoding="utf-8") as f:
            self.assertEqual(f.read(), before)

    def test_no_tag_in_the_repo_is_could_not_look(self):
        self.write_page(PAGE.replace("`design/lore.md`", "`old-designs:design/lore.md`"))
        self.assertEqual(self.run_tool("check")[0], 2)


if __name__ == "__main__":
    unittest.main()
