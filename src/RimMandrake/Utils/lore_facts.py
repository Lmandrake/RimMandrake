#!/usr/bin/env python3
"""lore_facts.py: the facts of the Truestore are records, and a page of the Truestore is what a program prints from them.

    ./lore fact add <page.md> --under "<heading>" "<statement>" --his <id> | --from <path>:<line>[-<line>]
    ./lore fact replace <page.md>:<line> | <id> "<new statement>" --his <id> | --from <path>:<line>
    ./lore fact drop <page.md>:<line> | <id> --why "<why>"
    ... --asked "<q1>" --asked "<q2>" --asked "<q3>"     with add or replace, for a fact that says OPEN: three questions in other words
    ./lore fact tie <page.md>:<line> <page.md>:<line>...   these pages tell one fact: from now on replace and drop change them all
    ./lore fact also <page.md> --under "<heading>" <page.md>:<line> | <id>     print that fact on this page too, and tie the two
    ... --here-only                    with replace or drop: only this page; the others keep their text, and this one is no longer tied
    ./lore fact adopt <page.md>        take a page that was edited by hand into the records
    ./lore fact show <page.md>:<line> | <id>
    ./lore fact check [<page.md>...]   each page is the print of its records; exit 0 green, 1 red

Each fact is one row of design/truestore/facts/<page>.jsonl, in the order of the page: what it says, the things it is about, its
mark (RULED, PROPOSED, DELEGATED, BUILT, OPEN), its date, the ids of his words that it rests on, and the texts that it replaced.
The other rows are the headings, the empty lines and the keys of the sources. Nobody edits a page.

A new or changed fact is written in two runs. The first run prints the facts that stand near it, on every page, and writes
nothing: read them, and replace the one that says the same or the opposite. The second run repeats the command with the word that
the first one gave (`--seen <word>`). A fact that stands already in the same words is refused in any case.
Page: design/specs/2026-12-28-lore-facts/boundary.md. Tests: selftest_lore_facts.py.
"""
import contextlib
import datetime as dt
import difflib
import hashlib
import json
import os
import re
import sqlite3
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import lore_asked  # noqa: E402
import lore_index as LI  # noqa: E402
import truestore_page as TP  # noqa: E402
from lore_meaning import CouldNotLook  # noqa: E402

FACTS = LI.PAGES + "/facts"
DROPPED = FACTS + "/dropped.jsonl"
TIED = FACTS + "/tied.json"         # [[id, id, ...]]: each list is one fact that stands on several pages
MARKS = ("RULED", "PROPOSED", "DELEGATED", "BUILT", "OPEN")
NEAR, LIKE, SAME = 8, 0.75, 0.80        # how many near facts are shown; from which likeness; from which share of words in common it is the same fact


class Refused(Exception):
    pass


# ---- a page and its records -----------------------------------------------------------------------------------------
def facts_path(root, page):
    return os.path.join(root, FACTS, os.path.basename(page)[:-3] + ".jsonl")


def page_path(root, page):
    return os.path.join(root, LI.PAGES, os.path.basename(page))


def read(root, page):
    """-> the rows of a page, or None when the page has no records yet."""
    try:
        with open(facts_path(root, page), encoding="utf-8") as fh:
            return parse(fh.read())
    except FileNotFoundError:
        return None


def parse(text):
    return [json.loads(line) for line in text.split("\n") if line.strip()]


def is_fact(row):
    return "id" in row


def line_of(row):
    if is_fact(row):
        return row["says"] if row.get("as") == "plain" else "- " + row["says"]
    return "| %s | `%s` |" % (row["key"], row["file"]) if "key" in row else row["line"]


def printed(rows):
    """-> the text of the page."""
    return "\n".join(map(line_of, rows)) + "\n"


def _shape(text):
    """-> [(kind, body, state)] for each line of a page: fact, plain (a fact that is a table row or prose), key or line."""
    lines, out, head, state = text.split("\n")[:-1], [], "", ""
    for n, line in enumerate(lines):
        key = TP.KEY_ROW.match(line)
        if line.startswith("#"):
            head = line.strip("# ").strip()
            found = re.search(r"\b(PROPOSED|DELEGATED|OPEN)\b", head)
            state = found.group(1) if found else ""
            out.append(("line", line, ""))
        elif key and "| %s | `%s` |" % key.groups() == line:
            out.append(("key", key.groups(), ""))
        elif line.startswith("- "):
            out.append(("fact", line[2:], state))
        elif n < 3 or head == "Keys" or not line.strip() or re.match(r"^\|[-| :]+\|\s*$", line) or line.startswith("|") and re.match(r"^\|[-| :]+\|\s*$", (lines + [""])[n + 1]):
            out.append(("line", line, ""))      # the title, the note on the page, a table's head
        else:
            out.append(("plain", line, state))
    return out


