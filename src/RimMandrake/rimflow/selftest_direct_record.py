#!/usr/bin/env python3
"""selftest_direct_record.py - what a direct commit still owes (direct_record.py; design/specs/2026-12-05-direct-record/
boundary.md, part C).

Owner 2026-12-05: "Known work is done directly; the pipeline is for what must be found out." A direct commit is not
refused for form; the check prints what it still owes (open tickets that name its files, the mod's version, test rows
and rerun, the boundary pages of pipeline code, the fresh read a code change owes), and a part it could not read is
printed COULD NOT LOOK, never nothing owed.

Each t_ function is one promise, by name. Offline: a throwaway git repo built here; the ledger, prose, test rows,
rerun relation and fresh-read records are handed in. Seen failing on the base (no direct_record.py, no
publish.direct_after).
"""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(HERE, "..", "Utils")
for _p in (HERE, UTILS):
    if _p not in sys.path:
        sys.path.insert(0, _p)
sys.dont_write_bytecode = True
os.environ["RM_UNDER_SELFTEST"] = "1"

FAILS, CASES = [], [0]


def chk(cond_fn, what):
    CASES[0] += 1
    try:
        cond = cond_fn()
    except Exception as e:  # noqa: BLE001
        cond, what = False, "%s (raised %s: %s)" % (what, type(e).__name__, e)
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def git(root, *a):
    return subprocess.run(("git",) + a, cwd=root, capture_output=True, text=True, check=True).stdout.strip()


def write(root, rel, text):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w") as f:
        f.write(text)


def commit(root, msg, files):
    for rel, text in files.items():
        write(root, rel, text)
    git(root, "add", *files)
    git(root, "commit", "-q", "-m", msg)
    return git(root, "rev-parse", "HEAD")


def toy():
    root = tempfile.mkdtemp(prefix="direct_record_")
    git(root, "init", "-q")
    git(root, "config", "user.email", "t@t")
    git(root, "config", "user.name", "t")
    c = {}
    c["base"] = commit(root, "base", {
        "design/concepts/Toy/version/VERSION.json": json.dumps({"version": "0.2.0", "state": "passed: walked"}),
        "design/concepts/Lock/version/VERSION.json": json.dumps({"version": "0.1.0", "state": "locked"}),
        "design/concepts/Pass/version/VERSION.json": json.dumps({"version": "0.3.0", "state": "passed"}),
        "src/RimMandrake/Pass/Source/P.cs": "p\n",
        "design/concepts/Toy/vision.md": "toy\n",
        "src/RimMandrake/Toy/Source/A.cs": "a\n",
        "src/RimMandrake/Toy/Assemblies/Toy.dll": "dll\n",
        "src/RimMandrake/Lock/Source/B.cs": "b\n",
        "src/RimMandrake/rimflow/foo.py": "x = 1\n",
        "src/RimMandrake/rimflow/model.py": "m = 1\n",
        "src/RimMandrake/Utils/model.py": "m = 2\n",
        "src/RimMandrake/rimflow/bar.py": "b = 1\n",
        "docs/readme.md": "read me\n",
        "design/specs/2099-01-01-toy/boundary.md": "# Toy\n\nCode: `src/RimMandrake/rimflow/foo.py`.\n",
    })
    c["foo"] = commit(root, "foo: one more\n\nDirect: the pipeline did not find foo's off-by-one",
                      {"src/RimMandrake/rimflow/foo.py": "x = 2\n"})
    c["toy_fix"] = commit(root, "toy fix", {"src/RimMandrake/Toy/Source/A.cs": "a2\n",
                                            "src/RimMandrake/Toy/Assemblies/Toy.dll": "dll2\n"})
    c["toy_patch"] = commit(root, "toy fix with its patch version", {
        "src/RimMandrake/Toy/Source/A.cs": "a3\n",
        "design/concepts/Toy/version/VERSION.json": json.dumps({"version": "0.2.1", "state": "passed: walked"})})
    c["lock_fix"] = commit(root, "lock fix\n\nDirect: B was wrong", {"src/RimMandrake/Lock/Source/B.cs": "b2\n"})
    c["doc"] = commit(root, "doc", {"docs/readme.md": "read me 2\n"})
    c["model"] = commit(root, "rimflow model", {"src/RimMandrake/rimflow/model.py": "m = 3\n"})
    c["bar"] = commit(root, "bar", {"src/RimMandrake/rimflow/bar.py": "b = 2\n"})
    c["pass_fix"] = commit(root, "pass fix", {"src/RimMandrake/Pass/Source/P.cs": "p2\n"})
    c["toy_design"] = commit(root, "toy design", {"design/concepts/Toy/vision.md": "toy 2\n"})
    return root, c


