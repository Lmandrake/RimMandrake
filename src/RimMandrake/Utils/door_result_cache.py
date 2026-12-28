#!/usr/bin/env python3
"""Complete-input-key test result cache for isolated whole-tree publish checks.

Item RIMMANDRAKE_KEY_TEST_RESULTS_BY_COMPLETE_INPUTS_NOT_BYTES_ALONE
(plan design/specs/2026-12-03-publish-gate-cost/03-merged.md B2; 02-gpt.md B2).
Page: design/specs/2026-12-09-complete-input-key-reuse/boundary.md.

Reuses a green whole-tree check result ONLY when a complete input key matches:
  - file bytes, permissions/executable bits, and symlink targets
  - probed missing files and failed opens (absent paths)
  - directory listings (names and entry kinds) and import-search directories
  - CLI arguments, read environment variables (or full env when walked), interpreter, platform
  - cache format, runner, and tracer versions
  - surviving output artifacts (captured and verified/restored; never reused without them)

Coordinates concurrent publishes asking the same key with a per-key execution lease (`flock` + atomic
lease state): two askers share one run, and if the executing worker dies mid-run the kernel releases
the lock without a committed green record, so the key reads a miss (never green).

Defaults to shadow mode (`RM_DOOR_CACHE_MODE=shadow`): would-be hits still execute the check and
compare verdict, newly observed dependencies, and artifacts against the stored record, evicting on
any disagreement. Active reuse requires `RM_DOOR_CACHE_MODE=enforce`.
"""
import collections
import fcntl
import hashlib
import json
import os
import platform as _platform
import re
import shutil
import stat as _stat
import sys
import tempfile
import threading
import time
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import selftest_env  # noqa: E402

HOOK_DIR = os.path.join(HERE, "door_reads_hook")
TRACER_PATH = os.path.join(HOOK_DIR, "door_cache_tracer.py")
SITECUSTOMIZE_PATH = os.path.join(HOOK_DIR, "sitecustomize.py")
SELFTEST_ENV_PATH = os.path.join(HERE, "selftest_env.py")

FORMAT_VERSION = 1
CACHE_MODE_ENV = "RM_DOOR_CACHE_MODE"
CACHE_DIR_ENV = "RM_DOOR_CACHE_DIR"
TRACE_ENV = "RM_DOOR_CACHE_TRACE"
VALID_MODES = frozenset(("shadow", "enforce", "off"))

MAX_RECORDS_PER_BUCKET = 8
MAX_ARTIFACT_BYTES = 16 * 1024 * 1024
MAX_CACHE_ENTRIES = 500
# budget: danger=polling slower wastes wall time on shared lease hits and polling tighter burns CPU; ends no work: poll interval while waiting for a sibling process holding the same per-key execution lease
LEASE_POLL_S = 0.05

ENV_PER_RUN = frozenset((
    "TMPDIR", "TMP", "TEMP", TRACE_ENV, CACHE_MODE_ENV, CACHE_DIR_ENV,
    "RM_DOOR_READS", "RM_DOOR_READS_ROOT", "RM_TEST_LIVE_SETTINGS_REPORT",
    "RM_PUBLISH_CHECK_SLOT_HELD", "RM_SELFTEST_CACHE_DIR",
    "RM_SELFTEST_NESTED",
    "PWD", "OLDPWD", "SHLVL", "_", "LS_COLORS", "CLAUDE_CODE_SSE_PORT",
    *selftest_env.STORE_VARS,
))
ENV_ALWAYS = (
    "PATH", "HOME", "USER", "LANG", "LC_ALL", "LC_CTYPE", "LC_COLLATE", "TZ",
    "PYTHONHASHSEED", "PYTHONUTF8", "PYTHONDONTWRITEBYTECODE", "PYTHONWARNINGS",
    "PYTHONOPTIMIZE", "PYTHONPATH", "PYTHONHOME", "LD_LIBRARY_PATH",
    "RM_DOOR_NO_LIVE_READS", "RM_UNDER_SELFTEST",
)
ENV_WHOLE = "*"
ENV_NOISE_PREFIXES = ("CLAUDE", "CODEX", "RM_SELFTEST")

DEV_OK = (
    "/dev/null", "/dev/urandom", "/dev/random", "/dev/zero", "/dev/tty",
    "/dev/full", "/dev/stdin", "/dev/stdout", "/dev/stderr", "/dev/pts/",
    "/dev/fd/", "/dev/shm/", "/dev/ptmx",
)
PROC_OK = (
    "/proc/self/", "/proc/thread-self/", "/proc/filesystems",
    "/proc/sys/kernel/random/", "/proc/sys/crypto/fips_enabled", "/proc/sys/vm/overcommit",
)
EXTERNAL = ("/mnt/", "/media/", "/net/")
PACKAGES = "/var/lib/dpkg/status"
PYC_RX = re.compile(r"^(.*)/__pycache__/([^/]+?)\.[^/.]+(\.opt-\d+)?\.pyc$")

CacheOutcome = collections.namedtuple(
    "CacheOutcome", "rc output elapsed_s status reason trace_refused"
)

_PROC_LOCKS_GUARD = threading.Lock()
_PROC_LOCKS = {}


def _proc_lock(lkey):
    with _PROC_LOCKS_GUARD:
        lk = _PROC_LOCKS.get(lkey)
        if lk is None:
            lk = threading.Lock()
            _PROC_LOCKS[lkey] = lk
        return lk


def cache_mode(env=None):
    """-> 'shadow' (default), 'enforce', or 'off'."""
    src = os.environ if env is None else env
    raw = src.get(CACHE_MODE_ENV, "shadow").strip().lower()
    return raw if raw in VALID_MODES else "shadow"


