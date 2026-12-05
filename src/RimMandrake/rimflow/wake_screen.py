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
      answer     today's answer-first line (answer_first.py): how long he waited for a first line
A source that raises or hangs reads COULD NOT LOOK with its cause; an empty source reads none (looked)
(run_end_wake.state_block). Each source shows at most its own count of lines and names the command that lists the
rest. So the state block is at most SCREEN_LINES lines of at most LINE_N characters; his words are never cut.
His messages typed in the old window stay in `seat_restart.py wake` (the wake prompt runs it first); this screen
does not copy them. It only prints. Page: design/specs/2026-12-04-conductor-review/boundary_wake_screen.md.

    wake_screen.py          the screen
"""
import os
import sys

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
        ("pipe", 3, "./pipe show"),
        ("answer", 1, "answer_first.py report --date <day>"))
SCREEN_LINES = 1 + sum(n for _, n, _ in CAPS)
# budget: danger=a hung source (a ledger load on a stuck disk) holds the wake with no end; ends no work: that source
# reads COULD NOT LOOK. Measured need: now.py's slowest reader 3.7 s (2026-11-27); 12x it, the same as now.py
DEADLINE_S = 45


def cap(text, n, whole):
    """-> at most n lines of text, each at most LINE_N chars; a cut names the command that prints it whole."""
    rows = [x.rstrip() for x in (text or "").splitlines() if x.strip()]
    mark = " [cut: %s]" % whole
    rows = [x if len(x) <= LINE_N else x[:max(0, LINE_N - len(mark))] + mark for x in rows]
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


def _answer():
    import answer_first as AF
    return AF.report()


def readers():
    import now as N
    base = dict(W.default_readers())
    srcs = {"records": _records, "owed": _owed, "incidents": _incidents, "runs": N.live_runs,
            "locks": base["locks"], "accounts": base["accounts"], "pipe": base["pipe"], "answer": _answer}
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
    return door_words(unread) + "\n\n" + block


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
