#!/usr/bin/env python3
"""selftest_brief_text.py - the promises of design/specs/2026-11-24-brief-text-hash/boundary.md: a docstring or a comment
is not brief text, so its edit does not reset a judge's calibration; a prompt or code edit does. No model, no network."""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import refusal_contract as RC  # noqa: E402

FAILS = []
SRC = '''#!/usr/bin/env python3
"""module doc: one"""
import argparse

# a comment
RULE = "hash # mark is prompt text"   # a trailing comment
PROMPT = """judge the bar

and say why"""


def ask(n):
    """function doc: one"""
    return f"""look {n}

and {n!r} # not a comment"""


class Judge:
    """class doc: one"""
    LIMIT = 3


def main():
    print(__doc__)
    argparse.ArgumentParser(description=__doc__.split("\\n")[0])
'''


def check(name, ok, got=""):
    print("%s %s%s" % ("ok  " if ok else "FAIL", name, "" if ok else "  got: %r" % (got,)))
    if not ok:
        FAILS.append(name)


def h(text, name="b.py"):
    with tempfile.TemporaryDirectory() as root:
        with open(os.path.join(root, name), "w", encoding="utf-8") as f:
            f.write(text)
        return RC.brief_hash([name], root)


def sub(src, *pairs):
    for a, b in pairs:
        assert a in src, a
        src = src.replace(a, b, 1)
    return src


def same(name, src, *edits):
    moved = [e for e in edits if h(sub(src, e)) != h(src)]
    check(name, not moved, moved)


def moves(name, src, *edits):
    kept = [e for e in edits if h(sub(src, e)) == h(src)]
    check(name, not kept, kept)


def t_a_docstring_edit_keeps_the_hash():
    same("a-docstring-edit-keeps-the-hash", SRC, ("module doc: one", "module doc: two\n\nmore lines # and a hash"),
         ("function doc: one", "two"), ("class doc: one", "two"), ('    """class doc: one"""\n', ""),
         ("def main():\n", 'def main():\n    """a new doc\n\n    of lines"""\n'))


def t_a_comment_or_blank_line_edit_keeps_the_hash():
    same("a-comment-or-blank-line-edit-keeps-the-hash", SRC, ("# a comment", "# another"), ("# a comment\n", ""),
         ("# a trailing comment", "# é, changed"), ("   # a trailing comment", ""), ("import argparse\n", "import argparse\n\n\n"))


def t_a_prompt_string_edit_moves_the_hash():
    moves("a-prompt-string-edit-moves-the-hash", SRC, ("# mark is", "# sign is"), ("judge the bar\n\n", "judge the bar\n"),
          ("judge the bar", "judge each bar"), ("look {n}\n\n", "look {n}\n"), ("# not a comment", "# a comment"),
          ("look {n}\n", "look {n}\n# a planted line\n"))


def t_a_code_edit_moves_the_hash():
    moves("a-code-edit-moves-the-hash", SRC, ("LIMIT = 3", "LIMIT = 4"), ("def ask(n)", "def ask(n, m=1)"),
          ("    LIMIT = 3\n", ""))


def t_a_docstring_the_program_reads_counts():
    for reads in ("PROMPT2 = __doc__", "PROMPT2 = ask.__doc__", "import inspect; PROMPT2 = inspect.getdoc(ask)",
                  "import inspect; PROMPT2 = inspect.getsource(ask)", "PROMPT2 = globals()['__doc__']"):
        moves("a-docstring-the-program-reads-counts: %s" % reads, SRC + reads + "\n", ("module doc: one", "two"))


def t_a_file_that_does_not_parse_counts_whole():
    moves("a-file-that-does-not-parse-counts-whole", SRC + "def (:\n", ("module doc: one", "two"), ("# a comment", "# b"))


def t_a_non_python_brief_counts_whole():
    for name in ("b.md", "b.json"):
        check("a-non-python-brief-counts-whole: %s" % name, h(SRC, name) != h(sub(SRC, ("# a comment", "# b")), name)
              and h(SRC, name) != h(sub(SRC, ("module doc: one", "two")), name))


def t_an_edited_docstring_leaves_the_row_calibrated():
    with tempfile.TemporaryDirectory() as root:
        path, reg = os.path.join(root, "b.py"), os.path.join(root, "cal.json")

        def put(text):
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
            return RC.status("fam"), RC.stale("fam")
        put(SRC)
        with open(reg, "w", encoding="utf-8") as f:
            json.dump({"families": {"fam": {"brief": ["b.py"], "hash": RC.brief_hash(["b.py"], root),
                                            "status": "CALIBRATED", "cases": {}}}}, f)
        keep = {k: os.environ.get(k) for k in ("RM_JUDGE_CALIBRATION", "RM_CALIBRATION_ROOT")}
        os.environ.update(RM_JUDGE_CALIBRATION=reg, RM_CALIBRATION_ROOT=root)
        try:
            got = (put(SRC), put(sub(SRC, ("module doc: one", "two"))), put(sub(SRC, ("judge the bar", "judge no bar"))))
        finally:
            for k, v in keep.items():
                os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        check("an-edited-docstring-leaves-the-row-calibrated", got == (("CALIBRATED", False), ("CALIBRATED", False), ("CALIBRATED", True)), got)


