#!/usr/bin/env python3
"""truestore_words.py: his own words stand in the Truestore, whole, beside the facts, and a new sentence of his that has
no place there is told each day until it has one.

    python3 src/RimMandrake/Utils/truestore_words.py owed        his words that have no place yet (exit 1 when any)
    python3 src/RimMandrake/Utils/truestore_words.py place <id> --subject <subject>... --about "<what it is about>"
                                                     [--replaces <id>]... [--passage <subject>=<exact piece of the text>]...
    python3 src/RimMandrake/Utils/truestore_words.py not-game <id>... --why "<what they are about>"
    python3 src/RimMandrake/Utils/truestore_words.py replaced <old id> --by <new id> [--part "<what of it>"]
    python3 src/RimMandrake/Utils/truestore_words.py check       the kept words against their sources (exit 1 when red)
    python3 src/RimMandrake/Utils/truestore_words.py render      write each subject's file from the store
    python3 src/RimMandrake/Utils/truestore_words.py count       how many are placed, not about the game, and owed

The store: design/truestore/his_words/words.jsonl (one row for each placed text) and not_game.jsonl (ids only). Each
<subject>.md beside them is written from the store, never by hand; after a merge conflict in one, run `render`.
Page and promises: design/specs/2026-12-26-his-words-in-the-truestore/boundary.md; tests: selftest_truestore_words.py.
"""
import argparse
import collections
import datetime as dt
import glob
import json
import os
import re
import subprocess
import sys
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
RIMFLOW = os.path.join(REPO, "src", "RimMandrake", "rimflow")
for _p in (HERE, RIMFLOW):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import time_budget  # noqa: E402
import truestore_page as TP  # noqa: E402

FOLDER = TP.PAGES + "/his_words"
SAID = "infrastructure/state/said/said.jsonl"
EVENTS = "infrastructure/state/ledger/events"
SUBJECTS = os.path.join(HERE, "truestore_subjects.json")
LEDGER_SINCE = "2026-12-27T05:00:00Z"       # what the ledger recorded before this moment was brought in by hand
LINE_ID = "RIMMANDRAKE_PLACE_HIS_NEW_WORDS_IN_THE_TRUESTORE"
NAMED = 25      # of the owed words, how many the one log line names; `owed` prints all
LISTED_FROM = 25      # a subject with this many texts begins with the list of them, so that a worker reads the ones it needs
PACIFIC = ZoneInfo("America/Los_Angeles")
# a text that a program wrote into his window: these heads are never typed by him
NOT_HIS = re.compile(r"\s*(?:<(?:cross-session-message|command-|local-command|task-notification|system-reminder|bash-)|"
                     r"\[Request interrupted|\[RimFlow|\[Reminder this Conductor window set|\[Conductor's own timed check)")
_BOILER = re.compile(r"\s*\[owner-asked\]\s*|\s*\(Hard to read\?[^)]*\)")


class CouldNotLook(Exception):
    pass


# ---- the store ------------------------------------------------------------------------------------------------------
def _rows(path):
    """-> the rows of a .jsonl file. OSError or a broken line: CouldNotLook."""
    try:
        with open(path, encoding="utf-8") as fh:
            return [json.loads(line) for line in fh if line.strip()]
    except (OSError, ValueError) as e:
        raise CouldNotLook("%s cannot be read: %s" % (path, e)) from e


def placed(root=REPO):
    path = os.path.join(root, FOLDER, "words.jsonl")
    return _rows(path) if os.path.exists(path) else []


def not_game(root=REPO):
    path = os.path.join(root, FOLDER, "not_game.jsonl")
    return _rows(path) if os.path.exists(path) else []


def _write(root, name, rows):
    folder = os.path.join(root, FOLDER)
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, name)
    with open(path + ".tmp", "w", encoding="utf-8") as fh:
        for row in sorted(rows, key=lambda r: (r.get("at") or "", r["id"])):
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    os.replace(path + ".tmp", path)


def words_only():
    """-> {subject: [its names]} of the subjects that have words of his and no page of facts."""
    with open(SUBJECTS, encoding="utf-8") as fh:
        return json.load(fh).get("words_only") or {}


def subjects(root=REPO):
    return {os.path.basename(p)[:-3] for p in TP.page_files(root)} | set(words_only())


