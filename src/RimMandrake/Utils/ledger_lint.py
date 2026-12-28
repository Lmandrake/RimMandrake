#!/usr/bin/env python3
"""ledger_lint.py — the second permanent invariant of the union-merged ledger.

Git plan §2.5 (`design/RimMandrake/git_workflow_plan_2026-10-01.md`): the per-seat shards
`infrastructure/state/ledger/events/<SEAT>.jsonl` (and, since Phase 5, the code-review records
`infrastructure/state/code_review/<SEAT>.jsonl`) merge with `merge=union`. Union never
conflicts, which is the point, and also means git will never stop a bad shard from
landing. So this lint does, refusing:

  MALFORMED      a line that is not a JSON object (a torn write; repair with
                 repair_torn_ledger.py, never by hand)
  NO_NEWLINE     a non-empty shard whose last byte is not "\\n" — the next union or
                 append would glue two events into one unparsable line
  NOT_APPEND     a line present on the base (origin/main) that is gone from the
                 checked revision: an edit or deletion in place. When the checked revision
                 is behind the base, "the base" is their fork point (merge-base): a line
                 that landed after the revision was never in it. Union would keep BOTH
                 the old and the new line on the next merge, so an edit never sticks.
                 A shard emptied or deleted outright is the same finding, per line
  DUP_DIFFERENT  a NEW line (not on the base) with the same event identity —
                 (seat, verb, subject, ts, tsn) — as a line ALREADY ON THE BASE but different
                 content. That is the shape an edit-in-place leaves after a union: the
                 landed original plus its altered twin. Two new same-second events are
                 NOT flagged — the owner writes same-second note pairs legitimately
                 (OWNER.jsonl, 2026-10-01/02), and `event` carries no unique id.
  FROZEN         any change at all to the frozen pre-shard `events.jsonl`

Identical duplicate lines are NOT an error: union produces them and the reader
(`rimflow.model.canonical_order`) collapses them.

    python3 src/RimMandrake/Utils/ledger_lint.py               # worktree vs origin/main
    python3 src/RimMandrake/Utils/ledger_lint.py --rev HEAD    # a commit (the push guard)
    python3 src/RimMandrake/Utils/ledger_lint.py --base <ref>  # another base

Exit 0 clean, 1 findings, 2 could not run. With no base ref (no origin/main) the
append/frozen checks are skipped and SAID so — never reported as passed.
"""
import argparse
import collections
import json
import os
import subprocess
import sys

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
SHARD_DIR = "infrastructure/state/ledger/events"
# Every append-only, union-merged shard directory. Phase 5 (2026-10-02) added the
# code-review records (`code_review_status.py`), which carry the same invariants; its FLAGGED records
# (`code_review/flags/`) are append-only shards too.
SHARD_DIRS = (SHARD_DIR, "infrastructure/state/code_review", "infrastructure/state/code_review/flags")
FROZEN = "infrastructure/state/ledger/events.jsonl"


def _git(root, *args):
    return subprocess.run(["git", "-C", root, *args], capture_output=True)


def ref_exists(root, ref):
    return _git(root, "rev-parse", "--verify", "-q", ref + "^{commit}").returncode == 0


def blob_at(root, rev, path):
    """-> bytes of `path` at `rev`, or None if absent there."""
    r = _git(root, "show", "%s:%s" % (rev, path))
    return r.stdout if r.returncode == 0 else None


def shards_at(root, rev):
    """-> sorted shard paths at `rev` (None = worktree)."""
    out = []
    for sd in SHARD_DIRS:
        if rev is None:
            try:
                names = os.listdir(os.path.join(root, sd))
            except OSError:
                continue
            out += ["%s/%s" % (sd, n) for n in names if n.endswith(".jsonl")]
        else:
            r = _git(root, "ls-tree", "--name-only", rev, sd + "/")
            if r.returncode != 0:      # an unknown rev listed nothing and linted CLEAN
                raise RuntimeError("git ls-tree %s failed: %s"
                                   % (rev, r.stderr.decode(errors="replace").strip()))
            out += [p for p in r.stdout.decode().splitlines() if p.endswith(".jsonl")]
    return sorted(out)


