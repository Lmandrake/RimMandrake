#!/usr/bin/env python3
"""lessons.py — the lessons inbox, one file per lesson (git plan Phase 5, 2026-10-02).

    python3 src/RimMandrake/Utils/lessons.py add "<the lesson, one paragraph>" [--seat BENCH] [--slug words] [--home <skill|doc path|NONE>] [--item <ID|NONE>] [--merge <existing lesson> | --distinct "<why it is not a twin>"]
    python3 src/RimMandrake/Utils/lessons.py render          # -> infrastructure/state/LESSONS_INBOX.md (gitignored view)
    python3 src/RimMandrake/Utils/lessons.py list            # count + newest paths
    python3 src/RimMandrake/Utils/lessons.py stats           # counts by seat/age/home; oldest undrained

`add` REFUSES (exit 2) a lesson whose first line, or whole text (TF-IDF cosine, as lesson_dup_rate.py), is a near-twin of an existing one, names the twin, and offers two ways
through: `--merge <that lesson's path>` appends the new text to it (no new file), or `--distinct "<reason>"` files it
anyway with a `distinct:` line holding the reason. An unreadable lessons folder or lesson is "could not look" (exit 3),
never "no twin". Why: warn-only was ignored; 4 of 10 clusters in the Crystallize 2026-W47 sweep were one lesson re-filed
3-5 times past the warning.

Each lesson is `infrastructure/state/lessons/<utc>-<seat>-<slug>.md`, holding the
lesson text only. Filing is CREATING a file, so two windows filing at once never
touch the same path and never conflict; curation (folding a lesson into its
owning skill) is DELETING the file — which a one-file inbox under `merge=union`
would have silently resurrected (git plan §2.5).

`infrastructure/state/lessons/README.md` is the inbox's standing header, not a
lesson. `LESSONS_INBOX.md` is a gitignored rendered view (listed in .gitignore, not
tracked): rebuilt by `render` on demand; never edit it — an edit there is lost on
the next render. A lesson's last line may be `home: <skill|doc path|NONE>`, its
proposed durable home. Before it may come `item: <ID|NONE>`, the item the lesson was learned on: --item, else the
session's item from the environment (RIMFLOW_ITEM, which close_evidence also reads). Only the footer counts: the `item:`/`home:` lines at the end of the file,
never a line of that shape inside the lesson text.
"""
import argparse
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get("LESSONS_ROOT") or os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
DIR = os.path.join(ROOT, "infrastructure", "state", "lessons")
VIEW = os.path.join(ROOT, "infrastructure", "state", "LESSONS_INBOX.md")
ITEM_ENV = ("RIMFLOW_ITEM",)
ITEM_ID = re.compile(r"[A-Z][A-Z0-9]*(?:_[A-Z0-9]+){2,}")   # three words or more
README = "README.md"


def seat_of(explicit=None):
    for v in (explicit, os.environ.get("RIMFLOW_SEAT"), os.environ.get("AGENT_SEAT")):
        if v and re.fullmatch(r"[A-Za-z0-9_]+", v.strip()):
            return v.strip().upper()
    return "UNSEATED"


def slugify(text, n=6):
    words = re.findall(r"[a-z0-9]+", text.lower())
    words = [w for w in words if w not in ("the", "a", "an", "and", "of", "to", "is", "in", "on")]
    return "-".join(words[:n]) or "lesson"


class CouldNotLook(Exception):
    """The lessons could not be read: an answer of "no twin" would be false."""


def lesson_files():
    try:
        names = sorted(n for n in os.listdir(DIR) if n.endswith(".md") and n != README)
    except FileNotFoundError:
        return []   # no folder yet: looked, and there are no lessons
    except OSError as e:
        raise CouldNotLook("lessons folder %s is unreadable: %s" % (DIR, e))
    return [os.path.join(DIR, n) for n in names]


STOP = set("the a an and of to is in on for it be as at by or this that with are was not but from if so do "
           "we you use used when then than its into only any all can has have".split())


def content_words(text):
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) > 2 and w not in STOP}


# A lesson that names a retired era opens with this (Utils/era_history_mark.py, rimflow/era_text.LESSON_PREFIX); it is a
# label, not the lesson, so a comparison of first lines reads past it.
HISTORY_PREFIX = re.compile(r"^HISTORY: retired era \([^)]*\)\. ")


