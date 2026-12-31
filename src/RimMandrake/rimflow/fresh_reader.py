#!/usr/bin/env python3
"""Read a fix beside its live run. Legacy reader tickets retain their briefs and effect checks.

    fresh_reader.py read --fix <sha> <path>...   start the independent read and wait for its sealed result
    fresh_reader.py file --fix <sha> <path>...   compatibility spelling for a live read
    fresh_reader.py holds <sha> <path>...        check the read or the legacy review record
"""
import argparse
import contextlib
import json
import os
import re
import shlex
import subprocess
import sys
import time
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "Utils"), os.path.join(REPO, "src", "RimMandrake")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import fresh_read_beside as beside

CRS = os.path.join(REPO, "src", "RimMandrake", "Utils", "code_review_status.py")


def ticket_id(sha):
    return "RIMMANDRAKE_READ_FIX_%s_WITH_FRESH_EYES" % re.sub(r"[^0-9A-Fa-f]", "", str(sha))[:10].upper()


@contextlib.contextmanager
def _with_crs_root(root):
    import code_review_status as crs_mod

    old = crs_mod.ROOT
    crs_mod.ROOT = str(root)
    try:
        yield crs_mod
    finally:
        crs_mod.ROOT = old


def flag_kind(rel):
    """-> "present" when `rel` is FLAGGED now and the flag was made on its present bytes, "older" when it is FLAGGED on
    older bytes (flagged before a later fix changed it), None when it is not flagged. Raises when the flags cannot be
    read. `check --record` reads DIRTY on a FLAGGED file (selftest_code_review_page_state.py pins it), so the flag is
    read here."""
    import code_review_status as CRS
    path = str(rel) if os.path.isabs(str(rel)) else os.path.join(CRS.ROOT, str(rel))
    try:
        rec = CRS.flags().get(CRS.canonical_rel(CRS.repo_rel(path)))
    except CRS.FlagsUnreadable as e:
        raise OSError(str(e))
    if not rec:
        return None
    return "present" if rec.get("sha256") is not None and rec.get("sha256") == CRS.file_hash(rec["path"]) else "older"


def holds(sha, paths, runner=None, flagged=None):
    """-> 0 when each path has a review record (READ-CLEAN on its present bytes, or FLAGGED: on its present bytes, or
    before a later fix, since nobody reviews a FLAGGED file again), 1 when one lacks it, 2 when it could not be read."""
    import code_review_status as crs_mod
    import time_budget
    run = runner or (lambda argv: subprocess.run(argv, cwd=crs_mod.ROOT, capture_output=True, text=True,
                                                 timeout=time_budget.CALL_S))
    # a flag on older bytes holds too: a file FLAGGED before a later fix is never reviewed again (code_review.md, "If
    # you are the reader of a FLAGGED file, stop"); its weekly examination reads it
    is_flagged = flagged or flag_kind
    worst = 0
    for p in paths:
        try:
            r = run([sys.executable, CRS, "check", "--record", p])
        except (OSError, subprocess.SubprocessError) as e:
            print("could not look: %s: %s" % (p, e))
            worst = 2
            continue
        out = (r.stdout or "").strip()
        if r.returncode == 0:
            print(out or "could not look: %s printed nothing (rc 0)" % p)
            worst = max(worst, 0 if out else 2)
            continue
        try:
            k = is_flagged(p)
            if k:
                print("FLAGGED  %s  (%s)" % (p, "a flag on its present bytes: the reader found and fixed" if k is True
                                             or k == "present" else "flagged on older bytes, before a later fix: nobody "
                                             "reviews it again; the weekly examination reads it"))
                continue
        except Exception as e:  # noqa: BLE001 - flags that cannot be read leave the answer unknown, never DIRTY
            print(out or "could not look: %s printed nothing (rc %s)" % (p, r.returncode))
            print("could not look: the flags of %s: %s" % (p, e))
            worst = 2
            continue
        print(out or "could not look: %s printed nothing (rc %s)" % (p, r.returncode))
        worst = max(worst, 1 if out.startswith(("DIRTY", "STALE", "OPEN")) or (r.returncode == 1 and out) else 2)
    return worst


def _paths_to_read(root, store, sha, paths):
    normed = list(dict.fromkeys(beside.clean_rel(path, root) for path in paths))
    with _with_crs_root(root):
        return [path for path in normed if not beside.completed(store, sha, [path])
                and not beside.blob_read_complete(root, store, sha, path)
                and not flag_kind(path)]


def current_completed(root, path):
    """Does the current file have a sealed read of its landed bytes?"""
    path = beside.clean_rel(path, root)
    rel = ":(literal)" + path
    sha = beside.git(root, "log", "-1", "--format=%H", "origin/main", "--", rel)
    if not sha or not completed_paths(root, sha, [path]):
        return False
    current = beside.git(root, "hash-object", "--", path)
    landed = beside.git(root, "rev-parse", sha + ":" + path)
    return current == landed


