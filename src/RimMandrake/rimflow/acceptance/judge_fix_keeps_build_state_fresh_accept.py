#!/usr/bin/env python3
"""Acceptance test for RIMMANDRAKE_FIX_JUDGE_FIX_LEAVES_BUILD_STATE_STALE_REPAIR_RUN_EACH_TIME.

A judge's mod fix inside a judge loop must not leave build_state.md stale and trigger an Opus repair run:
1. judge_beside.py's fixer instruction tells the fixer to update build_state.md in the same commit when changing code,
   and its check refuses a code-changing mod fix that leaves build_state.md untouched (while allowing test-only fixes).
2. mod_built.py counts a new blind judge's sealed PASS validation of judge-loop fix commit(s) as the independent read
   of the change, while a code change outside a judge loop (or with an invalid/void/refused/same-judge verdict) still
   reads NOT BUILT.
"""
import contextlib
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
RIMFLOW = os.path.dirname(HERE)
if RIMFLOW not in sys.path:
    sys.path.insert(0, RIMFLOW)

os.environ.setdefault("RM_UNDER_SELFTEST", "1")
_TMP = tempfile.mkdtemp(prefix="accept_judge_fix_build_state_")
os.environ["RM_CONTROL_DB"] = os.path.join(_TMP, "control.sqlite")
os.environ["RM_DISPATCHER_STATE"] = os.path.join(_TMP, "dispatcher_state")
os.environ["RM_MATURATION_DISPATCH_DIR"] = os.path.join(_TMP, "maturation_dispatch")
os.environ["RM_CARDS_LOOK_STORE"] = os.path.join(_TMP, "looks")
os.environ["RM_REFUSAL_DIR"] = os.path.join(_TMP, "refusals")
os.environ["RM_OPS_WATCH_DIR"] = os.path.join(_TMP, "ops")
os.environ["RM_STAGE_LAND"] = "0"
for _k in ("RM_MODLEDGER_WRITER", "RM_MODLEDGER_TOKEN", "RM_ROLE_UNIT"):
    os.environ.pop(_k, None)

import control as _CONTROL          # noqa: E402
_CONTROL.init(os.environ["RM_CONTROL_DB"])
import detached_helper as DH        # noqa: E402
import judge_beside as JB           # noqa: E402
import mod_built as MB              # noqa: E402
import refusal_contract as RCON     # noqa: E402

MOD = "FixMod"
SRC = "src/RimMandrake/FixMod"
CON = "design/concepts/FixMod"
PAGE = CON + "/version/build_state.md"
VERDICTS = CON + "/" + JB.SEALED_REL
CSPROJ = '<Project Sdk="Microsoft.NET.Sdk"></Project>\n'
FIRE_V1 = "class RM_Fire { int Power() => 1; void TickFire() {} }\n"
FIRE_V2 = "class RM_Fire { int Power() => 2; void TickFire() {} }\n"
FIRE_V3 = "class RM_Fire { int Power() => 3; void TickFire() {} }\n"
DLL_V1 = b"MZ fixture dll v1"
DLL_V2 = b"MZ fixture dll v2"
DLL_V3 = b"MZ fixture dll v3"


def _sha(b):
    return hashlib.sha256(b).hexdigest()


def _stamp(fire_cs, dll):
    return "# project: RimMandrake/FixMod/Source/FixMod.csproj\n# dll: %s\n%s Game/Fire.cs\n" % (
        _sha(dll), _sha(fire_cs.encode()))


def _page(note=""):
    lines = [
        "# FixMod 0.1.0: build state",
        "",
        "| row id | source | effect | state | where |",
        "|---|---|---|---|---|",
        "| bar_fire | bar Fire spreads | fire spreads | built | Game/Fire.cs:TickFire,Power |",
    ]
    if note:
        lines.append("")
        lines.append(note)
    return "\n".join(lines) + "\n"


def _git(root, *args):
    p = subprocess.run(["git", "-C", root] + list(args), capture_output=True, text=True, timeout=60)
    if p.returncode != 0:
        raise RuntimeError("git %s: %s" % (" ".join(args), p.stderr))
    return p.stdout.strip()


