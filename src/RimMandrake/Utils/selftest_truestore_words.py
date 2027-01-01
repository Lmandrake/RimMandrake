#!/usr/bin/env python3
"""selftest_truestore_words.py: each promise of design/specs/2026-12-26-his-words-in-the-truestore/boundary.md, by name.

Offline: a throwaway tree with a small page, a said store, a ledger, and a throwaway card store. The last test reads the
store of this repo."""
import contextlib
import datetime as dt
import io
import json
import os
import re
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "rimflow")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
sys.dont_write_bytecode = True
os.environ["RM_UNDER_SELFTEST"] = "1"
TMP = tempfile.TemporaryDirectory(prefix="truestore_words_")
os.environ["RM_DISPATCHER_STATE"] = os.path.join(TMP.name, "state")
import truestore as TS  # noqa: E402
import truestore_page as TP  # noqa: E402
import truestore_words as TW  # noqa: E402

FAILS = []
NOW = dt.datetime(2026, 12, 28, 9, 0, tzinfo=dt.timezone.utc)
OLD, NEW = "S20261201T100000Z-aaaa", "S20261227T060000Z-bbbb"
IT = "RIMMANDRAKE_WRITE_JAWA_GREETINGS_FOR_THE_CREW"
FILE = TW.FOLDER + "/jawa_clan.md"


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


def said(key, words, at=None):
    at = at or "%s-%s-%sT%s:%s:%sZ" % (key[1:5], key[5:7], key[7:9], key[10:12], key[12:14], key[14:16])
    return json.dumps({"ev": "said", "key": key, "eid": key, "at": at, "words": words, "source": "typed"}) + "\n"


def tree(*extra, events=""):
    """-> (root, card store) with one page, two messages about it that he typed, and one card with two answers."""
    root = tempfile.mkdtemp(dir=TMP.name)
    write(root, "design/lore.md", "# Lore\nSix founders.\n")
    page = write(root, TP.PAGES + "/jawa_clan.md", "# The Jawa clan\n\n- The clan has six founders. [LORE:2]\n\n## Keys\n\n"
                 "| key | file |\n|---|---|\n| LORE | `design/lore.md` |\n")
    TP.pin(page, root)
    write(root, TW.SAID, said(OLD, "The Jawa eat at noon.") + said(NEW, "No.\n\nThe Jawa eat at night, “always”.") + "".join(extra))
    write(root, TW.EVENTS + "/OWNER.jsonl", events or json.dumps({"event": "note", "ts": "2026-12-27T06:00:00Z"}) + "\n")
    store = write(root, "cards.jsonl", json.dumps({"key": "toolu_1", "answered": "2026-12-27T07:00:00Z", "questions": [
        {"question": "[owner-asked] Do they sing? (Hard to read? Type STE.) Pick.", "answer": "Yes", "his_words": "",
         "picked": [{"label": "Yes", "description": "They sing at dusk."}], "others": ["No"]},
        {"question": "Where?", "answer": "On the hull of the ship.", "his_words": "On the hull of the ship.", "picked": []}]}) + "\n")
    return root, store


def place_all(root, store):
    TW.place(root, OLD, ["jawa_clan"], "when the Jawa eat", store=store)
    TW.place(root, NEW, ["jawa_clan"], "the Jawa eat at night", replaces=[OLD], store=store)
    TW.place(root, "toolu_1#1", ["jawa_clan"], "the Jawa sing", store=store)
    TW.place(root, "toolu_1#2", ["jawa_clan"], "where they sing", store=store)


def text(root, rel=FILE):
    with open(os.path.join(root, rel), encoding="utf-8") as fh:
        return fh.read()


def run(root, store, *argv):
    out = io.StringIO()
    with patch.dict(os.environ, {"RM_CARDS_STORE": store}), contextlib.redirect_stdout(out):
        rc = TW.main(list(argv) + ["--root", root])
    return rc, out.getvalue()


def t_a_job_gets_his_words_with_the_facts():
    root, store = tree()
    chk("his_words" not in TS.brief_text(IT, "", "", root), "a subject with no words of his gives no line")
    place_all(root, store)
    got = TS.brief_text(IT, "", "", root)
    chk(FILE in got and got.index("`design/truestore/jawa_clan.md`") < got.index(FILE), "the file of his words stands after the page")
    chk(TS.pages_named(got) == ["design/truestore/jawa_clan.md"], "the page is still read back from the brief, alone")
    with patch.object(TW, "words_only", lambda: {"sound": ["Sound Roster"]}):
        chk(TS.brief_text("RIMMANDRAKE_SOUND_ROSTER_PASS", "", "", root) == "", "a subject with neither page nor words gives nothing")
        write(root, TW.SAID, text(root, TW.SAID) + said("S20261227T080000Z-cccc", "The wind must howl."))
        TW.place(root, "S20261227T080000Z-cccc", ["sound"], "the wind", store=store)
        chk(TW.FOLDER + "/sound.md" in TS.brief_text("RIMMANDRAKE_SOUND_ROSTER_PASS", "", "", root),
            "a subject with words and no page gives the file of his words")
        chk("sound.md" not in TS.brief_text(IT, "", "", root), "a job on another subject does not get it")


