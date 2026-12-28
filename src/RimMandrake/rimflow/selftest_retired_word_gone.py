#!/usr/bin/env python3
"""selftest_retired_word_gone: no live name, setting key, printed line or page line says relentless.

Item RIMMANDRAKE_RETIRE_RELENTLESS_NAMES_RENAME_LIVE_ONES_TO_MODERN_PIPELINES. The owner, 2026-11-30, about 6:04 PM PST,
on reading "launch family relentless is switched off" on a status page: "Please retire anything about relentless that
isn't still used for Maturation and Workbench pipelines... then rename them to be part of our modern pipelines formally
so it absolutely isn't relentless anymore, ok? No more confusing Relentless verbiage." Result page:
design/specs/2026-11-30-relentless-names-gone/one_page.md; boundary page design/specs/2026-11-30-retired-word-gone/boundary.md.

The tree part runs here, at ./publish (publish_tree_checks.json). The host part (installed units, state folders, the
control store's switches) is read by retired_loops_check.py, every deadman pass, because a test may not read live state.

What counts (after the item names are taken out: an item's name is never renamed, CLAUDE.md §Queue items are NAMED):
  - a tracked path, outside the history scopes, whose name says relentless;
  - in Python: an identifier, or a string that is not a docstring (a printed line, a key, a path, a unit name);
    in a test file, an identifier only (a test's strings may replay recorded history);
  - in a JSON setting: a key or a string value, except under a key that starts "_" (a JSON comment);
  - in a shell, PowerShell, unit or list file: a line that is not a comment;
  - in a live instruction file (.md in the read scopes): a line that does not say the thing is past (era_text.PAST).
What does not count: comments and docstrings in code (provenance), the history scopes (HISTORY), recorded data
(corpora, fixtures of recorded runs, transcripts, logs), mod content (the English word in lore), and the rows of ALLOW,
each with its reason. An ALLOW row that matches nothing is red too, so the list cannot rot.

    python3 src/RimMandrake/rimflow/selftest_retired_word_gone.py      exit 0 PASS, 1 FAIL, 2 COULD NOT LOOK
"""
import ast
import fnmatch
import io
import json
import os
import re
import subprocess
import sys
import tokenize

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Utils"))
from rule_prose import is_rule_prose, warning  # noqa: E402
from era_text import PAST  # noqa: E402
from settings_source import settings_path  # noqa: E402  a live settings file is read as its test fixture

WORD = re.compile(r"relentless", re.I)
ITEM_ID = re.compile(r"\b[A-Z][A-Z0-9]*(?:_[A-Z0-9]+){2,}\b")      # RIMMANDRAKE_..._RELENTLESS_..., RELENTLESS_X_Y
# HISTORY: dated records, ledger, items, handoffs, transcripts, work-bundle records, outside reviews (each folder is
# one dated review of the code as it stood), skill references (era_text marks them).
HISTORY = ("design/", "infrastructure/state/", "conversations/", "Transient/", "infrastructure/bundles/", "tickets/",
           "infrastructure/agents/outside_review/", "skills/*/references/*")
# Recorded data and mod content: read by nothing that names a live thing.
RECORDED = ("*.jsonl", "*.log", "*.pre-store", "*_corpus.json", "*/testdata/*", "*/modledger_readings/*", "*/art_source/*",
            "*/northstar/proof_*.json", "*/Defs/*", "*/Languages/*", "*/About/*", "*/fixtures/live_mods_replay.json")
READ = ("src/", ".claude/", "skills/", "infrastructure/agents/", "infrastructure/stevedesktop/")
ROOT_FILES = ("CLAUDE.md", "LEXICON.md", "PURPOSE.md", "GUIDING_PRINCIPLES.md")

