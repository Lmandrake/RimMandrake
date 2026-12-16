#!/usr/bin/env python3
"""pipe_off_end.py: a `pipe off` carries its end condition, and the Maturation tick lifts the off when it reads true.

Page design/specs/2026-11-26-pipe-off-end/boundary.md; selftest selftest_pipe_off_end.py. Item
RIMMANDRAKE_BUILD_STUCK_STOP_REPAIRS_HE_RULED_SIX, part 5. His answer by card, 2026-11-26: "Program lifts it
(Recommended)".

    ./pipe off <target> --why "..." --end "closed:<ITEM>" | "ready:<Mod>" | "cmd:<command>"
    python3 src/RimMandrake/rimflow/pipe_off_end.py show          every off: reason, age, end condition, its reading
    python3 src/RimMandrake/rimflow/pipe_off_end.py sweep [--apply]   what the tick does (dry without --apply)

His holds are never lifted here: an owner-layer row, or a control row that carries his words (`--owner-said`).
"""
import argparse
import glob
import json
import os
import re
import shlex
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "Utils"), os.path.join(REPO, "src", "RimMandrake")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

CONCEPTS = os.path.join(REPO, "design", "concepts")
CLOSED = ("done", "dropped", "superseded")
RULING = "RIMMANDRAKE_BUILD_STUCK_STOP_REPAIRS_HE_RULED_SIX"     # his card answer "Program lifts it" is on this item's study
FORMS = "closed:<ITEM>, ready:<Mod> or cmd:<command>"
READY_RX = re.compile(r"^\s*\**READY\b", re.M)
VISIT_RX = re.compile(r"readiness_visit_(\d+)_")
import time_budget  # noqa: E402
# budget: danger=a condition command that never returns would hold the Maturation tick; the shared call class
# budget: (time_budget.CALL_S); a hang reads could not look and the off stays
CMD_DEADLINE_S = time_budget.CALL_S


# the three forms of a readiness list on main (the page's a-readiness-list): no program writes one, so each is a name
# a hand used; version/readiness.md is Ignition's (2026-12-01), the in_game form the oldest (2026-11-19)
LIST_GLOBS = (("version", "readiness.md"), ("version", "readiness_*.md"), ("version", "in_game", "readiness_*.md"))


class Refused(Exception):
    pass


_GIT_TIMES = {}      # (path, mtime_ns, size) -> _git_time: a `git log -1` walks history (0.66 s measured on main,
#                     2026-12-04) and the tick simulations read the lists many times in one process; an edit or a pull
#                     rewrites the file, so its time and size change and the key misses


def _git_time(path):
    """-> the commit time of `path`'s last commit when it is tracked and clean, else None (an uncommitted edit, an
    untracked file, or a root outside git: the file time is the newest word). Raises OSError when git cannot be read."""
    st = os.stat(path)
    k = (path, st.st_mtime_ns, st.st_size)
    if k not in _GIT_TIMES:
        _GIT_TIMES[k] = _git_time_read(path)
    return _GIT_TIMES[k]


def _git_time_read(path):
    d, name = os.path.dirname(path), os.path.basename(path)
    try:
        st = subprocess.run(["git", "status", "--porcelain", "--", name], cwd=d, capture_output=True, text=True,
                            timeout=CMD_DEADLINE_S)
        if st.returncode != 0:
            if "not a git repository" in st.stderr:
                return None
            raise OSError("git status exited %d: %s" % (st.returncode, st.stderr.strip()))
        if st.stdout.strip():
            return None
        lg = subprocess.run(["git", "log", "-1", "--format=%ct", "--", name], cwd=d, capture_output=True, text=True,
                            timeout=CMD_DEADLINE_S)
    except subprocess.TimeoutExpired:
        raise OSError("git did not answer inside %d s for %s" % (CMD_DEADLINE_S, name))
    if lg.returncode != 0:
        raise OSError("git log exited %d: %s" % (lg.returncode, lg.stderr.strip()))
    return int(lg.stdout.strip()) if lg.stdout.strip() else None


def readiness_files(mod, root=CONCEPTS):
    """-> the sorted paths of `mod`'s readiness lists, in any of their three forms (LIST_GLOBS)."""
    return sorted({p for g in LIST_GLOBS for p in glob.glob(os.path.join(root, mod, *g))})


