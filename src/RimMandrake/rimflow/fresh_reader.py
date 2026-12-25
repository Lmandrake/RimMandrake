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

PREFIX = "Fresh read of a fix: "
CRS = os.path.join(REPO, "src", "RimMandrake", "Utils", "code_review_status.py")
PAGE_RX = re.compile(r"(design/specs/[^\s:()]+/boundary\.md)")
TESTS_RX = re.compile(r"((?:src|infrastructure|\.claude)/[^\s:(),]*selftest_[^\s:(),]+\.py)")


def ticket_id(sha):
    return "RIMMANDRAKE_READ_FIX_%s_WITH_FRESH_EYES" % re.sub(r"[^0-9A-Fa-f]", "", str(sha))[:10].upper()


def effect(sha, paths):
    return "cmd:python3 src/RimMandrake/rimflow/fresh_reader.py holds %s %s" % (sha, " ".join(paths))


def title(sha, paths, maker):
    return "%s%s at %s (made by %s; the reader is never that run)" % (PREFIX, ", ".join(paths), sha, maker or "unknown")


def reader_tickets():
    """-> {id: [path]} of every reader ticket in this repo's ledger, in any state. Raises when the ledger cannot be read."""
    import model
    return {i: parse_title(x.title)[0] for i, x in model.replay(model.read()).items.items() if is_reader(x)}


def is_reader(it):
    return str((it or {}).get("title") if isinstance(it, dict) else getattr(it, "title", "") or "").startswith(PREFIX)


def parse_title(t):
    """-> (paths, sha, maker) from a reader ticket's title."""
    m = re.match(re.escape(PREFIX) + r"(.+) at ([0-9a-f]{7,40}) \(made by (.+?)[;,] the reader is never that run\)",
                 str(t or ""))    # the maker may hold a space: `file` names a window with no unit "a window"
    if not m:
        return [], None, None
    return [p.strip() for p in m.group(1).split(",") if p.strip()], m.group(2), m.group(3)


def pages(paths, runner=None):
    """-> {path: (page or None, tests or None, state)} from code_review_status.page_states."""
    try:
        import code_review_status as CR
        states = CR.page_states(paths) if runner is None else runner(paths)
    except Exception:       # noqa: BLE001 - the brief then says the page could not be read, never "none"
        states = [("UNREADABLE", p, "code_review_status could not be read") for p in paths]
    out = {}
    for state, rel, detail in states:
        pg, ts = PAGE_RX.search(detail or ""), TESTS_RX.search(detail or "")
        out[rel] = (pg.group(1) if pg else None, ts.group(1) if ts else None, state)
    return out


def brief_block(it, runner=None):
    """-> the reader part of the lane's Work brief for a reader ticket."""
    paths, sha, maker = parse_title(it.get("title") if isinstance(it, dict) else getattr(it, "title", ""))
    pg = pages(paths, runner)
    rows = []
    for p in paths:
        page, tests, state = pg.get(p, (None, None, "UNREADABLE"))
        rows.append("   - %s; its page: %s; its tests: %s (%s)" % (p, page or "no page reads it (NO PAGE or could not "
                                                                     "look)", tests or "none named", state))
    import visit_fix_reads as VFR
    extra = VFR.brief(it.get("effect") if isinstance(it, dict) else getattr(it, "effect", None))
    return """
You are the FRESH READER of a fix (CLAUDE.md §Code is clean when its promises are tested). You are not {maker}, the run
that made the fix. Read only these, as they stand on origin/main:
{rows}
Do NOT read the diff of the fix (no `git show`, `git diff` or `git log -p` of {sha}) and do NOT read the findings, notes
or tickets that led to it: judge each file against its page and its tests. Read each file once.
- Nothing significant: `python3 src/RimMandrake/Utils/code_review_status.py mark-clean <path>` for each file.
- A significant finding (measured, or a concrete case: this input, this wrong result): write a test and see it fail,
  fix, see it pass, then `python3 src/RimMandrake/Utils/code_review_status.py flag <path> --why "..."`. There is no
  third read. A nit goes on the page's polish.md, never a ticket.
- A test gap does not flag a file: when the code keeps the promise and only a test was missing (or could not go red),
  write the test, see it FAIL on a planted fault and PASS on the real code, then `mark-clean` each file that you read.
  Flag a file only when you changed it for a broken promise or for a page line or test that read wrong.
- Selftest hygiene flags a file only when a concrete case shows its harm: the test writes live state (a ledger, the
  control store, the dispatcher or dispatch state, a repo file) or reads red on correct code. A leaked temporary
  folder, an isolation with no named effect, or a weak assert is polish or a test gap: repair it and `mark-clean`.
- A rare input flags no file: an absent ledger, a malformed argument or a missing /proc root that no call site and no
  documented command makes is polish. Flag only when you can name the call site, the command or the failure that
  happened that makes the input; else keep the hardening and `mark-clean`.
- A form-only repair of a boundary page or selftest wiring flags no file: a heading, promise section, `boundary_pages.d`
  registration, stray `t_` prefix, retired-era word, `t_*` wrapper, `main()` wiring, `getattr` in `main()`,
  `# budget: fixture` tag, or renamed-word pin is a fault of form, not instability. Repair the form fault and
  `mark-clean`; flag Reason 3 only for a false page claim or a substantive test failure.
Publish the changed review record shard under `infrastructure/state/code_review/` before closing the reader ticket.
""".format(maker=maker or "unknown", sha=sha or "?", rows="\n".join(rows) or "   (the title names no file)") + extra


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