def t_his_words_are_kept_letter_for_letter():
    root, store = tree()
    place_all(root, store)
    got = text(root)
    chk("> No.\n>\n> The Jawa eat at night, “always”.\n" in got and TW.check(root, store) == [], "his text stands whole, and the check is green")
    chk("Asked: Do they sing? Pick." in got and "> He picked: Yes" in got and "They sing at dusk." in got,
        "a card gives its question and what the option said: %s" % got)
    row = {"id": "x", "at": "", "kind": "card", "words": "(2) is true.", "subjects": ["jawa_clan"], "about": "a",
           "question": "Which?", "options": [["One", "It is dry."], ["Two (Recommended)", "It is wet."]]}
    by_number = "\n".join(TW._entry(row, "jawa_clan", {}))
    chk("(1) One [It is dry.]; (2) Two [It is wet.]" in by_number and "date not recorded" in by_number,
        "an answer by number shows what each option said: %s" % by_number)
    chk("[It is" not in "\n".join(TW._entry(dict(row, words="Neither. Make it warm."), "jawa_clan", {})) , "a full answer needs only their names")
    path = os.path.join(root, TW.FOLDER, "words.jsonl")
    kept = text(root, TW.FOLDER + "/words.jsonl")
    write(root, TW.FOLDER + "/words.jsonl", kept.replace("at night,", "at night"))
    TW.render(root)
    chk(any(NEW in f for f in TW.check(root, store)), "one lost letter of a typed message is red")
    write(root, TW.FOLDER + "/words.jsonl", kept.replace("On the hull", "on the hull"))
    TW.render(root)
    chk(any("toolu_1#2" in f for f in TW.check(root, store)), "one changed letter of a card answer is red")
    rows = [json.loads(x) for x in kept.splitlines()]
    for row in rows:
        if row["id"] == NEW:
            row["passages"] = {"jawa_clan": ["The Jawa eat at night"]}
    write(root, TW.FOLDER + "/words.jsonl", "".join(json.dumps(r) + "\n" for r in rows))
    TW.render(root)
    chk(TW.check(root, store) == [] and "always" not in text(root) and "always" in text(root, TW.FOLDER + "/whole_messages.md"),
        "a passage is shown for its subject, and the whole message stands beside it")
    write(root, TW.FOLDER + "/words.jsonl", "".join(json.dumps(r) + "\n" for r in rows).replace('["The Jawa eat at night"]', '["Jawa sleep"]'))
    chk(any("not in his text" in f for f in TW.check(root, store)), "a passage that he did not write is red")
    chk(os.path.isfile(path), "the store stands")


def t_a_message_with_no_place_is_told():
    root, store = tree()
    rc, out = run(root, store, "owed")
    chk(rc == 1 and all(x in out for x in (OLD, NEW, "toolu_1#1", "toolu_1#2", "The Jawa eat at night, “always”.")),
        "each message and each answer is owed, and printed whole")
    lines, reading, rc = TW.daily(root, NOW, store, opener=lambda *a: "")
    chk(rc == 0 and len(lines) == 1 and all(i in lines[0] for i in (OLD, NEW, "toolu_1#2")) and len(reading["owed"]) == 4,
        "the daily check names each one in one line")
    many = ["S20261228T080000Z-%04x" % n for n in range(22)]
    crowded, crowded_store = tree(*(said(key, "New message %s." % key) for key in many))
    lines, _, rc = TW.daily(crowded, NOW, crowded_store, opener=lambda *a: "")
    chk(rc == 0 and len(lines) == 1 and all(key in lines[0] for key in [OLD, NEW, "toolu_1#1", "toolu_1#2"] + many),
        "the daily log names all 26 owed entries in one line")
    place_all(root, store)
    chk(run(root, store, "owed")[0] == 0 and TW.daily(root, NOW, store, opener=lambda *a: 1 / 0)[0] == [], "placed: nothing is owed, no line")
    write(root, TW.SAID, text(root, TW.SAID) + said("S20261228T080000Z-dddd", "Restart the seat."))
    chk(run(root, store, "owed")[0] == 1, "the next message is owed again")
    rc, _ = run(root, store, "not-game", "S20261228T080000Z-dddd", "--why", "the seats")
    chk(rc == 0 and run(root, store, "owed")[0] == 0 and "Restart" not in text(root, TW.FOLDER + "/not_game.jsonl"),
        "one that is not about the game is owed no more, and its text is not copied")


