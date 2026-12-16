#!/usr/bin/env python3
"""outside_review_lander.py: land the outside reviewer's records-only branches; name each branch that changes code.

The outside reviewer (roles/outside_reviewer.md) works on macOS; a result that the door there refuses for a
machine-only red check comes on a branch origin/outside-review/<TICKET ID>, and each def audit comes on a branch
outside-review/DEF_AUDIT_<Mod>. One beat:
  - a branch that changes only the reviewer's records, its flags, a polish.md, its log and def audit reports that
    read zero findings lands: its new record and flag lines are joined to main's files, its polish.md and its reports
    merge three-way, the log comes from the newest branch when it removes no line of main's log, and one ./publish
    lands the paths;
  - a branch that changes any other path (a file under src/) waits: one Workshop ticket per tip names it for a reader
    who runs the changed test on Archmagi on the real code and on a planted fault (a NEEDS CONDUCTOR line only when
    the filing fails);
  - a branch already landed (its join changes nothing, or its record lines are on main) is skipped.

Page: design/specs/2026-11-30-outside-review-lander/boundary.md. Item: RIMMANDRAKE_LAND_OUTSIDE_REVIEW_BRANCHES_HAND_LANDED_EIGHT.

    outside_review_lander.py plan            what one beat would do; writes nothing
    outside_review_lander.py tick --apply    one beat (the unit rm-outside-review-land.service)
    outside_review_lander.py settled <branch> <full tip>   exit 1 while that tip waits, 0 when not (a reader ticket's check)

Exit 0 done (landed, nothing to land, or no branches); 2 could not look; 3 paused or off; 4 written but not landed.
A fetch or publish that loses a race with another writer of the shared clone runs once more before it reads 2 or 4.
Reading: <dispatcher state>/outside_review_land/reading.json.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)

FAMILY = "outside_review_land"
PREFIX = "outside-review/"
RECORDS = "infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl"
FLAGS = "infrastructure/state/code_review/flags/OUTSIDE_REVIEWER.jsonl"
LOG = "infrastructure/agents/outside_reviewer_log.md"
JOINED = (RECORDS, FLAGS)
OK, COULD_NOT_LOOK, PAUSED, NOT_LANDED = 0, 2, 3, 4

GIT_TIMEOUT_S = 1800  # budget: class=call
PUBLISH_TIMEOUT_S = 21600  # budget: class=publish
FETCH_RACE_WORDS = ("incorrect old value provided", "cannot lock ref")
PUBLISH_RERUN_WORDS = "nothing was lost; re-run"   # publish's own words for a race it lost; its fix is one more run
RACE_PAUSE_S = 2   # a pause, not a limit: lets the other writer finish its ref update before the one retry

RECEIPTS = "infrastructure/state/outside_review_receipts"
# Door order 19 (2026-12-02 22:05 PST): from then the worker on macOS lands its own flag lines before its change. A
# flag line on main shows a reader's act only for a tip committed before that moment.
FLAGS_SHOW_A_READER_UNTIL = 1796277900   # 2026-12-03T06:05:00Z


class CouldNotLook(Exception):
    pass


_run = subprocess.run   # the one door to git (tests stand in a git that loses a race)


def git(root, *args, ok_codes=(0,)):
    """-> stdout. Raises CouldNotLook with git's words when git cannot answer."""
    for attempt in (1, 2):
        try:
            r = _run(["git", "-C", root] + list(args), capture_output=True, text=True, errors="replace",
                     stdin=subprocess.DEVNULL, timeout=GIT_TIMEOUT_S)
        except (OSError, subprocess.TimeoutExpired) as e:
            raise CouldNotLook("git %s: %s" % (args[0], e))
        # a fetch that another writer of the shared clone beat to the ref lock is run once more (Archmagi, 2026-11-30
        # 21:11 PST: "incorrect old value provided"); a second loss is a reading, could_not_look
        if not (attempt == 1 and args[0] == "fetch" and r.returncode
                and any(w in (r.stderr or "") for w in FETCH_RACE_WORDS)):
            break
        time.sleep(RACE_PAUSE_S)
    if r.returncode not in ok_codes:
        raise CouldNotLook("git %s exit %d: %s" % (" ".join(args[:2]), r.returncode, (r.stderr or r.stdout).strip()))
    return r.stdout


