#!/usr/bin/env python3
"""The pre-judgement certificate (guard PRE_JUDGEMENT_CERTIFICATE, design/specs/2026-11-15-cheap-guards-at-every-door.md
section 4; item RIMMANDRAKE_CERTIFY_BARS_BEFORE_JUDGE_RED_TEST_WENT_IN). The owner, 2026-11-15: "how do we certify then
that it has all the tests needed to pass before we throw it to judgement? ... No reason to send it in knowing it will
fail, right?"

No blind judge and no in-game driver goes in on a mod while a program can already see one of its bars is red. For every
bar, every offline test that decides it (bar["offline_decides"]) is read on four clauses:
  decided            an offline bar (proves_at 2 or 4-5) names at least one offline decider, each also in its decides
  registered         the decider is in the table, with a file that exists and a command
  ran_on_this_build  its recorded run carries test_build (the test's `reads` and own file, every file of the C# test
                     program a declared .cs is in, and the whole mod folder but media for a test that declares only test
                     files), and that is the hash now; a run that recorded its command must have run the table's
                     command as it is now (RIMMANDRAKE_STAMP_CERTIFICATE_WITH_PRODUCTION_CODE_NOT_ONLY_READS)
  green              the run's rc is 0 and result PASS, and the test carries no `known_red`
  red_seen           the decider was seen to fail: PASS on a recorded red run (version/evidence/red_seen.json, written
                     only by red_seen(): a planted fault applied, the test run and seen non-zero, the fault reversed)
                     against the test entry and its helpers, or the file when the entry cannot be traced;
                     WARN "grandfathered" for a test unchanged since its mod's
                     version/evidence/red_seen_grandfather.json was written (once, by grandfather()); REFUSED for a new
                     or edited deciding test with no proof (RIMMANDRAKE_RECORD_RED_SEEN_PER_TEST_OR_PASSED_GREEN)
Before an in-game visit (to="in_game") every in-game scene that decides a bar is also read on
  asks_on_empty_game the scene, run on an empty game (Utils/scene_empty_game.py: every bridge call a bare success), has no
                     row that reads PASS: a check that passes with nothing on the map tests nothing
                     (RIMMANDRAKE_DRYRUN_SCENES_ON_EMPTY_GAME_THREE_PASSED). Two harnesses have an adapter: FlowWorks'
                     concept_scenes.py STAGE3_SCENES and a file with a module-level modcheck suite whose chain the test
                     names as its entry (suite_vacuous); a scene in any other harness is did_not_run.
No model is called anywhere. `run_offline` is the path to pass for a stale table: it reruns the offline tests that are
stale, red or unstamped and stamps each with its build (`maturation.py certificate <Mod> --run`, zero tokens; a full
pass is `--all "<why>"`, a named act: owner, 2026-11-21, only the checks a change touches run again). A table that cannot be read is "did not run":
the guard lets the mod through and says so.

Contract: the docstring of acceptance/guard_judge_certificate_accept.py (the filing seat's; the builder does not edit it).
"""
from collections import Counter
import ast
import atexit
import copy
import datetime
import glob
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import time

import check_margin as CM
import conductor_assert as CA   # the Conductor's assertion that a passed check passes again (2026-12-10)
import plant_record as PR       # the record a red-seen writes before it plants (a SIGKILL skips every finally)
import probe_result
import rerun_relation as RR

TABLE = "version/test_table.json"
RUN_TIMEOUT_S = 6000      # the slowest measured offline decider is FlowWorks' C# suite, 531 s # budget: danger=a hung deciding test holds the certificate; longest=599s (the slowest offline PASS on a loaded machine, 2026-11-24)
# how long red_seen's no-fault probe waits before it reads the command as started. Danger: a probe as long as the test
# doubles every red proof (live commands run for minutes); evidence: a start-up death (import, shell syntax) ends in
# under 2 s, measured on the 46 Pyrelands live commands, 2026-11-20 (table_commands_start.py)
# budget: danger=a probe as long as the test doubles every red proof; longest=2s (start-up deaths of the 46 Pyrelands live
# budget: commands, 2026-11-20)
START_PROBE_S = 20
RED_SEEN = "version/evidence/red_seen.json"
# what a game loads only from a build and a deploy, never from the tree (red_seen refuses an in-game check planted there)
GAME_LOADED_EXT = (".cs", ".csproj", ".xml", ".dll")
GRANDFATHER = "version/evidence/red_seen_grandfather.json"
OFFLINE_STAGES = ("2", "4-5")   # a bar proving at one of these stages is decided offline
# budget: danger=a hung scene on an empty game holds the certificate; longest=0.15s (FlowWorks' 17 scenes, 2026-11-18)
EMPTY_GAME_TIMEOUT_S = 120      # FlowWorks' 17 scenes on an empty game: 0.15 s measured 2026-11-18
# budget: danger=a hung git apply holds red-seen with its fault planted; longest=1s (a one-file plant and its reverse,
# budget: the selftest fixtures, 2026-11-27)
GIT_APPLY_TIMEOUT_S = 60


def tpath(root, mod):
    return os.path.join(root, "design", "concepts", mod, TABLE)


# A file's content hash is kept beside its stat stamp, so build_id reads a file again only when the stamp moved. One
# dry Maturation tick hashed 1,835 mod files (452 MB of textures, art sources and defs) every tick, and the pages that
# the WSL VM had evicted came back charged to the tick's 1G cgroup (Archmagi 2026-12-05,
# RIMMANDRAKE_SLIM_TICK_MEMORY_AGAIN_EVERY_TICK_AT_ONE_GIG). The stamps of a clone live in its git dir.
HASHES_FILE = "rm-content-hashes-v1.json"
# a stamp younger than this may hide a second write in the same clock tick (git's racy-clean case): never trusted
RACY_S = 2.0
_hashes = {}            # the hashes file's path ("" for a root with no git dir) -> {"path", "entries", "dirty"}


def _sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _stamp(st):
    return [st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns]


def _hash_store(root):
    """-> the stamps of `root`: loaded once per process from its git dir; an unreadable file starts empty (a cache)."""
    gitdir = os.path.join(root, ".git")
    path = os.path.join(gitdir, HASHES_FILE) if os.path.isdir(gitdir) else ""
    store = _hashes.get(path)
    if store is None:
        entries = {}
        if path and os.path.exists(path):
            try:
                with open(path, encoding="utf-8") as f:
                    got = json.load(f)
                entries = got if isinstance(got, dict) else {}
            except (OSError, ValueError) as e:      # a torn or unreadable cache is rebuilt by the reads below
                print("judge_certificate: %s not read (%s: %s); hashing every file" % (path, type(e).__name__, e))
        store = _hashes[path] = {"path": path, "entries": entries, "dirty": False}
    return store


def flush_hashes():
    """Write each changed store back, with the entries of files that still exist (also run at process exit)."""
    for store in list(_hashes.values()):
        if not (store["path"] and store["dirty"] and os.path.isdir(os.path.dirname(store["path"]))):
            continue        # nothing changed, or the clone is gone (a fixture removed before exit)
        keep = {k: v for k, v in store["entries"].items() if os.path.isfile(k)}
        tmp = "%s.%d.tmp" % (store["path"], os.getpid())
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(keep, f, separators=(",", ":"))
            os.replace(tmp, store["path"])
            store["dirty"] = False
        except OSError as e:    # the next process hashes again: slower, never wrong
            print("judge_certificate: %s not written (%s: %s)" % (store["path"], type(e).__name__, e))


atexit.register(flush_hashes)


def _file_hash(p, store=None):
    """-> the sha256 of the file's content; with a store, the kept hash when the file's stat stamp is unchanged."""
    if store is None:
        return _sha256_file(p)
    key = os.path.abspath(p)
    st = os.stat(key)
    stamp = _stamp(st)
    hit = store["entries"].get(key)
    if isinstance(hit, list) and len(hit) == 2 and hit[0] == stamp:
        return hit[1]
    digest = _sha256_file(key)
    if time.time() - max(st.st_mtime, st.st_ctime) > RACY_S and _stamp(os.stat(key)) == stamp:
        store["entries"][key] = [stamp, digest]
        store["dirty"] = True
    elif store["entries"].pop(key, None) is not None:
        store["dirty"] = True
    return digest


def build_id(root, paths, skip_media=False, skip_records=False, only_suffix=None, head=None):
    """-> a hash of the CONTENT of these repo-relative files, in a fixed order; a directory hashes every file under it
    (by its path inside the directory), a missing path hashes as missing. Content, never a time: the same bytes give
    the same id. A file is read only when its stat stamp moved since its last hash (_file_hash's store).
    skip_media: skip MEDIA_EXT files when walking a directory whose own path is not under MEDIA_DIRS (Textures/Sounds),
    so a slim clone (no media on disk) and a full clone give the same id for declared mod/evidence directories.
    skip_records: skip the certificate's own records (OWN_RECORDS_RX) when walking a directory; a record named as a path
    itself is still hashed.
    only_suffix: a tuple of file endings; a directory hashes only files with these endings (a file named as a path itself
    is hashed whatever its ending).
    head: {repo-relative path: sha256 of HEAD's bytes, or None when HEAD lacks it} (_head_view): each such path hashes as
    HEAD holds it, whatever its bytes on disk, so a runner clone gives the id a plain clone at HEAD gives."""
    h = hashlib.sha256()
    store = _hash_store(root)
    head = head or {}
    seen = (_scope.setdefault(("file", os.path.normpath(root), bool(head)), {}) if _scope is not None else None)
    for p in sorted(dict.fromkeys(str(x).rstrip("/") for x in paths or [] if x)):
        full = os.path.join(root, p)
        if seen is not None and p in seen:          # one certify() call: a file is stat'ed once, however many tests
            h.update(seen[p])
            continue
        under = sorted(q for q in head if q.startswith(p + "/") and head[q])    # HEAD's laid files in a folder p
        if p in head:
            line = ("F %s %s\n" % (p, head[p]) if head[p] else "M %s\n" % p).encode()
            if seen is not None:
                seen[p] = line
            h.update(line)
        elif os.path.isfile(full):
            line = ("F %s %s\n" % (p, _file_hash(full, store))).encode()
            if seen is not None:
                seen[p] = line
            h.update(line)
        elif os.path.isdir(full) or under:
            drop_media = skip_media and not any(part in MEDIA_DIRS for part in p.replace("\\", "/").split("/"))
            h.update(("D %s\n" % p).encode())

            def kept(rel_in, f):
                if drop_media and f.lower().endswith(MEDIA_EXT):
                    return False
                if only_suffix and not f.endswith(only_suffix):
                    return False
                return not (skip_records and OWN_RECORDS_RX.search(_rel(root, os.path.join(full, rel_in))))
            lines = []          # (walk-order key, line): files of a folder before its subfolders, each sorted by name
            for d, dirs, files in os.walk(full):
                dirs[:] = sorted(x for x in dirs if x not in ("bin", "obj", "__pycache__", ".git"))
                for f in sorted(files):
                    fp = os.path.join(d, f)
                    rel_in = os.path.relpath(fp, full).replace(os.sep, "/")
                    if not kept(rel_in, f):
                        continue
                    q = p + "/" + rel_in
                    if q in head:
                        if not head[q]:
                            continue        # laid from the pointer, absent at HEAD
                        digest = head[q]
                    else:
                        digest = _file_hash(fp, store)
                    lines.append((_walk_key(rel_in), "  %s %s\n" % (rel_in, digest)))
            extra = []          # HEAD's files that the pointer lacks: absent on disk
            for q in under:
                rel_in = q[len(p) + 1:]
                parts = rel_in.split("/")
                if (os.path.lexists(os.path.join(root, q)) or not kept(rel_in, parts[-1])
                        or any(x in ("bin", "obj", "__pycache__", ".git") for x in parts[:-1])):
                    continue
                extra.append((_walk_key(rel_in), "  %s %s\n" % (rel_in, head[q])))
            if extra:
                lines = sorted(lines + extra, key=lambda x: x[0])
            for _k, line in lines:
                h.update(line.encode())
        else:
            h.update(("M %s\n" % p).encode())
    return h.hexdigest()[:20]


def _walk_key(rel_in):
    """-> the sort key of a path inside a walked folder that gives os.walk's order (top-down, sorted names): a folder's
    own files before its subfolders."""
    parts = rel_in.split("/")
    return tuple((1, x) for x in parts[:-1]) + ((0, parts[-1]),)


_RUNNER = {}            # realpath of a root -> is it a runner clone (read once per process)


