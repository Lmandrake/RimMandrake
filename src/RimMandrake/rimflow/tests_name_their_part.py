#!/usr/bin/env python3
"""TESTS NAME THEIR PART: refuse a new test declaration that names a whole unit. No AI.

Owner, 2026-12-04 (item RIMMANDRAKE_GUARD_TESTS_NAME_THEIR_PART_NOT_A_WHOLE_UNIT): "I keep seeing that even modern mods
and tickets are being made that connect every test with a whole unit. We need to pause and make sure tests are clearly
indicated only for specific areas, systems, lines, etc. so that delta test running is beneficial. WE KNOW THIS ALREADY.
Make a guard for this." Page: design/specs/2026-12-04-tests-name-their-part/boundary.md (promises and their tests);
census: census.md beside it. The rule it serves: CLAUDE.md §After a change, only the checks that the change touches run
again. A check that declares a whole unit is related to every change in that unit (rerun_relation.py), so delta runs
buy nothing for it: on 2026-12-04 one ash fix sent all 17 Ignition live checks back.

A WHOLE UNIT is "*" (everything), a folder (a mod folder, a source folder, any folder), a glob that takes a whole folder
(`dir/*`, `dir/**`, `dir/*.py`) or a whole tree (`*.md`, `src/*.cs`, `src/*/x/*`), a full-list check (kind live_full),
or a command that runs a whole suite (`run_selftests.py` with no `--only`, `unittest discover`, pytest on a folder).
A file, a file by parts (`F.cs::Type,member`), a family glob (`Utils/scene*`) and `none` are narrow.

The places that declare what a test reads or exercises (PLACES): each mod's version/test_table.json (`reads`,
`exercises`, `file`, `kind`, `command`), version/exercises.json (`checks`, `chains`), the pipeline test rows
(src/RimMandrake/Utils/pipeline_tests.d/tests/*.json, `inputs`) and the whole-tree checks of ./publish
(src/RimMandrake/Utils/publish_tree_checks.json, `inputs`).

An entry is ACCEPTED when it is narrow, when its check states why it cannot be narrowed (`whole_why`: on the test-table
row, the pipeline test row or the tree check; in exercises.json, `whole_why.<check id>`), or when it is on the LIST
(whole_unit_list.json beside the page: the entries that named a whole unit when the guard came, made by `census
--write-list`). The list may only get shorter: an entry that is on the list now and not on the base commit's list is
refused.

    python3 src/RimMandrake/rimflow/tests_name_their_part.py check [--base REF]
        the publish check: one REFUSED line per new whole-unit entry, with its path to pass; exit 0 none, 1 refused,
        2 could not look (a declaration file that does not parse, a base that git cannot resolve)
    python3 src/RimMandrake/rimflow/tests_name_their_part.py file <path>
        one declaration file (the edit hook and the generators): the same lines for that file alone
    python3 src/RimMandrake/rimflow/tests_name_their_part.py census [--since YYYY-MM-DD] [--write-list]
        the counts of census.md, each place apart; --write-list writes the list (only shorter, unless it is absent)
    python3 src/RimMandrake/rimflow/tests_name_their_part.py prune
        drop the list entries that no declaration holds any more
"""
import argparse
import fnmatch
import glob
import json
import os
from pathlib import PurePosixPath
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import rerun_relation as RR     # noqa: E402  (part_names, _clean, in_repo: the relation's own reading of a path)
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
import time_budget  # noqa: E402

PAGE = "design/specs/2026-12-04-tests-name-their-part/boundary.md"
LIST = "design/specs/2026-12-04-tests-name-their-part/whole_unit_list.json"
TABLES = "design/concepts/*/version/test_table.json"
EXERCISES = "design/concepts/*/version/exercises.json"
PIPELINE_ROWS = "src/RimMandrake/Utils/pipeline_tests.d/tests/*.json"
TREE_CHECKS = "src/RimMandrake/Utils/publish_tree_checks.json"
PLACES = (TABLES, EXERCISES, PIPELINE_ROWS, TREE_CHECKS)
WHY = "whole_why"
FIND = "python3 src/RimMandrake/rimflow/declaration_check.py --mod %s --recall"
SUITE_CMD = re.compile(r"\bpython3?\s+(?:\S*/)?run_selftests\.py(?![^;&|]*--only)|\bunittest\s+discover\b")
PYTEST_TARGET = re.compile(r"""\bpytest(?:\s+-\S+)*\s+(?:"([^"]+)"|'([^']+)'|([^\s;&|]+))""")
WILD = re.compile(r"[*?\[]")
WHOLE_LAST = re.compile(r"^\*+(?:\.[A-Za-z0-9]+)*$")      # `*`, `**`, `*.py`, `*.service.d`, `*.[Pp][Nn][Gg]`


