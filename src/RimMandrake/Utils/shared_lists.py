#!/usr/bin/env python3
"""shared_lists.py - the pipeline test list and the boundary page list, one file per row.

Two writers that each added a row to one shared JSON file met as a merge conflict (14 on the page table and 5 on
pipeline_tests.json in 7 days, design/specs/2026-11-29-one-control-store/census.md table 4). Each row is now its own
file, so two different rows are two different files. Page: design/specs/2026-11-30-shared-lists-one-file-per-row/
boundary.md (the layout, the promises). Item: RIMMANDRAKE_SPLIT_SHARED_LISTS_ONE_FILE_PER_ROW.

    shared_lists.py add-test <test.py> --seconds N [--input GLOB]... [--any-change] [--why TEXT] [--whole-why TEXT]
                                                       an --input that names a whole folder or tree (`dir/*`, `*.py`) is
                                                       refused unless --whole-why says why the test reads all of it
                                                       (design/specs/2026-12-04-tests-name-their-part/boundary.md)
    shared_lists.py add-file <glob>                    a pipeline_files row
    shared_lists.py add-page <boundary.md> <tests.py>  a boundary page row
    shared_lists.py show pipeline|pages                the list as the one JSON file held it

Exit 0 written or shown; 1 refused (an input names a whole unit: the line gives the narrow form); 2 the row is there
already (its file named); 3 the folder cannot be read (cause named).
`--root DIR` acts on another tree (default: this repo)."""
import argparse
import hashlib
import json
import os
import re
import sys

TOP = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
PIPELINE_DIR = "src/RimMandrake/Utils/pipeline_tests.d"
PAGES_DIR = "src/RimMandrake/Utils/boundary_pages.d"
RETIRED = {PIPELINE_DIR: "src/RimMandrake/Utils/pipeline_tests.json",
           PAGES_DIR: "src/RimMandrake/Utils/boundary_pages.json"}
CONFIG = "_config.json"
TESTS, FILES = "tests", "pipeline_files"
STRIP = ("src/RimMandrake/", "design/specs/")
BAD = re.compile(r'[^A-Za-z0-9._+=@,-]')       # a Windows file name refuses * ? : < > | " \ (the D:\ mirror)


class Unreadable(ValueError):
    pass


def row_name(key):
    """-> the file name (with .json) of the row whose key is `key`: STRIP taken off the front, / as ., and each other
    character a Windows file name cannot hold as _. A hash distinguishes escaped characters and literal dots
    that could also come from a slash."""
    s = key
    for p in STRIP:
        if s.startswith(p):
            s = s[len(p):]
            break
    stripped = s.lstrip(".")
    stem, _ = os.path.splitext(stripped)
    s = stripped.replace("/", ".")
    t = BAD.sub("_", s)
    if t != s or "." in stem or t + ".json" == CONFIG:
        t += _key_suffix(key)
    return t + ".json"


def _key_suffix(key):
    return "~" + hashlib.sha1(key.encode("utf-8")).hexdigest()[:8]


def _new_row_path(root, folder, key):
    path = os.path.join(root, folder, row_name(key))
    # Callers already checked for the key. An occupied name can belong to a legacy row.
    if os.path.exists(path):
        path = path[:-len(".json")] + _key_suffix(key) + ".json"
    return path


def _parse(name, data):
    try:
        return json.loads(data)
    except (ValueError, UnicodeDecodeError) as e:
        raise Unreadable("%s: %s" % (name, e))


def _key(name, row, field, also=()):
    if not isinstance(row, dict):
        raise Unreadable("%s: a row is a JSON object (got %s)" % (name, type(row).__name__))
    for f in (field,) + tuple(also):
        v = row.get(f)
        if not isinstance(v, str) or not v:
            raise Unreadable("%s: the row has no %r (a non-empty string; got %r)" % (name, f, v))
    return row[field]


def _rows(files, sub, field, also=()):
    """files: {name under the folder: bytes} -> the rows of folder `sub` in file-name order; each holds a non-empty
    string at `field` (its key, once in the folder) and at each of `also`. Raises Unreadable."""
    pre = sub + "/" if sub else ""
    out, seen = [], {}
    for name in sorted(files):
        if not name.startswith(pre) or "/" in name[len(pre):] or not name.endswith(".json") or name == CONFIG:
            continue
        row = _parse(name, files[name])
        k = _key(name, row, field, also)
        if k in seen:
            raise Unreadable("%s: names %s, as %s does (a twin row)" % (name, k, seen[k]))
        seen[k] = name
        out.append(row)
    return out


def assemble_pipeline(files, where=PIPELINE_DIR):
    """{name under pipeline_tests.d: bytes} -> the list as the one JSON file held it. Raises Unreadable."""
    cfg = _parse("%s/%s" % (where, CONFIG), files[CONFIG]) if CONFIG in files else {}
    if not isinstance(cfg, dict) or TESTS in cfg or FILES in cfg:
        raise Unreadable("%s/%s: the config is a JSON object with no %s or %s key" % (where, CONFIG, TESTS, FILES))
    out = dict(cfg)
    out[TESTS] = _rows(files, TESTS, "test")
    out[FILES] = [r["glob"] for r in _rows(files, FILES, "glob")]
    return out


