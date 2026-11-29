"""Count the file opens and folder listings that Python programs make on the Windows drives (/mnt/c, /mnt/d).

Item RIMMANDRAKE_DECIDE_WHAT_MOVES_INTO_WSL_CARD_PICKED_TIMING. Archmagi has no strace, perf, bpftrace or inotify
tools and no password-free sudo, so this counts from inside Python with an audit hook (sys.addaudithook).

Install (one user, one machine):
    cp read_census.py ~/.local/lib/python3.X/site-packages/rm_read_census.py
    echo 'import rm_read_census' > ~/.local/lib/python3.X/site-packages/rm_read_census.pth
    echo "<out dir> <unix deadline>" > ~/.rm_read_census_on
Every python3 process of that user that starts while the flag file exists and its deadline is ahead counts its own
events and writes one JSON file to <out dir> at exit. After the deadline, a new process counts nothing, even if the
install is left in place (the danger it guards: a run that dies before it removes the install).

What it does not see (name these beside every figure):
  - a program that is not Python (git, find, cp, rsync, PowerShell, the games);
  - a Python started with -I or -s (no user site), or started before the install;
  - a process that ends by os._exit or a signal (atexit does not run);
  - os.stat and os.path.exists calls: Python raises no audit event for them;
  - the bytes read: only the count of opens.

Report:  python3 read_census.py report <out dir> [--hours H]
"""
import os
import sys
import time

_FLAG = os.path.expanduser("~/.rm_read_census_on")
_ROOT = ("", "mnt", "d", "ClaudeWork", "rimmandrake")
_WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC
_META = {"os.rename", "os.remove", "os.mkdir", "os.rmdir", "os.utime", "os.chmod", "os.link", "os.symlink",
         "os.truncate", "shutil.rmtree", "shutil.copyfile", "shutil.move"}


def folder_keys(path, is_folder=False):
    """Return (top, sub) for a /mnt path, or None for a path off the Windows drives.

    Under D:\\ClaudeWork\\rimmandrake, top is the first folder and sub is the first two folders; a file directly in a
    folder counts under '<folder>/(files)'. Elsewhere on /mnt, top is the first three folders below /mnt.
    is_folder: the path names a folder (a listing), so its last part is a folder, not a file."""
    parts = path.rstrip("/").split("/")
    if is_folder:
        parts.append("")
    if len(parts) < 3 or parts[1] != "mnt":
        return None
    if tuple(parts[:5]) == _ROOT:
        if len(parts) <= 6:
            return ("rimmandrake/(files)", "rimmandrake/(files)")
        top = "rimmandrake/" + parts[5]
        sub = top + "/" + (parts[6] if len(parts) > 7 else "(files)")
        return (top, sub)
    k = "other:/" + "/".join(parts[1:5])
    return (k, k)


def classify(event, args):
    """Return the kind of one audit event: 'read', 'write', 'list', 'meta' or None, and its path argument."""
    if event == "open":
        path, mode, flags = args[0], args[1], args[2]
        if isinstance(mode, str):
            kind = "write" if any(c in mode for c in "wax+") else "read"
        elif isinstance(flags, int):
            kind = "write" if flags & _WRITE_FLAGS else "read"
        else:
            kind = "read"
        return kind, path
    if event in ("os.listdir", "os.scandir"):
        return "list", args[0]
    if event in _META:
        return "meta", args[0] if args else None
    return None, None