def _put(root, files):
    for rel, data in files.items():
        p = os.path.join(root, rel)
        if data is None:
            if os.path.exists(p):
                os.remove(p)
            continue
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as fh:
            fh.write(data if isinstance(data, bytes) else data.encode())


def _commit(root, files, msg):
    _put(root, files)
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "--allow-empty", "-m", msg)
    return _git(root, "rev-parse", "HEAD")


def _make_built_repo(name):
    root = os.path.join(_TMP, name)
    os.makedirs(root)
    _git(root, "init", "-q", "-b", "main")
    _git(root, "config", "user.email", "accept@example.invalid")
    _git(root, "config", "user.name", "accept")
    base = {
        SRC + "/About/About.xml": "<ModMetaData><packageId>mandrake.rm.fixmod</packageId></ModMetaData>\n",
        SRC + "/Source/FixMod.csproj": CSPROJ,
        SRC + "/Source/Game/Fire.cs": FIRE_V1,
        SRC + "/Assemblies/FixMod.dll": DLL_V1,
        SRC + "/Assemblies/FixMod.dll.srchash": _stamp(FIRE_V1, DLL_V1),
        SRC + "/Defs/Things.xml": "<Defs><ThingDef><defName>RM_FixThing</defName></ThingDef></Defs>\n",
        SRC + "/validation.py": "def sc_fire():\n    pass\n",
        CON + "/version/VERSION.json": json.dumps({"version": "0.1.0"}),
        CON + "/version/stage_record.json": json.dumps({
            "version": "0.1.0", "stage": "blind_challenge", "cycles": {"total": 1, "visit": 1}, "moves": [],
        }),
        CON + "/version/locked_bars.json": json.dumps({"mod": MOD, "version": "0.1.0", "ids": ["fire"]}),
        CON + "/version/test_table.json": json.dumps({
            "mod": MOD, "version": "0.1.0",
            "bars": [{"id": "fire", "name": "Fire spreads", "text": "fire spreads cleanly",
                      "proves_at": "4-5", "decides": ["T_FIRE"]}],
            "tests": {"T_FIRE": {"id": "T_FIRE", "bar": "fire", "kind": "offline", "stage": "4-5",
                                 "command": "pytest", "file": SRC + "/validation.py",
                                 "reads": [SRC + "/Source/Game/Fire.cs"]}},
        }),
    }
    _commit(root, base, "mod code")
    built = _commit(root, {PAGE: _page()}, "initial census")
    _git(root, "update-ref", "refs/remotes/origin/main", built)
    return root, built


def _sealed(rec):
    out = dict(rec)
    out["sealed"] = True
    out["sealed_at"] = "2026-12-07T02:00:00Z"
    out["writer"] = out.get("writer") or ("JUDGE." + out["look_id"])
    out["seal_sha256"] = JB._seal_digest(out)
    return out


def _jsonl(*objs):
    return "".join(json.dumps(o, sort_keys=True) + "\n" for o in objs)


def _code_update(fire_cs, dll):
    return {
        SRC + "/Source/Game/Fire.cs": fire_cs,
        SRC + "/Assemblies/FixMod.dll": dll,
        SRC + "/Assemblies/FixMod.dll.srchash": _stamp(fire_cs, dll),
    }


