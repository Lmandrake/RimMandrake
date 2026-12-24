#!/usr/bin/env python3
"""style_door.py -- the style lints judge the change's own files first at the door, and are never deferred.

Page: design/specs/2026-12-11-tests-earn-their-place/boundary.md (part 1, style lints first at the door). Tests:
src/RimMandrake/Utils/selftest_tests_earn_their_place.py.

The door (publish.door_checks) runs this script before every other check, inside a sparse checkout of the candidate
commit, with the paths that the change edits. For each style lint below it reads only the changed files in the lint's
scope, with the lint's own rules and allowlist as the candidate holds them:

  bare cuts         rimflow/bare_cuts_lint.scan_text          (rimflow and Utils tools)
  time budget       time_budget_lint.scan + judge             (pipeline files)
  call deadline     call_deadline_lint.calls_in + check_deadlines, scan_robocopy
  failure counter   failure_counter_lint.check(only=...)      (and a stale list entry of a changed file)
  boundary check    boundary_check.check on each changed page, and each page whose tests file the change edits
  def dump          lint_def_existence.lint(only=...)          (src and skills .py files)
  trap              trap_lint.lint(files=...)                  (changed .py/.sh/.ps1 files; case twins of changed paths)
  restore           proof_restore_check.scan(paths=...)        (changed src .py/.cs proofs; their baseline entries)
  live settings     selftest_tests_read_no_live_settings.live_paths (changed selftests and *_accept.py files)
  retired era       selftest_retired_era_gone (paths, text, roles, things of the changed paths)
  retired word      selftest_retired_word_gone.check (changed files)
  one path seam     selftest_one_path_seam.LITERAL (changed .py files)
  biome twins       selftest_biome_twins_retired.NAME (changed src .xml/.cs/.py; a changed BiomeDef owes the whole row)
  launches          launch_permissions.launch_scan (changed launch files: --effort and a job_title title; a
                    changed FOLLOWED module or a launch it cannot read owes the whole row)
  source escapes    selftest_source_escapes.warns (changed .py files compile with no SyntaxWarning; its probe first)
  call sites        control.sites_in (changed src/RimMandrake .py files: a systemd-run call on neither list of control.py)
  work starters     work_starters.start_calls (changed rimflow and Utils .py files; a start that NOT_STARTERS does not
                    name runs the census here, and the faults of the changed files are this lint's)

A change that edits a lint's own code or its list cannot be judged file by file: that lint is OWED its whole-tree row,
which the door then runs with no deadline (publish._STYLE["whole"]). The could-not-look lint is not here: it reports in
the nightly and refuses nothing (part 3 of the page).

  style_door.py --files <path>...       judge these changed paths in this tree (the tree of this file)
  style_door.py --files-from <file>     the same, one path a line

Output: one `REPAIR: <lint>: <file>:<line>: <what>. Fix: <fix>` line per fault, `WHOLE: <lint> <row>` per owed whole
reading, `JUDGED: <lint> <row>` per lint judged green on the change, and `RESULT: GREEN|RED <n>`. Exit 0 green, 1 a fault
of form, 2 COULD NOT LOOK (a lint could not be imported or read: the door then keeps that lint's whole-tree row).
Reads no record of any mod and writes nothing.
"""
import contextlib
import io
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
RIMFLOW = os.path.join(REPO, "src", "RimMandrake", "rimflow")
U = "src/RimMandrake/Utils/"
R = "src/RimMandrake/rimflow/"


class Lint:
    """rows: the whole-tree rows the lint's green on the change judges out of the door. whole: the rows the door runs
    whole instead when the change edits the lint's own files, the lint could not look, or it raised OweWhole (default:
    rows). scope: fnmatch globs of the paths a change reader reads (a reader with no row of its own; selftest_publish_delta
    holds each historical catch to its row or to the reader whose scope holds its paths)."""
    def __init__(self, name, rows, own, judge, fix, whole=None, scope=()):
        self.name, self.rows, self.own, self.judge, self.fix = name, rows, own, judge, fix
        self.whole = rows if whole is None else whole
        self.scope = scope


