#!/usr/bin/env python3
"""selftest_prooflint_at_filing.py: PROOFLINT_WIRE_AT_FILING_NOT_AT_RUN.

The live lane refused 146 rows in 3.5 days on checks that need no game (a criterion cut at 160 chars, `$`/backtick/eval,
his ledger), and a line naming a script the tree lacks can only end UNMEASURED. The checks are asked
where a line is written: `rimflow file` / `implemented` / `close` print them, `rimflow lint --proofs <ID>` exits 1 on
them, `finish` refuses them at the finished sha, and the game phase's preflight refuses them before a slot.
1. proof_scripts(): names the scripts a line runs (`python3 x.py`, `python.exe -u x.py`, `./x.sh`, `--plan x.py`,
   `--plan=x.py`, after `&&`/`;`/`|`), and not a redirect target, an absolute or Windows path, `-c` code or a VAR=.
   PROOFLINT_FIX_ARGS_READ_AS_SCRIPTS: only positions that execute are named (a command's data is not, a quoted `;` ends
   nothing), and `cd` moves the path read or, when it cannot be placed, stops the naming; real bash is the oracle, on a hand
   list (1c) and on lines drawn from a shell grammar (1d; PROOFLINT_FUZZ_LINES and _SEED draw more).
2. missing_scripts(): names only what `has` lacks; None when all are there.
3. lint_lines(): `$`, backtick, eval, brace list, a load, OWNER.jsonl and a missing script each named;
   a literal line with its scripts present is clean; has=None skips the script check.
4. lint_item(): a live clause at the 160-char cap with no prose is named; prose holding the whole line clears it; a
   clause not outstanding, or an L0 one, is not named.
5. preflight(): a missing script is refused (kind "refused") before a slot; a script absent from a lagging books tree
   but present at the built sha is not.
7. cli: prooflint() reads live_proofs/<ID>.txt under a root and names the bad lines; _prooflint_say prints them and
   never raises; `lint --proofs` is a parser option.
8. Sanity: the lane's own refused_proof still refuses the `$` line, so 3 measures the lane's rule, not a copy.

No ledger, clone or game is touched; temp files under TMPDIR.

    python3 src/RimMandrake/rimflow/selftest_prooflint_at_filing.py
"""
import contextlib
import io
import os
import posixpath
import random
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import proof_lint as L         # noqa: E402

FAILS = []
LR = L.live_rules({})
ENV = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")


def ok(cond, what):
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


# 1. proof_scripts
ps = L.proof_scripts
ok(ps("python3 src/a/x.py --k v && python.exe -u src/b/y.py --plan src/c/plan.py > /mnt/d/out.txt")
   == ["src/a/x.py", "src/b/y.py", "src/c/plan.py"], "1 python3, python.exe -u, --plan, past &&")
ok(ps("./src/a/run.sh; FOO=1 python3 src/a/z.py --plan=src/c/p.py | tail -3") == ["src/a/run.sh", "src/a/z.py", "src/c/p.py"],
   "1 ./x.sh, VAR= prefix, --plan=, past ; and |")
ok(ps("python3 /mnt/d/ClaudeWork/x.py < src/in.py > src/out.py") == [], "1 absolute script and redirect targets not named")
ok(ps('python3 -c "import src.a"') == [] and ps("python3 -m pytest") == [], "1 -c and -m name no script")
ok(ps("python.exe D:/x/y.py") == [], "1 a Windows path is another tree's")
ok(ps("python3 'unclosed") == [], "1 an unsplittable line names none")
ok(ps("python3 src/a/x.py && python3 src/a/x.py") == ["src/a/x.py"], "1 each script once")

