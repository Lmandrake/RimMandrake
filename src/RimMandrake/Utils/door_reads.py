#!/usr/bin/env python3
"""What each pipeline test read the last time the door ran it, so the door runs only the tests a change touches
(CLAUDE.md §After a change, only the checks that the change touches run again).

The door's import closure (publish.door_inputs) tied 226 of 243 pipeline tests to almost every pipeline file through
hub modules: role_launch -> ops_watch -> testq, control -> detached_helper -> guiding_prose -> publish (measured
2026-11-26). A test that never loads a module does not read or exercise it. So publish.py runs each pipeline test with
door_reads_hook/ first on PYTHONPATH; the hook writes the repo paths the test's processes open, import and list. After
a green run the record is kept, with the git blob of every path it read.

    hook_env(env, tree, rec)          the test's environment with the hook on, writing to the file rec
    keep(store, test, rec, blobs)     keep a green run's record (blobs: path -> blob of the tree the test ran on),
                                      one per distinct set of .py blobs read, the newest TREES of them
    relation(store, test, changed, blobs, listed) -> ("touched" | "not touched" | "unknown", why); blobs of the change's
                                      base; listed: the paths the change adds or deletes (None: any changed path may)
    freshness(store, test, blobs)     -> ("fresh" | "blind" | "stale" | "none", why): can a record decide at blobs?

A record decides only while the code it ran is unchanged: every .py file it read must have the same blob at the base;
the newest such record decides. A plain `git ls-files` reads the names under its pathspec, not the files: only a path
that the change adds or deletes there touches it (a rename is both).
The legacy relation returns "unknown" for a stale, missing or blind record. The publish delta also looks for
positive intersections in those records' observed reads. Page: design/specs/2026-12-01-publish-door-delta/boundary.md.
"""
import hashlib
import fnmatch
import json
import os
import posixpath
import re
import shlex
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
HOOK_DIR = os.path.join(HERE, "door_reads_hook")
FORMAT = 4          # Git subtree reads have their own field, distinct from a Python file open.
FORMATS = (2, 3, 4)
PYC = re.compile(r"^(?:(.*)/)?__pycache__/([^/.]+)\.[^/]+\.pyc$")
# children that read no file of the tree whatever folder they start in
NO_READ = frozenset(("true", "false", "sleep", "systemd-cat", "wslpath", "date", "echo", "nproc", "uname", "id",
                     "hostname", "kill", "touch", "mkdir", "printf"))
# children that read only the machine's state (units, the journal), never a file of the tree, when no argument is a
# path: systemctl's query verbs (start, link and the like may run or read the tree: they stay unknown), journalctl
PATH_OPTS = ("--file", "-D", "--directory", "--root", "--image", "-i", "--cursor-file", "--output-fields")
SYSTEMCTL_QUERY = frozenset(("show", "status", "is-active", "is-enabled", "is-failed", "list-units", "list-timers",
                             "list-unit-files"))


def _reads_state_only(exe, argv):
    """True when the child `exe argv` reads the machine's state and no file of the tree (SYSTEMCTL_QUERY, journalctl,
    `waypoint machine`: Lodestar's machine.py asks it for this machine's name, whatever folder the test runs in)."""
    if exe == "waypoint":
        return [str(a) for a in argv[1:]] == ["machine"]
    if exe not in ("systemctl", "journalctl") or any("/" in str(a) or str(a).startswith(PATH_OPTS) for a in argv[1:]):
        return False
    if exe == "journalctl":
        return True
    verb = next((str(a) for a in argv[1:] if not str(a).startswith("-")), None)
    return verb in SYSTEMCTL_QUERY


# git verbs whose reads are their `rev:path` arguments and `-- paths`, never the whole tree
GIT_NAMED = frozenset(("rev-parse", "config", "remote", "symbolic-ref", "merge-base", "rev-list", "init", "cat-file",
                       "update-ref", "cherry", "for-each-ref", "var", "version"))
GIT_PATHSPEC = frozenset(("log", "diff", "ls-tree", "ls-files", "diff-tree", "grep", "blame", "status", "archive", "show"))
GIT_COLON_OBJ = frozenset(("show", "cat-file", "rev-parse", "ls-tree", "archive", "grep"))
# `git ls-files` options under which it prints only the names in the index (and a tag of index state, -t and -v): its
# output then changes only when a path under its pathspec is added or deleted. Any other option (-s and --format print
# blobs, --eol reads contents, -o and -i read the work tree, -x and -X take a value) keeps the old reading.
LS_NAMES = frozenset(("-z", "-c", "--cached", "--full-name", "--deduplicate", "-t", "-v", "--error-unmatch"))
GLOB = re.compile(r"[*?\[\\]")