class OweWhole(Exception):
    """A reader saw a change it cannot judge file by file (a BiomeDef moves every biome's hash): the door runs its row."""


def _imp(name, where=HERE):
    if where not in sys.path:
        sys.path.insert(0, where)
    return __import__(name)


def _text(repo, rel):
    with open(os.path.join(repo, rel), encoding="utf-8", errors="replace") as f:
        return f.read()


def _exists(repo, rel):
    return os.path.isfile(os.path.join(repo, rel))


def _materialise(repo, rel):
    """Check out one tracked file the sparse door tree omits (a page's registered tests file outside the lint tree, e.g.
    bridgetools/), so the boundary check reads it instead of refusing the page as UNREADABLE. A full tree, or a path git
    does not track, is left as it is and the check names what it cannot read."""
    if _exists(repo, rel):
        return
    subprocess.run(["git", "-C", repo, "sparse-checkout", "add", "/" + rel], capture_output=True,
                   timeout=_imp("time_budget").CALL_S)


def bare_cuts(repo, changed):
    L = _imp("bare_cuts_lint", RIMFLOW)
    out = []
    for rel in changed:
        if L.scanned(rel) and _exists(repo, rel):
            out += ["%s: a bare cut of stored text" % x for x in L.scan_text(_text(repo, rel), rel)]
    return out


def time_budget(repo, changed):
    L = _imp("time_budget_lint")
    files = [p for p in changed if _exists(repo, p)]
    budgets, unread = L.scan(repo, files=files)
    if budgets is None:
        raise OSError("time_budget_lint could not read its scope: %s" % unread)
    return ["%s: %s" % (rel, why) for rel, why in unread] + L.judge(budgets, L.load_known())


def call_deadline(repo, changed):
    L = _imp("call_deadline_lint")
    opened = []
    for rel in changed:
        under = any(rel.startswith(root.rstrip("/") + "/") for root in L.SCAN_ROOTS)
        if not (under and rel.endswith(".py") and not L._is_selftest(os.path.basename(rel)) and _exists(repo, rel)):
            continue
        calls = L.calls_in(os.path.join(repo, rel))
        if calls is None:
            continue    # a file that does not parse is the compiler's red, not this lint's
        for scope, callee, node in calls:
            if callee in L.BLOCKING and not L._bounded(node):
                opened.append((rel, scope, callee, node.lineno, L._external(node)))
    allow = L.load_allowlist()
    reds = [r for r in L.check_deadlines(opened, allow) if not r.startswith("burn-down date")]
    # a call the change fixed (or a file it removed) leaves an allowlist entry: slack of the change's own files
    reds += ["allowlist slack %s: %d allowed, %d open (run call_deadline_lint.py --prune)" % (k, was, now)
             for k, (was, now) in sorted(L.slack(opened, allow).items()) if k.split("::")[0] in changed]
    return reds + (L.scan_robocopy(repo, [p for p in changed if _exists(repo, p)]) or [])


def failure_counter(repo, changed):
    L = _imp("failure_counter_lint")
    scope = set(L.files(repo))
    only = [p for p in changed if p in scope]
    bad, _n = L.check(repo, only=only) if only else ([], 0)
    listed = L.load_list(os.path.join(repo, os.path.relpath(L.LIST, L.REPO)))
    mine = set(changed)
    seen = {}
    for rel in only:
        for k, _line in L.scan_text(_text(repo, rel), rel):
            seen[k] = seen.get(k, 0) + 1
    for k, n in sorted(listed.items()):
        if k.split("::", 1)[0] in mine and seen.get(k, 0) < n:
            bad.append("stale entry of failure_counter_list.json (%d listed, %d in the file): %s" % (n, seen.get(k, 0), k))
    return bad


