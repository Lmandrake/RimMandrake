#!/usr/bin/env python3
"""selftest_truestore.py: each promise of design/specs/2026-12-23-truestore-in-use/boundary.md, by name.

Offline: a throwaway tree with a small Jawa page and its source, a throwaway state folder, a temp Conductor log."""
import contextlib
import datetime as dt
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
RIMFLOW = os.path.join(REPO, "src", "RimMandrake", "rimflow")
for _p in (HERE, RIMFLOW):
    if _p not in sys.path:
        sys.path.insert(0, _p)
sys.dont_write_bytecode = True
os.environ["RM_UNDER_SELFTEST"] = "1"
TMP = tempfile.TemporaryDirectory(prefix="truestore_")
os.environ["RM_DISPATCHER_STATE"] = os.path.join(TMP.name, "state")
import truestore_page as TP  # noqa: E402
import truestore as TS  # noqa: E402
import truestore_words as TW  # noqa: E402

FAILS = []
REAL_NAMES = TS.names_everywhere
TS.names_everywhere = lambda root: []       # the throwaway trees are no git repo; t_an_old_name_is_told uses the real one
TW.daily = lambda root, now: ([], {"owed": [], "faults": 0}, 0)     # the throwaway trees hold no store of his words (selftest_truestore_words.py)
JAWA = "design/truestore/jawa_clan.md"
IT = "RIMMANDRAKE_WRITE_JAWA_GREETINGS_FOR_THE_CREW"
LORE = ["# Lore", "Six founders.", "Nine gods.", "The end."]


def chk(cond, what):
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def write(root, rel, text):
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return path


def page(root, name, statement="The clan has six founders. [LORE:2]"):
    path = write(root, "%s/%s" % (TP.PAGES, name),
                 "# A page\n\n- %s\n\n## Keys\n\n| key | file |\n|---|---|\n| LORE | `design/lore.md` |\n" % statement)
    TP.pin(path, root)
    return path


def tree(*names):
    root = tempfile.mkdtemp(dir=TMP.name)
    write(root, "design/lore.md", "\n".join(LORE) + "\n")
    for name in names or ("jawa_clan.md",):
        page(root, name)
    return root


def quiet(fn, *a, **k):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = fn(*a, **k)
    return rc, out.getvalue()


