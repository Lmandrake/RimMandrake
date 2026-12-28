#!/usr/bin/env python3
"""selftest_job_title: each promise of design/specs/2026-12-04-job-titles/boundary.md
(RIMMANDRAKE_NAME_EVERY_MODEL_JOB_BY_INTENTION_NO_GARBAGE_TITLES). The owner, 2026-12-04: "Jobs should be clearly
labeled with their intention and some clarifying details. No garbage names, ever."

Hermetic for the door (no model is started: the prose reader's subprocess.run is replaced); the tree check reads this
repo as ./publish does.
"""
import contextlib
import io
import os
import re
import subprocess
import sys
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(HERE, "..", "Utils")
sys.path.insert(0, HERE)
sys.path.insert(1, UTILS)
import job_title as JT  # noqa: E402
import launch_permissions as LP  # noqa: E402

BAD = []


def check(name, ok, got=""):
    print("%s %s%s" % ("PASS" if ok else "FAIL", name, "" if ok else "  got: %s" % (str(got)[:600],)))
    if not ok:
        BAD.append(name)


def quiet(f, *a):
    """-> (f's result, what it wrote on stderr)."""
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        r = f(*a)
    return r, err.getvalue()


def t_garbage_titles_fail():
    for t in ("", "   ", "rm-gprose-fa2hzck-82", "3f9a1c2e7b", "rm-detached-bench-52476", "1796390479",
              "2026-12-04T13:19:59Z", "FINDINGS JUDGE 2026-12-04T13:19:59Z", "acct-usage-73ql0rs7", "tmpab12cd34"):
        check("%r fails the rule" % t, bool(JT.faults(t)), JT.faults(t))
    for t in ("Prose check: debug_process.md at the publish door", "DETACHED BENCH RIMMANDRAKE_FIX_X",
              "Coverage judge: Pyrelands round 2", "Account usage reading: the live login"):
        check("%r passes the rule" % t, not JT.faults(t), JT.faults(t))


def t_a_good_title_is_kept():
    got, err = quiet(JT.title, "Prose check", "debug_process.md at the publish door")
    check("a title in words comes back as `<intention>: <detail>`",
          got == "Prose check: debug_process.md at the publish door", got)
    check("a good title writes no note", err == "", err)
    got, _ = quiet(JT.title, "DETACHED BENCH RIMMANDRAKE_FIX_X")
    check("a whole title with no detail is kept as it is", got == "DETACHED BENCH RIMMANDRAKE_FIX_X", got)


def t_a_prompt_begins_with_its_title():
    """The owner, 2026-12-22: "What is the "Your judgment is sealed." job in Gemini?" agy takes no title flag and its
    list shows a conversation by its first line, so the prompt itself begins with the title."""
    import tempfile
    import agy_transport as AT
    body = "Your judgment is sealed. Repair only.\nLine two.\n"
    check("the title is the first line and the prompt follows unchanged",
          JT.titled(body, "Code check, repairs", "a.py") == "Code check, repairs: a.py\n" + body)
    got, _ = quiet(JT.titled, body, "x", "82")
    check("a garbage title is repaired before it leads a prompt", not JT.faults(got.partition("\n")[0])
          and got.endswith("\n" + body), got)
    for paths, want in (([], "no files"), (["src/a.py"], "a.py"), (["src/a.py", "b/c.py"], "a.py and 1 more"),
                        (["src/a.py", "b/c.py", "d.py"], "a.py and 2 more")):
        check("files_detail(%r)" % (paths,), JT.files_detail(paths) == want, JT.files_detail(paths))
    big = "x" * AT.ARG_PROMPT_MAX
    at_limit = ("Code check, repairs: " + "a" * 200)[:200]
    over_limit = at_limit + "z"
    with tempfile.TemporaryDirectory() as tmp:
        kept = AT.prompt_argument(at_limit + "\n" + big, tmp).splitlines()
        check("a spilled prompt with a 200-char first line keeps it as line 1 before the spill instruction",
              len(kept) >= 2 and kept[0] == at_limit and kept[1].startswith("Your whole brief is in one file"),
              kept[:2])
        dropped = AT.prompt_argument(over_limit + "\n" + big, tmp)
        check("a spilled prompt with a 201-char first line omits that line and starts with the spill instruction",
              dropped.startswith("Your whole brief is in one file") and over_limit not in dropped,
              dropped[:240])


