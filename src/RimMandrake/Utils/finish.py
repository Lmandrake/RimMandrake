#!/usr/bin/env python3
"""Land explicit paths, check the landed tree, and close an item with its evidence."""
import argparse
import contextlib
import io
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys

import progress_guard
import publish
import time_budget

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src/RimMandrake/rimflow"))
import ledger_landing  # noqa: E402
import model  # noqa: E402
import spend_talk  # noqa: E402

CLI = "src/RimMandrake/rimflow/cli.py"
EFFECT = "src/RimMandrake/rimflow/list_effect.py"
MAIN = "refs/remotes/origin/main"
SHA = r"[0-9a-f]{40}"
RECEIPT = re.compile(rf"^PUBLISHED ({SHA})(?:\s+\([^\n]*\))?$", re.M)
REFUSAL = re.compile(r"^REFUSED(?: \([^\n]*\))?:", re.M)
RACE = re.compile(r"^REFUSED: (?:origin kept moving: .*non-fast-forward|"
                  r"origin did not move: could not land after .*non-fast-forward)", re.M | re.I)
PUBLISH_TRIES = 3


class NoReading(Exception):
    """A result is missing or cannot prove the act succeeded."""


class Refused(Exception):
    """A tool refused the requested act."""


def command(argv, cwd=None):
    if argv[0] == "./publish" or "--publish" in argv:
        deadline = time_budget.PUBLISH_S
    else:
        deadline = time_budget.CALL_S
    env = dict(os.environ, RM_LIST_EFFECT_ROOT=str(cwd or ROOT))
    if len(argv) > 1 and argv[1] == CLI:
        env.update(CLAUDE_PROJECT_DIR=str(ROOT), RIMFLOW_GIT_CWD=str(ROOT))
        env.pop("RIMFLOW_SEAT", None)
    try:
        result = progress_guard.run(argv, cwd=cwd or ROOT, env=env, cap_s=deadline, errors="replace")
    except (OSError, subprocess.TimeoutExpired) as error:
        return None, str(error)
    return result.returncode, "\n".join(part.strip() for part in (result.stdout, result.stderr) if part.strip())


def result(item, status, sha=None, why=""):
    why = spend_talk.strip(why)
    if status == "closed":
        line = f"{item} closed at {sha} ({why})"
    else:
        landed = f" landed at {sha}," if sha else ""
        line = f"{item}{landed} {status.replace('_', ' ')}: {why}"
    return {"status": status, "sha": sha, "line": " ".join(line.split()), "why": why}


def git(run, *args, allowed=(0,)):
    rc, out = run(["git", "--literal-pathspecs", *args])
    if rc not in allowed:
        raise NoReading(f"git {args[0]}: {out or ('no exit reading' if rc is None else f'exit {rc}')}")
    return rc, out.strip()


def explicit_paths(run, paths):
    named = []
    for value in paths:
        path = ROOT / value
        path = path.parent.resolve() / path.name
        if not path.is_relative_to(ROOT) or path == ROOT:
            raise Refused(f"name a file inside this clone: {value}")
        name = path.relative_to(ROOT).as_posix()
        if path.is_dir() and not path.is_symlink():
            raise Refused(f"name the files individually: {value}")
        if not os.path.lexists(path):
            listed, _ = git(run, "ls-files", "--error-unmatch", "--", name, allowed=(0, 1))
            if listed and git(run, "cat-file", "-e", f"HEAD:{name}", allowed=(0, 128))[0]:
                raise Refused(f"no file or tracked deletion at {value}")
        if name not in named:
            named.append(name)
    return named


def receipt(out):
    matches = set(RECEIPT.findall(out))
    if len(matches) != 1:
        raise NoReading(out or "publish returned no PUBLISHED receipt")
    return matches.pop()