# The whole-text twin, measured as `lesson_dup_rate.py` measures it (TF-IDF cosine; Crystallize 2026W49): the
# first-line gate missed twins that re-said one lesson in new first words (51 of 778 lessons of 2026-11-20..30).
TFIDF_STOP = set("the a an and or of to in is it its on for be by with as at that this not from are was were when what which who "
                 "but if then so no any all one has have had do does did can will would should must never always only than "
                 "into out up their them they there these those each every via per our we he his you your same also more "
                 "most other just".split())


SHARED_MIN = 3


def tfidf_tokens(text):
    return [x.strip(".-/") for x in re.findall(r"[a-z_][a-z0-9_.\-/]{2,}", text.lower()) if x not in TFIDF_STOP]


def whole_text_scores(text, docs):
    """{path: cosine} of `text` against each lesson text in `docs` ({path: text}), the corpus being docs plus text."""
    import collections
    import math
    tf = {p: collections.Counter(tfidf_tokens(t)) for p, t in docs.items()}
    tf[None] = collections.Counter(tfidf_tokens(text))
    df = collections.Counter()
    for c in tf.values():
        df.update(set(c))
    n = len(tf)
    vec = {}
    for p, c in tf.items():
        v = {w: (1 + math.log(k)) * math.log(n / df[w]) for w, k in c.items() if 1 < df[w] < n * 0.2}
        s = math.sqrt(sum(x * x for x in v.values())) or 1
        vec[p] = {w: x / s for w, x in v.items()}
    mine = vec.pop(None)
    # A short lesson that shares one rare word scores high on that word alone; a twin shares at least SHARED_MIN words.
    return {p: sum(x * v.get(w, 0) for w, x in mine.items()) for p, v in vec.items() if len(mine.keys() & v.keys()) >= SHARED_MIN}


def similar(text, limit=3, threshold=0.35):
    """Up to `limit` (score, path, first line, how) of existing lessons most like `text`: Jaccard on the first line, or
    TF-IDF cosine on the whole text (`how` says which); each lesson once, at its higher score."""
    first_mine = content_words(text.splitlines()[0] if text.strip() else "")
    best = {}
    docs, firsts = {}, {}
    for fp in lesson_files():
        try:
            with open(fp, encoding="utf-8") as f:
                body = f.read()
        except (OSError, UnicodeDecodeError) as e:
            raise CouldNotLook("lesson %s is unreadable: %s" % (os.path.relpath(fp, ROOT), e))
        lines = body.splitlines()
        first = HISTORY_PREFIX.sub("", lines[0].strip()) if lines else ""
        firsts[fp] = first
        docs[fp] = "\n".join([first] + lines[1:])
        theirs = content_words(first)
        if first_mine and theirs:
            score = len(first_mine & theirs) / len(first_mine | theirs)
            if score >= threshold:
                best[fp] = (score, "first line")
    if text.strip():
        for fp, score in whole_text_scores(text, docs).items():
            if score >= threshold and score > best.get(fp, (0, ""))[0]:
                best[fp] = (score, "whole text")
    out = [(score, fp, firsts[fp], how) for fp, (score, how) in best.items()]
    out.sort(key=lambda t: -t[0])
    return out[:limit]


def parse_name(path):
    """(utc epoch, seat) from `<utc>-<SEAT>-<slug>.md`; (None, None) if unparseable."""
    m = re.match(r"(\d{8}T\d{6})Z-([A-Za-z0-9_]+?)-", os.path.basename(path))
    if not m:
        return None, None
    import calendar
    return calendar.timegm(time.strptime(m.group(1), "%Y%m%dT%H%M%S")), m.group(2)


def home_of(path):
    try:
        with open(path, encoding="utf-8") as f:
            lines = f.read().strip().splitlines()
    except OSError:
        return None
    if lines and lines[-1].startswith("home:"):
        return lines[-1][5:].strip() or None
    return None


