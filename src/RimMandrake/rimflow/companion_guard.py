#!/usr/bin/env python3
"""companion_guard.py - does each game hold the current JawaBench companion? The claim guard and the read of every game.

The danger: a run on a game with an old companion gets a missing tool's fallback, a COULD NOT LOOK row or an older tool's
reading, and nothing names the cause (`jawa/site_census` reached only Steve1 on 2026-12-14; Steve2 and Steve3 held
bd5e357253 on 2026-12-16). Page: design/specs/2026-12-16-old-companion-claim-guard/boundary.md.

The current companion source is the companion folder in this clone's origin/main (HEAD when there is none). A game is
judged by the source stamp build.py embeds in its DLL (companion_identity.py), never by the tip: a commit that changes
no companion source changes no hash. Four answers, each by name:
    CURRENT  the stamp is the current source, or a clean build of a later commit that holds it
    OLD      the stamp is another source
    UNREAD   the DLL or the current source could not be read, or the DLL carries no stamp
    NONE     the game is installed here and has no companion DLL
(NOT A LIVE GAME: no install of that game here, or a test ledger with no RM_COMPANION_DLL_<LETTER>; nothing to guard.)

    companion_guard.py status [--json] [--no-fetch]   one line for each game of game_names.GAMES; the other machine's over ssh
    companion_guard.py install GAME [--why W]         put the current companion into GAME of this machine when it is old, from
                                                      an export of origin/main; GAME stands still, nothing is launched
    companion_guard.py facts --json                   this machine's games, raw (what `status` runs over ssh)

install exit: 0 GAME holds the current companion (already, or now), 75 GAME is up (nothing written), 1 the build or the
deploy failed, 2 could not look. Inside a claim it deploys under that claim (build.py); it takes none.
status exit: 0 every game CURRENT, 1 any OLD or NONE, 2 otherwise any UNREAD.
Tests: selftest_companion_guard.py.
"""
import hashlib
import json
import os
import subprocess
import sys