def item(state, title=""):
    return types.SimpleNamespace(state=state, title=title)


NO_READ = {"read_owed": lambda root, sha: (sha, []), "events": [], "items": {}, "prose": lambda iid: ("", None),
           "page_state": lambda mod: ("CLEAN", "bars green 3 of 3"), "rerun": lambda mod: []}


def run(root, args, **over):
    import direct_record as DR
    kw = dict(NO_READ, **over)
    return DR.check(root, args, **kw)


def part(lines, name):
    """-> the status a part printed."""
    for ln in lines:
        s = ln.strip()
        if s.startswith(name + ": "):
            return s[len(name) + 2:]
    return None


def text(lines):
    return "\n".join(lines)


# ---- arguments: form is repaired, never refused --------------------------------------------------------------------
def t_short_shas_commas_head_and_ranges_are_read(root, c):
    rc, out = run(root, ["%s,%s" % (c["doc"][:8], "HEAD")])
    chk(lambda: c["doc"][:11] in out[0] and git(root, "rev-parse", "HEAD")[:11] in out[0],
        "a short sha and HEAD, comma-joined, are both read: %r" % out[0])
    rc, out = run(root, ["%s..%s" % (c["toy_patch"], c["doc"])])
    chk(lambda: out[0].split()[3:] == [c["lock_fix"][:11], c["doc"][:11]],
        "a range a..b is read oldest first, without a: %r" % out[0])


def t_a_word_that_is_not_a_commit_is_printed_and_the_rest_are_checked(root, c):
    rc, out = run(root, ["nosuchref", c["doc"]])
    chk(lambda: rc == 2 and "'nosuchref' is not a commit here (COULD NOT LOOK)" in text(out)
        and part(out, "changed") == "NOTHING OWED" and "docs/readme.md" in text(out),
        "an unknown word prints COULD NOT LOOK (exit 2) and the real sha is still checked: rc %s" % rc)
    rc, out = run(root, [])
    chk(lambda: rc == 2 and "no commit named" in text(out), "no sha at all is COULD NOT LOOK, exit 2: rc %s" % rc)


def t_a_doc_change_owes_nothing_and_exits_0(root, c):
    rc, out = run(root, [c["doc"]])
    chk(lambda: rc == 0 and [part(out, p) for p in ("changed", "tickets", "mods", "pipeline")] == ["NOTHING OWED"] * 4,
        "a commit that changes one doc, named by no ticket, owes nothing: rc %s, %r" % (rc, out))


# ---- tickets --------------------------------------------------------------------------------------------------------
def t_an_open_ticket_naming_a_changed_file_is_owed(root, c):
    items = {"OPEN_BY_PROSE": item("doing"), "OPEN_BY_NOTE": item("ready"), "OPEN_BY_TITLE": item("ready",
             "fix rimflow/foo.py rounding"), "DONE_ONE": item("done"), "DROPPED_ONE": item("dropped"),
             "OTHER": item("doing")}
    prose = {"OPEN_BY_PROSE": "the bug is in src/RimMandrake/rimflow/foo.py line 3", "DONE_ONE": "rimflow/foo.py",
             "DROPPED_ONE": "foo.py", "OTHER": "rimflow/foobar.py and foo.pyc"}
    events = [{"id": "OPEN_BY_NOTE", "event": "note", "text": "see foo.py"}]
    rc, out = run(root, [c["foo"]], items=items, events=events, prose=lambda i: (prose.get(i, ""), None))
    t = text(out)
    chk(lambda: rc == 1 and part(out, "tickets") == "OWED", "the tickets part is OWED, exit 1: rc %s" % rc)
    for iid in ("OPEN_BY_PROSE", "OPEN_BY_NOTE", "OPEN_BY_TITLE"):
        chk(lambda iid=iid: (iid + " names src/RimMandrake/rimflow/foo.py") in t,
            "%s (the repo path, the path under src/RimMandrake/, the unique bare name) is named" % iid)
    for iid in ("DONE_ONE", "DROPPED_ONE", "OTHER"):
        chk(lambda iid=iid: iid not in t, "%s (terminal, or a longer name) is not named" % iid)


