#!/usr/bin/env python3
"""mutation_census.py: name the game-side C# files of a mod whose planted fault no offline test turns red.

Item RIMMANDRAKE_NAME_GAME_SIDE_FILES_NO_OFFLINE_TEST_CATCHES_TEN_FAULTS_GREEN; page and promises:
design/specs/2026-12-05-game-side-mutation-census/boundary.md (tests: selftest_mutation_census.py). The evidence:
10 faults planted in Ignition's Source/Game/*.cs left every offline test green, one of them the real smoke fault that
reached the owner's look (design/specs/2026-12-05-in-game-acceptance-grill/mutation.md). The census lists those files
on the Offline build card (`report_cards.py show <Mod>`). It refuses nothing.

    python3 src/RimMandrake/rimflow/mutation_census.py plan <Mod>                 the files, sites and commands; runs nothing
    python3 src/RimMandrake/rimflow/mutation_census.py run <Mod> [--write]        one plant a game-side file, read
            [--sites 3] [--faults <diff|dir>...] [--file <repo path>...]          by the mod's offline commands
            [--with <root>...] [--folder <mod folder>] [--keep] [--scratch <dir>]
    python3 src/RimMandrake/rimflow/mutation_census.py show <Mod>                 the card line of the record

Exit: 0 the census read every plant; 1 a plant could not be read or a plant was INVALID; 2 the census could not look
(no source folder, no test table, no offline command, a copy fault).
"""
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))

TIERS = ("RimMandrake", "RimStarWars", "RimUtinni")
GAME_USINGS = re.compile(r"^\s*using\s+(?:static\s+)?(Verse|RimWorld|UnityEngine|HarmonyLib)\b", re.M)
NOT_GAME_DIRS = {"selftest", "tests", "generated", "bin", "obj"}
MEDIA = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tga", ".dds", ".psd", ".wav", ".ogg", ".mp3", ".mp4")
RECORD = "mutation_census.json"
FLIPS = {"==": "!=", "!=": "==", "<=": ">", ">=": "<", "&&": "||", "||": "&&", "true": "false", "false": "true"}

# LIMITS (boundary.md §LIMITS): each names its danger and evidence there
BASELINE_GUARD_S = 3600      # a test that waits for ever; Ignition's whole suite took 99 s (SteveDesktop, 2026-12-05)
PLANT_GUARD_FLOOR_S = 600    # a flipped loop condition can loop for ever; floor of the 10x-baseline guard
PLANT_GUARD_TIMES = 10
GIT_GUARD_S = 300            # a git call on a stuck mount or held lock; a 4,000-file ls-files took 0.04 s (2026-12-05)
COPY_GUARD_S = 1800          # a stuck copy onto D:; Ignition's 4,199 files took 17 s (SteveDesktop, 2026-12-05)

RED, SURVIVED, INVALID, CNL = "RED", "SURVIVED", "INVALID", "COULD NOT LOOK"
GUARDED, UNGUARDED = "GUARDED", "UNGUARDED"


# ------------------------------------------------------------------ the files (pure on a folder)
def mod_folder(root, mod, folder=None):
    """-> the mod's repo folder (relative), or None. `folder` overrides."""
    if folder:
        return folder.rstrip("/") if os.path.isdir(os.path.join(root, folder)) else None
    for t in TIERS:
        rel = "src/%s/%s" % (t, mod)
        if os.path.isdir(os.path.join(root, rel, "Source")):
            return rel
    return None


def game_side_files(root, folder):
    """-> sorted repo paths of the .cs files under <folder>/Source that name the game (a `using Verse`, RimWorld,
    UnityEngine or HarmonyLib line), none under a SelfTest, Tests, Generated, bin or obj folder."""
    src = os.path.join(root, folder, "Source")
    out = []
    for d, dirs, files in os.walk(src):
        dirs[:] = sorted(x for x in dirs if x.lower() not in NOT_GAME_DIRS)
        for f in sorted(files):
            if not f.endswith(".cs"):
                continue
            p = os.path.join(d, f)
            try:
                with open(p, encoding="utf-8-sig", errors="replace") as fh:
                    text = fh.read()
            except OSError:
                continue
            if GAME_USINGS.search(text):
                out.append(os.path.relpath(p, root).replace(os.sep, "/"))
    return sorted(out)


