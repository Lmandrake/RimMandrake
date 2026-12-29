#!/usr/bin/env python3
"""truestore.py: a job gets the Truestore pages of its subject, a changed source is told, and two counts are kept.

The Truestore is the kept, correct reference pages of the game (design/truestore/; the user named it on 2026-12-24).

    python3 src/RimMandrake/Utils/truestore.py pages "<title>" [--brief FILE]   the pages a job of that name gets
    python3 src/RimMandrake/Utils/truestore.py count       the facts workers did not find on a page, and the page repairs
    python3 src/RimMandrake/Utils/truestore.py daily       the daily check of every page (truestore_sweep.py runs it)
    python3 src/RimMandrake/Utils/truestore.py names       every living file that still says the old name (exit 1 when any)
    python3 src/RimMandrake/Utils/truestore.py rows        this machine's kept answers as JSON lines (count reads them)

The user's own words stand beside the pages (design/truestore/his_words/, truestore_words.py): a brief names their file,
and the daily check tells each new sentence of his that has no place there.

The pages and their checker: design/truestore/, truestore_page.py. More names of a subject: truestore_subjects.json
beside this file. What may still carry the old name, and until when: truestore_old_names.json beside this file. Page and promises: design/specs/2026-12-23-truestore-in-use/boundary.md; tests: selftest_truestore.py.
"""
import argparse
import collections
import datetime as dt
import fnmatch
import glob
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
RIMFLOW = os.path.join(REPO, "src", "RimMandrake", "rimflow")
for _p in (HERE, RIMFLOW):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import shared_append  # noqa: E402
import truestore_page as TP  # noqa: E402

SUBJECTS = os.path.join(HERE, "truestore_subjects.json")
OLD_NAMES = os.path.join(HERE, "truestore_old_names.json")
INDEX = TP.PAGES + "/INDEX.md"
HEAD = "TRUESTORE PAGES OF THIS JOB."
OLD_HEAD = "CANON PAGES OF THIS JOB."       # the briefs of runs launched before 2026-12-24; goes with truestore_old_names.json "until"
OVERVIEW = "biomes_overview.md"

# ---- which pages a job gets -----------------------------------------------------------------------------------------
_PATH = re.compile(r"(?<![\w.~-])[\w.~-]*/[\w./~<>*-]+")      # from the start of a run only: else quadratic in its length
_MOD_IN_PATH = re.compile(r"(?:\bsrc/Rim\w+|\bconcepts|\bruns|\bMods)/([A-Z][A-Za-z]*?)(?:Review\d+)?(?![A-Za-z])")


def _form(words):
    """-> the pattern of a name as people and programs write it: Long Shade, the Long Shade, LongShade, LONG_SHADE."""
    parts = re.findall(r"[A-Za-z0-9']+", words)
    spoken = "[ _-]?".join("[Tt]he" if p.lower() == "the" else re.escape(p[0].upper() + p[1:]) for p in parts)
    shouted = "[ _-]?".join(re.escape(p.upper()) for p in parts)
    return r"(?<![A-Za-z])(?:%s|%s)(?=Review\d|[^A-Za-z]|$)" % (spoken, shouted)


def _subjects(root):
    """-> ({page: pattern of its names}, {mod: [pages]}) of the pinned pages of `root`, in the order of the index."""
    pinned = [os.path.basename(p) for p in TP.page_files(root) if os.path.isfile(p) and os.path.isfile(TP.lock_path(p))]
    if not pinned:
        return {}, {}
    try:
        with open(os.path.join(root, INDEX), encoding="utf-8") as fh:
            listed = re.findall(r"^\|\s*`([\w-]+\.md)`", fh.read(), re.M)
    except OSError:
        listed = []             # no index yet: the names give the order
    pinned.sort(key=lambda p: (listed.index(p) if p in listed else len(listed), p))
    with open(SUBJECTS, encoding="utf-8") as fh:
        table = json.load(fh)
    names = {}
    for page in pinned:
        own = [] if page in table["not_by_name"] else [re.sub(r"^biome_", "", page[:-3]).replace("_", " ")]
        names[page] = re.compile("|".join(_form(n) for n in own + table["words"].get(page, [])) or r"(?!)")
    return names, {mod: [p for p in pages if p in names] for mod, pages in table["mods"].items()}


def _of_mod(mod, names, mods):
    return mods[mod] if mod in mods else [p for p in names if names[p].fullmatch(mod)]