# 1b. PROOFLINT_FIX_ARGS_READ_AS_SCRIPTS: a command's arguments are its data, not scripts it runs
for line in ("printf tools/deleted.py", "test ! -f src/x.py", "[ -f src/x.py ]", "ls src/a/x.py", "grep -c k src/a/x.py",
             "echo python3 src/a/x.py", "git log -- src/a/x.py", "python3 -c 'pass' src/a/x.py", "python3 -m m src/a/x.py",
             "python3 - src/a/x.py", "bash -ec 'true' src/a/x.sh", "command -v src/a/x.py", "printf --plan src/a/x.py",
             "printf ';' python3 src/a/x.py", "printf 'a\npython3 src/a/x.py'", "true # python3 src/a/x.py",
             "cat <<EOF\npython3 src/a/x.py\nEOF", "true > src/a/x.py", "python3 /abs/run.py src/a/plan.py"):
    ok(ps(line) == [], "1b names nothing: %r -> %r" % (line, ps(line)))
ok(ps("printf tools/deleted.py && python3 src/a/x.py") == ["src/a/x.py"], "1b the item's own line: only the script it runs")
ok(ps("python3 src/a/x.py src/a/data.py --file=src/a/data2.py") == ["src/a/x.py"], "1b a script's data argument is not a script")
# ... and every position that executes is still named, the sanity half: the narrowing must not go blind
for line, want in (("src/a/x.py --k", ["src/a/x.py"]), ("./tools/x.sh", ["tools/x.sh"]), ("bash src/a/x.sh", ["src/a/x.sh"]),
                   ("sh -eu src/a/x.sh", ["src/a/x.sh"]), ("bash -o pipefail src/a/x.sh", ["src/a/x.sh"]),
                   ("source src/a/x.sh", ["src/a/x.sh"]), (". src/a/x.sh", ["src/a/x.sh"]),
                   ("python3 -W ignore src/a/x.py", ["src/a/x.py"]), ("python3 -X utf8 -u src/a/x.py", ["src/a/x.py"]),
                   ("timeout 30 python3 src/a/x.py", ["src/a/x.py"]), ("timeout -k 5 30s python3 src/a/x.py", ["src/a/x.py"]),
                   ("env -u X A=1 python3 src/a/x.py", ["src/a/x.py"]), ("nice -n 5 nohup python3 src/a/x.py", ["src/a/x.py"]),
                   ("if python3 src/a/x.py; then ./src/a/y.sh; fi", ["src/a/x.py", "src/a/y.sh"]),
                   ("! python3 src/a/x.py", ["src/a/x.py"]), ("(python3 src/a/x.py);python3 src/a/y.py", ["src/a/x.py", "src/a/y.py"]),
                   ("true\npython3 src/a/x.py", ["src/a/x.py"]), ("true 2>&1;python3 src/a/x.py 2>/dev/null", ["src/a/x.py"]),
                   ("true # a comment\n'python3' \"src/a/x.py\"", ["src/a/x.py"]), ("python3 tools/../src/a/x.py", ["src/a/x.py"]),
                   ("python3 /abs/run.py --plan src/c/p.py", ["src/c/p.py"]), ("./src/a/x.sh --plan=src/c/p.py", ["src/a/x.sh", "src/c/p.py"])):
    ok(ps(line) == want, "1b still named: %r -> %r" % (line, ps(line)))

# 1c. cd: the path is read where the command runs, or not at all
for line, want in (("cd tools && python3 src/check.py", ["tools/src/check.py"]), 
                    ("cd src && cd a && python3 x.py", ["src/a/x.py"]),
                   ("cd src && python3 ../tools/x.py", ["tools/x.py"]), ("cd src/a && cd .. && python3 b/x.py", ["src/b/x.py"]),
                   ("cd -P src && python3 a/x.py", ["src/a/x.py"]), ("cd src > /dev/null && python3 a/x.py", ["src/a/x.py"]),
                   ("(cd tools && python3 a.py) && python3 src/b.py", ["tools/a.py", "src/b.py"]),
                   ("cd src && cd .. && python3 tools/x.py", ["tools/x.py"]),
                   ("python3 src/x.py && cd /tmp", ["src/x.py"])):
    ok(ps(line) == want, "1c read at its cd: %r -> %r" % (line, ps(line)))