# ---- where his words come from --------------------------------------------------------------------------------------
def said_words(root=REPO):
    """-> {id: row} of the messages he typed, from the said store."""
    path = os.path.join(root, SAID)
    if not os.path.isfile(path):
        raise CouldNotLook("the store of his typed messages is not there: %s" % path)
    return {r["key"]: {"id": r["key"], "at": r["at"], "kind": "typed", "words": r["words"]}
            for r in _rows(path) if r.get("ev") == "said" and not NOT_HIS.match(r.get("words") or "")}


def card_words(store=None):
    """-> {id: row} of each answer on each card, from the card store of this machine."""
    if store is None:
        import card_capture
        try:
            store = card_capture.store_path()
        except RuntimeError as e:
            raise CouldNotLook("the card store has no path: %s" % e) from e
    if not os.path.isfile(store):
        raise CouldNotLook("the store of his card answers is not there: %s" % store)
    out = {}
    for card in _rows(store):
        for n, q in enumerate(card.get("questions") or [], 1):
            words, own = q.get("answer") or "", q.get("his_words") or ""
            words = ", ".join(words) if isinstance(words, list) else words
            if words.strip() in own:
                words = own
            elif own.strip() not in words:      # an option that he picked, and the note that he typed with it
                words += "\n" + own
            if not words.strip():
                continue
            row = {"id": "%s#%d" % (card["key"], n), "at": card["answered"], "kind": "card", "words": words,
                   "question": _BOILER.sub(" ", q.get("question") or "").strip()}
            took = [[p.get("label") or "", p.get("description") or ""] if isinstance(p, dict) else [str(p), ""]
                    for p in q.get("picked") or []]
            whole = [[o.get("label") or "", o.get("description") or ""] for o in q.get("options") or []] or (
                took + [[str(label), ""] for label in q.get("others") or []])      # a card kept before 2026-12-27 has no options
            out[row["id"]] = dict(row, **({"picked": took} if took else {}), **({"options": whole} if whole else {}))
    return out


def _grams(text, n=5):
    w = re.findall(r"[a-z0-9']+", text.lower().replace("\u2019", "'").replace("\u2018", "'"))
    return {tuple(w[i:i + n]) for i in range(max(1, len(w) - n + 1))} if w else set()


def ledger_words(root, known):
    """-> ({id: row} of the ledger events since LEDGER_SINCE that carry words of his which no row of `known` holds,
    the ids of the lines of work of this check that are open)."""
    files = sorted(glob.glob(os.path.join(root, EVENTS, "*.jsonl")))
    if not files:
        raise CouldNotLook("no ledger stands in %s" % os.path.join(root, EVENTS))
    have, whole = set(), " | ".join(" ".join(re.findall(r"[a-z0-9']+", r["words"].lower().replace("\u2019", "'"))) for r in known)
    for row in known:
        have |= _grams(row["words"])
    out, lines = {}, {}
    for path in files:
        try:
            with open(path, encoding="utf-8", errors="replace") as fh:
                for n, text in enumerate(fh, 1):
                    if LINE_ID in text:
                        e = json.loads(text)
                        if str(e.get("id", "")).startswith(LINE_ID) and e.get("event") in ("file", "close", "drop", "supersede"):
                            lines.setdefault(e["id"], set()).add(e["event"])
                    if '"ownerSaid"' not in text and '"byCard"' not in text:
                        continue
                    e = json.loads(text)
                    if (e.get("ts") or "") < LEDGER_SINCE:
                        continue
                    for field in ("ownerSaid", "byCard"):
                        words = e.get(field)
                        if not isinstance(words, str) or not words.strip():
                            continue
                        his = re.split(r"\s*(?:\u2192|->)\s*", words, maxsplit=1)[-1] if field == "byCard" else words
                        grams = _grams(his)
                        if len(grams & have) >= 0.6 * len(grams) or " ".join(re.findall(r"[a-z0-9']+", his.lower())) in whole:
                            continue
                        key = "ledger:%s:%s:%s" % (os.path.basename(path)[:-6], e.get("tsn") or e["ts"], field)
                        out[key] = {"id": key, "at": e["ts"], "kind": "ledger", "words": words}
        except (OSError, ValueError) as e:
            raise CouldNotLook("the ledger %s cannot be read: %s" % (path, e)) from e
    return out, sorted(i for i, evs in lines.items() if evs == {"file"})


def owed(root=REPO, store=None):
    """-> (his words that have no place, the oldest first; the open lines of work that place them)."""
    said, cards = said_words(root), card_words(store)
    homes = {r["id"] for r in placed(root)} | {r["id"] for r in not_game(root)}
    known = list(said.values()) + list(cards.values()) + placed(root)
    ledger, lines = ledger_words(root, known)
    rows = [r for source in (said, cards, ledger) for r in source.values() if r["id"] not in homes]
    return sorted(rows, key=lambda r: (r["at"], r["id"])), lines


