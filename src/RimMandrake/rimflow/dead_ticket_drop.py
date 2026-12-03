#!/usr/bin/env python3
"""dead_ticket_drop.py — pure programmatic prover for provably dead open list tickets.

Boundary page: design/specs/2026-12-01-dead-ticket-drop/boundary.md.
Selftest: src/RimMandrake/rimflow/selftest_dead_ticket_drop.py.

Pure over ledger events and the `main` tree: names each open list ticket that a program can PROVE dead, with the proof:
  1. an item that it is actively blocked on was dropped (without `--release-dependents`);
  2. its outcome check already holds on main;
  3. every repo path that the ticket names is gone from main.

Any ticket that cannot be proved dead is left alone: no judgement, no model. Closed tickets, mod-work tickets, held mod
tickets, and tickets whose home or prose cannot be read are never named.

Two modes:
    python3 src/RimMandrake/rimflow/dead_ticket_drop.py plan [--repo DIR] [--ref REF] [--no-cmd]
    python3 src/RimMandrake/rimflow/dead_ticket_drop.py apply [--repo DIR] [--ref REF] [--no-cmd]

`plan` prints `<ID>\\t<proof>` for each proven-dead ticket. `apply` prints the `rimflow drop` command line for each and
runs none. Changes no ticket and no ledger file.
"""
import argparse
import os
import re
import shlex
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
UTILS = os.path.join(REPO, "src", "RimMandrake", "Utils")
for _p in (HERE, UTILS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import list_effect  # noqa: E402
import mod_owner_hold  # noqa: E402
import mod_work  # noqa: E402
import model  # noqa: E402
import probe_result  # noqa: E402
import time_budget  # noqa: E402

MOD_TIERS = ("RimMandrake", "RimStarWars", "RimUtinni")
NON_MOD_SRC_DIRS = frozenset(("rimflow", "Utils", "bridgetools"))

# Repo-relative path tokens rooted at the repo's top-level directories, including trailing glob/template chars so
# tokens like `src/RimMandrake/rimflow/foo_<id>.py` or `vandal_0..5.png` are seen whole and flagged ambiguous instead
# of truncated to a false gone prefix.
REPO_PATH_RX = re.compile(
    r"(?<![A-Za-z0-9_./\\:-])"
    r"((?:\./)?(?:src|design|infrastructure|skills|world|observed|tools|\.claude)"
    r"[/\\][A-Za-z0-9_./\\*?<>{}$\[\]\u2026-]+)"
)
AMBIGUOUS_CHARS = frozenset("*?<>{}[]$\u2026")
TEST_F_RX = re.compile(r"(?:test|\[\[?)\s+-f\s+['\"]?([^'\"\s;&|)]+)['\"]?")
WORD_SPLIT_RX = re.compile(r"[^A-Za-z0-9]+")
REF_LINE_RX = re.compile(
    r"^(?:[-*]\s+)?(new|file)\s*:\s*(?:`([^`]+)`|'([^']+)'|\"([^\"]+)\"|(\S+))",
    re.IGNORECASE,
)
LINE_SYM_SUFFIX_RX = re.compile(r"(?::\d+(?:-\d+)?(?::\d+)?|::[A-Za-z_][A-Za-z0-9_.]*|\#L\d+(?:-L?\d+)?)$")


class Unreadable(Exception):
    """A required input (ledger, git tree, or hold list) could not be read."""


def _clip(text, limit=180):
    s = " ".join(str(text or "").split())
    return s if len(s) <= limit else s[: limit - 1].rstrip() + "..."


def _norm_path(path):
    s = str(path or "").strip().replace("\\", "/")
    while s.startswith("./"):
        s = s[2:]
    return s.rstrip("/")


def _build_tree_index(tree_paths):
    """-> (tree_files, tree_dirs) from an iterable of repo-relative file paths on main."""
    tree_files = set()
    tree_dirs = set()
    for raw in tree_paths:
        norm = _norm_path(raw)
        if not norm:
            continue
        tree_files.add(norm)
        parts = norm.split("/")
        for i in range(1, len(parts)):
            tree_dirs.add("/".join(parts[:i]))
    return tree_files, tree_dirs


def _path_is_live(path, tree_files, tree_dirs):
    """-> True iff `path` names a live file or directory prefix on main."""
    norm = _norm_path(path)
    return norm in tree_files or norm in tree_dirs


def derive_mod_folders(tree_paths, held_mods=()):
    """-> set of known mod folder names derived purely from the tree and held mod list."""
    out = {str(m).strip() for m in (held_mods or ()) if m and str(m).strip()}
    for raw in tree_paths:
        norm = _norm_path(raw)
        parts = norm.split("/")
        if len(parts) >= 4 and parts[0] == "src" and parts[1] in MOD_TIERS and parts[2] not in NON_MOD_SRC_DIRS:
            out.add(parts[2])
        elif len(parts) >= 4 and parts[0] == "design" and parts[1] == "concepts" and not parts[2].startswith("_"):
            out.add(parts[2])
    return out


def _block_kind(item):
    return item.blocked_kind or ("item" if item.blocked_on else "other")


def _block_ons(item):
    return ((item.blocked_on,) if item.blocked_on else ()) + tuple(getattr(item, "blocked_also", ()) or ())


def _follow(world_items, iid):
    """Pure supersession walk matching priority.follow."""
    seen = []
    cur = iid
    while True:
        it = world_items.get(cur)
        if it is None:
            return None, "%s has never been filed" % cur
        if it.state != "superseded":
            return it, None
        seen.append(cur)
        nxt = it.superseded_by
        if not nxt:
            return None, "%s was superseded with no successor named" % cur
        if nxt in seen:
            return None, "supersession cycle: %s" % " -> ".join(seen + [nxt])
        cur = nxt


def _held_mod_reason(item, mw, held_mods, prose=""):
    """-> reason string if `item` belongs to or touches a held mod, else None."""
    if not held_mods:
        return None
    held_set = {str(m).strip() for m in held_mods if m and str(m).strip()}
    held_upper = {m.upper(): m for m in held_set}
    if mw.get("mod") in held_set:
        return "held mod work (%s)" % mw["mod"]
    for m in mw.get("names") or ():
        if m in held_set:
            return "touches held mod path (%s)" % m
    home = getattr(item, "home", None)
    if isinstance(home, dict):
        h = str(home.get("home") or "")
        kind, _sep, name = h.partition(":")
        if kind in ("mod", "fix") and name in held_set:
            return "held mod home (%s)" % h
    # Scan title, target, effect, and prose directly for held mod paths too: mod_work.of() returns early on a
    # non-mod home without computing `names`, and does not scan `item.target`.
    path_blob = "\n".join(
        str(x) for x in (
            getattr(item, "title", None),
            getattr(item, "target", None),
            getattr(item, "effect", None),
            prose,
        )
        if x
    )
    for match in mod_work.PATH_RX.findall(path_blob):
        hit = mod_work.place(match, held_set)
        if hit:
            return "touches held mod path (%s)" % hit
    words = {w.upper() for w in WORD_SPLIT_RX.split("%s %s" % (getattr(item, "id", "") or "", getattr(item, "title", "") or "")) if w}
    for upper_name, mod_name in sorted(held_upper.items()):
        if upper_name in words:
            return "names held mod (%s)" % mod_name
    return None


def _parse_refs_block(prose):
    """-> (file_refs, has_new_ref, prose_without_new_lines) from `## refs` in `prose`."""
    file_refs = []
    has_new_ref = False
    kept_lines = []
    in_refs = False
    for raw in (prose or "").splitlines():
        s = raw.strip()
        if s.startswith("## "):
            in_refs = s[3:].strip().lower() == "refs"
            kept_lines.append(raw)
            continue
        if in_refs and s:
            m = REF_LINE_RX.match(s)
            if m:
                k = m.group(1).lower()
                raw_v = m.group(2) or m.group(3) or m.group(4) or m.group(5)
                v = raw_v.strip() if raw_v else None
                if v and v.endswith("(auto)"):
                    v = v[: -len("(auto)")].strip()
                if k == "new" and v:
                    has_new_ref = True
                    continue
                if k == "file" and v:
                    file_refs.append(v)
        kept_lines.append(raw)
    return file_refs, has_new_ref, "\n".join(kept_lines)


def _is_ambiguous_token(tok):
    return any(ch in AMBIGUOUS_CHARS for ch in tok) or ".." in tok


def _clean_token(raw):
    tok = str(raw or "").strip().strip("`'\"")
    if tok.endswith("(auto)"):
        tok = tok[: -len("(auto)")].strip().strip("`'\"")
    tok = tok.rstrip(".,;:'\"`")
    tok = LINE_SYM_SUFFIX_RX.sub("", tok)
    tok = tok.rstrip(".,;:'\"`")
    return _norm_path(tok)


def _extract_ticket_paths(item, prose):
    """Extract concrete repo paths named by `item` and `prose`, plus ambiguity/new-file flags."""
    file_refs, has_new_ref, scan_prose = _parse_refs_block(prose)
    text = "\n".join(x for x in (getattr(item, "title", None) or "", getattr(item, "target", None) or "", scan_prose) if x)
    raw_tokens = list(file_refs) + REPO_PATH_RX.findall(text)

    concrete = []
    has_ambiguous = False
    for raw in raw_tokens:
        cleaned = _clean_token(raw)
        if not cleaned:
            continue
        if _is_ambiguous_token(cleaned):
            has_ambiguous = True
            continue
        concrete.append(cleaned)

    paths = sorted(set(concrete))
    has_deliverable_check = False
    eff = (getattr(item, "effect", None) or "").strip()
    if eff and paths:
        parsed = list_effect.parse(eff)
        if parsed.get("kind") == "cmd":
            deliverables = {_clean_token(m) for m in TEST_F_RX.findall(parsed["cmd"])}
            if any(p in deliverables for p in paths):
                has_deliverable_check = True

    return {
        "paths": paths,
        "has_new_ref": has_new_ref,
        "has_ambiguous": has_ambiguous,
        "has_deliverable_check": has_deliverable_check,
    }


def _blocked_on_dropped_proof(item, world_items):
    """Proof 1: an item that `item` is actively blocked on was dropped (without releasing dependents)."""
    if not getattr(item, "blocked", False):
        return None
    if _block_kind(item) != "item":
        return None
    for on_id in _block_ons(item):
        if not on_id or on_id == item.id:
            continue
        blocker, _why = _follow(world_items, on_id)
        if blocker is None:
            continue
        if blocker.state == "dropped" and not getattr(blocker, "released_dependents", False):
            if blocker.id == on_id:
                return "blocked on dropped item %s (dependents not released)" % blocker.id
            return "blocked on %s (superseded by dropped item %s; dependents not released)" % (on_id, blocker.id)
    return None


def _outcome_holds_proof(item, tree_files, tree_contents, run_cmd):
    """Proof 2: `item.effect` already holds on main."""
    eff = (getattr(item, "effect", None) or "").strip()
    if not eff:
        return None
    parsed = list_effect.parse(eff)
    kind = parsed.get("kind")
    if kind == "unreadable":
        return None
    if kind in ("path-has", "path-lacks"):
        norm = _norm_path(parsed["path"])
        if norm not in tree_files:
            return None
        if tree_contents is None:
            return None
        body = tree_contents(norm) if callable(tree_contents) else tree_contents.get(norm)
        if body is None:
            return None
        verdict, _detail = list_effect._path_verdict(kind, parsed["text"], body, True)
        if verdict == "holds":
            return "outcome check holds on main: %s" % _clip(eff, 160)
        return None
    if kind == "cmd":
        if list_effect.VACUOUS.match(parsed["cmd"]):
            return None
        if run_cmd is None:
            return None
        verdict, _detail = run_cmd(eff)
        if verdict == "holds":
            return "outcome check holds: %s" % _clip(eff, 160)
        return None
    return None


def _paths_gone_proof(item, prose, tree_files, tree_dirs):
    """Proof 3: every concrete repo path named by the ticket is gone from main."""
    info = _extract_ticket_paths(item, prose)
    if info["has_new_ref"] or info["has_ambiguous"] or info["has_deliverable_check"] or not info["paths"]:
        return None
    for p in info["paths"]:
        if _path_is_live(p, tree_files, tree_dirs):
            return None
    paths = info["paths"]
    if len(paths) <= 3:
        return "every named repo path is gone from main: %s" % ", ".join(paths)
    return "every named repo path (%d) is gone from main: %s, ..." % (len(paths), ", ".join(paths[:3]))


def drop_command(item_id, proof):
    """-> exact `rimflow drop` command line for one proven-dead ticket. Runs nothing."""
    return "rimflow drop %s --reason %s" % (item_id, shlex.quote(proof))


def _resolve_prose(iid, prose_by_id):
    if prose_by_id is None:
        return "", None
    if callable(prose_by_id):
        return prose_by_id(iid)
    val = prose_by_id.get(iid)
    if val is None:
        return "", None
    if isinstance(val, tuple) and len(val) == 2:
        return val
    return str(val), None


def analyze(
    events,
    tree_paths,
    *,
    held_mods,
    mod_folders=None,
    prose_by_id=None,
    tree_contents=None,
    run_cmd=None,
):
    """Pure prover over raw ledger events and the set of repo-relative paths on main.

    Returns:
      {
        "dead": [{"id", "proof_kind", "proof", "command"}, ...],
        "checked": int,
        "skipped_mod": int,
        "skipped_held": int,
        "unreadable": [(id, cause), ...],
      }
    """
    if events is None:
        raise ValueError("events must not be None")
    if tree_paths is None:
        raise ValueError("tree_paths must not be None")
    if held_mods is None:
        raise ValueError("held_mods must not be None")

    world = model.replay(list(events))
    tree_files, tree_dirs = _build_tree_index(tree_paths)
    held_set = {str(m).strip() for m in held_mods if m and str(m).strip()}
    mods = set(mod_folders) if mod_folders is not None else derive_mod_folders(tree_files, held_set)
    mods |= held_set

    dead = []
    checked = 0
    skipped_mod = 0
    skipped_held = 0
    unreadable = []

    for iid in sorted(world.items):
        it = world.items[iid]
        if not it.open:
            continue

        prose, prose_err = _resolve_prose(iid, prose_by_id)
        if prose_err is not None or prose is None:
            unreadable.append((iid, prose_err or "prose could not be read"))
            continue

        mw = mod_work.of(it, mods, prose)
        if mw.get("unreadable"):
            unreadable.append((iid, mw["unreadable"]))
            continue

        held_why = _held_mod_reason(it, mw, held_set, prose)
        if held_why:
            skipped_held += 1
            if mw.get("mod"):
                skipped_mod += 1
            continue

        if mw.get("mod"):
            skipped_mod += 1
            continue

        checked += 1

        proof_kind = None
        proof = _blocked_on_dropped_proof(it, world.items)
        if proof:
            proof_kind = "blocked_on_dropped"
        else:
            proof = _outcome_holds_proof(it, tree_files, tree_contents, run_cmd)
            if proof:
                proof_kind = "outcome_holds"
            else:
                proof = _paths_gone_proof(it, prose, tree_files, tree_dirs)
                if proof:
                    proof_kind = "paths_gone"

        if proof_kind and proof:
            dead.append({
                "id": iid,
                "proof_kind": proof_kind,
                "proof": proof,
                "command": drop_command(iid, proof),
            })

    return {
        "dead": dead,
        "checked": checked,
        "skipped_mod": skipped_mod,
        "skipped_held": skipped_held,
        "unreadable": unreadable,
    }


def find_dead_tickets(
    events,
    tree_paths,
    *,
    held_mods,
    mod_folders=None,
    prose_by_id=None,
    tree_contents=None,
    run_cmd=None,
):
    """Convenience wrapper returning the sorted list of proven-dead ticket records."""
    return analyze(
        events,
        tree_paths,
        held_mods=held_mods,
        mod_folders=mod_folders,
        prose_by_id=prose_by_id,
        tree_contents=tree_contents,
        run_cmd=run_cmd,
    )["dead"]


def format_plan(result):
    """Pure formatter for `plan` mode: `<ID>\\t<proof>` per dead ticket, or an explicit zero-count line."""
    rows = result["dead"]
    if not rows:
        return "# checked %d open list tickets; 0 provably dead\n" % result["checked"]
    return "".join("%s\t%s\n" % (r["id"], r["proof"]) for r in rows)


def format_apply(result):
    """Pure formatter for `apply` mode: one `rimflow drop` command line per dead ticket. Runs none."""
    rows = result["dead"]
    if not rows:
        return "# checked %d open list tickets; 0 provably dead\n" % result["checked"]
    return "".join("%s\n" % r["command"] for r in rows)


# --------------------------------------------------------------------------- Read-only repo loaders for CLI

def _git_run(repo, *args):
    """-> probe_result: value(stdout) or could_not_look(cause)."""
    try:
        r = subprocess.run(
            ["git", "-C", repo] + list(args),
            capture_output=True,
            text=True,
            errors="replace",
            timeout=time_budget.CALL_S,
            stdin=subprocess.DEVNULL,
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        return probe_result.could_not_look("git %s failed: %s" % (args[0], e))
    if r.returncode != 0:
        return probe_result.could_not_look("git %s exit %d: %s" % (args[0], r.returncode, (r.stderr or "").strip()))
    return probe_result.value(r.stdout)


def _load_tree_paths(repo, ref):
    got = _git_run(repo, "ls-tree", "-r", "-z", "--name-only", ref)
    if not got.ok:
        raise Unreadable("could not list tree at %s (%s)" % (ref, got.cause))
    paths = [p for p in got.value.split("\0") if p]
    if not paths:
        raise Unreadable("git ls-tree %s returned 0 paths" % ref)
    return paths


def _make_tree_reader(repo, ref):
    cache = {}

    def read_path(rel):
        if rel not in cache:
            got = _git_run(repo, "show", "%s:%s" % (ref, rel))
            cache[rel] = got.value if got.ok else None
        return cache[rel]

    return read_path


def _load_ledger_events(repo):
    events_path = os.path.join(repo, "infrastructure", "state", "ledger", "events.jsonl")
    files = model.ledger_files(events_path)
    if not files:
        raise Unreadable("no ledger files found under %s" % os.path.dirname(events_path))
    try:
        return model.read_clone(events_path)
    except Exception as e:
        raise Unreadable("could not read ledger (%s: %s)" % (type(e).__name__, e)) from e


def _load_held_mods(repo):
    try:
        return {m for m, h in mod_owner_hold.load().items() if not h.get("control")}
    except mod_owner_hold.Unreadable as e:
        raise Unreadable("could not read owner holds from control store (%s)" % e) from e


def _make_prose_reader(repo):
    items_dir = os.path.join(repo, "infrastructure", "state", "items")
    return lambda iid: mod_work.prose_of(iid, items_dir)


def run_cli(mode, repo=REPO, ref="origin/main", run_cmd_checks=True):
    """Load inputs read-only from `repo` at `ref`, run `analyze`, and return (result, formatted_text)."""
    tree_paths = _load_tree_paths(repo, ref)
    mod_folders = derive_mod_folders(tree_paths)
    if not mod_folders:
        raise Unreadable("no mod folders found in tree at %s" % ref)
    held_mods = _load_held_mods(repo)
    events = _load_ledger_events(repo)
    tree_reader = _make_tree_reader(repo, ref)
    prose_reader = _make_prose_reader(repo)
    cmd_runner = (lambda eff: list_effect.run(eff, repo)) if run_cmd_checks else None

    result = analyze(
        events,
        tree_paths,
        held_mods=held_mods,
        mod_folders=mod_folders,
        prose_by_id=prose_reader,
        tree_contents=tree_reader,
        run_cmd=cmd_runner,
    )
    text = format_plan(result) if mode == "plan" else format_apply(result)
    return result, text


def main(argv=None):
    ap = argparse.ArgumentParser(description="Name open list tickets that a program can prove dead (read-only).")
    ap.add_argument("mode", choices=("plan", "apply"),
                    help="plan prints `<ID>\\t<proof>`; apply prints `rimflow drop` lines (runs none)")
    ap.add_argument("--repo", default=REPO, help="repository root (default: this checkout)")
    ap.add_argument("--ref", default="origin/main", help="git ref representing main (default: origin/main)")
    ap.add_argument("--no-cmd", action="store_true",
                    help="skip executing cmd: outcome checks (still evaluates path-has:, path-lacks:, paths_gone, blocked_on_dropped)")
    args = ap.parse_args(argv)
    try:
        _res, text = run_cli(args.mode, repo=args.repo, ref=args.ref, run_cmd_checks=not args.no_cmd)
    except Unreadable as e:
        sys.stderr.write("UNMEASURED: %s\n" % e)
        return 2
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