def _head_view(root):
    """-> {repo-relative path: sha256 of the bytes HEAD holds there, or None when HEAD lacks the path} for each path that
    a runner clone holds at the verified pointer's bytes (verified_pointer.laid_paths); {} in any other clone.
    A runner clone (the dispatch clone the tick reads from) keeps the newest data under the pointer's pipeline code, and a
    mod's test can read a pipeline file (src/RimMandrake/Utils/rmpaths.py). Hashed as laid, that test's build differed
    from the build every other clone stamps, so the zero-token rerun found it fresh and the tick found it stale, for
    good (RIMMANDRAKE_REPAIR_WRECKEDMACHINES_FORM_REFUSAL_AT_THE_RUN_SIX, 2026-12-11: T_SALVAGE_RULE and
    T_REPAIR_STATE_WALK). When the overlay or HEAD cannot be read, the view is {} and says why on stderr: the bytes on
    disk are hashed, which can only refuse a stamp (stale), never pass one."""
    try:
        utils = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Utils")
        if utils not in sys.path:
            sys.path.append(utils)
        import verified_pointer as VP
        key = os.path.realpath(root)
        if key not in _RUNNER:      # a clone is a runner or not for the life of a process (git config rm.runsVerified)
            _RUNNER[key] = os.path.exists(os.path.join(root, ".git")) and VP.is_runner(root)
        if not _RUNNER[key]:
            return {}
        laid = sorted(VP.laid_paths(root))
    except (ImportError, OSError, RuntimeError, ValueError, subprocess.SubprocessError) as e:
        print("judge_certificate: the runner overlay of %s was not read (%s: %s); hashing the bytes on disk"
              % (root, type(e).__name__, e), file=sys.stderr)
        return {}
    if not laid:
        return {}
    try:
        # the two git calls below: a hung git call would hold the tick's certificate reading; no hang is measured. One
        # measured run of ls-tree on /home/mandrake/rm/dispatch (4 laid paths) took 0.0 s at load 1.8 per CPU,
        # 2026-12-11. A call that passes the limit ends no work: the bytes on disk are hashed
        lt = subprocess.run(["git", "-C", root, "--literal-pathspecs", "ls-tree", "-z", "HEAD", "--", *laid],
                            capture_output=True, timeout=120, stdin=subprocess.DEVNULL)  # budget: danger=a hung git holds the tick; longest=1s
        if lt.returncode:
            raise RuntimeError("git ls-tree HEAD exit %d: %s" % (lt.returncode, lt.stderr.decode(errors="replace")))
        blobs = {}
        for ent in lt.stdout.split(b"\0"):
            if not ent:
                continue
            meta, _tab, path = ent.partition(b"\t")
            m = meta.split()
            if len(m) == 3 and m[1] == b"blob":
                blobs[path.decode("utf-8", "surrogateescape")] = m[2].decode()
        view = {q: None for q in laid}
        if blobs:
            order = sorted(blobs)
            cf = subprocess.run(["git", "-C", root, "cat-file", "--batch"], capture_output=True, timeout=120,  # budget: danger=a hung git holds the tick; longest=1s
                                input="".join(blobs[q] + "\n" for q in order).encode())
            if cf.returncode:
                raise RuntimeError("git cat-file exit %d: %s" % (cf.returncode, cf.stderr.decode(errors="replace")))
            out, i = cf.stdout, 0
            for q in order:
                nl = out.index(b"\n", i)
                hdr = out[i:nl].split()
                if len(hdr) != 3 or hdr[1] != b"blob":
                    raise RuntimeError("git cat-file: no blob for %s (%r)" % (q, out[i:nl]))
                size = int(hdr[2])
                view[q] = hashlib.sha256(out[nl + 1:nl + 1 + size]).hexdigest()
                i = nl + 1 + size + 1
        return view
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as e:
        print("judge_certificate: HEAD's bytes of the laid paths of %s were not read (%s: %s); hashing the bytes on "
              "disk" % (root, type(e).__name__, e), file=sys.stderr)
        return {}


APPEND_ONLY = ("infrastructure/state/ledger/",)
# the pipeline's shared folders: a mod check's stamp covers a helper here only when the row's `reads_decide` names it with
# the result it decides (tests earn their place, part 4: a harness or build helper decides no result, and a repair of
# its form staled every mod check that named it)
SHARED_HELPERS = ("src/RimMandrake/Utils/", "src/RimMandrake/rimflow/")
# the records a `certificate --run` writes itself (each stamp in the test table, a replayed red proof): a test that
# declares a folder holding them would be staled by the run that stamped it, so the next tick reads "left its own build
# stale" and never reruns (RIMMANDRAKE_REPAIR_WRECKEDMACHINES_FORM_REFUSAL_AT_THE_RUN_TWO: WreckedMachines'
# T_ONBOARDING_COMPLETE declared version/evidence, 2026-12-10). A record named in reads itself still counts.
OWN_RECORDS_RX = re.compile(r"^design/concepts/[^/]+/version/(?:test_table\.json|evidence/red_seen\.json)$")
# media: a slim clone holds none, so a stamp that hashed them would differ between a slim and a full clone of one commit
MEDIA_EXT = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tga", ".dds", ".psd", ".wav", ".ogg", ".mp3", ".mp4")
MEDIA_DIRS = ("Textures", "Sounds")
MEDIA_EXT_RX = re.compile(r"(?i)\.(?:png|jpg|jpeg|webp|gif|bmp|tga|dds|psd|wav|ogg|mp3|mp4)\b")
MEDIA_DIR_RX = re.compile(r'["\'\\/](?:Textures|Sounds)["\'\\/]')
MEDIA_SCAN_EXT = (".py", ".sh", ".cs", ".ps1", ".js", ".ts")
SKIP_DIRS = ("bin", "obj", "__pycache__", ".git")
_scope = None           # a memo that lives for one certify() call only (the tree does not change while it reads)


def _scoped(key, fn):
    if _scope is None:
        return fn()
    if key not in _scope:
        _scope[key] = fn()
    return _scope[key]


def _rel(root, p):
    return os.path.relpath(p, root).replace(os.sep, "/")


def _is_test_path(p):
    """A test's own file: a selftest_/test_ script, or anything in a SelfTest*/tests folder."""
    parts = str(p).replace("\\", "/").split("/")
    base = parts[-1]
    return base.startswith(("selftest_", "test_")) or any(
        x.startswith("SelfTest") or x.endswith("SelfTest") or x in ("tests", "Tests") for x in parts[:-1])


def _csproj_compiles(root, proj, seen=None):
    """-> the repo-relative files the C# project builds from: the project file, its <Compile Include> items (globs
    expanded; every .cs under its folder when EnableDefaultCompileItems is not false) and, to a fixed point, those of each
    <ProjectReference>. A lexical read: a Remove or a condition is ignored, so the list can only be too wide."""
    seen = set() if seen is None else seen
    full = os.path.normpath(os.path.join(root, proj))
    if full in seen or not os.path.isfile(full):
        return []
    seen.add(full)
    try:
        with open(full, encoding="utf-8-sig", errors="replace") as f:
            text = re.sub(r"<!--.*?-->", "", f.read(), flags=re.S)
    except OSError:
        return [proj]
    d, out = os.path.dirname(full), [_rel(root, full)]
    if not re.search(r"<EnableDefaultCompileItems>\s*false\s*</EnableDefaultCompileItems>", text, re.I):
        for dp, dirs, files in os.walk(d):
            dirs[:] = sorted(x for x in dirs if x not in SKIP_DIRS)
            out += [_rel(root, os.path.join(dp, x)) for x in sorted(files) if x.endswith(".cs")]
    for inc in re.findall(r"<Compile\s+Include\s*=\s*\"([^\"]+)\"", text):
        for one in inc.split(";"):
            pat = os.path.normpath(os.path.join(d, one.strip().replace("\\", "/")))
            hits = glob.glob(pat, recursive=True) if any(c in pat for c in "*?[") else [pat]
            out += [_rel(root, h) for h in sorted(hits)]
    for ref in re.findall(r"<ProjectReference\s+Include\s*=\s*\"([^\"]+)\"", text):
        out += _csproj_compiles(root, _rel(root, os.path.join(d, ref.replace("\\", "/"))), seen)
    return out


def _test_program(root, p):
    """-> the files of the C# test program that compiles declared file `p`, or [] when `p` is in no test program.
    A test program is an Exe project: the nearest .csproj above `p` (to the root) that says <OutputType>Exe; it
    compiles the production C# it tests, so a declared check file reads every file the program builds from (the C#
    SelfTest is one exe: each check links the runner, which names every check). When no .csproj stands above a file
    in a SelfTest folder (a copy of part of a tree), every .cs under the nearest Source folder counts."""
    if not str(p).endswith(".cs"):
        return []
    rootn = os.path.normpath(root)
    d = os.path.dirname(os.path.normpath(os.path.join(root, p)))
    while True:
        projs = sorted(x for x in os.listdir(d) if x.endswith(".csproj")) if os.path.isdir(d) else []
        if projs:
            proj = os.path.join(d, projs[0])
            try:
                with open(proj, encoding="utf-8-sig", errors="replace") as f:
                    exe = bool(re.search(r"<OutputType>\s*Exe\s*</OutputType>", f.read(), re.I))
            except OSError:
                exe = False
            return _scoped(("program", rootn, proj), lambda: _csproj_compiles(root, _rel(root, proj))) if exe else []
        if d == rootn or os.path.dirname(d) == d or not d.startswith(rootn):
            break
        d = os.path.dirname(d)
    if not _is_test_path(p):
        return []
    parts = str(p).split("/")
    if "Source" not in parts:
        return []
    src = "/".join(parts[:len(parts) - parts[::-1].index("Source")])
    return _scoped(("source", rootn, src), lambda: _tree_files(root, src, (".cs",)))


def _tree_files(root, d, only=None):
    """-> the repo-relative files under folder `d` (media and build folders left out; `only`: these endings alone)."""
    out = []
    for dp, dirs, files in os.walk(os.path.join(root, d)):
        dirs[:] = sorted(x for x in dirs if x not in SKIP_DIRS)
        for x in sorted(files):
            if x.lower().endswith(MEDIA_EXT) or (only and not x.endswith(only)):
                continue
            out.append(_rel(root, os.path.join(dp, x)))
    return out


def _mod_dir(root, paths):
    """-> the folder of the mod (src/<tier>/<Mod>, with an About/About.xml) that a declared path lies in, or None."""
    for p in paths:
        m = re.match(r"(src/[^/]+/[^/]+)/", str(p))
        if m and os.path.isfile(os.path.join(root, m.group(1), "About", "About.xml")):
            return m.group(1)
    return None


def reads_decide(t):
    """-> {path: the result it decides} from a row's `reads_decide`; anything else reads as {}."""
    v = t.get("reads_decide")
    return {str(k).rstrip("/"): str(w) for k, w in v.items() if k and isinstance(w, str) and w.strip()} \
        if isinstance(v, dict) else {}


def unstated_helper(t, p):
    """True when a read p is a shared helper the row states no result for: under SHARED_HELPERS (or one of those folders
    whole), not the row's own file,
    not a test script (a mod with no folder keeps its tests in Utils: DirectSun), and not named in `reads_decide`."""
    p = str(p).rstrip("/")
    return ((p + "/").startswith(SHARED_HELPERS) and p != str(t.get("file") or "").rstrip("/") and not _is_test_path(p)
            and p not in reads_decide(t))


def test_paths(root, t):
    """-> the repo-relative paths a test's build is the content of:
    - its declared `reads` and its own `file`; a read of the ledger is left out: it is append-only (an event once
      written stays), and every seat's ledger write would otherwise stale a record test the moment it was stamped
      (Pyrelands' RECORD_ART_SHEET names infrastructure/state/ledger/events/ as its file and a read);
    - for a declared .cs of a C# test program, every file that program compiles: the production C# it tests
      (RIMMANDRAKE_STAMP_CERTIFICATE_WITH_PRODUCTION_CODE_NOT_ONLY_READS: 38 FlowWorks rows declared only SelfTest .cs);
    - a shared helper (unstated_helper) is left out: its stamp covers the mod's own files and what the row names in
      `reads_decide` with the result it decides;
    - when nothing above is production (only test files: a Python check that globs the mod's Defs and Source), the
      mod's whole folder but media: what it reads cannot be read, so any change of the mod stales it (root CLAUDE.md
      §After a change: a check whose relation cannot be read runs again). Declaring its reads narrows it."""
    paths = [str(p).rstrip("/") for p in list(t.get("reads") or []) + ([t["file"]] if t.get("file") else []) if p]
    paths = [p for p in paths if not p.startswith(APPEND_ONLY)]
    paths = [p for p in paths if not unstated_helper(t, p)]
    extra = [x for p in paths for x in _test_program(root, p)]
    if paths and all(_is_test_path(p) for p in paths + extra):
        mod = _mod_dir(root, paths)
        if mod:
            extra += _scoped(("tree", os.path.normpath(root), mod), lambda: _tree_files(root, mod))
    return list(dict.fromkeys(paths + extra))


def reads_suffix(t):
    """-> the tuple of file endings a test declares in `reads_suffix`, or None: a folder in its reads then counts only the
    files that end so. A check that scans a whole tenant mod for .cs and .xml declares the folder and [".cs", ".xml"], so
    another seat's commit to a .py file there does not stale its certificate again after each zero-token rerun
    (Ignition's T_HANDOFF_CENSUS_OFFLINE, 2026-12-10: four reruns in 36 minutes and no blind look)."""
    v = t.get("reads_suffix")
    out = tuple(str(x) for x in v if isinstance(x, str) and x) if isinstance(v, list) else ()
    return out or None


def test_build(root, t, as_run=False):
    """-> build_id of test_paths: the test's reads and file, and the production code its run builds or reads. In a runner
    clone a path laid at the pointer's bytes reads as HEAD holds it (_head_view), so the reading equals every other
    clone's stamp. as_run: the bytes on disk, as a run here uses them; a run's stamp (run_offline) takes this, so a runner
    clone never stamps HEAD's build for a run on the pointer's code."""
    paths = test_paths(root, t)
    suffix = reads_suffix(t)
    key = ("build", os.path.normpath(root), tuple(paths), suffix, bool(as_run))
    return _scoped(key, lambda: build_id(root, paths, skip_media=True, skip_records=True, only_suffix=suffix,
                                         head=None if as_run else _scoped(("head", os.path.normpath(root)),
                                                                          lambda: _head_view(root))))


def read_table(root, mod):
    """-> (table, None) or (None, why)."""
    p = tpath(root, mod)
    try:
        with open(p, encoding="utf-8") as f:
            tt = json.load(f)
    except FileNotFoundError:
        return None, "no file at %s" % os.path.relpath(p, root)
    except (OSError, ValueError) as e:
        return None, "%s cannot be read: %s" % (os.path.relpath(p, root), e)
    if not isinstance(tt, dict) or not isinstance(tt.get("tests"), dict) or not isinstance(tt.get("bars"), list):
        return None, "%s holds no tests object and bars list" % os.path.relpath(p, root)
    return tt, None


