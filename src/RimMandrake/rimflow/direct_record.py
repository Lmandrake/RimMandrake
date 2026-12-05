"""What a direct commit still owes, printed and never refused (owner 2026-12-05, "Known work is done directly; the
pipeline is for what must be found out"; page design/specs/2026-12-05-direct-record/boundary.md).

Usage:
  python3 src/RimMandrake/rimflow/direct_record.py check <sha>... [--root DIR]
  python3 src/RimMandrake/rimflow/direct_record.py count [--days 14 | --since YYYY-MM-DD] [--until YYYY-MM-DD]

`count` prints the direct commits of the window (a `Direct:` trailer, or a done direct line's closed sha) per mod and
per pipeline component, each with what it says the pipeline did not find; then the table of Workshop tickets closed
in the window: ledger events per ticket, runs per ticket, and the runs that ended with a new run started on the same
item, by the cause the ending run's record carries (restart_cause). Exit 2 when a part could not be looked at.

A <sha> may be a full or short sha, HEAD, a ref, or a range a..b; commas and spaces between them are read as
separators. That is the one repair it makes: the form of its arguments. It never refuses a commit.

For the commits named it prints four parts, each OWED, NOTHING OWED or COULD NOT LOOK:
  changed    the paths the commits changed
  tickets    the open tickets whose title, notes or items/<ID>.md name a changed path: each is closed or corrected
  mods       for each mod whose files changed: its version and state, its locked bars' test rows
             (code_review_status.mod_page_state), the in-game checks its next visit runs again
             (maturation.ingame_to_run, the rerun relation), and the patch version owed when the fix was made on a
             passed version (CLAUDE.md: "A fix on a passed version is a patch version of that mod.") and
             version/VERSION.json has not changed since
  pipeline   for each changed code file outside a mod: the boundary pages that name it in their Code: sentence, or NO
             PAGE, with the `code_review_status.py check` command; and the fresh read a code change owes (the owner's
             card of 2026-12-05, "Code yes, the rest no"; direct_line.read_owed)

A part that could not be read prints COULD NOT LOOK and why; it is never printed as nothing owed.
Exit 0 nothing owed; 1 something owed; 2 a part could not be looked at.

./publish runs it after a landing on each landed commit that carries a `Direct:` trailer (publish.direct_after); a
direct worker's commit says in that trailer what the pipeline did not find.
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
UTILS = os.path.join(HERE, "..", "Utils")
if UTILS not in sys.path:
    sys.path.insert(0, UTILS)

import direct_line as DL  # noqa: E402

REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
TRAILER_RX = re.compile(r"(?m)^Direct:\s*\S")
TIERS = ("RimMandrake", "RimStarWars", "RimUtinni")      # mod_work.TIERS: src/<tier>/<Mod>/
TEXT_KEYS = ("title", "text", "why", "reason", "what", "summary", "detail", "note")
# a built file: every ticket of a C# mod names its dll (13 hits of 2026-12-05's check of 8c74c497b50, 4 by the dll
# alone); the source files it is built from carry the match
BUILT_RX = re.compile(r"/Assemblies/|\.srchash$")
SHOWN = 8               # names printed in one line; the count carries the rest
OWED, NOTHING, BLIND = "OWED", "NOTHING OWED", "COULD NOT LOOK"
CouldNotLook = DL.CouldNotLook


def resolve(root, args):
    """-> ([(full sha, as given)], [(arg, why it could not be read)]). Repairs form only: separators, short shas,
    refs and a..b ranges (oldest first)."""
    words = [w for a in args for w in re.split(r"[\s,]+", a or "") if w]
    out, bad = [], []
    for w in words:
        try:
            if ".." in w:
                shas = DL.git(root, "rev-list", "--reverse", w).split()
            else:
                shas = [DL.git(root, "rev-parse", "--verify", w + "^{commit}")]
        except CouldNotLook as e:
            bad.append((w, str(e)))
            continue
        out += [(s, w) for s in shas if s not in {o for o, _ in out}]
    return out, bad


def _tracked(root):
    return set(DL.git(root, "ls-tree", "-r", "--name-only", "HEAD").splitlines())


def needles(path, tracked):
    """-> the names under which prose may name `path`: the repo path, the path below src/RimMandrake/, and its bare
    file name when no other tracked file shares it."""
    out = [path]
    for pre in ("src/RimMandrake/", "src/"):
        if path.startswith(pre) and "/" in path[len(pre):]:
            out.append(path[len(pre):])
            break
    base = os.path.basename(path)
    if base != path and sum(1 for t in tracked if t == base or t.endswith("/" + base)) == 1:
        out.append(base)
    return out


def _texts_by_id(events):
    texts = {}
    for e in events:
        iid = e.get("id")
        if not iid:
            continue
        for k in TEXT_KEYS:
            v = e.get(k)
            if isinstance(v, str) and v:
                texts.setdefault(iid, []).append(v)
    return texts


def tickets_part(paths, tracked, events=None, items=None, prose=None):
    """-> (status, lines): the open tickets that name a changed path."""
    import model as LM
    try:
        events = LM.read() if events is None else events
        items = LM.replay(events).items if items is None else items
    except Exception as e:  # noqa: BLE001 - an unreadable ledger is could not look, never "no ticket"
        return BLIND, ["the ledger could not be read: %s: %s" % (type(e).__name__, e)]
    if prose is None:
        import mod_work
        prose = mod_work.prose_of
    rx = {p: re.compile(r"(?<![\w-])(%s)(?![\w-])" % "|".join(re.escape(n) for n in needles(p, tracked)))
          for p in paths if not BUILT_RX.search(p)}
    texts = _texts_by_id(events)
    hits, blind = [], []
    for iid, it in sorted(items.items()):
        if getattr(it, "state", None) in LM.TERMINAL:
            continue
        body, cause = prose(iid)
        if body is None:
            blind.append("%s (%s)" % (iid, cause))
            body = ""
        text = "\n".join(texts.get(iid, []) + [str(getattr(it, "title", "") or ""), body])
        named = [p for p, r in rx.items() if r.search(text)]
        if named:
            hits.append("%s names %s: close it with the sha if these commits did its work, or note what they changed"
                        % (iid, ", ".join(named)))
    lines = hits + (["the prose of %d open tickets could not be read: %s" % (len(blind), "; ".join(blind[:SHOWN]))]
                    if blind else [])
    return (BLIND if blind else OWED if hits else NOTHING), (lines or ["no open ticket names a changed path"])


def _mods(root):
    return {os.path.basename(p) for p in DL.git(root, "ls-tree", "-d", "--name-only", "HEAD",
                                                "design/concepts/").splitlines()}


def mod_of(path, mods):
    """-> (mod, shipping) for a path inside a mod: shipping when it is under src/<tier>/<Mod>/; None outside."""
    parts = path.split("/")
    if len(parts) >= 4 and parts[0] == "src" and parts[1] in TIERS and parts[2] in mods:
        return parts[2], True
    if len(parts) >= 3 and parts[:2] == ["design", "concepts"] and parts[2] in mods:
        return parts[2], False
    return None


def _version(root, mod, at="HEAD"):
    rel = "design/concepts/%s/version/VERSION.json" % mod
    try:
        return json.loads(DL.git(root, "show", "%s:%s" % (at, rel))), rel
    except CouldNotLook as e:
        if "does not exist" in str(e) or "exists on disk, but not in" in str(e) or "invalid object name" in str(e):
            return None, rel
        raise
    except ValueError as e:
        raise CouldNotLook("%s is not JSON: %s" % (rel, e))


def next_patch(version):
    m = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", str(version or ""))
    return "%s.%s.%d" % (m.group(1), m.group(2), int(m.group(3)) + 1) if m else None


def _page_state(mod):
    import code_review_status as CRS
    return CRS.mod_page_state(mod)


def _rerun(root, mod):
    """-> [check: why the next visit runs it again] by the rerun relation; [] when the mod has no in-game check."""
    import code_review_status as CRS
    import maturation as M
    tt, err = CRS._mod_json(mod, "test_table.json")
    if err == "no file":
        return []
    if err:
        raise CouldNotLook(err)
    ns = M.visit_numbers(root, mod)
    reasons = {}
    run, _counted = M.ingame_to_run(root, mod, (max(ns) if ns else 0) + 1, tt, reasons=reasons)
    return ["%s (%s)" % (k, reasons.get(k, "runs")) for k in run]


def mods_part(root, paths, mods, page_state=None, rerun=None, commits_by_path=None):
    """-> (status, lines) for each mod whose files changed. commits_by_path: path -> the named commits that changed it
    (the version a fix was made on is read at its parent)."""
    commits_by_path = commits_by_path or {}
    page_state = page_state or _page_state
    rerun = rerun or (lambda m: _rerun(root, m))
    touched = {}
    for p in paths:
        m = mod_of(p, mods)
        if m:
            touched.setdefault(m[0], []).append((p, m[1]))
    if not touched:
        return NOTHING, ["no mod file changed"]
    lines, owed, blind = [], False, False
    for mod in sorted(touched):
        ps = touched[mod]
        shipping = [p for p, s in ps if s]
        try:
            v, vrel = _version(root, mod)
        except CouldNotLook as e:
            lines.append("%s: its version could not be read: %s" % (mod, e))
            blind = True
            continue
        if v is None:
            lines.append("%s: no version/VERSION.json; %d files changed" % (mod, len(ps)))
            continue
        ver, st = v.get("version"), str(v.get("state") or "")
        head = "%s %s %s" % (mod, ver, st.split(":")[0] or "(no state)")
        lines.append("%s: %d files changed (%d shipping)" % (head, len(ps), len(shipping)))
        shipping_commits = dict.fromkeys(sha for path in shipping for sha in commits_by_path.get(path, ()))
        if shipping and not shipping_commits:
            lines.append("  patch version: COULD NOT LOOK: no named commit is known to change %s" % shipping[0])
            blind = True
        for fix in shipping_commits:
            try:
                was, _r = _version(root, mod, fix + "^")
                moved = DL.git(root, "log", "--format=%h", fix + "^..HEAD", "--", vrel)
            except CouldNotLook as e:
                lines.append("  patch version: COULD NOT LOOK: %s" % e)
                blind = True
                continue
            wst = str((was or {}).get("state") or "")
            if was and re.match(r"passed\b", wst) and not moved:
                owed = True
                lines.append("  OWED: a fix on a passed version is a patch version of that mod (CLAUDE.md); %s was "
                             "made on passed %s and %s has not changed since, so version %s is owed"
                             % (fix[:11], was.get("version"), vrel,
                                next_patch(was.get("version")) or "(the next patch)"))
                break
        if not re.match(r"(locked|passed)\b", st):
            continue
        try:
            state, detail = page_state(mod)
        except Exception as e:  # noqa: BLE001
            state, detail = "UNREADABLE", "%s: %s" % (type(e).__name__, e)
        lines.append("  test rows: %s: %s" % (state, detail))
        if state == "UNREADABLE":
            blind = True
        elif state != "CLEAN" and shipping:
            owed = True
        if not shipping:
            continue
        try:
            again = rerun(mod)
        except Exception as e:  # noqa: BLE001 - a relation that cannot be read is said, never "nothing to rerun"
            lines.append("  rerun: COULD NOT LOOK: %s: %s" % (type(e).__name__, e))
            blind = True
            continue
        if again:
            owed = True
            lines.append("  rerun: its next visit runs %d in-game checks again: %s%s"
                         % (len(again), "; ".join(again[:SHOWN]),
                            "; +%d more" % (len(again) - SHOWN) if len(again) > SHOWN else ""))
        else:
            lines.append("  rerun: no in-game check runs again")
    return (BLIND if blind else OWED if owed else NOTHING), lines


def _pages(root, tracked):
    """-> {page: set of files its Code: sentence names, or the Unreadable}."""
    import boundary_check as BC
    import code_review_status as CRS
    pages = {t for t in tracked if re.fullmatch(r"design/specs/[^/]+/boundary\.md", t)} | \
        {p for p in CRS.PAGES if p in tracked}
    out = {}
    for page in sorted(pages):
        try:
            text = DL.git(root, "show", "HEAD:" + page)
            out[page] = CRS.code_files_from_lines(text.splitlines(), page, lambda rel: rel in tracked)
        except (CouldNotLook, BC.Unreadable) as e:
            out[page] = e
    return out


def pipeline_part(root, shas, paths, mods, tracked, pages=None, read_owed=None):
    code = [p for p in DL.code_paths(paths) if not mod_of(p, mods) and not os.path.basename(p).startswith("selftest_")]
    lines, owed, blind = [], False, False
    if code:
        try:
            pages = _pages(root, tracked) if pages is None else pages
        except Exception as e:  # noqa: BLE001
            pages, blind = {}, True
            lines.append("the boundary pages could not be read: %s: %s" % (type(e).__name__, e))
        unread = [p for p, v in pages.items() if isinstance(v, Exception)]
        for p in code:
            mine = sorted(pg for pg, v in pages.items() if not isinstance(v, Exception) and p in v)
            if mine:
                lines.append("%s: on %s; its promises: python3 src/RimMandrake/Utils/code_review_status.py check %s"
                             % (p, ", ".join(mine), p))
            elif unread:
                blind = True
                lines.append("%s: no readable page names it, and %d pages could not be read (%s)"
                             % (p, len(unread), ", ".join(unread[:SHOWN])))
            else:
                owed = True
                lines.append("%s: NO PAGE: no boundary page names it in its Code: sentence" % p)
    for sha in shas:
        try:
            full, to_read = (read_owed or DL.read_owed)(root, sha)
        except CouldNotLook as e:
            blind = True
            lines.append("fresh read of %s: COULD NOT LOOK: %s" % (sha[:11], e))
            continue
        if to_read:
            owed = True
            lines.append("fresh read OWED (%s): %s" % (DL.READ_CARD, DL.read_command(full[:12], to_read)))
    if not lines:
        lines = ["no code file outside a mod changed, and no fresh read is owed"]
    return (BLIND if blind else OWED if owed else NOTHING), lines


def check(root, args, **inject):
    """-> (exit code, [printed lines])."""
    out, worst = [], 0
    try:
        shas, bad = resolve(root, args)
    except CouldNotLook as e:
        return 2, ["DIRECT RECORD: COULD NOT LOOK: %s" % e]
    for w, why in bad:
        out.append("DIRECT RECORD: %r is not a commit here (COULD NOT LOOK): %s" % (w, why))
        worst = 2
    if not shas:
        return 2, out + ["DIRECT RECORD: COULD NOT LOOK: no commit named"]
    paths, blind, commits_by_path = [], [], {}
    for s, _w in shas:
        try:
            got = DL.changed_paths(root, s)
            paths += [p for p in got if p not in paths]
            for p in got:
                commits_by_path.setdefault(p, []).append(s)
        except CouldNotLook as e:
            blind.append("%s: %s" % (s[:11], e))
    out.append("DIRECT RECORD of %s" % " ".join(s[:11] for s, _w in shas))
    parts = [("changed", BLIND if blind else NOTHING,
              ["%d paths" % len(paths)] + paths[:SHOWN * 2] + (["+%d more" % (len(paths) - SHOWN * 2)]
                                                               if len(paths) > SHOWN * 2 else []) + blind)]
    try:
        tracked = inject.get("tracked") or _tracked(root)
        mods = inject.get("mods") if inject.get("mods") is not None else _mods(root)
    except CouldNotLook as e:
        parts.append(("tickets, mods, pipeline", BLIND, ["the tree could not be read: %s" % e]))
    else:
        parts.append(("tickets",) + tickets_part(paths, tracked, inject.get("events"), inject.get("items"),
                                                 inject.get("prose")))
        parts.append(("mods",) + mods_part(root, paths, mods, inject.get("page_state"), inject.get("rerun"),
                                          commits_by_path))
        parts.append(("pipeline",) + pipeline_part(root, [s for s, _w in shas], paths, mods, tracked,
                                                   inject.get("pages"), inject.get("read_owed")))
    for name, status, lines in parts:
        out.append("  %s: %s" % (name, status))
        out += ["    " + ln for ln in lines]
        worst = max(worst, 2 if status == BLIND else 1 if status == OWED else 0)
    return worst, out


def landed_direct(root, base, sha):
    """-> the commits of base..sha whose message carries a `Direct:` trailer, oldest first."""
    raw = DL.git(root, "log", "--reverse", "--format=%H%x00%(trailers:only,unfold)%x01", "%s..%s" % (base, sha))
    out = []
    for rec in raw.split("\x01"):
        h, _, trailers = rec.strip().partition("\x00")
        if h and TRAILER_RX.search(trailers):
            out.append(h)
    return out


# ---- count: the direct fixes per mod and per pipeline component (the principle: "A program counts them for each
# mod.") and the table of closed Workshop tickets the owner and the Conductor weigh the find-out process by (his card
# of 2026-12-05, "Known now, rest measured") ------------------------------------------------------------------------
def component_of(path, mods):
    """-> "mod <Mod>" for a path in a mod; else the pipeline component: src/<tier>/<folder>, or the first two
    segments of the path (design/specs, infrastructure/agents), or a top-level file's own name."""
    m = mod_of(path, mods)
    if m:
        return "mod " + m[0]
    parts = path.split("/")
    if len(parts) >= 4 and parts[0] == "src":
        return "/".join(parts[:3])
    return "/".join(parts[:2]) if len(parts) > 2 else parts[0]


