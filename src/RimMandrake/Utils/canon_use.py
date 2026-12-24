#!/usr/bin/env python3
"""canon_use.py: a job gets the canon pages of its subject, a changed source is told, and two counts are kept.

    python3 src/RimMandrake/Utils/canon_use.py pages "<title>" [--brief FILE]   the pages a job of that name gets
    python3 src/RimMandrake/Utils/canon_use.py count       the facts workers did not find on a page, and the page repairs
    python3 src/RimMandrake/Utils/canon_use.py daily       the daily check of every page (canon_sweep.py runs it)
    python3 src/RimMandrake/Utils/canon_use.py rows        this machine's kept answers as JSON lines (count reads them)

The pages and their checker: design/canon_pages/, canon_page.py. More names of a subject: canon_subjects.json beside this
file. Page and promises: design/specs/2026-12-23-canon-pages-in-use/boundary.md; tests: selftest_canon_use.py.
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

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
RIMFLOW = os.path.join(REPO, "src", "RimMandrake", "rimflow")
for _p in (HERE, RIMFLOW):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import canon_page as CP  # noqa: E402

SUBJECTS = os.path.join(HERE, "canon_subjects.json")
INDEX = CP.PAGES + "/INDEX.md"
HEAD = "CANON PAGES OF THIS JOB."
OVERVIEW = "biomes_overview.md"

# ---- which pages a job gets -----------------------------------------------------------------------------------------
_PATH = re.compile(r"[\w.~-]*/[\w./~<>*-]+")
_MOD_IN_PATH = re.compile(r"(?:\bsrc/Rim\w+|\bconcepts|\bruns|\bMods)/([A-Z][A-Za-z]*?)(?:Review\d+)?(?![A-Za-z])")


def _form(words):
    """-> the pattern of a name as people and programs write it: Long Shade, the Long Shade, LongShade, LONG_SHADE."""
    parts = re.findall(r"[A-Za-z0-9']+", words)
    spoken = "[ _-]?".join("[Tt]he" if p.lower() == "the" else re.escape(p[0].upper() + p[1:]) for p in parts)
    shouted = "[ _-]?".join(re.escape(p.upper()) for p in parts)
    return r"(?<![A-Za-z])(?:%s|%s)(?=Review\d|[^A-Za-z]|$)" % (spoken, shouted)


def _subjects(root):
    """-> ({page: pattern of its names}, {mod: [pages]}) of the pinned pages of `root`, in the order of the index."""
    pinned = [os.path.basename(p) for p in CP.page_files(root) if os.path.isfile(p) and os.path.isfile(CP.lock_path(p))]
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
    return ["%s/%s" % (CP.PAGES, p) for p in got]


def _git(top, *args):
    r = subprocess.run(["git", "-C", top, *args], capture_output=True, timeout=120)     # budget: danger=a hung git holds a launch or the end of a landing; longest=1s
    return r.returncode, r.stdout.decode("utf-8", "replace")


def _lines(text):
    return [line.rstrip("\r") for line in text.lstrip("\ufeff").split("\n")[:-1 if text.endswith("\n") else None]]


def _source(root):
    """-> the reader of a cited file for CP.findings. A file of this tree is read from the disk. A file of another repo
    (~/hansolo) is read at that repo's origin/main: its checkout here can stand behind, or hold another writer's draft. A
    file that its origin/main does not hold yet is read from the disk."""
    def read(path):
        full = os.path.join(root, path)
        if not os.path.isabs(path):
            return CP.read_lines(full)
        folder = os.path.dirname(full)
        while not os.path.isdir(folder):
            folder = os.path.dirname(folder)
        rc, top = _git(folder, "rev-parse", "--show-toplevel")
        if rc == 0:
            top = top.rstrip("\n")
            rc, text = _git(top, "show", "origin/main:" + os.path.relpath(os.path.realpath(full), os.path.realpath(top)))
            if rc == 0:
                return _lines(text)
        elif not os.path.isfile(full):
            raise CP.CouldNotLook("this machine has no repo that holds %s" % path)
        return CP.read_lines(full)
    return read


def _red_words(root, page):
    """-> "" for a green page, else what the reader of the page must know."""
    try:
        reds = CP.findings(os.path.join(root, page), root, _source(root))[0]
    except CP.CouldNotLook as e:
        return " (its check could not look: %s)" % e
    if not reds:
        return ""
    lines = sorted({_place(r) for r in reds if r.get("file")})
    return " (RED: %s; read the source beside the page)" % (
        "a source changed at " + ", ".join(lines) if lines else "the page was changed and not pinned again")


def brief_text(item, title="", brief="", root=REPO):
    """-> the section of a brief that names the pages of the job, or "" when no page is of its subject."""
    pages = pages_for("%s %s" % (item, title) if title else item, brief, root)
    if not pages:
        return ""
    return ("\n\n---\n%s Before you search the old design files, read these in this order, each one that\n"
            "your work touches:\n%s\n"
            "A page says what is true in the game now, and names the line that each statement rests on. A statement marked\n"
            "PROPOSED is not approved: do not build on it as settled. Open an old design file only for a fact that the pages\n"
            "do not hold. In your result, write one line for each fact that you needed and did not find on a page:\n"
            "`CANON PAGE: <page> | NOT THERE: <the fact>`. For a page that held all you needed, write\n"
            "`CANON PAGE: <page> | NOT THERE: nothing`.\n") % (
                HEAD, "\n".join("%d. `%s`%s" % (i, p, _red_words(root, p)) for i, p in enumerate(pages, 1)))


def pages_named(brief):
    """-> the pages that the section of brief_text names in `brief`; [] when it holds none."""
    section = str(brief or "").rpartition("\n" + HEAD)
    listed = re.search(r"(?:^\d+\. `[^`]+`.*\n)+", section[2], re.M) if section[1] else None
    return re.findall(r"^\d+\. `([^`]+)`", listed.group(0), re.M) if listed else []


# ---- what the workers say of the pages ------------------------------------------------------------------------------
_ANSWER = re.compile(r"^\W*CANON PAGE:\s*`?(?:[\w./-]*/)?([\w-]+\.md)`?\s*\|\s*NOT THERE:\s*(\S.*?)\s*$", re.M)


def read_answer(pages, text):
    """-> {"pages", "missing": [{"page", "fact"}], "unanswered": [page]} of the `CANON PAGE:` lines of a result."""
    said, missing = set(), []
    for name, fact in _ANSWER.findall(text or ""):
        page = "%s/%s" % (CP.PAGES, name)
        said.add(page)
        row = {"page": page, "fact": fact}
        if fact.strip("`. ").lower() not in ("nothing", "none") and row not in missing:
            missing.append(row)
    return {"pages": list(pages), "missing": missing, "unanswered": [p for p in pages if p not in said]}


def _state_dir():
    import doorbell
    return doorbell.state_dir()


def answers(state=None):
    """-> the kept rows of this machine, [] when none was ever kept. An OSError or ValueError: they cannot be read."""
    path = os.path.join(state or _state_dir(), "canon_pages", "answers.jsonl")
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def keep_answer(unit, item, brief, text, state=None, pages=None):
    """Keep what a finished run said of the pages its brief named: one row for each run. No page given: nothing.
    pages: when the caller read them already (a job on another machine)."""
    pages = pages_named(brief) if pages is None else pages
    if not pages or any(r.get("unit") == unit for r in answers(state)):
        return None
    row = dict({"at": _stamp(_now()), "unit": unit, "item": item}, **read_answer(pages, text))
    folder = os.path.join(state or _state_dir(), "canon_pages")
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "answers.jsonl"), "a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")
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
                            "python3 ~/rm/dispatch/src/RimMandrake/Utils/canon_use.py rows"],
                           capture_output=True, text=True, timeout=SSH_S, stdin=subprocess.DEVNULL)
        if r.returncode:
            return shown, None, "exit %d: %s" % (r.returncode, (r.stderr or r.stdout).strip()[-300:])  # cut-ok: the end of an ssh error names its cause
        return shown, [json.loads(line) for line in r.stdout.splitlines() if line.strip()], ""
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        return shown, None, "%s: %s" % (type(e).__name__, e)


def _solo_rows(runs):
    """-> a row for each HanSolo run that was given a page (harness/canon_note.py writes its canon/PAGES.json)."""
    out = []
    for given in sorted(glob.glob(os.path.join(runs, "*", "canon", "PAGES.json"))):
        run = os.path.dirname(os.path.dirname(given))
        with open(given, encoding="utf-8") as fh:
            pages = json.load(fh)
        try:
            with open(os.path.join(run, "outbox", "canon_pages.md"), encoding="utf-8") as fh:
                text = fh.read()
        except FileNotFoundError:
            text = ""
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
    rows += others or []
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
    for page in CP.page_files(root):
        name = os.path.basename(page)
        try:
            with open(CP.lock_path(page), encoding="utf-8") as fh:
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
    return ("Read each changed line beside the page (python3 src/RimMandrake/Utils/canon_page.py show %s), correct the page, "
            "then pin it (canon_page.py pin %s)" % (page, page))


def daily(root, out_dir, log_path, now=None, force=False):
    """The day's check of every page, once in each local day. Each red page, and each page that could not be read, is one
    line in the Conductor log. -> 0 looked, 2 a page could not be looked at. The reading: <out_dir>/canon_pages.json."""
    now = now or _now()
    day, path = now.astimezone().strftime("%Y-%m-%d"), os.path.join(out_dir, "canon_pages.json")
    try:
        with open(path, encoding="utf-8") as fh:
            last = json.load(fh)
    except (OSError, ValueError):
        last = {}
    if last.get("day") == day and not force:
        return 0
    lines, pages, rc = [], {}, 0
    for full in CP.page_files(root):
        page = "%s/%s" % (CP.PAGES, os.path.basename(full))
        try:
            reds = CP.findings(full, root, _source(root))[0]
            pages[page] = "red" if reds else "green"
            if reds:
                lines.append("CANON PAGE RED: %s: %s. %s." % (page, _changed(reds), _repair(page)))
        except CP.CouldNotLook as e:
            pages[page], rc = "could not look", 2
            lines.append("CANON PAGE COULD NOT LOOK: %s: %s." % (page, " ".join(str(e).split())))
    if lines:
        import conductor_log_guard
        conductor_log_guard.refuse_if_test(log_path)
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("".join("\n%s — %s\n" % (_stamp(now), line) for line in lines))
    os.makedirs(out_dir, exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as fh:
        json.dump({"day": day, "at": _stamp(now), "root": root, "pages": pages}, fh, indent=1)
    os.replace(path + ".tmp", path)
    print("canon pages: %d looked at, %d red or unread%s" % (len(pages), len(lines), " -> " + log_path if lines else ""))
    return rc


def after_publish(top, base, head, sha):
    """-> the warning of a landing whose own commits base..head changed a line that a page cites, or "". The text is read as
    it landed, at `sha`. A change that another writer landed in between is that writer's warning."""
    rc, names = _git(top, "diff", "--name-only", "--no-renames", "-z", base, head)
    if rc:
        raise CP.CouldNotLook("git could not compare %s and %s" % (base[:12], head[:12]))
    changed = set(names.split("\0"))

    def landed(path):
        rc, text = _git(top, "show", "%s:%s" % (sha, path))
        if rc:
            raise FileNotFoundError(path)
        return _lines(text)

    out = []
    for full in CP.page_files(top):
        page = "%s/%s" % (CP.PAGES, os.path.basename(full))
        if not changed & set(CP.parse(full)[0].values()):
            continue
        reds = [r for r in CP.findings(full, top, landed)[0] if r.get("file") in changed]
        if reds:
            out.append("WARNING: this landing leaves a canon page red. %s: %s. %s." % (page, _changed(reds), _repair(page)))
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="verb", required=True)
    p = sub.add_parser("pages")
    p.add_argument("title")
    p.add_argument("--brief")
    p.add_argument("--json", action="store_true")
    sub.add_parser("count")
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
    if a.verb == "rows":
        for row in answers():
            print(json.dumps(row, ensure_ascii=False))
        return 0
    if a.verb == "daily":
        import canon_sweep
        import conductor_log_guard
        return daily(a.root, canon_sweep.OUT, conductor_log_guard.LIVE, force=a.force)
    return count(a.root)


if __name__ == "__main__":
    sys.exit(main())
