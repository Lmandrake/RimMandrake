"""Per-process input and artifact tracer for door_result_cache.py.

Loaded by door_reads_hook/sitecustomize.py ONLY when RM_DOOR_CACHE_TRACE names a trace directory.
Records every file open (read/write + pre-read stat), stat/lstat/access/readlink probe, directory listing,
import lookup, environment variable read, child process, wall-clock read, and taint event.
Writes <trace_dir>/<pid>.start on start and <trace_dir>/<pid>.json atomically on exit.
Never raises into the check under test.
"""
import _thread
import atexit
import json
import os
import sys
import time as _time

_CLOCK_STAMPS = ("/logging/__init__.py",)
_IMPORT_FRAME = "<frozen importlib._bootstrap_external>"


def _has_python_shebang(path):
    """True when `path` is an existing file whose #! line invokes python."""
    head = b""
    try:
        with open(path, "rb") as fh:
            head = fh.readline(256)
    except OSError:
        head = b""
    return head.startswith(b"#!") and (b"python" in head.lower())


def install(trace_dir, hook_dir):
    """Install the complete-input tracer for this Python process."""
    _read, _wrote, _listed, _probed, _linked = set(), set(), set(), set(), set()
    _exec_files, _import_dirs, _imports, _env, _taint = set(), set(), set(), set(), set()
    _read_stats = {}
    _env_whole = [False]
    _clock = [False]
    _spawns = [0, 0]  # [os.posix_spawn, subprocess.Popen]
    _real_stat = os.stat
    _real_lstat = os.lstat
    _real_access = os.access
    _real_readlink = os.readlink
    _real_exe = os.path.realpath(sys.executable)

    class _Local(_thread._local):
        busy = False
        quiet = False

    _me = _Local()

    def _abs(p):
        if isinstance(p, int) or p is None:
            return None
        text = ""
        try:
            text = os.fsdecode(os.fspath(p))
        except TypeError:
            text = ""
        if not text:
            return None
        if os.path.isabs(text):
            return os.path.normpath(text)
        return os.path.normpath(os.path.join(os.getcwd(), text))

    def _note_read(p):
        _read.add(p)
        if p not in _read_stats:
            try:
                st = _real_stat(p)
                _read_stats[p] = [st.st_size, st.st_mtime_ns, st.st_ctime_ns]
            except OSError:
                _read_stats[p] = None

    def _resolve_exec(exe, argv, cwd):
        raw = exe if exe else (argv[0] if argv else "")
        if not raw:
            return ""
        if "/" in raw:
            base = cwd if cwd else os.getcwd()
            return os.path.normpath(raw if os.path.isabs(raw) else os.path.join(base, raw))
        return raw

    def _is_traced_python(exe, argv, cwd, env):
        resolved = _resolve_exec(exe, argv, cwd)
        bname = os.path.basename(resolved)
        is_py_bin = bname.startswith("python") or (
            os.path.isabs(resolved) and os.path.realpath(resolved) == _real_exe
        )
        is_py_script = (not is_py_bin) and os.path.isabs(resolved) and _has_python_shebang(resolved)
        if not is_py_bin and not is_py_script:
            return False, "opaque_child:" + (bname or "nameless")
        if is_py_script:
            _exec_files.add(resolved)
            _note_read(resolved)
        e = env if env is not None else os.environ
        try:
            pp = e.get("PYTHONPATH")
            pp_parts = pp.split(os.pathsep) if pp else []
            hooked = (e.get("RM_DOOR_CACHE_TRACE") == trace_dir and hook_dir in pp_parts)
        except AttributeError:
            hooked = False
        if not hooked:
            return False, "untraced_python_child"
        if is_py_bin:
            for arg in argv[1:4]:
                if arg in ("-I", "-E", "-S") or (
                    arg.startswith("-") and not arg.startswith("--") and len(arg) <= 4 and (set(arg[1:]) & set("IES"))
                ):
                    return False, "python_child_skips_hook:" + arg
        return True, ""

    _WANTED = frozenset((
        "open", "os.listdir", "os.scandir", "os.walk",
        "glob.glob", "glob.glob/2", "pathlib.Path.glob",
        "import", "sqlite3.connect", "ctypes.dlopen",
        "os.mkdir", "os.rename", "os.remove", "os.rmdir", "os.symlink", "os.link", "shutil.rmtree",
        "subprocess.Popen", "os.posix_spawn", "os.system", "os.exec", "os.spawn",
        "socket.connect", "socket.getaddrinfo", "socket.sendto", "socket.bind", "socket.gethostbyname",
    ))

    def _hook(event, args):
        if event not in _WANTED or _me.busy:
            return
        _me.busy = True
        try:
            if event == "open":
                p = _abs(args[0])
                if p is None:
                    return
                mode = args[1]
                flags = args[2] if len(args) > 2 else 0
                if isinstance(mode, str):
                    writes = any(c in mode for c in "wax+")
                    reads = ("r" in mode) or ("+" in mode)
                else:
                    fl = flags if isinstance(flags, int) else 0
                    acc = fl & os.O_ACCMODE
                    writes = acc in (os.O_WRONLY, os.O_RDWR) or bool(fl & os.O_CREAT)
                    reads = acc in (os.O_RDONLY, os.O_RDWR)
                if writes:
                    _wrote.add(p)
                if reads:
                    _note_read(p)
            elif event in ("os.listdir", "os.scandir"):
                p = _abs(args[0] if args and args[0] is not None else ".")
                if p is not None:
                    frame = sys._getframe(1)
                    if frame.f_code.co_filename == _IMPORT_FRAME:
                        _import_dirs.add(p)
                    else:
                        _listed.add(p)
            elif event == "os.walk":
                p = _abs(args[0] if args else ".")
                if p is not None:
                    _listed.add(p)
            elif event in ("glob.glob", "glob.glob/2"):
                raw = args[0] if args else None
                if isinstance(raw, (str, bytes, os.PathLike)):
                    text = os.fsdecode(raw)
                    base = os.path.dirname(text)
                    p = _abs(base if base else ".")
                    if p is not None:
                        _listed.add(p)
            elif event == "pathlib.Path.glob":
                p = _abs(args[0] if args else None)
                if p is not None:
                    _listed.add(p)
            elif event == "import":
                _imports.add(str(args[0]))
            elif event in ("os.mkdir", "os.remove", "os.rmdir", "shutil.rmtree"):
                p = _abs(args[0] if args else None)
                if p is not None:
                    _wrote.add(p)
            elif event in ("os.rename", "os.symlink", "os.link"):
                src = _abs(args[0] if len(args) > 0 else None)
                dst = _abs(args[1] if len(args) > 1 else None)
                if src is not None:
                    if event == "os.rename":
                        _wrote.add(src)
                    else:
                        _probed.add(src)
                if dst is not None:
                    _wrote.add(dst)
            elif event == "sqlite3.connect":
                if args and args[0] != ":memory:":
                    p = _abs(args[0])
                    if p is not None:
                        _wrote.add(p)
                        _note_read(p)
            elif event == "ctypes.dlopen":
                _taint.add("ctypes.dlopen")
            elif event == "subprocess.Popen":
                exe, argv, cwd, env = args
                argv_list = [
                    os.fsdecode(a) if isinstance(a, (bytes, str, os.PathLike)) else str(a)
                    for a in (argv if isinstance(argv, (list, tuple)) else [argv])
                ]
                exe_s = os.fsdecode(exe) if isinstance(exe, (bytes, str, os.PathLike)) else ""
                cwd_s = os.fsdecode(cwd) if isinstance(cwd, (bytes, str, os.PathLike)) else ""
                _spawns[1] += 1
                ok, why = _is_traced_python(exe_s, argv_list, cwd_s, env)
                if not ok:
                    _taint.add(why)
            elif event == "os.posix_spawn":
                _spawns[0] += 1
            elif event in ("os.system", "os.exec", "os.spawn"):
                _taint.add(event)
            elif event.startswith("socket."):
                _taint.add("network:" + event)
        except Exception as exc:  # noqa: BLE001 - tracer must never crash the check
            _taint.add("tracer_error:" + type(exc).__name__)
        finally:
            _me.busy = False

    def _wrap_probe(real_fn, record_link=False):
        def wrapped(path, *a, **k):
            if not _me.busy:
                _me.busy = True
                try:
                    p = _abs(path)
                    if p is not None:
                        _probed.add(p)
                        if record_link:
                            _linked.add(p)
                finally:
                    _me.busy = False
            return real_fn(path, *a, **k)
        wrapped.__wrapped__ = real_fn
        return wrapped

    def _hook_env():
        cls = type(os.environ)
        orig_getitem = cls.__getitem__
        orig_copy = cls.copy
        orig_iter = cls.__iter__

        def _getitem(self, key):
            if (self is os.environ or self is os.environb) and not _me.quiet and not _me.busy:
                _env.add(key if isinstance(key, str) else os.fsdecode(key))
            return orig_getitem(self, key)

        def _iter(self):
            if (self is os.environ or self is os.environb) and not _me.quiet and not _me.busy:
                try:
                    caller = sys._getframe(1).f_code.co_filename
                except ValueError:
                    caller = ""
                if not caller.endswith("/subprocess.py"):
                    _env_whole[0] = True
            return orig_iter(self)

        def _note_copy_key(key):
            if not _me.busy:
                _env.add(key if isinstance(key, str) else os.fsdecode(key))

        def _note_copy_walk():
            if not _me.busy:
                try:
                    caller = sys._getframe(2).f_code.co_filename
                except ValueError:
                    caller = ""
                if not caller.endswith("/subprocess.py"):
                    _env_whole[0] = True

        class _TrackedEnvCopy(dict):
            def __getitem__(self, key):
                _note_copy_key(key)
                return dict.__getitem__(self, key)

            def get(self, key, default=None):
                _note_copy_key(key)
                return dict.get(self, key, default)

            def __contains__(self, key):
                _note_copy_key(key)
                return dict.__contains__(self, key)

            def pop(self, key, *default):
                _note_copy_key(key)
                return dict.pop(self, key, *default)

            def setdefault(self, key, default=None):
                _note_copy_key(key)
                return dict.setdefault(self, key, default)

            def __iter__(self):
                _note_copy_walk()
                return dict.__iter__(self)

            def keys(self):
                _note_copy_walk()
                return dict.keys(self)

            def values(self):
                _note_copy_walk()
                return dict.values(self)

            def items(self):
                _note_copy_walk()
                return dict.items(self)

            def copy(self):
                return _TrackedEnvCopy(dict.items(self))

        def _copy_quiet(self):
            prev = _me.quiet
            _me.quiet = True
            try:
                return _TrackedEnvCopy(orig_copy(self))
            finally:
                _me.quiet = prev

        cls.__getitem__ = _getitem
        cls.__iter__ = _iter
        cls.copy = _copy_quiet

    def _hook_finder():
        import _frozen_importlib_external as ext
        real_find = ext.FileFinder.find_spec

        def find_spec(self, fullname, target=None):
            if not _me.busy:
                _imports.add(fullname)
            return real_find(self, fullname, target)

        ext.FileFinder.find_spec = find_spec

    def _hook_clock():
        def wrap(name):
            real_fn = getattr(_time, name)

            def clocked(*a, **k):
                if len(a) <= (1 if name == "strftime" else 0) and not _me.busy:
                    try:
                        by = sys._getframe(1).f_code.co_filename
                    except ValueError:
                        by = ""
                    if not by.endswith(_CLOCK_STAMPS):
                        _clock[0] = True
                return real_fn(*a, **k)

            clocked.__wrapped__ = real_fn
            setattr(_time, name, clocked)

        for fn_name in ("time", "time_ns", "localtime", "gmtime", "ctime", "asctime", "strftime"):
            wrap(fn_name)

    def _dump():
        _me.busy = True
        try:
            if _spawns[0] > _spawns[1]:
                _taint.add("os.posix_spawn_outside_popen")
            mods = sorted({
                os.path.normpath(m.__file__)
                for m in list(sys.modules.values())
                if getattr(m, "__file__", None)
            })
            payload = {
                "pid": os.getpid(),
                "argv": list(sys.argv),
                "read": sorted(_read),
                "read_stats": _read_stats,
                "wrote": sorted(_wrote),
                "listed": sorted(_listed),
                "probed": sorted(_probed - _read - _listed),
                "linked": sorted(_linked),
                "exec_files": sorted(_exec_files),
                "import_dirs": sorted(_import_dirs),
                "imports": sorted(_imports),
                "env": sorted(_env),
                "env_whole": _env_whole[0],
                "clock": _clock[0],
                "taint": sorted(_taint),
                "modules": mods,
                "executable": sys.executable,
                "version": sys.version,
            }
            tmp = os.path.join(trace_dir, "%d.json.tmp" % os.getpid())
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(payload, fh)
            os.replace(tmp, os.path.join(trace_dir, "%d.json" % os.getpid()))
        except Exception:  # noqa: BLE001 - tracer must never break process exit
            pass
        finally:
            _me.busy = False

    def _hook_fork():
        def in_child():
            try:
                with open(os.path.join(trace_dir, "%d.start" % os.getpid()), "w", encoding="utf-8") as fh:
                    fh.write(" ".join(sys.argv))
            except OSError:
                pass

        real_exit = os._exit

        def _exit(status):
            _dump()
            real_exit(status)

        os.register_at_fork(after_in_child=in_child)
        os._exit = _exit

    try:
        os.makedirs(trace_dir, exist_ok=True)
        with open(os.path.join(trace_dir, "%d.start" % os.getpid()), "w", encoding="utf-8") as fh:
            fh.write(" ".join(sys.argv))
        os.stat = _wrap_probe(_real_stat)
        os.lstat = _wrap_probe(_real_lstat)
        os.access = _wrap_probe(_real_access)
        os.readlink = _wrap_probe(_real_readlink, record_link=True)
        _hook_env()
        _hook_finder()
        _hook_clock()
        _hook_fork()
        sys.addaudithook(_hook)
        atexit.register(_dump)
    except Exception:  # noqa: BLE001 - tracer must never break the check
        pass