def _write_table(root, mod, tt):
    p = tpath(root, mod)
    with open(p, "rb") as f:
        old = f.read()
    nl, ascii_only = old.endswith(b"\n"), all(c < 128 for c in old)     # keep the file's own spelling: a diff of stamps
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(json.dumps(tt, indent=1, ensure_ascii=ascii_only) + ("\n" if nl else ""))
    os.replace(tmp, p)


def _run_env():
    """A test's environment: ours, writing no bytecode, so a certificate run leaves the tree it read byte-for-byte as it
    found it (a red proof checks exactly that)."""
    return dict(os.environ, PYTHONDONTWRITEBYTECODE="1")


def _last_line(*texts):
    for t in texts:
        lines = [x.strip() for x in str(t or "").splitlines() if x.strip()]
        if lines:
            return lines[-1]
    return ""


def effective_stamp(root, mod, tid, test, build):
    """Keep the table's evidence, with a renewal for this content by a landed Tweak."""
    old = test.get("runs_today") if isinstance(test.get("runs_today"), dict) else {}
    if old.get("ran") and (old.get("rc") != 0 or old.get("build") == build):
        return old
    if os.path.isdir(os.path.join(root, "design", "concepts", mod, "version", "tweaks")):
        import tweak
        return tweak.certificate_stamp(root, mod, tid, test, build) or old
    return old


def _media_registry_refresh(node):
    """Prove a registration refresh leaves offline chains untouched.

    The original pair must be appended and continued before a globals store.
    This permits the real live-scene recovery wrapper, not arbitrary rebinding.
    """
    allowed = set()
    for loop in ast.walk(node):
        if not (isinstance(loop, ast.For) and ast.dump(loop.iter) == ast.dump(ast.parse("suite.chains", mode="eval").body)
                and isinstance(loop.target, ast.Tuple) and len(loop.target.elts) == 2
                and all(isinstance(v, ast.Name) for v in loop.target.elts)):
            continue
        name, function = (v.id for v in loop.target.elts)
        for index, guard in enumerate(loop.body):
            if not (isinstance(guard, ast.If) and not guard.orelse and len(guard.body) == 2
                    and isinstance(guard.body[-1], ast.Continue)):
                continue
            test = ast.parse(name + " in suite.offline_chains", mode="eval").body
            terms = guard.test.values if isinstance(guard.test, ast.BoolOp) and isinstance(guard.test.op, ast.Or) else [guard.test]
            keep = guard.body[0].value if isinstance(guard.body[0], ast.Expr) else None
            if not (any(ast.dump(v) == ast.dump(test) for v in terms) and isinstance(keep, ast.Call)
                    and isinstance(keep.func, ast.Attribute) and keep.func.attr == "append"
                    and isinstance(keep.func.value, ast.Name) and not keep.keywords and len(keep.args) == 1
                    and ast.dump(keep.args[0]) == ast.dump(ast.parse("(" + name + "," + function + ")", mode="eval").body)):
                continue
            for statement in loop.body[index + 1:]:
                if not (isinstance(statement, ast.Assign) and len(statement.targets) == 1
                        and isinstance(statement.targets[0], ast.Subscript) and isinstance(statement.value, ast.Name)):
                    continue
                target = statement.targets[0]
                call = target.value
                if (isinstance(call, ast.Call) and RR._call_name(call) == "globals" and not call.args and not call.keywords
                        and ast.dump(target.slice) == ast.dump(ast.parse(function + ".__name__", mode="eval").body)):
                    allowed.add(call)
    calls = {n for n in ast.walk(node) if isinstance(n, ast.Call) and RR._call_name(n) == "globals"}
    return allowed if calls and calls == allowed else set()