# ------------------------------------------------------------------ the sites (pure)
def _skip_string(t, i):
    """t[i] starts a string or char literal (after any $ and @ prefix, which the caller passed). -> index after it."""
    n = len(t)
    j = i
    verbatim = False
    while j < n and t[j] in "$@":
        verbatim = verbatim or t[j] == "@"
        j += 1
    if t.startswith('"""', j):                       # raw string literal
        end = j + 3
        while end < n and t[end] == '"':
            end += 1
        delimiter = t[j:end]
        k = t.find(delimiter, end)
        return n if k < 0 else k + len(delimiter)
    interp = "$" in t[i:j]
    q = t[j]
    j += 1
    while j < n:
        c = t[j]
        if interp and c == "{":
            if j + 1 < n and t[j + 1] == "{":
                j += 2
                continue
            depth, j = 1, j + 1                       # an interpolation hole: code, with strings of its own
            while j < n and depth:
                d = t[j]
                if d in "\"'" or (d in "$@" and j + 1 < n and t[j + 1] in "\"$@"):
                    j = _skip_string(t, j)
                    continue
                depth += {"{": 1, "}": -1}.get(d, 0)
                j += 1
            continue
        if verbatim and c == '"':
            if j + 1 < n and t[j + 1] == '"':
                j += 2
                continue
            return j + 1
        if not verbatim and c == "\\":
            j += 2
            continue
        if c == q:
            return j + 1
        if not verbatim and c == "\n":               # an unclosed literal ends at the line
            return j
        j += 1
    return n


def sites(text):
    """-> [(offset, op)] of each flip in code: ==, !=, <=, >=, &&, ||, true, false. None in a comment, string, char,
    preprocessor line or `operator` declaration; never a part of <<=, >>= or =>."""
    out = []
    t, n, i = text, len(text), 0
    line_start = True
    prev_word = ""
    while i < n:
        c = t[i]
        if c == "\n":
            line_start = True
            i += 1
            continue
        if c in " \t\r":
            i += 1
            continue
        if line_start and c == "#":                  # preprocessor line
            k = t.find("\n", i)
            i = n if k < 0 else k
            continue
        line_start = False
        if t.startswith("//", i):
            k = t.find("\n", i)
            i = n if k < 0 else k
            continue
        if t.startswith("/*", i):
            k = t.find("*/", i + 2)
            i = n if k < 0 else k + 2
            continue
        if c in "$@" and i + 1 < n and (t[i + 1] == '"' or (t[i + 1] in "$@" and i + 2 < n and t[i + 2] == '"')):
            i = _skip_string(t, i)
            prev_word = ""
            continue
        if c in "\"'":
            i = _skip_string(t, i)
            prev_word = ""
            continue
        if c.isalpha() or c == "_":
            k = i
            while k < n and (t[k].isalnum() or t[k] == "_"):
                k += 1
            w = t[i:k]
            if w in ("true", "false") and (i == 0 or t[i - 1] != "@") and prev_word != "operator":
                out.append((i, w))
            prev_word = w
            i = k
            continue
        two = t[i:i + 2]
        if two in ("==", "!=", "<=", ">=", "&&", "||"):
            prev = t[i - 1] if i else ""
            nxt = t[i + 2] if i + 2 < n else ""
            longer = (two == "<=" and prev == "<") or (two == ">=" and prev == ">") or nxt == "=" or \
                (two in ("&&", "||") and nxt in "&|")
            if not longer and prev_word != "operator":
                out.append((i, two))
            prev_word = ""
            i += 2
            continue
        if c.isdigit():
            k = i
            while k < n and (t[k].isalnum() or t[k] in "._"):
                k += 1
            i = k
            prev_word = ""
            continue
        prev_word = ""
        # a run of operator characters that is not one of ours (=>, <<=, >>=, ===, ...): step over it whole
        if c in "=<>!&|":
            k = i
            while k < n and t[k] in "=<>!&|":
                k += 1
            if k - i > 2 or t[i:k] in ("=>",):
                i = k
                continue
        i += 1
    return out


def pick(found, k):
    """-> up to k of the sites, spread evenly over the file: index round((j + 0.5) * n / k)."""
    n = len(found)
    if n <= k:
        return list(found)
    idx = sorted({min(n - 1, int((j + 0.5) * n / k)) for j in range(k)})
    return [found[x] for x in idx]