def stats(now=None):
    now = now or time.time()
    files = lesson_files()
    seats, buckets, homes = {}, {"<7d": 0, "7-14d": 0, "14-30d": 0, ">30d": 0, "unparsed": 0}, {}
    with_home = 0
    oldest = None
    for fp in files:
        t, seat = parse_name(fp)
        if t is None:
            buckets["unparsed"] += 1
        else:
            seats[seat] = seats.get(seat, 0) + 1
            age = (now - t) / 86400.0
            k = "<7d" if age < 7 else "7-14d" if age < 14 else "14-30d" if age < 30 else ">30d"
            buckets[k] += 1
            if oldest is None or age > oldest[0]:
                oldest = (age, os.path.basename(fp))
        h = home_of(fp)
        if h:
            with_home += 1
            homes[h] = homes.get(h, 0) + 1
    return {"total": len(files), "seats": seats, "buckets": buckets, "with_home": with_home,
            "without_home": len(files) - with_home, "homes": homes, "oldest": oldest}


def print_stats(st):
    if st["oldest"]:
        print("oldest undrained: %d days (%s)" % (int(st["oldest"][0]), st["oldest"][1]))
    else:
        print("oldest undrained: none")
    print("total: %d" % st["total"])
    print("by seat: " + (", ".join("%s=%d" % kv for kv in sorted(st["seats"].items())) or "-"))
    print("by age: " + ", ".join("%s=%d" % kv for kv in st["buckets"].items()))
    print("with home: %d, without home: %d" % (st["with_home"], st["without_home"]))
    if st["homes"]:
        print("by home: " + ", ".join("%s=%d" % kv for kv in sorted(st["homes"].items())))


def item_of(path):
    """The footer's `item:` id, "NONE" when the lesson was filed as learned on no item, else None (not recorded)."""
    try:
        with open(path, encoding="utf-8") as f:
            lines = f.read().strip().splitlines()
    except OSError:
        return None
    for ln in reversed(lines):   # the footer: trailing item:/home: lines, nearest the end first
        if ln.startswith("item:"):
            v = ln[5:].strip()
            return v if v == "NONE" or ITEM_ID.fullmatch(v) else None
        if not ln.startswith("home:"):
            return None
    return None


def resolve_lesson(ref):
    """The existing lesson `ref` names (absolute, relative to the repo root, or a bare filename), else exit 1."""
    cands = [ref, os.path.join(ROOT, ref), os.path.join(DIR, ref)]
    real = {os.path.realpath(fp) for fp in lesson_files()}
    for c in cands:
        if os.path.realpath(c) in real:
            return os.path.realpath(c)
    sys.exit("FAIL: --merge %r is not an existing lesson in %s." % (ref, os.path.relpath(DIR, ROOT)))


def merge_into(path, text):
    """Append `text` to the lesson at `path`, before its item:/home: footer; the footer stays last."""
    with open(path, encoding="utf-8") as f:
        lines = f.read().rstrip("\n").splitlines()
    n = len(lines)
    while n > 0 and re.match(r"(item|home):", lines[n - 1]):
        n -= 1
    body = lines[:n] + [""] + text.splitlines() + lines[n:]
    tmp = path + ".tmp.%d" % os.getpid()
    with open(tmp, "w", encoding="utf-8") as f:
        f.write("\n".join(body) + "\n")
    os.replace(tmp, path)


