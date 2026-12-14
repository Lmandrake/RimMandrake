#!/usr/bin/env python3
"""section_pointers.py - count the `§<heading>` pointers in the instruction files that name no heading.

    python3 src/RimMandrake/Utils/section_pointers.py [--list] [--rev REV] [--root DIR] [PATH ...]

PATH is a file or folder (default: CLAUDE.md, src/RimMandrake/rimflow/roles, skills). Each `§` pointer is read with
the file it names: a backticked or bare `*.md` path just before the `§` (repo-relative, relative to the pointing
file, or `~/`), or a backticked skill folder name (`skills/<name>/SKILL.md`), else the pointing file itself, the root CLAUDE.md and design/RimMandrake/standing_rulings.md. A
pointer resolves when its text starts with a heading of a target file, or when a heading starts with the pointer's
first clause; a numbered pointer (`§2`, `§1c`) resolves on a heading that starts with that number. A `§§` range and
the `history*.md` files (they quote the past) are not read. --rev reads every
file as committed at REV, so a count stays reproducible. --root reads another tree (the selftest's fixture).

Print-only: it refuses no landing (`design/RimMandrake/standing_rulings.md` §Rule prose can change without stopping a
landing). It is the Crystallize instrument for the harm that a pointer sends a reader to a heading that is not there:
the 2026-12-06 owner->user rename of the CLAUDE.md headings left such pointers in role files and skills, found and
fixed by hand in Crystallize 2026W50. A heuristic, wrong both ways: a loose pointer can resolve on a wrong heading
(the count reads low), and a pointer that names its file by a bare word ("CHARTER §Decisions", "the restart card,
§His goodbye") is looked up in the fallback files (the count reads high). Read each --list line before acting on it.
Exit 0 with the count; exit 2 when no file could be read.
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import time_budget  # noqa: E402

REPO = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
DEFAULT = ["CLAUDE.md", "src/RimMandrake/rimflow/roles", "skills"]
FALLBACK = ["CLAUDE.md", "design/RimMandrake/standing_rulings.md"]
PATH_BEFORE = re.compile(r"`?((?:~/|/)?[\w./\-]+\.md)`?\s*$")
SKILL_BEFORE = re.compile(r"`([a-z0-9][a-z0-9-]+)`\s*$")     # a skill named by its folder: `rimworld-load-round` §0
NUM = re.compile(r"^(\d+[a-z]?)\b")
STOP = re.compile(r"[.,;:)(\]\"']|\s(?:and|or|of|in|for|the full text)\s|$")


def norm(s):
    s = s.replace("ᴸ", "").replace("`", "").replace("*", "").replace("🔴", "").replace("⛔", "")
    s = re.sub(r"[‘’]", "'", s)
    s = re.sub(r"[“”\"]", "", s)
    s = re.sub(r"^[^\w./~]+", "", s.strip())     # a leading emoji or mark of a heading
    return re.sub(r"\s+", " ", s).strip().lower()


class Tree:
    def __init__(self, rev):
        self.rev = rev
        self.cache = {}

    def read(self, rel):
        if rel in self.cache:
            return self.cache[rel]
        text = None
        if rel.startswith("~/") or rel.startswith("/"):
            p = os.path.expanduser(rel)
            if os.path.isfile(p):
                text = open(p, encoding="utf-8", errors="replace").read()
        elif self.rev:
            r = subprocess.run(["git", "-C", REPO, "show", "%s:%s" % (self.rev, rel)],
                               capture_output=True, text=True, timeout=time_budget.CALL_S)
            text = r.stdout if r.returncode == 0 else None
        else:
            p = os.path.join(REPO, rel)
            if os.path.isfile(p):
                text = open(p, encoding="utf-8", errors="replace").read()
        self.cache[rel] = text
        return text

    def tracked(self):
        if not hasattr(self, "_tracked"):
            args = ["ls-tree", "-r", "--name-only", self.rev] if self.rev else ["ls-files"]
            r = subprocess.run(["git", "-C", REPO] + args, capture_output=True, text=True,
                               timeout=time_budget.CALL_S)
            self._tracked = [x for x in r.stdout.splitlines() if x.endswith(".md")]
        return self._tracked

    def files(self, paths):
        out = []
        for p in paths:
            if self.rev:
                r = subprocess.run(["git", "-C", REPO, "ls-tree", "-r", "--name-only", self.rev, "--", p],
                                   capture_output=True, text=True, timeout=time_budget.CALL_S)
                out += [x for x in r.stdout.splitlines() if x.endswith(".md")]
            elif os.path.isdir(os.path.join(REPO, p)):
                for d, _, fs in os.walk(os.path.join(REPO, p)):
                    out += [os.path.relpath(os.path.join(d, f), REPO) for f in fs if f.endswith(".md")]
            elif p.endswith(".md"):
                out.append(p)
        return sorted(set(f for f in out if not os.path.basename(f).startswith("history")))


def headings(text):
    return [norm(l.lstrip("#")) for l in text.splitlines() if re.match(r"^#{1,6}\s", l)]


def resolves(ptext, heads):
    m = NUM.match(ptext)
    if m:
        return any(re.match(re.escape(m.group(1)) + r"(?![a-z0-9])", h) for h in heads)
    clause = STOP.split(ptext, 1)[0].strip()
    for h in heads:
        if not h:
            continue
        if ptext.startswith(h) or (len(clause) >= 4 and h.startswith(clause)):
            return True
    return False


def targets(tree, src, before):
    m = PATH_BEFORE.search(before)
    if not m:
        k = SKILL_BEFORE.search(before)
        if k and tree.read("skills/%s/SKILL.md" % k.group(1)) is not None:
            return ["skills/%s/SKILL.md" % k.group(1)], None
        return [src] + [f for f in FALLBACK if f != src], None
    name = m.group(1)
    cands = [name]
    d = os.path.dirname(src)
    while True:     # relative to the pointing file's folder and each folder above it (a reference names its SKILL.md)
        cands.append(os.path.normpath(os.path.join(d, name)))
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    if "/" not in name:     # a bare file name that one tracked file carries
        same = sorted((f for f in tree.tracked() if os.path.basename(f) == name), key=lambda f: (f.count("/"), f))
        cands += same[:1]       # the shallowest tracked file of that name (a copy in a spec packet sits deeper)
    for cand in cands:
        if tree.read(cand) is not None:
            return [cand], None
    return [], name


def scan(tree, files):
    found, total, read = [], 0, 0
    for src in files:
        text = tree.read(src)
        if text is None:
            continue
        read += 1
        lines = text.splitlines()
        fence = False
        for i, line in enumerate(lines):
            if line.lstrip().startswith("```"):
                fence = not fence
            if fence or "§" not in line:
                continue
            for m in re.finditer("§", line):
                after = line[m.end():]
                if not after.strip() or after[:1] in " §" or line[m.start() - 1:m.start()] == "§":
                    continue
                nxt = lines[i + 1].strip() if i + 1 < len(lines) else ""
                ptext = norm(after + " " + nxt).lstrip("\"'")
                total += 1
                tg, missing = targets(tree, src, line[:m.start()])
                if missing:
                    found.append((src, i + 1, after.strip()[:70], "file not found: " + missing))
                    continue
                heads = [h for t in tg for h in headings(tree.read(t) or "")]
                if not resolves(ptext, heads):
                    found.append((src, i + 1, after.strip()[:70], " | ".join(tg)))
    return read, total, found


def main(argv):
    global REPO
    lst = "--list" in argv
    rev = argv[argv.index("--rev") + 1] if "--rev" in argv else None
    if "--root" in argv:
        REPO = os.path.abspath(argv[argv.index("--root") + 1])
    paths = [a for j, a in enumerate(argv)
             if not a.startswith("--") and not (j and argv[j - 1] in ("--rev", "--root"))] or DEFAULT
    tree = Tree(rev)
    files = tree.files(paths)
    read, total, found = scan(tree, files)
    if not read:
        print("COULD NOT LOOK: no instruction file read under %s%s" % (" ".join(paths), " at " + rev if rev else ""))
        return 2
    if lst:
        for src, ln, txt, tg in found:
            print("UNRESOLVED %s:%d §%s -> %s" % (src, ln, txt, tg))
    print("%d files, %d § pointers, %d name no heading%s" % (read, total, len(found), " (at %s)" % rev if rev else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