def _found(text, names, mods):
    """-> a Counter of the pages whose subject `text` names. A path counts only by the mod folder in it."""
    out = collections.Counter()
    bare = _PATH.sub(" ", text)
    for mod in mods:            # a mod of more than one word, as a title writes it
        if len(re.findall("[A-Z][a-z]+", mod)) > 1:
            hits = len(re.findall(_form(re.sub(r"(?<=[a-z])(?=[A-Z])", " ", mod)), bare))
            out.update({p: hits for p in mods[mod] if hits})
    for page, rx in names.items():
        hits = len(rx.findall(bare))
        if hits:
            out[page] += hits
    for mod in _MOD_IN_PATH.findall(text):
        out.update(_of_mod(mod, names, mods))
    return out


def pages_for(title, brief="", root=REPO):
    """-> the repo paths of the pages of this job's subject, in the order to read them. The job's name decides; a name that
    holds no subject leaves it to the brief: its first line, else what the brief names twice or more."""
    names, mods = _subjects(root)
    if not names:
        return []
    title = str(title or "").strip()
    mod = re.sub(r"Review\d+$", "", title)
    got = _of_mod(mod, names, mods) or list(_found(title, names, mods))
    if not got and brief:
        got = list(_found(brief.strip().split("\n", 1)[0], names, mods))
        if not got:
            seen = _found(brief, names, mods)
            most = max(seen.values(), default=0)
            got = [p for p, n in seen.items() if n >= 2 and 2 * n >= most]
    if any(p.startswith("biome_") for p in got) and OVERVIEW in names and OVERVIEW not in got:
        got.append(OVERVIEW)
    return ["%s/%s" % (TP.PAGES, p) for p in got]


def _red_words(root, page):
    """-> "" for a green page, else what the reader of the page must know."""
    try:
        reds = TP.findings(os.path.join(root, page), root)[0]
    except TP.CouldNotLook as e:
        return " (its check could not look: %s)" % e
    if not reds:
        return ""
    lines = sorted({_place(r) for r in reds if r.get("file")})
    return " (RED: %s; read the source beside the page)" % (
        "a source changed at " + ", ".join(lines) if lines else "the page was changed and not pinned again")


def brief_text(item, title="", brief="", root=REPO):
    """-> the section of a brief that names the pages of the job, or "" when no page is of its subject."""
    import truestore_words as TW
    job = "%s %s" % (item, title) if title else item
    pages, his = pages_for(job, brief, root), TW.brief_lines(job, brief, root)
    if not pages:
        return "\n\n---\n" + his if his else ""
    return ("\n\n---\n%s Before you search the old design files, read these in this order, each one that\n"
            "your work touches:\n%s\n"
            "A page says what is true in the game now, and names the line that each statement rests on. A statement marked\n"
            "PROPOSED is not approved: do not build on it as settled. An old design page has left the live tree\n"
            "(`./old-designs find|show`): take no fact from it that a page does not hold. For any other question about the\n"
            "world, run `./lore <question or name>` at the root of this repo: it finds a thing by its other names and by meaning,\n"
            "and prints what is true now and his own words. Never search git history for lore, and never write that nobody has\n"
            "said a thing before `./lore` was asked in three ways. In your result, write one line for each fact that you\n"
            "needed and did not find on a page:\n"
            "`TRUESTORE PAGE: <page> | NOT THERE: <the fact>`. For a page that held all you needed, write\n"
            "`TRUESTORE PAGE: <page> | NOT THERE: nothing`.\n") % (
                HEAD, "\n".join("%d. `%s`%s" % (i, p, _red_words(root, p)) for i, p in enumerate(pages, 1))) + his


def pages_named(brief):
    """-> the pages that the section of brief_text names in `brief`; [] when it holds none."""
    section = str(brief or "").rpartition("\n" + HEAD)
    section = section if section[1] else str(brief or "").rpartition("\n" + OLD_HEAD)
    listed = re.search(r"(?:^\d+\. `[^`]+`.*\n)+", section[2], re.M) if section[1] else None
    return [_page(p) for p in re.findall(r"^\d+\. `([^`]+)`", listed.group(0), re.M)] if listed else []


def _page(path):
    """-> the repo path of a page that a brief, a result or a run's list names, in the old folder or in this one."""
    return "%s/%s" % (TP.PAGES, os.path.basename(path))