def t_a_shared_bare_name_does_not_match(root, c):
    items = {"SAYS_MODEL": item("doing")}
    rc, out = run(root, [c["model"]], items=items, prose=lambda i: ("model.py is slow", None))
    chk(lambda: part(out, "tickets") == "NOTHING OWED",
        "model.py is two tracked files, so a ticket saying only model.py names neither: %r" % part(out, "tickets"))
    rc, out = run(root, [c["model"]], items=items, prose=lambda i: ("rimflow/model.py is slow", None))
    chk(lambda: part(out, "tickets") == "OWED", "rimflow/model.py names it: %r" % part(out, "tickets"))


def t_a_built_file_does_not_match_alone(root, c):
    items = {"SAYS_DLL": item("doing"), "SAYS_SOURCE": item("doing")}
    prose = {"SAYS_DLL": "src/RimMandrake/Toy/Assemblies/Toy.dll", "SAYS_SOURCE": "Toy/Source/A.cs"}
    rc, out = run(root, [c["toy_fix"]], items=items, prose=lambda i: (prose[i], None))
    chk(lambda: "SAYS_SOURCE" in text(out) and "SAYS_DLL" not in text(out),
        "a ticket naming only the dll is not matched; one naming the source is")


def t_unreadable_prose_or_ledger_is_could_not_look(root, c):
    items = {"BLIND_ONE": item("doing")}
    rc, out = run(root, [c["doc"]], items=items, prose=lambda i: (None, "permission denied"))
    chk(lambda: rc == 2 and part(out, "tickets") == "COULD NOT LOOK" and "BLIND_ONE (permission denied)" in text(out),
        "a ticket whose prose cannot be read makes the part COULD NOT LOOK, exit 2: rc %s" % rc)
    import model as LM
    real = LM.read

    def broken(path=None):
        raise OSError("shard torn")
    LM.read = broken
    try:
        rc, out = run(root, [c["doc"]], events=None, items=None)
    finally:
        LM.read = real
    chk(lambda: rc == 2 and part(out, "tickets") == "COULD NOT LOOK" and "shard torn" in text(out),
        "a ledger that cannot be read is COULD NOT LOOK, never no ticket: rc %s" % rc)


# ---- mods -----------------------------------------------------------------------------------------------------------
def t_a_fix_on_a_passed_version_owes_its_patch_version(root, c):
    rc, out = run(root, [c["pass_fix"]])
    t = text(out)
    chk(lambda: rc == 1 and part(out, "mods") == "OWED" and "Pass 0.3.0 passed" in t and "version 0.3.1 is owed" in t,
        "a shipping change to a passed version, VERSION.json unchanged since, owes 0.3.1: rc %s %r" % (rc, out[-8:]))
    rc, out = run(root, [c["toy_patch"]])
    chk(lambda: rc == 0 and "a fix on a passed version" not in text(out) and "Toy 0.2.1 passed" in text(out),
        "the same fix that changes VERSION.json owes no patch: rc %s %r" % (rc, out[-8:]))
    rc, out = run(root, [c["toy_fix"]])
    chk(lambda: rc == 0 and "a fix on a passed version" not in text(out),
        "a fix whose patch version a later commit made owes no patch any more: rc %s %r" % (rc, out[-8:]))
    rc, out = run(root, [c["toy_design"]])
    chk(lambda: rc == 0 and "a fix on a passed version" not in text(out) and "(0 shipping)" in text(out),
        "a design-only change to a passed mod owes no patch: rc %s %r" % (rc, out[-8:]))


