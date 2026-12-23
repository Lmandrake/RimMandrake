#!/usr/bin/env python3
"""Archmagi-to-SteveDesktop whole-copy snapshot of the control store (RIMMANDRAKE_PUSH_STORE_SNAPSHOT_TO_STEVEDESKTOP_STALE_STOPS).

Archmagi's control store is the single authority for settings, owner holds and the advancing queue.
At each act and each minute, `control_snapshot.py push` sends SteveDesktop ONE whole JSON file holding every
declared setting, the store's revision, the send timestamp, owner holds, mod switches and advancing mods,
written via temp file + fsync + atomic rename so no reader ever sees half a copy.

On SteveDesktop, settings and hold readers read ONLY this copy (while SteveDesktop's own local control.db
continues to record SteveDesktop's local run admissions). When the copy is missing, unreadable, malformed or
older than STALE_COPY_S (180 s), readers raise SettingUnreadable naming the age of the copy, and the test lane
starts no new work. Never falls back to stale values or defaults.

Deterministic Python only.
"""
import argparse
from contextlib import closing, contextmanager
import hashlib
import json
import math
import os
from pathlib import Path
import shlex
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import control as C
import game_names
import control_settings as S

# budget: danger=SteveDesktop acts on stale holds or switches after Archmagi stops pushing; ends no work: test lane stops new work until a fresh copy lands
STALE_COPY_S = 180
# budget: danger=hung ssh holds snapshot push; ends no work: send reads UNMEASURED and the next minute pushes again (at least 10x longest measured ssh: 29.98 s on 2026-12-04, when 11 pushes also hit the old 30 s deadline with SteveDesktop at load 20)
SEND_DEADLINE_S = 300
SCHEMA_VERSION = 1
REMOTE_HOST = "stevedesktop-wsl"
DEFAULT_SNAPSHOT_PATH = os.path.expanduser("~/.local/state/rimmandrake/control/snapshot.json")
DEFAULT_REMOTE_PATH = "~/.local/state/rimmandrake/control/snapshot.json"
DEFAULT_READING_PATH = os.path.expanduser("~/.local/state/rimmandrake/control/snapshot_push.json")

_REMOTE_WRITE_PY = (
    "import json, os, sys, tempfile\n"
    "dest = os.path.expanduser(sys.argv[1])\n"
    "os.makedirs(os.path.dirname(os.path.abspath(dest)), exist_ok=True)\n"
    "raw = sys.stdin.buffer.read()\n"
    'doc = json.loads(raw.decode("utf-8"))\n'
    'if not isinstance(doc, dict) or doc.get("schema") != 1 or "rev" not in doc or "sent_at" not in doc:\n'
    '    raise ValueError("invalid snapshot payload")\n'
    'fd, tmp = tempfile.mkstemp(prefix=".snapshot.", dir=os.path.dirname(os.path.abspath(dest)))\n'
    "try:\n"
    '    with os.fdopen(fd, "wb") as f:\n'
    "        f.write(raw)\n"
    "        f.flush()\n"
    "        os.fsync(f.fileno())\n"
    "    os.replace(tmp, dest)\n"
    "    dfd = os.open(os.path.dirname(os.path.abspath(dest)), os.O_RDONLY)\n"
    "    try:\n"
    "        os.fsync(dfd)\n"
    "    finally:\n"
    "        os.close(dfd)\n"
    "except BaseException:\n"
    "    if os.path.exists(tmp):\n"
    "        os.unlink(tmp)\n"
    "    raise\n"
    'print(json.dumps({"ok": True, "bytes": len(raw), "rev": doc["rev"], "dest": dest}))\n'
)


def is_stevedesktop():
    """True when running on SteveDesktop (hostname or RM_HOST), never on Archmagi."""
    raw = os.environ.get("RM_HOST")
    if raw is None:
        raw = socket.gethostname()
    host = raw.strip().lower()
    return host.startswith("stevedesktop") or host == "steve" or host in [n.lower() for n in game_names.names_on("stevedesktop")]


def snapshot_path():
    """Path to the local snapshot copy on SteveDesktop (or RM_CONTROL_SNAPSHOT override)."""
    return os.environ.get("RM_CONTROL_SNAPSHOT") or DEFAULT_SNAPSHOT_PATH