# ---- the files that a worker reads ----------------------------------------------------------------------------------
def _when(at, clock=False):
    if not at:
        return "date not recorded"
    t = dt.datetime.fromisoformat(at.replace("Z", "+00:00")).astimezone(PACIFIC)
    return t.strftime("%Y-%m-%d, %-I:%M %p PST" if clock else "%Y-%m-%d")


def _title(root, subject):
    try:
        with open(os.path.join(root, TP.PAGES, subject + ".md"), encoding="utf-8") as fh:
            return fh.readline().strip("# \n")
    except OSError:
        return subject.replace("_", " ")


RECOMMENDED = " (Recommended)"      # our own mark on an option, no word of his
# an answer that speaks of the options by number or all together needs their texts to be understood
BY_NUMBER = re.compile(r"\(\d\)|^\s*\d\b|\b(?:all|both|neither|none|any|each|either)\s+(?:of\s+)?(?:these|them|those|the|three|two|four)\b|"
                       r"\boptions?\b", re.I)


def _anchor(row):
    return "%s, \"%s\"" % (_when(row["at"], True), row["about"])


SOURCES = {"card": "a card answer", "typed": "typed", "ledger": "as the ledger recorded it",
           "concept": "as a design page recorded it"}


def _entry(row, subject, by_id):
    out = ["### %s: %s" % (_when(row["at"]), row["about"]), ""]
    for by in row.get("replaced_by") or []:
        new = by_id[by["id"]]
        out += ["**REPLACED%s** by his words of %s." % (" (%s)" % by["part"] if by.get("part") else "", _anchor(new)), ""]
    if row.get("question"):
        out += ["Asked: " + " ".join(row["question"].split()), ""]
    if row.get("context"):
        out += ["About: " + " ".join(row["context"].split()), ""]
    text = row["words"].strip()
    took = row.get("picked") or []
    if took and " ".join(text.split()) == " ".join(", ".join(label for label, _ in took).split()):
        out += ["> He picked: " + text.replace(RECOMMENDED, ""), ""]
    else:
        if row.get("options"):
            told_all = BY_NUMBER.search(text)
            out += ["The options that he saw: " + "; ".join(
                "(%d) %s%s" % (n, label.replace(RECOMMENDED, ""), " [%s]" % " ".join(told.split()) if told and told_all else "")
                for n, (label, told) in enumerate(row["options"], 1)), ""]
            took = [] if told_all else took
        passages = (row.get("passages") or {}).get(subject)
        shown = "\n[...]\n".join(passages) if passages else text
        out += ["> " + line if line.strip() else ">" for line in shown.split("\n")] + [""]
        if passages:
            out += ["(A piece of a longer message; the whole stands in `whole_messages.md` under %s.)" % row["id"], ""]
    for label, told in took:
        if told:
            out += ["The option \"%s\" said: %s" % (label.replace(RECOMMENDED, ""), " ".join(told.split())), ""]
    also = [s for s in row["subjects"] if s != subject]
    ticket = ", on the ticket %s" % row["ticket"] if row.get("ticket") else ""
    out += ["%s%s, %s, `%s`%s" % (SOURCES[row["kind"]], ticket, _when(row["at"], True), row["id"],
                              "; also in " + ", ".join("`%s.md`" % s for s in also) if also and subject else ""), ""]
    return out


def _listed(rows, subject, by_id, above):
    """-> the lines of the texts; many texts get a list in front that gives the line where each one begins."""
    texts = [_entry(r, subject, by_id) for r in rows]
    if len(rows) < LISTED_FROM:
        return [x for t in texts for x in t]
    front = ["## The list", "", "Read this list, then each text that concerns your job, at its line.", ""]
    at, lines = above + len(front) + len(rows) + 1, []
    for row, t in zip(rows, texts):
        # `_entry` gives lines, but one of his may still hold a line end
        lines.append("- line %d: %s%s" % (at + 1, t[0][4:], " (REPLACED)" if row.get("replaced_by") else ""))
        at += "\n".join(t).count("\n") + 1
    return front + lines + [""] + [x for t in texts for x in t]