def test_mod_built_counts_sealed_judge_validation():
    failures = []

    def check(label, cond, detail=""):
        if not cond:
            failures.append("FAIL %s  got: %s" % (label, detail))
        else:
            print("PASS", label)

    root, built = _make_built_repo("mb_sealed")
    r0 = MB.read(root, MOD, built)
    check("baseline built mod reads BUILT", r0["state"] == MB.BUILT, r0)

    # 1. Judge-loop fix commit changes code without updating build_state.md; unvalidated -> NOT BUILT
    fix_sha = _commit(root, _code_update(FIRE_V2, DLL_V2), "judge-loop fix without build_state")
    r_unval = MB.read(root, MOD, fix_sha)
    check("unvalidated code fix reads NOT BUILT", r_unval["state"] == MB.NOT_BUILT, r_unval)

    # 2. New blind judge seals PASS on fix_sha, with judge_loop repair record -> BUILT with no repair run
    refuse_look = _sealed({
        "look_id": "LOOK-FixMod-blind_round-1-aaa111", "mod": MOD, "kind": "blind_round",
        "verdict": "REFUSE", "commit": built, "void": False, "scope": ["fire"],
    })
    pass_look = _sealed({
        "look_id": "LOOK-FixMod-blind_round-1-bbb222", "mod": MOD, "kind": "blind_round",
        "verdict": "PASS", "commit": fix_sha, "void": False, "scope": ["fire"],
    })
    loop_rec = {
        "kind": "judge_loop", "look_kind": "blind_round", "mod": MOD, "commit": fix_sha,
        "cause": "validated", "looks": [refuse_look["look_id"], pass_look["look_id"]],
        "repairs": [{"kind": "mod_fault", "commit": fix_sha, "baseline": built, "look_id": refuse_look["look_id"]}],
    }
    validated_sha = _commit(root, {VERDICTS: _jsonl(refuse_look, pass_look, loop_rec)}, "publish sealed validation")
    r_val = MB.read(root, MOD, validated_sha)
    check("judge-loop fix with new blind judge sealed PASS reads BUILT",
          r_val["state"] == MB.BUILT, (r_val["state"], r_val["faults"]))

    # 3. Code change OUTSIDE a judge loop after validated_sha -> NOT BUILT
    outside_after = _commit(root, _code_update(FIRE_V3, DLL_V3), "builder change outside judge loop")
    r_out_after = MB.read(root, MOD, outside_after)
    check("code change outside judge loop after validated fix reads NOT BUILT",
          r_out_after["state"] == MB.NOT_BUILT, (r_out_after["state"], r_out_after["faults"]))

    # 4. Code change outside a judge loop straight from built -> NOT BUILT
    _git(root, "checkout", "-q", "--detach", built)
    outside_sha = _commit(root, _code_update(FIRE_V2, DLL_V2), "code change outside judge loop")
    r_out = MB.read(root, MOD, outside_sha)
    check("code change outside judge loop reads NOT BUILT", r_out["state"] == MB.NOT_BUILT, r_out)

    # 5. Tampered seal, void PASS, REFUSE only, or same look_id as refusing judge -> NOT BUILT
    _git(root, "checkout", "-q", "--detach", fix_sha)
    bad_seal = dict(pass_look, seal_sha256="0" * 64)
    c_tampered = _commit(root, {VERDICTS: _jsonl(refuse_look, bad_seal, loop_rec)}, "tampered seal")
    check("tampered seal reads NOT BUILT", MB.read(root, MOD, c_tampered)["state"] == MB.NOT_BUILT)

    _git(root, "checkout", "-q", "--detach", fix_sha)
    void_pass = _sealed(dict(pass_look, void=True))
    c_void = _commit(root, {VERDICTS: _jsonl(refuse_look, void_pass, loop_rec)}, "void pass")
    check("void PASS reads NOT BUILT", MB.read(root, MOD, c_void)["state"] == MB.NOT_BUILT)

    _git(root, "checkout", "-q", "--detach", fix_sha)
    same_judge_pass = _sealed(dict(pass_look, look_id=refuse_look["look_id"], writer="JUDGE." + refuse_look["look_id"]))
    c_same = _commit(root, {VERDICTS: _jsonl(refuse_look, same_judge_pass, loop_rec)}, "same judge look_id")
    check("PASS with same look_id as refusing judge reads NOT BUILT",
          MB.read(root, MOD, c_same)["state"] == MB.NOT_BUILT)

    # 6. Code change outside a judge loop BEFORE a judge-loop fix (not in repairs) -> NOT BUILT
    _git(root, "checkout", "-q", "--detach", built)
    sneak_sha = _commit(root, _code_update(FIRE_V2, DLL_V2), "unrecorded change before judge fix")
    fix2_sha = _commit(root, _code_update(FIRE_V3, DLL_V3), "judge fix on top of unrecorded change")
    pass2 = _sealed({
        "look_id": "LOOK-FixMod-blind_round-1-ccc333", "mod": MOD, "kind": "blind_round",
        "verdict": "PASS", "commit": fix2_sha, "void": False, "scope": ["fire"],
    })
    loop2 = {
        "kind": "judge_loop", "look_kind": "blind_round", "mod": MOD, "commit": fix2_sha,
        "cause": "validated", "looks": [refuse_look["look_id"], pass2["look_id"]],
        "repairs": [{"kind": "mod_fault", "commit": fix2_sha, "baseline": sneak_sha, "look_id": refuse_look["look_id"]}],
    }
    c_mixed = _commit(root, {VERDICTS: _jsonl(refuse_look, pass2, loop2)}, "validated only second commit")
    check("unrecorded code commit before judge-loop fix still reads NOT BUILT",
          MB.read(root, MOD, c_mixed)["state"] == MB.NOT_BUILT)

    return failures