def _direct_kind(it):
    import model as LM
    return getattr(it, "kind", None) == LM.DIRECT_KIND


def _epoch(s):
    """YYYY-MM-DD (the start of that day) or YYYY-MM-DDTHH:MM:SSZ, UTC -> seconds."""
    import calendar
    import time
    return calendar.timegm(time.strptime(s, "%Y-%m-%dT%H:%M:%SZ" if "T" in s else "%Y-%m-%d"))


def count(root, since, until, items=None, mods=None):
    """-> (rc, lines): the direct commits of since..until (commit dates, inclusive of since): each commit of HEAD whose
    message carries a `Direct:` trailer, and each done direct line's closed sha, once each; counted per mod and per
    pipeline component (a commit counts once in each it touched); with what each says the pipeline did not find."""
    import model as LM
    rc, lines = 0, []
    try:
        mods = _mods(root) if mods is None else mods
        raw = DL.git(root, "log", "--format=%H%x00%cI%x00%B%x01", "--since=" + since, "--until=" + until, "HEAD")
    except DL.CouldNotLook as e:
        return 2, ["DIRECT COUNT %s .. %s: COULD NOT LOOK: %s" % (since, until, e)]
    said = {}                                       # sha -> what the pipeline did not find
    for rec in raw.split("\x01"):
        h, _, rest = rec.strip().partition("\x00")
        _date, _, body = rest.partition("\x00")
        m = re.search(r"(?m)^Direct:\s*(\S.*)$", body)
        if h and m:
            said[h] = m.group(1).strip()
    try:
        items = LM.replay(LM.read()).items if items is None else items
    except Exception as e:  # noqa: BLE001 - an unreadable ledger is could not look, never "no direct line"
        rc, lines = 2, ["the ledger could not be read, so closed direct lines are not counted: %s: %s"
                        % (type(e).__name__, e)]
        items = {}
    blind = []
    for iid, it in sorted(items.items()):
        sha = getattr(it, "closed_sha", None)
        if getattr(it, "state", None) != "done" or not _direct_kind(it) or not sha:
            continue
        try:
            when = int(DL.git(root, "show", "-s", "--format=%ct", sha))
            full = DL.git(root, "rev-parse", sha)
        except DL.CouldNotLook:
            blind.append("%s (closed on %s)" % (iid, str(sha)[:12]))
            continue
        if _epoch(since) <= when <= _epoch(until) and full not in said:
            said[full] = "%s: %s" % (iid, getattr(it, "title", "") or "")
    if blind:
        rc = 2
        lines.append("COULD NOT LOOK at %d closed direct line(s) whose sha this clone cannot read: %s"
                     % (len(blind), "; ".join(blind[:SHOWN])))
    per = {}
    for sha in said:
        for comp in sorted({component_of(p, mods) for p in DL.changed_paths(root, sha)}):
            per[comp] = per.get(comp, 0) + 1
    head = ["DIRECT COUNT %s .. %s: %d direct commits" % (since, until, len(said))]
    body = ["  per mod and per pipeline component (commits that touched it):"]
    for comp, n in sorted(per.items(), key=lambda kv: (not kv[0].startswith("mod "), -kv[1], kv[0])):
        body.append("    %-40s %d" % (comp, n))
    body.append("  what the pipeline did not find:")
    body += ["    %s %s" % (sha[:10], text) for sha, text in said.items()]
    return rc, head + lines + (body if said else [])


