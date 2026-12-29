#!/usr/bin/env python3
"""lore_index.py: the SQLite file behind ./lore, made from the files in git. Nobody edits it.

It holds one row for each statement of a Truestore page, each piece of the user's own words, each named thing, each name on the
planet, each thing of ours in the game, each piece of a design page, and each piece of a design page that was deleted
(marked old). `refresh()` compares the files of origin/main with what was read and reads only what changed; a text that was
embedded once is never embedded again. Page: design/specs/2026-12-28-lore-database/boundary.md.
"""
import collections
import datetime as dt
import fcntl
import fnmatch
import glob
import hashlib
import json
import os
import re
import sqlite3
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "rimflow")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import lore_meaning as LM  # noqa: E402
from lore_meaning import CouldNotLook  # noqa: E402

FORM = "7"          # raise it when a changed reader must read every source again: the lore then goes to a new file, and keeps its vectors
PAGES = "design/truestore"
WORDS = PAGES + "/his_words"
NAMES = PAGES + "/names"
SAID = "infrastructure/state/said/said.jsonl"
LEDGER = "infrastructure/state/ledger"
NEAR = ("truth", "his", "name", "game")     # what is searched by meaning first; design pages are the second pack
NO_PAGE = {"INDEX.md", "COMBED.md", "TRUESTORE_CARDS.md", "OPEN_BUT_ANSWERED.md"}
POINTER = re.compile(r"\s*\[([A-Z]+):(\d+)(?:-(\d+))?\]")
KEY_ROW = re.compile(r"^\|\s*([A-Z]+)\s*\|\s*`([^`]+)`\s*\|\s*$")
MARK = re.compile(r"\W*(PROPOSED|DELEGATED|BUILT|OPEN)\b")
DATE = re.compile(r"\b(2026-\d\d-\d\d)\b")

GIT_S = 600         # budget: danger=a hung git holds the refresh lock for good; evidence=the log of the deleted pages, 2026-12-28; longest=4s

TABLES = """
CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS src (id INTEGER PRIMARY KEY, repo TEXT, path TEXT, sha TEXT, kind TEXT, UNIQUE (repo, path, kind));
CREATE TABLE IF NOT EXISTS row (id INTEGER PRIMARY KEY, src INTEGER, line INTEGER, kind TEXT, mark TEXT, at TEXT, who TEXT,
                                head TEXT, text TEXT, more TEXT, hash BLOB);
CREATE INDEX IF NOT EXISTS row_src ON row (src);
CREATE INDEX IF NOT EXISTS row_hash ON row (hash);
CREATE INDEX IF NOT EXISTS row_who ON row (who);
CREATE VIRTUAL TABLE IF NOT EXISTS fts USING fts5 (head, text, names, content='', contentless_delete=1, tokenize='porter unicode61');
CREATE TABLE IF NOT EXISTS vec (hash BLOB PRIMARY KEY, v BLOB) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS pack (part TEXT PRIMARY KEY, ids BLOB, v BLOB);
"""


def path():
    """A form has its own file: an old clone that still runs an older reader never undoes the work of a newer one."""
    return os.path.join(LM.home(), "lore.%s.sqlite" % FORM)


def _take_along(db):
    """The first opening of a file of a new form: take the vectors of the newest older file, and delete the files that nobody wrote for a week."""
    others = sorted((p for p in glob.glob(os.path.join(LM.home(), "lore*.sqlite")) if p != path()), key=os.path.getmtime)
    if others:
        db.execute("ATTACH ? AS older", (others[-1],))
        if db.execute("SELECT 1 FROM older.sqlite_master WHERE name = 'vec'").fetchone():
            db.execute("INSERT OR IGNORE INTO vec SELECT * FROM older.vec")
        db.commit()
        db.execute("DETACH older")
    for p in others[:-1]:
        if time.time() - os.path.getmtime(p) > 7 * 86400:
            for end in ("", "-wal", "-shm"):
                if os.path.exists(p + end):
                    os.remove(p + end)