def assemble_pages(files):
    """{name under boundary_pages.d: bytes} -> {page: tests file}. Raises Unreadable."""
    return {r["page"]: r["tests"] for r in _rows(files, "", "page", ("tests",))}


def _files(root, folder):
    """-> {name under folder: bytes}, or None when the folder is absent. Raises Unreadable (the retired file present,
    or a read error)."""
    base, old = os.path.join(root, folder), os.path.join(root, RETIRED[folder])
    if os.path.exists(old):
        raise Unreadable("%s is retired: its rows live in %s/, one file per row (shared_lists.py); delete it"
                         % (RETIRED[folder], folder))
    if not os.path.isdir(base):
        return None
    out = {}
    try:
        for dp, _dn, fn in os.walk(base):
            for f in fn:
                p = os.path.join(dp, f)
                with open(p, "rb") as fh:
                    out[os.path.relpath(p, base).replace(os.sep, "/")] = fh.read()
    except OSError as e:
        raise Unreadable("%s: %s" % (folder, e))
    return out


def read_pipeline_tests(root=TOP):
    """-> the pipeline test list of the tree at `root` as one dict, or None when it has no folder. Raises Unreadable."""
    f = _files(root, PIPELINE_DIR)
    return None if f is None else assemble_pipeline(f)


def read_boundary_pages(root=TOP):
    """-> {page: tests file} of the tree at `root`, or None when it has no folder. Raises Unreadable."""
    f = _files(root, PAGES_DIR)
    return None if f is None else assemble_pages(f)


def need_pipeline_tests(root=TOP):
    """read_pipeline_tests, for a reader that cannot go on without the list: an absent folder raises Unreadable too."""
    cfg = read_pipeline_tests(root)
    if cfg is None:
        raise Unreadable("%s: no such folder under %s" % (PIPELINE_DIR, root))
    return cfg


def read_pipeline_tests_at(git, rev):
    """-> the pipeline test list of commit `rev`, read with `git` (a function: git(*args) -> CompletedProcess with text
    stdout), or None when the tree has no folder. Raises Unreadable when git cannot read the tree. One `ls-tree` and
    one `git show` for every SHOW_ARG_BYTES of arguments read the rows, not one `git show` per row (1,093 git calls and
    42 s on the 1,092-row folder of 2026-12-16)."""
    r = git("ls-tree", "-r", "-z", "-l", rev, "--", PIPELINE_DIR + "/", RETIRED[PIPELINE_DIR])
    if r.returncode:
        raise Unreadable("git ls-tree %s: %s" % (rev, (r.stderr or "").strip()))
    entries = []                                  # (path, size or None): "<mode> <type> <oid> <size>\t<path>"
    for e in (r.stdout or "").split("\0"):
        if e:
            head, _, n = e.partition("\t")
            size = head.split()[-1]
            entries.append((n, int(size) if size.isdigit() else None))
    names = [n for n, _ in entries]
    if RETIRED[PIPELINE_DIR] in names:
        raise Unreadable("%s is retired: its rows live in %s/" % (RETIRED[PIPELINE_DIR], PIPELINE_DIR))
    if not names:
        return None
    files = {}
    chunk, used = [], 0
    for n, size in entries + [(None, None)]:
        if n is None or used + len(n) > SHOW_ARG_BYTES:
            files.update(_show_rows(git, rev, chunk))
            chunk, used = [], 0
        if n is not None:
            chunk.append((n, size))
            used += len(n) + len(rev) + 2
    return assemble_pipeline({n[len(PIPELINE_DIR) + 1:]: v for n, v in files.items()})


SHOW_ARG_BYTES = 100000   # danger: one argv over the OS limit (E2BIG; macOS ARG_MAX 1 MiB) fails the read; 1,092 rows
#                           took ~125 kB on 2026-12-16, so a list ten times longer still reads in about 13 calls


def _show(git, rev, n):
    s = git("show", "%s:%s" % (rev, n))
    if s.returncode:
        raise Unreadable("git show %s:%s: %s" % (rev, n, (s.stderr or "").strip()))
    return s.stdout


def _show_rows(git, rev, chunk):
    """chunk: [(path, blob size)] -> {path: text}. One `git show` prints the blobs back to back; the sizes from ls-tree
    split them. When the text is not the blobs' bytes (a text-mode newline change, another locale, a size unknown) each
    row is read alone, as before."""
    if not chunk:
        return {}
    if all(size is not None for _, size in chunk):
        s = git("show", *["%s:%s" % (rev, n) for n, _ in chunk])
        out = s.stdout or ""
        try:
            raw = out.encode("utf-8", "surrogateescape")
        except UnicodeEncodeError:
            raw = None
        if not s.returncode and raw is not None and len(raw) == sum(size for _, size in chunk):
            got, at = {}, 0
            for n, size in chunk:
                got[n] = raw[at:at + size].decode("utf-8", "surrogateescape")
                at += size
            return got
    return {n: _show(git, rev, n) for n, _ in chunk}