def git(root, *a):
    return subprocess.run(["git", "-C", root, "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True,
                          capture_output=True, text=True).stdout.strip()


def t_a_job_with_no_page_gets_no_word():
    import detached_helper as D
    root = tree()
    for item, brief in (("RIMMANDRAKE_REPAIR_THE_SEAT_STATUS_LINE", "The status line of the seat is late."),
                        ("RIMMANDRAKE_DRAW_THE_LONG_SHADE", "The Long Shade needs a picture.")):
        chk(TS.brief_text(item, "", brief, root) == "" and "design/truestore" not in D.direct_message(brief, item, "BENCH", root),
            "no word about pages for %s" % item)
    chk(TS.brief_text(IT, "", "", tempfile.mkdtemp(dir=TMP.name)) == "", "no word in a clone that holds no page")


def t_a_biome_is_found_by_its_mod():
    root = tree("biome_long_shade.md", "biomes_overview.md", "biome_warscar.md", "biome_the_rot.md")
    shade = ["design/truestore/biome_long_shade.md", "design/truestore/biomes_overview.md"]
    for name in ("LongShade", "The Long Shade is dark", "RIMMANDRAKE_FIX_LONG_SHADE_LIGHT", "RIMMANDRAKE_FIX_LONGSHADE_LIGHT",
                 "LongShadeReview002"):
        chk(TS.pages_for(name, "", root) == shade, "%s gives its page, then the page of all biomes" % name)
    chk(TS.pages_for("Scarlands", "", root)[0].endswith("biome_warscar.md"), "the Scarlands mod gives the Warscar page")
    chk(TS.pages_for("Meat that starts to rot", "", root) == [], "a common word is no biome")


def t_the_job_s_name_decides_before_the_brief():
    root = tree("jawa_clan.md", "biome_stillsand.md", "the_game.md")
    chk(TS.pages_for(IT, "It is hot in the Stillsand. The Stillsand is wide.", root) == [JAWA],
        "a subject that only the brief names adds nothing to a named job")
    chk(TS.pages_for("RIMMANDRAKE_KEEP_A_PLACE_IN_THE_GAME_QUEUE", "Keep its place.\nOne run of Stillsand waited.", root) == [],
        "THE_GAME in a ticket and one mention in a brief are no subject")
    chk(TS.pages_for("RIMMANDRAKE_CARRY_HIS_ANSWERS", "Carry his answers into the Stillsand page.\nMore.", root)
        == ["design/truestore/biome_stillsand.md"], "a nameless job takes the subject of its brief's first line")
    chk(TS.pages_for("RIMMANDRAKE_CARRY_HIS_ANSWERS", "Carry them.\nEdit src/RimMandrake/Stillsand/a.cs\n"
                     "and src/RimMandrake/Stillsand/b.cs", root) == ["design/truestore/biome_stillsand.md"],
        "a nameless job takes the mod whose files its brief names")
    chk(TS.pages_for("RIMMANDRAKE_CARRY_HIS_ANSWERS", "Carry them.\nRead design/Jawa/a.md and design/Jawa/b.md", root) == [],
        "the folder design/Jawa is no subject")


def t_a_fresh_start_role_gets_no_page():
    import detached_helper as D
    root = tree()
    brief = "You are a blind judge. Judge the Jawa crew."
    chk("design/truestore" not in D.brief_message(brief, IT, "BENCH", root), "a blind judge gets no page")
    chk("design/truestore" not in D.brief_message("Judge it.", IT, "BENCH", root, env={"RM_FRESH_ROLE": "fresh reader"}),
        "a role named on the launch gets no page")


def t_a_long_unbroken_text_costs_no_minutes():
    """A brief with 150 KB in one unbroken run (a table row, coded data) held a launch for more than 100 s (2026-12-28)."""
    import re
    import subprocess
    code = "import sys; sys.path.insert(0, %r); import truestore as T; assert T._PATH.sub(' ', 'x' * 150000 + ' a/b c') == 'x' * 150000 + '   c'" % HERE
    try:
        # budget: danger=the quadratic scan, over 60 s for this text; the linear one takes 0.01 s
        rc = subprocess.run([sys.executable, "-c", code], capture_output=True, timeout=20).returncode
    except subprocess.TimeoutExpired:
        rc = "over 20 s"
    chk(rc == 0, "a long unbroken text is read in one pass (%s)" % rc)
    old = re.compile(r"[\w.~-]*/[\w./~<>*-]+")
    for text in ("see src/RimMandrake/Kept/a.py, ~/dev/x and /abs/p", "a//b a/ /", "x<a/b>c/d *a/b", "(src/Mods/Kept)/z"):
        chk(TS._PATH.findall(text) == old.findall(text), "the paths found in %r are the same as before" % text)


def t_a_red_page_says_so_in_the_brief():
    root = tree()
    chk("RED" not in TS.brief_text(IT, "", "", root), "a green page is only named")
    write(root, "design/lore.md", "# Lore\nFive founders.\n")
    text = TS.brief_text(IT, "", "", root)
    chk(JAWA in text and "RED" in text and "design/lore.md:2" in text, "a red page is named with its changed source line")


def t_a_launch_never_fails_on_the_pages():
    import detached_helper as D
    root = tree()
    with patch.object(TS, "pages_for", side_effect=ValueError("broken")):
        text = D.direct_message("Write.", IT, "BENCH", root)
    chk("TRUESTORE PAGES: could not look" in text and "broken" in text, "the brief goes out and says could not look")


def t_one_log_line_for_a_changed_source():
    root, out = tree(), tempfile.mkdtemp(dir=TMP.name)
    log, now = os.path.join(out, "log.md"), dt.datetime(2026, 12, 24, 15, 0, tzinfo=dt.timezone.utc)
    daily = lambda t, **k: quiet(TS.daily, root, out, log, now=t, **k)  # noqa: E731
    daily(now)
    chk(not os.path.exists(log), "a green day writes no line")
    write(root, "design/lore.md", "# Lore\nFive founders.\nNine gods.\nThe end.\n")
    daily(now + dt.timedelta(hours=1))
    chk(not os.path.exists(log), "the same day is not checked twice")
    daily(now + dt.timedelta(days=1))
    daily(now + dt.timedelta(days=1, minutes=30))
    with open(log, encoding="utf-8") as fh:
        lines = [x for x in fh.read().splitlines() if x.strip()]
    chk(len(lines) == 1, "one planted change gives one log line: %r" % lines)
    chk(all(x in lines[0] for x in (JAWA, "design/lore.md:2", "Five founders.")),
        "the line names the page, the source line and what it says now")
    import truestore_sweep as S
    seen = []
    with patch.object(TS, "daily", side_effect=lambda *a, **k: seen.append(a) or 0), \
            patch.object(S, "run", return_value=2):
        rc = S.main(["run", "--repo", root, "--out", out, "--conductor-log", log])
    chk(rc == 2 and seen and seen[0][0] == root and seen[0][2] == log,
        "truestore_sweep.py run, the half-hour timer, runs the daily check and keeps its own exit code")
    ran = []
    with patch.object(TS, "daily", return_value=2), patch.object(S, "run", side_effect=lambda *a, **k: ran.append(a) or 0):
        rc2 = S.main(["run", "--repo", root, "--out", out, "--conductor-log", log])
    chk(rc2 == 2 and len(ran) == 1, "truestore_sweep.py run returns 2 when daily returns 2 even if sweep returns 0")
    err = io.StringIO()
    with contextlib.redirect_stderr(err), \
            patch.object(TS, "daily", side_effect=RuntimeError("boom")), \
            patch.object(S, "run", side_effect=lambda *a, **k: ran.append(a) or 0):
        rc3 = S.main(["run", "--repo", root, "--out", out, "--conductor-log", log])
    chk(rc3 == 2 and len(ran) == 2 and "COULD NOT LOOK" in err.getvalue(),
        "truestore_sweep.py run still runs the sweep and returns 2 when daily raises")


def t_a_page_that_cannot_be_read_is_told():
    root, out = tree(), tempfile.mkdtemp(dir=TMP.name)
    log = os.path.join(out, "log.md")
    write(root, "design/truestore/jawa_clan.lock.json", "{")
    rc, _ = quiet(TS.daily, root, out, log)
    with open(log, encoding="utf-8") as fh:
        text = fh.read()
    with open(os.path.join(out, "truestore.json"), encoding="utf-8") as fh:
        saved = json.load(fh)
    chk(rc == 2 and "COULD NOT LOOK" in text and "jawa_clan" in text, "an unreadable lock is told, exit 2")
    chk(saved.get("pages", {}).get(JAWA) == "could not look",
        "the daily reading records could not look, never green: %r" % saved)


def t_a_source_in_another_repo_is_read_at_its_origin_main():
    # Archmagi 2026-12-23: ~/hansolo stood behind its origin, and four true pages were told as red ("is gone")
    base, root = tempfile.mkdtemp(dir=TMP.name), tempfile.mkdtemp(dir=TMP.name)
    seed, stale, bare = (os.path.join(base, x) for x in ("seed", "stale", "bare.git"))
    os.makedirs(seed)
    git(seed, "init", "-qb", "main")
    write(seed, "README", "x\n")
    git(seed, "add", "README")
    git(seed, "commit", "-qm", "one")
    git(base, "clone", "-q", "--bare", seed, bare)
    git(base, "clone", "-q", bare, stale)
    cited = os.path.join(stale, "concepts", "Jawa", "DEEP.md")
    full = write(root, JAWA, "# A page\n\n- The clan has six founders. [DEEP:2]\n\n## Keys\n\n| key | file |\n|---|---|\n"
                             "| DEEP | `%s` |\n" % cited)
    write(stale, "concepts/Jawa/DEEP.md", "\n".join(LORE) + "\n")
    TP.pin(full, root)

    def land(text):
        write(seed, "concepts/Jawa/DEEP.md", text)
        git(seed, "add", "concepts")
        git(seed, "commit", "-qm", "deep")
        git(seed, "push", "-q", bare, "main")
        git(stale, "fetch", "-q")

    def day():
        out = tempfile.mkdtemp(dir=TMP.name)
        rc, _ = quiet(TS.daily, root, out, os.path.join(out, "log.md"))
        with open(os.path.join(out, "truestore.json"), encoding="utf-8") as fh:
            return rc, json.load(fh)["pages"][JAWA]
    chk(day() == (0, "green"), "a source that its repo has not landed yet is read from the disk")
    land("\n".join(LORE) + "\n")
    os.remove(cited)
    chk(day() == (0, "green") and "RED" not in TS.brief_text(IT, "", "", root),
        "a checkout behind its origin does not make a true page red")
    write(stale, "concepts/Jawa/DEEP.md", "\n".join(LORE) + "\n")
    land("# Lore\nFive founders.\n")
    chk(day() == (0, "red") and "RED" in TS.brief_text(IT, "", "", root),
        "a source changed on origin/main is red in daily and brief, though the old checkout still holds the old text")
    shutil.rmtree(stale)
    chk(day() == (2, "could not look"), "a machine without the other repo could not look: neither green nor red")


def t_a_ruled_line_whose_source_holds_no_words_of_his_is_red():
    # 2026-12-24: an agent's history of the ship stood RULED for four months. This is the daily check's view of the rule;
    # selftest_truestore_page.py holds the marks and the ledger rows
    root, out = tempfile.mkdtemp(dir=TMP.name), tempfile.mkdtemp(dir=TMP.name)
    write(root, "design/lore.md", "Owner's ruling: six founders.\nHe said: \"Nine gods.\"\n")
    full = write(root, JAWA, "# A page\n\n%s\n\n- The clan has six founders. [LORE:1]\n- Nine gods. [LORE:2]\n\n## Keys\n\n"
                             "| key | file |\n|---|---|\n| LORE | `design/lore.md` |\n" % TP.HIS_WORDS_ONLY)
    TP.pin(full, root)
    quiet(TS.daily, root, out, os.path.join(out, "log.md"))
    with open(os.path.join(out, "log.md"), encoding="utf-8") as fh:
        log = fh.read()
    chk("no cited line holds his own words: The clan has six founders." in log, "the paraphrase is told: %s" % log)
    chk("his own words: Nine gods" not in log, "the line with his quotation is not told")
    chk(TP.HIS_WORDS_ONLY in "\n".join(TP.read_lines(os.path.join(TP.REPO, "design/truestore/the_ship.md"))),
        "the ship's page is held to the rule")


def t_a_key_may_name_a_retired_file():
    import publish as P
    root = tree()
    git(root, "init", "-q")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "base")
    git(root, "tag", "old-designs")
    base, path = git(root, "rev-parse", "HEAD"), os.path.join(root, JAWA)
    chk(quiet(TP.main, ["retire", "design/lore.md", "--root", root])[0] == 0, "retire changes the key")
    git(root, "rm", "-q", "design/lore.md")
    git(root, "commit", "-qam", "retired")
    head = git(root, "rev-parse", "HEAD")
    chk(not TP.findings(path, root)[0], "the page stays green when its source left the live tree")
    P.PROSE_RANGE[:] = [base, head, head]
    try:
        chk(quiet(P.truestore_after, root)[1] == "", "the landing that retires the file warns of nothing")
    finally:
        P.PROSE_RANGE[:] = []
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    write(root, JAWA, text.replace("old-designs:design/lore.md", "old-designs:design/never.md"))
    chk(TP.findings(path, root)[0], "a file that is not at the tag is red")


