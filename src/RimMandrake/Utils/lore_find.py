#!/usr/bin/env python3
"""lore_find.py: the three searches of ./lore (by exact word, by the names of a thing, by meaning) and their join.

`find(question)` gives the lines that stand closest to the question, in parts: what is true now, his own words, the named things,
the planet and the game, what is proposed or open, and how much old text there is. A search that could not look is named in
`blind`, so that nobody reads "nothing found" where nobody looked. Page: design/specs/2026-12-28-lore-database/boundary.md.
"""
import collections
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import lore_index as LI  # noqa: E402
import lore_meaning as LM  # noqa: E402

SMALL = set("""a about all an and any are as at be been but by can could did do does ever for from had has have he her his how i if in
into is it its me much many my no not of on one or our out so some still than that the their them then there they this to us was we were what when
where which who whom whose why will with would you your something anything someone happens happen called name names""".split())
CLOSE = 5.0         # above this score a line surely speaks of the question: FOUND (page, MEASURED)
LENDS = -2.0        # above this score a named thing brings the lines that it rests on into the answer
WEIGHT = 20.0       # what the likeness by meaning adds to the score of the pair
OPEN_MARKS = ("PROPOSED", "OPEN")
PARTS = ("true", "his", "things", "planet", "open", "design")


class Row(dict):
    __getattr__ = dict.get


def words_of(text):
    got = re.findall(r"[a-z0-9]+", text.casefold().replace("'s", "").replace("’s", ""))
    return [w for w in dict.fromkeys(got) if w not in SMALL and len(w) > 1] or [w for w in dict.fromkeys(got)]


def _match(words):
    return " OR ".join('"%s"' % w for w in words)


def by_word(db, words, kinds, most, marks=None):
    """-> [row id], the best first, by the words of the question alone (BM25)."""
    if not words:
        return []
    where = "" if marks is None else " AND r.mark %s (%s)" % ("IN" if marks else "NOT IN", ",".join("'%s'" % m for m in OPEN_MARKS))
    return [i for (i,) in db.execute(
        "SELECT r.id FROM fts JOIN row r ON r.id = fts.rowid WHERE fts MATCH ? AND r.kind IN (%s)%s ORDER BY bm25(fts, 1.5, 1.0, 1.5) LIMIT ?" % (
            ",".join("?" * len(kinds)), where), (_match(words), *kinds, most))]


def _named(text):
    """-> the form in which a name is compared: small letters, no article, no plural."""
    got = re.findall(r"[a-z0-9]+", text.casefold().replace("'", "").replace("’", ""))
    return " ".join(w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in got if w != "the")


def _plain_word(db, name):
    """-> True for a name of one common word in small letters (the key, the tower): it names a thing only on its own page."""
    word = re.sub(r"^(the|a|an) ", "", name.strip(), flags=re.I)
    return re.fullmatch(r"[a-z]+", word) and db.execute("SELECT COUNT(*) FROM (SELECT 1 FROM fts WHERE fts MATCH ? LIMIT 400)", ('"%s"' % word,)).fetchone()[0] == 400


def by_name(db, question):
    """-> {id of a named thing: the name of it that stands in the question}; a name inside a longer one that stands there does not count."""
    asked, got = " %s " % _named(question), {}
    for i, more in db.execute("SELECT id, more FROM row WHERE kind = 'name'"):
        common = set()
        for name in json.loads(more)["names"]:
            form = _named(name)
            if len(form) > 2 and form not in SMALL and " %s " % form in asked:
                if _plain_word(db, name):
                    common.add(form)
                elif len(form) > len(got.get(i, "")):
                    got[i] = form
        # A single common noun is ambiguous; two different attested aliases of
        # this same thing together supply the missing context.
        if i not in got and len(common) > 1:
            got[i] = max(sorted(common), key=len)
    return {i: n for i, n in got.items() if not any(n != other and " %s " % n in " %s " % other for other in got.values())}