for line in ("cd /mnt/d/other && python3 src/x.py", "cd .. && python3 src/x.py", "cd - && python3 src/x.py", "cd && python3 src/x.py",
             "cd D:/x && python3 src/x.py", "cd tools || python3 src/x.py", "true || cd tools; python3 src/x.py",
             "if true; then cd tools; fi; python3 src/x.py", "pushd tools && python3 src/x.py", "popd; python3 src/x.py",
             "env -C tools python3 src/x.py", "cd a b; python3 src/x.py", "cd /tmp && src/x.py"):
    ok(ps(line) == [], "1c a cd it cannot place names nothing: %r -> %r" % (line, ps(line)))
# A cd the line may not have run, or that is behind another word: the checker's shapes, run for real below.
for line in ("cd src/a; python3 x.py", "cd src\npython3 a/x.py", "cd tools\n\npython3 src/x.py", "true; cd tools; python3 src/x.py",
             "builtin cd tools; python3 src/x.py", "time cd tools; python3 src/x.py", "command -p cd tools; python3 src/x.py",
             "cd nosuch; python3 src/x.py", "cd tools && true; python3 src/x.py",
             "test -d nosuch && cd tools; python3 src/x.py", "false && cd tools\npython3 src/x.py", "true && cd tools; python3 src/x.py",
             "false &&\ncd tools\npython3 src/x.py", "false && { cd tools; }; python3 src/x.py", "{ cd tools; } & python3 src/x.py",
             "cd tools && true || python3 src/x.py", "false && cd tools && true; python3 src/x.py", "eval cd tools; python3 src/x.py",
             "if false; then cd tools; fi\npython3 src/x.py", "cd tools | python3 src/x.py", "true | cd tools; python3 src/x.py",
             "cd tools & python3 src/x.py", "true | { cd tools && python3 src/check.py; }", "true | { cd tools; python3 src/check.py; }",
             "true | if cd tools; then python3 src/check.py; fi", "! cd nosuch && python3 src/x.py", "CDPATH=tools cd src && python3 x.py",
             "f() { cd tools; }; f; python3 src/x.py", "function f { cd tools; }; f; python3 src/x.py", "command -- cd tools; python3 src/x.py",
             "for i in 1 2; do test -d tools || python3 src/x.py; cd tools; done"):
    ok(ps(line) == [], "1c a cd that may not have run names nothing: %r -> %r" % (line, ps(line)))
for line, want in (("command cd tools && python3 src/x.py", ["tools/src/x.py"]),
                   ("command -p cd tools && python3 src/x.py", ["tools/src/x.py"]), ("builtin cd tools && python3 src/x.py", ["tools/src/x.py"]),
                   ("time cd tools && python3 src/x.py", ["tools/src/x.py"]), ("true; cd tools && python3 src/x.py", ["tools/src/x.py"]),
                   ("true && cd tools && python3 src/x.py", ["tools/src/x.py"]), ("true &&\ncd tools && python3 src/x.py", ["tools/src/x.py"]),
                   ("true && (cd tools && python3 src/x.py); python3 src/x.py", ["tools/src/x.py", "src/x.py"]),
                   ("true && (cd tools; python3 src/x.py); python3 src/x.py", ["src/x.py"]),
                   ("env cd tools; python3 src/x.py", ["src/x.py"]), ("timeout 5 cd tools; python3 src/x.py", ["src/x.py"]),
                   ("cd tools && python3 x.py & python3 src/x.py", ["tools/x.py"]),
                   ("cd tools && { true & python3 src/check.py; }", []), ("cd tools && { python3 src/a.py; python3 src/b.py; }", ["tools/src/a.py"]),
                   ("cd tools && (python3 src/a.py; python3 src/b.py)", ["tools/src/a.py", "tools/src/b.py"]),
                   ("(cd tools); python3 src/x.py", ["src/x.py"]), ("true | (cd tools && python3 x.py); python3 src/y.py", ["tools/x.py", "src/y.py"]),
                   ("for i in 1 2; do python3 src/x.py; done", ["src/x.py"]),
                   ("f() { python3 src/x.py; }; cd tools && f", []), ("(cd tools && case a in a) python3 src/x.py;; esac)", []),
                   ("command -v src/x.py && python3 src/x.py", ["src/x.py"]),
                   ("command python3 src/x.py", ["src/x.py"]),):
    ok(ps(line) == want, "1c placed behind its prefix or chain: %r -> %r" % (line, ps(line)))
