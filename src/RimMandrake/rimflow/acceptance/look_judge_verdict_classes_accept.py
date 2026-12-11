#!/usr/bin/env python3
"""Acceptance test for RIMMANDRAKE_FIX_LOOK_JUDGE_REFUSES_FOR_MISSING_INPUTS_AND_LATER_STAGE.

Verifies all look verdict classes in judge_beside.py, refusal_contract.py, and JUDGE_INSTRUCTIONS:
  1. COULD NOT LOOK (missing room input / unbuildable check):
     - Room lacks an input not in commit -> seals COULD NOT LOOK, starts_fix=False, no fixer, no refusal count.
     - Mis-filed REFUSE about a missing room input (FileNotFoundError / cost=rerun) -> reclassified as COULD NOT LOOK.
     - Missing input that exists in the judged commit -> program repairs the room and asks again (no fixer, no refusal).
     - Forbidden mod path requested as missing -> never copied into the room.
  2. LATER STAGE (bar names a live / later-stage result in an offline look):
     - Explicit LATER STAGE verdict -> seals LATER STAGE, starts_fix=False, handed off as owed work, no fixer.
     - Mis-filed REFUSE for a live-only bar in blind_round -> reclassified as LATER STAGE, no fixer.
     - card_looks_complete does not hold an offline card open for a bar handed to later_stage.
  3. BAR FLAWED (bar text is only its id or criterion flawed for owner):
     - Explicit BAR FLAWED or mis-filed owner-flawed refusal -> routes to criteria repair (neutral_fixer_fn),
       never starts mod_fixer_fn or check_repair_fn, counts no mod refusal.
  4. POLISH (non-blocking tweaks/nits):
     - PASS with polish or verdict POLISH -> writes one line per item to design/concepts/<Mod>/version/polish.md,
       never holds up a bar, never starts a fixer.
  5. Mixed verdict & real REFUSE:
     - Loop starts a fix step ONLY for real REFUSE bars, never for COULD NOT LOOK, LATER STAGE, BAR FLAWED, or POLISH.
  6. Brief & coverage contract:
     - JUDGE_INSTRUCTIONS documents all classes and folded-folder citation.
     - After re-ask, an input-coverage-only error on otherwise well-formed refusals becomes a form_note instead of
       stopping the look.
"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
RIMFLOW = os.path.dirname(HERE)
UTILS = os.path.join(os.path.dirname(RIMFLOW), "Utils")
for _p in (RIMFLOW, UTILS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import judge_beside as JB          # noqa: E402
import refusal_contract as RCON    # noqa: E402
import time_budget                 # noqa: E402

FAILS = []
MOD = "VerdictClassMod"


def check(name, ok, got=""):
    print("%s %s%s" % ("ok  " if ok else "FAIL", name, "" if ok else "  got: %r" % (got,)))
    if not ok:
        FAILS.append(name)


def _git(cwd, *args):
    p = subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True, check=True,
                       timeout=time_budget.CALL_S)
    return p.stdout.strip()


def _write(root, rel, text):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as fh:
        fh.write(text)
    return p


def _make_repo(tmp, *, include_shared_helper=False, missing_declared_read=False):
    root = os.path.join(tmp, "repo_" + str(len(os.listdir(tmp))))
    os.makedirs(root)
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "test@example.com")
    _git(root, "config", "user.name", "Test")
    _write(root, "src/RimMandrake/%s/Kernel.cs" % MOD,
           "public static class Kernel { public static int Ok(int x) => x + 1; }\n")
    _write(root, "src/RimMandrake/%s/selftest_salvage.py" % MOD,
           "print('salvage check')\n")
    if include_shared_helper:
        # outside src/: a room holds all the code under src/ (the support tree), so only such a file needs a repair
        _write(root, "design/RimMandrake/_Shared/SettingsKitCore_fx.md", "public static class SettingsKitCore\n")
    _write(root, "design/concepts/%s/version/polish.md" % MOD,
           "# %s polish list\n\n- existing secret builder polish line\n" % MOD)

    reads = ["src/RimMandrake/%s/Kernel.cs" % MOD, "src/RimMandrake/%s/selftest_salvage.py" % MOD]
    if missing_declared_read:
        reads.append("src/RimMandrake/_Shared/DoesNotExist.cs")
    tt = {
        "version": "0.1.0",
        "bars": [
            {"id": "inv_one_salvage_rule", "text": "One salvage rule applies across every machine",
             "proves_at": "4-5", "decides": ["T_SALVAGE"], "offline_decides": ["T_SALVAGE"]},
            {"id": "barrage_frame_budget", "text": "At most 50 ms p99 frame during a live barrage",
             "proves_at": "6", "decides": ["sc_barrage"], "offline_decides": []},
            {"id": "inv_donor_smelter_hidden", "text": "inv_donor_smelter_hidden",
             "proves_at": "4-5", "decides": ["T_SALVAGE"], "offline_decides": ["T_SALVAGE"]},
            {"id": "real_bug_bar", "text": "Kernel returns positive output on zero input",
             "proves_at": "4-5", "decides": ["T_SALVAGE"], "offline_decides": ["T_SALVAGE"]},
            {"id": "clean_bar", "text": "Clean helper behaves cleanly",
             "proves_at": "4-5", "decides": ["T_SALVAGE"], "offline_decides": ["T_SALVAGE"]},
        ],
        "tests": {
            "T_SALVAGE": {
                "id": "T_SALVAGE", "bar": "inv_one_salvage_rule",
                "file": "src/RimMandrake/%s/selftest_salvage.py" % MOD,
                "reads": reads, "stage": "4-5",
            },
            "sc_barrage": {
                "id": "sc_barrage", "bar": "barrage_frame_budget",
                "reads": ["src/RimMandrake/%s/Kernel.cs" % MOD],
                "stage": "6",
            },
        },
    }
    _write(root, "design/concepts/%s/version/test_table.json" % MOD, json.dumps(tt, indent=1) + "\n")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "fixture commit")
    sha = _git(root, "rev-parse", "HEAD")
    return root, sha, tt


def _refusal_rec(sha, clause, crit_text, ev, observed, would_pass, fix_what, *,
                 cost="edit", cver="sound", target="zero_input", fclass="wrong value"):
    return {
        "clause": clause,
        "criterion_hash": RCON.criterion_hash(crit_text),
        "evidence": list(ev),
        "observed": observed,
        "would_pass": would_pass,
        "smallest_fix": {"what": fix_what, "attainable": "yes", "cost": cost},
        "criterion_verdict": cver,
        "criterion_why": "The bar states one observable requirement.",
        "key": {"line_item": clause, "target_id": target, "fault_class": fclass},
    }


def _usage():
    return {"input_tokens": 100, "output_tokens": 20}


def main():
    with tempfile.TemporaryDirectory(prefix="accept_verdict_classes_") as tmp:
        # ------------------------------------------------------------------
        # 1a. Missing room input (unrepairable) -> COULD NOT LOOK, no fixer, no refusal count
        #     (On parent main, a judge forced to write REFUSE for FileNotFoundError starts a fixer!)
        # ------------------------------------------------------------------
        root, sha, tt = _make_repo(tmp, include_shared_helper=False)
        room = os.path.join(tmp, "room_1a")
        crit = {"inv_one_salvage_rule": "One salvage rule applies across every machine"}

        def runner_missing_legacy(packet, launch, attempt, retry_errors):
            ev = [f for f in packet["files"] if f != "scope_bars.json"]
            v = {
                "verdict": "REFUSE", "item": packet["look_id"], "family": "blind_round", "sha": sha,
                "passed": [],
                "refusals": [_refusal_rec(
                    sha, "inv_one_salvage_rule", crit["inv_one_salvage_rule"], ev,
                    "selftest_salvage.py stops with FileNotFoundError for src/RimMandrake/_Shared/SettingsKit/SettingsKitCore.cs (not in room)",
                    "selftest_salvage.py runs with SettingsKitCore.cs present in the room and exits zero",
                    "Add src/RimMandrake/_Shared/SettingsKit/SettingsKitCore.cs to the room and rerun selftest_salvage.py",
                    cost="rerun", target="T_SALVAGE", fclass="cannot be read",
                )],
            }
            return {"verdict_obj": v, "usage": _usage(), "session_id": "sess-1a"}

        sealed_1a = JB.run_look(
            root, {"mod": MOD, "kind": "blind_round", "sha": sha}, room, ["inv_one_salvage_rule"],
            "judge.md", crit, runner_missing_legacy, test_table=tt,
        )
        check("1a: missing room input reads COULD NOT LOOK (not REFUSE)",
              sealed_1a.get("verdict") == "COULD NOT LOOK", sealed_1a.get("verdict"))
        check("1a: COULD NOT LOOK sets starts_fix=False and holds_card=False",
              sealed_1a.get("starts_fix") is False and sealed_1a.get("holds_card") is False,
              (sealed_1a.get("starts_fix"), sealed_1a.get("holds_card")))
        check("1a: could_not_look carries the clause",
              any(e.get("clause") == "inv_one_salvage_rule" for e in (sealed_1a.get("could_not_look") or [])),
              sealed_1a.get("could_not_look"))

        fixer_calls_1a = []
        clone_1a = os.path.join(tmp, "clone_1a")
        os.makedirs(clone_1a, exist_ok=True)
        loop_1a_rounds = []

        def _look_1a(**kw):
            loop_1a_rounds.append(kw["round_no"])
            if kw["round_no"] == 1:
                return sealed_1a
            return {"verdict": "PASS", "passed": [{"clause": "inv_one_salvage_rule", "evidence": []}], "refusals": []}

        def _fixer_1a(**kw):
            fixer_calls_1a.append(kw)
            return {"commit": "a" * 40, "published_from": clone_1a, "changed_files": ["Kernel.cs"],
                    "test_id": "T_1A", "red_on_judged": True, "green_on_fix": True}

        try:
            loop_1a = JB.run_judge_loop(
                root, MOD, "blind_round", sha, ["inv_one_salvage_rule"], room, "judge.md", crit,
                look_fn=_look_1a, mod_fixer_fn=_fixer_1a, fixer_clone=clone_1a,
            )
            check("1a: loop starts NO fixer and counts NO refusal on COULD NOT LOOK",
                  len(fixer_calls_1a) == 0 and not loop_1a.get("bar_refusals"),
                  (len(fixer_calls_1a), loop_1a.get("bar_refusals")))
        except Exception as exc:  # noqa: BLE001
            check("1a: loop starts NO fixer and counts NO refusal on COULD NOT LOOK", False, str(exc))

        # ------------------------------------------------------------------
        # 1b. Missing room input that EXISTS in commit -> program repairs room and asks again!
        # ------------------------------------------------------------------
        root_b, sha_b, tt_b = _make_repo(tmp, include_shared_helper=True)
        room_b = os.path.join(tmp, "room_1b")
        helper_rel = "design/RimMandrake/_Shared/SettingsKitCore_fx.md"
        calls_1b = []

        def runner_repairable(packet, launch, attempt, retry_errors):
            calls_1b.append({"files": list(packet["files"]), "retry": retry_errors})
            if not os.path.isfile(os.path.join(packet["room"], helper_rel)):
                v = {
                    "verdict": "COULD NOT LOOK", "item": packet["look_id"], "family": "blind_round", "sha": sha_b,
                    "passed": [], "refusals": [],
                    "could_not_look": [{
                        "clause": "inv_one_salvage_rule",
                        "missing": [helper_rel],
                        "why": "FileNotFoundError: SettingsKitCore.cs is absent from the judge room",
                    }],
                }
            else:
                v = {
                    "verdict": "PASS", "item": packet["look_id"], "family": "blind_round", "sha": sha_b,
                    "passed": [{"clause": "inv_one_salvage_rule", "evidence": [helper_rel]}],
                    "refusals": [],
                }
            return {"verdict_obj": v, "usage": _usage(), "session_id": "sess-1b-%d" % len(calls_1b)}

        try:
            sealed_1b = JB.run_look(
                root_b, {"mod": MOD, "kind": "blind_round", "sha": sha_b}, room_b, ["inv_one_salvage_rule"],
                "judge.md", crit, runner_repairable, test_table=tt_b,
            )
            check("1b: program repairs room with missing file from commit and asks judge again",
                  len(calls_1b) == 2 and sealed_1b.get("verdict") == "PASS"
                  and helper_rel in (sealed_1b.get("repaired_room_files") or [])
                  and os.path.isfile(os.path.join(room_b, helper_rel)),
                  (len(calls_1b), sealed_1b.get("verdict"), sealed_1b.get("repaired_room_files")))
        except Exception as exc:  # noqa: BLE001
            check("1b: program repairs room with missing file from commit and asks judge again", False, str(exc))

        # ------------------------------------------------------------------
        # 1c. Forbidden mod path requested as missing -> NEVER copied into room
        # ------------------------------------------------------------------
        room_c = os.path.join(tmp, "room_1c")
        forbidden_rel = "design/concepts/%s/version/polish.md" % MOD
        calls_1c = []

        def runner_forbidden(packet, launch, attempt, retry_errors):
            calls_1c.append(1)
            v = {
                "verdict": "COULD NOT LOOK", "item": packet["look_id"], "family": "blind_round", "sha": sha_b,
                "passed": [], "refusals": [],
                "could_not_look": [{
                    "clause": "inv_one_salvage_rule",
                    "missing": [forbidden_rel],
                    "why": "attempted to request forbidden polish.md into room",
                }],
            }
            return {"verdict_obj": v, "usage": _usage(), "session_id": "sess-1c"}

        try:
            sealed_1c = JB.run_look(
                root_b, {"mod": MOD, "kind": "blind_round", "sha": sha_b}, room_c, ["inv_one_salvage_rule"],
                "judge.md", crit, runner_forbidden, test_table=tt_b,
            )
            check("1c: forbidden path is never copied by room repair; seals COULD NOT LOOK without looping",
                  sealed_1c.get("verdict") == "COULD NOT LOOK" and len(calls_1c) == 1
                  and not os.path.exists(os.path.join(room_c, forbidden_rel)),
                  (sealed_1c.get("verdict"), len(calls_1c), os.path.exists(os.path.join(room_c, forbidden_rel))))
        except Exception as exc:  # noqa: BLE001
            check("1c: forbidden path is never copied by room repair; seals COULD NOT LOOK without looping", False, str(exc))

        # ------------------------------------------------------------------
        # 2a & 2b. Live-result bar in offline/blind_round look -> LATER STAGE (explicit and reclassified)
        # ------------------------------------------------------------------
        room_2a = os.path.join(tmp, "room_2a")
        crit_live = {"barrage_frame_budget": "At most 50 ms p99 frame during a live barrage"}

        def runner_later_explicit(packet, launch, attempt, retry_errors):
            v = {
                "verdict": "LATER STAGE", "item": packet["look_id"], "family": "blind_round", "sha": sha,
                "passed": [], "refusals": [],
                "later_stage": [{
                    "clause": "barrage_frame_budget",
                    "stage": "in_game",
                    "why": "Bar names an in-game barrage frame budget; decided by live scene sc_barrage in Stage 6.",
                }],
            }
            return {"verdict_obj": v, "usage": _usage(), "session_id": "sess-2a"}

        sealed_2a = None
        try:
            sealed_2a = JB.run_look(
                root, {"mod": MOD, "kind": "blind_round", "sha": sha}, room_2a, ["barrage_frame_budget"],
                "judge.md", crit_live, runner_later_explicit, test_table=tt,
            )
            check("2a: explicit LATER STAGE verdict seals as LATER STAGE with starts_fix=False",
                  sealed_2a.get("verdict") == "LATER STAGE" and sealed_2a.get("starts_fix") is False
                  and sealed_2a.get("holds_card") is False
                  and any(e.get("clause") == "barrage_frame_budget" for e in (sealed_2a.get("later_stage") or [])),
                  (sealed_2a.get("verdict"), sealed_2a.get("starts_fix"), sealed_2a.get("later_stage")))
        except Exception as exc:  # noqa: BLE001
            check("2a: explicit LATER STAGE verdict seals as LATER STAGE with starts_fix=False", False, str(exc))

        fixer_calls_2a = []
        if sealed_2a is not None:
            try:
                loop_2a = JB.run_judge_loop(
                    root, MOD, "blind_round", sha, ["barrage_frame_budget"], room_2a, "judge.md", crit_live,
                    look_fn=lambda **kw: sealed_2a,
                    mod_fixer_fn=lambda **kw: fixer_calls_2a.append(kw) or {},
                    fixer_clone=os.path.join(tmp, "clone_2a"),
                )
                check("2a: loop hands LATER STAGE bar off as owed work with 0 fixers and 0 stops",
                      len(fixer_calls_2a) == 0 and not loop_2a.get("stopped")
                      and any(e.get("clause") == "barrage_frame_budget" for e in (loop_2a.get("later_stage") or [])),
                      (len(fixer_calls_2a), loop_2a.get("stopped"), loop_2a.get("later_stage")))
            except Exception as exc:  # noqa: BLE001
                check("2a: loop hands LATER STAGE bar off as owed work with 0 fixers and 0 stops", False, str(exc))
        else:
            check("2a: loop hands LATER STAGE bar off as owed work with 0 fixers and 0 stops", False, "no sealed_2a")

        # 2b: Mis-filed REFUSE on a live-only bar in blind_round -> reclassified to LATER STAGE
        room_2b = os.path.join(tmp, "room_2b")

        def runner_later_legacy(packet, launch, attempt, retry_errors):
            ev = [f for f in packet["files"] if f != "scope_bars.json"]
            v = {
                "verdict": "REFUSE", "item": packet["look_id"], "family": "blind_round", "sha": sha,
                "passed": [],
                "refusals": [_refusal_rec(
                    sha, "barrage_frame_budget", crit_live["barrage_frame_budget"], ev,
                    "test_table.json assigns barrage_frame_budget to sc_barrage (stage 6 live scene), and the blind_round room holds no recorded live run",
                    "sc_barrage runs on Archmagi and records p99 frame time under 50 ms",
                    "Run live scene sc_barrage on the game and put the frame log in the room",
                    cost="rerun", target="sc_barrage", fclass="missing",
                )],
            }
            return {"verdict_obj": v, "usage": _usage(), "session_id": "sess-2b"}

        sealed_2b = JB.run_look(
            root, {"mod": MOD, "kind": "blind_round", "sha": sha}, room_2b, ["barrage_frame_budget"],
            "judge.md", crit_live, runner_later_legacy, test_table=tt,
        )
        check("2b: mis-filed REFUSE for live-only bar in blind_round reads LATER STAGE with starts_fix=False",
              sealed_2b.get("verdict") == "LATER STAGE" and sealed_2b.get("starts_fix") is False,
              (sealed_2b.get("verdict"), sealed_2b.get("starts_fix")))

        # 2c: card_looks_complete treats a bar handed to later_stage as met for the offline card
        if sealed_2a is not None:
            comp_ok, comp_missing = JB.card_looks_complete(
                ["barrage_frame_budget"], [sealed_2a], sha, kind="blind_round"
            )
            check("2c: card_looks_complete does not hold blind_round open for a LATER STAGE bar",
                  comp_ok and not comp_missing, (comp_ok, comp_missing))
        else:
            check("2c: card_looks_complete does not hold blind_round open for a LATER STAGE bar", False, "no sealed_2a")

        # ------------------------------------------------------------------
        # 3. BAR FLAWED -> criteria repair route (neutral_fixer_fn), no mod fixer, no refusal count
        # ------------------------------------------------------------------
        crit_flawed = {"inv_donor_smelter_hidden": "inv_donor_smelter_hidden"}

        def runner_flawed(packet, launch, attempt, retry_errors):
            v = {
                "verdict": "BAR FLAWED", "item": packet["look_id"], "family": "blind_round", "sha": sha,
                "passed": [], "refusals": [],
                "bar_flawed": [{
                    "clause": "inv_donor_smelter_hidden",
                    "criterion_verdict": "flawed",
                    "why": "scope_bars.json gives this bar only its id, with no observable sentence.",
                }],
            }
            return {"verdict_obj": v, "usage": _usage(), "session_id": "sess-3"}

        def runner_flawed_legacy(packet, launch, attempt, retry_errors):
            v = {
                "verdict": "REFUSE", "item": packet["look_id"], "family": "blind_round", "sha": sha,
                "passed": [],
                "refusals": [_refusal_rec(
                    sha, "inv_donor_smelter_hidden", crit_flawed["inv_donor_smelter_hidden"],
                    [f for f in packet["files"] if f != "scope_bars.json"],
                    "The criterion gives only its id, with no observable sentence.",
                    "The owner supplies an observable criterion.",
                    "Replace the id-only criterion with an observable sentence.",
                    cost="owner", cver="flawed", target="T_SALVAGE", fclass="criterion flaw",
                )],
            }
            v["refusals"][0]["criterion_why"] = "The id alone gives no observable requirement."
            return {"verdict_obj": v, "usage": _usage(), "session_id": "sess-3-legacy"}

        for variant, runner in (("explicit", runner_flawed), ("legacy REFUSE", runner_flawed_legacy)):
            room_3 = os.path.join(tmp, "room_3_" + variant)
            sealed_3 = None
            try:
                sealed_3 = JB.run_look(
                    root, {"mod": MOD, "kind": "blind_round", "sha": sha}, room_3, ["inv_donor_smelter_hidden"],
                    "judge.md", crit_flawed, runner, test_table=tt,
                )
                check(f"3a ({variant}): BAR FLAWED seals with verdict='BAR FLAWED' and starts_fix=False",
                      sealed_3.get("verdict") == "BAR FLAWED" and sealed_3.get("starts_fix") is False
                      and any(e.get("clause") == "inv_donor_smelter_hidden" for e in (sealed_3.get("bar_flawed") or [])),
                      (sealed_3.get("verdict"), sealed_3.get("starts_fix"), sealed_3.get("bar_flawed")))
            except Exception as exc:  # noqa: BLE001
                check(f"3a ({variant}): BAR FLAWED seals with verdict='BAR FLAWED' and starts_fix=False", False, str(exc))

            neutral_calls_3, fixer_calls_3, check_calls_3 = [], [], []
            if sealed_3 is not None:
                try:
                    loop_3 = JB.run_judge_loop(
                        root, MOD, "blind_round", sha, ["inv_donor_smelter_hidden"], room_3, "judge.md", crit_flawed,
                        look_fn=lambda **kw: sealed_3,
                        mod_fixer_fn=lambda **kw: fixer_calls_3.append(kw) or {},
                        check_repair_fn=lambda **kw: check_calls_3.append(kw) or {},
                        neutral_fixer_fn=lambda li, ref, looks: neutral_calls_3.append(li) or {"criterion_verdict": "flawed"},
                        fixer_clone=os.path.join(tmp, "clone_3"),
                    )
                    check(f"3b ({variant}): BAR FLAWED routes to criteria repair (neutral_fixer_fn), starts 0 mod/check fixers, 0 bar_refusals",
                          neutral_calls_3 == ["inv_donor_smelter_hidden"] and not fixer_calls_3 and not check_calls_3
                          and not loop_3.get("bar_refusals"),
                          (neutral_calls_3, len(fixer_calls_3), len(check_calls_3), loop_3.get("bar_refusals")))
                except Exception as exc:  # noqa: BLE001
                    check(f"3b ({variant}): BAR FLAWED routes to criteria repair (neutral_fixer_fn), starts 0 mod/check fixers, 0 bar_refusals",
                          False, str(exc))
            else:
                check(f"3b ({variant}): BAR FLAWED routes to criteria repair (neutral_fixer_fn), starts 0 mod/check fixers, 0 bar_refusals",
                      False, "no sealed_3")

        # ------------------------------------------------------------------
        # 4. POLISH -> one line on design/concepts/<Mod>/version/polish.md, never holds up a bar
        # ------------------------------------------------------------------
        crit_clean = {"clean_bar": "Clean helper behaves cleanly"}
        kernel = "src/RimMandrake/%s/Kernel.cs" % MOD
        polish_path = os.path.join(root, "design", "concepts", MOD, "version", "polish.md")

        for verdict, polish_note in (
            ("POLISH", "Kernel.Ok parameter name x could be named value for readability"),
            ("PASS", "Add a blank line before the Kernel.Ok helper"),
        ):
            room_4 = os.path.join(tmp, "room_4_" + verdict)

            def runner_polish(packet, launch, attempt, retry_errors):
                v = {
                    "verdict": verdict, "item": packet["look_id"], "family": "blind_round", "sha": sha,
                    "passed": [{"clause": "clean_bar", "evidence": [kernel]}],
                    "refusals": [],
                    "polish": [{"clause": "clean_bar", "file": kernel, "what": polish_note}],
                }
                return {"verdict_obj": v, "usage": _usage(), "session_id": "sess-4-" + verdict}

            try:
                sealed_4 = JB.run_look(
                    root, {"mod": MOD, "kind": "blind_round", "sha": sha}, room_4, ["clean_bar"],
                    "judge.md", crit_clean, runner_polish, test_table=tt,
                )
            except Exception as exc:  # noqa: BLE001
                check("4a: %s look seals" % verdict, False, str(exc))
                continue

            with open(polish_path, encoding="utf-8") as fh:
                matching_lines = [line for line in fh if polish_note in line]
            check("4a: %s with polish appends one line without holding the card or starting a fix" % verdict,
                  sealed_4.get("verdict") == verdict and sealed_4.get("starts_fix") is False
                  and sealed_4.get("holds_card") is False and len(matching_lines) == 1,
                  (sealed_4.get("verdict"), sealed_4.get("starts_fix"), sealed_4.get("holds_card"), matching_lines))

            fixer_calls_4 = []
            try:
                loop_4 = JB.run_judge_loop(
                    root, MOD, "blind_round", sha, ["clean_bar"], room_4, "judge.md", crit_clean,
                    look_fn=lambda **kw: sealed_4,
                    mod_fixer_fn=lambda **kw: fixer_calls_4.append(kw) or {},
                    fixer_clone=os.path.join(tmp, "clone_4"),
                )
                check("4b: %s with polish passes clean_bar in loop with 0 fixers" % verdict,
                      loop_4.get("passed") == ["clean_bar"] and not fixer_calls_4 and not loop_4.get("stopped"),
                      (loop_4.get("passed"), len(fixer_calls_4), loop_4.get("stopped")))
            except Exception as exc:  # noqa: BLE001
                check("4b: %s with polish passes clean_bar in loop with 0 fixers" % verdict, False, str(exc))

        # ------------------------------------------------------------------
        # 5. Mixed verdict: loop starts a fix step ONLY for real REFUSE bars
        # ------------------------------------------------------------------
        room_5 = os.path.join(tmp, "room_5")
        clone_5 = os.path.join(tmp, "clone_5")
        os.makedirs(clone_5, exist_ok=True)
        mixed_scope = ["clean_bar", "barrage_frame_budget", "inv_one_salvage_rule",
                       "inv_donor_smelter_hidden", "real_bug_bar"]
        mixed_crit = {
            "clean_bar": "Clean helper behaves cleanly",
            "barrage_frame_budget": "At most 50 ms p99 frame during a live barrage",
            "inv_one_salvage_rule": "One salvage rule applies across every machine",
            "inv_donor_smelter_hidden": "inv_donor_smelter_hidden",
            "real_bug_bar": "Kernel returns positive output on zero input",
        }
        mixed_look_calls = []

        def runner_mixed(packet, launch, attempt, retry_errors):
            ev = [f for f in packet["files"] if f != "scope_bars.json"]
            v = {
                "verdict": "REFUSE", "item": packet["look_id"], "family": "blind_round", "sha": sha,
                "passed": [{"clause": "clean_bar", "evidence": ev}],
                "later_stage": [{"clause": "barrage_frame_budget", "stage": "in_game",
                                 "why": "Only live scene sc_barrage measures barrage frame budget"}],
                "could_not_look": [{"clause": "inv_one_salvage_rule",
                                    "missing": ["src/RimMandrake/_Shared/Absent.cs"],
                                    "why": "Absent.cs is not in the room"}],
                "bar_flawed": [{"clause": "inv_donor_smelter_hidden", "criterion_verdict": "flawed",
                                "why": "Bar text is only its id"}],
                "polish": [{"clause": "clean_bar", "file": "src/RimMandrake/%s/Kernel.cs" % MOD,
                            "what": "minor formatting nit"}],
                "refusals": [_refusal_rec(
                    sha, "real_bug_bar", mixed_crit["real_bug_bar"], ev,
                    "Kernel class Ok method returns wrong value on zero input",
                    "Kernel Ok method returns expected positive value on zero input",
                    "Fix Kernel.Ok return value for zero input",
                    cost="edit", target="Kernel.Ok", fclass="wrong value",
                )],
            }
            return {"verdict_obj": v, "usage": _usage(), "session_id": "sess-5"}

        sealed_5 = None
        try:
            sealed_5 = JB.run_look(
                root, {"mod": MOD, "kind": "blind_round", "sha": sha}, room_5, mixed_scope,
                "judge.md", mixed_crit, runner_mixed, test_table=tt,
            )
            check("5a: mixed verdict validates and seals REFUSE with starts_fix=True",
                  sealed_5.get("verdict") == "REFUSE" and sealed_5.get("starts_fix") is True
                  and len(sealed_5.get("refusals") or []) == 1,
                  (sealed_5.get("verdict"), sealed_5.get("starts_fix"), len(sealed_5.get("refusals") or [])))
        except Exception as exc:  # noqa: BLE001
            check("5a: mixed verdict validates and seals REFUSE with starts_fix=True", False, str(exc))

        fixed_clauses_5 = []
        neutral_clauses_5 = []

        def loop_look_5(**kw):
            mixed_look_calls.append(kw["round_no"])
            if kw["round_no"] == 1:
                return sealed_5
            return {"verdict": "PASS", "passed": [{"clause": "real_bug_bar", "evidence": []}], "refusals": []}

        def fixer_5(refusal, refusals=None, **kw):
            for r in (refusals or [refusal]):
                fixed_clauses_5.append(r["clause"])
            return {"commit": "b" * 40, "published_from": clone_5, "changed_files": ["Kernel.cs"],
                    "test_id": "T_BUG", "red_on_judged": True, "green_on_fix": True}

        if sealed_5 is not None:
            try:
                loop_5 = JB.run_judge_loop(
                    root, MOD, "blind_round", sha, mixed_scope, room_5, "judge.md", mixed_crit,
                    look_fn=loop_look_5,
                    mod_fixer_fn=fixer_5,
                    neutral_fixer_fn=lambda li, ref, looks: neutral_clauses_5.append(li) or {"criterion_verdict": "flawed"},
                    fixer_clone=clone_5,
                )
                check("5b: mixed loop starts fixer ONLY for real_bug_bar (never later_stage, could_not_look, bar_flawed, polish)",
                      fixed_clauses_5 == ["real_bug_bar"] and neutral_clauses_5 == ["inv_donor_smelter_hidden"]
                      and "clean_bar" in loop_5["passed"] and "real_bug_bar" in loop_5["passed"]
                      and list(loop_5["bar_refusals"].keys()) == ["real_bug_bar"],
                      (fixed_clauses_5, neutral_clauses_5, loop_5["passed"], loop_5["bar_refusals"]))
            except Exception as exc:  # noqa: BLE001
                check("5b: mixed loop starts fixer ONLY for real_bug_bar (never later_stage, could_not_look, bar_flawed, polish)",
                      False, str(exc))
        else:
            check("5b: mixed loop starts fixer ONLY for real_bug_bar (never later_stage, could_not_look, bar_flawed, polish)",
                  False, "no sealed_5")

        # ------------------------------------------------------------------
        # 6. Brief documents all verdict classes; input-coverage-only error after re-ask becomes form_note
        # ------------------------------------------------------------------
        brief = " ".join(JB.JUDGE_INSTRUCTIONS.split())
        check("6a: JUDGE_INSTRUCTIONS names COULD NOT LOOK, LATER STAGE, BAR FLAWED, POLISH, and folder citation",
              all(w in brief for w in ("COULD NOT LOOK", "LATER STAGE", "BAR FLAWED", "POLISH",
                                       "could_not_look", "later_stage", "bar_flawed", "polish")),
              brief[-500:])

        room_6 = os.path.join(tmp, "room_6")
        crit_6 = {"real_bug_bar": "Kernel returns positive output on zero input"}

        coverage_calls = []

        def runner_cov_only(packet, launch, attempt, retry_errors):
            coverage_calls.append(list(retry_errors or []))
            # Well-formed refusal citing only Kernel.cs, leaving selftest_salvage.py uncited
            v = {
                "verdict": "REFUSE", "item": packet["look_id"], "family": "blind_round", "sha": sha,
                "passed": [],
                "refusals": [_refusal_rec(
                    sha, "real_bug_bar", crit_6["real_bug_bar"],
                    ["src/RimMandrake/%s/Kernel.cs" % MOD],
                    "Kernel class Ok method returns wrong value on zero input",
                    "Kernel Ok method returns expected positive value on zero input",
                    "Fix Kernel.Ok return value for zero input",
                    cost="edit", target="Kernel.Ok", fclass="wrong value",
                )],
            }
            return {"verdict_obj": v, "usage": _usage(), "session_id": "sess-6"}

        try:
            sealed_6 = JB.run_look(
                root, {"mod": MOD, "kind": "blind_round", "sha": sha}, room_6, ["real_bug_bar"],
                "judge.md", crit_6, runner_cov_only, test_table=tt,
            )
            cov_ok = (len(coverage_calls) == 2 and not coverage_calls[0]
                      and any("coverage: given inputs" in error and "selftest_salvage.py" in error
                              for error in coverage_calls[1])
                      and sealed_6.get("verdict") == "REFUSE"
                      and len(sealed_6.get("refusals") or []) == 1
                      and any("coverage: given inputs" in n for n in (sealed_6.get("form_notes") or [])))
            cov_got = (coverage_calls, sealed_6.get("verdict"), sealed_6.get("form_notes"))
        except JB.Refused as exc:
            cov_ok, cov_got = False, str(exc)
        check("6b: input-coverage-only error after re-ask becomes a form_note instead of stopping the look",
              cov_ok, cov_got)

    print("look_judge_verdict_classes_accept: %s (%d failures)" % ("ALL PASS" if not FAILS else "FAIL", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
