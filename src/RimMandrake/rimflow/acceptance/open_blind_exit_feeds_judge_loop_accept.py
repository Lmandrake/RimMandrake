#!/usr/bin/env python3
"""Acceptance test for RIMMANDRAKE_FEED_OPEN_BLIND_EXIT_ROWS_BACK_TO_THE_JUDGE_LOOP.

Verifies:
1. When a blind cycle look reaches its seal with the blind stage exit open (e.g. unmet lane-1 FAIL
   rows), `judge_beside.run_cycle` does NOT stop as `real_stop` with `looks: []`: it seals a
   structured open-exit REFUSE and hands the unmet rows back to the same judge loop, where the
   fixer repairs test-first and a fresh judge validates to `cause == "validated"` with `cycle_evidence`
   (including when untouched earlier-passed bars and `later_stage` live-only bars are present).
2. When an open-exit row (e.g. an offline `not_kernel UNSETTLED` row or missing rerun) needs no
   code edit, the loop supports settling it via `rerun: True`, then a fresh judge validates to PASS.
3. If an open-exit rerun on the same commit returns open exit again on the same bar, the loop
   stops with `cause == "circle"` (never an infinite loop, never `real_stop`).
4. Direct `verify_cycle_evidence` / standalone `look(..., cycle=1)` still raises `Refused`
   (`OpenBlindExit`) with message starting `"blind stage exit is open:"` so calibration stays intact.
5. `look_inputs` never skips a bar that an earlier look refused, put in `could_not_look` /
   `bar_flawed`, or returned via `open_exit_items`, even if an even older look had passed it.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "Utils"))

import judge_beside as JB  # noqa: E402
import maturation as M  # noqa: E402
import refusal_contract as RCON  # noqa: E402
import time_budget  # noqa: E402

MOD = "OpenExitMod"
FAILS = []


def check(name, ok, got=""):
    print("%s %s%s" % ("ok  " if ok else "FAIL", name, "" if ok else "  got: %s" % (got,)))
    if not ok:
        FAILS.append(name)


def git(root, *args):
    r = subprocess.run(["git", "-C", root, *args], capture_output=True, text=True, check=True,
                       timeout=time_budget.CALL_S)
    return r.stdout.strip()


def commit_file(root, rel, content, msg="update"):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as fh:
        fh.write(content)
    git(root, "add", rel)
    git(root, "commit", "-q", "-m", msg)
    return git(root, "rev-parse", "HEAD")


def make_bare_and_clone(with_live_bar=True):
    top = tempfile.mkdtemp(prefix="open_exit_accept_")
    bare = os.path.join(top, "origin.git")
    clone = os.path.join(top, "work")
    git(top, "init", "--bare", "-q", bare)
    git(top, "clone", "-q", bare, clone)
    git(clone, "checkout", "-q", "-b", "main")
    git(clone, "config", "user.email", "accept@example.invalid")
    git(clone, "config", "user.name", "Accept")

    base = "design/concepts/%s/version/" % MOD
    tests = {
        "T_OK": {"id": "T_OK", "kind": "offline", "stage": "4",
                 "command": "python3 src/RimMandrake/%s/selftest_ok.py" % MOD,
                 "reads": ["src/RimMandrake/%s/Source/OkKernel.cs" % MOD]},
        "T_BAD": {"id": "T_BAD", "kind": "offline", "stage": "4",
                  "command": "python3 src/RimMandrake/%s/selftest_bad.py" % MOD,
                  "reads": ["src/RimMandrake/%s/Source/BadKernel.cs" % MOD]},
    }
    bars = [
        {"id": "BAR_OK", "text": "The ok machine outputs zero when wrecked.", "proves_at": "4-5",
         "offline_decides": ["T_OK"], "decides": ["T_OK"]},
        {"id": "BAR_BAD", "text": "The bad machine outputs zero when wrecked.", "proves_at": "4-5",
         "offline_decides": ["T_BAD"], "decides": ["T_BAD"]},
    ]
    if with_live_bar:
        tests["sc_live"] = {"id": "sc_live", "kind": "live", "stage": "6", "command": "python3 live.py",
                            "reads": ["src/RimMandrake/%s/Source/LiveComp.cs" % MOD]}
        bars.append({"id": "BAR_LIVE", "text": "The live machine shows a tooltip in game.", "proves_at": "6",
                     "offline_decides": [], "decides": ["sc_live"]})

    tt = {"version": "0.1.0", "tests": tests, "bars": bars}
    commit_file(clone, "src/RimMandrake/%s/Source/OkKernel.cs" % MOD, "class OkKernel { int v = 0; }\n", "ok")
    commit_file(clone, "src/RimMandrake/%s/Source/BadKernel.cs" % MOD, "class BadKernel { int v = 1; }\n", "bad")
    if with_live_bar:
        commit_file(clone, "src/RimMandrake/%s/Source/LiveComp.cs" % MOD, "class LiveComp {}\n", "live")
    commit_file(clone, "src/RimMandrake/%s/selftest_ok.py" % MOD, "print('ok')\n", "test ok")
    commit_file(clone, "src/RimMandrake/%s/selftest_bad.py" % MOD, "print('bad')\n", "test bad")
    commit_file(clone, base + "VERSION.json", json.dumps({"version": "0.1.0", "state": "locked"}), "version")
    commit_file(clone, base + "stage_record.json", json.dumps({
        "mod": MOD, "version": "0.1.0", "stage": "blind_challenge",
        "cycles": {"total": 0, "visit": 0}, "moves": [],
    }), "stage_record")
    c1 = commit_file(clone, base + "test_table.json", json.dumps(tt), "test_table")
    git(clone, "push", "-q", "-u", "origin", "main")
    return top, clone, c1, tt


def _write_transcript(folder, sid):
    os.makedirs(folder, exist_ok=True)
    tp = os.path.join(folder, sid + ".jsonl")
    with open(tp, "w", encoding="utf-8") as fh:
        fh.write(json.dumps({"type": "assistant", "message": {"id": "m-" + sid, "content": [{"type": "text", "text": "ok"}]}}) + "\n")
    return tp


class FakeClaude:
    def __init__(self, transcript_dir, handler):
        self.transcript_dir = transcript_dir
        self.handler = handler
        self.calls = []
        self.transcripts = {}

    def run(self, argv, cwd=None, env=None, input=None, **_kw):
        # Unwrap spend_watchdog if wrapped
        raw_argv = list(argv)
        if "--" in raw_argv and any("spend_watchdog" in str(a) for a in raw_argv):
            raw_argv = raw_argv[raw_argv.index("--") + 1:]
        sid = None
        if "--session-id" in raw_argv:
            sid = raw_argv[raw_argv.index("--session-id") + 1]
        elif "--resume" in raw_argv:
            sid = raw_argv[raw_argv.index("--resume") + 1]
        else:
            sid = "sess-%d" % (len(self.calls) + 1)
        prompt = input or ""
        if "Reply READY" in prompt:
            role = "prepare"
        elif "Run the independent lane-1 tests" in prompt:
            role = "lane1"
        elif "The program sealed your decision" in prompt:
            role = "fixer"
        elif "Judge packet" in prompt:
            role = "lane2"
        else:
            role = "other"
        self.calls.append({"role": role, "sid": sid, "cwd": cwd, "prompt": prompt, "argv": raw_argv})
        self.transcripts[sid] = _write_transcript(self.transcript_dir, sid)
        payload = self.handler(role, prompt, cwd, raw_argv, len(self.calls))
        out = {
            "session_id": sid,
            "result": payload if isinstance(payload, str) else json.dumps(payload),
            "usage": {"input_tokens": 100, "output_tokens": 50,
                      "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0},
            "modelUsage": {next(iter(JB.RL.MODEL_PRICES)): {}},
        }
        return subprocess.CompletedProcess(argv, 0, stdout=json.dumps(out), stderr="")

    def find_transcript(self, sid):
        return self.transcripts.get(sid)


def _run_cycle_with_fake(clone, c1, store, fake_claude):
    import control as C
    import detached_helper as DH
    import maturation_dispatch as MD
    import work_router as WR

    published = []

    def fake_publish(cl, paths):
        published.append(list(paths))

    with patch.dict(os.environ, {"RM_CARDS_LOOK_STORE": store}), \
         patch.object(DH, "find_transcript", fake_claude.find_transcript), \
         patch.object(DH, "carry_session", lambda sid, cwd: True), \
         patch.object(DH, "claude_bin", lambda: "claude"), \
         patch.object(WR, "router_binds_on", lambda: (False, "off: this test reads no live machine load")), \
         patch.object(C, "blocked", lambda *a, **k: None), \
         patch.object(C, "claude_settings", lambda clone=None: os.path.join(store, "settings.json")), \
         patch.object(MD, "account_gate", lambda: (True, "")), \
         patch.object(MD, "stage_spend", lambda *a, **k: (0, 10_000_000)), \
         patch.object(RCON, "status", lambda kind: "CALIBRATED"), \
         patch.object(RCON, "advisory", lambda kind: False):
        verdict = JB.run_cycle(
            clone, MOD, c1, "opus", 1, 5_000_000, fake_claude.run,
            take=lambda _name: (clone, None),
            publish=fake_publish,
        )
    return verdict, published


def t_open_exit_on_unmet_lane1_hands_rows_to_loop_and_repairs_test_first():
    top, clone, c1, tt = make_bare_and_clone(with_live_bar=True)
    store = os.path.join(top, "store")
    tdir = os.path.join(top, "transcripts")
    os.makedirs(store, exist_ok=True)
    lane1_round = [0]
    lane2_round = [0]
    fixer_prompts = []

    try:
        def handle(role, prompt, _cwd, _argv, _n):
            if role == "prepare":
                return "READY"
            if role == "lane1":
                lane1_round[0] += 1
                if lane1_round[0] == 1:
                    return {"lane1_rows": [
                        {"id": "K1-ok", "bars": ["BAR_OK"], "kind": "kernel", "verdict": "PASS", "cases": 1, "detail": "ok"},
                        {"id": "K2-low-end-work", "bars": ["BAR_BAD"], "kind": "kernel", "verdict": "FAIL",
                         "cases": 1, "detail": "BadKernel returned 1 instead of 0"},
                        {"id": "N-live", "bars": ["BAR_LIVE"], "kind": "not_kernel", "verdict": "UNSETTLED",
                         "cases": 1, "detail": "game-only"},
                    ]}
                return {"lane1_rows": [
                    {"id": "K2-low-end-work", "bars": ["BAR_BAD"], "kind": "kernel", "verdict": "PASS",
                     "cases": 1, "detail": "BadKernel now returns 0"},
                ]}
            if role == "lane2":
                lane2_round[0] += 1
                if lane2_round[0] == 1:
                    return {
                        "verdict": "PASS",
                        "passed": [
                            {"clause": "BAR_OK", "evidence": ["src/RimMandrake/%s/Source/OkKernel.cs" % MOD]},
                            {"clause": "BAR_BAD", "evidence": ["src/RimMandrake/%s/Source/BadKernel.cs" % MOD]},
                        ],
                        "later_stage": [
                            {"clause": "BAR_LIVE", "stage": "in_game", "why": "no offline check",
                             "evidence": ["design/concepts/%s/version/test_table.json" % MOD]},
                        ],
                        "refusals": [],
                        "blind_receipt": {
                            "reruns": [
                                {"test": "T_OK", "command": "python3 selftest_ok.py", "rc": 0, "result": "PASS"},
                                {"test": "T_BAD", "command": "python3 selftest_bad.py", "rc": 0, "result": "PASS"},
                            ],
                            "faults": [],
                            "tests_edited": [],
                            "planted_results": [{"id": "P1", "caught": True, "tree_clean_after": True}],
                        },
                    }
                return {
                    "verdict": "PASS",
                    "passed": [
                        {"clause": "BAR_BAD", "evidence": ["src/RimMandrake/%s/Source/BadKernel.cs" % MOD]},
                    ],
                    "refusals": [],
                    "blind_receipt": {
                        "reruns": [
                            {"test": "T_BAD", "command": "python3 selftest_bad.py", "rc": 0, "result": "PASS"},
                        ],
                        "faults": [],
                        "tests_edited": [],
                        "planted_results": [{"id": "P2", "caught": True, "tree_clean_after": True}],
                    },
                }
            if role == "fixer":
                fixer_prompts.append(prompt)
                commit_file(clone, "src/RimMandrake/%s/Source/BadKernel.cs" % MOD,
                            "class BadKernel { int v = 0; }\n", "fix BadKernel")
                c2 = commit_file(clone, "src/RimMandrake/%s/selftest_bad_reg.py" % MOD,
                                 "print('reg green')\n", "add regression test")
                git(clone, "push", "-q", "origin", "main")
                return {
                    "commit": c2,
                    "published_from": clone,
                    "red_on_judged": True,
                    "green_on_fix": True,
                    "test_id": "src/RimMandrake/%s/selftest_bad_reg.py" % MOD,
                    "test_command": "python3 src/RimMandrake/%s/selftest_bad_reg.py" % MOD,
                    "red_rc": 1,
                    "green_rc": 0,
                    "earlier_tests": {},
                }
            raise AssertionError("unexpected role %s" % role)

        fc = FakeClaude(tdir, handle)
        verdict, published = _run_cycle_with_fake(clone, c1, store, fc)
        loop = verdict.get("loop") or {}
        check("1a: open exit on unmet lane-1 FAIL does not stop as real_stop; validates to PASS",
              verdict.get("verdict") == "PASS" and loop.get("cause") == "validated",
              (verdict.get("verdict"), loop))
        check("1b: fixer received the unmet lane-1 row K2-low-end-work and BAR_BAD",
              len(fixer_prompts) == 1 and "K2-low-end-work" in fixer_prompts[0] and "BAR_BAD" in fixer_prompts[0],
              len(fixer_prompts))
        check("1c: loop recorded both looks (not looks=[]) and the test-first repair",
              len(loop.get("looks") or []) == 2 and len(loop.get("repairs") or []) == 1,
              (loop.get("looks"), loop.get("repairs")))
        check("1d: cycle_evidence was written and read_exit reads met",
              bool(verdict.get("cycle_evidence"))
              and M.read_exit(clone, MOD, 1, tt=tt).get("state") == "met",
              (verdict.get("cycle_evidence"), M.read_exit(clone, MOD, 1, tt=tt)))
        sealed = JB.read_sealed_verdicts(clone, MOD)
        first_look = sealed[0] if sealed else {}
        check("1e: look 1 sealed as open-exit REFUSE keeping BAR_OK passed and BAR_BAD refused",
              first_look.get("verdict") == "REFUSE" and first_look.get("open_exit") is True
              and any(r.get("clause") == "BAR_BAD" for r in (first_look.get("refusals") or ()))
              and any((p.get("clause") if isinstance(p, dict) else p) == "BAR_OK" for p in (first_look.get("passed") or ()))
              and not any((p.get("clause") if isinstance(p, dict) else p) == "BAR_BAD" for p in (first_look.get("passed") or ())),
              first_look)
    finally:
        shutil.rmtree(top, ignore_errors=True)


def t_open_exit_on_unsettled_offline_row_can_rerun_then_fresh_judge_validates():
    top, clone, c1, tt = make_bare_and_clone(with_live_bar=False)
    store = os.path.join(top, "store")
    tdir = os.path.join(top, "transcripts")
    os.makedirs(store, exist_ok=True)
    lane1_round = [0]
    lane2_round = [0]

    try:
        def handle(role, _prompt, _cwd, _argv, _n):
            if role == "prepare":
                return "READY"
            if role == "lane1":
                lane1_round[0] += 1
                if lane1_round[0] == 1:
                    return {"lane1_rows": [
                        {"id": "K1-ok", "bars": ["BAR_OK"], "kind": "kernel", "verdict": "PASS", "cases": 1, "detail": "ok"},
                        {"id": "N-no-setting-named", "bars": ["BAR_BAD"], "kind": "not_kernel", "verdict": "UNSETTLED",
                         "cases": 1, "detail": "no kernel file for text bar"},
                    ]}
                return {"lane1_rows": [
                    {"id": "K2-bad-probe", "bars": ["BAR_BAD"], "kind": "check", "verdict": "PASS",
                     "cases": 1, "detail": "verified offline bar directly"},
                ]}
            if role == "lane2":
                lane2_round[0] += 1
                if lane2_round[0] == 1:
                    return {
                        "verdict": "PASS",
                        "passed": [
                            {"clause": "BAR_OK", "evidence": ["src/RimMandrake/%s/Source/OkKernel.cs" % MOD]},
                            {"clause": "BAR_BAD", "evidence": ["src/RimMandrake/%s/Source/BadKernel.cs" % MOD]},
                        ],
                        "refusals": [],
                        "blind_receipt": {
                            "reruns": [
                                {"test": "T_OK", "command": "python3 selftest_ok.py", "rc": 0, "result": "PASS"},
                                {"test": "T_BAD", "command": "python3 selftest_bad.py", "rc": 0, "result": "PASS"},
                            ],
                            "faults": [],
                            "tests_edited": [],
                            "planted_results": [{"id": "P1", "caught": True, "tree_clean_after": True}],
                        },
                    }
                return {
                    "verdict": "PASS",
                    "passed": [
                        {"clause": "BAR_BAD", "evidence": ["src/RimMandrake/%s/Source/BadKernel.cs" % MOD]},
                    ],
                    "refusals": [],
                    "blind_receipt": {
                        "reruns": [
                            {"test": "T_BAD", "command": "python3 selftest_bad.py", "rc": 0, "result": "PASS"},
                        ],
                        "faults": [],
                        "tests_edited": [],
                        "planted_results": [{"id": "P2", "caught": True, "tree_clean_after": True}],
                    },
                }
            if role == "fixer":
                return {"rerun": True, "commit": c1, "why": "no code fault; rerun fresh judge on BAR_BAD"}
            raise AssertionError("unexpected role %s" % role)

        fc = FakeClaude(tdir, handle)
        verdict, _ = _run_cycle_with_fake(clone, c1, store, fc)
        loop = verdict.get("loop") or {}
        check("2a: open exit settled by rerun (no edit) lets fresh judge validate to PASS",
              verdict.get("verdict") == "PASS" and loop.get("cause") == "validated"
              and verdict.get("commit") == c1,
              (verdict.get("verdict"), loop))
        check("2b: cycle_evidence exists and read_exit is met after rerun settlement",
              bool(verdict.get("cycle_evidence"))
              and M.read_exit(clone, MOD, 1, tt=tt).get("state") == "met",
              (verdict.get("cycle_evidence"), M.read_exit(clone, MOD, 1, tt=tt)))
    finally:
        shutil.rmtree(top, ignore_errors=True)


def t_open_exit_rerun_circle_stops_as_circle_not_real_stop():
    top, clone, c1, _tt = make_bare_and_clone(with_live_bar=False)
    store = os.path.join(top, "store")
    tdir = os.path.join(top, "transcripts")
    os.makedirs(store, exist_ok=True)
    lane1_round = [0]

    try:
        def handle(role, _prompt, _cwd, _argv, _n):
            if role == "prepare":
                return "READY"
            if role == "lane1":
                lane1_round[0] += 1
                # Different row id on round 2 for the same bar on the same commit -> still a circle!
                rid = "N-no-setting-named" if lane1_round[0] == 1 else "N2-no-setting-named"
                rows = [{"id": rid, "bars": ["BAR_BAD"], "kind": "not_kernel", "verdict": "UNSETTLED",
                         "cases": 1, "detail": "still unsettled"}]
                if lane1_round[0] == 1:
                    rows.insert(0, {"id": "K1-ok", "bars": ["BAR_OK"], "kind": "kernel", "verdict": "PASS",
                                    "cases": 1, "detail": "ok"})
                return {"lane1_rows": rows}
            if role == "lane2":
                passed = [{"clause": "BAR_BAD", "evidence": ["src/RimMandrake/%s/Source/BadKernel.cs" % MOD]}]
                reruns = [{"test": "T_BAD", "command": "python3 selftest_bad.py", "rc": 0, "result": "PASS"}]
                if lane1_round[0] == 1:
                    passed.insert(0, {"clause": "BAR_OK", "evidence": ["src/RimMandrake/%s/Source/OkKernel.cs" % MOD]})
                    reruns.insert(0, {"test": "T_OK", "command": "python3 selftest_ok.py", "rc": 0, "result": "PASS"})
                return {
                    "verdict": "PASS",
                    "passed": passed,
                    "refusals": [],
                    "blind_receipt": {
                        "reruns": reruns, "faults": [], "tests_edited": [],
                        "planted_results": [{"id": "P1", "caught": True, "tree_clean_after": True}],
                    },
                }
            if role == "fixer":
                return {"rerun": True, "commit": c1, "why": "trying rerun"}
            raise AssertionError("unexpected role %s" % role)

        fc = FakeClaude(tdir, handle)
        verdict, _ = _run_cycle_with_fake(clone, c1, store, fc)
        loop = verdict.get("loop") or {}
        check("3: repeated open exit on same bar & commit after rerun stops as circle (not real_stop, no infinite loop)",
              verdict.get("verdict") == "STOPPED" and loop.get("cause") == "circle"
              and bool(loop.get("needs_conductor")) and lane1_round[0] == 2,
              (verdict.get("verdict"), loop, lane1_round[0]))
    finally:
        shutil.rmtree(top, ignore_errors=True)


def t_open_exit_direct_verify_still_raises_refused_for_calibration():
    top, clone, c1, tt = make_bare_and_clone(with_live_bar=False)
    try:
        lane1 = [
            {"id": "K1-ok", "bars": ["BAR_OK"], "kind": "kernel", "verdict": "PASS", "cases": 1, "detail": "ok"},
            {"id": "K2-bad", "bars": ["BAR_BAD"], "kind": "kernel", "verdict": "FAIL", "cases": 1, "detail": "failed"},
        ]
        receipt = {
            "reruns": [
                {"test": "T_OK", "command": "python3 selftest_ok.py", "rc": 0, "result": "PASS"},
                {"test": "T_BAD", "command": "python3 selftest_bad.py", "rc": 0, "result": "PASS"},
            ],
            "faults": [], "tests_edited": [],
            "planted_results": [{"id": "P1", "caught": True, "tree_clean_after": True}],
        }
        raised = None
        try:
            JB.verify_cycle_evidence(clone, MOD, 1, c1, tt, lane1, receipt)
        except JB.Refused as exc:
            raised = exc
        check("4: direct verify_cycle_evidence raises Refused starting with 'blind stage exit is open:'",
              raised is not None and str(raised).startswith("blind stage exit is open:")
              and hasattr(raised, "unmet_lane1") and [r["id"] for r in raised.unmet_lane1] == ["K2-bad"],
              (type(raised), str(raised), getattr(raised, "unmet_lane1", None)))
    finally:
        shutil.rmtree(top, ignore_errors=True)


def t_scope_never_skips_refused_unsettled_or_open_exit_rows():
    top, clone, c1, _tt = make_bare_and_clone(with_live_bar=False)
    try:
        def seal_row(rec):
            rec = dict(rec)
            rec.setdefault("sealed", True)
            rec.setdefault("void", False)
            rec["seal_sha256"] = JB._seal_digest(rec)
            p = os.path.join(clone, "design", "concepts", MOD, JB.SEALED_REL)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec, sort_keys=True) + "\n")

        # Pass both bars at c1
        seal_row({
            "look_id": "LOOK-PASS-1", "mod": MOD, "version": "0.1.0", "kind": "blind_round", "commit": c1,
            "scope": ["BAR_OK", "BAR_BAD"], "verdict": "PASS",
            "passed": [{"clause": "BAR_OK"}, {"clause": "BAR_BAD"}], "refusals": [],
        })
        # Later look marks BAR_BAD as could_not_look (unsettled)
        seal_row({
            "look_id": "LOOK-CNL-2", "mod": MOD, "version": "0.1.0", "kind": "blind_round", "commit": c1,
            "scope": ["BAR_BAD"], "verdict": "COULD NOT LOOK",
            "passed": [], "refusals": [],
            "could_not_look": [{"clause": "BAR_BAD", "why": "missing fixture"}],
        })
        _, owed_cnl, _ = JB.look_inputs(clone, MOD, "blind_round", c1)
        check("5a: could_not_look clears earlier PASS so BAR_BAD stays owed while BAR_OK is skipped",
              owed_cnl == ["BAR_BAD"], owed_cnl)

        # Pass BAR_BAD again, then mark BAR_BAD bar_flawed
        seal_row({
            "look_id": "LOOK-PASS-3", "mod": MOD, "version": "0.1.0", "kind": "blind_round", "commit": c1,
            "scope": ["BAR_BAD"], "verdict": "PASS",
            "passed": [{"clause": "BAR_BAD"}], "refusals": [],
        })
        seal_row({
            "look_id": "LOOK-FLAW-4", "mod": MOD, "version": "0.1.0", "kind": "blind_round", "commit": c1,
            "scope": ["BAR_BAD"], "verdict": "BAR FLAWED",
            "passed": [], "refusals": [],
            "bar_flawed": [{"clause": "BAR_BAD", "criterion_verdict": "flawed", "why": "ambiguous"}],
        })
        _, owed_flaw, _ = JB.look_inputs(clone, MOD, "blind_round", c1)
        check("5b: bar_flawed clears earlier PASS so BAR_BAD stays owed",
              owed_flaw == ["BAR_BAD"], owed_flaw)

        seal_row({
            "look_id": "LOOK-PASS-5", "mod": MOD, "version": "0.1.0", "kind": "blind_round", "commit": c1,
            "scope": ["BAR_BAD"], "verdict": "PASS", "passed": [{"clause": "BAR_BAD"}], "refusals": [],
        })
        _, owed_pass, _ = JB.look_inputs(clone, MOD, "blind_round", c1)
        check("5c: fresh PASS settles BAR_BAD before the open exit", owed_pass == [], owed_pass)
        seal_row({
            "look_id": "LOOK-EXIT-6", "mod": MOD, "version": "0.1.0", "kind": "blind_round", "commit": c1,
            "scope": ["BAR_BAD"], "verdict": "REFUSE", "passed": [], "refusals": [],
            "open_exit": True, "open_exit_items": ["BAR_BAD"],
        })
        _, owed_exit, _ = JB.look_inputs(clone, MOD, "blind_round", c1)
        check("5d: open_exit_items clears earlier PASS so BAR_BAD stays owed",
              owed_exit == ["BAR_BAD"], owed_exit)
    finally:
        shutil.rmtree(top, ignore_errors=True)


def main():
    t_open_exit_on_unmet_lane1_hands_rows_to_loop_and_repairs_test_first()
    t_open_exit_on_unsettled_offline_row_can_rerun_then_fresh_judge_validates()
    t_open_exit_rerun_circle_stops_as_circle_not_real_stop()
    t_open_exit_direct_verify_still_raises_refused_for_calibration()
    t_scope_never_skips_refused_unsettled_or_open_exit_rows()
    print("%d FAILED: %s" % (len(FAILS), ", ".join(FAILS)) if FAILS else "ALL PASSED")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