def blobs(root, wanted):
    """[(rev, path)] -> [the file's text at rev, or None when rev has no such file], read by one git call.
    A beat over 310 branches read each file with an ls-tree and a show: 1,858 of its 2,480 git calls (waste read 57)."""
    if not wanted:
        return []
    feed = "".join("%s:%s\n" % (rev, path) for rev, path in wanted).encode("utf-8")
    try:
        r = _run(["git", "-C", root, "cat-file", "--batch"], input=feed, capture_output=True, timeout=GIT_TIMEOUT_S)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise CouldNotLook("git cat-file: %s" % e)
    if r.returncode:
        raise CouldNotLook("git cat-file exit %d: %s" % (r.returncode, r.stderr.decode("utf-8", "replace").strip()))
    out, at, texts = r.stdout, 0, []
    for _ in wanted:
        end = out.find(b"\n", at)
        if end < 0:
            raise CouldNotLook("git cat-file: its answer stopped short")
        head = out[at:end].split()
        at = end + 1
        if len(head) != 3 or not head[2].isdigit():   # "<rev:path> missing" (or ambiguous): no such file
            texts.append(None)
            continue
        size = int(head[2])
        body = out[at:at + size].decode("utf-8", "replace")
        at += size + 1
        texts.append(body.replace("\r\n", "\n").replace("\r", "\n"))   # the newlines git show gave in text mode
    return texts


def blob(root, rev, path):
    """-> the file's text at rev, or None when rev has no such file."""
    return blobs(root, [(rev, path)])[0]


def lines(text):
    """The lines of a file, each without its newline; blank lines dropped (a jsonl holds none that count)."""
    return [x.rstrip("\r") for x in (text or "").split("\n") if x.strip()]


def log_lines(text):
    """A log's lines, each without its newline; one missing last newline is no difference."""
    out = (text or "").split("\n")
    if out and out[-1] == "":
        out.pop()
    return out


def is_subsequence(small, big):
    it = iter(big)
    return all(any(x == y for y in it) for x in small)


def allowed(path):
    return path in JOINED or path == LOG or path == "polish.md" or path.endswith("/polish.md")


# A def audit report that reads zero findings lands with no reader: a reader of such a report has nothing to file
# (57 of the 58 reports on main at 2026-12-08 read zero, and three reader bundles only landed them). A report with a
# finding waits, so that a reader files each finding as a ticket. The two forms of the zero line that reports use:
# the role's last line, and the header that some reports write instead.
DEF_AUDIT = "infrastructure/agents/outside_review/def_audit/"
_AUDIT_ZERO = re.compile(r"^(?:read: \d+ XML files?; findings: 0\b|- Result: AUDIT 0\s*$)", re.M)
_AUDIT_SOME = re.compile(r"\bfindings: *[1-9]|\bAUDIT [1-9]")


def zero_finding_audit(path, text):
    """-> True for a report directly under def_audit/ whose text reads zero findings and names no finding count above
    zero."""
    name = path[len(DEF_AUDIT):] if path.startswith(DEF_AUDIT) else ""
    return (bool(name) and "/" not in name and name.endswith(".md") and text is not None
            and bool(_AUDIT_ZERO.search(text)) and not _AUDIT_SOME.search(text))


def branches(root):
    """-> [(name, tip, commit time)] of origin/outside-review/*, oldest commit first."""
    out = git(root, "for-each-ref", "--format=%(refname:strip=4)%00%(objectname)%00%(committerdate:unix)",
              "refs/remotes/origin/" + PREFIX)
    rows = []
    for ln in out.splitlines():
        name, tip, ct = ln.split("\0")
        rows.append((name, tip, int(ct or 0)))
    return sorted(rows, key=lambda r: (r[2], r[0]))


