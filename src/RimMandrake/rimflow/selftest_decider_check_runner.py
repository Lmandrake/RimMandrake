#!/usr/bin/env python3
"""selftest_decider_check_runner: the promises of design/specs/2026-12-07-one-decider/check-runner/boundary.md,
one test per promise, each named as the promise is.

Item: RIMMANDRAKE_BUILD_DECIDER_CHECK_RUNNER_EVIDENCE_CLASSES (one-decider slice 5).
Runs offline in a temp directory with real Python check scripts and synthetic contracts; touches no live lane, no game
and no live settings.
"""
import os
import stat
import subprocess
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.append(os.path.join(HERE, "..", "Utils"))
import selftest_own_dirs  # noqa: E402

TMP = selftest_own_dirs.own_dir_for_run("decider_check_runner", redirect_tmp=False)

try:
    import decider_check_runner as DCR  # noqa: E402
    _IMPORT_ERR = None
except Exception as exc:  # noqa: BLE001 - red-first test reports missing module cleanly
    DCR = None
    _IMPORT_ERR = "%s: %s" % (type(exc).__name__, exc)

FAILS = []


def check(ok, name, got=""):
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, "" if ok else "  got: %r" % (got,)))
    if not ok:
        FAILS.append(name)


def _need_module(name):
    if DCR is None:
        check(False, name, "decider_check_runner unavailable: %s" % _IMPORT_ERR)
        return False
    return True


