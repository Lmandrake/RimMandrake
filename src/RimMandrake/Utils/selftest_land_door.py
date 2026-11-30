#!/usr/bin/env python3
"""Selftest for the helper-run door of land.sh (land_door.py): in a helper run (RM_ROLE_UNIT set) a landing that
changes a path ./publish runs pipeline tests for is refused and names ./publish; any other landing lands as today; an
unreadable pipeline list is COULD NOT LOOK and nothing lands. Page: design/specs/2026-11-28-land-sh-helper-door/boundary.md."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import shared_lists  # noqa: E402

LAND = HERE / "land.sh"
FAILS = []


def check(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def git(cwd, *a):
    return subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


def land(cwd, *a, env=None):
    e = dict(os.environ)
    e.pop("LAND_REPO", None)
    e.pop("RM_ROLE_UNIT", None)     # not a helper run unless a case says so (this selftest may run inside one)
    e.update(env or {})
    return subprocess.run(["sh", str(LAND), *a], cwd=cwd, capture_output=True, text=True, env=e)


PIPE_CFG = {"pipeline_files": ["pipe/*.py"],
            "tests": [{"test": "pipe/selftest_x.py", "inputs": ["rules/*.md"], "any_change": True},
                      {"test": "pipe/selftest_y.py", "inputs": ["notes/*.md"]}]}
HELPER = {"RM_ROLE_UNIT": "rm-detached-test", "LAND_SYNC": "0"}
PT = shared_lists.PIPELINE_DIR       # one file per row (shared_lists.py)
TD = None


def fixture(name):
    """-> (origin, seat, peer): a bare origin whose main holds PIPE_CFG, pipe/p.py and other.txt, and two clones."""
    o, s, p = f"{TD}/{name}.git", f"{TD}/{name}-s", f"{TD}/{name}-p"
    git(TD, "init", "-q", "--bare", "-b", "main", o)
    git(TD, "clone", "-q", o, s)
    shared_lists.write_pipeline_tests(s, PIPE_CFG)
    for d in ("pipe", "rules", "notes"):
        Path(s, d).mkdir()
    Path(s, "pipe/p.py").write_text("x = 1\n"); Path(s, "other.txt").write_text("o\n")
    git(s, "add", "--", "."); git(s, "commit", "-q", "-m", "init"); git(s, "push", "-q", "origin", "HEAD:main")
    git(TD, "clone", "-q", o, p)
    return o, s, p


def tip(o):
    return git(o, "rev-parse", "main")


def t_a_helper_landing_of_a_pipeline_path_is_refused_naming_publish():
    """RIMMANDRAKE_GATE_HELPER_LAND_SH_RED_LINT_SLIPPED_PAST: 87693986ee landed pipeline code from a helper run with
    land.sh, past ./publish's door, and the whole-tree lint went red for every publisher."""
    o, s, _p = fixture("refused")
    t0 = tip(o)
    Path(s, "pipe/p.py").write_text("x = 2\n")
    r = land(s, "-m", "pipe", "pipe/p.py", env=HELPER)
    check(r.returncode == 2 and "./publish" in r.stderr and "pipe/p.py" in r.stderr and tip(o) == t0,
          f"helper run, -m on a pipeline path: refused naming ./publish (rc {r.returncode}: {r.stderr.strip()[-160:]!r})")
    r = land(s, "-m", "pipe dir", "pipe", env=HELPER)
    check(r.returncode == 2 and "pipe/p.py" in r.stderr and tip(o) == t0, "helper run, -m on a folder of pipeline files: refused")
    git(s, "commit", "-q", "-m", "pipe c", "--", "pipe/p.py")
    r = land(s, git(s, "rev-parse", "HEAD"), "pipe/p.py", env=HELPER)
    check(r.returncode == 2 and "./publish" in r.stderr and tip(o) == t0, "helper run, sha mode on a pipeline path: refused")
    Path(s, "rules/r.md").write_text("r\n")
    r = land(s, "-m", "rule", "rules/r.md", env=HELPER)
    check(r.returncode == 2 and "rules/r.md" in r.stderr and tip(o) == t0, "helper run, an any_change test's input: refused")
    odd = 'pipe/odd\t"name.py'          # a name git quotes (a tab, a double quote) still matches its glob
    Path(s, odd).write_text("x = 1\n")
    r = land(s, "-m", "odd pipe", odd, env=HELPER)
    check(r.returncode == 2 and "./publish" in r.stderr and tip(o) == t0,
          f"helper run, -m on a pipeline path that git quotes: refused (rc {r.returncode}: {r.stderr.strip()[-160:]!r})")