def use_snapshot():
    """True when settings/holds readers should read the pushed snapshot copy instead of local control.db."""
    if os.environ.get("RM_CONTROL_SNAPSHOT"):
        return True
    return is_stevedesktop() and not C.test_process()


def _refusal(decl, row):
    """-> None when this code's declaration accepts the stored value of `row`, else why it refuses it."""
    try:
        decl.value_type.checked(json.loads(row["value"]))
    except (ValueError, TypeError, OverflowError) as exc:
        return "%s: %s" % (decl.name, exc)
    return None


def _from_rows(decl, rows, conn):
    """S._stored on the rows that build already loaded: the same value, with no further query per setting
    (waste read 84: two statements per declaration on each 1-minute push)."""
    if decl.name in S.SETTING_ALIASES:
        source, factor = S.SETTING_ALIASES[decl.name]
        return _from_rows(S._declaration(source), rows, conn) * factor
    if decl.name == "owner_holds.mods":
        return S._owner_holds_from_switches(conn)
    return S._decode(decl, rows[decl.name])


def build(p=None, *, now=None):
    """Build one whole snapshot dict from a single SQLite snapshot transaction on Archmagi's store."""
    ts = float(time.time() if now is None else now)
    try:
        with closing(C.read(p, timeout=S.READ_WAIT_S)) as conn:
            conn.execute("BEGIN")
            rev = C.rev(conn)
            settings_map = {}
            if S._settings_table(conn):
                rows = {r["name"]: r for r in conn.execute("SELECT name, value, rev, act FROM settings")}
                for name, decl in sorted(S.DECLARATIONS.items()):
                    source = S.SETTING_ALIASES.get(name, (name, 1))[0]
                    if source in rows and _refusal(S.DECLARATIONS.get(source, decl), rows[source]) is None:
                        settings_map[name] = _from_rows(decl, rows, conn)
                # This sender runs the tip-check pointer's code, which can be older than the code that declared or
                # widened a row: such a row goes as stored, and each reader's own declaration validates it
                # (snapshot_settings). Leaving it out kept new steps' rows from SteveDesktop, and validating it here
                # stopped every copy (item RIMMANDRAKE_SEND_UNDECLARED_STORE_ROWS_PAST_OLD_SENDER).
                for name, r in rows.items():
                    if name not in settings_map:
                        settings_map[name] = json.loads(r["value"])
            qrows = C._queue_rows(conn)
            base_adv = settings_map.get("mod_pipeline.advancing")
            advancing = (C._queue_order(qrows, [C.key(m) for m in base_adv])
                         if (qrows and isinstance(base_adv, list)) else list(base_adv) if isinstance(base_adv, list) else [])
            owner_holds = {}
            mod_switches = {}
            for r in conn.execute("SELECT * FROM switches WHERE scope LIKE 'mod:%'"):
                if r["until"] is not None and r["until"] <= ts:
                    continue
                mod = r["scope"][4:]
                extra = json.loads(r["extra"]) if r["extra"] else {}
                if r["layer"] == "owner":
                    entry = {"mod": mod, "date": r["date"] or "", "said": r["said"] or r["why"], "store": True}
                    if extra.get("design_allowed"):
                        entry["design_allowed"] = extra["design_allowed"]
                    owner_holds[mod] = entry
                else:
                    entry = {"mod": mod, "date": (r["at_pacific"] or "")[:10], "said": r["why"],
                             "control": True, "act": r["act"], "at_pacific": r["at_pacific"]}
                    if extra.get("design_ok"):
                        entry["design_ok"] = True
                    mod_switches[mod] = entry
            if "owner_holds.mods" in settings_map:
                settings_map["owner_holds.mods"] = S._owner_holds_from_switches(conn)
            all_off = [dict(r) for r in conn.execute("SELECT scope, layer, why, said, date, until, act, at_pacific "
                                                     "FROM switches WHERE scope='all'")
                       if r["until"] is None or r["until"] > ts]
            # every live switch of every scope, with its `until`, so a reader on another machine can drop a timed
            # switch by its own clock (control_copy.py)
            switches = [dict(r) for r in conn.execute("SELECT scope, layer, why, said, date, until, act, at_pacific, "
                                                      "extra FROM switches ORDER BY scope, layer")
                        if r["until"] is None or r["until"] > ts]
            top = conn.execute("SELECT ts FROM acts ORDER BY rev DESC LIMIT 1").fetchone()
    except (S.SettingUnreadable, S.SettingMissing):
        raise
    except (C.Unreadable, sqlite3.Error, ValueError) as exc:
        cause = C._err(exc) if isinstance(exc, sqlite3.Error) else str(exc)
        raise S.SettingUnreadable(f"snapshot build: {cause}") from exc
    return {
        "schema": SCHEMA_VERSION,
        "rev": rev,
        "sent_at": ts,
        "sent_at_utc": C.utc(ts),
        "source_host": socket.gethostname(),
        "settings": settings_map,
        "owner_holds": owner_holds,
        "mod_switches": mod_switches,
        "all_switches": all_off,
        "switches": switches,
        "last_act_at": top["ts"] if top else None,
        "advancing": advancing,
    }


