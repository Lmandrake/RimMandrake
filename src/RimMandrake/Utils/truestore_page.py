#!/usr/bin/env python3
"""truestore_page.py: a Truestore page (design/truestore/<name>.md) goes red when a source it cites has changed or is gone.

    python3 src/RimMandrake/Utils/truestore_page.py check [<page>...]     exit 0 green, 1 red, 2 could not look
    python3 src/RimMandrake/Utils/truestore_page.py pin <page>            record what every cited line says now
    python3 src/RimMandrake/Utils/truestore_page.py show <page>           each statement beside the text it cites
    python3 src/RimMandrake/Utils/truestore_page.py retire <file>...      let every page cite the file at the tag old-designs

Nobody edits a page: a program prints it from the records of its facts (design/truestore/facts/, `./lore fact`; lore_facts.py).

A page is plain sentences in `- ` lines. Each ends with pointers `[KEY:line]` or `[KEY:first-last]`; the table under
`## Keys` names the file of each key; a file in the folder with no such table and no lock is no page. `pin` writes `<name>.lock.json` beside the page: each statement of the page and
the exact text of each line it cites. Pin only after reading the statement beside its source (`show`). A pin of a page
that was red adds one row to the lock's `repairs` (`truestore.py count` prints how many there are).

A design file that no longer says what is true leaves the live tree, so that a search does not find it. A page can still
rest on it: the key then names it as `old-designs:<path>`, and the file is read at the git tag old-designs of its repo
(./old-designs reads that tag). `retire` changes the keys and the locks, before the file is removed.

Promises, each with its test in selftest_truestore_page.py:
  * a cited line that was edited or removed is red, and the report names the statement of the page that rests on it;
  * a cited line that only moved, with its text whole, stays green (the report gives the new line number), and so does one
    in which the path of a retired page now reads `old-designs:<path>`;
  * a pin of an unchanged statement whose cited text moved is refused, and the refusal gives the pointer to write;
  * a statement that was added or reworded since the pin is red, and so is a statement that cites nothing;
  * a missing page, lock or source file is never green: a missing source is red, a missing page or lock is exit 2;
  * a key `old-designs:<path>` is read at the tag, in this repo and in another; a file that is not at the tag is red, and
    a repo that cannot give the tag is exit 2; `retire` refuses a file when a cited text is not the text at the tag;
  * a cited ticket (infrastructure/state/items/<ID>.md) is read where it stands now, also after a close moved its text to
    items/closed/ or a reopen moved it back; a ticket whose text changed, or that stands in neither folder, is red;
  * a source in another repo (~/hansolo) is read at that repo's origin/main by check, pin and show alike, and so is one cited
    by the HanSolo path of another machine (/home/<user>/hansolo/...) that this disk does not hold: in this machine's clone;
  * on a page that holds the line HIS_WORDS_ONLY, a statement that does not start PROPOSED, DELEGATED, BUILT or OPEN is
    red when no line that it cites holds his own words (a quotation, or a ledger or said row that records his words);
  * a page that is not the print of its records is red, and its pin is refused with the command that takes the edit in; `retire`
    takes the records with it (the tests are in selftest_lore_facts.py);
  * a line that says OPEN is red, and its pin is refused, until ./lore was asked for it in three ways (lore_asked.py; the
    test is in selftest_lore.py).

What it cannot see: a quotation that is not his, and a new ruling written somewhere the page does not cite. It compares
text; it does not judge whether the statement follows from the text.
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lore_asked  # noqa: E402

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
PAGES = "design/truestore"
POINTER = re.compile(r"\[([A-Z]+):(\d+)(?:-(\d+))?\]")
HIS_WORDS_ONLY = "Each RULED line on this page cites his own words."
NOT_RULED = re.compile(r"(PROPOSED|DELEGATED|BUILT|OPEN)\b")
OLD = "old-designs:"        # before the path of a key: the file stands at this tag, not in the live tree
TICKET = re.compile(r"infrastructure/state/items/(closed/)?([^/]+\.md)")
KEY_ROW = re.compile(r"^\|\s*([A-Z]+)\s*\|\s*`([^`]+)`\s*\|\s*$")
# a key may cite HanSolo by the path of another machine's clone (Archmagi's /home/<user>/hansolo/...): the part before the
# first of these folders is that clone, and the rest is read in this machine's clone (lore_index.hansolo())
HANSOLO_AT = re.compile(r"^(/.*/hansolo)/((?:concepts|runs|runs_staging|harness|agents|console|design|field_guide|recall|lore)/.*)$", re.I)


class CouldNotLook(Exception):
    pass


def read_lines(path):
    with open(path, encoding="utf-8-sig") as f:
        return [line.rstrip("\r\n") for line in f]


def git(top, *args):
    r = subprocess.run(["git", "-C", top, *args], capture_output=True, timeout=120)     # budget: danger=a hung git holds a launch or the end of a landing; longest=1s
    return r.returncode, r.stdout.decode("utf-8", "replace")


def text_lines(text):
    return [line.rstrip("\r") for line in text.lstrip("\ufeff").split("\n")[:-1 if text.endswith("\n") else None]]


def live(path):
    """-> the path of a key without the mark of a retired file."""
    return path[len(OLD):] if path.startswith(OLD) else path


def places(path):
    """-> the paths at which the file of a key can stand, the path of the key first. `rimflow close` moves the text of a
    ticket to items/closed/ and a reopen moves it back, and neither changes what the page rests on."""
    ticket = TICKET.fullmatch(path)
    if not ticket:
        return [path]
    return [path, "infrastructure/state/items/%s%s" % ("" if ticket.group(1) else "closed/", ticket.group(2))]


def local(full):
    """-> the path at which this machine holds `full`: a HanSolo path of another machine that is not on this disk is the same
    file in this machine's HanSolo clone. Any other path, or one with no clone here, is given back as it is."""
    found = HANSOLO_AT.match(full)
    if not found or os.path.exists(full):
        return full
    import lore_index                       # here, not at the top: it loads the reader of meaning, which a check needs not
    clone = lore_index.hansolo()
    return os.path.join(clone, found.group(2)) if clone else full