def _write_script(name, body, executable=False):
    path = os.path.join(TMP, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(body)
    if executable:
        os.chmod(path, os.stat(path).st_mode | stat.S_IXUSR)
    return path


def _base_contract(outcomes, **extra):
    c = {
        "contract_version": "0.2.0",
        "contract_revision": "c-rev-1",
        "source_revision": "src-abc123",
        "authorized_effects": ["clone_write"],
        "outcomes": outcomes,
    }
    c.update(extra)
    return c


def _level1_outcome(script_path, **extra):
    check_spec = {
        "command": [sys.executable, script_path],
        "cwd": TMP,
        "check_revision": "chk-rev-1",
        "source_revision": "src-abc123",
        "expected_failure_pattern": "expected value 42",
        "repair_path": "python3 tools/refresh_fixtures.py",
    }
    check_spec.update(extra.pop("check_overrides", {}))
    o = {
        "id": "outcome-1",
        "declared_level": 1,
        "declared_evidence_kind": "reproducible_failing_check",
        "check": check_spec,
    }
    o.update(extra)
    return o


def t_distinguish_four_run_outcomes():
    if not _need_module("distinguish-four-run-outcomes"):
        return

    # 1. Expected assertion failure
    fail_script = _write_script(
        "scripts/fail_assert.py",
        "import sys\nprint('FAIL expected value 42, got 0')\nsys.exit(1)\n",
    )
    r_fail = DCR.run_check({
        "command": [sys.executable, fail_script],
        "cwd": TMP,
        "expected_failure_pattern": "expected value 42",
        "check_revision": "chk-1",
        "source_revision": "src-1",
    })
    check(
        r_fail.run_class == DCR.RUN_EXPECTED_ASSERTION_FAILURE
        and not r_fail.could_not_look
        and r_fail.establishes_level_1,
        "distinguish-four-run-outcomes: expected assertion failure",
        r_fail.to_dict(),
    )

    # 2. Green result
    pass_script = _write_script(
        "scripts/pass_check.py",
        "print('PASS value is 42')\n",
    )
    r_pass = DCR.run_check({
        "command": [sys.executable, pass_script],
        "cwd": TMP,
        "expected_failure_pattern": "expected value 42",
        "check_revision": "chk-1",
        "source_revision": "src-1",
    })
    check(
        r_pass.run_class == DCR.RUN_GREEN
        and not r_pass.could_not_look
        and not r_pass.establishes_level_1,
        "distinguish-four-run-outcomes: green result",
        r_pass.to_dict(),
    )

    # 3. Invocation failures: missing script, syntax error, import error, bad args, missing binary, non-exec, vacuous
    missing_script = os.path.join(TMP, "scripts/does_not_exist.py")
    r_inv_missing = DCR.run_check({"command": [sys.executable, missing_script], "cwd": TMP})
    check(
        r_inv_missing.run_class == DCR.RUN_INVOCATION_FAILURE
        and r_inv_missing.could_not_look
        and not r_inv_missing.establishes_level_1,
        "distinguish-four-run-outcomes: invocation missing script",
        r_inv_missing.to_dict(),
    )

    syntax_script = _write_script("scripts/bad_syntax.py", "def broken(:\n    pass\n")
    r_inv_syntax = DCR.run_check({"command": [sys.executable, syntax_script], "cwd": TMP})
    check(
        r_inv_syntax.run_class == DCR.RUN_INVOCATION_FAILURE and r_inv_syntax.could_not_look,
        "distinguish-four-run-outcomes: invocation syntax error",
        r_inv_syntax.to_dict(),
    )

    import_script = _write_script("scripts/bad_import.py", "import nonexistent_module_xyz_999\n")
    r_inv_import = DCR.run_check({"command": [sys.executable, import_script], "cwd": TMP})
    check(
        r_inv_import.run_class == DCR.RUN_INVOCATION_FAILURE and r_inv_import.could_not_look,
        "distinguish-four-run-outcomes: invocation import error",
        r_inv_import.to_dict(),
    )

    argparse_script = _write_script(
        "scripts/bad_args.py",
        "import argparse\np = argparse.ArgumentParser()\np.add_argument('--real')\np.parse_args()\n",
    )
    r_inv_args = DCR.run_check({"command": [sys.executable, argparse_script, "--bogus-flag"], "cwd": TMP})
    check(
        r_inv_args.run_class == DCR.RUN_INVOCATION_FAILURE and r_inv_args.could_not_look,
        "distinguish-four-run-outcomes: invocation bad cli args",
        r_inv_args.to_dict(),
    )

    r_inv_bin = DCR.run_check({"command": ["definitely_no_such_binary_xyz_999"], "cwd": TMP})
    check(
        r_inv_bin.run_class == DCR.RUN_INVOCATION_FAILURE and r_inv_bin.could_not_look,
        "distinguish-four-run-outcomes: invocation missing binary",
        r_inv_bin.to_dict(),
    )

    noexec_script = _write_script("scripts/not_executable.sh", "#!/bin/sh\nexit 0\n", executable=False)
    r_inv_noexec = DCR.run_check({"command": [noexec_script], "cwd": TMP})
    check(
        r_inv_noexec.run_class == DCR.RUN_INVOCATION_FAILURE and r_inv_noexec.could_not_look,
        "distinguish-four-run-outcomes: invocation non-executable",
        r_inv_noexec.to_dict(),
    )

    r_inv_vacuous = DCR.run_check({"command": "true", "cwd": TMP})
    check(
        r_inv_vacuous.run_class == DCR.RUN_INVOCATION_FAILURE and r_inv_vacuous.could_not_look,
        "distinguish-four-run-outcomes: invocation vacuous command",
        r_inv_vacuous.to_dict(),
    )

    # 4. Environment unavailable: missing cwd, missing env, missing binary prereq, runtime COULD NOT LOOK, timeout
    r_env_cwd = DCR.run_check({
        "command": [sys.executable, pass_script],
        "cwd": os.path.join(TMP, "no_such_cwd"),
    })
    check(
        r_env_cwd.run_class == DCR.RUN_ENV_UNAVAILABLE and r_env_cwd.could_not_look,
        "distinguish-four-run-outcomes: env missing cwd",
        r_env_cwd.to_dict(),
    )

    r_env_var = DCR.run_check({
        "command": [sys.executable, pass_script],
        "cwd": TMP,
        "required_env": ["RM_MISSING_TEST_ENV_XYZ_999"],
    })
    check(
        r_env_var.run_class == DCR.RUN_ENV_UNAVAILABLE and r_env_var.could_not_look,
        "distinguish-four-run-outcomes: env missing required var",
        r_env_var.to_dict(),
    )

    r_env_bin = DCR.run_check({
        "command": [sys.executable, pass_script],
        "cwd": TMP,
        "required_binaries": ["definitely_no_such_tool_xyz_999"],
    })
    check(
        r_env_bin.run_class == DCR.RUN_ENV_UNAVAILABLE and r_env_bin.could_not_look,
        "distinguish-four-run-outcomes: env missing required binary",
        r_env_bin.to_dict(),
    )

    cnl_script = _write_script(
        "scripts/cnl_check.py",
        "import sys\nprint('COULD NOT LOOK: bridge offline')\nsys.exit(2)\n",
    )
    r_env_cnl = DCR.run_check({
        "command": [sys.executable, cnl_script],
        "cwd": TMP,
        "could_not_look_codes": [2],
    })
    check(
        r_env_cnl.run_class == DCR.RUN_ENV_UNAVAILABLE and r_env_cnl.could_not_look,
        "distinguish-four-run-outcomes: env runtime COULD NOT LOOK",
        r_env_cnl.to_dict(),
    )

    def _timeout_runner(*_args, **_kwargs):
        raise subprocess.TimeoutExpired(cmd="fake", timeout=1)

    r_env_timeout = DCR.run_check(
        {"command": [sys.executable, pass_script], "cwd": TMP},
        runner=_timeout_runner,
    )
    check(
        r_env_timeout.run_class == DCR.RUN_ENV_UNAVAILABLE and r_env_timeout.could_not_look,
        "distinguish-four-run-outcomes: env timeout",
        r_env_timeout.to_dict(),
    )


def t_missing_fixture_cannot_establish_level_1():
    if not _need_module("missing-fixture-cannot-establish-level-1"):
        return

    # Case A: declared required_fixtures missing before run — must NOT run and must NOT establish level 1
    assert_script = _write_script(
        "scripts/fixture_declared_fail.py",
        "import sys\nprint('FAIL expected value 42')\nsys.exit(1)\n",
    )
    missing_fixture = os.path.join(TMP, "fixtures/missing_world.json")
    outcome_declared = _level1_outcome(
        assert_script,
        check_overrides={"required_fixtures": [missing_fixture]},
    )
    res_declared = DCR.classify_pre_work(_base_contract([outcome_declared]))
    check(
        res_declared.status == DCR.STATUS_COULD_NOT_LOOK
        and res_declared.verification_level is None
        and res_declared.action == DCR.ACTION_REPAIR_OR_REFRESH
        and res_declared.outcomes[0].run_result.run_class == DCR.RUN_ENV_UNAVAILABLE
        and not res_declared.outcomes[0].run_result.establishes_level_1,
        "missing-fixture-cannot-establish-level-1: declared missing fixture blocked",
        res_declared.to_dict(),
    )

    # Case B: undeclared runtime missing fixture (FileNotFoundError, exit 1) — still must NOT establish level 1
    runtime_missing_script = _write_script(
        "scripts/fixture_runtime_missing.py",
        "open('fixtures/never_created_snapshot.json')\n",
    )
    outcome_runtime = _level1_outcome(
        runtime_missing_script,
        check_overrides={"expected_failure_pattern": None},
    )
    res_runtime = DCR.classify_pre_work(_base_contract([outcome_runtime]))
    check(
        res_runtime.status == DCR.STATUS_COULD_NOT_LOOK
        and res_runtime.verification_level is None
        and res_runtime.action == DCR.ACTION_REPAIR_OR_REFRESH
        and res_runtime.outcomes[0].run_result.run_class == DCR.RUN_ENV_UNAVAILABLE
        and not res_runtime.outcomes[0].run_result.establishes_level_1,
        "missing-fixture-cannot-establish-level-1: runtime FileNotFoundError blocked",
        res_runtime.to_dict(),
    )

    # Case C: script exits 1 printing 'missing fixture' (even without traceback) — still must NOT establish level 1
    printed_missing_script = _write_script(
        "scripts/fixture_printed_missing.py",
        "import sys\nprint('ERROR: missing fixture data/canon.json')\nsys.exit(1)\n",
    )
    outcome_printed = _level1_outcome(
        printed_missing_script,
        check_overrides={"expected_failure_pattern": None},
    )
    res_printed = DCR.classify_pre_work(_base_contract([outcome_printed]))
    check(
        res_printed.status == DCR.STATUS_COULD_NOT_LOOK
        and res_printed.verification_level is None
        and not res_printed.outcomes[0].run_result.establishes_level_1,
        "missing-fixture-cannot-establish-level-1: printed missing fixture blocked",
        res_printed.to_dict(),
    )

    # Control: when the declared fixture DOES exist and assertion fails as expected, level 1 IS established
    real_fixture = _write_script("fixtures/present_world.json", '{"ok": true}\n')
    outcome_present = _level1_outcome(
        assert_script,
        check_overrides={"required_fixtures": [real_fixture]},
    )
    res_present = DCR.classify_pre_work(_base_contract([outcome_present]))
    check(
        res_present.status == DCR.STATUS_CLASSIFIED
        and res_present.verification_level == 1,
        "missing-fixture-cannot-establish-level-1: present fixture establishes level 1",
        res_present.to_dict(),
    )


def t_invocation_and_unexpected_failure_cannot_establish_level_1():
    if not _need_module("invocation-and-unexpected-failure-cannot-establish-level-1"):
        return

    # Invocation failure (syntax error) cannot establish level 1
    bad_syntax = _write_script("scripts/l1_bad_syntax.py", "if True print('oops')\n")
    res_inv = DCR.classify_pre_work(_base_contract([_level1_outcome(bad_syntax)]))
    check(
        res_inv.status == DCR.STATUS_COULD_NOT_LOOK
        and res_inv.verification_level is None
        and res_inv.outcomes[0].run_result.run_class == DCR.RUN_INVOCATION_FAILURE,
        "invocation-and-unexpected-failure-cannot-establish-level-1: syntax error refused",
        res_inv.to_dict(),
    )

    # Wrong assertion failure (exits 1 with different message than pinned expected_failure_pattern)
    wrong_assert = _write_script(
        "scripts/l1_wrong_assert.py",
        "import sys\nprint('FAIL unrelated timeout counter mismatch')\nsys.exit(1)\n",
    )
    res_unexp = DCR.classify_pre_work(_base_contract([_level1_outcome(wrong_assert)]))
    check(
        res_unexp.status == DCR.STATUS_RECLASSIFY_OR_REPAIR
        and res_unexp.verification_level is None
        and res_unexp.outcomes[0].run_result.run_class == DCR.RUN_UNEXPECTED_ASSERTION_FAILURE
        and not res_unexp.outcomes[0].run_result.establishes_level_1,
        "invocation-and-unexpected-failure-cannot-establish-level-1: mismatched assertion refused",
        res_unexp.to_dict(),
    )


def t_could_not_look_uses_repair_path_never_auto_level_5():
    if not _need_module("could-not-look-uses-repair-path-never-auto-level-5"):
        return

    script = _write_script("scripts/cnl_repair.py", "print('ok')\n")
    outcome = _level1_outcome(
        script,
        check_overrides={
            "required_env": ["RM_UNSET_ENV_FOR_REPAIR_TEST"],
            "repair_path": "python3 src/RimMandrake/Utils/refresh.py --offline",
        },
    )
    res = DCR.classify_pre_work(_base_contract([outcome]))
    check(
        res.status == DCR.STATUS_COULD_NOT_LOOK
        and res.verification_level is None
        and res.verification_level != 5
        and res.action == DCR.ACTION_REPAIR_OR_REFRESH
        and "python3 src/RimMandrake/Utils/refresh.py --offline" in res.repair_paths,
        "could-not-look-uses-repair-path-never-auto-level-5",
        res.to_dict(),
    )


def t_missing_contract_triggers_first_read_not_recursion():
    if not _need_module("missing-contract-triggers-first-read-not-recursion"):
        return

    # Missing contract altogether
    res_none = DCR.classify_pre_work(None)
    check(
        res_none.status == DCR.STATUS_NEEDS_FIRST_READ
        and res_none.verification_level is None
        and res_none.action == DCR.ACTION_OFFER_FIRST_READ
        and bool(res_none.missing_fields),
        "missing-contract-triggers-first-read-not-recursion: None contract",
        res_none.to_dict(),
    )

    # Incomplete contract (missing outcomes and authorized_effects)
    res_partial = DCR.classify_pre_work({"contract_version": "0.2.0", "source_revision": "src-1"})
    check(
        res_partial.status == DCR.STATUS_NEEDS_FIRST_READ
        and res_partial.action == DCR.ACTION_OFFER_FIRST_READ
        and "contract_revision" in res_partial.missing_fields
        and "outcomes" in res_partial.missing_fields
        and "authorized_effects" in res_partial.missing_fields,
        "missing-contract-triggers-first-read-not-recursion: incomplete contract",
        res_partial.to_dict(),
    )

    # First-read contract with unresolved fields must NEVER recursively request another first read
    res_first_read = DCR.classify_pre_work({
        "contract_version": "0.2.0",
        "contract_revision": "fr-1",
        "source_revision": "src-1",
        "authorized_effects": [],
        "is_first_read": True,
        "acceptance_owner": "owner",
        "unresolved_fields": ["outcomes"],
        "outcomes": [],
    })
    check(
        res_first_read.action != DCR.ACTION_OFFER_FIRST_READ
        and res_first_read.action == DCR.ACTION_ROUTE_TO_ACCEPTANCE_OWNER
        and res_first_read.acceptance_owner == "owner",
        "missing-contract-triggers-first-read-not-recursion: no recursive first read",
        res_first_read.to_dict(),
    )

    # First-read contract with top-level fields present but an unresolved outcome must also never recurse
    res_first_read_outcome = DCR.classify_pre_work({
        "contract_version": "0.2.0",
        "contract_revision": "fr-2",
        "source_revision": "src-1",
        "authorized_effects": ["clone_write"],
        "is_first_read": True,
        "acceptance_owner": "owner",
        "outcomes": [{"id": "o1", "declared_level": 1}],
    })
    check(
        res_first_read_outcome.status == DCR.STATUS_UNRESOLVED_INTENT
        and res_first_read_outcome.action == DCR.ACTION_ROUTE_TO_ACCEPTANCE_OWNER
        and res_first_read_outcome.action != DCR.ACTION_OFFER_FIRST_READ
        and res_first_read_outcome.acceptance_owner == "owner",
        "missing-contract-triggers-first-read-not-recursion: unresolved outcome in first read does not recurse",
        res_first_read_outcome.to_dict(),
    )


def t_level_1_pre_work_green_checks_full_outcome():
    if not _need_module("level-1-pre-work-green-checks-full-outcome"):
        return

    green_script = _write_script("scripts/already_green.py", "print('PASS already fixed')\n")
    red_script = _write_script("scripts/still_red.py", "import sys\nprint('FAIL expected value 42')\nsys.exit(1)\n")

    # Full outcome already holds on current revision -> hand to closure, start no builder
    res_holds = DCR.classify_pre_work(_base_contract([_level1_outcome(green_script)]))
    check(
        res_holds.status == DCR.STATUS_ALREADY_HOLDS
        and res_holds.action == DCR.ACTION_HAND_TO_CLOSURE,
        "level-1-pre-work-green-checks-full-outcome: all outcomes green -> closure",
        res_holds.to_dict(),
    )

    # One level-1 check green, but second outcome still fails -> reclassify/repair, do NOT infer completion
    res_partial = DCR.classify_pre_work(_base_contract([
        _level1_outcome(green_script, id="o1"),
        _level1_outcome(red_script, id="o2"),
    ]))
    check(
        res_partial.status == DCR.STATUS_RECLASSIFY_OR_REPAIR
        and res_partial.action == DCR.ACTION_RECLASSIFY_OR_REPAIR,
        "level-1-pre-work-green-checks-full-outcome: partial green -> reclassify/repair",
        res_partial.to_dict(),
    )

    # Level-1 check green, but uncovered significant consequence remains -> reclassify/repair, NOT closure
    res_uncovered = DCR.classify_pre_work(_base_contract(
        [_level1_outcome(green_script)],
        uncovered_consequences=[{"consequence": "visual alignment in game", "acceptance_owner": "owner"}],
    ))
    check(
        res_uncovered.status == DCR.STATUS_RECLASSIFY_OR_REPAIR
        and res_uncovered.action == DCR.ACTION_RECLASSIFY_OR_REPAIR,
        "level-1-pre-work-green-checks-full-outcome: green with uncovered consequence -> reclassify/repair",
        res_uncovered.to_dict(),
    )

    # Level-1 check green, but required human acceptance still required -> NOT closure
    res_human = DCR.classify_pre_work(_base_contract(
        [_level1_outcome(green_script)],
        required_human_acceptance={"owner": "owner", "satisfied": False},
    ))
    check(
        res_human.status == DCR.STATUS_RECLASSIFY_OR_REPAIR
        and res_human.action == DCR.ACTION_RECLASSIFY_OR_REPAIR,
        "level-1-pre-work-green-checks-full-outcome: green with pending human acceptance -> reclassify/repair",
        res_human.to_dict(),
    )


def t_all_five_verification_levels_require_machine_reading():
    if not _need_module("all-five-verification-levels-require-machine-reading"):
        return

    fail_script = _write_script("scripts/lvl_fail.py", "import sys\nprint('FAIL expected value 42')\nsys.exit(1)\n")
    pass_script = _write_script("scripts/lvl_pass.py", "print('PASS schema ok')\n")

    # Level 1
    r1 = DCR.classify_pre_work(_base_contract([_level1_outcome(fail_script)]))
    check(r1.status == DCR.STATUS_CLASSIFIED and r1.verification_level == 1,
          "all-five-verification-levels: level 1 established", r1.to_dict())

    # Level 2: green establishes level 2; failing baseline refuses level 2
    o2_ok = {
        "id": "o2", "declared_level": 2, "declared_evidence_kind": "constraining_check",
        "check": {"command": [sys.executable, pass_script], "cwd": TMP, "check_revision": "c2", "source_revision": "src-abc123"},
    }
    r2_ok = DCR.classify_pre_work(_base_contract([o2_ok]))
    check(r2_ok.status == DCR.STATUS_CLASSIFIED and r2_ok.verification_level == 2,
          "all-five-verification-levels: level 2 green established", r2_ok.to_dict())

    o2_bad = {
        "id": "o2b", "declared_level": 2, "declared_evidence_kind": "constraining_check",
        "check": {"command": [sys.executable, fail_script], "cwd": TMP, "check_revision": "c2", "source_revision": "src-abc123"},
    }
    r2_bad = DCR.classify_pre_work(_base_contract([o2_bad]))
    check(r2_bad.status != DCR.STATUS_CLASSIFIED and r2_bad.verification_level is None,
          "all-five-verification-levels: level 2 failing baseline refused", r2_bad.to_dict())

    # Level 3: exact matching calibration establishes level 3; mismatched effort or expired or non-independent refused
    judge_cfg = {
        "family": "code_review", "rubric_revision": "rub-3", "reference_revision": "ref-7",
        "model": "gemini-4-neon", "effort": "high", "harness": "agy", "independent": True,
    }
    cal_ok = {
        "family": "code_review", "rubric_revision": "rub-3", "reference_revision": "ref-7",
        "model": "gemini-4-neon", "effort": "high", "harness": "agy",
        "status": "calibrated", "expired": False,
    }
    r3_ok = DCR.classify_pre_work(_base_contract([{
        "id": "o3", "declared_level": 3, "declared_evidence_kind": "calibrated_judge",
        "judge": judge_cfg, "calibration": cal_ok,
    }]))
    check(r3_ok.status == DCR.STATUS_CLASSIFIED and r3_ok.verification_level == 3,
          "all-five-verification-levels: level 3 exact calibration established", r3_ok.to_dict())

    cal_wrong_effort = dict(cal_ok, effort="medium")
    r3_bad_effort = DCR.classify_pre_work(_base_contract([{
        "id": "o3b", "declared_level": 3, "declared_evidence_kind": "calibrated_judge",
        "judge": judge_cfg, "calibration": cal_wrong_effort,
    }]))
    check(
        r3_bad_effort.status == DCR.STATUS_CALIBRATION_REQUIRED
        and r3_bad_effort.verification_level is None,
        "all-five-verification-levels: level 3 effort mismatch refused",
        r3_bad_effort.to_dict(),
    )

    r3_non_indep = DCR.classify_pre_work(_base_contract([{
        "id": "o3c", "declared_level": 3, "declared_evidence_kind": "calibrated_judge",
        "judge": dict(judge_cfg, independent=False), "calibration": cal_ok,
    }]))
    check(
        r3_non_indep.status != DCR.STATUS_CLASSIFIED and r3_non_indep.verification_level is None,
        "all-five-verification-levels: level 3 non-independent judge refused",
        r3_non_indep.to_dict(),
    )

    # Level 4: independent reader with explicit rubric & inspectable artifact
    r4_ok = DCR.classify_pre_work(_base_contract([{
        "id": "o4", "declared_level": 4, "declared_evidence_kind": "independent_reader",
        "reader": {"independent": True, "rubric_revision": "rub-1", "can_inspect_artifact": True, "verdict_schema": "pass_fail_v1"},
    }]))
    check(r4_ok.status == DCR.STATUS_CLASSIFIED and r4_ok.verification_level == 4,
          "all-five-verification-levels: level 4 reader established", r4_ok.to_dict())

    r4_unreadable = DCR.classify_pre_work(_base_contract([{
        "id": "o4b", "declared_level": 4, "declared_evidence_kind": "independent_reader",
        "reader": {"independent": True, "rubric_revision": "rub-1", "can_inspect_artifact": False, "verdict_schema": "pass_fail_v1"},
    }]))
    check(r4_unreadable.status == DCR.STATUS_COULD_NOT_LOOK and r4_unreadable.verification_level is None,
          "all-five-verification-levels: level 4 unreadable artifact is COULD_NOT_LOOK", r4_unreadable.to_dict())

    r4_no_rubric = DCR.classify_pre_work(_base_contract([{
        "id": "o4c", "declared_level": 4, "declared_evidence_kind": "independent_reader",
        "reader": {"independent": True, "rubric_revision": "", "can_inspect_artifact": True, "verdict_schema": "pass_fail_v1"},
    }]))
    check(r4_no_rubric.status != DCR.STATUS_CLASSIFIED and r4_no_rubric.verification_level is None,
          "all-five-verification-levels: level 4 missing rubric refused", r4_no_rubric.to_dict())

    # Level 5: acceptance_owner or missing_evidence_reason required
    r5_ok = DCR.classify_pre_work(_base_contract([{
        "id": "o5", "declared_level": 5, "declared_evidence_kind": "person_or_insufficient",
        "acceptance_owner": "owner",
    }]))
    check(r5_ok.status == DCR.STATUS_CLASSIFIED and r5_ok.verification_level == 5,
          "all-five-verification-levels: level 5 acceptance owner established", r5_ok.to_dict())

    r5_empty = DCR.classify_pre_work(_base_contract([{
        "id": "o5b", "declared_level": 5, "declared_evidence_kind": "person_or_insufficient",
    }]))
    check(r5_empty.status != DCR.STATUS_CLASSIFIED and r5_empty.verification_level is None,
          "all-five-verification-levels: level 5 without owner or reason refused", r5_empty.to_dict())


def t_multi_outcome_and_uncovered_consequence_floor():
    if not _need_module("multi-outcome-and-uncovered-consequence-floor"):
        return

    fail_script = _write_script("scripts/multi_fail.py", "import sys\nprint('FAIL expected value 42')\nsys.exit(1)\n")
    l1 = _level1_outcome(fail_script, id="strong-l1")
    l4 = {
        "id": "weak-l4", "declared_level": 4, "declared_evidence_kind": "independent_reader",
        "reader": {"independent": True, "rubric_revision": "r1", "can_inspect_artifact": True, "verdict_schema": "v1"},
    }

    # Level 1 + Level 4 -> floor is 4 (strong does NOT cancel weak)
    res_1_4 = DCR.classify_pre_work(_base_contract([l1, l4]))
    check(
        res_1_4.status == DCR.STATUS_CLASSIFIED and res_1_4.verification_level == 4,
        "multi-outcome-and-uncovered-consequence-floor: L1 + L4 -> 4",
        res_1_4.to_dict(),
    )

    # Level 1 + uncovered significant consequence -> floor is 5
    res_uncov = DCR.classify_pre_work(_base_contract(
        [l1],
        uncovered_consequences=[{"consequence": "save migration safety", "missing_evidence_reason": "no migration test yet"}],
    ))
    check(
        res_uncov.status == DCR.STATUS_CLASSIFIED and res_uncov.verification_level == 5,
        "multi-outcome-and-uncovered-consequence-floor: L1 + uncovered consequence -> 5",
        res_uncov.to_dict(),
    )

    # Level 1 + COULD_NOT_LOOK on second outcome -> COULD_NOT_LOOK, NOT level 1
    l1_broken = _level1_outcome(
        fail_script,
        id="broken-l1",
        check_overrides={"required_fixtures": [os.path.join(TMP, "fixtures/missing_second.json")]},
    )
    res_mixed = DCR.classify_pre_work(_base_contract([l1, l1_broken]))
    check(
        res_mixed.status == DCR.STATUS_COULD_NOT_LOOK
        and res_mixed.verification_level is None
        and res_mixed.action == DCR.ACTION_REPAIR_OR_REFRESH,
        "multi-outcome-and-uncovered-consequence-floor: L1 + COULD_NOT_LOOK -> COULD_NOT_LOOK",
        res_mixed.to_dict(),
    )


def t_revision_mismatch_prevents_classification():
    if not _need_module("revision-mismatch-prevents-classification"):
        return

    fail_script = _write_script("scripts/rev_fail.py", "import sys\nprint('FAIL expected value 42')\nsys.exit(1)\n")
    pass_script = _write_script("scripts/rev_pass.py", "print('PASS ok')\n")
    contract = _base_contract([_level1_outcome(fail_script)])

    # Pre-work reading from wrong source revision -> rejected
    stale_run = DCR.run_check({
        "command": [sys.executable, fail_script],
        "cwd": TMP,
        "expected_failure_pattern": "expected value 42",
        "check_revision": "chk-rev-1",
        "source_revision": "src-OLD-STALE",
    })
    res_pre = DCR.classify_pre_work(contract, pre_runs={"outcome-1": stale_run})
    check(
        res_pre.status == DCR.STATUS_REVISION_MISMATCH and res_pre.verification_level is None,
        "revision-mismatch-prevents-classification: pre-work source_revision mismatch rejected",
        res_pre.to_dict(),
    )

    # Post-work reading from wrong check_revision (without validated check change) -> rejected
    wrong_chk_run = DCR.run_check({
        "command": [sys.executable, pass_script],
        "cwd": TMP,
        "check_revision": "chk-rev-WRONG",
        "source_revision": "src-abc123",
    })
    verdict = DCR.evaluate_post_work(contract, post_runs={"outcome-1": wrong_chk_run})
    check(
        not verdict.established_success
        and verdict.status in (DCR.POST_REVISION_MISMATCH, DCR.POST_CHECK_REPAIR_UNVALIDATED),
        "revision-mismatch-prevents-classification: post-work check_revision mismatch rejected",
        verdict.to_dict(),
    )


def t_post_work_check_removal_or_weakening_cannot_establish_success():
    if not _need_module("post-work-check-removal-or-weakening-cannot-establish-success"):
        return

    pass_script = _write_script("scripts/post_pass.py", "print('PASS ok')\n")
    contract = _base_contract([_level1_outcome(pass_script)])
    green_run = DCR.run_check({
        "command": [sys.executable, pass_script],
        "cwd": TMP,
        "check_revision": "chk-rev-1",
        "source_revision": "src-abc123",
    })

    # 1. Removed check -> cannot establish success
    v_removed = DCR.evaluate_post_work(
        contract,
        post_runs={},
        check_changes={"outcome-1": {"removed": True}},
    )
    check(
        not v_removed.established_success and v_removed.status == DCR.POST_CHECK_REMOVED,
        "post-work-check-removal-or-weakening: removed check refused",
        v_removed.to_dict(),
    )

    # 2. Weakened check (explicit flag or vacuous replacement command) -> cannot establish success
    v_weak = DCR.evaluate_post_work(
        contract,
        post_runs={"outcome-1": green_run},
        check_changes={"outcome-1": {"weakened": True, "check_revision": "chk-rev-2", "check_change_validated": True}},
    )
    check(
        not v_weak.established_success and v_weak.status == DCR.POST_CHECK_WEAKENED,
        "post-work-check-removal-or-weakening: weakened check refused even if marked validated",
        v_weak.to_dict(),
    )

    v_vacuous = DCR.evaluate_post_work(
        contract,
        post_runs={"outcome-1": green_run},
        check_changes={"outcome-1": {"new_command": "exit 0", "check_revision": "chk-rev-2"}},
    )
    check(
        not v_vacuous.established_success and v_vacuous.status == DCR.POST_CHECK_WEAKENED,
        "post-work-check-removal-or-weakening: vacuous replacement command refused",
        v_vacuous.to_dict(),
    )

    # 3. Unvalidated check repair (new check_revision without check_change_validated) -> refused
    green_rev2 = DCR.run_check({
        "command": [sys.executable, pass_script],
        "cwd": TMP,
        "check_revision": "chk-rev-2",
        "source_revision": "src-abc123",
    })
    v_unval = DCR.evaluate_post_work(
        contract,
        post_runs={"outcome-1": green_rev2},
        check_changes={"outcome-1": {"check_revision": "chk-rev-2", "check_change_validated": False}},
    )
    check(
        not v_unval.established_success and v_unval.status == DCR.POST_CHECK_REPAIR_UNVALIDATED,
        "post-work-check-removal-or-weakening: unvalidated repair refused",
        v_unval.to_dict(),
    )

    # 4. Validated check repair (not weakened/removed, validator_evidence present, runs green) -> succeeds
    v_val = DCR.evaluate_post_work(
        contract,
        post_runs={"outcome-1": green_rev2},
        check_changes={
            "outcome-1": {
                "check_revision": "chk-rev-2",
                "check_change_validated": True,
                "validator_evidence": "red on planted fault, green on build",
            },
        },
    )
    check(
        v_val.established_success and v_val.status == DCR.POST_SUCCESS,
        "post-work-check-removal-or-weakening: validated repair succeeds",
        v_val.to_dict(),
    )


def t_post_work_distinguishes_work_failure_could_not_look_and_pending_acceptance():
    if not _need_module("post-work-distinguishes-work-failure-could-not-look-and-pending-acceptance"):
        return

    fail_script = _write_script("scripts/pw_fail.py", "import sys\nprint('FAIL expected value 42')\nsys.exit(1)\n")
    pass_script = _write_script("scripts/pw_pass.py", "print('PASS ok')\n")
    contract = _base_contract([_level1_outcome(pass_script)])

    # Work failure (assertion failure)
    r_fail = DCR.run_check({
        "command": [sys.executable, fail_script], "cwd": TMP,
        "check_revision": "chk-rev-1", "source_revision": "src-abc123",
    })
    v_fail = DCR.evaluate_post_work(contract, post_runs={"outcome-1": r_fail})
    check(
        v_fail.status == DCR.POST_WORK_FAILURE and v_fail.is_work_failure and not v_fail.established_success,
        "post-work-distinguishes: work failure",
        v_fail.to_dict(),
    )

    # COULD_NOT_LOOK (env unavailable) -> NOT a work failure!
    r_cnl = DCR.run_check({
        "command": [sys.executable, pass_script], "cwd": TMP,
        "required_env": ["RM_MISSING_POST_ENV_999"],
        "check_revision": "chk-rev-1", "source_revision": "src-abc123",
    })
    v_cnl = DCR.evaluate_post_work(contract, post_runs={"outcome-1": r_cnl})
    check(
        v_cnl.status == DCR.POST_COULD_NOT_LOOK and not v_cnl.is_work_failure and not v_cnl.established_success,
        "post-work-distinguishes: could not look is not work failure",
        v_cnl.to_dict(),
    )

    # Pending required independent reader -> ACCEPTANCE_PENDING
    contract_with_reader = _base_contract(
        [_level1_outcome(pass_script)],
        required_reader={"role": "fresh_reader", "satisfied": False},
    )
    r_pass = DCR.run_check({
        "command": [sys.executable, pass_script], "cwd": TMP,
        "check_revision": "chk-rev-1", "source_revision": "src-abc123",
    })
    v_pend = DCR.evaluate_post_work(contract_with_reader, post_runs={"outcome-1": r_pass})
    check(
        v_pend.status == DCR.POST_ACCEPTANCE_PENDING and not v_pend.established_success and not v_pend.is_work_failure,
        "post-work-distinguishes: pending reader holds success",
        v_pend.to_dict(),
    )

    # Satisfied reader + green check -> SUCCESS
    v_done = DCR.evaluate_post_work(
        contract_with_reader,
        post_runs={"outcome-1": r_pass},
        acceptance_records={"required_reader": {"satisfied": True, "verdict": "pass"}},
    )
    check(
        v_done.status == DCR.POST_SUCCESS and v_done.established_success and not v_done.is_work_failure,
        "post-work-distinguishes: satisfied reader + green check -> SUCCESS",
        v_done.to_dict(),
    )


def t_unknown_optional_readings_stay_explicit():
    if not _need_module("unknown-optional-readings-stay-explicit"):
        return

    fail_script = _write_script("scripts/opt_fail.py", "import sys\nprint('FAIL expected value 42')\nsys.exit(1)\n")
    # Contract omitting optional reference_revision and repair_path
    contract_dict = _base_contract([{
        "id": "o1",
        "declared_level": 1,
        "declared_evidence_kind": "reproducible_failing_check",
        "check": {
            "command": [sys.executable, fail_script],
            "cwd": TMP,
            "check_revision": "chk-1",
            "source_revision": "src-abc123",
            "expected_failure_pattern": "expected value 42",
        },
    }])
    res_dict = DCR.classify_pre_work(contract_dict)
    check(
        res_dict.reference_revision == DCR.UNKNOWN
        and res_dict.outcomes[0].run_result.repair_path == DCR.UNKNOWN
        and res_dict.verification_level == 1,
        "unknown-optional-readings-stay-explicit: omitted optional fields stay UNKNOWN",
        res_dict.to_dict(),
    )

    # Equivalent attribute-based contract objects (duck-typed for slice 1 integration) produce identical classification
    check_obj = types.SimpleNamespace(
        command=[sys.executable, fail_script],
        cwd=TMP,
        check_revision="chk-1",
        source_revision="src-abc123",
        expected_failure_pattern="expected value 42",
    )
    outcome_obj = types.SimpleNamespace(
        id="o1",
        declared_level=1,
        declared_evidence_kind="reproducible_failing_check",
        check=check_obj,
    )
    contract_obj = types.SimpleNamespace(
        contract_version="0.2.0",
        contract_revision="c-rev-1",
        source_revision="src-abc123",
        authorized_effects=["clone_write"],
        outcomes=[outcome_obj],
    )
    res_obj = DCR.classify_pre_work(contract_obj)
    check(
        res_obj.status == res_dict.status
        and res_obj.verification_level == res_dict.verification_level
        and res_obj.reference_revision == DCR.UNKNOWN
        and res_obj.action == res_dict.action,
        "unknown-optional-readings-stay-explicit: dict and object contracts match",
        (res_dict.to_dict(), res_obj.to_dict()),
    )


def main():
    t_distinguish_four_run_outcomes()
    t_missing_fixture_cannot_establish_level_1()
    t_invocation_and_unexpected_failure_cannot_establish_level_1()
    t_could_not_look_uses_repair_path_never_auto_level_5()
    t_missing_contract_triggers_first_read_not_recursion()
    t_level_1_pre_work_green_checks_full_outcome()
    t_all_five_verification_levels_require_machine_reading()
    t_multi_outcome_and_uncovered_consequence_floor()
    t_revision_mismatch_prevents_classification()
    t_post_work_check_removal_or_weakening_cannot_establish_success()
    t_post_work_distinguishes_work_failure_could_not_look_and_pending_acceptance()
    t_unknown_optional_readings_stay_explicit()
    if FAILS:
        print("\n%d FAILED: %s" % (len(FAILS), ", ".join(FAILS)))
        sys.exit(1)
    print("\nALL PASS")


if __name__ == "__main__":
    main()