def t_a_landing_that_changes_a_cited_line_warns():
    import publish as P
    root = tree()
    write(root, "other.md", "a\n")
    git(root, "init", "-q")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "base")
    base = git(root, "rev-parse", "HEAD")

    def after(a, b):
        P.PROSE_RANGE[:] = [a, b, b]
        try:
            return quiet(P.truestore_after, root)
        finally:
            P.PROSE_RANGE[:] = []
    write(root, "other.md", "b\n")
    git(root, "commit", "-qam", "other")
    other = git(root, "rev-parse", "HEAD")
    chk(after(base, other)[1] == "", "a landing that touches no cited file prints nothing")
    write(root, "design/lore.md", "# Lore\nFive founders.\n")
    git(root, "commit", "-qam", "lore")
    lore = git(root, "rev-parse", "HEAD")
    write(root, "design/lore.md", "\n".join(LORE) + "\n")      # the landed text decides, not the working tree
    rc, text = after(other, lore)
    chk(rc is None and "WARNING" in text and JAWA in text and "design/lore.md:2" in text, "the red page is shown: %r" % text)
    git(root, "checkout", "--", "design/lore.md")
    git(root, "mv", "design/lore.md", "design/lore_moved.md")
    git(root, "commit", "-qm", "move lore")
    moved = git(root, "rev-parse", "HEAD")
    rc_mv, text_mv = after(lore, moved)
    chk(rc_mv is None and "WARNING" in text_mv and JAWA in text_mv and "design/lore.md:2 is gone" in text_mv,
        "renaming a cited file still warns that the page is red: %r" % text_mv)
    with patch.object(TS, "after_publish", side_effect=ValueError("broken")):
        chk("COULD NOT LOOK" in after(other, lore)[1], "a check that breaks says so and stops nothing")
    with open(P.__file__, encoding="utf-8") as fh:
        chk("            truestore_after(toplevel())" in fh.read(), "publish.main runs it after the landing")


