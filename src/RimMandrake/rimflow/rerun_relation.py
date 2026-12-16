#!/usr/bin/env python3
"""The CHANGE RELATION: after a change, only the checks that the change touches run again. A program, no AI.

Owner, 2026-11-21 (item RIMMANDRAKE_RERUN_ONLY_CHECKS_THE_CHANGE_TOUCHES_NOT_ALL_203; root CLAUDE.md §After a change,
only the checks that the change touches run again; page design/specs/2026-11-21-rerun-only-related/boundary.md).

One question, asked by every stage (the in-game build match, the Stage 6 exit, the visit brief, `./pipe why`, the walk
build): a check's last row was made on commit OLD; the commit now is NEW; does the change OLD..NEW touch what the check
reads or exercises?

  python3 src/RimMandrake/rimflow/rerun_relation.py --mod M [--old SHA] [--new SHA] [--tests ingame|all]
      one line per check that the change touches, then the checks with no readable relation, then the changed files
      that no check declares; --old defaults to each check's last in-game row's mod_sha

What a check declares: its `exercises` (paths, or "*" for the whole mod; in the table, or beside it in
version/exercises.json, which a declaration edits instead of the locked table), its `reads` and its `file`. A full-list
check (kind live_full) declares the whole mod. How a changed file relates, by kind:
  .py    by top-level name: the names that differ between OLD and NEW touch the check only when the names its id and
         entry reach (across every Python file it declares, by name, attribute and string) include one; a dict
         literal relates key by key. A file that does not parse relates whole.
  .json  by object: when the file holds an object whose id (or key) is the check's id or entry, only that object.
  .cs    by member and by switch section (cs_units, a lexical read): a changed member or `case "x":` section touches
         the check only when the members and sections its id and entry reach include it (a section by its label, a
         helper by its name, `goto case` by its string; a section no check's entry labels runs with its method). It
         relates whole when the file does not read at either commit, the check anchors in no member or section of it,
         a using or namespace line changed, the changed member carries an attribute, is called by the engine (override,
         Unity message), is named in another .cs or .py file of the mod, or is reached by no check. A changed section
         that uses a shared static the check reaches touches it too. A declared C# file reads the mod's C# files that
         define a type it names (a partial class's other parts among them; to a fixed point; of the project a
         .srchash names): there a member touches the check only when the check reaches its name and its type's name,
         by name alone (no string, label or list value), and an engine-called member when the check names its type. A
         check that anchors in no C# and lists C# in its `exercises` is related by that list alone.
         A path may name parts: `F.cs::Type,member` (those types and members, and what they name in F.cs) and `F.cs::~`
         (the members of F.cs that the check's other declared C# names: a settings or tuning file); a file declared by
         parts also holds what the other declared C# names in it, as `~` does. "none" in exercises
         says that the check was read and exercises no C#.
         A file whose .srchash line differs between OLD and NEW changed in the DLL, whatever its text: it relates whole,
         unless its text at each commit is the text that commit's DLL was built from (then the text diff is the DLL's).
         A check that runs in the game and declares no C# that ships has no readable relation to a change of shipped C#.
         The DLL's bytes relate to nothing by themselves.
  other  by file.
An entry is read against its check's scene (declaration_check.py): one that leaves out C# the scene names is touched by a
change there, and one that says none while its scene names C# has no readable relation.
A check whose own test-table entry changed in what it runs (RUN_KEYS) is touched; one whose entry changed only in what
it declares (`reads`, `exercises`) relates under the old and the new declaration together. A scene's own script (its id,
entry or scenario named file, not the shared entry file) is read whole: its collect()/decide() are called by convention.
A check with no declared path, or a
row whose commit git cannot resolve, has no readable relation: it alone runs again, and it is listed.
"""
import argparse
import ast
import copy
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))

RUN_KEYS = ("kind", "file", "entry", "reads", "exercises", "command", "tier", "why_full_list")
# the run keys that only declare what the scene reads: a change to them alone relates under both declarations
DECLARATION_KEYS = {"reads", "exercises"}
DERIVED_EXT = (".dll", ".pdb", ".srchash")
# media whose new bytes at the same path a whole-mod check does not rerun for (an art change is judged as pictures)
MEDIA_EXT = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tga", ".dds", ".psd", ".wav", ".ogg", ".mp3", ".mp4")
IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
# a row or check id: two parts or more, not PASS; a shipped def name (RM_, RSW_, RUT_) is none (Pyrelands visit 8: "RM_FurnaceBeast"
# made every def that names the creature part of the check)
ROW_ID = re.compile(r"^(?!(?:RM|RSW|RUT)_)[A-Za-z][A-Za-z0-9]*_[A-Za-z0-9_]{4,}$")
WHOLE = "*"
NONE = "none"       # in `exercises`: the check was read, and it exercises no C# of the mod
PART = "::"         # F.cs::Type,member
REACHED = "~"       # F.cs::~ : the members of F.cs that the check's other declared C# names


# ---- git, cached ----------------------------------------------------------------------------------------------------

FULL_SHA = re.compile(r"^[0-9a-f]{40}$")
_OBJECT_HEAD = re.compile(rb"^[0-9a-f]{40} (blob|tree|commit|tag) (\d+)$")     # the line `cat-file --batch` gives before an object
# the files a tree read ahead holds text of: what the relation reads (code, defs, tables, hashes), never textures or sounds
TEXT_FILES = re.compile(r"(\.(cs|py|xml|json|srchash|md|txt|csproj|props|targets|ya?ml)|/\.hashignore)$", re.I)
# A blob at a full commit id never changes, so reads at one are shared by every Git and Relation of one process that
# uses the same root and runner (item RIMMANDRAKE_FIND_SLOW_PIPELINE_COMMANDS_HE_ASKED_FOR_INSTANT_ONES: the forecast
# rebuilt the relations on each of 31 simulated ticks, 62 s of git reads each). Keyed by runner, so a test's fake runner
# never sees another's reads; the runner object is kept in the key, so its id cannot be reused.
# budget: danger=memory of a long-lived importer that reads many commits; evidence=one forecast tick reads about 1,700
# budget: blobs (profile 2026-11-25); the shared store is emptied when it passes 10x a 10-tick forecast's reads
SHARED_MAX = 20000
_SHARED = {}


def _shared(kind, root, runner, sha, key):
    """-> (store, k) when this read may be shared (a full commit id), else (None, None)."""
    if not (isinstance(sha, str) and FULL_SHA.match(sha)):
        return None, None
    if len(_SHARED) > SHARED_MAX:
        _SHARED.clear()
    return _SHARED, (kind, root, runner, sha, key)


def forget():
    """Empty the shared store: a caller whose reads are over (the tick, after each mod's facts) frees them."""
    _SHARED.clear()


class Git:
    """Reads one repository at given commits. Every read is cached; a read that fails is None (never empty text)."""

    def __init__(self, root, runner=subprocess.run):
        self.root, self.run, self._show, self._rev, self._diff = root, runner, {}, {}, {}
        self._tree, self._blob_at, self._text = {}, {}, {}     # trees read; (sha, path) -> blob id; blob id -> text
        self._ahead_done, self._anc = set(), {}                # trees whose text files were read ahead; (a, b) -> bool
        self._want = {}                                         # commit -> files outside any tree read that a caller will ask for
        self.reads = None       # a set of (commit, path) while a caller records what is read (the persisted answer's read set)

    def note(self, sha, path):
        """Record that the answer reads `path` (a file, or a folder: everything under it) at commit `sha`."""
        if self.reads is not None and sha:
            self.reads.add((sha, path))

    def _git(self, *args, stdin=None):
        kw = {} if stdin is None else {"input": stdin}
        try:
            r = self.run(["git", "-C", self.root] + list(args), capture_output=True, timeout=120, **kw)
        except (OSError, subprocess.SubprocessError):
            return None
        return r.stdout if r.returncode == 0 else None

    def rev(self, sha):
        """The full commit id, or None when git cannot resolve it."""
        if not sha:
            return None
        if sha not in self._rev:
            out = self._git("rev-parse", "--verify", "--quiet", "%s^{commit}" % sha)
            self._rev[sha] = out.decode().strip() if out else None
            if self._rev[sha] and FULL_SHA.match(self._rev[sha]):
                self._rev.setdefault(self._rev[sha], self._rev[sha])    # asked again by its full id: no second read
        return self._rev[sha]

    def revs(self, shas):
        """rev() of each name, read ahead in ONE `cat-file --batch-check`, so that the later rev() calls ask git nothing.
        A name that git cannot resolve reads as None, as rev() reads it; a call that fails reads ahead nothing (rev() then
        asks for each name alone). A full commit id that one Git resolved is resolved at no other with the same runner."""
        todo = []
        for sha in dict.fromkeys(shas):
            if not sha or not isinstance(sha, str) or sha in self._rev or any(c in sha for c in "\n\r\0"):
                continue
            store, sk = _shared("rev", self.root, self.run, sha, None)
            if store is not None and sk in store:
                self._rev[sha] = store[sk]
            else:
                todo.append(sha)
        if not todo:
            return
        out = self._git("cat-file", "--batch-check", stdin=("".join("%s^{commit}\n" % x for x in todo)).encode())
        lines = out.decode("utf-8", "replace").split("\n") if out is not None else []
        if len(lines) < len(todo):      # git said less than it was asked: nothing is trusted
            return
        for sha, ln in zip(todo, lines):
            f = ln.split()
            full = f[0] if len(f) == 3 and f[1] == "commit" and FULL_SHA.match(f[0]) else None
            self._rev[sha] = full
            if full is not None:
                self._rev.setdefault(full, full)
            store, sk = _shared("rev", self.root, self.run, sha, None)
            if store is not None and full is not None:
                store[sk] = full

    def tree(self, sha, prefix):
        """{path: blob id} of every file under `prefix` at the commit, read once; None when git cannot say. After it, a
        file under `prefix` is read once per content (blob), however many commits hold the same content."""
        k = (sha, prefix)
        self.note(sha, prefix)
        if k not in self._tree:
            store, sk = _shared("tree", self.root, self.run, sha, prefix)
            part = self._part_of_read_tree(sha, prefix)
            if part is not None:        # a folder of a tree already read: no second `ls-tree`
                m = part
            elif store is not None and sk in store:
                m = store[sk]
            else:
                out = self._git("ls-tree", "-r", "-z", sha, "--", prefix) if sha else None
                m = None if out is None else {}
                for ent in (out or b"").decode("utf-8", "replace").split("\0"):
                    meta, tab, p = ent.partition("\t")
                    f = meta.split()
                    if tab and len(f) == 3 and f[1] == "blob" and FULL_SHA.match(f[2]):
                        m[p] = f[2]
                if store is not None and m is not None:
                    store[sk] = m
            self._tree[k] = m
            for p, b in (m or {}).items():
                self._blob_at[(sha, p)] = b
        return self._tree[k]

    def _part_of_read_tree(self, sha, prefix):
        """The files under folder `prefix` from a tree already read at the commit that holds the whole folder, else None."""
        if not (sha and prefix.endswith("/")):
            return None
        for (s, p), m in self._tree.items():
            if s == sha and m is not None and p != prefix and p.endswith("/") and prefix.startswith(p):
                return {f: b for f, b in m.items() if f.startswith(prefix)}
        return None

    def names(self, sha, prefix):
        """The paths of every file under `prefix` at the commit in git's order (one tree read), or None when git cannot say."""
        m = self.tree(sha, prefix)
        return None if m is None else list(m)

    def blob(self, sha, path):
        """The blob id of the file at the commit when a tree read holds it, else None (then the file is read by commit)."""
        self.note(sha, path)
        return self._blob_at.get((sha, path))

    def show(self, sha, path):
        """The file's text at the commit, or None when the commit lacks it."""
        k = (sha, path)
        self.note(sha, path)
        if k not in self._show:
            bid = self.blob(sha, path)
            if bid is not None and bid in self._text:       # the same content at another commit: no second read
                self._show[k] = self._text[bid]
                return self._show[k]
            store, sk = _shared("show", self.root, self.run, sha, path)
            if store is not None and sk in store:
                self._show[k] = store[sk]
            elif bid is not None and self._read_ahead(sha, path) and bid in self._text:
                self._show[k] = self._text[bid]
                return self._show[k]
            elif bid is None and (self._absent(sha, path) or (self._read_wanted(sha, path) and k in self._show)):
                self._show.setdefault(k, None)
                return self._show[k]
            else:
                out = self._git("show", "%s:%s" % (sha, path))
                self._show[k] = out.decode("utf-8", "replace") if out is not None else None
                if store is not None and out is not None:   # a failed read is not shared: it may be a passing fault
                    store[sk] = self._show[k]
            if bid is not None and self._show[k] is not None:
                self._text[bid] = self._show[k]
        return self._show[k]

    def _read_ahead(self, sha, path):
        """After a read of `path` that no earlier read held: the text files (TEXT_FILES) of every tree read at the commit
        that holds `path`, in ONE `cat-file --batch`, once per tree. A mod's files are then read by the dozen at one cost,
        not by one `git show` each. True when a batch ran; a blob git does not give stays unread (its `git show` follows)."""
        want, trees = {}, []
        for key, m in self._tree.items():
            if key[0] == sha and m is not None and path in m and key not in self._ahead_done:
                trees.append(key)
                for p, b in m.items():
                    if b not in self._text and b not in want and TEXT_FILES.search(p):
                        want[b] = p
        self._ahead_done.update(trees)
        if not want:
            return False
        got = self.cat(list(want))
        if got is None:
            return False
        for b, raw in got.items():
            self._text[b] = raw.decode("utf-8", "replace")
        for key in trees:           # the text goes to the shared store by (commit, path), as a `show` puts it there
            for p, b in self._tree[key].items():
                store, sk = _shared("show", self.root, self.run, sha, p)
                if store is not None and b in got and sk not in store:
                    store[sk] = self._text[b]
        return True

    def _batch(self, specs):
        """One entry for each object name in `specs`, in ONE `cat-file --batch`: ("blob", bytes), ("missing", None) or
        ("other", None) (a folder or a commit); None when the call fails or its answer cannot be read."""
        out = self._git("cat-file", "--batch", stdin=("".join(x + "\n" for x in specs)).encode()) if specs else b""
        if out is None:
            return None
        got, pos = [], 0
        for _ in specs:
            nl = out.find(b"\n", pos)
            if nl < 0:
                return None
            head, pos = out[pos:nl], nl + 1
            m = _OBJECT_HEAD.match(head)
            if m:
                n = int(m.group(2))
                if pos + n + 1 > len(out):
                    return None
                got.append(("blob", out[pos:pos + n]) if m.group(1) == b"blob" else ("other", None))
                pos += n + 1
            elif head.endswith(b" missing"):
                got.append(("missing", None))
            else:
                return None
        return got

    def cat(self, blobs):
        """{blob id: bytes} of each blob in ONE `cat-file --batch`; a blob git does not give is left out; None when the
        call fails."""
        ids = [b for b in dict.fromkeys(blobs) if FULL_SHA.match(b)]
        got = self._batch(ids)
        return None if got is None else {b: g[1] for b, g in zip(ids, got) if g[0] == "blob"}

    def want(self, sha, paths):
        """Files at the commit that the caller will read and that no tree read holds (outside the mod): the first of
        them read is read with all the others in ONE `cat-file --batch`, not by a `git show` each."""
        if sha:
            self._want.setdefault(sha, set()).update(p for p in paths if p and not p.endswith("/"))

    def _read_wanted(self, sha, path):
        """Read every wanted file of the commit that is not read yet, in one batch, when `path` is one of them. A file
        git does not have reads as None; a folder or a failed call is left to its own `git show`. True when it ran."""
        if path not in self._want.get(sha, ()):
            return False
        todo = []
        for p in sorted(self._want[sha]):
            store, sk = _shared("show", self.root, self.run, sha, p)
            if (sha, p) in self._show or self.blob(sha, p) is not None:
                continue
            if store is not None and sk in store:
                self._show[(sha, p)] = store[sk]
            elif not self._absent(sha, p):
                todo.append(p)
        self._want[sha].difference_update(todo)     # asked once: a folder or a failed call is then read alone
        got = self._batch(["%s:%s" % (sha, p) for p in todo])
        if got is None:
            return False
        for p, (kind, raw) in zip(todo, got):
            if kind == "other":
                continue
            self._show[(sha, p)] = raw.decode("utf-8", "replace") if kind == "blob" else None
            store, sk = _shared("show", self.root, self.run, sha, p)
            if store is not None and kind == "blob":     # a missing file is not shared: it may be a passing fault
                store[sk] = self._show[(sha, p)]
        return True

    def _absent(self, sha, path):
        """True when a tree read at the commit covers `path` and lists no file there: the commit lacks it."""
        for (s, pre), m in self._tree.items():
            if s == sha and m is not None and path.startswith(pre) and pre.endswith("/") and path not in m \
                    and not path.endswith("/") and not any(f.startswith(path + "/") for f in m):
                return True
        return False

    def is_ancestor(self, pairs):
        """{(a, b): True when commit a is b or an ancestor of b} for each pair of commits, in two git calls (the best common
        ancestor X of them all, then the commits above X with their parents, walked here). The same as one `merge-base
        --is-ancestor` per pair, which is what a pair git cannot answer by the batch (not full ids, no one common ancestor) is asked as; a pair whose git call fails is False."""
        pairs = list(dict.fromkeys(pairs))
        todo = []
        for pr in pairs:
            if pr[0] == pr[1]:
                self._anc[pr] = True
            elif pr not in self._anc:
                store, sk = _shared("anc", self.root, self.run, pr[0], pr[1])
                if store is not None and sk in store:
                    self._anc[pr] = store[sk]
                else:
                    todo.append(pr)
        shas = sorted({x for pr in todo for x in pr})
        if len(todo) > 1 and all(isinstance(x, str) and FULL_SHA.match(x) for x in shas):
            base = self._git("merge-base", "--octopus", *shas)
            bases = base.decode().split() if base else []
            lst = self._git("rev-list", "--parents", *shas, "--not", bases[0]) if len(bases) == 1 else None
            if lst is not None:
                parents = {}
                for ln in lst.decode().splitlines():
                    f = ln.split()
                    if f:
                        parents[f[0]] = f[1:]
                for a, b in todo:
                    if a == bases[0]:
                        self._anc[(a, b)] = True        # X is an ancestor of every commit asked about
                        continue
                    seen, stack = set(), [b] if b in parents else []
                    while stack and a not in seen:
                        c = stack.pop()
                        if c not in seen:
                            seen.add(c)
                            stack.extend(x for x in parents.get(c, ()) if x in parents)
                    self._anc[(a, b)] = a in seen
        for a, b in todo:
            if (a, b) not in self._anc:
                self._anc[(a, b)] = self._git("merge-base", "--is-ancestor", a, b) is not None
        for pr in todo:
            store, sk = _shared("anc", self.root, self.run, pr[0], pr[1])
            if store is not None:       # two full commit ids: the answer never changes
                store[sk] = self._anc[pr]
        return {pr: self._anc[pr] for pr in pairs}

    def drop(self, sha, keep=()):
        """Forget the reads made at commit `sha` (its trees, blob ids, texts and diffs), here and in the shared store, and
        every held text whose blob is not in `keep`: a relation done with an old commit holds none of its contents."""
        self._want.pop(sha, None)
        for d in (self._show, self._tree, self._blob_at):
            for k in [k for k in d if k[0] == sha]:
                del d[k]
        for k in [k for k in self._diff if k[0] == sha]:
            del self._diff[k]
        for b in [b for b in self._text if b not in keep]:
            del self._text[b]
        for k in [k for k in _SHARED if isinstance(k, tuple) and len(k) == 5 and k[1] == self.root and k[2] is self.run
                  and k[3] == sha]:
            del _SHARED[k]

    def by_date(self, shas):
        """The commits oldest first (git's commit dates), so that neighbours, which share most contents, come together;
        in sorted order when git cannot say. The order changes no answer, only what a read can reuse."""
        shas = sorted(set(s for s in shas if s))
        out = self._git("log", "--no-walk", "--format=%H %ct", *shas) if shas else None
        when = {}
        for ln in (out or b"").decode("utf-8", "replace").splitlines():
            h, _, t = ln.partition(" ")
            if t.strip().isdigit():
                when[h] = int(t)
        return sorted(shas, key=lambda h: (when.get(h, 0), h))

    def changed(self, old, new, paths):
        """Repo-relative paths that differ between the commits under `paths`, or None when git cannot say."""
        k = (old, new, tuple(paths))
        for p in paths:
            self.note(old, p)
            self.note(new, p)
        if k not in self._diff:
            out = self._git("diff", "--name-only", "--no-renames", old, new, "--", *paths)
            self._diff[k] = sorted(x for x in out.decode().splitlines() if x) if out is not None else None
        return self._diff[k]


