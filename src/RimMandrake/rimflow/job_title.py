#!/usr/bin/env python3
"""job_title.py - the one door that builds and checks the title of every model job this repo starts
(RIMMANDRAKE_NAME_EVERY_MODEL_JOB_BY_INTENTION_NO_GARBAGE_TITLES; page design/specs/2026-12-04-job-titles/boundary.md).

The owner, 2026-12-04: "I must insist that you modify whoever is sending job titles like "rm-gprose-fa2hzck-82" to do
better. Jobs should be clearly labeled with their intention and some clarifying details. No garbage names, ever."

His list of Claude sessions shows each job by its title (`claude --name`); a job with no title shows its working
folder. So every Claude start passes `title_args("<Intention>", "<detail>")`, and a temp folder that a job runs in is
named with `folder_prefix(...)`. A prompt for Gemini, whose `agy` takes no title flag, begins with its title
(`titled(...)`). A title that fails the rule is a fault of form: the door repairs it from the caller's module and
function, writes one NOTE line on stderr, and the job still starts. The door never refuses a job.

    job_title.py name "<intention>" ["<detail>"]   print the checked title (a shell start's door)
    job_title.py check "<title>"                    print each fault of a title; exit 1 when it has one

launch_permissions.py `title_scan` reads every Claude start in the tree and is red on one that does not use this door.
"""
import inspect
import os
import re
import sys

MIN_WORDS = 3       # an intention (two words, "Prose check") and at least one word of detail
# Danger guarded: a folder name component over 255 bytes fails mkdir (ext4, NTFS), and a detail can be a long path.
FOLDER_MAX = 60
_TOKEN = re.compile(r"[A-Za-z0-9]+")
_VOWEL = re.compile(r"[aeiouyAEIOUY]")


def words(text):
    """-> the plain words of a text: runs of letters only, at least two long, with a vowel. `fa2hzck`, `82`, `rm` and
    a hash are not words."""
    return [t for t in _TOKEN.findall(text or "") if t.isalpha() and len(t) >= 2 and _VOWEL.search(t)]


def faults(title):
    """-> [why] for a title that breaks the rule; [] for a title in plain words."""
    t = (title or "").strip()
    if not t:
        return ["no title: the session list shows the working folder instead"]
    w = words(t)
    if len(w) < MIN_WORDS:
        return ["%d plain word(s) in %r: a title says its intention and a detail in words, never only a prefix with "
                "random characters, a hash, a pid or a clock number" % (len(w), t)]
    return []


def _compose(intention, detail):
    i, d = " ".join(str(intention or "").split()), " ".join(str(detail or "").split())
    return "%s: %s" % (i, d) if i and d else i or d


def _caller(depth):
    """-> (module words, function words) of the code that asked for the title, skipping this file."""
    for fr in inspect.stack()[depth:]:
        if os.path.abspath(fr.filename) != os.path.abspath(__file__):
            mod = os.path.splitext(os.path.basename(fr.filename))[0]
            fn = "" if fr.function in ("<module>", "main") else fr.function
            return mod, fn
    return "", ""


def repair(given, mod, fn):
    """-> a title in words built from the caller's module and function and every word of what was given."""
    head = " ".join(w.capitalize() if i == 0 else w for i, w in enumerate(words(mod.replace("_", " ")))) or "Model"
    tail = words(fn.replace("_", " "))
    kept = words(given)
    body = " ".join(tail + kept) or "started by the repo"
    return "%s job: %s" % (head, body)      # at least three words: the head, "job" and the body


def title(intention, detail=None, _depth=2):
    """-> `<intention>: <detail>`, checked. A failing title is repaired (one NOTE line on stderr); never raises."""
    t = _compose(intention, detail)
    bad = faults(t)
    if not bad:
        return t
    mod, fn = _caller(_depth)
    fixed = repair(t, mod, fn)
    try:
        sys.stderr.write("job_title: NOTE: %s%s asked for the title %r (%s); the job starts as %r\n"
                         % (mod or "a caller", ("." + fn) if fn else "", t, bad[0], fixed))
    except (OSError, ValueError, AttributeError):
        pass        # a closed or absent stderr must not stop the job
    return fixed


def title_args(intention, detail=None):
    """-> ["--name", <the checked title>] for a `claude` argv."""
    return ["--name", title(intention, detail, _depth=3)]


def files_detail(paths):
    """-> `account_resets.py and 2 more`: the detail of a title whose subject is a list of files."""
    names = [os.path.basename(str(p)) for p in paths]
    return (names[0] + (" and %d more" % (len(names) - 1) if len(names) > 1 else "")) if names else "no files"


def titled(prompt, intention, detail=None):
    """-> the prompt with the checked title as its own first line and every word of the prompt after it. agy takes no
    title flag, and Gemini's list shows a conversation by the first line of its first prompt."""
    return title(intention, detail, _depth=3) + "\n" + prompt


def folder_prefix(intention, detail=None):
    """-> a tempfile prefix in lower-case words and hyphens, from the checked title, ending in `-`."""
    t = title(intention, detail, _depth=3)
    slug = "-".join(w.lower() for w in _TOKEN.findall(t))
    return slug[:FOLDER_MAX - 1].rstrip("-") + "-"


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    if len(a) in (2, 3) and a[0] == "name":
        print(title(a[1], a[2] if len(a) == 3 else None, _depth=2))
        return 0
    if len(a) == 2 and a[0] == "check":
        bad = faults(a[1])
        for b in bad:
            print("FAULT: " + b)
        print("OK" if not bad else "BAD TITLE")
        return 1 if bad else 0
    sys.stderr.write("".join(l + "\n" for l in __doc__.splitlines() if l.startswith("    job_title.py")))
    return 2


if __name__ == "__main__":
    sys.exit(main())