def changed_shards(root, base, rev):
    """-> shard paths whose blob differs between `base` and `rev` (added, changed or deleted).
    A shard with the same blob at both revs cannot have lost a line, so linting only these gives
    the same findings as linting every shard (tail_profile REPORT.md 2026-12-16: the full read
    took 3.1-3.3 s per push on Archmagi, though most pushes change no shard)."""
    r = _git(root, "diff", "--no-renames", "--name-only", "-z", base, rev, "--", *SHARD_DIRS)
    if r.returncode != 0:          # an unknown rev listed nothing and linted CLEAN
        raise RuntimeError("git diff %s %s failed: %s"
                           % (base, rev, r.stderr.decode(errors="replace").strip()))
    return {p for p in r.stdout.decode().split("\0")
            if p.endswith(".jsonl") and os.path.dirname(p) in SHARD_DIRS}


def content(root, rev, path):
    if rev is None:
        try:
            with open(os.path.join(root, path), "rb") as fh:
                return fh.read()
        except OSError:
            return None
    return blob_at(root, rev, path)


def identity(ev):
    # tsn (nanoseconds, stamped at write) is in the identity: two writers' events in one second carry different tsn and
    # are two events, while an edit in place keeps its tsn (2026-11-22: two helpers' `./game` stamps, seat CONDUCTOR)
    subj = ev.get("id") or ev.get("name") or ev.get("system") or ev.get("path") or ""
    key = (ev.get("seat"), ev.get("event"), subj, ev.get("ts"), ev.get("tsn"))
    fields = ("seat", "event", "id", "name", "system", "path", "ts", "tsn")
    if any(isinstance(ev.get(field), (dict, list)) for field in fields):
        raise ValueError("event identity fields must be scalar")
    return key