def mark_of(says, state):
    found = LI.MARK.match(TP.POINTER.sub("", says))
    return found.group(1) if found else state or "RULED"


def _words(text):
    import lore_find as LF
    return LF.words_of(TP.POINTER.sub("", text))


def _slug(page, says, taken):
    name = "%s:%s" % (os.path.basename(page)[:-3], "-".join([w for w in _words(says) if w not in ("proposed", "delegated", "open", "built", "ruled")][:6]))
    n = 1
    while name + ("-%d" % n if n > 1 else "") in taken:
        n += 1
    return name + ("-%d" % n if n > 1 else "")


def things(root):
    """-> [(the first name of a thing, a pattern that finds any of its names in a text)]. A name of one common word does not count."""
    try:
        with open(os.path.join(root, LI.NAMES, "names.jsonl"), encoding="utf-8") as fh:
            rows = parse(fh.read())
    except FileNotFoundError:
        return []
    out = []
    for r in rows:
        names = [n for n in (re.sub(r"^(the|a|an) ", "", n, flags=re.I) for n in r["names"]) if len(n) > 2 and (" " in n or re.search(r"[A-Z]", n))]
        if names:
            out.append((r["name"], re.compile(r"\b(?:%s)(?:s|'s)?\b" % "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True)))))
    return out


def _his(root, page):
    """-> {statement: [(id, day)]}: the texts of his that the lock of the page holds as sources."""
    try:
        with open(TP.lock_path(page_path(root, page)), encoding="utf-8") as fh:
            lock = json.load(fh)
    except FileNotFoundError:
        return {}
    out = {}
    for row in lock["statements"]:
        got = out.setdefault(row["statement"].strip(), [])
        for source in row["sources"].values():
            if source["file"].endswith(".jsonl"):
                for line in source["text"]:
                    try:
                        r = json.loads(line)
                    except ValueError:
                        continue
                    name = r.get("id") if "words" in r and "about" in r else r.get("key") if r.get("ev") == "said" else \
                        "ledger:%s:%s" % (r.get("seat"), r.get("tsn") or r.get("ts")) if r.get("ownerSaid") or r.get("byCard") else ""
                    if name and name not in [i for i, _ in got]:
                        got.append((name, LI._day(r.get("at") or r.get("ts") or "")))
    return out


def rows_of(root, page, text, old=(), takes=None):
    """-> the rows of a page that says `text`. `old`: its rows until now; a statement that did not change keeps its row, and one
    that was reworded keeps its id and holds the text that it replaced. `takes`: {new statement: the id of the one that it replaces}."""
    shape, was = _shape(text), [r for r in old if is_fact(r)]
    said = [body for kind, body, _ in shape if kind in ("fact", "plain")]
    kept, news = {}, {}
    for op, a, b, c, d in difflib.SequenceMatcher(None, [r["says"] for r in was], said, autojunk=False).get_opcodes():
        if op == "equal":
            kept.update({c + i: was[a + i] for i in range(b - a)})
        else:
            free = list(range(a, b))
            for j in range(c, d):
                told = next((i for i in free if was[i]["id"] == (takes or {}).get(said[j])), None)
                if told is not None:
                    news[j] = was[told]
                    free.remove(told)
            for j in [j for j in range(c, d) if j not in news]:       # a line that moved inside the page, else the old line that is most like it
                best = max(free, key=lambda i: difflib.SequenceMatcher(None, was[i]["says"], said[j]).ratio(), default=None)
                if best is not None and difflib.SequenceMatcher(None, was[best]["says"], said[j]).ratio() > 0.5:
                    news[j] = was[best]
                    free.remove(best)
    gone = {r["says"]: r for r in was if r not in kept.values() and r not in news.values()}
    taken, about, his, out, n = {r["id"] for r in was} | {r["id"] for r in dropped(root)}, None, _his(root, page), [], 0
    for kind, body, state in shape:
        if kind == "key":
            out.append({"key": body[0], "file": body[1]})
        elif kind == "line":
            out.append({"line": body})
        else:
            row = kept.get(n) or gone.pop(body, None)
            if row is None:
                about = things(root) if about is None else about
                before = news.get(n)
                name = before["id"] if before else _slug(page, body, taken)
                taken.add(name)
                row = {"id": name, "about": [thing for thing, names in about if names.search(body)]}
                if before:
                    row["replaces"] = (before.get("replaces") or []) + [{"says": before["says"], "until": _today()}]
            told = his.get(body.strip(), [])
            day = max(LI.DATE.findall(body) or [d for _, d in told] or [""])
            row = {"id": row["id"], "mark": mark_of(body, state), "says": body, "about": row["about"], "date": day, "his": [i for i, _ in told],
                   **({"as": "plain"} if kind == "plain" else {}), **({"replaces": row["replaces"]} if row.get("replaces") else {})}
            out.append(row)
            n += 1
    return out


def _today():
    return dt.datetime.now().astimezone().strftime("%Y-%m-%d")


def dropped(root):
    try:
        with open(os.path.join(root, DROPPED), encoding="utf-8") as fh:
            return parse(fh.read())
    except FileNotFoundError:
        return []


def tied(root):
    """-> [[id, ...]]: the facts that stand on more than one page."""
    try:
        with open(os.path.join(root, TIED), encoding="utf-8") as fh:
            return json.load(fh)
    except FileNotFoundError:
        return []


def tied_to(root, name):
    """-> the ids of the same fact on other pages. A line that left its page since then is no longer one."""
    live = {row["id"] for _, _, row, _ in every(root)}
    return [i for group in tied(root) if name in group for i in group if i != name and i in live]


def tie(root, ids, apart=()):
    """`ids` are one fact from now on, with every fact that one of them was tied to. `apart`: ids that are tied to nothing now."""
    live, groups, one = {row["id"] for _, _, row, _ in every(root)}, [], set(ids)
    for group in tied(root):
        if one & set(group):
            one |= set(group)
        else:
            groups.append(group)
    groups = [sorted(i for i in g if i in live and i not in apart) for g in groups + [one]]
    _save(os.path.join(root, TIED), "[\n%s\n]\n" % ",\n".join(json.dumps(g, ensure_ascii=False) for g in sorted(g for g in groups if len(g) > 1)))


def _save(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as fh:
        fh.write(text)
    os.replace(path + ".tmp", path)


def save(root, page, rows):
    _save(facts_path(root, page), "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))


# ---- is a page the print of its records? ----------------------------------------------------------------------------
def hand_edit(page, root):
    """-> why this page is not the print of its records, with the repair; "" when it is, and in a tree that holds no records."""
    if not os.path.isdir(os.path.join(root, FACTS)):
        return ""
    name = os.path.basename(page)
    repair = "REPAIR: ./lore fact adopt %s" % name
    rows = read(root, page)
    if rows is None:
        return "%s has no records in %s. %s" % (name, FACTS, repair)
    with open(page, encoding="utf-8") as fh:
        now, want = fh.read().split("\n"), printed(rows).split("\n")
    if now == want:
        return ""
    at = next((i for i, (a, b) in enumerate(zip(now, want)) if a != b), min(len(now), len(want)))
    return "page line %d was written by hand: the page is not the print of its records (%s/%s.jsonl). %s" % (at + 1, FACTS, name[:-3], repair)


def faults(root, pages=()):
    """-> every fault of the records, as text."""
    out, ids, known = [], {}, {name for name, _ in things(root)}
    for page in TP.page_files(root):
        name = os.path.basename(page)
        if pages and name not in pages:
            continue
        why = hand_edit(page, root)
        rows = read(root, page) or []
        if why:
            out.append(why)
            continue
        for number, (row, (kind, body, state)) in enumerate(zip(rows, _shape(printed(rows))), 1):
            if not is_fact(row):
                continue
            where = "%s:%d (%s)" % (name, number, row["id"])
            if row["id"] in ids:
                out.append("%s: the same id stands at %s" % (where, ids[row["id"]]))
            ids[row["id"]] = where
            if row["mark"] != mark_of(body, state):
                out.append("%s: its mark is %s, and its text and heading say %s. REPAIR: ./lore fact adopt %s" % (where, row["mark"], mark_of(body, state), name))
            lost = [t for t in row["about"] if known and t not in known]
            if lost:
                out.append("%s is about %s, and names.jsonl holds no such thing. REPAIR: ./lore fact adopt %s --names" % (where, ", ".join(lost), name))
    return out


# ---- which facts stand near a new one? ------------------------------------------------------------------------------
def every(root):
    """-> [(page name, line, row, head)] of every fact in this tree."""
    out = []
    for page in TP.page_files(root):
        rows, name, head = read(root, page), os.path.basename(page), ""
        if rows:
            title = line_of(rows[0]).strip("# ").strip()
            for number, row in enumerate(rows, 1):
                if is_fact(row):
                    out.append((name, number, row, title + (": " + head if head else "")))
                elif row.get("line", "").startswith("#") and number > 1:
                    head = row["line"].strip("# ").strip()
    return out


def _stems(text):
    return {w[:6] for w in _words(text)}


def same(a, b):
    """-> True when two statements say one fact in the same words: the numbers agree, and most words."""
    x, y = _stems(a), _stems(b)
    numbers = [set(re.findall(r"\d+(?:\.\d+)?", TP.POINTER.sub("", LI.DATE.sub("", t)))) for t in (a, b)]
    return len(x | y) > 3 and len(x & y) >= SAME * len(x | y) and numbers[0] == numbers[1]


def _plain(says):
    return " ".join(TP.POINTER.sub("", says).split())


class Near:
    """Every fact of this tree with its vector. Without the models it compares words only, and says so."""

    def __init__(self, root):
        self.all, self.blind, self.v = every(root), "", None
        try:
            import lore_meaning as LM
            self.model = LM.Embedder()
            import numpy as np
            texts = [_plain(row["says"]) for _, _, row, _ in self.all]
            hashes = [hashlib.sha1(t.encode()).digest() for t in texts]
            db = sqlite3.connect(os.path.join(LM.home(), "facts.sqlite"), timeout=300)     # budget: danger=two writers give each other up at once; evidence=the first run embeds each fact, 2026-12-28; longest=30s
            db.execute("CREATE TABLE IF NOT EXISTS vec (hash BLOB PRIMARY KEY, v BLOB) WITHOUT ROWID")
            have = dict(db.execute("SELECT hash, v FROM vec"))
            owed = {h: t for h, t in zip(hashes, texts) if h not in have}
            if owed:
                have.update({h: v.tobytes() for h, v in zip(owed, self.model.vectors(list(owed.values())))})
                db.executemany("INSERT OR IGNORE INTO vec VALUES (?, ?)", [(h, have[h]) for h in owed])
                db.commit()
            db.close()
            self.v = np.frombuffer(b"".join(have[h] for h in hashes), dtype=np.int8).reshape(len(hashes), LM.DIM).astype(np.float32) / (127 * 2.5) if hashes else None
        except CouldNotLook as e:
            self.blind = "COULD NOT LOOK by meaning, only by words: %s" % e

    def to(self, says, but=()):
        """-> [(likeness, page, line, row)] of the facts that stand near a statement, the nearest first."""
        mine, out = _stems(says), []
        like = [0.0] * len(self.all)
        if self.v is not None:
            v = self.model.vectors([_plain(says)])[0].astype("float32") / (127 * 2.5)
            like = (self.v @ v).tolist()
        for n, (page, line, row, _) in enumerate(self.all):
            if row["id"] in but:
                continue
            other = _stems(row["says"])
            share = len(mine & other) / max(1, min(len(mine), len(other))) if min(len(mine), len(other)) > 2 else 0
            if like[n] >= LIKE or share >= 0.6:
                out.append((max(like[n], share), page, line, row))
        return sorted(out, key=lambda x: -x[0])[:NEAR]


def gate(root, new, seen, but=()):
    """`new`: [(statement, head, the id that it replaces or "")]. Prints what stands near; Refused until it was seen."""
    if not new:
        return
    near, shown, copies = Near(root), [], []
    heads = {page: head.split(": ")[0] for page, _, _, head in near.all}
    if near.blind:
        print(near.blind)
    for says, head, replaces in new:
        excluded = {replaces} | {r for _, _, r in new if r} | set(but)
        got = near.to(says, excluded)
        plain = _plain(says)
        shown_ids = {row["id"] for _, _, _, row in got}
        exact = [(1.0, page, line, row) for page, line, row, _ in near.all
                 if row["id"] not in excluded | shown_ids and _plain(row["says"]) == plain]
        print("\n%s %s" % ("CHANGED:" if replaces else "NEW:", says))
        for like, page, line, row in got + exact:
            print("  near (%.2f): %s:%d %s| %s" % (like, page, line, "" if row["mark"] == "RULED" else row["mark"] + " ", " ".join(row["says"].split())))
            shown.append(row["id"] + row["says"])
            here = re.search(r"\bhere\b|\bthis place\b", says) and head.split(": ")[0] != heads[page]       # "No rain falls here" is another fact on each page
            if not here and (_plain(row["says"]) == plain or same(says, row["says"])):
                copies.append("%s:%d (%s) says it already, in the same words: %s\n  REPAIR: ./lore fact replace %s:%d \"...\"; or print it on this page too: ./lore fact also <page.md> --under \"<heading>\" %s:%d" % (
                    page, line, row["id"], row["says"], page, line, page, line))
        if not got and not exact:
            print("  nothing stands near it")
    if copies:
        raise Refused("\n".join(copies))
    word = hashlib.sha1("\n".join(sorted(shown) + [s for s, _, _ in new]).encode()).hexdigest()[:6]
    if shown and seen != word:
        raise Refused("NOT WRITTEN YET. Read the facts above. One that says the same or the opposite: ./lore fact replace <page>:<line> in place of a second "
                      "fact. When each may stand beside the new one, run the command again with --seen %s" % word)


# ---- the acts -------------------------------------------------------------------------------------------------------
def find(root, at):
    """-> (page name, index in rows, rows) of `<page.md>:<line>` or an id."""
    m = re.fullmatch(r"(?:.*/)?([\w-]+\.md):(\d+)", at)
    names = [m.group(1)] if m else [os.path.basename(p) for p in TP.page_files(root)]
    for name in names:
        rows = read(root, name) or []
        for i, row in enumerate(rows):
            if is_fact(row) and (i + 1 == int(m.group(2)) if m else row["id"] == at):
                return name, i, rows
    raise CouldNotLook("no fact stands at %s" % at)


def _pointer(root, rows, path, first, last):
    """-> `[KEY:line]`; a source with no key yet gets one, before the end of the table of keys."""
    path = path.replace(os.path.abspath(root) + "/", "")
    key = next((r["key"] for r in rows if r.get("file") == path), "")
    if not key:
        base = "HISWORDS" if path.endswith("his_words/words.jsonl") else re.sub(r"[^A-Z]", "", os.path.basename(path).rsplit(".", 1)[0].upper())[:9] or "SOURCE"
        taken = {r["key"] for r in rows if "key" in r}
        key = next(k for k in [base] + [base + c for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"] if k not in taken)
        at = max((i for i, r in enumerate(rows) if "key" in r or re.match(r"^\|[-| :]+\|\s*$", r.get("line", ""))), default=None)
        if at is None:
            raise CouldNotLook("the page has no table of keys")
        rows.insert(at + 1, {"key": key, "file": path})
    return "[%s:%d%s]" % (key, first, "-%d" % last if last != first else "")


def _sources(root, rows, his, froms):
    out = []
    for name in his:
        for path in [p for p in (LI.WORDS + "/words.jsonl", LI.SAID) if os.path.isfile(os.path.join(root, p))]:
            with open(os.path.join(root, path), encoding="utf-8") as fh:
                n = next((i for i, line in enumerate(fh, 1) if '"%s"' % name in line and name in (json.loads(line).get("id"), json.loads(line).get("key"))), 0)
            if n:
                out.append(_pointer(root, rows, path, n, n))
                break
        else:
            raise CouldNotLook("no text of his has the id %s (./lore prints the ids)" % name)
    for told in froms:
        m = re.fullmatch(r"(.+):(\d+)(?:-(\d+))?", told)
        if not m:
            raise CouldNotLook("--from takes <path>:<line>, not %s" % told)
        out.append(_pointer(root, rows, m.group(1), int(m.group(2)), int(m.group(3) or m.group(2))))
    return out


def head_of(rows, i):
    title = line_of(rows[0]).strip("# ").strip()
    head = next((r["line"].strip("# ").strip() for r in reversed(rows[1:i]) if r.get("line", "").startswith("#")), "")
    return title + (": " + head if head else "")


def write(root, page, rows, old):
    """Print the page from `rows`, pin it, and store the records. A page that cannot be pinned leaves everything as it was."""
    path = page_path(root, page)
    keep, was = {}, {r["id"]: r["says"] for r in old if is_fact(r)}
    for p in (path, TP.lock_path(path), facts_path(root, page)):
        if os.path.exists(p):
            with open(p, encoding="utf-8") as fh:
                keep[p] = fh.read()
    for r in rows:
        if is_fact(r) and was.get(r["id"], r["says"]) != r["says"]:
            lore_asked.carry(root, was[r["id"]], r["says"])
    try:
        for _ in range(200):        # each turn repairs one pointer whose text only moved
            _save(path, printed(rows))
            save(root, page, rows)
            try:
                TP.pin(path, root)
                break
            except TP.CouldNotLook as e:
                moved = re.match(r"page line (\d+), ([A-Z]+:\d+(?:-\d+)?): its text moved\. REPAIR: write (\[[A-Z]+:\d+(?:-\d+)?\])", str(e))
                if not moved:
                    raise
                row = rows[int(moved.group(1)) - 1]
                row["says"] = row["says"].replace("[%s]" % moved.group(2), moved.group(3))
        rows = rows_of(root, page, printed(rows), rows)
        for r in rows:          # a pointer that was repaired replaced no fact
            if r.get("replaces") and r["replaces"] != next((o.get("replaces") for o in old if o.get("id") == r["id"]), None):
                r["replaces"] = [x for x in r["replaces"] if TP.statement_body(x["says"]) != TP.statement_body(r["says"])]
                if not r["replaces"]:
                    del r["replaces"]
        save(root, page, rows)
        if printed(rows) != open(path, encoding="utf-8").read():
            raise CouldNotLook("the print of the records is not the page")
        _names_follow(root, page, {was[r["id"]]: r["says"] for r in rows if is_fact(r) and was.get(r["id"], r["says"]) != r["says"]}, printed(rows))
    except BaseException:
        for p in (path, TP.lock_path(path), facts_path(root, page)):
            if p in keep:
                _save(p, keep[p])
            elif os.path.exists(p):
                os.remove(p)
        raise
    return rows


def _files(root, name):
    return page_path(root, name), TP.lock_path(page_path(root, name)), facts_path(root, name)


def with_keys_of(root, rows, other, says):
    """-> `says`, a fact of the page `other`, with its pointers under the keys of the page `rows`, which gets the keys it lacks."""
    files = {r["key"]: r["file"] for r in other if "key" in r}
    return TP.POINTER.sub(lambda m: _pointer(root, rows, files[m.group(1)], int(m.group(2)), int(m.group(3) or m.group(2))), says)


def carry_to(root, name, says, ids):
    """Write the new words of a fact on each other page that tells it, with the same sources under the keys of that page."""
    out = []
    for one in ids:
        page, i, rows = find(root, one)
        old, row = [dict(r) for r in rows], rows[i]
        row["says"] = with_keys_of(root, rows, read(root, name), says)
        done = write(root, page, rows_of(root, page, printed(rows), old, {row["says"]: one}), old)
        out.append((page, next(n for n, r in enumerate(done, 1) if r.get("id") == one)))
    return out


def all_or_none(root, names, act):
    """Run `act`, which writes several pages. When one of them cannot be written, every page is as it was."""
    keep = {}
    for p in [p for name in names for p in _files(root, name)] + [os.path.join(root, p) for p in (DROPPED, TIED, lore_asked.FILE, LI.NAMES + "/names.jsonl")]:
        try:
            with open(p, encoding="utf-8") as fh:
                keep[p] = fh.read()
        except FileNotFoundError:
            keep[p] = None
    try:
        return act()
    except BaseException:
        for p, text in keep.items():
            if text is None:
                with contextlib.suppress(FileNotFoundError):
                    os.remove(p)
            else:
                _save(p, text)
        raise


def _names_follow(root, page, changed, text):
    """A named thing that rested on the old words of a fact rests on its new words. Prints what the row says of the thing."""
    path, out, told = os.path.join(root, LI.NAMES, "names.jsonl"), [], []
    if not changed or not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as fh:
        lines = fh.read().splitlines()
    for line in lines:
        row, moved = json.loads(line), False
        for at in row.get("from", []) + row.get("links", []):
            new = next((says for old, says in changed.items() if at.get("page") == os.path.basename(page) and at["words"] in old and at["words"] not in text), None)
            if new:
                at["words"], moved = " ".join(TP.POINTER.split(new)[0].split()[:10]), True
        out.append(json.dumps(row, ensure_ascii=False) if moved else line)
        if moved:
            told.append("  %s: %s" % (row["name"], row.get("what", "")))
    if told:
        _save(path, "\n".join(out) + "\n")
        print("These names rest on the changed fact. Read what %s/names.jsonl says of each, mend what is no longer so, and land that file too:\n%s" % (LI.NAMES, "\n".join(told)))


def _drop_note(root, rows, why):
    notes = dropped(root) + [{"id": r["id"], "says": r["says"], "until": _today(), "why": why} for r in rows]
    _save(os.path.join(root, DROPPED), "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in sorted(notes, key=lambda r: r["id"])))


def adopt(root, page, seen="", names=False, why="left out in an edit of the page"):
    """Take a page as it stands into the records. The first time, every statement goes in as it is."""
    name = os.path.basename(page)
    old = read(root, name)
    with open(page_path(root, name), encoding="utf-8") as fh:
        text = fh.read()
    if not text.endswith("\n"):
        text += "\n"
    if names and old:
        about = things(root)
        for r in old:
            if is_fact(r):
                r["about"] = [thing for thing, pattern in about if pattern.search(r["says"])]
    rows = rows_of(root, name, text, old or ())
    if printed(rows) != text:
        raise CouldNotLook("%s cannot be printed again as it stands" % name)
    before = {r["id"]: r for r in old or () if is_fact(r)}
    if old is None:
        save(root, name, rows)
        return "%s: %d facts are records now; the page prints again, byte for byte" % (name, sum(map(is_fact, rows)))
    new = [(r["says"], head_of(rows, i), r["id"] if r["id"] in before else "") for i, r in enumerate(rows) if is_fact(r)
           and TP.statement_body((before.get(r["id"]) or {"says": ""})["says"]) != TP.statement_body(r["says"])]
    ties = {one: tied_to(root, one) for _, _, one in new if one}
    for one, others in ties.items():
        for other in others:
            page, i, there = find(root, other)
            print("THE SAME FACT as %s, changed with it: %s:%d | %s" % (one, page, i + 1, there[i]["says"]))
    gate(root, new, seen, [i for others in ties.values() for i in others])
    gone = [r for i, r in before.items() if i not in {x.get("id") for x in rows}]

    def act():
        done = write(root, name, rows, old)
        if gone:
            _drop_note(root, gone, why)
        for one, others in ties.items():
            carry_to(root, name, next(r["says"] for r in done if r.get("id") == one), others)
    all_or_none(root, [name] + [find(root, i)[0] for others in ties.values() for i in others], act)
    return "%s: %d facts new or changed, %d dropped; the page is pinned" % (name, len(new), len(gone))


def follow(root, page):
    """After a program changed only the keys or pointers of a page (truestore_page.retire): its records say the same."""
    old = read(root, page)
    if old is not None:
        with open(page_path(root, page), encoding="utf-8") as fh:
            text = fh.read()
        rows = rows_of(root, page, text, old)
        if [r["says"] for r in rows if is_fact(r)] != [r["says"] for r in old if is_fact(r)]:
            raise CouldNotLook("%s: more than its keys changed" % os.path.basename(page))
        save(root, page, rows)


def main(args, root):
    said, plain, i = {"--his": [], "--from": [], "--under": [], "--after": [], "--seen": [], "--asked": [], "--why": []}, [], 0
    names, here = "--names" in args, "--here-only" in args
    args = [a for a in args if a not in ("--names", "--here-only")]
    while i < len(args):
        if args[i] in said:
            if i + 1 == len(args):
                raise CouldNotLook("%s names nothing" % args[i])
            said[args[i]].append(args[i + 1])
            i += 1
        else:
            plain.append(args[i])
        i += 1
    verb, seen = (plain or [""])[0], (said["--seen"] or [""])[0]
    try:
        if verb == "check":
            found = faults(root, [os.path.basename(p) for p in plain[1:]])
            for f in found:
                print("RED: " + f)
            print("%s: %d faults in the records of %d pages" % ("RED" if found else "GREEN", len(found), len(plain[1:]) or len(TP.page_files(root))))
            return 1 if found else 0
        if verb == "show" and len(plain) == 2:
            name, i, rows = find(root, plain[1])
            print("%s:%d\n%s" % (name, i + 1, json.dumps(rows[i], ensure_ascii=False, indent=1)))
            return 0
        if verb == "adopt" and len(plain) > 1:
            for page in plain[1:]:
                print(adopt(root, page, seen, names))
            return 0
        if verb == "add" and len(plain) == 3 and said["--under"]:
            name, rows = os.path.basename(plain[1]), read(root, plain[1])
            if rows is None:
                raise CouldNotLook("%s has no records" % name)
            old = [dict(r) for r in rows]
            row = _under(root, name, rows, said["--under"][0], (said["--after"] or [""])[0], " ".join(plain[2].split()))
            told = _sources(root, rows, said["--his"], said["--from"])
            row["says"] = " ".join([row["says"]] + told)
            return _new(root, name, rows, old, row, "", seen, said["--asked"])
        if verb == "replace" and len(plain) == 3:
            name, i, rows = find(root, plain[1])
            old, row = [dict(r) for r in rows], rows[i]
            row["says"] = " ".join(plain[2].split())
            row["says"] = " ".join([row["says"]] + _sources(root, rows, said["--his"], said["--from"]))
            return _new(root, name, rows, old, row, row["id"], seen, said["--asked"], here)
        if verb == "drop" and len(plain) == 2 and said["--why"]:
            name, i, rows = find(root, plain[1])
            ids = [rows[i]["id"]] + ([] if here else tied_to(root, rows[i]["id"]))

            def act():
                for one in ids:
                    page, i, rows = find(root, one)
                    old, row = [dict(r) for r in rows], rows.pop(i)
                    write(root, page, rows, old)
                    _drop_note(root, [row], said["--why"][0])
                    print("Dropped %s from %s; its text stands in %s" % (row["id"], page, DROPPED))
            all_or_none(root, [find(root, one)[0] for one in ids], act)
            return 0
        if verb == "also" and len(plain) == 3 and said["--under"]:
            name, rows = os.path.basename(plain[1]), read(root, plain[1])
            home, i, there = find(root, plain[2])
            if rows is None or home == name:
                raise CouldNotLook("%s %s" % (name, "has no records" if rows is None else "tells it already, at line %d" % (i + 1)))
            old = [dict(r) for r in rows]
            row = _under(root, name, rows, said["--under"][0], (said["--after"] or [""])[0], "")
            row["says"] = with_keys_of(root, rows, there, there[i]["says"])

            def act():
                done = write(root, name, rows_of(root, name, printed(rows), old), old)
                new = next(r for r in done if is_fact(r) and TP.statement_body(r["says"]) == TP.statement_body(row["says"]))
                tie(root, [there[i]["id"], new["id"]])
                print("Written: %s:%d (%s), one fact with %s:%d" % (name, done.index(new) + 1, new["id"], home, i + 1))
            all_or_none(root, [name], act)
            return 0
        if verb == "tie" and len(plain) > 2:
            at = [find(root, p) for p in plain[1:]]
            tie(root, [rows[i]["id"] for _, i, rows in at])
            print("One fact on %d pages: %s. Land it with %s" % (len({name for name, _, _ in at}), ", ".join(rows[i]["id"] for _, i, rows in at), TIED))
            return 0
    except Refused as e:
        print("\n" + str(e))
        return 1
    except TP.CouldNotLook as e:
        raise CouldNotLook(str(e)) from e
    print(__doc__)
    return 2


def _under(root, name, rows, heading, after, says):
    """Put a new fact in `rows`, as the last one under a heading, or after another fact. -> its row."""
    starts = [i for i, r in enumerate(rows) if r.get("line", "").startswith("#") and r["line"].strip("# ").strip() == heading.strip("# ").strip()]
    if not starts:
        raise CouldNotLook("%s has no heading \"%s\"; it has: %s" % (name, heading, "; ".join(r["line"].strip("# ") for r in rows if r.get("line", "").startswith("#"))))
    end = next((i for i in range(starts[0] + 1, len(rows)) if rows[i].get("line", "").startswith("#")), len(rows))
    at = max([i for i in range(starts[0], end) if is_fact(rows[i])] or [starts[0] + 1 if rows[starts[0] + 1].get("line") == "" else starts[0]])
    if after:
        at = find(root, after)[1]
    row = {"id": "", "mark": "", "about": [], "says": says}
    rows.insert(at + 1, row)
    return row


def was_open(says):
    return bool(lore_asked.OPEN.search(lore_asked.body(says)))


def _new(root, name, rows, old, row, was, seen, asked=(), here=False):
    if not TP.POINTER.search(row["says"]):
        raise Refused("REFUSED: a fact names its source: --his <id of his words>, or --from <path>:<line>")
    if asked and not was_open(row["says"]):
        raise Refused("REFUSED: --asked belongs to a fact that says OPEN")
    i = rows.index(row)
    others = tied_to(root, was) if was else []
    for one in others:
        page, at, there = find(root, one)
        print("%s: %s:%d | %s" % ("STAYS (--here-only)" if here else "THE SAME FACT, changed with it", page, at + 1, there[at]["says"]))
    gate(root, [(row["says"], head_of(rows, i), was)], seen, others)
    if asked:
        why = lore_asked.ask(root, name, row["says"], list(asked))
        if why:
            raise Refused("REFUSED: " + why)
    def act():
        done = write(root, name, rows_of(root, name, printed(rows), old, {row["says"]: was} if was else None), old)
        i = next(n for n, r in enumerate(done) if is_fact(r) and TP.statement_body(r["says"]) == TP.statement_body(row["says"]))
        if others and here:
            tie(root, others, {was})
        return done[i]["id"], [(name, i + 1)] + ([] if here else carry_to(root, name, done[i]["says"], others))
    one, at = all_or_none(root, [name] + [find(root, o)[0] for o in others], act)
    print("Written: %s (%s). Land it: ./publish -m \"...\" %s" % (", ".join("%s:%d" % a for a in at), one, " ".join(
        "%s/%s %s/%s %s/%s.jsonl" % (LI.PAGES, p, LI.PAGES, p[:-3] + ".lock.json", FACTS, p[:-3]) for p, _ in at)))
    return 0