def _run_loop_case(name, *, update_page=True, test_only=False):
    root, built = _make_built_repo(name)
    transcripts = Path(tempfile.mkdtemp(dir=_TMP))
    store = os.path.join(str(transcripts), "judge-store")
    prepared, fixer_prompts, fixed_commits = [], [], []
    current_sha = built

    def model(argv, *, cwd, env, input=None, **_):
        nonlocal current_sha
        answer = "READY"
        resume = argv[argv.index("--resume") + 1] if "--resume" in argv else None
        sid = argv[argv.index("--session-id") + 1] if "--session-id" in argv else resume
        if "--tools" in argv and argv[argv.index("--tools") + 1] == "Read":
            prepared.append(sid)
        elif "--add-dir" in argv:
            fixer_prompts.append(input or "")
            clone = argv[argv.index("--add-dir") + 1]
            check_file = SRC + "/Source/SelfTest/FireTests.cs"
            changes = {
                SRC + "/Source/SelfTest/FixMod.SelfTest.csproj": CSPROJ,
                check_file: "// regression test\nclass FireTests {}\n",
            }
            if not test_only:
                changes.update(_code_update(FIRE_V2, DLL_V2))
                if update_page:
                    changes[PAGE] = _page("Updated bar_fire for Power() => 2.")
            current_sha = _commit(clone, changes, "judge fixer commit")
            _git(clone, "update-ref", "refs/remotes/origin/main", current_sha)
            fixed_commits.append(current_sha)
            answer = {
                "commit": current_sha, "published_from": clone,
                "red_on_judged": True, "green_on_fix": True,
                "test_id": check_file, "test_command": "pytest", "red_rc": 1, "green_rc": 0,
            }
        elif (input or "").startswith("Judge packet\n"):
            packet_text = input.split("\n", 1)[1]
            packet, _ = json.JSONDecoder().raw_decode(packet_text)
            if not fixed_commits:
                answer = {
                    "verdict": "REFUSE",
                    "passed": [],
                    "refusals": [{
                        "clause": "fire",
                        "criterion_hash": packet["criterion_hashes"]["fire"],
                        "evidence": packet["files"],
                        "observed": "class RM_Fire method Power returns wrong value 1 instead of 2 during TickFire",
                        "would_pass": "class RM_Fire method Power returns expected value 2 during TickFire",
                        "smallest_fix": {"what": "return 2 from RM_Fire Power method", "attainable": "yes", "cost": "edit"},
                        "criterion_verdict": "sound",
                        "criterion_why": "The bar states a clear observable behaviour that can be checked.",
                        "key": {"line_item": "fire", "target_id": "power", "fault_class": "wrong value"},
                    }],
                }
            else:
                answer = {"verdict": "PASS", "blind_receipt": {
                    "reruns": [{"test": "T_FIRE", "command": "pytest", "rc": 0, "result": "PASS"}],
                    "faults": [], "tests_edited": [],
                    "planted_results": [{"id": "p1", "caught": True, "tree_clean_after": True}],
                }}
        elif "Run the independent lane-1" in (input or ""):
            answer = {"lane1_rows": [{"id": "probe", "bars": ["fire"], "verdict": "PASS",
                                      "kind": "check", "cases": 1, "detail": "ok"}]}
        else:
            raise AssertionError("unexpected runner call: %r" % (argv,))
        (transcripts / (sid + ".jsonl")).write_text("{}\n")
        resp = {
            "session_id": sid,
            "result": answer if isinstance(answer, str) else json.dumps(answer),
            "usage": {"input_tokens": 100, "output_tokens": 10,
                      "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0},
            "modelUsage": {"claude-opus-4-7": {}},
        }
        return subprocess.CompletedProcess(argv, 0, json.dumps(resp), "")

    def fake_publish(clone, paths):
        _git(clone, "add", *paths)
        _git(clone, "commit", "-q", "-m", "publish verdicts")
        tip = _git(clone, "rev-parse", "HEAD")
        _git(clone, "update-ref", "refs/remotes/origin/main", tip)

    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), \
         patch.object(DH, "find_transcript", side_effect=lambda sid: str(transcripts / (sid + ".jsonl"))), \
         patch.object(DH, "carry_session", return_value="fixture transcript"), \
         patch.object(RCON, "status", return_value="CALIBRATED"), \
         patch.object(_CONTROL, "blocked", return_value=None), \
         patch.dict(os.environ, {"RM_CARDS_LOOK_STORE": store, "RM_ROLE_UNIT": "accept-unit-" + name}):
        rc = JB.main(
            ["look", MOD, "blind_round", "--sha", built, "--cycle", "1", "--cap-tokens", "1000000"],
            root=root, runner=model, take=lambda _: (root, "fixture"), publish=fake_publish,
        )
    result = json.loads(out.getvalue().strip().splitlines()[-1]) if out.getvalue().strip() else {}
    tip = _git(root, "rev-parse", "HEAD")
    return root, rc, result, fixer_prompts, tip, err.getvalue()