def _media_python_entry_source(test, source):
    """Source of a proven CLI entry, its helpers and all definition-time setup.

    Unsupported dispatch returns None, retaining the original whole-file guard.
    This does not change certificate entry fingerprints or execute the script.
    """
    path, entry, command = test.get("file"), test.get("entry"), test.get("command")
    if not (isinstance(path, str) and path.endswith(".py") and isinstance(entry, str) and entry.isidentifier()
            and isinstance(command, str) and not re.search(r"[;&|<>`$\r\n]", command)):
        return None
    try:
        words, tree = shlex.split(command), ast.parse(source)
    except (ValueError, SyntaxError, TypeError):
        return None
    if not (len(words) == 3 and words[1] == path and words[2] == entry
            and re.fullmatch(r"python(?:[0-9.]+)?(?:\.exe)?", os.path.basename(words[0]))):
        return None
    functions = (ast.FunctionDef, ast.AsyncFunctionDef)
    definitions = [n for n in tree.body if isinstance(n, functions)]
    defs = {n.name: n for n in definitions}
    if entry not in defs or len(defs) != len(definitions) or not tree.body:
        return None
    main = tree.body[-1]
    if not (isinstance(main, ast.If) and not main.orelse and len(main.body) == 1
            and ast.dump(main.test) == ast.dump(ast.parse('__name__ == "__main__"', mode="eval").body)):
        return None
    exit_call = main.body[0].value if isinstance(main.body[0], ast.Expr) else None
    if not (isinstance(exit_call, ast.Call) and RR._call_name(exit_call) == "sys.exit"
            and len(exit_call.args) == 1 and not exit_call.keywords and isinstance(exit_call.args[0], ast.Call)):
        return None
    call = exit_call.args[0]
    pick = call.func
    literal = (isinstance(pick, ast.Subscript) and isinstance(pick.value, ast.Dict)
               and ast.dump(pick.slice) == ast.dump(ast.parse("sys.argv[1]", mode="eval").body)
               and all(isinstance(k, ast.Constant) and isinstance(k.value, str) for k in pick.value.keys)
               and all(isinstance(v, ast.Name) and v.id in defs for v in pick.value.values))
    if literal:
        mapping = {k.value: v.id for k, v in zip(pick.value.keys, pick.value.values)}
        if len(mapping) != len(pick.value.keys) or mapping.get(entry) != entry:
            return None
    else:
        # This is the actual modcheck offline dispatcher: no arbitrary lookup
        # or runner supplied by a test's metadata can stand in for its body.
        expected = ast.parse('''def _run_offline(name):
    from suite import TestContext
    fn = dict(suite.chains).get(name)
    if fn is None or name not in suite.offline_chains:
        print("no offline chain %r (offline: %s)" % (name, sorted(suite.offline_chains)), file=sys.stderr)
        return 2
    t = TestContext(None, anchor=(0, 0))
    fn(t)
    for c in t.components:
        print("%s.%s %s %s" % (name, c.name, c.verdict, c.detail or ""))
    return 0 if t.components and all(c.verdict == "PASS" for c in t.components) else 1
''').body[0]
        dispatcher = defs.get("_run_offline")
        selector = ast.parse('sys.argv[1] if len(sys.argv) > 1 else "default"', mode="eval").body
        actual_arg = copy.deepcopy(call.args[0]) if len(call.args) == 1 else None
        if isinstance(actual_arg, ast.IfExp) and isinstance(actual_arg.orelse, ast.Constant) and isinstance(actual_arg.orelse.value, str):
            actual_arg.orelse = selector.orelse
        decorators = defs[entry].decorator_list
        constructor = [n for n in tree.body if isinstance(n, ast.Assign) and len(n.targets) == 1
                       and isinstance(n.targets[0], ast.Name) and n.targets[0].id == "suite"]
        imports_suite = any(isinstance(n, ast.ImportFrom) and n.module in ("modcheck", "suite")
                            and any(a.name == "Suite" and a.asname is None for a in n.names) for n in tree.body)
        chains = [d for fn in definitions for d in fn.decorator_list if isinstance(d, ast.Call) and RR._call_name(d) == "suite.chain"]
        if not (RR._call_name(call) == "_run_offline" and not call.keywords and dispatcher is not None
                and ast.dump(dispatcher.args) == ast.dump(expected.args)
                and [ast.dump(n) for n in RR._strip_doc(dispatcher.body)] == [ast.dump(n) for n in expected.body]
                and actual_arg is not None and ast.dump(actual_arg) == ast.dump(selector)
                and imports_suite and "Suite" not in defs and len(constructor) == 1
                and all(d.args and isinstance(d.args[0], ast.Constant) and isinstance(d.args[0].value, str) for d in chains)
                and sum(d.args[0].value == entry for d in chains) == 1
                and isinstance(constructor[0].value, ast.Call) and RR._call_name(constructor[0].value) == "Suite"
                and len(decorators) == 1 and isinstance(decorators[0], ast.Call)
                and RR._call_name(decorators[0]) == "suite.chain" and decorators[0].args
                and isinstance(decorators[0].args[0], ast.Constant) and decorators[0].args[0].value == entry
                and any(k.arg == "offline" and isinstance(k.value, ast.Constant) and k.value.value is True for k in decorators[0].keywords)):
            return None
    roots = []
    for node in tree.body:
        if node is main:
            roots.extend(call.args if literal else [])
            roots.extend(k.value for k in call.keywords)
        elif isinstance(node, functions):
            header = copy.copy(node)
            header.body = [ast.Pass()]
            roots.append(header)
        else:
            roots.append(node)
    pending, reached = {entry}, set()
    for node in roots:
        pending.update(RR._refs(node) & defs.keys())
    while pending:
        name = pending.pop()
        if name in reached:
            continue
        reached.add(name)
        pending.update(((RR._refs(defs[name]) | RR._strings(defs[name])) & defs.keys()) - reached)
    active = roots + [defs[name] for name in reached]
    allowed_globals = set().union(*(_media_registry_refresh(defs[name]) for name in reached))
    for node in active:
        for n in ast.walk(node):
            if isinstance(n, ast.Call):
                nm = RR._call_name(n)
                if ((nm == "globals" and n not in allowed_globals) or nm in ("eval", "exec", "locals", "vars", "__import__")
                        or (nm == "getattr" and (len(n.args) < 2 or not isinstance(n.args[1], ast.Constant)))
                        or isinstance(n.func, (ast.Subscript, ast.Call))):
                    return None
            if isinstance(n, ast.Name) and n.id == "importlib" or isinstance(n, ast.Attribute) and n.attr == "__dict__":
                return None
            if ((isinstance(n, ast.Import) and any(a.name == "importlib" for a in n.names))
                    or isinstance(n, ast.ImportFrom) and n.module and n.module.split(".")[0] == "importlib"):
                return None
            if isinstance(n, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
                targets = n.targets if isinstance(n, ast.Assign) else [n.target]
                if any(isinstance(v, ast.Name) and v.id == "Suite" for v in targets):
                    return None
                if any(isinstance(v, ast.Subscript) and ast.dump(v.value) == ast.dump(ast.parse("sys.argv", mode="eval").body) for v in targets):
                    return None
                if any(isinstance(v, ast.Attribute) and isinstance(v.value, ast.Name) and v.value.id == "suite"
                       and v.attr in ("chains", "offline_chains") for v in targets) and not _media_registry_refresh(node):
                    return None
    return "\n".join(ast.unparse(n) for n in active)


def _media_protocol_literals(root, test, source):
    """Prove capture-name literals are data in unittest assertions.

    Each literal must be passed directly (possibly in a literal container) to
    a declared local helper whose real body/helpers contain data operations
    only. Its result must feed a native TestCase assertion, not an I/O caller.
    Unknown imports, calls, initialization or data flow keep the media guard.
    """
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return False
    parents = {child: parent for parent in ast.walk(tree) for child in ast.iter_child_nodes(parent)}
    media = [n for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)
             and (MEDIA_DIR_RX.search(repr(n.value)) or MEDIA_EXT_RX.search(n.value))]
    if not media:
        return False
    imports = {}
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for alias in n.names:imports.setdefault(alias.asname or alias.name, set()).add((alias.name, None))
        elif isinstance(n, ast.ImportFrom) and n.module:
            for alias in n.names:imports.setdefault(alias.asname or alias.name, set()).add((n.module, alias.name))
    if imports.get("unittest") != {("unittest", None)} or any(
            isinstance(n, ast.Name) and n.id == "unittest" and isinstance(n.ctx, ast.Store) for n in ast.walk(tree)):
        return False
    declared = {str(p).replace("\\", "/") for p in test.get("reads") or []}
    builtins = {"all", "any", "bool", "dict", "enumerate", "float", "int", "isinstance", "len", "list", "max", "min",
                "range", "set", "sorted", "str", "sum", "tuple", "type", "zip", "abs", "round"}
    methods = {"get", "append", "extend", "add", "keys", "values", "items", "copy", "update", "startswith", "endswith"}
    proven = {}

    def pure(path, name):
        key = (path, name)
        if key in proven:
            return proven[key]
        try:
            with open(os.path.join(root, path), encoding="utf-8") as f:
                module = ast.parse(f.read())
        except (OSError, SyntaxError, ValueError):
            return False
        defs = {n.name: n for n in module.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
        if name not in defs:
            return False
        maths = set()
        for n in RR._strip_doc(module.body):
            if isinstance(n, ast.Import) and all(a.name == "math" for a in n.names):
                maths.update(a.asname or a.name for a in n.names)
            elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if (n.decorator_list or n.args.defaults or any(n.args.kw_defaults) or n.returns
                        or any(isinstance(a, ast.arg) and a.annotation for a in ast.walk(n.args))):return False
            elif isinstance(n, ast.ClassDef) and all(isinstance(st, ast.Pass) for st in n.body) and not n.decorator_list and not n.keywords:
                if not all(isinstance(b, ast.Name) and b.id in ("RuntimeError", "ValueError", "Exception") for b in n.bases):return False
            else:
                return False
        proven[key] = True
        fn = defs[name]
        local = {n.id for n in ast.walk(fn) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
        local.update(a.arg for a in (*fn.args.posonlyargs, *fn.args.args, *fn.args.kwonlyargs))
        for n in ast.walk(fn):
            if isinstance(n, (ast.Import, ast.ImportFrom, ast.Global, ast.Nonlocal)):
                proven[key] = False
            if not isinstance(n, ast.Call):continue
            if isinstance(n.func, ast.Name):
                if n.func.id in defs:
                    if not pure(path, n.func.id):proven[key] = False
                elif n.func.id not in builtins or n.func.id in local:
                    proven[key] = False
            elif isinstance(n.func, ast.Attribute):
                value = n.func.value
                if isinstance(value, ast.Name) and value.id in maths and value.id not in local and value.id not in defs:
                    if n.func.attr not in ("isfinite", "isnan", "isinf", "floor", "ceil", "fabs"):proven[key] = False
                else:
                    while isinstance(value, (ast.Attribute, ast.Subscript)):value = value.value
                    if n.func.attr not in methods or not isinstance(value, ast.Name) or value.id not in local:proven[key] = False
            else:
                proven[key] = False
        return proven[key]

    for literal in media:
        arg = literal
        while isinstance(parents.get(arg), (ast.List, ast.Tuple, ast.Set, ast.Dict)):
            arg = parents[arg]
        call = parents.get(arg)
        if not isinstance(call, ast.Call) or arg not in call.args:
            return False
        if isinstance(call.func, ast.Attribute) and isinstance(call.func.value, ast.Name):
            binding, name = call.func.value.id, call.func.attr
            choices = imports.get(binding, set())
            if len(choices) != 1:return False
            module, imported = next(iter(choices))
            if imported is not None:return False
        elif isinstance(call.func, ast.Name):
            choices = imports.get(call.func.id, set())
            if len(choices) != 1:return False
            module, name = next(iter(choices));binding = call.func.id
        else:
            return False
        if not module.isidentifier() or not name or not name.isidentifier():return False
        if any(isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store) and n.id == binding for n in ast.walk(tree)):return False
        path = os.path.normpath(os.path.join(os.path.dirname(test["file"]), module + ".py")).replace("\\", "/")
        if path not in declared or not pure(path, name):return False
        outer = parents.get(call)
        if not (isinstance(outer, ast.Call) and isinstance(outer.func, ast.Attribute)
                and isinstance(outer.func.value, ast.Name) and outer.func.value.id == "self"
                and outer.func.attr in ("assertTrue", "assertFalse", "assertEqual", "assertNotEqual", "assertIsNone", "assertIsNotNone")):
            return False
        owner = outer
        while owner in parents and not isinstance(owner, ast.ClassDef):owner = parents[owner]
        if not (isinstance(owner, ast.ClassDef) and len(owner.bases) == 1 and not owner.decorator_list and not owner.keywords
                and ast.dump(owner.bases[0]) == ast.dump(ast.parse("unittest.TestCase", mode="eval").body)
                and not any(isinstance(n, ast.FunctionDef) and n.name in (outer.func.attr, "__getattribute__", "__getattr__") for n in owner.body)):
            return False
    return True


def _probe_reads_media(root, t):
    """-> probe_result.value(bool) or probe_result.could_not_look(cause) for whether offline test `t` reads media."""
    if not isinstance(t, dict):
        return probe_result.value(False)
    paths = list(t.get("reads") or []) + ([t.get("file")] if t.get("file") else [])
    for p in paths:
        s = str(p).replace("\\", "/")
        if any(part in MEDIA_DIRS for part in s.split("/")) or s.lower().endswith(MEDIA_EXT):
            return probe_result.value(True)
    cmd = str(t.get("command") or "")
    if MEDIA_DIR_RX.search(cmd) or MEDIA_EXT_RX.search(cmd):
        return probe_result.value(True)
    f = t.get("file")
    if isinstance(f, str) and f.lower().endswith(MEDIA_SCAN_EXT):
        fp = os.path.join(root, f)
        if os.path.isfile(fp):
            try:
                with open(fp, encoding="utf-8", errors="replace") as fh:
                    txt = fh.read()
            except OSError as e:
                return probe_result.could_not_look("cannot read %s: %s" % (f, e))
            scoped = _media_python_entry_source(t, txt) if f.endswith(".py") else None
            if MEDIA_DIR_RX.search(scoped if scoped is not None else txt) or MEDIA_EXT_RX.search(scoped if scoped is not None else txt):
                if f.endswith(".py") and _media_protocol_literals(root, t, scoped if scoped is not None else txt):
                    return probe_result.value(False)
                return probe_result.value(True)
    return probe_result.value(False)


def test_reads_media(root, t):
    """True when offline test `t` reads media (Textures/Sounds or a media file extension) via its declared reads,
    command, or script text. Used to refuse running media-reading deciders in a slim clone that holds no media."""
    res = _probe_reads_media(root, t)
    return res.kind == "value" and bool(res.value)


def media_reading_tests(root, mod, tt=None, only_ids=None):
    """-> sorted list of offline test ids of `mod` that read media (limited to `only_ids` when provided)."""
    if tt is None:
        tt, _ = read_table(root, mod)
    if not isinstance(tt, dict):
        return []
    dec = {d for b in tt.get("bars") or [] if isinstance(b, dict) and isinstance(b.get("offline_decides"), list)
           for d in b["offline_decides"]}
    out = []
    for tid, t in sorted((tt.get("tests") or {}).items()):
        if not isinstance(t, dict) or not t.get("command") or not (t.get("kind") == "offline" or tid in dec):
            continue
        if only_ids is not None and tid not in only_ids:
            continue
        if test_reads_media(root, t):
            out.append(tid)
    return out


def _probe_clone_without_media(root):
    """-> probe_result.value(bool) or probe_result.could_not_look(cause) for whether `root` is a slim checkout."""
    sp = os.path.join(root, ".git", "info", "sparse-checkout")
    if not os.path.isfile(sp):
        return probe_result.value(False)
    utils = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Utils")
    if utils not in sys.path:
        sys.path.insert(0, utils)
    try:
        import scratch_clone as SC
        if SC.is_slim(root):
            return probe_result.value(True)
    except Exception:       # noqa: BLE001  fall back to direct sparse-checkout check below
        pass
    try:
        with open(sp, encoding="utf-8", errors="replace") as fh:
            pats = [ln.strip() for ln in fh if ln.strip()]
        if not any(p.startswith("!*") and p.lower().endswith(MEDIA_EXT) for p in pats):
            return probe_result.value(False)
        r = subprocess.run(["git", "-C", root, "config", "--bool", "core.sparseCheckout"],
                           capture_output=True, text=True, timeout=GIT_APPLY_TIMEOUT_S)
        return probe_result.value(r.returncode == 0 and (r.stdout or "").strip() == "true")
    except (OSError, subprocess.SubprocessError) as e:
        return probe_result.could_not_look("cannot read sparse-checkout state for %s: %s" % (root, e))


def clone_without_media(root):
    """True when `root` is a slim/sparse checkout that omits media files (scratch_clone.is_slim or a sparse-checkout
    pattern excluding media extensions with core.sparseCheckout=true)."""
    res = _probe_clone_without_media(root)
    return res.kind == "value" and bool(res.value)


def clone_media_refusal(root, mod, tt=None, only_ids=None):
    """-> refusal message when `root` has no media (or its sparse-checkout state cannot be read) and `mod`'s deciders
    (or `only_ids`) read media, else None."""
    probe = _probe_clone_without_media(root)
    if probe.kind == "value" and not probe.value:
        return None
    hits = media_reading_tests(root, mod, tt=tt, only_ids=only_ids)
    if not hits:
        return None
    if probe.kind != "value":
        return ("refused: could not verify whether clone %s has media (%s) and %s has %d test(s) that read media (%s)"
                % (root, probe.cause, mod, len(hits), ", ".join(hits[:8]) + (" ..." if len(hits) > 8 else "")))
    return ("refused: clone %s has no media (slim checkout) and %s has %d test(s) that read media (%s); "
            "run in a full clone (python3 src/RimMandrake/Utils/scratch_clone.py shape %s --full)"
            % (root, mod, len(hits), ", ".join(hits[:8]) + (" ..." if len(hits) > 8 else ""), root))


def run_offline(root, mod, runner=subprocess.run, now=None, resume=False):
    """Run every offline test of the mod's table (its `command`, cwd root), and any other test a bar names among its
    offline deciders (a `record` read), and write back its runs_today with the build it ran on.
    resume (RIMMANDRAKE_RESUME_CERTIFICATE_RERUN_KILLED_AFTER_THIRTY_EIGHT): keep, unrun, a test whose stamp is green on
    the build and command it has now (the evidence a rerun would write); a red, stale or unstamped test still runs.
    A test whose command names a script (its first word ending in .py) that does not exist under root is not run and not
    failed (RIMMANDRAKE_FIX_CERTIFICATE_RUN_STAMPS_UNBUILT_TESTS_AS_FAIL: "can't open file" read as FAIL): its stamp is
    {"ran": false, "result": "UNRUN", "why": "command file missing: <path>"} and its id goes in "unrun".
    Tests whose commands differ only in their --only case list run first as one batch (_batches); a green batch stamps
    each with its own command and "batch": the command that ran.
    Tests with one command run it once and share its result (each keeps its own build and verdict stamp).
    -> {"ran": n, "failed": [ids], "unrun": [ids], "seconds": total, "skipped": kept}; {"ran": 0, "failed": [], "error": why}
    when the table cannot be read. In-game tests are left alone."""
    tt, err = read_table(root, mod)
    if tt is None:
        return {"ran": 0, "failed": [], "error": err}
    dec = {d for b in tt["bars"] if isinstance(b, dict) and isinstance(b.get("offline_decides"), list)
           for d in b["offline_decides"]}
    ran, failed, total, skipped, unrun = 0, [], 0.0, 0, []
    todo = []
    for tid, t in tt["tests"].items():
        if not isinstance(t, dict) or not t.get("command") or not (t.get("kind") == "offline" or tid in dec):
            continue
        build = test_build(root, t, as_run=True)    # the content the run reads, taken before it runs
        if resume and CA.standing(root, mod, tid, {"build": build, "command": t["command"]}):
            skipped += 1                 # the Conductor asserted it on this build: no rerun, no new stamp
            continue
        old = effective_stamp(root, mod, tid, t, build) if resume else {}
        if resume and old.get("ran") and old.get("rc") == 0 and old.get("result", "PASS") == "PASS" \
                and old.get("build") == build \
                and old.get("command") == t["command"]:     # green as certify reads it: a stamp it refuses reruns
            skipped += 1
            continue
        script = _command_script(t["command"])
        if script is not None and not os.path.exists(os.path.join(root, script)):
            at = now if now is not None else datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            t["runs_today"] = {"ran": False, "result": "UNRUN", "why": "command file missing: %s" % script, "at": at,
                               "build": build, "command": t["command"]}
            unrun.append(tid)
            _write_table(root, mod, tt)
            continue
        todo.append((tid, t, build))
    if todo:
        media_err = clone_media_refusal(root, mod, tt=tt, only_ids={tid for tid, _, _ in todo})
        if media_err:
            return {"ran": 0, "failed": [], "unrun": unrun, "seconds": 0.0, "skipped": skipped, "error": media_err}

    def run(command):
        t0 = time.time()
        try:
            r = runner(command, shell=True, cwd=root, capture_output=True, text=True, timeout=RUN_TIMEOUT_S,
                       env=_run_env())
            rc, last, cut = r.returncode, _last_line(r.stdout, r.stderr), False
            margins = CM.parse(r.stdout)      # T2: [] when it printed none
        except subprocess.TimeoutExpired:
            rc, last, margins, cut = -1, "timed out after %d s" % RUN_TIMEOUT_S, None, True    # no verdict: never FAIL
        except OSError as e:
            rc, last, margins, cut = -1, "could not start: %s" % e, None, True
        return rc, last, margins, cut, round(time.time() - t0, 2)

    def stamp(t, build, rc, last, margins, cut, secs, batch=None):
        at = now if now is not None else datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        t["runs_today"] = {"ran": True, "rc": rc, "seconds": secs, "last": last, "at": at,
                           "result": "PASS" if rc == 0 else "UNMEASURED" if cut else "FAIL", "build": build,
                           "command": t["command"]}
        if batch:
            t["runs_today"]["batch"] = batch
        if margins is not None:         # a run that never finished read no margin: no key, never []
            t["runs_today"]["margins"] = margins

    results = {}        # command -> its one run: rows that name one command share it (GimmeSomeSlack: 9 and 10 rows)
    done = set()
    for command, members in _batches(todo):
        rc, last, margins, cut, secs = run(command)
        if rc != 0:             # which member failed is unknown: each runs alone below
            continue
        for tid, t, build in members:
            stamp(t, build, rc, last, margins, cut, secs, batch=command)
            done.add(tid)
            ran += 1
        total += secs
        _write_table(root, mod, tt)
    for tid, t, build in todo:
        if tid in done:
            continue
        fresh = t["command"] not in results
        if fresh:
            results[t["command"]] = run(t["command"])
        rc, last, margins, cut, secs = results[t["command"]]
        stamp(t, build, rc, last, margins, cut, secs)
        ran += 1
        total += secs if fresh else 0.0     # the seconds of a command are spent once
        if rc != 0:
            failed.append(tid)
        _write_table(root, mod, tt)     # after each test: a run killed part way keeps the stamps it earned
    return {"ran": ran, "failed": failed, "unrun": unrun, "seconds": round(total, 2), "skipped": skipped}


def _only_split(command):
    """-> (the command's words with the value of its one --only left out, the --only value) or None: a command with no
    --only, two of them, or words shlex cannot read is never batched."""
    try:
        words = shlex.split(str(command))
    except ValueError:
        return None
    at = [i for i, w in enumerate(words) if w == "--only" or w.startswith("--only=")]
    if len(at) != 1:
        return None
    i = at[0]
    if words[i] == "--only":
        if i + 1 >= len(words):
            return None
        return tuple(words[:i + 1] + ["\0"] + words[i + 2:]), words[i + 1]
    return tuple(words[:i] + ["--only=\0"] + words[i + 1:]), words[i].split("=", 1)[1]


def _batches(todo):
    """-> [(command, members)]: the tests to run whose commands are one command with different --only case lists, two
    or more, as one command with the union of the lists. One run of the C# SelfTest builds and starts the whole suite;
    FlowWorks' 32 rows ran 8,430 s one by one, its whole suite runs in 5-7 min. A batch that exits 0 ran every case of
    every member, green; a batch that does not leaves each member to run alone, so a failure is read per test."""
    groups = {}
    for m in todo:
        sp = _only_split(m[1]["command"])
        if sp is not None:
            groups.setdefault(sp[0], []).append((m, sp[1]))
    out = []
    for base, got in groups.items():
        if len(got) < 2:
            continue
        union = ",".join(dict.fromkeys(x.strip() for _, v in got for x in v.split(",") if x.strip()))
        words = [union if w == "\0" else "--only=" + union if w == "--only=\0" else w for w in base]
        out.append((" ".join(shlex.quote(w) for w in words), [m for m, _ in got]))
    return out


def _command_script(command):
    """The script a test command runs: its first word ending in .py (after the interpreter), else None (a -c one-liner)."""
    for w in str(command or "").split():
        if w.endswith(".py"):
            return w
    return None


def margin_rows(tt):
    """T2 (RIMMANDRAKE_LIST_THINNEST_MARGINS_IN_CERTIFICATE_RUN): -> (rows, none, unread) over the tests run_offline
    runs. rows: [{"test", "worst", "limit", "cases", "name"?, "thinness"}], each test's thinnest margin, thinnest first;
    none: ids that ran and printed no margin; unread: ids whose stamp holds no margins key (not run since margins were
    read, or a run that never finished). Reads only: the verdict is certify's alone."""
    rows, none, unread = [], [], []
    dec = {d for b in tt.get("bars") or [] if isinstance(b, dict) and isinstance(b.get("offline_decides"), list)
           for d in b["offline_decides"]}
    for tid, t in sorted((tt.get("tests") or {}).items()):
        if not isinstance(t, dict) or not t.get("command") or not (t.get("kind") == "offline" or tid in dec):
            continue
        ms = (t.get("runs_today") or {}).get("margins") if isinstance(t.get("runs_today"), dict) else None
        if not isinstance(ms, list):
            unread.append(tid)
        elif not ms:
            none.append(tid)
        else:
            m = min(ms, key=CM.thinness)
            rows.append(dict(m, test=tid, thinness=CM.thinness(m)))
    return sorted(rows, key=lambda r: (r["thinness"], r["test"])), none, unread


def _ended_items(root, ids):
    """-> the known_red items closed, dropped or superseded on the ledger (maturation.ledger_ended, 0.06 s measured);
    an empty set when it cannot be read: the mark then refuses as written."""
    if not ids:
        return set()
    try:
        import maturation
        return set(maturation.ledger_ended(root, ids))
    except Exception:  # noqa: BLE001
        return set()


def _evidence_path(root, mod, name):
    return os.path.join(os.path.dirname(os.path.dirname(tpath(root, mod))), name)


def _read_evidence(root, mod, name):
    """-> the evidence file's object; {} when it is absent (looked, none); None when it is there but cannot be read
    (could not look: never read as "no proof", never overwritten)."""
    p = _evidence_path(root, mod, name)
    if not os.path.exists(p):
        return {}
    try:
        with open(p, encoding="utf-8") as f:
            v = json.load(f)
    except (OSError, ValueError):
        return None
    return v if isinstance(v, dict) else None


def _write_evidence(root, mod, name, obj, exclusive=False):
    """Write the evidence file atomically; exclusive: only when no such file exists (-> False when one does)."""
    p = _evidence_path(root, mod, name)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = "%s.%d.tmp" % (p, os.getpid())
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(json.dumps(obj, indent=1, sort_keys=True) + "\n")
    if not exclusive:
        os.replace(tmp, p)
        return True
    try:
        os.link(tmp, p)         # fails when the file exists: two writers cannot both create it
        return True
    except FileExistsError:
        return False
    finally:
        os.remove(tmp)


def test_blob(root, t):
    """-> the git blob hash of the test's own file as it is now (computed, no git needed); for a record test that names
    a folder, "dir:" + its build_id (an append-only ledger folder: a constant, as test_build leaves it out); "missing"."""
    f = t.get("file") if isinstance(t, dict) else None
    p = os.path.join(root, f) if f else None
    if p and os.path.isdir(p):
        return "append-only" if str(f).startswith(APPEND_ONLY) else "dir:" + build_id(root, [f], skip_media=True)
    if not p or not os.path.isfile(p):
        return "missing"
    with open(p, "rb") as fh:
        data = fh.read()
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def _entry_fingerprint(test, source):
    """Read the fingerprint of an isolated Python entry, including its helpers and shared setup."""
    path, entry = test.get("file"), test.get("entry")
    if not (isinstance(path, str) and path.endswith(".py") and isinstance(entry, str) and entry.isidentifier()):
        return probe_result.empty()
    if source is None:
        return probe_result.could_not_look("the old test source is unavailable")
    command = test.get("command")
    if not isinstance(command, str) or re.search(r"[;&|<>`$\r\n]", command):
        return probe_result.empty()
    try:
        tree = ast.parse(source)
        words = shlex.split(command)
    except (SyntaxError, TypeError, ValueError) as e:
        return probe_result.failed("cannot parse the test source or command: %s" % e)
    if len(words) < 2 or words[1] != path or not re.fullmatch(r"python(?:[0-9.]+)?(?:\.exe)?",
                                                           os.path.basename(words[0])):
        return probe_result.empty()
    function_types = (ast.FunctionDef, ast.AsyncFunctionDef)
    defs = {st.name: st for st in tree.body if isinstance(st, function_types)}
    if entry not in defs:
        return probe_result.empty()
    dynamic = {"eval", "exec", "getattr", "globals", "locals", "vars", "__import__", "__dict__", "inspect", "importlib"}
    if any((isinstance(n, ast.Name) and n.id in dynamic) or (isinstance(n, ast.Attribute) and n.attr in dynamic)
           for n in ast.walk(tree)):
        return probe_result.empty()

    # A script that ends with a literal entry table indexed by the command's first argument can select exactly
    # one branch. Retain the full dispatcher in the fingerprint, so a routing edit still needs proof.
    shared = []
    setup = RR._strip_doc(tree.body)
    for st in tree.body:
        if isinstance(st, function_types):
            header = copy.copy(st)
            header.body = [ast.Pass()]
            shared.append(header)
        else:
            shared.append(st)

    roots = list(shared)
    pending = set()
    if (words[2:] == [entry] and setup
            and all((isinstance(st, function_types) and not st.decorator_list and not st.returns
                     and not st.args.defaults and not any(st.args.kw_defaults)
                     and not any(isinstance(n, ast.arg) and n.annotation for n in ast.walk(st.args)))
                    or (isinstance(st, ast.Import) and [(a.name, a.asname) for a in st.names] == [("sys", None)])
                    for st in setup[:-1])):
        main = setup[-1]
        if isinstance(main, ast.If) and not main.orelse and len(main.body) == 1 and ast.dump(main.test) == ast.dump(
                ast.parse('__name__ == "__main__"', mode="eval").body):
            stmt = main.body[0]
            exit_call = stmt.value if isinstance(stmt, ast.Expr) else None
            calls = (exit_call.args if isinstance(exit_call, ast.Call) and RR._call_name(exit_call) == "sys.exit"
                     and not exit_call.keywords else [])
            call = calls[0] if len(calls) == 1 else None
            pick = call.func if isinstance(call, ast.Call) else None
            if (isinstance(pick, ast.Subscript) and isinstance(pick.value, ast.Dict)
                    and ast.dump(pick.slice) == ast.dump(ast.parse("sys.argv[1]", mode="eval").body)
                    and all(isinstance(k, ast.Constant) and isinstance(k.value, str) for k in pick.value.keys)
                    and all(isinstance(v, ast.Name) and v.id in defs for v in pick.value.values)):
                selectors = {k.value: v.id for k, v in zip(pick.value.keys, pick.value.values)}
                if selectors.get(entry) == entry:
                    pending.add(entry)
                    roots.remove(main)
                    roots.extend(call.args)
                    roots.extend(call.keywords)

    reached = set()
    for st in roots:
        pending.update(RR._refs(st) & defs.keys())
    while pending:
        name = pending.pop()
        reached.add(name)
        pending.update(((RR._refs(defs[name]) | RR._strings(defs[name])) & defs.keys()) - reached)
    if entry not in reached:
        return probe_result.empty()

    parts = [path, entry, *(ast.dump(st) for st in shared)]
    parts.extend(ast.dump(st) for st in tree.body if isinstance(st, function_types) and st.name in reached)
    return probe_result.value(hashlib.sha256("\n".join(parts).encode()).hexdigest())


def _entry_at_path(root, test):
    path = test.get("file")
    if not isinstance(path, str) or not path.endswith(".py") or not test.get("entry"):
        return probe_result.empty()
    try:
        with open(os.path.join(root, path), "rb") as source:
            return _entry_fingerprint(test, source.read())
    except OSError as e:
        return probe_result.could_not_look("cannot read the test source: %s" % e)


TEST_MOVES = "src/RimMandrake/rimflow/test_moves.json"


def test_moves(root):
    """-> {"moves": [(from, to)], "shim": line} from TEST_MOVES, the tests moved out of src/RimMandrake/Utils (tests earn
    their place, part 4); {"moves": [], "shim": None} when the file is absent or cannot be read: nothing then carries."""
    def read():
        try:
            with open(os.path.join(root, TEST_MOVES), encoding="utf-8") as f:
                d = json.load(f)
            mv = [(str(m["from"]), str(m["to"])) for m in d.get("moves") or [] if m.get("from") and m.get("to")]
            return {"moves": mv, "shim": d.get("shim") if isinstance(d.get("shim"), str) and d["shim"] else None}
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            return {"moves": [], "shim": None}
    return _scoped(("moves", os.path.normpath(root)), read)


def _short(p):
    return p[len("src/RimMandrake/"):] if p.startswith("src/RimMandrake/") else p


def moved_text(mv, text, back=False):
    """-> text with each moved path written at its new place (back: at its old place), in both of the spellings a test
    uses (src/RimMandrake/Utils/x.py and Utils/x.py); a path inside a longer one (Foo/Utils/x.py) is left alone."""
    for a, b in mv["moves"]:
        a, b = (_short(b), _short(a)) if back else (_short(a), _short(b))
        text = re.sub(r"(?<![\w/])(src/RimMandrake/)?" + re.escape(a), lambda m: (m.group(1) or "") + b, text)
    return text


def moved_only(root, old_blob, path):
    """True when the file at `path` is the git blob `old_blob` changed by the move alone: its text with the moved paths
    written back and the shim line dropped is the old text byte for byte. A red proof or a grandfather of that blob
    then stands for the file now (a repair of form stales no mod check); anything more, an unreadable file or an old
    blob git no longer holds reads False, and the proof is owed again."""
    mv = test_moves(root)
    if not (mv["moves"] and isinstance(old_blob, str) and re.fullmatch(r"[0-9a-f]{40}", old_blob) and path):
        return False
    try:
        with open(os.path.join(root, path), encoding="utf-8", newline="") as f:
            now = f.read()
    except (OSError, UnicodeDecodeError):
        return False
    old = RR.Git(root)._git("cat-file", "blob", old_blob)
    if old is None:
        return False
    try:
        old = old.decode("utf-8")
    except UnicodeDecodeError:
        return False
    if mv["shim"]:
        now = "".join(ln for ln in now.splitlines(True) if ln.rstrip("\r\n") != mv["shim"])
    return moved_text(mv, now, back=True) == old


def grandfather_stands(root, gf_blob, blob, f):
    """True when a test's grandfather (the blob of its file when the grandfather list was written) stands for the file now:
    the same bytes, or bytes the move alone changed (moved_only)."""
    return gf_blob is not None and (gf_blob == blob or moved_only(root, gf_blob, f))


def _red_proof_matches(root, test, seen, blob):
    mv = test_moves(root)
    cmd, f = test.get("command"), test.get("file")
    cmd_moved = bool(mv["moves"]) and isinstance(seen.get("command"), str) and moved_text(mv, seen["command"]) == cmd
    if seen.get("rc") in (0, None) or (seen.get("command") != cmd and not cmd_moved) or blob == "missing":
        return False
    old_blob = seen.get("test_blob")
    before = seen.get("test_entry")
    file_moved = bool(seen.get("file")) and bool(mv["moves"]) and moved_text(mv, str(seen["file"])) == f
    if seen.get("file") and seen["file"] != f and not file_moved:
        return False
    if old_blob == blob and before is None:
        return True
    if before is None and (cmd_moved or file_moved) and moved_only(root, old_blob, f):
        return True
    if seen.get("file") != test.get("file"):
        return False
    now = _entry_at_path(root, test)
    if now.kind != "value":
        return False
    if before is None and isinstance(old_blob, str) and re.fullmatch(r"[0-9a-f]{40}", old_blob):
        source = RR.Git(root)._git("cat-file", "blob", old_blob)
        old = _entry_fingerprint(test, source)
        if old.kind == "value":
            before = old.value
    return now.value == before


def grandfather(root, mod):
    """Write version/evidence/red_seen_grandfather.json ONCE: {test id: blob of its file now} for every test of the table
    with a file, so a test that existed when the clause arrived owes no red proof until it is edited. A list already
    there is never rewritten or widened. -> {"written": bool, "tests": n, "why"}."""
    if os.path.exists(_evidence_path(root, mod, GRANDFATHER)):
        return {"written": False, "tests": len(_read_evidence(root, mod, GRANDFATHER) or {}),
                "why": "%s is already written; it is never widened" % GRANDFATHER}
    tt, err = read_table(root, mod)
    if tt is None:
        return {"written": False, "tests": 0, "why": "the table cannot be read: %s" % err}
    gf = {tid: test_blob(root, t) for tid, t in sorted(tt["tests"].items()) if isinstance(t, dict) and t.get("file")}
    gf = {k: v for k, v in gf.items() if v != "missing"}
    if not _write_evidence(root, mod, GRANDFATHER, gf, exclusive=True):
        return {"written": False, "tests": len(_read_evidence(root, mod, GRANDFATHER) or {}),
                "why": "%s was written by another call meanwhile; it is never widened" % GRANDFATHER}
    return {"written": True, "tests": len(gf), "why": "grandfathered %d tests" % len(gf)}


def _patch_paths(root, patch):
    """-> (the repo-relative paths the patch touches, None) or (None, why); NUL-delimited, so no path is quoted."""
    r = subprocess.run(["git", "apply", "--numstat", "-z", patch], cwd=root, capture_output=True, timeout=60)
    if r.returncode != 0:
        return None, "the patch does not parse: %s" % (r.stderr.decode("utf-8", "replace").strip()
                                                       or "rc %s" % r.returncode)
    paths, recs = [], r.stdout.decode("utf-8", "surrogateescape").split("\0")
    i = 0
    while i < len(recs):
        rec = recs[i]
        if rec.count("\t") >= 2:
            name = rec.split("\t", 2)[2]
            if name:
                paths.append(name)
            else:                       # a rename: "added\tdeleted\t" then the old and new paths
                paths += [x for x in recs[i + 1:i + 3] if x]
                i += 2
        i += 1
    return (sorted(set(paths)), None) if paths else (None, "the patch touches no file")


def _snapshot(root, paths):
    out = {}
    for p in paths:
        fp = os.path.join(root, p)
        if os.path.isfile(fp):
            with open(fp, "rb") as fh:
                out[p] = fh.read()
        else:
            out[p] = None
    return out


NO_VERDICT_RC = (126, 127)      # the shell could not run the command: not a test that failed


def _no_verdict(rc):
    """True for an exit that is no test's verdict: none, a signal (negative, or the shell's 128 + n), 126/127."""
    return rc is None or rc < 0 or rc > 128 or rc in NO_VERDICT_RC


def _watch_paths(root, t, paths):
    """-> every regular file a red proof must leave as it found it: the patch's, the test's own, its reads (a folder
    read: every file under it, build artefacts left out)."""
    out = set(paths)
    for p in [t.get("file")] + list(t.get("reads") or []):
        fp = os.path.join(root, p) if p else None
        if not fp or str(p).startswith(APPEND_ONLY):
            continue
        if os.path.isfile(fp):
            out.add(os.path.normpath(p))
        elif os.path.isdir(fp):
            for d, dirs, files in os.walk(fp):
                dirs[:] = [x for x in dirs if x not in ("bin", "obj", "__pycache__", ".git")]
                out.update(os.path.relpath(os.path.join(d, f), root) for f in files)
    return sorted(out)


def _git_dirty(root):
    """-> the set of `git status` entries under root, or None outside a git work tree (nothing to compare)."""
    r = subprocess.run(["git", "status", "--porcelain", "-z", "--untracked-files=all"], cwd=root, capture_output=True,
                       timeout=120)
    return set(r.stdout.decode("utf-8", "surrogateescape").split("\0")) - {""} if r.returncode == 0 else None


def _snapshot_changes(root, before):
    """-> [(path, its bytes before)] for every snapshotted path whose bytes differ now."""
    now = _snapshot(root, list(before))
    return [(p, old) for p, old in before.items() if now[p] != old]


def _hold_signals():
    """SIGTERM and SIGHUP raise SystemExit(128 + n) until _release_signals; {} off the main thread (no handler can be set)."""
    import signal as _sig

    def _raise(n, _frame):
        raise SystemExit(128 + n)
    held = {}
    for s in (_sig.SIGTERM, _sig.SIGHUP):
        try:
            held[s] = _sig.signal(s, _raise)
        except (ValueError, OSError):
            pass
    return held


def _release_signals(held):
    import signal as _sig
    for s, h in held.items():
        try:
            _sig.signal(s, h)
        except (ValueError, OSError):
            pass


def _probe_patch_applies(root, patch_text, runner=subprocess.run):
    """-> probe_result.value(bool) or probe_result.could_not_look(cause) for `git apply --check -`."""
    if not isinstance(patch_text, str) or not patch_text.strip():
        return probe_result.value(False)
    try:
        r = runner(["git", "apply", "--check", "-"], input=patch_text, cwd=root, capture_output=True, text=True,
                   timeout=GIT_APPLY_TIMEOUT_S)
    except (OSError, subprocess.SubprocessError) as e:
        return probe_result.could_not_look("git apply --check failed to run: %s" % e)
    return probe_result.value(r.returncode == 0)


def patch_applies(root, patch_text, runner=subprocess.run):
    """True when unified diff `patch_text` applies cleanly to `root` (`git apply --check -`)."""
    res = _probe_patch_applies(root, patch_text, runner=runner)
    return res.kind == "value" and bool(res.value)


def replayable_red_seen(root, mod, cv=None, runner=subprocess.run):
    """-> sorted list of test ids refused on `red_seen` whose stored patch in version/evidence/red_seen.json still
    applies cleanly to `root` (`git apply --check`)."""
    if cv is None:
        cv = certify(root, mod)
    if not isinstance(cv, dict):
        return []
    ref = sorted({r["test"] for r in cv.get("rows") or [] if isinstance(r, dict)
                  and r.get("status") == "REFUSED" and r.get("clause") == "red_seen" and r.get("test")})
    if not ref:
        return []
    reds = _read_evidence(root, mod, RED_SEEN)
    if not isinstance(reds, dict) or not reds:
        return []
    out = []
    for tid in ref:
        seen = reds.get(tid)
        if isinstance(seen, dict) and seen.get("rc") not in (0, None) and patch_applies(root, seen.get("patch"), runner=runner):
            out.append(tid)
    return out


def replay_red_seen(root, mod, tests=None, runner=subprocess.run, now=None):
    """Replay stored planted faults in version/evidence/red_seen.json for `mod` (default: every refused red_seen test
    whose stored patch still applies). Applies each patch, runs the test, reverses the fault, and updates
    red_seen.json when red. -> {"replayed": [...], "failed": {tid: why}, "skipped": {tid: why}[, "error": why]}."""
    reds = _read_evidence(root, mod, RED_SEEN)
    if reds is None:
        return {"replayed": [], "failed": {}, "skipped": {}, "error": "%s cannot be read" % RED_SEEN}
    if tests is None:
        tests = replayable_red_seen(root, mod)
    tests = list(tests or [])
    if tests:
        media_err = clone_media_refusal(root, mod, only_ids=set(tests))
        if media_err:
            return {"replayed": [], "failed": {}, "skipped": {}, "error": media_err}
    replayed, failed, skipped = [], {}, {}
    for tid in tests:
        seen = reds.get(tid) if isinstance(reds.get(tid), dict) else None
        patch_text = seen.get("patch") if seen else None
        if not isinstance(patch_text, str) or not patch_text.strip():
            skipped[tid] = "no stored patch in %s" % RED_SEEN
            continue
        if not patch_applies(root, patch_text):
            skipped[tid] = "stored patch does not apply cleanly"
            continue
        fd, tmp = tempfile.mkstemp(prefix="red_seen_replay_", suffix=".patch")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(patch_text)
            r = red_seen(root, mod, tid, patch=tmp, runner=runner, now=now)
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)
        if r.get("ok"):
            replayed.append(tid)
        else:
            failed[tid] = str(r.get("why") or "failed")
    return {"replayed": replayed, "failed": failed, "skipped": skipped}