def plant(text, k=3):
    """-> (planted text, [{"line", "op", "to"}]) with up to k spread sites flipped; text unchanged when it has none."""
    chosen = pick(sites(text), k)
    out = text
    for off, op in sorted(chosen, reverse=True):
        out = out[:off] + FLIPS[op] + out[off + len(op):]
    return out, [{"line": text.count("\n", 0, off) + 1, "op": op, "to": FLIPS[op]} for off, op in chosen]


# ------------------------------------------------------------------ the commands (pure)
def _rows(tt):
    tests = (tt or {}).get("tests") or {}
    if isinstance(tests, dict):
        return [r for r in tests.values() if isinstance(r, dict)]
    return [r for r in tests if isinstance(r, dict)]


def offline_commands(tt):
    """-> the distinct offline commands of the table, in table order: each row's `command`, or `python3 <file>` for a
    .py file with no command; `C --only X` dropped when C is in the list."""
    cmds = []
    for r in _rows(tt):
        if r.get("kind") != "offline":
            continue
        c = (r.get("command") or "").strip()
        if not c and isinstance(r.get("file"), str) and r["file"].endswith(".py"):
            c = "python3 " + r["file"]
        if c and c not in cmds:
            cmds.append(c)

    def whole(c):
        return re.sub(r"\s+--only(?:=|\s+)\S+", "", c).strip()
    return [c for c in cmds if whole(c) == c or whole(c) not in cmds]


def copy_roots(tt, folder, mod, extra=()):
    """-> sorted repo roots the copy holds: all of src (a test reads other mods, other tiers and src's build props by
    path: FlowWorks 2026-12-09, 26 of the first 77 baseline commands read rc 1 in a copy of the mod folder and Utils,
    3 of 26 in a copy of all of src), the mod's design folder, the folder of each path an offline row names in reads,
    file or command, and each extra root. The mod folder is under src. Media is linked, not copied (make_copy)."""
    roots = {folder, "src", "design/concepts/%s" % mod}
    for r in _rows(tt):
        if r.get("kind") != "offline":
            continue
        paths = [p for p in (r.get("reads") or []) if isinstance(p, str)]
        if isinstance(r.get("file"), str):
            paths.append(r["file"])
        for tok in shlex.split(r.get("command") or ""):
            if "/" in tok and not tok.startswith("-"):
                paths.append(tok)
        for p in paths:
            p = p.strip().rstrip("/")
            if not p or p.startswith("/") or ".." in p.split("/"):
                continue
            last = p.rsplit("/", 1)[-1]
            roots.add(p.rsplit("/", 1)[0] if ("." in last or "*" in last) and "/" in p else p)
    roots.update(x.rstrip("/") for x in extra)
    # a root inside another root is held by it
    out = sorted(r for r in roots if r)
    return [r for r in out if not any(r != o and r.startswith(o + "/") for o in out)]


# ------------------------------------------------------------------ the readings (pure)
FAIL_LINE = re.compile(r"^\s*((?:FAIL|ERROR)\b.*)$", re.M)


def fail_labels(output):
    """-> the set of FAIL labels: each line that starts with FAIL or ERROR, up to its first colon that ends a word (a
    colon inside `FAIL [game_smoke:room]` stays), with an `(rc=N)` dropped; a line whose part before that colon is
    the bare word (unittest's `FAIL: test_x (mod.Case)`) is kept whole."""
    out = set()
    for m in FAIL_LINE.finditer(output or ""):
        line = m.group(1).strip()
        head = re.split(r":(?=\s|$)", line, 1)[0].strip()
        head = re.sub(r"\s*\(rc=-?\d+\)", "", line if head in ("FAIL", "ERROR") else head)
        out.add(head)
    return out


def reads_red(base, run):
    """base, run: {"rc", "labels", "timed_out"}. -> True red, False not red, None blind (red baseline, no labels)."""
    if run.get("timed_out"):
        return True
    if base.get("rc") == 0:
        return run.get("rc") != 0
    if not base.get("labels"):
        return None
    return bool(set(run.get("labels") or ()) - set(base.get("labels") or ()))


def compile_error_on(output, files):
    """-> True when the output holds a C# compile error (`error CS`) on a line that names one of the planted files."""
    names = {os.path.basename(f) for f in files}
    for line in (output or "").splitlines():
        if "error CS" in line and any(nm in line for nm in names):
            return True
    return False


