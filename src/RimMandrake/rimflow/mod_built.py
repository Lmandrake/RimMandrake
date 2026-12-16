#!/usr/bin/env python3
"""mod_built.py: does a program read that the mod is built? The Offline build card's exit, the start of a blind or
live look and the live gate read it.

Item RIMMANDRAKE_GATE_LOOKS_AND_LIVE_ON_MOD_BUILT_CARD_PASSED_UNBUILT. Page (the form of build_state.md, the promises):
design/specs/2026-12-03-mod-built-check/boundary.md; tests of the same names: selftest_mod_built.py. The owner, about
1:00 PM PST 2026-12-03: "there was no deterministic check that a MOD EXISTS before it went into testing?!" (Ignition's
Offline build card completed on 88a1be1b80 on simulated state; a census then found 13 plan rows not built.)

The check reads git objects at one revision (default HEAD), never the working tree:
  - design/concepts/<Mod>/version/build_state.md, written by a run that did not write the code: present, not older
    than the last change under the mod's Source or Defs, no `not built` row, a row for each locked bar and each
    contract of contracts.md, each `where` (file, symbol) resolves;
  - About/About.xml with its packageId; each DLL with a .srchash that matches its source (dll_source_stamp); Defs and
    Patches XML that parse; each locked bar with a deciding test-table row whose files exist; each promised name of
    version/runtime_surface.md present in the mod's Source or Defs.

    python3 src/RimMandrake/rimflow/mod_built.py check <Mod> [--rev REV] [--json]
        exit 0 BUILT, 1 NOT BUILT (each fault with its path to pass), 2 COULD NOT LOOK
    python3 src/RimMandrake/rimflow/mod_built.py repair <Mod>
        write the form repairs (header and state words) into the working build_state.md; exit 0 written or nothing
        to repair, 2 could not read or write
"""
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
for _p in (HERE, UTILS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import time_budget          # noqa: E402  fleet hang-guard timeout (time_budget.CALL_S)

BUILT, NOT_BUILT, CNL = "BUILT", "NOT BUILT", "COULD NOT LOOK"
SRC_TIERS = ("RimMandrake", "RimStarWars", "RimUtinni")
PAGE = "version/build_state.md"
FORM = "design/specs/2026-12-03-mod-built-check/boundary.md"
STATES = ("built", "partial", "not built", "UNREAD")
NEED_COLS = ("row id", "state", "where")
_STATE_RX = re.compile(r"^\s*(not[\s_-]*built|unbuilt|missing|built|partial|unread)(?![\w-])(.*)$", re.I | re.S)
_PATH_RX = re.compile(r"(?<![\w/.-])((?:[\w.-]+/)*[\w-][\w.-]*\.(?:cs|py|xml|json|md))"
                      r"(?::([A-Za-z_][\w.]*(?:\s*,\s*[A-Za-z_][\w.]*)*))?")
_RM_RX = re.compile(r"(?<![\w.])RM_\w+")
_WORD_RX = re.compile(r"[A-Za-z_]\w*")
_CMD_PATH_RX = re.compile(r"(?<![\w/.-])((?:src|design|infrastructure|skills)/[\w./-]+)")


class Blind(Exception):
    """The reading could not be made (COULD NOT LOOK), never a fault of the mod."""


# ------------------------------------------------------------------ git at one revision
class Tree:
    """Read-only view of the repository at one commit: files, bytes, last change, ancestry, a word search."""

    def __init__(self, root, rev="HEAD"):
        self.root = os.path.abspath(root)
        sha = self._git("rev-parse", "--verify", "--quiet", "%s^{commit}" % rev)
        if not sha:
            raise Blind("the revision %s cannot be read in %s" % (rev, self.root))
        self.sha = sha.strip()
        self._files = {}
        self._bytes = {}
        self._cat = None
        self._chk = None        # the one `git cat-file --batch-check` that answers every exists()
        self._there = {}
        self._commits = {}      # name -> full commit sha or None, asked once of the batch reader

    def _git(self, *args, ok=(0,)):
        try:
            p = subprocess.run(["git", "-C", self.root] + list(args), capture_output=True,
                               timeout=time_budget.CALL_S)
        except (OSError, subprocess.SubprocessError) as e:
            raise Blind("git %s failed: %s" % (args[0], e))
        if p.returncode not in ok:
            if args[0] == "rev-parse":
                return None
            raise Blind("git %s exited %s: %s" % (args[0], p.returncode,
                                                  p.stderr.decode("utf-8", "replace").strip()))
        return p.stdout.decode("utf-8", "replace") if p.returncode == 0 else None

    def files(self, prefix):
        """-> the tracked file paths under prefix (a folder) at the commit. A folder under one already listed is answered
        from that listing (DirectSun's `<home>/Source` asked 7 more ls-tree processes, measured 2026-12-16)."""
        if prefix not in self._files:
            q = prefix.rstrip("/")
            if q and not any(c in q for c in "*?[\\:\n\r\0"):
                for k, listed in list(self._files.items()):
                    k = k.rstrip("/")
                    if k and q.startswith(k + "/"):
                        self._files[prefix] = [f for f in listed if f == q or f.startswith(q + "/")]
                        return self._files[prefix]
            out = self._git("ls-tree", "-r", "--name-only", self.sha, "--", prefix)
            self._files[prefix] = [ln for ln in out.splitlines() if ln]
        return self._files[prefix]

    def exists(self, path):
        """-> True when path is a file or folder at the commit. One `git cat-file --batch-check` serves every path of this
        view, in place of one `git cat-file -e` process for each (1,333 of the 1,451 git processes of one Dispatch tick,
        measured 2026-12-07, RIMMANDRAKE_CUT_IDLE_UPKEEP_CPU_TICKS_RECOMPUTE_UNCHANGED_FACTS). A name that the line protocol
        cannot carry (a line break) is asked as before."""
        p = path.rstrip("/")
        if p not in self._there:
            if any(c in p for c in "\n\r\0"):
                self._there[p] = self._git("cat-file", "-e", "%s:%s" % (self.sha, p), ok=(0, 1, 128)) is not None
            else:
                self._there[p] = self._batch_exists("%s:%s" % (self.sha, p))
        return self._there[p]

    def _batch_exists(self, spec):
        """-> True when git names an object at `spec` (`<commit>:<path>`): one line asked, one line read."""
        line = self._batch_check(spec)
        return len(line) == 3 and line[1] in ("blob", "tree", "commit", "tag") and line[2].isdigit()

    def commit_of(self, name):
        """-> the full lower-case sha of the commit `name` names (a sha, full or short), or None: the answer of
        `git rev-parse --verify --quiet <name>^{commit}`, asked once of the view's `git cat-file --batch-check` in place
        of one rev-parse process for each judge-loop record (17 processes for one DirectSun read, measured 2026-12-16)."""
        if name not in self._commits:
            line = self._batch_check("%s^{commit}" % name)
            self._commits[name] = line[0].lower() if len(line) == 3 and line[1] == "commit" else None
        return self._commits[name]

    def _batch_check(self, spec):
        """-> the words of the one line `git cat-file --batch-check` answers for `spec`."""
        try:
            if self._chk is None:
                self._chk = subprocess.Popen(["git", "-C", self.root, "cat-file", "--batch-check"], stdin=subprocess.PIPE,
                                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            self._chk.stdin.write((spec + "\n").encode("utf-8", "surrogateescape"))
            self._chk.stdin.flush()
            line = self._chk.stdout.readline().decode("utf-8", "replace").split()
        except (OSError, ValueError) as e:
            raise Blind("git cat-file --batch-check failed: %s" % e)
        if not line:
            raise Blind("git cat-file --batch-check gave no answer for %s" % spec)
        return line

    def cat(self):
        """-> the one `git cat-file --batch` reader of this view (dll_source_stamp.BatchCat)."""
        if self._cat is None:
            import dll_source_stamp as DSS
            try:
                self._cat = DSS.BatchCat(self.root)
            except OSError as e:
                raise Blind("git cat-file --batch could not start: %s" % e)
        return self._cat

    def read(self, path):
        """-> the bytes of path at the commit, or None when it is absent."""
        if path not in self._bytes:
            try:
                self._bytes[path] = self.cat().get("%s:%s" % (self.sha, path))
            except (OSError, ValueError) as e:
                raise Blind("git cat-file of %s failed: %s" % (path, e))
        return self._bytes[path]

    def text(self, path):
        b = self.read(path)
        return None if b is None else b.decode("utf-8", "replace")

    def last_change(self, *paths):
        """-> the last commit at or before the commit that changes any of paths, or None when none does."""
        out = self._git("log", "-1", "--format=%H", self.sha, "--", *paths).strip()
        if not out:
            return None     # measured: no commit at or before this one changes these paths
        return out

    def is_ancestor(self, a, b):
        """-> True when commit a is an ancestor of (or equal to) commit b."""
        return self._git("merge-base", "--is-ancestor", a, b, ok=(0, 1)) is not None

    def words_anywhere(self, words, globs=("src/*.cs", "src/*.xml")):
        """-> the subset of words that appear as a word in some tracked C# or XML file under src/ at the commit (one
        git grep for all of them)."""
        words = sorted(set(words))
        if not words:
            return set()
        args = ["grep", "-o", "-h", "-w", "-F"]
        for w in words:
            args += ["-e", w]
        out = self._git(*args, self.sha, "--", *globs, ok=(0, 1))
        return set((out or "").split()) & set(words)

    def close(self):
        if self._cat is not None:
            try:
                self._cat.close()
            except Exception:      # noqa: BLE001  a reader that will not close changes no reading
                pass
        if self._chk:
            try:
                self._chk.stdin.close()
                self._chk.wait(timeout=time_budget.CALL_S)
            except Exception:      # noqa: BLE001  a reader that will not close changes no reading
                pass
            self._chk = None


# ------------------------------------------------------------------ the page (pure)
def _cells(line):
    """-> the cells of one Markdown table line (an escaped pipe stays in its cell), or None for a non-table line."""
    s = line.strip()
    if not s.startswith("|"):
        return None
    parts = re.split(r"(?<!\\)\|", s)
    return [c.strip() for c in parts[1:-1]] if s.endswith("|") and len(parts) > 2 else [c.strip() for c in parts[1:]]


def _norm_head(c):
    return re.sub(r"[\s_-]+", " ", c.strip().lower())


def norm_state(cell):
    """-> (canonical state or None, the text after the state word, repaired: True when the word was not written in the
    canonical form)."""
    m = _STATE_RX.match(cell or "")
    if not m:
        return None, cell or "", False
    w = m.group(1).lower()
    w = "not built" if re.sub(r"[\s_-]+", " ", w) == "not built" or w in ("unbuilt", "missing") else w
    canon = "UNREAD" if w == "unread" else w
    return canon, m.group(2), m.group(1) != canon


def parse_page(text):
    """-> {"rows": [...], "notes": [form repairs], "faults": [form faults the program cannot repair], "table": (first,
    last line index) or None}. A row: {"id", "source", "effect", "state", "rest", "where", "line"}."""
    out = {"rows": [], "notes": [], "faults": [], "table": None}
    lines = (text or "").splitlines()
    for i, ln in enumerate(lines):
        cells = _cells(ln)
        if not cells:
            continue
        heads = [_norm_head(c) for c in cells]
        if not all(c in heads for c in NEED_COLS):
            continue
        if i + 1 >= len(lines) or not re.match(r"^\s*\|[\s:|-]+\|?\s*$", lines[i + 1]):
            continue
        fixed = [c for c, h in zip(cells, heads) if c != h]
        if fixed:
            out["notes"].append("header cell(s) %s read as %s" % (", ".join(repr(c) for c in fixed),
                                                                  ", ".join(repr(_norm_head(c)) for c in fixed)))
        col = {h: k for k, h in enumerate(heads)}
        j = i + 2
        seen = set()
        while j < len(lines):
            cells = _cells(lines[j])
            if cells is None:
                break
            cells += [""] * (len(heads) - len(cells))
            get = lambda name: cells[col[name]] if name in col else ""   # noqa: E731
            rid, st_cell = get("row id"), get("state")
            canon, rest, repaired = norm_state(st_cell)
            row = {"id": rid, "source": get("source"), "effect": get("effect"), "state": canon, "rest": rest.strip(),
                   "where": get("where"), "line": j + 1, "state_cell": st_cell}
            if not rid:
                out["faults"].append(("line %d of the page has no row id" % (j + 1),
                                      "give the row an id (form: %s)" % FORM))
            elif rid in seen:
                out["faults"].append(("row %s appears twice" % rid, "give each row its own id"))
            seen.add(rid)
            if canon is None:
                out["faults"].append(("row %s: the state %r is not one of %s" % (rid, st_cell, ", ".join(STATES)),
                                      "write the row's state as one of %s (form: %s)" % (", ".join(STATES), FORM)))
            elif repaired:
                out["notes"].append("row %s: state %r read as %r" % (rid, st_cell.split(":")[0].strip()[:30], canon))
            out["rows"].append(row)
            j += 1
        out["table"] = (i, j - 1)
        return out
    return out


def repaired_text(text):
    """-> the page with its header cells and state words in the canonical form, every other byte as it was; or None
    when the page has no table."""
    p = parse_page(text)
    if not p["table"]:
        return None
    lines = (text or "").split("\n")
    i, last = p["table"]
    k = [_norm_head(c) for c in _cells(lines[i])].index("state")
    parts = re.split(r"(?<!\\)(\|)", lines[i])
    for idx in range(2, len(parts) - 1, 2):     # the cells between pipes; the text after the last pipe stays
        cell = parts[idx]
        if cell.strip():
            pad_l, pad_r = cell[:len(cell) - len(cell.lstrip())], cell[len(cell.rstrip()):]
            parts[idx] = pad_l + _norm_head(cell) + pad_r
    lines[i] = "".join(parts)
    for j in range(i + 2, last + 1):
        parts = re.split(r"(?<!\\)(\|)", lines[j])
        # parts: text, '|', cell0, '|', cell1, ... ; cell k is parts[2 + 2k]
        idx = 2 + 2 * k
        if idx >= len(parts):
            continue
        cell = parts[idx]
        canon, rest, repaired = norm_state(cell.strip())
        if canon and repaired:
            pad_l = cell[:len(cell) - len(cell.lstrip())]
            pad_r = cell[len(cell.rstrip()):]
            parts[idx] = pad_l + canon + rest + pad_r
            lines[j] = "".join(parts)
    return "\n".join(lines)


def contracts_of(text):
    """-> the contract names of contracts.md: the bold name in the first cell of a table row."""
    out = []
    for ln in (text or "").splitlines():
        m = re.match(r"^\s*\|\s*\*\*([^*|]+)\*\*\s*\|", ln)
        if m:
            out.append(m.group(1).strip())
    return out


def surface_names(text):
    """-> [(name, where it is promised)]: each name in the first column of a table of runtime_surface.md, and the last
    part of each dotted class name in backticks in a heading."""
    out, sect = [], "the page"
    for ln in (text or "").splitlines():
        if ln.startswith("#"):
            sect = ln.lstrip("#").strip()[:80]
            for tok in re.findall(r"`([^`]+)`", ln):
                if re.fullmatch(r"[A-Za-z_][\w]*(\.[A-Za-z_]\w*)+", tok):
                    out.append((tok.rsplit(".", 1)[1], "heading %r" % sect))
            continue
        m = re.match(r"^\s*\|\s*`([A-Za-z_]\w*)`\s*\|", ln)
        if m:
            out.append((m.group(1), "section %r" % sect))
    return out


def _key(s):
    return re.sub(r"[\s_-]+", " ", (s or "").strip().lower())


# ------------------------------------------------------------------ the reading
CODE_HOME = "code_home.json"
_HOME_RX = re.compile(r"^src/(?:%s)/[A-Za-z0-9_]+$" % "|".join(SRC_TIERS))


def code_homes(mod, read, isdir):
    """-> (homes, problem). homes: [{"folder": "src/<tier>/<Name>", "only": [repo-relative paths] or None}], the
    folders that hold the mod's code. A mod built inside other mods' folders (DirectSun in Creature Behaviors and four
    more) names them in design/concepts/<Mod>/code_home.json: {"homes": [{"folder": ..., "only": [...]}]}; `only`, when
    given, names the paths under the folder that are this mod's (whole files or folders, never a part of a name). With no
    such file, the one folder src/<tier>/<Mod> that exists, or [] when none does. problem: why the file cannot be
    used (it does not parse, a folder is not a shipping folder or is absent, an `only` path lies outside its folder),
    else None. read(rel) -> text or None; isdir(rel) -> bool (item RIMMANDRAKE_READ_MOD_CODE_HOME_DIRECTSUN_HAS_NO_FOLDER)."""
    rel = "design/concepts/%s/%s" % (mod, CODE_HOME)
    text = read(rel)
    if text is None:
        for t in SRC_TIERS:
            if isdir("src/%s/%s" % (t, mod)):
                return [{"folder": "src/%s/%s" % (t, mod), "only": None}], None
        return [], None
    try:
        homes = json.loads(text).get("homes")
    except (ValueError, AttributeError) as e:
        return [], "%s does not parse as an object: %s" % (rel, e)
    if not isinstance(homes, list) or not homes:
        return [], "%s names no homes" % rel
    out = []
    for h in homes:
        f = h.get("folder") if isinstance(h, dict) else None
        if not isinstance(f, str) or not _HOME_RX.match(f.rstrip("/")):
            return [], "%s: %r is not a shipping folder src/<%s>/<Name>" % (rel, f, "|".join(SRC_TIERS))
        f = f.rstrip("/")
        if not isdir(f):
            return [], "%s names %s, which is absent" % (rel, f)
        only = h.get("only")
        if only is not None:
            if not isinstance(only, list) or not only or not all(isinstance(x, str) for x in only):
                return [], "%s: the only of %s is not a list of paths" % (rel, f)
            only = [x.rstrip("/") for x in only]
            astray = [x for x in only if not (x + "/").startswith(f + "/")]
            if astray:
                return [], "%s: the only of %s names %s, outside that folder" % (rel, f, ", ".join(astray))
        out.append({"folder": f, "only": only})
    return out, None


def scopes(homes):
    """-> the repo-relative paths that are the mod's code: each home's `only`, or its whole folder."""
    return [p for h in homes for p in (h["only"] or [h["folder"]])]


def _under_build_dir(folder, path):
    return any(path == folder + d or path.startswith(folder + d + "/") for d in ("/Source", "/Defs", "/Patches"))


_EXE_RX = re.compile(r"<OutputType>\s*Exe\s*</OutputType>", re.I)


def test_projects(homes, tree=None):
    """-> the offline test project folders of `homes`: Source/SelfTest, and at `tree`'s commit each Source/<dir> whose
    own .csproj builds an Exe (FlowWorks' Source/Replay and Source/SelfTestTrench, a SelfTestFuzz). The shipped mod is
    a library, and every library project under Source/<dir> (RustCathedral's Source/Hum) stays production. Measured
    2026-12-11: the one-line Replay.Sources.props fix of the red selftest_hose_replay.py staled FlowWorks' census."""
    out = []
    for h in homes:
        src = h["folder"] + "/Source"
        out.append(src + "/SelfTest")
        for f in (tree.files(src) if tree is not None else ()):
            parts = f[len(src) + 1:].split("/")
            if len(parts) == 2 and parts[1].endswith(".csproj") and _EXE_RX.search(tree.text(f) or ""):
                out.append(src + "/" + parts[0])
    return tuple(dict.fromkeys(out))


def build_pathspecs(homes, tree=None):
    """-> (build_paths, tests_out) git pathspecs for changes that can make build_state.md stale (`tree`: the commit
    whose test projects are left out; none: only Source/SelfTest)."""
    build_paths = tuple(p for h in homes for p in (
        [x for x in h["only"] if _under_build_dir(h["folder"], x)]
        if h["only"] else [h["folder"] + "/Source", h["folder"] + "/Defs", h["folder"] + "/Patches"]))
    tests_out = tuple(":(exclude)%s" % d for d in test_projects(homes, tree)) if build_paths else ()
    return build_paths, tests_out


def build_code_changes(homes, paths, tree=None):
    """-> repo-relative paths in `paths` that touch `homes`'s production code (Source/ excluding its test projects,
    Defs/, or Patches/, narrowed by `only` when present)."""
    build_paths, _ = build_pathspecs(homes, tree)
    if not build_paths:
        return []
    excl = test_projects(homes, tree)
    out = []
    for raw in paths or ():
        p = str(raw).replace("\\", "/").lstrip("./")
        if any(p == e or p.startswith(e + "/") for e in excl):
            continue
        if any(p == bp or p.startswith(bp + "/") for bp in build_paths):
            out.append(p)
    return out


def code_changes_at(root, mod, rev, paths):
    """-> paths in `paths` that touch `mod`'s production build code at `rev` ([] when unreadable or no code home)."""
    try:
        tree = Tree(root, rev)
    except Blind:
        return []
    try:
        homes, problem = code_homes(mod, tree.text, lambda f: bool(tree.files(f)))
        if problem or not homes:
            return []
        return build_code_changes(homes, paths, tree)
    except Blind:
        return []
    finally:
        tree.close()


def page_not_older_than_code(root, mod, rev):
    """-> True when `build_state.md` exists at `rev` and is not older than the latest build-code change at `rev`."""
    try:
        tree = Tree(root, rev)
    except Blind:
        return False
    try:
        page_path = "design/concepts/%s/%s" % (mod, PAGE)
        if not tree.exists(page_path):
            return False
        homes, problem = code_homes(mod, tree.text, lambda f: bool(tree.files(f)))
        if problem or not homes:
            return False
        build_paths, tests_out = build_pathspecs(homes, tree)
        if not build_paths:
            return True
        src_ch = tree.last_change(*(build_paths + tests_out))
        page_ch = tree.last_change(page_path)
        return not (src_ch and page_ch and not tree.is_ancestor(src_ch, page_ch))
    except Blind:
        return False
    finally:
        tree.close()


def _resolve_commit(tree, sha):
    if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-fA-F]{7,40}", sha):
        return None
    return tree.commit_of(sha)


def _sealed_judge_validation(tree, mod, page_ch, src_ch, pathspecs):
    """-> the validating sealed PASS verdict dict when every build-code commit in `page_ch..src_ch` was made as a
    `mod_fault` repair inside a judge loop and a new blind judge sealed a valid non-void PASS verdict covering
    `src_ch` in `design/concepts/<Mod>/version/judge_looks/verdicts.jsonl` at `tree.sha`, else None."""
    import judge_beside as JB
    rel = "design/concepts/%s/%s" % (mod, JB.SEALED_REL.replace("\\", "/"))
    raw = tree.text(rel)
    if not raw:
        return None
    out = tree._git("rev-list", "%s..%s" % (page_ch, src_ch), "--", *pathspecs)
    code_commits = [ln.strip().lower() for ln in (out or "").splitlines() if ln.strip()]
    if not code_commits:
        return None
    records = []
    for ln in raw.splitlines():
        ln = ln.strip()
        if not ln:
            continue
        try:
            rec = json.loads(ln)
        except ValueError:
            continue
        if isinstance(rec, dict):
            records.append(rec)
    repair_looks = {}
    for rec in records:
        if rec.get("kind") != "judge_loop" or rec.get("mod") not in (None, mod):
            continue
        for rp in rec.get("repairs") or ():
            if not isinstance(rp, dict) or rp.get("kind") != "mod_fault":
                continue
            lid = rp.get("look_id")
            if not isinstance(lid, str) or not lid:
                continue
            rsha = _resolve_commit(tree, rp.get("commit"))
            if rsha:
                repair_looks.setdefault(rsha, set()).add(lid)
    if not all(c in repair_looks for c in code_commits):
        return None
    refusing_ids = set().union(*(repair_looks[c] for c in code_commits))
    for rec in reversed(records):
        if rec.get("void") or rec.get("verdict") != "PASS":
            continue
        if rec.get("mod") not in (None, mod):
            continue
        if rec.get("kind") not in ("blind_round", "live_game", "code_fix"):
            continue
        if not str(rec.get("writer") or "").startswith("JUDGE."):
            continue
        if str(rec.get("actor") or "judge").lower() != "judge":
            continue
        lid = rec.get("look_id")
        if not isinstance(lid, str) or not lid or lid in refusing_ids:
            continue
        if not JB.valid_seal(rec):
            continue
        vsha = _resolve_commit(tree, rec.get("commit"))
        if vsha and tree.is_ancestor(src_ch, vsha) and tree.is_ancestor(vsha, tree.sha):
            return rec
    return None


def mod_folder(tree, mod):
    homes, _ = code_homes(mod, tree.text, lambda f: bool(tree.files(f)))
    return homes[0]["folder"] if homes else None


def read(root, mod, rev="HEAD"):
    """-> {"state": BUILT | NOT BUILT | COULD NOT LOOK, "faults": [(what, path to pass)], "notes": [...], "rev": sha,
    "counts": {state: n}, "why": one line}. Never raises for a git or file fault: that is COULD NOT LOOK."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", mod or ""):
        return {"state": CNL, "faults": [], "notes": [], "rev": None, "counts": {}, "why": "%r is not a mod name" % mod}
    try:
        tree = Tree(root, rev)
    except Blind as e:
        return {"state": CNL, "faults": [], "notes": [], "rev": None, "counts": {}, "why": str(e)}
    try:
        return _read(tree, mod)
    except Blind as e:
        return {"state": CNL, "faults": [], "notes": [], "rev": tree.sha, "counts": {}, "why": str(e)}
    finally:
        tree.close()


def _read(tree, mod):
    faults, notes = [], []
    fault = lambda what, path: faults.append((what, path))   # noqa: E731
    concept = "design/concepts/%s" % mod
    homes, problem = code_homes(mod, tree.text, lambda f: bool(tree.files(f)))
    if problem:
        fault(problem, "correct %s/%s: each home a folder src/<tier>/<Name> that exists, each only path under its "
                       "folder (form: %s)" % (concept, CODE_HOME, FORM))
        return _result(tree, faults, notes, {})
    if not homes:
        if not tree.files(concept):
            raise Blind("no mod %s at %s: neither src/<%s>/%s nor %s is tracked" % (
                mod, tree.sha[:12], "|".join(SRC_TIERS), mod, concept))
        fault("the mod has no source folder src/<%s>/%s and no %s/%s" % ("|".join(SRC_TIERS), mod, concept, CODE_HOME),
              "build the mod (its About, Source, Defs and DLL) to plan.md; a mod built inside other mods' folders "
              "names them in %s/%s (form: %s)" % (concept, CODE_HOME, FORM))
        return _result(tree, faults, notes, {})
    src = homes[0]["folder"]
    sfiles = [p for h in homes for p in tree.files(h["folder"])]
    home_of = lambda p: next((h["folder"] for h in homes if p.startswith(h["folder"] + "/")), src)  # noqa: E731
    page_path = "%s/%s" % (concept, PAGE)

    # -- words of the mod's code: Source .cs and Defs .xml (Patches XML is parsed below, never read as a definition)
    code = [p for p in sfiles if (p.startswith(home_of(p) + "/Source/") and p.endswith(".cs"))
            or (p.startswith(home_of(p) + "/Defs/") and p.endswith(".xml"))]
    words, file_words = set(), {}

    def words_of(p):
        if p not in file_words:
            t = tree.text(p)
            file_words[p] = set(_WORD_RX.findall(t)) if t is not None else None
        return file_words[p]
    for p in code:
        w = words_of(p)
        if w is None:
            raise Blind("%s is listed at %s but could not be read" % (p, tree.sha[:12]))
        words |= w

    # -- About.xml and packageId, of each home
    for hf in [h["folder"] for h in homes]:
        about = tree.read(hf + "/About/About.xml")
        if about is None:
            fault("%s/About/About.xml is absent" % hf,
                  "write About/About.xml with its packageId (design/NAMING_SCHEME_PLAN.md)")
            continue
        try:
            pid = ET.fromstring(about).findtext("packageId")     # None: no element (the file parsed)
            if pid is None or not pid.strip():
                fault("%s/About/About.xml has no packageId" % hf,
                      "give About.xml its packageId mandrake.<tier>.<modname> (design/NAMING_SCHEME_PLAN.md)")
        except ET.ParseError as e:
            fault("%s/About/About.xml does not parse: %s" % (hf, e), "repair the XML of About.xml")

    # -- the DLL and its .srchash
    dlls = [p for p in sfiles if p.endswith(".dll") and "/Assemblies/" in p]
    build = "build the DLL with `python3 src/RimMandrake/Utils/winbuild.py %s` and commit it with its .srchash" % (
        mod if len(homes) == 1 and src.endswith("/" + mod) else "<the home's mod>")
    for hf in [h["folder"] for h in homes]:
        csproj = [p for p in sfiles if p.startswith(hf + "/") and p.endswith(".csproj") and "/SelfTest" not in p]
        if csproj and not any(d.startswith(hf + "/") for d in dlls):
            fault("the C# project %s has no DLL under Assemblies/" % csproj[0], build)
    if dlls:
        import dll_source_stamp as DSS
        for d in dlls:
            stamp = d + ".srchash"
            if stamp not in sfiles:
                fault("%s has no .srchash beside it" % d, build)
                continue
            try:
                res = DSS.recompute_stamp(tree.cat(), tree.sha, stamp, tree.root)
            except (RuntimeError, OSError, subprocess.SubprocessError) as e:
                raise Blind("the .srchash of %s could not be read: %s" % (d, e))
            if res.status != "MATCH":
                fault("%s does not match its source (%s: %s)" % (d, res.status, "; ".join(res.detail[:3]) or "-"), build)

    # -- Defs and Patches parse
    for p in sfiles:
        if p.endswith(".xml") and re.search(r"/(Defs|Patches)/", p):
            b = tree.read(p)
            try:
                ET.fromstring(b or b"")
            except ET.ParseError as e:
                fault("%s does not parse: %s" % (p, e), "repair the XML of %s" % p)

    # -- the locked bars and the test table
    locked = _json(tree, "%s/version/locked_bars.json" % concept)
    tt = _json(tree, "%s/version/test_table.json" % concept)
    ids = list(locked.get("ids") or []) if isinstance(locked, dict) else []
    if not ids:
        fault("%s/version/locked_bars.json %s" % (concept, "names no bar" if isinstance(locked, dict) else
                                                  "is absent" if locked is ABSENT else "does not parse: %s" % locked),
              "lock the version's bars (`python3 src/RimMandrake/rimflow/maturation.py lock-bars %s`)" % mod)
    bars_tt = {}
    tests = {}
    if isinstance(tt, dict):
        for b in tt.get("bars") or []:
            if isinstance(b, dict) and b.get("id"):
                bars_tt[b["id"]] = b
        tests = tt.get("tests") or {}
        if isinstance(tests, list):
            tests = {t.get("id"): t for t in tests if isinstance(t, dict) and t.get("id")}
    else:
        fault("%s/version/test_table.json %s" % (concept, "is absent" if tt is ABSENT else "does not parse: %s" % tt),
              "remake the version's test table")
    if isinstance(tt, dict):
        for bid in ids:
            b = bars_tt.get(bid) or {}
            deciders = list(b.get("decides") or []) + list(b.get("offline_decides") or [])
            if not deciders:
                fault("bar %s has no deciding test in test_table.json" % bid,
                      "give bar %s a deciding check in version/test_table.json" % bid)
            for tid in deciders:
                t = tests.get(tid)
                if not isinstance(t, dict):
                    fault("bar %s: its deciding test %s has no row in test_table.json" % (bid, tid),
                          "add the row of %s to version/test_table.json" % tid)
                    continue
                if str(t.get("stage")) == "8":
                    continue      # his walk decides it: his eye is the instrument, no file is read
                f = t.get("file")
                if not f or not tree.exists(f):
                    fault("bar %s: the file %r of its test %s is absent" % (bid, f, tid),
                          "write the scene or check file of %s, or correct its row" % tid)
                if str(t.get("kind") or "").startswith("live"):
                    for cp in _CMD_PATH_RX.findall(str(t.get("command") or "")):
                        cp = cp.rstrip(".,;)")
                        if not tree.exists(cp):
                            fault("bar %s: the command of %s names %s, which is absent" % (bid, tid, cp),
                                  "write %s, or correct the command of %s" % (cp, tid))

    # -- the runtime surface
    rs = tree.text("%s/version/runtime_surface.md" % concept)
    if rs is not None:
        for name, at in surface_names(rs):
            if name not in words:
                fault("runtime_surface.md promises %s (%s); it is not in the mod's Source or Defs" % (name, at),
                      "build %s in the mod's Source or Defs, or correct runtime_surface.md through its generator" % name)

    # -- the build state page
    page = tree.text(page_path)
    if page is None:
        fault("%s is absent" % page_path,
              "a run that did not write the code reads plan.md and contracts.md against the mod's Source and Defs "
              "and writes %s, one row for each locked bar and each effect (form: %s), then commits it" % (page_path, FORM))
        return _result(tree, faults, notes, {})
    parsed = parse_page(page)
    notes += ["form: %s" % n for n in parsed["notes"]]
    if not parsed["table"]:
        fault("%s holds no table with the columns %s" % (page_path, ", ".join(NEED_COLS)),
              "write the table in the form of %s" % FORM)
        return _result(tree, faults, notes, {})
    for what, path in parsed["faults"]:
        fault("%s: %s" % (PAGE, what), path)
    rows = parsed["rows"]

    # A census is stale after a change to code, definitions or game patches.
    # A change only to the mod's offline test project (Source/SelfTest) changes no effect's built state: the census
    # stays fresh (six Ignition commits that only added offline cases stopped its blind look, 2026-12-07). A row that
    # names a test file that is gone is still a fault of the where check below.
    build_paths, tests_out = build_pathspecs(homes, tree)
    src_ch = tree.last_change(*(build_paths + tests_out)) if build_paths else None
    page_ch = tree.last_change(page_path)
    if src_ch and page_ch and not tree.is_ancestor(src_ch, page_ch):
        val = _sealed_judge_validation(tree, mod, page_ch, src_ch, build_paths + tests_out)
        if val:
            notes.append("judge-loop validation: %s covers %s..%s (%s on %s)" % (
                val["look_id"], page_ch[:10], src_ch[:10], val["kind"], str(val["commit"])[:10]))
        else:
            fault("%s (last changed in %s) is older than the change %s under %s (Source but its test projects, Defs "
                  "or Patches)" % (PAGE, page_ch[:10], src_ch[:10], ", ".join(h["folder"] for h in homes)),
                "a run that did not write the code reads the change since the page (`git diff %s %s -- %s`) "
                "against the rows, brings %s up to date and commits it" % (
                    page_ch[:10], src_ch[:10], " ".join(list(build_paths) + ["'%s'" % x for x in tests_out]), page_path))

    counts = {}
    for r in rows:
        counts[r["state"] or "?"] = counts.get(r["state"] or "?", 0) + 1
        if r["state"] == "not built":
            fault("row %s (%s) is not built" % (r["id"], (r["effect"] or r["source"])[:80]),
                  "build row %s, test first, and set its state; or move the effect to the next version through the "
                  "Designer" % r["id"])
        elif r["state"] == "partial" and not re.match(r"^\s*[:(]\s*\S", r["rest"] or ""):
            fault("row %s is partial and does not name what is missing" % r["id"],
                  "name what is missing after `partial:` in row %s" % r["id"])

    # each locked bar has a row
    names = {bid: _key((bars_tt.get(bid) or {}).get("name")) for bid in ids}
    for bid in ids:
        if not any(r["id"] in (bid, "bar_" + bid) or (names[bid] and _key(re.sub(r"^\s*bar\s+", "", r["source"]))
                                                       == names[bid] and _key(r["source"]).startswith("bar "))
                   for r in rows):
            fault("locked bar %s (%s) has no row" % (bid, (bars_tt.get(bid) or {}).get("name") or "-"),
                  "add a row for bar %s to %s (source `bar <bar name>`)" % (bid, page_path))

    # each contract has a row
    ctext = tree.text(concept + "/contracts.md")
    for c in contracts_of(ctext):
        if not any(_key(r["source"]) == _key("contract " + c) for r in rows):
            fault("contract %s of contracts.md has no row" % c,
                  "add a row with source `contract %s` to %s" % (c, page_path))

    # each where resolves
    def resolve(p):
        p = p[2:] if p.startswith("./") else p
        cands = [h["folder"] + "/Source/" + p for h in homes] + [h["folder"] + "/" + p for h in homes]
        for cand in cands + [p, concept + "/" + p, concept + "/version/" + p]:
            if cand in sfiles or tree.exists(cand):
                return cand
        hits = [f for f in sfiles if f.endswith("/" + p)]
        return hits[0] if len(hits) == 1 else None
    rm_asks = []     # (row id, RM_ word) not in the mod's own code: read in one search of src/
    for r in rows:
        if r["state"] in (None, "not built"):
            continue
        w = r["where"] or ""
        for m in _PATH_RX.finditer(w):
            p, syms = m.group(1), m.group(2)
            real = resolve(p)
            if real is None:
                fault("row %s: its where names %s, which resolves to no file" % (r["id"], p),
                      "correct the where of row %s to the file that does the effect, or build it" % r["id"])
                continue
            for s in (syms or "").split(","):
                for part in [x for x in s.strip().split(".") if x]:
                    fw = words_of(real)
                    if fw is None or part in fw:
                        continue
                    if part in words:
                        notes.append("row %s: %s is not in %s but is in the mod's Source or Defs (correct the where "
                                     "when the page is next written)" % (r["id"], part, real))
                    else:
                        near = sorted(x for x in fw if part.lower() in x.lower())[:4]
                        fault("row %s: %s is not a word in %s or anywhere in the mod's Source or Defs" % (
                            r["id"], part, real),
                            "correct the where of row %s to the symbol that does the effect%s, or build it" % (
                                r["id"], " (that file holds %s)" % ", ".join(near) if near else ""))
        rest = _PATH_RX.sub(" ", w)
        rm_asks += [(r["id"], tok) for tok in sorted(set(_RM_RX.findall(rest))) if tok not in words]
    found = tree.words_anywhere(t for _r, t in rm_asks)
    for rid, tok in rm_asks:
        if tok not in found:
            fault("row %s: %s is in no C# or XML file under src/" % (rid, tok),
                  "correct the where of row %s to a name that exists, or build it" % rid)
    return _result(tree, faults, notes, counts)


def _json(tree, path):
    """-> the parsed JSON of path at the commit; ABSENT when the file is not there; a BadJson when it does not parse."""
    t = tree.text(path)
    if t is None:
        return ABSENT
    try:
        return json.loads(t)
    except ValueError as e:
        return BadJson(str(e))


class BadJson(str):
    """A JSON file that is there and does not parse: the parser's message."""


ABSENT = BadJson("absent")


def _result(tree, faults, notes, counts):
    st = NOT_BUILT if faults else BUILT
    c = ", ".join("%s %d" % (k, v) for k, v in sorted(counts.items()))
    why = ("%d fault(s): %s" % (len(faults), "; ".join(w for w, _p in faults[:3]) + (" ..." if faults[3:] else ""))
           if faults else "built at %s%s" % (tree.sha[:10], " (rows: %s)" % c if c else ""))
    return {"state": st, "faults": faults, "notes": notes, "rev": tree.sha, "counts": counts, "why": why}


def path_to_pass(reading, mod):
    """-> one line: the first faults' paths to pass and the command that reads them all."""
    paths = []
    for _w, p in reading.get("faults") or []:
        if p not in paths:
            paths.append(p)
    head = "; ".join(paths[:3]) + ("; ..." if paths[3:] else "")
    return "%s%s(every fault: `python3 src/RimMandrake/rimflow/mod_built.py check %s`)" % (head, "; " if head else "", mod)


def summary(reading, mod):
    """-> one line for a door: the state and why."""
    return "mod-built %s %s: %s" % (reading.get("state"), mod, reading.get("why"))


# ------------------------------------------------------------------ the command line
def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    ck = sub.add_parser("check", help="BUILT (exit 0), NOT BUILT with each fault and its path to pass (1), COULD NOT "
                        "LOOK (2)")
    ck.add_argument("mod")
    ck.add_argument("--rev", default="HEAD", help="the commit to read (default HEAD)")
    ck.add_argument("--root", default=REPO, help=argparse.SUPPRESS)
    ck.add_argument("--json", action="store_true")
    rp = sub.add_parser("repair", help="write the form repairs into the working build_state.md")
    rp.add_argument("mod")
    rp.add_argument("--root", default=REPO, help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    if a.cmd == "repair":
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", a.mod):
            print("COULD NOT LOOK: %r is not a mod name" % a.mod)
            return 2
        p = os.path.join(a.root, "design", "concepts", a.mod, PAGE)
        try:
            with open(p, encoding="utf-8", newline="") as f:
                text = f.read()
        except OSError as e:
            print("COULD NOT LOOK: %s: %s" % (p, e))
            return 2
        new = repaired_text(text)
        if new is None:
            print("NOTHING TO REPAIR: %s holds no table with the columns %s" % (p, ", ".join(NEED_COLS)))
            return 0
        if new == text:
            print("NOTHING TO REPAIR: %s is in the form" % p)
            return 0
        try:
            with open(p + ".tmp", "w", encoding="utf-8", newline="") as f:
                f.write(new)
            os.replace(p + ".tmp", p)
        except OSError as e:
            print("COULD NOT LOOK: cannot write %s: %s" % (p, e))
            return 2
        for n in parse_page(text)["notes"]:
            print("REPAIRED form: %s" % n)
        print("WROTE %s (commit it)" % p)
        return 0
    r = read(a.root, a.mod, a.rev)
    if a.json:
        print(json.dumps({**r, "faults": [{"what": w, "path": p} for w, p in r["faults"]]}, indent=1))
    else:
        print("%s %s at %s: %s" % (r["state"], a.mod, (r.get("rev") or a.rev)[:12], r["why"] if r["state"] != NOT_BUILT
                                   else "%d fault(s)" % len(r["faults"])))
        for w, p in r["faults"]:
            print("FAULT %s | path to pass: %s" % (w, p))
        for n in r["notes"]:
            print("NOTE %s" % n)
        if r.get("counts"):
            print("rows: %s" % ", ".join("%s %d" % (k, v) for k, v in sorted(r["counts"].items())))
    return {BUILT: 0, NOT_BUILT: 1}.get(r["state"], 2)


if __name__ == "__main__":
    sys.exit(main())
