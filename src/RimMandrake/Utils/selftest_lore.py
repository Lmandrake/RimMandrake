#!/usr/bin/env python3
"""Offline tests of ./lore: one test for each promise of design/specs/2026-12-28-lore-database/boundary.md, on two small repos
made for the test. The two models are replaced by a toy that knows a few words of one meaning, so no network and no model is
needed; `./lore score` measures the real ones."""
import contextlib
import io
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lore  # noqa: E402
import lore_asked  # noqa: E402
import lore_find  # noqa: E402
import lore_index as LI  # noqa: E402
import lore_meaning as LM  # noqa: E402
import truestore  # noqa: E402
import truestore_page  # noqa: E402

PAGE = """# The world

What is true now.

## Places

- The Kiln was a Hutt town that the machines destroyed (2026-08-18). [STORY:3]
- PROPOSED: the Kiln has a wall of glass. [STORY:4]
- OPEN: who ruled the Kiln. [STORY:3]

## Keys

| key | file |
|---|---|
| STORY | `design/story.md` |
"""
STORY = "# The story\n\nThe Kiln is gone.\nIts wall is of glass, a wall such as builders dream of.\n"
OLD = "# The zeppelin\n\nA zeppelin carries the clan over the glass desert.\n"
WORDS = [
    {"id": "a1", "at": "2026-08-01T20:00:00Z", "kind": "card", "words": "The crystals are dead stone.", "subjects": ["the_world"], "about": "the crystals are not alive",
     "replaced_by": [{"id": "a2"}]},
    {"id": "a2", "at": "2026-10-02T20:00:00Z", "kind": "card", "words": "They are sentient minerals.", "subjects": ["the_world"], "about": "the crystals think"}]
SAID = [{"ev": "said", "key": "s1", "at": "2026-12-01T20:00:00Z", "words": "Nobody eats the blue fruit."}]
NAMES = [
    {"name": "The Kiln", "kind": "town", "names": ["The Kiln", "Glowglass Kiln"], "asked_as": ["the big Hutt town"], "what": "A dead town of the Hutts.",
     "from": [{"page": "the_world.md", "words": "a Hutt town that the machines destroyed"}],
     "links": [{"rel": "destroyed by", "to": "the machines", "page": "the_world.md", "words": "the machines destroyed"},
               {"rel": "ruled by", "to": "Nobody Knows", "page": "the_world.md", "words": "words that stand nowhere"}], "not_the_same_as": []}]
LIKE = {"shattered": "destroyed", "robots": "machines", "settlement": "town", "slug": "hutt"}


def sense(text):
    return {LIKE.get(w, w) for w in lore_find.words_of(text)}


class ToyEmbedder:
    made = 0

    def __init__(self, threads=0):
        import numpy
        self.np = numpy

    def question(self, text):
        v = self.np.zeros(LM.DIM)
        for w in sense(text):
            v[zlib.crc32(w.encode()) % LM.DIM] += 1
        return v / max(self.np.linalg.norm(v), 1e-9)

    def vectors(self, texts):
        ToyEmbedder.made += len(texts)
        return self.np.array([self.np.clip(self.question(t) * 127 * 2.5, -127, 127) for t in texts], dtype=self.np.int8)


class ToyPairs:
    def __init__(self, threads=0):
        pass

    def scores(self, question, texts):
        asked = sense(question)
        return [-9.0 + 30.0 * len(asked & sense(t)) / len(asked) for t in texts]