def files(root=REPO):
    """-> {file name: text} of every file that the store gives."""
    rows = placed(root)
    by_id = {r["id"]: r for r in rows}
    by_subject = collections.defaultdict(list)
    for row in rows:
        for subject in row["subjects"]:
            by_subject[subject].append(row)
    out = {}
    for subject, mine in by_subject.items():
        mine.sort(key=lambda r: (r["at"], r["id"]), reverse=True)
        page = "`../%s.md` states the facts." % subject if os.path.isfile(os.path.join(root, TP.PAGES, subject + ".md")) \
            else "This subject has no page of facts yet."
        head = ["# His own words: %s" % _title(root, subject), "",
                "%d messages and card answers of the user, letter for letter, the newest first. %s Where two differ, the newer "
                "one holds; one that is replaced says so. The heading of each is ours, and so is the text of an option that "
                "he picked. Written by `src/RimMandrake/Utils/truestore_words.py`; never edit it by hand." % (len(mine), page), ""]
        out[subject + ".md"] = "\n".join(head + _listed(mine, subject, by_id, len(head)))
    long = [r for r in sorted(rows, key=lambda r: (r["at"], r["id"]), reverse=True) if r.get("passages")]
    if long:
        out["whole_messages.md"] = "\n".join(
            ["# Whole messages of the user that speak of more than one subject", "",
             "Each subject's file shows the piece about it; here is the whole. Written by "
             "`src/RimMandrake/Utils/truestore_words.py`; never edit it by hand.", ""]
            + [x for r in long for x in _entry(dict(r, passages=None), "", by_id)])
    return out


def _standing(root):
    folder = os.path.join(root, FOLDER)
    return {f for f in os.listdir(folder) if f.endswith(".md")} if os.path.isdir(folder) else set()


def render(root=REPO):
    want = files(root)
    folder = os.path.join(root, FOLDER)
    os.makedirs(folder, exist_ok=True)
    for name in _standing(root) - set(want):
        os.remove(os.path.join(folder, name))
    for name, text in want.items():
        with open(os.path.join(folder, name), "w", encoding="utf-8") as fh:
            fh.write(text)
    return len(want)


def faults_of_form(root=REPO):
    """-> what is wrong with the store and its files, read without the sources."""
    out, rows, known = [], placed(root), subjects(root)
    ids = collections.Counter(r["id"] for r in rows + not_game(root))
    out += ["%s stands %d times in the store" % (i, n) for i, n in ids.items() if n > 1]
    there = {r["id"] for r in rows}
    for row in rows:
        if not row.get("subjects") or not (row.get("about") or "").strip() or not row["words"].strip():
            out.append("%s has no subject, no heading or no words" % row["id"])
        out += ["%s stands under %s, which is no subject" % (row["id"], s) for s in row.get("subjects") or [] if s not in known]
        out += ["%s is replaced by %s, which is not in the store" % (row["id"], by["id"])
                for by in row.get("replaced_by") or [] if by["id"] not in there]
        for subject, passages in (row.get("passages") or {}).items():
            out += ["%s shows a passage that is not in his text: %s" % (row["id"], p[:80]) for p in passages if p not in row["words"]]  # cut-ok: display only; the id is named beside it
    if out:
        return out
    want = files(root)
    for name in sorted(set(want) | _standing(root)):
        try:
            with open(os.path.join(root, FOLDER, name), encoding="utf-8") as fh:
                now = fh.read()
        except OSError:
            now = None
        if now != want.get(name):
            out.append("%s/%s is not what the store gives. REPAIR: python3 src/RimMandrake/Utils/truestore_words.py render" % (FOLDER, name))
    return out


def check(root=REPO, store=None):
    """-> the faults: of form, and each placed text that is not the text of its source. A source that cannot be read
    raises CouldNotLook."""
    out = faults_of_form(root)
    sources = dict(said_words(root), **card_words(store))
    for row in placed(root):
        source = sources.get(row["id"])
        if source and source["words"] != row["words"]:
            out.append("%s: the kept text is not his text. Its source says: %s" % (row["id"], source["words"]))
    return out


# ---- placing ---------------------------------------------------------------------------------------------------------
def _source_row(root, rid, store=None):
    rows, _ = owed(root, store)
    row = next((r for r in rows if r["id"] == rid), None)
    if row is None:
        raise CouldNotLook("%s is not owed a place: it has one, or no source holds it" % rid)
    return row


