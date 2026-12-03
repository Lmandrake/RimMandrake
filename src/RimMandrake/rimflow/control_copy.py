#!/usr/bin/env python3
"""control_copy.py — read the control store's copy in git on a machine that has git and nothing else.

Item RIMMANDRAKE_CARRY_CONTROL_COPY_BY_GIT_TO_WORK_DESKTOP; page design/specs/2026-11-19-control-acts-export/boundary.md
(section "The copy in git and its reader"; each promise has a test of its name in selftest_control_copy.py).

The acts export (control_acts_export.py, on Archmagi) lands `infrastructure/state/control/snapshot.json` in the same
commit as `infrastructure/state/control/acts.jsonl`: one whole copy of the store (settings, owner holds, every live
switch, the advancing list) at the revision of the last act in that file. This reader takes the two files of one tree
or one commit and gives the copy, or refuses it. It never gives an empty hold list for a copy it could not read.

Standard library only: no network code, no ssh, no sqlite, no import of control.py or control_snapshot.py, so it runs
on a git-only machine whose endpoint security removes files that hold network code.

    control_copy.py check                       the copy in this checkout's working tree
    control_copy.py check --commit origin/main  the copy at a commit (read with local `git show`; no fetch)
    control_copy.py check --repo <dir>          another checkout

Exit: 0 the copy reads whole (one line with its revision, holds, OFF switches and advancing list) · 1 REFUSED (the
copy is missing, malformed, or not at the revision of the acts file beside it; cause named) · 2 COULD NOT LOOK (git
could not read the commit; cause named).
"""
import argparse
import json
import math
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
ACTS_REL = "infrastructure/state/control/acts.jsonl"
SNAPSHOT_REL = "infrastructure/state/control/snapshot.json"
SCHEMA = 1
OK, REFUSED, BLIND = 0, 1, 2
# budget: danger=a hung local `git show` holds the reader's caller; ends no work: the caller reads COULD NOT LOOK and
# budget: takes nothing; 10x the slowest local git show measured here (under 1 s on a 3 GB clone)
GIT_S = 30


class CopyRefused(Exception):
    """The copy is missing, malformed or not at the acts file's revision: take nothing from it."""


class CouldNotLook(Exception):
    """git could not read the files at the named commit."""


def number(x):
    return type(x) in (int, float) and math.isfinite(x)


def _top_rev(acts_text):
    """-> the revision of the last act of `acts_text`, after checking that line n holds revision n. Refuses a file
    that the export could not have written."""
    lines = acts_text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    if not lines:
        raise CopyRefused("%s holds no act" % ACTS_REL)
    try:
        last = json.loads(lines[-1])
    except ValueError as e:
        raise CopyRefused("%s: its last line is not JSON: %s" % (ACTS_REL, e))
    rev = last.get("rev") if isinstance(last, dict) else None
    if type(rev) is not int or rev != len(lines) or last.get("id") != "ct_%06d" % len(lines):
        raise CopyRefused("%s: line %d holds revision %r, id %r" % (ACTS_REL, len(lines), rev,
                                                                   last.get("id") if isinstance(last, dict) else None))
    return rev


def switch_rows(doc):
    rows = doc.get("switches")
    if not isinstance(rows, list):
        raise CopyRefused("the copy has no list of switches")
    for r in rows:
        if (not isinstance(r, dict) or not isinstance(r.get("scope"), str) or not r["scope"]
                or not isinstance(r.get("layer"), str) or not (r.get("until") is None or number(r.get("until")))):
            raise CopyRefused("a switch row is malformed: %r" % (r,))
    return rows


