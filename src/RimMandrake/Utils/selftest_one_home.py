#!/usr/bin/env python3
"""Offline tests of one_home.py: one test for each promise of design/specs/2026-12-28-one-home-for-a-biome/boundary.md."""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import one_home as OH  # noqa: E402

TRUTH = "All radiation of the land belongs to the Wastes."
OVERVIEW = "# Every biome\n\n- **The Wastes: drying.** %s [RULE:1]\n\n## Keys\n\n| RULE | `design/rules.md` |\n" % TRUTH
WASTES = "# The Wastes\n\n- Water flows in and never leaves. [RULE:1]\n- The land gives off radiation. [RULE:1]\n\n## Keys\n\n| RULE | `design/rules.md` |\n"
WARSCAR = "# Warscar\n\n- An army died here violently. [RULE:1]\n- PROPOSED (the design): old men walk the line. [RULE:1]\n\n## Keys\n\n| RULE | `design/rules.md` |\n"
DATA = {"places": {"biome_wastes": {"names": ["Wastes"], "paths": "wastes"}, "biome_warscar": {"names": ["Warscar"], "paths": "warscar"}},
        "marks": [{"name": "radiation", "belongs_to": "biome_wastes", "words": "radiation|nuclear", "not_in": ["biome_warscar"],
                   "page": "biomes_overview.md", "truth": TRUTH}],
        "live_beside": []}


