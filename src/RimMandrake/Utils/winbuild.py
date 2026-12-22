#!/usr/bin/env python3
"""Build a mod's C# from an ext4 clone by staging it on the Windows drive.

    python3 src/RimMandrake/Utils/winbuild.py <Mod | path/to/X.csproj> [-c Release] [--dry-run]

Plan: design/RimMandrake/git_workflow_plan_2026-10-01.md §2.3 ("dotnet.exe builds — rsync to a
Windows directory is the default route"). dotnet.exe is Windows-native: it cannot build from a
`\\\\wsl.localhost` path (dotnet/sdk#19169, NuGet/Home#13989, dotnet/msbuild#7001), so:

1. Resolve the csproj (a mod name finds the single shipping csproj under src/**/<Mod>/Source/).
2. Collect what it needs by RELATIVE path — its own dir, every `..\\` Include/HintPath/
   ProjectReference/OutputPath target (recursively through ProjectReferences), and
   src/Directory.Build.targets (the .srchash stamp) — and rsync them, keeping their repo-relative
   layout, into /mnt/d/ClaudeWork/rimmandrake/build/<Mod>/ (D:\\ClaudeWork\\rimmandrake\\build\\<Mod>\\). Layout matters:
   the stamp records the csproj path relative to src/, so the mirror must keep src/ as its root.
   bin/ and obj/ on the Windows side are left alone as a warm incremental cache.
3. Run dotnet.exe (see dotnet_exe(): $WINBUILD_DOTNET, per-user .dotnet, Program Files, PATH) build there.
4. Copy every DLL and .srchash the build wrote under an Assemblies/ dir back to the same path in
   the clone, and record the source sha in <build root>/<Mod>/BUILD_SOURCE.json.

Run from the /mnt/d tree it builds in place (that tree is already a Windows path).
Prints `BUILT <repo-relative dll> (source <sha>[+dirty])` per DLL; exits non-zero on failure.
"""
import sys as _rm_sys, pathlib as _rm_pl  # noqa: E401
_rm_sys.path.insert(0, str(_rm_pl.Path(__file__).resolve().parents[3] / "src" / "RimMandrake" / "Utils"))
from rmpaths import rm_path, rm_str, rm_win  # noqa: E402,F401  (data root: rmpaths.py)
import argparse
import contextlib
import datetime
import fcntl
import fnmatch
import glob
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
BUILD_ROOT = os.environ.get("WINBUILD_ROOT", rm_str("build"))
# flock files live on the LOCAL filesystem (flock on drvfs D: is not reliable) and are shared by every clone and seat
# of this user (not $TMPDIR, which is per seat)
LOCK_DIR = os.environ.get("WINBUILD_LOCK_DIR", os.path.expanduser("~/.cache/rm-winbuild/locks"))
# dotnet.exe discovery (no hardcoded Windows user): $WINBUILD_DOTNET, then any /mnt/c/Users/*/.dotnet (the user
# matching this Linux login first), then Program Files, then PATH. See dotnet_exe().
DOTNET_USER_GLOB = "/mnt/c/Users/*/.dotnet/dotnet.exe"
DOTNET_FIXED = ["/mnt/c/Program Files/dotnet/dotnet.exe"]
RSYNC_EXCLUDES = ["bin/", "obj/", "Textures/", "Sounds/", "*.png", "*.psd", "*.ogg", "*.wav"]
REBUILD_PENDING = ".winbuild-rebuild.json"
CONTENT_REBUILD_VERSION = 1
RSYNC_ENOMEM_WAIT_S = 15    # times the attempt number: 15, 30, 45 s for memory pressure to pass (rsync_retry_wait)
INTEROP_LAUNCH_FAILED = "UtilAcceptVsock"    # WSL could not start the Windows process: see run_interop
INTEROP_TRIES = 4           # a full fleet was measured failing 3 launches in a row, the 4th passing (lesson, 2026-11-03)
INTEROP_WAIT_S = 5          # times the attempt number: 5, 10, 15 s between launches
PATH_TAGS = {"Compile", "None", "Content", "EmbeddedResource", "ProjectReference", "Reference",
             "HintPath", "OutputPath", "BaseOutputPath", "Import"}