def prove_commit(run, subject, paths, published=None):
    # A no-op supplies no receipt. Match the exact subject and a changed named path on main, then verify all named
    # bytes and modes. In a normal landing this also finds the work commit under a generated form-repair commit.
    pattern = "^" + re.sub(r"([.\[\]\\*^$+?{}()|])", r"\\\1", subject) + "$"
    _, sha = git(run, "log", "-1", "--no-merges", "--format=%H", "--extended-regexp", "--grep=" + pattern,
                 published or MAIN, "--", *paths)
    if not re.fullmatch(SHA, sha):
        raise NoReading("no published commit with this exact subject and a named path")
    for rev in dict.fromkeys((sha, published or sha)):
        if git(run, "merge-base", "--is-ancestor", rev, MAIN, allowed=(0, 1))[0]:
            raise NoReading(f"{rev} is not on origin/main")
    # A later commit that changed a requested file cannot stand in for the commit that did the work.
    revision = published or MAIN
    if git(run, "diff", "--quiet", sha, revision, "--", *paths, allowed=(0, 1))[0]:
        raise NoReading("the named paths at the publication differ from the work commit")
    if published is None and git(run, "diff", "--quiet", MAIN, "--", *paths, allowed=(0, 1))[0]:
        raise NoReading("the named paths in this clone differ from origin/main")
    return sha


def land(run, subject, paths):
    git(run, "fetch", "-q", "origin", "main")
    if git(run, "merge-base", "--is-ancestor", "HEAD", MAIN, allowed=(0, 1))[0]:
        raise Refused("this clone has unpublished commits. Land them separately with ./publish before finishing this item")
    for _ in range(PUBLISH_TRIES):
        rc, out = run(["./publish", *option("-m", subject), "--", *paths])
        if rc is None:
            raise NoReading(f"publish: {out or 'no exit reading'}")
        if rc == 0:
            published = receipt(out)
            return prove_commit(run, subject, paths, published), published
        cause = REFUSAL.search(out)
        if cause:
            out = out[cause.start():]
        if "REFUSED: nothing to publish: HEAD is already on origin/main" in out.splitlines():
            sha = prove_commit(run, subject, paths)
            return sha, sha
        if not RACE.search(out):
            raise Refused(out or f"publish exited {rc}")
    raise Refused(out)


def item_at(root, item):
    history = root / "infrastructure/state/ledger/events.jsonl"
    if not history.is_file() or not history.with_suffix("").is_dir():
        raise NoReading(f"cannot read the ledger at {root}")
    try:
        world = model.replay(model.read_clone(str(history)))
    except (OSError, ValueError, model.LedgerError) as error:
        raise NoReading(f"cannot read the ledger: {error}") from error
    entry = world.items.get(item)
    if entry is None:
        raise Refused(f"no item named {item} in the ledger")
    if entry.held or entry.blocked_kind == "owner":
        raise Refused("the item is held by the owner")
    if not entry.open:
        raise Refused(f"the item is {entry.state}")
    return entry


def check_landed(item, published):
    # Read the authoritative check from main, even when another clone landed the work and this clone did not move.
    # Judge the published bytes in a check tree. A dirty or sparse working checkout cannot make this check pass.
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            with publish.full_head_tree(str(ROOT), rev=MAIN, what="finish's ledger", lands=True) as tree:
                effect = item_at(Path(tree), item).effect
                if not effect:
                    return None, (0, "no outcome check")
                if publish.out(tree, "rev-parse", "HEAD") == published:
                    return effect, command([sys.executable, EFFECT, "check", "--", effect], tree)
            with publish.full_head_tree(str(ROOT), rev=published, what="finish's outcome", lands=True) as tree:
                return effect, command([sys.executable, EFFECT, "check", "--", effect], tree)
    except (OSError, publish.Refuse, subprocess.SubprocessError) as error:
        raise NoReading(f"cannot check the landed tree: {error}") from error


def option(flag, value):
    return [f"{flag}={value}"] if value.startswith("-") else [flag, value]