def flagged_on_bytes(rel):
    """-> True when `rel` is FLAGGED now and the flag was made on its present bytes."""
    return flag_kind(rel) == "present"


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


def _sealed_look(sha, paths):
    return sealed_look(REPO, sha, paths)


def owed_paths(sha, paths, holds_fn=None, look_fn=None):
    """-> the paths that still owe a fresh read: those whose `holds` is not 0 and that have no sealed verdict of a
    judge_beside look. A file READ-CLEAN on its present bytes, FLAGGED (nobody reviews it again), or covered by a
    sealed look verdict owes none, and a ticket for it is refused by the filing gate (its check holds)."""
    chk_look = look_fn or _sealed_look
    if chk_look(sha, paths):
        return []
    return [p for p in paths if not chk_look(sha, [p]) and (holds_fn or holds)(sha, [p]) != 0]


def sealed_look(root, sha, paths, mod=None):
    import judge_beside as JB

    return JB.has_sealed_look(sha, paths, root=root, mod=mod)


def covered_elsewhere(root, sha, path):
    path = beside.clean_rel(path, root)
    parts = path.split("/")
    if len(parts) < 4 or parts[:2] not in beside.MOD_ROOTS or parts[2] in beside.NON_MOD_SRC or parts[2].startswith("_"):
        return False
    mod = parts[2]
    if not Path(root, "design", "concepts", mod).is_dir():
        return False
    if sealed_look(root, sha, [path], mod=mod):
        return True
    if not beside.git(root, "log", "-1", "--format=%s", sha).startswith(("tweak:", "polish:")):
        return False
    # Tweak receipts already bind the reviewed paths to the landed bytes.
    from tweak import Refused, reviewed_commit
    try:
        return reviewed_commit(root, mod, sha, path=path)
    except Refused as error:
        raise beside.CouldNotLook(str(error)) from error


def _paths_to_read(root, store, sha, paths):
    normed = list(dict.fromkeys(beside.clean_rel(path, root) for path in paths))
    with _with_crs_root(root):
        return [path for path in normed if not beside.completed(store, sha, [path])
                and not beside.blob_read_complete(root, store, sha, path)
                and not flag_kind(path) and not covered_elsewhere(root, sha, path)]


def read_owed(root, sha, paths):
    """-> the paths of `paths` that still owe a fresh read of the published `sha`: the one decider that `read` acts on
    (a completed read, a read of the same bytes, a FLAGGED file and a read elsewhere owe none). The fast add's seal check
    asks this too, so a flagged file that `read` will never read again does not hold a fast add open."""
    root = Path(root)
    return _paths_to_read(root, beside.record_store(), beside.published_sha(root, sha), paths)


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


def unread_fix_commands(root, store, session):
    """On Stop, show the run's uncovered published fixes while it can still call its reader."""
    from review_identity import MAKER_SESSION, parse_makers
    from work_bundle import is_code

    trailer = f"{MAKER_SESSION}: {session}"
    rows = beside.git(root, "log", "--fixed-strings", "--grep=" + trailer,
                     "--format=%H%x1f%(trailers:only,unfold)%x1e", "origin/main")
    commits = []
    all_code = set()
    for row in rows.split("\x1e"):
        if not row.strip():
            continue
        sha, stamps = row.strip().split("\x1f", 1)
        if session not in parse_makers(stamps)["session"]:
            continue
        names = beside.git(root, "-c", "core.quotePath=false", "diff-tree", "--root", "--no-commit-id",
                          "--name-only", "-r", "-z", "--diff-filter=ACMRT", sha).split("\0")
        code_paths = [beside.clean_rel(path, root) for path in names if path and is_code(path)]
        if code_paths:
            commits.append((sha, code_paths))
            all_code.update(code_paths)
    if not commits:
        return []
    for sha, _ in commits:
        beside.index_read_blobs(root, store, sha)
    live_entries = beside.git(root, "-c", "core.quotePath=false", "--literal-pathspecs", "ls-tree", "-rz",
                              "--name-only", "origin/main", "--", *sorted(all_code))
    live_on_main = {p for p in live_entries.split("\0") if p}
    seen = set()
    commands = []
    for sha, code_paths in commits:
        candidates = []
        for path in code_paths:
            if path in seen or path not in live_on_main:
                continue
            seen.add(path)
            candidates.append(path)
        paths = _paths_to_read(root, store, sha, candidates)
        still_owed = []
        for path in paths:
            later_shas = beside.git(root, "log", "--format=%H", sha + "..origin/main", "--", ":(literal)" + path).splitlines()
            if any(beside.completed(store, later.strip(), [path]) or covered_elsewhere(root, later.strip(), path)
                   for later in later_shas if later.strip()):
                continue
            still_owed.append(path)
        if still_owed:
            commands.append(shlex.join(["python3", "src/RimMandrake/rimflow/fresh_reader.py", "read", "--fix", sha, *still_owed]))
    return list(reversed(commands))