def dotnet_exe():
    """Find dotnet.exe. WINBUILD_DOTNET (a /mnt path) wins and, if set but wrong, fails loudly - no fallback."""
    forced = os.environ.get("WINBUILD_DOTNET", "").strip()
    if forced:
        if os.path.isfile(forced):
            return forced
        sys.exit("WINBUILD_DOTNET=%r is not a file" % forced)
    me = os.environ.get("USER", "").lower()
    users = sorted(glob.glob(DOTNET_USER_GLOB),
                   key=lambda p: (os.path.basename(os.path.dirname(os.path.dirname(p))).lower() != me, p))
    cands = users + list(DOTNET_FIXED)
    for c in cands:
        if os.path.isfile(c):
            return c
    import shutil
    w = shutil.which("dotnet.exe")
    if w:
        return w
    sys.exit("dotnet.exe not found; set WINBUILD_DOTNET=/mnt/c/.../dotnet.exe (looked at %s, PATH)" % ", ".join(
        [DOTNET_USER_GLOB] + list(DOTNET_FIXED)))


def on_windows_drive(path):
    return os.path.realpath(path).startswith("/mnt/")


def find_csproj(target):
    if target.endswith(".csproj"):
        p = os.path.abspath(target if os.path.isabs(target) else os.path.join(os.getcwd(), target))
        if not os.path.exists(p):
            p = os.path.join(ROOT, target)
        if not os.path.exists(p):
            sys.exit("no such csproj: %s" % target)
        return os.path.realpath(p)
    hits = [p for p in glob.glob(os.path.join(ROOT, "src", "**", target, "Source", "**", "*.csproj"),
                                 recursive=True)
            if "selftest" not in p.lower() and "/bin/" not in p and "/obj/" not in p]
    if not hits:
        sys.exit("no csproj under src/**/%s/Source/" % target)
    top = min(len(os.path.relpath(h, ROOT).split(os.sep)) for h in hits)
    hits = [h for h in hits if len(os.path.relpath(h, ROOT).split(os.sep)) == top]
    if len(hits) > 1:
        sys.exit("%s has %d csproj files; name one:\n  %s" % (
            target, len(hits), "\n  ".join(os.path.relpath(h, ROOT) for h in sorted(hits))))
    return os.path.realpath(hits[0])


def strip_ns(tag):
    return tag.split("}", 1)[-1]


def rel_values(csproj):
    """Every path-ish value in the csproj that starts with `..` (MSBuild props stripped)."""
    vals = []
    try:
        tree = ET.parse(csproj)
    except ET.ParseError as e:
        sys.exit("cannot parse %s: %s" % (csproj, e))
    for el in tree.iter():
        tag = strip_ns(el.tag)
        cands = []
        if tag in PATH_TAGS:
            cands += [el.get("Include"), el.get("Project"), el.get("Update")]
            if el.text and tag in ("HintPath", "OutputPath", "BaseOutputPath"):
                cands.append(el.text)
        # a PropertyGroup default like <XDll>$(MSBuildThisFileDirectory)..\\..\\Other\\Assemblies\\X.dll</XDll>
        # is a path the build needs too (7 csprojs, e.g. BlueDesert's EnvironmentalHazards reference)
        if el.text and "$(MSBuildThisFileDirectory)" in el.text and ".." in el.text:
            cands.append(el.text.strip().replace("$(MSBuildThisFileDirectory)", ""))
            tag = "Reference"
        for c in cands:
            if c and ".." in c and "$(" not in c.split("..")[0]:
                vals.append((tag, el.get("Include") or "", c.strip()))
    return vals


def needed_dirs(csproj, seen=None):
    """Directories (absolute) the build needs, following ProjectReferences recursively."""
    seen = seen if seen is not None else set()
    csproj = os.path.realpath(csproj)
    if csproj in seen:
        return set()
    seen.add(csproj)
    base = os.path.dirname(csproj)
    dirs = {base}
    for tag, include, raw in rel_values(csproj):
        for piece in raw.split(";"):
            piece = piece.strip().replace("\\", "/")
            if not piece or ".." not in piece:
                continue
            piece = re.sub(r"\$\([^)]*\)", "", piece)
            full = os.path.normpath(os.path.join(base, piece))
            # the deepest real directory at or above the referenced path (globs/files trimmed)
            d = full
            while d and (any(ch in os.path.basename(d) for ch in "*?") or not os.path.isdir(d)):
                d = os.path.dirname(d)
            if not d.startswith(ROOT):
                continue
            if tag in ("OutputPath", "BaseOutputPath"):
                continue                      # an output dir is created by the build
            if tag == "ProjectReference" and full.endswith(".csproj") and os.path.exists(full):
                dirs |= needed_dirs(full, seen)
            elif os.path.isfile(full):
                dirs.add(os.path.dirname(full))
            else:
                dirs.add(d)
    return dirs