def prime_git_times(paths):
    """Fill the commit times that `_git_time` would read for these paths, with one `git status` and one `git log` for all
    of them (18 `git` processes for 9 files, 1.0 s, measured 2026-12-11). A path that the one log does not reach is left
    to `_git_time`, which asks for it alone; a git that cannot answer fills nothing and `_git_time` says why."""
    paths = [p for p in paths if os.path.isfile(p)]
    if len(paths) < 2:
        return
    d = os.path.commonpath([os.path.dirname(p) for p in paths])
    rel = {os.path.relpath(p, d): p for p in paths}
    try:
        st = subprocess.run(["git", "-c", "status.relativePaths=true", "status", "--short", "--"] + list(rel), cwd=d,
                            capture_output=True, text=True, timeout=CMD_DEADLINE_S)
        if st.returncode != 0:
            return
        dirty = {ln[3:].strip().strip('"') for ln in st.stdout.splitlines()}
        clean = [r for r in rel if r not in dirty]
        if not clean:
            return
        # the newest commit that touches a path comes first (as `git log -1` gives it): each path keeps its first line
        lg = subprocess.run(["git", "log", "--relative", "--name-only", "--format=@%ct", "--"] + clean, cwd=d,
                            capture_output=True, text=True, timeout=CMD_DEADLINE_S)
    except (subprocess.TimeoutExpired, OSError):
        return
    if lg.returncode != 0:
        return
    found, when = {}, None
    for ln in lg.stdout.splitlines():
        if ln.startswith("@"):
            when = int(ln[1:])
        elif ln.strip() and ln not in found:
            found[ln] = when
    for r, t in found.items():
        p = rel.get(r)
        if p is not None and t is not None:
            s = os.stat(p)
            _GIT_TIMES[(p, s.st_mtime_ns, s.st_size)] = t


def newest_readiness(mod, root=CONCEPTS):
    """-> the path of `mod`'s newest readiness list in any of its three forms (LIST_GLOBS), or None when it has none.
    The one owner of "the readiness list of a mod" (page: the-newest-readiness-list-decides). Newest: the last commit
    of a clean tracked file, else the file time; a tie falls to the visit number, then the name. Raises OSError when
    the lists cannot be ordered."""
    files = readiness_files(mod, root)
    if len(files) < 2:
        return files[0] if files else None

    def key(p):
        t = _git_time(p)
        return (t if t is not None else os.path.getmtime(p),
                int((VISIT_RX.search(p) or [0, 0])[1]), os.path.basename(p))
    return max(files, key=key)


def parse(text):
    """'closed:<ITEM>' | 'ready:<Mod>' | 'cmd:<command>' -> the condition dict. Raises Refused."""
    kind, _c, rest = str(text or "").strip().partition(":")
    rest = rest.strip()
    if kind == "closed" and re.match(r"^[A-Z0-9_]+$", rest):
        return {"kind": "closed", "item": rest}
    if kind == "ready" and re.match(r"^[A-Za-z0-9_]+$", rest):
        return {"kind": "ready", "mod": rest}
    if kind == "cmd" and rest:
        return {"kind": "cmd", "cmd": rest}
    raise Refused("--end %r is not %s; nothing was written" % (text, FORMS))


def text_of(end):
    if not isinstance(end, dict):
        return "none set"
    return "%s:%s" % (end.get("kind"), end.get("item") or end.get("mod") or end.get("cmd"))


def check(end, root=CONCEPTS, items=None, runner=None):
    """-> (True | False | None, reading). None: could not look, with the cause."""
    k = (end or {}).get("kind")
    if k == "closed":
        if items is None:
            return None, "could not look: the ledger could not be read"
        it = items.get(end["item"])
        if it is None:
            return None, "could not look: %s is not on the ledger" % end["item"]
        st = getattr(it, "state", None)
        return (st in CLOSED), "%s: %s is %s" % ("true" if st in CLOSED else "false", end["item"], st)
    if k == "ready":
        try:
            newest = newest_readiness(end["mod"], root)
        except OSError as e:
            return None, "could not look: the readiness lists of %s cannot be ordered (%s)" % (end["mod"], e)
        if newest is None:
            return None, "could not look: no readiness list for %s" % end["mod"]
        try:
            with open(newest, encoding="utf-8") as f:
                ok = bool(READY_RX.search(f.read()))
        except (OSError, UnicodeError) as e:
            return None, "could not look: %s (%s)" % (os.path.basename(newest), type(e).__name__)
        return ok, "%s: %s %s" % ("true" if ok else "false", os.path.basename(newest), "reads READY" if ok else
                                  "does not read READY")
    if k == "cmd":
        run = runner or (lambda c: subprocess.run(c, shell=True, cwd=REPO, capture_output=True,
                                                  timeout=CMD_DEADLINE_S).returncode)
        try:
            rc = run(end["cmd"])
        except subprocess.TimeoutExpired:
            return None, "could not look: the command did not end inside %d s" % CMD_DEADLINE_S
        if rc in (0, 1):
            return rc == 0, "%s: exit %d" % ("true" if rc == 0 else "false", rc)
        return None, "could not look: exit %s" % rc
    if k == "unreadable":
        return None, "could not look: %s" % end.get("cause")
    return None, "none set"


def _end_of(row):
    try:
        ex = json.loads(row["extra"]) if row["extra"] else {}
    except (ValueError, TypeError) as e:     # an off whose condition cannot be read is never "none set"
        return {"kind": "unreadable", "cause": "its extra field is not JSON (%s)" % type(e).__name__}
    return ex.get("end") if isinstance(ex, dict) else None


