#!/usr/bin/env python3
"""lore_score.py: `./lore score [set]` runs the kept test questions (design/truestore/names/questions.jsonl).

Each question holds its true answer and the lines that give it. Three searches are scored on what a reader sees printed:
  grep   the lines that hold every word of the question (word stems), as an agent searches by hand
  words  the best lines by the words alone (BM25)
  lore   ./lore as it is
A question passes when a right line is printed. newer_over_older: the newer one is printed, and the older one is absent, stands
after it, or says REPLACED. nobody_said: the answer says NOTHING FOUND, or prints the line that says OPEN.
`requires` lists groups of alternative sources: every group must be present. A source's optional `part` requires its printed
authority category, so a compound answer cannot pass on one clause or on a proposed line presented as a ruling.
"""
import collections
import json
import os
import time

import lore
import lore_find as LF
import lore_index as LI
import lore_meaning as LM

FILE = LI.NAMES + "/questions.jsonl"
LINES = {}          # (page, line) -> the text that stands there
KINDS = ("other_name", "plain", "newer_over_older", "nobody_said")


def _norm(text):
    return " ".join(LI.POINTER.sub("", text).split())


def holds(row, src):
    if src.get("part") and LF._part(row) != src["part"]:
        return False
    if row.kind == "name":          # its printed source is the line that it rests on
        return any(at.get("id") == src["id"] if src.get("id") else at.get("page") and LI.PAGES + "/" + at["page"] == src["file"] and _norm(src["words"]) in LINES.get(
            (src["file"], at["line"]), "") for at in row.more["rests"][:3])
    if src.get("id"):
        return row.kind == "his" and row.who == src["id"] and _norm(src.get("words", "")) in _norm(row.text)
    return row.kind == "truth" and row.path == src["file"] and _norm(src["words"]) in _norm(row.text) or (
        row.kind == "design" and row.path == src["file"] and _norm(src["words"]) in _norm(row.text))


def judge(q, printed, nothing):
    """-> (passed, the place of the first right line in its part or 0). printed: {part: [Row]}."""
    place = 0
    for rows in printed.values():
        for n, r in enumerate(rows, 1):
            if any(holds(r, s) for s in q["sources"]):
                place = min(place or n, n)
    if not all(any(holds(r, s) for rows in printed.values() for r in rows for s in group) for group in q.get("requires", [])):
        return False, place
    if q["type"] == "nobody_said":
        return nothing or bool(place), place
    if q["type"] == "newer_over_older" and place:
        for rows in printed.values():
            old = next((n for n, r in enumerate(rows) if holds(r, q["older"])), None)
            new = next((n for n, r in enumerate(rows) if any(holds(r, s) for s in q["sources"])), None)
            if old is not None and not rows[old].more.get("replaced") and (new is None or old < new):
                return False, place
    return bool(place), place


def main(args, rm):
    with open(os.path.join(rm, FILE), encoding="utf-8") as fh:
        questions = [json.loads(line) for line in fh if line.strip()]
    if args:
        questions = [q for q in questions if q["by"] == args[0]]
    db = LI.open_file()
    LINES.update({(name, line): _norm(text) for name, line, text in db.execute(
        "SELECT s.path, r.line, r.text FROM row r JOIN src s ON s.id = r.src WHERE r.kind = 'truth'")})
    meaning, pairs = LF.Meaning(db), LM.Pairs()
    won, first, took, missed = collections.Counter(), collections.Counter(), [], []
    for q in questions:
        words = LF.words_of(q["q"])
        both = LF._load(db, LF.by_word(db, words, ("truth", "his"), 5000)) if words else {}
        match = " AND ".join('"%s"' % w for w in words)
        every = {i for (i,) in db.execute("SELECT rowid FROM fts WHERE fts MATCH ?", (match,))}
        grep = {"all": [r for i, r in both.items() if i in every]}
        plain = LF.find(q["q"], db, words_only=True)["parts"]
        start = time.time()
        got = LF.find(q["q"], db, meaning, pairs)
        took.append(time.time() - start)
        best = max([r["score"] for p in ("true", "his", "things", "open") for r in got["parts"][p][:1]] or [-99])
        for name, printed, nothing in (("grep", {"all": grep["all"][:14]}, not grep["all"]), ("words", {p: plain[p][:lore.SHOWN[p]] for p in plain}, False),
                                       ("lore", lore.shown(got), LF.verdict(got) == "NOTHING")):
            ok, place = judge(q, printed, nothing)
            won[name, q["type"]] += ok
            first[name, q["type"]] += place == 1
            if name == "lore":
                missed.append("%s %5.1f %-16s %s%s" % ("ok  " if ok else "MISS", best, q["type"], q["q"], "" if ok else "  -> " + q["answer"]))
    print("\n".join(missed))
    n = collections.Counter(q["type"] for q in questions)
    print("\n%-18s %5s %15s %15s %15s   (passed; in brackets: a right line stands first in its part)" % ("", "of", "grep", "words", "lore"))
    for kind in KINDS + ("all",):
        some = KINDS if kind == "all" else (kind,)
        print("%-18s %5d %s" % (kind, sum(n[k] for k in some), " ".join("%8d (%3d) " % (
            sum(won[s, k] for k in some), sum(first[s, k] for k in some)) for s in ("grep", "words", "lore"))))
    print("search time, warm: median %.2f s, longest %.2f s" % (sorted(took)[len(took) // 2], max(took)))
    return 0