def add(text, seat=None, slug=None, utc=None, home=None, item=None, merge=None, distinct=None):
    text = text.strip()
    if not text:
        sys.exit("FAIL: empty lesson.")
    if item is None:   # the session's item; a malformed environment value is not an item
        item = next((os.environ[k].strip() for k in ITEM_ENV if ITEM_ID.fullmatch(os.environ.get(k, "").strip())), "")
    elif item.strip().upper() == "NONE":
        item = "NONE"   # said: learned on no item, so no kind is read from the text either
    elif not ITEM_ID.fullmatch(item.strip()):
        sys.exit("FAIL: --item %r is not an item id (or NONE)." % item)
    item = item.strip()
    if not home:
        print("WARN: no --home given: say which skill/doc should own this lesson, or --home NONE",
              file=sys.stderr)
    if merge is not None and distinct is not None:
        sys.exit("FAIL: --merge and --distinct are two different answers; give one.")
    if distinct is not None:
        distinct = " ".join(distinct.split())
        if not distinct:
            sys.exit("FAIL: --distinct needs a reason, in words.")
    if merge is not None:
        target = resolve_lesson(merge)
        merge_into(target, text)
        return target
    try:
        dups = similar(text)
    except CouldNotLook as e:
        print("COULD NOT LOOK for a near-twin, nothing written: %s" % e, file=sys.stderr)
        sys.exit(3)
    if dups and distinct is None:
        print("REFUSED: a near-twin of this lesson already exists (first-line or whole-text similarity >= 0.35):")
        for score, fp, first, how in dups:
            print("  %.2f %s %s  %s" % (score, how, os.path.relpath(fp, ROOT), first))
        print("Two ways through: --merge <path above> adds your text to that lesson (no new file), or\n"
              "--distinct \"<one line: why this is not that lesson>\" files it anyway with the reason recorded.")
        sys.exit(2)
    os.makedirs(DIR, exist_ok=True)
    utc = utc or time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    base = "%s-%s-%s" % (utc, seat_of(seat), slugify(slug or text))
    path = os.path.join(DIR, base + ".md")
    i = 2
    while os.path.exists(path):
        path = os.path.join(DIR, "%s-%d.md" % (base, i))
        i += 1
    # O_EXCL: never overwrite another window's lesson.
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text + "\n")
        if distinct:
            f.write("distinct: %s\n" % distinct)
        if item:
            f.write("item: %s\n" % item)
        if home:
            f.write("home: %s\n" % home.strip())
    return path


def render():
    parts = []
    try:
        with open(os.path.join(DIR, README), encoding="utf-8") as f:
            parts.append(f.read().rstrip() + "\n")
    except FileNotFoundError:
        parts.append("# Lessons inbox\n")
    parts.append("\n<!-- GENERATED by src/RimMandrake/Utils/lessons.py render — do not edit; "
                 "file a lesson with `lessons.py add`. -->\n\n")
    files = lesson_files()
    for fp in files:
        with open(fp, encoding="utf-8") as f:
            body = f.read().strip()
        first, *rest = body.splitlines() or [""]
        parts.append("- " + first + "\n")
        for line in rest:
            parts.append("  " + line + "\n" if line.strip() else "\n")
        parts.append("  <sub>`%s`</sub>\n" % os.path.relpath(fp, ROOT))
    tmp = VIEW + ".tmp.%d" % os.getpid()
    with open(tmp, "w", encoding="utf-8") as f:
        f.write("".join(parts))
    os.replace(tmp, VIEW)
    return VIEW, len(files)


def build_parser():
    """The parser of main(), apart so that brief_commands.py fills a run's command lines from it."""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add", help="file one lesson as its own file")
    a.add_argument("text")
    a.add_argument("--seat")
    a.add_argument("--slug", help="a few words for the filename (default: from the text)")
    a.add_argument("--home", help="proposed durable home: a skill, a doc path, or NONE")
    a.add_argument("--item", help="the item it was learned on (default: $RIMFLOW_ITEM); NONE for none")
    a.add_argument("--merge", help="a near-twin's path: append this text to that lesson instead of filing a new one")
    a.add_argument("--distinct", help="one line: why this is not a twin of the lesson `add` named; files it anyway")
    sub.add_parser("render", help="rebuild the gitignored (untracked) LESSONS_INBOX.md view")
    sub.add_parser("stats", help="counts by seat, age, home; oldest undrained lesson")
    sub.add_parser("list", help="count lessons and show the newest")
    return ap


def main():
    args = build_parser().parse_args()
    if args.cmd == "add":
        p = add(args.text, args.seat, args.slug, home=args.home, item=args.item, merge=args.merge, distinct=args.distinct)
        print(os.path.relpath(p, ROOT))
        print("commit it: git commit %s -m 'lesson: …'" % os.path.relpath(p, ROOT))
    elif args.cmd == "render":
        p, n = render()
        print("%s  (%d lessons)" % (p, n))
    elif args.cmd == "stats":
        print_stats(stats())
    elif args.cmd == "list":
        fs = lesson_files()
        print("%d lessons in %s" % (len(fs), os.path.relpath(DIR, ROOT)))
        for fp in fs[-10:]:
            print("  " + os.path.relpath(fp, ROOT))


if __name__ == "__main__":
    main()