# `status` sends this file's own text to the other machine (`python3 - facts --json` in its clone), so both machines
# read with the same code whatever that clone holds; there __file__ is "<stdin>" and the clone is the working folder.
SELF = os.path.abspath(__file__) if os.path.isfile(__file__) else None
HERE = os.path.dirname(SELF) if SELF else os.path.join(os.getcwd(), "src", "RimMandrake", "rimflow")
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
BT = os.path.join(os.path.dirname(HERE), "bridgetools")
for _p in (HERE, UTILS, BT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import companion_identity as CI  # noqa: E402
import game_names  # noqa: E402

REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
REPO_ENV = "RM_COMPANION_REPO"          # tests: the repository whose companion source is current
DLL_ENV = "RM_COMPANION_DLL_%s"         # a game's DLL by letter (tests; the only source under a test ledger)
CURRENT, OLD, UNREAD, NONE, NOT_LIVE = "CURRENT", "OLD", "UNREAD", "NONE", "NOT A LIVE GAME"
EX_OLD = 4


def repair(game):
    return ("REPAIR: python3 src/RimMandrake/bridgetools/build.py --gm --apply --instance %s (with the game stopped; "
            "a free game needs no claim)" % game_names.show(game))


def _repo():
    return os.environ.get(REPO_ENV) or REPO


def _git(repo, *args, timeout=None):
    try:
        import time_budget     # CALL_S: a hung git (drvfs, network) would hold the claim with no end
        r = subprocess.run(["git", "-C", repo] + list(args), capture_output=True, text=True,
                           timeout=timeout or time_budget.CALL_S)
        return r.returncode, r.stdout.strip()
    except (OSError, subprocess.SubprocessError) as e:
        return -1, str(e)


def current_ref(repo):
    """-> (ref, commit): origin/main when this clone has it, else HEAD; commit None when git cannot say."""
    for ref in ("origin/main", "HEAD"):
        rc, out = _git(repo, "rev-parse", "--verify", "-q", ref + "^{commit}")
        if rc == 0 and out:
            return ref, out
    return "HEAD", None


def fetch_origin(repo):
    """-> None when origin main was fetched, else the cause."""
    rc, out = _git(repo, "fetch", "-q", "origin", "main")
    return None if rc == 0 else "git fetch origin main: exit %s %s" % (rc, out[-200:])  # cut-ok: one terminal line


def dll_path(letter):
    """-> (path, live): game `letter`'s companion DLL on this machine, and whether it is a game to guard here."""
    letter = game_names.letter(letter)
    over = os.environ.get(DLL_ENV % letter.upper())
    if over:
        return over, True
    if os.environ.get("RIMFLOW_LEDGER"):      # a test ledger never reaches a live game (game_lock.lock_path's rule)
        return None, False
    import game_instance
    gdir = game_instance._native(game_instance.game_dir(letter))
    return os.path.join(gdir, "BridgeTools", "JawaBench", CI.DLL_NAME), os.path.isdir(gdir)


def facts_of(path, live):
    """-> the raw reading of one DLL: {path, live, present, embedded, build_commit, sha256, error}."""
    out = {"path": path, "live": bool(live), "present": None, "embedded": None, "build_commit": None, "sha256": None,
           "error": None}
    if not live or not path:
        return out
    try:
        with open(path, "rb") as f:
            blob = f.read()
    except FileNotFoundError:
        return dict(out, present=False)
    except OSError as e:
        return dict(out, error="%s: %s" % (type(e).__name__, e))
    return dict(out, present=True, embedded=CI.embedded(blob), build_commit=CI.build_commit(blob),
                sha256=hashlib.sha256(blob).hexdigest())


def facts(letter):
    """-> this machine's reading of game `letter` (facts_of), with its name."""
    try:
        path, live = dll_path(letter)
    except Exception as e:  # noqa: BLE001  a game whose path cannot be resolved here is UNREAD by name
        return {"game": game_names.show(letter), "path": None, "live": True, "present": None, "embedded": None,
                "build_commit": None, "sha256": None, "error": "the DLL path: %s: %s" % (type(e).__name__, e)}
    return dict(facts_of(path, live), game=game_names.show(letter))


def _known(repo, sha):
    return bool(sha) and _git(repo, "cat-file", "-e", sha + "^{commit}")[0] == 0


def judge(f, repo=None, ref=None, fetch=True):
    """-> {state, line, embedded, want, ref, build_commit, covered_by?}: one game's facts against the current source."""
    repo = repo or _repo()
    game = f.get("game") or "this game"
    out = {"game": game, "embedded": f.get("embedded"), "build_commit": f.get("build_commit"), "path": f.get("path")}
    if not f.get("live"):
        return dict(out, state=NOT_LIVE, line="%s: %s (no install of it here; nothing to guard)" % (game, NOT_LIVE))
    if f.get("error"):
        return dict(out, state=UNREAD, line="%s: UNREAD %s: %s" % (game, f.get("path"), f["error"]))
    fetched = False
    while True:
        if ref:
            r, commit = ref, ref
        else:
            r, commit = current_ref(repo)
        want = CI.srchash_at(repo, commit) if commit else None
        out.update(want=want, ref=r, ref_commit=commit)
        if f.get("present") is False:       # after `want`: install builds from ref_commit
            return dict(out, state=NONE, line="%s: NONE no companion at %s" % (game, f.get("path")))
        if want is None:
            return dict(out, state=UNREAD, line="%s: UNREAD the current companion source could not be hashed in %s at %s"
                        % (game, repo, r))
        emb, bc = f.get("embedded"), f.get("build_commit")
        if emb is None:
            return dict(out, state=UNREAD, line="%s: UNREAD %s carries no source stamp (built before 2026-10-29, or "
                        "not build.py's)" % (game, f.get("path")))
        held = "build %s (source %s)" % ((bc or "unknown")[:10], emb[:12])
        now = "current source %s at %s %s" % (want[:12], r, (commit or "")[:10])
        if emb == want:
            return dict(out, state=CURRENT, line="%s: CURRENT %s; %s" % (game, held, now))
        if bc and CI.descends(repo, commit, bc) and CI.srchash_at(repo, bc) == emb:
            return dict(out, state=CURRENT, covered_by=bc,
                        line="%s: CURRENT %s, a clean build of a later commit; %s" % (game, held, now))
        if fetch and not fetched and not ref and bc and not _known(repo, bc):
            fetched = True
            if fetch_origin(repo) is None:
                continue
        return dict(out, state=OLD, line="%s: OLD %s; %s" % (game, held, now))


def refusal_code(v):
    """-> None when the claim may go on, else its exit code: 4 OLD or NONE, 2 UNREAD (could not look)."""
    return {OLD: EX_OLD, NONE: EX_OLD, UNREAD: 2}.get(v["state"])


def claim_refusal(letter):
    """-> None, or (code, line) refusing a new take of game `letter` (game_lock.claim's companion guard)."""
    v = judge(facts(letter))
    code = refusal_code(v)
    if code is None:
        return None
    word = "COULD NOT LOOK" if code == 2 else "OLD COMPANION"
    return code, "%s: %s. %s, or pass --despite-old-companion \"<why>\"" % (word, v["line"], repair(letter))


# --- the repair of one game -------------------------------------------------------------------------------------------
# What the builder reads at one commit: its projects and props, the helpers of Utils and rimflow, the canonical save list,
# and the committed DLLs it compiles against where no game has that mod (build.py _REFERENCE_DIRS; Guardian).
EXPORT = ("src/Directory.Build.props", "src/Directory.Build.targets", "src/RimMandrake/bridgetools",
          "src/RimMandrake/Utils", "src/RimMandrake/rimflow", "src/RimMandrake/Oracle/Assemblies",
          "src/RimMandrake/RimDefDump/1.6/Assemblies",
          "infrastructure/state/CANONICAL_SAVE.md")
BUILD_S = 1800      # a build and deploy took 17 s (2026-12-31); danger: a hung compiler keeps him from his walk for ever


def _up(letter):
    import game_instance
    return game_instance.running(letter)


def _export(repo, commit, into):
    """The builder's files of `commit`, in `into` -> None, or the cause."""
    rc, have = _git(repo, "ls-tree", "--name-only", commit, "--", *EXPORT)
    if rc != 0 or not have:
        return "git ls-tree %s: exit %s %s" % (commit[:10], rc, have[-200:])  # cut-ok: one terminal line
    tar = os.path.join(into, "export.tar")
    rc, out = _git(repo, "archive", "--format=tar", "-o", tar, commit, "--", *have.split("\n"))
    if rc != 0:
        return "git archive %s: exit %s %s" % (commit[:10], rc, out[-200:])  # cut-ok: one terminal line
    import tarfile
    with tarfile.open(tar) as t:
        t.extractall(into, filter="data")
    os.remove(tar)
    return None


def install(game, why=None, out=print):
    """Put the current companion into `game` of this machine when it holds another -> the exit code (module text)."""
    import shutil
    import tempfile
    letter, name, repo = game_names.letter(game), game_names.show(game), _repo()
    cause = fetch_origin(repo)
    if cause:
        out("NOTE: judged on this clone's own origin/main; %s" % cause)
    v = judge(facts(letter), repo=repo, fetch=False)
    if v["state"] == CURRENT:
        out(v["line"])
        return 0
    if v["state"] == NOT_LIVE or not v.get("want"):
        out(v["line"])
        return 2
    try:
        up = _up(letter)
    except Exception as e:  # noqa: BLE001  an unreadable process list is never "down"
        out("%s: COULD NOT LOOK whether it is up (%s: %s); nothing written" % (name, type(e).__name__, e))
        return 2
    if up:
        out("%s. %s is up, so nothing was written: stop it, then run this again" % (v["line"], name))
        return 75
    import scratch_clone
    root = str(scratch_clone.scratch_root())
    os.makedirs(root, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="companion-", dir=root)
    try:
        cause = _export(repo, v["ref_commit"], tmp)
        if cause:
            out("%s: NOT INSTALLED: %s" % (name, cause))
            return 2
        cmd = [sys.executable, os.path.join(tmp, "src", "RimMandrake", "bridgetools", "build.py"), "--gm", "--apply",
               "--instance", name] + (["--despite-hold", why] if why else [])
        try:
            p = subprocess.run(cmd, cwd=tmp, capture_output=True, text=True, errors="replace", timeout=BUILD_S)
            rc, told = p.returncode, (p.stdout + p.stderr).strip()
        except (OSError, subprocess.SubprocessError) as e:
            rc, told = -1, "%s: %s" % (type(e).__name__, e)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    now = judge(facts(letter), repo=repo, fetch=False)
    if rc == 0 and now["state"] == CURRENT:
        out("%s: INSTALLED. %s" % (name, now["line"]))
        return 0
    out("%s: NOT INSTALLED (build.py exit %s). %s\n%s" % (name, rc, now["line"], told[-1500:]))  # cut-ok: the builder's last lines
    return 1


# --- the read of every game -------------------------------------------------------------------------------------------
def local_facts():
    here = game_names.machine()
    return [facts(l) for l in game_names.letters_on(here)]


def far_facts(machine):
    """-> the other machine's facts over ssh (this file's text run in that machine's clone: `facts`), or (None, cause)."""
    import game_wait
    with open(SELF, encoding="utf-8") as f:
        me = f.read()
    try:
        p = subprocess.run(game_wait._far_cmd(machine, "python3 - facts --json"), input=me, capture_output=True,
                           text=True, timeout=game_wait.FAR_CALL_TIMEOUT_S)
    except (subprocess.TimeoutExpired, OSError) as e:
        return None, "ssh to %s: %s" % (machine, e)
    try:
        return json.loads(p.stdout)["games"], None
    except (ValueError, KeyError, TypeError):
        return None, "ssh to %s: exit %s, no answer (%s)" % (machine, p.returncode, (p.stderr or p.stdout).strip()[-200:])  # cut-ok: one terminal line


def status(do_fetch=True):
    """-> (rows, notes): one judged row for each game, in game_names order."""
    repo, notes = _repo(), []
    if do_fetch:
        cause = fetch_origin(repo)
        if cause:
            notes.append("NOTE: judged on this clone's own origin/main; %s" % cause)
    here = game_names.machine()
    by = {f["game"]: f for f in local_facts()}
    for m in game_names.MACHINES:
        if m == here:
            continue
        got, cause = far_facts(m)
        for name, _k, mm, _l in game_names.GAMES:
            if mm != m:
                continue
            f = next((x for x in (got or []) if x.get("game") == name), None)
            by[name] = dict(f, game=name) if f else {"game": name, "live": True, "path": "%s on %s" % (name, m),
                                                     "error": cause or "%s did not report it" % m}
    rows = []
    for name, _k, _m, _l in game_names.GAMES:
        v = judge(by[name], repo=repo, fetch=False)
        if v["state"] in (OLD, NONE, UNREAD):
            v["line"] += ". " + repair(name)
        rows.append(v)
    return rows, notes


def status_code(rows):
    states = [r["state"] for r in rows]
    if OLD in states or NONE in states:
        return 1
    return 2 if UNREAD in states else 0


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("status", help="one line for each game")
    s.add_argument("--json", action="store_true")
    s.add_argument("--no-fetch", action="store_true", help="judge on this clone's origin/main as it is")
    f = sub.add_parser("facts", help="this machine's games, raw")
    f.add_argument("--json", action="store_true")
    i = sub.add_parser("install", help="put the current companion into one game of this machine that stands still")
    i.add_argument("game")
    i.add_argument("--why", help="why a `pipe off game:<g>` hold does not stop this (build.py --despite-hold)")
    a = ap.parse_args(argv)
    if a.cmd == "install":
        return install(a.game, a.why)
    if a.cmd == "facts":
        rows = local_facts()
        print(json.dumps({"machine": game_names.machine(), "games": rows}) if a.json else
              "\n".join("%s: %s" % (r["game"], json.dumps(r)) for r in rows))
        return 0
    rows, notes = status(not a.no_fetch)
    if a.json:
        print(json.dumps({"games": rows, "notes": notes}, default=str))
    else:
        for n in notes:
            print(n)
        for r in rows:
            print(r["line"])
    return status_code(rows)


if __name__ == "__main__":
    sys.exit(main())