# ---- what the workers say of the pages ------------------------------------------------------------------------------
_ANSWER = re.compile(r"^\W*(?:TRUESTORE|CANON) PAGE:\s*`?(?:[\w./-]*/)?([\w-]+\.md)`?\s*\|\s*NOT THERE:\s*(\S.*?)\s*$", re.M)


def read_answer(pages, text):
    """-> {"pages", "missing": [{"page", "fact"}], "unanswered": [page]} of the `TRUESTORE PAGE:` lines of a result."""
    pages = [_page(p) for p in pages]
    said, missing = set(), []
    for name, fact in _ANSWER.findall(text or ""):
        page = _page(name)
        said.add(page)
        row = {"page": page, "fact": fact}
        if fact.strip("`. ").lower() not in ("nothing", "none") and row not in missing:
            missing.append(row)
    return {"pages": pages, "missing": missing, "unanswered": [p for p in pages if p not in said]}


def _norm_row(row):
    """-> `row` with every page path in the folder where the pages stand now (a row kept before 2026-12-24)."""
    return dict(row, pages=[_page(p) for p in row.get("pages") or []],
                unanswered=[_page(p) for p in row.get("unanswered") or []],
                missing=[dict(m, page=_page(m["page"])) for m in row.get("missing") or []])


def _state_dir():
    import doorbell
    return doorbell.state_dir()


def answers(state=None):
    """-> the kept rows of this machine, [] when none was ever kept. An OSError or ValueError: they cannot be read."""
    rows = []
    for folder in ("canon_pages", "truestore"):     # the first: what an older clone of this code kept
        path = os.path.join(state or _state_dir(), folder, "answers.jsonl")
        if os.path.exists(path):
            with open(path, encoding="utf-8") as fh:
                rows += [_norm_row(json.loads(line)) for line in fh if line.strip()]
    return rows


def keep_answer(unit, item, brief, text, state=None, pages=None):
    """Keep what a finished run said of the pages its brief named: one row for each run. No page given: nothing.
    pages: when the caller read them already (a job on another machine)."""
    pages = pages_named(brief) if pages is None else pages
    if not pages or any(r.get("unit") == unit for r in answers(state)):
        return None
    row = dict({"at": _stamp(_now()), "unit": unit, "item": item}, **read_answer(pages, text))
    folder = os.path.join(state or _state_dir(), "truestore")
    os.makedirs(folder, exist_ok=True)
    shared_append.append(os.path.join(folder, "answers.jsonl"), json.dumps(row, ensure_ascii=False) + "\n")
    return row


# ---- the two counts -------------------------------------------------------------------------------------------------
SSH_S = 60      # budget: danger=a dead route holds the count for good; longest=3s (one read each way, 2026-12-23)


def _far_rows():
    """-> (the other machine's name, its rows or None, the cause of None)."""
    import game_names
    import machine_route as MR
    other = MR.other(MR.this_machine())
    shown = game_names.show_machine(other)
    try:
        r = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", MR.ROUTE_TO[other].split()[1],
                            "python3 ~/rm/dispatch/src/RimMandrake/Utils/truestore.py rows"],
                           capture_output=True, text=True, timeout=SSH_S, stdin=subprocess.DEVNULL)
        if r.returncode:
            return shown, None, "exit %d: %s" % (r.returncode, (r.stderr or r.stdout).strip()[-300:])  # cut-ok: the end of an ssh error names its cause
        return shown, [json.loads(line) for line in r.stdout.splitlines() if line.strip()], ""
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        return shown, None, "%s: %s" % (type(e).__name__, e)


def _solo_rows(runs):
    """-> a row for each HanSolo run that was given a page (harness/truestore_note.py writes its truestore/PAGES.json; a
    run that ended before 2026-12-24 holds canon/PAGES.json and outbox/canon_pages.md, and one at work then holds both)."""
    given = {}
    for folder in ("canon", "truestore"):
        for path in glob.glob(os.path.join(runs, "*", folder, "PAGES.json")):
            given[os.path.dirname(os.path.dirname(path))] = path
    out = []
    for run in sorted(given):
        with open(given[run], encoding="utf-8") as fh:
            pages = [_page(p) for p in json.load(fh)]
        text = ""
        for answer in ("canon_pages.md", "truestore.md"):
            try:
                with open(os.path.join(run, "outbox", answer), encoding="utf-8") as fh:
                    text += fh.read() + "\n"
            except FileNotFoundError:
                pass
        name = os.path.basename(run)
        row = dict({"unit": name, "item": name}, **read_answer(pages, text))
        if len(row["unanswered"]) < len(pages) or os.path.exists(os.path.join(run, "DONE")):    # a run at work owes no answer yet
            out.append(row)
    return out