def restart_cause(prev):
    """-> why a run ended so that its item was run again, read from that run's record (status, result, spend, the
    helper's continue plan). Each cause is a field the record carries; no field, no cause guessed."""
    st = prev.get("status")
    if st in ("refused", "launch_failed", "launching"):
        return "the launch was refused or failed"
    if st == "dead":
        return "the run died"
    if st == "running":
        return "a second run while the first was live"
    try:    # before the kill reasons: the spend watchdog's stop is a kill
        if float(prev["cost_usd"]) >= 0.95 * float(prev["budget_usd"]) > 0:
            return "spend stop (its cost reached 95% of its budget)"
    except (KeyError, TypeError, ValueError):
        pass
    res = str(prev.get("result") or "")
    if res.startswith("killed: killed by pipe stop"):
        return "killed by pipe stop --kill"
    if res.startswith(("killed", "timeout", "exit-code")):
        return "killed or failed exit (%s)" % re.split(r"[ :(/]", res)[0]
    why = str((prev.get("continue_plan") or {}).get("why") or "")
    m = re.search(r"its next act belongs to (\S+?),", why)
    for test, cause in (("LEFT OPEN" in why, "the run left it open (LEFT OPEN note)"),
                        ("voided" in why, "the run was voided"),
                        ("waits until" in why, "it waited (rimflow wait), then ran again"),
                        ("continuations of" in why, "the continue alarm stopped its continuations"),
                        ("(OWED)" in why, "it ended with its item open and said nothing"),
                        (bool(m), "relaunched by %s" % (m.group(1) if m else "")),
                        (" is done" in why or "every member" in why or "work bundle" in why,
                         "its work bundle moved on")):
        if test:
            return cause
    return "ran again; its record names no cause"