def boundary(repo, changed):
    B = _imp("boundary_check")
    if getattr(B, "PAGES_UNREADABLE", None):
        raise OSError("the boundary page list cannot be read: %s" % B.PAGES_UNREADABLE)
    mine = set(changed)
    # a registered page may have any name (design/specs/2026-12-07-one-decider/mod_live_count_boundary.md, the miss of
    # b163cfdc1f); an unregistered one is found by the name the whole-tree run globs
    pages = {p for p in changed if (p in B.PAGES or re.fullmatch(r"design/specs/[^/]+/boundary\.md", p))
             and _exists(repo, p)}
    pages |= {p for p, t in B.PAGES.items() if t in mine and _exists(repo, p)}
    out = []
    for page in sorted(pages):
        if page not in B.PAGES:
            out.append("%s:1: no tests file registered for it in boundary_pages.d/ (shared_lists.py add-page)" % page)
            continue
        _materialise(repo, B.PAGES[page])
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = B.check(os.path.join(repo, page), os.path.join(repo, B.PAGES[page]))
            if rc == 0 and B.no_code_line(os.path.join(repo, page)):
                print("UNREADABLE %s: no `Code:` or `Source:` line" % page)
                rc = 3
        if rc:
            page_lines = _text(repo, page).splitlines()
            entries = {}
            promises_line = 1
            for number, source in enumerate(page_lines, 1):
                heading = B.HEAD_RX.match(source)
                if heading and heading[1].upper() == "PROMISES":
                    promises_line = number
                entry = B.ENTRY_RX.match(source)
                if entry:
                    entries.setdefault(entry[1].strip(), number)
            diagnostics = [line for line in buf.getvalue().splitlines()
                           if line.startswith(("FAIL", "UNREADABLE", "NO PROMISES"))]
            for line in diagnostics or ["boundary_check exit %d" % rc]:
                promise = re.match(r"FAIL promise (.*?): ", line)
                number = entries.get(promise[1], promises_line) if promise else 1
                if line.startswith("NO PROMISES"):
                    number = promises_line
                out.append("%s:%d: %s" % (page, number, line.replace(repo.rstrip("/") + "/", "")))
    return out


def trap(repo, changed):
    L = _imp("trap_lint")
    with open(os.path.join(repo, os.path.relpath(L.BASELINE, L.TOP)), encoding="utf-8") as f:   # the candidate's list
        base = json.load(f)
    fails, bad = L.lint(repo, [os.path.join(repo, p) for p in changed], base)
    if bad:     # a changed file that does not parse: COULD NOT LOOK, as the whole-tree run says (exit 3), not a red
        raise OSError("trap_lint could not read %s" % "; ".join("%s (%s)" % b for b in bad))
    return ["%s%s: %s `%s` (%s)" % (rel, ":%d" % ln if ln else "", rule, text[:120], L.FIX[rule])  # cut-ok: display
            for rule, rel, ln, text in fails]


def restore(repo, changed):
    """proof_restore_check on the changed proofs: a new settings or def write with no restore on a throw, and a baseline
    entry of a changed file that its fix left too high. The whole tree is read when the check or its harness changes
    (the selftest's row), and in the nightly."""
    L = _imp("proof_restore_check")
    paths = [p for p in changed if p.startswith("src/") and p.endswith((".py", ".cs")) and _exists(repo, p)]
    if not paths:
        return []
    hits, _seen, _harness = L.scan(L.Path(repo), paths)
    out = ["%s:%d: %s %s `%s`" % (h["path"], h["line"], h["kind"], h["target"], h["text"][:120])  # cut-ok: display
           for h in L.new_hits(hits)]
    have = {}
    for h in hits:
        have[L.key(h)] = have.get(L.key(h), 0) + 1
    out += ["%s:1: stale baseline entry %s (%d filed, %d left): lower or remove it in proof_restore_check.BASELINE"
            % (k.split("::")[0], k, n, have.get(k, 0)) for k, (_item, n) in sorted(L.BASELINE.items())
            if k.split("::")[0] in paths and have.get(k, 0) < n]
    return out


LIVE_TEST = re.compile(r"^(?:src|infrastructure|design)/(?:.*/)?(?:selftest[^/]*|[^/]*_accept)\.py$")