def red_seen(root, mod, test_id, patch=None, runner=subprocess.run, now=None):
    """Prove a deciding test can fail: apply the planted fault (git apply, in root), run the test's command, want a
    non-zero exit, reverse the fault and prove every file it touched is byte-identical to before. Only a red run is
    recorded (version/evidence/red_seen.json[test]: rc, last line, the test file's blob, the patch, when); a test that
    stays green under the fault is the test that could not fail, and nothing is recorded. -> {"ok", "why"[, "plant"]}.
    First, a leftover plant of an earlier red-seen that did not end (a SIGKILL) is reversed from its record and named in
    "plant"; a leftover that cannot be reversed, an unreadable record or a red-seen still running on this clone is "did
    not run" (plant_record.check; design/specs/2026-11-27-red-seen-plant-record/boundary.md)."""
    pl = PR.check(root)
    if pl["state"] in PR.STOPS:
        return {"ok": False, "why": "did not run: %s" % pl["line"], "plant": pl["line"]}
    r = _red_seen(root, mod, test_id, patch, runner, now)
    if pl["line"]:
        r["plant"] = pl["line"]
    return r


def plant_and_run(root, patch, run_fn, *, mod="", test_id="", watched=None, git_timeout_s=GIT_APPLY_TIMEOUT_S):
    """Shared fault-planting lifecycle used by `red_seen`, `redgreen.py`, and `cycle_kit.py`.
    Records original bytes in `plant_record`, guards SIGTERM/SIGHUP, applies `patch`, executes `run_fn()`,
    reverses `patch` in `finally`, byte-restores any watched file that still differs, and clears `plant_record`.
    -> {"applied", "apply_err", "result", "restored_by_hand", "rev_rc", "paths", "patch_text"}."""
    abs_patch = os.path.abspath(patch)
    with open(abs_patch, encoding="utf-8", errors="replace") as fh:
        patch_text = fh.read()
    paths, perr = _patch_paths(root, abs_patch)
    if paths is None:
        return {"applied": False, "apply_err": perr, "result": None, "restored_by_hand": [],
                "rev_rc": None, "paths": None, "patch_text": patch_text}
    watch = sorted(set(watched or ()) | set(paths))
    before = _snapshot(root, watch)
    try:
        rec = PR.write(root, mod, test_id, patch_text, {p: before.get(p) for p in paths})
    except (OSError, PR.Unreadable) as e:
        return {"applied": False, "apply_err": "the plant record cannot be written before the plant: %s" % e,
                "result": None, "restored_by_hand": [], "rev_rc": None, "paths": paths, "patch_text": patch_text}
    held = _hold_signals()
    try:
        a = subprocess.run(["git", "apply", abs_patch], cwd=root, capture_output=True, text=True, timeout=git_timeout_s)
    except (OSError, subprocess.TimeoutExpired) as e:
        PR.clear(root, rec)
        _release_signals(held)
        return {"applied": False, "apply_err": "git apply could not run: %s" % e,
                "result": None, "restored_by_hand": [], "rev_rc": None, "paths": paths, "patch_text": patch_text}
    if a.returncode != 0:
        PR.clear(root, rec)
        _release_signals(held)
        return {"applied": False, "apply_err": "the fault does not apply: %s" % a.stderr.strip(),
                "result": None, "restored_by_hand": [], "rev_rc": None, "paths": paths, "patch_text": patch_text}
    rev_rc = None
    bad = []
    res = None
    try:
        res = run_fn()
    finally:
        try:
            rev = subprocess.run(["git", "apply", "-R", abs_patch], cwd=root, capture_output=True, text=True,
                                 timeout=git_timeout_s)
            rev_rc = rev.returncode
        except (OSError, subprocess.TimeoutExpired):
            rev_rc = -1
        for p, old in _snapshot_changes(root, before):  # not restored (the reverse, or the test's own writes): by hand
            fp = os.path.join(root, p)
            if old is None:
                if os.path.exists(fp):
                    os.remove(fp)
            else:
                os.makedirs(os.path.dirname(fp) or ".", exist_ok=True)
                with open(fp, "wb") as fh:
                    fh.write(old)
            bad.append(p)
        PR.clear(root, rec)     # every watched file holds its bytes from before: the plant is gone
        _release_signals(held)
    return {"applied": True, "apply_err": "", "result": res, "restored_by_hand": bad,
            "rev_rc": rev_rc, "paths": paths, "patch_text": patch_text}


