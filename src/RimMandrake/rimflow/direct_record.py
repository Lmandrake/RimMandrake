"""What a direct commit still owes, printed and never refused (owner 2026-12-05, "Known work is done directly; the
pipeline is for what must be found out"; page design/specs/2026-12-05-direct-record/boundary.md).

Usage:
  python3 src/RimMandrake/rimflow/direct_record.py check <sha>... [--root DIR]
  python3 src/RimMandrake/rimflow/direct_record.py count [--days 14 | --since YYYY-MM-DD] [--until YYYY-MM-DD]

`count` prints the direct commits of the window (a `Direct:` trailer, or a done direct line's closed sha) per mod and
per pipeline component, each with what it says the pipeline did not find. Exit 2 when a part could not be looked at.

A <sha> may be a full or short sha, HEAD, a ref, or a range a..b; commas and spaces between them are read as
separators. That is the one repair it makes: the form of its arguments. It never refuses a commit.

For the commits named it prints three parts, each OWED, NOTHING OWED or COULD NOT LOOK:
  changed    the paths the commits changed
  tickets    the open tickets whose title, notes or items/<ID>.md name a changed path: each is closed or corrected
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
    paths, blind = [], []
    for s, _w in shas:
        try:
            got = DL.changed_paths(root, s)
            paths += [p for p in got if p not in paths]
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
        parts.append(("tickets, pipeline", BLIND, ["the tree could not be read: %s" % e]))
    else:
        parts.append(("tickets",) + tickets_part(paths, tracked, inject.get("events"), inject.get("items"),
                                                 inject.get("prose")))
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
# mod.") ------------------------------------------------------------------------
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


def _day(s, end=False):
    return s if "T" in s else s + ("T23:59:59Z" if end else "T00:00:00Z")


def main(argv=None):
    import time
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd")
    c = sub.add_parser("check", help="print what the named commits still owe")
    c.add_argument("shas", nargs="*")
    c.add_argument("--root", default=REPO)
    n = sub.add_parser("count", help="count the direct commits per mod and per pipeline component")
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
        rc, lines = count(a.root, since, _day(until, True))
        print("\n".join(lines))
        return rc
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