class Meaning:
    """The packs of vectors, read once."""

    def __init__(self, db):
        self.model = LM.Embedder()
        import numpy as np
        self.np, self.packs = np, {}
        for part, ids, v in db.execute("SELECT part, ids, v FROM pack"):
            ids = np.frombuffer(ids, dtype=np.int64)
            self.packs[part] = (ids, np.frombuffer(v, dtype=np.int8).reshape(len(ids), LM.DIM))
        if "near" not in self.packs:
            raise LM.CouldNotLook("the vectors are not made yet (./lore refresh makes them)")

    def near(self, question, part, most):
        """-> [(row id, likeness)] of the nearest texts of a pack."""
        if part not in self.packs:
            return []
        np, (ids, v) = self.np, self.packs[part]
        q = self.model.question(question).astype(np.float32)
        like = np.concatenate([v[at:at + 20000].astype(np.float32) @ q for at in range(0, len(v), 20000)] or [np.zeros(0)]) / (127 * 2.5)
        top = np.argpartition(-like, min(most, len(like) - 1))[:most] if len(like) else []
        return sorted(((int(ids[i]), float(like[i])) for i in top), key=lambda x: -x[1])


def _load(db, ids):
    out = {}
    ids = [int(i) for i in ids]
    for at in range(0, len(ids), 500):
        for i, kind, mark, at_, who, head, text, more, line, repo, name in db.execute(
                "SELECT r.id, r.kind, r.mark, r.at, r.who, r.head, r.text, r.more, r.line, s.repo, s.path FROM row r JOIN src s ON s.id = r.src "
                "WHERE r.id IN (%s)" % ",".join(map(str, ids[at:at + 500]))):
            out[i] = Row(id=i, kind=kind, mark=mark, at=at_, who=who, head=head, text=text, more=json.loads(more) if more else {},
                         line=line, repo=repo, path=name)
    return out


def _part(row):
    if row.kind == "truth":
        return "open" if row.mark in OPEN_MARKS else "true"
    return {"his": "his", "name": "things", "planet": "planet", "game": "planet", "design": "design"}[row.kind]


def _join(lists, most):
    """-> the ids of several rankings, the best first: a line that stands high in more than one comes first."""
    score = collections.Counter()
    for ranked in lists:
        for at, i in enumerate(ranked):
            score[i] += 1.0 / (20 + at)
    return [i for i, _ in score.most_common(most)]


def rests_on(db, thing):
    """-> the ids of the lines that a named thing rests on, and of the lines that its links rest on."""
    out = []
    for at in thing.more["rests"] + [k["at"] for k in thing.more["links"]]:
        if at.get("id"):
            got = db.execute("SELECT id FROM row WHERE who = ? AND kind = 'his'", (at["id"],)).fetchall()
        else:
            got = db.execute("SELECT r.id FROM row r JOIN src s ON s.id = r.src WHERE s.path = ? AND r.kind = 'truth' AND r.line = ?",
                             ("%s/%s" % (LI.PAGES, at["page"]), at["line"])).fetchall()
        out += [i for (i,) in got if i not in out]
    return out


TAKE = {"true": 30, "his": 30, "things": 10, "planet": 10, "open": 12, "design": 14}


def name_questions(db, question, exact, things):
    """Search an alias as both the formal name and the everyday name.

    Appending a formal name leaves the unfamiliar alias dominating the pair
    model. A separate ruling may use only a shorter name of the same thing.
    Replace only names actually matched, longest first; never add a guessed name.
    """
    asks = [question]
    for everyday in (False, True):
        rewritten = " %s " % _named(question)
        for i, alias in sorted(exact.items(), key=lambda item: -len(item[1])):
            thing = things[i]
            support = " " + " ".join(_named(r.text) for r in _load(db, rests_on(db, thing)).values()) + " "
            attested = [n for n in thing.more["names"] if " %s " % _named(n) in support]
            name = min(attested or [thing.who], key=lambda n: len(_named(n).split())) if everyday else thing.who
            rewritten = rewritten.replace(" %s " % alias, " %s " % _named(name))
        rewritten = rewritten.strip()
        if rewritten and all(_named(q) != rewritten for q in asks):
            asks.append(rewritten)
    return asks


def clause_questions(question, named):
    """Search coordinated clauses independently, keeping explicitly named topics."""
    pieces = [p.strip() for p in re.split(r"[,;?]|\b(?:and|or|but)\b", question, flags=re.I) if p.strip()]
    if len(pieces) < 2:
        return []
    context = ", ".join(dict.fromkeys(t.who for t in named.values()))
    return [p + (" (" + context + ")" if context else "") for p in pieces if len(words_of(p)) >= 2]