def write_local(payload, dest):
    """Write `payload` atomically to `dest` via temp file + fsync + os.replace."""
    dest_p = Path(dest).expanduser().resolve()
    dest_p.parent.mkdir(parents=True, exist_ok=True)
    raw = (json.dumps(payload, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")
    fd, tmp = tempfile.mkstemp(prefix=".snapshot.", dir=str(dest_p.parent))
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, str(dest_p))
        dfd = os.open(str(dest_p.parent), os.O_RDONLY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise
    return len(raw)


def _record_reading(rec, reading_path=None):
    rp = reading_path or os.environ.get("RM_CONTROL_SNAPSHOT_READING") or DEFAULT_READING_PATH
    try:
        write_local(rec, rp)
    except OSError:
        pass


@contextmanager
def _push_lock(host, remote_path, reading_path=None):
    """Serialize concurrent pushes to the same destination so an older build never overwrites a newer revision."""
    rp = Path(reading_path or os.environ.get("RM_CONTROL_SNAPSHOT_READING") or DEFAULT_READING_PATH).expanduser()
    rp.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(f"{host}\0{remote_path}".encode("utf-8")).hexdigest()[:16]
    lock_file = rp.parent / f".push-{digest}.lock"
    # fcntl here, not at the top: the reader of the copy also runs under Windows python (modcheck as python.exe on
    # SteveDesktop), which has no fcntl; only Archmagi's Linux push takes this lock (HARNESS_REPAIR_CAUSE_4E52E202_3)
    import fcntl
    with open(lock_file, "a+", encoding="utf-8") as lf:
        fcntl.flock(lf.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lf.fileno(), fcntl.LOCK_UN)


def push(p=None, *, host=REMOTE_HOST, remote_path=DEFAULT_REMOTE_PATH, runner=None,
         now=None, deadline_s=SEND_DEADLINE_S, reading_path=None):
    """Build one whole snapshot from Archmagi's store and push it atomically over SSH to SteveDesktop."""
    with _push_lock(host, remote_path, reading_path=reading_path):
        started = time.monotonic()
        payload = build(p=p, now=now)
        raw = (json.dumps(payload, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")
        remote_cmd = f"python3 -c {shlex.quote(_REMOTE_WRITE_PY)} {shlex.quote(remote_path)}"
        cmd = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", host, remote_cmd]
        run_fn = subprocess.run if runner is None else runner
        try:
            # budget: danger=hung ssh holds snapshot push; ends no work: next minute sends again (SEND_DEADLINE_S above)
            res = run_fn(cmd, input=raw, capture_output=True, timeout=deadline_s)
        except subprocess.TimeoutExpired:
            rec = {"verdict": "UNMEASURED", "cause": f"ssh push timed out after {deadline_s}s",
                   "rev": payload["rev"], "sent_at": payload["sent_at"], "sent_at_utc": payload["sent_at_utc"],
                   "host": host, "remote_path": remote_path}
            _record_reading(rec, reading_path)
            return rec
        except OSError as exc:
            rec = {"verdict": "UNMEASURED", "cause": f"ssh push failed: {exc}",
                   "rev": payload["rev"], "sent_at": payload["sent_at"], "sent_at_utc": payload["sent_at_utc"],
                   "host": host, "remote_path": remote_path}
            _record_reading(rec, reading_path)
            return rec
        elapsed_ms = round((time.monotonic() - started) * 1000.0, 1)
        if res.returncode != 0:
            err = (res.stderr.decode("utf-8", errors="replace") if isinstance(res.stderr, bytes) else str(res.stderr or "")).strip()
            rec = {"verdict": "UNMEASURED", "cause": f"ssh exit {res.returncode}: {err}",
                   "rev": payload["rev"], "sent_at": payload["sent_at"], "sent_at_utc": payload["sent_at_utc"],
                   "host": host, "remote_path": remote_path, "elapsed_ms": elapsed_ms}
            _record_reading(rec, reading_path)
            return rec
        rec = {
            "verdict": "pushed",
            "rev": payload["rev"],
            "sent_at": payload["sent_at"],
            "sent_at_utc": payload["sent_at_utc"],
            "host": host,
            "remote_path": remote_path,
            "bytes": len(raw),
            "settings_count": len(payload["settings"]),
            "owner_holds_count": len(payload["owner_holds"]),
            "elapsed_ms": elapsed_ms,
        }
        _record_reading(rec, reading_path)
        return rec


def notify_act(p=None):
    """Best-effort async push after a live act on Archmagi. Never runs in tests or on SteveDesktop."""
    if C.test_process() or is_stevedesktop() or not C.is_live(p):
        return False
    if os.environ.get("RM_CONTROL_SNAPSHOT_NO_AUTO") == "1":
        return False
    try:
        subprocess.Popen(
            [sys.executable, os.path.abspath(__file__), "push"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
            start_new_session=True,
        )
        return True
    except OSError as exc:
        cause = f"spawn snapshot push failed: {exc}"
        _record_reading({"verdict": "UNMEASURED", "cause": cause})
        print(f"control_snapshot: {cause}", file=sys.stderr)
        return cause


def read_copy(path=None, *, now=None, max_age_s=STALE_COPY_S):
    """Read and validate the snapshot copy on SteveDesktop. Raises SettingUnreadable naming the age when missing,
    unreadable, malformed, or older than max_age_s."""
    p = Path(path or snapshot_path()).expanduser()
    if not p.is_file():
        raise S.SettingUnreadable(f"control snapshot missing: {p} (no copy from Archmagi; new work stopped)")
    try:
        doc = json.loads(p.read_text(encoding="utf-8"), object_pairs_hook=S._unique_keys)
    except (OSError, ValueError) as exc:
        raise S.SettingUnreadable(f"control snapshot unreadable: {p}: {exc}") from exc
    if not isinstance(doc, dict) or doc.get("schema") != SCHEMA_VERSION:
        raise S.SettingUnreadable(f"control snapshot invalid schema in {p}: expected {SCHEMA_VERSION}")
    sent_at = doc.get("sent_at")
    rev = doc.get("rev")
    if type(rev) is not int or rev < 0 or type(sent_at) not in (int, float) or not math.isfinite(sent_at):
        raise S.SettingUnreadable(f"control snapshot missing rev or sent_at in {p}")
    if not isinstance(doc.get("settings"), dict):
        raise S.SettingUnreadable(f"control snapshot missing or invalid settings in {p}")
    for field, holds in (("owner_holds", doc.get("owner_holds")), ("mod_switches", doc.get("mod_switches", {}))):
        if not isinstance(holds, dict) or any(not isinstance(row, dict) for row in holds.values()):
            raise S.SettingUnreadable(f"control snapshot missing or invalid {field} in {p}")
    ts = float(time.time() if now is None else now)
    age = ts - float(sent_at)
    if age > max_age_s:
        raise S.SettingUnreadable(
            f"control snapshot stale: age {age:.0f}s exceeds {max_age_s}s "
            f"(rev {rev}, sent {doc.get('sent_at_utc') or '?'}, path {p}); no new work starts until a fresh copy lands"
        )
    return doc


def snapshot_setting(name, *, path=None, now=None, max_age_s=STALE_COPY_S):
    """Read and type-check one declared setting from the snapshot copy."""
    decl = S._declaration(name)
    doc = read_copy(path=path, now=now, max_age_s=max_age_s)
    if decl.name not in doc["settings"]:
        raise S._missing(decl)
    try:
        return decl.value_type.checked(doc["settings"][decl.name])
    except (ValueError, TypeError, OverflowError) as exc:
        raise S.SettingUnreadable(f"{decl.name}: invalid snapshot value: {exc}") from exc


def snapshot_settings(names, *, path=None, now=None, max_age_s=STALE_COPY_S, doc=None):
    """Read several declared settings from one validated snapshot copy."""
    decls = [S._declaration(n) for n in names]
    if doc is None:
        doc = read_copy(path=path, now=now, max_age_s=max_age_s)
    out = {}
    for decl in decls:
        if decl.name not in doc["settings"]:
            raise S._missing(decl)
        try:
            out[decl.name] = decl.value_type.checked(doc["settings"][decl.name])
        except (ValueError, TypeError, OverflowError) as exc:
            raise S.SettingUnreadable(f"{decl.name}: invalid snapshot value: {exc}") from exc
    return out


def snapshot_holds(*, path=None, now=None, max_age_s=STALE_COPY_S):
    """-> {mod: hold-shaped row} combining owner_holds and mod_switches from the validated snapshot copy."""
    doc = read_copy(path=path, now=now, max_age_s=max_age_s)
    out = {}
    for mod, row in (doc.get("mod_switches") or {}).items():
        if isinstance(row, dict):
            out[C.key(mod)] = dict(row)
    for mod, row in (doc.get("owner_holds") or {}).items():
        if isinstance(row, dict):
            out[C.key(mod)] = dict(row)
    return out


def snapshot_advancing(*, path=None, now=None, max_age_s=STALE_COPY_S, doc=None):
    """-> advancing mod list from the validated snapshot copy."""
    if doc is None:
        doc = read_copy(path=path, now=now, max_age_s=max_age_s)
    if "mod_pipeline.advancing" not in doc["settings"]:
        raise S._missing(S._declaration("mod_pipeline.advancing"))
    adv = doc.get("advancing")
    if not isinstance(adv, list):
        raise S.SettingUnreadable("control snapshot: advancing is not a list")
    return [C.key(m) for m in adv]


def check_fresh(*, path=None, now=None, max_age_s=STALE_COPY_S):
    """-> (ok, detail). Non-raising freshness check for test-lane admission."""
    try:
        doc = read_copy(path=path, now=now, max_age_s=max_age_s)
    except (S.SettingUnreadable, S.SettingMissing) as exc:
        return False, str(exc)
    ts = float(time.time() if now is None else now)
    age = max(0.0, ts - float(doc["sent_at"]))
    return True, f"fresh (rev {doc['rev']}, age {age:.0f}s <= {max_age_s}s)"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Push or inspect the Archmagi -> Guardian control store snapshot.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_push = sub.add_parser("push")
    p_push.add_argument("--host", default=REMOTE_HOST)
    p_push.add_argument("--remote-path", default=DEFAULT_REMOTE_PATH)
    p_push.add_argument("--db", default=None)
    p_check = sub.add_parser("check")
    p_check.add_argument("--path", default=None)
    p_show = sub.add_parser("show")
    p_show.add_argument("--path", default=None)
    args = ap.parse_args(argv)
    if args.cmd == "push":
        try:
            rec = push(p=args.db, host=args.host, remote_path=args.remote_path)
        except (S.SettingUnreadable, C.Unreadable) as exc:
            print(f"UNMEASURED: {exc}", file=sys.stderr)
            return 3
        print(json.dumps(rec, sort_keys=True))
        return 0 if rec.get("verdict") == "pushed" else 4
    if args.cmd == "check":
        ok, detail = check_fresh(path=args.path)
        print(("FRESH: " if ok else "STALE/STOP: ") + detail)
        return 0 if ok else 3
    try:
        doc = read_copy(path=args.path)
    except S.SettingUnreadable as exc:
        print(f"UNREADABLE: {exc}", file=sys.stderr)
        return 3
    print(json.dumps(doc, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