ok(ps("source src/env.sh; python3 src/x.py") == ["src/env.sh"], "1c a sourced script may cd: only it is named")
got = dict(L.lint_lines(LR, "t", {"A1": "test -d nosuch && cd tools; python3 src/a/x.py"}, {"src/a/x.py"}.__contains__))
ok("A1" not in got, "1c the checker's false refusal is gone: %r" % got)
# Real bash is the oracle: every script a line names is one bash ran, in a tree holding each candidate path.
with tempfile.TemporaryDirectory() as tree:
    for rel in ("src/x.py", "tools/src/x.py", "tools/x.py", "tools/src/check.py"):
        os.makedirs(os.path.dirname(os.path.join(tree, rel)), exist_ok=True)
        with open(os.path.join(tree, rel), "w", encoding="utf-8") as f:
            f.write("print(%r)\n" % rel)
    for line in ("test -d nosuch && cd tools; python3 src/x.py", "false && cd tools\npython3 src/x.py", "true && cd tools; python3 src/x.py",
                 "false && cd tools; python3 src/x.py", "false &&\ncd tools\npython3 src/x.py", "false && { cd tools; }; python3 src/x.py",
                 "false && cd tools && true; python3 src/x.py", "cd tools && false || python3 src/x.py", "false || cd tools; python3 src/x.py",
                 "true || cd tools; python3 src/x.py", "cd nosuch || python3 src/x.py", "cd nosuch && true || python3 src/x.py",
                 "command cd tools && python3 src/x.py", "builtin cd tools; python3 src/x.py", "command -p cd tools; python3 src/x.py",
                 "time cd tools; python3 src/x.py", "env cd tools; python3 src/x.py", "timeout 5 cd tools; python3 src/x.py",
                 "eval cd tools; python3 src/x.py", "cd tools | python3 src/x.py", "cd tools & wait; python3 src/x.py",
                 "cd tools && true & wait; python3 src/x.py", "{ cd tools; } & wait; python3 src/x.py", "{ cd tools; }; python3 src/x.py",
                 "(cd tools); python3 src/x.py", "(false && cd tools; python3 src/x.py); python3 src/x.py",
                 "true && (cd tools; python3 src/x.py); python3 src/x.py", "if true; then cd tools; fi; python3 src/x.py",
                 "cd tools && python3 src/x.py", "cd tools; python3 src/x.py", "cd tools; cd tools; python3 src/x.py", "cd nosuch; python3 src/x.py",
                 "true && cd tools && python3 src/x.py", "true | { cd tools && python3 src/check.py; }",
                 "true | { cd tools; python3 src/check.py; }", "true | if cd tools; then python3 src/check.py; fi",
                 "cd tools && { true & python3 src/check.py; }", "! cd nosuch && python3 src/x.py", "f() { python3 src/check.py; }; cd tools && f",
                 "f() { cd tools; }; f; python3 src/x.py", "function f { cd tools; }; f; python3 src/x.py", "command -- cd tools; python3 src/x.py",
                 "for i in 1 2; do test -d tools || python3 src/x.py; cd tools; done"):
        run = subprocess.run(["bash", "-c", line], cwd=tree, capture_output=True, text=True, timeout=30)
        ran = run.stdout.split()
        named = ps(line)
        ok(ran and set(named) <= set(ran), "1c real bash ran what is named: %r ran=%r named=%r" % (line, ran, named))
for line in ("true | { cd tools && python3 src/check.py; }", "true | { cd tools; python3 src/check.py; }",
             "true | if cd tools; then python3 src/check.py; fi", "cd tools && { true & python3 src/check.py; }"):
    got = dict(L.lint_lines(LR, "t", {"A1": line}, {"tools/src/check.py"}.__contains__))
    ok("A1" not in got, "1c the checker's false refusal in a group is gone: %r %r" % (line, got))


