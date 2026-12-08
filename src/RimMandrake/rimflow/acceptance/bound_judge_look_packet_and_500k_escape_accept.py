#!/usr/bin/env python3
"""Acceptance test for RIMMANDRAKE_BOUND_JUDGE_LOOK_PACKET_AND_ESCAPE_AT_500K.

Verifies the three parts of the ruling on judge_beside.py:
1. Folded packet under a size guard:
   - Non-live look packets do not duplicate `files` inside `evidence`.
   - Rooms above FOLD_FILES_LIMIT fold directories into trailing-slash entries with counts in `files_folded`
     (keeping evidence/, scope_bars.json, version/test_table.json, version/bars.md unfolded; folding foreign
     folders before the judged mod's own files; compatible with expand_folder_evidence).
   - Small rooms stay unfolded with no `files_folded`.
   - Packets or look prompts still above PACKET_MAX_CHARS raise CouldNotLook before calling any model.
2. One fix step for the refusing judge:
   - A round with multiple sound refusals invokes the fixer ONCE with all refusals batched, holds all refused
     bars' files together, and hands off to a new blind judge for confirmation.
   - A refusing judge session is never resumed a second time (even in a mixed sound + flawed round).
   - A multi-bar batch fix in one round does not falsely trip Stop 3 (A->B->A alternating turns).
3. Fresh fixer when a session reads 500k tokens:
   - At < 500,000 context tokens, the refusing judge resumes once (`--resume`).
   - At >= 500,000 context tokens (measured from the transcript's last main-thread turn via
     detached_helper.context_tokens), the fixer launches fresh (no `--resume`, new `--session-id`, matching
     RM_JUDGE_FIXER and FileHold identity, recorded on the repair receipt).
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
for _p in (HERE, UTILS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import detached_helper as DH  # noqa: E402
import judge_beside as JB  # noqa: E402
import refusal_contract as RCON  # noqa: E402
import time_budget  # noqa: E402

MOD = "BoundLookMod"
FAILS = []


def check(name, cond, detail=""):
    print("%s %s%s" % ("ok  " if cond else "FAIL", name, "" if cond else "  got: %s" % (detail,)))
    if not cond:
        FAILS.append(name)


def _git(root, *args):
    r = subprocess.run(
        ["git", "-C", root, "-c", "user.name=test", "-c", "user.email=test@invalid",
         "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false", *args],
        capture_output=True, text=True, check=True, timeout=time_budget.CALL_S,
    )
    return r.stdout.strip()


def _commit_file(root, rel, text, msg="commit"):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as fh:
        fh.write(text)
    _git(root, "add", rel)
    _git(root, "commit", "-q", "-m", msg)
    return _git(root, "rev-parse", "HEAD")


def _refusal(clause, target, crit_text="works cleanly", sha="a" * 40, cver="sound", evidence=None):
    return {
        "clause": clause,
        "criterion_hash": RCON.criterion_hash(crit_text),
        "evidence": list(evidence or ["src/RimMandrake/%s/Kernel.cs" % MOD]),
        "observed": "Kernel returns wrong value for %s case" % target,
        "would_pass": "Kernel returns the expected value for %s" % target,
        "smallest_fix": {"what": "return the expected value", "attainable": "yes", "cost": "edit"},
        "criterion_verdict": cver,
        "criterion_why": "The bar states one observable outcome.",
        "key": {"line_item": clause, "target_id": target, "fault_class": "wrong value"},
    }


def _make_repo(tmp):
    root = os.path.join(tmp, "repo")
    os.makedirs(root)
    _git(root, "init", "-q")
    base = "design/concepts/%s/version/" % MOD
    src_a = "src/RimMandrake/%s/KernelA.cs" % MOD
    src_b = "src/RimMandrake/%s/KernelB.cs" % MOD
    table = {
        "version": "0.1.0",
        "bars": [
            {"id": "B1", "text": "bar one works cleanly", "proves_at": "4-5", "decides": ["T1"]},
            {"id": "B2", "text": "bar two works cleanly", "proves_at": "4-5", "decides": ["T2"]},
        ],
        "tests": {
            "T1": {"id": "T1", "bar": "B1", "kind": "offline", "stage": "4-5",
                   "command": "python3 t1.py", "file": src_a, "reads": [src_a]},
            "T2": {"id": "T2", "bar": "B2", "kind": "offline", "stage": "4-5",
                   "command": "python3 t2.py", "file": src_b, "reads": [src_b]},
        },
    }
    _commit_file(root, src_a, "class KernelA { int ok() => 1; /* returns wrong value */ }\n")
    _commit_file(root, src_b, "class KernelB { int ok() => 1; /* returns wrong value */ }\n")
    _commit_file(root, base + "VERSION.json", json.dumps({"version": "0.1.0"}))
    _commit_file(root, base + "stage_record.json", json.dumps({
        "version": "0.1.0", "stage": "blind_challenge", "cycles": {"total": 1, "visit": 1}, "moves": [],
    }))
    sha = _commit_file(root, base + "test_table.json", json.dumps(table))
    _git(root, "update-ref", "refs/remotes/origin/main", sha)
    return root, sha, table


def test_folded_packet_and_size_guard(tmp):
    check("packet bounds remain versioned and the context limit is declared in the store",
          hasattr(JB, "FOLD_FILES_LIMIT") and hasattr(JB, "PACKET_MAX_CHARS")
          and "judge.fixer_context_tokens" in JB.CS.DECLARATIONS,
          (JB.FOLD_FILES_LIMIT, JB.PACKET_MAX_CHARS))

    # 1a. Non-live run_look does not duplicate files in packet["evidence"]
    root, sha, table = _make_repo(os.path.join(tmp, "dup"))
    seen_packets = []

    def fake_runner(packet, launch, attempt, retry_errors):
        seen_packets.append(packet)
        return {"verdict_obj": {"verdict": "PASS"},
                "usage": {"input_tokens": 100, "output_tokens": 10}}

    JB.run_look(
        root, {"mod": MOD, "kind": "blind_round", "sha": sha},
        tempfile.mkdtemp(dir=tmp), ["B1", "B2"], "judge.md",
        {"B1": "bar one works cleanly", "B2": "bar two works cleanly"},
        fake_runner, test_table=table,
    )
    check("non-live packet does not duplicate files in evidence",
          len(seen_packets) == 1 and "files" not in (seen_packets[0].get("evidence") or {}),
          seen_packets[0].get("evidence") if seen_packets else None)

    # 1b. Large room folds cleanly, keeps pinned files, preserves counts, expands via expand_folder_evidence
    many_files = [
        "scope_bars.json",
        "design/concepts/%s/version/test_table.json" % MOD,
        "design/concepts/%s/version/bars.md" % MOD,
        "evidence/station.png",
        "src/RimMandrake/%s/KernelA.cs" % MOD,
        "src/RimMandrake/%s/KernelB.cs" % MOD,
    ]
    many_files += ["src/RimStarWars/Armoury/Textures/tex_%04d.png" % i for i in range(400)]
    many_files += ["src/RimMandrake/FlowWorks/Source/file_%03d.cs" % i for i in range(150)]
    many_files += ["src/RimMandrake/%s/Defs/def_%02d.xml" % (MOD, i) for i in range(30)]
    req = {"mod": MOD, "kind": "blind_round", "sha": sha}
    pkt = JB.build_packet(
        req, ["B1"], "judge.md", {"B1": "works"}, {"commit": sha},
        {"room": tmp, "files": many_files}, "L-FOLD",
    )
    folded_files = pkt.get("files") or []
    folded_counts = pkt.get("files_folded") or {}
    unfolded_count = sum(1 for f in folded_files if not f.endswith("/"))
    total_accounted = unfolded_count + sum(folded_counts.values())
    check("large room folded below FOLD_FILES_LIMIT",
          hasattr(JB, "FOLD_FILES_LIMIT") and len(folded_files) <= JB.FOLD_FILES_LIMIT and bool(folded_counts),
          (len(folded_files), len(folded_counts)))
    check("pinned files stay explicit after folding",
          all(p in folded_files for p in (
              "scope_bars.json", "design/concepts/%s/version/test_table.json" % MOD,
              "design/concepts/%s/version/bars.md" % MOD, "evidence/station.png")),
          folded_files[:10])
    check("own mod files kept explicit while foreign folders folded",
          "src/RimMandrake/%s/KernelA.cs" % MOD in folded_files
          and any(d.startswith("src/RimStarWars/") and d.endswith("/") for d in folded_files),
          folded_files[:15])
    check("folded counts plus unfolded files equal original count",
          total_accounted == len(many_files),
          (total_accounted, len(many_files)))

    # Without another pinned file in the version directory, its siblings force a fold.
    bars = "design/concepts/%s/version/bars.md" % MOD
    siblings = ["design/concepts/%s/version/detail_%03d.md" % (MOD, i)
                for i in range(JB.FOLD_FILES_LIMIT)]
    retained, _ = JB.fold_room_files([bars, *siblings], mod=MOD)
    check("bars.md stays explicit without a pinned test table in its directory", bars in retained, retained[:5])

    # Folder path from folded packet expands back to real inputs via expand_folder_evidence
    armoury_dir = next((d for d in folded_files if d.startswith("src/RimStarWars/") and d.endswith("/")), None)
    verdict_with_dir = {"verdict": "REFUSE", "passed": [{"clause": "B1", "evidence": [armoury_dir]}], "refusals": []}
    given = JB.look_given(sha, ["B1"], {"B1": "works"}, {"files": many_files}, tmp, False)
    notes = JB.expand_folder_evidence(verdict_with_dir, given)
    check("folded folder entry expands via expand_folder_evidence",
          armoury_dir is not None and len(verdict_with_dir["passed"][0]["evidence"]) == 400 and bool(notes),
          (armoury_dir, len(verdict_with_dir["passed"][0]["evidence"]), notes[:2]))

    # 1c. Small room stays unfolded with no files_folded
    small = ["scope_bars.json", "src/RimMandrake/%s/KernelA.cs" % MOD]
    pkt_small = JB.build_packet(
        req, ["B1"], "judge.md", {"B1": "works"}, {"commit": sha},
        {"room": tmp, "files": small}, "L-SMALL",
    )
    check("small room stays unfolded without files_folded",
          pkt_small["files"] == small and "files_folded" not in pkt_small,
          (pkt_small.get("files"), pkt_small.get("files_folded")))

    # 1d. Size guard refuses oversized packet as CouldNotLook (and look() launches zero model calls)
    huge_bars = {"B1": "x" * (getattr(JB, "PACKET_MAX_CHARS", 120_000) + 5000)}
    raised_build = None
    try:
        JB.build_packet(req, ["B1"], "judge.md", huge_bars, {"commit": sha},
                        {"room": tmp, "files": small}, "L-HUGE")
    except JB.CouldNotLook as exc:
        raised_build = str(exc)
    check("oversized packet raises CouldNotLook naming cap",
          raised_build is not None and "size guard" in raised_build.lower(),
          raised_build)

    # Keep the packet small and make the cold prompt exceed the cap through its instructions.
    root_guard, sha_guard, _ = _make_repo(os.path.join(tmp, "look_guard"))
    calls = []
    raised_look = None
    cap = 16_000
    packet_sizes = []
    real_bound = JB.bound_packet

    def measure_packet(packet, **options):
        bounded = real_bound(packet, **options)
        packet_sizes.append(len(json.dumps(bounded, ensure_ascii=False)))
        return bounded

    with patch.object(JB, "PACKET_MAX_CHARS", cap), \
         patch.object(JB, "JUDGE_INSTRUCTIONS", "x" * (cap + 1)), \
         patch.object(JB, "bound_packet", side_effect=measure_packet), \
         patch.object(RCON, "status", return_value="CALIBRATED"), \
         patch.dict(os.environ, {"RM_CARDS_LOOK_STORE": os.path.join(tmp, "store-guard")}):
        try:
            JB.look(root_guard, MOD, "blind_round", sha_guard, "opus",
                    lambda *a, **kw: calls.append(a))
        except JB.CouldNotLook as exc:
            raised_look = str(exc)
        except Exception as exc:  # noqa: BLE001
            raised_look = None
            calls.append(("unexpected", type(exc).__name__, str(exc)))
    check("look() rejects an oversized prompt with a packet that fits before launching model",
          packet_sizes and max(packet_sizes) < cap
          and raised_look is not None and raised_look.startswith("look prompt ")
          and "size guard" in raised_look and not calls,
          (packet_sizes, raised_look, len(calls)))


def test_one_fix_step_for_refusing_judge(tmp):
    # 2a. Multiple sound refusals in one round -> ONE mod_fixer_fn call holding all bars' files
    room = tempfile.mkdtemp(prefix="room_onefix_", dir=tmp)
    clone = tempfile.mkdtemp(prefix="clone_onefix_", dir=tmp)
    holds = JB.FileHold()
    fixer_calls = []

    def look_fn(packet, mode, commit, round_no, retry_concrete):
        if round_no == 1:
            return {
                "verdict": "REFUSE", "actor": "judge", "writer": "JUDGE.L1",
                "judge_session": {"session_id": "judge-batch-1"},
                "refusals": [
                    _refusal("B1", "case_1"),
                    _refusal("B2", "case_2"),
                    _refusal("B3", "case_3"),
                ],
            }
        return {"verdict": "PASS", "actor": "judge", "writer": "JUDGE.L2"}

    def mod_fixer(refusal, launch, judge_session_id, commit, refusals=None):
        held_now = {k: holds.held_by("src/%s.cs" % k) for k in ("B1", "B2", "B3")}
        fixer_calls.append({
            "sid": judge_session_id,
            "argv": list(launch["argv"]),
            "refusals": list(refusals or [refusal]),
            "held_now": held_now,
        })
        return {
            "commit": "b" * 40, "published_from": clone,
            "changed_files": ["src/B1.cs", "src/B2.cs", "src/B3.cs"],
            "test_id": "src/test_all.py", "red_on_judged": True, "green_on_fix": True,
        }

    out = JB.run_judge_loop(
        tmp, MOD, "blind_round", "a" * 40, ["B1", "B2", "B3"], room, "judge.md",
        {"B1": "b1", "B2": "b2", "B3": "b3"}, look_fn,
        mod_fixer_fn=mod_fixer, file_holds=holds,
        line_item_files={"B1": ["src/B1.cs"], "B2": ["src/B2.cs"], "B3": ["src/B3.cs"]},
        fixer_clone=clone,
    )
    check("multi-refusal round invokes fixer exactly once with all 3 refusals",
          len(fixer_calls) == 1 and len(fixer_calls[0]["refusals"]) == 3
          and sorted(out["passed"]) == ["B1", "B2", "B3"] and not out["stopped"],
          (len(fixer_calls), len(fixer_calls[0]["refusals"]) if fixer_calls else 0, out["passed"], out["stopped"]))
    check("one fix step holds all refused bars files together and releases after",
          len(fixer_calls) == 1
          and all(fixer_calls[0]["held_now"][k][0] == k for k in ("B1", "B2", "B3"))
          and all(holds.held_by("src/%s.cs" % k) == (None, None) for k in ("B1", "B2", "B3")),
          fixer_calls[0]["held_now"] if fixer_calls else None)

    # 2b. Mixed sound + flawed refusals in one round: refusing judge resumed AT MOST ONCE
    room_mix = tempfile.mkdtemp(prefix="room_mix_", dir=tmp)
    resumes_used = []
    check_launches = []

    def mix_look(packet, mode, commit, round_no, retry_concrete):
        if round_no == 1:
            return {
                "verdict": "REFUSE", "actor": "judge", "writer": "JUDGE.M1",
                "judge_session": {"session_id": "judge-mix-1"},
                "refusals": [_refusal("B1", "case_1", cver="sound"), _refusal("B2", "chk_1", cver="flawed")],
            }
        return {"verdict": "PASS", "actor": "judge", "writer": "JUDGE.M2"}

    def mix_mod(refusal, launch, judge_session_id, commit, refusals=None):
        if "--resume" in launch["argv"]:
            resumes_used.append(("mod", launch["argv"][launch["argv"].index("--resume") + 1]))
        return {"commit": "c" * 40, "published_from": clone, "changed_files": ["src/B1.cs"],
                "test_id": "t_mix.py", "red_on_judged": True, "green_on_fix": True}

    def mix_chk(refusal, judge_session, refusals=None, launch=None):
        check_launches.append(launch)
        if launch and "--resume" in launch["argv"]:
            resumes_used.append(("check", launch["argv"][launch["argv"].index("--resume") + 1]))
        return {"commit": "d" * 40, "pass_at_threshold": True, "fail_at_threshold": True,
                "evidence_in_hand_determined": False}

    out_mix = JB.run_judge_loop(
        tmp, MOD, "blind_round", "a" * 40, ["B1", "B2"], room_mix, "judge.md",
        {"B1": "b1", "B2": "b2"}, mix_look,
        mod_fixer_fn=mix_mod, check_repair_fn=mix_chk, fixer_clone=clone,
    )
    check("mixed sound + flawed round resumes refusing judge at most once",
          len(resumes_used) <= 1 and check_launches and check_launches[0] is not None
          and check_launches[0].get("fresh") is True and "--resume" not in check_launches[0]["argv"]
          and sorted(out_mix["passed"]) == ["B1", "B2"],
          (resumes_used, check_launches, out_mix["passed"]))

    # 2c. Multi-bar batch fix in round 1 does NOT falsely trip Stop 3 (A->B->A) on round 2
    commits = iter(["b" * 40, "c" * 40])

    def batch_then_a(packet, mode, commit, round_no, retry_concrete):
        if round_no == 1:
            return {"verdict": "REFUSE", "actor": "judge", "writer": "JUDGE.S1",
                    "judge_session": {"session_id": "js-s1"},
                    "refusals": [_refusal("BAR_A", "a1"), _refusal("BAR_B", "b1")]}
        if round_no == 2:
            return {"verdict": "REFUSE", "actor": "judge", "writer": "JUDGE.S2",
                    "judge_session": {"session_id": "js-s2"},
                    "passed": [{"clause": "BAR_B"}],
                    "refusals": [_refusal("BAR_A", "a2")]}
        return {"verdict": "PASS", "actor": "judge", "writer": "JUDGE.S3"}

    out_s3 = JB.run_judge_loop(
        tmp, MOD, "blind_round", "a" * 40, ["BAR_A", "BAR_B"], tempfile.mkdtemp(dir=tmp),
        "judge.md", {"BAR_A": "a", "BAR_B": "b"}, batch_then_a,
        mod_fixer_fn=lambda refusal, launch, judge_session_id, commit, refusals=None: {
            "commit": next(commits), "published_from": clone, "changed_files": ["Shared.cs"],
            "test_id": "t_%s.py" % commit[:2], "red_on_judged": True, "green_on_fix": True,
        },
        fixer_clone=clone,
    )
    check("batch fix in round 1 does not falsely trip Stop 3 on round 2",
          not out_s3["stopped"] and sorted(out_s3["passed"]) == ["BAR_A", "BAR_B"],
          (out_s3["stopped"], out_s3["passed"]))


def test_500k_escape_and_production_remediation(tmp):
    # 3a. fixer_launch_spec boundary at 499,999 vs 500,000
    room = tempfile.mkdtemp(prefix="room_500k_", dir=tmp)
    clone = tempfile.mkdtemp(prefix="clone_500k_", dir=tmp)
    try:
        spec_under = JB.fixer_launch_spec("js-under", room, clone, context_tokens=499_999)
        spec_at = JB.fixer_launch_spec("js-at", room, clone, context_tokens=500_000)
    except TypeError as exc:
        spec_under = {"error": str(exc), "argv": []}
        spec_at = {"error": str(exc), "argv": []}
    check("fixer_launch_spec resumes below 500k",
          "--resume" in spec_under["argv"] and "js-under" in spec_under["argv"]
          and spec_under.get("fresh") is False,
          spec_under)
    check("fixer_launch_spec starts fresh fixer at 500k",
          "--resume" not in spec_at["argv"] and "--session-id" in spec_at["argv"]
          and spec_at.get("fresh") is True and spec_at.get("mode") == "fresh_fixer"
          and spec_at.get("escaped_from") == "js-at"
          and spec_at.get("escaped_context_tokens") == 500_000,
          spec_at)

    # 3b & 3c. Production run_card_remediation: multi-refusal one-step + 500k escape vs under-500k resume
    for label, ctx_read, expect_fresh in (
        ("under_500k_multi_refusal", 120_000, False),
        ("at_500k_escape", 498_300, True),  # Other usage fields add 1,700 tokens.
    ):
        sub = os.path.join(tmp, label)
        os.makedirs(sub)
        root, sha, _table = _make_repo(sub)
        fixer_clone = os.path.join(sub, "clone")
        _git(root, "clone", "-q", root, fixer_clone)
        _git(fixer_clone, "update-ref", "refs/remotes/origin/main", sha)
        transcripts = Path(sub) / "transcripts"
        transcripts.mkdir()
        store = os.path.join(sub, "store")
        src_a = "src/RimMandrake/%s/KernelA.cs" % MOD
        src_b = "src/RimMandrake/%s/KernelB.cs" % MOD
        look_sids = []
        fixer_invocations = []

        def fake_claude(argv, *, cwd, env, input=None, **_):
            resume = argv[argv.index("--resume") + 1] if "--resume" in argv else None
            sid = argv[argv.index("--session-id") + 1] if "--session-id" in argv else resume
            tx = transcripts / (sid + ".jsonl")
            if "--tools" in argv and argv[argv.index("--tools") + 1] == "Read":
                tx.write_text("{}\n")
                ans = "READY"
            elif "--add-dir" in argv:
                holds = JB.FileHold(os.path.join(store, "file_holds"))
                held_a = holds.held_by(src_a)
                held_b = holds.held_by(src_b)
                fixer_invocations.append({
                    "resume": resume, "sid": sid, "argv": list(argv),
                    "rm_judge_fixer": env.get("RM_JUDGE_FIXER"),
                    "input": input, "held_a": held_a, "held_b": held_b,
                })
                test_file = "src/RimMandrake/%s/check_both.py" % MOD
                _commit_file(fixer_clone, test_file, "print('ok')\n")
                _commit_file(fixer_clone, src_a, "class KernelA { int ok() => 2; }\n")
                fixed_sha = _commit_file(fixer_clone, src_b, "class KernelB { int ok() => 2; }\n")
                _git(fixer_clone, "update-ref", "refs/remotes/origin/main", fixed_sha)
                _git(root, "fetch", "-q", fixer_clone, fixed_sha + ":refs/remotes/origin/main")
                tx.write_text("{}\n")
                ans = {
                    "commit": fixed_sha, "published_from": fixer_clone,
                    "red_on_judged": True, "green_on_fix": True,
                    "test_id": test_file, "test_command": ["python3", test_file],
                    "red_rc": 1, "green_rc": 0, "earlier_tests": {},
                }
            elif input.startswith("Judge packet\n"):
                pkt, _ = json.JSONDecoder().raw_decode(input.split("\n", 1)[1])
                is_reask = "Correct these contract errors in your answer:" in input
                assert not is_reask, "unexpected contract re-ask in fixture: %s" % input[-400:]
                look_sids.append(sid)
                if len(look_sids) == 1:
                    # Write a realistic main-thread assistant turn usage into the transcript
                    tx.write_text(json.dumps({
                        "type": "assistant",
                        "message": {"usage": {
                            "input_tokens": 1000,
                            "cache_creation_input_tokens": 500,
                            "cache_read_input_tokens": ctx_read,
                            "output_tokens": 200,
                        }},
                    }) + "\n")
                    ans = {
                        "verdict": "REFUSE", "passed": [],
                        "refusals": [
                            _refusal("B1", "case_a", crit_text="bar one works cleanly", sha=pkt["commit"],
                                     evidence=pkt["files"]),
                            _refusal("B2", "case_b", crit_text="bar two works cleanly", sha=pkt["commit"],
                                     evidence=pkt["files"]),
                        ],
                    }
                else:
                    tx.write_text("{}\n")
                    ans = {"verdict": "PASS", "refusals": [], "passed": [
                        {"clause": "B1", "evidence": [src_a]},
                        {"clause": "B2", "evidence": [src_b]},
                    ]}
            else:
                raise AssertionError("unexpected call: %r" % (input or "")[:80])
            body = {
                "session_id": sid,
                "result": ans if isinstance(ans, str) else json.dumps(ans),
                "usage": {"input_tokens": 100, "output_tokens": 10,
                          "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0},
                "modelUsage": {"claude-opus-4-7": {}},
            }
            return subprocess.CompletedProcess(argv, 0, json.dumps(body), "")

        def inspect_fn(pin, prep, room_dir, scope):
            return JB.look(root, MOD, "blind_round", pin, "opus", fake_claude, prep=prep, room=room_dir,
                           look_options={"applicable": scope})

        with patch.object(DH, "find_transcript", side_effect=lambda s: str(transcripts / (s + ".jsonl"))), \
             patch.object(DH, "carry_session", return_value="copied"), \
             patch.object(RCON, "status", return_value="CALIBRATED"), \
             patch.dict(os.environ, {"RM_CARDS_LOOK_STORE": store}):
            res = JB.run_card_remediation(
                root, MOD, "blind_round", sha, "opus", fake_claude, inspect_fn,
                fixer_clone=fixer_clone,
            )

        seals = JB.read_sealed_verdicts(root, MOD)
        repairs = (res.get("loop") or {}).get("repairs") or []
        check("%s: ends PASS after 1 fixer step and 2 looks (new blind judge confirms)" % label,
              res.get("verdict") == "PASS" and len(fixer_invocations) == 1 and len(look_sids) == 2
              and look_sids[0] != look_sids[1],
              (res.get("verdict"), len(fixer_invocations), look_sids))
        if fixer_invocations:
            fi = fixer_invocations[0]
            check("%s: single fixer prompt carries both B1 and B2 refusals and holds both files" % label,
                  "case_a" in fi["input"] and "case_b" in fi["input"]
                  and fi["held_a"][0] == "B1" and fi["held_b"][0] == "B2"
                  and fi["held_a"][1] == fi["rm_judge_fixer"] == fi["sid"],
                  (fi["held_a"], fi["held_b"], fi["rm_judge_fixer"], fi["sid"]))
            if expect_fresh:
                check("%s: 500k escape launches fresh fixer (no --resume) and seals context_tokens" % label,
                      fi["resume"] is None and "--resume" not in fi["argv"] and fi["sid"] != look_sids[0]
                      and seals[0]["judge_session"].get("context_tokens") == ctx_read + 1700
                      and len(repairs) == 1 and repairs[0].get("fresh_fixer") is True
                      and repairs[0].get("escaped_context_tokens") == ctx_read + 1700,
                      (fi["resume"], fi["sid"], look_sids[0], seals[0].get("judge_session"), repairs))
            else:
                check("%s: under 500k resumes refusing judge once" % label,
                      fi["resume"] == look_sids[0] and "--resume" in fi["argv"]
                      and seals[0]["judge_session"].get("context_tokens") == ctx_read + 1700
                      and len(repairs) == 1 and repairs[0].get("fresh_fixer") is False,
                      (fi["resume"], look_sids[0], seals[0].get("judge_session"), repairs))


def main():
    tmp = tempfile.mkdtemp(prefix="accept_bound_look_")
    env = patch.dict(os.environ, RM_CONTROL_DB=os.path.join(tmp, "control.db"), RM_UNDER_SELFTEST="1")
    env.start()
    JB.CS.C.init(os.environ["RM_CONTROL_DB"])
    try:
        test_folded_packet_and_size_guard(tmp)
        test_one_fix_step_for_refusing_judge(tmp)
        test_500k_escape_and_production_remediation(tmp)
    finally:
        env.stop()
        shutil.rmtree(tmp, ignore_errors=True)
    if FAILS:
        print("FAIL %d: %s" % (len(FAILS), ", ".join(FAILS)))
        return 1
    print("ALL PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