def _start():
    try:
        with open(_FLAG) as f:
            out, deadline = f.read().split()[:2]
        if time.time() > float(deadline):
            return
    except Exception:
        return
    counts = {}
    state = {"cwd": os.getcwd() if hasattr(os, "getcwd") else "/"}
    began = time.time()

    def hook(event, args):
        if state.get("off"):
            return
        try:
            if event == "os.chdir":
                p = os.fsdecode(os.fspath(args[0]))
                state["cwd"] = os.path.normpath(os.path.join(state["cwd"], p))
                return
            kind, path = classify(event, args)
            if kind is None or path is None or isinstance(path, int):
                return
            p = os.fsdecode(os.fspath(path))
            if not p.startswith("/"):
                if not state["cwd"].startswith("/mnt/"):
                    return
                p = os.path.normpath(os.path.join(state["cwd"], p))
            elif not p.startswith("/mnt/"):
                return
            keys = folder_keys(p, kind == "list")
            if keys is None:
                return
            row = counts.get(keys[1])
            if row is None:
                row = counts[keys[1]] = {"top": keys[0], "read": 0, "write": 0, "list": 0, "meta": 0}
            row[kind] += 1
        except Exception:
            pass

    def flush():
        state["off"] = True
        if not counts:
            return
        try:
            import json
            unit = ""
            try:
                with open("/proc/self/cgroup") as f:
                    unit = f.read().strip().rsplit("/", 1)[-1]
            except Exception:
                pass
            rec = {"pid": os.getpid(), "argv0": os.path.basename(sys.argv[0]) if sys.argv and sys.argv[0] else "",
                   "argv1": os.path.basename(sys.argv[1]) if len(sys.argv) > 1 else "", "unit": unit,
                   "began": began, "ended": time.time(), "counts": counts}
            name = os.path.join(out, "%d-%d.json" % (os.getpid(), int(began * 1000)))
            with open(name + ".part", "w") as f:
                json.dump(rec, f)
            os.replace(name + ".part", name)
        except Exception:
            pass

    import atexit
    atexit.register(flush)
    sys.addaudithook(hook)


def unit_class(unit, argv0):
    if unit.startswith("rm-detached") or "claude-seat" in unit or unit.startswith("claude-code"):
        return "helper or window"
    if unit.endswith(".service"):
        return "timer or service: " + unit[:-len(".service")]
    if unit.startswith("run-") or unit.endswith(".scope"):
        return "scope: " + (argv0 or unit)
    return "other: " + (argv0 or unit)


def report(out, hours=None):
    import glob
    import json
    recs = []
    for name in glob.glob(os.path.join(out, "*.json")):
        try:
            with open(name) as f:
                recs.append(json.load(f))
        except Exception:
            continue
    if not recs:
        print("COULD NOT LOOK: no records in %s" % out)
        return 2
    t0 = min(r["began"] for r in recs)
    t1 = max(r["ended"] for r in recs)
    span_h = hours if hours else (t1 - t0) / 3600.0
    by_top, by_sub, by_who = {}, {}, {}
    for r in recs:
        who = unit_class(r.get("unit", ""), r.get("argv0", ""))
        for sub, row in r["counts"].items():
            for table, key in ((by_top, row["top"]), (by_sub, sub)):
                t = table.setdefault(key, {"read": 0, "write": 0, "list": 0, "meta": 0, "procs": 0, "who": {}})
                for k in ("read", "write", "list", "meta"):
                    t[k] += row[k]
                t["procs"] += 1
                n = row["read"] + row["write"] + row["list"] + row["meta"]
                t["who"][who] = t["who"].get(who, 0) + n
            w = by_who.setdefault(who, {"events": 0, "procs": set()})
            w["events"] += row["read"] + row["write"] + row["list"] + row["meta"]
            w["procs"].add(r["pid"])

    def table(title, data, limit):
        print("\n## %s (per hour, over %.2f h, %d process records)\n" % (title, span_h, len(recs)))
        print("| folder | opens to read | opens to write | listings | renames, removals, mkdirs | processes | "
              "top users (events per hour) |")
        print("|---|---:|---:|---:|---:|---:|---|")
        rows = sorted(data.items(), key=lambda kv: -(kv[1]["read"] + kv[1]["write"] + kv[1]["list"] + kv[1]["meta"]))
        for key, t in rows[:limit]:
            who = sorted(t["who"].items(), key=lambda kv: -kv[1])[:3]
            print("| `%s` | %s | %s | %s | %s | %s | %s |" % (
                key, *("{:,.0f}".format(t[k] / span_h) for k in ("read", "write", "list", "meta", "procs")),
                "; ".join("%s %s" % (w, "{:,.0f}".format(n / span_h)) for w, n in who)))

    table("By top folder", by_top, 60)
    table("By subfolder", by_sub, 60)
    print("\n## By who\n\n| who | events per hour | processes |\n|---|---:|---:|")
    for who, w in sorted(by_who.items(), key=lambda kv: -kv[1]["events"])[:40]:
        print("| %s | %s | %d |" % (who, "{:,.0f}".format(w["events"] / span_h), len(w["procs"])))
    return 0


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "report":
        h = float(sys.argv[sys.argv.index("--hours") + 1]) if "--hours" in sys.argv else None
        sys.exit(report(sys.argv[2], h))
    print(__doc__)
    sys.exit(2)
elif __name__ == "rm_read_census":
    _start()