def bad_caller():
    return JT.title("rm-gprose", "fa2hzck-82")


def t_a_bad_title_is_repaired_and_the_job_starts():
    got, err = quiet(bad_caller)
    check("a garbage title is repaired to one that passes", not JT.faults(got), got)
    check("the repair names the caller's module and function in words", "Selftest job title" in got
          and "bad caller" in got, got)
    check("the repair keeps the given words", "gprose" in got, got)
    check("one NOTE line on stderr names the caller and the fault", err.count("\n") == 1 and "NOTE:" in err
          and "selftest_job_title.bad_caller" in err and "rm-gprose: fa2hzck-82" in err, err)
    got, err = quiet(JT.title, "Orchard", "Harvest")
    check("a repaired two-word title keeps both supplied words",
          "NOTE:" in err and {"orchard", "harvest"} <= set(got.lower().split()), (got, err))
    for given in ((None, None), ("", ""), ("x", None), ("82", "1796390479")):
        try:
            got, _ = quiet(JT.title, *given)
            ok = isinstance(got, str) and not JT.faults(got)
        except Exception as e:  # noqa: BLE001  the door never raises
            ok, got = False, "%s: %s" % (type(e).__name__, e)
        check("%r: the door returns a passing title and never raises" % (given,), ok, got)
    with patch.object(sys, "stderr", None):
        try:
            JT.title("rm", "1")
            ok = True
        except Exception as e:  # noqa: BLE001
            ok = "%s: %s" % (type(e).__name__, e)
    check("a closed stderr does not stop the job", ok is True, ok)


def t_title_args_are_the_name_flag():
    got, _ = quiet(JT.title_args, "Prose check", "debug_process.md")
    check("title_args is [--name, the title]", got == ["--name", "Prose check: debug_process.md"], got)
    got, err = quiet(JT.title_args, "rm-gprose", "fa2hzck-82")
    check("title_args returns --name and a repaired title for rejected parts",
          len(got) == 2 and got[0] == "--name" and not JT.faults(got[1]), got)
    check("title_args emits the repair note", err.count("\n") == 1 and "NOTE:" in err, err)



def t_folders_are_named_in_words():
    got, _ = quiet(JT.folder_prefix, "Prose check", "design/RimMandrake/debug_process.md")
    check("a folder prefix is lower-case words and hyphens ending in -",
          got.startswith("prose-check-design-rimmandrake-debug-process-md") and re.fullmatch(r"[a-z0-9-]+-", got), got)
    got, _ = quiet(JT.folder_prefix, "Prose check", "analysis" * 10)
    check("a folder prefix holds at most 60 characters including the dash", len(got) <= 60 and got.endswith("-"), got)


def t_the_shell_door():
    door = os.path.join(HERE, "job_title.py")
    r = subprocess.run([sys.executable, door, "name", "Findings judge", "daily findings of 2026-12-04"],
                       capture_output=True, text=True, timeout=60)      # hang guard; one run takes under a second
    check("job_title.py name prints the checked title, exit 0",
          r.returncode == 0 and r.stdout == "Findings judge: daily findings of 2026-12-04\n", (r.returncode, r.stdout))
    r = subprocess.run([sys.executable, door, "name", "FINDINGS JUDGE", "2026-12-04"], capture_output=True, text=True,
                       timeout=60)
    check("a failing title from the shell is repaired, exit 0, with a NOTE",
          r.returncode == 0 and not JT.faults(r.stdout.strip()) and "NOTE:" in r.stderr, (r.returncode, r.stdout, r.stderr))
    r = subprocess.run([sys.executable, door, "check", "rm-gprose-fa2hzck-82"], capture_output=True, text=True, timeout=60)
    check("job_title.py check reads a garbage title as BAD TITLE, exit 1", r.returncode == 1 and "BAD TITLE" in r.stdout,
          (r.returncode, r.stdout))


