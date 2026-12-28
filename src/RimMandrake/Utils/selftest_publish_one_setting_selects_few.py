#!/usr/bin/env python3
"""A fleet value edit owes no fixture tests. Exercise the publish selector without launching checks."""
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest.mock import patch

import publish as P

TOP = Path(__file__).resolve().parents[3]
LANE = "src/RimMandrake/rimflow/"
LIVE = LANE + "dispatcher_schedule.json"
FIXTURE = LANE + "fixtures/settings/rimflow/dispatcher_schedule.json"
CODE = LANE + "fixture_cap.py"
READER = LANE + "selftest_fixture_reader.py"
EXPLICIT = LANE + "selftest_explicit_input.py"
SCENE = "src/RimMandrake/Utils/selftest_scene_library.py"


def selected(root, changed, cfg):
    # Exercise selection through the runner boundary with no usable read records.
    with patch.object(P, "_run_tree_checks", return_value=0.0) as runner:
        P._run_pipeline_checks(root, changed, cfg, base=(None, "no read records in this test"))
    return [row["test"] for row in runner.call_args.args[1]["checks"]] if runner.called else []


def fixture_case(root):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=root, text=True,
                                       timeout=P.GIT_TIMEOUT_S).splitlines()

    def write(path, text):
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    before = {"hosts": {"SteveDesktop": {"max_live": 2, "min_left_pct": 5}}}
    write(LIVE, json.dumps(before))
    write(FIXTURE, json.dumps(before))
    write(CODE, "def cap(cfg):\n    return cfg['hosts']['SteveDesktop']['max_live']\n")
    write(READER, "from fixture_cap import cap\n")
    write(EXPLICIT, "pass\n")
    git("init", "-q")
    git("add", "--", LIVE, FIXTURE, CODE, READER, EXPLICIT)
    before["hosts"]["SteveDesktop"]["max_live"] = 6
    write(LIVE, json.dumps(before))
    changed = git("diff", "--name-only")
    assert changed == [LIVE], changed

    cfg = {"pipeline_files": [LIVE, FIXTURE, CODE], "tests": [{"test": READER, "inputs": [FIXTURE]}]}
    yield "changing only hosts.SteveDesktop.max_live from 2 to 6", selected(root, changed, cfg), []
    yield "editing the fixture", selected(root, [FIXTURE], cfg), [READER]
    yield "editing the code alongside the live value", selected(root, [CODE, LIVE], cfg), [READER]
    cfg["tests"].append({"test": EXPLICIT, "inputs": [LIVE]})
    yield "declaring a whole-file input", selected(root, changed, cfg), [EXPLICIT]


def main():
    failures = []

    def check(what, got, want):
        if got == want:
            print(f"ok   {what}")
        else:
            failures.append(what)
            print(f"FAIL {what}: selected {len(got)} {got[:5]}, expected {want}")

    with TemporaryDirectory(prefix="publish_one_setting_") as directory:
        for what, got, want in fixture_case(Path(directory)):
            check(what, got, want)

    cfg = P.pipeline_cfg(TOP)
    assert any(row["test"] == SCENE for row in cfg["tests"]), "the scene library test is missing from the pipeline"
    ran = selected(TOP, [LIVE], cfg)
    check("the real pipeline leaves out the scene library mutation pass", [t for t in ran if t == SCENE], [])
    check("the real pipeline has no readers of the live slot cap", ran, [])
    print(f"{'RED' if failures else 'GREEN'}: {len(failures)} red")
    return bool(failures)


if __name__ == "__main__":
    raise SystemExit(main())
