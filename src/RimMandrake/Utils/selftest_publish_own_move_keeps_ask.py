#!/usr/bin/env python3
"""publish.land(): a branch move this publish made itself (the replay, a DLL rebuild commit) is not "HEAD moved after the ask".

Seen 2026-12-12 three times in a row on one FlowWorks landing (RIMMANDRAKE_FIX_STEEL_BRIDGE_RAILS_TOWERS_CABLES_AND_JETTY_LOAD,
SteveDesktop, a busy origin): attempt 1 replayed the asked commit, took origin's DLL, rebuilt it and committed the rebuild
(HEAD moved, by this publish); origin moved before the push; attempt 2 compared the new HEAD with the commit asked at the
start and refused "HEAD moved from <asked> to <its own rebuild> after the ask ... A DLL rebuild requires moving the branch".
Nothing landed. The danger guarded: a commit landing in the clone from OUTSIDE the publish (a helper's) must still be
refused or stranded, never pushed by someone else's publish; only this publish's own moves advance the ask.

Offline, no git: land() runs on fakes of rebase / rebuild_dlls / out / run / _fetch / push_lock that act like one busy
origin. Case 1 must land on the second attempt (red on the code before the fix: Refuse). Case 2 (can-fail): a commit that
arrives from outside between attempts is still refused.

    python3 src/RimMandrake/Utils/selftest_publish_own_move_keeps_ask.py
"""
import contextlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import publish as P  # noqa: E402


class _Run:
    def __init__(self, rc, err=""):
        self.returncode, self.stderr, self.stdout = rc, err, ""


class _Lock:
    @contextlib.contextmanager
    def released(self):
        yield


def _fake(state, outside_commit_after_first=False):
    """Install fakes on P; return a restore callable. state: head, up, pushes."""
    saved = {k: getattr(P, k) for k in ("rebase", "rebuild_dlls", "out", "run", "_fetch", "push_lock", "target_ref",
                                        "ref_exists", "is_ancestor", "clone_lock", "before_push", "warn_stranded")}

    def rebase(top, pinned=None):
        # the real check: the clone's HEAD must still be the asked commit
        if pinned is not None and state["head"] != pinned:
            raise P.Refuse("HEAD moved from %s to %s after the ask; landed pinned commit %s without moving this clone's "
                           "branch. A DLL rebuild requires moving the branch." % (pinned, state["head"], pinned))
        state["head"] = state["head"] + "+replayed"          # this publish moves the branch onto origin
        return {"Some.dll"}                                   # origin's DLL taken: rebuild

    def rebuild_dlls(top, dlls):
        state["head"] = state["head"] + "+rebuilt"           # this publish commits the rebuilt DLL

    def out(top, *a):
        if a[:1] == ("rev-parse",):
            return state["head"] if a[1] == "HEAD" else state["up"]
        return ""

    def run(top, *a, **kw):
        if a[:-1] != ("push", "-q", P.REMOTE):
            raise AssertionError("unexpected command: %r" % (a,))
        source, _ = a[-1].split(":", 1)
        state["pushes"].append(state["head"] if source == "HEAD" else source)
        if len(state["pushes"]) == 1:
            state["up"] = "U1"                                # origin moved under the first push
            if outside_commit_after_first:
                state["head"] = state["head"] + "+helper"     # a commit lands in the clone from outside
            return _Run(1, "! [rejected] main -> main (fetch first)")
        return _Run(0)

    @contextlib.contextmanager
    def push_lock(priority=False):
        yield _Lock()

    P.rebase, P.rebuild_dlls, P.out, P.run = rebase, rebuild_dlls, out, run
    P._fetch = lambda top, check=True: None
    P.push_lock = push_lock
    P.target_ref = lambda top: ("main", "origin/main", P.BRANCH)
    P.ref_exists = lambda top, ref: True
    P.is_ancestor = lambda top, a, b: False
    P.clone_lock = lambda top: contextlib.nullcontext()
    P.before_push = None
    P.warn_stranded = lambda s: None

    def restore():
        for k, v in saved.items():
            setattr(P, k, v)
    return restore


def main():
    fails = []
    state = {"head": "A", "up": "U0", "pushes": []}
    restore = _fake(state)
    try:
        got = P.land("/nowhere", pinned="A")
        print("  case 1: landed %s after %d push(es)" % (got, len(state["pushes"])))
        if len(state["pushes"]) != 2:
            fails.append("case 1: want two pushes (one race, one landing), got %d" % len(state["pushes"]))
        elif state["pushes"][1] != "A+replayed+rebuilt+replayed+rebuilt":
            fails.append("case 1: retry must push the second replay and rebuild, got %s" % state["pushes"][1])
    except P.Refuse as e:
        fails.append("case 1: this publish's own branch move read as HEAD moved after the ask: %s" % e)
    finally:
        restore()

    state = {"head": "A", "up": "U0", "pushes": []}
    restore = _fake(state, outside_commit_after_first=True)
    try:
        got = P.land("/nowhere", pinned="A")
        fails.append("case 2 (can-fail): a commit from outside between attempts was pushed: %s" % got)
    except P.Refuse as e:
        print("  case 2: an outside commit is still refused: %s" % str(e)[:100])
    finally:
        restore()

    if fails:
        print("FAIL\n  " + "\n  ".join(fails))
        return 1
    print("PASS selftest_publish_own_move_keeps_ask")
    return 0


if __name__ == "__main__":
    sys.exit(main())