def cache_dir(rm_root, env=None):
    """-> directory for the door result cache store."""
    src = os.environ if env is None else env
    override = src.get(CACHE_DIR_ENV, "").strip()
    if override:
        return override
    return os.path.join(rm_root, "door-result-cache")


def _sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def runner_version():
    """Content version of the cache format, runner, and tracer files."""
    h = hashlib.sha256(f"fmt:{FORMAT_VERSION}|".encode("utf-8"))
    for p in (os.path.abspath(__file__), TRACER_PATH, SITECUSTOMIZE_PATH, SELFTEST_ENV_PATH):
        with open(p, "rb") as fh:
            h.update(fh.read())
    return h.hexdigest()


def platform_fingerprint():
    return {
        "sys_platform": sys.platform,
        "machine": _platform.machine(),
        "system": _platform.system(),
    }


def interpreter_fingerprint(executable=None, version=None):
    """Complete interpreter descriptor: executable path, binary stat, Python version, OS packages stat."""
    exe = executable if executable is not None else sys.executable
    ver = version if version is not None else sys.version
    try:
        real_exe = os.path.realpath(exe)
    except OSError:
        real_exe = exe
    try:
        st = os.stat(real_exe)
        exe_stat = f"{st.st_size}:{st.st_mtime_ns}:{_stat.S_IMODE(st.st_mode):o}"
    except OSError:
        exe_stat = "missing"
    try:
        pst = os.stat(PACKAGES)
        pkg_stat = f"{pst.st_size}:{pst.st_mtime_ns}"
    except OSError:
        pkg_stat = "none"
    return {
        "executable": exe,
        "real_executable": real_exe,
        "exe_stat": exe_stat,
        "version": ver,
        "packages": pkg_stat,
    }


def _readlink_text(path):
    if not os.path.islink(path):
        return ""
    try:
        return os.readlink(path)
    except OSError as exc:
        return "unreadable:" + type(exc).__name__


def file_fingerprint(path):
    """Complete file fingerprint: bytes SHA-256, permission/exec mode bits, and symlink target."""
    link = _readlink_text(path)
    try:
        st = os.stat(path)
    except FileNotFoundError:
        return {"kind": "absent", "link": link}
    except OSError as exc:
        return {"kind": "unreadable", "err": type(exc).__name__, "link": link}
    mode = f"{_stat.S_IMODE(st.st_mode):o}"
    if _stat.S_ISREG(st.st_mode):
        try:
            digest = _sha256_file(path)
        except OSError as exc:
            return {"kind": "unreadable", "err": type(exc).__name__, "link": link}
        return {"kind": "file", "sha256": digest, "mode": mode, "link": link}
    if _stat.S_ISDIR(st.st_mode):
        return {"kind": "dir", "mode": mode, "link": link}
    return {"kind": "special", "ifmt": oct(_stat.S_IFMT(st.st_mode)), "mode": mode, "link": link}


def probe_fingerprint(path):
    """Complete stat/access probe fingerprint: existence, type, size, permission/exec mode, symlink target."""
    link = _readlink_text(path)
    try:
        st = os.stat(path)
    except FileNotFoundError:
        return {"kind": "absent", "link": link}
    except OSError as exc:
        return {"kind": "unreadable", "err": type(exc).__name__, "link": link}
    mode = f"{_stat.S_IMODE(st.st_mode):o}"
    if _stat.S_ISDIR(st.st_mode):
        return {"kind": "dir", "mode": mode, "link": link}
    if _stat.S_ISREG(st.st_mode):
        return {"kind": "file", "size": st.st_size, "mode": mode, "link": link}
    return {
        "kind": "special",
        "ifmt": oct(_stat.S_IFMT(st.st_mode)),
        "size": st.st_size,
        "mode": mode,
        "link": link,
    }


def _entry_kind(entry):
    try:
        if entry.is_symlink():
            if entry.is_dir():
                return "@/"
            if entry.is_file():
                return "@"
            if os.path.exists(entry.path):
                return "@|"
            return "@?"
        if entry.is_dir(follow_symlinks=False):
            return "/"
        if entry.is_file(follow_symlinks=False):
            return ""
        st = entry.stat(follow_symlinks=False)
        return "|" + oct(_stat.S_IFMT(st.st_mode))
    except OSError:
        return "?"


def listing_fingerprint(path, names_filter=None):
    """Complete directory listing fingerprint: sorted entry names and entry kinds."""
    try:
        with os.scandir(path) as it:
            entries = sorted(it, key=lambda e: e.name)
        if names_filter is not None:
            entries = [e for e in entries if e.name.split(".")[0] in names_filter]
        rows = [e.name + "\x1f" + _entry_kind(e) for e in entries]
    except FileNotFoundError:
        return {"kind": "absent"}
    except OSError as exc:
        return {"kind": "unreadable", "err": type(exc).__name__}
    digest = _sha256_bytes("\0".join(rows).encode("utf-8", "surrogateescape"))
    return {"kind": "dir", "sha256": digest, "count": len(rows)}


def _clean_env_val(env, name):
    val = env.get(name)
    if val is None:
        return None
    if name == "PYTHONPATH":
        parts = [p for p in val.split(os.pathsep) if p and os.path.realpath(p) != os.path.realpath(HOOK_DIR)]
        val = os.pathsep.join(parts)
    return _sha256_bytes(val.encode("utf-8", "surrogateescape"))


def _env_whole_hash(env):
    rows = []
    for k in sorted(env):
        if k in ENV_PER_RUN or k == "PYTHONPATH" or k.startswith(ENV_NOISE_PREFIXES):
            continue
        rows.append(f"{k}={env[k]}")
    return _sha256_bytes("\0".join(rows).encode("utf-8", "surrogateescape"))


