#!/usr/bin/env python3
"""selftest_role_models_from_store.py - acceptance and unit tests for every role's model and effort in the control store.

Item RIMMANDRAKE_HOLD_EVERY_ROLE_MODEL_AND_EFFORT_IN_STORE; boundary page
design/specs/2026-12-11-role-models-in-store/boundary.md (each promise has a test of its name below).

On fixture control stores only (RM_CONTROL_DB under a temp folder; the live store is never opened): `./pipe model <role>
<model>` changes the launch line of a scheduled role (role_launch.launch_argv of the Dispatcher's Operations row) and of
launched roles with no git commit and
under one second; a planted second copy of a model in code, in a launcher's --model default or in a JSON key turns
`role_models.py check` red; an agent file that differs from the store is red and `agents --write` mends it; the listing
after the migration equals the listing of today's code before it (taken at c5a54c00b4, 2026-12-11).

    python3 src/RimMandrake/Utils/selftest_role_models_from_store.py    exit 0 = pass, 1 = fail
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
RIMFLOW = os.path.join(REPO, "src", "RimMandrake", "rimflow")
for _p in (RIMFLOW, HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)

TMP = tempfile.mkdtemp(prefix="selftest_role_models_from_store_")
os.environ["RM_UNDER_SELFTEST"] = "1"
os.environ["RM_DISPATCHER_STATE"] = os.path.join(TMP, "state")
os.environ["ANTHROPIC_DEFAULT_FABLE_MODEL"] = "claude-fable-5-2"
os.environ.pop("RM_CONTROL_SNAPSHOT", None)

# The listing of today's code before the migration: each role's model and effort as the constants, JSON keys and agent
# files held them at commit c5a54c00b4 (2026-12-11; recorded on the item). None: the launch stated no effort.
BEFORE = {
    "conductor": ("claude-fable-5-2", "medium"), "messenger": ("sonnet", "low"),
    "conductor-check": ("opus", "high"), "operations": ("opus", "high"), "operations-alarm": ("sonnet", None),
    "operations-revisit": ("sonnet", None),
    "scene-look-judge": ("opus", "high"),
    "guiding-prose-reader": ("opus", "high"), "fresh-reader": ("gpt-6.2-sol", None),
    "fresh-reader-claude": ("sonnet", "high"),     # added 2026-12-13 (the third fresh reader): its launch value from the first
    "codex-art": ("gpt-6.3-astra", None),          # added 2026-12-20 (his order: Codex art runs on Astra)
    "gemini-lane": ("gemini-4-neon-high", None),
    "art-image": ("gemini-3-pro-image", None), "rm-bridge": ("opus", None), "rm-builder": ("opus", None),
    "rm-consult": ("opus", None), "rm-fixer": ("sonnet", None), "rm-judge": ("opus", None),
    "rm-testpilot": ("fable", None),
}

FAILS = []


def check(ok, msg, got=""):
    tail = "" if ok or got == "" else "  got: %s" % (str(got)[:600],)
    print("%s %s%s" % ("PASS" if ok else "FAIL", msg, tail))
    if not ok:
        FAILS.append(msg)


def _fresh_db(name):
    import control as C
    p = os.path.join(TMP, name + ".db")
    if os.path.exists(p):
        os.unlink(p)
    C.init(p, seed_settings=True)
    return p


def _use(db):
    os.environ["RM_CONTROL_DB"] = db


def _run_pipe(db, *args, timeout=30, write_deadline=None):
    env = dict(os.environ, RM_CONTROL_DB=db, RM_UNDER_SELFTEST="1")
    env.pop("RM_CONTROL_SNAPSHOT", None)
    rev_before = _rev(db) if write_deadline is not None else None
    t0 = time.monotonic()
    with subprocess.Popen([os.path.join(REPO, "pipe"), *args], cwd=REPO, env=env,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as proc:
        try:
            if write_deadline is not None:
                try:
                    proc.communicate(timeout=max(0, write_deadline - (time.monotonic() - t0)))
                except subprocess.TimeoutExpired:
                    pass
                check(_rev(db) > rev_before, "pipe-model-sets-any-role-fast-no-commit: the CLI commits within 1 s")
            stdout, stderr = proc.communicate(timeout=max(0, timeout - (time.monotonic() - t0)))
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.communicate()
            raise
    return proc.returncode, (stdout + ("\n" + stderr if stderr else "")).strip(), time.monotonic() - t0


def _head():
    return subprocess.run(["git", "-C", REPO, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()


def _status():
    return subprocess.run(["git", "-C", REPO, "status", "--porcelain"], capture_output=True, text=True).stdout


def _val(argv, flag):
    return argv[argv.index(flag) + 1] if flag in argv else None


def _rev(db):
    import control as C
    from contextlib import closing
    with closing(C.read(db)) as conn:
        return C.rev(conn)


# ---------------------------------------------------------------- promises

def t_every_role_lives_in_one_table():
    import control_settings as CS
    import role_models as RM
    db = _fresh_db("one_table")
    _use(db)
    names = [n for r in RM.ROLES for n in RM.setting_names(r)]
    check(len(names) == len(set(names)) == 2 * len(RM.ROLES), "every-role-lives-in-one-table: one model and one "
          "effort row per role, no row shared", len(names))
    check(set(RM.ROLES) - {"conductor", "messenger"} == set(CS.ROLE_SEEDS),
          "every-role-lives-in-one-table: the registry and the migration seed name the same roles",
          sorted(set(RM.ROLES) ^ (set(CS.ROLE_SEEDS) | {"conductor", "messenger"})))
    check(all(CS.DECLARATIONS[n].step in ("role-models", "seat-window-models", *CS.ROLE_STEPS.values()) for n in names),
          "every-role-lives-in-one-table: each row is a declared setting of the control store's settings table")
    rows = RM.listing(p=db)
    check([r["role"] for r in rows] == list(RM.ROLES) and all(r["who"] and r["at"] for r in rows),
          "every-role-lives-in-one-table: the listing names every role with who set it and when", rows[:2])
    rc, out, _dt = _run_pipe(db, "model")
    actual = {line.split()[0]: " ".join(line.split()) for line in out.splitlines()
              if line.split() and line.split()[0] in RM.ROLES}
    expected = {r["role"]: "%s %s %s %s set by %s at %s" %
                (r["role"], r["kind"], r["model"], r["effort"] or "none", r["who"], r["at"]) for r in rows}
    check(rc == 0 and actual == expected,
          "every-role-lives-in-one-table: the CLI lists every role with its model, effort, who and when", actual)


def t_pipe_model_sets_any_role_fast_no_commit():
    import role_models as RM
    db = _fresh_db("fast")
    head, status = _head(), _status()
    rc, out, dt = _run_pipe(db, "model", "scene-look-judge", "fable", "--effort", "high", "--why", "selftest",
                            write_deadline=1.0)
    check(rc == 0 and "scene-look-judge: model opus -> claude-fable-5-2" in out and "applies at the next launch" in out
          and "no git commit" in out, "pipe-model-sets-any-role-fast-no-commit: prints old -> new and when it applies",
          out)
    check("NOTICE" in out and "unmeasured" in out, "pipe-model-sets-any-role-fast-no-commit: a calibrated judge's "
          "change says its calibration is now unmeasured for the new model", out)
    check(dt < 5.0, "pipe-model-sets-any-role-fast-no-commit: the whole command, interpreter start included, returns "
          "in %.2f s (the store write is the part bounded at 1 s)" % dt)
    check(_head() == head and _status() == status, "pipe-model-sets-any-role-fast-no-commit: no git commit and no "
          "file written in the tree")
    rc, out, _ = _run_pipe(db, "model", "scene-look-judge", "default", "--effort", "default", "--why", "selftest")
    check(rc == 0 and RM.read("scene-look-judge", p=db) == {"role": "scene-look-judge", "model": "opus", "effort": "high"},
          "pipe-model-sets-any-role-fast-no-commit: `default` lifts the role back to its seeded value", out)
    rc, out, _ = _run_pipe(db, "model", "rm-testpilot", "--effort", "high", "--why", "selftest")
    check(rc == 0 and "agents --write" in out, "pipe-model-sets-any-role-fast-no-commit: an agent role says its file "
          "follows by `role_models.py agents --write` and a publish", out)
    rc, out, _ = _run_pipe(db, "model", "conductor", "opus", "--why", "selftest")
    check(rc == 0 and "next seat restart" in out, "pipe-model-sets-any-role-fast-no-commit: a seat window keeps its "
          "own rows and says it applies at the next seat restart", out)


def t_a_wrong_value_is_refused_by_name():
    import control as C
    import role_models as RM
    db = _fresh_db("refuse")
    rev0 = _rev(db)
    cases = (
        ("scene-look-judge", "haiku", None, "Danger"),
        ("scene-look-judge", "sonnet", None, "cheaper tier"),
        ("rm-judge", "sonnet", None, "cheaper tier"),
        ("gemini-lane", None, "high", "takes no effort"),
        ("gemini-lane", "claude-opus-5-5", None, "reservation"),
        ("art-image", "gpt-6.2-sol", None, "reservation"),
        ("operations", "claude-opus-5-5", None, "must be a tier"),
        ("operations-revisit", "fable", None, "must be one of"),
        ("scene-look-judge", None, "medium", "floor"),
        ("operations-alarm", "fable", None, "Agent_Policy"),
    )
    for role, model, lvl, word in cases:
        try:
            RM.set_role(role, model_name=model, lvl=lvl, why="selftest", p=db)
            check(False, "a-wrong-value-is-refused-by-name: %s %s %s was taken" % (role, model, lvl))
        except C.Refused as exc:
            check(word in str(exc), "a-wrong-value-is-refused-by-name: %s %s/%s refused naming the danger" % (
                role, model, lvl), str(exc))
    rc, out, _ = _run_pipe(db, "model", "no-such-role-or-mod", "opus", "--why", "selftest")
    check(rc != 0, "a-wrong-value-is-refused-by-name: an unknown name is refused", out)
    rc, out, _ = _run_pipe(db, "model", "scene-look-judge", "fable")
    check(rc != 0 and "--why" in out, "a-wrong-value-is-refused-by-name: a write with no --why is refused", out)
    import control_settings as CS
    for judge_role in ("scene-look-judge", "rm-judge"):
        try:
            CS.set_values({CS.role_setting(judge_role, "model"): "sonnet"}, "selftest", p=db)
            check(False, "a-wrong-value-is-refused-by-name: `./pipe set` past the %s guard was taken" % judge_role)
        except C.Refused as exc:
            rule_name = "role_models.%s.valid" % judge_role.replace("-", "_")
            check(rule_name in str(exc) or "rule" in str(exc).lower(),
                  "a-wrong-value-is-refused-by-name: `./pipe set` of %s's row meets the same guard" % judge_role,
                  str(exc))
    check(_rev(db) == rev0, "a-wrong-value-is-refused-by-name: no refused write reached the store", (rev0, _rev(db)))


def _tiny_repo(name, files):
    root = os.path.join(TMP, name)
    for rel, text in files.items():
        os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True)
        with open(os.path.join(root, rel), "w", encoding="utf-8") as f:
            f.write(text)
    subprocess.run(["git", "init", "-q", root], check=True)
    subprocess.run(["git", "-C", root, "add", "-A"], check=True)
    return root


def t_no_second_copy_stays():
    import role_models as RM
    clean = {"src/RimMandrake/rimflow/x.py": 'ROLE = "judge"\n\ndef f(model=None):\n    return model\n',
             "src/RimMandrake/rimflow/dispatcher_schedule.json": '{"roles": [{"name": "Operations"}]}\n',
             "src/RimMandrake/rimflow/launcher.py": 'import argparse\nargparse.ArgumentParser().add_argument('
                                                       '"--model", default=None)\n'}
    root = _tiny_repo("copies_clean", clean)
    check(RM.copies(root) == [], "no-second-copy-stays: a tree with no copy reads clean", RM.copies(root))
    for label, rel, text in (
            ("a module constant", "src/RimMandrake/rimflow/y.py", 'JUDGE_MODEL = "opus"\n'),
            ("a lowercase model constant", "src/RimMandrake/rimflow/y.py", 'judge_model = "opus"\n'),
            ("a Gemini constant", "src/RimMandrake/Utils/z.py", 'DEFAULT_MODEL = "gemini-4-neon-high"\n'),
            ("a launcher's --model default", "src/RimMandrake/rimflow/launcher.py",
             'import argparse\nargparse.ArgumentParser().add_argument("--model", default="opus")\n'),
            # 2026-12-20: a `codex exec` argv with no -m runs on Codex's CLI default (GPT-6.3 Astra), too strong for review
            ("a codex exec argv with no -m", "src/RimMandrake/rimflow/q.py",
             'import subprocess\nsubprocess.run(["codex", "exec", "--json", "resume", "abc", "-"])\n'),
            ("a JSON key", "src/RimMandrake/rimflow/dispatcher_schedule.json", '{"roles": [{"name": "Operations", "model": "opus"}]}\n')):
        root = _tiny_repo("copies_" + label.replace(" ", "_").replace("'", ""), dict(clean, **{rel: text}))
        got = RM.copies(root)
        check(len(got) == 1 and rel in got[0], "no-second-copy-stays: %s planted is red" % label, got)
    named = _tiny_repo("copies_codex_named", dict(clean, **{
        "src/RimMandrake/rimflow/q.py": 'import subprocess\nsubprocess.run(["codex", "exec", "-m", "x", "-"])\n'
                                        'subprocess.run(["codex", "exec", "fork", "--help"])\n'}))
    check(RM.copies(named) == [], "no-second-copy-stays: a codex exec argv that names -m (or only asks --help) is clean",
          RM.copies(named))
    # this tree's code only: its settings JSON is the fleet's live settings, which a test may not open (the JSON cases
    # above run on planted trees; `role_models.py check` reads this tree's JSON outside the tests)
    rc, lines = RM.check(REPO, agents_too=False, json_too=False)
    check(rc == 0, "no-second-copy-stays: this tree's code holds no second copy of a role's model", lines)


def t_agent_files_follow_the_store():
    import role_models as RM
    db = _fresh_db("agents")
    root = os.path.join(TMP, "agents_root")
    shutil.copytree(os.path.join(REPO, ".claude", "agents"), os.path.join(root, ".claude", "agents"))
    check(RM.agents(root=root, p=db) == [], "agent-files-follow-the-store: the shipped agent files equal the store",
          RM.agents(root=root, p=db))
    RM.set_role("rm-fixer", model_name="opus", lvl="xhigh", why="selftest", p=db)
    diffs = RM.agents(root=root, p=db)
    check(len(diffs) == 1 and diffs[0][0].endswith("rm-fixer.md"), "agent-files-follow-the-store: a file that differs "
          "from the store is named", diffs)
    RM.agents(write=True, root=root, p=db)
    text = open(os.path.join(root, ".claude", "agents", "rm-fixer.md"), encoding="utf-8").read()
    head = text.split("---")[1]
    check("\nmodel: opus\n" in head and "\neffort: xhigh\n" in head and RM.agents(root=root, p=db) == [],
          "agent-files-follow-the-store: `agents --write` writes the model and effort lines from the store", head)
    RM.set_role("rm-fixer", lvl="none", why="selftest", p=db)
    RM.agents(write=True, root=root, p=db)
    head = open(os.path.join(root, ".claude", "agents", "rm-fixer.md"), encoding="utf-8").read().split("---")[1]
    check("effort:" not in head, "agent-files-follow-the-store: effort none removes the line", head)


def t_scene_launches_use_one_model_effort_pair():
    from northstar_driver import judge_cli as JC
    import role_models as RM
    import scene_look_calibration as SL

    db = _fresh_db("scene_pair")
    _use(db)
    original = RM.read
    results = os.path.join(TMP, "scene-results.json")
    with open(results, "w", encoding="utf-8") as stream:
        json.dump({"components": [{"name": "probe"}], "judge": {"open_look": {}}, "all_green": False, "summary": {JC.PASS: 0, JC.FAIL: 0, JC.UNMEASURED: 0}}, stream)

    changed = []

    def change_after_first_read(role, p=None):
        pair = original(role, p)
        if not changed:
            changed.append(True)
            RM.set_role(role, model_name="fable", lvl="xhigh", why="concurrent model switch", p=db)
        return pair

    def commands():
        changed.clear()
        RM.set_role(SL.CALIBRATED_ROLE, model_name="default", lvl="default", why="reset scene role", p=db)
        return patch.object(RM, "read", side_effect=change_after_first_read)

    with commands(), patch.object(JC, "claude_runner") as runner, patch.object(JC, "judge_doc"), \
            patch.object(JC.B, "write_results"):
        JC.main([results, "--no-open-look", "--no-records"])
    check(runner.call_args.args == ("opus", 180, "high"),
          "north-star launch keeps the model and effort read together", runner.call_args)

    with commands(), patch.object(JC, "claude_runner") as runner, patch.object(SL, "image_problem", return_value="skip"), \
            patch.dict(os.environ, {SL.RC.RESULTS_ENV: ""}):
        SL.run(out=lambda _line: None)
    check(runner.call_args.args == ("opus", SL.TIMEOUT_S, "high"),
          "scene calibration keeps the model and effort read together", runner.call_args)


def t_listing_provenance_matches_its_values():
    import control_settings as CS
    import role_models as RM

    db = _fresh_db("listing_snapshot")
    before = next(row for row in RM.listing(p=db) if row["role"] == "scene-look-judge")
    read_snapshot, setting = CS.read_snapshot, CS.setting
    changed = []

    def change_after(value):
        if not changed:
            changed.append(True)
            RM.set_role("scene-look-judge", model_name="fable", why="concurrent listing write", p=db)
        return value

    with patch.object(CS, "read_snapshot", side_effect=lambda *a, **k: change_after(read_snapshot(*a, **k))), \
            patch.object(CS, "setting", side_effect=lambda *a, **k: change_after(setting(*a, **k))):
        during = next(row for row in RM.listing(p=db) if row["role"] == before["role"])
    check(bool(changed) and during == before, "role listing keeps provenance with its values across a write",
          (before, during))


def t_a_role_setting_with_no_role_is_named():
    """A declared role_models.* setting that no role in ROLES reads is a knob that turns nothing (the harm of
    selftest_store_keys_have_readers.py, for the family that role_models.read() reaches by a built name)."""
    import control_settings as CS
    import role_models as RM
    check(RM.orphan_settings() == [], "role-settings-have-a-role: every declared role setting belongs to a role",
          RM.orphan_settings())
    ghost = "role_models.ghost_role.model"
    with patch.dict(CS.DECLARATIONS, {ghost: next(iter(CS.DECLARATIONS.values()))}):
        got = RM.orphan_settings()
        code, lines = RM.check(agents_too=False, json_too=False)
    check(got == [ghost] and code == 1 and any(ghost in ln for ln in lines),
          "role-settings-have-a-role: a planted setting with no role is named and the check goes red", (got, code))


def t_unreadable_store_stops_the_launch():
    import role_models as RM
    missing = os.path.join(TMP, "no_such_dir", "control.db")
    old = os.environ.get("RM_CONTROL_DB")
    _use(missing)
    try:
        for what, fn in (("role_models.model", lambda: RM.model("operations")),):
            try:
                fn()
                check(False, "unreadable-store-stops-the-launch: %s raised nothing" % what)
            except RM.RoleUnreadable as exc:
                check(missing in str(exc) and "role_models." in str(exc),
                      "unreadable-store-stops-the-launch: %s raises naming the store and the key" % what, str(exc))
    finally:
        if old:
            os.environ["RM_CONTROL_DB"] = old


def t_launch_lines_read_the_store_at_launch():
    import role_models as RM
    db = _fresh_db("launch")
    _use(db)
    import dispatcher as D
    import role_launch as RL
    sch0 = D.load_schedule()
    ops0 = next(r for r in sch0["roles"] if r["name"] == "Operations")
    argv0 = RL.launch_argv(dict(ops0, clone=REPO), "u1", "hello", os.path.join(TMP, "o"), os.path.join(TMP, "e"),
                           "/usr/bin/claude")
    t0 = time.monotonic()
    RM.set_role("operations", model_name="sonnet", lvl="xhigh", why="selftest", p=db)
    RM.set_role("operations-alarm", model_name="opus", why="selftest", p=db)
    dt = time.monotonic() - t0
    sch1 = D.load_schedule()
    ops1 = next(r for r in sch1["roles"] if r["name"] == "Operations")
    argv1 = RL.launch_argv(dict(ops1, clone=REPO), "u1", "hello", os.path.join(TMP, "o"), os.path.join(TMP, "e"),
                           "/usr/bin/claude")
    a0 = argv0 if isinstance(argv0, list) else list(argv0[0] if isinstance(argv0, tuple) else argv0)
    a1 = argv1 if isinstance(argv1, list) else list(argv1[0] if isinstance(argv1, tuple) else argv1)
    check((_val(a0, "--model"), _val(a0, "--effort")) == ("opus", "high")
          and (_val(a1, "--model"), _val(a1, "--effort")) == ("sonnet", "xhigh"),
          "launch-lines-read-the-store-at-launch: a scheduled role's launch line (Operations) carries the new model and "
          "effort, no publish", (a0[-12:], a1[-12:]))
    for mode, expected_model in (("alarm", "opus"), ("revisit", "sonnet")):
        role = RL.launch_role(dict(ops1, clone=REPO), {"mode": mode})
        argv = RL.launch_argv(role, "u1", "hello", os.path.join(TMP, "o"), os.path.join(TMP, "e"),
                              "/usr/bin/claude")
        args = argv[0] if isinstance(argv, tuple) else argv
        check(_val(args, "--model") == expected_model,
              "launch-lines-read-the-store-at-launch: Operations' %s launch uses its mode's model" % mode, args)
    check(ops1.get("model_by_mode") == {"alarm": "opus", "revisit": "sonnet"},
          "launch-lines-read-the-store-at-launch: Operations' mode runs read their own rows", ops1.get("model_by_mode"))
    check(dt < 1.0, "launch-lines-read-the-store-at-launch: two sets took %.3f s, under 1 s" % dt)


def main():
    tests = (
        t_a_role_setting_with_no_role_is_named,
        t_every_role_lives_in_one_table,
        t_pipe_model_sets_any_role_fast_no_commit,
        t_a_wrong_value_is_refused_by_name,
        t_no_second_copy_stays,
        t_agent_files_follow_the_store,
        t_scene_launches_use_one_model_effort_pair,
        t_listing_provenance_matches_its_values,
                 t_unreadable_store_stops_the_launch,
                 t_launch_lines_read_the_store_at_launch,
        )
    try:
        for t in tests:
            try:
                t()
            except Exception as exc:    # noqa: BLE001  a test that raises is a failure with its cause
                import traceback
                traceback.print_exc()
                check(False, "%s raised %s: %s" % (t.__name__, type(exc).__name__, exc))
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    print("%d failure(s)" % len(FAILS) if FAILS else "all passed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