def file_verdicts(plants):
    """plants: [{"files": [...], "reading": RED|SURVIVED|INVALID|COULD NOT LOOK}]. -> {file: verdict}: UNGUARDED when
    every plant in it SURVIVED, GUARDED when one read RED, else COULD NOT LOOK or INVALID."""
    by = {}
    for p in plants:
        for f in p.get("files") or ():
            by.setdefault(f, []).append(p.get("reading"))
    out = {}
    for f, rs in by.items():
        if RED in rs:
            out[f] = GUARDED
        elif rs and all(r == SURVIVED for r in rs):
            out[f] = UNGUARDED
        elif INVALID in rs:
            out[f] = INVALID
        else:
            out[f] = CNL
    return out


# ------------------------------------------------------------------ the patches (pure)
def patch_files(diff_text):
    """-> the repo paths a unified diff writes (its `+++ b/<path>` lines)."""
    return sorted({m.group(1).strip() for m in re.finditer(r"^\+\+\+ b/(\S+)", diff_text or "", re.M)})


def fault_patches(paths):
    """-> [(id, diff path)] of each .diff given or in a given folder, sorted by id."""
    out = []
    for p in paths:
        if os.path.isdir(p):
            out += [(f[:-5], os.path.join(p, f)) for f in sorted(os.listdir(p)) if f.endswith(".diff")]
        elif p.endswith(".diff"):
            out.append((os.path.basename(p)[:-5], p))
    return sorted(out)


# ------------------------------------------------------------------ the copy and the runs (impure)
def _listed(root, roots, media=False):
    p = subprocess.run(["git", "-C", root, "ls-files", "-co", "--exclude-standard", "-z", "--"] + list(roots),
                       capture_output=True, timeout=GIT_GUARD_S)
    if p.returncode != 0:
        raise RuntimeError("git ls-files exited %s: %s" % (p.returncode, p.stderr.decode(errors="replace")))
    top = subprocess.run(["git", "-C", root, "ls-files", "-co", "--exclude-standard", "-z", "--", ":(glob)*"],
                         capture_output=True, timeout=GIT_GUARD_S)
    names = [x for x in (p.stdout + b"\0" + top.stdout).decode(errors="replace").split("\0") if x]
    return sorted({x for x in names if x.lower().endswith(MEDIA) is media and os.path.isfile(os.path.join(root, x))})


def make_copy(root, roots, dest):
    """Copy the listed files of the roots, and the files at the top of the repo, from the working tree into dest."""
    files = _listed(root, roots)
    os.makedirs(dest, exist_ok=True)
    lst = os.path.join(dest, ".census_files")
    with open(lst, "w", encoding="utf-8") as fh:
        fh.write("\n".join(files) + "\n")
    p = subprocess.run("tar -C %s -cf - -T %s | tar -C %s -xf -" % (shlex.quote(root), shlex.quote(lst),
                                                                    shlex.quote(dest)),
                       shell=True, capture_output=True, executable="/bin/bash", timeout=COPY_GUARD_S)
    if p.returncode != 0:
        raise RuntimeError("the copy failed: %s" % p.stderr.decode(errors="replace"))
    # media is never planted: a link to the working tree's file, so a test that reads a picture reads it (FlowWorks
    # 2026-12-09: selftest_hose_ports and the pipe-pole art test read rc 1 in a copy without PNGs)
    for x in _listed(root, roots, media=True):
        target = os.path.join(dest, x)
        if os.path.lexists(target):
            continue
        os.makedirs(os.path.dirname(target), exist_ok=True)
        os.symlink(os.path.join(os.path.realpath(root), x), target)
    return len(files)