END = """
import json, sys
import selftest_detached_end_record as E
E.end("truestore", report="STATUS: DONE\\nTRUESTORE PAGE: jawa_clan.md | NOT THERE: who may marry\\n", rec_over={"brief_file": sys.argv[1]})
print(json.dumps([m for r in E.DH._truestore().answers() for m in r["missing"]]))
"""


def t_a_cited_ticket_is_read_where_it_stands_now():
    live, closed = "infrastructure/state/items/THE_CLAN_1.md", "infrastructure/state/items/closed/THE_CLAN_1.md"
    root = tree()
    write(root, live, "\n".join(LORE) + "\n")
    with open(os.path.join(root, JAWA), encoding="utf-8") as fh:
        text = fh.read()
    TP.pin(write(root, JAWA, text.replace("design/lore.md", live)), root)
    git(root, "init", "-q")

    def landed(what):
        git(root, "add", "-A")
        git(root, "commit", "-qm", what)
        return git(root, "rev-parse", "HEAD")
    cites = landed("the page cites a ticket")
    os.makedirs(os.path.dirname(os.path.join(root, closed)))
    git(root, "mv", live, closed)
    shut = landed("close the ticket")
    chk(not TP.findings(os.path.join(root, JAWA), root)[0], "a page stays green when a ticket that it cites closes")
    chk(TS.after_publish(root, cites, shut, shut) == "", "the close of a cited ticket warns of nothing")
    chk(TS.after_publish(root, shut, cites, cites) == "", "nor does its reopen")
    write(root, closed, "# Lore\nFive founders.\n")
    edited = landed("edit the closed ticket")
    text = TS.after_publish(root, shut, edited, edited)
    chk("WARNING" in text and "THE_CLAN_1.md:2" in text, "an edit of a closed ticket that a page cites warns: %r" % text)
    git(root, "rm", "-q", closed)
    chk(TP.findings(os.path.join(root, JAWA), root)[0], "a ticket in neither folder is red")