def live_settings(repo, changed):
    """selftest_tests_read_no_live_settings.live_paths on the changed tests: a test that reads a live settings file."""
    L = _imp("selftest_tests_read_no_live_settings")
    out = []
    for rel in changed:
        if LIVE_TEST.match(rel) and _exists(repo, rel):
            try:
                found = L.live_paths(_text(repo, rel))
            except SyntaxError:
                continue    # a file that does not parse is the compiler's red, not this lint's
            out += ["%s:%d: %s read live" % (rel, line, setting) for line, setting in found]
    return out


def retired_era(repo, changed):
    """selftest_retired_era_gone on the changed paths: an era path, an era text line, a retired role or thing. An allow
    row that matches nothing, and installed units, are read whole (its row, and the nightly)."""
    L = _imp("selftest_retired_era_gone", RIMFLOW)
    paths = [p for p in changed if _exists(repo, p)]
    _materialise(repo, L.INDEX)       # design/RimMandrake/ is outside the sparse door tree
    allow = L.read_allow(_text(repo, L.INDEX)) or []
    remnants, _stale = L.check_tree(paths, None, allow)
    texts, _n = L.text_problems(paths)
    roles, cause = L.role_problems(paths)
    if roles is None:
        raise OSError("retired roles unread: %s" % cause)
    return (["%s: retired-era path" % p for p in remnants] + ["%s: era text" % x for x in texts]
            + ["retired %s" % x for x in roles] + ["retired %s" % x for x in L.things_problems(paths, None)])


def retired_word(repo, changed):
    """selftest_retired_word_gone.check on the changed files; an ALLOW row that matches nothing is read whole."""
    L = _imp("selftest_retired_word_gone", RIMFLOW)
    files = {}
    for p in changed:
        files[p] = None
        if _exists(repo, p) and L.in_scope(p) and not L.history(p):
            with open(os.path.join(repo, p), "rb") as f:
                data = f.read()
            if b"\0" not in data[:8192]:   # cut-ok: a binary sniff of the head, as the rule's own reader does
                files[p] = data.decode("utf-8", errors="replace")
    hits, _problems = L.check(files, notices=[])
    return ["%s: the retired word" % x for x in hits]


def one_path_seam(repo, changed):
    """selftest_one_path_seam's literal rule on the changed .py files: a LocalLow path outside the seam."""
    L = _imp("selftest_one_path_seam")
    out = []
    for rel in changed:
        if not rel.endswith(".py") or rel in L.EXEMPT or not _exists(repo, rel) or any(
                rel.startswith(d + "/") for d in L.SKIP_DIRS) or (rel.startswith("whittle/") and "/evidence/" in rel):
            continue
        text = _text(repo, rel)
        out += ["%s:%d: a LocalLow path literal" % (rel, text[:m.start()].count("\n") + 1) for m in L.LITERAL.finditer(text)]
    return out


def biome_twins(repo, changed):
    """selftest_biome_twins_retired's name scan on the changed src files: a retired twin biome name in XML, in C# code, or
    in a tool not on its TOOLS list. A changed BiomeDef can move every biome's ShortHash: that owes the whole row."""
    L = _imp("selftest_biome_twins_retired")
    out = []
    for rel in changed:
        if not rel.startswith("src/") or not rel.endswith((".xml", ".cs", ".py")) or not _exists(repo, rel):
            continue
        text = _text(repo, rel)
        if rel.endswith(".xml") and "BiomeDef" in text:
            raise OweWhole("%s holds a BiomeDef" % rel)
        if rel.endswith(".xml") and L.NAME.search(text):
            out.append("%s: a retired twin biome name in XML" % rel)
        elif rel.endswith(".cs") and L.NAME.search(L.cs_code(text)):
            out.append("%s: a retired twin biome name in C# code" % rel)
        elif (rel.endswith(".py") and rel[len("src/"):] not in L.TOOLS and rel != U + "selftest_biome_twins_retired.py"
              and L.NAME.search(text)):
            out.append("%s: a tool names a retired twin biome and is not on TOOLS with its reason" % rel)
    return out