def borrow_git(root, dest):
    """Make the copy a git repository at the clone's HEAD that reads the clone's objects (an alternates file) and
    writes nothing in the clone. FlowWorks 2026-12-10: selftest_tank_art_edges reads `git show <rev>:<png>` and
    selftest_weir_looks `git rev-parse --show-toplevel`; in a copy with no git both read rc 1, blind."""
    p = subprocess.run(["git", "-C", root, "rev-parse", "--path-format=absolute", "--git-common-dir"],
                       capture_output=True, text=True, timeout=GIT_GUARD_S)
    head = _head(root)
    if p.returncode != 0 or not head:
        raise RuntimeError("the clone's git dir or HEAD cannot be read: %s" % p.stderr.strip())
    env = dict(os.environ, GIT_CEILING_DIRECTORIES=os.path.dirname(dest))

    def git_in_copy(*args):
        r = subprocess.run(["git", "-C", dest] + list(args), capture_output=True, text=True, timeout=GIT_GUARD_S,
                           env=env)
        if r.returncode != 0:
            raise RuntimeError("git %s in the copy exited %s: %s" % (args[0], r.returncode, r.stderr.strip()))
    git_in_copy("init", "-q")
    with open(os.path.join(dest, ".git", "objects", "info", "alternates"), "w", encoding="utf-8") as fh:
        fh.write(os.path.join(p.stdout.strip(), "objects") + "\n")
    git_in_copy("update-ref", "HEAD", head)
    git_in_copy("read-tree", "HEAD")


def run_command(cmd, cwd, guard_s, env=None):
    """-> {"rc", "seconds", "labels", "timed_out", "tail", "output"} of one command in the copy."""
    argv = shlex.split(cmd)
    if argv and argv[0] in ("python3", "python"):
        argv[0] = sys.executable
    t0 = time.time()
    try:
        p = subprocess.run(argv, cwd=cwd, capture_output=True, text=True, timeout=guard_s, env=env,
                           errors="replace")
        out, rc, to = (p.stdout or "") + "\n" + (p.stderr or ""), p.returncode, False
    except subprocess.TimeoutExpired as e:
        out = ((e.stdout or b"").decode(errors="replace") if isinstance(e.stdout, bytes) else (e.stdout or "")) + \
              "\nKILLED by the hang guard after %d s" % guard_s
        rc, to = None, True
    except OSError as e:
        out, rc, to = "%s: %s" % (type(e).__name__, e), None, False
    lines = [x for x in out.strip().splitlines() if x.strip()]
    return {"rc": rc, "seconds": round(time.time() - t0, 1), "labels": sorted(fail_labels(out)), "timed_out": to,
            "tail": lines[-1] if lines else "(no output)", "output": out}


def read_plant(cmds, base, cwd, env, files, log=None):
    """Run the commands (cheapest baseline first) on a planted copy; stop at the first red.
    -> {"reading", "by", "labels", "seconds", "why"}."""
    order = sorted(cmds, key=lambda c: base[c]["seconds"])
    blind, spent = [], 0.0
    for c in order:
        if base[c]["rc"] is None:
            blind.append(c)
            continue
        guard = max(PLANT_GUARD_FLOOR_S, PLANT_GUARD_TIMES * base[c]["seconds"])
        r = run_command(c, cwd, guard, env)
        spent += r["seconds"]
        red = reads_red(base[c], r)
        if log:
            log("    %-6s %5.1fs %s" % ({True: "red", False: "green", None: "blind"}[red], r["seconds"], c))
        if red is None:
            blind.append(c)
            continue
        if red:
            if compile_error_on(r["output"], files):
                return {"reading": INVALID, "by": c, "labels": r["labels"], "seconds": round(spent, 1),
                        "why": "the plant did not compile: %s" % next(
                            (x for x in r["output"].splitlines() if "error CS" in x), "")}
            new = sorted(set(r["labels"]) - set(base[c]["labels"]))
            why = ("killed by the hang guard after %d s" % guard) if r["timed_out"] else \
                ("exit %s" % r["rc"] if base[c]["rc"] == 0 else "new FAIL labels")
            return {"reading": RED, "by": c, "labels": new or r["labels"], "seconds": round(spent, 1),
                    "why": "%s; last line: %s" % (why, r["tail"])}
    if blind:
        return {"reading": CNL, "by": None, "labels": [], "seconds": round(spent, 1),
                "why": "no command read red, and these were blind: %s" % "; ".join(blind)}
    return {"reading": SURVIVED, "by": None, "labels": [], "seconds": round(spent, 1),
            "why": "every offline command read as at the baseline"}