class CouldNotLook(Exception):
    pass


# ---- one entry ------------------------------------------------------------------------------------------------------

def whole_kind(entry, root=REPO):
    """-> what whole unit a declared path names ("everything", "a whole tree", "a whole mod folder", "a whole source
    folder", "a whole folder"), or None when it is narrow. Read as rerun_relation reads a path: prose in brackets and
    parts dropped; a path with parts (`F.cs::Type`) is narrow; a path outside the repo relates to nothing."""
    raw = str(entry if entry is not None else "").strip()
    if raw in ("*", "**"):
        return "everything"
    if not raw or RR.part_names(raw) is not None:
        return None
    p = RR._clean(raw)
    if not p or p == RR.NONE or not RR.in_repo(p):
        return None
    if WILD.search(p):
        return _glob_kind(p)
    if raw.rstrip().endswith("/") or os.path.isdir(os.path.join(root, p)) or p.rstrip("/") in tracked_dirs(root):
        return _dir_kind(p.rstrip("/"))
    return None


_DIRS = {}


def tracked_dirs(root):
    """-> every folder that holds a tracked file (git ls-files): a folder of only pictures is a folder in a slim clone
    too, whose disk holds no media (measured 2026-12-04: five entries read narrow on a slim clone and whole at the
    door). Empty when git cannot list the tree (then the disk alone decides)."""
    root = os.path.abspath(root)
    if root not in _DIRS:
        out = set()
        try:
            r = subprocess.run(["git", "-C", root, "ls-files", "-z"], capture_output=True, text=True,
                               timeout=time_budget.CALL_S)
            if r.returncode == 0:
                for f in r.stdout.split("\0"):
                    d = os.path.dirname(f)
                    while d and d not in out:
                        out.add(d)
                        d = os.path.dirname(d)
        except (OSError, subprocess.SubprocessError):
            pass
        _DIRS[root] = out
    return _DIRS[root]


def _only_wild(comp):
    """True when a path part names no file: only wildcards and an extension (a char class counts as one letter)."""
    return bool(WHOLE_LAST.match(re.sub(r"\[[^\]]*\]", "x", comp)))


def _glob_kind(p):
    comps = p.split("/")
    first = next(i for i, c in enumerate(comps) if WILD.search(c))
    if first <= 1 and _only_wild(comps[first]):    # `*.md`, `src/*.cs`, `src/*/Textures/*`: fnmatch's * crosses folders
        return "a whole tree"
    if _only_wild(comps[-1]):
        return "a whole folder"
    return None                                  # a family: `Utils/scene*`, `c/t_c*`, `*[Rr][Aa][Ll][Pp][Hh]*`


def _dir_kind(p):
    comps = p.split("/")
    if len(comps) <= 2:
        return "a whole tree"
    if comps[0] == "src" and len(comps) == 3:
        return "a whole mod folder"
    if "Source" in comps:
        return "a whole source folder"
    return "a whole folder"


def suite_command(cmd, root=REPO):
    """-> True when a command runs a whole suite of tests."""
    cmd = str(cmd or "")
    if SUITE_CMD.search(cmd):
        return True
    for match in PYTEST_TARGET.finditer(cmd):
        target = next(part for part in match.groups() if part is not None)
        if target.endswith("/") or os.path.isdir(os.path.join(root, target)):
            return True
    return False


# ---- the declarations of each place ---------------------------------------------------------------------------------

def _load(root, rel):
    try:
        with open(os.path.join(root, rel), encoding="utf-8") as f:
            return json.load(f)
    except ValueError as e:
        raise CouldNotLook("%s does not parse: %s" % (rel, e))


def _rows(t):
    if isinstance(t, dict):
        return [(k, v) for k, v in t.items() if isinstance(v, dict)]
    return [(x.get("id"), x) for x in t or [] if isinstance(x, dict)]


def _mod(rel):
    m = re.match(r"design/concepts/([^/]+)/", rel)
    return m.group(1) if m else None