def _red_seen(root, mod, test_id, patch, runner, now):
    tt, err = read_table(root, mod)
    if tt is None:
        return {"ok": False, "why": "did not run: the table cannot be read: %s" % err}
    t = tt["tests"].get(test_id)
    if not isinstance(t, dict) or not t.get("command"):
        return {"ok": False, "why": "did not run: %s is not a test with a command in the table" % test_id}
    if not patch or not os.path.isfile(patch):
        return {"ok": False, "why": "did not run: a red proof needs a planted fault (--patch FILE); %r is no file" % patch}
    with open(patch, encoding="utf-8", errors="replace") as fh:
        patch_text = fh.read()
    paths, perr = _patch_paths(root, os.path.abspath(patch))
    if paths is None:
        return {"ok": False, "why": "did not run: %s" % perr}
    own = os.path.normpath(str(t.get("file") or "")) if t.get("file") else ""
    if own and any(os.path.normpath(p) == own or p.startswith(own + os.sep) for p in paths):
        return {"ok": False, "why": "did not run: the fault edits %s itself; a red proof plants a fault in what the test "
                "reads, never in the test" % own}
    # RIMMANDRAKE_REFUSE_LIVE_RED_SEEN_ON_A_FAULT_THE_GAME_NEVER_LOADS: an in-game check drives the DEPLOYED build; a fault
    # in what the game loads from a build or a deploy (C#, a csproj, Defs or Patches XML) planted in this tree never reaches
    # it, so a red there is the check's own chance and proves nothing (FlowWorks visit 6: sc_hung_bridge reads FAIL about
    # one run in two on the real build)
    unloaded = [p for p in paths if os.path.splitext(p)[1].lower() in GAME_LOADED_EXT]
    if str(t.get("kind") or "").startswith("live") and unloaded:
        return {"ok": False, "why": "did not run: %s is an in-game check and the fault edits %s, which the game loads only "
                "from a build and a deploy, never from this tree; plant the fault in code the check runs from the tree, or "
                "build and deploy the faulted mod first and prove the red by hand; nothing recorded"
                % (test_id, ", ".join(unloaded[:4]))}
    # a scene library check (`scene.py accept`) refuses a tree that differs from its commit (REFUSED TREE_NOT_CLEAN, exit 3),
    # so any fault planted here reads non-zero without the scene running, and accept exits 0 on a scene that prints FAIL:
    # neither exit says anything about the fault (ExplosiveKnockback visit 3, 2026-11-26)
    # a `bridge:` command is a note for the in-game driver, not a command a shell runs: the shell answers 127 with the fault
    # or without it ('bridge:: command not found'), so this path can record no red of it (49 such commands in three test
    # tables and no record of one, 2026-12-13). Its red is a planted run in the game, written on the check's row.
    if str(t.get("command") or "").lstrip().startswith("bridge:"):
        return {"ok": False, "why": "did not run: %s has a `bridge:` command, which the in-game driver runs and no shell can "
                "(exit 127 with the fault or without it); prove its red by a planted run in the game (the visit's planter, a "
                "mod settings row off or a faulted mod deployed) and write that reading on the row's repair.planted "
                "(maturation.py live-row); nothing recorded" % test_id}
    if re.search(r"scene\.py['\"]?\s+accept\b", str(t.get("command") or "")):
        return {"ok": False, "why": "did not run: %s runs `scene.py accept`, which refuses a tree a planted fault has changed "
                "(TREE_NOT_CLEAN, exit 3) and exits 0 on a scene that prints FAIL; prove the scene red with its own "
                "`accept --plant <name>` and write the planted reading on the visit row's repair field; nothing recorded"
                % test_id}
    reds = _read_evidence(root, mod, RED_SEEN)
    if reds is None:
        return {"ok": False, "why": "did not run: %s is there but cannot be read; nothing is overwritten" % RED_SEEN}
    watched = _watch_paths(root, t, paths)
    dirty0 = _git_dirty(root)

    def _run_cmd():
        try:
            r = runner(t["command"], shell=True, cwd=root, capture_output=True, text=True, timeout=RUN_TIMEOUT_S,
                       env=_run_env())
            return r.returncode, _last_line(r.stdout, r.stderr)
        except subprocess.TimeoutExpired:
            return None, "timed out after %d s" % RUN_TIMEOUT_S
        except OSError as e:
            return None, "could not start: %s" % e

    planted = plant_and_run(root, patch, _run_cmd, mod=mod, test_id=test_id, watched=watched)
    if not planted["applied"]:
        return {"ok": False, "why": "did not run: %s" % planted["apply_err"]}
    rc, last = planted["result"]
    bad = planted["restored_by_hand"]
    rev_rc = planted["rev_rc"]
    dirty1 = _git_dirty(root) if dirty0 is not None else None
    new = sorted(dirty1 - dirty0) if dirty1 is not None else []
    if new:     # the run changed the tree outside what was watched: no bytes to restore it from, so name it
        return {"ok": False, "why": "the run left the work tree changed outside the files it reads: %s; nothing recorded"
                % ", ".join(x[3:] for x in new[:6])}
    if bad:
        return {"ok": False, "why": "after the run and the fault's reverse (rc %s) %s still differed from before (the "
                "reverse failed or the test wrote them); restored from the bytes read before; nothing recorded"
                % (rev_rc, ", ".join(bad))}
    if _no_verdict(rc):
        return {"ok": False, "why": "did not run to a verdict under the fault (rc %s: %s); nothing recorded" % (rc, last)}
    if rc == 0:
        return {"ok": False, "why": "%s stayed green under the fault (rc 0: %s): a test that could not fail; nothing "
                "recorded" % (test_id, last or "no output")}
    # the same command with no fault: one that ends at once the same way (an import error, a shell syntax error) never
    # reached its test, so its red proves nothing about the fault (RIMMANDRAKE_REPAIR_PYRE_TABLE_LIVE_COMMANDS_THAT_NEVER_
    # START: all 46 Pyrelands live commands died at start, 2026-11-20). Still running at START_PROBE_S: it started.
    try:
        r0 = runner(t["command"], shell=True, cwd=root, capture_output=True, text=True, timeout=START_PROBE_S,
                    env=_run_env())
        same = r0.returncode == rc and _last_line(r0.stdout, r0.stderr) == last
    except (subprocess.TimeoutExpired, OSError):
        same = False
    if same:
        return {"ok": False, "why": "%s fails the same way without the fault (rc %s: %s): the command never reached its "
                "test, so the red proves nothing; repair the table's command; nothing recorded" % (test_id, rc, last)}
    at = now if now is not None else datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    reds[test_id] = {"rc": rc, "last": last, "at": at, "file": t.get("file"), "test_blob": test_blob(root, t),
                     "command": t["command"], "patch_files": paths, "patch": patch_text,
                     "patch_sha": hashlib.sha256(patch_text.encode("utf-8", "replace")).hexdigest()[:16]}
    test_entry = _entry_at_path(root, t)
    if test_entry.kind == "value":
        reds[test_id]["test_entry"] = test_entry.value
    _write_evidence(root, mod, RED_SEEN, reds)
    return {"ok": True, "why": "%s went red under the fault (rc %s: %s); recorded in %s" % (test_id, rc, last, RED_SEEN)}