def launches(repo, changed):
    """launch_permissions.launch_scan on the changed files: a launch with no --effort, or a start whose title does not
    come from job_title.py. A change to a module that launches call into for their flags (launch_permissions.FOLLOWED)
    can turn an unchanged file's launch red: that owes the whole row, as a launch it cannot read does."""
    L = _imp("launch_permissions")
    moved = sorted(set(changed) & set(L.FOLLOWED))
    if moved:
        raise OweWhole("launches call into %s for their flags" % ", ".join(moved))
    erows, trows = L.launch_scan(repo, [p for p in changed if L.wanted(p)])
    blind = ["%s:%s" % (p, ln) for p, ln, v, _w in erows + trows if v == L.BLIND]
    if blind:
        raise OweWhole("COULD NOT LOOK at %s" % ", ".join(sorted(set(blind))))
    return ["%s:%s: %s (%s)" % (p, ln, v, w) for p, ln, v, w in erows + trows if v in (L.E_NO, L.T_NO)]


def source_escapes(repo, changed):
    """selftest_source_escapes.warns on the changed .py files: an invalid escape (SyntaxWarning) or a file that does not
    compile. Its probe runs first: an instrument that cannot see a planted bad escape could not look."""
    L = _imp("selftest_source_escapes")
    seen, got = L.probe()
    if not seen:
        raise OSError("the probe failed (planted bad escape caught: %s; good spellings flagged: %s)" % got)
    out = []
    for rel in changed:
        if rel.endswith(".py") and _exists(repo, rel):
            out += L.warns(_text(repo, rel), rel)
    return out


SRC = "src/RimMandrake/"


def call_sites(repo, changed):
    """control.call_sites on the changed files: a systemd-run call that neither control.launch_unit makes nor a list of
    control.py names. control is imported only when a changed file says systemd."""
    texts = {p: _text(repo, p) for p in changed if p.startswith(SRC) and p.endswith(".py") and _exists(repo, p)}
    texts = {p: t for p, t in texts.items() if "systemd" in t}
    if not texts:
        return []
    L = _imp("control", RIMFLOW)
    return ["%s:%d: %s() %s" % (p, s["line"], s["func"], s["why"]) for p, t in sorted(texts.items())
            if L.call_site_file(p[len(SRC):]) for s in L.sites_in(p[len(SRC):], t) if not s["routed"]]


def work_starts(repo, changed):
    """work_starters.census for the changed files. Most changes make no start call, or one that NOT_STARTERS names, and
    build no call graph; else the census (14 s) says whether a starter on the list reaches the call."""
    mine = [p[len(SRC):] for p in changed if p.startswith((R, U)) and p.endswith(".py") and _exists(repo, p)]
    if not mine:
        return []
    L = _imp("work_starters", RIMFLOW)
    try:
        g = L.Graph(os.path.join(repo, SRC.rstrip("/")))
        if not any("%s::%s" % (rel, q) not in L.NOT_STARTERS for rel in mine
                   if rel in g.paths and rel not in L.NOT_STARTERS for q, _line, _what in L.start_calls(g, rel)):
            return []
        bad = L.census(g.root, graph=g)
    except L.Unreadable as e:
        raise OSError("the census of work starters could not look: %s" % e)
    return [SRC + b for b in bad if b.split(":", 1)[0] in mine]


def def_dump(repo, changed):
    L = _imp("lint_def_existence")
    baseline = os.path.join(repo, os.path.relpath(L.BASELINE, L.REPO))
    return ["%s: %s" % (rel, why) for rel, why in L.lint(repo, baseline, only=changed)]