def declarations(root, rel):
    """-> [{"place", "check", "entry", "field", "side", "why"}]: every declared entry of one declaration file. `side` is
    live or offline for a test-table row (kind offline is offline; every other kind runs in the game or is a look),
    `pipeline` or `tree` for the door's rows. `why` is the check's whole_why ('' when none)."""
    d = _load(root, rel)
    out = []

    def add(check, entries, field, side, why):
        for e in entries:
            out.append({"place": rel, "check": check, "entry": e, "field": field, "side": side, "why": why})

    if fnmatch.fnmatch(rel, TABLES):
        for tid, row in _rows((d or {}).get("tests")):
            side = "offline" if row.get("kind") == "offline" else "live"
            why = str(row.get(WHY) or "").strip()
            for k in ("reads", "exercises", "file"):
                add(tid, [x for x in RR._aslist(row.get(k)) if isinstance(x, str)], k, side, why)
            if row.get("kind") == "live_full":
                add(tid, ["kind:live_full"], "kind", side, why)
            if suite_command(row.get("command"), root):
                add(tid, ["command:" + str(row["command"])], "command", side, why)
    elif fnmatch.fnmatch(rel, EXERCISES):
        whys = (d or {}).get(WHY) or {}
        for cid, paths in ((d or {}).get("checks") or {}).items():
            add(cid, [x for x in RR._aslist(paths) if isinstance(x, str)], "checks", "exercises",
                str(whys.get(cid) or "").strip())
        for name, ch in ((d or {}).get("chains") or {}).items():
            if isinstance(ch, dict):
                cid = "chain:" + name
                ents = [x for x in RR._aslist(ch.get("exercises")) if isinstance(x, str)]
                add(cid, ents + ([ch["file"]] if isinstance(ch.get("file"), str) else []), "chains", "exercises",
                    str(whys.get(cid) or "").strip())
    elif fnmatch.fnmatch(rel, PIPELINE_ROWS):
        add(str((d or {}).get("test") or rel), [x for x in (d or {}).get("inputs") or [] if isinstance(x, str)],
            "inputs", "pipeline", str((d or {}).get(WHY) or "").strip())
    elif rel == TREE_CHECKS:
        for c in (d or {}).get("checks") or []:
            if isinstance(c, dict):
                add(str(c.get("test")), [x for x in c.get("inputs") or [] if isinstance(x, str)], "inputs", "tree",
                    str(c.get(WHY) or "").strip())
    return out


def declaration_files(root):
    out = []
    for pat in PLACES:
        out.extend(sorted(os.path.relpath(p, root).replace(os.sep, "/") for p in glob.glob(os.path.join(root, pat))))
    return out


def is_declaration_file(rel):
    rel = str(rel).replace(os.sep, "/")
    path = PurePosixPath("/") / rel
    return any(path.match("/" + pattern) for pattern in PLACES)


def wholes(root, rel):
    """-> the entries of one file that name a whole unit, each with its `kind`."""
    out = []
    for e in declarations(root, rel):
        if e["field"] in ("kind", "command"):
            k = "a full-list check" if e["field"] == "kind" else "a whole suite"
        else:
            k = whole_kind(e["entry"], root)
        if k:
            out.append(dict(e, kind=k))
    return out


# ---- the list -------------------------------------------------------------------------------------------------------

def read_list(text):
    """-> {(place, check, entry)} from the list's text; empty text is an empty list."""
    if not text:
        return set()
    d = json.loads(text)
    return {(pl, ch, en) for pl, checks in (d.get("entries") or {}).items() for ch, ens in checks.items() for en in ens}


def list_text(keys, made):
    entries = {}
    for pl, ch, en in sorted(keys):
        entries.setdefault(pl, {}).setdefault(ch, []).append(en)
    d = {"_doc": "Test declarations that named a whole unit when the guard came (tests_name_their_part.py; page %s). "
                 "The list may only get shorter: the guard refuses a new entry. A check leaves the list when it names "
                 "its parts (then run `tests_name_their_part.py prune`). A held mod narrows its entries when it next "
                 "advances." % PAGE,
         "made": made, "entries": entries}
    return json.dumps(d, indent=1, sort_keys=False) + "\n"


def _git(root, *a):
    r = subprocess.run(["git", "-C", root] + list(a), capture_output=True, text=True, timeout=time_budget.CALL_S)
    return r.returncode, r.stdout