def t_a_range_with_a_later_fix_on_a_passed_version_owes_a_patch():
    root, c = toy()
    version = "design/concepts/Lock/version/VERSION.json"
    source = "src/RimMandrake/Lock/Source/B.cs"
    commit(root, "Fix Lock while locked", {source: "b3\n"})
    commit(root, "Lock passes", {version: json.dumps({"version": "0.1.0", "state": "passed"})})
    fix = commit(root, "Fix Lock after it passed", {source: "b4\n"})
    rc, out = run(root, [c["toy_design"] + ".." + fix])
    chk(lambda: rc == 1 and part(out, "mods") == "OWED" and "version 0.1.1 is owed" in text(out),
        "a range that first fixes Lock while locked still owes 0.1.1 for its later fix: rc %s" % rc)


def t_a_locked_version_owes_no_patch_and_shows_its_rows(root, c):
    rc, out = run(root, [c["lock_fix"]])
    t = text(out)
    chk(lambda: rc == 0 and "Lock 0.1.0 locked" in t and "a fix on a passed version" not in t
        and "test rows: CLEAN" in t
        and "no in-game check runs again" in t,
        "a locked version: no patch owed, its rows and rerun shown: rc %s %r" % (rc, out[-8:]))
    rc, out = run(root, [c["lock_fix"]], page_state=lambda m: ("DIRTY", "bar b1 is red"),
                  rerun=lambda m: ["sc_b (its last row is FAIL)"])
    chk(lambda: rc == 1 and part(out, "mods") == "OWED" and "bar b1 is red" in text(out)
        and "runs 1 in-game checks again: sc_b (its last row is FAIL)" in text(out),
        "a DIRTY row and an in-game check to rerun are OWED: rc %s" % rc)


def t_unreadable_rows_or_rerun_are_could_not_look(root, c):
    rc, out = run(root, [c["lock_fix"]], page_state=lambda m: ("UNREADABLE", "the in-game runs cannot be read"))
    chk(lambda: rc == 2 and part(out, "mods") == "COULD NOT LOOK", "UNREADABLE rows are COULD NOT LOOK: rc %s" % rc)

    def blind(m):
        raise FileNotFoundError("scene_runs.jsonl")
    rc, out = run(root, [c["lock_fix"]], rerun=blind)
    chk(lambda: rc == 2 and part(out, "mods") == "COULD NOT LOOK" and "rerun: COULD NOT LOOK" in text(out),
        "a rerun relation that cannot be read is COULD NOT LOOK, never nothing to rerun: rc %s" % rc)


# ---- pipeline -------------------------------------------------------------------------------------------------------
def t_pipeline_code_names_its_page_or_no_page(root, c):
    rc, out = run(root, [c["foo"]])
    chk(lambda: rc == 0 and "src/RimMandrake/rimflow/foo.py: on design/specs/2099-01-01-toy/boundary.md" in text(out)
        and "code_review_status.py check src/RimMandrake/rimflow/foo.py" in text(out),
        "a file a page names prints its page and the check command: rc %s" % rc)
    rc, out = run(root, [c["bar"]])
    chk(lambda: rc == 1 and "src/RimMandrake/rimflow/bar.py: NO PAGE" in text(out),
        "a pipeline file no page names is NO PAGE, owed: rc %s" % rc)


def t_a_code_change_owes_its_fresh_read(root, c):
    rc, out = run(root, [c["foo"]], read_owed=lambda r, s: (s, ["src/RimMandrake/rimflow/foo.py"]))
    chk(lambda: rc == 1 and "fresh_reader.py read --fix %s src/RimMandrake/rimflow/foo.py" % c["foo"][:12] in text(out),
        "an unread code file owes its fresh read, with the command: rc %s" % rc)
    import direct_line as DL

    def blind(r, s):
        raise DL.CouldNotLook("%s is not on origin/main" % s[:11])
    rc, out = run(root, [c["doc"]], read_owed=blind)
    chk(lambda: rc == 2 and part(out, "pipeline") == "COULD NOT LOOK" and "is not on origin/main" in text(out),
        "a read record that cannot be read is COULD NOT LOOK: rc %s" % rc)