def open_file(write=False):
    """-> a connection. A reader never waits long, never writes, and needs no right to write in the folder."""
    if write:
        os.makedirs(LM.home(), exist_ok=True)
        db = sqlite3.connect(path(), timeout=300)     # budget: danger=two writers give each other up at once; evidence=the full read of 2026-12-28 holds the file so long; longest=23s
        db.execute("PRAGMA journal_mode = WAL")         # a question reads the file while a refresh writes it
        new = not db.execute("SELECT 1 FROM sqlite_master WHERE name = 'vec'").fetchone()
        db.executescript(TABLES)
        if new:
            _take_along(db)
        return db
    if not os.path.exists(path()):
        raise CouldNotLook("the lore file of this machine is not made yet: %s" % path())
    db = sqlite3.connect("file:%s?mode=ro" % path(), uri=True, timeout=30)     # budget: danger=a file that is locked for good hangs each question; evidence=a reader does not wait for a writer in WAL; longest=1s
    db.execute("BEGIN")         # a question reads one state of the file to its end, while a refresh writes the next one
    return db


def meta(db):
    return dict(db.execute("SELECT k, v FROM meta"))


# ---- git ------------------------------------------------------------------------------------------------------------
def git(repo, *args, stdin=None):
    r = subprocess.run(["git", "-C", repo, *args], capture_output=True, input=stdin, timeout=GIT_S)
    if r.returncode:
        raise CouldNotLook("git %s in %s: %s" % (args[0], repo, r.stderr.decode("utf-8", "replace").strip()[-300:]))  # cut-ok: the end of the error names its cause
    return r.stdout


def hansolo():
    """-> the HanSolo clone of this machine, or ""."""
    for d in (os.environ.get("HANSOLO_HOME"), "~/hansolo", "~/dev/HanSolo"):
        if d and os.path.isdir(os.path.join(os.path.expanduser(d), "concepts")):
            return os.path.expanduser(d)
    return ""


def tip(repo):
    """-> the commit that is read: origin/main, or what RM_LORE_REF names (a test, or a page that is not landed yet). Never
    HEAD by itself: it can be a commit that never lands, and no other clone could then bring the file up to date."""
    ref = os.environ.get("RM_LORE_REF") or "refs/remotes/origin/main"
    r = subprocess.run(["git", "-C", repo, "rev-parse", "-q", "--verify", ref + "^{commit}"], capture_output=True, text=True, timeout=GIT_S)
    if r.returncode:
        raise CouldNotLook("%s has no %s" % (repo, ref))
    return r.stdout.strip()


def origin(repo):
    """-> the name of the repo that this is a clone of, as `Lmandrake/RimMandrake`; its own path when it has no origin."""
    r = subprocess.run(["git", "-C", repo, "config", "remote.origin.url"], capture_output=True, text=True, timeout=GIT_S)
    url = r.stdout.strip() or os.path.abspath(repo)
    return "/".join(re.split(r"[/:]", re.sub(r"(\.git)?/*$", "", url))[-2:])


def a_stranger(m, rm):
    """-> True when the file holds the lore of another repo than `rm`: a test lands in small repos of its own."""
    return bool(m.get("rm")) and m.get("origin") != origin(rm)


def tree(repo, commit, folders):
    """-> {path: blob} of the files under `folders` at `commit`."""
    out = {}
    for line in git(repo, "ls-tree", "-r", "-z", commit, "--", *folders).decode("utf-8", "replace").split("\0"):
        if line:
            told, name = line.split("\t", 1)
            out[name] = told.split()[2]
    return out


def blobs(repo, names):
    """-> {name: text} of git objects named as `git cat-file --batch` takes them; an object that is not there is left out."""
    names = list(dict.fromkeys(names))
    if not names:
        return {}
    raw, out, at = git(repo, "cat-file", "--batch", stdin=("\n".join(names) + "\n").encode()), {}, 0
    for name in names:
        end = raw.index(b"\n", at)
        told = raw[at:end].split()
        at = end + 1
        if told[-1] == b"missing":
            continue
        size = int(told[2])
        out[name] = raw[at:at + size].decode("utf-8", "replace")
        at += size + 1
    return out