def minimal(dirs):
    keep = []
    for d in sorted(dirs, key=len):
        if not any(d == k or d.startswith(k + os.sep) for k in keep):
            keep.append(d)
    return keep


def source_sha(paths):
    sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True,
                         text=True).stdout.strip()
    rel = [os.path.relpath(p, ROOT) for p in paths]
    dirty = subprocess.run(["git", "status", "--porcelain", "--", *rel], cwd=ROOT,
                           capture_output=True, text=True).stdout.strip()
    return sha, bool(dirty)


def run_dotnet(csproj_win, cwd, config, extra):
    # No MSBuild node, MSBuild server or compiler server outlives the build: one that lingered kept dotnet.exe alive
    # after "Build succeeded" until the timeout, so the copy-back never ran and the repo DLL stayed stale (exit 124).
    cmd = [dotnet_exe(), "build", csproj_win, "-c", config, "--nologo", "-v", "minimal", "-nodeReuse:false",
           "--disable-build-servers", *extra]
    print("+ dotnet.exe build %s -c %s" % (csproj_win, config), flush=True)
    return run_interop(cmd, cwd=cwd, timeout=900)


def run_interop(cmd, cwd=None, timeout=900):
    """Run a Windows exe from WSL -> its exit code. Under a loaded machine WSL's own launch can time out: rc 1 and only
    "UtilAcceptVsock: accept4 failed 110" on stderr, and the exe never ran (nightly of 2026-11-03,
    NIGHTLY_COP_FIX_RED_BXSKPY_FGXD), so that says nothing about a build or a test: it goes again. stdout stays
    inherited, so output still streams; stderr is held to be read, and reaches the caller's stderr after each try. A
    real failure carrying the same line just fails again, with its own exit code."""
    return _interop_tries(cmd, echo_stderr=True, cwd=cwd, timeout=timeout, stderr=subprocess.PIPE, text=True,
                          errors="replace").returncode


def run_interop_captured(cmd, **kwargs):
    """subprocess.run(cmd, **kwargs) for a Windows exe whose output the caller reads (a selftest's `dotnet run`), with
    run_interop's retry of a lost WSL launch -> the CompletedProcess of the last try. stderr is always captured (it
    carries the launch-failure line); the caller gets it on the result exactly as subprocess.run would give it, and
    the lost tries' stderr goes to this process's stderr (SELFTEST_RETRY_FIX_25_STILL_BARE)."""
    if not kwargs.get("capture_output") and "stderr" not in kwargs:
        kwargs["stderr"] = subprocess.PIPE
    return _interop_tries(cmd, echo_stderr=False, **kwargs)


def _interop_tries(cmd, echo_stderr, **kwargs):
    # 77 fuzz selftests pass cwd="/mnt/d/Luke/dev", Archmagi's tree; SteveDesktop has no such dir, so every one
    # crashed with FileNotFoundError before reaching a verdict (2026-11-11). The cwd only has to be a folder a Windows
    # exe can start in; the build stage root is one on every machine.
    cwd = kwargs.get("cwd")
    if cwd and not os.path.isdir(cwd):
        os.makedirs(BUILD_ROOT, exist_ok=True)
        kwargs["cwd"] = BUILD_ROOT
    for attempt in range(INTEROP_TRIES):
        r = subprocess.run(cmd, **kwargs)
        err = r.stderr or ""
        if isinstance(err, bytes):
            err = err.decode("utf-8", "replace")
        if echo_stderr:
            sys.stderr.write(err)
            sys.stderr.flush()
        if not r.returncode or INTEROP_LAUNCH_FAILED not in err or attempt == INTEROP_TRIES - 1:
            break
        if not echo_stderr:
            sys.stderr.write(err)
        wait = INTEROP_WAIT_S * (attempt + 1)
        print("WSL interop could not launch the exe; retry %d/%d in %d s" % (attempt + 1, INTEROP_TRIES - 1, wait),
              file=sys.stderr, flush=True)
        time.sleep(wait)
    return r


def built_outputs(tree, since):
    outs = []
    for dirpath, dirnames, files in os.walk(tree):
        dirnames[:] = [d for d in dirnames if d not in ("obj", ".git")]
        if "Assemblies" not in dirpath.split(os.sep):
            continue
        for f in files:
            if f.endswith(".dll") or f.endswith(".dll.srchash"):
                p = os.path.join(dirpath, f)
                if os.path.getmtime(p) >= since - 2:
                    outs.append(p)
    return sorted(outs)


