#!/usr/bin/env python3
"""lore_asked.py: a Truestore line may say OPEN only when ./lore was asked, with three questions in different words.

    ./lore asked <page.md>:<line> "<question>" "<question>" "<question>"

It asks each question, prints the nearest lines (the line itself left out), and records the questions, the day and the nearest
sources in design/truestore/names/asked.jsonl, under the words of the line. truestore_page.py holds an OPEN line with no such
record red and refuses its pin. The danger: on 2026-12-28 a page said "nobody has said it" of a thing that he had told in August.
Page: design/specs/2026-12-28-lore-database/boundary.md.
"""
import difflib
import fcntl
import json
import os
import re

FILE = "design/truestore/names/asked.jsonl"
OPEN = re.compile(r"\bOPEN\b|\b[Nn]obody has said\b")
LEAST = 3
POINTER = re.compile(r"\s*\[[A-Z]+:\d+(?:-\d+)?\]")
SMALL = set("a an and are as at be by can did do does for from has have how in is it its of on or that the their there they this to was were what when where which "
            "who whom whose why will with".split())


def body(statement):
    """-> the words of a line, without its pointers: what a record is kept under."""
    return " ".join(POINTER.sub("", re.sub(r"^- ", "", statement)).split())


def records(root):
    """-> {the words of a line: its record}, or None in a tree that holds no such file: there the rule is not at work."""
    try:
        with open(os.path.join(root, FILE), encoding="utf-8") as fh:
            return {r["says"]: r for r in map(json.loads, filter(str.strip, fh))}
    except FileNotFoundError:
        return None


def differ(questions):
    """-> why these are not three questions in different words, or ""."""
    sets = [{w[:5] for w in re.findall(r"[a-z0-9]+", q.casefold()) if w not in SMALL} for q in questions]
    if len(sets) < LEAST:
        return "ask at least %d questions; you gave %d" % (LEAST, len(sets))
    for i, a in enumerate(sets):
        for j, b in enumerate(sets[:i]):
            if len(a & b) * 2 > min(len(a), len(b)) or not a or not b:
                return "\"%s\" and \"%s\" use the same words: say the thing another way (what it does, what happened to it, who did it)" % (questions[j], questions[i])
    return ""


def fault(statement, page, line, known):
    """-> why an OPEN line is not allowed, with the command that repairs it; "" when it may stand. `known`: records(root)."""
    says = body(statement)
    if known is None or not OPEN.search(says) or says in known:
        return ""
    near = difflib.get_close_matches(says, known, 1, 0.75)
    asked = " ".join('"%s"' % q for q in known[near[0]]["asked"]) if near else '"<question>" "<the same in other words>" "<by what it does>"'
    return "says OPEN, and ./lore was not asked for it. REPAIR: ./lore asked %s:%d %s" % (os.path.basename(page), line, asked)


def _store(root, change):
    """Rewrite the records by `change({says: record})`; two that write at once keep both records."""
    import lore_meaning as LM
    os.makedirs(LM.home(), exist_ok=True)
    with open(os.path.join(LM.home(), "asked.lock"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        known = records(root) or {}
        change(known)
        path = os.path.join(root, FILE)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path + ".tmp", "w", encoding="utf-8") as fh:
            for r in sorted(known.values(), key=lambda r: (r["page"], r["says"])):
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        os.replace(path + ".tmp", path)


def carry(root, was, says):
    """A line that was reworded keeps the questions that were asked for it."""
    was, says = body(was), body(says)
    known = records(root)
    if known and was in known and was != says and OPEN.search(says) and says not in known:
        _store(root, lambda known: known.update({says: dict(known[was], says=says)}))


def ask(root, page, says, questions):
    """Ask the questions, print the nearest lines (this one left out) and record that they were asked. -> why they are refused, or ""."""
    import lore
    import lore_find as LF
    import lore_index as LI
    import lore_meaning as LM
    why, says = differ(questions), body(says)
    if why:
        return why
    lore.ready(root, False)
    db, near = LI.open_file(), []
    meaning, pairs = LF.Meaning(db), LM.Pairs()
    for question in questions:
        got = LF.find(question, db, meaning, pairs)
        if got["blind"]:
            raise LM.CouldNotLook("; ".join(got["blind"]))
        print("\n%s: %s" % (LF.verdict(got), question))
        for p in ("true", "his", "things"):
            for r in [r for r in got["parts"][p] if body(r.text) != says][:3]:
                print("  %s| %s [%s]" % ({"true": "true ", "his": "his  ", "things": "name "}[p], lore.line_of(r), lore.source(r)))
                if p != "things" and lore.source(r) not in near:
                    near.append(lore.source(r))
    _store(root, lambda known: known.update({says: {"page": os.path.basename(page), "says": says, "asked": questions, "at": LI._now()[:10],
                                                    "lore": LI.meta(db).get("rm", "")[:11], "near": near[:12]}}))
    print("\nRecorded in %s. When a line above answers it, the line is not OPEN: write what is true now." % FILE)
    return ""


def main(args, root):
    import lore_index as LI
    from lore_meaning import CouldNotLook
    at = re.fullmatch(r"(?:.*/)?([\w-]+\.md):(\d+)", args[0]) if args else None
    if not at:
        raise CouldNotLook('say: ./lore asked <page.md>:<line> "<question>" "<question>" "<question>"')
    page, line = os.path.join(LI.PAGES, at.group(1)), int(at.group(2))
    try:
        with open(os.path.join(root, page), encoding="utf-8") as fh:
            lines = fh.read().split("\n")
    except (OSError, UnicodeError) as e:
        raise CouldNotLook("could not read %s: %s" % (page, e)) from e
    says = body(lines[line - 1]) if line <= len(lines) else ""
    if not OPEN.search(says):
        raise CouldNotLook("%s:%d does not say OPEN: %s" % (page, line, says[:200]))  # cut-ok: display only; the place is named beside it
    why = ask(root, page, says, args[1:])
    if why:
        print("REFUSED: " + why)
    return 1 if why else 0