def base_list(root, base):
    """-> the list's entries on the base commit; an empty set when the base has no list (the commit that makes it).
    Raises CouldNotLook when git cannot resolve the base."""
    rc, _ = _git(root, "rev-parse", "--verify", "--quiet", base + "^{commit}")
    if rc != 0:
        raise CouldNotLook("git cannot resolve the base %s, so the list's growth was not read" % base)
    rc, out = _git(root, "show", "%s:%s" % (base, LIST))
    return read_list(out) if rc == 0 else set()


# ---- the refusal ----------------------------------------------------------------------------------------------------

def path_to_pass(e):
    """The narrow form of one refused entry, with the command that finds its parts."""
    mod = _mod(e["place"])
    why_where = ("`%s` on the row" % WHY if e["side"] in ("live", "offline", "pipeline", "tree") else
                 "`%s.%s` in %s" % (WHY, e["check"], e["place"]))
    if e["field"] == "command":
        narrow = "run the one test file or case that decides the check (`run_selftests.py --only <test>`, a named test)"
    elif e["field"] == "kind":
        narrow = "make it a live_minimal check on the mod's small list that declares the files it reads"
    elif e["side"] in ("pipeline", "tree"):
        narrow = ("name the files the test reads (the door already follows its imports), or a family glob of them "
                  "(`dir/name*`)")
    else:
        narrow = ("name the files the check reads, a C# file by its parts (`F.cs::Type,member`); declare a check's C# in "
                  "design/concepts/%s/version/exercises.json; find the C# its scene names with `%s`" % (mod, FIND % mod))
    return ("%s; or, if the check truly reads the whole unit (a check of the whole load of the mod), write the reason in "
            "%s (%s)" % (narrow, why_where, PAGE))


def refusals(root, rels, listed):
    """-> the entries of these files that name a whole unit, carry no whole_why and are not on the list."""
    out = []
    for rel in rels:
        for e in wholes(root, rel):
            if e["why"] or (e["place"], e["check"], e["entry"]) in listed:
                continue
            out.append(e)
    return out


def say(e):
    return "REFUSED  %s %s %s: %r names %s. Path to pass: %s" % (
        e["place"], e["check"], e["field"], e["entry"], e["kind"], path_to_pass(e))


def current_list(root):
    p = os.path.join(root, LIST)
    if not os.path.isfile(p):
        return set()
    with open(p, encoding="utf-8") as f:
        try:
            return read_list(f.read())
        except ValueError as e:
            raise CouldNotLook("%s does not parse: %s" % (LIST, e))


def check(root, base="origin/main", rels=None):
    """-> (lines, rc): the publish check, or one file's check (rels given, base None)."""
    listed = current_list(root)
    rels = declaration_files(root) if rels is None else rels
    bad = refusals(root, rels, listed)
    lines = [say(e) for e in bad]
    grown = set()
    if base:
        was = base_list(root, base)                 # raises CouldNotLook when git cannot resolve the base
        if _base_has_list(root, base):              # a base with no list: this commit makes the list
            grown = listed - was
        for pl, ch, en in sorted(grown):
            lines.append("REFUSED  %s: (%s, %s, %r) is new on the list, and the list may only get shorter. Path to "
                         "pass: take the line off the list and narrow the entry, or write its reason in %s (%s)"
                         % (LIST, pl, ch, en, WHY, PAGE))
    held = {(e["place"], e["check"], e["entry"]) for rel in rels for e in wholes(root, rel)}
    stale = len([k for k in listed if k[0] in rels and k not in held])
    if stale:
        lines.append("NOTE  %d list entr%s no longer declared: `python3 src/RimMandrake/rimflow/tests_name_their_part.py "
                     "prune` shortens the list" % (stale, "y is" if stale == 1 else "ies are"))
    n = len(bad) + len(grown)
    lines.append("tests name their part: %d declaration file(s) read, %d refused" % (len(rels), n))
    return lines, (1 if n else 0)


def _base_has_list(root, base):
    rc, _ = _git(root, "cat-file", "-e", "%s:%s" % (base, LIST))
    return rc == 0


def refuse_rows(rows, place, root=REPO):
    """For a generator or a tool that adds rows, before it writes: rows = {check id: row dict} of `place` (a repo path
    of one of PLACES). -> the refusal lines of rows that name a new whole unit (empty: write)."""
    listed = current_list(root)
    out = []
    for cid, row in rows.items():
        side = "pipeline" if fnmatch.fnmatch(place, PIPELINE_ROWS) else "offline" if row.get("kind") == "offline" else "live"
        why = str(row.get(WHY) or "").strip()
        ents = [(k, x) for k in ("reads", "exercises", "file", "inputs") for x in RR._aslist(row.get(k)) if isinstance(x, str)]
        if row.get("kind") == "live_full":
            ents.append(("kind", "kind:live_full"))
        if suite_command(row.get("command"), root):
            ents.append(("command", "command:" + str(row["command"])))
        for field, x in ents:
            kind = ("a full-list check" if field == "kind" else "a whole suite" if field == "command" else
                    whole_kind(x, root))
            if kind and not why and (place, cid, x) not in listed:
                out.append(say({"place": place, "check": cid, "entry": x, "field": field, "side": side, "kind": kind,
                                "why": why}))
    return out