def win(path):
    return subprocess.run(["wslpath", "-w", path], capture_output=True, text=True, timeout=30).stdout.strip()


STAGE_TIMEOUT_S = 3000      # hang guard only. 600 cut a live copy at 600.97 s under load, and FlowWorks' T_ROSTER read red


def rsync_stage(rels, stage, cwd, excl=()):
    """rsync repo-relative rels into stage, deciding "changed" by CONTENT (--checksum), not mtime+size.

    The old --modify-window=2 skipped a same-size edit made within 2 s of the previous copy (mutate-test-restore), so the
    stage kept stale source and MSBuild ran the stale binary. No -t: staged files carry their copy time, never the clone
    mtime. Rewritten files get mtime = now, but coarse drvfs times can still precede the previous compiler output:
    _stage_build_locked also requests Rebuild for content-changed compiler inputs, independently of their timestamps.
    Returns the CompletedProcess (stdout holds the itemize lines)."""
    r = subprocess.run(["rsync", "-rR", "-c", "-i", "--delete", "--no-perms", "--no-owner", "--no-group",
                        *excl, *rels, stage + "/"], cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       universal_newlines=True, timeout=STAGE_TIMEOUT_S)
    if r.stderr:
        sys.stderr.write(r.stderr)      # kept for rsync_retry_wait, still shown to the caller
    now = time.time()
    for line in r.stdout.splitlines():
        if line.startswith(">f") and len(line) > 12:
            p = os.path.join(stage, line[12:])
            try:
                os.utime(p, (now, now))
            except OSError:
                pass
    return r


def _changed_compile_inputs(csproj, lines):
    """Rsync content changes, including deletions; arbitrary declared compiler resources count too."""
    suffixes = {".cs", ".vb", ".fs", ".csproj", ".vbproj", ".fsproj", ".props", ".targets", ".dll",
                ".resx", ".resources", ".editorconfig", ".ruleset", ".snk", ".pfx", ".rsp"}
    tags = {"Compile", "EmbeddedResource", "AdditionalFiles", "Analyzer", "Reference", "HintPath", "Import",
            "ProjectReference", "ApplicationIcon", "ApplicationManifest", "AssemblyOriginatorKeyFile"}
    patterns, visited = [], set()

    def declarations(project):
        if project in visited or not os.path.isfile(project):
            return
        visited.add(project)
        base = os.path.dirname(project)
        for el in ET.parse(project).iter():
            tag = strip_ns(el.tag)
            if tag not in tags:
                continue
            values = [el.get("Include"), el.get("Update"), el.get("Project")]
            if el.text and tag in ("HintPath", "ApplicationIcon", "ApplicationManifest", "AssemblyOriginatorKeyFile"):
                values.append(el.text.strip())
            for raw in filter(None, values):
                for value in raw.split(";"):
                    value = value.replace("$(MSBuildThisFileDirectory)", base + os.sep).replace("\\", "/")
                    if "$(" in value:
                        continue
                    full = os.path.normpath(os.path.join(base, value))
                    pattern = os.path.relpath(full, ROOT).replace(os.sep, "/")
                    # MSBuild's recursive directory wildcard includes zero directories.
                    parts = re.split(r"(?<![^/])\*\*/", pattern)
                    translated = [fnmatch.translate(part).removesuffix(r"\Z").removesuffix(r"\z")
                                  for part in parts]
                    patterns.append(re.compile(r"(?:[^/]+/)*".join(translated)))
                    if tag in ("Import", "ProjectReference"):
                        declarations(full)

    declarations(csproj)
    changed = set()
    for line in lines:
        if len(line) <= 12 or not (line.startswith((">f", "cL", "*deleting"))):
            continue
        path = line[12:]
        if (os.path.splitext(path)[1].lower() in suffixes
                or os.path.basename(path).lower() in {"global.json", "nuget.config", "packages.lock.json"}
                or any(pattern.fullmatch(path) for pattern in patterns)):
            changed.add(path)
    return changed