REACH_SRC = SRC + '''
import json as J

FIX_PROMPT = "repair the fault"
SHARED = 2


def helper():
    return PROMPT + J.dumps(SHARED)


def look(n):
    return ask(n) + helper()


def fixer():
    return FIX_PROMPT + str(SHARED)


if __name__ == "__main__":
    fixer()
'''
REACH = "b.py::look"


def hr(text, entry=REACH):
    with tempfile.TemporaryDirectory() as root:
        with open(os.path.join(root, "b.py"), "w", encoding="utf-8") as f:
            f.write(text)
        return RC.brief_hash([entry], root)


def t_an_edit_the_look_never_reaches_keeps_the_hash():
    edits = (("repair the fault", "repair the fault, or publish the test"), ("return FIX_PROMPT", "return 'x' + FIX_PROMPT"),
             ("    fixer()\n", "    look(1)\n"), ("    LIMIT = 3", "    LIMIT = 4"), ("print(__doc__)", "print(1)"))
    moved = [e for e in edits if hr(sub(REACH_SRC, e)) != hr(REACH_SRC)]
    check("an-edit-the-look-never-reaches-keeps-the-hash", not moved, moved)


def t_an_edit_the_look_reaches_moves_the_hash():
    edits = (("judge the bar", "judge each bar"), ("return ask(n)", "return ask(n + 1)"), ("SHARED = 2", "SHARED = 3"),
             ("import json as J", "import pickle as J"), ("    return f\"\"\"look {n}", "    return f\"\"\"see {n}"))
    kept = [e for e in edits if hr(sub(REACH_SRC, e)) == hr(REACH_SRC)]
    setup = "import sys\nfor _p in ('a',):\n    sys.path.insert(0, _p)\n"
    kept += ["a module setup statement"] if hr(setup + REACH_SRC) == hr(sub(setup, ("'a'", "'b'")) + REACH_SRC) else []
    import_setup = """if __name__ != '__main__':
    PROMPT = 'first'
def look():
    return PROMPT
"""
    if hr(import_setup) == hr(sub(import_setup, ("'first'", "'second'"))):
        kept.append("a prompt set only when imported")
    check("an-edit-the-look-reaches-moves-the-hash", not kept, kept)


def t_a_root_that_is_not_defined_counts_the_whole_file():
    whole = "b.py::look,nolook"
    check("a-root-that-is-not-defined-counts-the-whole-file",
          hr(sub(REACH_SRC, ("repair the fault", "fix it")), whole) != hr(REACH_SRC, whole)
          and hr(REACH_SRC, whole) != hr(REACH_SRC))
    star = "from os.path import *\n" + REACH_SRC
    check("a-root-that-is-not-defined-counts-the-whole-file: a star import",
          hr(sub(star, ("repair the fault", "fix it"))) != hr(star))


def t_a_reached_docstring_edit_keeps_the_hash():
    check("a-reached-docstring-edit-keeps-the-hash",
          hr(sub(REACH_SRC, ("function doc: one", "two"), ("# a comment", "# b"))) == hr(REACH_SRC))


def t_the_fixer_prompt_commit_5f4fe4ae20_keeps_the_look_hash():
    """5f4fe4ae20 (2026-12-03) changed only the fixer prompt of run_card_remediation; the four look rows went UNTESTED
    and Ignition's blind-round refusal LOOK-Ignition-blind_round-1-14ee9c started no repair."""
    import subprocess
    repo = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
    rel = "src/RimMandrake/rimflow/judge_beside.py"
    entry = rel + "::prepare,look"
    got = {}
    for rev in ("5f4fe4ae20^", "5f4fe4ae20"):
        data = subprocess.run(["git", "-C", repo, "show", "%s:%s" % (rev, rel)], capture_output=True).stdout
        if not data:
            check("the-fixer-prompt-commit-5f4fe4ae20-keeps-the-look-hash: could not read %s" % rev, False)
            return
        got[rev] = data.decode("utf-8")
    with tempfile.TemporaryDirectory() as root:
        os.makedirs(os.path.join(root, os.path.dirname(rel)))

        def hj(text):
            with open(os.path.join(root, rel), "w", encoding="utf-8") as f:
                f.write(text)
            return RC.brief_hash([entry], root)
        a, b = hj(got["5f4fe4ae20^"]), hj(got["5f4fe4ae20"])
        check("the-fixer-prompt-commit-5f4fe4ae20-keeps-the-look-hash", a == b, (a, b))
        check("the-fixer-prompt-commit-5f4fe4ae20-keeps-the-look-hash: a judge instruction edit moves it",
              hj(sub(got["5f4fe4ae20"], ("You are the independent judge", "You are a judge"))) != b)
        check("the-fixer-prompt-commit-5f4fe4ae20-keeps-the-look-hash: a lane-2 prompt edit moves it",
              hj(sub(got["5f4fe4ae20"], ("Lane 1 is sealed", "Lane one is sealed"))) != b)


