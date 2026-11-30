#!/usr/bin/env python3
"""land_door.py - which paths of a land.sh landing are ones that ./publish checks at its door and land.sh does not.

    land_door.py <rev> < changed paths, each ended by NUL (git -z)    (run in the clone; reads <rev>'s pipeline_tests.d)

Exit 0: no changed path is a pipeline path, or the tree of <rev> has no pipeline list. Exit 3: some are; each is
printed on stdout, one per line. Any other exit (5 here, or Python that cannot start) is COULD NOT LOOK: the list
cannot be read, and land.sh stops the landing.

A pipeline path is one that ./publish's pipeline_checks (publish.py) runs pipeline tests for: a `pipeline_files` glob
matches it, or an `inputs` glob of a test marked `any_change` does. land.sh calls this in a helper run (RM_ROLE_UNIT set)
and refuses such a landing by naming ./publish, so the checks stay in one door
(RIMMANDRAKE_GATE_HELPER_LAND_SH_RED_LINT_SLIPPED_PAST: 87693986ee landed lane_sweep.py through land.sh with two
untagged time numbers, and the whole-tree lint then refused every publish). The list is one file per row
(shared_lists.py, RIMMANDRAKE_SPLIT_SHARED_LISTS_ONE_FILE_PER_ROW), read from the landing tree with git. Page:
design/specs/2026-11-28-land-sh-helper-door/boundary.md."""
import fnmatch
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shared_lists  # noqa: E402

GIT_S = 120     # budget: danger=a git read of the landing tree that hangs holds the landing with no end; longest=0.1s


def pipeline_hits(changed, cfg):
    """-> the paths of `changed` that ./publish's pipeline_checks would run tests for (its two conditions)."""
    globs = cfg.get("pipeline_files", ())
    anyc = [g for c in cfg.get("tests", ()) if c.get("any_change") for g in c.get("inputs", ())]
    return [p for p in changed if any(fnmatch.fnmatch(p, g) for g in globs) or any(fnmatch.fnmatch(p, g) for g in anyc)]


def _git(*a):
    return subprocess.run(["git", "-c", "core.quotePath=false"] + list(a), capture_output=True, text=True,
                          encoding="utf-8", timeout=GIT_S)


def main(argv):
    if len(argv) != 2:
        print("COULD NOT LOOK: usage: land_door.py <rev> < NUL-ended changed paths", file=sys.stderr)
        return 5
    try:
        cfg = shared_lists.read_pipeline_tests_at(_git, argv[1])
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        print("COULD NOT LOOK: the pipeline list of %s cannot be read: %s" % (argv[1], e), file=sys.stderr)
        return 5
    if cfg is None:
        return 0                     # a tree with no pipeline list has no pipeline checks
    changed = [ln for ln in sys.stdin.read().split("\0") if ln]
    hits = pipeline_hits(changed, cfg)
    for p in hits:
        print(p)
    return 3 if hits else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
