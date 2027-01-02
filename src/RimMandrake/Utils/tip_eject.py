#!/usr/bin/env python3
"""The tip check ejects a break: one revert commit of the breaking commit on origin/main, made by plumbing (no working
tree), tested by the tip check before it lands, landed under the door's push lock with the door's push hooks, rebased
and retried while origin moves, never forced. The tip check (tip_check.py) decides when; this module holds the parts.

Page: design/specs/2026-12-04-test-time-budgets/boundary.md (tip_check_ejects_a_break,
tip_check_ejects_only_a_clean_green_revert, tip_check_never_reverts_its_own_revert, tip_check_ejects_a_commit_once_a_day,
one_setting_restores_the_hold). Design: design/specs/2026-12-09-pointer-ejects-a-break/design.md (0.2.0, part 1).

    tip_eject.py show            the ejection setting and the ejections of the last 24 hours
    tip_eject.py on | off        write the ejection setting (off: a new red holds the pointer, as before the design)

Setting: <RM_ROOT>/tip-check/eject.json ({"on": false} restores the hold). Absent: on. Unreadable: off.
Record: <RM_ROOT>/tip-check/ejections.jsonl, one line per landed ejection.
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import publish as P                # noqa: E402

SETTING_REL = os.path.join("tip-check", "eject.json")
EJECTIONS_REL = os.path.join("tip-check", "ejections.jsonl")
TRAILER = "Tip-check-ejects"     # a revert the tip check made names the commit it reverts with this trailer
# budget: danger=a worker that lands the same break again in a loop, ejected and re-landed without end; ends no work:
# the second red of the same commit and check inside it falls back to the hold (the design's 24-hour rule, 2026-12-09)
ONCE_S = 24 * 3600
KEEP = ("infrastructure/state/",)  # the ledger, item prose and queue: append-only records, never reverted
SUBJECT_ITEM_RX = re.compile(r"^([A-Z][A-Z0-9]*(?:_[A-Z0-9]+){2,})\b")
_EXPLICIT_PROVENANCE = ("made-in-unit", "made-in-session", "claude-session", "run")
_TRAILER_RX = re.compile(r"^(Made-in-unit|Made-in-session|Claude-Session|Run):\s*([A-Za-z0-9._:/-]+)\s*$", re.I)
_BODY_RUN_UNIT_RX = re.compile(r"\bRun:\s*(rm-[A-Za-z0-9._-]+)")
# budget: danger=grouping separate publishes from the same long-lived session or role unit would revert a later fix;
# ends no work: commits outside this committer-timestamp window are not grouped (analysis.md measured 5 s for a
# multi-commit ./publish replay under push_lock; 30 s leaves 6x margin without crossing separate publishes)
COLANDED_WINDOW_S = 30


def _now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def rm_root():
    return os.environ.get("PUBLISH_RM_ROOT", P.MACHINE_RM_ROOT)


# ---- the setting (one_setting_restores_the_hold) ------------------------------------------------------------------

def setting(root=None):
    """-> (on, why). Absent: on (the design). Unreadable: off (the hold of before the design), with the cause."""
    path = os.path.join(root or rm_root(), SETTING_REL)
    try:
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
    except FileNotFoundError:
        return True, "no ejection setting written: on"
    except (OSError, ValueError) as e:
        return False, "the ejection setting %s could not be read (%s): off, a new red holds the pointer" % (path, e)
    if not isinstance(doc, dict) or not isinstance(doc.get("on"), bool):
        return False, "the ejection setting %s holds no true/false `on`: off, a new red holds the pointer" % path
    return doc["on"], "the ejection setting says %s (%s)" % ("on" if doc["on"] else "off", doc.get("why") or "no reason")


def write_setting(on, why, root=None):
    path = os.path.join(root or rm_root(), SETTING_REL)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp-", dir=os.path.dirname(path))
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump({"on": bool(on), "why": why, "at": _now()}, f, indent=1, sort_keys=True)
    os.replace(tmp, path)


# ---- the record and the loop guards -------------------------------------------------------------------------------

def made_by_tip_check(top, sha):
    """-> True when `sha` is a revert that the tip check made (its message carries TRAILER)."""
    r = P.run(top, "log", "-1", "--format=%B", sha, check=False)
    return r.returncode == 0 and any(ln.startswith(TRAILER + ":") for ln in (r.stdout or "").splitlines())


def patch_id(top, sha):
    """-> the stable patch id of `sha` (the same change landed again, by a revert of its revert or a cherry-pick, has
    the same one), or None when it cannot be read."""
    try:
        d = subprocess.run(["git", "-C", top, "show", "--no-color", "--no-ext-diff", "--format=", sha],
                           capture_output=True, timeout=P.GIT_TIMEOUT_S)
        if d.returncode:
            return None
        r = subprocess.run(["git", "-C", top, "patch-id", "--stable"], input=d.stdout, capture_output=True,
                           timeout=P.GIT_TIMEOUT_S)
    except (OSError, subprocess.SubprocessError):
        return None
    got = (r.stdout or b"").decode().split()
    return got[0] if r.returncode == 0 and got else None


def ejections(root):
    """-> the lines of the ejection record (an unparsable line is skipped)."""
    out = []
    try:
        with open(os.path.join(root, EJECTIONS_REL), encoding="utf-8") as f:
            for ln in f:
                try:
                    doc = json.loads(ln)
                except ValueError:
                    continue
                if isinstance(doc, dict):
                    out.append(doc)
    except FileNotFoundError:
        pass
    return out


def _epoch(at):
    try:
        return datetime.datetime.fromisoformat(str(at).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def ejected_before(root, test, sha, pid, now=None):
    """-> the record line of an ejection of the same commit (its sha or its patch id) for the same check inside
    ONCE_S, or None. A line whose time cannot be read counts as inside (the guard fails safe, to the hold)."""
    now = time.time() if now is None else now
    for doc in reversed(ejections(root)):
        if doc.get("check") != test:
            continue
        if doc.get("commit") != sha and not (pid and doc.get("patch_id") == pid):
            continue
        at = _epoch(doc.get("at"))
        if at is None or now - at < ONCE_S:
            return doc
    return None


def record(root, line):
    path = os.path.join(root, EJECTIONS_REL)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(line, sort_keys=True) + "\n")


# ---- the revert, by plumbing --------------------------------------------------------------------------------------

def _git(top, *args, env=None, input_=None):
    return subprocess.run(["git", "-C", top] + list(args), capture_output=True, env=env, input=input_,
                          timeout=P.GIT_TIMEOUT_S)


def _apply_onto(top, onto, old, new, paths, msg):
    """A commit on `onto` that carries the change old..new on `paths` (three-way, no working tree). -> (sha, None),
    or (None, why) when it does not apply cleanly or changes nothing."""
    fd, index = tempfile.mkstemp(prefix="rm-tip-eject-index-")
    os.close(fd)
    os.unlink(index)                    # git makes the index file itself; an empty file is not an index
    env = dict(os.environ, GIT_INDEX_FILE=index)
    try:
        r = _git(top, "read-tree", onto, env=env)
        if r.returncode:
            return None, "git read-tree %s: %s" % (onto[:12], r.stderr.decode(errors="replace").strip())
        d = _git(top, "diff", "--binary", "--no-renames", "--full-index", old, new, "--", *paths)
        if d.returncode:
            return None, "git diff %s %s: %s" % (old[:12], new[:12], d.stderr.decode(errors="replace").strip())
        if not d.stdout.strip():
            return None, "the revert changes nothing"
        a = _git(top, "apply", "--cached", "--3way", "-", env=env, input_=d.stdout)
        if a.returncode:
            return None, "the revert does not apply cleanly on %s: %s" % (
                onto[:12], " ".join(a.stderr.decode(errors="replace").split()))
        w = _git(top, "write-tree", env=env)
        tree = w.stdout.decode().strip()
        if w.returncode or not tree:
            return None, "git write-tree: %s" % w.stderr.decode(errors="replace").strip()
        base_tree = _git(top, "rev-parse", onto + "^{tree}").stdout.decode().strip()
        if tree == base_tree:
            return None, "the revert changes nothing on %s" % onto[:12]
        c = _git(top, "commit-tree", tree, "-p", onto, "-F", "-", input_=msg.encode())
        sha = c.stdout.decode().strip()
        if c.returncode or not sha:
            return None, "git commit-tree: %s" % c.stderr.decode(errors="replace").strip()
        return sha, None
    except (OSError, subprocess.SubprocessError) as e:
        return None, "the revert could not be made: %s" % e
    finally:
        try:
            os.unlink(index)
        except OSError:
            pass


def _range_revert_paths(top, old, new, label):
    """-> (every path changed in `old..new` excluding records under KEEP, None) or (None, why)."""
    r = P.run(top, "diff-tree", "--no-commit-id", "--name-only", "--no-renames", "-r", "-z", old, new, check=False)
    if r.returncode:
        return None, "the paths of %s could not be read: %s" % (label, (r.stderr or "").strip())
    paths = sorted(p for p in r.stdout.split("\0") if p and not p.startswith(KEEP))
    if not paths:
        return None, "%s changes only records under %s, which are never reverted" % (label, ", ".join(KEEP))
    return paths, None


def revert_paths(top, brk):
    """-> (the paths of `brk` that a revert takes back: every path it changed but the records under KEEP, None) or
    (None, why)."""
    return _range_revert_paths(top, brk + "~1", brk, brk[:12])


def _provenance(top, sha):
    """-> ({kind: {value, ...}}, committer_epoch_or_None) from actual git trailers, explicit `Run: rm-<unit>` tags,
    and any leading item ID in the subject. Never matches prose `Run: python3 ...`. Empty dict when none."""
    r = P.run(top, "log", "-1", "--format=%ct%x00%s%x00%(trailers:only,unfold)%x00%b", sha, check=False)
    if r.returncode:
        return {}, None
    parts = (r.stdout or "").split("\0", 3)
    if len(parts) < 4:
        return {}, None
    ct_raw, subj, trailers, body = parts
    try:
        ct = int(ct_raw.strip())
    except ValueError:
        ct = None
    out = {}
    for ln in trailers.splitlines():
        m = _TRAILER_RX.match(ln.strip())
        if m:
            val = m.group(2).rstrip(".,;)")
            if val and val.lower() not in ("none", "n/a"):
                out.setdefault(m.group(1).lower(), set()).add(val)
    for raw in _BODY_RUN_UNIT_RX.findall(body):
        val = raw.rstrip(".,;)")
        if val:
            out.setdefault("run", set()).add(val)
    m = SUBJECT_ITEM_RX.match(subj.strip())
    if m:
        out.setdefault("item", set()).add(m.group(1))
    return out, ct


def _same_publish_unit(a, b):
    """-> True when two commits share publish-unit provenance. If either commit carries an explicit unit/session/run
    trailer, both must match on explicit provenance (disagreeing on none) and never fall back to matching item alone."""
    if not a or not b:
        return False
    a_exp = {k: a[k] for k in _EXPLICIT_PROVENANCE if a.get(k)}
    b_exp = {k: b[k] for k in _EXPLICIT_PROVENANCE if b.get(k)}
    if a_exp or b_exp:
        shared = set(a_exp) & set(b_exp)
        if not shared:
            return False
        for kind in shared:
            if not (a_exp[kind] & b_exp[kind]):
                return False
        return True
    return bool(a.get("item") and b.get("item") and (a["item"] & b["item"]))


def colanded_unit(top, brk, onto):
    """-> contiguous first-parent commits starting at `brk` up to `onto` that co-landed in the same publish unit
    (same provenance within COLANDED_WINDOW_S of the previous commit's committer time, never crossing an unrelated
    commit or a tip-check revert)."""
    unit = [brk]
    if not onto or brk == onto:
        return unit
    brk_prov, prev_ct = _provenance(top, brk)
    if not brk_prov or prev_ct is None:
        return unit
    r = P.run(top, "rev-list", "--first-parent", "--reverse", "%s..%s" % (brk, onto), check=False)
    if r.returncode:
        return unit
    commits = [x for x in (r.stdout or "").split() if x]
    if not commits:
        return unit
    p0 = (P.run(top, "rev-parse", "--verify", commits[0] + "^1", check=False).stdout or "").strip()
    if p0 != brk:
        return unit
    for c in commits:
        if made_by_tip_check(top, c):
            break
        c_prov, c_ct = _provenance(top, c)
        if c_ct is None or abs(c_ct - prev_ct) > COLANDED_WINDOW_S:
            break
        if not _same_publish_unit(brk_prov, c_prov):
            break
        unit.append(c)
        prev_ct = c_ct
    return unit


def _colanded_message(msg, extra):
    if not extra:
        return msg
    note = "This also reverts co-landed commit(s) from the same publish unit: %s." % ", ".join(s[:12] for s in extra)
    lines = msg.splitlines()
    for i in range(len(lines) - 1, -1, -1):
        if lines[i].startswith(TRAILER + ":"):
            insert = i - 1 if i > 0 and lines[i - 1] == "" else i
            lines[insert:insert] = [note]
            return "\n".join(lines) + ("\n" if msg.endswith("\n") else "")
    sep = "\n" if msg.endswith("\n") else "\n\n"
    return msg + sep + note + "\n"


def _build_plan(top, brk, onto, msg):
    """-> (revert_sha, paths, extra_commits, why). Reverts `brk` alone first; when that conflicts on `onto` and
    contiguous co-landed commits from the same publish unit follow `brk`, tries the shortest co-landed prefix that
    applies cleanly onto `onto`."""
    paths, why = revert_paths(top, brk)
    if why:
        return None, None, [], why
    sha, why = _apply_onto(top, onto, brk, brk + "~1", paths, msg)
    if sha or not (why and "does not apply cleanly" in why):
        return sha, paths, [], why
    unit = colanded_unit(top, brk, onto)
    if len(unit) <= 1:
        return None, None, [], why
    last_why = why
    for end in range(1, len(unit)):
        sub = unit[:end + 1]
        unit_paths, pwhy = _range_revert_paths(top, brk + "~1", sub[-1], "%s..%s" % (brk[:12], sub[-1][:12]))
        if pwhy:
            continue
        extra = sub[1:]
        sha2, why2 = _apply_onto(top, onto, sub[-1], brk + "~1", unit_paths, _colanded_message(msg, extra))
        if sha2:
            return sha2, unit_paths, extra, None
        last_why = why2 or last_why
        if not (why2 and "does not apply cleanly" in why2):
            break
    return None, None, [], last_why


def verify_ejection(top, brk, tip, onto, msg="verify automatic ejection\n"):
    """Reconstruct the exact automatic ejection commit built on `tip` and (if `land` replayed it onto a moved
    `onto`) replayed onto `onto`. -> (expected_sha, paths, None) or (None, None, why)."""
    base_rev, paths, _extra, why = _build_plan(top, brk, tip, msg)
    if why:
        return None, None, why
    if onto == tip:
        return base_rev, paths, None
    replayed, rwhy = _apply_onto(top, onto, tip, base_rev, paths, msg)
    if rwhy:
        return None, None, rwhy
    return replayed, paths, None


def ejected_paths(top, brk, onto, tip=None):
    """-> (the paths reverted by `build(top, brk, tip or onto, ...)`, None) or (None, why)."""
    expected, paths, why = verify_ejection(top, brk, tip or onto, onto)
    return (paths, None) if expected else (None, why)


def message(top, brk, test, red_line, item):
    subj = (P.run(top, "log", "-1", "--format=%s", brk, check=False).stdout or "").strip()
    first = " ".join(str(red_line or "no FAIL line").split())
    return ("Tip check ejects %s: %s red: %s\n\n"
            "This reverts commit %s (%s).\n"
            "The tip check read %s red on origin/main, green at the commit before %s, and green with this revert.\n"
            "Item reopened: %s. The way back: revert this revert, repair, publish.\n\n"
            "%s: %s\n" % (brk[:12], os.path.basename(test), first, brk, subj, test, brk[:12], item or "none found",
                          TRAILER, brk))


def build(top, brk, onto, msg):
    """The revert of `brk` (or its contiguous co-landed publish unit when single-commit revert conflicts) as one
    commit on `onto` (the records under KEEP stay as `onto` holds them). -> (sha, None) or (None, why)."""
    sha, _paths, _extra, why = _build_plan(top, brk, onto, msg)
    return sha, why


def _origin_is_local(top):
    url = (P.run(top, "remote", "get-url", P.REMOTE, check=False).stdout or "").strip()
    return bool(url) and os.path.isdir(url)


def land(top, revert, base, say=print, *, tries=None):
    """Land the tested revert (a commit on `base`) on origin/main: under the door's push lock, fetch; when origin moved
    past `base`, replay the revert's change onto the new tip (the door's rebase); push, never forced; a lost race
    retries. -> (the landed sha, None) or (None, why). A selftest pushes only to a fixture's local origin."""
    if os.environ.get("RM_UNDER_SELFTEST") and not _origin_is_local(top):
        return None, "a selftest pushes no revert to a real origin"
    tries = P.MAX_TRIES if tries is None else tries
    msg = (P.run(top, "log", "-1", "--format=%B", revert, check=False).stdout or "")
    track = "refs/remotes/%s/%s" % (P.REMOTE, P.BRANCH)
    last = "no try"
    for attempt in range(tries):
        with P.push_lock():
            f = P._fetch(top, check=False)
            if f.returncode:
                return None, "git fetch: %s" % (f.stderr or "").strip()
            up = (P.run(top, "rev-parse", "--verify", track, check=False).stdout or "").strip()
            if not up:
                return None, "no %s in %s" % (track, top)
            cand = revert
            if up != base:
                if P.run(top, "merge-base", "--is-ancestor", base, up, check=False).returncode:
                    return None, "origin/main %s does not hold the tested tip %s" % (up[:12], base[:12])
                paths = [p for p in (P.run(top, "diff-tree", "--no-commit-id", "--name-only", "--no-renames", "-r",
                                           "-z", base, revert, check=False).stdout or "").split("\0") if p]
                cand, why = _apply_onto(top, up, base, revert, paths, msg)
                if why:
                    return None, "the revert does not replay on the moved origin/main: %s" % why
            r = P.run(top, "push", "-q", P.REMOTE, "%s:refs/heads/%s" % (cand, P.BRANCH), check=False)
            P._fetch(top, check=False)
            if r.returncode == 0 or P.is_ancestor(top, cand, track):
                return cand, None
            last = " ".join((r.stderr or r.stdout or "").split())
            moved = (P.run(top, "rev-parse", "--verify", track, check=False).stdout or "").strip() != up
            if re.search(r"^pre-push REFUSED", r.stderr or "", re.M) or not (
                    moved or re.search(r"non-fast-forward|fetch first|\[rejected\]|failed to update ref", last)):
                return None, "push refused: %s" % last
        say("tip_eject: origin moved during the push (attempt %d); replaying the revert and retrying" % (attempt + 1))
        time.sleep(min(0.5 * (attempt + 1), P.RACE_PAUSE_MAX_S))
    return None, "could not land after %d tries: %s" % (tries, last)