def count(root=REPO, state=None, runs=None, far=_far_rows):
    """Print both counts. -> 0, or 2 when a reading of this machine broke."""
    runs = runs or os.environ.get("HANSOLO_RUNS") or os.path.expanduser("~/hansolo/runs")
    rc, rows, told = 0, [], []
    for what, read in (("the kept answers of this machine", lambda: answers(state)), ("HanSolo's runs", lambda: _solo_rows(runs))):
        try:
            rows += read()
        except (OSError, ValueError) as e:
            rc = 2
            told.append("COULD NOT LOOK at %s: %s" % (what, e))
    machine, others, why = far()
    if others is None:
        told.append("COULD NOT LOOK at %s: %s" % (machine, why))
    rows += [_norm_row(r) for r in others or []]
    facts = []
    for row in rows:            # a run that was resumed says the same line again
        for m in row["missing"]:
            if (row.get("item"), m) not in facts:
                facts.append((row.get("item"), m))
    silent = sum(len(r["unanswered"]) == len(r["pages"]) and not r["missing"] for r in rows)
    if len(rows) == silent and not facts:
        print("FACTS NOT FOUND ON A PAGE: not measured (%s)" % (
            "%d runs were given a page and none answered" % len(rows) if rows else "no finished run was given a page"))
    else:
        print("FACTS NOT FOUND ON A PAGE: %d (%d runs were given a page; %d gave no answer)" % (len(facts), len(rows), silent))
    for item, m in facts:
        print("  %s: %s (%s)" % (os.path.basename(m["page"]), m["fact"], item))
    counted, uncounted, repairs = 0, [], []
    for page in TP.page_files(root):
        name = os.path.basename(page)
        try:
            with open(TP.lock_path(page), encoding="utf-8") as fh:
                got = json.load(fh).get("repairs")
        except (OSError, ValueError, AttributeError) as e:
            rc = 2
            told.append("COULD NOT LOOK at the lock of %s: %s" % (name, e))
            continue
        if got is None:
            uncounted.append(name)
            continue
        counted += 1
        repairs += [(name, r) for r in got]
    if counted:
        print("PAGE REPAIRS: %d on %d pages%s" % (len(repairs), counted, "; %d pages were pinned before the count began: %s" % (
            len(uncounted), ", ".join(uncounted)) if uncounted else ""))
    else:
        print("PAGE REPAIRS: not measured (%s)" % ("no page was pinned since the count began" if uncounted else "no page"))
    for name, r in repairs:
        print("  %s: %s, %s changed" % (name, r.get("at"), ", ".join(r.get("changed") or ["a source"])))
    for line in told:
        print(line)
    return rc


# ---- the old name ---------------------------------------------------------------------------------------------------
OLD = r"(?<![A-Za-z])canon(?:[ _-]pages?(?![A-Za-z])|_(?:use|subjects)(?![A-Za-z])|_(?:sweep|note)\.py)"
# no text stands in these; git would unpack each one (5 GB of memory at one commit, 2026-12-24)
_NO_TEXT = "png jpg jpeg webp gif bmp tga dds psd wav ogg mp3 mp4 dll pdb exe zip gz 7z npz npy rws glb blend pdf db".split()
_WIKI = re.compile(r"Wookieepedia(?:'s)? canon pages?", re.I)     # the wiki's own word for its page of the current canon


