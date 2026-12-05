"""What a direct commit still owes, printed and never refused (owner 2026-12-05, "Known work is done directly; the
pipeline is for what must be found out"; page design/specs/2026-12-05-direct-line/boundary.md).

Usage:
  python3 src/RimMandrake/rimflow/direct_record.py check <sha>... [--root DIR]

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


def mods_part(root, paths, mods, page_state=None, rerun=None, first_sha=None):
    """-> (status, lines) for each mod whose files changed. first_sha: path -> the oldest named commit that changed it
    (the version a fix was made on is read at its parent)."""
    first_sha = first_sha or {}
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
        if shipping:
            try:   # the version the fix was made on, and whether VERSION.json moved from then to HEAD
                first = first_sha.get(shipping[0])
                if not first:
                    raise CouldNotLook("no named commit is known to change %s" % shipping[0])
                was, _r = _version(root, mod, first + "^")
                moved = DL.git(root, "log", "--format=%h", first + "^..HEAD", "--", vrel)
            except CouldNotLook as e:
                lines.append("  patch version: COULD NOT LOOK: %s" % e)
                blind = True
                was, moved = None, ""
            wst = str((was or {}).get("state") or "")
            if was and re.match(r"passed\b", wst) and not moved:
                owed = True
                lines.append("  OWED: a fix on a passed version is a patch version of that mod (CLAUDE.md); %s was "
                             "made on passed %s and %s has not changed since, so version %s is owed"
                             % (first[:11], was.get("version"), vrel,
                                next_patch(was.get("version")) or "(the next patch)"))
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
    paths, blind, first = [], [], {}
    for s, _w in shas:
        try:
            got = DL.changed_paths(root, s)
            paths += [p for p in got if p not in paths]
            for p in got:
                first.setdefault(p, s)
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
        parts.append(("mods",) + mods_part(root, paths, mods, inject.get("page_state"), inject.get("rerun"), first))
        parts.append(("pipeline",) + pipeline_part(root, [s for s, _w in shas], paths, mods, tracked,
                                                   inject.get("pages"), inject.get("read_owed")))
    for name, status, lines in parts:
        out.append("  %s: %s" % (name, status))
        out += ["    " + ln for ln in lines]
        worst = max(worst, 2 if status == BLIND else 1 if status == OWED else 0)
    return worst, out


def landed_direct(root, base, sha):
    """-> the commits of base..sha whose message carries a `Direct:` trailer, oldest first."""
    raw = DL.git(root, "log", "--reverse", "--format=%H%x00%B%x01", "%s..%s" % (base, sha))
    out = []
    for rec in raw.split("\x01"):
        h, _, body = rec.strip().partition("\x00")
        if h and TRAILER_RX.search(body):
            out.append(h)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd")
    c = sub.add_parser("check", help="print what the named commits still owe")
    c.add_argument("shas", nargs="*")
    c.add_argument("--root", default=REPO)
    a = ap.parse_args(argv)
    if a.cmd != "check":
        ap.print_help()
        return 2
    rc, lines = check(a.root, a.shas)
    print("\n".join(lines))
    return rc


if __name__ == "__main__":
    sys.exit(main())