# ---- publish --------------------------------------------------------------------------------------------------------
def t_landed_direct_takes_only_trailer_commits(_root, _c):
    import direct_record as DR
    root, c = toy()
    body_only = commit(root, "Body example\n\nDirect: an example\n\nThis line is prose.",
                       {"docs/readme.md": "body example\n"})
    got = DR.landed_direct(root, c["base"], body_only)
    chk(lambda: got == [c["foo"], c["lock_fix"]], "the landed commits with a Direct: trailer, oldest first: %r" % got)


def t_publish_prints_the_direct_record_and_never_fails(root, c):
    import publish as P
    import direct_record as DR
    seen, real = [], DR.check

    def fake(top, shas, **k):
        seen.append(list(shas))
        return 1, ["DIRECT RECORD of fake", "  tickets: OWED"]
    DR.check = fake
    P.PROSE_RANGE[:] = [c["base"], c["toy_design"], c["toy_design"]]
    try:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            P.direct_after(root)
    finally:
        DR.check = real
    chk(lambda: seen == [[c["foo"], c["lock_fix"]]] and "tickets: OWED" in buf.getvalue(),
        "direct_after checks the two direct commits of the landing and prints the record: %r" % seen)
    P.PROSE_RANGE[:] = [c["doc"], c["toy_design"], c["toy_design"]]
    seen[:] = []
    DR.check = fake
    try:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            P.direct_after(root)
    finally:
        DR.check = real
    chk(lambda: seen == [] and buf.getvalue() == "", "a landing with no direct commit prints nothing")
    P.PROSE_RANGE[:] = [c["base"], c["toy_design"], c["toy_design"]]

    def boom(top, shas, **k):
        raise RuntimeError("planted")
    DR.check = boom
    try:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            r = P.direct_after(root)
    finally:
        DR.check = real
        P.PROSE_RANGE[:] = []
    chk(lambda: r is None and "DIRECT RECORD: COULD NOT LOOK" in buf.getvalue() and "planted" in buf.getvalue()
        and "direct_record.py check" in buf.getvalue(),
        "a check that breaks prints COULD NOT LOOK with the command, and raises nothing")
    # another writer's direct commit landed between this run's base and its landing: the run's commit was replayed on top
    root2, c2 = toy()
    git(root2, "checkout", "-q", "-b", "other", c2["doc"])
    theirs = commit(root2, "their fix\n\nDirect: another writer's", {"src/RimMandrake/rimflow/bar.py": "b = 3\n"})
    git(root2, "checkout", "-q", "-b", "mine", c2["doc"])
    mine = commit(root2, "my fix\n\nDirect: this run's", {"src/RimMandrake/rimflow/foo.py": "x = 3\n"})
    git(root2, "checkout", "-q", "other")
    git(root2, "cherry-pick", mine)
    landed = git(root2, "rev-parse", "HEAD")
    P.PROSE_RANGE[:] = [c2["doc"], mine, landed]
    seen[:] = []
    DR.check = fake
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            P.direct_after(root2)
    finally:
        DR.check = real
    chk(lambda: theirs != landed and seen == [[landed]],
        "a replayed landing prints the record of this run's commit only, never another writer's: %r" % seen)
    src = open(os.path.join(UTILS, "publish.py")).read()
    chk(lambda: "prose_after(toplevel())\n            direct_after(toplevel())" in src,
        "publish.main runs direct_after right after prose_after, on a landing")


# ---- D: the count of direct fixes, and the 14-day table of closed Workshop tickets ---------------------------------
TOY_MODS = {"Toy", "Lock", "Pass"}


def t_a_path_maps_to_its_mod_or_pipeline_component(root, c):
    import direct_record as DR
    for path, want in (("src/RimMandrake/Toy/Source/A.cs", "mod Toy"), ("design/concepts/Lock/x.md", "mod Lock"),
                       ("src/RimMandrake/rimflow/model.py", "src/RimMandrake/rimflow"),
                       ("src/RimMandrake/Utils/art/a.py", "src/RimMandrake/Utils"),
                       ("infrastructure/agents/CHARTER.md", "infrastructure/agents"), ("CLAUDE.md", "CLAUDE.md")):
        got = DR.component_of(path, TOY_MODS)
        chk(lambda: got == want, "%s counts under %r: %r" % (path, want, got))