def pyt(src):
    return [t for _l, t in LP.Py(src, "x.py").title_sites()]


def sht(src):
    return [t for _l, t in LP.shell_title_sites(src)]


Y, N, W = LP.T_YES, LP.T_NO, LP.T_WINDOW


def t_a_start_without_the_door_is_red():
    F = LP.FLAG
    check("a bare start (no --name) is UNTITLED", pyt('run(["claude", "-p", q, "%s"])' % F) == [N],
          pyt('run(["claude", "-p", q, "%s"])' % F))
    check("a start with a literal --name does not go through the door: UNTITLED",
          pyt('run(["claude", "-p", q, "--name", "Prose check: a.md", "%s"])' % F) == [N])
    check("a start that adds the door's title is TITLED",
          pyt('import job_title as JT\nrun(["claude", "-p", q, "%s"] + JT.title_args("Prose check", p))' % F) == [Y]
          and pyt('def f(p):\n cmd = ["claude", "-p", q, "%s"]\n cmd += JT.title_args("Prose check", p)\n run(cmd)' % F)
          == [Y])
    check("a title added on one branch only is UNTITLED",
          pyt('def f(a):\n cmd = ["claude", "-p", q]\n if a:\n  cmd += JT.title_args("Prose check", p)\n run(cmd)') == [N])
    check("a title from a def the argv calls is followed",
          pyt('def tail(n):\n return ["--model", "opus"] + JT.title_args("Coverage judge", n)\n'
              'run(["claude", "-p", q] + tail(u))') == [Y])
    two = ('def f(p):\n if p == "gemini":\n  exe = which("agy")\n  cmd = [exe, "--print", q, "%s"]\n'
           ' elif p == "claude":\n  exe = which("claude")\n  cmd = [exe, "-p", q, "%s"] + JT.title_args("Calibration", p)\n'
           ' run(cmd)') % (F, F)
    check("a name bound to another program before a later claude binding is not a Claude start", pyt(two) == [Y],
          pyt(two))
    check("a /usage reading is a job and is counted; auth and the version are not",
          pyt('run(["claude", "-p", "/usage"])\nrun(["claude", "auth", "status"])\nrun(["claude", "--version"])') == [N])
    check("a seat window (--remote-control) reads WINDOW",
          pyt('run([BOUNDED, "%s", "--name", label, "--remote-control", label])' % F) == [W])
    check("a shell start with no --name, or with a clock-number title, is UNTITLED",
          sht('claude -p "$x" %s\n' % F) == [N] and sht('claude -p "$x" --name "FINDINGS JUDGE $started" %s\n' % F) == [N])
    check("a shell start whose --name comes from job_title.py is TITLED",
          sht('claude -p "$x" --name "$(python3 src/RimMandrake/rimflow/job_title.py name \'Findings judge\' "of $d")" %s\n'
              % F) == [Y])
    check("a command text: a %s title filled from the door is TITLED, a bare one UNTITLED",
          pyt('c = "%%s -p \\"$(cat %%s)\\" --name %%s %s" %% (CLAUDE, b, shlex.quote(JT.title("Test steward", i)))' % F)
          == [Y] and pyt('c = "%%s -p \\"$(cat %%s)\\" %s" %% (CLAUDE, b)' % F) == [N],
          pyt('c = "%%s -p \\"$(cat %%s)\\" --name %%s %s" %% (CLAUDE, b, shlex.quote(JT.title("Test steward", i)))' % F))
    check("a brief's command text with a title in words is TITLED",
          pyt('B = "start it: `claude_bounded.sh -p --model opus --name \\"Designer exam helper: <role> for <Mod>\\" '
              '--dangerously-skip-permissions`"') == [Y])
    check("exit: untitled 1, could not look 3, all good 0",
          (LP.title_code([Y, N]), LP.title_code([Y, LP.BLIND]), LP.title_code([Y, W, LP.EXCEPTION])) == (1, 3, 0))


ROWS = []