def lint_blob(path, data, base_data=None):
    """-> [(code, path, line_no, detail)] for one shard. Pure; the selftest drives it."""
    out = []
    data = data or b""          # a shard emptied or GONE at rev still loses every base line
    if not data and not base_data:
        return out
    if data and not data.endswith(b"\n"):
        out.append(("NO_NEWLINE", path, data.count(b"\n") + 1,
                    "last line has no trailing newline"))
    lines = data.decode("utf-8", errors="replace").split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    base_lines = []
    if base_data:
        base_lines = base_data.decode("utf-8", errors="replace").split("\n")
        if base_lines and base_lines[-1] == "":
            base_lines.pop()
    base_ct = collections.Counter(l for l in base_lines if l.strip())
    have_ct = collections.Counter(l for l in lines if l.strip())
    for l, n in base_ct.items():
        if have_ct[l] < n:
            out.append(("NOT_APPEND", path, 0,
                        "line on the base is gone (edited or removed in place): %s"
                        % l))
    parsed = []
    for i, raw in enumerate(lines, 1):
        if not raw.strip():
            continue
        try:
            ev = json.loads(raw)
            if not isinstance(ev, dict):
                raise ValueError("not an object")
            key = identity(ev)
        except ValueError as e:
            out.append(("MALFORMED", path, i, "%s: %s" % (e, raw)))
            continue
        canon = json.dumps(ev, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        parsed.append((i, raw, key, canon))
    remaining_base = collections.Counter(base_ct)
    base_idents = collections.defaultdict(set)
    for l in base_ct:
        try:
            bev = json.loads(l)
            if not isinstance(bev, dict):
                continue
            key = identity(bev)
        except ValueError:
            continue
        base_idents[key].add(json.dumps(bev, sort_keys=True, separators=(",", ":"), ensure_ascii=False))
    for i, raw, key, canon in parsed:
        if remaining_base[raw] > 0:          # already on the base: not re-judged
            remaining_base[raw] -= 1
            continue
        if base_idents.get(key) and canon not in base_idents[key]:
            out.append(("DUP_DIFFERENT", path, i,
                        "same (seat, event, subject, ts, tsn) %r as another line with "
                        "different content — an in-place edit after a union merge? "
                        "Re-append a corrected event with a fresh ts instead"
                        % (key,)))
    return out


def fork_point(root, rev, base):
    """-> (the ref the append checks compare against, a note or None). A line that landed on `base` after `rev` forked
    from it was never in `rev`, so `rev` did not remove it: compare against the fork point of the two (the nightly checked
    main 00d1c47f2165 while origin/main moved on, and two lines landed after it read NOT_APPEND). When `rev` is at or
    ahead of `base` (a push, a publish), the fork point is `base` itself."""
    r = _git(root, "merge-base", rev or "HEAD", base)
    fork = r.stdout.decode().strip()
    if r.returncode != 0 or not fork:
        return base, ("no fork point of %s and %s; the append checks compare against %s itself"
                      % (rev or "the worktree's HEAD", base, base))
    if fork == _git(root, "rev-parse", "--verify", "-q", base + "^{commit}").stdout.decode().strip():
        return base, None
    return fork, ("%s does not hold all of %s: the append checks compare against their fork point %s"
                  % (rev or "the worktree", base, fork[:12]))


def lint(root=REPO_ROOT, rev=None, base="origin/main", replaces=False):
    """-> (findings, notes). rev None = worktree. A rev that is no commit (unknown, or a tree) cannot run: RuntimeError.
    replaces: rev is to take base's place (a forced push of main), so every base line must be in it: no fork point."""
    notes = []
    if rev is not None:
        r = _git(root, "rev-parse", "--verify", "-q", "--end-of-options", rev + "^{commit}")
        if r.returncode != 0:
            raise RuntimeError("--rev %s is no commit" % rev)
        rev = r.stdout.decode().strip()
    have_base = bool(base) and ref_exists(root, base)
    if not have_base:
        notes.append("no base ref %r — NOT_APPEND/FROZEN checks UNMEASURED, structure only"
                     % base)
    if have_base and not replaces:
        base, why = fork_point(root, rev, base)
        if why:
            notes.append(why)
    findings = []
    if rev is not None and have_base:
        paths = changed_shards(root, base, rev)
    else:
        paths = set(shards_at(root, rev))
        if have_base:            # a shard deleted outright is the largest NOT_APPEND of all
            paths |= set(shards_at(root, base))
    for p in sorted(paths):
        data = content(root, rev, p)
        base_data = blob_at(root, base, p) if have_base else None
        findings.extend(lint_blob(p, data, base_data))
    if have_base:
        a, b = content(root, rev, FROZEN), blob_at(root, base, FROZEN)
        if a != b:
            findings.append(("FROZEN", FROZEN, 0,
                             "the frozen pre-shard ledger changed; nothing may write it"))
    return findings, notes


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--rev", default=None, help="lint this commit instead of the worktree")
    ap.add_argument("--base", default="origin/main")
    ap.add_argument("--root", default=REPO_ROOT)
    ap.add_argument("--replaces", action="store_true",
                    help="--rev is to take --base's place (a push of main): a rewind then reads NOT_APPEND")
    a = ap.parse_args(argv)
    try:
        findings, notes = lint(a.root, a.rev, a.base, a.replaces)
    except Exception as e:                       # noqa: BLE001 — say so, exit 2
        print("ledger_lint: could not run: %s" % e)
        return 2
    for n in notes:
        print("note: " + n)
    for code, path, ln, detail in findings:
        print("%s %s:%s %s" % (code, path, ln, detail))
    print("ledger_lint: %d finding%s over %s vs %s"
          % (len(findings), "" if len(findings) == 1 else "s",
             a.rev or "worktree", a.base))
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
