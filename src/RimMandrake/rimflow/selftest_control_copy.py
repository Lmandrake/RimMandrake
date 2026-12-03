#!/usr/bin/env python3
"""Selftest of control_copy.py, the git-only reader of the control store's copy (item
RIMMANDRAKE_CARRY_CONTROL_COPY_BY_GIT_TO_WORK_DESKTOP; page design/specs/2026-11-19-control-acts-export/boundary.md,
section "The copy in git and its reader"). One test per promise, each named for it. Temp stores and temp git repos
only: never the live store, never GitHub."""
import ast
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
FAILS = []
TMP = tempfile.mkdtemp(prefix="selftest-control-copy-")
os.environ["RM_CONTROL_DB"] = os.path.join(TMP, "unused.db")
os.environ["RM_CONTROL_MODS"] = "Graffiti,Cauldron,Pyrelands"
os.environ["RM_CONTROL_TICK_UNIT"] = ""
os.environ.pop("RM_CONTROL_SNAPSHOT", None)
import control as C  # noqa: E402
import control_snapshot as SNAP  # noqa: E402
import control_copy as CC  # noqa: E402

N = [0]


def check(ok, msg, got=None):
    print("%s %s%s" % ("ok  " if ok else "FAIL", msg, "" if ok or got is None else "  (got %r)" % (got,)))
    if not ok:
        FAILS.append(msg)


def pair(now=None):
    """-> (copy text, acts text) of a seeded store with an owner hold, a mod OFF and a timed item OFF."""
    N[0] += 1
    store = os.path.join(TMP, "s%d.db" % N[0])
    C.init(store, seed_settings=True)
    C.switch("mod:Graffiti", True, "the owner holds it", layer="owner", said="hold it", date="2026-12-03", p=store)
    C.switch("mod:Cauldron", True, "pipe off Cauldron", p=store)
    C.switch("item:SOME_ITEM", True, "a timed OFF", until=time.time() + 3600, p=store)
    acts = os.path.join(TMP, "a%d.jsonl" % N[0])
    C.export_acts(acts, p=store)
    with open(acts, encoding="utf-8") as f:
        acts_text = f.read()
    doc = SNAP.build(p=store, now=now)
    return json.dumps(doc, sort_keys=True, indent=1) + "\n", acts_text


def refused(snap_text, acts_text):
    try:
        CC.parse(snap_text, acts_text)
    except CC.CopyRefused as e:
        return str(e)
    return None


def t_copy_reads_whole():
    snap, acts = pair()
    v = CC.view(CC.parse(snap, acts))
    top = json.loads(acts.rstrip("\n").rsplit("\n", 1)[-1])["rev"]
    check(v["rev"] == top and v["held_mods"] == ["Cauldron", "Graffiti"] and v["owner_holds"] == ["Graffiti"]
          and v["off"] == ["item:SOME_ITEM"] and v["stops"] == [] and isinstance(v["advancing"], list),
          "a copy at the acts revision reads whole: owner hold and mod OFF held, the item OFF listed", v)


def t_refuses_a_copy_off_the_acts_revision():
    snap, acts = pair()
    short = "\n".join(acts.rstrip("\n").split("\n")[:-1]) + "\n"
    why = refused(snap, short)
    check(why is not None and "revision" in why, "a copy newer than the acts beside it is refused, naming both", why)
    doc = json.loads(snap)
    doc["rev"] -= 1
    why = refused(json.dumps(doc), acts)
    check(why is not None and "revision" in why, "a copy older than the acts beside it is refused", why)
    bad = acts.rstrip("\n").split("\n")
    bad[-1] = json.dumps(dict(json.loads(bad[-1]), rev=999))
    why = refused(snap, "\n".join(bad) + "\n")
    check(why is not None, "an acts file whose last line is not its own revision is refused", why)

    bad = acts.rstrip("\n").split("\n")
    bad[1] = json.dumps(dict(json.loads(bad[1]), rev=99))
    why = refused(snap, "\n".join(bad) + "\n")
    check(why is not None and "line 2" in why and "99" in why,
          "an incorrect interior revision is refused even when the last line matches the copy", why)