# ---- the item of the ejected commit ------------------------------------------------------------------------------

def item_of(top, brk, items=None):
    """-> (item id, how) of the ejected commit: the item whose close (or build) names that sha; else the item that the
    commit subject names; else (None, why)."""
    if items is None:
        sys.path.insert(0, os.path.join(HERE, "..", "rimflow"))
        import model
        items = model.replay(model.read()).items
    for iid, it in items.items():
        for s in (getattr(it, "closed_sha", None), getattr(it, "built_sha", None)):
            s = str(s or "")
            if len(s) >= 7 and (brk.startswith(s) or s.startswith(brk)):
                return iid, "its close names %s" % brk[:12]
    subj = (P.run(top, "log", "-1", "--format=%s", brk, check=False).stdout or "").strip()
    m = SUBJECT_ITEM_RX.match(subj)
    if m and m.group(1) in items:
        return m.group(1), "the commit subject names it"
    return None, "no item closes %s and its subject names none" % brk[:12]


def reopen(top, item, state, text, say=print):
    """Reopen the item of an ejected commit as the tip check reopens a fix ticket: a closed item first takes `rimflow
    live --result broken` (a note on a done item reaches no worker), then the note. A selftest, or a clone that does not
    hold the door, writes nothing. -> why it could not be written, or None."""
    if os.environ.get("RM_UNDER_SELFTEST") or not P.holds_the_door(top) or P.kept_root(top) is None:
        return None
    import tip_check as TC
    cli = os.path.join(top, "src", "RimMandrake", "rimflow", "cli.py")
    env = dict(os.environ, RIMFLOW_SEAT="RUNNER", RM_FILING_PROGRAM="tip_check")
    try:
        if state in TC.REOPEN_STATES:
            r = subprocess.run([sys.executable, cli, "live", item, "--result", "broken", "--detail",
                                ("ejected by the tip check: " + text)[:300]],      # cut-ok: a detail line
                               cwd=top, env=env, capture_output=True, text=True, timeout=P.GIT_TIMEOUT_S)
            detail = ((r.stdout + r.stderr).strip().splitlines() or ["(no output)"])[-1]
            if r.returncode:
                return "could not reopen %s (live exited %d): %s" % (item, r.returncode, detail)
            say("tip_eject: reopened %s: %s" % (item, detail))
        r = subprocess.run([sys.executable, cli, "note", item, "--text", "ejected by the tip check: " + text[:1500],  # cut-ok: a note
                            "--publish"], cwd=top, env=env, capture_output=True, text=True, timeout=P.GIT_TIMEOUT_S)
    except (OSError, subprocess.SubprocessError) as e:
        return "the note on %s could not be written: %s" % (item, e)
    say("tip_eject: noted %s: %s" % (item, ((r.stdout + r.stderr).strip().splitlines() or ["(no output)"])[-1]))
    return None if r.returncode == 0 else "the note on %s exited %d" % (item, r.returncode)