def read_branch(root, main, name, tip):
    """-> dict: name, tip, base, paths (status, path), files {path: (base text, tip text)}."""
    base = git(root, "merge-base", tip, main).strip()
    st = git(root, "diff", "--name-status", "--no-renames", base, tip)
    paths = []
    for ln in st.splitlines():
        if ln.strip():
            s, p = ln.split("\t", 1)
            paths.append((s, p))
    files = {}
    read = [p for s, p in paths if s != "D" and (allowed(p) or p.startswith(DEF_AUDIT))]
    texts = blobs(root, [(rev, p) for p in read for rev in (base, tip)])
    for i, p in enumerate(read):
        base_text, tip_text = texts[2 * i], texts[2 * i + 1]
        if allowed(p) or zero_finding_audit(p, tip_text):
            files[p] = (base_text, tip_text)
    return {"name": name, "tip": tip, "base": base, "paths": paths, "files": files}


def new_lines(base_text, tip_text):
    """-> (the tip's lines that its base lacks, the base's lines that the tip removed)."""
    b, t = lines(base_text), lines(tip_text)
    bs, ts = set(b), set(t)
    return [x for x in t if x not in bs], [x for x in b if x not in ts]


def bad_record(line):
    try:
        return not isinstance(json.loads(line), dict)
    except ValueError:
        return True


def merge3(cur, base, theirs):
    """-> (merged text, conflict) by git merge-file on three temp files."""
    with tempfile.TemporaryDirectory() as d:
        fs = []
        for n, t in (("cur", cur), ("base", base), ("theirs", theirs)):
            p = os.path.join(d, n)
            with open(p, "w", encoding="utf-8") as f:
                f.write(t or "")
            fs.append(p)
        try:
            r = subprocess.run(["git", "merge-file", "-p"] + fs, capture_output=True, text=True, errors="replace",
                               stdin=subprocess.DEVNULL, timeout=GIT_TIMEOUT_S)
        except (OSError, subprocess.TimeoutExpired) as e:
            raise CouldNotLook("git merge-file: %s" % e)
        if r.returncode < 0 or r.returncode > 127:
            raise CouldNotLook("git merge-file exit %d: %s" % (r.returncode, r.stderr.strip()))
        return r.stdout, r.returncode != 0


def join_branch(b, cur):
    """Join one records-only branch into cur ({path: text}, changed in place). -> None, or why it waits."""
    staged = {}
    for p in JOINED:
        if p not in b["files"]:
            continue
        base_t, tip_t = b["files"][p]
        add, gone = new_lines(base_t, tip_t)
        if gone:
            return "%s: the branch removes %d line(s) of its base" % (p, len(gone))
        bad = [x for x in add if bad_record(x)]
        if bad:
            return "%s: a new line is not a JSON object: %s" % (p, bad[0])
        have = cur.get(p) or ""
        main_set = set(lines(have))
        fresh = []
        for x in add:
            if x not in main_set:
                fresh.append(x)
                main_set.add(x)
        if fresh:
            if have and not have.endswith("\n"):
                have += "\n"
            staged[p] = have + "".join(x + "\n" for x in fresh)
    for p, (base_t, tip_t) in b["files"].items():
        if p in JOINED or p == LOG:
            continue
        merged, conflict = merge3(cur.get(p) or "", base_t or "", tip_t or "")
        if conflict:
            return "%s: the branch's change does not merge with main's" % p
        if merged != (cur.get(p) or ""):
            staged[p] = merged
    cur.update(staged)
    return None


def log_block(b):
    """-> the lines that the branch appended to its base's log, or None when the branch did more than append."""
    if LOG not in b["files"]:
        return None
    base, tip = log_lines(b["files"][LOG][0]), log_lines(b["files"][LOG][1])
    if tip[:len(base)] != base:
        return None
    return tip[len(base):]