# ---- the readers: each gives rows (line, mark, at, who, head, text, names, more) ------------------------------------
def pieces(text, most=700):
    """-> [(line, piece)] of a long text: whole paragraphs, joined while they fit, and a long one cut at its sentences."""
    out, now, start = [], "", 1
    for number, line in enumerate(text.split("\n"), 1):
        line = line.strip()
        if not line:
            continue
        for part in [line] if len(line) <= most else re.findall(r".{1,%d}(?:(?<=[.!?;])\s+|$)|.{1,%d}(?:\s+|$)|\S{%d,}" % (most, most, most), line):
            if now and len(now) + len(part) > most:
                out.append((start, now.strip()))
                now = ""
            if not now:
                start = number
            now += part.strip() + "\n"
    if now.strip():
        out.append((start, now.strip()))
    return out


def page_rows(name, text):
    """-> the rows of a Truestore page: each `- ` statement, and each paragraph or table row between them."""
    lines = text.split("\n")
    title = re.sub(r"^#+\s*|\s*$", "", lines[0]) if lines else name
    keys = {m.group(1): m.group(2) for m in map(KEY_ROW.match, lines) if m}
    head, state, out = "", "", []
    for number, line in enumerate(lines, 1):
        if line.startswith("#"):
            head = line.strip("# ").strip()
            found = re.search(r"\b(PROPOSED|DELEGATED|OPEN)\b", head)
            state = found.group(1) if found else ""
            continue
        body = line[2:] if line.startswith("- ") else line
        if head == "Keys" or number <= 3 or not body.strip() or re.match(r"^\|[-| ]+\|\s*$", body):
            continue
        rests = ["%s:%s%s" % (keys.get(k, k), a, "-" + b if b else "") for k, a, b in POINTER.findall(body)]
        said = " ".join(POINTER.sub("", body).split())
        found = MARK.match(said)
        dates = DATE.findall(said)
        out.append((number, found.group(1) if found else state or "RULED", max(dates) if dates else "", "",
                    title + (": " + head if head else ""), said, "", {"rests": rests}))
    return out


def fact_rows(name, text):
    """-> the rows of a page, from the records of its facts: the page as they print it, with the id, the things and the texts that
    a fact replaced. A replaced text is an old row."""
    import lore_facts
    records, out = lore_facts.parse(text), []
    title = lore_facts.line_of(records[0]).strip("# ").strip() if records else name
    keys = {r["key"]: r["file"] for r in records if "key" in r}
    head = ""
    for number, told in enumerate(records, 1):
        if not lore_facts.is_fact(told):
            if number > 1 and told.get("line", "").startswith("#"):
                head = told["line"].strip("# ").strip()
            continue
        label = title + (": " + head if head else "")
        says = told["says"]
        rests = ["%s:%s%s" % (keys.get(k, k), a, "-" + b if b else "") for k, a, b in POINTER.findall(says)]
        for old in told.get("replaces") or []:
            body = " ".join(POINTER.sub("", old["says"]).split())
            out.append((number, "OLD", old["until"], "", label, "REPLACED %s: %s" % (old["until"], body), "", None))
        more = {"rests": rests, "id": told["id"], "about": told["about"]}
        out.append((number, told["mark"], told["date"], "", label, " ".join(POINTER.sub("", says).split()), "", more))
    return out


def unresolved_rows(name, text):
    """The conflict register is evidence of uncertainty, never a set of rulings.

    It has no page lock or canonical fact records. Keep its competing quotations
    and interim picks searchable, all in the OPEN part.
    """
    return [(line, "OPEN", at, who, head, said, names, more)
            for line, _, at, who, head, said, names, more in page_rows(name, text)]


def design_rows(text):
    """-> the pieces of a design page, each under its headings."""
    heads, out, now, start, fenced = [], [], [], 1, False

    def close():
        body = "\n".join(now).strip()
        if re.search(r"[A-Za-z]{3}", body):
            for line, part in pieces(body, 900):
                out.append((start + line - 1, "", "", "", " > ".join(h for _, h in heads[-3:]), part, "", None))
        now.clear()

    for number, line in enumerate(text.split("\n"), 1):
        if line.lstrip().startswith("```"):
            fenced = not fenced
        found = None if fenced else re.match(r"^(#+)\s+(.*)", line)
        if found:
            close()
            level = len(found.group(1))
            heads[:] = [h for h in heads if h[0] < level] + [(level, found.group(2).strip()[:160])]  # cut-ok: a heading only
            continue
        if not line.strip() and sum(map(len, now)) > 350:
            close()
        elif not (re.match(r"^[|\s:-]+$", line) and line.strip()):
            if not now:
                start = number
            if now or line.strip():
                now.append(line.rstrip())
    close()
    return out