class Tree:
    """A small RimMandrake tree with a concept folder beside it."""

    def __enter__(self):
        self.root = tempfile.mkdtemp(prefix="one_home_")
        subprocess.run(["git", "init", "-q", self.root], check=True)
        self.put("design/rules.md", "The rule.\n")
        self.put("design/truestore/biomes_overview.md", OVERVIEW)
        self.put("design/truestore/biome_wastes.md", WASTES)
        self.put("design/truestore/biome_warscar.md", WARSCAR)
        self.put("design/truestore/INDEX.md", "| `biomes_overview.md` | all |\n| `biome_wastes.md` | the Wastes |\n| `biome_warscar.md` | Warscar |\n")
        for page in ("biomes_overview", "biome_wastes", "biome_warscar"):
            self.put("design/truestore/%s.lock.json" % page, "{}")
        self.data(DATA)
        self.concept = os.path.join(self.root, "concept")
        self.put("concept/VISION.md", "# Warscar\n\nAn army died here violently.\n")
        self.put("concept/BARS.md", "- The craters face one way.\n")
        return self

    def __exit__(self, *_):
        shutil.rmtree(self.root)

    def put(self, path, text):
        full = os.path.join(self.root, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(text)
        subprocess.run(["git", "-C", self.root, "add", "-f", path], check=True)

    def data(self, d, **more):
        self.put(OH.DATA, json.dumps({**d, **more}))

    def run(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = OH.main([*args, "--root", self.root])
        return code, out.getvalue()


def want(got, code, *words):
    assert got[0] == code, "exit %s, wanted %s:\n%s" % (got[0], code, got[1])
    for w in words:
        assert w in got[1], "%r is not in:\n%s" % (w, got[1])


def t_a_design_page_of_a_biome_outside_the_truestore_is_red():
    with Tree() as t:
        want(t.run("check"), 0)
        t.put("design/concepts/Warscar/cast_2027.md", "The Warscar has a cast.\n")
        want(t.run("check"), 1, "design/concepts/Warscar/cast_2027.md", "biome_warscar.md")
        t.data(DATA, live_beside=[{"path": "design/concepts/Warscar/cast_*.md", "why": ""}])
        want(t.run("check"), 1, "design/concepts/Warscar/cast_2027.md", "biome_warscar.md")
        t.data(DATA, live_beside=[{"path": "design/concepts/Warscar/cast_*.md", "why": "a program reads it"}])
        want(t.run("check"), 0)


def t_the_first_line_names_the_first_finding():
    """The landing door shows one line of a red check: that line says which page is at fault."""
    with Tree() as t:
        t.put("design/concepts/Warscar/cast_2027.md", "The Warscar has a cast.\n")
        code, out = t.run("check")
        assert code == 1 and "design/concepts/Warscar/cast_2027.md" in out.splitlines()[0], out


def t_a_record_of_a_test_is_no_design():
    with Tree() as t:
        t.put("design/concepts/Warscar/version/evidence/run_1.json", '{"line": "nuclear"}')
        want(t.run("check"), 0)
        t.put("design/concepts/Warscar/version/next_design.md", "The Warscar has a cast.\n")
        want(t.run("check"), 1, "version/next_design.md")


def t_a_row_of_a_file_that_is_gone_is_red():
    with Tree() as t:
        t.data(DATA, live_beside=[{"path": "design/concepts/Warscar/gone.md", "why": "a program reads it"}])
        want(t.run("check"), 1, "design/concepts/Warscar/gone.md", "remove the row")


def t_a_pointer_page_stays_a_pointer():
    with Tree() as t:
        t.data(DATA, live_beside=[{"path": "design/concepts/*/design.md", "why": "pointer"}])
        t.put("design/concepts/Warscar/design.md", "Read design/truestore/biome_warscar.md.\n")
        want(t.run("check"), 0)
        t.put("design/concepts/Warscar/design.md", "Read design/truestore/biome_warscar.md.\n" + "The crater line has a story.\n" * 80)
        want(t.run("check"), 1, "only points at")


def t_a_short_pointer_with_a_design_fact_is_red():
    with Tree() as t:
        t.data(DATA, live_beside=[{"path": "design/concepts/*/design.md", "why": "pointer"}])
        t.put("design/concepts/Warscar/design.md",
              "Read design/truestore/biome_warscar.md.\nThe craters face east.\n")
        want(t.run("check"), 1, "only points at")


def t_an_unrelated_denial_does_not_excuse_a_mark():
    with Tree() as t:
        t.put("design/truestore/biome_warscar.md", WARSCAR.replace(
            "An army died here violently.", "The ground gives off radiation and no crops grow here."))
        want(t.run("check"), 1, "claims radiation")


def t_his_words_are_his():
    with Tree() as t:
        for name in ("his_words/notes.md", "WORDS.md", "ANSWERS.md", "01_WORDS.md"):
            t.put("design/concepts/Warscar/" + name, "Radiation seeps in.\n")
            want(t.run("check"), 0)


def t_a_mark_in_another_place_is_red():
    with Tree() as t:
        t.put("design/truestore/biome_warscar.md", WARSCAR.replace("violently.", "violently, and the poison of the land is radiation\n  and pollution."))
        want(t.run("check"), 1, "biome_warscar.md:3 claims radiation, the mark of Wastes", TRUTH)
    with Tree() as t:       # and on a design file that stays beside the Truestore
        t.data(DATA, live_beside=[{"path": "design/concepts/Warscar/*.md", "why": "a program reads it"}])
        t.put("design/concepts/Warscar/x.md", "The walls glow.\nMillion-year nuclear decay\nchains heat them.\n")
        want(t.run("check"), 1, "x.md:1", "Million-year nuclear decay chains heat them.")


def t_the_owner_named_or_a_denial_is_green():
    with Tree() as t:
        for s in ("Radiation is the mark of the Wastes and reaches here on the wind.", "Radiation is not its mark.", "OPEN: is there radiation?"):
            t.put("design/truestore/biome_warscar.md", WARSCAR.replace("An army died here violently.", s))
            want(t.run("check"), 0)
        # a denial in one sentence does not excuse the next one
        t.put("design/truestore/biome_warscar.md", WARSCAR.replace("An army died here violently.", "Nothing grows here. The ground is full of radiation."))
        want(t.run("check"), 1, "The ground is full of radiation.")


def t_a_mark_whose_truth_changed_is_red():
    with Tree() as t:
        t.put("design/truestore/biomes_overview.md", OVERVIEW.replace("belongs to the Wastes", "belongs to the Slime"))
        want(t.run("check"), 1, "rests on a sentence that design/truestore/biomes_overview.md no longer holds")


def t_a_biome_page_with_no_place_is_red():
    with Tree() as t:
        t.put("design/truestore/biome_new_sea.md", WASTES)
        t.put("design/truestore/biome_new_sea.lock.json", "{}")
        want(t.run("check"), 1, "biome_new_sea.md has no row in `places`")


def t_a_page_that_cites_a_removed_file_is_red():
    with Tree() as t:
        t.put("design/truestore/biome_wastes.md", WASTES.replace("`design/rules.md`", "`design/gone.md`"))
        want(t.run("check"), 1, "biome_wastes.md cites design/gone.md", "truestore_page.py retire design/gone.md")
        t.put("design/truestore/biome_wastes.md", WASTES.replace("`design/rules.md`", "`old-designs:design/gone.md`"))
        want(t.run("check"), 0)


def t_a_page_that_cites_a_closed_ticket_is_green():
    """A close moves the text of a ticket to items/closed/, and a reopened ticket goes back: neither removes the file."""
    live, closed = "infrastructure/state/items/THE_LAND_1.md", "infrastructure/state/items/closed/THE_LAND_1.md"
    for cites, stands in ((live, closed), (closed, live)):
        with Tree() as t:
            t.put("design/truestore/biome_wastes.md", WASTES.replace("`design/rules.md`", "`%s`" % cites))
            want(t.run("check"), 1, "biome_wastes.md cites " + cites)
            t.put(stands, "The rule.\n")
            want(t.run("check"), 0)


def t_a_concept_is_judged_like_a_page():
    with Tree() as t:
        want(t.run("read", "Warscar", t.concept), 0)
        want(t.run("concept", "Warscar", t.concept), 0)
        t.put("concept/DEEP_PASS.md", "The reason to come is the story of radiation that seeps in.\n")
        want(t.run("concept", "Warscar", t.concept), 1, "DEEP_PASS.md:1 claims radiation")
        os.remove(os.path.join(t.concept, "DEEP_PASS.md"))
        t.put("concept/WORDS.md", "\"it's the story of radiation seeping in\"\n")       # his words stay as he wrote them
        want(t.run("concept", "Warscar", t.concept), 0)


def t_a_concept_not_read_against_the_page_is_red():
    with Tree() as t:
        want(t.run("concept", "Warscar", t.concept), 1, "no record that VISION.md and BARS.md were read")
        want(t.run("concept", "Warscar", t.concept, "--marks-only"), 0)
        want(t.run("read", "Warscar", t.concept), 0)
        t.put("design/truestore/biome_warscar.md", WARSCAR.replace("old men walk", "young men walk").replace("[RULE:1]", "[RULE:1-1]"))
        want(t.run("concept", "Warscar", t.concept), 0)         # a proposal and a pointer change nothing that is ruled
        t.put("design/truestore/biome_warscar.md", WARSCAR.replace("died here violently", "was poisoned here"))
        want(t.run("concept", "Warscar", t.concept), 1, "now says: An army was poisoned here.", "no longer says: An army died here violently.", "one_home.py read Warscar")
        want(t.run("read", "Warscar", t.concept), 0)
        want(t.run("concept", "Warscar", t.concept), 0)


def t_read_records_only_a_clean_concept():
    with Tree() as t:
        t.put("concept/VISION.md", "Radiation seeps in.\n")
        want(t.run("read", "Warscar", t.concept), 1, "claims radiation")
        assert not os.path.exists(os.path.join(t.concept, OH.RECORD))


def t_a_mod_with_no_biome_page_is_green():
    with Tree() as t:
        want(t.run("concept", "Graffiti", t.concept), 0, "nothing to compare")


def t_could_not_look_is_never_green():
    with Tree() as t:
        want(t.run("concept", "Warscar", os.path.join(t.root, "nowhere")), 2, "COULD NOT LOOK")
        os.remove(os.path.join(t.root, "design/truestore/biome_wastes.md"))
        want(t.run("check"), 2, "COULD NOT LOOK")
        os.remove(os.path.join(t.root, OH.DATA))
        want(t.run("check"), 2, "one_home.json")


def main():
    t_a_design_page_of_a_biome_outside_the_truestore_is_red()
    t_the_first_line_names_the_first_finding()
    t_a_record_of_a_test_is_no_design()
    t_a_row_of_a_file_that_is_gone_is_red()
    t_a_pointer_page_stays_a_pointer()
    t_a_mark_in_another_place_is_red()
    t_the_owner_named_or_a_denial_is_green()
    t_a_mark_whose_truth_changed_is_red()
    t_a_biome_page_with_no_place_is_red()
    t_a_page_that_cites_a_removed_file_is_red()
    t_a_page_that_cites_a_closed_ticket_is_green()
    t_a_concept_is_judged_like_a_page()
    t_a_concept_not_read_against_the_page_is_red()
    t_read_records_only_a_clean_concept()
    t_a_mod_with_no_biome_page_is_green()
    t_could_not_look_is_never_green()
    t_a_short_pointer_with_a_design_fact_is_red()
    t_an_unrelated_denial_does_not_excuse_a_mark()
    t_his_words_are_his()
    print("PASS: 19 tests")


if __name__ == "__main__":
    main()