# (path glob, the exact text the hit sits in, why it stays). Each row must match at least one hit.
ALLOW = (
    ("src/RimMandrake/rimflow/era_text.py", "*", "the retired-era text rule names the eras it refuses"),
    ("src/RimMandrake/Utils/era_reach.py", "*", "the era call-graph instrument names the era modules it measures"),
    ("src/RimMandrake/Utils/retired_loops_check.py", "*", "the deadman guard names the units and folders it keeps gone"),
    ("src/RimMandrake/rimflow/live_retired.txt", "*", "deadman skips the promises of closed items that named these units"),
    ("src/RimMandrake/Utils/systemd/ops_clocks.json", "*", "the clock census names the retired clocks so it never calls them unknown"),
    (".claude/settings.json", "relentless-pipeline", "hides the MandrakeWorkflows skill of that name from this repo's sessions"),
    ("src/RimMandrake/Utils/worldmap_effects.py", "relentless sandstorms", "the English word in a biome's lore text"),
    # READ ONLY history readers: each reads a record written before 2026-11-30 under the old name, and writes nothing.
    ("src/RimMandrake/rimflow/model.py", '"RELENTLESS"', "RETIRED_RUN_SEAT: folds the seat name on old ledger lines"),
    (".claude/hooks/queue_lint.py", '"RELENTLESS"', "its copy of model's fold of old ledger seat names (selftest_seat_write_names)"),
    ("src/RimMandrake/Utils/handoff.py", '"RELENTLESS"', "its copy of model's fold of old ledger seat names (selftest_seat_write_names)"),
    ("src/RimMandrake/rimflow/incident.py", '"RELENTLESS"', "old ledger lines of that seat are no reader's acts"),
    ("src/RimMandrake/Utils/removed_readings.py", '"relentless"', "purges old alarm ids of the removed collector family"),
    ("src/RimMandrake/rimflow/wrapup.py", "relentless supervisor takes the item", "TICK_START_WHY: old start lines are no window's claim"),
    ("src/RimMandrake/Utils/deadman_check.py", "/home/mandrake/rm/relentless/store/timer_guard_reading",
     "MOVED_READINGS: closed items' live lines name the guard's old reading path"),
)


def history(p):
    return p.startswith(HISTORY[:-1]) or fnmatch.fnmatchcase(p, HISTORY[-1])


def in_scope(p):
    if history(p) or any(fnmatch.fnmatchcase(p, g) for g in RECORDED):
        return False
    return p.startswith(READ) or p in ROOT_FILES or ("/" not in p and not p.endswith((".md", ".json", ".txt")))


def strip_ids(s):
    return ITEM_ID.sub("", s)


def is_test(p):
    b = os.path.basename(p)
    return b.startswith("selftest_") or "/acceptance/" in p or b.endswith(("_mutants.py", "_mut.py"))


def py_hits(p, text):
    """-> [(line, kind, text)]. kind NAME or STR. A docstring is a string that is a statement of its own."""
    out = []
    try:
        toks = list(tokenize.generate_tokens(io.StringIO(text).readline))
    except (tokenize.TokenError, SyntaxError, IndentationError) as e:
        return [(0, "UNREADABLE", "%s: %s" % (type(e).__name__, e))]
    test = is_test(p)
    string_statements = None
    lines = text.split("\n")
    for t in toks:
        if t.type in (tokenize.NL, tokenize.COMMENT):
            continue
        if WORD.search(t.string) and WORD.search(strip_ids(t.string)):
            if t.type == tokenize.NAME:
                out.append((t.start[0], "NAME", t.string))
            elif t.type == tokenize.STRING and not test:
                if string_statements is None:
                    try:
                        tree = ast.parse(text)
                    except SyntaxError as e:
                        return [(0, "UNREADABLE", "%s: %s" % (type(e).__name__, e))]
                    string_statements = [
                        n.value for n in ast.walk(tree)
                        if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)
                        and isinstance(n.value.value, str)
                    ]
                line, col = t.start
                byte_col = len(lines[line - 1][:col].encode("utf-8"))
                if not any((n.lineno, n.col_offset) <= (line, byte_col) < (n.end_lineno, n.end_col_offset)
                           for n in string_statements):
                    out.append((line, "STR", t.string))
    return out


def json_hits(text):
    try:
        d = json.loads(text)
    except ValueError as e:
        return [(0, "UNREADABLE", str(e))]
    out = []

    def walk(x, path):
        if isinstance(x, dict):
            for k, v in x.items():
                if str(k).startswith("_"):
                    continue
                if WORD.search(strip_ids(str(k))):
                    out.append((0, "KEY", "%s%s" % (path, k)))
                walk(v, "%s%s." % (path, k))
        elif isinstance(x, list):
            for i, v in enumerate(x):
                walk(v, "%s%d." % (path, i))
        elif isinstance(x, str) and WORD.search(strip_ids(x)):
            out.append((0, "VALUE", "%s = %s" % (path.rstrip("."), x)))
    walk(d, "")
    return out