def census(root, mod, sites_k=3, faults=(), only_files=(), extra_roots=(), folder=None, keep=False, log=None,
           scratch=None):
    """Run the census. -> the record (dict). Raises nothing for a fault of the mod; a census that cannot look returns
    {"state": COULD NOT LOOK, "why"}. scratch: the folder the copy goes in (default the storage root's
    scratch/mutation_census). The copy's winbuild stage is its own `_winbuild` folder: in a /mnt/ tree winbuild builds in
    place (Archmagi 2026-12-10: a stock run took 8-12 s from a copy on D: and about 80 s from ext4, which rsyncs the
    stage onto D: each run)."""
    log = log or (lambda s: None)
    rel = mod_folder(root, mod, folder)
    if not rel:
        return {"state": CNL, "why": "no source folder for %s (src/<tier>/%s/Source; --folder names another)"
                % (mod, mod)}
    ttp = os.path.join(root, "design", "concepts", mod, "version", "test_table.json")
    try:
        with open(ttp, encoding="utf-8") as fh:
            tt = json.load(fh)
    except (OSError, ValueError) as e:
        return {"state": CNL, "why": "the test table cannot be read: %s: %s" % (type(e).__name__, e)}
    cmds = offline_commands(tt)
    if not cmds:
        return {"state": CNL, "why": "the test table has no offline command"}
    gfiles = game_side_files(root, rel)
    if only_files:
        gfiles = [f for f in gfiles if f in only_files]
    plants = []
    if faults:
        given = fault_patches(faults)
        if not given:
            return {"state": CNL, "why": "no .diff file in the given faults: %s" % ", ".join(faults)}
        for fid, path in given:
            try:
                with open(path, encoding="utf-8") as fh:
                    diff = fh.read()
            except OSError as e:
                return {"state": CNL, "why": "a fault patch cannot be read: %s" % e}
            plants.append({"id": fid, "patch": os.path.relpath(os.path.abspath(path), root).replace(os.sep, "/"),
                           "files": patch_files(diff), "diff": diff})
    else:
        for f in gfiles:
            with open(os.path.join(root, f), encoding="utf-8", errors="surrogateescape", newline="") as fh:
                text = fh.read()
            planted, where = plant(text, sites_k)
            plants.append({"id": os.path.basename(f), "files": [f], "sites": where, "planted": planted})
    roots = copy_roots(tt, rel, mod, extra_roots)
    if scratch is None:
        sys.path.insert(0, os.path.join(root, "src", "RimMandrake", "Utils"))
        import rmpaths
        scratch = str(rmpaths.rm_path("scratch", "mutation_census"))
    dest = os.path.join(scratch, "%s-%d-%d" % (mod, os.getpid(), int(time.time())))
    rec = {"mod": mod, "state": "READ", "folder": rel, "made_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
           "rev": _head(root), "dirty": _dirty(root, [rel, "design/concepts/%s/version/test_table.json" % mod]),
           "mode": "faults" if faults else "sites", "sites_per_file": None if faults else sites_k,
           "game_side_files": gfiles, "commands": cmds, "roots": roots}
    try:
        n = make_copy(root, roots, dest)
        borrow_git(root, dest)
        log("copied %d files of %d roots to %s (a git repository at %s)" % (n, len(roots), dest, rec["rev"]))
        env = dict(os.environ, WINBUILD_ROOT=os.path.join(dest, "_winbuild"), PYTHONDONTWRITEBYTECODE="1",
                   GIT_CEILING_DIRECTORIES=os.path.dirname(dest))
        os.makedirs(env["WINBUILD_ROOT"], exist_ok=True)
        base = {}
        for c in cmds:
            r = run_command(c, dest, BASELINE_GUARD_S, env)
            if r["timed_out"]:
                r["rc"] = None
            base[c] = r
            log("baseline rc=%s %5.1fs labels=%d %s" % (r["rc"], r["seconds"], len(r["labels"]), c))
        rec["baseline"] = {c: {k: v for k, v in r.items() if k != "output"} for c, r in base.items()}
        # a blind command turns every plant that no other command reads red into COULD NOT LOOK, so no file could read
        # UNGUARDED: stop here, not after days of plants (FlowWorks 2026-12-10: 7 of 145 blind, 1.5 h on plant 1)
        blind = [c for c, r in base.items() if r["rc"] is None or (r["rc"] != 0 and not r["labels"])]
        if blind:
            rec.update(state=CNL, why="blind at the baseline (red with no FAIL label, or no exit), so no plant could "
                                      "read SURVIVED: %s" % "; ".join("%s (rc %s: %s)" % (c, base[c]["rc"],
                                                                                       base[c]["tail"]) for c in blind))
            plants = []
        for p in plants:
            log("plant %s (%s)" % (p["id"], ", ".join(p["files"])))
            pristine = {}
            try:
                for f in p["files"]:
                    with open(os.path.join(dest, f), "rb") as fh:
                        pristine[f] = fh.read()
            except OSError as e:
                p.update(reading=CNL, why="a planted file is not in the copy (%s); --with adds its root" % e,
                         by=None, labels=[], seconds=0)
                continue
            try:
                if "diff" in p:
                    ap = subprocess.run(["git", "apply", "-"], cwd=dest, input=p["diff"].encode(),
                                        capture_output=True, timeout=GIT_GUARD_S,
                                        env=dict(os.environ, GIT_CEILING_DIRECTORIES=os.path.dirname(dest)))
                    if ap.returncode != 0:
                        p.update(reading=CNL, why="the patch does not apply: %s"
                                 % ap.stderr.decode(errors="replace").strip(), by=None, labels=[], seconds=0)
                        continue
                elif not p["sites"]:
                    p.update(reading=CNL, why="the file has no site to flip", by=None, labels=[], seconds=0)
                    continue
                else:
                    with open(os.path.join(dest, p["files"][0]), "w", encoding="utf-8", errors="surrogateescape",
                              newline="") as fh:
                        fh.write(p["planted"])
                p.update(read_plant(cmds, base, dest, env, p["files"], log))
                log("  -> %s %s" % (p["reading"], p.get("why", "")))
            finally:
                for f, b in pristine.items():
                    with open(os.path.join(dest, f), "wb") as fh:
                        fh.write(b)
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as e:
        rec.update(state=CNL, why="%s: %s" % (type(e).__name__, e))
    finally:
        if not keep:
            shutil.rmtree(dest, ignore_errors=True)
    for p in plants:
        p.pop("planted", None)
        p.pop("diff", None)
    rec["plants"] = plants
    if rec["state"] == CNL:
        return rec
    verd = file_verdicts(plants)
    rec["files"] = verd
    rec["unguarded"] = sorted(f for f, v in verd.items() if v == UNGUARDED)
    rec["counts"] = {v: sum(1 for x in verd.values() if x == v) for v in (GUARDED, UNGUARDED, CNL, INVALID)}
    return rec