def open_cases_of(db, things):
    """Keep the OPEN facts on the canonical pages of an explicitly named topic."""
    pages = {LI.PAGES + "/" + at["page"] for thing in things.values() for at in thing.more["rests"] if at.get("page")}
    if not pages:
        return []
    return [i for i, in db.execute(
        "SELECT r.id FROM row r JOIN src s ON s.id=r.src WHERE r.kind='truth' AND r.mark='OPEN' AND s.path IN (%s)" %
        ",".join("?" for _ in pages), sorted(pages))]


def adjoining_facts(db, anchors):
    """One fact on either side keeps local context without crossing a section."""
    ids = set()
    for row in anchors:
        for compare, order in (("<", "DESC"), (">", "ASC")):
            ids.update(i for i, in db.execute(
                "SELECT r.id FROM row r JOIN src s ON s.id=r.src WHERE r.kind='truth' AND s.path=? "
                "AND r.head=? AND r.line %s ? ORDER BY r.line %s LIMIT 1" % (compare, order),
                (row.path, row.head, row.line)))
    return ids


def find(question, db=None, meaning=None, pairs=None, words_only=False):
    """-> {"parts": {part: [Row]}, "old": count, "blind": [why], "meta": dict}. words_only: the plain word search, to compare."""
    db = db or LI.open_file()
    m, blind = LI.meta(db), []
    words = words_of(question)
    kinds = {"true": (("truth",), ()), "his": (("his",), None), "things": (("name",), None), "planet": (("planet", "game"), None),
             "open": (("truth",), OPEN_MARKS), "design": (("design",), None)}
    ranked = {p: [by_word(db, words, k, TAKE[p], marks)] for p, (k, marks) in kinds.items()}
    old = db.execute("SELECT COUNT(*) FROM fts JOIN row r ON r.id = fts.rowid WHERE fts MATCH ? AND r.kind = 'old'",
                     (" AND ".join('"%s"' % w for w in words),)).fetchone()[0] if words else 0
    if words_only:
        got = _load(db, {i for lists in ranked.values() for i in lists[0]})
        return {"parts": {p: [got[i] for i in ranked[p][0]] for p in PARTS}, "old": old, "blind": [], "meta": m}
    if m.get("no_solo"):
        blind.append(m["no_solo"])
    exact = by_name(db, question)
    ranked["things"].insert(0, list(exact))
    named = _load(db, exact)
    asks = name_questions(db, question, exact, named)
    semantic_asks = [asks[-1]]
    clauses = clause_questions(question, named)
    asks += [q for q in clauses if q not in asks]
    clause_ids = set()
    topic_open = open_cases_of(db, named) if re.search(r"\b(?:open|undecided|unsettled|unresolved)\b", question, re.I) else []
    for ask in asks[1:]:
        for p, (k, marks) in kinds.items():
            ids = by_word(db, words_of(ask), k, TAKE[p], marks)
            ranked[p].append(ids)
            if ask in clauses and p != "things":
                clause_ids.update(ids[:TAKE[p]])
    try:
        meaning = meaning or Meaning(db)
        like = {}
        for ask in semantic_asks + clauses:
            near = meaning.near(ask, "near", 160)
            for i, value in near:
                like[i] = max(like.get(i, 0.0), value)
            got = _load(db, [i for i, _ in near])
            by_part = collections.defaultdict(list)
            for i, _ in near:
                if i in got:        # a landing can remove a row with a shared vector
                    by_part[_part(got[i])].append(i)
            for p, ids in by_part.items():
                ranked[p].append(ids[:TAKE[p]])
                if ask in clauses and p != "things":
                    clause_ids.update(ids[:TAKE[p]])
        if "design" not in meaning.packs:
            blind.append("the design pages by meaning: the first reading of them is still at work")
        ranked["design"].append([i for i, _ in meaning.near(question, "design", TAKE["design"])])
        pairs = pairs or LM.Pairs()
    except LM.CouldNotLook as e:
        blind.append("the search by meaning: %s" % e)
        pairs = None
    things = _load(db, _join(ranked["things"], TAKE["things"]))
    texts = [LI.embed_text("name", t.head, t.text, json.dumps(t.more)) for t in things.values()]
    told = {i: max(scores) for i, *scores in zip(things, *(pairs.scores(q, texts) for q in asks))} if pairs else {}
    lent = {}                   # a line that a named thing rests on answers a question that names the thing
    for i, thing in things.items():
        worth = told.get(i, 0.0)
        if i in exact or worth > LENDS:
            for at, row in enumerate(rests_on(db, thing)):
                lent[row] = max(lent.get(row, -99.0), worth - 0.5 - 0.3 * at)
    rows = _load(db, set(lent) | set(topic_open) | clause_ids | {i for p in PARTS if p != "things" for i in _join(ranked[p], TAKE[p])})
    if pairs:
        ids = list(rows)
        texts = ["%s. %s" % (rows[i].head, rows[i].text) for i in ids]
        told.update({i: max(s) + WEIGHT * (like.get(i, 0.55) - 0.55) for i, *s in zip(ids, *(pairs.scores(q, texts) for q in asks))})
    out = collections.defaultdict(list)
    for p in PARTS:
        order = _join(ranked[p], 999)
        for i, row in (things if p == "things" else rows).items():
            if _part(row) == p:
                base = told.get(i, -5.0) if pairs else -order.index(i) if i in order else -20.0
                row["score"] = max(base, lent.get(i, -99.0)) + (2.0 if i in exact else 0.0)
                out[p].append(row)
        out[p].sort(key=lambda r: -r["score"])
    # Atomic facts lose the immediately adjoining context of a matched rule.
    # The nearest six facts in each authority part lend one neighbour on either
    # side, within the same page section. Every neighbour keeps its own mark.
    context = _load(db, adjoining_facts(db, out["true"][:6] + out["open"][:6]) - set(rows))
    if context:
        ids = list(context)
        texts = ["%s. %s" % (context[i].head, context[i].text) for i in ids]
        scores = {i: max(s) for i, *s in zip(ids, *(pairs.scores(q, texts) for q in asks))} if pairs else {}
        for i, row in context.items():
            row["score"] = scores.get(i, -20.0)
            out[_part(row)].append(row)
        for part in ("true", "open"):
            out[part].sort(key=lambda r: -r["score"])
    out["his"] = _whole(db, out["his"])
    out["design"] = _once(out["design"])
    name = _named(question)
    places = out["planet"]
    exact = next((r for r in places if name and _named(r.head) == name), None)
    if exact is not None:
        exact["score"] = max(exact["score"], places[0]["score"], CLOSE + 1)
        places.remove(exact)
        places.insert(0, exact)
    return {"parts": out, "old": old, "blind": blind, "meta": m, "exact_place": exact is not None, "question": question,
            "topic_open": bool(topic_open)}