def t_count_takes_trailer_commits_and_closed_direct_lines_once_each(root, c):
    import direct_record as DR
    items = {"DIRECT_TOY": types.SimpleNamespace(state="done", kind="direct", direct={"mark": "mine"},
                                                 closed_sha=c["toy_fix"], title="toy A off by one"),
             "DIRECT_LOCK": types.SimpleNamespace(state="done", kind="direct", direct={"mark": "mine"},
                                                  closed_sha=c["lock_fix"], title="lock B"),
             "TICKET": types.SimpleNamespace(state="done", kind="fix", direct=None, closed_sha=c["model"], title="m")}
    rc, lines = DR.count(root, "2000-01-01", "2099-01-01", items=items, mods=TOY_MODS)
    t = text(lines)
    chk(lambda: "3 direct commits" in t,
        "foo and lock_fix by trailer, toy_fix by its closed direct line, lock_fix once")
    chk(lambda: any(ln.split() == ["mod", "Toy", "1"] for ln in lines)
        and any(ln.split() == ["mod", "Lock", "1"] for ln in lines)
        and any(ln.split() == ["src/RimMandrake/rimflow", "1"] for ln in lines),
        "one commit each for mod Toy, mod Lock and src/RimMandrake/rimflow")
    chk(lambda: "foo's off-by-one" in t and "B was wrong" in t and "toy A off by one" in t,
        "each counted commit says what the pipeline did not find (trailer, else the line's title)")
    chk(lambda: "rimflow model" not in t and c["model"][:10] not in t, "a ticket's close is not a direct commit")
    rc2, lines2 = DR.count(root, "2098-01-01", "2099-01-01", items=items, mods=TOY_MODS)
    chk(lambda: "0 direct commits" in text(lines2) and rc2 == 0, "a range with no direct commit counts 0")
    gone = dict(items, DIRECT_GONE=types.SimpleNamespace(state="done", kind="direct", direct={}, closed_sha="f" * 40,
                                                         title="gone"))
    rc3, lines3 = DR.count(root, "2000-01-01", "2099-01-01", items=gone, mods=TOY_MODS)
    chk(lambda: rc3 == 2 and "COULD NOT LOOK" in text(lines3) and "DIRECT_GONE" in text(lines3),
        "a direct line closed on a sha this clone cannot read is COULD NOT LOOK, never left out quietly")


def _ev(iid, event, ts, **k):
    return dict(id=iid, event=event, ts=ts, **k)


def _rec(item, at, status="finished", why="", **k):
    return dict(unit="u-%s-%d" % (item, at), item=item, at=at, status=status,
                continue_plan={"act": "none", "why": why} if why else None, **k)


def table_fixture():
    it = lambda state, kind="fix": types.SimpleNamespace(state=state, kind=kind, title="t", home=None)
    items = {"WS_A": it("done"), "WS_MOD": it("done"), "WS_OLD": it("done"), "WS_DIRECT": it("done", "direct"),
             "WS_BLIND": it("done"), "WS_OPEN": it("ready")}
    events = ([_ev("WS_A", "file", "2026-12-01T00:00:00Z")] + [_ev("WS_A", "note", "2026-12-02T00:00:0%dZ" % i)
                                                                 for i in range(3)]
              + [_ev("WS_A", "close", "2026-12-03T00:00:00Z")]
              + [_ev("WS_MOD", "file", "2026-12-01T00:00:00Z"), _ev("WS_MOD", "close", "2026-12-02T00:00:00Z")]
              + [_ev("WS_OLD", "file", "2026-11-01T00:00:00Z"), _ev("WS_OLD", "close", "2026-11-02T00:00:00Z")]
              + [_ev("WS_DIRECT", "file", "2026-12-04T00:00:00Z"), _ev("WS_DIRECT", "close", "2026-12-04T01:00:00Z")]
              + [_ev("WS_BLIND", "file", "2026-12-01T00:00:00Z"), _ev("WS_BLIND", "close", "2026-12-02T00:00:00Z")]
              + [_ev("WS_OPEN", "file", "2026-12-01T00:00:00Z")])
    records = [_rec("WS_A", 10, status="refused"), _rec("WS_A", 20, why="LEFT OPEN note"),
               _rec("WS_A", 30, why="its next act belongs to list_dispatch, which launched it",
                    cost_usd=39.0, budget_usd=40.0),
               _rec("WS_A", 40), _rec("WS_MOD", 10), _rec("WS_MOD", 20, why="LEFT OPEN note")]
    of = lambda item, modset, prose: {"mod": "Toy" if item is items["WS_MOD"] else None}
    prose = lambda iid: (None, "no such file") if iid == "WS_BLIND" else ("", None)
    return items, events, records, of, prose