# Lines drawn from a shell grammar, against real bash with a logging python3: a named path is where bash ran that script,
# and a line with no directory change names everything it ran. Hand lists found one shape per attempt; this draws them.
def shape(rnd, depth, counter):
    def script():
        counter[0] += 1
        return "python3 src/s%d.py" % counter[0]

    def atom():
        return rnd.choice([script, script, script, lambda: "true", lambda: "false", lambda: "test -d tools", lambda: "test -d nosuch",
                           lambda: "cd " + rnd.choice(("tools", "lib", "nosuch", "tools/sub", "..", ".", "-", "/tmp")),
                           lambda: rnd.choice(("cd", "command cd", "builtin cd", "time cd", "! cd", "env cd", "timeout 5 cd", "eval cd",
                                               "pushd", "command -- cd")) + " " + rnd.choice(("tools", "lib", "nosuch")),
                           lambda: "popd", lambda: rnd.choice(("env", "time", "command", "timeout 5", "!", "nohup")) + " " + script()])()

    def lst(d):
        parts = [unit(d) for _ in range(rnd.choice((1, 2, 2, 3)))]
        text = parts[0]
        for part in parts[1:]:
            text += rnd.choice((" && ", " && ", " && ", " || ", "; ", "\n", " & ", " | ", " |& ")) + part
        return text

    def unit(d):
        if d <= 0 or rnd.random() < .55:
            return atom()
        form = rnd.choice(("{ %s; }", "{ %s; }", "( %s )", "( %s )", "if %s; then %s; fi", "if %s; then %s; else %s; fi", "while false; do %s; done",
                           "for i in 1 2; do %s; done", "case a in a) %s;; esac", "fN() { %s; }; fN", "function fN { %s; }; fN", "fN() ( %s ); fN", "! { %s; }"))
        counter[0] += 1                   # each function its own name: a nested redefinition of one name would recurse for ever
        return form.replace("fN", "f%d" % counter[0]) % tuple(lst(d - 1) for _ in range(form.count("%s")))
    return lst(depth)


FUZZ_LINES = int(os.environ.get("PROOFLINT_FUZZ_LINES") or 1500)
with tempfile.TemporaryDirectory() as tree:
    os.makedirs(os.path.join(tree, "bin"))
    os.makedirs(os.path.join(tree, "repo/tools/sub/lib"))
    os.makedirs(os.path.join(tree, "repo/lib/tools"))
    shim = os.path.join(tree, "bin/python3")
    with open(shim, "w", encoding="utf-8") as f:
        f.write('#!/bin/sh\nprintf \'%s\\n\' "$PWD/$1" >> "$RAN_LOG"\n')
    os.chmod(shim, 0o755)
    root, rnd, wrong, unnamed, runs = os.path.join(tree, "repo") + "/", random.Random(int(os.environ.get("PROOFLINT_FUZZ_SEED") or 20261106)), [], [], 0
    env = dict(os.environ, PATH=os.path.join(tree, "bin") + os.pathsep + os.environ["PATH"])
    for i in range(FUZZ_LINES):
        line = shape(rnd, 2, [0])
        env["RAN_LOG"] = log = os.path.join(tree, "ran%d.log" % i)    # its own: a straggler job of an earlier line writes to that line's
        open(log, "w").close()
        subprocess.run(["bash", "-c", line + "\nwait"], cwd=root, env=env, capture_output=True, timeout=30)
        with open(log, encoding="utf-8") as f:
            ran = {r[len(root):] if r.startswith(root) else r for r in f.read().split()}
        runs += bool(ran)
        named = ps(line)
        tails = {posixpath.basename(r) for r in ran}
        if any(n not in ran and posixpath.basename(n) in tails for n in named):
            wrong.append((line, sorted(ran), named))
        if not re.search(r"\b(?:cd|pushd|popd|eval)\b|\(\s*\)|\b(?:case|function)\b", line) and not ran <= set(named):
            unnamed.append((line, sorted(ran), named))