def log_entries(block):
    """-> the entries of a log block: each run of lines from one '## ' heading to the next, blank edges dropped."""
    out, cur = [], []
    for x in block:
        if x.startswith("## ") and cur:
            out.append(cur)
            cur = []
        cur.append(x)
    if cur:
        out.append(cur)
    out = ["\n".join(e).strip("\n") for e in out]
    return [e for e in out if e.strip()]


def change_on_main(root, main, b, foreign):
    """-> True when the branch's change to its foreign paths is on main: each line that the tip adds to a file (a line
    its base lacks) is a line of main's file, and a file the tip deletes is gone from main. Main may move on around a
    landed change; a later edit of an added line reads False, and the branch then waits, which a receipt clears."""
    texts = blobs(root, [(rev, path) for path in foreign for rev in (b["tip"], main, b["base"])])
    for i, path in enumerate(foreign):
        tip_text, main_text, base_text = texts[3 * i:3 * i + 3]
        if tip_text is None:
            if main_text is not None:
                return False
            continue
        if main_text is None:
            return False
        # base_text None: the tip made the file, so each of its lines is added
        base_lines = set() if base_text is None else set(x.rstrip() for x in base_text.split("\n"))
        main_lines = set(x.rstrip() for x in main_text.split("\n"))
        if any(x.rstrip() not in main_lines for x in tip_text.split("\n") if x.rstrip() not in base_lines):
            return False
    return True


def plan(root, fetch=True, main="origin/main"):
    """-> the plan dict: status, branches (each with its class and why), writes {path: text}, log (how it was taken)."""
    if fetch:
        git(root, "fetch", "-q", "origin", "main")
        git(root, "fetch", "-q", "--prune", "origin",
            "+refs/heads/%s*:refs/remotes/origin/%s*" % (PREFIX, PREFIX))
    rows = branches(root)
    out = {"status": "no_branches" if not rows else "planned", "main": git(root, "rev-parse", main).strip(),
           "branches": [], "writes": {}, "log": None}
    if not rows:
        return out
    main = out["main"]
    paths = set(JOINED) | {LOG}
    read = [dict(read_branch(root, main, n, t), time=ct) for n, t, ct in rows]
    for b in read:
        paths |= set(b["files"])
    main_text = dict(zip(sorted(paths), blobs(root, [(main, p) for p in sorted(paths)])))
    cur = {p: t for p, t in main_text.items() if t is not None}
    landing = []
    receipt_paths = set(git(root, "ls-tree", "-r", "--name-only", main, "--", RECEIPTS).splitlines())
    held = [b["tip"] for b in read if "%s/%s.txt" % (RECEIPTS, b["tip"]) in receipt_paths]
    receipts = dict(zip(held, blobs(root, [(main, "%s/%s.txt" % (RECEIPTS, t)) for t in held])))
    for b in read:
        row = {"branch": PREFIX + b["name"], "tip": b["tip"][:12], "full_tip": b["tip"],
               "paths": [p for _, p in b["paths"]]}
        out["branches"].append(row)
        # a reader's receipt decides its tip first: a refused tip stays off main whatever rule would land it
        if b["tip"] in receipts:
            receipt = (receipts[b["tip"]] or "").rstrip("\n")
            disposition, _, name = receipt.partition(" ")
            if disposition in ("landed", "refused") and name == row["branch"]:
                row["class"], row["why"] = disposition, "reader receipt on main for this tip"
                continue
        foreign = [p for s, p in b["paths"] if p not in b["files"]]   # a deletion, or a path that no rule lands
        if foreign:
            # its record lines decide; its flag goes with its change, which a reader may refuse (069A4DE447)
            src = RECORDS if RECORDS in b["files"] and new_lines(*b["files"][RECORDS])[0] else FLAGS
            recs = new_lines(*b["files"][src])[0] if src in b["files"] else []
            main_recs = set(lines(cur.get(src)))
            # flag lines alone no longer show a reader's act: since door order 19 the worker on macOS lands its own
            # flags before its change (Archmagi 2026-12-03, pipeline-o17-batches-13-15), so a later tip's change
            # must be on main too
            reader_flags = src == RECORDS or b["time"] < FLAGS_SHOW_A_READER_UNTIL
            if recs and all(x in main_recs for x in recs) and (reader_flags or change_on_main(root, main, b, foreign)):
                row["class"], row["why"] = "landed", "its record lines are on main; its change is a reader's call"
            else:
                row["class"], row["why"] = "waits", "changes %s" % ", ".join(foreign)
            continue
        before = dict(cur)
        why = join_branch(b, cur)
        if why:
            row["class"], row["why"] = "waits", why
        elif cur == before:
            row["class"], row["why"] = "landed", "its join changes no file"
        else:
            row["class"], row["why"] = "lands", "records-only"
            landing.append(b)
    # The log: the newest branch's, when it keeps every line of main's; else each landing branch's new entries.
    have = cur.get(LOG) or ""
    newest = [b for b in read if LOG in b["files"]]
    newest = newest[-1] if newest else None
    if newest and is_subsequence(log_lines(have), log_lines(newest["files"][LOG][1])):
        if log_lines(newest["files"][LOG][1]) != log_lines(have):
            cur[LOG] = newest["files"][LOG][1]
            out["log"] = "taken from %s%s" % (PREFIX, newest["name"])
    elif newest:
        text, took, rewrote = have, [], []
        for b in landing:
            blk = log_block(b)
            if blk is None:     # no log change, or a log it rewrote: no entry of it is taken by this rule
                if LOG in b["files"]:
                    rewrote.append(b["name"])
                continue
            for entry in log_entries(blk):
                if entry not in text:
                    text = text.rstrip("\n") + ("\n\n" if text.strip() else "") + entry + "\n"
                    if b["name"] not in took:
                        took.append(b["name"])
        if took:
            cur[LOG] = text
        out["log"] = ("appended the new entries of %s" % ", ".join(took) if took
                      else "kept main's: the newest branch would remove a line of it")
        if rewrote:
            out["log"] += "; not taken, the branch rewrote its log: %s" % ", ".join(rewrote)
    out["writes"] = {p: t for p, t in cur.items() if t != main_text.get(p)}
    return out