def certify(root, mod, to="blind_challenge"):
    """-> {"ok", "rows", "did_not_run", "to"}: one row per (bar, offline decider, clause), status PASS / REFUSED / WARN,
    each with observed, would_pass and smallest_fix. ok is False when any row is REFUSED. Reads only; under a second.
    A test program's file list and a mod folder's hash are read once for the call (_scope): it runs no test."""
    global _scope
    outer, _scope = _scope, ({} if _scope is None else _scope)
    try:
        return _certify(root, mod, to)
    finally:
        _scope = outer


def _certify(root, mod, to):
    tt, err = read_table(root, mod)
    out = {"ok": True, "rows": [], "did_not_run": [], "to": to, "mod": mod}
    # a leftover plant of a red-seen that did not end is reversed before anything is read; one that cannot be, an
    # unreadable record and a red-seen running now refuse: the tree is not the mod (plant_record.check)
    out["plant"] = pl = PR.check(root)
    if pl["state"] in PR.STOPS:
        out["ok"] = False
        out["rows"].append({"bar": "*", "test": ", ".join(pl["files"]) or None, "clause": "plant_left",
                            "status": "REFUSED", "observed": pl["line"], "would_pass": "no planted fault in the tree",
                            "smallest_fix": pl["line"].split("; ", 1)[-1]})
        return out
    if tt is None:
        out["did_not_run"].append("the certificate did not run: %s; the mod goes through on this guard" % err)
        return out
    tests, rows = tt["tests"], out["rows"]
    run_fix = "python3 src/RimMandrake/rimflow/maturation.py certificate %s --run (reruns only the offline deciders " \
              "that are stale, red or unstamped, and stamps each with its build; no tokens)" % mod
    builds, blobs, red_matches = {}, {}, {}
    reds, gf = _read_evidence(root, mod, RED_SEEN), _read_evidence(root, mod, GRANDFATHER)
    blind = [n for n, v in ((RED_SEEN, reds), (GRANDFATHER, gf)) if v is None]
    if blind:       # could not look: red_seen only warns until the evidence reads again
        out["did_not_run"].append("red_seen did not run: %s cannot be read" % " and ".join(blind))
    ended = _ended_items(root, {t.get("known_red") for t in tests.values() if isinstance(t, dict)
                                and isinstance(t.get("known_red"), str)})

    def row(bar, test, clause, status, observed, would_pass, fix):
        rows.append({"bar": bar, "test": test, "clause": clause, "status": status, "observed": observed,
                     "would_pass": would_pass, "smallest_fix": fix})

    for b in tt["bars"]:
        if not isinstance(b, dict) or not b.get("id"):
            continue
        ds = b.get("offline_decides")
        if str(b.get("proves_at")) in OFFLINE_STAGES and not (isinstance(ds, list) and ds):
            # an offline bar no test decides would certify on no run at all (RIMMANDRAKE_BIND_CERTIFICATE_TO_OFFLINE_DECIDERS_NO_OP_PASSED)
            row(b["id"], None, "decided", "REFUSED", "bar %s proves at stage %s and names no offline decider (offline_decides %s)"
                % (b["id"], b.get("proves_at"), json.dumps(ds)), "bar %s's offline_decides names at least one offline test" % b["id"],
                "name the bar's offline deciders in offline_decides (and decides), or build the check")
        for d in ds if isinstance(ds, list) else []:
            bid, t = b["id"], tests.get(d)
            if d not in (b.get("decides") or []):
                row(bid, d, "decided", "REFUSED", "bar %s names %s in offline_decides but not in decides, and the table passes a "
                    "bar on decides" % (bid, d), "every offline decider of bar %s is also in its decides" % bid,
                    "add %s to bar %s's decides (or drop it from offline_decides)" % (d, bid))
            if not isinstance(t, dict):
                row(bid, d, "registered", "REFUSED", "bar %s names offline decider %s; the test table holds no such "
                    "test" % (bid, d), "a tests.%s entry with a file that exists and a command" % d,
                    "build the check and register it in the test table, or remake the table so the bar names the "
                    "checks it has")
                continue
            f, cmd = t.get("file"), t.get("command")
            fok = bool(f) and os.path.exists(os.path.join(root, f))      # a record test names a folder
            row(bid, d, "registered", "PASS" if fok and cmd else "REFUSED",
                "file %s %s; command %s" % (f or "(none)", "exists" if fok else "is not there", "written" if cmd
                                            else "missing"),
                "tests.%s with a file that exists and a command" % d,
                "point tests.%s.file at the test's real path and write its command (or build the check)" % d)
            if d not in builds:
                builds[d] = test_build(root, t)
            now = builds[d]
            a = CA.standing(root, mod, d, {"build": now, "command": cmd})
            if a:   # the Conductor asserted it passes again on this build (conductor_assert.py; the user, 2026-12-10)
                w = CA.words(a)
                for clause, want in (("ran_on_this_build", "runs_today.build == %s" % now), ("green", "rc 0, result PASS"),
                                     ("red_seen", "a recorded red run of %s as it is now" % d)):
                    row(bid, d, clause, "PASS", w, want, None)
                    rows[-1]["asserted"] = True
                continue
            r = effective_stamp(root, mod, d, t, now)
            if not r.get("ran"):
                obs = "no recorded run (runs_today %s)" % json.dumps(t.get("runs_today"))[:80]
            elif not r.get("build"):
                obs = "the recorded run (%s) carries no build: a stored flag is not a run on this build" % (
                    r.get("at") or "no time")
            elif r["build"] != now:
                obs = "the recorded run (%s) was on build %s; the test and what it reads hash to %s now" % (
                    r.get("at") or "no time", r["build"], now)
            elif r.get("command") is not None and r["command"] != cmd:
                # the build hashes files, not the command: a command swapped after a green run kept the stamp
                # (RIMMANDRAKE_BIND_CERTIFICATE_TO_OFFLINE_DECIDERS_NO_OP_PASSED; a stamp from before run_offline recorded
                # its command carries none and is read as before until its next --run)
                obs = "the recorded run (%s) ran `%s`; the table's command is now `%s`" % (
                    r.get("at") or "no time", str(r["command"])[:80], str(cmd)[:80])
            else:
                obs = None
            row(bid, d, "ran_on_this_build", "PASS" if obs is None else "REFUSED",
                obs or "ran on build %s at %s" % (now, r.get("at")),
                "runs_today.build == %s (the content of %s's reads and file now)" % (now, d), run_fix)
            kr = t.get("known_red")
            if kr and kr in ended:
                # a mark whose item has closed: the test's own run says whether clearing it is the whole fix
                fresh = r.get("ran") and r.get("build") == now and r.get("rc") == 0
                obs = "tests.%s carries known_red %s, and that item is closed on the ledger; %s" % (
                    d, json.dumps(kr), "the test ran green on this build (%s)" % r.get("last") if fresh else
                    "its run on this build is not green (%s)" % (r.get("last") or "no run"))
                fix = ("the mark is stale: delete tests.%s.known_red" % d) if fresh else (
                    "delete the stale tests.%s.known_red, then fix the mod or the test and rerun (%s)" % (d, run_fix))
            elif kr:
                obs = "tests.%s carries known_red %s" % (d, json.dumps(kr))
                fix = "work and close %s, then clear known_red and rerun (%s)" % (
                    kr if isinstance(kr, str) else json.dumps(kr), run_fix)
            elif not r.get("ran"):
                obs, fix = "no recorded run, so no rc", run_fix
            elif r.get("rc") == 0 and r.get("result", "PASS") == "PASS":
                obs = None
            else:
                obs = "rc %s, result %s; last line: %s" % (r.get("rc"), r.get("result"), r.get("last") or "(none)")
                fix = "fix the mod or the test so `%s` exits 0, then rerun (%s)" % (cmd, run_fix)
            row(bid, d, "green", "PASS" if obs is None else "REFUSED",
                obs or "rc 0, PASS: %s" % (r.get("last") or ""), "rc 0, result PASS, no known_red",
                None if obs is None else fix)
            if d not in blobs:
                blobs[d] = test_blob(root, t)
            blob = blobs[d]
            seen = (reds or {}).get(d) if isinstance((reds or {}).get(d), dict) else {}
            if d not in red_matches:
                red_matches[d] = not blind and _red_proof_matches(root, t, seen, blob)
            if blind:
                row(bid, d, "red_seen", "WARN", "did not run: %s cannot be read" % " and ".join(blind),
                    "a readable %s" % " and ".join(blind), "repair or restore %s from git" % " and ".join(blind))
            elif red_matches[d]:
                scope = f if seen.get("test_blob") == blob else "%s, changed since only by the move in %s" % (f, TEST_MOVES) \
                    if moved_only(root, seen.get("test_blob"), f) else "%s in %s (entry and helpers unchanged)" % (t.get("entry"), f)
                row(bid, d, "red_seen", "PASS", "seen red (rc %s) under a planted fault at %s, against %s"
                    % (seen.get("rc"), seen.get("at") or "no time", scope), "a recorded red run of %s as it is now" % d,
                    None)
            elif grandfather_stands(root, (gf or {}).get(d), blob, f):
                row(bid, d, "red_seen", "WARN", "grandfathered: %s is unchanged since %s was written (no red proof "
                    "owed for a test that existed then)" % (f, GRANDFATHER),
                    "a recorded red run of %s's file as it is now" % d, None)
            else:
                why = ("its red proof (%s) ran `%s`; the table's command is now `%s`" % (
                           seen.get("at") or "no time", str(seen.get("command"))[:60], str(t.get("command"))[:60])
                       if seen and seen.get("command") != cmd else
                       "its red proof (%s) was of another version of %s" % (seen.get("at") or "no time", f)
                       if seen and seen.get("test_blob") != blob else
                       "its recorded entry cannot be matched to this check"
                       if seen else "no recorded red run") + (
                    "; it was grandfathered, then edited" if d in gf else "")
                row(bid, d, "red_seen", "REFUSED", "%s: a deciding test nobody has seen fail (%s)" % (d, why),
                    "a planted fault recorded turning %s red against its file as it is now" % d,
                    "plant a fault the test must catch and prove it: python3 src/RimMandrake/rimflow/maturation.py "
                    "red-seen %s %s --patch <fault.patch> (applied, run, reversed; recorded only when the test goes red)"
                    % (mod, d))
                # when its newest red proof was made: cert_red_decide reads whether the last try paid its debt
                rows[-1]["proof_at"] = seen.get("at") if seen.get("rc") not in (0, None) else None
                rows[-1]["test_blob"] = blob
    if to == "in_game":
        try:
            _asks_on_empty_game(root, tt, row, out["did_not_run"])
        except Exception as e:  # noqa: BLE001  this clause could not look: it says so and refuses nothing
            out["did_not_run"].append("asks_on_empty_game did not run: %s: %s" % (type(e).__name__, str(e)))
    out["ok"] = not any(x["status"] == "REFUSED" for x in rows)
    return out