def line_hits(p, text):
    out, block = [], False
    md = p.endswith(".md")
    for n, ln in enumerate(text.splitlines(), 1):
        s = ln.strip()
        if p.endswith(".ps1"):
            if s.startswith("<#"):
                block = True
            if block:
                block = "#>" not in s
                continue
        if not md and s.startswith(("#", "//", ";", "REM ")):
            continue
        if WORD.search(strip_ids(ln)) and not (md and PAST.search(ln)):
            out.append((n, "LINE", s))
    return out


def file_hits(p, text):
    if p.endswith(".py"):
        return py_hits(p, text)
    if p.endswith(".json"):
        return json_hits(text)
    return line_hits(p, text)


def allowed(p, hit_text, rows, used):
    for i, (g, frag, _) in enumerate(rows):
        if fnmatch.fnmatchcase(p, g) and (frag == "*" or frag in hit_text):
            used.add(i)
            return True
    return False


def check(files, rows=ALLOW, *, notices=None):
    """Scan {path: text or None}. Route protected text findings to notices when supplied."""
    hits, used = [], set()
    for p in sorted(files):
        if history(p) or any(fnmatch.fnmatchcase(p, g) for g in RECORDED):
            continue
        if WORD.search(strip_ids(p)) and not allowed(p, p, rows, used):
            hits.append("PATH %s" % p)
        text = files[p]
        if text is None or not in_scope(p):
            continue
        for n, kind, s in file_hits(p, text):
            if not allowed(p, s, rows, used):
                if notices is not None and is_rule_prose(p):
                    notices.append(warning(p, f"retired name at line {n}: {s.strip()[:180]}"))
                else:
                    hits.append("%s %s:%d: %s" % (kind, p, n, s.strip()[:180]))
    problems = ["ALLOW row (%s, %s) has no reason" % (g, f) for g, f, why in rows if not why]
    problems += ["ALLOW row (%s, %s) matches nothing: delete it" % (g, f) for i, (g, f, _) in enumerate(rows)
                 if i not in used]
    return hits, problems


FAILS = []


def want(ok, what):
    print(("ok   " if ok else "FAIL ") + "probe: " + what)
    if not ok:
        FAILS.append(what)


NONE = ()


def t_live_path_red():
    h, _ = check({"src/RimMandrake/rimflow/relentless_x.py": ""}, NONE)
    want(h == ["PATH src/RimMandrake/rimflow/relentless_x.py"], "a live path named relentless is red")


def t_code_name_and_string_red():
    h, _ = check({"src/RimMandrake/rimflow/x.py": "def relentless_states():\n    pass\n"}, NONE)
    want(len(h) == 1 and h[0].startswith("NAME"), "a function named relentless is red")
    h, _ = check({"src/RimMandrake/rimflow/x.py": 'print("family relentless OFF")\n'}, NONE)
    want(len(h) == 1 and h[0].startswith("STR"), "a printed line that says relentless is red")


def t_json_setting_red():
    h, _ = check({"src/RimMandrake/rimflow/x.json": '{"relentless": {"root": "/x"}}'}, NONE)
    want(len(h) == 1 and h[0].startswith("KEY"), "a setting key named relentless is red")
    h, _ = check({"src/RimMandrake/rimflow/x.json": '{"root": "/home/mandrake/rm/relentless/store"}'}, NONE)
    want(len(h) == 1 and h[0].startswith("VALUE"), "a setting value with a relentless path is red")


def t_unit_and_list_line_red():
    h, _ = check({"src/RimMandrake/Utils/systemd/rm-x.service": "ExecStart=/home/mandrake/ClaudeWork/python/py relentless.py\n"}, NONE)
    want(len(h) == 1, "a unit line that runs a relentless program is red")


def t_instruction_line_red():
    h, _ = check({"src/RimMandrake/rimflow/roles/x.md": "Hand the item to Relentless.\n"}, NONE)
    want(len(h) == 1, "an instruction line that sends work to Relentless is red")
    notices = []
    line = "Hand the item to Relentless.\n"
    hits, _ = check({"CLAUDE.md": line, "src/RimMandrake/rimflow/roles/x.md": line}, NONE, notices=notices)
    want(len(hits) == 1 and "roles/x.md" in hits[0]
         and len(notices) == 1 and notices[0].startswith("WARNING: rule prose CLAUDE.md:"),
         "a root rule mention warns while the same mention in a role still fails")