def _pause(now):
    import pipeline_pause as PP     # an unreadable pause store reads paused (its own rule)
    return PP.blocks(None, now)


def _off():
    import control as C
    return C.blocked({"family": FAMILY})


def _need(text, now):
    """The hand-off record first; the NEEDS CONDUCTOR line only while it is owed (design.md §7 step 3)."""
    import list_effect as LE
    import re
    import handoff_record as HR
    m_br = re.search(r"outside-review branch (\S+)", text)
    m_id = re.search(r"\b((?:[A-Z][A-Z0-9]*_){2,}[A-Z0-9]+)\b", text)
    if "is not landed" in text:
        kind, outcome, reason = "outside-review branch not landed", "refused", "independent"
    else:
        kind, outcome, reason = "other", "info", "-"
    about = ("branch:" + m_br.group(1)) if m_br else "run:outside_review_lander"
    rec, _ = HR.shadow_write({"writer": "outside_review_lander", "ticket": m_id.group(1) if m_id else "none",
                              "about": about, "kind": kind, "outcome": outcome, "reason": reason,
                              "evidence": about, "text": "NEEDS CONDUCTOR (outside_review_lander): " + text}, now=now)
    if not HR.old_line_owed(rec):
        return None
    return LE.conductor_need(text, now, source="outside_review_lander")


SEAT = "BENCH"
LANDER_ITEM = "RIMMANDRAKE_LAND_OUTSIDE_REVIEW_BRANCHES_HAND_LANDED_EIGHT"
TICKET_PREFIX = "RIMMANDRAKE_READ_OUTSIDE_REVIEW_CODE_"
CLI_TIMEOUT_S = 1800  # budget: class=call (a cli file that publishes its ledger line)


def ticket_id(tip):
    return TICKET_PREFIX + tip[:12].upper()