def t_every_start_in_this_tree_is_titled():
    import tempfile
    root = tempfile.mkdtemp(prefix="selftest-job-title-tree-")
    planted = "src/RimMandrake/rimflow/planted_start.py"
    os.makedirs(os.path.join(root, os.path.dirname(planted)))
    with open(os.path.join(root, planted), "w", encoding="utf-8") as f:
        f.write('import subprocess\nsubprocess.run(["claude", "-p", "q", "%s"])\n' % LP.FLAG)
    rows = LP.title_scan(root, [planted])
    check("a planted bare start in a tree reads UNTITLED, and the tree's exit is 1",
          [r[2] for r in rows] == [N] and LP.title_code([r[2] for r in rows]) == 1, rows)
    # the tree is read by the style door on each change and by the row `launch_permissions.py launches` (whole when the
    # reader or a FOLLOWED module changes, and in the nightly); here the reader reads the starts the brief named
    known = {"src/RimMandrake/" + x for x in ("Utils/guiding_prose.py", "rimflow/detached_helper.py",
                                             "rimflow/role_launch.py",
                                             "Utils/account_usage.py")}
    if not ROWS:
        ROWS.extend(LP.title_scan(LP.ROOT, sorted(known)))
    bad = ["%s:%s %s %s" % r for r in ROWS if r[2] not in (Y, W, LP.EXCEPTION)]
    check("every Claude start the brief named takes its title from job_title.py (fix: add JT.title_args(\"<Intention>\", "
          "<detail>) to the line named)", not bad, bad)
    seen = {p for p, _l, v, _w in ROWS if v == Y}
    check("the reader sees the starts the brief named (a reader gone blind is red)", known <= seen, known - seen)
    for p in sorted(seen):
        with open(os.path.join(LP.ROOT, p), encoding="utf-8") as f:
            mut = re.sub(r"\btitle_args\(", "other_args(", f.read()).replace("job_title", "jx_ttl").replace(
                "JT.title(", "JT.other(").replace("--name", "--nome")
        vs = [r[4] for r in LP.source_sites(p, mut, LP.wanted(p))]
        check("with the door taken out, %s is red" % p, Y not in vs and N in vs, vs)


def t_the_prose_reader_is_titled():
    import guiding_prose as G
    seen = {}

    def fake_run(argv, **kw):
        seen["argv"], seen["cwd"] = argv, kw.get("cwd")
        return subprocess.CompletedProcess(argv, 0, '{"result": "{\\"faults\\": []}"}', "")
    with patch.object(G.subprocess, "run", fake_run):
        G.ask_model("prompt", about="debug_process.md at the publish door")
    a = seen.get("argv") or []
    name = a[a.index("--name") + 1] if "--name" in a else None
    check("the prose reader's job is titled `Prose check: <file> ...`",
          name == "Prose check: debug_process.md at the publish door", a)
    base = os.path.basename(seen.get("cwd") or "")
    check("its temp folder starts with words, not rm-gprose-", base.startswith("prose-check-debug-process-md")
          and not base.startswith("rm-gprose"), base)
    seen.clear()
    with patch.object(G.subprocess, "run", fake_run):
        G.read_faults("skills/effort-low/SKILL.md", "# T\n\nGive it.\n", G.sentences("# T\n\nGive it.\n"), "", G.ask_model,
                      door="publish")
    a = seen.get("argv") or []
    name = a[a.index("--name") + 1] if "--name" in a else None
    check("the reader's title names the file with its folder and the door",
          name == "Prose check: effort-low/SKILL.md at the publish door", name)


def main():
    for t in (t_garbage_titles_fail, t_a_good_title_is_kept, t_a_prompt_begins_with_its_title, t_a_bad_title_is_repaired_and_the_job_starts,
              t_title_args_are_the_name_flag, t_folders_are_named_in_words, t_the_shell_door,
              t_a_start_without_the_door_is_red, t_every_start_in_this_tree_is_titled, t_the_prose_reader_is_titled):
        try:
            t()
        except Exception as e:  # noqa: BLE001  a test that crashes is red, by name
            check("%s ran" % t.__name__, False, "%s: %s" % (type(e).__name__, e))
    print("%s: %d failed" % ("RED" if BAD else "GREEN", len(BAD)))
    return 1 if BAD else 0


if __name__ == "__main__":
    sys.exit(main())