def holds_current(root, paths, legacy_sha=None):
    legacy = []
    for raw in paths:
        try:
            path = beside.clean_rel(raw, root)
            if current_completed(root, path):
                print("Fresh read already complete: " + path)
                continue
        except (beside.CouldNotLook, beside.judge.Refused, OSError, ValueError, subprocess.SubprocessError) as error:
            print("could not read a sealed result for %s: %s" % (raw, error), file=sys.stderr)
            path = str(raw)
        legacy.append(path)
    if not legacy:
        return 0
    with _with_crs_root(root):
        return holds(legacy_sha, legacy)


def completed_paths(root, sha, paths):
    full = beside.published_sha(root, sha)
    store = beside.record_store()
    normed = [beside.clean_rel(path, root) for path in paths]
    return all(beside.completed(store, full, [path]) or beside.blob_read_complete(root, store, full, path) for path in normed)


NO_READER = "none of the three readers could look -- "


def no_reader(reasons):
    """The refusal that names every reader's cause."""
    return beside.CouldNotLook(NO_READER + "; ".join(reasons))
PROVIDERS = beside.SEALED_PROVIDERS     # the order of asking: Gemini first; Codex when Gemini cannot read; Claude
#                                         when neither can (a read with no reader left is COULD NOT LOOK with three causes)


def provider_model(provider):
    """-> the model of the reader of `provider`."""
    if provider == "gemini":
        import fresh_read_gemini as G
        return G.reader_model()
    if provider == "claude":
        import fresh_read_claude as C
        return C.reader_model()
    return beside.READER_MODEL


def _plan_answer(account):
    """-> (account_plan OK | NO | COULD_NOT_LOOK, one line): `./acct can-use <account>` from the last timed pass's
    reading. A test child that names no plan folder of its own never reads the live plan (agent_runner.plan_answer's
    rule); a plan that broke is could not look, by name."""
    utils = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Utils")
    if utils not in sys.path:
        sys.path.insert(0, utils)
    import account_plan as AP
    if os.environ.get("RM_UNDER_SELFTEST") and not os.environ.get("RM_ACCOUNT_PLAN_DIR"):
        return AP.COULD_NOT_LOOK, "COULD NOT LOOK: selftest child: the live account plan is not read"
    try:
        return AP.meter_answer(account)
    except Exception as e:  # noqa: BLE001
        return AP.COULD_NOT_LOOK, "COULD NOT LOOK: the account plan broke (%s: %s)" % (type(e).__name__, e)


def route_fresh_read(root, sha, paths, *, maker_sessions=None, router_fx=None, provider="codex"):
    """-> the blind reader of `provider` ("codex", "gemini" or "claude") for this read, on this machine, with every maker
    session named (commit trailers + current env + explicit). Raises `beside.CouldNotLook` when the account plan closes
    that provider: at or under its account's leave line the read goes to the next provider (17 fresh reads ran on Codex
    on 2026-12-13 while `./acct can-use codex` read NO). A plan that cannot be read is no verdict: the route stays open."""
    from review_identity import SESSION_ENVS, parse_makers

    if provider not in PROVIDERS:
        raise beside.CouldNotLook("no fresh reader on provider %r" % provider)
    model = provider_model(provider)
    rfx = dict(router_fx or {})
    makers = []
    for s in (maker_sessions or ()):
        ss = str(s or "").strip()
        if ss and ss not in makers:
            makers.append(ss)
    for key in SESSION_ENVS:
        val = (os.environ.get(key) or "").strip()
        if val and val not in makers:
            makers.append(val)
    if not rfx.get("skip_git_makers"):
        try:
            stamps = beside.git(root, "log", "-1", "--format=%(trailers:only,unfold)", sha)
            for s in parse_makers(stamps).get("session") or ():
                ss = str(s or "").strip()
                if ss and ss not in makers:
                    makers.append(ss)
        except Exception:  # noqa: BLE001 - unreadable stamps still keep env/explicit makers
            pass

    account = {"codex": "codex", "gemini": "agy"}.get(provider)
    if account:
        import account_plan as AP
        rc, line = (rfx.get("plan_answer") or _plan_answer)(account)
        if rc == AP.NO:
            raise beside.CouldNotLook("%s is closed by the account plan: %s" % (provider.capitalize(), line))
    return {"bound": False, "provider": provider.capitalize(), "model": model, "effort": None,
            "account": account, "session": None, "blind": True, "excluded_sessions": makers, "why": "the account plan is open"}


def reader_call(provider, packet, route, store, name):
    """Run the reader of `provider` on the packet through fresh_read_beside. -> (session, verdict)."""
    return beside.read_sealed(store, packet, provider=provider, name=name, model=route.get("model"))


