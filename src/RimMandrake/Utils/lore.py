#!/usr/bin/env python3
"""lore.py: one question about the world of the game, and what is true now in a second.

    ./lore <question or name>                what is true now; his own words; other names; what is proposed or open
    ./lore --old <question>                  the deleted design pages too, marked OLD
    ./lore --more <question>                 more lines, whole texts
    ./lore --json <question>                 the same as data
    ./lore --fresh <question>                read the newest landings first, then answer
    ./lore refresh [--full]                  read what changed on origin/main now
    ./lore setup                             the two small models and their Python on this machine
    ./lore asked <page.md>:<line> "q1" "q2" "q3"   ask for a line marked OPEN, and record that it was asked
    ./lore fact add|replace|drop|adopt|show|check ...   write a fact of the Truestore: the facts near it are shown first (lore_facts.py)
    ./lore score [mine|fresh]                the test questions: plain word search beside this search
    ./lore take world <folder> | take game   the names on the planet, and our things in the game, into git
    ./lore status                            what the lore file holds, and what could not be read

Exit 0 FOUND, 1 NOTHING THAT SURELY ANSWERS, AFTER A FULL LOOK, 2 COULD NOT LOOK. FOUND means that a line speaks of the
question; whether it answers the question is yours to read. NOTHING prints the nearest lines too.
Page and promises: design/specs/2026-12-28-lore-database/boundary.md; tests: selftest_lore.py.
"""
import json
import os
import re
import subprocess
import sys
import textwrap
import time

START = time.time()
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import lore_facts  # noqa: E402
import lore_find as LF  # noqa: E402
import lore_index as LI  # noqa: E402
import lore_meaning as LM  # noqa: E402

SHOWN = {"true": 6, "his": 4, "things": 4, "planet": 3, "open": 4, "design": 3}
HEADS = {"true": "TRUE NOW (the Truestore)", "his": "HIS OWN WORDS", "things": "NAMES AND LINKS", "planet": "ON THE PLANET AND IN THE GAME",
         "open": "PROPOSED OR OPEN (nobody has ruled it)", "design": "DESIGN PAGES (agents wrote them; no ruling)"}
SPAN = 5.0          # a line whose score lies this far under the best of its part is left out
REFRESH_S = 3600    # budget: danger=a refresh that hangs holds the lock for good; evidence=the first full build of 2026-12-28 (boundary page, MEASURED); longest=90s


def _cut(text, most):
    text = " ".join(text.split())
    return text if len(text) <= most else text[:most].rsplit(" ", 1)[0] + " [...]"  # cut-ok: display only; the source is named beside it, and --more prints the whole


def source(r):
    if r.kind == "his":
        return "%s, %s/words.jsonl" % (r.who, LI.WORDS) if r.more.get("subjects") else r.who
    if r.kind == "name" and r.more["rests"]:
        return ", ".join(at["id"] if at.get("id") else "%s/%s:%d" % (LI.PAGES, at["page"], at["line"]) for at in r.more["rests"][:3])
    return "%s%s:%d" % ("~/hansolo/" if r.repo == "hansolo" else "", r.path, r.line)


def line_of(r, more=False):
    """-> the text of a line of the answer, without its source."""
    most = 100000 if more else 900
    if r.kind == "his":
        told = r.more.get("replaced") or []
        out = "%s: \"%s\"" % (r.at or "no date", _cut(r.text, most if more else 420))
        if r.more.get("piece"):
            out += " (piece %d of %d)" % tuple(r.more["piece"])
        if r.more.get("question"):
            out += " | asked: " + _cut(r.more["question"], most if more else 200)
        for new in told:
            out = "REPLACED%s on %s (%s, \"%s\"). %s" % (" in part, " + new["part"] + "," if new["part"] else "", new["at"], new["id"], new["about"], out)
        return out
    if r.kind == "name":
        out = "%s: %s" % (r.head, r.text)
        also = [n for n in r.more["names"] if LF._named(n) != LF._named(r.who)]
        out += " Also called: %s." % ", ".join(also) if also else ""
        out += "".join(" %s: %s." % (k["rel"].capitalize(), k["to"]) for k in r.more["links"])
        return out + "".join(" NOT %s: %s." % (n["name"], n["why"].rstrip(".")) for n in r.more["not"])
    if r.kind in ("planet", "game"):
        return "%s: %s" % (r.head, _cut(r.text, most if more else 260))
    mark = r.mark + " | " if r.mark and r.mark != "RULED" and not r.text.lstrip("* ").startswith(r.mark) else ""
    if r.kind == "design":
        return "%s%s" % (r.head + ": " if r.head else "", _cut(r.text, most if more else 260))
    return mark + (r.head + ": " if r.head else "") + _cut(r.text, most)


