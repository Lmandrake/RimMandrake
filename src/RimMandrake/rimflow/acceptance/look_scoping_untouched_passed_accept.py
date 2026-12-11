#!/usr/bin/env python3
"""Acceptance test for RIMMANDRAKE_FIX_LOOK_SCOPING_UNTOUCHED_PASSED_ITEMS.

Verifies both look scope computation (`judge_beside.py` + `maturation.py`) and the look over-measure
detector (`overmeasure.py`):
1. `judge_beside.look_inputs` excludes untouched line items passed by an earlier valid sealed look of the
   same kind (`blind_round`, `live_game`), re-includes them when touched (or when deployed build / mod list
   changes for picture looks), ignores unsealed/voided looks, clears a pass on a newer REFUSE, and does not
   let an earlier version's blind_round pass skip a bar that is new/changed in the new version's round.
2. When a follow-up `blind_round --cycle N` look scopes only the remaining owed bar(s) and passes them,
   `verify_cycle_evidence` and `maturation.read_exit` accept the cycle exit using the untouched earlier
   sealed blind_round pass for the skipped bar(s), and still refuse if a skipped bar was touched.
3. `overmeasure.disk_looks` ignores earlier-version rows in the shared `version/judge_looks/verdicts.jsonl`
   as current-version looks (preventing the Ignition 0.2.0 false positive on 0.1.0 looks), and
   `_apply_verdict_to_prior` extracts clause ids from dict entries in `rec["passed"]`.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "Utils"))

import judge_beside as JB  # noqa: E402
import maturation as M  # noqa: E402
import overmeasure as OM  # noqa: E402
import time_budget  # noqa: E402

MOD = "LookScopeMod"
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


def seal_row(root, mod, rec):
    rec = dict(rec)
    rec.setdefault("sealed", True)
    rec.setdefault("void", False)
    rec["seal_sha256"] = JB._seal_digest(rec)
    p = os.path.join(root, "design", "concepts", mod, JB.SEALED_REL)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, sort_keys=True) + "\n")
    return rec


def make_repo(version="0.1.0", live_bars=False):
    root = tempfile.mkdtemp(prefix="look_scope_accept_")
    git(root, "init", "-q")
    git(root, "config", "user.email", "accept@example.invalid")
    git(root, "config", "user.name", "Accept")
    base = "design/concepts/%s/version/" % MOD
    proves = "6" if live_bars else "4-5"
    stage = "6" if live_bars else "4"
    tt = {
        "version": version,
        "tests": {
            "T_A": {"id": "T_A", "kind": "live" if live_bars else "offline", "stage": stage,
                    "command": "python3 a.py", "reads": ["src/RimMandrake/%s/a.cs" % MOD]},
            "T_B": {"id": "T_B", "kind": "live" if live_bars else "offline", "stage": stage,
                    "command": "python3 b.py", "reads": ["src/RimMandrake/%s/b.cs" % MOD]},
        },
        "bars": [
            {"id": "BAR_A", "text": "bar A holds", "proves_at": proves, "decides": ["T_A"]},
            {"id": "BAR_B", "text": "bar B holds", "proves_at": proves, "decides": ["T_B"]},
        ],
    }
    commit_file(root, "src/RimMandrake/%s/a.cs" % MOD, "class A { int v = 1; }\n", "init a")
    commit_file(root, "src/RimMandrake/%s/b.cs" % MOD, "class B { int v = 1; }\n", "init b")
    commit_file(root, base + "VERSION.json", json.dumps({"version": version, "state": "locked"}), "version")
    commit_file(root, base + "stage_record.json", json.dumps({
        "mod": MOD, "version": version, "stage": "blind_challenge", "cycles": {"total": 1, "visit": 0}, "moves": [],
    }), "stage_record")
    c1 = commit_file(root, base + "test_table.json", json.dumps(tt), "test_table")
    return root, c1, tt


def t_blind_round_skips_untouched_earlier_pass():
    root, c1, _ = make_repo("0.1.0", live_bars=False)
    try:
        # 1. Sealed REFUSE at c1 passing BAR_A (dict entry, as real judge_beside seals it) and refusing BAR_B
        seal_row(root, MOD, {
            "look_id": "LOOK-1", "mod": MOD, "version": "0.1.0", "kind": "blind_round", "commit": c1,
            "scope": ["BAR_A", "BAR_B"], "verdict": "REFUSE",
            "passed": [{"clause": "BAR_A", "evidence": ["src/RimMandrake/%s/a.cs" % MOD]}],
            "refusals": [{"clause": "BAR_B", "key": {"line_item": "BAR_B", "target_id": "b.cs", "fault_class": "wrong"}}],
        })
        c2 = commit_file(root, "src/RimMandrake/%s/b.cs" % MOD, "class B { int v = 2; }\n", "fix b only")
        _, owed_c2, _ = JB.look_inputs(root, MOD, "blind_round", c2)
        check("blind_round: untouched passed BAR_A is skipped at c2", owed_c2 == ["BAR_B"], owed_c2)

        # 2. Touching a.cs makes BAR_A owed again
        c3 = commit_file(root, "src/RimMandrake/%s/a.cs" % MOD, "class A { int v = 2; }\n", "touch a")
        _, owed_c3, _ = JB.look_inputs(root, MOD, "blind_round", c3)
        check("blind_round: touched BAR_A is owed again at c3", owed_c3 == ["BAR_A", "BAR_B"], owed_c3)

        # 3. Newer REFUSE on BAR_A clears earlier PASS even on unchanged files
        seal_row(root, MOD, {
            "look_id": "LOOK-2", "mod": MOD, "version": "0.1.0", "kind": "blind_round", "commit": c2,
            "scope": ["BAR_A"], "verdict": "REFUSE", "passed": [],
            "refusals": [{"clause": "BAR_A", "key": {"line_item": "BAR_A", "target_id": "a.cs", "fault_class": "wrong"}}],
        })
        _, owed_after_refuse, _ = JB.look_inputs(root, MOD, "blind_round", c2)
        check("blind_round: newer REFUSE clears earlier PASS", owed_after_refuse == ["BAR_A", "BAR_B"], owed_after_refuse)

        # 4. Unsealed or voided PASS never skips BAR_A
        p = os.path.join(root, "design", "concepts", MOD, JB.SEALED_REL)
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(json.dumps({
                "look_id": "LOOK-FORGED", "mod": MOD, "version": "0.1.0", "kind": "blind_round", "commit": c1,
                "scope": ["BAR_A"], "verdict": "PASS", "passed": [{"clause": "BAR_A"}],
                "refusals": [], "sealed": True, "void": False, "seal_sha256": "0" * 64,
            }) + "\n")
        seal_row(root, MOD, {
            "look_id": "LOOK-VOID", "mod": MOD, "version": "0.1.0", "kind": "blind_round", "commit": c1,
            "scope": ["BAR_A"], "verdict": "PASS", "passed": [{"clause": "BAR_A"}],
            "refusals": [], "void": True,
        })
        unsealed = seal_row(root, MOD, {
            "look_id": "LOOK-UNSEALED", "mod": MOD, "version": "0.1.0", "kind": "blind_round", "commit": c1,
            "scope": ["BAR_A"], "verdict": "PASS", "passed": [{"clause": "BAR_A"}],
            "refusals": [], "sealed": False,
        })
        check("blind_round: a matching digest does not seal an unsealed PASS", not JB.valid_seal(unsealed), unsealed)
        _, owed_bad, _ = JB.look_inputs(root, MOD, "blind_round", c2)
        check("blind_round: forged, voided or unsealed PASS never skips", owed_bad == ["BAR_A", "BAR_B"], owed_bad)
    finally:
        shutil.rmtree(root, ignore_errors=True)


def t_live_game_skips_same_build_and_rescopes_new_build():
    root, c1, _ = make_repo("0.1.0", live_bars=True)
    try:
        seal_row(root, MOD, {
            "look_id": "LOOK-LIVE-1", "mod": MOD, "version": "0.1.0", "kind": "live_game", "commit": c1,
            "loaded_build": "sha256:build1", "mod_list_hash": "sha256:ml1",
            "scope": ["BAR_A", "BAR_B"], "verdict": "REFUSE",
            "passed": [{"clause": "BAR_A", "evidence": ["station.png"]}],
            "refusals": [{"clause": "BAR_B", "key": {"line_item": "BAR_B", "target_id": "st", "fault_class": "wrong"}}],
        })
        c2 = commit_file(root, "src/RimMandrake/%s/b.cs" % MOD, "class B { int v = 2; }\n", "fix b")
        try:
            _, same_b, _ = JB.look_inputs(root, MOD, "live_game", c2,
                                          current_build="sha256:build1", mod_list_hash="sha256:ml1")
            _, new_b, _ = JB.look_inputs(root, MOD, "live_game", c2,
                                         current_build="sha256:build2", mod_list_hash="sha256:ml1")
            _, new_ml, _ = JB.look_inputs(root, MOD, "live_game", c2,
                                          current_build="sha256:build1", mod_list_hash="sha256:ml2")
        except TypeError as exc:
            check("live_game: look_inputs accepts current_build and mod_list_hash", False, exc)
            return
        check("live_game: same deployed build & mod list skips passed BAR_A", same_b == ["BAR_B"], same_b)
        check("live_game: changed deployed build re-owes BAR_A", new_b == ["BAR_A", "BAR_B"], new_b)
        check("live_game: changed mod_list_hash re-owes BAR_A", new_ml == ["BAR_A", "BAR_B"], new_ml)
    finally:
        shutil.rmtree(root, ignore_errors=True)


def t_blind_cycle_exit_accepts_untouched_prior_pass_and_refuses_touched():
    root, c1, tt = make_repo("0.1.0", live_bars=False)
    try:
        seal_row(root, MOD, {
            "look_id": "LOOK-C1-1", "mod": MOD, "version": "0.1.0", "kind": "blind_round", "commit": c1,
            "scope": ["BAR_A", "BAR_B"], "verdict": "REFUSE",
            "passed": [{"clause": "BAR_A", "evidence": ["src/RimMandrake/%s/a.cs" % MOD]}],
            "refusals": [{"clause": "BAR_B", "key": {"line_item": "BAR_B", "target_id": "b.cs", "fault_class": "wrong"}}],
        })
        c2 = commit_file(root, "src/RimMandrake/%s/b.cs" % MOD, "class B { int v = 2; }\n", "fix b only")
        lane1 = [{"id": "p_b", "bars": ["BAR_B"], "kind": "check", "verdict": "PASS", "cases": 1, "detail": "ok"}]
        receipt_b_only = {
            "reruns": [{"test": "T_B", "command": "python3 b.py", "rc": 0, "result": "PASS"}],
            "faults": [], "tests_edited": [],
            "planted_results": [{"id": "pf_b", "caught": True, "tree_clean_after": True}],
        }
        err_ok = ""
        try:
            JB.verify_cycle_evidence(root, MOD, 1, c2, tt, lane1, receipt_b_only)
        except Exception as e:
            err_ok = "%s: %s" % (type(e).__name__, e)
        ex = M.read_exit(root, MOD, 1, tt=tt) if not err_ok else {"state": "err", "why": [err_ok]}
        check("blind_cycle: exit met when BAR_A passed earlier & untouched and BAR_B rerun passes",
              not err_ok and ex.get("state") == "met", (err_ok, ex))

        # Now touch a.cs at c3 -> cycle 2 with only T_B in reruns MUST be refused (BAR_A was touched!)
        c3 = commit_file(root, "src/RimMandrake/%s/a.cs" % MOD, "class A { int v = 3; }\n", "touch a")
        refused_touched = False
        try:
            JB.verify_cycle_evidence(root, MOD, 2, c3, tt, lane1, receipt_b_only)
        except JB.Refused as e:
            refused_touched = "T_A" in str(e)
        check("blind_cycle: exit refused when earlier-passed BAR_A was touched since its pass",
              refused_touched, refused_touched)

        # Explicit FAIL row for prior-passed BAR_A at untouched c2 must NEVER be excused by prior_passed
        receipt_fail_a = {
            "reruns": [
                {"test": "T_A", "command": "python3 a.py", "rc": 1, "result": "FAIL"},
                {"test": "T_B", "command": "python3 b.py", "rc": 0, "result": "PASS"},
            ],
            "faults": [], "tests_edited": [],
            "planted_results": [{"id": "pf_b", "caught": True, "tree_clean_after": True}],
        }
        refused_fail_a = False
        got_fail_a = "accepted"
        try:
            JB.verify_cycle_evidence(root, MOD, 3, c2, tt, lane1, receipt_fail_a)
        except JB.Refused as e:
            refused_fail_a = "T_A" in str(e) and "FAIL" in str(e)
            got_fail_a = str(e)
        check("blind_cycle: explicit FAIL rerun row on prior-passed BAR_A is refused",
              refused_fail_a, got_fail_a)
    finally:
        shutil.rmtree(root, ignore_errors=True)

    # All offline bars passed earlier & untouched, follow-up cycle scopes only a live bar -> empty planted_results is met
    root_mix, c1_mix, tt_mix = make_repo("0.1.0", live_bars=False)
    try:
        base = "design/concepts/%s/version/" % MOD
        tt_mix["tests"]["T_B"]["kind"] = "live"
        tt_mix["tests"]["T_B"]["stage"] = "6"
        tt_mix["bars"][1]["proves_at"] = "6"
        c1_mix = commit_file(root_mix, base + "test_table.json", json.dumps(tt_mix), "mix offline+live")
        seal_row(root_mix, MOD, {
            "look_id": "LOOK-MIX-1", "mod": MOD, "version": "0.1.0", "kind": "blind_round", "commit": c1_mix,
            "scope": ["BAR_A", "BAR_B"], "verdict": "REFUSE",
            "passed": [{"clause": "BAR_A", "evidence": ["src/RimMandrake/%s/a.cs" % MOD]}],
            "refusals": [{"clause": "BAR_B", "key": {"line_item": "BAR_B", "target_id": "b.cs", "fault_class": "wrong"}}],
        })
        c2_mix = commit_file(root_mix, "src/RimMandrake/%s/b.cs" % MOD, "class B { int v = 2; }\n", "fix live b only")
        lane1_mix = [{"id": "p_b", "bars": ["BAR_B"], "kind": "not_kernel", "verdict": "UNSETTLED",
                      "cases": 1, "detail": "game-only"}]
        receipt_live_only = {"reruns": [], "faults": [], "tests_edited": [], "planted_results": []}
        err_mix = ""
        try:
            JB.verify_cycle_evidence(root_mix, MOD, 1, c2_mix, tt_mix, lane1_mix, receipt_live_only)
        except Exception as e:  # noqa: BLE001
            err_mix = "%s: %s" % (type(e).__name__, e)
        ex_mix = M.read_exit(root_mix, MOD, 1, tt=tt_mix) if not err_mix else {"state": "err", "why": [err_mix]}
        check("blind_cycle: exit met with empty planted_results when all offline bars are carried untouched",
              not err_mix and ex_mix.get("state") == "met", (err_mix, ex_mix))
    finally:
        shutil.rmtree(root_mix, ignore_errors=True)


def t_remediation_keeps_passed_bar_text_after_first_seal():
    """After run_card_remediation seals Look 1 (which passed BAR_A and refused BAR_B), the bars map passed
    into run_judge_loop must still hold BAR_A so a later neutral read on BAR_A never KeyErrors."""
    from unittest.mock import patch

    root, c1, _ = make_repo("0.1.0", live_bars=False)
    try:
        git(root, "update-ref", "refs/remotes/origin/main", c1)
        captured_bars = {}

        def fake_prepare(*_a, **_kw):
            return {"session_id": "prep-1", "model": "opus", "transcript": "", "transcript_sha256": ""}

        def fake_inspect(pin, _prep, _room, _scope):
            return seal_row(root, MOD, {
                "look_id": "LOOK-REM-1", "mod": MOD, "version": "0.1.0", "kind": "blind_round", "commit": pin,
                "scope": ["BAR_A", "BAR_B"], "verdict": "REFUSE", "starts_fix": True,
                "passed": [{"clause": "BAR_A", "evidence": ["src/RimMandrake/%s/a.cs" % MOD]}],
                "refusals": [{"clause": "BAR_B", "key": {"line_item": "BAR_B", "target_id": "b.cs", "fault_class": "wrong"}}],
            })

        def fake_loop(_root, _mod, _kind, _commit, _scope, _room, _role, bars, _judge, **_kw):
            captured_bars.update(bars)
            return {"stopped": False, "needs_conductor": [], "alarms": [], "neutral_reads": []}

        store = tempfile.mkdtemp(prefix="look_rem_store_")
        try:
            with patch.object(JB, "prepare", fake_prepare), \
                 patch.object(JB, "run_judge_loop", fake_loop), \
                 patch.dict(os.environ, {"RM_CARDS_LOOK_STORE": store}):
                JB.run_card_remediation(root, MOD, "blind_round", c1, "opus", lambda *a, **k: None, fake_inspect,
                                        fixer_clone=root)
        finally:
            shutil.rmtree(store, ignore_errors=True)
        check("blind_round: remediation keeps first-look passed BAR_A in bars map",
              "BAR_A" in captured_bars and "BAR_B" in captured_bars, sorted(captured_bars))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def t_blind_round_cross_version_isolation():
    root, c1, tt1 = make_repo("0.1.0", live_bars=False)
    orig_tag_show = M._tag_show
    try:
        git(root, "tag", "mod/%s/v0.1.0" % MOD, c1)
        M._tag_show = lambda rev, path: git(root, "show", "%s:%s" % (rev, path))
        seal_row(root, MOD, {
            "look_id": "LOOK-V1", "mod": MOD, "version": "0.1.0", "kind": "blind_round", "commit": c1,
            "scope": ["BAR_A", "BAR_B"], "verdict": "PASS",
            "passed": [{"clause": "BAR_A"}, {"clause": "BAR_B"}], "refusals": [],
        })
        base = "design/concepts/%s/version/" % MOD
        tt2 = json.loads(json.dumps(tt1))
        tt2["version"] = "0.2.0"
        tt2["tests"]["T_A"]["command"] = "python3 a.py --v2"
        commit_file(root, base + "VERSION.json", json.dumps({"version": "0.2.0", "state": "locked"}), "v0.2.0")
        commit_file(root, base + "stage_record.json", json.dumps({
            "mod": MOD, "version": "0.2.0", "stage": "blind_challenge",
            "seeded": {"from_version": "0.1.0"}, "cycles": {"total": 1, "visit": 0}, "moves": [],
        }), "v0.2.0 record")
        commit_file(root, base + "passes/0.1.0.json", json.dumps({
            "mod": MOD, "version": "0.1.0", "commit": c1, "build": {"mod_sha": c1[:10]},
            "bars": {"locked": ["BAR_A", "BAR_B"]},
        }), "pass 0.1.0")
        c2 = commit_file(root, base + "test_table.json", json.dumps(tt2), "v0.2.0 table")
        _, owed, _ = JB.look_inputs(root, MOD, "blind_round", c2)
        check("blind_round: 0.1.0 blind PASS does not skip BAR_A whose check changed in 0.2.0",
              owed == ["BAR_A"], owed)
    finally:
        M._tag_show = orig_tag_show
        shutil.rmtree(root, ignore_errors=True)


def t_overmeasure_version_filter_and_dict_passed():
    root, c1, _ = make_repo("0.2.0", live_bars=False)
    try:
        base = "design/concepts/%s/version/" % MOD
        # passes/0.1.0.json covers ONLY BAR_WALK_ONLY (not BAR_A), so BAR_A's prior pass comes ONLY from LOOK-020-1
        commit_file(root, base + "passes/0.1.0.json", json.dumps({
            "mod": MOD, "version": "0.1.0", "commit": c1, "build": {"mod_sha": c1[:10]},
            "bars": {"locked": ["BAR_WALK_ONLY"]},
        }), "pass 0.1.0")
        # 1. An 0.1.0 live_game look sitting in shared verdicts.jsonl must NOT be judged as a 0.2.0 look
        seal_row(root, MOD, {
            "look_id": "LOOK-OLD-010", "mod": MOD, "version": "0.1.0", "kind": "live_game", "commit": c1,
            "loaded_build": "sha256:old", "mod_list_hash": "sha256:ml",
            "scope": ["BAR_WALK_ONLY"], "verdict": "PASS",
            "passed": [{"clause": "BAR_WALK_ONLY", "evidence": ["x.png"]}], "refusals": [],
        })
        looks_v2 = OM.disk_looks(root, MOD, "0.2.0")
        check("overmeasure: 0.1.0 look in verdicts.jsonl is not emitted for 0.2.0",
              [l["look_id"] for l in looks_v2] == [], [l["look_id"] for l in looks_v2])

        # 2. Dict entries in rec["passed"] are extracted so a re-scoped untouched bar in 0.2.0 IS flagged OVER
        seal_row(root, MOD, {
            "look_id": "LOOK-020-1", "mod": MOD, "version": "0.2.0", "kind": "blind_round", "commit": c1,
            "scope": ["BAR_A", "BAR_B"], "verdict": "REFUSE",
            "passed": [{"clause": "BAR_A", "evidence": ["src/RimMandrake/%s/a.cs" % MOD]}],
            "refusals": [{"clause": "BAR_B", "key": {"line_item": "BAR_B", "target_id": "b.cs", "fault_class": "wrong"}}],
        })
        c2 = commit_file(root, "src/RimMandrake/%s/b.cs" % MOD, "class B { int v = 2; }\n", "fix b only")
        seal_row(root, MOD, {
            "look_id": "LOOK-020-2", "mod": MOD, "version": "0.2.0", "kind": "blind_round", "commit": c2,
            "scope": ["BAR_A", "BAR_B"], "verdict": "PASS",
            "passed": [{"clause": "BAR_A"}, {"clause": "BAR_B"}], "refusals": [],
        })
        looks_v2 = OM.disk_looks(root, MOD, "0.2.0")
        lk2 = next(l for l in looks_v2 if l["look_id"] == "LOOK-020-2")
        res = OM.judge_look(lk2["scope"], lk2["prior_passes"], lk2["relate"],
                            walk_passes=lk2["walk_passes"], owed=lk2["owed"])
        check("overmeasure: dict rec['passed'] is parsed and flags untouched re-scoped BAR_A as OVER",
              res["over"] == ["BAR_A"], res)
    finally:
        shutil.rmtree(root, ignore_errors=True)


def t_shared_entry_file_unrelated_change_is_untouched():
    """Ignition 0.2.0 look LOOK-Ignition-blind_round-1-7542cf (2026-12-07): a live scene's `file` is the shared
    validation.py (with an `entry`); an unrelated function of that file changed (About.xml name check). Scope read the
    whole file as touched and listed 5 bars that overmeasure's relation read as untouched. Scope and measure must agree."""
    root, c1, tt = make_repo("0.2.0", live_bars=False)
    try:
        prefix = "src/RimMandrake/%s/" % MOD
        val = ("def sc_a():\n    return 'a'\n\n\ndef sc_b():\n    return 'b'\n\n\n"
               "def static_checks():\n    return 'name1'\n")
        commit_file(root, prefix + "validation.py", val, "validation")
        for tid, ent in (("T_A", "sc_a"), ("T_B", "sc_b")):
            tt["tests"][tid]["file"] = prefix + "validation.py"
            tt["tests"][tid]["entry"] = ent
        base = "design/concepts/%s/version/" % MOD
        c1 = commit_file(root, base + "test_table.json", json.dumps(tt), "entries in validation.py")
        seal_row(root, MOD, {
            "look_id": "LOOK-SHARED-1", "mod": MOD, "version": "0.2.0", "kind": "blind_round", "commit": c1,
            "scope": ["BAR_A", "BAR_B"], "verdict": "REFUSE",
            "passed": [{"clause": "BAR_A"}],
            "refusals": [{"clause": "BAR_B", "key": {"line_item": "BAR_B", "target_id": "b.cs", "fault_class": "wrong"}}],
        })
        c2 = commit_file(root, prefix + "validation.py", val.replace("name1", "name2"), "unrelated function")
        owed, over = _scope_vs_measure(root, "LOOK-SHARED-2", c2, version="0.2.0")
        check("blind_round: unrelated change in the shared entry file leaves passed BAR_A out of scope",
              owed == ["BAR_B"] and over == ["BAR_A"], (owed, over))
        c3 = commit_file(root, prefix + "validation.py", val.replace("name1", "name2").replace("'a'", "'a2'"),
                         "the entry of BAR_A")
        owed3, over3 = _scope_vs_measure(root, "LOOK-SHARED-3", c3, version="0.2.0")
        check("blind_round: a change in BAR_A's own entry owes BAR_A again",
              owed3 == ["BAR_A", "BAR_B"] and over3 == [], (owed3, over3))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def _scope_vs_measure(root, look_id, commit, version="0.1.0"):
    """-> (owed by the scope at `commit`, OVER by overmeasure for a look at `commit` that took every bar). The look's
    scope and the over-measure detector read one relation when OVER is exactly the passed bars that the scope leaves
    out: a bar the scope owes is never OVER, and a passed bar the scope leaves out is OVER when a look takes it."""
    _, owed, _ = JB.look_inputs(root, MOD, "blind_round", commit)
    seal_row(root, MOD, {
        "look_id": look_id, "mod": MOD, "version": version, "kind": "blind_round", "commit": commit,
        "scope": ["BAR_A", "BAR_B"], "verdict": "COULD NOT LOOK", "passed": [], "refusals": [],
    })
    lk = next(l for l in OM.disk_looks(root, MOD, version) if l["look_id"] == look_id)
    res = OM.judge_look(lk["scope"], lk["prior_passes"], lk["relate"], walk_passes=lk["walk_passes"], owed=lk["owed"])
    # take the look row off again: a COULD NOT LOOK row is no verdict, but keep the fixture's history plain
    p = os.path.join(root, "design", "concepts", MOD, JB.SEALED_REL)
    with open(p, encoding="utf-8") as fh:
        rows = [ln for ln in fh if look_id not in ln]
    with open(p, "w", encoding="utf-8") as fh:
        fh.writelines(rows)
    return sorted(owed), sorted(res["over"])