def _json_rows(text):
    return [json.loads(line) for line in (text or "").split("\n") if line.strip()]


def _day(at):
    """-> the day in Pacific time of an instant of the stores."""
    if not at or len(at) < 11:
        return at or ""
    from zoneinfo import ZoneInfo
    return dt.datetime.fromisoformat(at.replace("Z", "+00:00")).astimezone(ZoneInfo("America/Los_Angeles")).strftime("%Y-%m-%d")


def _plain(text):
    return " ".join(re.findall(r"[^\W_]+", text.casefold()))


def his_rows(words, not_game, said, ledgers):
    """-> every text of his: first the store of the Truestore, then what he typed, then what the ledger alone holds."""
    import truestore_words as TW
    store = _json_rows(words)
    by_id = {r["id"]: r for r in store}
    no_game = {r["id"]: r.get("why") or "" for r in _json_rows(not_game)}
    out = []

    def add(who, at, about, question, text, option="", more=None):
        parts = pieces(text) or [(1, text)]
        for n, (_, part) in enumerate(parts, 1):
            told = dict(more or {}, **({"piece": [n, len(parts)]} if len(parts) > 1 else {}), **({"question": question} if question else {}),
                        **({"option": option} if option and n == 1 else {}))
            out.append((n, "OLD" if told.get("replaced") and not told["replaced"][0].get("part") else "", _day(at), who, about, part,
                        " ".join((question + " " + (option if n == 1 else "")).split()), told))

    for r in store:
        option = " ".join("%s: %s" % (label, told) for label, told in r.get("picked") or [] if told)
        new = [{"id": b["id"], "at": _day(by_id[b["id"]]["at"]), "about": by_id[b["id"]]["about"], "part": b.get("part") or ""}
               for b in r.get("replaced_by") or [] if b["id"] in by_id]
        add(r["id"], r["at"], r["about"], " ".join((r.get("question") or "").split()), r["words"], option,
            dict({"kind": r["kind"], "subjects": r["subjects"]}, **({"replaced": new} if new else {})))
    known = [_plain(r["words"]) for r in store]
    for r in _json_rows(said):
        if r.get("ev") != "said" or r["key"] in by_id or TW.NOT_HIS.match(r.get("words") or "") or not (r.get("words") or "").strip():
            continue
        known.append(_plain(r["words"]))
        add(r["key"], r["at"], "", "", r["words"], "", {"kind": "typed", "not_game": no_game.get(r["key"], "")})
    sea, seen = "\n" + "\n".join(known) + "\n", set()
    for name, text in ledgers:
        for line in text.split("\n"):
            if '"ownerSaid"' not in line and '"byCard"' not in line:
                continue
            e = json.loads(line)
            for field in ("ownerSaid", "byCard"):
                told = e.get(field)
                if not isinstance(told, str) or not told.strip():
                    continue
                plain = _plain(re.split(r"\s*(?:→|->)\s*", told, maxsplit=1)[-1] if field == "byCard" else told)
                if not plain or plain in seen or plain in sea:
                    continue
                seen.add(plain)
                add("ledger:%s:%s:%s" % (name, e.get("tsn") or e.get("ts") or "", field), e.get("ts") or "", str(e.get("id") or ""), "", told, "",
                    {"kind": "ledger"})
    return out