def t_a_brief_file_is_made_once_across_ticks():
    """Two dispatch ticks that keep values across ticks (tick_scope.kept_dir) make the counted bytes of an unchanged
    brief file once; a changed file or module code digest is made again; the pickle holds one slot per entry."""
    import pickle
    import brief_text as BT
    import tick_scope as TS
    made = []
    real = BT._rule_bytes

    def counting(rel, data, roots=()):
        made.append(rel)
        return real(rel, data, roots)
    src = SRC.encode("utf-8")
    edited_src = sub(SRC, ("judge the bar", "judge it")).encode("utf-8")
    plain = BT.rule_bytes("b.py", src, ())
    plain_edited = BT.rule_bytes("b.py", edited_src, ())
    saved_code = list(BT._CODE)
    BT._rule_bytes = counting
    try:
        with tempfile.TemporaryDirectory() as kept:
            got = []
            for _ in range(2):
                with TS.scope(kept_dir=kept):
                    got.append(BT.rule_bytes("b.py", src, ()))
            check("a-brief-file-is-made-once-across-ticks", len(made) == 1 and got == [plain, plain], (made, got))
            with TS.scope(kept_dir=kept):
                edited = BT.rule_bytes("b.py", edited_src, ())
            check("a-brief-file-is-made-once-across-ticks: a changed file is made again",
                  len(made) == 2 and edited == plain_edited and edited != plain, made)
            with open(os.path.join(kept, "brief_text.pickle"), "rb") as f:
                stored = pickle.load(f)
            check("a-brief-file-is-made-once-across-ticks: one slot per entry in brief_text.pickle",
                  isinstance(stored, dict) and list(stored.keys()) == [("b.py", ())], list(stored.keys()))
            BT._CODE[:] = ["other-code-digest"]
            with TS.scope(kept_dir=kept):
                rebuilt = BT.rule_bytes("b.py", edited_src, ())
            check("a-brief-file-is-made-once-across-ticks: a changed code digest is made again",
                  len(made) == 3 and rebuilt == plain_edited, made)
            reached = REACH_SRC.encode("utf-8")
            entries = (("look",), ("fixer",))
            expected = [BT.rule_bytes("b.py", reached, roots) for roots in entries]
            check("the two reached briefs differ", expected[0] != expected[1])
            for roots, want in zip(entries, expected):
                with TS.scope(kept_dir=kept):
                    got = BT.rule_bytes("b.py", reached, roots)
                check("a kept brief distinguishes roots %r" % (roots,), got == want, got)
            with open(os.path.join(kept, "brief_text.pickle"), "rb") as f:
                stored = pickle.load(f)
            check("each reached brief has its own kept slot",
                  set(stored) == {("b.py", roots) for roots in ((), *entries)}, list(stored))
    finally:
        BT._rule_bytes = real
        BT._CODE[:] = saved_code


def main():
    t_a_docstring_edit_keeps_the_hash()
    t_a_comment_or_blank_line_edit_keeps_the_hash()
    t_a_prompt_string_edit_moves_the_hash()
    t_a_code_edit_moves_the_hash()
    t_a_docstring_the_program_reads_counts()
    t_a_file_that_does_not_parse_counts_whole()
    t_a_non_python_brief_counts_whole()
    t_an_edited_docstring_leaves_the_row_calibrated()
    t_an_edit_the_look_never_reaches_keeps_the_hash()
    t_an_edit_the_look_reaches_moves_the_hash()
    t_a_root_that_is_not_defined_counts_the_whole_file()
    t_a_reached_docstring_edit_keeps_the_hash()
    t_the_fixer_prompt_commit_5f4fe4ae20_keeps_the_look_hash()
    t_a_brief_file_is_made_once_across_ticks()
    print("ALL PASS" if not FAILS else "%d FAILED: %s" % (len(FAILS), ", ".join(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
