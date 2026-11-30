#!/usr/bin/env python3
"""Stop hook, the filing gate's last door (item RIMMANDRAKE_REFUSE_FILING_WITHOUT_EVIDENCE_WHY_NOT_FIX_IT_NOW; page
design/specs/2026-11-24-filing-gate/boundary.md; gate src/RimMandrake/rimflow/filing_gate.py). A helper run whose filing
of work was refused, and that has not resolved the refusal, is kept going while its context is still loaded: the
refusal told it to do the work, and a run that ends there drops the finding on the floor. The same stop holds a run that
filed two or more tickets under one `--caused-by` parent with neither an order nor --independent
(order_signals.unordered_sets; design/specs/2026-11-30-file-carries-its-order/boundary.md).

Active only in a run with a unit (RM_ROLE_UNIT); otherwise exit 0, silent.
  RM_DISPATCHER_STATE  the state folder that holds filing_refusals/<unit>.jsonl (default doorbell.DEFAULT_STATE)
  RM_STOP_BLOCKS_DIR   where the per-unit counter lives (default: the temp dir, a role run's own TMPDIR)
It blocks at most MAX_BLOCKS times per unit; the next stop lets the run end and says so on stderr (the run-end text of
detached_helper.finish still names each refusal). A record that cannot be read blocks nothing and says "could not look".
Always exit 0; a block is {"decision": "block", "reason": ...} on stdout. Tests: selftest_filing_refusal_before_stop.py, selftest_order_signals.py.
"""
import json
import os
import re
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "rimflow"))
MAX_BLOCKS = 2     # the same bound as role_result_before_stop.py: an unbounded loop is worse than an unresolved refusal


def counter_path(unit):
    d = os.environ.get("RM_STOP_BLOCKS_DIR") or tempfile.gettempdir()
    return os.path.join(d, "rm_filing_refusal_before_stop.%s.count" % re.sub(r"[^A-Za-z0-9_.-]", "_", unit or "nounit"))


def blocks_so_far(path):
    try:
        with open(path, encoding="utf-8") as f:
            return int(f.read().strip() or 0)
    except (OSError, ValueError):
        return 0


def main(stdin_text, env=None):
    env = os.environ if env is None else env
    unit = (env.get("RM_ROLE_UNIT") or "").strip()
    if not unit:
        return 0
    try:
        import doorbell
        import filing_gate
        state = env.get("RM_DISPATCHER_STATE") or doorbell.DEFAULT_STATE
        left, why = filing_gate.read_refusals(unit, state)
    except Exception as e:  # noqa: BLE001 - the hook never stops a run on its own fault
        left, why = None, "%s: %s" % (type(e).__name__, e)
    if left is None:
        print("filing_refusal_before_stop: could not look (%s); the run may end" % why, file=sys.stderr)
        left = []
    try:
        import model
        import order_signals
        led = (env.get("RIMFLOW_LEDGER") or "").strip()
        if led:                 # a throwaway ledger: the cli's own redirect (cli._bind_paths)
            model.EVENTS = led
        sets = order_signals.unordered_sets(model.read(), unit)
    except Exception as e:  # noqa: BLE001 - the hook never stops a run on its own fault
        sets = []
        print("filing_refusal_before_stop: could not look at the order of the run's sets (%s: %s)"
              % (type(e).__name__, e), file=sys.stderr)
    if not left and not sets:
        return 0
    path = counter_path(unit)
    n = blocks_so_far(path)
    if n >= MAX_BLOCKS:
        print("filing_refusal_before_stop: %d refusal(s) and %d set(s) with no order still open after %d blocks, letting "
              "the run end (the run-end text names each refusal): %s" % (len(left), len(sets), n, ", ".join(
                  [r["id"] for r in left] + [i for _, ids in sets for i in ids])), file=sys.stderr)
        return 0
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(str(n + 1))
    except OSError as e:     # no counter, no block: an unbounded loop is worse than an unresolved refusal
        print("filing_refusal_before_stop did not run (block counter %s: %s); the run may end" % (path, e),
              file=sys.stderr)
        return 0
    lines = []
    if left:
        lines += ["FILING REFUSED AND NOT RESOLVED (stop %d of %d blocked). This run's filing of work was refused, and "
                  "the refusal stands:" % (n + 1, MAX_BLOCKS)]
        lines += ["  %s: %s" % (r["id"], r.get("title") or "") for r in left]
        lines += ["Resolve each, in one of three ways (rimflow file or spawn, with the same id):",
                  "  did      do the work now, test first, land it, then: --did-it <sha> (a commit on origin/main)",
                  '  filed    the run cannot do it now: file again with --not-now "<class>: <evidence>" (a return '
                  'for a suspected order: with --blocked-on <ITEM> or --independent "<why>")',
                  '  dropped  it is not worth the touch (CLAUDE.md test 1): --not-worth-it "<why>"']
    if sets:
        lines += ["A SET WITH NO ORDER (stop %d of %d blocked). This run filed two or more tickets under one parent, "
                  "and these have neither an order nor --independent:" % (n + 1, MAX_BLOCKS)]
        lines += ["  under %s: %s" % (parent, ", ".join(ids)) for parent, ids in sets]
        lines += ["Give each one an order: `rimflow block <ID> --on <ITEM>` (it follows that ticket). Or, when no order "
                  "is needed, say why in one note on the parent, which covers the whole set: `rimflow note <PARENT> "
                  '--text "%s <why these need no order>"` (or one note on a ticket: `rimflow note <ID> --text "%s '
                  '<why>"`). Next time, file with --independent "<why>".'
                  % (order_signals.INDEPENDENT_NOTE, order_signals.INDEPENDENT_NOTE)]
    print(json.dumps({"decision": "block", "reason": "\n".join(lines)}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.stdin.read()))