def t_refuses_a_malformed_copy():
    snap, acts = pair()
    doc = json.loads(snap)
    cases = {
        "not JSON": snap[: len(snap) // 2],
        "an old copy with no switch list": json.dumps({k: v for k, v in doc.items() if k != "switches"}),
        "another schema": json.dumps(dict(doc, schema=2)),
        "no settings": json.dumps(dict(doc, settings=None)),
        "an owner hold the setting lacks": json.dumps(dict(doc, owner_holds=dict(doc["owner_holds"], Pyrelands={}))),
        "an owner hold with no owner row": json.dumps(dict(doc, switches=[r for r in doc["switches"]
                                                                          if r["layer"] != "owner"])),
        "a malformed switch row": json.dumps(dict(doc, switches=doc["switches"] + [{"scope": 3}])),
        "no advancing list": json.dumps(dict(doc, advancing=None)),
        "an empty acts file": None,
    }
    for name, text in cases.items():
        why = refused(snap, "") if text is None else refused(text, acts)
        check(why is not None, "refused: %s" % name, why)
    empty = os.path.join(TMP, "empty_repo")
    os.makedirs(empty, exist_ok=True)
    try:
        CC.read_tree(empty)
        got = "read"
    except CC.CopyRefused as e:
        got = str(e)
    check(got != "read" and "snapshot.json" in got, "a tree with no copy is refused, never an empty hold list", got)


def t_a_timed_switch_ends_by_the_reader_clock():
    snap, acts = pair()
    doc = CC.parse(snap, acts)
    later = time.time() + 7200
    v = CC.view(doc, now=later)
    check(v["off"] == [] and v["held_mods"] == ["Cauldron", "Graffiti"],
          "a switch past its until is dropped by the reader's clock; untimed rows stay", v)


def t_no_network_code():
    """The reader runs on a machine whose endpoint security removes files with network code: standard library only,
    and no module that opens a socket, a process other than git, or the store."""
    with open(CC.__file__, encoding="utf-8") as f:
        tree = ast.parse(f.read())
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            mods.add((node.module or "").split(".")[0])
    allowed = {"argparse", "json", "math", "os", "subprocess", "sys", "time"}
    check(mods <= allowed, "control_copy imports only %s" % sorted(allowed), sorted(mods - allowed))
    with open(CC.__file__, encoding="utf-8") as f:
        src = f.read()
    for word in ("ssh", "socket", "urllib", "http", "fetch"):
        check(word not in src.replace("no fetch", "").replace("no network code, no ssh", ""),
              "control_copy's code names no %s" % word)


def git(repo, *a):
    r = subprocess.run(["git", "-C", repo] + list(a), capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError("git %s: %s" % (" ".join(a), r.stderr.strip()))
    return r.stdout.strip()


def t_check_exits():
    snap, acts = pair()
    repo = os.path.join(TMP, "repo")
    subprocess.run(["git", "init", "-q", "-b", "main", repo], check=True)
    git(repo, "config", "user.name", "Selftest")
    git(repo, "config", "user.email", "selftest@example.invalid")
    d = os.path.join(repo, os.path.dirname(CC.ACTS_REL))
    os.makedirs(d)
    with open(os.path.join(repo, CC.ACTS_REL), "w", encoding="utf-8") as f:
        f.write(acts)
    git(repo, "add", CC.ACTS_REL)
    git(repo, "commit", "-q", "-m", "acts only")
    with open(os.path.join(repo, CC.SNAPSHOT_REL), "w", encoding="utf-8") as f:
        f.write(snap)
    git(repo, "add", CC.SNAPSHOT_REL)
    git(repo, "commit", "-q", "-m", "with the copy")

    def cli(*args):
        r = subprocess.run([sys.executable, CC.__file__, "check", "--repo", repo] + list(args), capture_output=True,
                           text=True, timeout=60)
        return r.returncode, r.stdout.strip()
    code, out = cli()
    check(code == 0 and out.startswith("COPY rev ") and "held=Cauldron,Graffiti" in out,
          "check on a whole working tree: exit 0, one COPY line", (code, out))
    code, out = cli("--commit", "HEAD")
    check(code == 0 and out.startswith("COPY rev "), "check at a commit: exit 0", (code, out))
    code, out = cli("--commit", "HEAD~1")
    check(code == 1 and out.startswith("REFUSED: ") and "not in" in out, "a commit with no copy: exit 1, REFUSED",
          (code, out))
    code, out = cli("--commit", "no-such-ref")
    check(code == 2 and out.startswith("COULD NOT LOOK: "), "a commit git cannot read: exit 2, COULD NOT LOOK",
          (code, out))


def main():
    for t in (t_copy_reads_whole, t_refuses_a_copy_off_the_acts_revision, t_refuses_a_malformed_copy,
              t_a_timed_switch_ends_by_the_reader_clock, t_no_network_code, t_check_exits):
        print("== %s" % t.__name__)
        try:
            t()
        except Exception as e:      # noqa: BLE001
            import traceback
            traceback.print_exc()
            check(False, "%s raised %s: %s" % (t.__name__, type(e).__name__, e))
    shutil.rmtree(TMP, ignore_errors=True)
    if FAILS:
        print("FAILED %d: %s" % (len(FAILS), "; ".join(FAILS[:8])))
        return 1
    print("PASS selftest_control_copy")
    return 0


if __name__ == "__main__":
    sys.exit(main())