def test_judge_loop_fixer_instruction_and_check():
    failures = []

    def check(label, cond, detail=""):
        if not cond:
            failures.append("FAIL %s  got: %s" % (label, detail))
        else:
            print("PASS", label)

    # 1. Fixer updates build_state.md in same commit -> loop passes and tip reads BUILT with no repair run
    root1, rc1, res1, prompts1, tip1, err1 = _run_loop_case("loop_updates_page", update_page=True)
    check("fixer prompt instructs updating build_state.md in same commit",
          prompts1 and re.search(r"\bupdate\b[^.]*\bbuild_state\.md\b[^.]*\bin the same commit\b",
                                 prompts1[0], re.IGNORECASE), prompts1[:1])
    check("judge loop with updated build_state.md passes", rc1 == 0 and res1.get("verdict") == "PASS",
          (rc1, res1, err1))
    mb1 = MB.read(root1, MOD, tip1)
    check("mod_built reads BUILT after judge-loop fix with no repair run", mb1["state"] == MB.BUILT, mb1)

    # 2. Fixer changes production code WITHOUT updating build_state.md -> check refuses it
    root2, rc2, res2, _prompts2, _tip2, _err2 = _run_loop_case("loop_omits_page", update_page=False)
    why2 = str((res2.get("loop") or {}).get("why") or "")
    check("judge loop check refuses code fix that omits build_state.md",
          rc2 == 1 and res2.get("verdict") == "STOPPED" and "build_state.md" in why2,
          (rc2, res2))

    # 3. Test-only fix (Source/SelfTest only) does not require editing build_state.md
    root3, rc3, res3, _prompts3, tip3, err3 = _run_loop_case("loop_test_only", update_page=False, test_only=True)
    check("test-only fix inside judge loop passes without build_state.md edit",
          rc3 == 0 and res3.get("verdict") == "PASS", (rc3, res3, err3))
    mb3 = MB.read(root3, MOD, tip3)
    check("mod_built reads BUILT after test-only judge-loop fix", mb3["state"] == MB.BUILT, mb3)

    return failures


def main():
    failures = []
    try:
        failures += test_mod_built_counts_sealed_judge_validation()
        failures += test_judge_loop_fixer_instruction_and_check()
    finally:
        shutil.rmtree(_TMP, ignore_errors=True)
    if failures:
        for line in failures:
            print(line)
        return 1
    print("ALL ACCEPTANCE CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