# ---- what a check declares ------------------------------------------------------------------------------------------

def part_names(p):
    """The types and members that a declared path names (`F.cs::Type,member`, `F.cs::~`); None for a whole path."""
    raw = re.split(r"\s+\(", str(p or "").strip(), maxsplit=1)[0]
    if PART not in raw:
        return None
    return {x.strip() for x in raw.split(PART, 1)[1].split(",") if x.strip()}


def _clean(p):
    """A declared path, without its parts, prose in brackets and a leading ./ ; '' when nothing is left."""
    p = str(p or "").strip()
    p = re.split(r"\s+\(", p, maxsplit=1)[0].strip()
    p = p.split(PART, 1)[0].strip()
    p = p.replace("\\", "/")
    return p[2:] if p.startswith("./") else p


def run_key(spec, k):
    """A test-table field as it bears on what the check runs: a command's trailing note in brackets (`(minimal list;
    entry exists)`) is the table maker's prose, not part of what runs; lists compare as sets of cleaned paths."""
    v = (spec or {}).get(k)
    if k == "command" and isinstance(v, str):
        return re.sub(r"\s+\([^()]*\)\s*$", "", v).strip()
    if k in ("reads", "exercises") and isinstance(v, list):
        return sorted({_clean(x) if part_names(x) is None else _clean(x) + PART + ",".join(sorted(part_names(x))) for x in v if x})
    return v


DECLARATIONS = "design/concepts/%s/version/exercises.json"


def _aslist(v):
    return [v] if isinstance(v, str) else list(v or [])


def declarations(root, mod):
    """{check id: [paths or "*"]}: what a check exercises, declared beside the test table (`exercises.json`, field
    `checks`) so that a declaration never edits the locked table. Absent: {}. A file that does not parse raises: a
    declaration that cannot be read is never read as none."""
    return read_declarations(os.path.join(root, DECLARATIONS % mod))[0]


def read_declarations(p):
    """-> ({check id: [paths]}, {check id: {path: why}}, why off): the `checks`, the `left_out` (what an entry leaves out on
    purpose, declaration_check.py) and the `scene_check` ("off: <why>": a left-out name reruns nothing) of an
    exercises.json. Absent: empty."""
    if not os.path.isfile(p):
        return {}, {}, ""
    with open(p, encoding="utf-8") as f:
        d = json.load(f)
    return {k: _aslist(v) for k, v in (d.get("checks") or {}).items()}, dict(d.get("left_out") or {}), str(
        d.get("scene_check") or "")


def _says_none(paths):
    """True when a declared list holds `none`, read as `declared` reads it (prose in brackets dropped)."""
    return any(_clean(p) == NONE for p in paths)


_HOMES = {}


def code_homes(mod, root=None):
    """-> the homes that design/concepts/<Mod>/code_home.json names in the work tree of root (default this repo), as
    mod_built.code_homes reads them, or None when the mod names none (no such file, or one that cannot be used: the
    Stage 3 check refuses that file by name). Read once per (root, mod). Item
    RIMMANDRAKE_READ_MOD_CODE_HOME_DIRECTSUN_HAS_NO_FOLDER: DirectSun's code is in Creature Behaviors and four more."""
    root = os.path.abspath(root or REPO)
    key = (root, mod)
    if key not in _HOMES:
        import mod_built as MBT

        def read(rel):
            try:
                with open(os.path.join(root, rel), encoding="utf-8") as f:
                    return f.read()
            except (OSError, UnicodeDecodeError):
                return None
        homes = None
        if read("design/concepts/%s/%s" % (mod, MBT.CODE_HOME)) is not None:
            got, problem = MBT.code_homes(mod, read, lambda rel: os.path.isdir(os.path.join(root, rel)))
            homes = got if got and not problem else None
        _HOMES[key] = homes
    return _HOMES[key]


def mod_root(mod, root=None):
    """The mod's source folder: the first home its code_home.json names, else src/RimMandrake/<Mod>."""
    homes = code_homes(mod, root)
    return homes[0]["folder"] if homes else "src/RimMandrake/%s" % mod


def mod_scopes(mod, root=None):
    """The paths that are the mod's own code: each home's `only`, or its whole folder; [mod_root] with no code_home."""
    homes = code_homes(mod, root)
    if not homes:
        return [mod_root(mod, root)]
    import mod_built as MBT
    return MBT.scopes(homes)


def _covers_any(scopes, f):
    return any(covers(sc, f) for sc in scopes)


def in_repo(p):
    """A declared path git can diff: repo-relative, not absolute (`/mnt/c/...`), not a drive path (`C:\\...`), no `..`.
    A path outside the repository never changes in a commit, and git refuses a pathspec holding one (exit 128), which
    made a whole table's change unreadable (RIMMANDRAKE_KEEP_RERUN_RELATION_READABLE_PAST_THE_STEAM_FOLDER)."""
    p = str(p or "")
    return bool(p) and not p.startswith("/") and not re.match(r"^[A-Za-z]:", p) and ".." not in p.split("/")


def declared(spec, mod, root=None):
    """-> (paths, whole): the paths a check declares (exercises + reads + file), and whether it declares the whole mod
    (exercises "*", the mod folder itself or a parent of it, or a full-list check)."""
    spec = spec or {}
    raw = []
    for k in ("exercises", "reads"):
        v = spec.get(k)
        raw.extend([v] if isinstance(v, str) else list(v or []))
    if spec.get("file"):
        raw.append(spec["file"])
    paths, whole = [], spec.get("kind") == "live_full"
    scopes = mod_scopes(mod, root)
    for r in raw:
        if str(r).strip() == WHOLE:
            whole = True
            continue
        p = _clean(r)
        if not p or p == NONE:
            continue
        if all((sc + "/").startswith(p.rstrip("/") + "/") for sc in scopes):   # the mod folder or a parent of it
            whole = True        # (a mod with several own paths: a parent of every one of them)
            continue
        paths.append(p)
    return sorted(set(paths)), whole


def declared_cs(paths):
    """True when a declared list names a C# file."""
    return any(_clean(p).endswith(".cs") for p in paths)


def declared_parts(spec):
    """{C# file: the types and members declared of it}, for a file that the check declares by its parts only: a path that
    covers the file whole (itself or a folder) is the whole file."""
    raw = [x for k in ("exercises", "reads") for x in _aslist((spec or {}).get(k))] + _aslist((spec or {}).get("file"))
    parts = {}
    for r in raw:
        if part_names(r) is not None:
            parts.setdefault(_clean(r), set()).update(part_names(r))
    wholes = [_clean(r) for r in raw if part_names(r) is None and str(r).strip() not in (WHOLE, NONE)]
    return {f: n for f, n in parts.items() if not any(w and covers(w, f) for w in wholes)}


def covers(decl, path):
    d = decl.rstrip("/")
    return path == d or path.startswith(d + "/")


def derived(path):
    return path.lower().endswith(DERIVED_EXT)


# ---- Python, by top-level name --------------------------------------------------------------------------------------

def _strip_doc(body):
    if body and isinstance(body[0], ast.Expr) and isinstance(getattr(body[0], "value", None), ast.Constant) \
            and isinstance(body[0].value.value, str):
        return body[1:]
    return body


def _iter_imports(nodes):
    """Yield every ast.Import / ast.ImportFrom in statement bodies under `nodes` in source order (skips expressions)."""
    stack = list(reversed(nodes))
    while stack:
        st = stack.pop()
        if isinstance(st, (ast.Import, ast.ImportFrom)):
            yield st
            continue
        fb = getattr(st, "finalbody", None)
        if isinstance(fb, list):
            stack.extend(reversed(fb))
        oe = getattr(st, "orelse", None)
        if isinstance(oe, list):
            stack.extend(reversed(oe))
        hs = getattr(st, "handlers", None)
        if isinstance(hs, list):
            for h in reversed(hs):
                if isinstance(h.body, list):
                    stack.extend(reversed(h.body))
        cs = getattr(st, "cases", None)
        if isinstance(cs, list):
            for c in reversed(cs):
                if isinstance(c.body, list):
                    stack.extend(reversed(c.body))
        bd = getattr(st, "body", None)
        if isinstance(bd, list):
            stack.extend(reversed(bd))


def _aliases(nodes):
    """-> {name: module} for the modules the import statements among `nodes` (and inside them) bind: `import a.b as M`
    binds M to b, `import a` binds a to a, `from p import m as M` binds M to m (a module, or a name whose attributes
    are then read as a module's)."""
    out = {}
    for n in _iter_imports(nodes):
        if isinstance(n, ast.Import):
            for a in n.names:
                out[a.asname or a.name.split(".")[0]] = (a.name if a.asname else a.name.split(".")[0]).split(".")[-1]
        else:
            for a in n.names:
                if a.name != "*":
                    out[a.asname or a.name] = a.name
    return out


def _import_names(node):
    if isinstance(node, ast.Import):
        return {part for a in node.names for part in a.name.split(".")}
    if isinstance(node, ast.ImportFrom):
        return set((node.module or "").split(".")) | {a.name for a in node.names}
    return set()


def _from_ref(node, alias):
    """The imported attribute's binding in its source module, when the import names the module."""
    if isinstance(node, ast.ImportFrom) and node.module and alias.name != "*":
        return {"@%s.%s" % (node.module.rsplit(".", 1)[-1], alias.name)}
    return set()


def _refs_and_strings(node, mods=None):
    """Single pre-order AST pass returning (refs, strings): Name ids, attribute names, dict reads ('N[k]'/'N[?]'),
    import refs, and string constants. An attribute read through a module name (`mods`: {name: module}, _aliases) is
    '@module.attr' (python-module-attribute-reaches-only-its-module)."""
    mods = mods or {}
    out, strs, keyed = set(), set(), set()
    stack = [node]
    _AST = ast.AST
    _Name = ast.Name
    _Attr = ast.Attribute
    _Const = ast.Constant
    _Sub = ast.Subscript
    _Call = ast.Call
    _Cmp = ast.Compare
    _Imp = (ast.Import, ast.ImportFrom)
    _InOps = (ast.In, ast.NotIn)
    while stack:
        n = stack.pop()
        t = type(n)
        if t is _Const:
            v = n.value
            if isinstance(v, str):
                strs.add(v)
            continue
        if t is _Name:
            if id(n) not in keyed:
                out.add(n.id)
            continue
        if t is _Attr:
            val = n.value
            out.add("@%s.%s" % (mods[val.id], n.attr) if type(val) is _Name and val.id in mods else n.attr)
            if val._fields:
                stack.append(val)
            continue
        if t is _Sub:
            val = n.value
            if type(val) is _Name:
                s = n.slice
                s = getattr(s, "value", s) if type(s).__name__ == "Index" else s
                out.add("%s[%s]" % (val.id, s.value) if type(s) is _Const and isinstance(s.value, str)
                        else "%s[?]" % val.id)
                keyed.add(id(val))
        elif t is _Call:
            fn = n.func
            if type(fn) is _Attr and fn.attr == "get" and type(fn.value) is _Name and n.args:
                a = n.args[0]
                out.add("%s[%s]" % (fn.value.id, a.value) if type(a) is _Const and isinstance(a.value, str)
                        else "%s[?]" % fn.value.id)
                keyed.add(id(fn.value))
        elif t is _Cmp:
            if len(n.ops) == 1 and isinstance(n.ops[0], _InOps) and type(n.comparators[0]) is _Name:
                a, nm = n.left, n.comparators[0].id                 # `k in N`: a membership read keyed by k
                out.add("%s[%s]" % (nm, a.value) if type(a) is _Const and isinstance(a.value, str)
                        else "%s[?]" % nm)
                keyed.add(id(n.comparators[0]))
        elif isinstance(n, _Imp):
            out.update("@import:" + name for name in _import_names(n))
            for alias in n.names:
                out.update(_from_ref(n, alias))
            continue
        fields = n._fields
        if fields:
            d = n.__dict__
            for f in fields:
                v = d.get(f)
                if isinstance(v, _AST):
                    if v._fields:
                        stack.append(v)
                elif isinstance(v, list):
                    for item in v:
                        if isinstance(item, _AST) and item._fields:
                            stack.append(item)
    return out, strs


def _refs(node, mods=None):
    """Names a node reaches: Name ids, attribute names, and dict reads as 'N[k]' or 'N[?]'."""
    return _refs_and_strings(node, mods)[0]


def _strings(node):
    return _refs_and_strings(node)[1]


def _call_name(v):
    """'a.b.c' of a call's function, or ''."""
    f, parts = getattr(v, "func", None), []
    while isinstance(f, ast.Attribute):
        parts.append(f.attr)
        f = f.value
    return ".".join(reversed(parts + [f.id])) if isinstance(f, ast.Name) else ""


def _registers_a_file(st, defs):
    """-> name f when `st` is a bare `f()` and f's body only loads another file and calls its `register(suite, ...)` (the
    chains of that file, which the checks of that file declare); else None. A body that does anything else relates whole."""
    v = st.value if isinstance(st, ast.Expr) else None
    if not (isinstance(v, ast.Call) and isinstance(v.func, ast.Name) and not v.args and not v.keywords):
        return None
    d = defs.get(v.func.id)
    if d is None:
        return None
    registered = False
    todo = _strip_doc(list(d.body))
    while todo:
        b = todo.pop(0)
        if isinstance(b, (ast.Import, ast.ImportFrom)):
            continue
        if isinstance(b, ast.For) and isinstance(b.target, ast.Name) and not b.orelse and isinstance(b.iter, (ast.Tuple, ast.List)) \
                and all(isinstance(e, ast.Constant) and isinstance(e.value, str) for e in b.iter.elts):
            todo = list(b.body) + todo    # the same few statements for each named file
            continue
        if isinstance(b, ast.Assign) and len(b.targets) == 1 and isinstance(b.targets[0], ast.Name) \
                and _call_name(b.value) in ("importlib.util.spec_from_file_location", "importlib.util.module_from_spec"):
            continue
        c = b.value if isinstance(b, ast.Expr) and isinstance(b.value, ast.Call) else None
        nm = _call_name(c) if c is not None else ""
        if nm.endswith(".loader.exec_module"):
            continue
        if nm.endswith(".register") and c.args and isinstance(c.args[0], ast.Name) and c.args[0].id == "suite":
            registered = True
            continue
        return None
    return v.func.id if registered else None