def t_bar_source_other_bar_text_change_is_untouched():
    """DirectSun 0.1.0 look LOOK-DirectSun-blind_round-1-387495 (2026-12-11): every bar names record.json as its
    source; commit 8fb7f8ba51 repaired the text of two bars (inv_settings, inv_shade_haze) in that file. Scope read the
    whole record.json as touched and took 12 passed bars that overmeasure read as untouched. A bar is touched by its own
    node in its source file, never by another bar's node; overmeasure reads the same node, so a change of a bar's own
    text owes that bar a look and is never OVER. Scope and measure agree on every planted change."""
    root, c1, tt = make_repo("0.1.0", live_bars=False)
    try:
        base = "design/concepts/%s/" % MOD
        rec = {"decisions": [], "inventory": [{"id": "BAR_A", "what": "bar A holds", "impl": "present"},
                                              {"id": "BAR_B", "what": "bar B holds", "impl": "present"}]}
        commit_file(root, base + "record.json", json.dumps(rec, indent=1), "record")
        for bar in tt["bars"]:
            bar["source"] = "record.json"
        c1 = commit_file(root, base + "version/test_table.json", json.dumps(tt), "bars sourced from record.json")
        seal_row(root, MOD, {
            "look_id": "LOOK-SRC-1", "mod": MOD, "version": "0.1.0", "kind": "blind_round", "commit": c1,
            "scope": ["BAR_A", "BAR_B"], "verdict": "REFUSE",
            "passed": [{"clause": "BAR_A"}],
            "bar_flawed": [{"clause": "BAR_B"}],
        })
        rec["inventory"][1]["what"] = "bar B holds, repaired"
        rec["decisions"].append({"id": "d_repair", "what": "the text of BAR_B repaired"})
        c2 = commit_file(root, base + "record.json", json.dumps(rec, indent=1), "BAR_B text repaired")
        owed, over = _scope_vs_measure(root, "LOOK-SRC-2", c2)
        check("blind_round: another bar's text change in the shared record.json leaves passed BAR_A out of scope",
              owed == ["BAR_B"], owed)
        check("scope and overmeasure agree on another bar's text change (BAR_A left out, and OVER when taken)",
              owed == ["BAR_B"] and over == ["BAR_A"], (owed, over))
        rec["inventory"][0]["what"] = "bar A holds, sharper"
        c3 = commit_file(root, base + "record.json", json.dumps(rec, indent=1), "BAR_A text changed")
        owed3, over3 = _scope_vs_measure(root, "LOOK-SRC-3", c3)
        check("blind_round: a change of BAR_A's own text owes BAR_A again", owed3 == ["BAR_A", "BAR_B"], owed3)
        check("scope and overmeasure agree on a bar's own text change (BAR_A owed, not OVER)",
              owed3 == ["BAR_A", "BAR_B"] and over3 == [], (owed3, over3))
        c4 = commit_file(root, "src/RimMandrake/%s/b.cs" % MOD, "class B { int v = 9; }\n", "b.cs only")
        seal_row(root, MOD, {
            "look_id": "LOOK-SRC-4", "mod": MOD, "version": "0.1.0", "kind": "blind_round", "commit": c3,
            "scope": ["BAR_A", "BAR_B"], "verdict": "REFUSE", "passed": [{"clause": "BAR_A"}],
            "bar_flawed": [{"clause": "BAR_B"}],
        })
        owed4, over4 = _scope_vs_measure(root, "LOOK-SRC-5", c4)
        check("scope and overmeasure agree on a code change only BAR_B reads (BAR_A left out, and OVER when taken)",
              owed4 == ["BAR_B"] and over4 == ["BAR_A"], (owed4, over4))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def t_overmeasure_repaired_check_reads_the_exit_rule():
    """GimmeSomeSlack 0.4.0 look LOOK-GimmeSomeSlack-repaired_check-1-2aafb7 (2026-12-10): the REFUSE look f4b7b6 on the
    same commit listed sc_wire_jobs_live as passed, and overmeasure took that clause as an earlier pass and called the
    PASS look 2aafb7 OVER. The exit rule (judge_beside.repaired_check_row_counts) counts a builder-repaired check only
    after a sealed PASS repaired_check look with both readings, so 2aafb7 was owed. A second PASS look on the same check
    and commit stays OVER (Ignition 0.2.0 looks d3b95e and b8e445 after 451de0), and the look's items are check ids, which
    the relation must read (never 'unreadable' because a check is not a bar)."""
    root, c1, _ = make_repo("0.1.0", live_bars=False)
    try:
        def look(lid, verdict, scope, passed, both=None):
            rec = {"look_id": lid, "mod": MOD, "version": "0.1.0", "kind": "repaired_check", "commit": c1,
                   "scope": scope, "verdict": verdict, "passed": [{"clause": c} for c in passed], "refusals": []}
            if both is not None:
                rec["both_readings_shown"] = both
            seal_row(root, MOD, rec)

        look("LOOK-RC-1", "REFUSE", ["T_A", "T_B"], ["T_A"])
        look("LOOK-RC-2", "PASS", ["T_A"], ["T_A"], both=True)
        look("LOOK-RC-INCOMPLETE", "PASS", ["T_B"], ["T_B"], both=False)
        look("LOOK-RC-COMPLETE", "PASS", ["T_B"], ["T_B"], both=True)
        look("LOOK-RC-3", "PASS", ["T_A"], ["T_A"], both=True)
        res = {}
        for lk in OM.disk_looks(root, MOD, "0.1.0"):
            res[lk["look_id"]] = OM.judge_look(lk["scope"], lk["prior_passes"], lk["relate"],
                                               walk_passes=lk["walk_passes"], owed=lk["owed"])
        check("overmeasure: a repaired_check PASS after a REFUSE that listed the check passed is owed, not OVER",
              res["LOOK-RC-2"]["over"] == [], res["LOOK-RC-2"])
        check("overmeasure: a repaired_check PASS after a PASS missing both readings is owed, not OVER",
              res["LOOK-RC-COMPLETE"]["over"] == [], res["LOOK-RC-COMPLETE"])
        check("overmeasure: a second repaired_check PASS on the same check and commit is OVER",
              res["LOOK-RC-3"]["over"] == ["T_A"], res["LOOK-RC-3"])
    finally:
        shutil.rmtree(root, ignore_errors=True)


def main():
    t_shared_entry_file_unrelated_change_is_untouched()
    t_bar_source_other_bar_text_change_is_untouched()
    t_overmeasure_repaired_check_reads_the_exit_rule()
    t_blind_round_skips_untouched_earlier_pass()
    t_live_game_skips_same_build_and_rescopes_new_build()
    t_blind_cycle_exit_accepts_untouched_prior_pass_and_refuses_touched()
    t_remediation_keeps_passed_bar_text_after_first_seal()
    t_blind_round_cross_version_isolation()
    t_overmeasure_version_filter_and_dict_passed()
    print("%d FAILED: %s" % (len(FAILS), ", ".join(FAILS)) if FAILS else "ALL PASSED")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