def old_names(root, rev="HEAD", today=None, only=None):
    """-> [(path, line number or 0, what)] of the living files of the repo `root` at `rev` that say the old name of the
    Truestore, and of the old files that are past their day. only: look at these paths and at no day (a landing).
    What is not living text, and what stays for a time: truestore_old_names.json."""
    with open(OLD_NAMES, encoding="utf-8") as fh:
        table = json.load(fh)
    keep = [":(top,exclude)" + p + end for p in list(table["not_living"]) + list(table["until"]) for end in ("", "/*")]
    keep += [":(top,exclude,icase)*." + end for end in _NO_TEXT]
    look = [":(top,literal)" + p for p in only] if only is not None else [":(top)"]
    if only is not None and not only:
        return []
    out = []
    rc, text = TP.git(root, "grep", "--threads=1", "-nIiP", "-z", OLD, rev, "--", *look, *keep)
    if rc not in (0, 1):
        raise TP.CouldNotLook("git grep of %s at %s ended with %d" % (root, rev, rc))
    for line in text.split("\n"):
        if not line:
            continue
        path, number, said = line.split("\0", 2)
        if re.search(OLD, _WIKI.sub("", said), re.I):
            out.append((path[len(rev) + 1:], int(number), said.strip()))
    rc, text = TP.git(root, "ls-tree", "-rz", "--name-only", "--full-tree", rev)
    if rc:
        raise TP.CouldNotLook("git ls-tree of %s at %s ended with %d" % (root, rev, rc))
    tracked = set(text.split("\0"))
    left = re.compile("|".join(fnmatch.translate(n + end) for n in list(table["not_living"]) + list(table["until"])
                               for end in ("", "/*")))
    for path in sorted(tracked if only is None else tracked & set(only)):
        if re.search(OLD, path, re.I) and not left.match(path):
            out.append((path, 0, "the file's own path carries the old name"))
    if only is None:
        today = today or _now().astimezone().strftime("%Y-%m-%d")
        out += [(path, 0, "its last day was %s: %s; its row in truestore_old_names.json goes too" % (row["day"], row["what"]))
                for path, row in table["until"].items() if path in tracked and today > row["day"]]
    return out


def _told(found):
    """-> the first ten of names_everywhere as one text."""
    return "; ".join("%s%s" % (p, ":%d" % n if n else " (%s)" % what) for p, n, what in found[:10]) + (
        "; and %d more (python3 src/RimMandrake/Utils/truestore.py names)" % (len(found) - 10) if len(found) > 10 else "")


OLD_NAME_REPAIR = ("REPAIR: write design/truestore/, \"the Truestore\" or \"Truestore page\" there; a page in the old folder "
                   "moves to design/truestore/; for a page of the wiki write \"Wookieepedia canon page\"")


def names_everywhere(root):
    """-> old_names of this repo at HEAD, then of ~/hansolo at its origin/main. A machine without ~/hansolo is looked at
    without it."""
    solo = os.path.expanduser("~/hansolo")
    there = old_names(solo, "origin/main") if os.path.isdir(solo) else []
    return old_names(root) + [("~/hansolo/" + p, n, what) for p, n, what in there]


# ---- a source that changed ------------------------------------------------------------------------------------------
def _now():
    return dt.datetime.now(dt.timezone.utc)