def _stats(xs):
    if not xs:
        return ["0", "0.0", "0"]
    s = sorted(xs)
    return [str(s[len(s) // 2]), "%.1f" % (sum(s) / len(s)), str(s[-1])]


def workshop_table(since, until, items=None, events=None, records=None, of=None, prose=None, modset=None):
    """-> (rc, lines): the Workshop tickets (ledger items outside a mod, mod_work.of) closed in since..until (the ts of
    their last close, drop or supersede), split into pipeline tickets and direct lines: ledger events per ticket, runs
    per ticket (the run records naming it, any date), and the tickets a run ended on and a new run restarted, by the
    cause the ending run's record carries. `records` is a callable returning the run records."""
    import model as LM
    import mod_work
    rc, notes = 0, []
    if events is None:
        events = LM.read()
    if items is None:
        items = LM.replay(events).items
    of = mod_work.of if of is None else of
    prose = mod_work.prose_of if prose is None else prose
    modset = mod_work.mods() if modset is None else modset
    if records is None:
        import detached_helper as DH
        records = lambda: DH.all_records(create=False)  # noqa: E731
    n_ev, closed = {}, {}
    for e in events:
        iid = e.get("id")
        if not iid:
            continue
        n_ev[iid] = n_ev.get(iid, 0) + 1
        if e.get("event") in ("close", "drop", "supersede"):
            closed[iid] = max(closed.get(iid, ""), str(e.get("ts") or ""))
    in_mod, blind, groups = 0, [], {"pipeline tickets": [], "direct lines": []}
    for iid, when in sorted(closed.items()):
        it = items.get(iid)
        if it is None or getattr(it, "state", None) not in LM.TERMINAL or not since <= when <= until:
            continue
        body, cause = prose(iid)
        if body is None:
            blind.append("%s (%s)" % (iid, cause))
            continue
        if of(it, modset, body).get("mod"):
            in_mod += 1
            continue
        groups["direct lines" if _direct_kind(it) else "pipeline tickets"].append(iid)
    runs = {}
    try:
        for r in (records() if callable(records) else records):
            if isinstance(r, dict) and r.get("item"):
                runs.setdefault(r["item"], []).append(r)
    except Exception as e:  # noqa: BLE001 - records that cannot be read are could not look, never 0 runs
        runs, rc = None, 2
        notes.append("COULD NOT LOOK at the run records: %s: %s" % (type(e).__name__, e))
    if blind:
        rc = 2
    head = ["WORKSHOP TICKETS closed %s .. %s: %s; %d in a mod left out; %d could not be placed%s"
            % (since, until, ", ".join("%d %s" % (len(v), k) for k, v in groups.items()), in_mod, len(blind),
               (": " + "; ".join(blind[:SHOWN])) if blind else ""),
            "  %-18s %4s  %-18s  %-18s  %-12s %s" % ("", "n", "events med/mean/max", "runs med/mean/max",
                                                     "ran again", "restarts")]
    causes = {}
    for name, ids in groups.items():
        evs = [n_ev.get(i, 0) for i in ids]
        if runs is None:
            head.append("  %-18s %4d  %-18s  %-18s  %-12s %s" % (name, len(ids), " ".join(_stats(evs)), "? ? ?",
                                                                  "?", "?"))
            continue
        nruns, again, restarts = [], 0, 0
        for i in ids:
            rs = sorted(runs.get(i, []), key=lambda r: r.get("at") or 0)
            nruns.append(len(rs))
            if len(rs) > 1:
                again += 1
                restarts += len(rs) - 1
                seen = set()
                for prev in rs[:-1]:
                    cz = restart_cause(prev)
                    t_r = causes.setdefault((name, cz), [0, 0])
                    t_r[1] += 1
                    if cz not in seen:
                        t_r[0] += 1
                        seen.add(cz)
        head.append("  %-18s %4d  %-18s  %-18s  %-12d %d" % (name, len(ids), " ".join(_stats(evs)),
                                                             " ".join(_stats(nruns)), again, restarts))
    if causes:
        head.append("  restarts by the cause the ending run's record carries (tickets, restarts):")
        for (name, cz), (t, n) in sorted(causes.items(), key=lambda kv: (kv[0][0], -kv[1][1], kv[0][1])):
            head.append("    %-16s %-58s %d %d" % (name, cz, t, n))
    return rc, head + notes


def _day(s, end=False):
    return s if "T" in s else s + ("T23:59:59Z" if end else "T00:00:00Z")


def main(argv=None):
    import time
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd")
    c = sub.add_parser("check", help="print what the named commits still owe")
    c.add_argument("shas", nargs="*")
    c.add_argument("--root", default=REPO)
    n = sub.add_parser("count", help="count the direct commits per mod and per pipeline component, and print the "
                                     "table of closed Workshop tickets")
    n.add_argument("--days", type=int, default=14, help="the window when --since is not given (default 14)")
    n.add_argument("--since", help="YYYY-MM-DD, the first day counted")
    n.add_argument("--until", help="YYYY-MM-DD, the last day counted (default today, UTC)")
    n.add_argument("--root", default=REPO)
    a = ap.parse_args(argv)
    if a.cmd == "check":
        rc, lines = check(a.root, a.shas)
        print("\n".join(lines))
        return rc
    if a.cmd == "count":
        until = a.until or time.strftime("%Y-%m-%d", time.gmtime())
        since = a.since or time.strftime("%Y-%m-%d", time.gmtime(time.time() - a.days * 86400))
        rc1, l1 = count(a.root, since, _day(until, True))
        rc2, l2 = workshop_table(_day(since), _day(until, True))
        print("\n".join(l1 + [""] + l2))
        return max(rc1, rc2)
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