def _age(t, now):
    if not isinstance(t, (int, float)):
        return "age?"
    s = max(0, now - t)
    return "%dm" % (s // 60) if s < 3600 else "%dh" % (s // 3600) if s < 86400 * 2 else "%dd" % (s // 86400)


def _his(row):
    return row["layer"] == "owner" or bool(row["said"])


def rows(now=None, root=CONCEPTS, items=None, runner=None):
    """-> one row per live switch: scope, layer, why, age, end, end_text, reading, his. Reads conditions; acts on nothing."""
    import control as C
    now = time.time() if now is None else now
    out = []
    for s in C.switches(now=now):
        a = C._q("SELECT ts FROM acts WHERE id=?", (s["act"],), one=True) if s["act"] else None
        end = _end_of(s)
        his = _his(s)
        if his:
            reading = "his: the program never lifts it"
        elif end is None:
            reading = "none set: the Conductor sets one"
        else:
            reading = check(end, root, items, runner)[1]
        import temporary_stop as TS     # its class: a Temporary Stop (four parts) or a standing hold (its rule)
        k = TS.kind(s)
        out.append({"scope": s["scope"], "layer": s["layer"], "why": s["why"], "age": _age(a["ts"] if a else None, now),
                    "end": end, "end_text": text_of(end), "reading": reading, "his": his, "kind": k,
                    "class": ("TEMPORARY STOP%s: %s" % (" DUE" if TS.due(s, now) else "",
                                                        TS.four_parts(TS._extra(s)["temporary_stop"])))
                    if k == "temporary" else ("STANDING HOLD: RULE: %s" % TS.rule_of(s)) if k == "standing"
                    else "UNCLASSED"})
    return out


def sweep(apply, now=None, root=CONCEPTS, items=None, runner=None):
    """Lift each control-layer off (not his) whose condition reads true. -> the rows, a lifted one with "lifted" and
    "undo". apply False: reads only."""
    import control as C
    now = time.time() if now is None else now
    out = []
    for s in C.switches(now=now):
        end = _end_of(s)
        r = {"scope": s["scope"], "end": end, "end_text": text_of(end), "why": s["why"]}
        if _his(s):
            r["reading"] = "his: the program never lifts it"
        elif end is None:
            r["reading"] = "none set"
        else:
            ok, r["reading"] = check(end, root, items, runner)
            if ok and apply and s["layer"] == "control":
                result = C.switch(s["scope"], False,
                                  "program lift: its end condition %s read %s (the off's reason was: %s)"
                                  % (text_of(end), r["reading"], s["why"]), per_ruling=RULING, now=now,
                                  expect_act=s["act"])
                if result.get("changed_since_read"):
                    r["reading"] = "the switch changed during the check"
                    out.append(r)
                    continue
                r["lifted"] = True
                r["undo"] = "undo: " + shlex.join(
                    ["pipe", "off", s["scope"], "--why", s["why"], "--end", text_of(end)]
                )
        out.append(r)
    return out


def safe_sweep(apply, now=None):
    """The tick's call: never raises. -> (rows, None) or (None, cause)."""
    try:
        import control as C
        items = None
        # only a closed: end reads the ledger; its replay took 1.25 s per 60 s tick (waste read 107, 2026-12-16).
        # A closed: off written between this scan and sweep's reads could not look, and the next tick lifts it.
        if any(not _his(s) and (_end_of(s) or {}).get("kind") == "closed"
               for s in C.switches(now=time.time() if now is None else now)):
            try:
                import fleet_mods
                _, w = fleet_mods.ledger()
                items = w.items
            except Exception:       # noqa: BLE001 - a closed: condition then reads could not look; nothing is lifted on it
                items = None
        return sweep(apply, now, items=items), None
    except Exception as e:      # noqa: BLE001
        return None, "could not look: %s: %s" % (type(e).__name__, e)


def page_lines(rs):
    """-> his page's lines: each off with its reason, age, end condition and its reading."""
    if rs is None or isinstance(rs, dict):
        return ["- Switched off: could not look (%s)" % ((rs or {}).get("could_not_look") or "the control store could not be read")]
    if not rs:
        return ["- Nothing is switched off."]
    return ["- `%s` off %s: %s · ends on: %s (%s)%s" % (r["scope"], r["age"], " ".join(str(r["why"]).split())[:140],  # cut-ok: page line
                                                       r["end_text"], r["reading"],
                                                       " · %s" % r["class"] if r.get("class") else "") for r in rs]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("show")
    s = sub.add_parser("sweep")
    s.add_argument("--apply", action="store_true")
    a = ap.parse_args(argv)
    try:
        import fleet_mods
        _, w = fleet_mods.ledger()
        items = w.items
    except Exception:       # noqa: BLE001
        items = None
    if a.cmd == "show":
        print("\n".join(page_lines(rows(items=items))))
        return 0
    for r in sweep(a.apply, items=items):
        print("%s  %s  %s%s" % (r["scope"], r["end_text"], r["reading"], ("  LIFTED; " + r["undo"]) if r.get("lifted") else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