LINTS = (
    Lint("bare cuts", [R + "bare_cuts_lint.py"], [R + "bare_cuts_lint.py"], bare_cuts,
         "declare a display cut (`# cut-ok: <why>`) or store the text whole with fulltext.fit"),
    Lint("time budget", [U + "time_budget_lint.py"],
         [U + "time_budget_lint.py", U + "time_budget.py", U + "time_budgets.json", U + "pipeline_tests.d/pipeline_files/"],
         time_budget, "use time_budget.CALL_S, or tag the number `# budget: danger=...; evidence=...; longest=<N>s "
                      "(<record>)` at 10 times its longest run or more, or guard on progress (progress_guard.py)"),
    Lint("call deadline", [U + "call_deadline_lint.py"],
         [U + "call_deadline_lint.py", U + "call_deadline_allowlist.json"], call_deadline,
         "pass timeout= to the subprocess call"),
    Lint("failure counter", [U + "failure_counter_lint.py"],
         [U + "failure_counter_lint.py", U + "failure_counter_list.json", U + "pipeline_tests.d/pipeline_files/"],
         failure_counter, "ask failure_class (src/RimMandrake/rimflow/failure_class.py) which outcomes count, or list the "
                          "counter with its reason in src/RimMandrake/Utils/failure_counter_list.json"),
    # a census lint (its row reads src/*.py): judged on the changed files here, it is never deferred by the door's budget
    # (the door of 86338f6e63 deferred its whole-tree row with 57 others; it went red on main)
    Lint("def dump", [U + "lint_def_existence.py"], [U + "lint_def_existence.py", U + "lint_def_existence.baseline.json"],
         def_dump, "ask 'is this def in the game' through game_defs.in_game(<Type>, <defName>) (import game_defs); a file "
                   "that reads only the dump's fields goes in src/RimMandrake/Utils/lint_def_existence.baseline.json"),
    # a whole-tree parse of every tracked script took 27 s at the door (796b998b42); the change's own files take under 1 s
    Lint("trap", [U + "trap_lint.py"], [U + "trap_lint.py", U + "trap_lint_baseline.json"], trap,
         "follow the rule's route named on the line, or allow the line on purpose with a `# trap-ok: <why>` comment"),
    # whole-tree audits whose rows read every proof or every test (28 s and 17 s a door, 2026-12-14..20): the door reads
    # the change's own files here; the row runs when the check itself changes, and in the nightly. rows=[]: no row is
    # judged out by them, their rows are selected by their own inputs only
    Lint("restore", [], [U + "proof_restore_check.py", U + "modcheck/suite.py"], restore,
         "put each settings or def write back to the PRIOR value on every exit path (a try whose finally writes it "
         "back); a reviewed exception carries `restore-check: ok <why>`", [U + "selftest_proof_restore_check.py"],
         ("src/*.py", "src/*.cs")),
    Lint("live settings", [], [U + "selftest_tests_read_no_live_settings.py"], live_settings,
         "give the test a named settings fixture or its own control database", [U + "selftest_tests_read_no_live_settings.py"],
         ("src/*selftest*.py", "src/*_accept.py", "infrastructure/*selftest*.py", "infrastructure/*_accept.py",
          "design/*selftest*.py", "design/*_accept.py")),
    Lint("retired era", [], [R + "selftest_retired_era_gone.py", R + "era_text.py",
                             "design/RimMandrake/retired_eras_index_2026-11-18.md"], retired_era,
         "delete the remnant (git is the archive) and add its Removed row to the index, or say on the line that the "
         "thing is retired", [R + "selftest_retired_era_gone.py"], ("*",)),
    Lint("retired word", [], [R + "selftest_retired_word_gone.py", R + "era_text.py"], retired_word,
         "rename it for the pipeline that uses it, or delete it; a reader of old records gets an ALLOW row with its reason",
         [R + "selftest_retired_word_gone.py"], ("*",)),
    Lint("one path seam", [], [U + "selftest_one_path_seam.py"], one_path_seam,
         "import the path from game_paths (LOCALLOW, PLAYER_LOG, MODS_CONFIG, DEF_DUMP)", [U + "selftest_one_path_seam.py"],
         ("*.py",)),
    Lint("biome twins", [], [U + "selftest_biome_twins_retired.py", "design/Jawa/worldbuilding/twin_save_scan_2026-11-06.json"],
         biome_twins, "drop the twin name from src/, or list the tool in TOOLS with why it reads the record",
         [U + "selftest_biome_twins_retired.py"], ("src/*.xml", "src/*.cs", "src/*.py")),
    # the effort and title scans of every launch (two pipeline tests of 12 s and 9 s on each Python publish, 0 reds in
    # 692 doors 2026-12-14..20): the change's own launches here; the row reads the tree when the reader or a module the
    # launches call into changes, and in the nightly
    Lint("launches", [], [U + "launch_permissions.py"], launches,
         "add EF.effort_args(model) and JT.title_args(\"<Intention>\", <detail>) to the launch named "
         "(design/specs/2026-11-25-effort-ladder/boundary.md, design/specs/2026-12-04-job-titles/boundary.md)",
         [U + "launch_permissions.py"], ("*",)),
    # every tracked .py compiled at each Python publish (5.3 s at 661 doors 2026-12-14..20, never red): the change's own
    # .py files here; the row reads the tree when the check changes, and in the nightly
    Lint("source escapes", [], [U + "selftest_source_escapes.py"], source_escapes,
         "write the backslash as a raw string (r\"...\") or double it, or repair the syntax the compiler names",
         [U + "selftest_source_escapes.py"], ("*.py",)),
    # two censuses of the programs that start a unit or a run (selftests of 40 s and 35 s): the door deferred them, and a
    # new start call went red on main again and again (tip_red-20261224052216); the changed files are read here
    Lint("call sites", [], [], call_sites,
         "start the unit through control.launch_unit, or name the file in control.NOT_PIPELINE (or the function in "
         "control.BOOKKEEPING) with its reason (src/RimMandrake/rimflow/control.py)", [R + "selftest_control.py"],
         ("src/RimMandrake/*.py",)),
    Lint("work starters", [], [R + "work_starters.py"], work_starts,
         "name it in STARTERS or NOT_STARTERS of src/RimMandrake/rimflow/work_starters.py",
         [R + "selftest_work_starters_census.py"], (R + "*.py", U + "*.py")),
    Lint("boundary check", [U + "boundary_check.py"],
         [U + "boundary_check.py", U + "shared_lists.py", U + "boundary_pages.d/"], boundary,
         "give each promise a test of its name that main() runs, or mark it `(PLANNED: <ITEM>)`"),
)