def stop_check(stdin):
    if os.environ.get("RM_INLINE_READER_REPAIR"):
        return 0
    payload = json.loads(stdin or "{}")
    session = payload.get("session_id") if isinstance(payload, dict) else None
    if not session:
        return 0
    commands = unread_fix_commands(Path(REPO), beside.record_store(), session)
    if commands:
        reason = "Your published fixes still owe a sealed fresh read. Run these commands beside this run:\n"
        print(json.dumps({"decision": "block", "reason": reason + "\n".join(commands)}))
    return 0


def completed_paths(root, sha, paths):
    full = beside.published_sha(root, sha)
    store = beside.record_store()
    normed = [beside.clean_rel(path, root) for path in paths]
    return all(beside.completed(store, full, [path]) or beside.blob_read_complete(root, store, full, path)
               or covered_elsewhere(root, full, path) for path in normed)


NO_READER = "none of the three readers could look -- "


def no_reader(reasons):
    """The refusal that names every reader's cause. When the one-mod rule refuses all of them (the mod is not on the advancing
    list), it is Stopped: no wait lifts that, so `read --wait` ends at once in place of asking every minute."""
    kind = beside.Stopped if reasons and all("NOT ADVANCING:" in r for r in reasons) else beside.CouldNotLook
    return kind(NO_READER + "; ".join(reasons))
PROVIDERS = beside.SEALED_PROVIDERS     # the order of asking: Codex first, as before; Gemini when Codex cannot read; Claude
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


def route_fresh_read(root, sha, paths, *, hand=None, order=None, maker_sessions=None, router_fx=None, provider="codex"):
    """Ask the work router for a blind fresh-reader route of `provider` ("codex", "gemini" or "claude") when `router.binds` is on
    (Step 3).

    With `router.binds` off, returns the unbound reader route of that provider without calling the router.
    With `router.binds` on, excludes all maker sessions (commit trailers + current env + explicit), checks holds/stops,
    and raises `beside.CouldNotLook` if no route is open. `order`: the ordered fix `check_stops` resolved (a launched
    run's own order, which `hand` never carries); the router passes a mod's pipe off by it, never his hold.
    """
    import work_router as WR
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

    if "router_binds" in rfx:
        on = bool(rfx["router_binds"]() if callable(rfx["router_binds"]) else rfx["router_binds"])
        why = "on" if on else "router.binds is off"
    else:
        on, why = WR.router_binds_on({k: rfx[k] for k in ("on_stevedesktop",) if k in rfx} or None)
    if not on:
        # No router decides here, so the account plan's own answer does: an unbound Codex or Gemini route at or under
        # its account's leave line is closed, and the read goes to the next provider. On SteveDesktop the router never
        # binds (router_binds_on), and 17 fresh reads ran on Codex there on 2026-12-13, 1:08 to 5:08 AM PST, while
        # `./acct can-use codex` read NO (1% left, line 25%). A plan that cannot be read is no verdict: the route stays
        # open. A caller that injects `router_binds` and no `plan_answer` (a test) reads no live plan.
        account = {"codex": "codex", "gemini": "agy"}.get(provider)
        ask = rfx.get("plan_answer") or (None if "router_binds" in rfx else _plan_answer)
        if account and ask:
            import account_plan as AP
            rc, line = ask(account)
            if rc == AP.NO:
                raise beside.CouldNotLook("%s is closed by the account plan with the router off (%s): %s" % (
                    provider.capitalize(), why, line))
        return {
            "bound": False, "provider": provider.capitalize(), "model": model, "effort": None,
            "machine": None, "account": {"codex": "codex", "gemini": "agy"}.get(provider), "session": None, "blind": True,
            "excluded_sessions": makers, "why": why,
        }

    normed = [beside.clean_rel(path, root) for path in paths]
    mods = sorted({mod for path in normed if (mod := beside._mod_of_rel(path))})
    req = {
        "item": ticket_id(sha),
        "kind": "fresh_reader",
        "provider_order": provider,
        "model": model,
        "keep_model": True,
        "blind_judge": True,
        "fresh_reader": True,
        "read_only": True,
        "needs": "offline",
        "mod": mods[0] if mods else None,
        "mods": mods,
        "maker_session": makers,
        "ordered_fix": order or hand,
    }
    if "router_route" in rfx:
        route = rfx["router_route"](req)
    else:
        route = WR.route_start(
            req, snapshot=rfx.get("router_snapshot"), binds=True,
            holds=rfx.get("holds"), stops=rfx.get("stops"), game_lock=rfx.get("game_lock"),
        )
    if not isinstance(route, dict) or not route.get("provider"):
        reason = (route or {}).get("why") if isinstance(route, dict) else "router returned no reader route"
        raise beside.CouldNotLook(str(reason or "no open route for fresh reader"))
    if route.get("session") and route["session"] in makers:
        raise beside.CouldNotLook("blind boundary: router returned maker session %s for fresh reader" % route["session"])
    if str(route.get("provider")).lower() != provider or route.get("model") != model:
        raise beside.CouldNotLook("the prepared %s reader requires %s %s; router returned %s %s" % (
            provider.capitalize(), provider.capitalize(), model, route.get("provider"), route.get("model")))
    route.setdefault("excluded_sessions", list(makers))
    route["blind"] = True
    return route