def t_words_that_only_the_ledger_holds_are_told():
    def ev(said_, ts="2026-12-27T09:00:00Z", field="ownerSaid", tsn=1):
        return json.dumps({"event": "note", "ts": ts, "tsn": tsn, field: said_}, ensure_ascii=False) + "\n"
    root, store = tree(events=ev("The Hutts pay in salt, and never in water.", tsn=1)
                       + ev("They sing → On the hull of the ship.", field="byCard", tsn=2)
                       + ev("the Jawa eat at night, always", tsn=3) + ev("An old word of September.", ts="2026-09-01T00:00:00Z", tsn=4)
                       + ev("Do they trade? → Only for brass.", field="byCard", tsn=6))
    write(root, TW.SAID, text(root, TW.SAID) + said("S20261227T080000Z-cccc", "The Jawa eat at noon every day"))
    write(root, TW.EVENTS + "/OWNER.jsonl", text(root, TW.EVENTS + "/OWNER.jsonl")
          + ev("The Jawa eat at noon every day except Friday", tsn=5))
    ids = [r["id"] for r in TW.owed(root, store)[0]]
    chk("ledger:OWNER:5:ownerSaid" in ids, "a ledger-only exception to a typed message is owed")
    chk("ledger:OWNER:1:ownerSaid" in ids and "ledger:OWNER:6:byCard" in ids, "words that no message and no card hold are owed: %r" % ids)
    chk(not any(":%d:" % n in i for i in ids for n in (2, 3, 4)), "a repeated answer, a repeated message and an old event are not")


def t_the_program_never_places_by_itself():
    root, store = tree(said("S20261227T090000Z-eeee", '<cross-session-message from="x">The Jawa page is done.</cross-session-message>'))
    rc, out = run(root, store, "owed")
    chk("perhaps: jawa_clan" in out and TW.placed(root) == [] and not os.path.isdir(os.path.join(root, TW.FOLDER)),
        "a subject is offered as perhaps, and nothing is written")
    chk("eeee" not in out, "a message that a program wrote into his window is not his")
    root2, store2 = tree(said("S20261227T090100Z-ffff", "Scheduled check by this Conductor window (not the user): do the Jawa tours move?")
                         + said("S20261227T090200Z-abab", "Self check-in of the Conductor (not the user): read the forecast.")
                         + said("S20261227T090300Z-cdcd", "The Hutt (not the user of the ship) pays the Jawa in salt."))
    out2 = run(root2, store2, "owed")[1]
    chk("ffff" not in out2 and "abab" not in out2, "a check that the Conductor window set for itself is not his")
    chk("cdcd" in out2, "a sentence of his with a bracket in it stays his")
    TW.daily(root, NOW, store, opener=lambda *a: "")
    chk(TW.placed(root) == [], "the daily check places nothing")
    chk(run(root, store, "place", OLD, "--subject", "jawa", "--about", "x")[0] == 2 and TW.placed(root) == [], "a subject that is none is refused")


def t_the_daily_check_opens_one_line_of_work():
    root, store = tree()
    calls = []
    lines, _, _ = TW.daily(root, NOW, store, opener=lambda *a: calls.append(a) or "")
    chk(len(calls) == 1 and "was opened" in lines[0], "one line of work is opened")
    lines, _, _ = TW.daily(root, NOW, store, opener=lambda *a: "no network")
    chk("NO LINE OF WORK WAS OPENED (no network)" in lines[0], "a line that did not open is told")
    filed = json.dumps({"event": "file", "ts": "2026-12-28T00:00:00Z", "id": TW.LINE_ID + "_2026_12_28"}) + "\n"
    write(root, TW.EVENTS + "/BENCH.jsonl", filed)
    lines, _, _ = TW.daily(root, NOW, store, opener=lambda *a: calls.append(a) or "")
    chk(len(calls) == 1 and "is open for them" in lines[0], "none is opened beside an open one")
    write(root, TW.EVENTS + "/BENCH.jsonl", filed + filed.replace('"file"', '"close"'))
    TW.daily(root, NOW, store, opener=lambda *a: calls.append(a) or "")
    chk(len(calls) == 2, "after it closed, the next one is opened")