def _stamp(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _place(red):
    return "%s:%d" % (red["file"], red["line"])


def _changed(reds):
    """-> what changed under a page, each source line once: its place and what it says now."""
    out = []
    for red in reds:
        if not red.get("file"):
            told = " ".join(red["text"].split())
        elif red["now"] is None:
            told = "%s is gone" % _place(red)
        else:
            now = red["now"].strip()
            told = '%s now reads "%s"' % (_place(red), now if len(now) <= 200 else now[:200] + "...")  # cut-ok: display only; the file and line are named beside it
        if told not in out:
            out.append(told)
    return "; ".join(out)


def _repair(page):
    return ("Read each changed line beside the page (python3 src/RimMandrake/Utils/truestore_page.py show %s). Correct "
            "the fact with ./lore fact replace; when it is still right, pin the page (truestore_page.py pin %s)" % (page, page))


def daily(root, out_dir, log_path, now=None, force=False):
    """The day's check of every page, once in each local day. Each red page, and each page that could not be read, is one
    line in the Conductor log. -> 0 looked, 2 a page could not be looked at. The reading: <out_dir>/truestore.json."""
    now = now or _now()
    day, path = now.astimezone().strftime("%Y-%m-%d"), os.path.join(out_dir, "truestore.json")
    try:
        with open(path, encoding="utf-8") as fh:
            last = json.load(fh)
    except (OSError, ValueError):
        last = {}
    if last.get("day") == day and not force:
        return 0
    lines, pages, rc = [], {}, 0
    for full in TP.page_files(root):
        page = "%s/%s" % (TP.PAGES, os.path.basename(full))
        try:
            reds = TP.findings(full, root)[0]
            pages[page] = "red" if reds else "green"
            if reds:
                lines.append("TRUESTORE PAGE RED: %s: %s. %s." % (page, _changed(reds), _repair(page)))
        except TP.CouldNotLook as e:
            pages[page], rc = "could not look", 2
            lines.append("TRUESTORE PAGE COULD NOT LOOK: %s: %s." % (page, " ".join(str(e).split())))
    try:
        old = _told(names_everywhere(root))
        if old:
            lines.append("THE TRUESTORE'S OLD NAME stands in living files: %s. %s." % (old, OLD_NAME_REPAIR))
    except TP.CouldNotLook as e:
        old, rc = "could not look: %s" % e, 2
        lines.append("THE TRUESTORE'S OLD NAME: COULD NOT LOOK: %s." % " ".join(str(e).split()))
    import truestore_words as TW
    told, his, his_rc = TW.daily(root, now)
    lines, rc = lines + told, max(rc, his_rc)
    if lines:
        import conductor_log_guard
        conductor_log_guard.append(log_path, "".join("\n%s — %s\n" % (_stamp(now), line) for line in lines))
    os.makedirs(out_dir, exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as fh:
        json.dump({"day": day, "at": _stamp(now), "root": root, "pages": pages, "old_name": old, "his_words": his}, fh, indent=1)
    os.replace(path + ".tmp", path)
    print("Truestore pages: %d looked at, %d red or unread; the old name: %s; his words with no place: %s%s" % (
        len(pages), sum(v != "green" for v in pages.values()), old or "in no living file",
        his if isinstance(his, str) else len(his["owed"]), " -> " + log_path if lines else ""))
    return rc


def after_publish(top, base, head, sha):
    """-> the warning of a landing whose own commits base..head changed a line that a page cites, or "". The text is read as
    it landed, at `sha`. A change that another writer landed in between is that writer's warning."""
    rc, names = TP.git(top, "diff", "--name-only", "--no-renames", "-z", base, head)
    if rc:
        raise TP.CouldNotLook("git could not compare %s and %s" % (base[:12], head[:12]))
    changed = set(names.split("\0"))
    keys = {place for name in changed for place in TP.places(name)}     # a key can name a ticket where it stood before its close

    def landed(path):
        rc, text = TP.git(top, "show", "%s:%s" % (sha, path))
        if rc:
            raise FileNotFoundError(path)
        return TP.text_lines(text)

    out = []
    for full in TP.page_files(top):
        page = "%s/%s" % (TP.PAGES, os.path.basename(full))
        if not keys & set(TP.parse(full)[0].values()):
            continue
        reds = [r for r in TP.findings(full, top, landed)[0] if r.get("file") in keys]
        if reds:
            out.append("WARNING: this landing leaves a Truestore page red. %s: %s. %s." % (page, _changed(reds), _repair(page)))
    found = old_names(top, sha, only=sorted(changed - {""}))
    if found:
        out.append("WARNING: this landing says the old name of the Truestore: %s. %s." % (_told(found), OLD_NAME_REPAIR))
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="verb", required=True)
    p = sub.add_parser("pages")
    p.add_argument("title")
    p.add_argument("--brief")
    p.add_argument("--json", action="store_true")
    sub.add_parser("count")
    sub.add_parser("names")
    sub.add_parser("rows")
    d = sub.add_parser("daily")
    d.add_argument("--force", action="store_true", help="look again on the same day")
    for x in sub.choices.values():
        x.add_argument("--root", default=REPO, help="the tree that holds the pages (default: this clone)")
    a = ap.parse_args(argv)
    if a.verb == "pages":
        text = ""
        if a.brief:
            with open(a.brief, encoding="utf-8") as fh:
                text = fh.read()
        pages = pages_for(a.title, text, a.root)
        print(json.dumps(pages) if a.json else "\n".join(pages) or "no page is of this subject")
        return 0
    if a.verb == "names":
        try:
            found = names_everywhere(a.root)
        except TP.CouldNotLook as e:
            print("COULD NOT LOOK: %s" % e)
            return 2
        for path, line, what in found:
            print("RED: %s:%d: %s" % (path, line, what[:200]))  # cut-ok: display only; the file and line are named beside it
        print("%d red. %s." % (len(found), OLD_NAME_REPAIR) if found else "GREEN: no living file says the Truestore's old name")
        return 1 if found else 0
    if a.verb == "rows":
        for row in answers():
            print(json.dumps(row, ensure_ascii=False))
        return 0
    if a.verb == "daily":
        import truestore_sweep
        import conductor_log_guard
        return daily(a.root, truestore_sweep.OUT, conductor_log_guard.LIVE, force=a.force)
    return count(a.root)


if __name__ == "__main__":
    sys.exit(main())