def _table(**over):
    import direct_record as DR
    items, events, records, of, prose = table_fixture()
    kw = dict(items=items, events=events, records=records, of=of, prose=prose, modset=TOY_MODS)
    kw.update(over)
    return DR.workshop_table("2026-11-21", "2026-12-05T23:59:59Z", **kw)


def _row(lines, name):
    return next((ln.split() for ln in lines if ln.strip().startswith(name)), None)


def t_the_table_reads_closed_workshop_tickets_in_the_window(root, c):
    rc, lines = _table()
    t = text(lines)
    chk(lambda: _row(lines, "pipeline tickets")[2:3] == ["1"],
        "one pipeline ticket: WS_A (not the mod one, not the old one, not the open one): %r"
        % _row(lines, "pipeline tickets"))
    chk(lambda: _row(lines, "direct lines")[2:3] == ["1"], "one direct line: WS_DIRECT")
    chk(lambda: "1 could not be placed" in t and "WS_BLIND" in t, "a ticket whose prose cannot be read is named and "
        "counted apart, never put in or out quietly")
    chk(lambda: "1 in a mod" in t, "the mod ticket is counted as left out")
    chk(lambda: rc == 2, "a ticket that could not be placed makes the table exit 2")


def t_the_table_counts_events_runs_and_restarts_by_cause(root, c):
    rc, lines = _table()
    a = _row(lines, "pipeline tickets")
    # columns: pipeline tickets | n | events med mean max | runs med mean max | with-restart | restarts
    chk(lambda: a[3:6] == ["5", "5.0", "5"], "WS_A has 5 ledger events: %r" % a)
    chk(lambda: a[6:9] == ["4", "4.0", "4"], "WS_A has 4 runs: %r" % a)
    chk(lambda: a[9:11] == ["1", "3"], "1 ticket ran again, 3 times: %r" % a)
    d = _row(lines, "direct lines")
    chk(lambda: d[3:11] == ["2", "2.0", "2", "0", "0.0", "0", "0", "0"], "the direct line: 2 events, no run: %r" % d)
    t = text(lines)
    for cause in ("the launch was refused or failed", "the run left it open (LEFT OPEN note)",
                  "spend stop (its cost reached 95% of its budget)"):
        chk(lambda: any(cause in ln and ln.split()[-2:] == ["1", "1"] for ln in lines),
            "restart cause %r: 1 ticket, 1 restart" % cause)
    chk(lambda: "WS_MOD" not in t, "the mod ticket's restart is not in the Workshop table")


def t_the_restart_causes_are_read_from_the_record(root, c):
    import direct_record as DR
    for prev, want in ((dict(status="dead"), "the run died"),
                       (dict(status="finished", result="killed: killed by pipe stop --kill (ct_1): x"),
                        "killed by pipe stop --kill"),
                       (dict(status="finished", result="timeout (killed TERM)"), "killed or failed exit (timeout)"),
                       (dict(status="finished", result="killed: exit-code (exited 1)", cost_usd=40.0, budget_usd=40.0),
                        "spend stop (its cost reached 95% of its budget)"),
                       (dict(status="finished", continue_plan={"why": "the run is voided"}), "the run was voided"),
                       (dict(status="finished", continue_plan={"why": "it waits until 2026-11-25 (rimflow wait)"}),
                        "it waited (rimflow wait), then ran again"),
                       (dict(status="finished", continue_plan={"why": "its next act belongs to quiet_scan, which l"}),
                        "relaunched by quiet_scan"),
                       (dict(status="finished"), "ran again; its record names no cause")):
        got = DR.restart_cause(prev)
        chk(lambda: got == want, "cause %r: %r" % (want, got))