def t_an_older_word_stays_and_names_what_replaced_it():
    root, store = tree()
    place_all(root, store)
    got = text(root)
    chk(got.index("the Jawa eat at night") < got.index("> The Jawa eat at noon."), "the newer stands first, the older stays whole")
    chk('**REPLACED** by his words of 2026-12-26, 10:00 PM PST, "the Jawa eat at night".' in got, "the older names what replaced it: %s" % got)
    TW.replaced(root, "toolu_1#1", "toolu_1#2", "the hour")
    chk("**REPLACED (the hour)** by" in text(root), "a part that is replaced is named")


def t_a_source_that_cannot_be_read_is_never_green():
    root, store = tree()
    place_all(root, store)
    for what, rel in (("the said store", TW.SAID), ("the ledger", TW.EVENTS + "/OWNER.jsonl"), ("the card store", "cards.jsonl")):
        kept = text(root, rel)
        os.remove(os.path.join(root, rel))
        rc, out = run(root, store, "owed")
        lines, reading, day = TW.daily(root, NOW, store, opener=lambda *a: "")
        chk(rc == 2 and day == 2 and "COULD NOT LOOK" in out and "COULD NOT LOOK" in lines[0] and "could not look" in reading, "%s is gone: never green" % what)
        write(root, rel, kept)
    chk(run(root, store, "owed")[0] == 0, "with every source back it is green again")
    log = os.path.join(root, "log.md")
    with patch.object(TS, "names_everywhere", lambda r: []), patch.dict(os.environ, {"RM_CARDS_STORE": store + ".gone"}), \
            contextlib.redirect_stdout(io.StringIO()):
        rc = TS.daily(root, os.path.join(root, "out"), log, NOW)
    chk(rc == 2 and "HIS WORDS IN THE TRUESTORE: COULD NOT LOOK" in text(root, "log.md"), "truestore.py daily runs this check and tells it")


def t_the_files_say_what_the_store_says():
    root, store = tree()
    place_all(root, store)
    kept = text(root)
    write(root, FILE, kept + "More.\n")
    chk(any("jawa_clan.md" in f for f in TW.check(root, store)), "a file edited by hand is red")
    TW.render(root)
    chk(TW.check(root, store) == [] and text(root) == kept, "render repairs it")
    write(root, TW.FOLDER + "/the_ship.md", "old\n")
    chk(any("the_ship.md" in f for f in TW.check(root, store)), "a file that the store does not give is red")


def t_a_long_file_starts_with_its_list():
    root, store = tree()
    place_all(root, store)
    chk(TW.LISTED_FROM == 25, "the list begins at 25 texts")
    chk("## The list" not in text(root), "a short file has no list")
    with patch.object(TW, "LISTED_FROM", 4):
        TW.render(root)
        got = text(root).split("\n")
        listed = [re.match(r"- line (\d+): (.*)", x) for x in got]
        listed = [m for m in listed if m]
        chk(len(listed) == 4 and all(got[int(m[1]) - 1] == "### " + m[2].replace(" (REPLACED)", "") for m in listed),
            "each text stands in the list with the line where it begins: %s" % [m[0] for m in listed])
        chk([m[2] for m in listed if "(REPLACED)" in m[2]] == ["2026-12-01: when the Jawa eat (REPLACED)"],
            "the list marks a replaced text")
        chk("begins with a list" in TS.brief_text(IT, "", "", root), "the brief says how to read a long file")


def t_the_kept_words_are_whole_today():
    faults = TW.faults_of_form(REPO)
    chk(TW.placed(REPO) != [] and faults == [], "the store of this repo is whole: %s" % "; ".join(faults[:5]))


def main():
    for fn in (t_a_job_gets_his_words_with_the_facts, t_his_words_are_kept_letter_for_letter, t_a_message_with_no_place_is_told,
               t_words_that_only_the_ledger_holds_are_told, t_the_program_never_places_by_itself,
               t_the_daily_check_opens_one_line_of_work, t_an_older_word_stays_and_names_what_replaced_it,
               t_a_source_that_cannot_be_read_is_never_green, t_the_files_say_what_the_store_says,
               t_a_long_file_starts_with_its_list,
               t_the_kept_words_are_whole_today):
        print("--", fn.__name__)
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            chk(False, "%s raised %s: %s" % (fn.__name__, type(e).__name__, e))
    TMP.cleanup()
    print("selftest_truestore_words: %s" % ("PASS" if not FAILS else "%d FAILED: %s" % (len(FAILS), "; ".join(FAILS))))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