def t_the_form_check_asks_for_the_line():
    import job_result as JR
    root = tree()
    with_page = write(root, "b1.md", "Write.\n" + TS.brief_text(IT, "", "", root))
    without = write(root, "b2.md", "Write.\n")
    asked = lambda text, b: JR.truestore_errors(text, {"RM_BRIEF": b})  # noqa: E731
    got = asked("STATUS: DONE\n", with_page)
    chk(len(got) == 1 and JAWA in got[0] and "add a line" in got[0], "the check asks for the missing line: %r" % got)
    chk(asked("TRUESTORE PAGE: %s | NOT THERE: nothing\n" % JAWA, with_page) == [], "an answered page is asked for nothing")
    chk(asked("STATUS: DONE\n", without) == [] and JR.truestore_errors("x", {}) == [], "no page, no question")
    # multi-page brief: answering one page still asks for the other
    two_root = tree("biome_long_shade.md", "biomes_overview.md")
    shade, over = "design/truestore/biome_long_shade.md", "design/truestore/biomes_overview.md"
    two_brief = write(two_root, "b3.md", "Write.\n" + TS.brief_text("LongShade", "", "", two_root))
    partial = asked("TRUESTORE PAGE: %s | NOT THERE: nothing\n" % shade, two_brief)
    chk(len(partial) == 1 and over in partial[0] and shade not in partial[0],
        "a multi-page brief asks for each unanswered page: %r" % partial)
    # end-to-end job_result.py check with RM_BRIEF
    base = "\n".join((
        "RESULT: " + IT,
        "STATUS: DONE",
        "SUMMARY: Wrote ten greetings for the Jawa crew.",
        "LANDED: none",
        "ACCEPTANCE: python3 src/RimMandrake/Utils/selftest_truestore.py | RED at before the change | GREEN at 1234567",
        "UNIT: none",
        "STAYS GREEN: none",
        "PROMISE PAGE: none",
        "CHANGED: none",
        "SWITCH: none",
        "LIVE: none",
        "NOT SEEN LIVE: none",
        "UNTESTED: none",
        "DIFFERENT FROM THE TICKET: none",
        "FRESH READ: NOT RUN: selftest fixture",
        "IF IT BREAKS: none",
        "NEXT: none",
    )) + "\n"
    plain_res = write(root, "r_plain.md", base)
    jawa_res = write(root, "r_jawa.md", base + "TRUESTORE PAGE: %s | NOT THERE: nothing\n" % JAWA)
    shade_res = write(two_root, "r_shade.md", base + "TRUESTORE PAGE: %s | NOT THERE: nothing\n" % shade)

    def run_check(res_path, brief_path):
        with patch.dict(os.environ, {"RM_BRIEF": brief_path}):
            return quiet(JR.main, ["check", res_path])
    rc, out = run_check(plain_res, with_page)
    chk(rc == 1 and "MISSING TRUESTORE PAGE" in out and JAWA in out,
        "job_result.py check fails and names the missing page: rc=%s %r" % (rc, out))
    rc, out = run_check(jawa_res, with_page)
    chk(rc == 0, "job_result.py check passes when the named page is answered: rc=%s %r" % (rc, out))
    rc, out = run_check(shade_res, two_brief)
    chk(rc == 1 and "MISSING TRUESTORE PAGE" in out and over in out and shade not in out,
        "job_result.py check fails for the unanswered page of a two-page brief: rc=%s %r" % (rc, out))
    rc, out = run_check(plain_res, without)
    chk(rc == 0, "job_result.py check passes when the brief names no page: rc=%s %r" % (rc, out))


def t_a_repair_is_counted_when_a_red_page_is_pinned():
    root = tree()
    path = os.path.join(root, JAWA)

    def repairs():
        with open(TP.lock_path(path), encoding="utf-8") as fh:
            return len(json.load(fh)["repairs"])
    chk(repairs() == 0, "a new page has no repair")
    page(root, "jawa_clan.md", "The clan began with six founders. [LORE:2]")
    write(root, "design/lore.md", "\n".join(["New first line."] + LORE) + "\n")
    page(root, "jawa_clan.md", "The clan began with six founders. [LORE:3]")
    chk(repairs() == 0, "a reworded page and a line that only moved are no repair")
    write(root, "design/lore.md", "# Lore\nFive founders.\n")
    page(root, "jawa_clan.md", "The clan has five founders. [LORE:2]")
    page(root, "jawa_clan.md", "The clan has five founders. [LORE:2]")
    chk(repairs() == 1, "a red page that is corrected and pinned is one repair, and it stays counted")