def t_unreadable_run_records_are_could_not_look(root, c):
    def boom():
        raise OSError("no folder")
    rc, lines = _table(records=boom)
    chk(lambda: rc == 2 and "COULD NOT LOOK" in text(lines) and _row(lines, "pipeline tickets")[6] == "?",
        "records that cannot be listed print COULD NOT LOOK and '?' runs, never 0: %r"
        % _row(lines, "pipeline tickets"))


def t_the_count_subcommand_is_wired(root, c):
    from unittest.mock import patch

    import direct_record as DR

    count_line = "2 direct commits"
    table_line = "pipeline tickets 1"
    buf = io.StringIO()
    with patch.object(DR, "count", autospec=True, return_value=(0, [count_line])) as m_count, \
         patch.object(DR, "workshop_table", autospec=True, return_value=(0, [table_line])) as m_table, \
         contextlib.redirect_stdout(buf):
        rc = DR.main(["count", "--root", root, "--since", "2026-11-21", "--until", "2026-12-05"])
    out = buf.getvalue()
    chk(lambda: rc == 0 and count_line in out.splitlines() and table_line in out.splitlines(),
        "direct_record.py count prints the direct count and the Workshop table: rc %s, %r" % (rc, out))
    chk(lambda: m_count.call_args.args == (root, "2026-11-21", "2026-12-05T23:59:59Z") and not m_count.call_args.kwargs
        and m_table.call_args.args == ("2026-11-21T00:00:00Z", "2026-12-05T23:59:59Z") and not m_table.call_args.kwargs,
        "direct_record.py count forwards --root, --since and --until: count=%r table=%r"
        % (m_count.call_args, m_table.call_args))
    for rc1, rc2 in ((2, 0), (0, 2)):
        with patch.object(DR, "count", autospec=True, return_value=(rc1, [count_line])), \
             patch.object(DR, "workshop_table", autospec=True, return_value=(rc2, [table_line])), \
             contextlib.redirect_stdout(io.StringIO()):
            rc = DR.main(["count", "--root", root, "--since", "2026-11-21", "--until", "2026-12-05"])
        chk(lambda rc=rc: rc == 2,
            "direct_record.py count preserves COULD NOT LOOK exit 2 from (%d, %d): rc %s" % (rc1, rc2, rc))



def main():
    root, c = toy()
    tests = (
        t_short_shas_commas_head_and_ranges_are_read,
        t_a_word_that_is_not_a_commit_is_printed_and_the_rest_are_checked,
        t_a_doc_change_owes_nothing_and_exits_0,
        t_an_open_ticket_naming_a_changed_file_is_owed,
        t_a_shared_bare_name_does_not_match,
        t_a_built_file_does_not_match_alone,
        t_unreadable_prose_or_ledger_is_could_not_look,
        t_a_fix_on_a_passed_version_owes_its_patch_version,
        t_a_locked_version_owes_no_patch_and_shows_its_rows,
        t_unreadable_rows_or_rerun_are_could_not_look,
        t_pipeline_code_names_its_page_or_no_page,
        t_a_code_change_owes_its_fresh_read,
        t_landed_direct_takes_only_trailer_commits,
        t_publish_prints_the_direct_record_and_never_fails,
        t_a_path_maps_to_its_mod_or_pipeline_component,
        t_count_takes_trailer_commits_and_closed_direct_lines_once_each,
        t_the_table_reads_closed_workshop_tickets_in_the_window,
        t_the_table_counts_events_runs_and_restarts_by_cause,
        t_the_restart_causes_are_read_from_the_record,
        t_unreadable_run_records_are_could_not_look,
        t_the_count_subcommand_is_wired,
    )   # named in main(), so boundary_check.py ties each promise of the page to its test
    for fn in tests:
        fn(root, c)
    t_a_range_with_a_later_fix_on_a_passed_version_owes_a_patch()
    print("%s: %d cases, %d failed" % ("PASS" if not FAILS else "FAIL", CASES[0], len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