def repair_for(root, store, records, hand=None):
    """The repair goes back to the provider that read through fresh_read_beside: its sealed record names it, and a
    record with no reader name is Codex's (every record before the Gemini route)."""
    return beside.repair_sealed(root, store, records, hand=hand)


def read_published(root, sha, paths, hand=None, router_fx=None):
    """Read the published bytes beside the caller. Both CLI spellings use this path. `hand`: the Conductor window's
    order WHY of a fix on a switched-off mod (check_stops; a launched run carries its order from its launch).
    The reader is Gemini, Codex or Claude: Gemini first; when its route is closed, or its call cannot look, the read goes to
    Codex at once, then to Claude, and when none can look the read is COULD NOT LOOK naming the three causes."""
    root = Path(root)
    full = beside.published_sha(root, sha)
    store = beside.record_store()
    beside.index_read_blobs(root, store, full, paths)
    owed = _paths_to_read(root, store, full, paths)
    if not owed:
        print("No paths need a fresh read.")
        return 0
    gate = beside.check_stops(owed, hand=hand)
    order = (gate or {}).get("order")
    rfx = dict(router_fx or {})
    name = beside.job_name("Fresh read", owed, full)
    reasons = []

    def open_route(provider):
        """-> the route, or False after its cause went to `reasons` (a closed route is no empty answer: it has a cause)."""
        cause, route = None, None
        try:
            route = route_fresh_read(root, full, owed, router_fx=router_fx, provider=provider)
        except beside.CouldNotLook as error:
            cause = error
        if cause is not None:
            reasons.append("%s: %s" % (provider.capitalize(), cause))
            return False
        return route

    routes = {}
    for provider in PROVIDERS:          # ask in order and stop at the first open route: Claude is asked only when the others are closed
        routes[provider] = open_route(provider)
        if routes[provider] is not False:
            break

    def reader_fn(packet):
        for provider in PROVIDERS:
            if provider not in routes:
                routes[provider] = open_route(provider)
            route = routes[provider]
            if route is False:
                continue
            try:
                if "reader" in rfx:
                    session, verdict = rfx["reader"](packet, route)
                else:
                    session, verdict = reader_call(provider, packet, route, store, name)
            except (beside.CouldNotLook, OSError, ValueError, subprocess.SubprocessError) as error:
                reasons.append("%s: %s" % (provider.capitalize(), error))
                continue
            who = {"provider": provider.capitalize(), "model": route.get("model")}
            return session, verdict, who
        raise no_reader(reasons)

    if all(route is False for route in routes.values()) and len(routes) == len(PROVIDERS):
        raise no_reader(reasons)
    repair_fn = rfx.get("repair") or (lambda records: repair_for(root, store, records, hand=hand))
    directory = beside.read_fix(root, store, full, owed, reader_fn, repair=repair_fn)
    print("Fresh read complete: %s" % directory)
    return 0


# The pause between two tries of `read --wait`. It ends no work: the read goes on until a reader looks.
# The danger of a shorter pause: each try asks the account plan, about 5 s of work.
WAIT_S = 60  # budget: danger=tries back to back load the account plan; evidence=one try of 2026-12-12 11:46 PM PST took about 5 s; longest=5s (one measured run)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("read", aliases=["file"])
    f.add_argument("--fix", required=True, help="the published sha of the fix")
    f.add_argument("--maker", help=argparse.SUPPRESS)  # old callers gave this label to the ticket
    f.add_argument("--ordered", metavar="WHY",
                   help="the Conductor window's (or the owner's) order of this fix on a mod that `pipe off <Mod>` "
                        "stops: WHY passes that off and is recorded; a launched run carries its order from its launch "
                        "(detached_helper.py launch --ordered-fix) and needs no flag")
    f.add_argument("--wait", action="store_true",
                   help="when no reader can look now (a machine over its load line, a reader with no room), wait and "
                        "try again (never over his hold or a pipe off: no wait lifts those) every %d s until one reads; without it one try, exit 2" % WAIT_S)
    f.add_argument("paths", nargs="+")
    h = sub.add_parser("holds")
    h.add_argument("sha")
    h.add_argument("paths", nargs="+")
    a = ap.parse_args(argv)
    if a.cmd == "holds":
        return holds_current(REPO, a.paths, legacy_sha=a.sha)

    try:
        while True:
            try:
                return read_published(REPO, a.fix, a.paths, hand=a.ordered)
            except beside.CouldNotLook as e:
                if not getattr(a, "wait", False) or isinstance(e, (beside.PacketTooLarge, beside.UnstampedRepair, beside.Stopped,
                                                                              beside.NotLanded)):
                    raise
                print("WAITING %d s, then the read is tried again: COULD NOT LOOK: %s" % (WAIT_S, e), file=sys.stderr)
                time.sleep(WAIT_S)
    except (beside.CouldNotLook, beside.judge.Refused, OSError, ValueError, subprocess.SubprocessError) as e:
        print("COULD NOT LOOK: %s" % e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