def t_one_command_prints_both_counts():
    root, state, runs = tree(), tempfile.mkdtemp(dir=TMP.name), tempfile.mkdtemp(dir=TMP.name)
    lock = os.path.join(root, "design/truestore/jawa_clan.lock.json")
    with open(lock, encoding="utf-8") as fh:
        old = json.load(fh)
    old.pop("repairs")
    write(root, "design/truestore/jawa_clan.lock.json", json.dumps(old))
    rc, text = quiet(TS.count, root, state, runs, far=lambda: ("Archmagi", None, "no route"))
    chk(rc == 0 and text.count("not measured") == 2, "with no reading both counts say not measured: %r" % text)
    chk("Archmagi" in text and "no route" in text, "a machine that did not answer is named")
    page(root, "jawa_clan.md")
    write(root, "design/lore.md", "# Lore\nFive founders.\n")
    page(root, "jawa_clan.md", "Five founders began it. [LORE:2]")
    TS.keep_answer("u1", IT, TS.brief_text(IT, "", "", root), "TRUESTORE PAGE: %s | NOT THERE: who may marry\n" % JAWA, state)
    far = [{"unit": "u9", "pages": [JAWA], "missing": [], "unanswered": [JAWA]}]
    write(runs, "Stillsand-1/truestore/PAGES.json", json.dumps([JAWA]))
    write(runs, "Stillsand-1/outbox/truestore.md", "TRUESTORE PAGE: %s | NOT THERE: how deep the sand is\n" % JAWA)
    write(runs, "Pyrelands-1/truestore/PAGES.json", json.dumps([JAWA]))      # still at work: it owes no answer yet
    _, text = quiet(TS.count, root, state, runs, far=lambda: ("Archmagi", far, ""))
    chk("FACTS NOT FOUND ON A PAGE: 2" in text and "who may marry" in text and "how deep the sand is" in text,
        "the facts of helpers and of HanSolo runs are counted and shown: %r" % text)
    chk("3 runs were given a page" in text and "1 gave no answer" in text, "the runs and the silent ones are counted")
    chk("PAGE REPAIRS: 1" in text and "not measured" not in text, "the repairs are counted")
    # a multi-page run (e.g. a biome + overview) that answered one page is not "gave no answer" or "not measured"
    two = ["design/truestore/biome_long_shade.md", "design/truestore/biomes_overview.md"]
    empty_s, empty_r = tempfile.mkdtemp(dir=TMP.name), tempfile.mkdtemp(dir=TMP.name)
    part_nothing = [{"unit": "u10", "pages": two, "missing": [], "unanswered": [two[1]]}]
    _, t_part0 = quiet(TS.count, root, empty_s, empty_r, far=lambda: ("Archmagi", part_nothing, ""))
    chk("FACTS NOT FOUND ON A PAGE: 0 (1 runs were given a page; 0 gave no answer)" in t_part0,
        "a multi-page run answering one page with nothing is measured, not silent: %r" % t_part0)
    part_fact = [{"unit": "u11", "pages": two, "missing": [{"page": two[0], "fact": "canopy height"}], "unanswered": [two[1]]}]
    _, t_part1 = quiet(TS.count, root, empty_s, empty_r, far=lambda: ("Archmagi", part_fact, ""))
    chk("FACTS NOT FOUND ON A PAGE: 1 (1 runs were given a page; 0 gave no answer)" in t_part1,
        "a multi-page run reporting a fact on one page is not counted as gave no answer: %r" % t_part1)


def t_a_run_from_before_the_rename_is_still_heard():
    root, state, runs = tree(), tempfile.mkdtemp(dir=TMP.name), tempfile.mkdtemp(dir=TMP.name)
    new = "Write.\n" + TS.brief_text(IT, "", "", root)
    old = new.replace(TS.HEAD, "CANON PAGES OF THIS JOB.").replace("design/truestore/", "design/canon_pages/").replace(
        "TRUESTORE PAGE:", "CANON PAGE:")
    line = "CANON PAGE: design/canon_pages/jawa_clan.md | NOT THERE: %s\n"
    chk("canon_pages/" in old and TS.pages_named(old) == [JAWA], "an old brief's pages are read, in the folder they stand in now")
    TS.keep_answer("u1", IT, old, line % "who may marry", state)
    TS.keep_answer("u2", IT, new, line % "nothing", state)
    TS.keep_answer("u3", IT, new, "TRUESTORE PAGE: %s | NOT THERE: the first camp\n" % JAWA, state)
    TS.keep_answer("u_far", IT, "", line % "nothing", state, pages=["design/canon_pages/jawa_clan.md"])
    write(state, "canon_pages/answers.jsonl", json.dumps({"unit": "u0", "item": IT, "pages": ["design/canon_pages/jawa_clan.md"],
          "missing": [{"page": "design/canon_pages/jawa_clan.md", "fact": "the first camp"}], "unanswered": []}) + "\n")
    rows = {r["unit"]: r for r in TS.answers(state)}
    chk(rows["u1"]["missing"] == [{"page": JAWA, "fact": "who may marry"}] and not rows["u1"]["unanswered"],
        "an old line answers an old brief: %r" % rows["u1"])
    chk(not rows["u2"]["unanswered"] and "u0" in rows, "an old line answers a new brief, and the rows kept before are read")
    chk(rows["u0"]["pages"] == [JAWA] and rows["u0"]["missing"] == [{"page": JAWA, "fact": "the first camp"}],
        "a row kept before the rename names the page in its new folder: %r" % rows["u0"])
    chk(rows["u_far"]["pages"] == [JAWA] and rows["u_far"]["unanswered"] == [],
        "a remote run whose caller passed pre-rename pages is answered and stored under the new folder: %r" % rows["u_far"])
    far_old = [{"unit": "u_arch", "item": IT, "pages": ["design/canon_pages/jawa_clan.md"],
                "missing": [{"page": "design/canon_pages/jawa_clan.md", "fact": "the first camp"}], "unanswered": []}]
    _, counted = quiet(TS.count, root, state, runs, far=lambda: ("Archmagi", far_old, ""))
    chk("FACTS NOT FOUND ON A PAGE: 2 (6 runs were given a page; 0 gave no answer)" in counted,
        "count deduplicates the same missing fact across pre-rename and post-rename rows: %r" % counted)
    write(runs, "Rot-1/canon/PAGES.json", json.dumps(["design/canon_pages/jawa_clan.md"]))
    write(runs, "Rot-1/outbox/canon_pages.md", line % "what they drink")
    write(runs, "Rot-1/truestore/PAGES.json", json.dumps([JAWA]))
    write(runs, "Rot-1/outbox/truestore.md", "TRUESTORE PAGE: %s | NOT THERE: what they eat\n" % JAWA)
    got = TS._solo_rows(runs)
    chk(len(got) == 1 and [m["fact"] for m in got[0]["missing"]] == ["what they drink", "what they eat"],
        "a HanSolo run that was at work on the day of the rename is one run with both its answers: %r" % got)
    for name in ("canon_use", "canon_page"):
        r = subprocess.run([sys.executable, os.path.join(HERE, name + ".py"), "--help"], capture_output=True, text=True)
        chk(r.returncode == 0 and "Truestore" in r.stdout, "%s.py, the old name, still runs" % name)
    r = subprocess.run([sys.executable, "-c", "import canon_use; print(canon_use.keep_answer.__module__)"], capture_output=True,
                       text=True, cwd=HERE)
    chk(r.stdout.strip() == "truestore", "a launcher that loaded its code before the rename finds keep_answer: %s" % r.stderr[-200:])