def reader_call(provider, packet, route, store, name):
    """Run the reader of `provider` on the packet through fresh_read_beside. -> (session, verdict). The Gemini and the
    Claude reader run on the machine the router named."""
    extra = {"machine": route.get("machine")} if provider in ("gemini", "claude") else {}
    return beside.read_sealed(store, packet, provider=provider, name=name, model=route.get("model"), **extra)


def repair_for(root, store, records, hand=None):
    """The repair goes back to the provider that read through fresh_read_beside: its sealed record names it, and a
    record with no reader name is Codex's (every record before the Gemini route)."""
    return beside.repair_sealed(root, store, records, hand=hand)


def read_published(root, sha, paths, hand=None, router_fx=None):
    """Read the published bytes beside the caller. Both CLI spellings use this path. `hand`: the Conductor window's
    order WHY of a fix on a switched-off mod (check_stops; a launched run carries its order from its launch).
    The reader is Codex, Gemini or Claude: Codex first; when its route is closed, or its call cannot look, the read goes to
    Gemini at once, then to Claude, and when none can look the read is COULD NOT LOOK naming the three causes."""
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
            route = route_fresh_read(root, full, owed, hand=hand, order=order, router_fx=router_fx, provider=provider)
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
            if provider == "gemini":        # its conversation lives where it ran: the repair resumes it there
                import fresh_read_gemini as G
                if G.carried_host(route.get("machine")):
                    who["machine"] = route["machine"]
            return session, verdict, who
        raise no_reader(reasons)

    if all(route is False for route in routes.values()) and len(routes) == len(PROVIDERS):
        raise no_reader(reasons)
    repair_fn = rfx.get("repair") or (lambda records: repair_for(root, store, records, hand=hand))
    directory = beside.read_fix(root, store, full, owed, reader_fn, repair=repair_fn)
    print("Fresh read complete: %s" % directory)
    return 0


# The pause between two tries of `read --wait`. It ends no work: the read goes on until a reader looks.
# The danger of a shorter pause: each try asks the router and the machines' load, about 5 s of work.
WAIT_S = 60  # budget: danger=tries back to back load the router and the machines' load readings; evidence=one try of 2026-12-12 11:46 PM PST took about 5 s; longest=5s (one measured run)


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
    sub.add_parser("stop-check", help="read the Stop hook's session id from stdin")
    a = ap.parse_args(argv)
    if a.cmd == "holds":
        return holds_current(REPO, a.paths, legacy_sha=a.sha)

    try:
        if a.cmd == "stop-check":
            return stop_check(sys.stdin.read())
        while True:
            try:
                return read_published(REPO, a.fix, a.paths, hand=a.ordered)
            except beside.CouldNotLook as e:
                if not getattr(a, "wait", False) or isinstance(e, (beside.PacketTooLarge, beside.UnstampedRepair, beside.Stopped)):
                    raise
                print("WAITING %d s, then the read is tried again: COULD NOT LOOK: %s" % (WAIT_S, e), file=sys.stderr)
                time.sleep(WAIT_S)
    except (beside.CouldNotLook, beside.judge.Refused, OSError, ValueError, subprocess.SubprocessError) as e:
        print("COULD NOT LOOK: %s" % e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