def digest(root, folder):
    """-> sha256 hex over every file of the folder (its name and bytes, in name order); '' when it is absent."""
    f = _files(root, folder)
    if f is None:
        return ""
    h = hashlib.sha256()
    for n in sorted(f):
        h.update(n.encode("utf-8") + b"\0" + hashlib.sha256(f[n]).digest())
    return h.hexdigest()


def _dump(obj):
    return json.dumps(obj, indent=2, ensure_ascii=False) + "\n"


def _write(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(_dump(obj))
    os.replace(tmp, path)


def _clear(folder):
    for dp, _dn, fn in os.walk(folder):
        for f in fn:
            if f.endswith(".json"):
                os.remove(os.path.join(dp, f))


def write_pipeline_tests(root, cfg):
    """Write `cfg` (the dict the one JSON file held) as the folder under `root`, replacing every row file there."""
    base = os.path.join(root, PIPELINE_DIR)
    _clear(base)
    _write(os.path.join(base, CONFIG), {k: v for k, v in cfg.items() if k not in (TESTS, FILES)})
    for t in cfg.get(TESTS, ()):
        _write(os.path.join(base, TESTS, row_name(t["test"])), t)
    for g in cfg.get(FILES, ()):
        _write(os.path.join(base, FILES, row_name(g)), {"glob": g})


def write_boundary_pages(root, pages, doc=None):
    """Write `pages` ({page: tests file}) as the folder under `root`, replacing every row file there."""
    base = os.path.join(root, PAGES_DIR)
    _clear(base)
    if doc:
        _write(os.path.join(base, CONFIG), {"_doc": doc})
    for p, t in pages.items():
        _write(os.path.join(base, row_name(p)), {"page": p, "tests": t})


def _add(path, row, what):
    if os.path.exists(path):
        print("THERE ALREADY: %s has its row: %s" % (what, path))
        return 2
    _write(path, row)
    print("WROTE %s" % path)
    return 0


def _whole_inputs(root, row, path):
    """-> the refusal lines of a new row's inputs that name a whole unit (tests_name_their_part.py, its page
    design/specs/2026-12-04-tests-name-their-part/boundary.md); empty: write."""
    sys.path.insert(0, os.path.join(TOP, "src", "RimMandrake", "rimflow"))
    import tests_name_their_part as TNP
    place = os.path.relpath(path, root).replace(os.sep, "/")
    return TNP.refuse_rows({row["test"]: row}, place, root)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=TOP)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add-test")
    a.add_argument("test")
    a.add_argument("--seconds", type=float, required=True)
    a.add_argument("--input", action="append", default=[])
    a.add_argument("--any-change", action="store_true")
    a.add_argument("--why")
    a.add_argument("--whole-why", help="why the test reads a whole folder or tree that an --input names")
    sub.add_parser("add-file").add_argument("glob")
    p = sub.add_parser("add-page")
    p.add_argument("page")
    p.add_argument("tests")
    sub.add_parser("show").add_argument("which", choices=("pipeline", "pages"))
    a = ap.parse_args(argv)
    try:                       # a broken folder is named first: a new row beside it would hide nothing
        pipe, pages = read_pipeline_tests(a.root), read_boundary_pages(a.root)
    except Unreadable as e:
        print("UNREADABLE: %s" % e)
        return 3
    if a.cmd == "show":
        print(_dump(pipe if a.which == "pipeline" else pages), end="")
        return 0
    if a.cmd == "add-test":
        row = {"test": a.test, "seconds": int(a.seconds) if a.seconds == int(a.seconds) else a.seconds}
        if a.input:
            row["inputs"] = a.input
        if a.any_change:
            row["any_change"] = True
        if a.why:
            row["_why"] = a.why
        if a.whole_why:
            row["whole_why"] = a.whole_why
        if pipe and any(t["test"] == a.test for t in pipe[TESTS]):
            print("THERE ALREADY: %s has a row in %s/%s" % (a.test, PIPELINE_DIR, TESTS))
            return 2
        path = _new_row_path(a.root, os.path.join(PIPELINE_DIR, TESTS), a.test)
        refused = _whole_inputs(a.root, row, path)
        if refused:
            print("\n".join(refused))
            return 1
        return _add(path, row, a.test)
    if a.cmd == "add-file":
        if pipe and a.glob in pipe[FILES]:
            print("THERE ALREADY: %s has a row in %s/%s" % (a.glob, PIPELINE_DIR, FILES))
            return 2
        path = _new_row_path(a.root, os.path.join(PIPELINE_DIR, FILES), a.glob)
        return _add(path, {"glob": a.glob}, a.glob)
    if pages and a.page in pages:
        print("THERE ALREADY: %s has a row in %s" % (a.page, PAGES_DIR))
        return 2
    path = _new_row_path(a.root, PAGES_DIR, a.page)
    return _add(path, {"page": a.page, "tests": a.tests}, a.page)


if __name__ == "__main__":
    sys.exit(main())