def _head(root):
    """-> the clone's HEAD sha, or None when it cannot be read."""
    try:
        p = subprocess.run(["git", "-C", root, "rev-parse", "HEAD"], capture_output=True, text=True,
                           timeout=GIT_GUARD_S)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return p.stdout.strip() if p.returncode == 0 else None


def _dirty(root, paths):
    """-> True when the working tree differs from HEAD under the paths, False when not, None when it cannot be read."""
    try:
        # --no-optional-locks: a plain status rewrites the clone's index (seen 2026-12-10), and the clone is shared
        p = subprocess.run(["git", "--no-optional-locks", "-C", root, "status", "--porcelain", "--"] + paths,
                           capture_output=True, text=True, timeout=GIT_GUARD_S)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return None if p.returncode != 0 else bool(p.stdout.strip())


# ------------------------------------------------------------------ the record and the card line
def record_path(root, mod):
    return os.path.join(root, "design", "concepts", mod, "version", RECORD)


def write_record(root, mod, rec):
    p = record_path(root, mod)
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(rec, fh, indent=1, sort_keys=True)
        fh.write("\n")
    return p


def changed_since(root, rev, paths):
    """-> True when a commit after rev touches the paths, False when none does, None when it cannot be read."""
    if not rev:
        return None
    try:
        p = subprocess.run(["git", "-C", root, "log", "--format=%H", "%s..HEAD" % rev, "--"] + paths,
                           capture_output=True, text=True, timeout=GIT_GUARD_S)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if p.returncode != 0:
        return None
    return bool(p.stdout.strip())