class World(unittest.TestCase):
    """Two small repos and a lore file made from them; each test gets a new one."""

    def runTest(self):
        self.test(self)

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.rm, self.solo = os.path.join(folder.name, "rm"), os.path.join(folder.name, "solo")
        env = {"RM_LORE_HOME": os.path.join(folder.name, "home"), "HANSOLO_HOME": self.solo, "RM_LORE_REF": "HEAD", "RM_LORE_CARD": "1"}
        for k, v in dict(env).items():
            self.addCleanup(os.environ.__setitem__ if k in os.environ else os.environ.pop, k, os.environ.get(k))
            os.environ[k] = v
        for name, new in (("Embedder", ToyEmbedder), ("Pairs", ToyPairs), ("missing", lambda: "")):
            self.addCleanup(setattr, LM, name, getattr(LM, name))
            setattr(LM, name, new)
        self.started = []
        self.addCleanup(setattr, lore, "refresh_beside", lore.refresh_beside)
        lore.refresh_beside = lambda rm=None: self.started.append(rm)
        self.write(self.solo, "concepts/Kiln/STATUS.md", "# Kiln\n\nThe furnace of the Kiln sings at dusk.\n")
        self.write(self.rm, "design/zeppelin.md", OLD)
        self.commit(self.rm, "one")
        os.remove(os.path.join(self.rm, "design/zeppelin.md"))
        for name, text in (("the_world.md", PAGE), ("the_world.lock.json", '{"statements": []}'), ("names/names.jsonl", self.lines(NAMES)), ("his_words/words.jsonl", self.lines(WORDS)),
                           ("his_words/not_game.jsonl", ""), ("names/asked.jsonl", "")):
            self.write(self.rm, "design/truestore/" + name, text)
        self.write(self.rm, "design/story.md", STORY)
        self.write(self.rm, LI.SAID, self.lines(SAID))
        self.commit(self.rm, "two")
        self.commit(self.solo, "one")
        LI.refresh(self.rm)

    @staticmethod
    def lines(rows):
        return "".join(json.dumps(r) + "\n" for r in rows)

    @staticmethod
    def write(repo, name, text):
        path = os.path.join(repo, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)

    @staticmethod
    def commit(repo, subject):
        if not os.path.exists(os.path.join(repo, ".git")):
            subprocess.run(["git", "init", "-q", repo], check=True)
        for step in (["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", subject]):
            subprocess.run(["git", "-C", repo, *step], check=True)
        if os.path.basename(repo) == "solo":
            subprocess.run(["git", "-C", repo, "update-ref", "refs/remotes/origin/main", "HEAD"], check=True)

    def ask(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = lore.main([*args, "--root", self.rm])
        return code, re.sub(r"\n  +", " ", out.getvalue())

    def part(self, text, head):
        return text.split("\n" + lore.HEADS[head] + "\n", 1)[1].split("\n\n")[0] if "\n" + lore.HEADS[head] + "\n" in text else ""


def t_another_name_finds_the_line(self):
    code, by_name = self.ask("tell me of Glowglass Kiln")
    self.assertIn("The Kiln was a Hutt town", self.part(by_name, "true"))
    self.assertIn("Destroyed by: the machines", self.part(by_name, "things"))
    code, by_meaning = self.ask("which slug settlement was shattered by robots")
    self.assertEqual(code, 0, by_meaning)
    self.assertIn("The Kiln was a Hutt town", self.part(by_meaning, "true"))


def t_a_newer_ruling_stands_before_an_older_one(self):
    _, out = self.ask("are the crystals dead stone")      # the words of the old ruling
    his = self.part(out, "his")
    self.assertLess(his.index("sentient minerals"), his.index("dead stone"))
    self.assertIn("REPLACED on 2026-10-02 (a2", his)


def t_three_answers_are_kept_apart(self):
    code, out = self.ask("what did the machines destroy at the Kiln")
    self.assertEqual((code, out[:5]), (0, "FOUND"), out)
    code, out = self.ask("which violin does the emperor tune")
    self.assertEqual(code, 1, out)
    self.assertIn("AFTER A FULL LOOK", out.split("\n")[0])
    with contextlib.ExitStack() as undo:
        def blind(*a, **k):
            raise LM.CouldNotLook("no model here")
        undo.callback(setattr, LM, "Embedder", LM.Embedder)
        LM.Embedder = blind
        code, out = self.ask("which violin does the emperor tune")
        self.assertEqual(code, 2, out)
        self.assertIn("COULD NOT LOOK", out)
        self.assertIn("no model here", out)
        self.assertNotIn("FULL LOOK", out)
        code, out = self.ask("tell me of Glowglass Kiln")
        self.assertEqual(code, 0, out)
        self.assertIn("COULD NOT LOOK: the search by meaning: no model here", out)


def t_each_line_names_its_source(self):
    _, out = self.ask("--more", "the Kiln wall of glass, the crystals, the furnace, the blue fruit")
    lines = re.findall(r"^- .*$", out, re.M)
    self.assertGreater(len(lines), 5, out)
    for line in lines:
        self.assertRegex(line, r"\[(\S+:\d+|[as]\d(, \S+/words\.jsonl)?)\]$")
    self.assertIn("[design/truestore/the_world.md:7]", out)
    self.assertIn("[~/hansolo/concepts/Kiln/STATUS.md:3]", out)
    self.assertIn('2026-12-01: "Nobody eats the blue fruit." [s1]', out)


def t_old_text_is_only_a_count(self):
    _, out = self.ask("zeppelin over the desert")
    self.assertNotIn("carries the clan", out)
    self.assertIn("OLD: 1 pieces", out)
    _, out = self.ask("--old", "zeppelin over the desert")
    self.assertRegex(out, r"- OLD, deleted 20\d\d-\d\d-\d\d: The zeppelin: A zeppelin carries the clan.*design/zeppelin\.md:3\]")


def t_a_proposal_is_never_under_what_is_true(self):
    _, out = self.ask("--more", "who ruled the Kiln wall of glass")
    self.assertNotRegex(self.part(out, "true"), "PROPOSED|OPEN|wall of glass|builders dream")
    self.assertIn("PROPOSED: the Kiln has a wall of glass", self.part(out, "open"))
    self.assertIn("builders dream", self.part(out, "design"))
    _, out = self.ask("who ruled the Kiln")
    self.assertIn("OPEN: who ruled the Kiln", self.part(out, "open"))
    self.assertNotIn("who ruled the Kiln", self.part(out, "true"))


def t_only_the_changed_parts_are_read_again(self):
    def rows():
        return dict(sqlite3.connect(LI.path()).execute("SELECT s.path, MIN(r.id) FROM row r JOIN src s ON s.id = r.src GROUP BY s.path"))
    before, ToyEmbedder.made = rows(), 0
    self.assertNotIn("read", LI.refresh(self.rm))
    self.write(self.rm, "design/story.md", STORY + "\n## The end\n\nA comet comes.\n")
    self.commit(self.rm, "three")
    LI.refresh(self.rm)
    now = rows()
    self.assertEqual({p for p in now if now[p] != before.get(p)}, {"design/story.md"})
    self.assertEqual(ToyEmbedder.made, 1)       # the comet; the texts that stood there keep their vectors
    self.assertIn("A comet comes", self.ask("when does the comet come")[1])


def t_a_question_never_waits_for_a_refresh(self):
    self.write(self.rm, "design/story.md", STORY + "\n## The end\n\nA comet comes.\n")
    old = LI.tip(self.rm)
    self.commit(self.rm, "three")
    hold = sqlite3.connect(LI.path(), timeout=1)        # a refresh at work holds the file for writing
    hold.execute("BEGIN IMMEDIATE")
    hold.execute("DELETE FROM row")
    _, out = self.ask("tell me of Glowglass Kiln")
    hold.rollback()
    hold.close()
    self.assertIn("lore of %s" % old[:11], out)
    self.assertIn("a Hutt town", out)
    self.assertEqual(self.started, [self.rm])
    self.assertIn("A comet comes", self.ask("--fresh", "when does the comet come")[1])


def t_a_landing_starts_the_refresh(self):
    self.assertEqual((lore.after_landing(self.rm), self.started), ("", []))         # nothing landed since
    self.write(self.rm, "design/story.md", STORY + "\nMore.\n")
    self.commit(self.rm, "three")
    self.assertEqual((lore.after_landing(self.rm), self.started), ("", [self.rm]))
    LI.refresh(self.rm)
    other = tempfile.mkdtemp(dir=os.path.dirname(self.rm))
    subprocess.run(["git", "clone", "-q", self.rm, other], check=True)
    subprocess.run(["git", "-C", other, "reset", "-q", "--hard", "HEAD~1"], check=True)
    self.started.clear()
    lore.after_landing(other)       # the file was made here from a commit that is not landed, so any landing is read
    self.assertEqual(self.started, [other])
    del os.environ["RM_LORE_REF"]
    for repo in (self.rm, other):
        subprocess.run(["git", "-C", repo, "update-ref", "refs/remotes/origin/main", "HEAD"], check=True)
    LI.refresh(self.rm)
    self.started.clear()
    for behind in (other, self.solo):       # a clone that lies behind the file, and a repo that never made it
        self.assertEqual((lore.after_landing(behind), self.started), ("", []))
    with open(os.path.join(HERE, "publish.py"), encoding="utf-8") as fh:
        self.assertIn("            lore_after(toplevel())\n", fh.read())


def t_another_repo_never_makes_the_file(self):
    """2026-12-28, 4:18 PM: a selftest of ./publish landed in a small repo of its own, and its refresh emptied the lore file of the machine."""
    stranger = os.path.join(os.path.dirname(self.rm), "stranger")
    self.write(stranger, "design/x.md", "# X\n\nNothing of the game.\n")
    self.commit(stranger, "one")
    self.assertEqual((lore.after_landing(stranger), self.started), ("", []))
    for full in (False, True):
        with self.assertRaises(LM.CouldNotLook):
            LI.refresh(stranger, full=full)
    # 4:45 PM of the same day: a small repo whose origin had the name of the real one emptied the file by a full reading
    twin = os.path.join(os.path.dirname(self.rm), "twin", os.path.basename(os.path.dirname(self.rm)), "rm")
    self.write(twin, "design/x.md", "# X\n\nNothing of the game.\n")
    self.commit(twin, "one")
    self.assertEqual(LI.origin(twin), LI.origin(self.rm))
    os.environ["RM_LORE_REF"] = ""
    for repo in (twin, self.rm):
        subprocess.run(["git", "-C", repo, "update-ref", "refs/remotes/origin/main", "HEAD"], check=True)
    LI.refresh(self.rm)
    for full in (False, True):
        self.assertIn("behind the lore file", LI.refresh(twin, full=full))
    out = self.ask("tell me of Glowglass Kiln")[1]
    self.assertIn("a Hutt town", out)
    self.assertNotIn("BROKE", out)


def t_one_fact_on_two_pages_is_printed_once(self):
    self.addCleanup(setattr, lore.lore_facts, "tied", lore.lore_facts.tied)
    lore.lore_facts.tied = lambda root: [["clan:a", "ship:a"]]
    rows = [lore_find.Row(kind="truth", more={"id": i}, score=s) for i, s in (("clan:a", 3.0), ("ship:a", 2.9), ("ship:b", 2.8), ("ship:c", 2.7))]
    got = {"parts": dict({p: [] for p in lore_find.PARTS}, true=rows), "blind": []}
    self.assertEqual([r.more["id"] for r in lore.shown(got)["true"]], ["clan:a", "ship:b", "ship:c"])


def t_a_new_form_makes_a_new_file(self):
    """An old clone that still runs an older reader keeps its own file, so the two never undo each other; the vectors are taken along."""
    old = LI.path()
    had = LI.open_file().execute("SELECT COUNT(*) FROM vec").fetchone()[0]
    self.addCleanup(setattr, LI, "FORM", LI.FORM)
    LI.FORM = LI.FORM + "-next"
    self.assertNotEqual(LI.path(), old)
    LI.open_file(write=True).close()
    self.assertTrue(had)
    self.assertEqual(LI.open_file().execute("SELECT COUNT(*) FROM vec").fetchone()[0], had)
    self.assertTrue(os.path.exists(old))


def t_a_clone_with_no_origin_main_could_not_look(self):
    """HEAD of such a clone can be a commit that never lands, and no other clone could then bring the file up to date."""
    os.environ["RM_LORE_REF"] = ""
    with self.assertRaises(LM.CouldNotLook):
        LI.tip(self.rm)


def t_a_brief_names_the_command(self):
    self.assertIn("`./lore <question or name>`", truestore.brief_text("RIMMANDRAKE_WRITE_JAWA_GREETINGS_FOR_THE_CREW"))


def t_a_broken_refresh_leaves_the_old_file(self):
    self.write(self.rm, "design/truestore/names/names.jsonl", "{not json\n")
    self.commit(self.rm, "three")
    with self.assertRaises(ValueError):
        LI.refresh(self.rm)
    _, out = self.ask("tell me of Glowglass Kiln")
    self.assertIn("Destroyed by: the machines", out)
    self.assertRegex(out, "THE LAST REFRESH BROKE.*JSONDecodeError")
    self.write(self.rm, "design/truestore/names/names.jsonl", self.lines(NAMES))
    self.commit(self.rm, "four")
    LI.refresh(self.rm)
    self.assertNotIn("BROKE", self.ask("tell me of Glowglass Kiln")[1])


def t_a_names_row_that_rests_on_nothing_is_told(self):
    code, out = self.ask("status")
    self.assertEqual(code, 1, out)
    self.assertIn('NAME ROW RESTS ON NOTHING: The Kiln: no page and no text of his holds "words that stand nowhere"', out)
    self.assertNotIn("Nobody Knows", self.ask("tell me of Glowglass Kiln")[1])


def t_an_open_line_needs_its_questions(self):
    page = os.path.join(self.rm, "design/truestore/the_world.md")

    def tool(verb):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            return truestore_page.main([verb, page, "--root", self.rm]), out.getvalue()
    code, out = tool("pin")
    self.assertNotEqual(code, 0, out)
    self.assertIn("REPAIR: ./lore asked the_world.md:9", out)
    code, out = self.ask("asked", "the_world.md:9", "who ruled the Kiln", "the ruler of the Kiln", "who ruled that Kiln town")
    self.assertEqual(code, 1, out)
    self.assertIn("use the same words", out)
    code, out = self.ask("asked", "the_world.md:9", "who ruled the Kiln", "which boss led the Hutt settlement", "names of dead Hutt lords")
    self.assertEqual(code, 0, out)
    self.assertEqual(lore_asked.records(self.rm)["OPEN: who ruled the Kiln."]["asked"][2], "names of dead Hutt lords")
    self.assertEqual(tool("pin")[0], 0, tool("pin")[1])
    self.assertEqual(tool("check")[0], 0)
    self.write(self.rm, "design/truestore/the_world.md", PAGE.replace("who ruled the Kiln.", "how the Kiln was lit."))
    code, out = tool("check")
    self.assertNotEqual(code, 0)
    self.assertIn("./lore was not asked", out)


def t_a_search_through_git_history_is_sent_to_lore(self):
    hook = os.path.join(LI.REPO, ".claude", "hooks", "block_trap_commands.py")

    def run(command):
        r = subprocess.run([sys.executable, hook], input=json.dumps({"tool_name": "Bash", "tool_input": {"command": command}, "cwd": self.rm}), capture_output=True, text=True)
        return r.returncode, r.stderr
    self.write(self.rm, "src/RimMandrake/x.py", "")
    code, told = run("git log -S'Anvil' --oneline")
    self.assertEqual(code, 2)
    self.assertIn("./lore", told)
    self.assertEqual(run("git log -G Kiln -- design/")[0], 2)
    self.assertEqual(run("git log -S'def main' -- src/RimMandrake/x.py")[0], 0)
    self.assertEqual(run("git log --oneline -5 -- design/")[0], 0)


def t_a_thing_on_a_replaced_line_brings_the_new_line_only(self):
    """2026-12-28, 5:24 PM: a named thing that rests on a line with a replaced text broke every question that named the thing."""
    db = LI.open_file(write=True)
    src, line = db.execute("SELECT r.src, r.line FROM row r JOIN src s ON s.id = r.src WHERE r.kind = 'truth' AND r.text LIKE 'The Kiln was%'").fetchone()
    LI._put(db, src, "truth", [(line, "OLD", "2026-10-01", "", "The world", "REPLACED 2026-10-01: the Kiln was a Wookiee town", "", None)])
    db.commit()
    code, out = self.ask("tell me of Glowglass Kiln")
    self.assertEqual(code, 0, out)
    self.assertIn("The Kiln was a Hutt town", self.part(out, "true"))
    self.assertNotIn("Wookiee", out)


def t_a_question_reads_one_state_of_the_file(self):
    """A refresh that ends while a question is read gives its row numbers to other rows."""
    db = LI.open_file()
    before = db.execute("SELECT id, kind, text FROM row ORDER BY id").fetchall()
    self.write(self.rm, "design/truestore/the_world.md", PAGE.replace("Kiln", "Oven"))
    self.commit(self.rm, "four")
    LI.refresh(self.rm)
    self.assertEqual(db.execute("SELECT id, kind, text FROM row ORDER BY id").fetchall(), before)
    self.assertNotEqual(LI.open_file().execute("SELECT id, kind, text FROM row ORDER BY id").fetchall(), before)


def t_a_long_first_embedding_keeps_its_work(self):
    """On a machine with no graphics card the first embedding takes half an hour (Guardian, 2026-12-28); a restart must not begin again."""
    db = LI.open_file(write=True)
    expected = {key for key, in db.execute("SELECT hash FROM vec")}
    db.execute("DELETE FROM vec")
    db.commit()
    db.close()
    done = []

    class Stops(ToyEmbedder):
        def vectors(self, texts):
            if done:
                raise RuntimeError("the machine went off")
            done.extend(texts)
            return super().vectors(texts)

    with patch.object(LI, "BATCH", 2), patch.object(LM, "Embedder", Stops):
        with self.assertRaises(RuntimeError):
            LI.embed()
    with contextlib.closing(LI.open_file()) as db:
        self.assertEqual(db.execute("SELECT COUNT(*) FROM vec").fetchone()[0], 2)

    resumed = []

    class Resumes(ToyEmbedder):
        def vectors(self, texts):
            resumed.extend(texts)
            return super().vectors(texts)

    with patch.object(LM, "Embedder", Resumes):
        LI.embed()
    self.assertTrue(resumed)
    self.assertFalse(set(done).intersection(resumed), "Restart embedded a finished text again")
    with contextlib.closing(LI.open_file()) as db:
        self.assertEqual({key for key, in db.execute("SELECT hash FROM vec")}, expected)


def t_launcher_uses_the_setup_home(self):
    with tempfile.TemporaryDirectory() as folder:
        helper = Path(folder, "dev/Lodestar/bin/lib/agent_storage.py")
        helper.parent.mkdir(parents=True)
        helper.write_text(f"print({folder!r} + '/storage')\n", encoding="utf-8")
        venv = Path(folder, "storage/lore/venv/bin/python")
        venv.parent.mkdir(parents=True)
        venv.write_text("#!/bin/sh\necho selected-lore-python\n", encoding="utf-8")
        venv.chmod(0o755)
        env = dict(os.environ, HOME=folder)
        env.pop("RM_LORE_HOME")
        out = subprocess.run([os.path.join(LI.REPO, "lore"), "--help"], env=env, capture_output=True, text=True)
        self.assertEqual(out.stdout.strip(), "selected-lore-python")


def t_failed_fresh_search_reports_why(self):
    self.write(self.rm, LI.NAMES + "/names.jsonl", "{not json\n")
    self.commit(self.rm, "bad names")
    code, out = self.ask("--fresh", "Glowglass Kiln")
    self.assertEqual(code, 2, out)
    self.assertIn("JSONDecodeError", out)


def t_exact_settlement_name_can_answer_without_models(self):
    self.write(self.rm, LI.NAMES + "/planet.jsonl", self.lines([
        {"name": "Vesper Crossing", "kind": "settlement", "text": "A settlement at tile 12."}]))
    self.commit(self.rm, "a settlement")
    LI.refresh(self.rm, meaning=False)
    with patch.object(lore_find, "Meaning", side_effect=LM.CouldNotLook("no model")):
        code, out = self.ask("Vesper Crossing")
    self.assertEqual(code, 0, out)
    self.assertIn("Vesper Crossing: A settlement", out)
    self.assertIn("COULD NOT LOOK: the search by meaning", out)


def t_missing_asked_page_reports_why(self):
    code, out = self.ask("asked", "old_page.md:9", "who ruled it", "which boss", "name the leader")
    self.assertEqual(code, 2, out)
    self.assertIn("COULD NOT LOOK", out)
    self.assertIn("old_page.md", out)


def t_short_game_description_is_exported(self):
    import lore_take
    db = sqlite3.connect(":memory:")
    self.addCleanup(db.close)
    db.execute("CREATE TABLE provenance (key, value)")
    db.execute("CREATE TABLE defs (def_name, def_type, label, mod_name, json, package_id)")
    db.execute("INSERT INTO defs VALUES (?, ?, ?, ?, ?, ?)",
               ("Lamp", "ThingDef", "Lamp", "RimMandrake", json.dumps({"fields": {"description": "A small lamp."}}), "mandrake.test"))
    from types import SimpleNamespace
    with patch.object(lore_take, "dump", return_value=db), patch.dict(sys.modules, {
            "game_defs": SimpleNamespace(in_game=lambda *a, **k: SimpleNamespace(verdict="LIVE"))}):
        code, out = self.ask("take", "game")
    self.assertEqual(code, 0, out)
    with open(os.path.join(self.rm, LI.NAMES, "game.jsonl"), encoding="utf-8") as fh:
        self.assertEqual([r["text"] for r in map(json.loads, fh) if "def" in r], ["A small lamp."])


def t_score_does_not_credit_a_blind_look(self):
    import lore_score
    self.write(self.rm, lore_score.FILE, self.lines([
        {"q": "which violin does the emperor tune", "answer": "unknown", "sources": [], "type": "nobody_said"}]))
    with patch.object(lore_find, "verdict", return_value="BLIND"):
        code, out = self.ask("score")
    self.assertEqual(code, 0, out)
    self.assertIn("MISS", out)


def t_embedding_failure_preserves_last_answer(self):
    old = LI.tip(self.rm)
    self.write(self.rm, "design/story.md", STORY + "\n## The comet\n\nA comet comes.\n")
    self.commit(self.rm, "a comet")
    with patch.object(LM, "Embedder", side_effect=RuntimeError("embedding stopped")):
        with self.assertRaisesRegex(RuntimeError, "embedding stopped"):
            LI.refresh(self.rm)
    commit = LI.meta(LI.open_file()).get("rm")
    _, out = self.ask("tell me of Glowglass Kiln")
    self.assertEqual(commit, old)
    self.assertIn("THE LAST REFRESH BROKE", out)
    self.assertIn("embedding stopped", out)
    self.assertIn("a Hutt town", out)


def t_damaged_model_falls_back_and_setup_repairs_it(self):
    from types import SimpleNamespace
    with tempfile.TemporaryDirectory() as folder:
        with patch.dict(os.environ, {"RM_LORE_HOME": folder}), patch.object(LM, "missing", return_value=""):
            os.environ.pop("RM_LORE_CARD", None)
            model = Path(folder, "models/embed/model_quantized.onnx")
            model.parent.mkdir(parents=True)
            model.write_bytes(b"broken")
            onnx = SimpleNamespace(SessionOptions=lambda: SimpleNamespace(add_session_config_entry=lambda *a: None),
                                   InferenceSession=lambda *a, **k: (_ for _ in ()).throw(ValueError("truncated")))
            with patch.dict(sys.modules, {"onnxruntime": onnx, "tokenizers": SimpleNamespace()}), patch.object(
                    LM, "model_dir", return_value=str(model.parent)):
                with self.assertRaisesRegex(LM.CouldNotLook, "truncated"):
                    LM.Model("embed")
            data = b"repaired"
            with patch.object(LM, "MODELS", {"embed": ("test/embed", "revision", {"model_quantized.onnx": LM.hashlib.sha256(data).hexdigest()})}), patch.object(
                    LM, "model_dir", return_value=str(model.parent)), patch.object(
                    LM, "_make_python"), patch.object(LM.urllib.request, "urlopen", return_value=io.BytesIO(data)):
                LM.setup()
            self.assertEqual(model.read_bytes(), data)


def t_an_alias_finds_facts_written_under_a_shorter_name(self):
    # Danger: finding a faction's introduction under its formal name can hide a
    # separate ruling which uses only its everyday name. The pair model here
    # knows the everyday name, as the real model does for unfamiliar aliases.
    distractions = ''.join('- Rule %d about crew and guests. [STORY:3]\n' % i for i in range(10))
    page = PAGE.replace("## Keys", '- The Zor are desert nomads. [STORY:3]\n'
                        '- A Zor cannot become crew. [STORY:3]\n' + distractions + '\n## Keys')
    names = NAMES + [{"name": "The People of the Dunes", "kind": "people",
                      "names": ["The People of the Dunes", "Sand Folk", "Zor"],
                      "asked_as": [], "what": "Desert nomads.",
                      "from": [{"page": "the_world.md", "words": "The Zor are desert nomads"}],
                      "links": [], "not_the_same_as": []}]
    self.write(self.rm, "design/truestore/the_world.md", page)
    self.write(self.rm, "design/truestore/names/names.jsonl", self.lines(names))
    self.commit(self.rm, "everyday name")
    LI.refresh(self.rm)

    class EverydayPairs:
        def scores(self, question, texts):
            return [12.0 if "zor" in question.lower() and "cannot become crew" in text else
                    8.0 if "about crew and guests" in text else -9.0 for text in texts]

    with patch.object(LM, "Pairs", EverydayPairs):
        code, text = self.ask("Can Sand Folk become crew?")
    self.assertIn("A Zor cannot become crew", self.part(text, "true"), text)


def t_two_common_aliases_can_identify_one_thing(self):
    # One common occupation must not drag an unrelated named people into an
    # answer. Two of that people's attested aliases together disambiguate it.
    people = {"name": "The Alder", "kind": "people",
              "names": ["The Alder", "the masons", "the artisans"], "asked_as": [],
              "what": "The old builders.",
              "from": [{"page": "the_world.md", "words": "a Hutt town"}],
              "links": [], "not_the_same_as": []}
    self.write(self.rm, "design/truestore/names/names.jsonl", self.lines([people]))
    self.commit(self.rm, "common aliases")
    LI.refresh(self.rm)
    db = LI.open_file()
    with patch.object(lore_find, "_plain_word", side_effect=lambda db, n: n in ("the masons", "the artisans")):
        self.assertFalse(lore_find.by_name(db, "Where do masons live?"))
        found = lore_find.by_name(db, "Were those artisans also masons? verify their customs")
    self.assertEqual([r.who for r in lore_find._load(db, found).values()], ["The Alder"])


def t_answer_explains_the_authority_of_its_marks(self):
    # A worker must be able to tell an authorised delegated choice from an
    # unapproved proposal, without treating both as the user's ruling.
    _, text = self.ask("Kiln")
    explanation = next((line for line in text.splitlines() if line.startswith("Reading the marks:")), "")
    self.assertRegex(explanation, r"RULED.*unmarked.*(?:user|shipped)")
    self.assertRegex(explanation, r"DELEGATED.*[Bb]uild on it.*not.*user")
    self.assertRegex(explanation, r"PROPOSED.*not approved.*build nothing")
    self.assertRegex(explanation, r"\bOPEN: undecided\b")
    self.assertIn("design/truestore/INDEX.md:13", explanation)


def t_a_compound_question_keeps_its_nearest_evidence(self):
    # A compound question can match one fact strongly and its second fact much
    # less strongly. Hiding the second fact makes a correct partial answer look
    # complete. These scores reproduce that observed rank/filter failure.
    first = lore_find.Row(id=1, kind="truth", head="The Kiln: Town", text="The Kiln is a Hutt town.", more={}, score=14)
    second = lore_find.Row(id=2, kind="truth", head="The Kiln: Trade", text="The Kiln imports water.", more={}, score=-2)
    got = {"parts": {p: [] for p in lore_find.PARTS}, "blind": [], "old": 0, "meta": {},
           "question": "Who built the Kiln, and what does it import?"}
    got["parts"]["true"] = [first, second]
    self.assertIn(second, lore.shown(got)["true"])
    self.assertIn(second, lore.shown(got, more=True)["true"])
    got["question"] = "Has anyone settled whether the Kiln is a town or whether it imports water?"
    self.assertIn(second, lore.shown(got)["true"])
    got["question"] = "Can a visitor buy a lamp or gather water?"
    self.assertIn(second, lore.shown(got)["true"])
    got["question"] = "For the Kiln, are the lamps, the walls and the houses still being built?"
    self.assertIn(second, lore.shown(got)["true"])
    # The printed scope matters: an unrelated biome's local rule is not a
    # universal rule about every place mentioned in the compound question.
    self.assertIn("The Kiln: Trade", lore.line_of(second))


def t_unresolved_cases_are_searched_as_open(self):
    # The conflict register is intentionally not a pinned facts page. Excluding
    # it altogether hides the warning that a nearby confident statement has an
    # unresolved competing source.
    path = "design/truestore/OPEN_CONFLICTS.md"
    self.write(self.rm, path, '# Open conflicts\n\n## The Kiln wall\n\n'
               '- 2026-08-01: "The Kiln wall is glass."\n'
               '- 2026-12-01: "The Kiln wall is stone."\n'
               '- Whether these refer to the same wall remains unresolved.\n')
    self.commit(self.rm, "unresolved wall")
    LI.refresh(self.rm)
    db = LI.open_file()
    rows = db.execute('SELECT r.mark, r.text FROM row r JOIN src s ON s.id=r.src WHERE s.path=?', (path,)).fetchall()
    self.assertTrue(rows, "The conflict register was not searched")
    self.assertTrue(all(mark == "OPEN" for mark, _ in rows), rows)
    _, text = self.ask("What is the Kiln wall made of?")
    self.assertIn("The Kiln wall is stone", self.part(text, "open"), text)
    self.assertNotIn("The Kiln wall is stone", self.part(text, "true"), text)


def t_score_does_not_credit_only_half_an_answer(self):
    import lore_score
    first = {"file": "design/truestore/the_world.md", "words": "The Kiln is a Hutt town"}
    second = {"file": "design/truestore/the_world.md", "words": "The Kiln imports water"}
    q = {"type": "plain", "sources": [first, second], "requires": [[first], [second]]}
    town = lore_find.Row(kind="truth", path=first["file"], text=first["words"], mark="RULED")
    trade = lore_find.Row(kind="truth", path=second["file"], text=second["words"], mark="RULED")
    self.assertFalse(lore_score.judge(q, {"true": [town]}, False)[0])
    self.assertTrue(lore_score.judge(q, {"true": [town, trade]}, False)[0])
    q["requires"] = [[dict(first, part="open")]]
    self.assertFalse(lore_score.judge(q, {"true": [town, trade]}, False)[0])
    # A long owner message can have several retrieved pieces. Its id alone
    # cannot prove that the piece containing the answer was printed.
    owner = lore_find.Row(kind="his", who="same-message", text="An unrelated opening sentence.", more={})
    self.assertFalse(lore_score.holds(owner, {"id": "same-message", "words": "The Kiln imports water"}))


def t_a_named_topic_brings_its_open_cases(self):
    # Global ranking can prefer many unrelated uses of "open" over an actual
    # unresolved fact on the named topic's canonical page.
    page = PAGE.replace("## Keys", '- OPEN: The sealed courtyard has no agreed colour. [STORY:3]\n\n## Keys')
    distractions = '# Other questions\n\nWhat is true now.\n\n## Questions\n\n' + ''.join(
        '- OPEN: Kiln question %d remains unresolved. [STORY:3]\n' % i for i in range(20)) + '\n## Keys\n\n| STORY | `design/story.md` |\n'
    self.write(self.rm, "design/truestore/the_world.md", page)
    self.write(self.rm, "design/truestore/other.md", distractions)
    self.write(self.rm, "design/truestore/other.lock.json", '{"statements": []}')
    self.commit(self.rm, "open cases")
    LI.refresh(self.rm)
    _, text = self.ask("What remains open about Glowglass Kiln?")
    self.assertIn("The sealed courtyard has no agreed colour", self.part(text, "open"), text)


def t_nearest_facts_keep_their_local_context(self):
    # Return only two anchors from retrieval. Their neighbours must come from
    # local context and retain their own authority marks.
    page = PAGE.replace("## Keys", """## Trade

- The town exports salt. [STORY:3]
- The town imports water. [STORY:3]
- PROPOSED: Trade could move to the docks. [STORY:3]

## Gardens

- The courtyard grows figs. [STORY:3]
- OPEN: Who tends the courtyard. [STORY:3]
- OPEN: Whether the courtyard has a well. [STORY:3]

## Keys""")
    self.write(self.rm, "design/truestore/the_world.md", page)
    self.commit(self.rm, "local context")
    LI.refresh(self.rm)
    with contextlib.closing(LI.open_file()) as db:
        anchors = [i for i, in db.execute(
            "SELECT id FROM row WHERE kind='truth' AND "
            "(text LIKE '%town imports water%' OR text LIKE '%Who tends the courtyard%')")]

        class AnchorMatches:
            packs = {"near": True, "design": True}

            def near(self, question, part, most):
                return [(anchor, .9) for anchor in anchors] if part == "near" else []

        self.assertEqual(len(anchors), 2)
        with patch.object(lore_find, "by_word", return_value=[]), patch.object(lore_find, "by_name", return_value={}):
            got = lore_find.find("What does the town import and who tends the courtyard?", db, AnchorMatches(), ToyPairs())

    text = lore.answer(got["question"], got, more=True)
    for words, part, other in (
            ("The town exports salt", "true", "open"),
            ("Trade could move to the docks", "open", "true"),
            ("The courtyard grows figs", "true", "open"),
            ("Whether the courtyard has a well", "open", "true")):
        with self.subTest(neighbour=words):
            self.assertIn(words, self.part(text, part), text)
            self.assertNotIn(words, self.part(text, other), text)


def t_each_clause_can_retrieve_a_distant_fact(self):
    # Whole-question word/meaning ranks can be filled by the first topic;
    # the second fact may be in another section, beyond adjoining context.
    page = PAGE.replace("## Keys", '## Other\n\n' + ''.join('- Other hint %d. [STORY:3]\n' % i for i in range(6)) + '\n## Imports\n\n- The town imported sparkling nightdew. [STORY:3]\n\n## Keys')
    self.write(self.rm, "design/truestore/the_world.md", page)
    self.commit(self.rm, "distant answer")
    LI.refresh(self.rm)
    db = LI.open_file()
    anchor = db.execute("SELECT id FROM row WHERE kind='truth' AND text LIKE 'The Kiln was%'").fetchone()[0]
    drink = db.execute("SELECT id FROM row WHERE kind='truth' AND text LIKE '%sparkling nightdew%'").fetchone()[0]
    hints = [i for i, in db.execute("SELECT id FROM row WHERE kind='truth' AND text LIKE 'Other hint%'")]
    class CrowdedMatch:
        packs = {"near": True, "design": True}
        def near(self, question, part, most):
            return [(anchor, .9)] if part == "near" else []
    def crowded_words(db, words, kinds, most, marks=None):
        if kinds != ("truth",) or marks != ():
            return []
        return hints + [drink] if "drink" in words and "district" not in words else [anchor]
    with (patch.object(lore_find, "by_word", side_effect=crowded_words),
          patch.object(lore_find, "by_name", return_value={}),
          patch.object(lore_find, "_join", side_effect=lambda lists, most: [anchor] if any(lists) else [])):
        got = lore_find.find("What district fell and what drink did it import?", db, CrowdedMatch(), ToyPairs())
    db.close()
    self.assertIn("sparkling nightdew", self.part(lore.answer(got["question"], got), "true"))


def main():
    suite = unittest.TestSuite()
    for test in (t_another_name_finds_the_line, t_an_alias_finds_facts_written_under_a_shorter_name,
                 t_two_common_aliases_can_identify_one_thing,
                 t_answer_explains_the_authority_of_its_marks,
                 t_a_compound_question_keeps_its_nearest_evidence,
                 t_unresolved_cases_are_searched_as_open,
                 t_score_does_not_credit_only_half_an_answer,
                 t_a_named_topic_brings_its_open_cases,
                 t_nearest_facts_keep_their_local_context,
                 t_each_clause_can_retrieve_a_distant_fact,
                 t_a_newer_ruling_stands_before_an_older_one,
                 t_three_answers_are_kept_apart,
                 t_each_line_names_its_source,
                 t_old_text_is_only_a_count,
                 t_a_proposal_is_never_under_what_is_true,
                 t_only_the_changed_parts_are_read_again,
                 t_a_question_never_waits_for_a_refresh,
                 t_a_landing_starts_the_refresh,
                 t_another_repo_never_makes_the_file,
                 t_one_fact_on_two_pages_is_printed_once,
                 t_a_new_form_makes_a_new_file,
                 t_a_clone_with_no_origin_main_could_not_look,
                 t_a_brief_names_the_command,
                 t_a_broken_refresh_leaves_the_old_file,
                 t_a_names_row_that_rests_on_nothing_is_told,
                 t_an_open_line_needs_its_questions,
                 t_a_search_through_git_history_is_sent_to_lore,
                 t_a_thing_on_a_replaced_line_brings_the_new_line_only,
                 t_a_question_reads_one_state_of_the_file,
                 t_a_long_first_embedding_keeps_its_work,
                 t_launcher_uses_the_setup_home, t_failed_fresh_search_reports_why,
                 t_exact_settlement_name_can_answer_without_models, t_missing_asked_page_reports_why,
                 t_short_game_description_is_exported, t_score_does_not_credit_a_blind_look,
                 t_embedding_failure_preserves_last_answer, t_damaged_model_falls_back_and_setup_repairs_it):
        world = World()
        world.test = test
        suite.addTest(world)
    done = unittest.TextTestRunner().run(suite)
    print("%s: %d tests" % ("PASS" if done.wasSuccessful() else "FAIL", done.testsRun))
    return 0 if done.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