def stands(root, path):
    """-> True when the file of a key is in the live tree of `root`."""
    return any(os.path.isfile(local(os.path.join(root, p))) for p in places(path))


def source_lines(root, path, read=None):
    """-> the lines of the file of a key, or None when it is gone. `read`: see cited."""
    read = source_reader(root) if path.startswith(OLD) or not read else read
    for place in places(path):
        try:
            return read(place)
        except OSError:
            continue
    return None


def old_lines(root, path):
    """-> the lines of a retired file, at the tag old-designs of the repo that held it. FileNotFoundError: not at the tag."""
    full, tag = local(os.path.join(root, live(path))), "refs/tags/" + OLD[:-1]
    folder = os.path.dirname(full)
    while not os.path.isdir(folder):
        folder = os.path.dirname(folder)
    rc, top = git(folder, "rev-parse", "--show-toplevel")
    top = top.rstrip("\n")
    if rc or (git(top, "rev-parse", "-q", "--verify", tag)[0] and git(top, "fetch", "-q", "origin", tag + ":" + tag)[0]):
        raise CouldNotLook("no repo here gives the tag %s for %s" % (OLD[:-1], live(path)))
    rc, text = git(top, "show", "%s:%s" % (tag, os.path.relpath(os.path.realpath(full), os.path.realpath(top))))
    if rc:
        raise FileNotFoundError(path)
    return text_lines(text)


def source_reader(root):
    """-> the reader of a cited file. A file of this tree is read from the disk. A file of another repo (~/hansolo) is
    read at that repo's origin/main: its checkout here can stand behind, or hold another writer's draft. A file that its
    origin/main does not hold yet is read from the disk."""
    def read(path):
        if path.startswith(OLD):
            return old_lines(root, path)
        full = os.path.join(root, path)
        if not os.path.isabs(path):
            return read_lines(full)
        full = local(full)
        folder = os.path.dirname(full)
        while not os.path.isdir(folder):
            folder = os.path.dirname(folder)
        rc, top = git(folder, "rev-parse", "--show-toplevel")
        if rc == 0:
            top = top.rstrip("\n")
            rc, text = git(top, "show", "origin/main:" + os.path.relpath(os.path.realpath(full), os.path.realpath(top)))
            if rc == 0:
                return text_lines(text)
        elif not os.path.isfile(full):
            raise CouldNotLook("this machine has no repo that holds %s" % path)
        return read_lines(full)
    return read


def parse(page):
    """-> ({KEY: repo path}, [(page line number, statement text, [(key, first, last)])])."""
    try:
        lines = read_lines(page)
    except OSError as error:
        raise CouldNotLook("the page cannot be read: %s" % error) from error
    keys = {m.group(1): m.group(2) for m in map(KEY_ROW.match, lines) if m}
    statements = []
    for number, line in enumerate(lines, 1):
        if line.startswith("- "):
            pointers = [(k, int(a), int(b or a)) for k, a, b in POINTER.findall(line)]
            statements.append((number, line[2:].strip(), pointers))
    if not statements:
        raise CouldNotLook("the page holds no `- ` statement: %s" % page)
    return keys, statements