def card_line(root, mod):
    """-> the one `game-side census:` line of the Offline build card. Never raises."""
    try:
        with open(record_path(root, mod), encoding="utf-8") as fh:
            rec = json.load(fh)
    except FileNotFoundError:
        return ("game-side census: none recorded; run `python3 src/RimMandrake/rimflow/mutation_census.py run %s "
                "--write` (it lists, it refuses nothing)" % mod)
    except (OSError, ValueError) as e:
        return "game-side census: COULD NOT LOOK (%s: %s)" % (type(e).__name__, e)
    if rec.get("state") != "READ":
        return "game-side census: COULD NOT LOOK at %s (%s)" % ((rec.get("rev") or "?")[:12], rec.get("why"))
    c = rec.get("counts") or {}
    named = rec.get("unguarded") or []
    since = changed_since(root, rec.get("rev"), [rec.get("folder") or "src",
                                                 "design/concepts/%s/version/test_table.json" % mod])
    tail = {True: "; the mod's Source or test table changed since", False: "",
            None: "; whether the mod changed since cannot be read"}[since]
    nm = ", ".join(f.rsplit("/", 1)[-1] for f in named) if named else "none"
    return ("game-side census at %s (%s): %d of %d game-side files: no offline test turns a planted fault red: %s; "
            "%d guarded, %d could not look, %d invalid%s" % (
                (rec.get("rev") or "?")[:12], (rec.get("made_at") or "?")[:10], len(named), len(rec.get("files") or {}),
                nm, c.get(GUARDED, 0), c.get(CNL, 0), c.get(INVALID, 0), tail))


# ------------------------------------------------------------------ the command line
def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("plan", "run"):
        s = sub.add_parser(name)
        s.add_argument("mod")
        s.add_argument("--sites", type=int, default=3, help="flips planted in each game-side file (default 3)")
        s.add_argument("--faults", action="append", default=[], help="a .diff, or a folder of them: each one plant")
        s.add_argument("--file", action="append", default=[], help="census only this game-side file (repo path)")
        s.add_argument("--with", dest="extra", action="append", default=[], help="one more repo root to copy")
        s.add_argument("--folder", help="the mod's repo folder, when not src/<tier>/<Mod>")
        if name == "run":
            s.add_argument("--write", action="store_true", help="write design/concepts/<Mod>/version/" + RECORD)
            s.add_argument("--keep", action="store_true", help="keep the scratch copy")
            s.add_argument("--scratch", help="the folder the copy goes in (default: the storage root's "
                                             "scratch/mutation_census)")
    sh = sub.add_parser("show")
    sh.add_argument("mod")
    a = ap.parse_args(argv)
    if a.cmd == "show":
        line = card_line(REPO, a.mod)
        print(line)
        return 2 if "COULD NOT LOOK" in line else 0
    if a.cmd == "plan":
        rel = mod_folder(REPO, a.mod, a.folder)
        if not rel:
            print("COULD NOT LOOK: no source folder for %s" % a.mod)
            return 2
        with open(os.path.join(REPO, "design", "concepts", a.mod, "version", "test_table.json"),
                  encoding="utf-8") as fh:
            tt = json.load(fh)
        for c in offline_commands(tt):
            print("command: %s" % c)
        print("roots: %s" % ", ".join(copy_roots(tt, rel, a.mod, a.extra)))
        for f in game_side_files(REPO, rel):
            if a.file and f not in a.file:
                continue
            with open(os.path.join(REPO, f), encoding="utf-8", errors="surrogateescape", newline="") as fh:
                _t, where = plant(fh.read(), a.sites)
            print("%s: %s" % (f, ", ".join("%s->%s at %d" % (w["op"], w["to"], w["line"]) for w in where) or
                              "no site"))
        return 0
    # a stop (`systemctl stop` sends SIGTERM) runs census's cleanup: five copies of killed runs, 700 MB each, sat on
    # Archmagi's D: (2026-12-10)
    signal.signal(signal.SIGTERM, lambda signum, _frame: sys.exit(128 + signum))
    rec = census(REPO, a.mod, a.sites, a.faults, a.file, a.extra, a.folder, a.keep,
                 log=lambda s: print(s, flush=True), scratch=a.scratch)
    if rec.get("state") != "READ":
        print("COULD NOT LOOK: %s" % rec.get("why"))
        return 2
    for p in rec["plants"]:
        print("%-14s %-15s %s  %s" % (p["id"], p.get("reading"), ", ".join(p["files"]), p.get("why") or ""))
    print("UNGUARDED (no offline test turns a planted fault red): %s" % (", ".join(rec["unguarded"]) or "none"))
    print("counts: %s" % json.dumps(rec["counts"], sort_keys=True))
    if a.write:
        print("wrote %s" % write_record(REPO, a.mod, rec))
        print(card_line(REPO, a.mod))
    return 1 if rec["counts"].get(CNL) or rec["counts"].get(INVALID) else 0


if __name__ == "__main__":
    sys.exit(main())