def place(root, rid, subject, about, replaces=(), passages=None, store=None):
    known = subjects(root)
    bad = [s for s in subject if s not in known]
    if bad:
        raise CouldNotLook("no such subject: %s. The subjects: %s" % (", ".join(bad), ", ".join(sorted(known))))
    row = dict(_source_row(root, rid, store), subjects=list(subject), about=about)
    if passages:
        row["passages"] = passages
    rows = placed(root) + [row]
    there = {r["id"]: r for r in rows}
    for old in replaces:
        if old not in there:
            raise CouldNotLook("%s, which it replaces, is not in the store" % old)
        there[old].setdefault("replaced_by", []).append({"id": rid})
    _write(root, "words.jsonl", rows)
    render(root)


def mark_not_game(root, ids, why, store=None):
    have = {r["id"]: r for r in owed(root, store)[0]}
    gone = [i for i in ids if i not in have]
    if gone:
        raise CouldNotLook("not owed a place: %s" % ", ".join(gone))
    _write(root, "not_game.jsonl", not_game(root) + [{"id": i, "at": have[i]["at"], "why": why} for i in ids])


def replaced(root, old, new, part=""):
    rows = placed(root)
    there = {r["id"]: r for r in rows}
    if old not in there or new not in there:
        raise CouldNotLook("not in the store: %s" % ", ".join(i for i in (old, new) if i not in there))
    by = there[old].setdefault("replaced_by", [])
    by[:] = [b for b in by if b["id"] != new] + [dict({"id": new}, **({"part": part} if part else {}))]
    _write(root, "words.jsonl", rows)
    render(root)


# ---- what a job gets, and the daily check ---------------------------------------------------------------------------
def files_for(title, brief="", root=REPO):
    """-> the repo paths of the files of his words for this job: one for each page it gets, then the subjects that have
    words and no page."""
    import truestore as TS
    pages = TS.pages_for(title, brief, root)
    names = [os.path.basename(p) for p in pages]
    table = {s: re.compile("|".join(TS._form(n) for n in own) or r"(?!)") for s, own in words_only().items()}
    hit = [s for s, rx in table.items() if rx.search(TS._PATH.sub(" ", str(title or "")))
           or any(rx.fullmatch(m) for m in TS._MOD_IN_PATH.findall(str(title or "")))]
    if not hit and not names and brief:
        first = brief.strip().split("\n", 1)[0]
        hit = [s for s, rx in table.items() if rx.search(TS._PATH.sub(" ", first))]
    return [p for p in ("%s/%s" % (FOLDER, n) for n in names + [s + ".md" for s in hit])
            if os.path.isfile(os.path.join(root, p))]


def brief_lines(title, brief="", root=REPO):
    """-> the lines of a brief that name the files of his words, or ""."""
    got = files_for(title, brief, root)
    return "" if not got else (
        "HIS OWN WORDS ON THIS SUBJECT, whole and dated, the newest first. Read them with the facts; when a page or a plan\n"
        "says otherwise than his newest words, his words hold and you correct the page. A long file begins with a list: read the\n"
        "list whole, then each text in it that concerns your job:\n%s\n" % "\n".join("- `%s`" % p for p in got))


def _tell(row):
    text = " ".join(row["words"].split())
    return '%s "%s"' % (row["id"], text if len(text) <= 160 else text[:160] + "...")  # cut-ok: display only; `owed` prints it whole


JOB = ("Give each new message and card answer of the user a place in the Truestore: python3 "
       "src/RimMandrake/Utils/truestore_words.py owed prints them whole; read each one, then `place` it under its subjects or "
       "say `not-game`; correct each Truestore page that says otherwise than his newest words; two answers of his that "
       "disagree with no clear winner go to design/truestore/OPEN_CONFLICTS.md; end when `owed` and `check` are green and landed")