def env_snapshot(env, names, *, env_whole=False):
    out = {}
    all_names = sorted((set(names) | set(ENV_ALWAYS)) - ENV_PER_RUN)
    for n in all_names:
        out[n] = _clean_env_val(env, n)
    if env_whole:
        out[ENV_WHOLE] = _env_whole_hash(env)
    return out


def _under(path, roots):
    for r in roots:
        if not r:
            continue
        if path == r or path.startswith(r.rstrip(os.sep) + os.sep):
            return True
    return False


def _source_of(path):
    m = PYC_RX.fullmatch(path)
    if m:
        return f"{m.group(1)}/{m.group(2)}.py"
    return path


def _key_path(path, repo):
    if path == repo:
        return "."
    prefix = repo.rstrip(os.sep) + os.sep
    if path.startswith(prefix):
        return path[len(prefix):]
    return path


def _abs_path(key, repo):
    if key == ".":
        return repo
    if os.path.isabs(key):
        return key
    return os.path.join(repo, key)


def _atomic_write_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.tmp.{os.getpid()}.{threading.get_ident()}"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, sort_keys=True)
    os.replace(tmp, path)


def _read_json_file(path):
    """-> ('ok', data) | ('missing', None) | ('corrupt', why)."""
    try:
        with open(path, encoding="utf-8") as fh:
            return "ok", json.load(fh)
    except FileNotFoundError:
        return "missing", None
    except (OSError, ValueError) as exc:
        return "corrupt", f"{type(exc).__name__}: {exc}"


def _now_iso():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _is_git_internal(path, repo):
    git_dir = os.path.join(repo, ".git")
    return path == git_dir or path.startswith(git_dir + os.sep)