def ticket_argv(b, tip):
    """-> the `rimflow file` argv (without --seat/--publish) of the reader ticket of a waiting branch `b` at full `tip`."""
    title = ("Read outside-review branch %s at tip %s: %s. Run the changed test on Archmagi on the real code and on a "
             "planted fault. Then land the change with ./publish, or refuse it, and commit "
             "%s/%s.txt holding the one line 'landed %s' or 'refused %s'"
             % (b["branch"], tip, b["why"][:600], RECEIPTS, tip, b["branch"], b["branch"]))  # cut-ok: a title; git diff of the branch holds every path
    return ["file", ticket_id(tip), "--for", SEAT, "--kind", "task", "--title", title,
            "--effect", "cmd:python3 src/RimMandrake/rimflow/outside_review_lander.py settled %s %s" % (b["branch"], tip),
            "--caused-by", LANDER_ITEM, "--independent", "each outside-review tip is read on its own",
            "--why", "outside_review_lander: a waiting code branch gets its reader through the Workshop Pipeline "
                     "(design/specs/2026-11-30-outside-review-lander/boundary.md a-waiting-branch-is-named-once)"]


def _file(argv):
    """Run `rimflow file` as this program. -> (rc, its words)."""
    cmd = [sys.executable, os.path.join(HERE, "cli.py")] + argv + ["--seat", SEAT, "--publish"]
    env = dict(os.environ, RIMFLOW_SEAT=SEAT, RM_FILING_PROGRAM="outside_review_lander._file",
               RM_ROLE_UNIT=os.environ.get("RM_ROLE_UNIT") or "rm-outside-review-land.service")
    for k in ("CLAUDE_SESSION_ID", "CLAUDE_CODE_SESSION_ID"):     # never a window's session
        env.pop(k, None)
    try:
        r = subprocess.run(cmd, cwd=REPO, env=env, capture_output=True, text=True, errors="replace",
                           stdin=subprocess.DEVNULL, timeout=CLI_TIMEOUT_S)
    except (OSError, subprocess.TimeoutExpired) as e:
        return 99, "%s: %s" % (type(e).__name__, e)
    return r.returncode, ((r.stdout or "") + (r.stderr or "")).strip()


def settled(root, branch, tip):
    """-> (code, why): 1 while the plan reads `branch` at exactly `tip` as waits; 0 when it does not (landed, refused,
    gone or moved on); 2 when the plan could not be read."""
    try:
        p = plan(root, fetch=True)
    except (CouldNotLook, OSError) as e:
        return COULD_NOT_LOOK, "the plan could not be read: %s" % e
    for b in p["branches"]:
        if b["branch"] == branch:
            if not tip.startswith(b["tip"]) or len(tip) < len(b["tip"]):
                return 0, "%s now points at %s, not %s: that tip has its own ticket" % (branch, b["tip"], tip[:12])
            if b["class"] == "waits":
                return 1, "%s at %s waits: %s" % (branch, b["tip"], b["why"])
            return 0, "%s at %s is %s: %s" % (branch, b["tip"], b["class"], b["why"])
    return 0, "%s is gone from origin" % branch


def _publish(root, msg, paths):
    try:
        r = subprocess.run([os.path.join(root, "publish"), "-m", msg] + paths, cwd=root, capture_output=True,
                           text=True, errors="replace", stdin=subprocess.DEVNULL, timeout=PUBLISH_TIMEOUT_S)
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, str(e)
    said = (r.stdout + r.stderr).strip()
    sha = [ln.split()[1] for ln in said.splitlines() if ln.startswith("PUBLISHED ")]
    return (sha[0] if sha else False), said


def state_dir(create):
    d = os.environ.get("RM_OUTSIDE_REVIEW_LAND_DIR")
    if not d:
        import doorbell
        d = os.path.join(doorbell.state_dir(), "outside_review_land")
    if create:
        os.makedirs(d, exist_ok=True)
    return d