def open_line(root, now):
    """Open the one direct line that places the owed words. -> "" when it opened, else the cause."""
    iid = "%s_%s" % (LINE_ID, now.astimezone(PACIFIC).strftime("%Y_%m_%d"))
    argv = [sys.executable, os.path.join(root, "src", "RimMandrake", "rimflow", "cli.py"), "direct", "open", "open", JOB,
            "--id", iid, "--seat", "BENCH", "--why", "truestore_words.py daily: words of his have no place in the Truestore",
            "--publish"]
    try:
        r = subprocess.run(argv, cwd=root, capture_output=True, text=True, timeout=time_budget.CALL_S, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as e:
        return "%s: %s" % (type(e).__name__, e)
    return "" if r.returncode == 0 else "exit %d: %s" % (r.returncode, (r.stdout + r.stderr).strip()[-400:])  # cut-ok: the end of the error names its cause


def daily(root, now, store=None, opener=open_line):
    """The day's check. -> (the lines for the Conductor log, the reading for truestore.json, 0 or 2)."""
    try:
        rows, lines = owed(root, store)
        faults = check(root, store)
    except CouldNotLook as e:
        return ["HIS WORDS IN THE TRUESTORE: COULD NOT LOOK: %s." % " ".join(str(e).split())], "could not look: %s" % e, 2
    out = []
    if rows:
        if lines:
            how = "The line %s is open for them." % ", ".join(lines)
        else:
            cause = opener(root, now)
            how = "A line of work was opened for them." if not cause else "NO LINE OF WORK WAS OPENED (%s): start one worker by hand." % cause
        out.append("HIS WORDS WITH NO PLACE IN THE TRUESTORE: %d: %s. %s See them whole: python3 src/RimMandrake/Utils/"
                   "truestore_words.py owed." % (len(rows), "; ".join(_tell(r) for r in rows[:NAMED]) + (
                       "; and %d more" % (len(rows) - NAMED) if len(rows) > NAMED else ""), how))
    if faults:
        out.append("HIS WORDS IN THE TRUESTORE ARE RED: %s." % "; ".join(faults[:10]))
    return out, {"owed": [r["id"] for r in rows], "faults": len(faults)}, 0


def _perhaps(row, root):
    import truestore as TS
    names, mods = TS._subjects(root)
    return [p[:-3] for p, _ in TS._found(row["words"] + "\n" + row.get("question", ""), names, mods).most_common(4)]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="verb", required=True)
    for verb in ("owed", "check", "render", "count"):
        sub.add_parser(verb)
    p = sub.add_parser("place")
    p.add_argument("id")
    p.add_argument("--subject", action="append", required=True)
    p.add_argument("--about", required=True, help="what it is about, in one short line")
    p.add_argument("--replaces", action="append", default=[], metavar="ID")
    p.add_argument("--passage", action="append", default=[], metavar="SUBJECT=TEXT",
                   help="the exact piece of a long message that is about SUBJECT; that file then shows the piece")
    n = sub.add_parser("not-game")
    n.add_argument("ids", nargs="+")
    n.add_argument("--why", required=True)
    r = sub.add_parser("replaced")
    r.add_argument("old")
    r.add_argument("--by", required=True)
    r.add_argument("--part", default="", help="what of the older text is replaced, when not all of it is")
    for x in sub.choices.values():
        x.add_argument("--root", default=REPO, help="the tree that holds the Truestore (default: this clone)")
    a = ap.parse_args(argv)
    try:
        if a.verb == "owed":
            rows, lines = owed(a.root)
            for row in rows:
                print("== %s, %s, %s; perhaps: %s" % (row["id"], row["kind"], _when(row["at"], True),
                                                      ", ".join(_perhaps(row, a.root)) or "no subject is named"))
                if row.get("question"):
                    print("Asked: " + row["question"])
                print(row["words"] + "\n")
            print("%d owed a place%s" % (len(rows), "; open line: " + ", ".join(lines) if lines else "") if rows
                  else "GREEN: each of his words has its place")
            return 1 if rows else 0
        if a.verb == "check":
            faults = check(a.root)
            print("\n".join("RED: " + f for f in faults) or "GREEN: %d texts, each as its source has it" % len(placed(a.root)))
            return 1 if faults else 0
        if a.verb == "render":
            print("%d files written in %s" % (render(a.root), FOLDER))
        elif a.verb == "count":
            rows = placed(a.root)
            print("placed: %d; not about the game: %d; owed: %d" % (len(rows), len(not_game(a.root)), len(owed(a.root)[0])))
            for s, k in collections.Counter(s for r in rows for s in r["subjects"]).most_common():
                print("  %4d %s" % (k, s))
        elif a.verb == "place":
            passages = {}
            for item in a.passage:
                s, _, text = item.partition("=")
                passages.setdefault(s, []).append(text)
            place(a.root, a.id, a.subject, a.about, a.replaces, passages)
            print("PLACED %s under %s" % (a.id, ", ".join(a.subject)))
        elif a.verb == "not-game":
            mark_not_game(a.root, a.ids, a.why)
            print("%d marked as not about the game" % len(a.ids))
        else:
            replaced(a.root, a.old, a.by, a.part)
            print("%s is replaced by %s" % (a.old, a.by))
        return 0
    except CouldNotLook as e:
        print("COULD NOT LOOK: %s" % e)
        return 2


if __name__ == "__main__":
    sys.exit(main())