def analyse_trace(trace_dir, tree, own_tmp, test_rel, args, env, interpreter, platform_id, rver):
    """Build a complete input manifest from trace_dir, or return refusal reasons.

    Returns (manifest_or_none, refused_reasons_list, artifact_abs_map).
    """
    repo = os.path.realpath(tree)
    tdir = os.path.realpath(trace_dir)
    own = os.path.realpath(own_tmp) if own_tmp else ""
    hook_real = os.path.realpath(HOOK_DIR)
    refused = []

    try:
        entries = list(os.scandir(tdir))
    except OSError as exc:
        return None, [f"unreadable_trace_dir:{type(exc).__name__}"], {}

    starts = set()
    traces = {}
    for e in entries:
        if e.name.endswith(".start"):
            starts.add(e.name[:-6])
        elif e.name.endswith(".json"):
            st, data = _read_json_file(e.path)
            if st != "ok" or not isinstance(data, dict):
                refused.append("corrupt_trace:" + e.name)
            else:
                traces[e.name[:-5]] = data

    if not starts or not traces:
        refused.append("no_trace_written")
    missing_traces = sorted(starts - set(traces))
    if missing_traces:
        refused.append("untraced_or_crashed_child:" + ",".join(missing_traces))

    read, wrote, listed, probed, exec_files = set(), set(), set(), set(), set()
    import_dirs, imports, env_names = set(), set(), set()
    read_stats = {}
    env_whole = False

    for pid, data in sorted(traces.items()):
        for t in data.get("taint", ()):
            refused.append("taint:" + str(t))
        if data.get("clock"):
            refused.append("taint:wall_clock")
        if data.get("env_whole"):
            env_whole = True
        for p in data.get("read", ()):
            read.add(_source_of(p))
        for p, snap in data.get("read_stats", {}).items():
            if _source_of(p) == p and p not in read_stats:
                read_stats[p] = snap
        wrote.update(data.get("wrote", ()))
        listed.update(data.get("listed", ()))
        probed.update(data.get("probed", ()))
        exec_files.update(data.get("exec_files", ()))
        import_dirs.update(data.get("import_dirs", ()))
        for mod in data.get("imports", ()):
            for part in str(mod).split("."):
                if part:
                    imports.add(part)
        env_names.update(data.get("env", ()))
        for mfile in data.get("modules", ()):
            if mfile.endswith((".py", ".so", ".pyd")):
                read.add(mfile)

    read |= exec_files
    outer_reads = env.get("RM_DOOR_READS")
    outer_settings = env.get("RM_TEST_LIVE_SETTINGS_REPORT")
    mine = [os.path.realpath(p) for p in (own, tdir, outer_reads, outer_settings) if p]
    tmp_roots = [r for r in ("/tmp", "/var/tmp", os.path.realpath(tempfile.gettempdir())) if r]
    if own:
        tmp_roots.append(os.path.dirname(own))

    def keep(p):
        if not os.path.isabs(p):
            return False
        if _under(p, mine) or _under(p, (hook_real,)):
            return False
        if "/__pycache__/" in p + "/" or p.endswith(".pyc"):
            return False
        if p.startswith("/dev/"):
            if not any(p == d or p.startswith(d) for d in DEV_OK):
                refused.append("machine_state:" + p)
            return False
        if p in ("/proc", "/sys", "/dev") or _under(tdir, (p,)):
            return False
        if p.startswith("/proc/"):
            if not any(p.startswith(o) for o in PROC_OK):
                refused.append("machine_state:" + p)
            return False
        if p.startswith("/sys/"):
            refused.append("machine_state:" + p)
            return False
        if _under(p, EXTERNAL) and not _under(p, (repo,)):
            refused.append("external_path:" + p)
            return False
        if _is_git_internal(p, repo):
            refused.append("git_internal:" + p)
            return False
        return True

    # Classify writes and surviving artifacts
    wrote_kept = set()
    artifacts = {}
    artifact_abs = {}
    for p in sorted(wrote):
        if not keep(p):
            continue
        wrote_kept.add(p)
        if p in read:
            refused.append("read_write_same_path:" + p)
            continue
        if p in probed and os.path.lexists(p):
            refused.append("stat_and_write:" + p)
            continue
        if os.path.lexists(p):
            in_tree = _under(p, (repo,))
            fp = file_fingerprint(p)
            rel_k = _key_path(p, repo)
            size_ok = False
            if fp.get("kind") == "file" and in_tree:
                try:
                    size_ok = os.stat(p).st_size <= MAX_ARTIFACT_BYTES
                except OSError:
                    size_ok = False
            artifacts[rel_k] = {
                "fingerprint": fp,
                "in_tree": in_tree,
                "captured": bool(size_ok),
            }
            if size_ok:
                artifact_abs[rel_k] = p

    files = {}
    absent = set()
    for p in sorted(read):
        if not keep(p) or p in wrote_kept:
            continue
        if _under(p, tmp_roots) and not _under(p, (repo,)):
            if os.path.lexists(p):
                refused.append("shared_temp:" + p)
                continue
            absent.add(_key_path(p, repo))
            continue
        if os.path.lexists(p):
            snap = read_stats.get(p)
            if snap is not None:
                try:
                    st_now = os.stat(p)
                    if [st_now.st_size, st_now.st_mtime_ns, st_now.st_ctime_ns] != snap:
                        refused.append("changed_during_run:" + p)
                        continue
                except OSError:
                    refused.append("changed_during_run:" + p)
                    continue
            fp = file_fingerprint(p)
            if fp.get("kind") == "unreadable":
                refused.append("unreadable_input:" + p)
                continue
            files[_key_path(p, repo)] = fp
        else:
            absent.add(_key_path(p, repo))

    # Always include the check script itself in `files`
    test_abs = os.path.normpath(os.path.join(repo, test_rel))
    test_key = _key_path(test_abs, repo)
    if test_key not in files:
        tfp = file_fingerprint(test_abs)
        if tfp.get("kind") != "file":
            refused.append("missing_test_file:" + test_rel)
        else:
            files[test_key] = tfp

    dirs = {}
    for d in sorted(listed):
        if not keep(d) or d in wrote_kept:
            continue
        if _under(d, tmp_roots) and not _under(d, (repo,)):
            refused.append("listed_shared_temp:" + d)
            continue
        dirs[_key_path(d, repo)] = listing_fingerprint(d)

    idirs = {}
    for d in sorted(import_dirs - listed):
        if not keep(d) or d in wrote_kept:
            continue
        if _under(d, tmp_roots) and not _under(d, (repo,)):
            continue
        idirs[_key_path(d, repo)] = listing_fingerprint(d, names_filter=imports)

    probes = {}
    for p in sorted(probed - read - listed):
        if not keep(p) or p in wrote_kept:
            continue
        if _under(p, tmp_roots) and not _under(p, (repo,)):
            if os.path.lexists(p):
                if (p not in tmp_roots and not _under(own, (p,)) and not _under(tdir, (p,))
                        and not _under(repo, (p,))):
                    refused.append("shared_temp_probe:" + p)
                continue
            absent.add(_key_path(p, repo))
            continue
        if os.path.lexists(p):
            probes[_key_path(p, repo)] = probe_fingerprint(p)
        else:
            absent.add(_key_path(p, repo))

    if refused:
        return None, sorted(set(refused)), {}

    manifest = {
        "format": FORMAT_VERSION,
        "runner": rver,
        "test": test_rel,
        "args": [str(a) for a in args],
        "platform": platform_id,
        "interpreter": interpreter,
        "env": env_snapshot(env, env_names, env_whole=env_whole),
        "env_whole": env_whole,
        "files": files,
        "absent": sorted(absent),
        "probes": probes,
        "dirs": dirs,
        "import_dirs": idirs,
        "imports": sorted(imports),
        "artifacts": artifacts,
    }
    return manifest, [], artifact_abs


def _manifest_digest(manifest):
    raw = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return _sha256_bytes(raw)


def _compare_manifests(stored_manifest, live_manifest):
    """-> list of differences between stored and freshly observed manifests (empty means identical)."""
    diffs = []
    for field in ("files", "absent", "probes", "dirs", "import_dirs", "env", "artifacts"):
        if stored_manifest.get(field) != live_manifest.get(field):
            diffs.append(field)
    return diffs


class KeyLease:
    """Per-key cross-process + cross-thread execution lease using flock + atomic lease JSON state."""

    def __init__(self, store_dir, lkey):
        self.store_dir = store_dir
        self.lkey = lkey
        self.leases_dir = os.path.join(store_dir, "leases")
        self.lock_path = os.path.join(self.leases_dir, lkey + ".lock")
        self.state_path = os.path.join(self.leases_dir, lkey + ".json")
        self._plock = _proc_lock(lkey)
        self._fd = None
        self.token = uuid.uuid4().hex
        self.waited = False
        self.prev_state = None

    def acquire(self, deadline=None):
        """Acquire exclusive lease. Sets self.waited and self.prev_state. Returns 'acquired' or 'deadline'."""
        os.makedirs(self.leases_dir, exist_ok=True)
        while True:
            got_p = self._plock.acquire(blocking=False)
            if not got_p:
                self.waited = True
                if deadline is not None and time.monotonic() >= deadline:
                    return "deadline"
                time.sleep(LEASE_POLL_S)
                continue
            try:
                fd = os.open(self.lock_path, os.O_CREAT | os.O_RDWR, 0o644)
            except OSError:
                self._plock.release()
                raise
            contended = False
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                os.close(fd)
                self._plock.release()
                self.waited = True
                contended = True
            except OSError:
                os.close(fd)
                self._plock.release()
                raise
            if contended:
                if deadline is not None and time.monotonic() >= deadline:
                    return "deadline"
                time.sleep(LEASE_POLL_S)
                continue
            self._fd = fd
            st, data = _read_json_file(self.state_path)
            self.prev_state = data if st == "ok" and isinstance(data, dict) else None
            return "acquired"

    def mark_running(self):
        _atomic_write_json(self.state_path, {
            "token": self.token,
            "pid": os.getpid(),
            "started": _now_iso(),
            "state": "running",
        })

    def mark_finished(self, state, record_id=""):
        _atomic_write_json(self.state_path, {
            "token": self.token,
            "pid": os.getpid(),
            "finished": _now_iso(),
            "state": state,
            "record_id": record_id,
        })

    def release(self):
        if self._fd is not None:
            try:
                os.close(self._fd)
            finally:
                self._fd = None
                self._plock.release()