ok(not wrong, "1d grammar lines: every named path is where bash ran it: %d wrong of %d, first %r" % (len(wrong), FUZZ_LINES, wrong[:3]))
ok(not unnamed, "1d grammar lines with no cd name all they ran: %d, first %r" % (len(unnamed), unnamed[:3]))
ok(runs > FUZZ_LINES // 3, "1d sanity: the shim saw scripts run on %d of %d lines" % (runs, FUZZ_LINES))
ok(ps("cd tools; x.py") == [], "1c a bare command word is PATH's, not the working directory's")
ok(ps("(cd /tmp && python3 src/a.py); python3 src/b.py") == ["src/b.py"], "1c the unknown directory ends with its subshell")
got = dict(L.lint_lines(LR, "", {"A1": "printf tools/deleted.py && python3 src/a/x.py", "A2": "test ! -f src/gone.py",
                                 "A3": "cd tools && python3 src/a/x.py", "A4": "cd src && python3 a/x.py"}, {"src/a/x.py"}.__contains__))
ok("A1" not in got and "A2" not in got, "1c the item's false refusals are gone: %r" % got)
ok("tools/src/a/x.py" in got.get("A3", ""), "1c the item's wrong-path pass is refused at the path it runs: %r" % got.get("A3"))
ok("A4" not in got, "1c a cd to the script's own directory passes")

# 2. missing_scripts
have = {"src/a/x.py"}
ok(L.missing_scripts("python3 src/a/x.py", have.__contains__) is None, "2 present script: None")
w = L.missing_scripts("python3 src/a/x.py && python3 src/a/gone.py", have.__contains__)
ok(bool(w) and "src/a/gone.py" in w and "src/a/x.py" not in w, "2 names only the missing one: %r" % w)

# 3. lint_lines
lines = {"A1": "python3 src/a/x.py --at $(date)", "A2": "python3 src/a/x.py `whoami`", "A3": "eval python3 src/a/x.py",
         "A4": "python3 src/a/x.py --{a,b}", "A5": "python3 src/RimMandrake/Utils/modcheck/x.py && modcheck run Foo",
         "A6": "python3 src/a/x.py --pawn flies", "A7": "grep k infrastructure/state/ledger/events/OWNER.jsonl",
         "A8": "python3 src/a/gone.py --k v", "A9": "python3 src/a/x.py --k 'lit$eral'"}
got = dict(L.lint_lines(LR, "a title", lines, have.__contains__))
for cid in ("A1", "A2", "A3", "A4", "A5", "A7", "A8"):
    ok(cid in got, "3 %s named: %s" % (cid, (got.get(cid) or "")[:70]))
ok("A9" not in got, "3 a literal line with its script present is clean")
ok("A6" not in got, "3 a proof line naming a flyer's flight is not refused (owner ruling 2026-12-19)")
ok(got.get("A7", "").startswith("owner act:"), "3 the owner act keeps the lane's words")
ok("does not hold" in got.get("A8", ""), "3 the missing script is the NEW check's words")
ok("A8" not in dict(L.lint_lines(LR, "", {"A8": lines["A8"]}, None)), "3 has=None skips the script check")

# 4. lint_item
cut = "x" * L.CUT_AT
item = {"criteria": [{"id": "A1", "level": "L1", "text": cut}, {"id": "A2", "level": "L1", "text": cut},
                     {"id": "A3", "level": "L0", "text": cut}, {"id": "A4", "level": "L2", "text": "short"}],
        "outstanding": ["A1", "A3", "A4"]}
got = dict(L.lint_item(LR, item, "t", {}, None, ""))
ok("A1" in got and "cut at" in got["A1"], "4 an owed live clause at the cap with no prose is named")
ok("A2" not in got and "A3" not in got and "A4" not in got, "4 not outstanding / L0 / short: not named (%s)" % sorted(got))
prose = "- A1 L1: " + cut + " and the rest of the line\n"
ok("A1" not in dict(L.lint_item(LR, item, "t", {}, None, prose)), "4 prose holding the whole line clears it")
ok(dict(L.lint_item(LR, dict(item, outstanding=None), "t", {}, None, "")).keys() >= {"A1", "A2"},
   "4 no ledger state: every live clause read")
ok(L.whole_criterion(dict(item["criteria"][0], text=cut + " whole"), "") ==
   dict(item["criteria"][0], text=cut + " whole"), "4 whole inline text beyond the old cap stays readable")

with tempfile.TemporaryDirectory() as td, patch.dict(os.environ, RM_FULLTEXT_DIR=td):
    path = Path(td, "criteria.jsonl")
    texts = ["🪴" * 1200 + " final", "Observe this plant. " * 12, "short"]
    criteria = [dict(id="A%d" % i, level="L1", text=text) for i, text in enumerate(texts, 1)]
    event = dict(seat="BUILD", event="implemented", id="X_Y_1", sha="598dec613", needs="bridge")
    legacy = [dict(c, text=c["text"][:L.CUT_AT]) for c in criteria]
    L.model.append(dict(event, criteria=legacy), path)
    try:
        L.model.append(dict(event, criteria=criteria), path)
    except L.model.EventTooLargeError:
        ok(False, "4 an event that legacy truncation admitted must still fit with whole criterion text")
    else:
        ok(all(len(row) < L.model.PIPE_BUF for row in path.read_bytes().splitlines(keepends=True)),
           "4 spilled criterion leaves the ledger below PIPE_BUF in bytes")
        stored = L.model.read(path)[-1]["criteria"]
        built = dict(item, criteria=[L.whole_criterion(c, "") for c in stored],
                     state="built", built_sha=event["sha"], id=event["id"])
        ok(L.owed(built, "A1") == ("L1", texts[0]) and stored[1:] == criteria[1:],
           "4 the proof reads the whole spilled criterion and the other criteria stay inline")
        for side in Path(td).glob("*.txt"):
            side.unlink()
        bad = dict(L.lint_item(LR, dict(item, criteria=stored), "t", {}, None, ""))
        ok("could not read" in bad.get("A1", ""), "4 a missing criterion spill is reported as unreadable")


# 5. preflight
class Fx(object):
    def __init__(self, books_has, built_has):
        self.books_has, self.built_has = books_has, built_has

    def item(self, _iid):
        return {"id": "I0", "state": "built", "built_sha": "abc123", "title": "t",
                "criteria": [{"id": "A1", "level": "L1", "text": "a clause"}, {"id": "A2", "level": "L1", "text": "b"}],
                "outstanding": ["A1", "A2"]}

    def has_file(self, rel, sha=None):
        return rel in (self.built_has if sha else self.books_has)


L.stale_build, _stale = (lambda fx, sha, iid: (None, [])), L.stale_build
try:
    pl = {"A1": "python3 src/a/gone.py", "A2": "python3 src/a/lag.py"}
    out = L.preflight(Fx(set(), {"src/a/lag.py"}), LR, "I0", pl)
    byc = {o["cid"]: o for o in out}
    ok("A1" in byc and byc["A1"]["kind"] == "refused" and "src/a/gone.py" in byc["A1"]["why"],
       "5 a script missing from books and build is refused before a slot")
    ok("A2" not in byc, "5 absent from a lagging books tree but in the build: not refused")
    ok(bool(byc.get("A1", {}).get("fp")), "5 the refusal carries a fingerprint (the second identical one holds the item)")
finally:
    L.stale_build = _stale


# A proof-only build inherits the cited mod changes, including a deletion followed by a restoration.
def check_restored_file():
    path = "src/RimMandrake/Demo/Defs/Lamp.xml"

    class History:
        def cited(self, item, sha):
            return ["restore", "delete"]

        def touched(self, sha):
            return ["tools/proof.py"] if sha == "build" else [path]

        def deleted(self, sha):
            return [path] if sha == "delete" else []

        def shippable(self, rel):
            return rel.endswith(".xml")

        def has_file(self, rel, sha=None):
            return rel == path and sha == "build"

        def changed_since(self, sha, paths):
            return [(path, "later")] if self.changed and path in paths else []

    history = History()
    history.changed = False
    result = L.stale_build(history, "build", "ITEM")
    ok(result == (None, [("Demo", "Defs/Lamp.xml")]), "restored XML ships in the proof-only build: %r" % (result,))
    history.changed = True
    why, _ = L.stale_build(history, "build", "ITEM")
    ok(why and why.startswith(L.STALE), "a later edit to restored XML makes the build stale")
    with patch.object(history, "has_file", return_value=False):
        why, _ = L.stale_build(history, "build", "ITEM")
        ok(why and "build deleted" in why, "XML still absent at the build blocks the proof")


check_restored_file()

# 7. cli
import cli as C                     # noqa: E402
card_event = dict(event, criteria=criteria, card={"questions": [{"question": "One?"}, {"question": "Two?"}]})
ok(C._split_card(card_event) == (None, []), "7 a spillable criterion does not split an otherwise fitting card")
with tempfile.TemporaryDirectory() as root:
    os.makedirs(os.path.join(root, "infrastructure/state/live_proofs"))
    os.makedirs(os.path.join(root, "src/a"))
    open(os.path.join(root, "src/a/x.py"), "w").close()
    with open(os.path.join(root, "infrastructure/state/live_proofs/I0.txt"), "w") as f:
        f.write("live-proof A1: python3 src/a/x.py\nlive-proof A2: python3 src/a/x.py $HOME\n"
                "live-proof A3: python3 src/a/gone.py\n")
    bad = C.prooflint("I0", None, root=root)
    ok(len(bad) == 2 and bad[0].startswith("A2:") and bad[1].startswith("A3:"), "7 prooflint names A2 and A3 only: %r" % bad)
    output = io.StringIO()
    with patch.object(C.model, "ROOT", root), patch.object(C.model, "read", return_value=[]), \
            patch.dict(os.environ, RIMFLOW_SEAT="BENCH"), contextlib.redirect_stdout(output):
        rc = C.main(["lint", "--proofs", "I0"])
    ok(rc == 1 and "src/a/gone.py" in output.getvalue(),
       "7 lint --proofs exits 1 and names the missing script: %r" % ((rc, output.getvalue()),))
    _real, buf = C.prooflint, io.StringIO()
    C.prooflint = lambda iid, it=None: bad
    with contextlib.redirect_stdout(buf):
        C._prooflint_say("I0", None, "filed")
    ok("live lane would refuse" in buf.getvalue() and "A3:" in buf.getvalue(), "7 _prooflint_say prints the lines")
    C.prooflint, buf = (lambda iid, it=None: 1 / 0), io.StringIO()
    with contextlib.redirect_stdout(buf):
        C._prooflint_say("I0")
    ok("could not run" in buf.getvalue(), "7 a broken lint is said, never raised")
    C.prooflint = _real
with open(C.__file__, encoding="utf-8") as f:
    src = f.read()
# each door by its own call: `file` reaches the lint through the preflight gate since 31c94dd37a (2026-11-15), so a
# count of the plain call text reads 2 of 3 and would miss a door that lost it (old-era sweep, 2026-11-18)
_doors = {"file": re.search(r'pf\.gate\("F3", _prooflint_say, args\.id\b', src),
          "implemented": re.search(r'_prooflint_say\(args\.id, \w+, "implemented"\)', src),
          "close": re.search(r'_prooflint_say\(args\.id, \w+, "closed"\)', src)}
ok('"--proofs"' in src and all(_doors.values()),
   "7 `lint --proofs` exists; file, implemented, close call the lint (missing: %s)" % [d for d, m in _doors.items() if not m])

# 8. sanity
ok(bool(L.refused_proof(LR, "", "", lines["A1"])), "8 the lane's refused_proof still refuses the `$` line")

print("\n%s: %d failed" % ("FAIL" if FAILS else "PASS", len(FAILS)))
sys.exit(1 if FAILS else 0)