def _read_json(p, default):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _write_json(p, obj):
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, sort_keys=True)
    os.replace(tmp, p)


def level(root, paths):
    """Before a write: HEAD must hold origin/main's version of each path. -> None, or why nothing may be written."""
    def behind():
        return [p for p in paths if git(root, "rev-parse", "-q", "--verify", "HEAD:" + p, ok_codes=(0, 1)).strip()
                != git(root, "rev-parse", "-q", "--verify", "origin/main:" + p, ok_codes=(0, 1)).strip()]
    late = behind()
    if not late:
        return None
    try:
        git(root, "pull", "--rebase", "-q", "origin", "main")
    except CouldNotLook as e:
        return "the clone is behind origin/main on %s and a plain pull --rebase refused: %s" % (", ".join(late), e)
    late = behind()
    return "the clone is still behind origin/main on %s" % ", ".join(late) if late else None


def on_origin(root, writes):
    """-> origin/main's commit when, after a fetch, it holds each written path with the text written; else None."""
    git(root, "fetch", "-q", "origin", "main")
    for path, text in writes.items():
        if blob(root, "origin/main", path) != text:
            return None
    return git(root, "rev-parse", "origin/main").strip()


def tick(root=None, apply=False, fx=None, now=None):
    """One beat. -> (exit code, reading). fx (tests): pause(now), off(), need(text, now), publish(root, msg, paths),
    fetch (bool)."""
    fx = fx or {}
    root = root or os.environ.get("RM_OUTSIDE_REVIEW_LAND_ROOT") or REPO
    now = time.time() if now is None else now
    d = state_dir(apply)
    reading = {"at": now, "root": root, "status": None}

    def done(code, **kw):
        reading.update(kw)
        if apply:
            _write_json(os.path.join(d, "reading.json"), reading)
        return code, reading
    try:
        why = fx.get("pause", _pause)(now)
    except Exception as e:  # noqa: BLE001 - a pause that cannot be read is a pause
        why = "the pause store could not be read (%s: %s)" % (type(e).__name__, e)
    if not why:
        try:
            why = fx.get("off", _off)()
        except Exception as e:  # noqa: BLE001 - an unreadable control store is a stop
            why = "the control store could not be read (%s: %s)" % (type(e).__name__, e)
    if why:
        return done(PAUSED, status="paused", why=why)
    try:
        for attempt in range(2):
            p = plan(root, fetch=attempt == 0 and fx.get("fetch", True))
            if not apply or not p["writes"]:
                break
            why = level(root, sorted(p["writes"]))
            if why:
                raise CouldNotLook(why)
            if git(root, "rev-parse", "origin/main").strip() == p["main"]:
                break
        else:
            raise CouldNotLook("origin/main moved again while leveling the review plan")
    except CouldNotLook as e:
        return done(COULD_NOT_LOOK, status="could_not_look", why=str(e))
    reading.update(branches=p["branches"], log=p["log"], main=p.get("main"))
    if p["status"] == "no_branches":
        return done(OK, status="no_branches")
    landing = [b for b in p["branches"] if b["class"] == "lands"]
    waiting = [b for b in p["branches"] if b["class"] == "waits"]
    if apply:
        # each waiting tip gets one reader ticket (filed.json); a NEEDS CONDUCTOR line only when the filing fails, once
        # per tip (named.json). A tip named before tickets existed has no filed row and is filed now.
        named = _read_json(os.path.join(d, "named.json"), {})
        filed = _read_json(os.path.join(d, "filed.json"), {})
        for b in waiting:
            key = "%s@%s" % (b["branch"], b["tip"])
            if key in filed:
                continue
            tip = b.get("full_tip") or b["tip"]
            rc, said = fx.get("file", _file)(ticket_argv(b, tip))
            if rc == 0 or (ticket_id(tip) in (said or "") and "already exists" in (said or "")):
                filed[key] = {"at": now, "id": ticket_id(tip)}
                b["ticket"] = ticket_id(tip)
                continue
            b["ticket_refused"] = " ".join((said or "").split())
            if key in named:      # this tip's line is written already (by this rule or by the rule before tickets)
                continue
            fx.get("need", _need)(
                "outside-review branch %s (tip %s) is not landed: %s. Its reader ticket %s could not be filed (exit %s: "
                "%s); the next beat files again (outside_review_lander.py)"
                % (b["branch"], b["tip"], b["why"], ticket_id(tip), rc, b["ticket_refused"]), now)
            named[key] = now
        _write_json(os.path.join(d, "named.json"), named)
        _write_json(os.path.join(d, "filed.json"), filed)
    if not p["writes"]:
        return done(OK, status="nothing_to_land", landed=[], waiting=[b["branch"] for b in waiting])
    if not apply:
        return done(OK, status="would_land", writes=sorted(p["writes"]), landing=[b["branch"] for b in landing],
                    waiting=[b["branch"] for b in waiting])
    paths = sorted(p["writes"])
    for path, text in p["writes"].items():
        full = os.path.join(root, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(text)
    names = [b["branch"][len(PREFIX):] for b in landing]
    msg = ("outside review lander: land %d records-only branch(es)%s\n\nBranches: %s\nLog: %s\n"
           % (len(landing), "" if landing else " (the log only)", ", ".join(PREFIX + n for n in names) or "none",
              p["log"] or "unchanged"))
    pub = fx.get("publish", _publish)
    sha, said = pub(root, msg, paths)
    extra = {}
    if not sha and PUBLISH_RERUN_WORDS in (said or "").lower():
        # another writer of the shared clone moved HEAD under this publish (Archmagi, 2026-11-30 22:12 PST); the commit
        # is intact on HEAD, and publish's own repair is one more run
        sha, again = pub(root, msg, paths)
        said = "%s\n(run again: %s)" % (said, again)
        extra["publish_runs"] = 2
    if not sha:
        # publish's own words are not the outcome: in the dispatch clone the tick's clone sync can push the commit
        # first, and publish then says "nothing to publish" (Archmagi, 2026-11-30 20:45 PST). Origin decides.
        try:
            sha = on_origin(root, p["writes"])
        except CouldNotLook as e:
            said += "\n(origin could not be read after it: %s)" % e
        if not sha:
            return done(NOT_LANDED, status="not_landed", why=said, writes=paths)
        extra["publish_said"] = said
    return done(OK, status="landed", sha=sha, writes=paths, landed=[b["branch"] for b in landing],
                waiting=[b["branch"] for b in waiting], **extra)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("plan", help="what one beat would do; writes nothing")
    t = sub.add_parser("tick", help="one beat")
    t.add_argument("--apply", action="store_true", help="write, publish and name (else the same as plan)")
    st = sub.add_parser("settled", help="exit 1 while the branch at that tip waits, 0 when not, 2 could not look")
    st.add_argument("branch", help="outside-review/<name>")
    st.add_argument("tip", help="the full tip")
    for s in sub.choices.values():
        s.add_argument("--root", help="the clone (default: this repo, or RM_OUTSIDE_REVIEW_LAND_ROOT)")
    a = ap.parse_args(argv)
    if a.cmd == "settled":
        code, why = settled(a.root or REPO, a.branch, a.tip)
        print("outside_review_lander settled: %s: %s" % ({0: "HOLDS", 1: "WAITS", 2: "COULD NOT LOOK"}[code], why))
        return code
    code, r = tick(root=a.root, apply=(a.cmd == "tick" and a.apply))
    print("outside_review_lander: %s%s" % (r["status"], (": " + r["why"]) if r.get("why") else ""))
    for b in r.get("branches") or []:
        print("  %-7s %s (%s): %s" % (b["class"], b["branch"], b["tip"], b["why"]))
    if r.get("log"):
        print("  log: %s" % r["log"])
    if r.get("sha"):
        print("  PUBLISHED %s" % r["sha"])
    return code


if __name__ == "__main__":
    sys.exit(main())