# ---- tickets --------------------------------------------------------------------------------------------------------

ACC = re.compile(r"[Aa]cceptance tests?\s*:\s*(.*)", re.S)
STATED_NONE = re.compile(r"^\s*none\b", re.I)
SUITE_WORDS = re.compile(r"\b(?:all|every|the whole|the full)\s+(?:the\s+)?(?:pipeline\s+|mod\s+|offline\s+)?"
                         r"(?:selftests|tests|test suite|suite)\b(?!\s+(?:of|in|that)\b)|"   # one file's selftest is one test
                         r"\bthe nightly (?:passes|is green)\b|\./publish (?:passes|is green)\b", re.I)
NAMED = re.compile(r"[\w/.-]+\.(?:py|sh|cs)\b|--only\b|\bselftest_\w+|::\w|\bcmd:|\bpath-(?:has|lacks):")


def acceptance(title, effect=None):
    """-> (class, text) of a ticket's acceptance test: `named` (a runnable test or check), `case` (one case in words),
    `suite` (a whole suite), `stated_none` ("Acceptance test: none, <reason>"), `missing` (none given, no check)."""
    m = ACC.search(str(title or ""))
    text = (m.group(1).strip() if m else "")
    eff = str(effect or "")
    both = (text + " " + eff).strip()
    if suite_command(both) or SUITE_WORDS.search(text):
        return "suite", both
    if eff or (text and NAMED.search(text)):
        return "named", both
    if text and STATED_NONE.match(text):
        return "stated_none", text
    if text:
        return "case", text
    return "missing", ""


NOT_WORK = ("owed", "alarm", "finding", "review", "art")     # an owed act, an alarm's reading, a look: no code test


def ticket_fault(title, effect=None, kind=None):
    """-> the fault and its narrow form for a filing whose acceptance test names a whole suite or nothing; None when
    it names one test or one case, says none with its reason, or the kind owes no code test (NOT_WORK)."""
    if kind in NOT_WORK:
        return None
    cls, text = acceptance(title, effect)
    if cls == "suite":
        return ("TEST SCOPE: the acceptance test names a whole suite (%s). Narrow form: name the one test file or case "
                "that is red before the fix and green after (`run_selftests.py --only <test>`, `cmd:python3 "
                "<the test file>`), so that only the checks that the change touches run again (%s). The work run "
                "that first reads this ticket records the narrow check with `rimflow shape` before the work."
                % (text, PAGE))
    if cls == "missing":
        return ("TEST SCOPE: the filing names no acceptance test and no outcome check. Narrow form: add `Acceptance "
                "test: <the one test or case, red before and green after>` or `--effect cmd:<one test>`, or "
                "`Acceptance test: none, <reason>` (%s). The work run that first reads this ticket records the narrow "
                "check with `rimflow shape` before the work." % PAGE)
    return None


def ticket_census(root, since):
    """-> {class: count} of the file and spawn events since `since` (an ISO date) in the ledger shards."""
    counts = {k: 0 for k in ("named", "case", "suite", "stated_none", "missing")}
    for p in sorted(glob.glob(os.path.join(root, "infrastructure/state/ledger/events/*.jsonl"))):
        with open(p, encoding="utf-8") as f:
            for line in f:
                if '"file"' not in line and '"spawn"' not in line:
                    continue
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if e.get("event") not in ("file", "spawn") or str(e.get("ts") or "") < since:
                    continue
                counts[acceptance(e.get("title"), e.get("effect"))[0]] += 1
    return counts


# ---- census ---------------------------------------------------------------------------------------------------------