def name_rows(text, pages, words, said):
    """-> the rows of the named things. A place that a row rests on is found again by its words, so it gets today's line."""
    his = dict({r["key"]: r for r in _json_rows(said) if r.get("ev") == "said"}, **{r["id"]: r for r in _json_rows(words)})
    lines = {name: body.split("\n") for name, body in pages.items()}

    def where(at):
        if at.get("id"):
            row = his.get(at["id"])
            return {"id": at["id"], "at": _day(row["at"])} if row and at["words"] in row["words"] else None
        body = lines.get(at.get("page") or "")
        n = next((i for i, line in enumerate(body or [], 1) if at["words"] in line), 0)
        return {"page": at["page"], "line": n} if n else None

    out = []
    for number, r in enumerate(_json_rows(text), 1):
        rests = [(a, where(a)) for a in r.get("from") or []]
        links = [(k, where(k)) for k in r.get("links") or []]
        lost = [a["words"] for a, at in rests + links if at is None]
        out.append((number, "", "", r["name"], "%s (%s)" % (r["name"], r["kind"]), r["what"], "; ".join(r["names"] + (r.get("asked_as") or [])), {
            "names": r["names"], "asked_as": r.get("asked_as") or [], "rests": [at for _, at in rests if at],
            "links": [{"rel": k["rel"], "to": k["to"], "at": at} for k, at in links if at],
            "not": r.get("not_the_same_as") or [], "lost": lost}))
    return out


def planet_rows(text):
    return [(n, "", "", str(r.get("tile") or ""), r["name"], r["text"], r["kind"], {"kind": r["kind"]}) for n, r in enumerate(_json_rows(text), 1)
            if "name" in r]         # the first line says what the file was made from


def game_rows(text):
    return [(n, "", "", r["def"], r["label"], r["text"], re.sub(r"(?<=[a-z])(?=[A-Z])|_", " ", r["def"]), {"type": r["type"], "mod": r["mod"]})
            for n, r in enumerate(_json_rows(text), 1) if "def" in r]


# ---- which files ----------------------------------------------------------------------------------------------------
def not_lore():
    with open(os.path.join(HERE, "lore_sources.json"), encoding="utf-8") as fh:
        table = json.load(fh)
    return table, re.compile("|".join(fnmatch.translate(p) for p in table["not_lore"]))


def _sum(parts):
    return hashlib.sha1("\n".join(map(str, parts)).encode()).hexdigest()


def wanted(rm, rm_tip, solo, solo_tip):
    """-> {(repo, path, kind): (a hash that changes with the source, a function that gives its rows)}."""
    table, skip = not_lore()
    files = tree(rm, rm_tip, table["rimmandrake"] + [os.path.dirname(SAID), LEDGER])
    text = {}

    def get(repo, shas):
        text.update(blobs(repo, [s for s in shas if s and s not in text]))
        return [text.get(s, "") for s in shas]

    out = {}
    pages = {os.path.basename(p): sha for p, sha in files.items()
             if os.path.dirname(p) == PAGES and p.endswith(".md") and os.path.basename(p) not in NO_PAGE and PAGES + "/%s.lock.json" % os.path.basename(p)[:-3] in files}
    for name, sha in pages.items():
        facts = files.get("%s/facts/%s.jsonl" % (PAGES, name[:-3]))
        out["rm", "%s/%s" % (PAGES, name), "truth"] = (facts, lambda name=name, sha=facts: fact_rows(name, get(rm, [sha])[0])) if facts else (
            sha, lambda name=name, sha=sha: page_rows(name, get(rm, [sha])[0]))
    cases = PAGES + "/OPEN_CONFLICTS.md"
    if cases in files:
        sha = files[cases]
        out["rm", cases, "truth"] = (sha, lambda sha=sha: unresolved_rows("OPEN_CONFLICTS.md", get(rm, [sha])[0]))
    his = [files.get(p, "") for p in (WORDS + "/words.jsonl", WORDS + "/not_game.jsonl", SAID)]
    ledgers = [(os.path.basename(p)[:-6], sha) for p, sha in sorted(files.items()) if p.startswith(LEDGER) and p.endswith(".jsonl")
               and (p == LEDGER + "/events.jsonl" or os.path.dirname(p) == LEDGER + "/events")]
    out["rm", WORDS, "his"] = (_sum(his + ledgers), lambda: his_rows(*get(rm, his), zip([n for n, _ in ledgers], get(rm, [s for _, s in ledgers]))))
    for name, kind, reader in (("planet", "planet", planet_rows), ("game", "game", game_rows)):
        sha = files.get("%s/%s.jsonl" % (NAMES, name))
        if sha:
            out["rm", "%s/%s.jsonl" % (NAMES, name), kind] = (sha, lambda sha=sha, reader=reader: reader(get(rm, [sha])[0]))
    names = files.get(NAMES + "/names.jsonl")
    if names:
        out["rm", NAMES + "/names.jsonl", "name"] = (_sum([names, his[0], his[2]] + sorted(pages.items())), lambda: name_rows(
            get(rm, [names])[0], dict(zip(pages, get(rm, list(pages.values())))), *get(rm, [his[0], his[2]])))
    for repo, where, there in (("rm", rm, files), ("hansolo", solo, tree(solo, solo_tip, table["hansolo"]) if solo else {})):
        for p, sha in there.items():
            if p.endswith(".md") and p.startswith(("design/", "concepts/")) and not skip.match(p):
                out[repo, p, "design"] = (sha, lambda where=where, sha=sha: design_rows(get(where, [sha])[0]))
    return out