def t_a_helper_landing_of_other_paths_lands_as_today():
    o, s, p = fixture("other")
    t0 = tip(o)
    Path(s, "other.txt").write_text("o2\n")
    r = land(s, "-m", "other", "other.txt", env=HELPER)
    check(r.returncode == 0 and r.stdout.startswith("PUBLISHED") and tip(o) != t0,
          f"helper run, a path no pipeline glob names: lands (rc {r.returncode}: {r.stderr.strip()[-160:]!r})")
    Path(s, "notes/n.md").write_text("n\n")
    r = land(s, "-m", "note", "notes/n.md", env=HELPER)
    check(r.returncode == 0 and r.stdout.startswith("PUBLISHED"), "helper run, a plain test's input that no pipeline glob names: lands")
    # a landing tree with no pipeline list (a repo without one): nothing to check, as ./publish runs nothing there
    git(p, "pull", "-q", "--ff-only", "origin", "main")
    git(p, "rm", "-rq", "--", PT); git(p, "commit", "-q", "-m", "no list"); git(p, "push", "-q", "origin", "HEAD:main")
    Path(s, "pipe/p.py").write_text("x = 4\n")
    r = land(s, "-m", "pipe with no list", "pipe/p.py", env=HELPER)
    check(r.returncode == 0 and r.stdout.startswith("PUBLISHED"), "helper run, a tree with no pipeline list: lands")


def t_a_landing_outside_a_helper_run_lands_as_today():
    """The seat windows, the seat tidy timer and the other program callers run with no RM_ROLE_UNIT."""
    _o, s, _p = fixture("seat")
    Path(s, "pipe/p.py").write_text("x = 3\n")
    r = land(s, "-m", "pipe by a seat", "pipe/p.py", env={"LAND_SYNC": "0"})
    check(r.returncode == 0 and r.stdout.startswith("PUBLISHED"),
          f"not a helper run: a pipeline path lands as today (rc {r.returncode}: {r.stderr.strip()[-160:]!r})")
    Path(s, "rules/r.md").write_text("r\n")
    r = land(s, "-m", "empty marker", "rules/r.md", env={"RM_ROLE_UNIT": "", "LAND_SYNC": "0"})
    check(r.returncode == 0, "an empty RM_ROLE_UNIT is not a helper run")


def t_an_unreadable_pipeline_list_is_could_not_look():
    o, s, p = fixture("broken")
    Path(p, PT, "tests", "bad.json").write_text("{not json")
    git(p, "add", "--", PT); git(p, "commit", "-q", "-m", "break list", "--", PT); git(p, "push", "-q", "origin", "HEAD:main")
    t1 = tip(o)
    Path(s, "other.txt").write_text("o3\n")
    r = land(s, "-m", "other while list broken", "other.txt", env=HELPER)
    check(r.returncode == 5 and "COULD NOT LOOK" in r.stderr and "PUBLISHED" not in r.stdout and tip(o) == t1,
          f"helper run, unreadable pipeline list: could not look, nothing lands (rc {r.returncode}: {r.stderr.strip()[-160:]!r})")


def t_the_door_names_the_paths_publish_checks():
    """land_door.pipeline_hits keeps publish.py's two conditions of pipeline_checks, on the real pipeline_tests.d."""
    sys.path.insert(0, str(HERE))
    import land_door
    import publish
    real = shared_lists.need_pipeline_tests()
    sample = ["src/RimMandrake/rimflow/lane_sweep.py", "src/RimMandrake/Utils/publish.py", "README.md",
              "design/concepts/Pyrelands/stage.json", "design/concepts/Pyrelands/version/stage_record.json",
              "infrastructure/state/ledger/events/BENCH.jsonl", "conversations/x.md"]
    sample += [g.replace("*", "x") for c in real.get("tests", ()) if c.get("any_change") for g in c.get("inputs", ())][:5]
    want = [x for x in sample if any(publish.fnmatch.fnmatch(x, g) for g in real["pipeline_files"])
            or publish._any_change_hit([x], real)]
    got = land_door.pipeline_hits(sample, real)
    check(got == want and "src/RimMandrake/rimflow/lane_sweep.py" in got and "README.md" not in got,
          f"land_door names the paths publish.py's pipeline_checks runs tests for (got {got}, want {want})")


def main() -> int:
    global TD
    with tempfile.TemporaryDirectory() as td:
        TD = td
        os.environ.update({"HOME": td, "TMPDIR": td, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t", "GIT_CONFIG_GLOBAL": "/dev/null",
                           "GIT_CEILING_DIRECTORIES": os.path.dirname(td)})
        t_a_helper_landing_of_a_pipeline_path_is_refused_naming_publish()
        t_a_helper_landing_of_other_paths_lands_as_today()
        t_a_landing_outside_a_helper_run_lands_as_today()
        t_an_unreadable_pipeline_list_is_could_not_look()
        t_the_door_names_the_paths_publish_checks()
    print(f"{'ALL PASS' if not FAILS else f'{len(FAILS)} FAIL'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