def _ls_listing(rest, under):
    """-> (prefixes, None) when `git ls-files <rest>` lists only names: each prefix is a path under which a gained or lost
    path changes its output ("" the whole tree; a trailing "*" marks a glob's literal head, matched as a string);
    (None, None) when an option makes it more than a listing; (None, why) for a pathspec the record cannot narrow."""
    specs, opts = [], True
    for x in rest:
        if opts and x == "--":
            opts = False
        elif opts and x.startswith("-"):
            if x not in LS_NAMES and not (x[1:2] != "-" and len(x) > 2 and set(x[1:]) <= set("zctv")):
                return None, None
        else:
            specs.append(x)
    if not specs:
        specs = ["."]
    out = []
    for x in specs:
        if x.startswith(":") or os.path.isabs(x):
            return None, "git ls-files takes a pathspec the record cannot narrow (%s)" % x
        m = GLOB.search(x)
        if m:       # a glob: its literal head, matched as a string ("docs/a" holds "docs/a.md"; git's * crosses "/")
            raw = under + x[:m.start()]
            if any(seg in (".", "..") for seg in raw.split("/")[:-1]):
                return None, "git ls-files takes a glob the record cannot narrow (%s)" % x
            out.append(raw + "*")
            continue
        p = posixpath.normpath(under + x) if x else under.rstrip("/") or "."
        if p == ".." or p.startswith("../"):
            return None, "git ls-files names a path above the tree's top (%s)" % x
        out.append("" if p == "." else p)
    return out, None


def _is_door_reads_hook(path):
    return (
        os.path.realpath(path) == os.path.realpath(HOOK_DIR)
        or (os.path.basename(os.path.normpath(path)) == "door_reads_hook"
            and os.path.isfile(os.path.join(path, "sitecustomize.py")))
    )


def hook_env(env, tree, rec=None, settings_report=None):
    """-> a copy of env with the hook on for a test run in `tree`, its record written to the file `rec`."""
    pp = [p for p in (env.get("PYTHONPATH") or "").split(os.pathsep) if p and not _is_door_reads_hook(p)]
    use = dict(env, RM_DOOR_READS_ROOT=tree, PYTHONPATH=os.pathsep.join([HOOK_DIR] + pp))
    if rec is not None:
        use["RM_DOOR_READS"] = rec
    else:
        use.pop("RM_DOOR_READS", None)
    if settings_report is not None:
        use["RM_TEST_LIVE_SETTINGS_REPORT"] = settings_report
    return use