def deleted(repo, since, now, folders, skip):
    """-> {path: (day, text)} of the .md files that a commit of since..now deleted and that are not there now."""
    told = git(repo, "log", "--no-renames", "--diff-filter=D", "--name-only", "--format=%x01%H %cs", "%s..%s" % (since, now) if since else now, "--",
               *["%s/*.md" % f for f in folders]).decode("utf-8", "replace")
    live, out = set(tree(repo, now, folders)), {}
    for block in told.split("\1")[1:]:
        first, *names = [line for line in block.split("\n") if line.strip()]
        commit, day = first.split()
        for name in names:
            if name not in out and name not in live and not skip.match(name):       # the newest deletion comes first
                out[name] = (day, "%s^:%s" % (commit, name))
    text = blobs(repo, [at for _, at in out.values()])
    return {name: (day, text[at]) for name, (day, at) in out.items() if at in text}


# ---- making the file ------------------------------------------------------------------------------------------------
def _hash(head, text, names):
    return hashlib.sha1(("%s\n%s\n%s" % (head, text, names)).encode()).digest()[:12]


def _put(db, src, page_kind, rows):
    for line, mark, at, who, head, text, names, more in rows:
        kind = "old" if page_kind == "truth" and mark == "OLD" else page_kind
        got = db.execute("INSERT INTO row (src, line, kind, mark, at, who, head, text, more, hash) VALUES (?,?,?,?,?,?,?,?,?,?)", (
            src, line, kind, mark, at, who, head, text, json.dumps(more, ensure_ascii=False) if more else None, _hash(head, text, names)))
        db.execute("INSERT INTO fts (rowid, head, text, names) VALUES (?,?,?,?)", (got.lastrowid, head, text, names))


def _drop(db, src):
    db.execute("DELETE FROM fts WHERE rowid IN (SELECT id FROM row WHERE src = ?)", (src,))
    db.execute("DELETE FROM row WHERE src = ?", (src,))
    db.execute("DELETE FROM src WHERE id = ?", (src,))


def _source(db, repo, name, sha, kind):
    return db.execute("INSERT INTO src (repo, path, sha, kind) VALUES (?,?,?,?)", (repo, name, sha, kind)).lastrowid


def older_than_the_file(rm, m, now):
    """-> True when the file was made from a landing that this clone does not hold yet. A file made from a commit that was not
    landed (RM_LORE_REF) is never newer. m: meta(db)."""
    have = m.get("rm")
    if not have or have == now or m.get("ref"):
        return False
    return subprocess.run(["git", "-C", rm, "merge-base", "--is-ancestor", have, now], capture_output=True, timeout=GIT_S).returncode != 0


def stale(db, rm=REPO):
    """-> True when origin/main of a repo moved since the file was made."""
    m, solo = meta(db), hansolo()
    if a_stranger(m, rm):
        return False
    now = tip(rm)
    return (m.get("rm") != now and not older_than_the_file(rm, m, now)) or bool(
        solo and m.get("hansolo") != tip(solo)) or m.get("vectors") != "all"


