#!/usr/bin/env python3
"""selftest_direct_record.py - what a direct commit still owes (direct_record.py; design/specs/2026-12-05-direct-record/
boundary.md, part C).

Owner 2026-12-05: "Known work is done directly; the pipeline is for what must be found out." A direct commit is not
refused for form; the check prints what it still owes (open tickets that name its files, the boundary pages of pipeline code, the fresh read a code change owes), and a part it could not read is
printed COULD NOT LOOK, never nothing owed.

Each t_ function is one promise, by name. Offline: a throwaway git repo built here; the ledger, prose and fresh-read records are handed in. Seen failing on the base (no direct_record.py, no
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


NO_READ = {"read_owed": lambda root, sha: (sha, []), "events": [], "items": {}, "prose": lambda iid: ("", None)}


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
    git(root, "update-ref", "refs/heads/fixture-doc", c["doc"])
    rc, out = run(root, ["fixture-doc HEAD"])
    chk(lambda: rc == 0 and out[0].split()[3:] == [c["doc"][:11], c["toy_design"][:11]],
        "a named ref and HEAD in one space-separated argument: %r" % out[0])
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
    chk(lambda: rc == 0 and [part(out, p) for p in ("changed", "tickets", "pipeline")] == ["NOTHING OWED"] * 3,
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


def t_the_count_subcommand_is_wired(root, c):
    from unittest.mock import patch

    import direct_record as DR

    count_line = "2 direct commits"
    for want in (0, 2):         # 2: a part could not be looked at
        buf = io.StringIO()
        with patch.object(DR, "count", autospec=True, return_value=(want, [count_line])) as m_count, \
             contextlib.redirect_stdout(buf):
            rc = DR.main(["count", "--root", root, "--since", "2026-11-21", "--until", "2026-12-05"])
        out = buf.getvalue()
        chk(lambda: rc == want and count_line in out.splitlines(),
            "direct_record.py count prints the direct count and keeps its exit %d: rc %s, %r" % (want, rc, out))
        chk(lambda: m_count.call_args.args == (root, "2026-11-21", "2026-12-05T23:59:59Z") and not m_count.call_args.kwargs,
            "direct_record.py count forwards --root, --since and --until: count=%r" % (m_count.call_args,))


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
        t_pipeline_code_names_its_page_or_no_page,
        t_a_code_change_owes_its_fresh_read,
        t_landed_direct_takes_only_trailer_commits,
        t_publish_prints_the_direct_record_and_never_fails,
        t_a_path_maps_to_its_mod_or_pipeline_component,
        t_count_takes_trailer_commits_and_closed_direct_lines_once_each,
        t_the_count_subcommand_is_wired,
    )   # named in main(), so boundary_check.py ties each promise of the page to its test
    for fn in tests:
        fn(root, c)
    print("%s: %d cases, %d failed" % ("PASS" if not FAILS else "FAIL", CASES[0], len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