def t_an_old_name_is_told():
    root = tree()
    write(root, "clean.md", "The Truestore says it, and so does canon. Canon paged through. canon_sweep\\latest.json, a noncanon page. Wookieepedia's canon page of the nexu.\n")
    write(root, "conversations/a.md", "the canon pages\n")
    git(root, "init", "-qb", "main")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "base")
    base = git(root, "rev-parse", "HEAD")
    chk(TS.old_names(root) == [], "canon alone, a wiki page and a record of the past are left alone: %r" % TS.old_names(root))
    for text in ("See design/canon_pages/the_game.md.", "Read the canon pages.", "A Canon page says it.", "`CANON PAGE: x`",
                 "run canon_use.py", "canon_page.py pin", "canon_subjects.json", "canon_sweep.py run", "canon_note.py", "def t_a_canon_page_has_a_place"):
        write(root, "living.md", "one\n%s\n" % text)
        git(root, "add", "-A")
        git(root, "commit", "-qm", "x")
        chk([(p, n) for p, n, _ in TS.old_names(root)] == [("living.md", 2)], "red: %s" % text)
    write(root, "living.md", "two\n")
    write(root, "design/canon_pages/new_page.md", "a page\n")
    write(root, "many.md", "a canon page\n" * 12)
    write(root, "src/RimMandrake/Utils/canon_use.py", "import canon_page\n")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "a page in the old folder")
    chk([p for p, _, _ in TS.old_names(root, today="2026-12-25")] == ["many.md"] * 12 + ["design/canon_pages/new_page.md"],
        "a page in the old folder is red by its path; an old file is quiet until its day")
    late = [p for p, _, _ in TS.old_names(root, today="2027-01-08")]
    chk("src/RimMandrake/Utils/canon_use.py" in late, "an old file past its day is red: %r" % late)
    head = git(root, "rev-parse", "HEAD")
    text = TS.after_publish(root, base, head, head)
    chk("WARNING" in text and "many.md:1;" in text and "REPAIR" in text, "a landing that says the old name is told: %r" % text)
    write(root, "other.md", "x\n")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "other")
    chk(TS.after_publish(root, head, git(root, "rev-parse", "HEAD"), git(root, "rev-parse", "HEAD")) == "",
        "a landing that does not say it is told nothing")
    git(root, "rm", "-q", "src/RimMandrake/Utils/canon_use.py")
    git(root, "commit", "-qm", "drop old shim before daily")
    out = tempfile.mkdtemp(dir=TMP.name)
    log = os.path.join(out, "log.md")
    with patch.object(TS, "names_everywhere", REAL_NAMES), patch.dict(os.environ, {"HOME": out}), \
            patch.object(TS, "_now", return_value=dt.datetime(2027, 1, 8, 15, 0, tzinfo=dt.timezone.utc)):
        quiet(TS.daily, root, out, log)
        rc, shown = quiet(TS.main, ["names", "--root", root])
        far, _ = quiet(TS.main, ["names", "--root", out])
    with open(log, encoding="utf-8") as fh:
        text = fh.read()
    chk("OLD NAME" in text and "many.md:10" in text and "and 3 more" in text, "the daily check writes it in the Conductor log: %r" % text)
    chk("many.md:12" in shown and "new_page.md" in shown and "REPAIR" in shown, "names shows every one of them")
    chk((rc, far) == (1, 2), "names ends with 1 for a red and 2 when it could not look: %r" % ((rc, far),))
    # ~/hansolo is checked at origin/main, not its stale checkout
    clean_root = tree()
    write(clean_root, "clean.md", "The Truestore.\n")
    git(clean_root, "init", "-qb", "main")
    git(clean_root, "add", "-A")
    git(clean_root, "commit", "-qm", "clean")
    solo_home = tempfile.mkdtemp(dir=TMP.name)
    solo_seed, solo_bare, solo_dir = (os.path.join(solo_home, x) for x in ("seed", "bare.git", "hansolo"))
    os.makedirs(solo_seed)
    git(solo_seed, "init", "-qb", "main")
    write(solo_seed, "note.md", "The Truestore.\n")
    git(solo_seed, "add", "-A")
    git(solo_seed, "commit", "-qm", "init")
    git(solo_home, "clone", "-q", "--bare", solo_seed, solo_bare)
    git(solo_home, "clone", "-q", solo_bare, solo_dir)
    write(solo_seed, "note.md", "Read the canon pages.\n")
    git(solo_seed, "commit", "-qam", "old name on origin")
    git(solo_seed, "push", "-q", solo_bare, "main")
    git(solo_dir, "fetch", "-q")     # stale checkout still holds "The Truestore."
    with patch.object(TS, "names_everywhere", REAL_NAMES), patch.dict(os.environ, {"HOME": solo_home}):
        rc_solo, shown_solo = quiet(TS.main, ["names", "--root", clean_root])
    chk(rc_solo == 1 and "~/hansolo/note.md:1" in shown_solo,
        "names catches an old name on ~/hansolo origin/main even when its checkout is behind: rc=%s %r" % (rc_solo, shown_solo))
    write(solo_seed, "note.md", "The Truestore.\n")
    git(solo_seed, "commit", "-qam", "clean on origin")
    git(solo_seed, "push", "-q", solo_bare, "main")
    git(solo_dir, "fetch", "-q")
    with patch.object(TS, "names_everywhere", REAL_NAMES), patch.dict(os.environ, {"HOME": solo_home}):
        rc_clean, _ = quiet(TS.main, ["names", "--root", clean_root])
    chk(rc_clean == 0, "names exits 0 once ~/hansolo origin/main is clean: %r" % rc_clean)