def owed_whole(lint, changed):
    return any(p == o or (o.endswith("/") and p.startswith(o)) for p in changed for o in lint.own)


def judge(repo, changed):
    """-> {"red": [line], "whole": [(lint, row)], "judged": [(lint, row)], "unread": [line]} for the changed paths."""
    changed = sorted(dict.fromkeys(p for p in changed if p))
    res = {"red": [], "whole": [], "judged": [], "unread": []}
    for lint in LINTS:
        if owed_whole(lint, changed):
            res["whole"] += [(lint.name, row) for row in lint.whole]
            continue
        try:
            faults = lint.judge(repo, changed)
        except OweWhole as e:
            res["whole"] += [(lint.name, row) for row in lint.whole]
            print("%s: owes its whole-tree row (%s)" % (lint.name, e))
            continue
        except (ImportError, OSError, SyntaxError, ValueError, KeyError, AttributeError) as e:
            res["unread"].append("%s: COULD NOT LOOK (%s: %s)" % (lint.name, type(e).__name__, e))
            # a lint whose row is selected only by its own files: the door reads that row whole instead of nothing
            res["whole"] += [(lint.name, row) for row in lint.whole if row not in lint.rows]
            continue
        res["red"] += ["REPAIR: %s: %s. Fix: %s" % (lint.name, f.rstrip("."), lint.fix) for f in faults]
        if not faults:
            res["judged"] += [(lint.name, row) for row in lint.rows]
    return res


def main(argv):
    if argv[:1] == ["--files-from"] and len(argv) == 2:
        with open(argv[1], encoding="utf-8") as f:
            changed = [x.strip() for x in f if x.strip()]
    elif argv[:1] == ["--files"]:
        changed = argv[1:]
    else:
        print(__doc__)
        return 2
    res = judge(REPO, changed)
    for line in res["red"]:
        print(line)
    for name, row in res["whole"]:
        print("WHOLE: %s %s" % (name, row))
    for name, row in res["judged"]:
        print("JUDGED: %s %s" % (name, row))
    for line in res["unread"]:
        print("UNREAD: " + line)
    print("RESULT: %s" % ("RED %d" % len(res["red"]) if res["red"] else "GREEN"))
    return 1 if res["red"] else 2 if res["unread"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