def _dict_call(v):
    """`dict(A, {"k": v}, **{"k2": v2}, k3=v3)` -> ([the copied non-literal arguments], [(key, value node)]) when every
    literal key is a string; None for anything else. Later keys win, as in the call."""
    if not (isinstance(v, ast.Call) and isinstance(v.func, ast.Name) and v.func.id == "dict"):
        return None
    copied, pairs = [], {}

    def lit(d):
        return isinstance(d, ast.Dict) and all(isinstance(k, ast.Constant) and isinstance(k.value, str) for k in d.keys)

    for a in v.args:
        if isinstance(a, ast.Starred):
            return None
        if lit(a):
            pairs.update((k.value, val) for k, val in zip(a.keys, a.values))
        else:
            copied.append(a)
    for kw in v.keywords:
        if kw.arg is not None:
            pairs[kw.arg] = kw.value
        elif lit(kw.value):
            pairs.update((k.value, val) for k, val in zip(kw.value.keys, kw.value.values))
        else:
            copied.append(kw.value)
    if not pairs:
        return None
    return copied, list(pairs.items())


_PARSED_AST = None      # (text, tree_or_err): single transient AST passed from Relation._imports to py_symbols
_PARSE_ERR = object()
_CAPTURE_AST = False


def _script_guard(st):
    """An equality guard with no import-time else body; other conditionals stay opaque setup."""
    if not isinstance(st, ast.If) or st.orelse:
        return False
    test = st.test
    if not (isinstance(test, ast.Compare) and len(test.ops) == len(test.comparators) == 1
            and isinstance(test.ops[0], ast.Eq)):
        return False
    a, b = test.left, test.comparators[0]
    return any(isinstance(name, ast.Name) and name.id == "__name__"
               and isinstance(value, ast.Constant) and value.value == "__main__"
               for name, value in ((a, b), (b, a)))


def _guarded_block(st):
    """A top-level `if` (not the __main__ guard) whose branches define a function or class: a block of scenes under
    `if Suite is not None:` (DirectSun's live_direct_sun_scenes.py, 2026-12-13). Another conditional stays opaque."""
    if not isinstance(st, ast.If) or _script_guard(st):
        return False
    return any(isinstance(b, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) for b in st.body + st.orelse)