def _whole(db, rows):
    """-> the best piece of each of his texts. The words that replaced a text stand before it, found or not."""
    best = {}
    for r in rows:
        best.setdefault(r.who, r)
    out = []

    def put(r):
        if r in out:
            return
        for new in r.more.get("replaced") or []:
            newer = best.get(new["id"])
            if newer is None:
                newer = next(iter(_load(db, [i for (i,) in db.execute("SELECT id FROM row WHERE who = ? AND kind = 'his' ORDER BY line LIMIT 1", (new["id"],))]).values()), None)
                if newer:
                    newer["score"] = best.setdefault(new["id"], newer).setdefault("score", r["score"])
            if newer and r.who not in [n["id"] for n in newer.more.get("replaced") or []]:
                newer["score"] = max(newer["score"], r["score"])
                put(newer)
        out.append(r)
    for r in list(best.values()):
        put(r)
    return out


def _once(rows):
    out, seen = [], set()
    for r in rows:
        if r.text not in seen:
            seen.add(r.text)
            out.append(r)
    return out


def verdict(got):
    """-> FOUND, NOTHING or BLIND."""
    best = max([r["score"] for p in ("true", "his", "things", "open") for r in got["parts"][p][:1]] or [-99.0])
    if got.get("exact_place"):
        return "FOUND"
    if any(w.startswith("the search by meaning") for w in got["blind"]):
        return "FOUND" if any(got["parts"][p] for p in ("true", "his", "things", "open")) else "BLIND"
    if best > CLOSE:
        return "FOUND"
    return "BLIND" if got["blind"] else "NOTHING"