class DoorResultCache:
    """Complete-input-key result cache with per-key leases, artifact capture/restore, and shadow mode."""

    def __init__(self, store_dir, mode="shadow", *, restore_artifacts=True):
        self.store_dir = os.path.abspath(store_dir)
        self.mode = mode if mode in VALID_MODES else "shadow"
        self.restore_artifacts = restore_artifacts
        self.records_dir = os.path.join(self.store_dir, "records")
        self.artifacts_dir = os.path.join(self.store_dir, "artifacts")
        self.leases_dir = os.path.join(self.store_dir, "leases")
        self.events_path = os.path.join(self.store_dir, "shadow.jsonl")
        self.rver = runner_version()

    def _bucket_path(self, test, args, platform_id):
        key_obj = {"test": test, "args": [str(a) for a in args], "platform": platform_id}
        digest = _sha256_bytes(json.dumps(key_obj, sort_keys=True).encode("utf-8"))
        return os.path.join(self.records_dir, digest + ".json")

    def _artifact_blob_path(self, sha256_hex):
        return os.path.join(self.artifacts_dir, sha256_hex)

    def _log_event(self, row):
        try:
            os.makedirs(self.store_dir, exist_ok=True)
            entry = dict(row, ts=_now_iso(), mode=self.mode)
            with open(self.events_path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(entry, sort_keys=True) + "\n")
        except OSError:
            pass

    def read_events(self):
        """Read logged cache/shadow events. Returns list of dicts (empty if none exist yet)."""
        if not os.path.isfile(self.events_path):
            return []
        rows = []
        with open(self.events_path, encoding="utf-8") as fh:
            for ln in fh:
                text = ln.strip()
                if not text:
                    continue
                try:
                    obj = json.loads(text)
                except ValueError:
                    continue
                if isinstance(obj, dict):
                    rows.append(obj)
        return rows

    def lease_key(self, test, args, tree, env, *, interpreter=None, platform_id=None, check_cfg=None):
        """Compute the pre-execution lease key for concurrent deduplication."""
        repo = os.path.realpath(tree)
        interp = interpreter if interpreter is not None else interpreter_fingerprint()
        plat = platform_id if platform_id is not None else platform_fingerprint()
        test_abs = os.path.normpath(os.path.join(repo, test))
        key_data = {
            "format": FORMAT_VERSION,
            "runner": self.rver,
            "test": test,
            "args": [str(a) for a in args],
            "platform": plat,
            "interpreter": interp,
            "env_whole": _env_whole_hash(env),
            "env_always": env_snapshot(env, ()),
            "test_fp": file_fingerprint(test_abs),
            "tree_hint": self._tree_hint(repo, check_cfg),
        }
        return _sha256_bytes(json.dumps(key_data, sort_keys=True).encode("utf-8"))

    @staticmethod
    def _tree_hint(repo, check_cfg):
        """Fast hint for lease coalescing: git HEAD commit sha if available, else repo path."""
        git_dir = os.path.join(repo, ".git")
        head_path = os.path.join(git_dir, "HEAD")
        if os.path.isfile(head_path):
            try:
                with open(head_path, encoding="utf-8") as fh:
                    ref = fh.read().strip()
                if ref.startswith("ref: "):
                    ref_name = ref[5:].strip()
                    ref_file = os.path.join(git_dir, ref_name)
                    if os.path.isfile(ref_file):
                        with open(ref_file, encoding="utf-8") as rf:
                            return "git:" + rf.read().strip()
                    packed = os.path.join(git_dir, "packed-refs")
                    if os.path.isfile(packed):
                        with open(packed, encoding="utf-8") as pf:
                            for ln in pf:
                                parts = ln.strip().split()
                                if len(parts) == 2 and parts[1] == ref_name:
                                    return "git:" + parts[0]
                return "git:" + ref
            except OSError:
                return "dir:" + repo
        return "dir:" + repo

    def lease_status(self, lkey):
        """Inspect a key's execution lease without blocking.

        -> ('active', meta) | ('dead_worker', meta) | ('done', meta) | ('failed', meta) | ('none', None).
        """
        lock_path = os.path.join(self.leases_dir, lkey + ".lock")
        state_path = os.path.join(self.leases_dir, lkey + ".json")
        if not os.path.isfile(lock_path) and not os.path.isfile(state_path):
            return "none", None
        os.makedirs(self.leases_dir, exist_ok=True)
        plock = _proc_lock(lkey)
        if not plock.acquire(blocking=False):
            st, data = _read_json_file(state_path)
            return "active", (data if st == "ok" else None)
        fd = None
        try:
            fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o644)
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                st, data = _read_json_file(state_path)
                return "active", (data if st == "ok" else None)
            st, data = _read_json_file(state_path)
            if st != "ok" or not isinstance(data, dict):
                return "none", None
            state = data.get("state")
            if state == "running":
                return "dead_worker", data
            if state == "done":
                return "done", data
            if state == "failed":
                return "failed", data
            return "none", data
        except OSError:
            return "none", None
        finally:
            if fd is not None:
                os.close(fd)
            plock.release()

    def _validate_manifest(self, manifest, test, args, tree, env, interpreter, platform_id, memo=None):
        """Validate every field of a stored complete manifest against the live candidate.

        memo: None, or a dict that one lookup shares across the records of its bucket, so that each input path is
        fingerprinted once per lookup, not once per record. -> (True, '') or (False, reason).
        """
        repo = os.path.realpath(tree)
        memo = {} if memo is None else memo

        def seen(kind, path, fn, *extra):
            mk = (kind, path) + extra
            if mk not in memo:
                memo[mk] = fn(path, *extra)
            return memo[mk]

        def exists(path):
            return os.path.lexists(path)
        if manifest.get("format") != FORMAT_VERSION:
            return False, "format_mismatch"
        if manifest.get("runner") != self.rver:
            return False, "runner_version_mismatch"
        if manifest.get("test") != test or manifest.get("args") != [str(a) for a in args]:
            return False, "test_or_args_mismatch"
        if manifest.get("platform") != platform_id:
            return False, "platform_mismatch"
        if manifest.get("interpreter") != interpreter:
            return False, "interpreter_mismatch"

        stored_env = manifest.get("env")
        if not isinstance(stored_env, dict):
            return False, "corrupt_env"
        if manifest.get("env_whole"):
            if _env_whole_hash(env) != stored_env.get(ENV_WHOLE):
                return False, "env_whole_mismatch"
        for k, want in stored_env.items():
            if k == ENV_WHOLE:
                continue
            if _clean_env_val(env, k) != want:
                return False, "env_mismatch:" + k

        for field in ("files", "probes", "dirs", "import_dirs", "artifacts"):
            rows = manifest.get(field)
            if not isinstance(rows, dict) or any(not isinstance(row, dict) for row in rows.values()):
                return False, "corrupt_" + field
        for field in ("absent", "imports"):
            names = manifest.get(field)
            if not isinstance(names, list) or any(not isinstance(name, str) for name in names):
                return False, "corrupt_" + field
        if any(not isinstance(art.get("fingerprint"), dict) for art in manifest["artifacts"].values()):
            return False, "corrupt_artifacts"
        if any(art.get("captured") and not re.fullmatch(
                r"[0-9a-f]{64}", str(art["fingerprint"].get("sha256", "")))
                for art in manifest["artifacts"].values()):
            return False, "corrupt_artifact_digest"

        for k, want in manifest["files"].items():
            if seen("file", _abs_path(k, repo), file_fingerprint) != want:
                return False, "file_mismatch:" + k

        for k in manifest.get("absent", ()):
            if seen("exists", _abs_path(k, repo), exists):
                return False, "absent_appeared:" + k

        for k, want in manifest.get("probes", {}).items():
            if seen("probe", _abs_path(k, repo), probe_fingerprint) != want:
                return False, "probe_mismatch:" + k

        for k, want in manifest.get("dirs", {}).items():
            if seen("list", _abs_path(k, repo), listing_fingerprint) != want:
                return False, "dir_listing_changed:" + k

        keep_imports = frozenset(manifest.get("imports", ()))
        for k, want in manifest.get("import_dirs", {}).items():
            if seen("ilist", _abs_path(k, repo), listing_fingerprint, keep_imports) != want:
                return False, "import_dir_changed:" + k

        # Validate every produced artifact is present on disk or available & verified in CAS store
        for k, art in manifest.get("artifacts", {}).items():
            want_fp = art.get("fingerprint")
            target = _abs_path(k, repo)
            if seen("file", target, file_fingerprint) == want_fp:
                continue
            if not self.restore_artifacts:
                return False, "missing_artifact_restore_off:" + k
            if not art.get("captured") or not art.get("in_tree"):
                return False, "missing_uncaptured_artifact:" + k
            want_sha = want_fp.get("sha256") if isinstance(want_fp, dict) else ""
            if not want_sha:
                return False, "corrupt_artifact_meta:" + k
            blob_path = self._artifact_blob_path(want_sha)
            if not os.path.isfile(blob_path):
                return False, "missing_artifact_blob:" + k
            try:
                actual_sha = _sha256_file(blob_path)
            except OSError:
                return False, "unreadable_artifact_blob:" + k
            if actual_sha != want_sha:
                return False, "corrupt_artifact_blob:" + k

        return True, ""

    def _materialize_artifacts(self, manifest, tree):
        """Restore any missing in-tree artifacts from verified CAS blobs. -> (True, '') or (False, why)."""
        repo = os.path.realpath(tree)
        for k, art in manifest.get("artifacts", {}).items():
            want_fp = art.get("fingerprint")
            target = _abs_path(k, repo)
            if file_fingerprint(target) == want_fp:
                continue
            if not self.restore_artifacts or not art.get("captured") or not art.get("in_tree"):
                return False, "cannot_restore_artifact:" + k
            want_sha = want_fp.get("sha256", "")
            want_mode = want_fp.get("mode", "644")
            blob_path = self._artifact_blob_path(want_sha)
            if not os.path.isfile(blob_path):
                return False, "missing_artifact_blob:" + k
            try:
                if _sha256_file(blob_path) != want_sha:
                    return False, "corrupt_artifact_blob:" + k
                os.makedirs(os.path.dirname(target), exist_ok=True)
                tmp = f"{target}.drc_tmp.{os.getpid()}.{threading.get_ident()}"
                shutil.copyfile(blob_path, tmp)
                os.chmod(tmp, int(want_mode, 8))
                os.replace(tmp, target)
            except (OSError, ValueError) as exc:
                return False, f"artifact_restore_failed:{k}:{type(exc).__name__}"
            if file_fingerprint(target) != want_fp:
                return False, "artifact_verify_failed:" + k
        return True, ""

    def _capture_artifacts(self, manifest, artifact_abs):
        """Copy captured regular in-tree artifacts to CAS store. Returns True on success."""
        if not artifact_abs:
            return True
        os.makedirs(self.artifacts_dir, exist_ok=True)
        for rel_k, src_path in artifact_abs.items():
            art = manifest["artifacts"].get(rel_k)
            if not art or not art.get("captured"):
                continue
            sha = art["fingerprint"].get("sha256", "")
            if not sha:
                art["captured"] = False
                continue
            dst = self._artifact_blob_path(sha)
            if os.path.isfile(dst):
                continue
            try:
                tmp = f"{dst}.tmp.{os.getpid()}.{threading.get_ident()}"
                shutil.copyfile(src_path, tmp)
                if _sha256_file(tmp) != sha:
                    os.unlink(tmp)
                    art["captured"] = False
                    continue
                os.replace(tmp, dst)
            except OSError:
                art["captured"] = False
        return True

    def _load_bucket(self, bucket_path):
        st, data = _read_json_file(bucket_path)
        if st == "ok" and isinstance(data, list):
            return [r for r in data if isinstance(r, dict) and isinstance(r.get("manifest"), dict)]
        return []

    def _prune_buckets(self):
        if not os.path.isdir(self.records_dir):
            return
        try:
            files = [e for e in os.scandir(self.records_dir) if e.name.endswith(".json") and e.is_file()]
        except OSError:
            return
        excess = len(files) - MAX_CACHE_ENTRIES
        if excess > 0:
            files.sort(key=lambda e: e.stat().st_mtime)
            for old in files[:excess]:
                try:
                    os.unlink(old.path)
                except OSError:
                    pass

    def _store_record(self, bucket_path, record):
        recs = self._load_bucket(bucket_path)
        rec_id = record["id"]
        kept = [r for r in recs if r.get("id") != rec_id]
        _atomic_write_json(bucket_path, ([record] + kept)[:MAX_RECORDS_PER_BUCKET])
        self._prune_buckets()

    def _evict_record(self, bucket_path, rec_id):
        recs = self._load_bucket(bucket_path)
        kept = [r for r in recs if r.get("id") != rec_id]
        if len(kept) != len(recs):
            _atomic_write_json(bucket_path, kept)

    def lookup(self, test, args, tree, env, *, interpreter=None, platform_id=None, check_cfg=None):
        """Look up a stored green record whose complete input manifest matches now.

        -> ('hit', record, '') | ('miss', None, reason).
        """
        interp = interpreter if interpreter is not None else interpreter_fingerprint()
        plat = platform_id if platform_id is not None else platform_fingerprint()
        bpath = self._bucket_path(test, args, plat)
        recs = self._load_bucket(bpath)
        if not recs:
            return "miss", None, "no_record"
        first_why = "no_matching_record"
        memo = {}                       # one reading of each input path serves every record of the bucket
        for rec in recs:
            if rec.get("rc") != 0 or not isinstance(rec.get("id"), str):
                continue
            ok, why = self._validate_manifest(rec["manifest"], test, args, tree, env, interp, plat, memo)
            if ok:
                return "hit", rec, ""
            if first_why == "no_matching_record":
                first_why = why
        return "miss", None, first_why

    @staticmethod
    def _is_door_reads_hook(path):
        return (
            os.path.realpath(path) == os.path.realpath(HOOK_DIR)
            or (os.path.basename(os.path.normpath(path)) == "door_reads_hook"
                and os.path.isfile(os.path.join(path, "sitecustomize.py")))
        )

    @staticmethod
    def _arm_env(env, trace_dir, tree):
        pp_raw = env.get("PYTHONPATH", "")
        pp_parts = [p for p in pp_raw.split(os.pathsep) if p and not DoorResultCache._is_door_reads_hook(p)]
        armed = dict(env)
        armed[TRACE_ENV] = trace_dir
        armed["RM_DOOR_READS_ROOT"] = tree
        armed["PYTHONPATH"] = os.pathsep.join([HOOK_DIR] + pp_parts)
        return armed

    def run_with_cache(self, test, args, tree, env, runner, *, interpreter=None, platform_id=None,
                       check_cfg=None, deadline=None, own_tmp=None):
        """Execute `runner(trace_dir, armed_env)` with complete-key lookup, per-key lease, and shadow/enforce mode."""
        if self.mode == "off":
            rc, out, secs = runner(None, env)
            return CacheOutcome(rc, out, secs, "off", "cache_off", ())

        interp = interpreter if interpreter is not None else interpreter_fingerprint()
        plat = platform_id if platform_id is not None else platform_fingerprint()
        bpath = self._bucket_path(test, args, plat)

        # Fast-path lookup before acquiring the execution lease
        st, hit_rec, miss_why = self.lookup(
            test, args, tree, env, interpreter=interp, platform_id=plat, check_cfg=check_cfg
        )
        would_be_hit = None
        if st == "hit":
            if self.mode == "enforce":
                ok_art, art_why = self._materialize_artifacts(hit_rec["manifest"], tree)
                if ok_art:
                    self._log_event({"kind": "hit", "test": test, "record_id": hit_rec["id"],
                                     "saved_s": hit_rec.get("elapsed_s", 0.0)})
                    return CacheOutcome(0, hit_rec.get("output", ""), 0.0, "hit", "reused", ())
                miss_why = art_why
            else:
                would_be_hit = hit_rec

        lkey = self.lease_key(test, args, tree, env, interpreter=interp, platform_id=plat, check_cfg=check_cfg)
        lease = KeyLease(self.store_dir, lkey)
        t_lease = time.monotonic()
        acquired = lease.acquire(deadline=deadline)
        if acquired != "acquired":
            # Caller deadline passed while waiting on sibling lease; run without blocking further or let runner decide
            rc, out, secs = runner(None, env)
            return CacheOutcome(rc, out, secs, "deadline_bypass", "lease_deadline", ())

        try:
            if lease.waited:
                prev = lease.prev_state
                if isinstance(prev, dict) and prev.get("state") == "running":
                    self._log_event({"kind": "lease_abandoned", "test": test, "lease_key": lkey,
                                     "dead_pid": prev.get("pid")})
                elif isinstance(prev, dict) and prev.get("state") == "done":
                    st2, hit2, miss_why2 = self.lookup(
                        test, args, tree, env, interpreter=interp, platform_id=plat, check_cfg=check_cfg
                    )
                    if st2 == "hit":
                        if self.mode == "enforce":
                            ok_art, art_why = self._materialize_artifacts(hit2["manifest"], tree)
                            if ok_art:
                                waited_s = round(time.monotonic() - t_lease, 3)
                                self._log_event({"kind": "shared_hit", "test": test, "record_id": hit2["id"],
                                                 "wait_s": waited_s})
                                return CacheOutcome(0, hit2.get("output", ""), waited_s, "shared_hit",
                                                    "shared_lease_run", ())
                            miss_why = art_why
                        elif would_be_hit is None:
                            would_be_hit = hit2
                    else:
                        miss_why = miss_why2

            lease.mark_running()
            trace_parent = own_tmp if (own_tmp and os.path.isdir(own_tmp)) else None
            trace_dir = tempfile.mkdtemp(prefix="drc_trace_", dir=trace_parent)
            try:
                armed_env = self._arm_env(env, trace_dir, tree)
                res = runner(trace_dir, armed_env)
                if len(res) == 4:
                    rc, out, secs, used_tmp = res
                else:
                    rc, out, secs = res
                    used_tmp = own_tmp
                manifest, refused, art_abs = analyse_trace(
                    trace_dir, tree, used_tmp, test, args, env, interp, plat, self.rver
                )
            finally:
                shutil.rmtree(trace_dir, ignore_errors=True)

            # Shadow mode comparison against would-be hit
            if would_be_hit is not None:
                if rc != 0:
                    self._evict_record(bpath, would_be_hit["id"])
                    lease.mark_finished("failed")
                    why = f"verdict_mismatch:stored=0,actual={rc}"
                    self._log_event({"kind": "shadow_disagree", "test": test, "record_id": would_be_hit["id"],
                                     "why": why})
                    return CacheOutcome(rc, out, secs, "shadow_disagree", why, tuple(refused))
                if refused or manifest is None:
                    self._evict_record(bpath, would_be_hit["id"])
                    lease.mark_finished("failed")
                    why = "dep_unobservable:" + ",".join(refused[:4])  # cut-ok: label list
                    self._log_event({"kind": "shadow_disagree", "test": test, "record_id": would_be_hit["id"],
                                     "why": why})
                    return CacheOutcome(rc, out, secs, "shadow_disagree", why, tuple(refused))
                diffs = _compare_manifests(would_be_hit["manifest"], manifest)
                if diffs:
                    self._evict_record(bpath, would_be_hit["id"])
                    lease.mark_finished("failed")
                    why = "dep_mismatch:" + ",".join(diffs)
                    self._log_event({"kind": "shadow_disagree", "test": test, "record_id": would_be_hit["id"],
                                     "why": why})
                    return CacheOutcome(rc, out, secs, "shadow_disagree", why, ())
                lease.mark_finished("done", would_be_hit["id"])
                self._log_event({"kind": "shadow_agree", "test": test, "record_id": would_be_hit["id"],
                                 "saved_s": round(secs, 3)})
                return CacheOutcome(rc, out, secs, "shadow_agree", "verified", ())

            # Normal miss path: record ONLY green, complete, untainted runs
            if rc == 0 and not refused and manifest is not None:
                self._capture_artifacts(manifest, art_abs)
                rec_id = _manifest_digest(manifest)
                record = {
                    "id": rec_id,
                    "rc": 0,
                    "output": out,
                    "elapsed_s": round(secs, 3),
                    "recorded_at": _now_iso(),
                    "manifest": manifest,
                }
                self._store_record(bpath, record)
                lease.mark_finished("done", rec_id)
                self._log_event({"kind": "recorded", "test": test, "record_id": rec_id,
                                 "miss_why": miss_why, "elapsed_s": round(secs, 3)})
                return CacheOutcome(rc, out, secs, "recorded", miss_why, ())

            lease.mark_finished("failed")
            if rc != 0:
                self._log_event({"kind": "miss_red", "test": test, "rc": rc, "miss_why": miss_why})
                return CacheOutcome(rc, out, secs, "miss_red", miss_why, tuple(refused))

            why_ref = ",".join(refused[:4]) if refused else "no_manifest"  # cut-ok: label list
            self._log_event({"kind": "uncacheable", "test": test, "why": why_ref})
            return CacheOutcome(rc, out, secs, "uncacheable", why_ref, tuple(refused))
        except BaseException:
            try:
                lease.mark_finished("failed")
            except OSError:
                pass
            raise
        finally:
            lease.release()


if __name__ == "__main__":
    print("door_result_cache.py is a library; its test is selftest_door_result_cache.py")
