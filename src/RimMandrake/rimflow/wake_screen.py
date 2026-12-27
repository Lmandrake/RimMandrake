#!/usr/bin/env python3
"""wake_screen.py: the one wake screen of a Conductor window, made by a program (step 5 of the Conductor rebuild; his
card answer of about 9:17 AM PST 2026-12-04: "Small records during the work", "plus a wake screen made by a program").

WHAT. One screen, in this order:
  * his words through the owner door that no window has read, WHOLE (owner_door.py; read only, marks nothing);
  * then one state block, each line stamped with the Pacific time of its reading and named by its source:
      records    the newest judgment records (conductor_record.py): decision, reason, not read, next act
      owed       the head of what the Conductor owes (`rimflow queue CONDUCTOR --owed`): promises to him, stops
      incidents  the open incidents (incident.py told.jsonl): the exceptions
      runs, locks, accounts, pipe   the system: live detached runs, the games, accounts LEFT, the pipe
      solo       the HanSolo runs (WholeGame's included): the next-step program's line, running, DONE, walk requests, his questions, STOP set
                 (_solo; read from the run folders, synced from both machines; owner 2026-12-20: "optimize you more for
                 running multiple Solo runs and the WholeGame agent, tracking their needs")
      answer     today's answer-first line (answer_first.py): how long he waited for a first line
A source that raises or hangs reads COULD NOT LOOK with its cause; an empty source reads none (looked)
(run_end_wake.state_block). Each source shows at most its own count of lines and names the command that lists the
rest. So the state block is at most SCREEN_LINES lines of at most LINE_N characters; his words are never cut.
His messages typed in the old window stay in `seat_restart.py wake` (the wake prompt runs it first); this screen
does not copy them. It only prints. Page: design/specs/2026-12-04-conductor-review/boundary_wake_screen.md.

    wake_screen.py          the screen
"""
import json
import os
import re
import stat
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (HERE, os.path.dirname(HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import run_end_wake as W  # noqa: E402

LINE_N = 200          # a cut of one shown line; the cut says so, and the source's command prints it whole
# lines per source, and the command that prints the source whole; their sum plus the header is the screen's size
CAPS = (("records", 6, "conductor_record.py list -n 50"),
        ("owed", 6, "rimflow queue CONDUCTOR --owed"),
        ("incidents", 4, "incident.py told.jsonl (rimflow incidents)"),
        ("runs", 6, "detached_helper.py status"),
        ("locks", 3, "game_lock.py query all"),
        ("accounts", 4, "account_usage.py now"),
        ("solo", 9, "~/hansolo/harness/fleet.py --text"),
        ("pipe", 1, "./pipe show"),
        ("answer", 1, "answer_first.py report --date <day>"))
SCREEN_LINES = 1 + sum(n for _, n, _ in CAPS)
# budget: danger=a hung source (a ledger load on a stuck disk) holds the wake with no end; ends no work: that source
# reads COULD NOT LOOK. Measured need: now.py's slowest reader 3.7 s (2026-11-27); 12x it, the same as now.py
DEADLINE_S = 45


def cap(text, n, whole):
    """Limit source rows here. The width limit applies after state_block adds its time and source."""
    rows = [x.rstrip() for x in (text or "").splitlines() if x.strip()]
    if len(rows) > n:
        rows = rows[:n - 1] + ["(+%d more line(s): %s)" % (len(rows) - n + 1, whole)]
    return "\n".join(rows)


def _records():
    import conductor_record as CR
    rows, notices = CR.newest_rows(5)
    if notices:
        rows.append(" ".join(notices))
    return [" ".join(row.splitlines()) for row in rows]


def _owed():
    return W._tool("src/RimMandrake/rimflow/cli.py", "queue", "CONDUCTOR", "--owed")


def _incidents():
    import incident as I
    rows = I.read_rows()
    if rows is None:
        raise RuntimeError("told.jsonl does not parse: %s" % I.told_path())
    incs, _ = I.fold(rows)
    out = []
    for inc in incs.values():
        if inc.get("state") == "closed":
            continue
        out.append("%s rung %s: %s" % (inc.get("cause"), inc.get("rung"), inc.get("plan") or "(no plan yet)"))
    return "\n".join(out)


# budget: danger=a run read as running after it stopped writing, or as idle while it writes; ends no work: it only classes
# budget: a run on the wake screen; evidence=solo_loop.sh sessions write PROGRESS, metrics and outbox within minutes
SOLO_LIVE_S = 900          # a run that wrote within this is running
# budget: danger=an old DONE or STOP shown as news; ends no work: it only chooses which runs the wake names
SOLO_RECENT_S = 86400      # DONE and STOP older than this are history, not news
# budget: danger=a run named as waiting after it went back to work; ends no work: HanSolo writes the mark every 10 minutes and it
# budget: reaches this machine with the next sync, so a mark older than this was not renewed
SOLO_MARK_S = 1800
JOB_WATCH = "/mnt/d/ClaudeWork/rimmandrake/job_watch/reading.json"      # the last look of job_watch.py (rm-job-watch.timer, Archmagi)


def _next_step(root, now):
    """-> the one line of the last tick of ~/hansolo/harness/next_step.py (the program that starts each due review and
    fix pass): what it could not do, or could not look at, with the cause. The program writes the line; this only shows
    it or, when the tick is old, the program's "NO TICK since" line; an absent tick is said, so silence never reads as "nothing due"."""
    path = os.path.join(root, "state", "next_step.json")
    try:
        with open(path, encoding="utf-8") as fh:
            rec = json.load(fh)
        return rec["stale_line" if now - rec["at"] > rec["stale_s"] else "line"]
    except FileNotFoundError:
        return "next step: NO TICK on this machine yet (python3 ~/hansolo/harness/next_step.py look)"
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        return "next step: COULD NOT LOOK (%s: %s)" % (path, e.__class__.__name__)


def _quiet_waits(now, path=None):
    """-> [line] of the long waits that job_watch.py measured at its last look and told nobody: game days passed, last sign of
    work, or that the game time could not be read. No reading, or an old one: no line (its own alarm says that it stands still)."""
    try:
        with open(path or JOB_WATCH, encoding="utf-8") as fh:
            r = json.load(fh)
        quiet = r.get("quiet") if now - r["at"] < SOLO_MARK_S else None
        return ["quiet waits on a held game %d: %s" % (len(quiet), ", ".join("%s (%s)" % (re.sub(r"-\d{8}T\d{6}Z$", "", n), t)
                                                                             for n, t in sorted(quiet.items())))] if quiet else []
    except FileNotFoundError:
        return []
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        return ["quiet waits on a held game: COULD NOT LOOK (%s)" % type(e).__name__]


def _solo(root=None, now=None):
    """-> the HanSolo runs' needs, from the clone's own files (no ssh, no model): the line of the
    next-step program (_next_step), the runs writing now, the runs that waited most of their last hour, the DONE and STOP of the last day, the walk requests not yet answered (outbox/walk_request*.md;
    walk.py end moves an answered one to outbox/answered/), and the runs with questions for him (outbox/questions.md,
    outbox/FOR_HIM.md). A run folder that cannot be read gets its own COULD NOT LOOK line, after the others.
    Run files: ~/hansolo/harness/RUN_FILES.md."""
    root = root or os.environ.get("HANSOLO_ROOT") or os.path.expanduser("~/hansolo")
    runs = os.path.join(root, "runs")
    if not os.path.isdir(runs):
        raise RuntimeError("no HanSolo runs folder at %s" % runs)
    now = time.time() if now is None else now
    rows = {"running": [], "waiting": [], "done": [], "stop": [], "walk": [], "questions": []}
    unread = []
    short = lambda n: re.sub(r"-\d{8}T\d{6}Z$", "", n)            # noqa: E731 - the stamp is in the folder name
    for name in sorted(os.listdir(runs)):
        try:
            _solo_run(os.path.join(runs, name), name, now, rows)
        except OSError as e:
            what = os.path.relpath(e.filename, runs) if e.filename else name
            unread.append("run %s: COULD NOT LOOK (%s: %s)" % (short(name), type(e).__name__, what))
    said = (("running", "running"), ("waiting", "WAITED MOST OF THE LAST HOUR"), ("done", "DONE in the last day (next: review, fix pass or walk)"),
            ("walk", "walk requests waiting (WALKS_READY.md)"), ("questions", "questions for him (outbox)"),
            ("stop", "STOP set in the last day"))
    return "\n".join([_next_step(root, now)] + ["%s %d: %s" % (label, len(rows[k]), ", ".join(map(short, rows[k])))
                                               for k, label in said if rows[k]] + _quiet_waits(now) + unread)


def _solo_waits(d, now):
    """-> what the run `d` waited for in most of its last hour (metrics/waiting.json, by ~/hansolo/harness/long_wait.py mark on the run's
    own machine), or None."""
    try:
        with open(os.path.join(d, "metrics", "waiting.json"), encoding="utf-8") as fh:
            m = json.load(fh)
        return str(m["line"]) if now - m["at"] < SOLO_MARK_S else None
    except (FileNotFoundError, NotADirectoryError):
        return None
    except (ValueError, KeyError, TypeError) as e:
        return "COULD NOT LOOK: waiting.json (%s)" % type(e).__name__


def _solo_run(d, name, now, rows):
    """Add the run folder `d` to the rows it belongs to. Raises OSError when the folder cannot be read."""
    try:
        if not stat.S_ISREG(os.stat(os.path.join(d, "LABEL")).st_mode):
            return
    except (FileNotFoundError, NotADirectoryError):
        if os.path.islink(d) and not os.path.exists(d):
            raise                                       # the run folder is a link whose target is not here
        return                                          # not a run
    # the link's own time: a link in a synced run folder can point to a target that is not on this machine
    last = max((e.stat(follow_symlinks=False).st_mtime for e in os.scandir(d)), default=0)
    out = os.path.join(d, "outbox")
    done, stop = os.path.join(d, "DONE"), os.path.join(d, "STOP")
    if os.path.exists(done):
        if now - os.path.getmtime(done) < SOLO_RECENT_S:
            rows["done"].append(name)
    elif os.path.exists(stop):
        if now - os.path.getmtime(stop) < SOLO_RECENT_S:
            rows["stop"].append(name)
    elif now - last < SOLO_LIVE_S:
        rows["running"].append(name)
    if not os.path.exists(done):
        line = _solo_waits(d, now)
        if line:
            rows["waiting"].append("%s (%s)" % (re.sub(r"-\d{8}T\d{6}Z$", "", name), line))
    if os.path.isdir(out):
        names = os.listdir(out)
        if any(n.startswith("walk_request") and n.endswith(".md") for n in names):
            rows["walk"].append(name)
        if any(n in ("questions.md", "FOR_HIM.md") and os.path.getsize(os.path.join(out, n)) > 0 for n in names):
            rows["questions"].append(name)


def _answer():
    import answer_first as AF
    return AF.report()


def readers():
    import now as N
    base = dict(W.default_readers())
    srcs = {"records": _records, "owed": _owed, "incidents": _incidents, "runs": N.live_runs,
            "locks": base["locks"], "accounts": base["accounts"], "solo": _solo, "pipe": base["pipe"],
            "answer": _answer}
    return srcs


def capped(srcs):
    """Wrap each source so its answer is cut to its share of the screen."""
    out = {}
    for name, n, whole in CAPS:
        fn = srcs.get(name)
        if fn is None:
            continue

        def one(fn=fn, n=n, whole=whole):
            ans = fn()
            if ans is None:
                return None
            text = "\n".join(map(str, ans)) if isinstance(ans, (list, tuple)) else str(ans)
            return cap(text, n, whole)
        out[name] = one
    return out


def door_words(unread=None):
    """-> his unread words through the owner door, whole, or a line that says none or COULD NOT LOOK."""
    try:
        import owner_door as OD
        recs, torn = OD.unread_with_torn() if unread is None else unread()
    except Exception as e:  # noqa: BLE001
        return "== HIS WORDS THROUGH THE DOOR: COULD NOT LOOK (%s: %s)" % (type(e).__name__, e)
    if not recs and not torn:
        return "== HIS WORDS THROUGH THE DOOR: none unread (looked)"
    return OD.render(recs, torn)


def screen(srcs=None, unread=None, now=None, deadline_s=DEADLINE_S):
    block = W.state_block(capped(readers() if srcs is None else srcs), now=now, deadline_s=deadline_s)
    commands = {name: whole for name, _, whole in CAPS}
    lines = block.splitlines()
    for i, line in enumerate(lines):
        if len(line) > LINE_N:
            name = W._ROW.match(line).group(2)
            mark = " [cut: %s]" % commands[name]
            lines[i] = line[:LINE_N - len(mark)] + mark
    return door_words(unread) + "\n\n" + "\n".join(lines)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0
    if argv:
        print("wake_screen: unknown argument %r (wake_screen.py or --help)" % argv[0], file=sys.stderr)
        return 2
    print(screen())
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