def _flatten_guarded(body):
    """-> (statements, names bound in a guarded block): each guarded block's branch statements stand in its place, and
    a stub of its test (`if <test>: pass [else: pass]`) stays with the module setup, so a change to the test relates
    whole (python-guarded-block-relates-by-name)."""
    out, nested = [], set()
    for st in body:
        if not _guarded_block(st):
            out.append(st)
            continue
        out.append(ast.If(test=st.test, body=[ast.Pass()], orelse=[ast.Pass()] if st.orelse else []))
        for b in st.body + st.orelse:
            out.append(b)
            if isinstance(b, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                nested.add(b.name)
            elif isinstance(b, (ast.Assign, ast.AnnAssign)):
                for t in (b.targets if isinstance(b, ast.Assign) else [b.target]):
                    nested |= {n.id for n in ast.walk(t) if isinstance(n, ast.Name)}
    return out, nested


class _Merging(dict):
    """A symbol table in which a second binding of a name a guarded block binds (or of one of its keyed entries) joins
    the first: a change to either binding changes the symbol."""

    def __init__(self, names, start):
        super().__init__(start)
        self.names = names

    def __setitem__(self, key, val):
        if key.split("[", 1)[0] in self.names and key in self:
            was = dict.__getitem__(self, key)
            if was is not val and not val[0].startswith("module write "):     # a module write holds its old value
                val = (was[0] + "\n" + val[0], was[1] | val[1], was[2] | val[2])
        dict.__setitem__(self, key, val)


def py_symbols(text):
    """-> {symbol: (dump, refs, strings)} or None when the text does not parse. Symbols: each top-level def or class by
    name; each assignment to one name by that name, a dict literal of constant keys also key by key ('N[k]') and a
    tuple, list or set literal of strings element by element; each
    imported name; '<call f>' for a bare f() that only registers another file's chains; '<module>' for every other top-level
    statement together. The branches of a top-level `if` that defines a function or class are read as top-level
    statements, and its test is module setup; a name bound in such a block more than once (in both branches) is one
    symbol of every binding (_flatten_guarded)."""
    global _PARSED_AST
    if _PARSED_AST is not None and _PARSED_AST[0] == text:
        tree = _PARSED_AST[1]
        _PARSED_AST = None
        if tree is _PARSE_ERR:
            return None
    else:
        try:
            tree = ast.parse(text)
        except (SyntaxError, ValueError):
            return None
    out, other = {}, []
    registry = None
    if ast.get_docstring(tree, clean=False) is not None:
        out["__doc__"] = (ast.dump(tree.body[0]), set(), set())
    body, nested = _flatten_guarded(_strip_doc(tree.body))
    defs = {st.name: st for st in body if isinstance(st, ast.FunctionDef)}
    imports = [st for st in body if isinstance(st, (ast.Import, ast.ImportFrom))]
    top = _aliases(imports)
    if nested:
        out = _Merging(nested, out)
    for st in body:
        previous_registry, registry = registry, None
        if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            body = _strip_doc(list(st.body))
            dump = ast.dump(st.__class__(**dict(ast.iter_fields(st), body=body)))
            local_aliases = _aliases([st])
            mods = dict(top, **local_aliases) if local_aliases else top
            refs, strs = _refs_and_strings(st, mods)
            out[st.name] = (dump, refs, strs)
        elif isinstance(st, (ast.Assign, ast.AnnAssign)) and len(getattr(st, "targets", [st.target if
                                                                                         hasattr(st, "target") else None])) == 1:
            tgt = st.targets[0] if isinstance(st, ast.Assign) else st.target
            if (isinstance(tgt, (ast.Tuple, ast.List)) and tgt.elts and st.value is not None
                    and all(isinstance(e, ast.Name) for e in tgt.elts)):
                # `A, B = 1, 2` relates name by name; `A, B = f()` gives each name the whole value
                # (python-tuple-assignment-relates-by-name)
                v = st.value
                each = (v.elts if isinstance(v, (ast.Tuple, ast.List)) and len(v.elts) == len(tgt.elts)
                        and not any(isinstance(e, ast.Starred) for e in v.elts) else [v] * len(tgt.elts))
                for n, val in zip(tgt.elts, each):
                    refs, strs = _refs_and_strings(val, top)
                    out[n.id] = (ast.dump(val), refs, strs)
                continue
            if not isinstance(tgt, ast.Name) or st.value is None:
                if (isinstance(st, ast.Assign) and isinstance(tgt, ast.Subscript)
                        and isinstance(tgt.value, ast.Name) and tgt.value.id == previous_registry
                        and isinstance(tgt.slice, ast.Constant) and isinstance(tgt.slice.value, str)
                        and isinstance(st.value, ast.Constant)):
                    registry = previous_registry
                    key = tgt.slice.value
                    symbol = "%s[%s]" % (tgt.value.id, key)
                    old = out.get(symbol, ("", set(), {key}))
                    out[symbol] = ("module write " + old[0] + "\n" + ast.dump(st), old[1], old[2] | _strings(st.value))
                    continue
                other.append(st)
                continue
            v = st.value
            lit = _dict_call(v)
            if lit is not None:
                # `T = dict(_M, **{...})`: key by key as a dict literal; what it copies is the entry 'T[*]', which a use of
                # the whole table reaches (python-dict-call-table-relates-by-key)
                copied, pairs = lit
                out[tgt.id] = ("dict", set(), set())
                out["%s[*]" % tgt.id] = ("\n".join(ast.dump(c) for c in copied), set().union(*[_refs(c, top) for c in copied]),
                                         set())
                for k, val in pairs:
                    refs, strs = _refs_and_strings(val, top)
                    out["%s[%s]" % (tgt.id, k)] = (ast.dump(val), refs, strs | {k})
            elif isinstance(v, ast.Dict) and v.keys and all(isinstance(k, ast.Constant) and isinstance(k.value, str)
                                                            for k in v.keys):
                if all(isinstance(val, ast.Constant) for val in v.values):
                    registry = tgt.id
                out[tgt.id] = ("dict", set(), set())
                for k, val in zip(v.keys, v.values):
                    refs, strs = _refs_and_strings(val, top)
                    out["%s[%s]" % (tgt.id, k.value)] = (ast.dump(val), refs, strs | {k.value})
            elif isinstance(v, (ast.Tuple, ast.List, ast.Set)) and v.elts and all(
                    isinstance(e, ast.Constant) and isinstance(e.value, str) for e in v.elts):
                out[tgt.id] = ("dict", set(), set())         # a literal of names relates element by element
                for e in v.elts:
                    out["%s[%s]" % (tgt.id, e.value)] = ("in", {e.value} if IDENT.match(e.value) else set(), {e.value})
            else:
                refs, strs = _refs_and_strings(v, top)
                out[tgt.id] = (ast.dump(v), refs, strs)
        elif _script_guard(st):
            # Imported modules do not execute their CLI. Own scripts reach every
            # top-level symbol, including this guarded body and its dependencies.
            refs, strs = _refs_and_strings(st, top)
            previous = out.get("<main>", ("", set(), set()))
            out["<main>"] = (previous[0] + ast.dump(st), previous[1] | refs, previous[2] | strs)
        elif isinstance(st, (ast.Import, ast.ImportFrom)):
            dump = ast.dump(st)
            for a in st.names:
                nm = (a.asname or a.name).split(".")[0]
                out[nm] = (dump, _from_ref(st, a), set())
        else:
            f = _registers_a_file(st, defs)
            if f:   # its chains live in the file it loads; an added registration changes no other check
                out["<call %s>" % f] = (ast.dump(st), set(), set())
            else:
                other.append(st)
    module_refs = set().union(*(_refs(s, top) for s in imports + other))
    out["<module>"] = ("\n".join(ast.dump(s) for s in other), module_refs, set())
    if "<main>" in out:
        dump, refs, strs = out["<main>"]
        # Own scripts already reach their local bindings. Do not export a local
        # main() name into every imported module's namespace.
        out["<main>"] = (dump, refs - out.keys(), strs)
    return dict(out)


def py_changed(old, new):
    """Symbols that differ between two symbol tables (added, removed, or a different dump)."""
    return {k for k in set(old) | set(new) if (old.get(k) or (None,))[0] != (new.get(k) or (None,))[0]}


def py_file_touches(old, new, reached):
    """Reached changes and an opaque setup fault for one initialized Python module."""
    if old is None or new is None:
        return [], "does not parse at one commit"
    changed = py_changed(old, new)
    got = sorted(changed & reached)
    module_write = any(tab.get(k, ("",))[0].startswith("module write ")
                       for tab in (old, new) for k in changed)
    opaque_setup = any(tab.get("<module>", ("",))[0] for tab in (old, new))
    if "<module>" in changed or (module_write and opaque_setup):
        return got, "changed shared module setup"
    if "__doc__" in changed and any("__doc__" in tab.get("<module>", ("", (), ()))[1]
                                     for tab in (old, new)):
        got.append("__doc__ (shared module setup reads it)")
    return got, None


def own_scripts(tid, spec, paths):
    """-> the declared Python files that are the check's own script: the file named for the check, its entry or its
    scenario (scenes/<id>.py), and each file its command runs. A runner loads such a file by path and calls its
    functions by attribute (module.decide), which no import shows, so every top-level name in it is reached: an edit
    of a scene's own decide() touches its check (finding F1, design/specs/2026-12-05-in-game-acceptance-grill/
    simulation.md; item RIMMANDRAKE_FIX_RELATION_SCENE_DECIDE_EDIT_READS_UNTOUCHED). The check's own `file` with an
    `entry` is not one: its entry is the seed there, and the rest of that shared file (the module docstring Ignition's
    sc_settings read as touched, 2026-12-05) is reached only through it. An entry that is a file name (`x.py`, the check's
    own script run whole; Explosive Knockback sc_ied_flash_dust, 2026-12-13) is no seed, so its file is an own script."""
    entry = str(spec.get("entry") or "")
    stems = {s for s in (tid, entry[:-3] if entry.endswith(".py") else entry, spec.get("scenario")) if s}
    cmd = str(spec.get("command") or "").replace("\\", "/")
    entry_file = _clean(spec.get("file")) if entry and not entry.endswith(".py") else None
    return {p for p in paths if p.endswith(".py") and p != entry_file and (
        os.path.basename(p)[:-3] in stems or (cmd and _clean(p) in cmd))}


def py_reach(tables, seeds, added=frozenset(), entry=None, entry_path=None, own=frozenset()):
    """-> {path: reached symbols}: from the seeds (the check's id and entry), every top-level symbol of the declared
    Python files that a reached symbol names, to a fixed point. Anchors: a symbol named by a seed, a dict key equal to
    a seed, or a def, class or dict entry holding a seed as a string. Only an anchor's own strings count as names (the
    dispatch it makes by string: a getattr, a key); a string deeper down names nothing, or one big table would reach
    every scene in the mod. `added`: (path, 'N[k]') entries absent at the old commit; a whole-table use does not
    reach them. `own`: the check's own script files (own_scripts): every top-level symbol in them is reached."""
    seeds = {s for s in seeds if s}
    local_entry = entry if entry and entry in tables.get(entry_path, {}) else None
    if local_entry:
        seeds.discard(local_entry)
    names = set(seeds)
    strings = set(seeds)
    ids = {x for x in seeds if ROW_ID.match(x)}
    reached = {p: set() for p in tables}
    for p in own:
        for sym, (dump, refs, strs) in (tables.get(p) or {}).items():
            if sym != "<module>":
                reached[p].add(sym)
                names |= refs
                add = {x for x in strs if IDENT.match(x)}
                names |= add
                strings |= add
    grew = True
    while grew:
        grew = False
        for p, tab in tables.items():
            mod = "@%s." % os.path.basename(p)[:-3]       # 'M.x' through `import <this file> as M` reaches x here only
            for sym, (dump, refs, strs) in tab.items():
                if sym in reached[p] or sym == "<module>":
                    continue
                m = re.match(r"^(.*)\[(.*)\]$", sym)
                anchor = ((p == entry_path and sym == local_entry) or sym in seeds
                          or (dump != "dict" and bool(strs & seeds)) or bool(m and m.group(2) in seeds))
                if m:
                    n, k = m.groups()
                    keyed = sym in names or ("%s[?]" % n in names and k in strings)
                    # an entry added to a table is reached by its key only: a loop over the whole table meets one
                    # more entry, the new feature's, and that feature's own checks look it up by key
                    hit = anchor or keyed or ((n in names or mod + n in names) and (p, sym) not in added)
                else:
                    # a def that writes a row id an anchor names (row(rows, "M8_...")) makes that row: reached, though
                    # its own strings name nothing further
                    hit = anchor or sym in names or mod + sym in names or (dump != "dict" and bool(strs & ids))
                if hit:
                    reached[p].add(sym)
                    names |= refs
                    if anchor:          # an anchor's own strings name what it dispatches to (getattr, a key)
                        add = {x for x in strs if IDENT.match(x)}
                        names |= add
                        strings |= add
                        ids |= {x for x in add if ROW_ID.match(x)}
                    grew = True
    return reached


def py_setup_files(tables, reach, roots):
    """Python files whose initialization can run through the check's reads and imports."""
    paths_by_stem = {}
    for path in tables:
        paths_by_stem.setdefault(os.path.basename(path)[:-3], []).append(path)
    seen, pending = set(), list(roots | {p for p, symbols in reach.items() if symbols})
    while pending:
        path = pending.pop()
        if path in seen:
            continue
        seen.add(path)
        table = tables.get(path) or {}
        for sym in {"<module>"} | reach.get(path, set()):
            for ref in table.get(sym, ("", (), ()))[1]:
                if ref.startswith("@import:"):
                    pending.extend(paths_by_stem.get(ref.removeprefix("@import:"), ()))
    return seen


# ---- JSON, by object ------------------------------------------------------------------------------------------------

def _find(obj, seeds, path=()):
    """Every (path, object) in a JSON tree whose "id" is a seed or whose dict key is a seed."""
    out = []
    if isinstance(obj, dict):
        if obj.get("id") in seeds:
            out.append((path, obj))
        for k, v in obj.items():
            if k in seeds:
                out.append((path + (k,), v))
            else:
                out.extend(_find(v, seeds, path + (k,)))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            out.extend(_find(v, seeds, path + (i,)))
    return out


def json_touches(old_text, new_text, seeds):
    """-> True/False when the file holds the check's object at either commit (its change decides), None when it does
    not (the file relates whole)."""
    try:
        old = json.loads(old_text) if old_text is not None else None
        new = json.loads(new_text) if new_text is not None else None
    except ValueError:
        return None
    a = [json.dumps(o, sort_keys=True) for _, o in _find(old, seeds)] if old is not None else []
    b = [json.dumps(o, sort_keys=True) for _, o in _find(new, seeds)] if new is not None else []
    if not a and not b:
        return None
    return a != b


# ---- C#, by member and by scene section -----------------------------------------------------------------------------
# One proof file can hold every scene of a mod (ExplosiveKnockback RM_KnockbackProof.cs: 2,832 lines, one `case
# "<entry>":` section per scene). Related by file, one scene's edit sent all 54 scene checks of visit 5 back
# (2026-11-23). A lexical read, no compiler: a file it cannot read relates whole.

CS_WORD = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
CS_TYPE_KW = ("class", "struct", "interface", "enum", "record")
# Unity calls these by name on a MonoBehaviour; nothing in the file names them
UNITY_MESSAGES = {"Awake", "Start", "Update", "LateUpdate", "FixedUpdate", "OnGUI", "OnDestroy", "OnEnable",
                  "OnDisable", "OnApplicationQuit", "OnApplicationFocus", "OnApplicationPause"}
CS_LIST_TOKENS = {"new", "string"}
CS_SPACE = re.compile(r"\s*")
CS_LABEL = re.compile(r"(case\b[^:;{}]*|default\s*):")


def cs_mask(text):
    """-> (code, plain, strings) or None when a comment or a literal does not close. code: the text with comments and
    the contents of string and char literals blanked (same length, newlines kept; an interpolation hole stays code);
    plain: the text with comments alone blanked; strings: [(position, value)] of each string literal."""
    n = len(text)
    code, plain = list(text), list(text)
    strings = []

    def blank(buf, a, b):
        for k in range(a, b):
            if buf[k] != "\n":
                buf[k] = " "

    def simple(j):
        """A regular string from the quote at j: -> its end (after the closing quote), or -1."""
        k = j + 1
        while k < n and text[k] != '"':
            if text[k] == "\n":
                return -1
            k += 2 if text[k] == "\\" else 1
        return k + 1 if k < n else -1

    i = 0
    while i < n:
        c = text[i]
        if text.startswith("//", i):
            j = text.find("\n", i)
            j = n if j < 0 else j
            blank(code, i, j)
            blank(plain, i, j)
            i = j
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            if j < 0:
                return None
            blank(code, i, j + 2)
            blank(plain, i, j + 2)
            i = j + 2
        elif c == "'":
            j = i + 1
            j = text.find("'", j + 2 if j < n and text[j] == "\\" else j + 1)
            if j < 0 or j - i > 12:
                return None
            blank(code, i + 1, j)
            i = j + 1
        elif c == '"' or (c in "$@" and re.match(r'[$@]{1,2}"', text[i:i + 3])):
            pre = re.match(r'[$@]{0,2}', text[i:i + 2]).group(0)
            q = i + len(pre)
            if "@" not in pre and text.startswith('"""', q):   # a raw literal (@""" is a verbatim one opening on "")
                j = text.find('"""', q + 3)
                if j < 0:
                    return None
                strings.append((i, text[q + 3:j]))
                blank(code, q + 1, j + 2)
                i = j + 3
                continue
            verb, interp = "@" in pre, "$" in pre
            k, val = q + 1, []
            while True:
                if k >= n:
                    return None
                ch = text[k]
                if verb and ch == '"':
                    if text.startswith('""', k):
                        val.append('"')
                        blank(code, k, k + 2)
                        k += 2
                        continue
                    break
                if not verb and ch == '"':
                    break
                if not verb and ch == "\n":
                    return None
                if not verb and ch == "\\":
                    val.append(text[k:k + 2])
                    blank(code, k, k + 2)
                    k += 2
                    continue
                if interp and ch == "{":
                    if text.startswith("{{", k):
                        blank(code, k, k + 2)
                        k += 2
                        continue
                    depth, k = 1, k + 1                         # a hole: code, its own strings blanked
                    while k < n and depth:
                        if text[k] == '"':
                            e = simple(k)
                            if e < 0:
                                return None
                            blank(code, k + 1, e - 1)
                            k = e
                            continue
                        depth += {"{": 1, "}": -1}.get(text[k], 0)
                        k += 1
                    if depth:
                        return None
                    continue
                val.append(ch)
                blank(code, k, k + 1)
                k += 1
            strings.append((i, "".join(val)))
            i = k + 1
        else:
            i += 1
    return "".join(code), "".join(plain), strings


def _pairs(code, open_c, close_c):
    st, out = [], {}
    for i, ch in enumerate(code):
        if ch == open_c:
            st.append(i)
        elif ch == close_c:
            if not st:
                return None
            out[st.pop()] = i
    return out if not st else None


class CsUnit:
    __slots__ = ("key", "name", "kind", "spans", "parent", "labels", "flags", "text", "refs", "strs", "static", "calls",
                 "arity", "head")

    def __init__(self, key, name, kind, a, b, parent):
        self.key, self.name, self.kind, self.spans, self.parent = key, name, kind, [(a, b)], parent
        self.labels, self.flags, self.static = set(), set(), False
        self.calls, self.arity, self.head = {}, (0, float("inf")), None


def _strip_attrs(code, a, b, sq):
    """-> (start after any leading [attribute] sections, had one)."""
    had = False
    while True:
        m = CS_SPACE.match(code, a, b)
        a = m.end()
        if a < b and code[a] == "[" and a in sq and sq[a] < b:
            a, had = sq[a] + 1, True
        else:
            return a, had


_ARITIES = {}     # every arity set a parse holds, one object each: a few dozen distinct sets stand for every call word


def _shared_arities(ns):
    fs = frozenset(ns)
    return _ARITIES.setdefault(fs, fs)


def py_imports(txt):
    """The names a Python text imports (its modules' parts and the names taken from them); none for no text."""
    global _PARSED_AST
    names = set()
    if not txt:
        return names
    try:
        tree = ast.parse(txt)
    except (SyntaxError, ValueError):
        if _CAPTURE_AST:
            _PARSED_AST = (txt, _PARSE_ERR)
        return names
    if _CAPTURE_AST:
        _PARSED_AST = (txt, tree)
    for n in _iter_imports(tree.body):
        names.update(_import_names(n))
    return names


def cs_units(text):
    """-> {key: CsUnit} or None when the file cannot be read. Units: each member of each type (by name and signature),
    each nested type's own head, each section of each switch (by its labels; stacked labels are one section), each
    element of a string-literal list field ('N[value]'), and '<file>' (usings, namespace heads, anything unnamed)."""
    m = cs_mask(text)
    if m is None:
        return None
    code, plain, strings = m
    br, pa, sq = _pairs(code, "{", "}"), _pairs(code, "(", ")"), _pairs(code, "[", "]")
    if br is None or pa is None or sq is None:
        return None
    units = {}
    filed = CsUnit("<file>", "<file>", "file", 0, 0, None)
    filed.spans = []
    units["<file>"] = filed

    def add(u):
        k, i = u.key, 1
        while u.key in units:
            i += 1
            u.key = "%s#%d" % (k, i)
        units[u.key] = u
        return u

    def flat(a, b):
        """code[a:b] with each bracketed group's inside cut: a parameter's default (`string stuff = null`) is not an
        initializer of the member."""
        out, i = [], a
        while i < b:
            ch = code[i]
            if ch in "([" and (pa if ch == "(" else sq).get(i, b) < b:
                out.append("()" if ch == "(" else "[]")
                i = (pa if ch == "(" else sq)[i] + 1
                continue
            out.append(ch)
            i += 1
        return "".join(out)

    def items(a, b):
        """Top-level items of a body [a, b): (start, end, brace) -- brace the position of the item's own body '{'."""
        out, i, s = [], a, a
        while i < b:
            ch = code[i]
            if ch == ";":
                out.append((s, i + 1, None))
                s = i + 1
            elif ch == "{":
                head = flat(s, i)
                j = br[i]
                if re.search(r"(?<![=!<>])=(?![=>])|=>", head):     # an initializer: the item ends at its ';'
                    i = j + 1
                    continue
                out.append((s, j + 1, i))
                s = i = j + 1
                continue
            elif ch in "([":
                i = (pa if ch == "(" else sq)[i] + 1
                continue
            i += 1
        if code[s:b].strip():
            out.append((s, b, None))
        return out

    def body(a, b, prefix, parent, is_type):
        for s, e, brace in items(a, b):
            if not code[s:e].strip():
                continue
            hs, attr = _strip_attrs(code, s, e, sq)
            head = code[hs:brace if brace is not None else e]
            words = CS_WORD.findall(head)
            paren = head.find("(")
            mk = re.search(r"\b(class|struct|interface|enum|record)\b", head)
            if mk and paren >= 0 and mk.start() > paren:
                mk = None                                          # `where T : class` in a method's head
            if "namespace" in words or words[:1] == ["using"] or (not is_type and not mk):
                filed.spans.append((s, brace + 1 if brace is not None and "namespace" in words else e))
                if brace is not None and "namespace" in words:
                    filed.spans.append((br[brace], br[brace] + 1))
                    body(brace + 1, br[brace], prefix, parent, False)
                continue
            if mk and brace is not None and mk.group(1) != "enum":
                tw = CS_WORD.findall(head[mk.end():])
                nm = tw[0] if tw else "<anon>"
                u = add(CsUnit(prefix + nm, nm, "type", s, brace + 1, parent))
                u.spans.append((br[brace], br[brace] + 1))
                if attr:
                    u.flags.add("attribute")
                body(brace + 1, br[brace], prefix + nm + "/", u, True)
                continue
            cut = re.search(r"\(|(?<![=!<>])=(?![=>])|=>|\{|;", head)
            tok = cut.group(0) if cut else ";"
            bw = CS_WORD.findall(head[:cut.start()] if cut else head)
            nm = bw[-1] if bw else "<anon>"
            if mk:                                                 # an enum: one unit
                tw = CS_WORD.findall(head[mk.end():])
                nm, tok = (tw[0] if tw else "<anon>"), "enum"
            sig, p = "", None
            if tok == "(":
                p = hs + cut.start()
                sig = "(%s)" % " ".join(code[p + 1:pa.get(p, p)].split())
            kind = "method" if tok == "(" else "field"
            u = add(CsUnit(prefix + nm + sig, nm, kind, s, e, parent))
            if kind == "method":
                u.head, u.arity = p, params_range(p + 1, pa.get(p, p))
            if attr:
                u.flags.add("attribute")
            if "override" in words or (kind == "method" and nm in UNITY_MESSAGES):
                u.flags.add("called by the engine")
            if nm == "<anon>":
                u.flags.add("unnamed")
            # shared storage: a static field or auto-property, not a computed property (`static Map Map => ...`)
            u.static = (kind == "field" and "static" in words and "const" not in words and tok != "=>" and
                        (brace is None or not re.sub(r"\b(get|set|init|private|protected|internal)\b|[\s;]", "",
                                                     code[brace + 1:br[brace]])))
            if kind == "field" and tok == "=" and "const" not in words and "static" not in words:
                u.flags.add("instance initializer")
            if kind == "field" and tok == "=":
                init = code[hs + cut.end():e]
                rest = set(CS_WORD.findall(init)) - CS_LIST_TOKENS
                lits = [(p, v) for p, v in strings if hs + cut.end() <= p < e]
                if lits and not rest and not re.sub(r'[\s{}\[\],;"$@]', "", init):
                    for p, v in lits:                               # a string list relates element by element
                        q2 = p + len(re.match(r'[$@]*', code[p:p + 2]).group(0))
                        add(CsUnit("%s[%s]" % (u.key, v), v, "elem", p, code.index('"', q2 + 1) + 1, u))
            if kind == "method" and brace is not None:
                switches(brace + 1, br[brace], u.key, u)

    def switches(a, b, prefix, parent):
        """Each switch statement in [a, b) that no deeper switch holds, its sections as children of parent."""
        for mm in re.finditer(r"\bswitch\s*\(", code[a:b]):
            p = a + mm.end() - 1
            q = pa.get(p)
            if q is None:
                continue
            r = CS_SPACE.match(code, q + 1).end()
            if r >= b or code[r] != "{":
                continue
            if any(a2 <= r < b2 for u2 in units.values() if u2.parent is parent and u2.kind == "case"
                   for a2, b2 in u2.spans):
                continue                                           # a deeper switch: its section reads it
            end, labels, i = br[r], [], r + 1
            while i < end:
                ch = code[i]
                if ch == "{":
                    i = br[i] + 1
                    continue
                if ch == "(":
                    i = pa[i] + 1
                    continue
                lm = CS_LABEL.match(code, i)
                if lm and not re.match(r"[A-Za-z0-9_.]", code[i - 1]):   # `goto case "x";` ends on ';', no label
                    labels.append((i, lm.end()))
                    i = lm.end()
                    continue
                i += 1
            groups, made = [], []
            for ls, le in labels:
                if groups and not code[groups[-1][-1][1]:ls].strip():
                    groups[-1].append((ls, le))
                else:
                    groups.append([(ls, le)])
            for g, grp in enumerate(groups):
                gs = grp[0][0]
                ge = groups[g + 1][0][0] if g + 1 < len(groups) else end
                labs = set()
                for ls, le in grp:
                    vals = [v for pp, v in strings if ls <= pp < le]
                    labs.update(vals or [" ".join(code[ls:le].split())])
                u = add(CsUnit("%s/case:%s" % (prefix, "|".join(sorted(labs))), "", "case", gs, ge, parent))
                u.labels = labs
                made.append((u, grp[-1][1]))
            for u, after in made:
                if falls_out(after, u.spans[0][1]):
                    u.flags.add("falls out")
                switches(after, u.spans[0][1], u.key, u)
            if parent is not None and parent.kind == "method" and made and lone_top(a, b, p) and plain_tail(end + 1, b):
                tail = add(CsUnit("%s/after switch" % prefix, "", "case", end + 1, b, parent))
                tail.flags.add("after switch")

    def args(i, j):
        """The count of arguments in code[i:j] (inside a call's parentheses), or None when unsure (a `<` may be a
        generic's comma)."""
        if not code[i:j].strip():
            return 0
        if "<" in code[i:j]:
            return None
        n, k = 1, i
        while k < j:
            ch = code[k]
            if ch in "([{":
                q = (pa if ch == "(" else sq if ch == "[" else br).get(k)
                if q is None or q >= j:
                    return None
                k = q + 1
                continue
            n += ch == ","
            k += 1
        return n

    def params_range(i, j):
        """(fewest, most) arguments a method whose parameter list is code[i:j] takes; (0, inf) when unsure."""
        whole = (0, float("inf"))
        if not code[i:j].strip():
            return (0, 0)
        if "<" in code[i:j] or "[" in code[i:j]:
            return whole
        parts = code[i:j].split(",") if "(" not in code[i:j] and "{" not in code[i:j] else None
        if parts is None:
            return whole
        if any(re.match(r"\s*params\b", x) for x in parts):
            return whole
        return (sum("=" not in x for x in parts), len(parts))

    def calls(own, head):
        """{word: the argument counts it is called with} over the spans `own`; None for an occurrence that is no plain
        call (a method group, a generic call, unsure). head: a method's own '(' (its name before it is no call)."""
        out = {}
        for a, b in own:
            for m in CS_WORD.finditer(code, a, b):
                q = CS_SPACE.match(code, m.end()).end()
                if head is not None and q == head:
                    continue
                n = args(q + 1, pa[q]) if q < len(code) and code[q] == "(" and q in pa else None
                out.setdefault(sys.intern(m.group(0)), set()).add(n)
        return {w: _shared_arities(ns) for w, ns in out.items()}

    CONTROL = re.compile(r"\s*(?:else\s+)?(?:if|else|for|foreach|while|do|try|catch|finally|lock|using|checked|unchecked"
                         r"|unsafe|fixed)\b")

    def falls_out(a, b):
        """True unless the section [a, b) surely ends its method: its last statement at its own level (or in the one
        bare block it ends with) is `return` or `throw`, and it holds no break, goto, continue or yield (each may leave
        the switch). Unsure is True."""
        if re.search(r"(?<![A-Za-z0-9_])(?:break|goto|continue|yield)(?![A-Za-z0-9_])", code[a:b]):
            return True
        i, start, last, bare = a, a, None, None
        while i < b:
            ch = code[i]
            if ch in "([{":
                j = (pa if ch == "(" else sq if ch == "[" else br).get(i)
                if j is None or j >= b:
                    return True
                if ch == "{" and not code[start:i].strip():          # a bare block: a statement of its own
                    bare, start = (i + 1, j), j + 1
                elif ch == "{" and CONTROL.match(flat(start, i)):    # if/else/try ... { }: the statement ends here
                    bare, start, last = None, j + 1, None
                i = j + 1
                continue
            if ch == ";":
                last, start, bare = (start, i), i + 1, None
            i += 1
        if code[start:b].strip():
            return True
        if bare is not None:
            return falls_out(*bare)
        if last is None:
            return True
        return not re.match(r"\s*(?:return|throw)(?![A-Za-z0-9_])", code[last[0]:last[1]])

    def lone_top(a, b, p):
        """True when the switch whose '(' is at p is the one switch of the method body [a, b) and stands at its top
        level (no block of the body holds it)."""
        if any(a <= k < p and v > p for k, v in br.items()):
            return False
        tops = [m.start() + a for m in re.finditer(r"(?<![A-Za-z0-9_])switch\s*\(", code[a:b])
                if not any(a <= k < m.start() + a and v > m.start() + a for k, v in br.items())]
        return len(tops) == 1

    def plain_tail(a, b):
        """True when the code [a, b) after a switch holds only plain statements and control blocks: no lambda, no local
        function (a section before it may call one), no switch."""
        if "=>" in code[a:b] or re.search(r"(?<![A-Za-z0-9_])switch(?![A-Za-z0-9_])", code[a:b]):
            return False
        for m in re.finditer(r"\{", code[a:b]):
            q = a + m.start()
            h = max(code.rfind(";", a, q), code.rfind("{", a, q), code.rfind("}", a, q)) + 1
            if not CONTROL.match(flat(max(h, a), q)):
                return False
        return True

    body(0, len(code), "", None, False)
    kids = {}
    for u in units.values():
        if u.parent is not None:
            kids.setdefault(u.parent.key, []).extend(u.spans)
    for u in units.values():
        own = []
        for a, b in u.spans:
            cut = sorted((x, y) for x, y in kids.get(u.key, []) if a <= x < b)
            p = a
            for x, y in cut:
                own.append((p, x))
                p = max(p, y)
            own.append((p, b))
        literals = [v for p, v in strings if any(a <= p < b for a, b in own)]
        significant_spaces = [(i, v) for i, v in enumerate(literals) if " ".join(v.split()) != v]
        u.text = " ".join(" ".join(plain[a:b].split()) for a, b in own)
        if significant_spaces:
            u.text += "\0" + repr(significant_spaces)
        u.refs = {sys.intern(w) for a, b in own for w in CS_WORD.findall(code[a:b])}
        u.calls = calls(own, u.head)
        u.strs = set(literals)
    # the nested helpers reach each other through their cells, a cycle that held the text and every unit until a cyclic
    # collection: emptied here, the parse is freed by its last reference (a relation drops each old commit's parses)
    del add, flat, items, body, switches, args, params_range, falls_out, lone_top, plain_tail
    return units


def cs_changed(old, new):
    """Unit keys that differ between two readings (added, removed, or different own text)."""
    return {k for k in set(old) | set(new) if (old.get(k).text if k in old else None) !=
            (new.get(k).text if k in new else None)}


def cs_reach(units, seeds, owned, added=frozenset(), names_only=False):
    """-> (reached keys, anchored): from the seeds (the check's id and entry). A case section is reached by a label
    that is a seed or a string a reached section or method holds (`goto case "x"`), or with its method when no check's
    seed labels it (owned: every check's seeds); a member by its name; a string-list element by its value, or with its
    list when it was there before (added: the elements new at this commit, reached by their value only); a unit's
    parents with it; the code after a method's switch only when the method is called by name (an overload's count of
    arguments decides) or a reached section of the switch can fall out. names_only: the seeds are member names (the words a check reaches in another file), never strings
    or labels: a word like `x` is no `case "x":` and no string a method holds, and a member counts only when its type's
    name is reached too."""
    names, strs = set(seeds), (set() if names_only else set(seeds))
    reached, anchored, grew, direct, called = set(), False, True, set(), {w: {None} for w in seeds}
    sections, overloads = {}, {}
    for u in units.values():
        if u.kind == "case" and u.parent is not None and "after switch" not in u.flags:
            sections.setdefault(u.parent.key, []).append(u)
        if u.kind == "method":
            overloads[u.name] = overloads.get(u.name, 0) + 1

    def is_called(u):
        """A call of method u by name: its name with a fitting count of arguments when an overload shares the name."""
        got = called.get(u.name)
        if not got:
            return False
        lo, hi = u.arity
        return overloads.get(u.name, 0) < 2 or any(n is None or lo <= n <= hi for n in got)
    while grew:
        grew = False
        for k, u in units.items():
            if u.kind == "file" or (k in reached and (u.kind != "method" or k in direct)):
                continue                        # a method reached as a section's parent may yet be called by name
            if "after switch" in u.flags:      # runs when its method is called by name, or a reached section falls out
                anchor = False
                hit = u.parent.key in reached and (u.parent.key in direct or any(
                    c.key in reached and "falls out" in c.flags for c in sections.get(u.parent.key, ())))
            elif u.kind == "case":
                hit = bool(u.labels & strs) or (not (u.labels & owned) and u.parent is not None
                                                and u.parent.key in reached)
                anchor = bool(u.labels & seeds)
            elif u.kind == "elem" and names_only:               # the word `none` is no element "none"
                anchor = False
                hit = u.parent.key in reached and k not in added
            elif u.kind == "elem":
                anchor = u.name in seeds
                hit = anchor or (u.parent.name in names and k not in added)
            else:
                anchor = u.name in seeds or (u.kind == "method" and not names_only and bool(u.strs & seeds))
                hit = anchor or u.name in names
                if names_only and hit and u.kind != "type":     # `live` of RM_FrameProbe is not any `live`: its type too
                    t = u.parent
                    while t is not None and t.kind != "type":
                        t = t.parent
                    hit = anchor = t is None or t.name in names
            if not hit:
                continue
            if u.kind == "method":
                if anchor or is_called(u):                      # called by name, not only its sections' parent
                    direct.add(k)
                if k in reached:
                    grew = grew or k in direct
                    continue
            anchored = anchored or anchor
            p = u
            while p is not None:
                if p.key not in reached:
                    reached.add(p.key)
                    names |= p.refs
                    for w, ns in (p.calls or {}).items():      # a method's name in its own head is no call of it
                        called.setdefault(w, set()).update(ns)
                    if p.kind in ("case", "method"):
                        strs |= p.strs
                p = p.parent
            grew = True
    return reached, anchored


# ---- the relation ---------------------------------------------------------------------------------------------------

def _srchash_hashes(text, mod, root=None):
    """{C# file a DLL is compiled from, repo-relative: its hash}, from its .srchash (paths relative to Source/)."""
    out = {}
    base = mod_root(mod, root) + "/Source"
    for ln in (text or "").splitlines():
        if ln.startswith("#") or " " not in ln:
            continue
        h, rel = ln.split(" ", 1)
        out[os.path.normpath(os.path.join(base, rel.strip())).replace("\\", "/")] = h
    return out


def compiled(git, mod, sha):
    """{repo path: hash}: every C# file the mod's DLLs were compiled from at the commit, by its .srchash files."""
    out = {}
    folder = mod_root(mod, git.root) + "/Assemblies/"
    names = git.names(sha, folder)
    for p in names or ():       # None: git cannot list it; empty: the mod has no Assemblies folder at the commit
        if p.endswith(".srchash") and "/" not in p[len(folder):]:
            for f, h in _srchash_hashes(git.show(sha, p), mod, git.root).items():
                out[f] = "%s %s" % (out[f], h) if f in out else h       # a file two DLLs share
    git.want(sha, [f for f in out if in_repo(f)])
    return out


def scope(git, mod, sha, specs):
    """The paths a change is read under: the mod's source, its design folder, every path a check declares, and every
    C# file the mod's DLLs are compiled from."""
    paths = {mod_root(mod, git.root), "design/concepts/%s" % mod} | set(mod_scopes(mod, git.root))
    for s in specs.values():
        paths.update(declared(s, mod, git.root)[0])
    git.want(sha, [p for p in paths if in_repo(p)] + ["design/concepts/%s/version/test_table.json" % mod])
    paths.update(compiled(git, mod, sha))
    return sorted(p for p in paths if in_repo(p))


BLOB_KINDS = ("csblob", "symsblob", "importsblob")     # a relation's reads kept per file content (git blob)


class Relation:
    """The change relation of one mod's test table, read at commit NEW. `touches(id, old)` answers one check."""

    def __init__(self, root, mod, tests, new=None, runner=subprocess.run, old_tests=None, compare_mod_lists=False):
        self.root, self.mod, self.tests = root, mod, dict(tests)
        self.git = Git(root, runner)
        self.new = self.git.rev(new or "HEAD")
        self._scope = {}
        self._py = {}
        self.old_tests = old_tests          # {old sha: {id: spec}} for a test; else read from git
        self._redrawn = {}                  # {old sha: media files whose bytes alone changed} (media_redrawn)
        self.compare_mod_lists = compare_mod_lists
        self._evidence = None
        self._ast_tmp = {}
        self._blob_disk = _blob_disk_slot(root, runner)
        self._blob_pruned = False
        self.declare(read_declarations(os.path.join(root, DECLARATIONS % mod)))

    def declare(self, d):
        self.extra, self.left_out_why, self.scene_check_off = d
        self._scope = {}                # the change is listed under what the checks declare, exercises.json included

    def drop(self, o, nxt=None):
        """Forget what was read and parsed at old commit `o` once every row on it is related, keeping the contents that
        the commit now or the next old commit `nxt` also holds: the relation then holds the commit now and one old commit,
        never one copy of each content its rows' commits hold (RIMMANDRAKE_SLIM_TICK_MEMORY_AGAIN_EVERY_TICK_AT_ONE_GIG:
        FlowWorks' rows on 19 old commits held 406 MB of parsed C# and texts)."""
        if not o or o == self.new:
            return
        keep = set()
        for sha in (self.new, nxt):
            m = self.git.tree(sha, mod_root(self.mod, self.root) + "/") if sha else None
            if m is not None:       # a tree git cannot list keeps nothing: a later read of its files asks git again
                keep.update(m.values())
        for k in [k for k in self._py if isinstance(k, tuple) and (o in k or (k[0] in BLOB_KINDS and k[1] not in keep))]:
            del self._py[k]
        self._ast_tmp.clear()
        self._redrawn.pop(o, None)
        self.git.drop(o, keep)

    def _scope_for(self, old):
        if old not in self._scope:
            # exercises.json declares too: FlowWorks' 22 in-game checks name the bridge file there, outside the mod
            specs = {t: dict(s or {}, exercises=self._declared_exercises(t, s or {})) for t, s in self.tests.items()}
            self._scope[old] = sorted(set(scope(self.git, self.mod, self.new, specs)) |
                                      set(scope(self.git, self.mod, old, specs)))
        return self._scope[old]

    def change(self, old):
        """Files changed between OLD and NEW in the mod's scope, or None when git cannot say."""
        o = self.git.rev(old)
        if not o or not self.new:
            return None
        return self.git.changed(o, self.new, self._scope_for(o))

    def media_redrawn(self, old):
        """-> the media files under the mod (MEDIA_EXT: textures, sounds, video) whose bytes changed between OLD and NEW
        and that stand at the same path at both commits; an added, removed or renamed one is not in it. A whole-mod check
        does not rerun for these alone (media-bytes-alone-touch-no-whole-mod-check). git unable to say: an empty set."""
        if old not in self._redrawn:
            self.git.note(self.new, mod_root(self.mod, self.root))
            self.git.note(old, mod_root(self.mod, self.root))
            out = self.git._git("diff", "--no-renames", "--name-only", "--diff-filter=M", old, self.new, "--",
                                mod_root(self.mod, self.root))
            names = (out.decode("utf-8", "replace") if isinstance(out, bytes) else out or "").splitlines()
            self._redrawn[old] = frozenset(f for f in names if f.lower().endswith(MEDIA_EXT))
        return self._redrawn[old]

    def unshipped(self, path):
        """True when the mod's .hashignore at NEW lists the path: a file that never ships and never changes what the mod
        does, so the mod hash (modcheck/status.py mod_hash, same grammar) leaves it out. A mod without the file: False."""
        if not hasattr(self, "_ignore"):
            txt = self.git.show(self.new, mod_root(self.mod, self.root) + "/.hashignore") if self.new else None
            self._ignore = [l.split("#")[0].strip() for l in (txt or "").splitlines() if l.split("#")[0].strip()]
        root = mod_root(self.mod, self.root) + "/"
        if not path.startswith(root):
            return False
        rel = path[len(root):]
        return any(rel == g or rel.startswith(g.rstrip("/") + "/") or (g.endswith("*") and rel.startswith(g[:-1]))
                   for g in self._ignore)

    def _table_at(self, old):
        if self.old_tests is not None:
            return self.old_tests.get(old)
        txt = self.git.show(old, "design/concepts/%s/version/test_table.json" % self.mod)
        try:
            t = json.loads(txt) if txt else None
        except ValueError:
            return None
        t = (t or {}).get("tests")
        if isinstance(t, list):
            t = {x.get("id"): x for x in t if isinstance(x, dict)}
        return t

    def _blob_of(self, sha, path):
        """The file's blob id at the commit from one `ls-tree` of the mod (None outside the mod or when git cannot say)."""
        if sha and path.startswith(mod_root(self.mod, self.root) + "/"):
            self.git.tree(sha, mod_root(self.mod, self.root) + "/")
        return self.git.blob(sha, path)

    def _blob_disk_get(self, kind, bid):
        """-> (True, parsed) on a valid kept blob parse on disk, else (False, None)."""
        if self._blob_disk is None or not (isinstance(bid, str) and FULL_SHA.match(bid)):
            return False, None
        bdir, ver = self._blob_disk
        path = os.path.join(bdir, "%s_%s.json" % (kind, bid))
        try:
            with open(path, "rb") as f:
                e = json.loads(zlib.decompress(f.read()).decode("utf-8"))
            if not isinstance(e, dict) or e.get("v") != ver or e.get("k") != kind or e.get("b") != bid:
                return False, None
            val, ok = _decode_blob(kind, e.get("d"))
            if not ok:
                return False, None
            try:
                if time.time() - os.path.getmtime(path) > DISK_KEEP_S / 3:
                    os.utime(path, None)
            except OSError:
                pass
            return True, val
        except (OSError, ValueError, KeyError, TypeError, zlib.error):
            return False, None

    def _blob_disk_put(self, kind, bid, val):
        """Keep one parsed blob on disk for later processes; a write fault never costs the answer."""
        if self._blob_disk is None or not (isinstance(bid, str) and FULL_SHA.match(bid)):
            return
        bdir, ver = self._blob_disk
        path = os.path.join(bdir, "%s_%s.json" % (kind, bid))
        tmp = "%s.%d.tmp" % (path, os.getpid())
        try:
            payload = {"v": ver, "k": kind, "b": bid, "d": _encode_blob(kind, val)}
            raw = zlib.compress(json.dumps(payload, separators=(",", ":")).encode("utf-8"), 1)
            os.makedirs(bdir, exist_ok=True)
            with open(tmp, "wb") as f:
                f.write(raw)
            os.replace(tmp, path)
            if not self._blob_pruned:
                self._blob_pruned = True
                now = time.time()
                for n in os.listdir(bdir):
                    q = os.path.join(bdir, n)
                    try:
                        if now - os.path.getmtime(q) > DISK_KEEP_S:
                            os.remove(q)
                    except OSError:
                        pass
        except (OSError, TypeError, ValueError):
            try:
                if os.path.exists(tmp):
                    os.remove(tmp)
            except OSError:
                pass

    def _per_blob(self, kind, sha, path, make):
        """make(text, bid) of the file at the commit, made once per content (git blob) across processes and in a relation:
        a scene script that no commit changed is parsed once, however many old commits the rows stand on."""
        k = (kind, sha, path)
        if k not in self._py:
            bid = self._blob_of(sha, path)
            bk = (kind + "blob", bid)
            if bid is not None and bk in self._py:
                self._py[k] = self._py[bk]
            else:
                hit, val = self._blob_disk_get(kind, bid) if bid is not None else (False, None)
                if hit:
                    self._py[k] = val
                else:
                    txt = self.git.show(sha, path)
                    self._py[k] = make(txt, bid)
                    if bid is not None and txt is not None:
                        self._blob_disk_put(kind, bid, self._py[k])
                if bid is not None:
                    self._py[bk] = self._py[k]
        return self._py[k]

    def _syms(self, sha, path):
        def _make(txt, bid):
            global _PARSED_AST
            if txt is None:
                return {}
            cached = self._ast_tmp.pop(bid, None) if bid is not None else None
            if cached is not None and cached[0] == txt:
                _PARSED_AST = cached
                try:
                    return py_symbols(txt)
                finally:
                    _PARSED_AST = None
            return py_symbols(txt)
        return self._per_blob("syms", sha, path, _make)

    def _mod_py(self, sha):
        """{module stem: [repo paths]} of the mod's Python files at the commit."""
        k = ("ls", sha)
        if k not in self._py:
            m = {}
            for f in self.git.names(sha, mod_root(self.mod, self.root) + "/") or []:
                if f.endswith(".py"):
                    m.setdefault(os.path.basename(f)[:-3], []).append(f)
            self._py[k] = m
        return self._py[k]

    def py_closure(self, files, old):
        """The mod's own Python files that the declared ones import, to a fixed point, at either commit (a cheap
        static read that fills a declaration: a scene script's own modules)."""
        seen = set()
        todo = list(files)
        while todo:
            f = todo.pop()
            if f in seen:
                continue
            seen.add(f)
            for sha in (self.new, old):
                stems = self._mod_py(sha)
                for nm in self._imports(sha, f):
                    todo.extend(stems.get(nm, []))
        return seen - set(files)

    def _imports(self, sha, f):
        """The names a Python file imports at a commit, parsed once per blob (python-imports-read-once-per-commit and
        python-blob-is-parsed-once-for-imports-and-symbols)."""
        def _make(txt, bid):
            global _CAPTURE_AST, _PARSED_AST
            if bid is None or len(self._ast_tmp) >= 16:
                return py_imports(txt)
            _PARSED_AST = None
            _CAPTURE_AST = True
            try:
                got = py_imports(txt)
                if _PARSED_AST is not None and _PARSED_AST[0] is txt:
                    self._ast_tmp[bid] = _PARSED_AST
                return got
            finally:
                _CAPTURE_AST = False
                _PARSED_AST = None
        return self._per_blob("imports", sha, f, _make)

    def _cs(self, sha, path):
        """The C# units of a file at a commit, parsed once per file content (git blob) across processes and in a relation,
        so the units held follow the distinct contents, not the commits the rows stand on; None when absent or unreadable."""
        k = ("cs", sha, path)
        if k not in self._py:
            if sha and path.startswith(mod_root(self.mod, self.root) + "/"):
                self.git.tree(sha, mod_root(self.mod, self.root) + "/")    # one read of the mod's tree names each file's blob
            bid = self.git.blob(sha, path)
            bk = ("csblob", bid)
            if bid is not None and bk in self._py:
                self._py[k] = self._py[bk]
                return self._py[k]
            store, sk = _shared("cs", self.root, self.git.run, sha, path)
            if store is not None and sk in store:
                self._py[k] = store[sk]
            else:
                hit, val = self._blob_disk_get("cs", bid) if bid is not None else (False, None)
                if hit:
                    self._py[k] = val
                    if store is not None:
                        store[sk] = val
                else:
                    txt = self.git.show(sha, path)
                    self._py[k] = cs_units(txt) if txt is not None else None
                    if bid is not None and txt is not None:
                        self._blob_disk_put("cs", bid, self._py[k])
                    if store is not None and txt is not None:
                        store[sk] = self._py[k]
            if bid is not None and self._py[k] is not None:
                self._py[bk] = self._py[k]
        return self._py[k]

    def _owned(self):
        """Every check's seeds (id and entry): a case section no seed labels runs with its method, for every check."""
        if not hasattr(self, "_owned_seeds"):
            self._owned_seeds = {x for t, s in self.tests.items() for x in (t, (s or {}).get("entry")) if x}
        return self._owned_seeds

    def _cs_reach(self, sha, path, seeds, old=None, names_only=False):
        """cs_reach at a commit; old: the commit before, whose absence of a string-list element makes it added."""
        k = ("csreach", sha, path, tuple(sorted(seeds)), old, names_only)
        if k not in self._py:
            u = self._cs(sha, path)
            before = self._cs(old, path) if old else None
            added = {x for x, v in (u or {}).items() if v.kind == "elem" and before is not None and x not in before}
            self._py[k] = cs_reach(u, seeds, self._owned(), added, names_only) if u is not None else (set(), False)
        return self._py[k]

    def _cs_named_elsewhere(self, sha, path, name):
        """True when a word `name` stands in another C# or Python file of the mod at the commit (a caller this read of one
        file cannot see: another class, a scene script, the bridge). A list or a file git cannot show counts as naming it:
        what cannot be read relates whole."""
        k = ("named", sha, path, name)
        if k not in self._py:
            if ("modsrc", sha) not in self._py:
                out = self.git.names(sha, mod_root(self.mod, self.root) + "/")
                self._py[("modsrc", sha)] = None if out is None else [f for f in out if f.endswith((".cs", ".py"))]
            files = self._py[("modsrc", sha)]
            rx = re.compile(r"(?<![A-Za-z0-9_])%s(?![A-Za-z0-9_])" % re.escape(name))
            texts = [self.git.show(sha, f) for f in files or () if f != path]
            self._py[k] = files is None or any(t is None or rx.search(t) for t in texts)
        return self._py[k]

    def cs_touches(self, f, o, seeds, named=False, entry_file=False, reads_text=False):
        """-> (touches, why) for one changed C# file: by member and by switch section (cs_units). named: the file is one
        the check's declared C# files name a type of (cs_named_files), and seeds are the names the check reaches there."""
        a, b = self._cs(o, f), self._cs(self.new, f)
        if a is None or b is None:
            return None, "does not read at one commit"
        chg = cs_changed(a, b)
        if not chg and not reads_text:
            return False, ""
        seeds = {s for s in seeds if s}
        ro, anc_o = self._cs_reach(o, f, seeds, None, named)
        rn, anc_n = self._cs_reach(self.new, f, seeds, o, named)
        if not named and not (anc_o or anc_n):
            if not chg:
                return True, "declared source text changed"
            reason = "no member or case section names %s" % " or ".join(sorted(seeds))
            if entry_file:
                return None, reason
            return True, "declared whole file changed (%s)" % reason
        if not chg:
            return False, ""
        for k in list(chg):                                     # an instance field's initializer runs with its type
            for side in (a, b):
                u = side.get(k)
                if u is not None and "instance initializer" in u.flags and u.parent is not None:
                    chg.add(u.parent.key)
        for k in sorted(chg):
            for side, sha in ((a, o), (b, self.new)):
                u = side.get(k)
                if u is None:
                    continue
                if u.kind == "file":
                    return True, "%s changed (related whole)" % ("a using or namespace line" if k == "<file>" else k)
                ext = u.flags & {"attribute", "called by the engine", "unnamed"}
                if ext and named:                       # the engine calls it on its type: a check that names the type
                    t = u
                    while t is not None and t.kind != "type":
                        t = t.parent
                    if t is None or t.name in seeds:
                        return True, "%s is %s, and it reaches %s (related whole)" % (
                            k, sorted(ext)[0], t.name if t is not None else "the file")
                    continue
                if ext:
                    return True, "%s is %s (related whole)" % (k, sorted(ext)[0])
                if not named and u.kind in ("method", "field", "type") and self._cs_named_elsewhere(sha, f, u.name):
                    return True, "%s is named in another file of the mod (related whole)" % k
        unowned = [] if named else [k for k in sorted(chg) if not self._cs_owned(o, f, k)]
        if unowned:
            return True, "%s: reached by no check (related whole)" % ", ".join(unowned[:4])
        got = sorted(k for k in chg if k in rn or k in ro)
        if got:
            return True, ", ".join(got[:6]) + (" ..." if len(got) > 6 else "")
        statics = {side[k].name for side, r in ((a, ro), (b, rn)) for k in r if k in side and side[k].static}
        for k in sorted(chg):
            for side in (a, b):
                u = side.get(k)
                if u is not None and u.refs & statics:
                    return True, "%s uses the shared static %s it reads" % (k, ", ".join(sorted(u.refs & statics)))
        return False, ""

    def _cs_own(self, sha):
        """The mod's own .cs files at the commit, of the C# projects the mod's DLLs are built from: a file whose nearest
        .csproj is one no .srchash names (an offline SelfTest program) never runs in the game. When no .srchash names a
        project, every C# file of the mod counts."""
        k = ("csown", sha)
        if k not in self._py:
            files = self.git.names(sha, mod_root(self.mod, self.root) + "/") or []
            built = set()
            for p in files:
                if p.startswith(mod_root(self.mod, self.root) + "/Assemblies/") and p.endswith(".srchash"):
                    txt = self.git.show(sha, p)
                    if txt is None:                 # a .srchash git cannot show: which project ships is unknown
                        built = set()
                        break
                    for ln in txt.splitlines():
                        if ln.startswith("# project:"):
                            built.add(ln.split(":", 1)[1].strip())
            projs = [p for p in files if p.endswith(".csproj")]

            def project(f):
                d = f.rsplit("/", 1)[0]
                while d.startswith(mod_root(self.mod, self.root)):
                    mine = [p for p in projs if p.rsplit("/", 1)[0] == d]
                    if mine:
                        return mine[0]
                    d = d.rsplit("/", 1)[0]
                return None
            own = []
            for f in files:
                pr = project(f) if f.endswith(".cs") else None
                if built and pr is not None and not any(pr.endswith(b) or b.endswith(pr) for b in built):
                    continue
                if f.endswith(".cs") and not derived(f):
                    own.append(f)
            self._py[k] = own
        return self._py[k]

    def _cs_types(self, sha):
        """{path of _cs_own: the type names it defines} at the commit (a file that does not read defines none)."""
        k = ("cstypes", sha)
        if k not in self._py:
            m = {}
            for f in self._cs_own(sha):
                u = self._cs(sha, f)
                m[f] = {x.name for x in (u or {}).values() if x.kind == "type"}
            self._py[k] = m
        return self._py[k]

    def _compiled(self, sha):
        k = ("compiled", sha)
        if k not in self._py:
            self._py[k] = compiled(self.git, self.mod, sha)
        return self._py[k]

    def shipped_cs(self, o):
        """-> (ships, recompiled): every C# file that ships at either commit (a .srchash lists it, or it is the mod's own
        in a project a .srchash names), and those whose .srchash hash differs between the two: they changed in the DLL,
        though their text may have landed before OLD (FlowWorks 4e3323090718)."""
        a, b = self._compiled(o), self._compiled(self.new)
        ships = set(a) | set(b) | set(self._cs_own(o)) | set(self._cs_own(self.new))
        # a commit with no .srchash at all says nothing of what its DLL was compiled from
        return ships, ({f for f in set(a) | set(b) if a.get(f) != b.get(f)} if a and b else set())

    def built_from(self, sha, f):
        """True when the C# file's text at the commit is the text its DLL(s) there were compiled from: each of its
        .srchash hashes is the SHA-256 of those bytes (MSBuild GetFileHash)."""
        hs, text = self._compiled(sha).get(f), self.git.show(sha, f)
        if not hs or text is None:
            return False
        got = hashlib.sha256(text.encode("utf-8")).hexdigest()
        return all(h.lower() == got for h in hs.split())

    def cs_named_files(self, files, o):
        """The mod's C# files, outside `files`, that define a type a C# file of `files` names (a partial class's other
        parts among them), to a fixed point, at either commit: the helpers a proof file calls (RM_KnockbackVerdicts.cs)."""
        seen, todo = set(), [f for f in files if f.endswith(".cs")]
        while todo:
            f = todo.pop()
            if f in seen:
                continue
            seen.add(f)
            for sha in (self.new, o):
                u = self._cs(sha, f)
                if u is None and self._cs_unreadable(sha, f):  # what it names is unknown: it names every file
                    todo.extend(q for q in self._cs_types(sha) if q not in seen)
                    continue
                words = {w for x in u.values() for w in x.refs} if u is not None else set()
                todo.extend(q for q, names in self._cs_types(sha).items() if q not in seen and names & words)
        return seen - set(files)

    def _cs_names(self, files, named, o, seeds):
        """-> (names the check reaches across its declared C# files and the named ones, anchored in a declared one)."""
        names, anchored = set(), False
        if any(self._cs_unreadable(sha, f) for f in list(files) + list(named) for sha in (o, self.new)):
            return names, False                      # a file that does not read: what the check reaches is unknown
        for f in files:
            for sha, prev in ((o, None), (self.new, o)):
                r, a = self._cs_reach(sha, f, seeds, prev)
                anchored = anchored or a
                u = self._cs(sha, f)
                names |= {w for k in r for w in u[k].refs} if u is not None else set()
        size = -1
        while size != len(names):
            size = len(names)
            for f in named:
                for sha, prev in ((o, None), (self.new, o)):
                    r, _ = self._cs_reach(sha, f, names, prev, True)
                    u = self._cs(sha, f)
                    names = names | ({w for k in r for w in u[k].refs} if u is not None else set())
        return names, anchored

    def part_hits(self, tid, f, o, spec=None):
        """-> (hit, why, changed, reached) for a changed C# file that check `tid` declares by its parts: the changed units,
        and those of them that the declared parts reach. Not readable, a part the file holds at neither commit, a `~` with
        nothing to follow, or a changed using or namespace line: the whole file (reached is every changed unit). Read once
        per declaration, file and old commit: checks that share a declaration, and `undeclared` after `touches`, share
        it (part-hits-are-read-once-per-declaration; GimmeSomeSlack 2026-12-16: 5,873 of 11,397 reads were repeats)."""
        spec = (self.tests.get(tid) or {}) if spec is None else spec
        k = ("parthits", self._decl_key(tid, spec), f, o)       # holds o, so drop(o) forgets it
        if k not in self._py:
            hit, why, chg, got = self._part_hits(tid, f, o, spec)
            self._py[k] = (hit, why, frozenset(chg), frozenset(got))
        return self._py[k]

    def _part_hits(self, tid, f, o, spec):
        parts = self._parts(tid, spec)
        a, b = self._cs(o, f), self._cs(self.new, f)
        if a is None or b is None:
            return True, "does not read at one commit (related whole)", {"<file>"}, {"<file>"}
        chg = cs_changed(a, b)
        if not chg:
            return False, "", set(), set()
        for k in list(chg):                                     # an instance field's initializer runs with its type
            for u in (a.get(k), b.get(k)):
                if u is not None and "instance initializer" in u.flags and u.parent is not None:
                    chg.add(u.parent.key)
        lost = sorted(n for n in parts[f] - {REACHED} if not any(u.name == n for x in (a, b) for u in x.values()))
        if lost:
            return True, "it declares %s, which the file does not hold (related whole)" % ", ".join(lost), chg, chg
        for k in sorted(chg):
            if any(x[k].kind == "file" for x in (a, b) if k in x):
                return True, "%s changed (related whole)" % ("a using or namespace line" if k == "<file>" else k), chg, chg
        # every part-declared file follows what the check's other declared C# names in it, as `~` does: a part file
        # that ignored those calls kept a stale PASS where an undeclared file relates whole (Graffiti's
        # sc_weathered_raid_mark: Filth_Mark.MakeMark calls GraffitiSocial.Notify_WentOver; declaring more must never
        # relate less). `~` alone with nothing to follow still relates whole.
        words = self._part_words(tid, o, spec)
        if REACHED in parts[f] and not words:
            return True, "it declares ~ and no other C# that reads, to follow (related whole)", chg, chg
        got = set()
        for sha, u, prev in ((o, a, None), (self.new, b, o)):
            r = self._part_reach(sha, f, parts[f] - {REACHED}, frozenset(words), prev)
            # an engine-called member counts on a declared type, or on one `~` follows; the words a plain part follows
            # hold the part's own type name, which would wake every override of it
            whole = {k for k, x in u.items() if x.kind == "type" and x.name in (
                parts[f] | (words if REACHED in parts[f] else set()))}
            for k in chg & set(u):
                x = u[k]
                if k in r:
                    got.add(k)
                elif x.flags & {"attribute", "called by the engine", "unnamed"}:     # no name in the code leads to it
                    t = x.parent
                    while t is not None and t.kind != "type":
                        t = t.parent
                    if t is None or t.key in whole:
                        got.add(k)
        return bool(got), ", ".join(sorted(got)[:6]) + (" ..." if len(got) > 6 else ""), chg, got

    def _part_reach(self, sha, f, names, words, prev=None):
        """The units of `f` at a commit that the declared names (a type: all it holds) and the words of the check's other
        declared C# (`~`) reach inside the file. Only the words that name a unit of the file can reach in it (cs_reach with
        names_only reads a seed only as a unit's name), so the others are dropped before the cache key: a check's growing
        words, and another check's, then share the reach (GSS 0.3.0, 2026-12-05: 228 checks declared by parts ran
        cs_reach 10,317 times for 40 of them, over 10 minutes for the table, 20 s by whole files)."""
        words = self._unit_names(sha, f).intersection(words)
        k = ("partreach", sha, f, tuple(sorted(names)), words, prev)
        if k not in self._py:
            u = self._cs(sha, f)
            got, seeds = set(), set(words)
            if u is None:                                       # absent at this commit; one that does not read never gets here
                self._py[k] = got
                return got
            for key, x in u.items():
                t = x
                while t is not None and t.name not in names:
                    t = t.parent
                if t is not None and x.kind != "file":
                    got.add(key)
            for key in got:
                t = u[key]
                while t is not None:                            # its own type's members by name: Spot() inside Fire
                    seeds |= t.refs | ({t.name} if t.kind == "type" else set())
                    t = t.parent
            before = self._cs(prev, f) if prev else None
            added = {x for x, v in u.items() if v.kind == "elem" and before is not None and x not in before}
            self._py[k] = got | cs_reach(u, seeds, self._owned(), added, True)[0] if seeds else got
        return self._py[k]

    def _reach_refs(self, sha, f, names, words, prev=None):
        """The words of the units of `f` that `_part_reach` reaches at a commit, cached with it."""
        words = self._unit_names(sha, f).intersection(words)
        k = ("reachrefs", sha, f, tuple(sorted(names)), words, prev)
        if k not in self._py:
            u = self._cs(sha, f)
            self._py[k] = frozenset(w for x in self._part_reach(sha, f, names, words, prev) for w in u[x].refs)
        return self._py[k]

    def _part_words(self, tid, o, spec=None):
        """Every word of the C# that the check declares apart from its `~` files, and then of what they reach in those.
        A frozenset: checks that declare the same C# and parts share one."""
        spec = (self.tests.get(tid) or {}) if spec is None else spec
        parts = self._parts(tid, spec)
        paths, _ = self._paths(tid, spec)
        fk = ("partwordfiles", tuple(paths), o)
        if fk not in self._py:                   # every own C# file under each declared path, once per declaration
            self._py[fk] = {sha: frozenset({p for p in paths if p.endswith(".cs")} | {f for f in self._cs_own(sha) if any(
                covers(p, f) for p in paths)}) for sha in (o, self.new)}
        files = self._py[fk]
        # the words follow the declared C# and its parts, not the check: checks that declare the same C# share them
        k = ("partwords", o, tuple(sorted(files.items())),
             tuple(sorted((f, frozenset(names)) for f, names in parts.items())))
        if k not in self._py:
            words = set()
            for sha in (o, self.new):
                for f in files[sha]:
                    if self._cs_unreadable(sha, f):              # what it names is unknown: nothing to follow
                        self._py[k] = frozenset()
                        return self._py[k]
                    u = self._cs(sha, f)
                    if u is None:                                # absent at this commit
                        continue
                    names = parts.get(f)
                    if names is None:
                        words |= {w for x in u.values() for w in x.refs}
                    else:
                        words |= self._reach_refs(sha, f, names - {REACHED}, frozenset())
            size = -1 if words else 0
            while size != len(words):
                size = len(words)
                for f in parts:                          # every part file follows the words, `~` or not
                    for sha in (o, self.new):            # an absent file reaches nothing
                        words |= self._reach_refs(sha, f, parts[f] - {REACHED}, words)
            self._py[k] = frozenset(words)
        return self._py[k]

    def _unit_names(self, sha, f):
        """The names of the units of C# file `f` at a commit (empty when absent or unreadable)."""
        k = ("unitnames", sha, f)
        if k not in self._py:
            u = self._cs(sha, f)
            self._py[k] = frozenset(x.name for x in u.values()) if u is not None else frozenset()
        return self._py[k]

    def _cs_unreadable(self, sha, path):
        """True when the file is at the commit and does not read as C# (absent is not unreadable)."""
        return self._cs(sha, path) is None and self.git.show(sha, path) is not None

    def _cs_owned(self, o, f, key):
        """True when some check of the table reaches the unit at either commit."""
        k = ("csowned", o, self.new, f)
        if k not in self._py:
            seen = set()
            for t, s in self.tests.items():
                sd = {x for x in (t, (s or {}).get("entry")) if x}
                seen |= self._cs_reach(o, f, sd)[0] | self._cs_reach(self.new, f, sd, o)[0]
            self._py[k] = seen
        return key in self._py[k]

    def touches(self, tid, old):
        """-> (state, why, files): state 'untouched' | 'touched' | 'unreadable'. files: the changed files that touch. A
        check that runs in the game and declares no C# that ships is never untouched by a change of shipped C#: that part
        of its relation cannot be read, so it runs again (Pyrelands a6f05380df: 1 of 40 read as touched)."""
        st, why, files = self._touches(tid, old)
        spec = self.tests.get(tid) or {}
        paths, whole = self._paths(tid, spec)
        o = self.git.rev(old)
        if st != "untouched" or whole or not str(spec.get("kind", "")).startswith("live") or o == self.new:
            return st, why, files
        ships, recompiled = self.shipped_cs(o)
        wrong = self._left_out_touched(tid, spec, o, sorted({f for f in self.change(o) if f in ships} | recompiled), recompiled)
        if wrong:
            return wrong
        if any(covers(p, f) for p in paths for f in ships) or _says_none(self._declared_exercises(tid, spec)):
            return st, why, files
        cs = sorted({f for f in self.change(o) if f in ships} | recompiled)
        if not cs:
            return st, why, files
        return "unreadable", "it runs in the game and declares no C# file, and C# that ships changed (%s%s)" % (
            ", ".join(cs[:6]), " and %d more" % (len(cs) - 6) if len(cs) > 6 else ""), cs

    def left_out(self, tid, o=None, changed=()):
        """declaration_check's reading of one check: {(file, unit): why} its entry leaves out; None when it could not look."""
        import declaration_check as DC
        if self._evidence is None:
            self._evidence = DC.Evidence(self)
        return self._evidence.left_out(tid, o, changed)

    def _left_out_touched(self, tid, spec, o, cs, recompiled):
        """The answer for a check whose entry leaves out C# that its scene names, when shipped C# changed (`cs`): an entry
        that says `none` is refuted and has no readable relation; else the check is touched by a change in a type that it
        left out. None: the entry holds, or the change is elsewhere."""
        if not cs or self.scene_check_off.startswith("off:"):
            return None
        left = self.left_out(tid, o, cs)
        if not left:
            return None
        import declaration_check as DC
        named = "its entry leaves out C# that its scene names: %s" % "; ".join(DC.lines(left)[:4])
        if _says_none(self._declared_exercises(tid, spec)) and not declared_cs(self._declared_exercises(tid, spec)):
            return "unreadable", "it says none, and " + named, cs
        hit = []
        for f in cs:
            keys = {k for g, k in left if g == f}
            if not keys:
                continue
            a, b = self._cs(o, f), self._cs(self.new, f)
            if a is None or b is None or f in recompiled:
                hit.append(f)
                continue
            heads = {k.split("/")[0] if "/" in k else k for k in keys}
            if any(k == "<file>" or k.split("/")[0] in heads for k in cs_changed(a, b)):
                hit.append(f)
        return ("touched", "%s changed, and %s" % (", ".join(hit), named), hit) if hit else None

    def names_no_csharp(self, tid):
        """True for an in-game check (`kind` starts `live`) that names no C# member of its own at the commit now: no
        declared part (`F.cs::Type,member` or `~`), no `none`, and no declared `.cs` file (a folder's included) in which its
        id or entry anchors. A change of shipped C# relates such a check by whole files, or reruns it
        (reading-counts-live-checks-that-name-no-csharp-member)."""
        spec = self.tests.get(tid) or {}
        if not str(spec.get("kind", "")).startswith("live"):
            return False
        ex = self._declared_exercises(tid, spec)
        if _says_none(ex) or self._parts(tid, spec):
            return False
        paths, whole = self._paths(tid, spec)
        if whole:
            return True
        seeds = {s for s in (tid, spec.get("entry")) if s}
        tree = self.git.tree(self.new, mod_root(self.mod, self.root) + "/") if self.new else None
        files = {p for p in paths if p.endswith(".cs")} | {f for f in (tree or {}) if f.endswith(".cs")
                                                           and any(covers(p, f) for p in paths)}
        return not any(self._cs_reach(self.new, f, seeds)[1] for f in sorted(files))

    def _declared_exercises(self, tid, spec):
        return _aslist(spec.get("exercises")) + self.extra.get(tid, [])

    def _decl_key(self, tid, spec):
        """The fields a declaration reads, as a cache key: the same content reads the same paths and parts."""
        spec = spec or {}
        return (str(spec.get("kind")), tuple(map(str, self._declared_exercises(tid, spec))),
                tuple(map(str, _aslist(spec.get("reads")))), str(spec.get("file") or ""))

    def _paths(self, tid, spec):
        spec = spec or {}
        k = ("paths", self._decl_key(tid, spec))
        if k not in self._py:           # parsed once per declaration, not on each call (GSS by parts: 14,781 calls)
            paths, whole = declared(dict(spec, exercises=self._declared_exercises(tid, spec)), self.mod, self.root)
            self._py[k] = (tuple(paths), whole)
        paths, whole = self._py[k]
        return list(paths), whole

    def _parts(self, tid, spec):
        spec = spec or {}
        k = ("parts", self._decl_key(tid, spec))
        if k not in self._py:
            self._py[k] = {f: frozenset(n) for f, n in
                           declared_parts(dict(spec, exercises=self._declared_exercises(tid, spec))).items()}
        return dict(self._py[k])

    def _either_declaration(self, tid, old, spec, old_spec, keys):
        """An entry whose only change is what it declares (`reads`, `exercises`) runs the same scene: it relates under
        the new and the old declaration together, touched when either is (owner 2026-12-05: no void from the text of a
        table entry; Ignition's c3c3acdd narrowed every live check's `reads`)."""
        got = [(side, self._touches(tid, old, s, declaration_only=True)) for side, s in (("new", spec), ("old", old_spec))]
        head = "its test-table entry changed only in what it declares (%s)" % ", ".join(keys)
        for state in ("touched", "unreadable"):
            for side, (st, why, files) in got:
                if st == state:
                    return st, "%s; under the %s declaration: %s" % (head, side, why), files
        return "untouched", "%s; untouched under both declarations (%s)" % (head, got[0][1][1]), []

    def _touches(self, tid, old, spec=None, declaration_only=False):
        spec = (self.tests.get(tid) or {}) if spec is None else spec
        paths, whole = self._paths(tid, spec)
        if not paths and not whole:
            return "unreadable", "the check declares nothing it reads or exercises (no exercises, reads or file)", []
        if not whole and not any(in_repo(p) for p in paths):
            return "unreadable", "the check declares only paths outside the repository (%s), which no commit shows" % paths[0], []
        o = self.git.rev(old)
        if not o:
            return "unreadable", "its row names no commit git can resolve (%s)" % (old or "no mod_sha"), []
        if o == self.new:
            return "untouched", "made on the commit now", []
        ch = self.change(o)
        if ch is None:
            return "unreadable", "git cannot list the change %s..%s" % (o[:10], self.new[:10]), []
        ot = self._table_at(o)
        if ot is None:
            return "unreadable", "the test table at %s cannot be read, so whether its entry changed is unknown" % (
                o[:10]), []
        if tid in ot and not declaration_only:
            keys = [k for k in RUN_KEYS if run_key(ot[tid], k) != run_key(spec, k)]
            if self.compare_mod_lists and "tier" in keys and str(spec.get("kind", "")).startswith("live"):
                keys.remove("tier")         # build_match compares the recorded and current lists
            if keys and set(keys) <= DECLARATION_KEYS:
                return self._either_declaration(tid, old, spec, ot[tid], keys)
            if keys:
                return "touched", "its test-table entry changed (%s)" % ", ".join(keys), ["test_table.json"]
        if whole:
            own = mod_scopes(self.mod, self.root)
            under = [f for f in ch if _covers_any(own, f)]
            mine_ = [p for p in paths if _clean(p).rstrip("/") not in own]
            redrawn = self.media_redrawn(o)
            # an ignored file never ships, but a check that declares it reads it (its own script above all); new bytes of
            # a texture or sound that stays at its path are judged as pictures, by the checks that declare it
            hit = [f for f in under if any(covers(p, f) for p in mine_) or not (self.unshipped(f) or f in redrawn)]
            if hit:
                return "touched", "a whole-mod check: %d changed file(s) under the mod" % len(hit), hit
            if under and all(self.unshipped(f) for f in under):
                return ("untouched", "a whole-mod check, and each of the %d changed file(s) under the mod is one its "
                        ".hashignore lists (never ships; the mod hash does not move)" % len(under), [])
            if under:
                return ("untouched", "a whole-mod check, and the %d changed file(s) under the mod are new bytes of media "
                        "files at the same paths (or .hashignore'd): an art change is judged as pictures" % len(under), [])
            return "untouched", "a whole-mod check, and nothing under the mod changed", []
        imported = self.py_closure([p for p in paths if p.endswith(".py")], o)
        rec = self.shipped_cs(o)[1]
        # changed in the DLL, its text unchanged between the commits, or its text at a commit not the text that commit's
        # DLL was built from (the text diff then is not the DLL's change)
        redone = (rec - set(ch)) | {f for f in rec & set(ch) if not (self.built_from(o, f) and self.built_from(self.new, f))}
        decl_cs = sorted({f for f in ch if f.endswith(".cs") and any(covers(p, f) for p in paths)} |
                         {p for p in paths if p.endswith(".cs")})
        cs_named = self.cs_named_files(decl_cs, o) if decl_cs else set()
        imported |= cs_named
        mine = [f for f in sorted(set(ch) | redone) if not derived(f) and (any(covers(p, f) for p in paths) or f in imported)]
        if not mine:
            return "untouched", "no changed file is one it declares or its Python imports", []
        seeds = {tid, spec.get("entry")}
        # the C# the check lists as exercised: for a check that anchors in no C#, that list is the relation
        listed = any(_clean(p).endswith(".cs") for p in self._declared_exercises(tid, spec))
        parts = self._parts(tid, spec)
        reads = {_clean(p) for p in _aslist(spec.get("reads"))}
        hits, why, unreadable = [], [], []
        pys = [f for f in mine if f.endswith(".py")]
        if pys:
            py_roots = {p for p in paths if p.endswith(".py")} | {f for f in pys if any(covers(p, f) for p in paths)}
            decl_py = sorted(py_roots | {p for p in imported if p.endswith(".py")})
            tables_new = {p: self._syms(self.new, p) for p in decl_py}
            tables_old = {p: self._syms(o, p) for p in decl_py}
            added = {(p, k) for p in decl_py for k in (tables_new.get(p) or {})
                     if "[" in k and not k.endswith("[*]") and k not in (tables_old.get(p) or {})
                     and not tables_new[p][k][0].startswith("module write ")}
            entry_args = {"entry": spec.get("entry"), "entry_path": _clean(spec.get("file")),
                          "own": own_scripts(tid, spec, decl_py)}
            reach = py_reach({p: tab for p, tab in tables_new.items() if tab is not None}, seeds, added, **entry_args)
            reach_old = py_reach({p: tab for p, tab in tables_old.items() if tab is not None}, seeds, **entry_args)
            setup_files = py_setup_files(tables_new, reach, py_roots) | py_setup_files(tables_old, reach_old, py_roots)
            for f in pys:
                if f not in setup_files:
                    continue
                a, b = tables_old.get(f), tables_new.get(f)
                r = reach.get(f, set()) | reach_old.get(f, set())
                got, fault = py_file_touches(a, b, r)
                if fault:
                    unreadable.append((f, "%s: %s" % (f, fault)))
                if a is None or b is None:
                    continue
                chg = py_changed(a, b)
                if chg and not r and f == _clean(spec.get("file")):
                    unreadable.append((f, "%s: no top-level name reached from %s" % (
                        f, " or ".join(sorted(s for s in seeds if s)))))
                elif got:
                    hits.append(f)
                    why.append("%s: %s" % (f, ", ".join(got[:6]) + (" ..." if len(got) > 6 else "")))
        for f in mine:
            if f.endswith(".py"):
                continue
            if f in redone:
                if f in cs_named and not any(covers(p, f) for p in paths) and listed and not self._cs_names(
                        decl_cs, sorted(cs_named), o, {s for s in seeds if s})[1]:
                    continue
                hits.append(f)
                why.append("%s: recompiled into the DLL (its .srchash hash differs; related whole)" % f)
                continue
            if f.endswith(".cs"):
                if f in cs_named and not any(covers(p, f) for p in paths):
                    names, anchored = self._cs_names(decl_cs, sorted(cs_named), o, {s for s in seeds if s})
                    if not anchored and listed:
                        continue
                    got, how = ((True, "a C# file it names a type of, and it anchors in none of its own (related "
                                 "whole)") if not anchored else self.cs_touches(f, o, names, named=True))
                elif f in parts:
                    got, how = self.part_hits(tid, f, o, spec)[:2]
                else:
                    got, how = self.cs_touches(f, o, seeds, entry_file=bool(spec.get("entry")) and
                                               f == _clean(spec.get("file")), reads_text=any(
                                                   covers(p, f) for p in reads if p))
                if got is None:
                    unreadable.append((f, "%s: %s" % (f, how)))
                elif got:
                    hits.append(f)
                    why.append("%s: %s" % (f, how))
                continue
            if f.endswith(".json"):
                t = json_touches(self._renamed(self.git.show(o, f)), self.git.show(self.new, f), {s for s in seeds if s})
                if t is False:
                    continue
                hits.append(f)
                why.append("%s: %s" % (f, "its own entry changed" if t else "changed (related whole)"))
                continue
            hits.append(f)
            why.append(f)
        if hits:
            return "touched", "; ".join(why), hits
        if unreadable:
            return "unreadable", "; ".join(dict.fromkeys(msg for _, msg in unreadable)), sorted({f for f, _ in unreadable})
        return "untouched", "declared file(s) changed only in parts it does not reach (%s)" % ", ".join(mine), []

    def _renamed(self, text):
        """-> text (a JSON file at the old commit) with each check name that design/concepts/<mod>/version/check_aliases.json
        renames (at the new commit) written as its new name: a renamed check is not a change to the entries that list it (the
        user's reword of Pyrelands' grass bar renamed sc_grass_regreens, and the showcase entry of sc_burn_line_walks that lists
        it read as changed). No alias file, or one that cannot be read: the text unchanged."""
        if text is None:
            return text
        raw = self.git.show(self.new, "design/concepts/%s/version/check_aliases.json" % self.mod) if self.new else None
        try:
            al = (json.loads(raw) or {}).get("aliases") if raw else None
        except ValueError:
            return text
        if not isinstance(al, dict):
            return text
        for old_name, new_name in al.items():
            text = re.sub(r"(?<![A-Za-z0-9_])%s(?![A-Za-z0-9_])" % re.escape(old_name), new_name, text)
        return text

    def undeclared(self, old):
        """Changed files under the mod's source that no check declares (derived files left out), for declaring; of a C# file
        that checks declare only by its parts, the changed members that none of them reaches (`F.cs::member`)."""
        ch = self.change(old) or []
        o = self.git.rev(old)
        decl, by_part = set(), {}
        for t, s in self.tests.items():
            parts = self._parts(t, s or {})
            decl.update(p for p in self._paths(t, s or {})[0] if p not in parts)
            for f in parts:
                by_part.setdefault(f, []).append(t)
        out, own = [], mod_scopes(self.mod, self.root)
        for f in ch:
            if not _covers_any(own, f) or derived(f) or any(covers(p, f) for p in decl):
                continue
            if f not in by_part:
                out.append(f)
                continue
            left = None
            for t in by_part[f]:
                _, _, chg, got = self.part_hits(t, f, o)
                left = (chg if left is None else left) - got
            out.extend("%s%s%s" % (f, PART, k) for k in sorted(left or ()))
        return out


def relate(root, mod, tests, last_rows, new=None, runner=subprocess.run, old_tests=None, compare_mod_lists=False):
    """tests: {id: spec}; last_rows: {id: row or None}. -> {rows: {id: {state, why, files, old}}, touched, unreadable,
    untouched, norow, undeclared, new}. compare_mod_lists means the caller judges live tier changes by list membership."""
    rel = Relation(root, mod, tests, new=new, runner=runner, old_tests=old_tests, compare_mod_lists=compare_mod_lists)
    try:
        key = _answer_key(rel, tests, last_rows, old_tests, compare_mod_lists)
    except (TypeError, ValueError):     # an answer that cannot be keyed is related each time, never shared
        key = None
    if key is not None and key in _SHARED:         # the forecast relates the same rows on each simulated tick
        return copy.deepcopy(_SHARED[key])
    disk = _disk_slot(rel, tests, last_rows, old_tests, compare_mod_lists, new, runner)
    if disk is not None:
        got = _disk_get(rel, disk, last_rows)
        if got is not None:
            if key is not None:
                _SHARED[key] = copy.deepcopy(got)
            return got
        rel.git.reads = set()
    out = _relate(rel, tests, last_rows)
    if disk is not None:
        _disk_put(rel, disk, out, last_rows)
        rel.git.reads = None
    if key is not None:
        _SHARED[key] = copy.deepcopy(out)
    return out


# ---- the answer kept between processes -----------------------------------------------------------------------------
# A tick is a new process each minute, so the shared store above is empty at its start, and one relation of three mods cost
# 55 s of a 143 s tick on 2026-12-07 with every mod held. The answer is a function of the table, the rows' commits, the
# declarations, the mod's code homes, this code and the repository's contents at the commit now: of the contents, only
# those the relation read (Git.reads). So an answer kept at commit A stands at commit B when no file that the relation read
# differs between A and B. The file lives in the clone's own .git folder, one file per question, replaced whole.
# budget: danger=a stale answer decides what reruns (it is worse than a slow one); evidence=the key names every input, and
# budget: a read made where the recorder does not see it makes the answer unkept, never kept (selftest_rerun_relation)
DISK_DIR = "rm_relate"
BLOB_DISK_DIR = "rm_relate_blobs"
DISK_KEEP_S = 3 * 86400         # danger: unbounded files; a question not asked for three days is gone
DISK_CODE = ("rerun_relation.py", "declaration_check.py", "mod_built.py")     # the code whose reading the answer is


def _digest_of_files(here, names):
    """-> {name: sha256 of the file's bytes} for each name under here; a file that cannot be read is left out."""
    out = {}
    for n in names:
        try:
            with open(os.path.join(here, n), "rb") as f:
                out[n] = hashlib.sha256(f.read()).hexdigest()
        except OSError:
            pass
    return out


# The code that this process runs is the code it read when it imported this file. A kept parse or answer is tagged with
# the digest of THAT code, never of the file on disk at the moment of the keeping: a clone that pulls a new
# rerun_relation.py while a process still runs the old one would else tag the old parser's output with the new
# parser's tag (dispatch clone, 2026-12-12 15:29:41: 135 kept parses of validation.py-like files held a __main__ guard
# inside the module setup, and read as "changed shared module setup" for every check that leaned on them: 189 checks
# of GimmeSomeSlack read unreadable for 14 hours). A digest of a folder other than the imported one (a test that
# patches HERE) is read at the call.
_CODE_AT_IMPORT = (HERE, _digest_of_files(HERE, DISK_CODE))


def _code_digest(here, name):
    """-> the digest of one code file of the relation; None when it cannot be read."""
    if here == _CODE_AT_IMPORT[0] and name in _CODE_AT_IMPORT[1]:
        return _CODE_AT_IMPORT[1][name]
    return _digest_of_files(here, (name,)).get(name)


def _blob_disk_slot(root, runner):
    """-> (dir path, version tag) when per-blob parses may be kept between processes, else None."""
    if runner is not subprocess.run or os.environ.get("RM_RELATE_DISK") == "0" or os.environ.get("RM_PARSE_DISK") == "0":
        return None
    gitdir = os.path.join(root, ".git")
    if not os.path.isdir(gitdir):
        return None
    code = _code_digest(HERE, "rerun_relation.py")
    if code is None:
        return None
    h = hashlib.sha256(("%d.%d.%d" % sys.version_info[:3]).encode() + b"\0" + code.encode())
    return os.path.join(gitdir, BLOB_DISK_DIR), h.hexdigest()[:24]


def _encode_blob(kind, val):
    """Serialize one blob parse (imports, syms, or cs) into JSON-safe data."""
    if kind == "imports":
        return sorted(val)
    if kind == "syms":
        if val is None:
            return None
        return {k: [dump, sorted(refs), sorted(strs)] for k, (dump, refs, strs) in val.items()}
    if kind == "cs":
        if val is None:
            return None
        return [
            [u.key, u.name, u.kind, u.parent.key if u.parent is not None else None,
             sorted(u.labels), sorted(u.flags), u.text, sorted(u.refs), sorted(u.strs),
             bool(u.static),
             {w: [None if x is None else x for x in sorted(ns, key=lambda x: (-1 if x is None else x))]
              for w, ns in u.calls.items()},
             [u.arity[0], None if u.arity[1] == float("inf") else u.arity[1]]]
            for u in val.values()
        ]
    raise ValueError("unknown blob parse kind: %r" % (kind,))


def _decode_blob(kind, d):
    """-> (parsed, True) on valid JSON payload for `kind`, else (None, False)."""
    if kind == "imports":
        if not isinstance(d, list) or not all(isinstance(x, str) for x in d):
            return None, False
        return set(d), True
    if kind == "syms":
        if d is None:
            return None, True
        if not isinstance(d, dict):
            return None, False
        out = {}
        for k, row in d.items():
            if not (isinstance(k, str) and isinstance(row, list) and len(row) == 3 and isinstance(row[0], str)
                    and isinstance(row[1], list) and isinstance(row[2], list)):
                return None, False
            out[k] = (row[0], set(row[1]), set(row[2]))
        return out, True
    if kind == "cs":
        if d is None:
            return None, True
        if not isinstance(d, list):
            return None, False
        units, parents = {}, []
        for row in d:
            if not (isinstance(row, list) and len(row) == 12):
                return None, False
            key, name, ukind, pkey, labels, flags, text, refs, strs, static, calls, arity = row
            if not (isinstance(key, str) and isinstance(name, str) and isinstance(ukind, str)
                    and (pkey is None or isinstance(pkey, str)) and isinstance(text, str)
                    and isinstance(calls, dict) and isinstance(arity, list) and len(arity) == 2):
                return None, False
            u = CsUnit(key, name, ukind, 0, 0, None)
            u.spans = []
            u.labels = set(labels)
            u.flags = set(flags)
            u.text = text
            u.refs = {sys.intern(w) for w in refs}
            u.strs = set(strs)
            u.static = bool(static)
            u.calls = {sys.intern(w): _shared_arities(ns) for w, ns in calls.items()}
            u.arity = (arity[0], float("inf") if arity[1] is None else arity[1])
            units[key] = u
            if pkey is not None:
                parents.append((u, pkey))
        for u, pkey in parents:
            if pkey not in units:
                return None, False
            u.parent = units[pkey]
        return units, True
    return None, False


def _disk_slot(rel, tests, last_rows, old_tests, compare_mod_lists, new, runner):
    """-> (file path, key hash) when this answer may be kept between processes, else None: the real git runner, a clone
    with its own .git folder, a commit named in full and a question that can be keyed."""
    if runner is not subprocess.run or os.environ.get("RM_RELATE_DISK") == "0":
        return None
    if not (isinstance(rel.new, str) and FULL_SHA.match(rel.new)):
        return None
    gitdir = os.path.join(rel.root, ".git")
    if not os.path.isdir(gitdir):
        return None
    try:
        h = _inputs_hash(rel, tests, last_rows, old_tests, compare_mod_lists)
        if h is None:
            return None
        homes = json.dumps([code_homes(rel.mod, rel.root), code_homes(rel.mod, None)], sort_keys=True, default=repr)
        src = hashlib.sha256(("%d.%d.%d" % sys.version_info[:3]).encode() + b"\0")     # the parser of C# and Python is part of the code
        for n in DISK_CODE:
            d = _code_digest(HERE, n)
            if d is None:
                return None
            src.update(d.encode() + b"\0")
    except (OSError, TypeError, ValueError):
        return None
    h = hashlib.sha256((h + homes + src.hexdigest()).encode()).hexdigest()
    return os.path.join(gitdir, DISK_DIR, h + ".json"), h


def _covered(path, changed):
    """True when a changed file may alter a read of `path` (a file or a folder): equal, under it, or above it. Plain string
    prefixes, so that a read is never missed for a boundary."""
    q = path.rstrip("/")
    return any(c == q or c.startswith(q) or q.startswith(c) for c in changed)


def _disk_get(rel, slot, last_rows):
    """-> the kept answer, moved to the commit now, when every input is the same; else None (a missing, unreadable or
    older file reads as no answer)."""
    path, h = slot
    try:
        with open(path, encoding="utf-8") as f:
            e = json.load(f)
        if e["key"] != h or not FULL_SHA.match(e["new"]):
            return None
        reads, named, anc, out = e["reads"], e["named"], e["anc"], e["answer"]
        git = rel.git
        # a name that is not a full commit id (a short id, a branch) names the same commit as when the answer was made
        git.revs(list(named))
        if any(git.rev(n) != v for n, v in named.items()):
            return None
        git.revs([r.get("mod_sha") for r in last_rows.values() if r and r.get("mod_sha")])
        olds = {git.rev(r.get("mod_sha")) for r in last_rows.values() if r and r.get("mod_sha")}
        if e["new"] != rel.new:
            # a row made AT either commit is related by the shortcut `old == new`, which the other commit does not share
            if e["new"] in olds or rel.new in olds:
                return None
            out_names = git._git("diff", "--name-only", "--no-renames", "-z", e["new"], rel.new)
            if out_names is None:
                return None
            changed = [x for x in out_names.decode("utf-8", "replace").split("\0") if x]
            if any(_covered(p, changed) for p in reads):
                return None
        # what each ancestry question said about the commit then must still be said of the commit now
        asks = [((rel.new if a == e["new"] else a), (rel.new if b == e["new"] else b)) for a, b, _ in anc]
        if asks:
            got = git.is_ancestor(asks)
            if any(got[pr] != v for pr, (_, _, v) in zip(asks, anc)):
                return None
        return _moved(out, e["new"], rel.new)
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _moved(v, a, b):
    """The answer with commit a (whole, and its 10-letter short form in a why) read as commit b."""
    if isinstance(v, str):
        return v.replace(a, b).replace(a[:10], b[:10]) if a != b else v
    if isinstance(v, list):
        return [_moved(x, a, b) for x in v]
    if isinstance(v, dict):
        return {k: _moved(x, a, b) for k, x in v.items()}
    return v


def _disk_put(rel, slot, out, last_rows):
    """Keep the answer for the next process; a fault in the keeping never costs the answer."""
    path, h = slot
    try:
        git = rel.git
        reads = {p for s, p in git.reads or () if s == rel.new}
        if any(not FULL_SHA.match(s) for s, _ in git.reads or ()):      # a read at a name, not a commit: not kept
            return
        if any(not in_repo(p) and p for p in reads) or any(c in p for p in reads for c in "*?[:\0"):
            return
        if any(v is None for n, v in git._rev.items() if n != "HEAD"):     # a commit this clone lacks may arrive: not kept
            return
        named = {n: v for n, v in git._rev.items() if not FULL_SHA.match(n) and n != "HEAD"}
        anc = [[a, b, bool(v)] for (a, b), v in git._anc.items() if rel.new in (a, b) or not (
            FULL_SHA.match(a) and FULL_SHA.match(b))]
        e = {"key": h, "new": rel.new, "reads": sorted(reads), "named": named, "anc": anc, "answer": out}
        text = json.dumps(e, sort_keys=True)
        if json.loads(text)["answer"] != out:       # an answer that does not survive its file is not kept
            return
        d = os.path.dirname(path)
        os.makedirs(d, exist_ok=True)
        tmp = "%s.%d.tmp" % (path, os.getpid())
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, path)
        now = time.time()
        for n in os.listdir(d):
            q = os.path.join(d, n)
            try:
                if now - os.path.getmtime(q) > DISK_KEEP_S:
                    os.remove(q)
            except OSError:
                pass
    except (OSError, TypeError, ValueError):
        pass