def _asks_on_empty_game(root, tt, row, did_not_run):
    """The asks_on_empty_game clause: a REFUSED row per (bar, in-game decider) whose scene passes a row on an empty game;
    a did_not_run line for the scenes no adapter can run, or when the scene file cannot be loaded."""
    import sys
    utils = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Utils")
    if utils not in sys.path:
        sys.path.insert(0, utils)
    import scene_empty_game as SE
    tests, fw, other, suites, saved = tt["tests"], {}, {}, {}, {}
    if not isinstance(tests, dict) or not isinstance(tt.get("bars"), list):
        did_not_run.append("asks_on_empty_game did not run: the table has no tests map or bars list")
        return
    for b in tt["bars"]:
        for d in (b.get("decides") or []) if isinstance(b, dict) and b.get("id") else []:
            t = tests.get(d)
            if not isinstance(t, dict) or not str(t.get("kind") or "").startswith("live"):
                continue
            if t.get("file") == SE.FLOWWORKS_SCENES and t.get("entry"):
                fw.setdefault(t["entry"], []).append((b["id"], d))
            elif "range_scene" in t or (str(t.get("file") or "").endswith("/saved_range.py") and t.get("entry")=="read"):
                saved.setdefault(d, []).append((b["id"], d))
            elif t.get("file") and t.get("entry"):     # maybe a modcheck Suite chain: the Suite adapter decides
                suites.setdefault(str(t["file"]), {}).setdefault(str(t["entry"]), []).append((b["id"], d))
            else:
                other.setdefault(str(t.get("file")), set()).add(d)
    if fw:
        # its own process, bounded: a scene that loops on an empty answer cannot hang the certificate, and the scene
        # module's imports stay out of this one
        try:
            r = subprocess.run([sys.executable, SE.__file__, "--root", root, "--json"], capture_output=True, text=True,
                               timeout=EMPTY_GAME_TIMEOUT_S)
            got = json.loads(r.stdout.strip().splitlines()[-1]) if r.stdout.strip() else {}
        except (subprocess.TimeoutExpired, OSError, ValueError) as e:
            got = {"did_not_run": "%s: %s" % (type(e).__name__, str(e))}
        pairs, why = (got["vacuous"], None) if isinstance(got.get("vacuous"), list) else (
            None, got.get("did_not_run") or "scene_empty_game.py printed no verdict (rc %s): %s" % (
                r.returncode, (r.stderr or "").strip()))
        ran = set(got.get("scenes") or []) if pairs is not None else set()
        unseen = sorted(e for e in fw if e not in ran)
        if pairs is not None and unseen:    # never run, so its absence from the vacuous list establishes nothing
            did_not_run.append("asks_on_empty_game did not run on %d in-game scene(s) %s: not in %s's STAGE3_SCENES"
                               % (len(unseen), ", ".join(unseen[:6]), SE.FLOWWORKS_SCENES))
        if pairs is None:
            did_not_run.append("asks_on_empty_game did not run on %d in-game scene(s): %s" % (len(fw), why))
        else:
            vac = {}
            for scene, rid in pairs:
                vac.setdefault(scene, []).append(str(rid))
            for entry, users in sorted(fw.items()):
                if entry not in vac:
                    continue
                for bid, d in users:
                    row(bid, d, "asks_on_empty_game", "REFUSED",
                        "on an empty game (every bridge call a bare success, nothing on the map) %s's row(s) %s read PASS"
                        % (entry, ", ".join(vac[entry])),
                        "every row of %s reads FAIL, UNMEASURED or ERROR when nothing is on the map" % entry,
                        "make each listed row read UNMEASURED when the event it judges was never seen (nothing spawned, "
                        "no draw, a vacuous read), then check: python3 src/RimMandrake/Utils/scene_empty_game.py")
    if saved:
        import scene_empty_range
        scene_empty_range.certificate_rows(root,tt.get("mod"),tt,saved,row,did_not_run,timeout=EMPTY_GAME_TIMEOUT_S,runner=subprocess.run)
    for path, entries in sorted(suites.items()):
        # RIMMANDRAKE_ADAPT_SUITE_SCENES_TO_EMPTY_GAME_FLOWWORKS_ONLY: a modcheck Suite file, its named chains run on an
        # empty game in their own bounded process (scene_empty_game.suite_vacuous); a file with no suite falls back to
        # "no empty-game adapter"
        try:
            r = subprocess.run([sys.executable, SE.__file__, "--root", root, "--suite", path, "--chains",
                                ",".join(sorted(entries)), "--json"], capture_output=True, text=True,
                               timeout=EMPTY_GAME_TIMEOUT_S)
            got = json.loads(r.stdout.strip().splitlines()[-1]) if r.stdout.strip() else {
                "did_not_run": "scene_empty_game.py --suite printed no verdict (rc %s): %s"
                               % (r.returncode, (r.stderr or "").strip())}
        except (subprocess.TimeoutExpired, OSError, ValueError) as e:
            got = {"did_not_run": "%s: %s" % (type(e).__name__, str(e))}
        if not isinstance(got.get("vacuous"), list):
            why = str(got.get("did_not_run") or "no verdict")
            if "has no module-level modcheck suite" in why:
                other.setdefault(path, set()).update(d for users in entries.values() for _b, d in users)
            else:
                did_not_run.append("asks_on_empty_game did not run on %d in-game test(s) in %s: %s"
                                   % (sum(len(u) for u in entries.values()), path, why))
            continue
        if got.get("refused"):      # the whole count and each distinct act (refused is the first 20 examples only)
            acts = got.get("refused_acts") or [[a, n] for a, n in sorted(Counter(got["refused"]).items())]
            did_not_run.append("asks_on_empty_game: the sandbox refused %d act(s) of %s's chains on an empty game (a "
                               "chain that needed one may list too little): %s" % (
                                   got.get("refused_count") or len(got["refused"]), path,
                                   "; ".join("%s (%d)" % (a, n) for a, n in acts)))
        missing = [e for e in sorted(entries) if e in (got.get("missing") or [])]
        if missing:     # never run, so absence from the vacuous list establishes nothing
            did_not_run.append("asks_on_empty_game did not run on %d in-game scene(s) %s: not a live chain of %s's suite"
                               % (len(missing), ", ".join(missing[:6]), path))
        vac = {}
        for chain, comp in got["vacuous"]:
            vac.setdefault(str(chain), []).append(str(comp))
        for entry, users in sorted(entries.items()):
            if entry not in vac:
                continue
            for bid, d in users:
                row(bid, d, "asks_on_empty_game", "REFUSED",
                    "on an empty game (every bridge call a bare success, nothing on the map) %s's chain %s reads PASS "
                    "on row(s) %s" % (path, entry, ", ".join(vac[entry])),
                    "every row of chain %s reads FAIL, UNMEASURED or ERROR when nothing is on the map" % entry,
                    "make each listed row read UNMEASURED when the event it judges was never seen (nothing spawned, "
                    "no draw, a vacuous read), then check: python3 src/RimMandrake/Utils/scene_empty_game.py --suite %s "
                    "--chains %s" % (path, entry))
    if other:
        did_not_run.append("asks_on_empty_game did not run on %d in-game test(s) in %s: no empty-game adapter for that "
                           "harness (FlowWorks' concept_scenes.py STAGE3_SCENES and a file with a module-level modcheck "
                           "suite have one; a test naming no entry chain has none)" % (sum(len(v) for v in other.values()),
                                                  ", ".join(sorted(other)[:4]) + (" ..." if len(other) > 4 else "")))


def summary(v):
    """-> one line: the certificate's reading."""
    if v.get("did_not_run") and not v.get("rows"):
        return v["did_not_run"][0]
    ref = [r for r in v.get("rows") or [] if r["status"] == "REFUSED"]
    bars = sorted({r["bar"] for r in v.get("rows") or []})
    dnr = "".join("; DID NOT RUN: %s" % d for d in v.get("did_not_run") or [])   # a clause that could not look
    if not ref:
        gfn = len({r["test"] for r in v.get("rows") or [] if r["clause"] == "red_seen" and r["status"] == "WARN"})
        return "certified: %d bars' offline deciders registered, run on this build, green and seen red%s%s" % (
            len(bars), " (%d grandfathered)" % gfn if gfn else "", dnr)
    rb = sorted({r["bar"] for r in ref})
    by = {}
    for r in ref:
        by.setdefault(r["clause"], set()).add(str(r["test"] if r["test"] is not None else "(bar %s)" % r["bar"]))
    return "refused: %d of %d bars (%s); %s%s" % (len(rb), len(bars), ", ".join(rb[:6]) + (" ..." if len(rb) > 6 else ""),
                                                  "; ".join("%s %s" % (c, ", ".join(sorted(t)[:5])) for c, t in
                                                            sorted(by.items())), dnr)


def first_fix(v):
    """-> the smallest fix of the certificate's first refusal (a stale build first: one command passes it), and when
    deciders are also recorded red, those named after it: a rerun alone does not pass a red test (FlowWorks,
    2026-11-16: three red records, one still red when rerun)."""
    ref = [r for r in v.get("rows") or [] if r["status"] == "REFUSED"]
    ref.sort(key=lambda r: {"ran_on_this_build": 0, "registered": 1, "green": 2}.get(r["clause"], 3))
    if not ref:
        return None
    red = sorted({r["test"] for r in ref if r["clause"] == "green"})
    if ref[0]["clause"] == "green" or not red:
        return ref[0]["smallest_fix"]
    return "%s; then the deciders recorded red (%s): fix the mod or the test, or work the item that owes it" % (
        ref[0]["smallest_fix"], ", ".join(red[:6]) + (" ..." if len(red) > 6 else ""))


def print_certificate(v, out=print):
    out("CERTIFICATE %s (to %s): %s" % (v.get("mod"), v.get("to"), "OK" if v.get("ok") else "REFUSED"))
    if (v.get("plant") or {}).get("line"):
        out("  %s" % v["plant"]["line"])
    for d in v.get("did_not_run") or []:
        out("  DID NOT RUN: %s" % d)
    seen = set()
    for r in v.get("rows") or []:
        if r["status"] != "REFUSED":
            continue
        out("  REFUSED %s / %s / %s" % (r["bar"], r["test"], r["clause"]))
        out("    observed:     %s" % r["observed"])
        out("    would_pass:   %s" % r["would_pass"])
        out("    smallest_fix: %s" % r["smallest_fix"])
        seen.add(r["bar"])
    warn = [r for r in v.get("rows") or [] if r["status"] == "WARN"]
    if warn:
        out("  WARN red_seen grandfathered on %d decider rows (unchanged since %s)" % (len(warn), GRANDFATHER))
    out("  %s" % summary(v))