def census(root):
    """-> {place kind: {group: {"checks", "entries", "whole_entries", "whole_checks", "whole_why", "by_kind"}}}."""
    out = {}
    for rel in declaration_files(root):
        ds = declarations(root, rel)
        if fnmatch.fnmatch(rel, TABLES) or fnmatch.fnmatch(rel, EXERCISES):
            group = _mod(rel)
            place = "test_table" if rel.endswith("test_table.json") else "exercises"
        else:
            group = "pipeline_tests.d" if fnmatch.fnmatch(rel, PIPELINE_ROWS) else "publish_tree_checks"
            place = "door"
        ws = wholes(root, rel)
        for side in sorted({d["side"] for d in ds} | {w["side"] for w in ws}):
            g = out.setdefault(place, {}).setdefault("%s %s" % (group, side), {
                "checks": set(), "entries": 0, "whole_entries": 0, "whole_checks": set(), "whole_why": set(),
                "by_kind": {}})
            for d in ds:
                if d["side"] == side:
                    g["checks"].add((rel, d["check"]))
                    g["entries"] += d["field"] not in ("kind", "command")
            for w in ws:
                if w["side"] == side:
                    g["whole_entries"] += 1
                    g["whole_checks"].add((rel, w["check"]))
                    if w["why"]:
                        g["whole_why"].add((rel, w["check"]))
                    g["by_kind"][w["kind"]] = g["by_kind"].get(w["kind"], 0) + 1
    return out


def census_lines(root, since):
    lines = ["place | group | checks | entries | whole entries | checks with a whole entry | with whole_why | kinds"]
    for place, groups in sorted(census(root).items()):
        for name, g in sorted(groups.items()):
            lines.append("%s | %s | %d | %d | %d | %d | %d | %s" % (
                place, name, len(g["checks"]), g["entries"], g["whole_entries"], len(g["whole_checks"]),
                len(g["whole_why"]), ", ".join("%s %d" % kv for kv in sorted(g["by_kind"].items())) or "-"))
    t = ticket_census(root, since)
    lines.append("tickets filed since %s | %s" % (since, ", ".join("%s %d" % kv for kv in t.items())))
    sizes = {}
    for pl, _ch, _en in current_list(root):
        g = _mod(pl) or ("pipeline_tests.d" if fnmatch.fnmatch(pl, PIPELINE_ROWS) else "publish_tree_checks")
        sizes[g] = sizes.get(g, 0) + 1
    lines.append("list (%s) | %s" % (LIST, ", ".join("%s %d" % kv for kv in sorted(sizes.items())) or "empty"))
    return lines


def unexcused(root):
    return {(e["place"], e["check"], e["entry"]) for rel in declaration_files(root) for e in wholes(root, rel)
            if not e["why"]}


def write_list(root, made):
    """Write the list of the entries that name a whole unit now. An existing list only shrinks: this takes the
    entries that are on it and still declared, never a new one."""
    now = unexcused(root)
    p = os.path.join(root, LIST)
    keys = (current_list(root) & now) if os.path.isfile(p) else now
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(list_text(keys, made))
    return keys


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--base", default=os.environ.get("RM_TESTS_PART_BASE") or "origin/main")
    c.add_argument("--root", default=REPO)
    f = sub.add_parser("file")
    f.add_argument("path")
    f.add_argument("--root", default=REPO)
    s = sub.add_parser("census")
    s.add_argument("--since", default="2026-11-27")
    s.add_argument("--write-list", action="store_true")
    s.add_argument("--root", default=REPO)
    pr = sub.add_parser("prune")
    pr.add_argument("--root", default=REPO)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "check":
            lines, rc = check(a.root, a.base)
        elif a.cmd == "file":
            rel = os.path.relpath(os.path.abspath(a.path), os.path.abspath(a.root)).replace(os.sep, "/")
            if not is_declaration_file(rel):
                print("tests name their part: %s is no declaration file; nothing to read" % rel)
                return 0
            lines, rc = check(a.root, None, [rel])
        elif a.cmd == "census":
            lines, rc = census_lines(a.root, a.since), 0
            if a.write_list:
                keys = write_list(a.root, "census of %s" % a.since)
                lines.append("list: %d entr%s written to %s" % (len(keys), "y" if len(keys) == 1 else "ies", LIST))
        else:
            before = current_list(a.root)
            keys = write_list(a.root, "pruned")
            lines, rc = ["list: %d entr%s dropped, %d left" % (len(before - keys), "y" if len(before - keys) == 1
                                                               else "ies", len(keys))], 0
    except CouldNotLook as e:
        print("COULD NOT LOOK: %s" % e)
        return 2
    for ln in lines:
        print(ln)
    return rc


if __name__ == "__main__":
    sys.exit(main())