def _inputs_hash(rel, tests, last_rows, old_tests, compare_mod_lists):
    """-> the hash of what an answer follows besides the commit now (the table, the rows' commits, the declarations file
    and the flags), or None when it may not be shared (a declarations file that cannot be read)."""
    p = os.path.join(rel.root, DECLARATIONS % rel.mod)
    try:
        with open(p, "rb") as f:
            decl = f.read()
    except OSError:
        decl = None if not os.path.exists(p) else "unreadable"
    if decl == "unreadable":
        return None
    blob = json.dumps([tests, {t: (r or {}).get("mod_sha") if r else None for t, r in last_rows.items()}, old_tests,
                       bool(compare_mod_lists)], sort_keys=True, default=repr)
    return hashlib.sha256(blob.encode("utf-8") + b"\0" + (decl or b"<absent>")).hexdigest()


def _answer_key(rel, tests, last_rows, old_tests, compare_mod_lists):
    """-> the shared store's key of one relate()'s answer, or None when it may not be shared: the answer follows the
    commit now (a full id), the table, the rows' commits, the declarations file and the flags, and nothing else. A
    6-tuple, so that dropping an old commit's reads (Git.drop) never drops an answer."""
    if not (isinstance(rel.new, str) and FULL_SHA.match(rel.new)):
        return None
    h = _inputs_hash(rel, tests, last_rows, old_tests, compare_mod_lists)
    if h is None:
        return None
    if len(_SHARED) > SHARED_MAX:
        _SHARED.clear()
    return ("relate", rel.root, rel.git.run, rel.new, rel.mod, h)