def _git_reads(argv, cwd=None, lists=None):
    """-> (paths, None) a git child aimed at the tree reads (relative to the tree), or (None, why) when it reads the tree
    as a whole (a status, a clone or fetch of it, a commit in it, an empty pathspec after `--`) or reads paths that its
    argv does not name (`--batch`, `--stdin-paths`: they come on its input). cwd: the child's folder relative to the
    tree; its `-- paths` are relative to it, as git reads them. lists: a list that gains the prefixes of a `git ls-files`
    that lists only names (_ls_listing); then the paths are empty."""
    a, i = argv[1:], 0
    while i < len(a) and a[i].startswith("-"):
        if a[i] in ("-C", "-c", "--git-dir", "--work-tree", "--namespace") and i + 1 < len(a):
            i += 2
        else:
            i += 1
    if i >= len(a):
        return set(), None
    sub, rest = a[i], a[i + 1:]
    if any(x == "--stdin-paths" or x.startswith("--batch") or (sub == "check-ignore" and x == "--stdin") for x in rest):
        return None, "git %s reads the paths on its input" % sub
    under = "" if cwd in (None, "", ".") else cwd.strip("/") + "/"
    if sub == "ls-files" and lists is not None:
        got, why = _ls_listing(rest, under)
        if why:
            return None, why
        if got is not None:
            lists.extend(got)
            return set(), None
    if sub == "hash-object":
        files, j, opts = set(), 0, True
        while j < len(rest):
            x = rest[j]
            if opts and x == "--":
                opts = False
            elif opts and x in ("-t", "--path"):
                if x == "--path":
                    return None, "git hash-object --path reads attributes for a path"
                j += 1
            elif opts and x.startswith("--path="):
                return None, "git hash-object --path reads attributes for a path"
            elif opts and x.startswith("-"):
                pass
            else:
                if os.path.isabs(x):
                    return None, "git hash-object takes an absolute path (%s)" % x
                p = posixpath.normpath(under + x)
                if p in (".", "..") or p.startswith("../"):
                    return None, "git hash-object names the tree's top (or above it) (%s)" % x
                files.add(p)
            j += 1
        return files, None
    if sub == "check-ignore":
        specs, opts = [], True
        for x in rest:
            if opts and x == "--":
                opts = False
            elif opts and x.startswith("-"):
                continue
            else:
                specs.append(x)
        if not specs:
            return None, "git check-ignore names no path"
        files = {".gitignore"}
        for x in specs:
            if x.startswith(":") or os.path.isabs(x):
                return None, "git check-ignore takes a path the record cannot narrow (%s)" % x
            p = posixpath.normpath(under + x)
            if p in (".", "..") or p.startswith("../"):
                return None, "git check-ignore names the tree's top (or above it) (%s)" % x
            files.add(p)
            parts = p.split("/")
            for k in range(1, len(parts)):
                files.add("/".join(parts[:k]) + "/.gitignore")
            if x.endswith("/"):
                files.add(p + "/.gitignore")
        return files, None
    before = rest[:rest.index("--")] if "--" in rest else rest
    paths = set()
    for x in before:
        if sub in GIT_COLON_OBJ and ":" in x and not x.startswith("-"):
            if x.startswith(":"):
                if x == ":" or x.startswith((":(", ":/", ":!")):
                    return None, "git %s takes a magic revision or pathspec (%s)" % (sub, x)
                p = x[3:] if len(x) > 3 and x[1] in "0123" and x[2] == ":" else x[1:]
            else:
                p = x.split(":", 1)[1]
            if p.startswith(("./", "../")):        # `rev:./path` is relative to the child's folder, as git reads it
                p = posixpath.normpath(under + p)
                if p == "." or p.startswith(".."):
                    return None, "git %s names the tree's top (or above it) as %s" % (sub, x)
            p = p.strip("/")
            if not p:
                return None, "git %s names the tree's top as %s" % (sub, x)
            paths.add(p)
    after = [x for x in rest[rest.index("--") + 1:] if x] if "--" in rest else []
    if any(x.startswith(":") for x in after):     # magic: :(exclude)x, :(glob)..., :/ (the top) read more than x
        return None, "git %s takes a magic pathspec (%s)" % (sub, next(x for x in after if x.startswith(":")))
    named = [posixpath.normpath(under + x) for x in after]
    if any(x == "." or x.startswith("../") or x == ".." for x in named):
        return None, "git %s names the tree's top (or above it) after --" % sub
    paths |= set(named)
    if sub in GIT_NAMED:
        return paths, None
    if sub in GIT_PATHSPEC and (named or (sub in GIT_COLON_OBJ and paths)):
        return paths, None
    return None, "git %s reads the tree as a whole" % sub