def t_history_and_comments_green():
    h, _ = check({"src/example.py": '("Moved from relentless.")\n'}, NONE)
    want(h == [], "a parenthesized module docstring is green")
    h, _ = check({"src/RimMandrake/rimflow/x.py": '"""Moved from relentless_x.py."""\n# was relentless_y\n'
                  'X = "RIMMANDRAKE_SPLIT_LIVE_CODE_OUT_OF_RELENTLESS_NAMED_MODULES"\n',
                  "src/RimMandrake/rimflow/selftest_x.py": 'EV = {"seat": "RELENTLESS"}\n',
                  "src/RimMandrake/rimflow/roles/y.md": "The Relentless Pipeline was retired 2026-11-13.\n",
                  "infrastructure/state/items/closed/RELENTLESS_X_Y.md": "Relentless runs it.\n",
                  "design/RimMandrake/x_2026-11-01.md": "Relentless runs it.\n",
                  "src/RimMandrake/rimflow/x.json": '{"_doc": "read by relentless.py once", "a": 1}',
                  "src/RimMandrake/Pyrelands/Defs/X.xml": "<label>relentless sun</label>\n"}, NONE)
    want(h == [], "a docstring, a comment, an item name, a test's recorded string, a past-tense line, history, a JSON "
                  "comment and mod content are green")


def t_allow_row_scoped_and_used():
    h, p = check({"src/RimMandrake/rimflow/x.py": 'S = "relentless"\n'}, (("src/RimMandrake/rimflow/x.py", '"relentless"', "why"),
                                                                       ("src/nothing.py", "*", "why")))
    want(h == [] and len(p) == 1 and "matches nothing" in p[0], "an allow row lets its hit pass, an unused row is red")
    h, p = check({"src/RimMandrake/rimflow/x.py": 'S = "relentless"\n'}, (("src/RimMandrake/rimflow/x.py", '"relentless"', ""),))
    want(h == [] and len(p) == 1 and "no reason" in p[0], "an allow row with no reason is red")


def main():
    # The checker proves itself first: each planted remnant red, each kind of history green (one test per promise of
    # design/specs/2026-11-30-retired-word-gone/boundary.md).
    del FAILS[:]
    t_live_path_red()
    t_code_name_and_string_red()
    t_json_setting_red()
    t_unit_and_list_line_red()
    t_instruction_line_red()
    t_history_and_comments_green()
    t_allow_row_scoped_and_used()
    fails = list(FAILS)
    if fails:
        print("FAIL: %d probe(s) failed: the checker is not trustworthy, so its verdict on the tree does not count" % len(fails))
        return 1
    try:
        raw = subprocess.run(["git", "-C", REPO, "ls-files", "-z"], capture_output=True, check=True, timeout=120).stdout
    except (OSError, subprocess.SubprocessError) as e:
        print("COULD NOT LOOK: git ls-files failed: %s" % e)
        return 2
    paths = [os.fsdecode(x) for x in raw.split(b"\0") if x]
    if not paths:
        print("COULD NOT LOOK: git ls-files listed no paths")
        return 2
    files, unread, notices, nread = {}, [], [], 0
    for p in paths:
        files[p] = None
        if not in_scope(p) or history(p):
            continue
        full = str(settings_path(os.path.join(REPO, p)))
        if not os.path.isfile(full):
            continue                    # tracked but absent in this checkout (a slim clone's media): nothing to read
        try:
            with open(full, "rb") as f:
                data = f.read()
        except OSError as e:
            if is_rule_prose(p):
                notices.append(warning(p, f"could not read retired names: {e}"))
            else:
                unread.append("%s: %s" % (p, e))
            continue
        if b"\0" in data[:8192]:
            continue                    # binary
        files[p] = data.decode("utf-8", errors="replace")
        nread += 1
    if nread == 0:
        print("COULD NOT LOOK: no file in scope was read")
        return 2
    hits, problems = check(files, notices=notices)
    for line in notices:
        print(line)
    for x in unread:
        print("UNREADABLE " + x)
    for x in hits:
        print("RETIRED NAME " + x)
    for x in problems:
        print("PROBLEM " + x)
    if hits or problems or unread:
        print("FAIL: %d live thing(s) still say relentless, %d allow-list problem(s), %d unreadable. Rename the thing to "
              "the pipeline that uses it (maturation, workshop, or the plain name of what it does), or delete it when "
              "nothing uses it; history keeps its words (design/specs/2026-11-30-relentless-names-gone/one_page.md)."
              % (len(hits), len(problems), len(unread)))
        return 1
    print("PASS: %d files read; no live name, key, printed line or page line says relentless (%d allow rows)"
          % (nread, len(ALLOW)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