def rsync_retry_wait(r, attempt):
    """Seconds to wait before staging again, or None if this result is final. The copy is idempotent, so both transient
    causes just go again: exit 24, a source file vanished mid-copy (another agent saved or renamed it; 2026-10-22), and
    exit 23 from a drvfs stage whose 9p readdir got ENOMEM under memory pressure (the nightly of 2026-11-03,
    NIGHTLY_COP_FIX_RED_CZZSPJ_OFFZ). Any other exit 23 (a denied path, say) is a real failure and is not retried."""
    if r.returncode == 24:
        return 2
    if r.returncode == 23 and "Cannot allocate memory" in (getattr(r, "stderr", "") or ""):
        return RSYNC_ENOMEM_WAIT_S * (attempt + 1)
    return None


@contextlib.contextmanager
def _flock(name, shared=False):
    """flock on LOCK_DIR/<name>.lock for the duration, exclusive unless `shared` (released by the kernel if the process
    dies)."""
    os.makedirs(LOCK_DIR, exist_ok=True)
    with open(os.path.join(LOCK_DIR, re.sub(r"[^A-Za-z0-9_.-]", "_", name) + ".lock"), "w") as f:
        fcntl.flock(f, fcntl.LOCK_SH if shared else fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def exclusive(stage_name):
    """Hold a staged build's output from build through run: stage_build locks only the compile, so two tests sharing a
    stage (TpsMathSelfTest: selftest_bridge_hooks plain, selftest_tps_record with a sampler seam) could run each
    other's DLL, or one being rewritten (nightly 2026-11-05: 'C# units: 0'). Wrap stage_build AND the run in this."""
    return _flock("run-" + stage_name)


def stage_dir(stage_name):
    """The stage folder on D: for a stage name (the same one stage_build builds in)."""
    return os.path.join(BUILD_ROOT, re.sub(r"[^A-Za-z0-9_.-]", "_", stage_name))


def _stage_key(stage):
    return "stage-%s-%s" % (os.path.basename(stage), hashlib.sha1(stage.encode()).hexdigest()[:10])


def stage_lock(stage_name):
    """The lock stage_build holds over one stage while it stages, compiles and copies back. A caller that wipes the
    stage's outputs (build.py --clean) takes it first, so the wipe never lands under a peer clone's compile
    (RIMMANDRAKE_MAKE_COMPANION_DEPLOY_ATOMIC_HELD x.B4). Never hold it around a stage_build call: flock is per open
    file, so the call would wait on its own caller."""
    return _flock(_stage_key(stage_dir(stage_name)))


def clone_outputs_lock():
    """The exclusive lock over THIS clone's copied-back outputs (the one a copy-back holds)."""
    return _flock(_clone_pairs_lock())


def _clone_pairs_lock():
    """The lock over THIS clone's dll/.srchash pairs. Only a clone's own copy-back writes them and only its own staging
    reads them, so the key is the clone: machine-wide, every build queued behind any tree's rsync of a large mod
    (>100 s of --checksum over drvfs), and ten tests timed out at 240 s holding 3 s of work
    (NIGHTLY_COP_FIX_RED_HMGHDI_RQAA)."""
    return "copy-back-%s" % hashlib.sha1(os.path.realpath(ROOT).encode()).hexdigest()[:10]


def _sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def _copy_back(outs, stage, record, staged_in=None):
    """Copy every staged output into the clone (each file atomically). A dll+.srchash pair whose every file is still
    byte-identical to what rsync staged IN (`staged_in`: stage path -> sha256) was an input this build did not change:
    it is listed but not written, so it cannot revert a newer copy a peer build put in the clone meanwhile (review
    night r2: rsync stamps staged files with the current mtime, so built_outputs cannot tell them from outputs)."""
    staged_in = staged_in or {}

    def unchanged(p):
        dll = p[:-len(".srchash")] if p.endswith(".srchash") else p
        pair = [q for q in (dll, dll + ".srchash") if q in outs]
        return all(q in staged_in and os.path.exists(q) and _sha256(q) == staged_in[q] for q in pair)

    def write_atomic(dst, data):
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        # Multiple stages can copy a shared DLL back concurrently; each caller holds the clone output lock.
        tmp = "%s.winbuild-tmp.%d" % (dst, os.getpid())
        with open(tmp, "wb") as output:
            output.write(data)
        os.replace(tmp, dst)

    for p in sorted(outs):
        rel = os.path.relpath(p, stage)
        dst = os.path.join(ROOT, rel)
        if unchanged(p):
            # Preserve the destination pair byte for byte (a peer's newer pair, or a committed CRLF stamp): a rewrite
            # of a pair this build did not change leaves a diff no run lands and strands the clone (pool alarm
            # 2026-12-15).
            record["outputs"].append(rel)
            continue
        with open(p, "rb") as source:
            data = source.read()
        if p.endswith(".dll.srchash"):
            data = data.replace(b"\r\n", b"\n")
            # A rebuild writes the stamp again: where only its line endings differ from the clone's, a write leaves a
            # diff no run lands (seat clone alarm 2026-12-22).
            if os.path.exists(dst):
                with open(dst, "rb") as current:
                    if current.read().replace(b"\r\n", b"\n") == data:
                        record["outputs"].append(rel)
                        continue
        write_atomic(dst, data)
        record["outputs"].append(rel)


def stage_build(csproj, config="Release", extra=(), extra_dirs=(), copy_back_dirs=(),
                stage_name=None, dry_run=False):
    """Stage csproj (+ what it references, + extra_dirs) on D:, build, copy outputs back.

    Returns (rc, record). Outputs copied back: every DLL/.srchash the build wrote under an
    Assemblies/ dir, plus every file the build wrote under copy_back_dirs (repo-relative).
    Callers that need a staged Windows path for a repo dir use staged_win(record, repo_dir).
    """
    csproj = os.path.realpath(csproj)
    rel_proj = os.path.relpath(csproj, ROOT)
    parts = rel_proj.split(os.sep)                       # src/<Tier>/<Mod>/Source/...
    mod = stage_name or (parts[2] if len(parts) > 3 else os.path.splitext(parts[-1])[0])
    stage = stage_dir(mod)
    dirs = minimal(needed_dirs(csproj) | {os.path.realpath(d) for d in extra_dirs})
    print("staging %s -> %s" % (rel_proj, win(stage) if os.path.isdir(BUILD_ROOT) else stage))
    for d in dirs:
        print("  %s/" % os.path.relpath(d, ROOT))
    record = {"csproj": rel_proj, "stage": stage, "outputs": []}
    if dry_run:
        return 0, record
    os.makedirs(stage, exist_ok=True)
    # review night: one build per stage at a time, rsync through copy-back (a second build's rsync --delete would land
    # under the first one's compile); the lock is keyed by the stage path so every clone sharing BUILD_ROOT queues
    with _flock(_stage_key(stage)):
        return _stage_build_locked(csproj, rel_proj, stage, dirs, record, config, extra, copy_back_dirs)


def _stage_build_locked(csproj, rel_proj, stage, dirs, record, config, extra, copy_back_dirs):
    started = time.time()
    rels = [os.path.relpath(d, ROOT) + "/" for d in dirs] + ["src/Directory.Build.targets", "src/Directory.Build.props"]
    excl = sum((["--exclude", e] for e in RSYNC_EXCLUDES + ["/" + REBUILD_PENDING]), [])
    pending_path = os.path.join(stage, REBUILD_PENDING)
    pending = set()
    if os.path.exists(pending_path):
        with open(pending_path) as f:
            pending.update(json.load(f))
    provenance = os.path.join(stage, "BUILD_SOURCE.json")
    if os.path.exists(provenance):
        with open(provenance) as f:
            previous = json.load(f)
        if previous.get("content_rebuild_version") != CONTENT_REBUILD_VERSION:
            pending.add("@legacy stage: compiler-content freshness not certified")
    elif os.path.exists(os.path.join(stage, rel_proj)):
        pending.add("@existing stage: no compiler-content provenance")
    stage_lines = []
    # close evidence (review Z F2/F7): the build reads the STAGE, so the tree it tested is the clone between these two
    # snapshots, scoped to what was staged; the DLLs copied back afterwards never make the record dirty
    record["ev_scope"] = rels
    record["ev_start"] = _ce_snapshot(rels)
    # -R keeps repo-relative layout; --delete prunes files removed from the clone (excludes kept).
    # A transient rsync exit is not a build verdict: rsync_retry_wait says which ones go again.
    # review night r3: staging reads the clone's dll/stamp pairs, so it holds the copy-back lock too (a peer build's
    # copy-back half done would stage its new stamp beside the old dll), shared: readers exclude a copy-back, not each
    # other. Lock order: stage, then copy-back. The wait is outside that lock.
    for attempt in range(4):
        with _flock(_clone_pairs_lock(), shared=True):
            r = rsync_stage(rels, stage, ROOT, excl)
        # A partial transfer can already have changed a source before it reports failure.
        # Keep that fact across retries and invocations until compilation and copy-back succeed.
        lines = (r.stdout or "").splitlines()
        stage_lines.extend(lines)
        pending.update(_changed_compile_inputs(csproj, lines))
        if pending:
            with open(pending_path + ".tmp", "w") as f:
                json.dump(sorted(pending), f)
            os.replace(pending_path + ".tmp", pending_path)
        wait = rsync_retry_wait(r, attempt) if attempt < 3 else None
        if wait is None:
            break
        print("rsync %d is transient; retry %d/3 in %d s" % (r.returncode, attempt + 1, wait), file=sys.stderr)
        time.sleep(wait)
    if r.returncode:
        print("rsync failed (%d)" % r.returncode, file=sys.stderr)
        record["staged"] = False                   # nothing was built: UNMEASURED, not FAIL (review Z F7)
        return r.returncode, record
    record["staged"] = True
    record["ev_end"] = _ce_snapshot(rels)
    # what rsync wrote into the stage's dll/stamp files: inputs, unless the build changes them (see _copy_back)
    staged_in = {}
    for line in stage_lines:
        if line.startswith(">f") and len(line) > 12 and line[12:].endswith((".dll", ".dll.srchash")):
            q = os.path.join(stage, line[12:])
            try:
                staged_in[q] = _sha256(q)
            except OSError:
                pass
    staged_proj = os.path.join(stage, rel_proj)
    sha, dirty = source_sha(dirs + [os.path.join(ROOT, "src", "Directory.Build.targets"), os.path.join(ROOT, "src", "Directory.Build.props")])
    record.update(source_sha=sha, dirty=dirty, clone=ROOT)
    record["rebuild_inputs"] = sorted(pending)
    record["content_rebuild_version"] = CONTENT_REBUILD_VERSION
    # No .git on the stage, so hand the SDK the sha it would otherwise read from git:
    # AssemblyInformationalVersion still ends "+<sha>" (bridgetools/build.py reads it back).
    rc = run_dotnet(win(staged_proj), os.path.dirname(staged_proj), config,
                    ["-p:SourceRevisionId=%s" % sha, *(["-t:Rebuild"] if pending else []), *extra])
    if rc:
        print("BUILD FAILED (%d) in %s" % (rc, win(staged_proj)), file=sys.stderr)
        return rc, record
    outs = built_outputs(stage, started)
    for d in copy_back_dirs:
        base = os.path.join(stage, d)
        for dirpath, _, files in os.walk(base):
            for f in files:
                p = os.path.join(dirpath, f)
                if os.path.getmtime(p) >= started - 2 and p not in outs:
                    outs.append(p)
    # A no-op incremental build rewrites the stamp but not the DLL: always carry the pair together.
    for p in list(outs):
        twin = p[:-len(".srchash")] if p.endswith(".srchash") else p + ".srchash"
        if os.path.exists(twin) and twin not in outs:
            outs.append(twin)
    for p in outs:
        if p.endswith(".srchash"):
            want = next((l.split(":", 1)[1].strip() for l in open(p) if l.startswith("# dll:")), None)
            got = hashlib.sha256(open(p[:-len(".srchash")], "rb").read()).hexdigest()
            if want and want != got:
                print("STAMP MISMATCH in stage: %s records dll %s, file is %s" % (p, want, got),
                      file=sys.stderr)
                return 3, record
    # review night: one copy-back at a time across ALL of this clone's stages, so two mods' builds of a shared dependency
    # can never leave one build's dll beside the other's .srchash (each file is atomic, the pair was not)
    with _flock(_clone_pairs_lock()):
        _copy_back(outs, stage, record, staged_in)
    record["built_utc"] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    with open(os.path.join(stage, "BUILD_SOURCE.json"), "w") as f:
        json.dump(record, f, indent=1)
    if os.path.exists(pending_path):
        os.unlink(pending_path)
    return 0, record


def staged_win(record, repo_path):
    """The Windows path of a repo path inside this build's stage."""
    return win(os.path.join(record["stage"], os.path.relpath(os.path.realpath(repo_path), ROOT)))


def _ce():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import close_evidence
    return close_evidence


def _ce_snapshot(scope=None):
    """close_evidence tree snapshot of ROOT (scoped to `scope` pathspecs); None when unavailable. Never raises."""
    try:
        return _ce().tree_state(ROOT, scope)
    except Exception as exc:  # noqa: BLE001
        print("!!! CLOSE-EVIDENCE snapshot failed (%s: %s)" % (type(exc).__name__, exc), file=sys.stderr)
        return None


def evidence_report(csproj, rc, config, rec=None, start=None):
    """One close-evidence line per build (CLOSE_EVIDENCE_BUILD_GATES_CAN_DECIDE): PASS on exit 0, FAIL on a build
    failure, UNMEASURED when staging failed and nothing was built. Staged builds are keyed by the tree between the
    snapshots taken around the rsync, scoped to the staged dirs (review Z F2/F7); in-place builds by `start` and the
    tree at the end. Never fails the build."""
    try:
        ce = _ce()
    except Exception as exc:  # noqa: BLE001
        print("!!! CLOSE-EVIDENCE unavailable (%s: %s); this build is not recorded" % (type(exc).__name__, exc),
              file=sys.stderr)
        return
    rec = rec or {}
    result = "UNMEASURED" if rec.get("staged") is False else ("PASS" if rc == 0 else "FAIL")
    scope = rec.get("ev_scope")
    # covers = what this build provably COMPILED (review AD F3): the csproj plus the .cs items its own .srchash stamp
    # (copied back from this build) lists with the clone's current hash -- never the staged folders, which would
    # credit every file under src/. No stamp (in-place build, SelfTest project) -> the csproj alone.
    covers = None
    try:
        import evidence_covers as EC
        rel = os.path.relpath(os.path.realpath(csproj), os.path.realpath(ROOT)).replace(os.sep, "/")
        stamps = [o for o in rec.get("outputs", []) if str(o).endswith(".srchash")]
        covers = sorted(EC.stamped_sources(ROOT, rel, stamps))
    except Exception as exc:  # noqa: BLE001 -- a coverage claim is optional; the build line is not
        print("!!! winbuild covers unavailable (%s: %s); recording the csproj only" % (type(exc).__name__, exc),
              file=sys.stderr)
    ce.record("winbuild", result, [csproj], clone=ROOT, start=rec.get("ev_start", start), end=rec.get("ev_end"),
              scope=scope, covers=[os.path.join(ROOT, c) for c in covers] if covers else [csproj],
              detail={"rc": rc, "configuration": config, "outputs": rec.get("outputs", []),
                      "staged_dirs_dirty": rec.get("dirty"), "source_sha": rec.get("source_sha")})


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("target", help="mod folder name (e.g. SleepingIce) or a csproj path")
    ap.add_argument("-c", "--configuration", default="Release")
    ap.add_argument("--dry-run", action="store_true", help="show what would be staged; build nothing")
    argv = list(sys.argv[1:] if argv is None else argv)
    extra = argv[argv.index("--") + 1:] if "--" in argv else []     # after --: to dotnet build
    a = ap.parse_args(argv[:argv.index("--")] if "--" in argv else argv)
    csproj = find_csproj(a.target)

    if on_windows_drive(ROOT):                                  # already a Windows path: in place
        if a.dry_run:
            print("in place: %s" % win(csproj))
            return 0
        # one in-place build per clone at a time: they share obj/, bin/ and Assemblies/ in this tree (review night r4)
        with _flock("inplace-%s" % hashlib.sha1(os.path.realpath(ROOT).encode()).hexdigest()[:10]):
            start = _ce_snapshot()
            rc = run_dotnet(win(csproj), os.path.dirname(csproj), a.configuration, extra)
        evidence_report(csproj, rc, a.configuration, start=start)
        return rc

    rc, rec = stage_build(csproj, a.configuration, extra, dry_run=a.dry_run)
    if not a.dry_run:
        evidence_report(csproj, rc, a.configuration, rec)
    if rc or a.dry_run:
        return rc
    if not rec["outputs"]:
        print("build succeeded but wrote no DLL under an Assemblies/ dir "
              "(an artifacts-only project?) — nothing copied back")
    for rel in rec["outputs"]:
        if rel.endswith(".dll"):
            print("BUILT %s (source %s%s)" % (rel, rec["source_sha"][:12],
                                              "+dirty" if rec["dirty"] else ""))
    try:  # telemetry `build` event (TELEMETRY_BUILD_EVERY_TICK_ACCOUNTED); never fails the build
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "telemetry"))
        from telemetry_emit import emit_change
        emit_change("build", os.path.basename(csproj), sha=rec["source_sha"][:12],
                    detail={"outputs": rec["outputs"], "dirty": rec["dirty"], "configuration": a.configuration})
    except Exception:  # noqa: BLE001
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