def refresh(rm=REPO, full=False, tell=lambda text: None, meaning=True):
    """Bring the file up to origin/main. One caller at a time; another waits and then finds little to do. -> what changed, as text."""
    os.makedirs(LM.home(), exist_ok=True)
    with open(os.path.join(LM.home(), "refresh.lock"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        db = open_file(write=True)
        m = meta(db)
        if a_stranger(m, rm):
            db.close()
            raise CouldNotLook("the lore file of this machine holds the lore of %s, and this is a clone of %s" % (m.get("origin"), origin(rm)))
        try:
            told = _read(db, rm, full, tell)
            if meaning and meta(db).get("vectors") != "all":
                told += _embed(db, tell)
            if m.get("broken"):
                db.execute("DELETE FROM meta WHERE k = 'broken'")
            db.commit()
        except Exception as e:
            db.rollback()
            db.execute("INSERT OR REPLACE INTO meta VALUES ('broken', ?)", ("%s: %s: %s" % (_now(), type(e).__name__, e),))
            db.commit()
            raise
        finally:
            db.close()
    return told


def _now():
    return dt.datetime.now().astimezone().strftime("%Y-%m-%d %-I:%M %p")


def _read(db, rm, full, tell):
    m, now, solo = meta(db), tip(rm), hansolo()
    solo_tip = tip(solo) if solo else ""
    if older_than_the_file(rm, m, now):     # a full reading too: on 2026-12-28 one from a test's small repo emptied the file
        return "this clone is behind the lore file; "
    if not full and m.get("rm") == now and m.get("hansolo", "") == solo_tip and m.get("ref", "") == os.environ.get("RM_LORE_REF", ""):
        return ""
    want = wanted(rm, now, solo, solo_tip)
    have = {(repo, name, kind): (sha, i) for i, repo, name, sha, kind in db.execute("SELECT id, repo, path, sha, kind FROM src WHERE kind != 'old'")}
    changed = [k for k, (sha, _) in want.items() if full or have.get(k, ("",))[0] != sha]
    gone = [k for k in have if k not in want]
    tell("%d sources, %d to read, %d gone" % (len(want), len(changed), len(gone)))
    for key in gone + changed:
        if key in have:
            _drop(db, have[key][1])
    for key in changed:
        sha, rows = want[key]
        _put(db, _source(db, key[0], key[1], sha, key[2]), key[2], rows())
    table, skip = not_lore()
    if full:
        for (i,) in db.execute("SELECT id FROM src WHERE kind = 'old'").fetchall():
            _drop(db, i)
    for repo, where, there, folders in (("rm", rm, now, table["rimmandrake"]), ("hansolo", solo, solo_tip, table["hansolo"])):
        since = "" if full else m.get("old_" + repo, "")
        if not where or since == there:
            continue
        for name, (day, text) in deleted(where, since, there, folders, skip).items():
            for (i,) in db.execute("SELECT id FROM src WHERE repo = ? AND path = ? AND kind = 'old'", (repo, name)).fetchall():
                _drop(db, i)
            _put(db, _source(db, repo, name, "", "old"), "old", [(line, "OLD", day, who, head, part, names, more)
                                                                 for line, _, _, who, head, part, names, more in design_rows(text)])
        db.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", ("old_" + repo, there))
    for k, v in (("clone", os.path.abspath(rm)), ("rm", now), ("origin", origin(rm)), ("ref", os.environ.get("RM_LORE_REF", "")), ("hansolo", solo_tip), ("at", _now()), ("vectors", "owed"),
                 ("no_solo", "" if solo else "HanSolo's concept pages: this machine has no clone of HanSolo")):
        db.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", (k, v))
    return "%d sources read, %d gone; " % (len(changed), len(gone))


def embed(tell=lambda text: None):
    """Complete the vectors of a word-only index under the same lock as refresh."""
    os.makedirs(LM.home(), exist_ok=True)
    with open(os.path.join(LM.home(), "refresh.lock"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        db = open_file(write=True)
        try:
            with db:
                return _embed(db, tell)
        finally:
            db.close()


def _card_vectors(python, texts, tell):
    import numpy as np
    script = ("import json, sys, lore_meaning as m; "
              "sys.stdout.buffer.write(m.Embedder().vectors(json.load(sys.stdin)).tobytes())")
    try:
        r = subprocess.run([python, "-c", script], cwd=HERE, env=dict(os.environ, RM_LORE_CARD="1"),
                           input=json.dumps(texts).encode(), capture_output=True,
                           timeout=3600)  # budget: danger=a hung driver holds the refresh; longest=62s
        if r.returncode == 0 and len(r.stdout) == len(texts) * LM.DIM:
            return np.frombuffer(r.stdout, dtype=np.int8).reshape(len(texts), LM.DIM)
        tell("the graphics card failed, so the processor does it: " + r.stderr.decode(errors="replace").strip()[-300:])  # cut-ok: display only, keep the end where the error is named
    except (OSError, subprocess.SubprocessError) as e:
        tell("the graphics card failed, so the processor does it: %s" % e)
    return None


def _embed(db, tell):
    """Write vectors and packs in the transaction that owns their rows."""
    python, model, count = "", None, 0
    if not os.environ.get("RM_LORE_CARD"):
        os.nice(15)
        if sum(len(_owed(db, kinds)) for _, kinds in PACKS) >= CARD_FROM:
            python = LM.card()
    for part, kinds in PACKS:
        owed = _owed(db, kinds)
        if owed and python:
            tell("%d texts go to the graphics card" % len(owed))
            vectors = _card_vectors(python, [embed_text(*r[1:]) for r in owed], tell)
            if vectors is not None:
                db.executemany("INSERT OR REPLACE INTO vec VALUES (?, ?)", [(r[0], v.tobytes()) for r, v in zip(owed, vectors)])
                count += len(owed)
                owed = []
            else:
                python = ""
        for at in range(0, len(owed), BATCH):
            model = model or LM.Embedder(LM.LOW)
            some = owed[at:at + BATCH]
            tell("embedding %s: %d texts to go" % (part, len(owed) - at))
            vectors = model.vectors([embed_text(*r[1:]) for r in some])
            db.executemany("INSERT OR REPLACE INTO vec VALUES (?, ?)", [(r[0], v.tobytes()) for r, v in zip(some, vectors)])
            count += len(some)
            if len(owed) > BATCH:
                db.commit()         # half an hour of work on a machine with no card: a restart goes on from here
        _pack(db, part, kinds)
    db.execute("DELETE FROM vec WHERE hash NOT IN (SELECT hash FROM row)")
    db.execute("INSERT OR REPLACE INTO meta VALUES ('vectors', 'all')")
    return "%d texts embedded" % count


PACKS = (("near", NEAR), ("design", ("design",)))
BATCH = 1600
CARD_FROM = 3000     # fewer texts than this are done on two threads within minutes, and starting the card costs 10 s


def _owed(db, kinds):
    """-> [(hash, kind, head, text, more)] of the texts with no vector, each once."""
    return db.execute("SELECT hash, kind, head, text, more FROM row WHERE kind IN (%s) AND hash NOT IN (SELECT hash FROM vec) "
                      "GROUP BY hash ORDER BY MIN(id)" % ",".join("?" * len(kinds)), kinds).fetchall()


def _pack(db, part, kinds):
    """Write one pack: the vectors of a part in one piece, so that a question reads them in one go."""
    import numpy as np
    rows = db.execute("SELECT MIN(r.id), v.v FROM row r JOIN vec v ON v.hash = r.hash WHERE r.kind IN (%s) GROUP BY r.hash ORDER BY 1" % (
        ",".join("?" * len(kinds))), kinds).fetchall()
    ids, vectors = np.array([i for i, _ in rows], dtype=np.int64).tobytes(), b"".join(v for _, v in rows)
    if db.execute("SELECT ids, v FROM pack WHERE part = ?", (part,)).fetchone() != (ids, vectors):
        db.execute("INSERT OR REPLACE INTO pack VALUES (?, ?, ?)", (part, ids, vectors))


def embed_text(kind, head, text, more):
    """-> what the model reads of a row."""
    told = json.loads(more) if more else {}
    if kind == "name":
        return "%s, also called %s; %s. %s" % (head, ", ".join(told["names"]), "; ".join(told["asked_as"]), text)
    if kind == "his" and told.get("question"):
        return "%s. %s %s" % (head, told["question"][:300], text)  # cut-ok: the model reads 256 word pieces; his answer must be among them
    return "%s. %s" % (head, text) if head else text


def counts(db):
    return collections.OrderedDict(db.execute("SELECT kind, COUNT(*) FROM row GROUP BY kind ORDER BY kind"))