def parse(rec):
    """-> {"files": set, "dirs": set, "lists": set, "unknown": [why, ...]} from a record file the hook wrote (no file:
    unknown). lists: the prefixes that a `git ls-files` child listed the names under (_ls_listing)."""
    files, dirs, unknown, lists, git_paths = set(), set(), [], [], set()
    try:
        with open(rec, encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()
    except FileNotFoundError:
        return {"files": files, "dirs": dirs, "lists": set(), "git_paths": git_paths,
                "unknown": ["the hook wrote no record"]}
    for ln in lines:
        kind, _, text = ln.partition(" ")
        if kind == "R":
            m = PYC.match(text)
            files.add(("%s/%s.py" % (m.group(1), m.group(2))).lstrip("/") if m else text)
        elif kind == "D":
            dirs.add(text)
        elif kind == "X":
            unknown.append(text)
        elif kind == "C":
            try:
                c = json.loads(text)
                argv = c["argv"] if isinstance(c["argv"], list) else shlex.split(c["argv"])
            except (ValueError, KeyError, TypeError):
                unknown.append("an unreadable child line: %s" % text[:120])   # cut-ok: names the line, decides nothing
                continue
            exe = os.path.basename(str(argv[0])) if argv else ""
            if len(argv) == 1 and " " in exe:       # a shell string
                argv = shlex.split(argv[0]) if argv[0] else argv
                exe = os.path.basename(argv[0]) if argv else ""
            if exe in NO_READ or _reads_state_only(exe, argv):
                continue
            if exe == "git":
                got, why = _git_reads([str(x) for x in argv], c.get("cwd"), lists)
                if why:
                    unknown.append(why)
                else:
                    files |= got
                    git_paths |= got
                continue
            unknown.append("a %s child aimed at the tree" % (exe or "nameless"))
        elif ln.strip():
            unknown.append("an unreadable record line: %s" % ln[:120])        # cut-ok: names the line, decides nothing
    return {"files": files, "dirs": dirs, "lists": set(lists), "git_paths": git_paths, "unknown": unknown}


def tree_blobs(git, rev):
    """-> {path: blob} of every file at rev, and {dir: sorted names} of every folder, from one `git ls-tree -r`.
    git(*args) -> CompletedProcess. Raises OSError when it cannot be read."""
    r = git("ls-tree", "-r", "-z", "--full-tree", rev)
    if r.returncode:
        raise OSError("git ls-tree %s: %s" % (rev, (r.stderr or "").strip()))
    blobs, names = {}, {}
    for ent in (r.stdout or "").split("\0"):
        if not ent:
            continue
        meta, _, path = ent.partition("\t")
        blobs[path] = meta.split()[2]
        d, _, n = path.rpartition("/")
        while True:
            names.setdefault(d or ".", set()).add(n)
            if not d:
                break
            d, _, n = d.rpartition("/")
    return blobs, {d: sorted(v) for d, v in names.items()}


def _path(store, test):
    """The record file of the one-record-per-test store (before 2026-11-27): still read, never written."""
    return os.path.join(store, hashlib.sha1(test.encode()).hexdigest()[:20] + ".json")


def _dir(store, test):
    return os.path.join(store, hashlib.sha1(test.encode()).hexdigest()[:20])


# TREES: records kept per test, one per distinct set of .py blobs read. Danger: a store that grows without end (a full
# set of records is 14 MB, and the door keeps one set per publish that changes code the tests read: about 100 a day).
# Need: the line held 11 publishes at once (4:05 PM PST 2026-11-27); a pruned record only makes a test run again.
TREES = 16


def records(store, test):
    """-> the paths of `test`'s kept records, newest first (the one-record file of before is not among them)."""
    d = _dir(store, test)
    try:
        ents = [e for e in os.scandir(d) if e.name.endswith(".json") and not e.name.startswith(".")]
    except FileNotFoundError:
        return []
    out = []
    for e in ents:
        try:
            out.append((e.stat().st_mtime_ns, e.path))
        except FileNotFoundError:          # pruned by another publish meanwhile
            pass
    return [p for _t, p in sorted(out, reverse=True)]


def keep(store, test, rec, blobs):
    """Keep the record of a green run of `test`. blobs: tree_blobs() of the commit the test ran on. One record per
    distinct set of .py blobs that the run read, so a publish whose tree never lands does not hide the record of the
    base's code; the newest TREES are kept. A record with a read the hook cannot see is kept too (it answers "unknown",
    and says why). -> (kept path, None), or (None, why) when it could not be written (then the test has no new
    record, and the next door keeps the import closure)."""
    reads = parse(rec)
    b, names = blobs
    files = {p: b.get(p) for p in sorted(reads["files"])}
    doc = {"format": FORMAT, "test": test, "files": files,
           "dirs": {d: names.get(d, []) for d in sorted(reads["dirs"])}, "lists": sorted(reads["lists"]),
           "git_paths": sorted(reads["git_paths"]),
           "unknown": reads["unknown"][:20]}
    key = hashlib.sha1(json.dumps(sorted((p, v) for p, v in files.items() if p.endswith(".py"))).encode()).hexdigest()
    d = _dir(store, test)
    dest = os.path.join(d, key[:20] + ".json")
    try:
        os.makedirs(d, exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix=".rec-", dir=d)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(doc, f)
        os.replace(tmp, dest)
    except OSError as e:
        return None, "the record could not be written: %s" % e
    for old in records(store, test)[TREES:]:
        try:
            os.remove(old)
        except OSError:                    # another publish pruned it, or it cannot go: it only costs room
            pass
    return dest, None


def _in_listing(p, lists):
    """-> the prefix of `lists` (keep's "lists") under which the path p sits, or None."""
    for x in lists:
        if (p.startswith(x[:-1]) if x.endswith("*") else (not x or p == x or p.startswith(x + "/"))):
            return x
    return None


def _documents(store, test):
    """Yield each readable record or its error, newest first, including the old single-record file."""
    for path in records(store, test) + [_path(store, test)]:
        try:
            with open(path, encoding="utf-8") as f:
                doc = json.load(f)
        except FileNotFoundError:
            continue
        except (OSError, ValueError) as e:
            yield None, "its record cannot be read: %s" % e
            continue
        if not isinstance(doc, dict) or doc.get("format") not in FORMATS or doc.get("test") != test:
            yield None, "its record is of another format or test"
            continue
        yield doc, None


def _deciding(store, test, blobs):
    """-> (the newest kept record of `test` whose .py blobs all match `blobs`, None), or (None, why) when none does."""
    b = blobs[0]
    first = None
    for doc, why in _documents(store, test):
        if doc is None:
            first = first or why
            continue
        other = next((p for p, blob in (doc.get("files") or {}).items() if p.endswith(".py") and b.get(p) != blob),
                     None)
        if other is not None:
            first = first or "its record ran another version of %s" % other
            continue
        return doc, None
    return None, first or "no record of a green run yet"


def freshness(store, test, blobs):
    """-> (state, why) of `test`'s records at `blobs` (tree_blobs of a commit), for the refresh (door_reads_refresh.py):
    "fresh" a kept record decides there; "blind" the record that would decide holds a read the hook cannot see, so a new
    run cannot make it decide either; "stale" no record decides (another version of a file it read, an unreadable or
    older-format record); "none" no record of a green run at all."""
    doc, why = _deciding(store, test, blobs)
    if doc is None:
        return ("none" if why == "no record of a green run yet" else "stale"), why
    if doc.get("unknown"):
        return "blind", "its record holds a read the hook cannot see (%s)" % doc["unknown"][0]
    if doc["format"] < 4 and any(blob is None and path in blobs[1]
                                 for path, blob in (doc.get("files") or {}).items()):
        return "blind", "its older record cannot tell a directory open from a Git subtree read"
    return "fresh", None


def relation(store, test, changed, blobs, listed=None):
    """-> (answer, why): does the change touch what `test` read? blobs: tree_blobs() of the change's base commit.
    listed: the paths the change adds or deletes (both names of a rename), which a `git ls-files` listing sees, and
    which count as changed too (`git diff --name-only` names only a rename's new path); None when the caller cannot
    tell, and then every changed path counts as added. The newest kept record whose .py blobs
    all match the base decides. "unknown" whenever no record can decide; the caller then keeps its own rule."""
    doc, why = _deciding(store, test, blobs)
    if doc is None:
        return "unknown", why
    if doc.get("unknown"):
        return "unknown", "its record holds a read the hook cannot see (%s)" % doc["unknown"][0]
    changed = set(changed) | set(listed or ())
    names_changed = changed if listed is None else set(listed)
    if test in changed:
        return "touched", "the change edits the test itself"
    return _intersection(doc, changed, names_changed)


# Record files: lines that the pipeline's own programs append all day (ledger shards, the control store's snapshot and
# acts, code review records) and the conversation records. A check's run opens them when it starts a `rimflow` child that
# reads the checkout's whole ledger while the check asserts on fixtures of its own. Measured 2026-12-07: the 17
# record-only commits db420133d8..94e761d455 selected 118 checks, 80 of them on one shard (RUNNER.jsonl), and a differential run
# of the 99 record-reading pipeline tests on the records of the base and of the tip gave the same verdict for all 99. So an
# observed read of a record file selects a check only when the check's row declares it in `inputs` (pipeline_delta reads
# the row first). Danger: a check that truly reads live records and goes red from a record line without declaring them.
# Where it stands: the record's own lint (ledger_lint, a tree check whose inputs name the ledger) reads each line.
RECORD_GLOBS = (
    "infrastructure/state/ledger/events/*.jsonl",
    "infrastructure/state/ledger/events.jsonl",
    "infrastructure/state/control/snapshot.json",
    "infrastructure/state/control/acts.jsonl",
    "infrastructure/state/code_review/*.jsonl",
    "infrastructure/state/gemini_worker/*.jsonl",
    "conversations/*",
    # A mod's test table and its judge-look verdicts: the Conductor and the looks rewrite and append them all day, and
    # the maturation selftests read them through a write guard (git status) and fixtures pinned to a sha (git show).
    # Measured 2026-12-15: 115 publishes since 12-09 touched only test tables and selected 2,149 checks (19,762 pipeline
    # check-s); 24 touched only verdicts files (514 checks). Changing every live table (cut, torn, deleted, added) and
    # every verdicts file in a clone changed the verdict of 6 of the 65 + 43 tests they had selected: 5 declare the
    # tables in their row's `inputs` (selftest_door_record_files LIVE_READERS), and selftest_report_cards now reads its
    # verdicts at a pinned sha.
    "design/concepts/*/version/test_table.json",
    "design/concepts/*/version/judge_looks/verdicts.jsonl",
)


def is_record(path):
    """True when `path` is a record file (RECORD_GLOBS): observed reads of it never select a check by themselves."""
    return any(fnmatch.fnmatchcase(path, g) for g in RECORD_GLOBS)


def observed_input(store, test, changed, names_changed, records=False):
    """Return the reason a recorded read intersects this delta, including reads in stale and blind records. A record
    file in the delta is not an observed input unless records=True (the reading before 2026-12-07, kept for the equality
    test of selftest_door_record_files.py)."""
    if not records:
        changed = {p for p in changed if not is_record(p)}
        names_changed = {p for p in names_changed if not is_record(p)}
    docs = [doc for doc, _why in _documents(store, test) if doc is not None]
    # Each folder's names as the newest record that listed it saw them: an older record's listing (the one-record file
    # of 2026-11-27 among them) does not make a folder that a newer one saw read as new.
    newest = {}
    for doc in docs:
        for d, names in (doc.get("dirs") or {}).items():
            newest.setdefault(d, names)
    for doc in docs:
        answer, why = _intersection(doc, changed, names_changed, newest)
        if answer == "touched":
            return why
    return None


def _intersection(doc, changed, names_changed, listing=None):
    """listing: folder -> the names that the newest record listing it saw (observed_input); None: this record's own."""
    files, dirs = doc.get("files") or {}, doc.get("dirs") or {}
    listing = dirs if listing is None else listing
    git_paths = doc.get("git_paths") or ()
    for p in changed:
        if p in files:
            return "touched", "it read %s" % p
        if p in names_changed and (p.rpartition("/")[0] or ".") in dirs:
            return "touched", "it listed %s" % (p.rpartition("/")[0] or ".")
        if any(p.startswith(f.rstrip("/") + "/") or (GLOB.search(f) and fnmatch.fnmatchcase(p, f)) for f in git_paths):
            return "touched", "a Git read covered %s" % p
        # a folder it listed higher up gains an entry when the change adds (or deletes) p in a folder that is new
        # there (a glob of specs/*/page.md, or a walk, finds the file in it); an edit of a file that exists adds no
        # folder anywhere (2026-12-15: 9,296 door selections, 66,718 check-s, came from edits under folders that an
        # old record's listing lacked)
        if p not in names_changed:
            continue
        parts = p.split("/")
        for k in range(len(parts) - 1):
            up = "/".join(parts[:k]) or "."
            if up in dirs and parts[k] not in (listing.get(up, dirs[up]) or ()):
                return "touched", "it listed %s, which gains %s" % (up, parts[k])
    lists = doc.get("lists") or []
    for p in sorted(names_changed):
        x = _in_listing(p, lists)
        if x is not None:
            return "touched", "its git ls-files lists %s, which gains or loses %s" % (x or "the whole tree", p)
    if doc["format"] < 4 and any(blob is None and p.startswith(f.rstrip("/") + "/")
                                for f, blob in files.items() for p in changed):
        return "unknown", "its older record cannot tell a directory open from a Git subtree read"
    return "not touched", "it read none of the changed paths (%d files, %d folders%s)" % (
        len(files), len(dirs), ", %d git ls-files listings" % len(lists) if lists else "")
