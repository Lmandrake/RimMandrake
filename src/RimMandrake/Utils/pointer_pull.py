#!/usr/bin/env python3
"""Copy the project's last-verified pointer from the machine that runs the tip check, then sync this machine's runner
clone.

Page: design/specs/2026-12-04-test-time-budgets/boundary.md (pointer_pull_copies_the_project_pointer). Item
RIMMANDRAKE_INSTALL_TEST_BUDGETS_ON_STEVEDESKTOP_DOOR_STILL_FULL.

One tip check runs for the project, on Archmagi (rm-tip-check). Another machine (SteveDesktop) reads that check's
pointer: this program copies the pointer, the reading, the red record and the catch log from the source machine's
`<RM_ROOT>/tip-check/` into this machine's, over ssh. The runners record is never copied: each machine records its own
runner clone, and the guard (verified_pointer.guarding) needs a runner of this machine synced to the pointer.

A source that cannot be read, or a pointer or reading that does not parse, copies nothing: the local copy then ages, and
after POINTER_FRESH_S the door of this machine keeps its budget and reports that the pointer does not guard
(door_keeps_its_budget_when_the_pointer_is_stale).

    pointer_pull.py pull --from <ssh host> [--remote-root DIR]       copy the files into this machine's RM root
    pointer_pull.py run --from <ssh host> --runner <clone> [...]     pull, then verified_pointer.py sync <clone>
                                                                     (what rm-verified-pointer runs)

Exit: 0 done; 3 could not look (nothing copied; `run` still syncs); else the sync's exit code.
"""
import argparse
import datetime
import json
import os
import shlex
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

TIP_DIR = "tip-check"
REQUIRED = ("pointer.json", "reading.json")        # both parse as objects, or nothing is copied
OPTIONAL = ("state.json", "record.jsonl")          # the reds on main (door_skips_red_on_main), the tip catches (the record)
PULLED_REL = os.path.join(TIP_DIR, "pulled.json")  # this machine's stamp of its last good pull: the unit's reading
# budget: danger=a hung ssh (the source asleep, a half-open link) holds the unit, so the runner clone is not synced;
# budget: longest=0.33 s measured (ssh SteveDesktop -> archmagi-wsl, four reads, 2026-12-04); ends only this pull: the copy ages
SSH_S = 60


def rm_root():
    import verified_pointer as VP
    return VP.rm_root()


def _now_iso():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def _fetch(host, path, runner):
    """-> (bytes, None), (None, 'absent'), or (None, why)."""
    argv = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", host, "cat", "--", shlex.quote(path)]
    try:
        r = runner(argv, capture_output=True, timeout=SSH_S, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return None, "ssh %s timed out after %d s" % (host, SSH_S)
    except OSError as e:
        return None, "ssh %s: %s" % (host, e)
    if r.returncode == 0:
        return r.stdout, None
    err = (r.stderr or b"").decode(errors="replace").strip()
    if r.returncode == 1 and "No such file" in err:
        return None, "absent"
    return None, "ssh %s exited %d: %s" % (host, r.returncode, err)


def _object(data, name):
    try:
        doc = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as e:
        return "%s does not parse: %s" % (name, e)
    if not isinstance(doc, dict):
        return "%s is not an object" % name
    if name == "pointer.json" and not isinstance(doc.get("sha"), str):
        return "pointer.json holds no sha"
    return None


def _write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp-", dir=os.path.dirname(path))
    with os.fdopen(fd, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


def pull(host, root=None, remote_root=None, runner=subprocess.run):
    """Copy the tip check's files from `host` into this machine's RM root. -> (copied names, None) or ([], why)."""
    root = root or rm_root()
    remote_root = remote_root or root
    got = {}
    for name in REQUIRED + OPTIONAL:
        data, why = _fetch(host, os.path.join(remote_root, TIP_DIR, name), runner)
        if data is None:
            if name in REQUIRED or why != "absent":
                return [], "could not read %s from %s (%s): nothing copied" % (name, host, why)
            continue
        if name.endswith(".json"):
            bad = _object(data, name)
            if bad:
                return [], "%s from %s: nothing copied" % (bad, host)
        got[name] = data
    for name in REQUIRED + OPTIONAL:          # the pointer first, so a reading is never newer than its pointer here
        if name in got:
            _write(os.path.join(root, TIP_DIR, name), got[name])
    _write(os.path.join(root, PULLED_REL), json.dumps(
        {"at": _now_iso(), "from": host, "copied": sorted(got)}, indent=1, sort_keys=True).encode())
    return sorted(got), None


def run(host, clone, root=None, remote_root=None, runner=subprocess.run, sync=None, say=print):
    """pull, then sync the runner clone (even when the pull failed: the data stays fresh, the stale pointer ages out)."""
    copied, why = pull(host, root, remote_root, runner)
    say("pointer_pull: %s" % (why or "copied %s from %s" % (", ".join(copied), host)))
    if sync is None:
        import verified_pointer as VP
        sync = VP.sync
    rc, last = sync(clone, root=root, say=say)
    if rc:
        return rc
    return 3 if why else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("pull", "run"):
        p = sub.add_parser(name)
        p.add_argument("--from", dest="host", required=True, help="the ssh host that runs the tip check")
        p.add_argument("--remote-root", help="its RM root (default: the same path as here)")
        if name == "run":
            p.add_argument("--runner", required=True, help="this machine's marked runner clone")
    a = ap.parse_args(argv)
    if a.cmd == "pull":
        copied, why = pull(a.host, remote_root=a.remote_root)
        print("pointer_pull: %s" % (why or "copied %s from %s" % (", ".join(copied), a.host)))
        return 3 if why else 0
    return run(a.host, a.runner, remote_root=a.remote_root)


if __name__ == "__main__":
    sys.exit(main())