def lock_path(page):
    return os.path.splitext(page)[0] + ".lock.json"


def name(pointer):
    key, first, last = pointer
    return "%s:%d" % (key, first) + ("-%d" % last if last != first else "")


def cited(root, keys, pointer, cache, read=None):
    """-> (lines of the source file, the cited text as a list); raises LookupError with the plain cause.
    read(path) gives the lines from another place than source_reader (a landed commit); it raises OSError for no file."""
    key, first, last = pointer
    if key not in keys:
        raise LookupError("the page's key table has no key %s" % key)
    path = keys[key]
    if path not in cache:
        cache[path] = source_lines(root, path, read)
    source = cache[path]
    if source is None:
        raise LookupError("the source file is gone: %s" % path)
    if first < 1 or last < first or last > len(source):
        raise LookupError("%s has %d lines" % (path, len(source)))
    return source, source[first - 1:last]


def holds_his_words(path, text):
    """-> True when the cited `text` holds words of his: a row of a .jsonl store that records them, or a quotation."""
    if not path.endswith(".jsonl"):
        return any(mark in line for line in text for mark in '"\u201c')
    for line in text:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if any(str(row.get(field) or "").strip() for field in ("ownerSaid", "byCard", "words")):
            return True
    return False


def plain(lines):
    """-> the lines without the mark before the path of a page that left the live tree (`old-designs:`; in HanSolo also the
    X/ that says RimMandrake): that a page left changes no statement."""
    return [line.replace(OLD, "").replace("X/`design/", "`design/") for line in lines]


def moved_to(source, text):
    """-> the line number where `text` now stands whole, or None."""
    source, text = plain(source), plain(text)
    return next((i + 1 for i in range(len(source) - len(text) + 1) if source[i:i + len(text)] == text), None)


def at_the_tag(root, source):
    """-> True when the text that a lock holds stands in the retired copy of its file: the file was retired, not changed."""
    if stands(root, live(source["file"])):
        return False
    try:
        return moved_to(old_lines(root, source["file"]), source["text"]) is not None
    except (OSError, CouldNotLook):
        return False