def compound(question):
    """A question explicitly asking several things needs more than one close cluster."""
    return (len(re.findall(r"\b(?:who|what|which|where|when|why|how|whether)\b", question, re.I)) > 1 or
            bool(re.search(r"\b(?:and|but)\s+(?:can|do|does|are|is|who|what|which|where|when|why|how)\b", question, re.I)) or
            question.count("?") > 1)


def shown(got, more=False):
    """-> {part: [Row]}: the lines that are printed. A part shows its best line and those near it."""
    wider = more or compound(got.get("question", ""))
    out, best = {}, max([r["score"] for rows in got["parts"].values() for r in rows[:1]] or [0])
    if LF.verdict(got) != "FOUND":      # nothing is close: the best few of the truth and of his words are printed in any case
        best = min(best, *(r["score"] for p in ("true", "his") for r in got["parts"][p][:1]), 0)
    told = {}       # one fact that stands on several pages is printed once
    for group in lore_facts.tied(LI.REPO):
        told.update(dict.fromkeys(group, group[0]))
    for p in LF.PARTS:
        rows, seen = [], set()
        for r in got["parts"][p]:
            one = told.get(r.more.get("id")) if r.kind == "truth" and r.more else None
            if one is None or one not in seen:
                rows.append(r)
            seen.add(one)
        if rows:
            floor = max(rows[0]["score"] - SPAN, min(best - 9, 0.0))
            # A lower pair score can be the other half of a compound answer.
            # --more must also let the reader inspect what the cutoff hid.
            out[p] = rows if wider or p == "open" and got.get("topic_open") else [r for r in rows if r["score"] >= floor or r is rows[0] and rows[0]["score"] > best - 12][:SHOWN[p]]
    return out


def answer(question, got, more=False):
    said = LF.verdict(got)
    m = got["meta"]
    first = {"FOUND": "FOUND", "NOTHING": "NOTHING THAT SURELY ANSWERS IT, AFTER A FULL LOOK (by word, by name, by meaning)",
             "BLIND": "COULD NOT LOOK EVERYWHERE, and nothing close was found"}[said]
    out = ["%s | %s | lore of %s, read %s, %.1f s" % (first, question, m.get("rm", "")[:11], m.get("at", "?"), time.time() - START)]
    out += ["COULD NOT LOOK: " + why for why in got["blind"]]
    if m.get("broken"):
        out.append("THE LAST REFRESH BROKE, so newer landings are not in this answer: " + m["broken"])
    if said != "FOUND":
        out.append("The nearest lines follow. Read them: they may answer it under another name. Then ask again in other words before you call it open.")
    lines = shown(got, more)
    for p in LF.PARTS:
        if lines.get(p):
            out += ["", HEADS[p]]
            for r in lines[p]:
                out.append(textwrap.fill("- %s [%s]" % (line_of(r, more or compound(question)), source(r)), 160, subsequent_indent="  ", break_long_words=False, break_on_hyphens=False))
    out += ["", "Reading the marks: RULED (also an unmarked section) rests on the user's words or a shipped fact. "
            "DELEGATED: Build on it; it is not the user's ruling and the user may change it. "
            "PROPOSED: not approved; build nothing on it as settled. OPEN: undecided. [design/truestore/INDEX.md:13-15]",
            "", "OLD: %d pieces of deleted design pages hold these words%s" % (got["old"], " (./lore --old prints them; take no fact from them)" if got["old"] else "")]
    return "\n".join(out)


def old_text(db, question, most=12):
    words = LF.words_of(question)
    ids = [i for (i,) in db.execute("SELECT r.id FROM fts JOIN row r ON r.id = fts.rowid WHERE fts MATCH ? AND r.kind = 'old' ORDER BY bm25(fts) LIMIT ?",
                                    (" AND ".join('"%s"' % w for w in words), most))]
    rows = LF._load(db, ids)
    return "\n".join(["", "OLD TEXT (deleted pages; what is true now stands above)"] + [
        "- OLD, deleted %s: %s [%s%s:%d]" % (rows[i].at, _cut(rows[i].head + ": " + rows[i].text, 500), "HanSolo " if rows[i].repo == "hansolo" else "",
                                             rows[i].path, rows[i].line) for i in ids])


# ---- keeping the file at origin/main ----------------------------------------------------------------------------------
def refresh_beside(rm=LI.REPO):
    """Start a refresh that this process does not wait for."""
    log = os.path.join(LM.home(), "refresh.log")
    os.makedirs(LM.home(), exist_ok=True)
    with open(log, "ab") as fh:
        subprocess.Popen(["timeout", str(REFRESH_S), _python(), os.path.join(HERE, "lore.py"), "refresh", "--quiet", "--root", rm], stdin=subprocess.DEVNULL,
                         stdout=fh, stderr=fh, start_new_session=True)


def _python():
    return LM.python() if os.path.exists(LM.python()) else sys.executable