def parse(snapshot_text, acts_text):
    """-> the copy as a dict, checked whole against the acts file of the same tree. Raises CopyRefused."""
    try:
        doc = json.loads(snapshot_text)
    except ValueError as e:
        raise CopyRefused("%s is not JSON: %s" % (SNAPSHOT_REL, e))
    if not isinstance(doc, dict) or doc.get("schema") != SCHEMA:
        raise CopyRefused("%s: schema %r, expected %d" % (SNAPSHOT_REL, doc.get("schema") if isinstance(doc, dict)
                                                          else type(doc).__name__, SCHEMA))
    rev = doc.get("rev")
    if type(rev) is not int or rev < 0:
        raise CopyRefused("the copy has no revision: %r" % (rev,))
    top = _top_rev(acts_text)
    if rev != top:
        raise CopyRefused("the copy is at revision %d and the acts file beside it at %d: not one export" % (rev, top))
    if not number(doc.get("sent_at")):
        raise CopyRefused("the copy has no export time")
    settings = doc.get("settings")
    if not isinstance(settings, dict):
        raise CopyRefused("the copy has no settings")
    holds = settings.get("owner_holds.mods")
    if not isinstance(holds, list) or not all(isinstance(h, dict) and isinstance(h.get("mod"), str) and h["mod"]
                                              for h in holds):
        raise CopyRefused("the copy's setting owner_holds.mods is missing or malformed")
    owner = doc.get("owner_holds")
    # both come from the owner rows of one read; a timed owner row past its `until` leaves `owner_holds` alone
    if not isinstance(owner, dict) or not set(owner) <= {h["mod"] for h in holds}:
        raise CopyRefused("the copy's owner holds disagree with its setting owner_holds.mods")
    adv = doc.get("advancing")
    if not isinstance(adv, list) or not all(isinstance(m, str) and m for m in adv):
        raise CopyRefused("the copy's advancing list is missing or malformed")
    if not isinstance(settings.get("mod_pipeline.advancing"), list):
        raise CopyRefused("the copy's setting mod_pipeline.advancing is missing")
    rows = switch_rows(doc)
    owner_rows = {r["scope"][4:] for r in rows if r["scope"].startswith("mod:") and r["layer"] == "owner"}
    if not set(owner) <= owner_rows:
        raise CopyRefused("an owner hold of the copy has no owner switch row: %s" % sorted(set(owner) - owner_rows))
    if not (doc.get("last_act_at") is None or number(doc["last_act_at"])):
        raise CopyRefused("the copy's last_act_at is malformed")
    return doc


def live(row, now):
    return row.get("until") is None or row["until"] > now


def view(doc, now=None):
    """-> what binds a starter of work, read from a parsed copy at `now` (default: this clock):
    held_mods (every mod with a live switch of any layer: owner holds and `./pipe off <Mod>`), owner_holds, stops
    (live `all` switches), off (every other live switch scope), advancing, rev, exported_at, last_act_at."""
    now = time.time() if now is None else now
    rows = [r for r in switch_rows(doc) if live(r, now)]
    return {
        "rev": doc["rev"],
        "exported_at": doc["sent_at"],
        "last_act_at": doc.get("last_act_at"),
        "held_mods": sorted({r["scope"][4:] for r in rows if r["scope"].startswith("mod:")}),
        "owner_holds": sorted(doc["owner_holds"]),
        "stops": [r for r in rows if r["scope"] == "all"],
        "off": sorted({r["scope"] for r in rows if r["scope"] != "all" and not r["scope"].startswith("mod:")}),
        "advancing": list(doc["advancing"]),
    }


def read_tree(repo=REPO):
    """-> the parsed copy of the working tree of `repo`. Raises CopyRefused."""
    texts = []
    for rel in (SNAPSHOT_REL, ACTS_REL):
        try:
            with open(os.path.join(repo, rel), encoding="utf-8", newline="") as f:
                texts.append(f.read())
        except OSError as e:
            raise CopyRefused("%s: %s" % (rel, e))
    return parse(*texts)


def read_commit(commit, repo=REPO):
    """-> the parsed copy at `commit` of `repo`, read with local `git show`. Raises CopyRefused or CouldNotLook."""
    texts = []
    for rel in (SNAPSHOT_REL, ACTS_REL):
        try:
            r = subprocess.run(["git", "-C", repo, "show", "%s:%s" % (commit, rel)], capture_output=True,
                               timeout=GIT_S)
        except (OSError, subprocess.TimeoutExpired) as e:
            raise CouldNotLook("git show %s:%s: %s" % (commit, rel, e))
        if r.returncode:
            err = r.stderr.decode("utf-8", "replace").strip()
            if "does not exist in" in err or "exists on disk, but not in" in err:
                raise CopyRefused("%s is not in %s" % (rel, commit))
            raise CouldNotLook("git show %s:%s exited %d: %s" % (commit, rel, r.returncode, err[-300:]))  # cut-ok: message
        texts.append(r.stdout.decode("utf-8"))
    return parse(*texts)


def line(v):
    stops = ", ".join("%s (%s layer, act %s)" % (s["scope"], s["layer"], s.get("act")) for s in v["stops"]) or "none"
    return ("COPY rev %d exported %s: held=%s; stops=%s; advancing=%s"
            % (v["rev"], time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(v["exported_at"])),
               ",".join(v["held_mods"]) or "none", stops, ",".join(v["advancing"]) or "none"))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="read the copy and print one line")
    c.add_argument("--repo", default=REPO)
    c.add_argument("--commit", help="read the copy at this commit (local git show) instead of the working tree")
    o = ap.parse_args(argv)
    try:
        doc = read_commit(o.commit, o.repo) if o.commit else read_tree(o.repo)
        print(line(view(doc)))
        return OK
    except CopyRefused as e:
        print("REFUSED: %s" % e)
        return REFUSED
    except CouldNotLook as e:
        print("COULD NOT LOOK: %s" % e)
        return BLIND


if __name__ == "__main__":
    sys.exit(main())