def t_a_jawa_job_names_the_jawa_page():
    import detached_helper as D
    root, brief = tree(), "Write ten greetings for the Jawa crew."
    direct = D.direct_message(brief, IT, "BENCH", root)
    chk(JAWA in direct and "before you search" in direct.lower(), "a direct line's brief names the page, to be read first")
    chk(JAWA in D.brief_message(brief, IT, "BENCH", root), "a detached run's brief names the page")
    chk(TS.pages_named(direct) == [JAWA], "the pages of a brief are read back from it")


def t_the_worker_s_answer_is_kept():
    state = tempfile.mkdtemp(dir=TMP.name)
    brief = TS.brief_text(IT, "", "", tree())
    result = "STATUS: DONE\nTRUESTORE PAGE: %s | NOT THERE: who may marry\nTRUESTORE PAGE: %s | NOT THERE: the clan's debt\n" % (JAWA, JAWA)
    TS.keep_answer("u1", IT, brief, result, state)
    TS.keep_answer("u2", IT, brief, "TRUESTORE PAGE: %s | NOT THERE: nothing\n" % JAWA, state)
    TS.keep_answer("u3", IT, brief, "STATUS: DONE\n", state)
    TS.keep_answer("u4", IT, "a brief with no page", "STATUS: DONE\n", state)
    TS.keep_answer("u1", IT, brief, result, state)     # a finish that ran twice
    rows = TS.answers(state)
    chk([r["unit"] for r in rows] == ["u1", "u2", "u3"], "one row for each run that was given a page: %r" % rows)
    chk(rows[0]["missing"] == [{"page": JAWA, "fact": "who may marry"}, {"page": JAWA, "fact": "the clan's debt"}],
        "each missing fact is kept with its page")
    chk(rows[1]["missing"] == [] and rows[1]["unanswered"] == [], "'nothing' is an answer with no fact")
    chk(rows[2]["unanswered"] == [JAWA], "a run with no line gave no answer")
    # the real end of a detached run, on the fixtures of its own selftest (their state folder is their own)
    r = subprocess.run([sys.executable, "-c", END, write(state, "brief.md", brief)], capture_output=True, text=True,
                       cwd=RIMFLOW, env={k: v for k, v in os.environ.items() if k != "RM_DISPATCHER_STATE"})
    got = r.stdout.strip().splitlines()[-1:]
    chk(got and json.loads(got[0]) == [{"page": JAWA, "fact": "who may marry"}],
        "detached_helper.finish keeps the answer of the run's last message: %s %s" % (got, r.stderr[-300:]))


def main():
    for fn in (t_a_job_with_no_page_gets_no_word, t_a_biome_is_found_by_its_mod,
               t_the_job_s_name_decides_before_the_brief, t_a_fresh_start_role_gets_no_page,
               t_a_red_page_says_so_in_the_brief, t_a_launch_never_fails_on_the_pages,
               t_one_log_line_for_a_changed_source, t_a_page_that_cannot_be_read_is_told,
               t_a_source_in_another_repo_is_read_at_its_origin_main,
               t_a_ruled_line_whose_source_holds_no_words_of_his_is_red,
               t_a_key_may_name_a_retired_file, t_a_landing_that_changes_a_cited_line_warns, t_a_cited_ticket_is_read_where_it_stands_now, t_the_form_check_asks_for_the_line, t_a_repair_is_counted_when_a_red_page_is_pinned,
               t_one_command_prints_both_counts,
               t_a_long_unbroken_text_costs_no_minutes, t_a_run_from_before_the_rename_is_still_heard, t_an_old_name_is_told,
                 t_a_jawa_job_names_the_jawa_page,
                 t_the_worker_s_answer_is_kept):
        print("--", fn.__name__)
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            chk(False, "%s raised %s: %s" % (fn.__name__, type(e).__name__, e))
    TMP.cleanup()
    print("selftest_truestore: %s" % ("PASS" if not FAILS else "%d FAILED: %s" % (len(FAILS), "; ".join(FAILS))))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