def repairs_before(page, root, cache):
    """-> the lock's rows of repairs, with one more when a line that the lock holds is no longer in its source: the page
    was red, and this pin is its repair. A line that only moved is no repair. No lock yet: no rows."""
    try:
        with open(lock_path(page), encoding="utf-8") as f:
            lock = json.load(f)
        held = [source for row in lock["statements"] for source in row["sources"].values()]
    except FileNotFoundError:
        return []
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise CouldNotLook("the old lock cannot be read (%s): restore it from git, so its repairs stay counted" % error) from error
    changed = set()
    for source in held:
        path = source["file"]
        if path not in cache:
            cache[path] = source_lines(root, path)
        if (cache[path] is None or moved_to(cache[path], source["text"]) is None) and not at_the_tag(root, source):
            changed.add(path)
    rows = list(lock.get("repairs") or [])
    if changed:
        rows.append({"at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                     "changed": sorted(changed)})
    return rows


def statement_body(text):
    """-> statement prose without `[KEY:line]` pointers, so fixing one pointer on a line keeps the rest watched."""
    return POINTER.sub("", text).strip()


def pinned_sources(page):
    """-> {statement body: {pointer name: source}} of the lock; {} when the page has no lock that reads (repairs_before tells)."""
    try:
        with open(lock_path(page), encoding="utf-8") as f:
            held = {}
            for row in json.load(f)["statements"]:
                held.setdefault(statement_body(row["statement"]), {}).update(row["sources"])
            return held
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}


def _hand_edit(page, root):
    import lore_facts       # it imports this file
    return lore_facts.hand_edit(page, root)


def pin(page, root=REPO):
    why = _hand_edit(page, root)
    if why:
        raise CouldNotLook(why)
    keys, statements = parse(page)
    held = pinned_sources(page)
    cache, out, asked = {}, [], lore_asked.records(root)
    for number, text, pointers in statements:
        if not pointers:
            raise CouldNotLook("page line %d cites nothing: %s" % (number, text))
        why = lore_asked.fault(text, page, number, asked)
        if why:
            raise CouldNotLook("page line %d %s: %s" % (number, why, text))
        resolved = []
        for pointer in pointers:
            try:
                resolved.append((pointer, cited(root, keys, pointer, cache)[1], None))
            except LookupError as error:
                resolved.append((pointer, None, error))
        prev = held.get(statement_body(text), {})
        new_texts = {(keys.get(pointer[0]), tuple(now)) for pointer, now, _ in resolved if now is not None}
        sources = {}
        for pointer, now, error in resolved:
            src_file = keys.get(pointer[0])
            was_src = prev.get(name(pointer)) or {}
            was = was_src.get("text")
            if was and live(was_src.get("file") or "") == live(src_file or "") and plain(was) != plain(now or []) and (src_file, tuple(was)) not in new_texts:
                source = cache.get(src_file)
                at = moved_to(source, was) if source else None
                if at:
                    raise CouldNotLook("page line %d, %s: its text moved. REPAIR: write [%s] on the page, then pin again" % (
                        number, name(pointer), name((pointer[0], at, at + len(was) - 1))))
            if error is not None:
                raise CouldNotLook("page line %d, %s: %s" % (number, name(pointer), error)) from error
            if not any(line.strip() for line in now):
                raise CouldNotLook("page line %d, %s: the cited line is empty" % (number, name(pointer)))
            sources[name(pointer)] = {"file": src_file, "text": now}
        out.append({"statement": text, "sources": sources})
    repairs = repairs_before(page, root, cache)
    with open(lock_path(page), "w", encoding="utf-8") as f:
        json.dump({"page": os.path.basename(page), "repairs": repairs, "statements": out}, f, indent=1, ensure_ascii=False)
        f.write("\n")
    return out


def retire(paths, root=REPO):
    """Let every page that cites one of `paths` cite it at the tag. -> (pages changed, reds). A page whose lock holds a
    text of the file that is not at the tag is a red, and then nothing is changed."""
    want, reds, change = {live(p) for p in paths}, [], []
    for page in page_files(root):
        keys, _ = parse(page)
        mine = {path for path in keys.values() if path in want}
        if not mine:
            continue
        try:
            with open(lock_path(page), encoding="utf-8") as f:
                lock = json.load(f)
        except (OSError, ValueError) as error:
            raise CouldNotLook("the lock cannot be read (%s)" % error) from error
        old = {}
        for path in mine:
            try:
                old[path] = old_lines(root, path)
            except FileNotFoundError:
                old[path] = []
        for row in lock["statements"]:
            for pointer, source in row["sources"].items():
                if source["file"] not in mine:
                    continue
                if moved_to(old[source["file"]], source["text"]) is None:
                    reds.append("%s, %s: the text of %s at the tag is not the text that this statement rests on: %s" % (
                        os.path.basename(page), pointer, source["file"], row["statement"]))
                source["file"] = OLD + source["file"]
        lines = [m.group(0).replace("`%s`" % m.group(2), "`%s%s`" % (OLD, m.group(2))) if m and m.group(2) in mine else line
                 for line, m in ((line, KEY_ROW.match(line)) for line in read_lines(page))]
        change.append((page, "\n".join(lines) + "\n", lock))
    if not reds:
        for page, text, lock in change:
            with open(page, "w", encoding="utf-8") as f:
                f.write(text)
            with open(lock_path(page), "w", encoding="utf-8") as f:
                json.dump(lock, f, indent=1, ensure_ascii=False)
                f.write("\n")
            import lore_facts
            lore_facts.follow(root, page)
    return [page for page, _, _ in change], reds


def findings(page, root=REPO, read=None):
    """-> (reds, notes, count of statements, count of pointers). A red is a dict: `text`, the whole report of it, and
    for a cited line `file`, `line` and `now` (None when the line is gone)."""
    keys, statements = parse(page)
    try:
        with open(lock_path(page), encoding="utf-8") as f:
            locked = {row["statement"]: row["sources"] for row in json.load(f)["statements"]}
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise CouldNotLook("the lock cannot be read (%s); pin the page after you read it: truestore_page.py pin %s"
                           % (error, page)) from error
    cache, reds, notes, count, asked = {}, [], [], 0, lore_asked.records(root)
    why = _hand_edit(page, root)
    if why:
        reds.append({"text": why})
    his_words_only = HIS_WORDS_ONLY in "\n".join(read_lines(page))
    for number, text, pointers in statements:
        where = "page line %d" % number
        if not pointers:
            reds.append({"text": "%s cites nothing: %s" % (where, text)})
            continue
        why = lore_asked.fault(text, page, number, asked)
        if why:
            reds.append({"text": "%s %s: %s" % (where, why, text)})
        if text not in locked:
            reds.append({"text": "%s was added or reworded since the pin: %s" % (where, text)})
            continue
        if his_words_only and not NOT_RULED.match(text) and not any(
                holds_his_words(source["file"], source["text"]) for source in locked[text].values()):
            reds.append({"text": "%s is RULED, and no cited line holds his own words: %s" % (where, text)})
        for pointer in pointers:
            count += 1
            was = locked[text].get(name(pointer)) or {}
            try:
                source, now = cited(root, keys, pointer, cache, read)
            except LookupError as error:
                source, now = cache.get(keys.get(pointer[0])) or [], None
                cause = str(error)
            if now is not None and plain(now) == plain(was.get("text") or []):
                continue
            at = moved_to(source, was["text"]) if was.get("text") else None
            if at:
                notes.append("%s, %s: the text is whole and now starts at line %d" % (where, name(pointer), at))
                continue
            told = "%s, %s: %s\n    the page says: %s\n    pinned: %s\n    now:    %s" % (
                where, name(pointer), "the cited line has changed" if now is not None else cause, text,
                " / ".join(was.get("text") or ["(not in the lock)"])[:300],  # cut-ok: display only; the file and line are named beside it
                " / ".join(now)[:300] if now is not None else "(gone)")  # cut-ok: display only; the file and line are named beside it
            old = was.get("text") or []     # the first line of the range that differs is the changed line
            off = next((i for i, line in enumerate(now or []) if i >= len(old) or line != old[i]), 0)
            reds.append({"text": told, "file": keys.get(pointer[0]), "line": pointer[1] + off,
                         "now": now[off] if now else None})
    return reds, notes, len(statements), count


def check(page, root=REPO):
    """-> (reds as text, notes, count of statements, count of pointers)."""
    reds, notes, statements, pointers = findings(page, root)
    return [red["text"] for red in reds], notes, statements, pointers


def page_files(root=REPO):
    """-> the pages of `root`, sorted: each pinned name, and each file with a key table."""
    folder = os.path.join(root, PAGES)
    if not os.path.isdir(folder):
        return []
    entries = os.listdir(folder)
    names = ({f[:-len(".lock.json")] + ".md" for f in entries if f.endswith(".lock.json")}
             | {f for f in entries if f.endswith(".md") and "## Keys" in read_lines(os.path.join(folder, f))})
    return [os.path.join(folder, f) for f in sorted(names)]


def show(page, root=REPO):
    keys, statements = parse(page)
    cache = {}
    for number, text, pointers in statements:
        print("page line %d: %s" % (number, text))
        for pointer in pointers:
            try:
                got = " / ".join(line.strip() for line in cited(root, keys, pointer, cache)[1])
            except LookupError as error:
                got = "NOT READ: %s" % error
            print("    %s  %s" % (name(pointer), got[:1500]))  # cut-ok: display only; the file and line are named beside it


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("verb", choices=("check", "pin", "show", "retire"))
    ap.add_argument("pages", nargs="*")
    ap.add_argument("--root", default=REPO, help="the tree that holds the sources (default: this clone)")
    args = ap.parse_args(argv)
    folder = os.path.join(args.root, PAGES)
    pages = args.pages
    if args.verb == "retire":
        try:
            changed, reds = retire(pages, args.root)
        except CouldNotLook as error:
            print("COULD NOT LOOK: %s" % error)
            return 2
        for red in reds:
            print("RED: " + red)
        print("RED: nothing was changed; repair the page first" if reds else
              "%d pages now cite at the tag: %s" % (len(changed), ", ".join(map(os.path.basename, changed)) or "none cited these files"))
        return 1 if reds else 0
    if not pages and args.verb == "check":
        pages = page_files(args.root)
    if not pages:
        print("COULD NOT LOOK: no Truestore page named, and none pinned in %s" % folder)
        return 2
    worst = 0
    for page in pages:
        try:
            if args.verb == "show":
                show(page, args.root)
            elif args.verb == "pin":
                print("PINNED %s: %d statements" % (page, len(pin(page, args.root))))
            else:
                reds, notes, statements, pointers = check(page, args.root)
                for note in notes:
                    print("moved: " + note)
                for red in reds:
                    print("RED: " + red)
                print("%s %s: %d statements, %d pointers, %d red, %d moved" % (
                    "RED" if reds else "GREEN", page, statements, pointers, len(reds), len(notes)))
                worst = max(worst, 1 if reds else 0)
        except CouldNotLook as error:
            print("COULD NOT LOOK: %s" % error)
            worst = 2
    return worst


if __name__ == "__main__":
    sys.exit(main())