def log_line(line, log_path=None, say=print):
    """One line in the Conductor log (the real log refuses a test process)."""
    sys.path.insert(0, os.path.join(HERE, "..", "rimflow"))
    try:
        import conductor_log_guard as CLG
        path = log_path or os.environ.get("RM_CONDUCTOR_LOG") or CLG.LIVE
        CLG.append(path, "\n%s — %s\n" % (_now().replace("+00:00", "Z"), line))
    except OSError as e:
        say("tip_eject: the Conductor log line could not be written: %s" % e)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("on", "off"):
        p = sub.add_parser(name)
        p.add_argument("--why", default="", help="why (recorded beside the setting)")
    sub.add_parser("show")
    a = ap.parse_args(argv)
    if a.cmd in ("on", "off"):
        write_setting(a.cmd == "on", a.why)
        print("tip check ejection %s (%s)" % (a.cmd, os.path.join(rm_root(), SETTING_REL)))
        return 0
    on, why = setting()
    print("ejection: %s (%s)" % ("on" if on else "off: a new red holds the pointer", why))
    now = time.time()
    recent = [d for d in ejections(rm_root()) if (_epoch(d.get("at")) or 0) > now - ONCE_S]
    print("ejections in the last 24 hours: %d" % len(recent))
    for d in recent:
        print("  %s %s ejected for %s, revert %s, item %s" % (d.get("at"), str(d.get("commit"))[:12], d.get("check"),
                                                           str(d.get("revert"))[:12], d.get("item")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