def _relate(rel, tests, last_rows):
    out = {"rows": {}, "touched": [], "unreadable": [], "untouched": [], "norow": [], "undeclared": [],
           "new": rel.new}
    # the rows are related one old commit at a time, and each commit's reads are dropped after its rows: the relation's
    # memory follows one old commit, not how many its rows stand on; the answers and their order are the table's
    by = {}
    rel.git.revs(last_rows[t].get("mod_sha") for t in tests if last_rows.get(t))      # every commit named, in one git call
    for t in tests:
        if last_rows.get(t):
            by.setdefault(rel.git.rev(last_rows[t].get("mod_sha")), []).append(t)
    order = rel.git.by_date(by) + ([None] if None in by else [])
    got, und = {}, set()
    for i, o in enumerate(order):
        for t in by[o]:
            got[t] = rel.touches(t, last_rows[t].get("mod_sha"))
        if o and any(got[t][0] != "unreadable" for t in by[o]):
            und.update(rel.undeclared(o))
        rel.drop(o, order[i + 1] if i + 1 < len(order) else None)
    rel._ast_tmp.clear()
    for t in tests:
        if not last_rows.get(t):
            out["norow"].append(t)
            continue
        st, why, files = got[t]
        out["rows"][t] = {"state": st, "why": why, "files": files, "old": last_rows[t].get("mod_sha")}
        out[st].append(t)
    out["undeclared"] = sorted(und)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--mod", required=True)
    ap.add_argument("--old", help="one commit for every check (default: each check's last in-game row's mod_sha)")
    ap.add_argument("--new", default="HEAD")
    ap.add_argument("--tests", choices=("ingame", "all"), default="ingame",
                    help="which checks: the stage-6 in-game ones (default) or every test of the table, offline included")
    ap.add_argument("--root", default=REPO)
    a = ap.parse_args(argv)
    sys.path.insert(0, HERE) if HERE not in sys.path else None
    import maturation as M
    tt, err = M.read_json(a.root, a.mod, "version/test_table.json")
    if tt is None:
        print("UNREADABLE: test_table.json: %s" % err)
        return 3
    tests = dict(M.ingame_tests(tt)) if a.tests == "ingame" else {
        k: v for k, v in ((tt.get("tests") or {}).items() if isinstance(tt.get("tests"), dict) else
                          ((x.get("id"), x) for x in tt.get("tests") or [])) if isinstance(v, dict)}
    if a.old:
        last = {t: {"mod_sha": a.old} for t in tests}
    else:
        import build_match as BM
        last = BM.carried_rows(a.root, a.mod)
    res = relate(a.root, a.mod, tests, last, new=a.new)
    for t in res["touched"]:
        print("RERUN  %s: %s" % (t, res["rows"][t]["why"]))
    for t in res["unreadable"]:
        print("RERUN  %s (no readable relation, declare it): %s" % (t, res["rows"][t]["why"]))
    for t in res["norow"]:
        print("RUN    %s: no row yet" % t)
    for f in res["undeclared"]:
        print("UNDECLARED  %s: changed, and no check declares it" % f)
    rel = Relation(a.root, a.mod, tests, new=a.new)
    print("%d in-game check(s) name no C# member of their own (no F.cs::Type,member, no none, no anchor by id or entry): "
          "a change of shipped C# relates each of them by whole files" % sum(1 for t in tests if rel.names_no_csharp(t)))
    print("relation: %d check(s), %d touched, %d with no readable relation, %d with no row, %d untouched; "
          "%d changed file(s) under the mod no check declares" % (
              len(tests), len(res["touched"]), len(res["unreadable"]), len(res["norow"]), len(res["untouched"]),
              len(res["undeclared"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
