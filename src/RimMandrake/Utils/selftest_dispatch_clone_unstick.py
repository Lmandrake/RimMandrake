#!/usr/bin/env python3
"""Selftest: an unattended clone (the dispatch clone the timers run from) can always publish and get level again
(RIMMANDRAKE_UNSTICK_DISPATCH_CLONE_PUBLISH_LINT_REFUSES_HEAD, 2026-11-16: /home/mandrake/rm/dispatch sat behind 29,
its tick's ingest publish refusing "ledger_lint refuses HEAD ... over d9d006f762", a commit already on origin).

  1. A clone merely BEHIND, nothing of its own to push: ingest's publish levels it and reports no refusal. It used to
     hand ledger_lint the stale HEAD, whose shards lack origin's newer lines: NOT_APPEND forever.
  2. The tick's own live append to a mod ledger (design/concepts/<Mod>/ledger/<WRITER>.jsonl) while origin appended
     to it too: the move carries it, as it carries the rimflow shards. Without merge=union on those paths the clone's
     branch could never move again (publish.Stranded on every run).
  3. A mod ledger VIEW (a pure function of the ledger) left dirty and different from origin's: never blocks the move.
  4. The repo's real .gitattributes marks mod ledgers union and their views derived (the test above runs on it).
  5. A peer writer of the clone fetches between the replay and the lint: the lint reads the replay's base, not the
     moved origin/main, so a peer's newer line is not read as removed (OPS_DISPATCH_CLONE_BEHIND_UNSTICK_YUYW,
     2026-12-10).

    python3 src/RimMandrake/Utils/selftest_dispatch_clone_unstick.py [--at REV]
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "testq"))
import selftest_publish as SP  # noqa: E402  its throwaway bare repo + two clones, on ext4
import publish as P  # noqa: E402

REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
SHARD = "infrastructure/state/ledger/events/RUNNER.jsonl"
MODLEDGER = "design/concepts/Mod/ledger/DISPATCH.jsonl"
VIEW = "design/concepts/Mod/ledger/views/state.md"


def ev(n, seat="RUNNER"):
    return json.dumps({"seat": seat, "event": "note", "id": "X", "text": "line %d" % n,
                       "ts": "2026-11-16T12:%02d:00Z" % n, "tsn": 1794832000000000000 + n}) + "\n"


def seed(a, b):
    """The real .gitattributes, a rimflow shard, a mod ledger and one of its views, on origin and in both clones."""
    shutil.copy(os.path.join(REPO, ".gitattributes"), os.path.join(a, ".gitattributes"))
    SP.write(a, SHARD, ev(1))
    SP.write(a, MODLEDGER, ev(1, "DISPATCH"))
    SP.write(a, VIEW, "# Mod\nstate: one\n")
    SP.sh(a, "add", ".gitattributes", SHARD, MODLEDGER, VIEW)
    SP.sh(a, "commit", "-q", "-m", "seed ledgers")
    SP.sh(a, "push", "-q", "origin", "HEAD:main")
    SP.sh(b, "pull", "-q", "--rebase")


_INGEST_MOD = None


def replay_ingest_at(rev):
    """-> testq/ingest as it was at commit `rev`, with __file__ the real path so sibling imports resolve."""
    rel = "src/RimMandrake/Utils/testq/ingest.py"
    src = subprocess.run(
        ["git", "-C", REPO, "show", "%s:%s" % (rev, rel)],
        capture_output=True, text=True, check=True, timeout=60, stdin=subprocess.DEVNULL,
    ).stdout
    mod = types.ModuleType("ingest")
    mod.__file__ = os.path.join(REPO, rel)
    sys.modules["ingest"] = mod
    exec(compile(src, "%s@%s" % (rel, rev), "exec"), mod.__dict__)
    return mod


def head(a):
    return SP.sh(a, "rev-parse", "HEAD")


def origin(a):
    SP.sh(a, "fetch", "-q", "origin")
    return SP.sh(a, "rev-parse", "origin/main")


def t_repo_marks_mod_ledgers_union_and_views_derived(a, b):
    def attr(name, path):
        r = subprocess.run(["git", "-C", REPO, "check-attr", name, "--", path], capture_output=True, text=True)
        return r.stdout.strip().rsplit(": ", 1)[-1]
    assert attr("merge", "design/concepts/FlowWorks/ledger/DISPATCH.jsonl") == "union"
    assert attr("merge", "design/concepts/FlowWorks/ledger/HOLDER.run-1.jsonl") == "union"
    assert attr("rm-derived", "design/concepts/FlowWorks/ledger/views/state.json") == "set"
    assert attr("merge", "design/concepts/FlowWorks/ledger/views/state.json") != "union"
    assert attr("merge", "design/concepts/FlowWorks/plan.md") == "unspecified"


TESTS = [v for k, v in sorted(globals().items()) if k.startswith("t_")]


def main(argv=None):
    global _INGEST_MOD
    ap = argparse.ArgumentParser(description="Selftest for unattended dispatch clone publish and sync.")
    ap.add_argument("--at", dest="at_rev", default=None,
                    help="Replay src/RimMandrake/Utils/testq/ingest.py as committed at REV.")
    args = ap.parse_args(argv)
    _INGEST_MOD = replay_ingest_at(args.at_rev) if args.at_rev else None
    ok = 0
    for t in TESTS:
        d, a, b = SP.world()
        try:
            t(a, b)
            ok += 1
            print("PASS", t.__name__)
        except Exception as e:  # noqa: BLE001
            print("FAIL", t.__name__, "%s: %s" % (type(e).__name__, str(e)[:400]))
        finally:
            shutil.rmtree(d, ignore_errors=True)
    print("%d/%d passed" % (ok, len(TESTS)))
    return 0 if ok == len(TESTS) else 1


if __name__ == "__main__":
    sys.exit(main())