def after_landing(rm=LI.REPO):
    """Called by ./publish: the lore file reads the landing. Never raises and never waits. A machine with no lore file, and a
    repo that does not hold the commit of the file (a test's), start nothing."""
    try:
        if os.path.exists(LI.path()) and LI.stale(LI.open_file(), rm):
            refresh_beside(rm)
        return ""
    except Exception as e:  # noqa: BLE001  the landing is done
        return "WARNING: the lore file was not refreshed: %s" % e


def ready(rm, fresh):
    """Make the lore file when there is none, and bring it up to date: beside this process, or before the answer with fresh."""
    if not os.path.exists(LI.path()) or not LI.meta(LI.open_file()).get("rm"):
        print("The lore file of this machine is made now, by words first (about half a minute).", file=sys.stderr)
        _refresh_for_question(rm, meaning=False)
    if fresh:
        _refresh_for_question(rm, tell=lambda t: print("  " + t, file=sys.stderr))
    elif LI.stale(LI.open_file(), rm):
        refresh_beside(rm)


def _refresh_for_question(rm, **options):
    try:
        LI.refresh(rm, **options)
    except LM.CouldNotLook:
        raise
    except Exception as e:
        raise LM.CouldNotLook("refresh failed: %s: %s" % (type(e).__name__, e)) from e


def status(rm):
    db = LI.open_file()
    m = LI.meta(db)
    print("The lore file: %s, made from %s at %s%s" % (LI.path(), m.get("rm", "")[:11], m.get("at"), "; origin/main has moved since" if LI.stale(db, rm) else ""))
    for kind, n in LI.counts(db).items():
        print("  %-7s %6d" % (kind, n))
    owed = db.execute("SELECT COUNT(DISTINCT hash) FROM row WHERE kind IN ('truth','his','name','game','design') AND hash NOT IN (SELECT hash FROM vec)").fetchone()[0]
    print("  texts with no vector yet: %d" % owed)
    lost = [(who, w) for who, more in db.execute("SELECT who, more FROM row WHERE kind = 'name'") for w in json.loads(more)["lost"]]
    for who, w in lost:
        print("NAME ROW RESTS ON NOTHING: %s: no page and no text of his holds \"%s\" now (%s/names.jsonl)" % (who, w, LI.NAMES))
    for k in ("no_solo", "broken"):
        if m.get(k):
            print("COULD NOT READ: " + m[k])
    if LM.missing():
        print("COULD NOT LOOK by meaning: %s (repair: ./lore setup)" % LM.missing())
    return 1 if lost or m.get("broken") or LM.missing() else 0


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    rm = LI.REPO
    if "--root" in args:
        at = args.index("--root")
        rm = args[at + 1]
        del args[at:at + 2]
    flags = {a for a in args if a in ("--old", "--more", "--json", "--fresh", "--full", "--quiet", "--help", "-h")}
    args = [a for a in args if a not in flags]
    if not args or flags & {"--help", "-h"}:
        print(__doc__)
        return 0 if flags & {"--help", "-h"} else 2
    verb = args[0]
    try:
        if verb == "setup" and len(args) == 1:
            LM.setup()
            print("The models are ready: %s" % LM.home())
            return 0
        if verb == "refresh" and len(args) == 1:
            if LM.missing():
                LM.setup()
                os.execv(LM.python(), [LM.python(), os.path.join(HERE, "lore.py"), *sys.argv[1:]])     # this Python has no models
            told = LI.refresh(rm, "--full" in flags, tell=(lambda t: None) if "--quiet" in flags else lambda t: print("  " + t, flush=True))
            print("%s %s" % (LI._now(), told))
            return 0
        if verb == "embed" and len(args) == 1:      # what the refresh starts for the graphics card
            print(LI.embed())
            return 0
        if verb == "status" and len(args) == 1:
            return status(rm)
        if verb == "take" and len(args) > 1:
            import lore_take
            return lore_take.main(args[1:], rm)
        if verb == "score" and len(args) < 3:
            import lore_score
            return lore_score.main(args[1:], rm)
        if verb == "fact":
            import lore_facts
            return lore_facts.main(args[1:], rm)
        if verb == "asked":
            import lore_asked
            return lore_asked.main(args[1:], rm)
        question = " ".join(args)
        ready(rm, "--fresh" in flags)
        db = LI.open_file()
        got = LF.find(question, db)
    except LM.CouldNotLook as e:
        print("COULD NOT LOOK: %s" % e)
        return 2
    if "--json" in flags:
        print(json.dumps({"verdict": LF.verdict(got), "blind": got["blind"], "old": got["old"], "commit": got["meta"].get("rm"), "parts": {
            p: [dict(r, source=source(r)) for r in rows] for p, rows in shown(got, "--more" in flags).items()}}, ensure_ascii=False, indent=1))
    else:
        print(answer(question, got, "--more" in flags))
        if "--old" in flags:
            print(old_text(db, question))
    return {"FOUND": 0, "NOTHING": 1, "BLIND": 2}[LF.verdict(got)]


if __name__ == "__main__":
    sys.exit(main())