def repair_ledger(run, out, item):
    # Retry the publication named by rimflow, never the close verb that has already written the event.
    prefix = f"; to pass, run in {ROOT}: ./publish "
    repair = next((line.partition(prefix)[2] for line in out.splitlines() if prefix in line), "")
    try:
        args = shlex.split(repair)
    except ValueError:
        return False, out
    if args[:2] != ["-m", ledger_landing.subject("close", item)] or len(args) < 3:
        return False, out
    rc, retry = run(["./publish", *args[:2], "--", *args[2:]])
    if rc == 0:
        try:
            receipt(retry)
        except NoReading:
            pass
        else:
            return True, ""
    return False, "\n".join(filter(None, (out, retry)))


def finish(item, paths, subject, evidence, effect=None, live=None, seat="BENCH", run=None):
    """Return a one-line status. The real runner always reads the item's registered outcome check."""
    paths = list(paths)
    if not paths or any(not os.fspath(path).strip() for path in paths):
        raise ValueError("give explicit file paths")
    if not all(text.strip() for text in (item, subject, evidence)) or len(subject.splitlines()) != 1:
        raise ValueError("give an item, a one-line subject, and evidence")
    subject, evidence = subject.strip(), spend_talk.strip(evidence)
    if not evidence:
        raise ValueError("give evidence of what ran and its result")
    seat = model.canonical(seat.strip().upper())
    if seat not in model.SEATS or seat == "OWNER":
        raise ValueError("give a rimflow agent seat")

    real = run is None
    run = command if real else run
    sha = None
    try:
        if real:
            item_at(ROOT, item)
        sha, published = land(run, subject, explicit_paths(run, paths))
        if real:
            effect, (rc, out) = check_landed(item, published)
        elif effect:
            rc, out = run([sys.executable, EFFECT, "check", "--", effect])
        else:
            rc, out = 0, "no outcome check"
        if rc == 1:
            raise Refused(f"outcome check fails: {out}")
        if rc != 0:
            raise NoReading(f"outcome check: {out or 'no exit reading'}")

        done = result(item, "closed", sha, "outcome check holds" if effect else "no outcome check")
        note = [sys.executable, CLI, "note", item, "--seat", seat, *option("--text", evidence)]
        close = [sys.executable, CLI, "close", item, "--seat", seat, "--sha", sha, *option("--evidence", evidence),
                 "--reason", done["line"], "--publish"]
        if live is not None:
            close.extend(option("--live", live))
        for verb, argv in (("note", note), ("close", close)):
            rc, out = run(argv)
            if rc is None:
                raise NoReading(f"{verb}: {out or 'no exit reading'}")
            if verb == "close" and rc == ledger_landing.LANDING_FAILED:
                landed, why = repair_ledger(run, out, item)
                return done if landed else result(item, "close_unlanded", sha, why)
            if rc != 0:
                raise Refused(f"{verb}: {out or f'exit {rc}'}")
        return done
    except NoReading as error:
        return result(item, "could_not_look", sha, str(error))
    except Refused as error:
        return result(item, "landed_open" if sha else "stopped", sha, str(error))


def build_parser():
    """-> the parser of the command (brief_commands.py fills each detached brief's finish line from it)."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("item")
    parser.add_argument("-m", "--message", required=True, help="commit subject")
    parser.add_argument("--evidence", required=True, help="what ran and its result")
    parser.add_argument("--live", help="rimflow live promise for an operational item")
    parser.add_argument("--seat", default=os.environ.get("RIMFLOW_SEAT") or "BENCH")
    parser.add_argument("paths", nargs="+")
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_intermixed_args(argv)
    try:
        finished = finish(args.item, args.paths, args.message, args.evidence, live=args.live, seat=args.seat)
    except ValueError as error:
        parser.error(str(error))
    print(finished["line"])
    return {"closed": 0, "stopped": 1, "landed_open": 1, "could_not_look": 3, "close_unlanded": 4}[finished["status"]]


if __name__ == "__main__":
    sys.exit(main())
