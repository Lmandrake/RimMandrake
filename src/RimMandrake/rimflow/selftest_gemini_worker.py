#!/usr/bin/env python3
"""selftest_gemini_worker.py - offline tests for the Work Desktop Gemini worker.

Page: design/specs/2026-12-01-work-desktop-gemini-worker/boundary.md (one test per promise).
Pure offline simulation: ledger event fixtures, fake clock, fake `agy` script, throwaway temp dirs.
No real model call, no network, no live settings, no live ledger write.
"""
import atexit
import contextlib
import io
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

TMP = tempfile.mkdtemp(prefix="st_gemini_worker_")
atexit.register(shutil.rmtree, TMP, True)
os.environ["TMPDIR"] = TMP

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
for _p in (HERE, UTILS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import gemini_lane as GL  # noqa: E402
import start_check as SC  # noqa: E402

NOW = 1796176800.0  # 2026-12-01 18:00:00 PST (2026-12-02T02:00:00Z)
TS_EARLY = "2026-12-01T20:00:00Z"
TS_MID = "2026-12-02T00:00:00Z"
TS_LATE = "2026-12-02T01:30:00Z"
TS_FUTURE = "2026-12-05T00:00:00Z"


def _gw():
    import gemini_worker as GW
    return GW


def _fails_then_holds(ok_msg="ok"):
    calls = [0]
    def _run(eff, repo):
        calls[0] += 1
        return ("fails", "not yet") if calls[0] == 1 else ("holds", ok_msg)
    return _run


def _ev_file(iid, title="Small offline refactor", needs="offline", provider="gemini",
             effect="cmd:python3 src/selftest_example.py", ts=TS_EARLY):
    ev = {
        "event": "file",
        "id": iid,
        "title": title,
        "kind": "task",
        "needs": needs,
        "for": "BUILD",
        "seat": "OWNER",
        "ts": ts,
    }
    if provider is not None:
        ev["provider"] = provider
    if effect is not None:
        ev["effect"] = effect
    return ev


def _make_fake_repo(name):
    root = os.path.join(TMP, name)
    os.makedirs(os.path.join(root, "infrastructure", "agents", "gemini_worker"), exist_ok=True)
    os.makedirs(os.path.join(root, "infrastructure", "state", "gemini_worker"), exist_ok=True)
    os.makedirs(os.path.join(root, "infrastructure", "state", "items"), exist_ok=True)
    os.makedirs(os.path.join(root, "infrastructure", "state", "code_review"), exist_ok=True)
    os.makedirs(os.path.join(root, "src", "RimMandrake", "rimflow", "roles"), exist_ok=True)
    with open(os.path.join(root, "infrastructure", "agents", "outside_reviewer_log.md"), "w", encoding="utf-8") as f:
        f.write("# Outside Reviewer Log\n")
    with open(os.path.join(root, "infrastructure", "agents", "gemini_worker", "hands_off.txt"), "w", encoding="utf-8") as f:
        f.write("# Held files\nsrc/RimMandrake/rimflow/control.py\ndesign/specs/2026-12-01-work-router/*\n")
    with open(os.path.join(root, "src", "RimMandrake", "rimflow", "mod_owner_hold.json"), "w", encoding="utf-8") as f:
        json.dump({"holds": [{"mod": "Stillsand"}, {"mod": "PyrelandsMechanics"}]}, f)
    with open(os.path.join(root, "src", "RimMandrake", "rimflow", "roles", "code_review.md"), "w", encoding="utf-8") as f:
        f.write("# Code Review Role\nRead the file whole.\n")
    return root


def _write_fake_agy(path, body):
    with open(path, "w", encoding="utf-8") as f:
        f.write("#!/usr/bin/env python3\n" + body)
    os.chmod(path, os.stat(path).st_mode | stat.S_IXUSR)
    return path


def t_marked_ticket_selector_picks_only_eligible_gemini_offline_work():
    GW = _gw()
    events = [
        _ev_file("RM_OK_FIRST", title="Fix pure parser edge case", ts=TS_EARLY),
        _ev_file("RM_WRONG_PROV", title="Codex task", provider="codex", ts=TS_EARLY),
        _ev_file("RM_UNMARKED", title="Unmarked task", provider=None, ts=TS_EARLY),
        _ev_file("RM_NEEDS_LIVE", title="Live bridge check", needs="bridge", ts=TS_EARLY),
        _ev_file("RM_NO_EFFECT", title="No check yet", effect=None, ts=TS_EARLY),
        _ev_file("RM_DONE", title="Already finished", ts=TS_EARLY),
        {"event": "close", "id": "RM_DONE", "sha": "abc1234", "no_code": True, "seat": "OWNER", "ts": TS_MID},
        _ev_file("RM_BLOCKED", title="Blocked ticket", ts=TS_EARLY),
        {"event": "block", "id": "RM_BLOCKED", "reason": "waiting on design", "seat": "BUILD", "ts": TS_MID},
        _ev_file("RM_WAITING", title="Dated wait ticket", ts=TS_EARLY),
        {"event": "wait", "id": "RM_WAITING", "until": TS_FUTURE, "reason": "tomorrow", "seat": "BUILD", "ts": TS_MID},
        _ev_file("RM_CLAIMED", title="Claimed by Archmagi", ts=TS_EARLY),
        _ev_file("RM_HANDED_BACK", title="Handed back earlier", ts=TS_EARLY),
        _ev_file("RM_REMARKED", title="Handed back then remarked", ts=TS_EARLY),
        {"event": "provider", "id": "RM_REMARKED", "to": "gemini", "reason": "ready again", "seat": "OWNER", "ts": TS_LATE},
    ]
    claims = [
        {"event": "take", "ticket": "RM_CLAIMED", "machine": "Archmagi", "time": TS_MID, "claim_id": "c1"},
        {"event": "take", "ticket": "RM_HANDED_BACK", "machine": "WorkDesktop", "time": TS_MID, "claim_id": "c2"},
        {"event": "end", "ticket": "RM_HANDED_BACK", "machine": "WorkDesktop", "time": TS_MID, "claim_id": "c2",
         "outcome": "handed_back", "reason": "needs offline"},
        {"event": "take", "ticket": "RM_REMARKED", "machine": "WorkDesktop", "time": TS_MID, "claim_id": "c3"},
        {"event": "end", "ticket": "RM_REMARKED", "machine": "WorkDesktop", "time": TS_MID, "claim_id": "c3",
         "outcome": "handed_back", "reason": "was missing check"},
    ]
    res = GW.select_marked_tickets(events, claims, hands_off_globs=[], held_mods=[], now=NOW)
    eligible_ids = [it.id for it in res["eligible"]]
    assert eligible_ids == ["RM_OK_FIRST", "RM_REMARKED"], "unexpected eligible: %r" % (eligible_ids,)
    hb_ids = [it.id for it, _why in res["hand_backs"]]
    assert "RM_NEEDS_LIVE" in hb_ids, "expected hand-back: %r" % (hb_ids,)
    # RIMMANDRAKE_FIX_GEMINI_WORKER_TAKES_ENDING_WITHOUT_LANDED_WORK: a marked ticket with no check is no hand-back
    # (27 of them, one commit each, 2026-12-02 to 2026-12-07); the router sends it as a whole job that writes the check
    assert "RM_NO_EFFECT" not in hb_ids, "a no-check ticket was handed back: %r" % (hb_ids,)
    assert any(it.id == "RM_NO_EFFECT" and "whole job" in why for it, why in res["skipped"]), res["skipped"]
    assert "RM_WRONG_PROV" not in hb_ids and "RM_UNMARKED" not in hb_ids, "unmarked/other provider handed back: %r" % (hb_ids,)

    # Re-admission after a `needs` event updating a previously handed-back ticket to offline
    ev_needs_fix = [
        _ev_file("RM_NEEDS_FIXED", title="Originally bridge", needs="bridge", ts=TS_EARLY),
        {"event": "needs", "id": "RM_NEEDS_FIXED", "seat": "DECIDE", "to": "offline", "ts": TS_LATE},
    ]
    claims_hb = [
        {"event": "take", "ticket": "RM_NEEDS_FIXED", "machine": "WorkDesktop", "time": TS_MID, "claim_id": "hb1"},
        {"event": "end", "ticket": "RM_NEEDS_FIXED", "machine": "WorkDesktop", "time": TS_MID, "claim_id": "hb1",
         "outcome": "handed_back", "reason": "needs is 'bridge', not offline", "sha": None},
    ]
    res_needs = GW.select_marked_tickets(ev_needs_fix, claims_hb, hands_off_globs=[], held_mods=[], now=NOW)
    assert [it.id for it in res_needs["eligible"]] == ["RM_NEEDS_FIXED"], res_needs

    # Already-landed ticket is skipped while waiting for Archmagi timer to close it
    claims_landed = [
        {"event": "take", "ticket": "RM_DONE_WAIT", "machine": "WorkDesktop", "time": TS_MID, "claim_id": "l1"},
        {"event": "end", "ticket": "RM_DONE_WAIT", "machine": "WorkDesktop", "time": TS_MID, "claim_id": "l1",
         "outcome": "landed", "reason": "outcome check holds", "sha": "abc1234", "log_lines_delta": 1},
    ]
    res_landed = GW.select_marked_tickets([_ev_file("RM_DONE_WAIT", ts=TS_EARLY)], claims_landed, now=NOW)
    assert not res_landed["eligible"] and any(it.id == "RM_DONE_WAIT" for it, _ in res_landed["skipped"]), res_landed

    # Read-only reference to a held path in ticket title (e.g. `cli.py show`) must NOT falsely refuse the ticket
    ev_ro = [_ev_file("RM_RO_CLI", title="Read-only audit via python3 src/RimMandrake/rimflow/cli.py show <ID>")]
    res_ro = GW.select_marked_tickets(ev_ro, [], hands_off_globs=["src/RimMandrake/rimflow/cli.py"], now=NOW)
    assert [it.id for it in res_ro["eligible"]] == ["RM_RO_CLI"], res_ro


def t_brief_carries_title_prose_outcome_check_and_rules():
    GW = _gw()
    events = [_ev_file("RM_BRIEF_ONE", title="Fix JSON parsing of empty lines",
                       effect="cmd:python3 src/RimMandrake/rimflow/selftest_example.py")]
    world = GW.replay_events(events)
    it = world.items["RM_BRIEF_ONE"]
    brief = GW.build_brief(it, prose="Detailed context: handle trailing newlines cleanly.")
    assert "RM_BRIEF_ONE" in brief
    assert "Fix JSON parsing of empty lines" in brief
    assert "Detailed context: handle trailing newlines cleanly." in brief
    assert "cmd:python3 src/RimMandrake/rimflow/selftest_example.py" in brief
    assert "CLAUDE.md" in brief and "outside_reviewer.md" in brief
    assert "Do NOT commit, push, or run `./publish`" in brief and "infrastructure/state/ledger/" in brief
    assert "Land each finished unit with" not in brief, "brief contradicts itself on inner publishing"
    brief_no_prose = GW.build_brief(it, prose=None)
    assert "RM_BRIEF_ONE" in brief_no_prose and "Fix JSON parsing of empty lines" in brief_no_prose


def t_claim_lands_before_work_and_push_race_takes_next_ticket():
    GW = _gw()
    repo = _make_fake_repo("claim_race")
    claims_path = os.path.join(repo, GW.CLAIMS_REL)
    events = [
        _ev_file("RM_RACE_1", title="First ticket"),
        _ev_file("RM_RACE_2", title="Second ticket"),
    ]
    call_log = []
    publish_attempt = [0]

    def fake_publish(message, paths):
        publish_attempt[0] += 1
        call_log.append(("publish", publish_attempt[0], list(paths)))
        if publish_attempt[0] == 1:
            return False, "CONFLICT in claims.jsonl", None
        return True, "PUBLISHED sha999", "sha999"

    def fake_sync():
        call_log.append(("sync",))
        with open(claims_path, "w", encoding="utf-8") as f:
            f.write(json.dumps({
                "event": "take", "ticket": "RM_RACE_1", "machine": "Archmagi",
                "time": TS_MID, "claim_id": "arch-1",
            }) + "\n")
        return True, "SYNCED"

    taken = GW.claim_next_ticket(
        repo=repo,
        events_reader=lambda: events,
        machine="WorkDesktop",
        now_fn=lambda: NOW,
        publisher=fake_publish,
        syncer=fake_sync,
        resetter=lambda: None,
    )
    assert taken["status"] == "claimed", taken
    assert taken["item"].id == "RM_RACE_2", "did not move to next ticket after push race: %r" % (taken,)
    assert call_log[0][0] == "publish" and GW.CLAIMS_REL in call_log[0][2]
    assert ("sync",) in call_log
    recs = GW.read_claims(claims_path)
    assert any(r.get("event") == "take" and r.get("ticket") == "RM_RACE_2" and r.get("machine") == "WorkDesktop" for r in recs)

    # Now verify end record written cleanly
    GW.append_claim_end(claims_path, ticket="RM_RACE_2", machine="WorkDesktop", claim_id=taken["claim_id"],
                        now=NOW + 60, outcome="landed", reason="fix landed", sha="deadbeef")
    recs2 = GW.read_claims(claims_path)
    state = GW.replay_claims(recs2)
    assert "RM_RACE_2" not in state["active"], "ended claim still active: %r" % (state,)
    assert state["landed"][-1]["sha"] == "deadbeef"

    # Also verify post-rebase race: if another worker's take precedes ours in claims.jsonl, we yield
    claims_path2 = os.path.join(repo, "claims_rebase.jsonl")
    with open(claims_path2, "w", encoding="utf-8") as f:
        f.write(json.dumps({"event": "take", "ticket": "RM_X", "machine": "Archmagi", "time": TS_MID, "claim_id": "a1"}) + "\n")
        f.write(json.dumps({"event": "take", "ticket": "RM_X", "machine": "WorkDesktop", "time": TS_LATE, "claim_id": "w1"}) + "\n")
    assert not GW.claim_is_winner(GW.read_claims(claims_path2), "RM_X", "w1")
    assert GW.claim_is_winner(GW.read_claims(claims_path2), "RM_X", "a1")

    # Even if a rebase merges two takes and publish returns ok=True, the later worker yields and takes next ticket
    repo2 = _make_fake_repo("claim_rebase_race")
    claims_path3 = os.path.join(repo2, GW.CLAIMS_REL)
    pub_calls = [0]

    def fake_publish_rebase(msg, paths):
        pub_calls[0] += 1
        if pub_calls[0] == 1:
            existing = open(claims_path3, encoding="utf-8").read()
            rival = json.dumps({"event": "take", "ticket": "RM_RACE_1", "machine": "Archmagi", "time": TS_MID, "claim_id": "arch_earlier"}) + "\n"
            with open(claims_path3, "w", encoding="utf-8") as f:
                f.write(rival + existing)
        return True, "PUBLISHED sha_rb", "sha_rb"

    res2 = GW.claim_next_ticket(
        repo=repo2,
        events_reader=lambda: events,
        machine="WorkDesktop",
        now_fn=lambda: NOW,
        publisher=fake_publish_rebase,
        syncer=lambda: (True, "SYNCED"),
        hands_off_globs=[],
        held_mods=[],
    )
    assert res2["status"] == "claimed" and res2["item"].id == "RM_RACE_2", res2
    # Yielding a lost race must NOT poison RM_RACE_1 with handed_back: if winner leaves it, RM_RACE_1 is eligible again
    recs_after_yield = GW.read_claims(claims_path3)
    st_yield = GW.replay_claims(recs_after_yield)
    assert "RM_RACE_1" not in st_yield["last_hand_back_ts"], st_yield
    assert not st_yield["handed_back"], st_yield
    recs_winner_left = recs_after_yield + [
        {"event": "end", "ticket": "RM_RACE_1", "machine": "Archmagi", "time": TS_LATE, "claim_id": "arch_earlier",
         "outcome": "left", "reason": "stopped", "sha": None, "log_lines_delta": 1},
    ]
    sel_again = GW.select_marked_tickets(events, recs_winner_left, hands_off_globs=[], held_mods=[], now=NOW)
    assert any(it.id == "RM_RACE_1" for it in sel_again["eligible"]), sel_again


def t_refusals_hand_back_unworkable_tickets_in_code():
    GW = _gw()
    held_mods = ["Contagion", "Stillsand", "PyrelandsMechanics"]
    cases = [
        ("missing check", _ev_file("RM_R1", effect=None), "", "outcome check"),
        ("needs bridge", _ev_file("RM_R2", needs="bridge"), "", "offline"),
        ("live game", _ev_file("RM_R3", title="Verify on live game ArchBig"), "", "live game"),
        ("deploy", _ev_file("RM_R4", title="Run deploy_custom_mods to install"), "", "deploy"),
        ("windows build", _ev_file("RM_R5", title="Build C# dll with dotnet.exe"), "", "Windows build"),
        ("systemd unit", _ev_file("RM_R6", title="Install systemd timer unit"), "", "systemd"),
        ("control store", _ev_file("RM_R7", title="Switch ./pipe off in control store"), "", "control store"),
        ("account plan", _ev_file("RM_R8", title="Update account plan limits"), "", "account plan"),
        ("art install", _ev_file("RM_R9", title="Run art install for new sprites"), "", "art install"),
        ("held mod", _ev_file("RM_R10", title="Fix Stillsand sand dune tuning"), "", "held mod"),
        ("faction work", _ev_file("RM_R11", title="Implement RimUtinni faction work tribes"), "", "faction"),
    ]
    for label, ev, prose, needle in cases:
        it = GW.replay_events([ev]).items[ev["id"]]
        why = GW.refusal_reason(it, prose=prose, held_mods=held_mods)
        assert why is not None and needle.lower() in why.lower(), "case %s: got %r (wanted %r)" % (label, why, needle)

    ok_ev = _ev_file("RM_GOOD", title="Add offline unit test for parser")
    ok_it = GW.replay_events([ok_ev]).items["RM_GOOD"]
    assert GW.refusal_reason(ok_it, prose="Pure Python helper under rimflow.", held_mods=held_mods) is None

    # Verify hand_back writes both claims.jsonl and outside_reviewer_log.md
    repo = _make_fake_repo("refusal_hb")
    bad_it = GW.replay_events([cases[0][1]]).items["RM_R1"]
    GW.record_hand_back(repo, bad_it.id, "WorkDesktop", NOW, "no outcome check on marked ticket")
    recs = GW.read_claims(os.path.join(repo, GW.CLAIMS_REL))
    assert len(recs) == 1 and recs[0]["ticket"] == "RM_R1" and recs[0]["outcome"] == "handed_back", recs
    log_text = open(os.path.join(repo, GW.LOG_REL), encoding="utf-8").read()
    assert "RM_R1" in log_text and "HANDED BACK" in log_text


def t_hands_off_blocks_landing_and_reads_fresh_after_sync_and_before_land():
    GW = _gw()
    repo = _make_fake_repo("hands_off")
    ho_path = os.path.join(repo, GW.HANDS_OFF_REL)
    globs = GW.read_hands_off(ho_path)
    assert GW.matching_hands_off(["src/RimMandrake/rimflow/control.py"], globs) == ["src/RimMandrake/rimflow/control.py"]
    assert GW.matching_hands_off(["design/specs/2026-12-01-work-router/design.md"], globs) == [
        "design/specs/2026-12-01-work-router/design.md"
    ]
    assert GW.matching_hands_off(["src/RimMandrake/rimflow/gemini_worker.py"], globs) == []
    assert GW.matching_hands_off([".claude/hooks/check.py"], [".claude/hooks/*"]) == [".claude/hooks/check.py"]

    # A hand-back must also undo changes a session staged.
    staged_repo = Path(_make_fake_repo("staged_hands_off"))
    def git(*args):
        return subprocess.run(["git", *args], cwd=staged_repo, check=True, capture_output=True).stdout

    git("init", "-b", "main")
    git("config", "user.name", "Fixture")
    git("config", "user.email", "fixture@example.invalid")
    for name in ("held.py", "deleted.py"):
        (staged_repo / name).write_text("original\n")
    git("add", "--", "held.py", "deleted.py")
    git("commit", "-m", "fixture", "--", "held.py", "deleted.py")
    (staged_repo / "held.py").write_text("staged edit\n")
    (staged_repo / "added.py").write_text("staged addition\n")
    git("add", "--", "held.py", "added.py")
    git("rm", "--", "deleted.py")
    GW.default_revert_files(staged_repo, ["held.py", "added.py", "deleted.py"])
    assert not git("status", "--porcelain", "--", "held.py", "added.py", "deleted.py"), "held edits survived cleanup"

    # Block owned by the Work Desktop Gemini worker for a specific ticket is exempt for that ticket only
    block_ho = os.path.join(TMP, "hands_off_block.txt")
    with open(block_ho, "w", encoding="utf-8") as f:
        f.write(
            "# Codex job gates_slim on SteveDesktop\n"
            "src/RimMandrake/rimflow/cli.py\n"
            "# The Gemini worker on the Work Desktop, by tickets that the Conductor marked\n"
            "# (RIMMANDRAKE_OWN_TICKET_3). This block binds every job but that worker.\n"
            "src/RimMandrake/rimflow/list_dispatch.py\n"
            "src/RimMandrake/rimflow/list_effect.py\n"
        )
    own_globs = GW.read_hands_off(block_ho, ticket_id="RIMMANDRAKE_OWN_TICKET_3")
    other_globs = GW.read_hands_off(block_ho, ticket_id="RIMMANDRAKE_OTHER_TICKET")
    assert "src/RimMandrake/rimflow/cli.py" in own_globs, own_globs
    assert "src/RimMandrake/rimflow/list_dispatch.py" not in own_globs, own_globs
    assert "src/RimMandrake/rimflow/list_effect.py" not in own_globs, own_globs
    assert "src/RimMandrake/rimflow/list_dispatch.py" in other_globs, other_globs

    # Dynamic re-read before landing catches a hands_off glob added AFTER sync and BEFORE landing
    reads = []
    published = []
    reverted = []
    fresh_reads = [0]
    events = [_ev_file("RM_HO_1", title="Touch newly_held.py")]

    def fake_sync():
        reads.append("sync")
        return True, "SYNCED"

    def fake_publish(msg, paths):
        published.append((msg, list(paths)))
        return True, "PUBLISHED sha1", "sha1"

    def fake_agy(prompt, model, cwd, state_dir):
        with open(ho_path, "a", encoding="utf-8") as f:
            f.write("src/RimMandrake/rimflow/newly_held.py\n")
        return {"rc": 0, "changed_files": ["src/RimMandrake/rimflow/newly_held.py"], "answer": "edited"}

    def fake_fresh(*a, **k):
        fresh_reads[0] += 1
        return {"verdict": "CLEAN", "records": []}

    def fake_revert(paths):
        reverted.extend(paths)

    out = GW.run_one_pass(
        repo=repo,
        state_dir=os.path.join(TMP, "state_ho"),
        machine="WorkDesktop",
        now_fn=lambda: NOW,
        signin_check=lambda: (True, "ok"),
        syncer=fake_sync,
        events_reader=lambda: events,
        publisher=fake_publish,
        session_runner=fake_agy,
        fresh_reader=fake_fresh,
        effect_runner=_fails_then_holds("ok"),
        reverter=fake_revert,
        changed_files_reader=lambda: ["src/RimMandrake/rimflow/newly_held.py"],
    )
    assert out["action"] == "handed_back", out
    assert "newly_held.py" in out["reason"], out
    assert fresh_reads[0] == 0, "fresh read ran despite pre-landing hands_off hit"
    assert reverted == ["src/RimMandrake/rimflow/newly_held.py"], reverted
    for _msg, paths in published:
        assert "src/RimMandrake/rimflow/newly_held.py" not in paths, "held file was published: %r" % (paths,)


def t_two_stalled_sessions_hand_back_the_ticket():
    GW = _gw()
    claims = [
        {"event": "take", "ticket": "RM_STALL", "machine": "WorkDesktop", "time": TS_EARLY, "claim_id": "s1"},
        {"event": "end", "ticket": "RM_STALL", "machine": "WorkDesktop", "time": TS_EARLY, "claim_id": "s1",
         "outcome": "left", "reason": "timed out", "sha": None, "log_lines_delta": 0},
        {"event": "take", "ticket": "RM_STALL", "machine": "WorkDesktop", "time": TS_MID, "claim_id": "s2"},
        {"event": "end", "ticket": "RM_STALL", "machine": "WorkDesktop", "time": TS_MID, "claim_id": "s2",
         "outcome": "left", "reason": "no progress", "sha": None, "log_lines_delta": 0},
    ]
    st = GW.replay_claims(claims)
    assert st["stalled_streak"].get("RM_STALL") == 2, st
    events = [_ev_file("RM_STALL", title="Stalled ticket")]
    sel = GW.select_marked_tickets(events, claims, hands_off_globs=[], held_mods=[], now=NOW)
    assert not sel["eligible"], sel
    assert any(it.id == "RM_STALL" and "two sessions" in why.lower() for it, why in sel["hand_backs"]), sel

    # Control: if the second session wrote a new log line, streak resets to 0
    claims_prog = list(claims)
    claims_prog[-1] = dict(claims[-1], log_lines_delta=1)
    st2 = GW.replay_claims(claims_prog)
    assert st2["stalled_streak"].get("RM_STALL", 0) == 0, st2

    # Leaving a ticket after writing to outside_reviewer_log.md must NOT revert LOG_REL and MUST publish LOG_REL
    repo_left = _make_fake_repo("left_log_keep")
    reverted_left = []
    pub_left = []

    def sess_writes_log(prompt, model, cwd, sdir):
        GW.append_log_entry(cwd, "RM_LEFT_LOG   2026-12-01 18:00 PST", ["tried fixing, hit snag"])
        return {"rc": 0, "answer": "partial"}

    out_left = GW.run_one_pass(
        repo=repo_left,
        state_dir=os.path.join(TMP, "state_left_log"),
        machine="WorkDesktop",
        now_fn=lambda: NOW,
        signin_check=lambda: (True, "ok"),
        syncer=lambda: (True, "SYNCED"),
        events_reader=lambda: [_ev_file("RM_LEFT_LOG", title="Partial progress")],
        publisher=lambda m, p: pub_left.append((m, list(p))) or (True, "PUBLISHED sha_l", "sha_l"),
        session_runner=sess_writes_log,
        effect_runner=lambda eff, r: ("fails", "still failing"),
        changed_files_reader=lambda: [GW.LOG_REL, "docs/note.md"],
        reverter=lambda ps: reverted_left.extend(ps),
    )
    assert out_left["action"] == "left", out_left
    assert GW.LOG_REL not in reverted_left, reverted_left
    assert any(GW.LOG_REL in paths for _m, paths in pub_left), pub_left


def t_signed_out_agy_writes_one_line_and_stops():
    GW = _gw()
    repo = _make_fake_repo("signed_out")
    fake_agy = _write_fake_agy(
        os.path.join(TMP, "agy_signed_out.py"),
        "import sys\nsys.stderr.write('Fetching available models...\\rError: Please sign in to view available models.\\n')\nsys.exit(1)\n",
    )
    ok, line = GW.check_agy_signin(agy_bin=fake_agy)
    assert not ok and "signed out" in line.lower() and "Please sign in" in line, (ok, line)

    synced = []
    lines = []
    out = GW.run_one_pass(
        repo=repo,
        state_dir=os.path.join(TMP, "state_so"),
        machine="WorkDesktop",
        now_fn=lambda: NOW,
        signin_check=lambda: GW.check_agy_signin(agy_bin=fake_agy),
        syncer=lambda: synced.append(1) or (True, "SYNCED"),
        events_reader=lambda: [],
        publisher=lambda m, p: (True, "ok", "sha"),
        printer=lines.append,
    )
    assert out["action"] == "signed_out", out
    assert not synced, "signed-out worker synced the repo"
    assert len(lines) == 1 and "signed out" in lines[0].lower(), lines
    stdout = io.StringIO()
    with patch.object(GW, "check_agy_signin", return_value=(False, line)), \
            patch.object(GW, "agent_storage_root", return_value=os.path.join(TMP, "state_so")), \
            contextlib.redirect_stdout(stdout):
        assert GW.main(["once", "--repo", repo]) == 0
    assert stdout.getvalue().splitlines() == [line], stdout.getvalue()


def t_stop_file_ends_cleanly_and_waits_until_removed():
    GW = _gw()
    repo = _make_fake_repo("stop_file")
    stop_path = os.path.join(repo, GW.STOP_REL)
    def sync_stop():
        Path(stop_path).write_text("owner requested pause\n", encoding="utf-8")
        return True, "SYNCED"

    events = [_ev_file("RM_STOP_1", title="Should not be claimed while STOP exists")]
    claimed = []
    published = []
    lines = []
    out = GW.run_one_pass(
        repo=repo,
        state_dir=os.path.join(TMP, "state_stop"),
        machine="WorkDesktop",
        now_fn=lambda: NOW,
        signin_check=lambda: (True, "ok"),
        syncer=sync_stop,
        events_reader=lambda: events,
        publisher=lambda m, p: published.append((m, p)) or (True, "ok", "sha"),
        session_runner=lambda *a, **k: claimed.append(1) or {"rc": 0},
        effect_runner=lambda _check, _repo: ("fails", "fixture outcome"),
        changed_files_reader=lambda: [],
        printer=lines.append,
    )
    assert out["action"] == "stopped", out
    assert not claimed, "claimed a ticket while STOP existed"
    assert not published, "landed commits while STOP existed"
    assert os.path.isfile(os.path.join(TMP, "state_stop", "where.json"))

    # Remove STOP -> next pass proceeds
    os.remove(stop_path)
    out2 = GW.run_one_pass(
        repo=repo,
        state_dir=os.path.join(TMP, "state_stop"),
        machine="WorkDesktop",
        now_fn=lambda: NOW + 300,
        signin_check=lambda: (True, "ok"),
        syncer=lambda: (True, "SYNCED"),
        events_reader=lambda: [],
        publisher=lambda m, p: published.append((m, p)) or (True, "ok", "sha"),
    )
    assert out2["action"] == "idle", out2


def t_loop_runs_fresh_agy_session_with_storage_outside_repo_and_default_model():
    GW = _gw()
    repo = _make_fake_repo("loop_fresh")
    state_dir = os.path.join(TMP, "agent_storage_root", "gemini_worker")
    argv_log = os.path.join(TMP, "agy_argv.json")
    fake_agy = _write_fake_agy(
        os.path.join(TMP, "agy_fake_work.py"),
        "import json, os, sys\n"
        "if len(sys.argv) > 1 and sys.argv[1] == 'models':\n"
        "    print('gemini-4-neon-high')\n"
        "    sys.exit(0)\n"
        "open(%r, 'w').write(json.dumps(sys.argv[1:]))\n"
        "print('SESSION DONE')\n" % (argv_log,),
    )
    assert GW.resolve_model(env={}) == GL.DEFAULT_MODEL
    # Verify no account/key/host is named in worker source
    src_text = open(os.path.join(HERE, "gemini_worker.py"), encoding="utf-8").read()
    for forbidden in ("ANTHROPIC_API_KEY", "GEMINI_API_KEY", "us-gov.", "aiplatform.googleapis.com"):
        assert forbidden not in src_text, "forbidden credential/host literal in gemini_worker.py: %s" % forbidden

    res = GW.invoke_agy_session(
        prompt="Work ticket RM_TEST",
        model=GW.resolve_model(env={}),
        cwd=repo,
        session_dir=os.path.join(state_dir, "sessions", "RM_TEST"),
        agy_bin=fake_agy,
    )
    assert res["rc"] == 0, res
    argv = json.loads(open(argv_log, encoding="utf-8").read())
    assert "--print" in argv and "--continue" not in argv, argv
    assert "--model" in argv and argv[argv.index("--model") + 1] == GL.DEFAULT_MODEL, argv
    assert os.path.isfile(os.path.join(state_dir, "sessions", "RM_TEST", "prompt.md"))
    assert os.path.isfile(os.path.join(state_dir, "sessions", "RM_TEST", "answer.md"))
    # Ensure nothing was written under repo ledger or repo root scratch
    assert not os.path.exists(os.path.join(repo, "infrastructure", "state", "ledger"))

    # End-to-end happy path: claim -> fresh agy session -> fresh blind read -> outcome check -> land fix + STATUS.md
    e2e_repo = _make_fake_repo("e2e_happy")
    e2e_events = [_ev_file("RM_E2E_1", title="Fix pure helper")]
    e2e_pub = []
    e2e_claim_order = []
    e2e_fr = []

    def e2e_publish(msg, paths):
        e2e_pub.append((msg, list(paths)))
        sha = "1234567890" if "work desktop gemini worker fix" in msg else "abcdef1234"
        if GW.CLAIMS_REL in paths:
            claims = GW.read_claims(os.path.join(e2e_repo, GW.CLAIMS_REL))
            if "RM_E2E_1" in GW.replay_claims(claims)["active"]:
                e2e_claim_order.append("take published")
        return True, "PUBLISHED " + sha, sha

    def e2e_session(prompt, model, cwd, sdir):
        e2e_claim_order.append("session started")
        target = os.path.join(cwd, "src", "RimMandrake", "rimflow", "helper_fix.py")
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "w", encoding="utf-8") as f:
            f.write("def fixed():\n    return 42\n")
        return {"rc": 0, "answer": "done"}

    def e2e_fresh_read(repo_, ch, bp, tf, mn, sd):
        e2e_fr.append(list(ch))
        return {"verdict": "CLEAN", "reads": 1, "records": []}

    e2e_out = GW.run_one_pass(
        repo=e2e_repo,
        state_dir=os.path.join(TMP, "state_e2e"),
        machine="WorkDesktop",
        now_fn=lambda: NOW,
        signin_check=lambda: (True, "ok"),
        syncer=lambda: (True, "SYNCED"),
        events_reader=lambda: e2e_events,
        publisher=e2e_publish,
        session_runner=e2e_session,
        fresh_reader=e2e_fresh_read,
        effect_runner=_fails_then_holds("all green"),
        changed_files_reader=lambda: ["src/RimMandrake/rimflow/helper_fix.py"],
    )
    assert e2e_out["action"] == "landed" and e2e_out["sha"] == "1234567890", e2e_out
    assert e2e_claim_order == ["take published", "session started"], e2e_claim_order
    assert e2e_fr == [["src/RimMandrake/rimflow/helper_fix.py"]], e2e_fr
    assert len(e2e_pub) == 3, "expected claim + fix + end/status publishes, got %r" % (e2e_pub,)
    status_md = open(os.path.join(e2e_repo, GW.STATUS_REL), encoding="utf-8").read()
    assert "RM_E2E_1" in status_md and "1234567890" in status_md, status_md

    # Storage guard refuses path inside repo or $HOME top-level
    for bad in (os.path.join(repo, "state"), os.path.expanduser("~")):
        raised = False
        try:
            GW.validate_state_dir(bad, repo=repo)
        except ValueError:
            raised = True
        assert raised, "validate_state_dir accepted forbidden path: %s" % bad


def t_concurrent_fresh_reads_keep_separate_verdicts():
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    GW = _gw()
    repo = _make_fake_repo("fresh_read_concurrent")
    state = os.path.join(TMP, "fresh_concurrent_state")
    sync = Barrier(2)

    def review(verdict):
        def runner(prompt, model, cwd, session_dir):
            folder = Path(session_dir)
            folder.mkdir(parents=True, exist_ok=True)
            answer = folder / "answer.md"
            answer.write_text("VERDICT: " + verdict)
            sync.wait(timeout=5)
            return {"rc": 0, "answer": answer.read_text()}

        return GW.run_fresh_read(repo, [verdict + ".py"], [], [], GL.DEFAULT_MODEL,
                                 state, agy_runner=runner, record_status=False)["verdict"]

    with patch.object(GW.time, "time", return_value=NOW), ThreadPoolExecutor(2) as pool:
        assert list(pool.map(review, ("CLEAN", "FAULT"))) == ["CLEAN", "FAULT"]


def t_fresh_read_runs_once_beside_code_fix_without_diff_or_ticket():
    GW = _gw()
    assert all(GW._is_code_file(path) for path in ("publish", "sync"))
    repo = _make_fake_repo("fresh_read")
    fixed_file = "src/RimMandrake/rimflow/sample_mod.py"
    boundary_file = "design/specs/2026-12-01-sample/boundary.md"
    test_file = "src/RimMandrake/rimflow/selftest_sample.py"
    for rel, txt in ((fixed_file, "def f():\n    return 1\n"),
                     (boundary_file, "# Sample\n## PROMISES\n- **f_returns_one.**\n"),
                     (test_file, "def main():\n    return 0\n")):
        p = os.path.join(repo, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(txt)

    seen_prompts = []
    review_calls = []

    def fake_agy(prompt, model, cwd, session_dir):
        seen_prompts.append(prompt)
        return {"rc": 0, "answer": "VERDICT: CLEAN\nNo significant faults found."}

    def fake_review_status(action, path):
        review_calls.append((action, path))
        return True, "CLEAN recorded"

    out = GW.run_fresh_read(
        repo=repo,
        changed_files=[fixed_file],
        boundary_pages=[boundary_file],
        test_files=[test_file],
        model=GL.DEFAULT_MODEL,
        state_dir=os.path.join(TMP, "state_fr"),
        agy_runner=fake_agy,
        review_status_runner=fake_review_status,
    )
    assert len(seen_prompts) == 1, "fresh read must run exactly once, got %d" % len(seen_prompts)
    prompt = seen_prompts[0]
    assert fixed_file in prompt and boundary_file in prompt and test_file in prompt
    assert "code_review.md" in prompt
    assert "git diff" not in prompt.lower() and "reasoning" not in prompt.lower()
    assert out["verdict"] == "CLEAN" and out["reads"] == 1
    assert ("mark-clean", fixed_file) in review_calls
    assert not os.path.exists(os.path.join(repo, "infrastructure", "state", "ledger"))

    # Fault case: records flag and still never runs a third read (reads == 1)
    seen_prompts.clear()
    review_calls.clear()
    untouched = "src/RimMandrake/rimflow/second_mod.py"
    Path(repo, untouched).write_text("def second():\n    return 2\n")

    def fake_agy_fault(prompt, model, cwd, session_dir):
        seen_prompts.append(prompt)
        fixed = Path(cwd, fixed_file)
        fixed.write_text(fixed.read_text() + "# repair\n")
        return {"rc": 0, "answer": "VERDICT: FAULT\nFixed edge case and flagged."}

    out2 = GW.run_fresh_read(
        repo=repo,
        changed_files=[fixed_file, untouched],
        boundary_pages=[boundary_file],
        test_files=[test_file],
        model=GL.DEFAULT_MODEL,
        state_dir=os.path.join(TMP, "state_fr2"),
        agy_runner=fake_agy_fault,
        review_status_runner=fake_review_status,
    )
    assert len(seen_prompts) == 1 and out2["verdict"] == "FAULT" and out2["reads"] == 1
    assert review_calls == [("flag", fixed_file)], review_calls
    # Selftest files must not be flagged when a non-test code file was also changed
    review_calls.clear()
    out_nt = GW.run_fresh_read(
        repo=repo,
        changed_files=[fixed_file, test_file],
        boundary_pages=[boundary_file],
        test_files=[test_file],
        model=GL.DEFAULT_MODEL,
        state_dir=os.path.join(TMP, "state_fr_nt"),
        agy_runner=fake_agy_fault,
        review_status_runner=fake_review_status,
    )
    assert ("flag", fixed_file) in review_calls and ("flag", test_file) not in review_calls, review_calls

    # Missing explicit VERDICT line must be UNMEASURED (never silently CLEAN)
    out_missing = GW.run_fresh_read(
        repo=repo,
        changed_files=[fixed_file],
        boundary_pages=[boundary_file],
        test_files=[test_file],
        model=GL.DEFAULT_MODEL,
        state_dir=os.path.join(TMP, "state_fr_miss"),
        agy_runner=lambda p, m, c, s: {"rc": 0, "answer": "Looks fine but omitted verdict tag."},
        review_status_runner=fake_review_status,
    )
    assert out_missing["verdict"] == "UNMEASURED", out_missing

    # Unmodified boundary.md discovery via boundary_pages.d
    b_real, t_real = GW.find_related_boundary_and_tests(GW.REPO, ["src/RimMandrake/rimflow/gemini_worker.py"])
    assert "design/specs/2026-12-01-work-desktop-gemini-worker/boundary.md" in b_real, b_real
    assert "src/RimMandrake/rimflow/selftest_gemini_worker.py" in t_real, t_real

    # End-to-end wiring: run_one_pass runs fresh read before fix commit, records status AFTER fix commit,
    # and refuses to land if fresh read verdict is UNMEASURED
    fr_calls = []
    call_order = []
    events = [_ev_file("RM_FR_CODE", title="Fix sample_mod.py")]
    GW.run_one_pass(
        repo=repo,
        state_dir=os.path.join(TMP, "state_fr_e2e"),
        machine="WorkDesktop",
        now_fn=lambda: NOW,
        signin_check=lambda: (True, "ok"),
        syncer=lambda: (True, "SYNCED"),
        events_reader=lambda: events,
        publisher=lambda msg, paths: (call_order.append(("pub", list(paths))) or (True, "PUBLISHED sha_fr", "sha_fr")),
        session_runner=lambda p, m, c, s: {"rc": 0, "answer": "fixed"},
        fresh_reader=lambda r, ch, bp, tf, mn, sd: (
            fr_calls.append(list(ch)) or call_order.append(("fresh_read", list(ch)))
            or {"verdict": "CLEAN", "reads": 1, "records": [], "code_files": list(ch)}
        ),
        review_status_runner=lambda act, rel: (call_order.append(("status", act, rel)) or (True, "OK")),
        effect_runner=_fails_then_holds("ok"),
        changed_files_reader=lambda: [fixed_file],
    )
    assert fr_calls == [[fixed_file]], fr_calls
    kinds = [c[0] for c in call_order]
    # The fix publish must precede review_status_runner so code_review_status.py sees committed bytes
    fix_pub_idx = next(i for i, c in enumerate(call_order) if c[0] == "pub" and fixed_file in c[1])
    status_idx = kinds.index("status")
    assert kinds.index("fresh_read") < fix_pub_idx, call_order
    assert fix_pub_idx < status_idx, call_order

    # UNMEASURED fresh read refuses to land and reverts changed files
    reverted_unm = []
    repo_unm = _make_fake_repo("fr_unmeasured")
    out_unm = GW.run_one_pass(
        repo=repo_unm,
        state_dir=os.path.join(TMP, "state_fr_unm"),
        machine="WorkDesktop",
        now_fn=lambda: NOW,
        signin_check=lambda: (True, "ok"),
        syncer=lambda: (True, "SYNCED"),
        events_reader=lambda: [_ev_file("RM_FR_UNM", title="Unmeasured fresh read")],
        publisher=lambda msg, paths: (True, "PUBLISHED sha_u", "sha_u"),
        session_runner=lambda p, m, c, s: {"rc": 0, "answer": "fixed"},
        fresh_reader=lambda r, ch, bp, tf, mn, sd: {"verdict": "UNMEASURED", "reads": 1, "records": []},
        effect_runner=_fails_then_holds("ok"),
        changed_files_reader=lambda: [fixed_file],
        reverter=lambda ps: reverted_unm.extend(ps),
    )
    assert out_unm["action"] == "left", out_unm
    assert reverted_unm == [fixed_file], reverted_unm


def t_status_file_reports_pass_and_lands_only_on_results():
    GW = _gw()
    repo = _make_fake_repo("status_test")
    claims = [
        {"event": "take", "ticket": "RM_LANDED", "machine": "WorkDesktop", "time": "2026-12-02T01:00:00Z", "claim_id": "c1"},
        {"event": "end", "ticket": "RM_LANDED", "machine": "WorkDesktop", "time": "2026-12-02T01:20:00Z", "claim_id": "c1",
         "outcome": "landed", "reason": "done", "sha": "abc1234567"},
        {"event": "take", "ticket": "RM_HB", "machine": "WorkDesktop", "time": "2026-12-02T01:30:00Z", "claim_id": "c2"},
        {"event": "end", "ticket": "RM_HB", "machine": "WorkDesktop", "time": "2026-12-02T01:31:00Z", "claim_id": "c2",
         "outcome": "handed_back", "reason": "no outcome check on marked ticket"},
    ]
    md = GW.render_status(
        last_pass_epoch=NOW,
        ticket_in_hand=None,
        claims_records=claims,
        waiting_for_conductor=["RM_HB: no outcome check on marked ticket"],
    )
    assert "PST" in md or "PDT" in md, md
    assert "RM_LANDED" in md and "abc1234567" in md, md
    assert "RM_HB" in md and "no outcome check on marked ticket" in md, md
    assert "Ticket in hand" in md and "none" in md, md

    # No-op pass must NOT land STATUS.md
    published = []
    out = GW.run_one_pass(
        repo=repo,
        state_dir=os.path.join(TMP, "state_noop"),
        machine="WorkDesktop",
        now_fn=lambda: NOW,
        signin_check=lambda: (True, "ok"),
        syncer=lambda: (True, "SYNCED"),
        events_reader=lambda: [],
        publisher=lambda m, p: published.append((m, list(p))) or (True, "ok", "sha"),
    )
    assert out["action"] == "idle", out
    assert not published, "no-op pass landed STATUS.md: %r" % (published,)

    # Hand-back pass DOES land STATUS.md alongside claims + log
    events = [_ev_file("RM_NEEDS_CHECK", needs="bridge")]
    out2 = GW.run_one_pass(
        repo=repo,
        state_dir=os.path.join(TMP, "state_noop"),
        machine="WorkDesktop",
        now_fn=lambda: NOW,
        signin_check=lambda: (True, "ok"),
        syncer=lambda: (True, "SYNCED"),
        events_reader=lambda: events,
        publisher=lambda m, p: published.append((m, list(p))) or (True, "ok", "sha"),
    )
    assert out2["action"] == "handed_back", out2
    assert published and any(GW.STATUS_REL in paths for _m, paths in published), published


def t_publish_failure_keeps_finished_fix_and_retries_without_another_session():
    GW = _gw()
    repo = Path(_make_fake_repo("publish_failure"))
    upstream = Path(TMP) / "publish_failure_origin.git"
    state = Path(TMP) / "publish_failure_state"
    ticket = "RM_KEEP_FINISHED_FIX"
    fix = "finished.py"
    binary = "new.bin"
    obsolete = "obsolete.txt"
    context = "\n".join("# context %d" % n for n in range(12)) + "\n"
    output = "pipeline checks: selected tests\nPASS early check\nFAIL actual publish check\n"
    retry_output = "pipeline checks: selected tests\nFAIL still red on retry\n"

    def git(*args, cwd=repo):
        return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True).stdout

    git("init", "-b", "main")
    git("init", "--bare", "-b", "main", str(upstream))
    git("config", "user.name", "Fixture")
    git("config", "user.email", "fixture@example.invalid")
    git("remote", "add", "origin", str(upstream))
    (repo / fix).write_text("# old\n" + context)
    (repo / obsolete).write_text("obsolete\n")

    def publish_commit(message, paths):
        if (upstream / "refs/heads/main").is_file():
            git("reset", "-q", "HEAD", "--", *paths)
        git("add", "--all", "--", *paths)
        git("commit", "-m", message, "--", *paths)
        git("push", "origin", "HEAD:main")
        return True, "PUBLISHED", git("rev-parse", "HEAD").decode().strip()

    publish_commit("fixture base", ["infrastructure", "src", fix, obsolete])
    attempts = []
    sessions = []
    reviews = []
    review_marks = []
    record_failures = []
    holds = []
    hold_during_check = False
    break_outcome = False
    events = [_ev_file(ticket, effect="path-has:finished.py:fixed")]

    def publisher(message, paths):
        if fix not in paths:
            if "publish_failed" in message and "still red on retry" in (repo / GW.CLAIMS_REL).read_text():
                if not record_failures:
                    record_failures.append(message)
                    git("add", "--all", "--", *paths)
                    git("commit", "-m", message, "--", *paths)
                    return False, "record push lost its connection", None
            return publish_commit(message, paths)
        attempts.append(message)
        if len(attempts) == 1:
            # A refusal of form leaves the attempted commit on HEAD.
            git("add", "--all", "--", *paths)
            git("commit", "-m", message, "--", *paths)
            return False, output, None
        if len(attempts) == 2:
            return False, retry_output, None
        return publish_commit(message, paths)

    def session(*args):
        sessions.append(args)
        (repo / fix).write_text("# fixed\n" + context)
        (repo / binary).write_bytes(b"\x00\xff")
        (repo / obsolete).unlink()
        return {"rc": 0}

    def effect(_check, _repo):
        applied = ((repo / fix).read_text().startswith("# fixed\n") and (repo / binary).is_file()
                   and not (repo / obsolete).exists())
        if applied and hold_during_check:
            holds.append(fix)
        return ("holds" if applied and not break_outcome else "fails"), "fixture outcome"

    def fresh_read(*args):
        reviews.append(args)
        return {"verdict": "CLEAN"}

    def mark_review(action, path):
        review_marks.append((action, path))
        return True, "fixture review record"

    def sync():
        git("fetch", "origin", "main")
        git("reset", "--keep", "origin/main")
        return True, "SYNCED"

    def one_pass():
        return GW.run_one_pass(repo=str(repo), state_dir=str(state), machine="Fixture", now_fn=lambda: NOW,
                               signin_check=lambda: (True, "ok"), syncer=sync, events_reader=lambda: events,
                               publisher=publisher, session_runner=session, effect_runner=effect,
                               fresh_reader=fresh_read, review_status_runner=mark_review,
                               preland_hands_off_reader=lambda: list(holds))

    result = one_pass()
    claims_path = repo / GW.CLAIMS_REL
    waiting = GW.read_claims(claims_path)[-1]
    assert waiting["outcome"] == "publish_failed", (
        "finished fix vanished without a publish_failed record: %s; new file exists=%s"
        % (result, (repo / binary).exists())
    )
    patch = Path(waiting["patch_path"])
    assert patch.resolve().is_relative_to(state.resolve()) and patch.is_file(), waiting
    assert Path(waiting["log_path"]).read_text() == output, waiting
    assert "FAIL actual publish check" in waiting["reason"], waiting
    branch = "gemini-worker/" + ticket
    assert waiting["branch"] == branch, waiting
    assert git("show", "refs/heads/" + branch + ":" + binary, cwd=upstream) == b"\x00\xff"
    assert git("status", "--porcelain") == b"", git("status", "--porcelain")
    status = (repo / GW.STATUS_REL).read_text()
    assert ticket in status.split("## Waiting for Conductor", 1)[1], status
    assert not GW.select_marked_tickets(events, GW.read_claims(claims_path))["eligible"]

    (repo / fix).write_text("# conflicting upstream edit\n" + context)
    publish_commit("change the patch context", [fix])
    one_pass()
    waiting = GW.read_claims(claims_path)[-1]
    assert waiting["outcome"] == "publish_failed" and "no longer applies" in waiting["reason"], waiting
    assert len(attempts) == len(sessions) == 1
    assert patch.is_file() and git("status", "--porcelain") == b""

    (repo / fix).write_text("# old\n" + context + "# unrelated upstream edit\n")
    publish_commit("edit a separate part of the reviewed file", [fix])
    one_pass()
    assert len(attempts) == 1, "an edit of the reviewed bytes reached publish"
    assert "reviewed" in GW.read_claims(claims_path)[-1]["reason"]

    (repo / fix).write_text("# old\n" + context)
    publish_commit("restore the patch context", [fix])
    break_outcome = True
    one_pass()
    assert len(attempts) == 1, "a kept patch that no longer holds reached publish"
    assert "outcome check fails" in GW.read_claims(claims_path)[-1]["reason"]
    break_outcome = False
    hold_during_check = True
    one_pass()
    assert len(attempts) == 1, "a hold that appeared during the retry check did not prevent publish"
    assert "hands_off.txt" in GW.read_claims(claims_path)[-1]["reason"]
    assert git("status", "--porcelain") == b""
    hold_during_check = False
    holds.clear()

    assert one_pass()["action"] == "publish_failed"
    assert len(record_failures) == 1 and len(attempts) == 2 and len(sessions) == 1
    assert any(p.read_text() == retry_output for p in patch.parent.glob("retry-*.log"))
    assert git("status", "--porcelain") == b""
    assert one_pass()["action"] == "landed"
    assert (repo / fix).read_text() == "# fixed\n" + context
    assert (repo / binary).read_bytes() == b"\x00\xff" and not (repo / obsolete).exists()
    assert len(attempts) == 3 and len(sessions) == 1
    assert len(reviews) == 1 and review_marks == [("mark-clean", fix)], (reviews, review_marks)
    claims = GW.read_claims(claims_path)
    assert sum(rec["event"] == "take" for rec in claims) == 1, claims
    assert claims[-1]["outcome"] == "landed", claims
    assert ticket not in (repo / GW.STATUS_REL).read_text().split("## Waiting for Conductor", 1)[1]


def t_kept_branch_names_are_valid_git_refs_even_for_colon_bearing_tickets():
    """2026-12-09: a kept quiet-scan or whole-job ticket id carrying a ':' (e.g. the claim_key
    `quiet_scan:src/RimMandrake/foo.py`) built a branch name with that ':' still in it. Git refuses
    such a push (':' is the refspec src/dst separator), so `push_kept_branch` raised and the finished
    fix's branch never reached origin while still being reported kept. `sanitize_ref_branch` must turn
    every ticket id this worker can see (quiet_scan:, whole_job:, a plain ticket id) into a name that
    `git check-ref-format` accepts, and `keep_failed_fix` -> `push_kept_branch` must actually land that
    branch on origin."""
    GW = _gw()
    repo = Path(_make_fake_repo("kept_branch_colon"))

    def git(*args, cwd=repo):
        return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True).stdout

    upstream = Path(TMP) / "kept_branch_colon_origin.git"
    git("init", "-b", "main")
    git("init", "--bare", "-b", "main", str(upstream))
    git("config", "user.name", "Fixture")
    git("config", "user.email", "fixture@example.invalid")
    git("remote", "add", "origin", str(upstream))
    fixed = "fixed.py"
    (repo / fixed).write_text("# old\n")
    git("add", fixed)
    git("commit", fixed, "-m", "fixture base")
    git("push", "origin", "main")

    def check_one(ticket, binary_tag):
        (repo / fixed).write_text("# fixed %s\n" % binary_tag)
        folder = Path(TMP) / ("kept_branch_colon_folder_" + binary_tag)
        folder.mkdir(parents=True, exist_ok=True)
        base, tree = GW.save_fix_patch(repo, folder, [fixed])
        record = GW.claim_end(ticket, "Fixture", "claim-" + binary_tag, NOW, "publish_failed",
                              "publish failed: fixture", log_lines_delta=1)
        pending = GW.keep_failed_fix(repo, folder, (base, tree), [fixed], record, "fixture output\n", None)
        assert "branch_error" not in record, (
            "push_kept_branch raised for ticket %r: %s" % (ticket, record.get("branch_error")))
        branch = record["branch"]
        rc = subprocess.run(["git", "check-ref-format", "refs/heads/" + branch]).returncode
        assert rc == 0, "sanitize_ref_branch produced an invalid ref %r for ticket %r (rc=%d)" % (
            branch, ticket, rc)
        shown = git("show", "refs/heads/" + branch + ":" + fixed, cwd=upstream)
        assert shown == ("# fixed %s\n" % binary_tag).encode(), (ticket, branch, shown)
        GW.clean_publish_attempt(repo, folder, pending)
        return branch

    # Worst case over every branch-name source this worker builds: a plain ticket id, a
    # "quiet_scan:<path>" claim key (the reported bug, ':' plus '/'), and a "whole_job:<name>" claim
    # key (prefixed to "whole-jobs/<name>" before sanitizing). Left out: ticket ids containing the
    # other git-ref-illegal characters (space ~ ^ ? * [ \ .. @{); sanitize_ref_branch's own fuzz check
    # below covers those over 500 random cases instead of one fixed id per case here.
    cases = [
        ("RM_PLAIN_TICKET", "plain"),
        (GW.quiet_scan_claim_key("src/RimMandrake/foo.py"), "quiet"),
        (GW.whole_job_claim_key("RM_SOMETHING-abcd1234"), "whole"),
    ]
    seen_branches = set()
    for ticket, tag in cases:
        branch = check_one(ticket, tag)
        assert branch not in seen_branches, (branch, seen_branches)
        seen_branches.add(branch)
    # Only the fixture file this test touches must be clean after each kept-and-cleaned cycle; the
    # repo fixture also seeds untracked support files (hands_off.txt, mod_owner_hold.json, ...) that
    # no step here ever adds, so they stay untracked on purpose and are not part of this check.
    assert git("status", "--porcelain", "--", fixed) == b"", git("status", "--porcelain", "--", fixed)
    print("t_kept_branch_names_are_valid_git_refs_even_for_colon_bearing_tickets: %d ticket-id cases, "
          "0 git check-ref-format failures" % len(cases))


def t_sanitize_ref_branch_holds_over_fuzzed_bad_ref_characters():
    """Fuzz sanitize_ref_branch over every character git-check-ref-format(1) refuses (control chars,
    space, ~ ^ : ? * [ \\, '..', '@{', a '.'-only component, a component ending '.lock') mixed with
    ordinary ticket-id characters, and prove every output passes `git check-ref-format` for
    `refs/heads/gemini-worker/<sanitized>` -- the exact ref push_kept_branch builds."""
    import random

    GW = _gw()
    random.seed(20261213)  # fixed seed: deterministic, reproducible worst-case report
    edge_cases = [
        "",
        ":::",
        "///",
        "...",
        ".lock",
        "foo.lock",
        "a/foo.lock/b",
        "foo.lock.lock",
        "quiet_scan:src/Cargo.lock",
        "a/.hidden",
        "a.",
        "a/./b",
        "a/../b",
        "a@{b",
        "a\nb\rc",
    ]
    fuzz_tokens = list(" ~^:?*[\\\t\n\r\x01\x1f\x7f@{}.." + "abcXYZ019/_-") + [".lock"]
    cases = 500
    inputs = edge_cases + [
        "".join(random.choice(fuzz_tokens) for _ in range(random.randint(1, 60)))
        for _ in range(cases)
    ]
    worst_len = 0
    checked = 0
    fails = []
    for raw in inputs:
        branch = "gemini-worker/" + GW.sanitize_ref_branch(raw)
        worst_len = max(worst_len, len(branch))
        checked += 1
        rc = subprocess.run(["git", "check-ref-format", "refs/heads/" + branch],
                            capture_output=True).returncode
        if rc != 0:
            fails.append((raw, branch))
    print("t_sanitize_ref_branch_holds_over_fuzzed_bad_ref_characters: checked=%d worst_len=%d limit=%d "
          "fails=%d" % (checked, worst_len, len(inputs), len(fails)))
    assert not fails, fails[:5]


def t_landed_fix_recovers_failed_end_record():
    import selftest_gemini_worker_slots as S

    GW = _gw()
    upstream, coord, state = S._make_git_fixture("end_record_retry")
    sync, publish, _ = S._make_git_sync_and_publish(upstream)
    ticket = "RM_END_RETRY"
    sessions = []

    def session(_prompt, _model, checkout, _session_dir, timeout=None):
        sessions.append(checkout)
        Path(checkout, "result.txt").write_text("DONE\n", encoding="utf-8")
        return {"rc": 0}

    def fail_end(repo, message, paths):
        if message.startswith("gemini-worker: landed"):
            return False, "connection lost during end publish", None
        return publish(repo, message, paths)

    args = dict(repo=str(coord), state_dir=str(state), slots=1, now_fn=lambda: NOW,
                signin_check=lambda: (True, "ok"), syncer=lambda: sync(coord), slot_syncer=sync,
                events_reader=lambda: [_ev_file(ticket, effect="path-has:result.txt::DONE")],
                session_runner=session)
    first = GW.run_slots_pass(slot_publisher=fail_end, **args)
    sync(coord)
    assert (coord / "result.txt").is_file()
    assert ticket in GW.replay_claims(GW.read_claims(coord / GW.CLAIMS_REL))["active"]
    GW.run_slots_pass(slot_publisher=publish, **args)
    sync(coord)
    claims = GW.read_claims(coord / GW.CLAIMS_REL)
    assert [r["event"] for r in claims] == ["take", "end"], (first, claims)
    assert claims[0]["claim_id"] == claims[1]["claim_id"] and claims[1]["outcome"] == "landed", claims
    assert len(sessions) == 1, sessions


def t_a_slot_clones_and_catches_up_from_the_coordinator_on_this_disk():
    import selftest_gemini_worker_slots as S
    S.t_a_slot_clones_and_catches_up_from_the_coordinator_on_this_disk()


def t_a_slot_whose_sync_fails_retries_and_a_sync_end_is_no_stalled_session():
    import selftest_gemini_worker_slots as S
    S.t_a_slot_whose_sync_fails_retries_and_a_sync_end_is_no_stalled_session()


def t_waiting_for_conductor_drops_a_publish_failure_whose_ticket_is_closed():
    import selftest_gemini_worker_slots as S
    S.t_waiting_for_conductor_drops_a_publish_failure_whose_ticket_is_closed()


def t_an_unmarked_ticket_whose_whole_job_is_in_hand_is_not_taken_again():
    import selftest_gemini_worker_slots as S
    S.t_an_unmarked_ticket_whose_whole_job_is_in_hand_is_not_taken_again()


def t_a_ticket_the_archmagi_lane_holds_is_not_taken():
    import selftest_gemini_worker_slots as S
    S.t_a_ticket_the_archmagi_lane_holds_is_not_taken()


def t_publish_probe_hang_guard_is_ten_times_the_longest_seen_start():
    import selftest_tests_read_no_live_settings as LIVE
    problems = LIVE.probe_guard_problems()
    assert not problems, problems


def t_a_take_with_no_end_and_no_live_job_is_released_at_pass_start():
    import selftest_gemini_worker_slots as S
    S.t_a_take_with_no_end_and_no_live_job_is_released_at_pass_start()


def t_a_slot_repairs_its_faults_of_form_and_the_job_goes_on():
    import selftest_gemini_worker_slots as S
    S.t_a_slot_repairs_its_faults_of_form_and_the_job_goes_on()


def t_slots_run_multiple_tickets_in_isolated_checkouts_within_cap():
    import selftest_gemini_worker_slots as S
    S.t_slots_run_multiple_tickets_in_isolated_checkouts_within_cap()


def t_slots_never_overlap_tickets_naming_same_file():
    import selftest_gemini_worker_slots as S
    S.t_slots_never_overlap_tickets_naming_same_file()


def t_wedged_slot_ends_by_hang_guard_without_blocking_other_slots():
    import selftest_gemini_worker_slots as S
    S.t_wedged_slot_ends_by_hang_guard_without_blocking_other_slots()


def t_slot_landings_serialize_and_retry_when_main_moves():
    import selftest_gemini_worker_slots as S
    S.t_slot_landings_serialize_and_retry_when_main_moves()


def t_status_file_shows_each_slot_and_its_ticket():
    import selftest_gemini_worker_slots as S
    S.t_status_file_shows_each_slot_and_its_ticket()


def t_whole_job_folder_is_claimed_once_run_and_lands_done_md():
    import selftest_gemini_worker_whole_jobs as W
    W.t_whole_job_folder_is_claimed_once_run_and_lands_done_md()


def t_unmarked_checked_ticket_is_taken_when_idle_and_held_mod_is_refused():
    import selftest_gemini_worker_whole_jobs as W
    W.t_unmarked_checked_ticket_is_taken_when_idle_and_held_mod_is_refused()


def t_whole_job_asking_for_live_game_is_refused_with_reason():
    import selftest_gemini_worker_whole_jobs as W
    W.t_whole_job_asking_for_live_game_is_refused_with_reason()


def t_whole_job_refusal_reads_only_ticket_text_not_job_prompt_boilerplate():
    import selftest_gemini_worker_whole_jobs as W
    W.t_whole_job_refusal_reads_only_ticket_text_not_job_prompt_boilerplate()


def t_work_router_can_route_whole_gemini_job_to_work_desktop():
    import selftest_gemini_worker_whole_jobs as W
    W.t_work_router_can_route_whole_gemini_job_to_work_desktop()


def t_one_slot_uses_the_whole_job_worker():
    import selftest_gemini_worker_whole_jobs as W
    W.t_one_slot_uses_the_whole_job_worker()


def t_only_committed_job_folders_are_admitted():
    import selftest_gemini_worker_whole_jobs as W
    W.t_only_committed_job_folders_are_admitted()


def t_an_unpublished_whole_job_retries_without_a_new_session():
    import selftest_gemini_worker_whole_jobs as W
    W.t_an_unpublished_whole_job_retries_without_a_new_session()


def t_unreadable_owner_holds_stop_pickup():
    import selftest_gemini_worker_whole_jobs as W
    W.t_unreadable_owner_holds_stop_pickup()


def t_idle_worker_advertises_whole_job_room():
    import selftest_gemini_worker_whole_jobs as W
    W.t_idle_worker_advertises_whole_job_room()


def t_a_free_slot_advertises_room_while_another_slot_works():
    import selftest_gemini_worker_whole_jobs as W
    W.t_a_free_slot_advertises_room_while_another_slot_works()


def t_hang_guard_ends_the_session_process_group():
    import selftest_gemini_worker_slots as S
    S.t_hang_guard_ends_the_session_process_group()


def t_work_router_starters_refuse_gemini_marked_tickets():
    GW = _gw()
    events = [_ev_file("RM_GEM_ONLY", provider="gemini")]
    world = GW.replay_events(events)
    it = world.items["RM_GEM_ONLY"]
    for other in ("claude", "codex"):
        park = SC.check(world.items, it, NOW, starter=other)
        assert park is not None and park.kind == "ordered" and "gemini" in park.why, (other, park)
        ref = SC.refusal(it.id, park, "claim")
        assert "--despite-park" in ref and "Nothing passes an order" in ref, ref
    assert SC.check(world.items, it, NOW, starter="gemini") is None


def t_control_replica_reads_holds_and_advancing_and_fails_closed():
    import selftest_gemini_worker_hold_read as HR
    HR.t_control_replica_reads_holds_and_advancing_and_fails_closed()


def t_door_snapshot_arbitrates_with_git_replay_and_fails_closed():
    import selftest_gemini_worker_door as DR
    DR.t_door_snapshot_arbitrates_with_git_replay_and_fails_closed()


def t_git_copy_reads_holds_switches_and_advancing_and_fails_closed():
    import selftest_gemini_worker_control_copy as CCT
    CCT.t_git_copy_reads_holds_switches_and_advancing_and_fails_closed()


def t_store_stop_takes_nothing():
    import selftest_gemini_worker_control_copy as CCT
    CCT.t_store_stop_takes_nothing()


def t_door_hear_tracks_cursor_and_passes_messages_as_data_only():
    import selftest_gemini_worker_door as DR
    DR.t_door_hear_tracks_cursor_and_passes_messages_as_data_only()


def t_idle_pass_keeps_message_for_next_session():
    import selftest_gemini_worker_door as DR
    DR.t_idle_pass_keeps_message_for_next_session()


def t_door_follow_wakes_immediately_reconnects_and_reports_ten_min_outage():
    import selftest_gemini_worker_door as DR
    DR.t_door_follow_wakes_immediately_reconnects_and_reports_ten_min_outage()


def t_new_ticket_revision_reopens_hand_back_despite_worker_clock_ahead():
    GW = _gw()
    ticket = "RM_NEW_CHECK"
    old_revision = NOW - 90
    events = [_ev_file(ticket, effect=None, ts=GW.iso_utc(old_revision))]
    claims = [
        GW.claim_end(ticket, "WorkDesktop", None, NOW + 120, "handed_back", "legacy hand-back"),
        GW.claim_end(ticket, "WorkDesktop", None, NOW + 120, "handed_back", "check missing",
                     ticket_event_ts=old_revision),
    ]
    unchanged = GW.select_marked_tickets(events, claims, now=NOW)
    assert not unchanged["hand_backs"], unchanged
    events.append({"event": "effect", "id": ticket, "seat": "OWNER", "check": "cmd:true",
                   "ts": GW.iso_utc(NOW - 30)})
    updated = GW.select_marked_tickets(events, claims, now=NOW)
    assert [it.id for it in updated["eligible"]] == [ticket], "new check blocked by worker clock: %r" % (updated,)


def t_handed_back_marked_ticket_not_reclaimed_and_pass_continues_to_workable_marked():
    import selftest_gemini_worker_whole_jobs as W

    GW = _gw()
    _upstream, coord, state = W._make_git_fixture("hb_continue_marked")
    sync_repo, publish_repo = W._sync_and_publish()
    now_pass = W.NOW  # 2026-12-02T15:40:00Z

    # RM_HB_NO_CHECK has ts 5s ahead of local now_pass (simulates cross-host clock skew).
    events = [
        W._ev_file("RM_HB_NO_CHECK", title="Missing check marked ticket", provider="gemini",
                   needs="bridge", ts=GW.iso_utc(now_pass + 5)),
        W._ev_file("RM_HB_CTRL", title="Edit control store directly", provider="gemini",
                   effect="path-has:docs/ctrl.txt::NO", ts=GW.iso_utc(now_pass - 60)),
        W._ev_file("RM_MARKED_GOOD", title="Land docs/good_marked.txt", provider="gemini",
                   effect="path-has:docs/good_marked.txt::GOOD", ts=GW.iso_utc(now_pass - 30)),
    ]

    sessions = []

    def fake_session(prompt, model, cwd, session_dir, timeout=None):
        if "RM_MARKED_GOOD" in prompt:
            tid, rel, val = "RM_MARKED_GOOD", "docs/good_marked.txt", "GOOD"
        elif "RM_HB_NO_CHECK" in prompt:
            tid, rel, val = "RM_HB_NO_CHECK", "docs/repaired.txt", "FIXED"
        else:
            raise AssertionError("unexpected ticket in session prompt: %s" % prompt[:120])
        sessions.append(tid)
        p = Path(cwd) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(val + "\n", encoding="utf-8")
        return {"rc": 0, "answer": "done " + tid}

    res1 = GW.run_slots_pass(
        repo=str(coord),
        state_dir=str(state),
        machine="WorkDesktop",
        slots=2,
        now_fn=lambda: now_pass,
        signin_check=lambda: (True, "ok"),
        syncer=lambda: sync_repo(coord),
        slot_syncer=sync_repo,
        events_reader=lambda: list(events),
        slot_publisher=publish_repo,
        session_runner=fake_session,
        fresh_reader=lambda r, ch, bp, tf, mn, sd: {"verdict": "CLEAN", "reads": 1, "records": []},
        modset_reader=lambda: {"FlowWorks", "GimmeSomeSlack"},
    )
    assert res1["action"] == "slots_done", "pass stopped after hand-back instead of working eligible marked ticket: %r" % (res1,)
    assert sessions == ["RM_MARKED_GOOD"], sessions

    sync_repo(coord)
    assert (coord / "docs" / "good_marked.txt").is_file()
    claims1 = GW.read_claims(str(coord / GW.CLAIMS_REL))
    hb_tickets = [r["ticket"] for r in claims1 if r.get("outcome") == "handed_back"]
    assert "RM_HB_NO_CHECK" in hb_tickets and "RM_HB_CTRL" in hb_tickets, claims1
    takes1 = [r["ticket"] for r in claims1 if r.get("event") == "take"]
    assert takes1 == ["RM_MARKED_GOOD"], takes1
    status1 = (coord / GW.STATUS_REL).read_text(encoding="utf-8")
    assert "## Slots" in status1 and "RM_MARKED_GOOD" in status1, status1

    # Pass 2 (2s later, still before RM_HB_NO_CHECK's event ts): must NOT re-hand-back or re-claim either ticket.
    res2 = GW.run_slots_pass(
        repo=str(coord),
        state_dir=str(state),
        machine="WorkDesktop",
        slots=2,
        now_fn=lambda: now_pass + 2,
        signin_check=lambda: (True, "ok"),
        syncer=lambda: sync_repo(coord),
        slot_syncer=sync_repo,
        events_reader=lambda: list(events),
        slot_publisher=publish_repo,
        session_runner=fake_session,
        fresh_reader=lambda r, ch, bp, tf, mn, sd: {"verdict": "CLEAN", "reads": 1, "records": []},
        modset_reader=lambda: {"FlowWorks", "GimmeSomeSlack"},
    )
    assert res2["action"] == "idle", "handed-back ticket re-triggered on next pass: %r" % (res2,)
    assert sessions == ["RM_MARKED_GOOD"], sessions
    sync_repo(coord)
    claims2 = GW.read_claims(str(coord / GW.CLAIMS_REL))
    assert len(claims2) == len(claims1), (claims1, claims2)

    # Pass 3: once RM_HB_NO_CHECK gets a newer `needs` event (and its check), it IS re-admitted and landed.
    events.append({"event": "needs", "id": "RM_HB_NO_CHECK", "seat": "DECIDE", "to": "offline",
                   "ts": GW.iso_utc(now_pass + 59)})
    events.append({
        "event": "effect",
        "id": "RM_HB_NO_CHECK",
        "seat": "OWNER",
        "check": "path-has:docs/repaired.txt::FIXED",
        "ts": GW.iso_utc(now_pass + 60),
    })
    res3 = GW.run_slots_pass(
        repo=str(coord),
        state_dir=str(state),
        machine="WorkDesktop",
        slots=2,
        now_fn=lambda: now_pass + 120,
        signin_check=lambda: (True, "ok"),
        syncer=lambda: sync_repo(coord),
        slot_syncer=sync_repo,
        events_reader=lambda: list(events),
        slot_publisher=publish_repo,
        session_runner=fake_session,
        fresh_reader=lambda r, ch, bp, tf, mn, sd: {"verdict": "CLEAN", "reads": 1, "records": []},
        modset_reader=lambda: {"FlowWorks", "GimmeSomeSlack"},
    )
    assert res3["action"] == "slots_done", res3
    assert sessions == ["RM_MARKED_GOOD", "RM_HB_NO_CHECK"], sessions
    sync_repo(coord)
    assert (coord / "docs" / "repaired.txt").is_file()


def t_hand_back_pass_continues_to_unmarked_checked_ticket_from_offer():
    import selftest_gemini_worker_whole_jobs as W

    GW = _gw()
    _upstream, coord, state = W._make_git_fixture("hb_continue_unmarked")
    sync_repo, publish_repo = W._sync_and_publish()
    now_pass = W.NOW
    job_name = "blocked-live-job"
    job_dir = coord / GW.JOBS_REL / job_name
    job_dir.mkdir()
    (job_dir / "item.txt").write_text("RM_LIVE_JOB\n", encoding="utf-8")
    (job_dir / "prompt.md").write_text("Run a live game on ArchBig.\n", encoding="utf-8")
    publish_repo(coord, "fixture live job", [str(p.relative_to(coord)) for p in job_dir.iterdir()])
    hand_back_publishes = []

    def publish(repo, message, paths):
        if message.startswith("gemini-worker: hand back "):
            hand_back_publishes.append(paths)
        return publish_repo(repo, message, paths)

    events = [
        W._ev_file("RM_BAD_MARKED_1", title="First unshaped marked ticket", provider="gemini",
                   needs="bridge", ts=GW.iso_utc(now_pass - 120)),
        W._ev_file("RM_BAD_MARKED_2", title="Second unshaped marked ticket", provider="gemini",
                   needs="bridge", ts=GW.iso_utc(now_pass - 100)),
        W._ev_file("RM_OFFER_UNMARKED", title="Offline pipeline cleanup docs/offer_ok.txt", provider=None,
                   effect="path-has:docs/offer_ok.txt::OFFER_DONE", ts=GW.iso_utc(now_pass - 300)),
    ]

    sessions = []

    def fake_session(prompt, model, cwd, session_dir, timeout=None):
        assert "RM_OFFER_UNMARKED" in prompt, prompt[:120]
        sessions.append("RM_OFFER_UNMARKED")
        p = Path(cwd) / "docs" / "offer_ok.txt"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("OFFER_DONE\n", encoding="utf-8")
        return {"rc": 0, "answer": "done"}

    res1 = GW.run_slots_pass(
        repo=str(coord),
        state_dir=str(state),
        machine="WorkDesktop",
        slots=2,
        now_fn=lambda: now_pass,
        signin_check=lambda: (True, "ok"),
        syncer=lambda: sync_repo(coord),
        slot_syncer=sync_repo,
        events_reader=lambda: events,
        slot_publisher=publish,
        session_runner=fake_session,
        fresh_reader=lambda r, ch, bp, tf, mn, sd: {"verdict": "CLEAN", "reads": 1, "records": []},
        modset_reader=lambda: {"FlowWorks", "GimmeSomeSlack"},
    )
    assert res1["action"] == "slots_done", "pass failed to reach unmarked checked ticket after hand-backs: %r" % (res1,)
    assert sessions == ["RM_OFFER_UNMARKED"], sessions
    sync_repo(coord)
    assert (coord / "docs" / "offer_ok.txt").is_file()
    claims1 = GW.read_claims(str(coord / GW.CLAIMS_REL))
    hb_ids = [r["ticket"] for r in claims1 if r.get("outcome") == "handed_back"]
    assert set(hb_ids) == {"RM_BAD_MARKED_1", "RM_BAD_MARKED_2", GW.whole_job_claim_key(job_name)}, claims1
    assert len(hb_ids) == 3, claims1
    receipt = job_dir / "receipt.json"
    expected_paths = sorted([GW.CLAIMS_REL, GW.LOG_REL, GW.STATUS_REL, str(receipt.relative_to(coord))])
    assert hand_back_publishes == [expected_paths], hand_back_publishes
    assert json.loads(receipt.read_text(encoding="utf-8"))["state"] == "void"
    landed_ids = [r["ticket"] for r in claims1 if r.get("outcome") == "landed"]
    assert landed_ids == ["RM_OFFER_UNMARKED"], claims1
    status1 = (coord / GW.STATUS_REL).read_text(encoding="utf-8")
    assert "## Slots" in status1 and "RM_OFFER_UNMARKED" in status1, status1

    # Second pass: neither handed-back marked ticket nor landed unmarked ticket is touched again.
    res2 = GW.run_slots_pass(
        repo=str(coord),
        state_dir=str(state),
        machine="WorkDesktop",
        slots=2,
        now_fn=lambda: now_pass + 60,
        signin_check=lambda: (True, "ok"),
        syncer=lambda: sync_repo(coord),
        slot_syncer=sync_repo,
        events_reader=lambda: events,
        slot_publisher=publish_repo,
        session_runner=fake_session,
        fresh_reader=lambda r, ch, bp, tf, mn, sd: {"verdict": "CLEAN", "reads": 1, "records": []},
        modset_reader=lambda: {"FlowWorks", "GimmeSomeSlack"},
    )
    assert res2["action"] == "idle", res2
    assert sessions == ["RM_OFFER_UNMARKED"], sessions

    # Also verify run_one_pass continues past hand-backs to claim and land an eligible marked ticket.
    one_repo = _make_fake_repo("one_pass_hb_continue")
    one_events = [
        _ev_file("RM_ONE_BAD", needs="bridge"),
        _ev_file("RM_ONE_GOOD", title="One pass good ticket", effect="cmd:true"),
    ]
    one_pub = []
    one_out = GW.run_one_pass(
        repo=one_repo,
        state_dir=os.path.join(TMP, "state_one_hb_cont"),
        machine="WorkDesktop",
        now_fn=lambda: NOW,
        signin_check=lambda: (True, "ok"),
        syncer=lambda: (True, "SYNCED"),
        events_reader=lambda: one_events,
        publisher=lambda m, p: one_pub.append((m, list(p))) or (True, "PUBLISHED sha_one", "sha_one"),
        session_runner=lambda p, m, c, s: {"rc": 0, "answer": "done"},
        fresh_reader=lambda r, ch, bp, tf, mn, sd: {"verdict": "CLEAN", "reads": 1, "records": []},
        effect_runner=_fails_then_holds("ok"),
        changed_files_reader=lambda: [],
    )
    assert one_out["action"] == "landed" and one_out["ticket"] == "RM_ONE_GOOD", one_out
    one_claims = GW.read_claims(os.path.join(one_repo, GW.CLAIMS_REL))
    assert any(r.get("ticket") == "RM_ONE_BAD" and r.get("outcome") == "handed_back" for r in one_claims), one_claims

    # Also verify a slot moves on to an unmarked checked ticket after leaving a marked ticket in the same pass.
    _u2, coord2, state2 = W._make_git_fixture("left_marked_then_unmarked")
    events2 = [
        W._ev_file("RM_MARKED_LEFT", title="Marked ticket that fails outcome check", provider="gemini",
                   effect="path-has:docs/never_written.txt::NEVER", ts=GW.iso_utc(now_pass - 60)),
        W._ev_file("RM_UNMARKED_AFTER_LEFT", title="Unmarked ticket docs/after_left.txt", provider=None,
                   effect="path-has:docs/after_left.txt::OK", ts=GW.iso_utc(now_pass - 120)),
    ]
    ran2 = []

    def sess2(prompt, model, cwd, session_dir, timeout=None):
        if "RM_MARKED_LEFT" in prompt:
            ran2.append("RM_MARKED_LEFT")
            return {"rc": 0, "answer": "could not finish"}
        assert "RM_UNMARKED_AFTER_LEFT" in prompt, prompt[:120]
        ran2.append("RM_UNMARKED_AFTER_LEFT")
        p = Path(cwd) / "docs" / "after_left.txt"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("OK\n", encoding="utf-8")
        return {"rc": 0, "answer": "done"}

    res_left = GW.run_slots_pass(
        repo=str(coord2),
        state_dir=str(state2),
        machine="WorkDesktop",
        slots=1,
        now_fn=lambda: now_pass,
        signin_check=lambda: (True, "ok"),
        syncer=lambda: sync_repo(coord2),
        slot_syncer=sync_repo,
        events_reader=lambda: events2,
        slot_publisher=publish_repo,
        session_runner=sess2,
        fresh_reader=lambda r, ch, bp, tf, mn, sd: {"verdict": "CLEAN", "reads": 1, "records": []},
        modset_reader=lambda: {"FlowWorks"},
    )
    assert res_left["action"] == "slots_done", res_left
    assert ran2 == ["RM_MARKED_LEFT", "RM_UNMARKED_AFTER_LEFT"], ran2
    sync_repo(coord2)
    assert (coord2 / "docs" / "after_left.txt").is_file()

    # Also verify a failed hand-back publish leaves coordinator git repo clean (no dirty claims/log/status).
    _u3, coord3, state3 = W._make_git_fixture("hb_publish_fail_clean")
    res_fail = GW.run_slots_pass(
        repo=str(coord3),
        state_dir=str(state3),
        machine="WorkDesktop",
        slots=1,
        now_fn=lambda: now_pass,
        signin_check=lambda: (True, "ok"),
        syncer=lambda: sync_repo(coord3),
        slot_syncer=sync_repo,
        events_reader=lambda: [W._ev_file("RM_FAIL_PUB", provider="gemini", needs="bridge", ts=GW.iso_utc(now_pass - 60))],
        slot_publisher=lambda r, m, p: (False, "simulated publish failure", None),
        modset_reader=lambda: {"FlowWorks"},
    )
    assert res_fail["action"] == "sync_failed", res_fail
    assert W._git(coord3, "status", "--porcelain").strip() == "", "dirty files left after failed hand-back publish"


def t_hand_back_publish_refusal_clears_unpushed_commit():
    import selftest_gemini_worker_whole_jobs as W

    GW = _gw()
    sync_repo, publish_repo = W._sync_and_publish()
    for pass_name in ("one", "slots"):
        upstream, coord, state = W._make_git_fixture("hb_refused_" + pass_name)
        head = W._git(coord, "rev-parse", "HEAD").strip()
        events = [W._ev_file("RM_REFUSED_PUBLISH", provider="gemini", needs="bridge")]

        def refuse_after_commit(repo, message, paths):
            W._git(repo, "add", "--", *paths)
            W._git(repo, "commit", "-m", message, "--", *paths)
            return False, "simulated publish refusal after commit", None

        def run(publish):
            opts = dict(repo=str(coord), state_dir=str(state), machine="WorkDesktop", now_fn=lambda: W.NOW,
                        signin_check=lambda: (True, "ok"), syncer=lambda: sync_repo(coord),
                        events_reader=lambda: events)
            if pass_name == "one":
                return GW.run_one_pass(**opts, publisher=lambda m, p: publish(coord, m, p))
            return GW.run_slots_pass(**opts, slots=1, slot_publisher=publish, slot_syncer=sync_repo,
                                     modset_reader=lambda: {"FlowWorks"})

        out = run(refuse_after_commit)
        assert out["action"] == "sync_failed", out
        assert W._git(coord, "rev-parse", "HEAD").strip() == head, (pass_name, "refused hand-back commit stayed on HEAD")
        assert W._git(coord, "status", "--porcelain").strip() == "", pass_name
        assert W._git(upstream, "rev-parse", "HEAD").strip() == head, pass_name
        out = run(publish_repo)
        assert out["action"] == "handed_back" and out["ticket"] == "RM_REFUSED_PUBLISH", out


def t_unmarked_selector_skips_owed_routed_and_list_effect_closed_tickets():
    GW = _gw()
    owed_ev = dict(
        _ev_file("RIMMANDRAKE_OWED_ACT", title="Settle Conductor leftovers", provider=None,
                 effect="path-has:docs/owed.txt::DONE", ts="2026-12-01T10:00:00Z"),
        kind="owed",
    )
    routed_file_ev = _ev_file(
        "RIMMANDRAKE_ROUTED_OWNER", title="Replace north view art kept by owner", provider=None,
        effect=None, ts="2026-12-01T11:00:00Z",
    )
    routed_shape_ev = {
        "event": "shape",
        "id": "RIMMANDRAKE_ROUTED_OWNER",
        "seat": "BENCH",
        "size": "small",
        "parts": [
            {
                "name": "his call: replace the north view he kept",
                "effect": None,
                "fooled_by": None,
                "route": {
                    "who": "owner",
                    "ask": "Your act (replacing art you kept). Replace or waive?",
                    "resumes": "on replace or keep recorded with --owner-said or --by-card",
                },
            },
            {
                "name": "north_reads_same_size",
                "effect": "path-has:docs/routed.txt::OK",
                "fooled_by": "wrong pose hitting size band",
                "route": None,
                "seen": {"verdict": "fails", "at": int(NOW - 3600), "out": "missing"},
            },
        ],
        "check": "cmd:python3 src/RimMandrake/rimflow/list_shape.py holds RIMMANDRAKE_ROUTED_OWNER",
        "seen": {"verdict": "fails", "why": "each check part passed the step-1 gate at shape"},
        "ts": "2026-12-01T11:05:00Z",
    }
    closed_ev = _ev_file(
        "RIMMANDRAKE_EFFECT_CLOSED", title="Wait for batch rewrites to close", provider=None,
        effect="cmd:python3 src/RimMandrake/rimflow/list_effect.py closed RIMMANDRAKE_CHILD_ONE RIMMANDRAKE_CHILD_TWO",
        ts="2026-12-01T12:00:00Z",
    )
    plain_ev = _ev_file(
        "RIMMANDRAKE_PLAIN_CHECKED", title="Document pipeline helper in docs/plain.txt", provider=None,
        effect="path-has:docs/plain.txt::DONE", ts="2026-12-01T13:00:00Z",
    )

    events = [owed_ev, routed_file_ev, routed_shape_ev, closed_ev, plain_ev]
    sel = GW.select_unmarked_checked_tickets(
        events, claims_records=[], hands_off_globs=[], held_mods=[],
        modset={"FlowWorks", "GimmeSomeSlack"}, now=NOW,
    )
    elig_ids = [it.id for it in sel["eligible"]]
    assert elig_ids == ["RIMMANDRAKE_PLAIN_CHECKED"], (
        "expected only RIMMANDRAKE_PLAIN_CHECKED selected, got %r" % (elig_ids,)
    )
    skipped_by_id = {it.id: why for it, why in sel["skipped"]}
    assert "owed" in skipped_by_id.get("RIMMANDRAKE_OWED_ACT", "").lower(), skipped_by_id
    assert "owner" in skipped_by_id.get("RIMMANDRAKE_ROUTED_OWNER", "").lower(), skipped_by_id
    assert "closed" in skipped_by_id.get("RIMMANDRAKE_EFFECT_CLOSED", "").lower(), skipped_by_id

    # Also verify shaped `list_shape.py holds` wrapping a `list_effect.py closed` part, other route targets,
    # re-shaping away a route re-admits the ticket, and `selftest_list_effect.py` is NOT falsely skipped.
    shaped_closed_id = "RIMMANDRAKE_SHAPED_CLOSED_PART"
    extra_events = [
        _ev_file(shaped_closed_id, title="Place idea ticket once child closes", provider=None,
                 effect=None, ts="2026-12-01T14:00:00Z"),
        {
            "event": "shape",
            "id": shaped_closed_id,
            "seat": "BENCH",
            "size": "small",
            "parts": [
                {
                    "name": "child_closed_and_listed",
                    "effect": ("cmd:python3 src/RimMandrake/rimflow/list_effect.py closed --started RIMMANDRAKE_CHILD_THREE"
                               " && test -f docs/listed.md"),
                    "fooled_by": "title only",
                    "route": None,
                    "seen": {"verdict": "fails", "at": int(NOW - 3000), "out": "open"},
                },
                {
                    "name": "doc_written",
                    "effect": "path-has:docs/listed.md::LISTED",
                    "fooled_by": "stub line",
                    "route": None,
                    "seen": {"verdict": "fails", "at": int(NOW - 3000), "out": "missing"},
                },
            ],
            "check": "cmd:python3 src/RimMandrake/rimflow/list_shape.py holds " + shaped_closed_id,
            "seen": {"verdict": "fails", "why": "each check part passed the step-1 gate at shape"},
            "ts": "2026-12-01T14:05:00Z",
        },
        _ev_file("RIMMANDRAKE_ROUTED_CONDUCTOR", title="Scope question for Conductor", provider=None,
                 effect=None, ts="2026-12-01T14:10:00Z"),
        {
            "event": "shape",
            "id": "RIMMANDRAKE_ROUTED_CONDUCTOR",
            "seat": "BENCH",
            "size": "small",
            "parts": [
                {
                    "name": "conductor_call",
                    "effect": None,
                    "fooled_by": None,
                    "route": {"who": "conductor", "ask": "Pick A or B", "resumes": "Conductor ledger act"},
                },
                {
                    "name": "impl_part",
                    "effect": "path-has:docs/ab.txt::OK",
                    "fooled_by": "partial",
                    "route": None,
                    "seen": {"verdict": "fails", "at": int(NOW - 2000), "out": "missing"},
                },
            ],
            "check": "cmd:python3 src/RimMandrake/rimflow/list_shape.py holds RIMMANDRAKE_ROUTED_CONDUCTOR",
            "seen": {"verdict": "fails", "why": "each check part passed the step-1 gate at shape"},
            "ts": "2026-12-01T14:12:00Z",
        },
        # Re-shape RIMMANDRAKE_ROUTED_OWNER after owner answers so only check part remains -> eligible!
        {
            "event": "shape",
            "id": "RIMMANDRAKE_ROUTED_OWNER",
            "seat": "BENCH",
            "size": "small",
            "parts": [
                {
                    "name": "north_reads_same_size",
                    "effect": "path-has:docs/routed.txt::OK",
                    "fooled_by": "wrong pose hitting size band",
                    "route": None,
                    "seen": {"verdict": "fails", "at": int(NOW - 100), "out": "missing"},
                },
            ],
            "check": "path-has:docs/routed.txt::OK",
            "seen": {"verdict": "fails", "at": int(NOW - 100), "out": "missing"},
            "ts": "2026-12-01T15:00:00Z",
        },
        _ev_file("RIMMANDRAKE_SELFTEST_LE", title="Fix selftest_list_effect edge case", provider=None,
                 effect="cmd:python3 src/RimMandrake/rimflow/selftest_list_effect.py",
                 ts="2026-12-01T16:00:00Z"),
    ]
    sel2 = GW.select_unmarked_checked_tickets(
        events + extra_events, claims_records=[], hands_off_globs=[], held_mods=[],
        modset={"FlowWorks", "GimmeSomeSlack"}, now=NOW,
    )
    elig_ids2 = [it.id for it in sel2["eligible"]]
    assert elig_ids2 == [
        "RIMMANDRAKE_ROUTED_OWNER",
        "RIMMANDRAKE_PLAIN_CHECKED",
        "RIMMANDRAKE_SELFTEST_LE",
    ], elig_ids2
    skipped2 = {it.id: why for it, why in sel2["skipped"]}
    assert shaped_closed_id in skipped2 and "closed" in skipped2[shaped_closed_id].lower(), skipped2
    assert "RIMMANDRAKE_ROUTED_CONDUCTOR" in skipped2 and "conductor" in skipped2["RIMMANDRAKE_ROUTED_CONDUCTOR"].lower(), skipped2


def t_ticket_stop_order_ends_only_ticket_in_hand_and_worker_takes_next():
    import selftest_gemini_worker_resume as RS
    RS.t_ticket_stop_order_ends_only_ticket_in_hand_and_worker_takes_next()


def t_whole_worker_stop_order_is_named_says_when_it_ends_and_resumes():
    import selftest_gemini_worker_resume as RS
    RS.t_whole_worker_stop_order_is_named_says_when_it_ends_and_resumes()


def t_pass_start_failure_writes_one_line_in_status_and_lands_it():
    import selftest_gemini_worker_resume as RS
    RS.t_pass_start_failure_writes_one_line_in_status_and_lands_it()


def t_maturation_build_ticket_is_left_to_its_whole_job():
    """RIMMANDRAKE_FIX_HANDED_BACK_GEMINI_BUILD_STILL_READS_LIVE: the Maturation Pipeline files each Stage 3 build
    ticket with provider=gemini and no outcome check, and sends it as a whole job. The marked-ticket pass leaves it
    (no hand-back, no claim): measured 2026-12-06, the Work Desktop handed back three such tickets for "no outcome
    check on marked ticket"."""
    GW = _gw()
    import maturation_dispatch as MD
    build_id = MD.item_id("UtilityCreatures", 30, set())
    prefix = getattr(GW, "MATURATION_BUILD_PREFIX", "RIMMANDRAKE_AUTOBUILD_")
    assert build_id.startswith(prefix), (build_id, prefix)
    events = [
        _ev_file(build_id, title="UtilityCreatures Stage 3: build the mod (code, defs, DLL)", effect=None),
        _ev_file("RM_NO_EFFECT", title="No check yet", effect=None),
    ]
    res = GW.select_marked_tickets(events, [], hands_off_globs=[], held_mods=[], now=NOW)
    hb_ids = [it.id for it, _why in res["hand_backs"]]
    assert build_id not in hb_ids, "the Stage 3 build ticket was handed back: %r" % (res["hand_backs"],)
    assert build_id not in [it.id for it in res["eligible"]], res["eligible"]
    assert any(it.id == build_id and "whole job" in why for it, why in res["skipped"]), res["skipped"]
    assert "RM_NO_EFFECT" not in hb_ids, "a marked ticket with no check is left to its whole job: %r" % (hb_ids,)
    assert any(it.id == "RM_NO_EFFECT" and "whole job" in why for it, why in res["skipped"]), res["skipped"]


def t_a_marked_ticket_with_no_check_is_left_to_its_whole_job():
    """RIMMANDRAKE_FIX_GEMINI_WORKER_TAKES_ENDING_WITHOUT_LANDED_WORK: 27 marked tickets with no outcome check were
    handed back, one landing commit each (claims.jsonl, 2026-12-02 to 2026-12-07; 24 of the 27 ends carry no take).
    The marked pass leaves such a ticket: no claim, no hand-back. A check that arrives makes it eligible."""
    GW = _gw()
    events = [_ev_file("RM_NO_CHECK_YET", effect=None, ts=GW.iso_utc(NOW - 100))]
    res = GW.select_marked_tickets(events, [], now=NOW)
    assert not res["hand_backs"] and not res["eligible"], res
    assert [it.id for it, _w in res["skipped"]] == ["RM_NO_CHECK_YET"], res["skipped"]
    events.append({"event": "effect", "id": "RM_NO_CHECK_YET", "seat": "OWNER", "check": "cmd:true",
                   "ts": GW.iso_utc(NOW - 30)})
    res = GW.select_marked_tickets(events, [], now=NOW)
    assert [it.id for it in res["eligible"]] == ["RM_NO_CHECK_YET"], res


def t_worker_restarts_itself_when_its_code_changes_and_no_slot_job_is_in_flight():
    import importlib.util
    repo_root = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
    path = os.path.join(repo_root, "infrastructure", "agents", "gemini_worker", "selftest_worker_restarts_on_new_code.py")
    spec = importlib.util.spec_from_file_location("selftest_worker_restarts_on_new_code", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.t_worker_restarts_itself_when_its_code_changes_and_no_slot_job_is_in_flight()


def t_quiet_scan_files_from_door_are_read_and_marked_clean_when_idle():
    GW = _gw()
    repo = _make_fake_repo("quiet_scan_door")
    mod_cs = "src/RimMandrake/FlowWorks/Source/Pump.cs"
    tool_py = "src/RimMandrake/Utils/helper.py"
    held_cs = "src/RimMandrake/Stillsand/Source/Dune.cs"
    ho_py = "src/RimMandrake/rimflow/control.py"
    for rel, body in (
        (mod_cs, "class Pump {}\n"),
        (tool_py, "def f(): return 1\n"),
        (held_cs, "class Dune {}\n"),
        (ho_py, "# held\n"),
    ):
        p = Path(repo, rel)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf-8")

    # 1. door_quiet_files parses enabled list, returns [] when disabled/paused, None on door failure
    door_script = os.path.join(TMP, "fake_quiet_door.py")
    door_mode = os.path.join(TMP, "fake_quiet_door_mode.json")
    _write_fake_agy(
        door_script,
        f"""import json, sys
mode = json.loads(open({door_mode!r}, encoding="utf-8").read())
verb = sys.argv[1] if len(sys.argv) > 1 else ""
if verb == "quiet-files":
    if mode.get("fail"):
        sys.stderr.write("COULD NOT LOOK: simulated failure\\n")
        sys.exit(2)
    print(json.dumps(mode["doc"]))
elif verb == "gemini-holds":
    print(json.dumps({{"schema": 1, "at": 1796176800, "holds": []}}))
elif verb == "hear":
    print("LAST 0")
elif verb == "snapshot":
    print(json.dumps({{
        "schema": 1, "rev": 1, "sent_at": {NOW},
        "owner_holds": {{"Stillsand": {{"mod": "Stillsand"}}}},
        "switches": [], "advancing": ["FlowWorks"], "settings": {{}},
    }}))
else:
    sys.exit(64)
""",
    )
    door_cmd = [sys.executable, door_script]

    Path(door_mode).write_text(json.dumps({"doc": {
        "schema": 1, "at": NOW, "enabled": True, "paused": None, "quiet_days": 7, "total": 4,
        "files": [mod_cs, held_cs, ho_py, tool_py],
    }}), encoding="utf-8")
    assert GW.door_quiet_files(door_cmd=door_cmd) == [mod_cs, held_cs, ho_py, tool_py]

    Path(door_mode).write_text(json.dumps({"doc": {
        "schema": 1, "at": NOW, "enabled": False, "paused": "quiet_scan.enabled is false",
        "quiet_days": 7, "total": 0, "files": [],
    }}), encoding="utf-8")
    assert GW.door_quiet_files(door_cmd=door_cmd) == []

    Path(door_mode).write_text(json.dumps({"fail": True}), encoding="utf-8")
    assert GW.door_quiet_files(door_cmd=door_cmd) is None

    # 2. select_quiet_scan_files preserves order, filters hands_off, held mods, already-clean/flagged, and same-sha noted
    ho_globs = GW.read_hands_off(os.path.join(repo, GW.HANDS_OFF_REL))
    sel = GW.select_quiet_scan_files(
        repo, [mod_cs, held_cs, ho_py, tool_py], claims_records=[],
        hands_off_globs=ho_globs, held_mods=["Stillsand"],
    )
    assert [e["path"] for e in sel["eligible"]] == [mod_cs, tool_py], sel

    # Already noted at current SHA-256 is skipped until file bytes change
    mod_sha = GW._file_sha256(os.path.join(repo, mod_cs))
    noted_claims = [
        {"event": "take", "ticket": GW.quiet_scan_claim_key(mod_cs), "machine": "WD", "time": TS_MID, "claim_id": "q1"},
        {"event": "end", "ticket": GW.quiet_scan_claim_key(mod_cs), "machine": "WD", "time": TS_MID, "claim_id": "q1",
         "outcome": "noted", "reason": "needs Windows C# build", "file_sha256": mod_sha},
    ]
    sel_noted = GW.select_quiet_scan_files(
        repo, [mod_cs, tool_py], claims_records=noted_claims,
        hands_off_globs=ho_globs, held_mods=["Stillsand"],
    )
    assert [e["path"] for e in sel_noted["eligible"]] == [tool_py], sel_noted

    # 3. build_quiet_scan_prompt carries code_review.md, significance rule, and verdicts
    prompt = GW.build_quiet_scan_prompt(mod_cs, boundary_pages=[], test_files=[])
    for needle in ("roles/code_review.md", "concrete case", "VERDICT: CLEAN", "VERDICT: FIXED", "VERDICT: NOTED", mod_cs):
        assert needle in prompt, (needle, prompt)

    # 4. Full pass when idle (real bare git origin + slot checkout): CLEAN -> mark-clean via code_review_status
    import selftest_gemini_worker_slots as SLOTS

    def _add_and_push(coord_dir, rel_path, content):
        p = Path(coord_dir, rel_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        SLOTS._git(coord_dir, "add", "--", rel_path)
        SLOTS._git(coord_dir, "commit", "-m", "add " + rel_path)
        SLOTS._git(coord_dir, "push", "origin", "main")

    up_c, coord_c, st_c = SLOTS._make_git_fixture("quiet_scan_clean")
    _add_and_push(coord_c, tool_py, "def f(): return 1\n")
    sync_c, pub_c, _ = SLOTS._make_git_sync_and_publish(up_c)

    Path(door_mode).write_text(json.dumps({"doc": {
        "schema": 1, "at": NOW, "enabled": True, "paused": None, "quiet_days": 7, "total": 1,
        "files": [tool_py],
    }}), encoding="utf-8")
    marked = []
    published = []
    sessions_seen = []

    def wrap_pub(repo_path, msg, paths):
        published.append((msg, list(paths)))
        return pub_c(repo_path, msg, paths)

    def fake_review_status(act, rel, why=None):
        marked.append((act, rel, why))
        Path(coord_c, GW.REVIEW_RECORDS_REL).parent.mkdir(parents=True, exist_ok=True)
        with open(os.path.join(coord_c, GW.REVIEW_RECORDS_REL), "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"path": rel, "sha256": GW._file_sha256(os.path.join(coord_c, rel)),
                                 "verdict": "clean", "seat": "OUTSIDE_REVIEWER"}) + "\n")
        return True, "MARKED CLEAN"

    def fake_session(prompt_txt, model_name, cwd, sdir, timeout=None):
        sessions_seen.append(prompt_txt)
        return {"rc": 0, "answer": "Read whole file; no concrete failure.\nVERDICT: CLEAN\n", "changed_files": []}

    out = GW.run_slots_pass(
        repo=str(coord_c),
        state_dir=str(st_c),
        machine="WorkDesktop",
        slots=2,
        now_fn=lambda: NOW,
        signin_check=lambda: (True, "ok"),
        syncer=lambda: sync_c(coord_c),
        slot_syncer=sync_c,
        events_reader=lambda: [],
        publisher=lambda m, p: wrap_pub(coord_c, m, p),
        slot_publisher=wrap_pub,
        session_runner=fake_session,
        review_status_runner=fake_review_status,
        door_cmd=door_cmd,
        report_room=False,
    )
    assert out["action"] == "slots_done" and not out["errors"], out
    assert len(sessions_seen) == 1 and tool_py in sessions_seen[0], sessions_seen
    assert marked == [("mark-clean", tool_py, None)], marked
    assert any(GW.REVIEW_RECORDS_REL in paths for _m, paths in published), published
    log_txt = Path(coord_c, GW.LOG_REL).read_text(encoding="utf-8")
    assert "QUIET_SCAN" in log_txt and tool_py in log_txt and "CLEAN" in log_txt, log_txt

    # 5. FIXED outcome: runs ONE blind fresh read beside the code fix before landing and marking clean
    up_f, coord_f, st_f = SLOTS._make_git_fixture("quiet_scan_fixed")
    _add_and_push(coord_f, tool_py, "def f(): return 1\n")
    sync_f, pub_f, _ = SLOTS._make_git_sync_and_publish(up_f)
    fr_calls = []
    marked_f = []

    def fix_session(prompt_txt, model_name, cwd, sdir, timeout=None):
        Path(cwd, tool_py).write_text("def f(): return 2\n", encoding="utf-8")
        return {"rc": 0, "answer": "Fixed off-by-one.\nVERDICT: FIXED: off-by-one\n", "changed_files": [tool_py]}

    def fake_review_f(act, rel, why=None):
        marked_f.append((act, rel))
        Path(coord_f, GW.REVIEW_RECORDS_REL).parent.mkdir(parents=True, exist_ok=True)
        with open(os.path.join(coord_f, GW.REVIEW_RECORDS_REL), "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"path": rel, "sha256": GW._file_sha256(os.path.join(coord_f, rel)),
                                 "verdict": "clean", "seat": "OUTSIDE_REVIEWER"}) + "\n")
        return True, "MARKED CLEAN"

    out_f = GW.run_slots_pass(
        repo=str(coord_f),
        state_dir=str(st_f),
        machine="WorkDesktop",
        slots=1,
        now_fn=lambda: NOW,
        signin_check=lambda: (True, "ok"),
        syncer=lambda: sync_f(coord_f),
        slot_syncer=sync_f,
        events_reader=lambda: [],
        publisher=lambda m, p: pub_f(coord_f, m, p),
        slot_publisher=pub_f,
        session_runner=fix_session,
        fresh_reader=lambda r, ch, bp, tf, mn, sd: fr_calls.append(list(ch)) or {"verdict": "CLEAN", "records": [], "why": None},
        review_status_runner=fake_review_f,
        door_cmd=door_cmd,
        report_room=False,
    )
    assert out_f["action"] == "slots_done" and not out_f["errors"], out_f
    assert fr_calls == [[tool_py]], "fresh read must run once beside quiet-scan code fix: %r" % (fr_calls,)
    assert marked_f == [("mark-clean", tool_py)], marked_f
    assert Path(coord_f, tool_py).read_text(encoding="utf-8") == "def f(): return 2\n"

    # 6. NOTED outcome: reverts any edits, records noted claim with file_sha256, does NOT mark clean
    up_n, coord_n, st_n = SLOTS._make_git_fixture("quiet_scan_noted")
    _add_and_push(coord_n, mod_cs, "class Pump {}\n")
    sync_n, pub_n, _ = SLOTS._make_git_sync_and_publish(up_n)
    Path(door_mode).write_text(json.dumps({"doc": {
        "schema": 1, "at": NOW, "enabled": True, "paused": None, "quiet_days": 7, "total": 1,
        "files": [mod_cs],
    }}), encoding="utf-8")
    marked_n = []

    def noted_session(prompt_txt, model_name, cwd, sdir, timeout=None):
        Path(cwd, mod_cs).write_text("class Pump { int stray; }\n", encoding="utf-8")
        return {"rc": 0, "answer": "VERDICT: NOTED: C# fix needs Windows winbuild.py on Archmagi\n", "changed_files": [mod_cs]}

    out_n = GW.run_slots_pass(
        repo=str(coord_n),
        state_dir=str(st_n),
        machine="WorkDesktop",
        slots=1,
        now_fn=lambda: NOW,
        signin_check=lambda: (True, "ok"),
        syncer=lambda: sync_n(coord_n),
        slot_syncer=sync_n,
        events_reader=lambda: [],
        publisher=lambda m, p: pub_n(coord_n, m, p),
        slot_publisher=pub_n,
        session_runner=noted_session,
        review_status_runner=lambda act, rel, why=None: marked_n.append((act, rel)) or (True, "ok"),
        door_cmd=door_cmd,
        report_room=False,
    )
    assert out_n["action"] == "slots_done" and not out_n["errors"], out_n
    assert not marked_n, "NOTED file must not be marked clean: %r" % (marked_n,)
    slot_n_repo = GW.ensure_slot_checkout(str(coord_n), str(st_n), "slot-1")
    assert Path(slot_n_repo, mod_cs).read_text(encoding="utf-8") == "class Pump {}\n"
    claims_n = GW.read_claims(os.path.join(coord_n, GW.CLAIMS_REL))
    ends_n = [r for r in claims_n if r.get("event") == "end"]
    assert ends_n and ends_n[-1]["outcome"] == "noted" and ends_n[-1].get("file_sha256"), ends_n


def t_stale_index_lock_in_kept_cleanup_recovers_without_crashing_worker():
    """2026-12-07 19:10 PST: an orphaned slot-2/.git/index.lock crash-looped launchd (runs=88) in
    clean_publish_attempt() at pass start. An orphaned index.lock is removed automatically so cleanup
    succeeds; an actively held index.lock is left untouched and logged without crashing the worker loop."""
    import selftest_gemini_worker_slots as S

    GW = _gw()
    upstream, coord, state = S._make_git_fixture("stale_index_lock_cleanup")
    sync_repo, publish_repo, _ = S._make_git_sync_and_publish(upstream)
    slot_repo = Path(GW.ensure_slot_checkout(str(coord), str(state), "slot-2", origin_url=str(upstream)))
    base = S._git(slot_repo, "rev-parse", "HEAD").strip()

    # Case 1: orphaned index.lock in slot-2 during clean_publish_attempt() -> removed automatically, cleanup succeeds.
    dirty = slot_repo / "docs" / "kept_fix.txt"
    dirty.parent.mkdir(parents=True, exist_ok=True)
    dirty.write_text("leftover\n", encoding="utf-8")
    folder1 = state / "kept" / "gw-stale-lock-1"
    folder1.mkdir(parents=True, exist_ok=True)
    pending1 = {
        "paths": ["docs/kept_fix.txt"],
        "record": {"ticket": "RM_STALE_LOCK_1", "claim_id": "gw-stale-lock-1"},
        "cleanup": [base, ["docs/kept_fix.txt"]],
        "cleanup_repo": str(slot_repo),
    }
    GW.save_pending(folder1, pending1)
    lock_file = slot_repo / ".git" / "index.lock"
    lock_file.write_bytes(b"")
    assert lock_file.exists()

    GW.clean_publish_attempt(str(coord), folder1, pending1, lock_holder_check=lambda _p: False)
    assert not lock_file.exists(), "orphaned index.lock should have been removed"
    assert not dirty.exists(), "kept_fix.txt should have been reverted after clearing stale index.lock"
    assert "cleanup" not in pending1, pending1
    shutil.rmtree(folder1)

    # Case 2: actively held index.lock -> NOT removed, pass logs and survives instead of crashing launchd.
    dirty.write_text("leftover2\n", encoding="utf-8")
    folder2 = state / "kept" / "gw-held-lock-2"
    folder2.mkdir(parents=True, exist_ok=True)
    pending2 = {
        "paths": ["docs/kept_fix.txt"],
        "record": {"ticket": "RM_HELD_LOCK_2", "claim_id": "gw-held-lock-2"},
        "cleanup": [base, ["docs/kept_fix.txt"]],
        "cleanup_repo": str(slot_repo),
    }
    GW.save_pending(folder2, pending2)
    lock_file.write_bytes(b"")
    printed = []
    with patch.object(GW, "_index_lock_held", return_value=True):
        out = GW.run_slots_pass(
            repo=str(coord),
            state_dir=str(state),
            machine="WorkDesktop",
            slots=1,
            now_fn=lambda: NOW,
            signin_check=lambda: (True, "ok"),
            syncer=lambda: sync_repo(coord),
            slot_syncer=sync_repo,
            events_reader=lambda: [],
            slot_publisher=publish_repo,
            modset_reader=lambda: {"FlowWorks"},
            printer=printed.append,
        )
    assert out["action"] == "idle", out
    assert lock_file.exists(), "actively held index.lock must not be deleted"
    assert any("kept cleanup failed" in line for line in printed), printed
    still = json.loads((folder2 / "pending.json").read_text(encoding="utf-8"))
    assert "cleanup" in still, "journal cleanup entry must remain when cleanup was refused"
    lock_file.unlink()


def t_agy_session_sets_git_optional_locks_zero():
    """invoke_agy_session sets GIT_OPTIONAL_LOCKS=0 so read-only git calls inside agy never create .git/index.lock."""
    GW = _gw()
    base = Path(TMP) / "agy_optional_locks"
    base.mkdir(parents=True, exist_ok=True)
    exe = base / "fake-agy-env"
    exe.write_text(
        "#!/usr/bin/env python3\n"
        "import os\n"
        "print(os.environ.get('GIT_OPTIONAL_LOCKS', 'MISSING'))\n",
        encoding="utf-8",
    )
    exe.chmod(0o755)
    with patch.dict(os.environ, {"GIT_OPTIONAL_LOCKS": "1"}, clear=False):
        res = GW.invoke_agy_session("check env", "gemini-4-neon-high", str(base), str(base / "sess"), agy_bin=str(exe))
    assert res["rc"] == 0, res
    assert res["answer"].strip() == "0", "expected GIT_OPTIONAL_LOCKS=0 in agy session, got %r" % (res["answer"],)


def t_kept_journals_never_starve_slots_clean_closed_zombies_and_retry_moved_records():
    """append_log_entry ends with newline; _publish_moved_reason matches stopped on a conflict;
    publish_kept_record retries on moved-main conflict; retry_kept_fix unlinks closed-ticket pending.json;
    run_slots_pass drains all kept journals without starving slots."""
    import selftest_gemini_worker_slots as S

    GW = _gw()

    # 1. append_log_entry always terminates with newline
    log_repo = Path(TMP) / "log_newline_repo"
    log_repo.mkdir(parents=True, exist_ok=True)
    GW.append_log_entry(str(log_repo), "RM_LOG_NL   2026-12-07 19:00 PST", ["result: LANDED", "sha: abc1234"])
    raw_log = (log_repo / GW.LOG_REL).read_text(encoding="utf-8")
    assert raw_log.endswith("\n"), "append_log_entry must end with newline: %r" % (raw_log[-20:],)

    # 2. _publish_moved_reason matches "stopped on a conflict"
    assert GW._publish_moved_reason("publish: rebase stopped on a conflict in outside_reviewer_log.md")

    # 3. publish_kept_record retries cleanly after sync on a moved-main conflict
    upstream, coord, state = S._make_git_fixture("kept_record_conflict_retry")
    sync_repo, publish_repo, _ = S._make_git_sync_and_publish(upstream)
    ext = upstream.parent / "external"
    S._git(upstream.parent, "clone", "--quiet", str(upstream), str(ext))
    S._git(ext, "config", "user.name", "External")
    S._git(ext, "config", "user.email", "ext@example.invalid")

    rec_retry = GW.claim_end("RM_REC_CONFLICT", "WorkDesktop", "gw-rec-conflict", NOW, "landed",
                             "outcome check holds", sha="deadbeef")
    folder_c = state / "kept" / "gw-rec-conflict"
    folder_c.mkdir(parents=True, exist_ok=True)
    pending_c = {"record": rec_retry, "paths": [], "tree": None, "fresh_read": None}
    GW.save_pending(folder_c, pending_c)

    pub_calls = [0]

    def conflict_once_pub(message, paths):
        pub_calls[0] += 1
        if pub_calls[0] == 1:
            # Advance origin/main externally so sync moves HEAD before retry
            S._git(ext, "fetch", "--quiet", "origin", "main")
            S._git(ext, "reset", "--keep", "origin/main")
            (ext / "external_note.txt").write_text("moved\n", encoding="utf-8")
            S._git(ext, "add", "external_note.txt")
            S._git(ext, "commit", "-m", "external move")
            S._git(ext, "push", "origin", "HEAD:main")
            return False, "publish: rebase stopped on a conflict in outside_reviewer_log.md", None
        return publish_repo(coord, message, paths)

    ok_rec = GW.publish_kept_record(
        str(coord), folder_c, pending_c, conflict_once_pub, None, lambda _m: None,
        syncer=lambda: sync_repo(coord),
    )
    assert ok_rec, "publish_kept_record should retry and succeed after syncing on conflict"
    assert pub_calls[0] == 2, pub_calls

    # 4. retry_kept_fix unlinks zombie pending.json when the ticket is already closed on origin/main
    upstream2, coord2, state2 = S._make_git_fixture("kept_closed_zombie")
    sync2, publish2, _ = S._make_git_sync_and_publish(upstream2)
    closed_events = [
        _ev_file("RM_ZOMBIE_CLOSED", effect="path-has:docs/z.txt::Z"),
        {"event": "close", "id": "RM_ZOMBIE_CLOSED", "seat": "OWNER", "sha": "abc1234", "ts": TS_MID},
    ]
    rec_z = GW.claim_end("RM_ZOMBIE_CLOSED", "WorkDesktop", "gw-zombie-1", NOW, "publish_failed", "old error")
    folder_z = state2 / "kept" / "gw-zombie-1"
    folder_z.mkdir(parents=True, exist_ok=True)
    rec_z.update(patch_path=str(folder_z / "fix.patch"), log_path=str(folder_z / "publish.log"),
                 branch="gemini-worker/RM_ZOMBIE_CLOSED")
    pending_z = {"record": rec_z, "paths": ["docs/z.txt"], "tree": None, "fresh_read": None}
    GW.save_pending(folder_z, pending_z)
    assert (folder_z / "pending.json").exists()

    # 5. run_slots_pass drains all kept journals (1 failing, 1 closed zombie, 1 landed) and STILL runs slots!
    rec_fail = GW.claim_end("RM_KEPT_STUCK", "WorkDesktop", "gw-kept-stuck", NOW, "publish_failed", "stuck error")
    folder_f = state2 / "kept" / "gw-0-kept-stuck"
    folder_f.mkdir(parents=True, exist_ok=True)
    rec_fail.update(patch_path=str(folder_f / "fix.patch"), log_path=str(folder_f / "publish.log"),
                    branch="gemini-worker/RM_KEPT_STUCK")
    GW.save_pending(folder_f, {"record": rec_fail, "paths": ["docs/stuck.txt"], "tree": None, "fresh_read": None})

    rec_land = GW.claim_end("RM_KEPT_LANDED", "WorkDesktop", "gw-kept-landed", NOW, "landed",
                            "outcome check holds", sha="11223344")
    folder_l = state2 / "kept" / "gw-2-kept-landed"
    folder_l.mkdir(parents=True, exist_ok=True)
    GW.save_pending(folder_l, {"record": rec_land, "paths": [], "tree": None, "fresh_read": None})

    all_events = closed_events + [
        _ev_file("RM_KEPT_STUCK", effect="path-has:docs/stuck.txt::S"),
        _ev_file("RM_SLOT_NOT_STARVED", effect="path-has:docs/slot_ok.txt::SLOT_OK"),
    ]
    ran_tickets = []

    def fail_only_stuck_pub(repo_path, message, paths):
        if "RM_KEPT_STUCK" in message:
            return False, "permanent fixture refusal for RM_KEPT_STUCK", None
        return publish2(repo_path, message, paths)

    def slot_session(prompt, model, cwd, session_dir, timeout=None):
        assert "RM_SLOT_NOT_STARVED" in prompt, prompt
        ran_tickets.append("RM_SLOT_NOT_STARVED")
        p = Path(cwd) / "docs" / "slot_ok.txt"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("SLOT_OK\n", encoding="utf-8")
        return {"rc": 0, "answer": "done"}

    res = GW.run_slots_pass(
        repo=str(coord2), state_dir=str(state2), machine="WorkDesktop", slots=2, now_fn=lambda: NOW,
        signin_check=lambda: (True, "ok"), syncer=lambda: sync2(coord2), slot_syncer=sync2,
        events_reader=lambda: all_events, slot_publisher=fail_only_stuck_pub, session_runner=slot_session,
        fresh_reader=lambda *a: {"verdict": "CLEAN", "reads": 1, "records": []},
        review_status_runner=lambda *a: (True, "OK"),
    )
    assert res["action"] == "slots_done", "kept journal failure must not starve slots: %r" % (res,)
    assert ran_tickets == ["RM_SLOT_NOT_STARVED"], ran_tickets
    assert not (folder_z / "pending.json").exists(), "closed ticket zombie pending.json must be unlinked"
    assert not (folder_l / "pending.json").exists(), "later kept journal must still land after earlier one failed"
    assert (folder_f / "pending.json").exists(), "failing kept journal stays pending for later retry"
    sync2(coord2)
    assert (coord2 / "docs" / "slot_ok.txt").is_file()
    claims2 = GW.read_claims(coord2 / GW.CLAIMS_REL)
    assert any(r.get("ticket") == "RM_ZOMBIE_CLOSED" and r.get("outcome") == "publish_failed" for r in claims2), claims2
    assert any(r.get("ticket") == "RM_KEPT_LANDED" and r.get("outcome") == "landed" for r in claims2), claims2


def t_slots_parallelize_shared_tickets_md_dedupe_whole_jobs_and_survive_sync_error():
    """tickets.md does not block parallelism; marked vs whole_job deduplicates by item_id;
    slot_worker stays in the slot pool after a pre-session slot sync failure."""
    import threading
    import time
    import selftest_gemini_worker_slots as S

    GW = _gw()

    # 1. tickets.md is in _GENERIC_DOC_NAMES and citing the same design/specs/.../tickets.md does not conflict
    assert "tickets.md" in GW._GENERIC_DOC_NAMES
    ev_t1 = _ev_file("RM_TMD_1", title="Fix src/RimMandrake/Utils/alpha.py per design/specs/2026-12-05-demo/tickets.md",
                     effect="path-has:docs/tmd1.txt::T1")
    ev_t2 = _ev_file("RM_TMD_2", title="Fix src/RimMandrake/Utils/beta.py per design/specs/2026-12-05-demo/tickets.md",
                     effect="path-has:docs/tmd2.txt::T2")
    w_t = GW.replay_events([ev_t1, ev_t2])
    f1 = GW.ticket_named_files(w_t.items["RM_TMD_1"], "See tickets.md and design/specs/2026-12-05-demo/tickets.md")
    f2 = GW.ticket_named_files(w_t.items["RM_TMD_2"], "See tickets.md and design/specs/2026-12-05-demo/tickets.md")
    assert not GW.tickets_conflict_on_files(f1, f2), (f1, f2)

    # 2. Deduplicate marked ticket vs committed eligible whole job by item_id
    upstream, coord, state = S._make_git_fixture("dedupe_marked_vs_wj")
    sync_repo, publish_repo, _ = S._make_git_sync_and_publish(upstream)
    job_rel = GW.JOBS_REL + "/RM_DUP_ITEM-a1b2c3d4"
    job_dir = coord / job_rel
    job_dir.mkdir(parents=True, exist_ok=True)
    (job_dir / "item.txt").write_text("RM_DUP_ITEM\n", encoding="utf-8")
    (job_dir / "prompt.md").write_text("Complete RM_DUP_ITEM offline per design/specs/2026-12-05-demo/tickets.md.\n",
                                        encoding="utf-8")
    publish_repo(coord, "commit whole job for RM_DUP_ITEM", [job_rel + "/item.txt", job_rel + "/prompt.md"])

    dup_events = [
        _ev_file("RM_DUP_ITEM", title="Also marked for gemini per design/specs/2026-12-05-demo/tickets.md",
                 effect="path-has:docs/dup.txt::DUP"),
        _ev_file("RM_PEER_ITEM", title="Independent peer per design/specs/2026-12-05-demo/tickets.md",
                 effect="path-has:docs/peer.txt::PEER"),
    ]
    mu = threading.Lock()
    seen_runs = []
    live = {"count": 0, "max": 0}
    both_live = threading.Event()

    def dedupe_session(prompt, model, cwd, session_dir, timeout=None):
        is_wj = "DONE.md" in prompt and "RM_DUP_ITEM" in prompt
        tag = "wj:RM_DUP_ITEM" if is_wj else ("marked:RM_DUP_ITEM" if "RM_DUP_ITEM" in prompt else "marked:RM_PEER_ITEM")
        with mu:
            seen_runs.append(tag)
            live["count"] += 1
            live["max"] = max(live["max"], live["count"])
            if live["count"] >= 2:
                both_live.set()
        try:
            both_live.wait(timeout=2.0)
            time.sleep(0.05)
            if is_wj:
                (Path(cwd) / job_rel / "DONE.md").write_text("# Done\n", encoding="utf-8")
            elif tag == "marked:RM_PEER_ITEM":
                p = Path(cwd) / "docs" / "peer.txt"
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text("PEER\n", encoding="utf-8")
            else:
                p = Path(cwd) / "docs" / "dup.txt"
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text("DUP\n", encoding="utf-8")
            return {"rc": 0, "answer": "done"}
        finally:
            with mu:
                live["count"] -= 1

    res_dup = GW.run_slots_pass(
        repo=str(coord), state_dir=str(state), machine="WorkDesktop", slots=2, now_fn=lambda: NOW,
        signin_check=lambda: (True, "ok"), syncer=lambda: sync_repo(coord), slot_syncer=sync_repo,
        events_reader=lambda: dup_events, slot_publisher=publish_repo, session_runner=dedupe_session,
        fresh_reader=lambda *a: {"verdict": "CLEAN", "reads": 1, "records": []},
        review_status_runner=lambda *a: (True, "OK"),
    )
    assert res_dup["action"] == "slots_done", res_dup
    assert sorted(seen_runs) == ["marked:RM_PEER_ITEM", "wj:RM_DUP_ITEM"], (
        "RM_DUP_ITEM must run once as whole job and never duplicate as marked ticket: %r" % (seen_runs,)
    )
    assert live["max"] == 2, "whole job and peer ticket citing same tickets.md should run in parallel: %r" % (live,)

    # 3. slot_worker stays alive in the pool after a pre-session "slot sync failed" error
    upstream3, coord3, state3 = S._make_git_fixture("slot_survives_sync_fail")
    sync3, publish3, _ = S._make_git_sync_and_publish(upstream3)
    sync_calls = [0]

    def fail_first_take_sync(repo_path):
        sync_calls[0] += 1
        if sync_calls[0] <= GW.SLOT_SYNC_TRIES:
            return False, "transient fetch timeout on first take"
        return sync3(repo_path)

    sync_sessions = []

    def survive_session(prompt, model, cwd, session_dir, timeout=None):
        assert "RM_AFTER_SYNC_FAIL" in prompt, prompt
        sync_sessions.append("RM_AFTER_SYNC_FAIL")
        p = Path(cwd) / "docs" / "after_sync.txt"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("RECOVERED\n", encoding="utf-8")
        return {"rc": 0, "answer": "done"}

    res_survive = GW.run_slots_pass(
        repo=str(coord3), state_dir=str(state3), machine="WorkDesktop", slots=1, now_fn=lambda: NOW,
        signin_check=lambda: (True, "ok"), syncer=lambda: sync3(coord3), slot_syncer=fail_first_take_sync,
        events_reader=lambda: [
            _ev_file("RM_FIRST_SYNC_FAIL", effect="path-has:docs/first_sync.txt::FIRST"),
            _ev_file("RM_AFTER_SYNC_FAIL", effect="path-has:docs/after_sync.txt::RECOVERED"),
        ],
        slot_publisher=publish3, session_runner=survive_session,
        fresh_reader=lambda *a: {"verdict": "CLEAN", "reads": 1, "records": []},
        review_status_runner=lambda *a: (True, "OK"),
        sync_retry_wait_s=0, sleep_fn=lambda _s: None,
    )
    assert res_survive["action"] == "slots_done", res_survive
    assert sync_sessions == ["RM_AFTER_SYNC_FAIL"], (
        "slot-1 must stay in the pool after slot sync failed and take the next ticket: %r" % (res_survive,)
    )
    sync3(coord3)
    assert (coord3 / "docs" / "after_sync.txt").is_file()


def t_control_read_uses_refreshed_clock_after_model_and_door_calls():
    """2026-12-08 06:57 PST (3804a1cf12): resolve_model() took 70s after pass-start `now = now_fn()`, so
    read_control_state(..., now=now) rejected Archmagi's fresh snapshot as '70s in the future'.
    Both run_one_pass and run_slots_pass must refresh `now = now_fn()` right before read_control_state,
    and door_fetch_snapshot(now=None) must sample time.time() AFTER _run_door(['snapshot']) returns."""
    import selftest_gemini_worker_slots as S

    GW = _gw()

    # 1. door_fetch_snapshot(now=None) reads time.time() AFTER _run_door returns (not before)
    door_clock = [NOW]

    def slow_door(args, *, door_cmd=None, stdin_text=None, timeout=GW.DOOR_TIMEOUT_S):
        assert args == ["snapshot"], args
        door_clock[0] += 75.0  # Simulate slow SSH relay
        return json.dumps({
            "schema": 1, "rev": 10, "sent_at": door_clock[0],
            "owner_holds": [], "advancing": ["Pyrelands"], "switches": [],
        })

    snap_state = Path(TMP) / "door_clock_after_call"
    with patch.object(GW, "_run_door", side_effect=slow_door), \
            patch.object(GW.time, "time", side_effect=lambda: door_clock[0]):
        got = GW.door_fetch_snapshot(str(snap_state), door_cmd=["fake-door"], now=None)
    assert got["rev"] == 10 and got["sent_at"] == NOW + 75.0, got

    # 2. Both run_one_pass and run_slots_pass refresh now = now_fn() after resolve_model() before read_control_state()
    for runner in ("run_one_pass", "run_slots_pass"):
        upstream, coord, state = S._make_git_fixture("clock_refresh_" + runner)
        sync_repo, publish_repo, _ = S._make_git_sync_and_publish(upstream)
        # Remove fixture held_mods file so read_control_state actually calls door_fetch_snapshot
        (coord / GW.HELD_MODS_REL).unlink()
        S._git(coord, "add", "-A")
        S._git(coord, "commit", "-m", "drop fixture holds to exercise door")
        S._git(coord, "push", "origin", "main")

        clock = [NOW]

        def slow_resolve_model():
            clock[0] += 75.0  # > 60s future skew guard in _check_door_snapshot_age
            return "gemini-4-neon-high"

        def fake_door_run(args, *, door_cmd=None, stdin_text=None, timeout=GW.DOOR_TIMEOUT_S):
            if args and args[0] == "snapshot":
                return json.dumps({
                    "schema": 1, "rev": 5, "sent_at": clock[0],
                    "owner_holds": [], "advancing": ["Pyrelands"], "switches": [],
                })
            if args and args[0] == "hear":
                return "LAST 0\n"
            raise GW.DoorError("fixture door ignores %r" % (args,))

        kw = dict(
            repo=str(coord), state_dir=str(state), machine="WorkDesktop",
            now_fn=lambda: clock[0],
            signin_check=lambda: (True, "ok"),
            syncer=lambda: sync_repo(coord),
            events_reader=lambda: [],
            door_cmd=["fake-door"],
            printer=lambda *a, **k: None,
        )
        if runner == "run_slots_pass":
            kw.update(slots=1, slot_syncer=sync_repo, slot_publisher=publish_repo)
        else:
            kw.update(publisher=lambda m, p: publish_repo(coord, m, p))

        with patch.object(GW, "resolve_model", side_effect=slow_resolve_model), \
                patch.object(GW, "_run_door", side_effect=fake_door_run):
            out = getattr(GW, runner)(**kw)
        assert out["action"] == "idle", (
            "%s must refresh now after slow resolve_model() instead of failing control_unreadable: %r" % (runner, out)
        )


def t_unretryable_kept_whole_job_voids_running_receipt_and_launchd_sets_clear_findings_tools():
    """Un-retryable kept whole jobs void their stuck running receipt.json so Archmagi frees the slot;
    LaunchAgent plist template and install_launchd.sh configure CLEAR_FINDINGS_TOOLS cleanly."""
    import plistlib
    import re as _re
    import selftest_gemini_worker_slots as S

    GW = _gw()

    def _run_kept_wj_case(case_name, target_rel, base_text, fix_text, *, mutate_before_retry=None,
                          hands_off_on_retry=(), fail_retry_fix=False, close_item_on_retry=False):
        up, crd, st = S._make_git_fixture("wj_pf_" + case_name)
        syn, pub, _ = S._make_git_sync_and_publish(up)
        (crd / target_rel).parent.mkdir(parents=True, exist_ok=True)
        (crd / target_rel).write_text(base_text, encoding="utf-8")
        pub(crd, "add base file", [target_rel])

        jname = "RM_WJ_%s-abcd1234" % case_name.upper()
        item_id = "RM_WJ_" + case_name.upper()
        jrel = GW.JOBS_REL + "/" + jname
        jdir = crd / jrel
        jdir.mkdir(parents=True, exist_ok=True)
        (jdir / "item.txt").write_text(item_id + "\n", encoding="utf-8")
        (jdir / "prompt.md").write_text("Fix %s offline.\n" % target_rel, encoding="utf-8")
        pub(crd, "add whole job " + jname, [jrel + "/item.txt", jrel + "/prompt.md"])
        done_rel = jrel + "/DONE.md"

        def wj_session(_p, _m, cwd, _sd, timeout=None):
            (Path(cwd) / target_rel).write_text(fix_text, encoding="utf-8")
            (Path(cwd) / done_rel).write_text("# Done\n", encoding="utf-8")
            return {"rc": 0, "answer": "done"}

        def fail_fix_pub(r_path, msg, paths):
            if done_rel in paths:
                return False, "fixture publish refusal for fix", None
            return pub(r_path, msg, paths)

        base_events = [_ev_file(item_id, provider=None, effect=None)]
        pass1 = GW.run_slots_pass(
            repo=str(crd), state_dir=str(st), machine="WorkDesktop", slots=1, now_fn=lambda: NOW,
            signin_check=lambda: (True, "ok"), syncer=lambda: syn(crd), slot_syncer=syn,
            events_reader=lambda: base_events, slot_publisher=fail_fix_pub, session_runner=wj_session,
            fresh_reader=lambda *a: {"verdict": "CLEAN", "reads": 1, "records": []},
            review_status_runner=lambda *a: (True, "OK"),
        )
        assert pass1["results"][0]["action"] == "publish_failed", (case_name, pass1)

        if mutate_before_retry is not None:
            syn(crd)
            (crd / target_rel).write_text(mutate_before_retry, encoding="utf-8")
            pub(crd, "upstream change", [target_rel])

        retry_events = list(base_events)
        if close_item_on_retry:
            retry_events.append({"event": "close", "id": item_id, "seat": "OWNER", "sha": "abc1234", "ts": TS_MID})

        retry_pub = fail_fix_pub if fail_retry_fix else pub
        ho_reader = (lambda: list(hands_off_on_retry)) if hands_off_on_retry else (lambda: [])
        GW.run_slots_pass(
            repo=str(crd), state_dir=str(st), machine="WorkDesktop", slots=1, now_fn=lambda: NOW + 120,
            signin_check=lambda: (True, "ok"), syncer=lambda: syn(crd), slot_syncer=syn,
            events_reader=lambda: retry_events, slot_publisher=retry_pub,
            preland_hands_off_reader=ho_reader,
            session_runner=lambda *a, **k: (_ for _ in ()).throw(AssertionError("no second session expected")),
            fresh_reader=lambda *a: {"verdict": "CLEAN", "reads": 1, "records": []},
            review_status_runner=lambda *a: (True, "OK"),
        )
        syn(crd)
        rec = json.loads((crd / jrel / "receipt.json").read_text(encoding="utf-8"))
        assert rec["state"] == "void", (case_name, rec)
        assert rec.get("ended_at") is not None and rec.get("why"), (case_name, rec)
        return rec

    ctx = "".join("line_%d = %d\n" % (i, i) for i in range(12))
    r_conf = _run_kept_wj_case("conflict", "src/conf.py", "# old\n" + ctx, "# fixed\n" + ctx,
                               mutate_before_retry="# upstream conflict\n" + ctx)
    assert "no longer applies" in r_conf["why"], r_conf
    r_diff = _run_kept_wj_case("reviewed", "src/rev.py", "# old\n" + ctx, "# fixed\n" + ctx,
                               mutate_before_retry="# old\n" + ctx + "# tail edit\n")
    assert "reviewed" in r_diff["why"], r_diff
    r_held = _run_kept_wj_case("held", "src/held.py", "# old\n" + ctx, "# fixed\n" + ctx,
                               hands_off_on_retry=["src/held.py"])
    assert "hands_off.txt" in r_held["why"], r_held
    r_rfail = _run_kept_wj_case("retryfail", "src/rfail.py", "# old\n" + ctx, "# fixed\n" + ctx,
                                fail_retry_fix=True)
    assert "publish failed on retry" in r_rfail["why"], r_rfail
    _run_kept_wj_case("closed", "src/closed.py", "# old\n" + ctx, "# fixed\n" + ctx,
                      close_item_on_retry=True)

    # LaunchAgent plist template and install_launchd.sh set CLEAR_FINDINGS_TOOLS with no unreplaced placeholders
    gw_dir = Path(GW.REPO) / "infrastructure" / "agents" / "gemini_worker"
    template = gw_dir / "com.mandrake.rimmandrake-gemini-worker.plist.tmpl"
    install_text = (gw_dir / "install_launchd.sh").read_text(encoding="utf-8")
    renderer = install_text.split("<<'PY'\n", 1)[1].split("\nPY\n", 1)[0]
    home = "/Users/example"
    repo = home + "/Work & Tools/rimmandrake"
    state = home + "/ClaudeWork/gemini_worker"
    with tempfile.TemporaryDirectory() as temp_dir:
        destination = Path(temp_dir) / "worker.plist"
        subprocess.run(
            [sys.executable, "-", str(template), str(destination), repo, home, state, sys.executable],
            input=renderer, text=True, check=True,
        )
        rendered = destination.read_bytes()
    leftover = _re.findall(rb"__[A-Z0-9_]+__", rendered)
    assert not leftover, "unreplaced placeholders survived in rendered plist: %r" % (leftover,)
    plist = plistlib.loads(rendered)
    assert plist["WorkingDirectory"] == repo, plist
    assert plist["ProgramArguments"][2:5] == ["run", "--repo", repo], plist
    env_vars = plist.get("EnvironmentVariables") or {}
    assert env_vars.get("CLEAR_FINDINGS_TOOLS") == home + "/dev/MandrakeWorkflows/skills/clear-findings/tools", env_vars
    assert "CLEAR_FINDINGS_TOOLS" in install_text, "install_launchd.sh must reference CLEAR_FINDINGS_TOOLS"


def t_long_slots_pass_refreshes_whole_job_room_beacon():
    """2026-12-08 09:32 PST: during a long run_slots_pass() where slot-2..4 exited and slot-1 held work
    past NOTICE_FRESH_S (1200 s), whole_job_room.json and claims.jsonl both went stale so Archmagi's
    gemini_lane.desktop_room() refused Work Desktop. A scoped heartbeat thread refreshes whole_job_room.json
    under publish_lock while the pass is live, survives transient errors, stops on reload_event, and exits
    cleanly before run_slots_pass() returns."""
    import threading
    import time
    import machine_line
    import gemini_lane as GL
    from account_plan import NOTICE_FRESH_S
    import selftest_gemini_worker_slots as S

    GW = _gw()

    # 1. Long-running slot past NOTICE_FRESH_S: heartbeat refreshes whole_job_room.json, survives transient error
    upstream, coord, state = S._make_git_fixture("room_heartbeat_long")
    sync_repo, publish_repo, _ = S._make_git_sync_and_publish(upstream)
    job_rel = GW.JOBS_REL + "/long-beacon-job"
    job_dir = coord / job_rel
    job_dir.mkdir(parents=True, exist_ok=True)
    (job_dir / "prompt.md").write_text("Long offline review.\n", encoding="utf-8")
    (job_dir / "item.txt").write_text("RM_LONG_BEACON\n", encoding="utf-8")
    ok_seed, out_seed, _ = publish_repo(coord, "seed long whole job", [job_rel + "/prompt.md", job_rel + "/item.txt"])
    assert ok_seed, out_seed

    clock = [NOW]
    initial_room_seen = threading.Event()
    clock_advanced = threading.Event()
    refreshed_room_seen = threading.Event()
    injected_failures = [0]
    room_pub_times = []
    printed = []

    def wrapped_publish(repo_path, message, paths):
        if GW.ROOM_REL in paths:
            if not clock_advanced.is_set():
                res = publish_repo(repo_path, message, paths)
                room_pub_times.append(clock[0])
                initial_room_seen.set()
                return res
            if threading.current_thread().name == "gw-room-heartbeat":
                if injected_failures[0] == 0:
                    injected_failures[0] += 1
                    raise RuntimeError("transient beacon push error")
                if injected_failures[0] == 1:
                    injected_failures[0] += 1
                    return False, "transient room publish refusal", None
            res = publish_repo(repo_path, message, paths)
            room_pub_times.append(clock[0])
            refreshed_room_seen.set()
            return res
        return publish_repo(repo_path, message, paths)

    desktop_room_mid_session = {}

    def long_session(_brief, _model, checkout, _session_dir, timeout=None):
        assert initial_room_seen.wait(timeout=5.0), "initial room should be advertised"  # budget: fixture
        # Wait until the free slot exits (reproducing 2026-12-08: slot-2..4 exited while slot-1 held work)
        deadline = time.monotonic() + 5.0  # budget: fixture
        while time.monotonic() < deadline:
            live_slots = [t for t in threading.enumerate() if t.name.startswith("gw-slot-") and t.is_alive()]
            if len(live_slots) == 1:
                break
            time.sleep(0.01)
        assert len([t for t in threading.enumerate() if t.name.startswith("gw-slot-") and t.is_alive()]) == 1
        # Advance clock well past NOTICE_FRESH_S so both initial room and claim timestamp are stale
        clock[0] = NOW + NOTICE_FRESH_S + 120
        clock_advanced.set()
        assert refreshed_room_seen.wait(timeout=5.0), (  # budget: fixture
            "room heartbeat did not refresh whole_job_room.json during long session (printed=%r)" % (printed,)
        )
        # Verify gemini_lane.desktop_room reads fresh room while the single busy slot is STILL running
        desktop_room_mid_session.update(GL.desktop_room(coord, now=clock[0]))
        origin_room = json.loads(S._git(coord, "show", "origin/main:" + GW.ROOM_REL))
        assert origin_room["at"] == clock[0], (origin_room, clock[0])
        Path(checkout, job_rel, "DONE.md").write_text("# Done\n", encoding="utf-8")
        return {"rc": 0}

    with patch.object(machine_line, "read_local", return_value={"load1": 2.0, "load5": 1.5, "cores": 16}), \
            patch.object(GW, "_run_door", side_effect=GW.DoorError("offline fixture")):
        res = GW.run_slots_pass(
            repo=str(coord), state_dir=str(state), machine="WorkDesktop", slots=2,
            now_fn=lambda: clock[0], signin_check=lambda: (True, "ok"),
            syncer=lambda: sync_repo(coord), slot_syncer=sync_repo,
            events_reader=lambda: [], slot_publisher=wrapped_publish,
            session_runner=long_session, model_name="gemini-4-neon-high",
            review_status_runner=lambda *a: (True, "OK"),
            fresh_reader=lambda *a: {"verdict": "CLEAN", "reads": 1, "records": []},
            printer=printed.append, report_room=True,
            room_heartbeat_s=0.02,  # budget: fixture
        )

    assert res["action"] == "slots_done", (res, printed)
    assert desktop_room_mid_session == {"load": 2.0, "cores": 16, "why": None}, desktop_room_mid_session
    assert any("transient beacon push error" in ln for ln in printed), printed
    assert any("transient room publish refusal" in ln for ln in printed), printed
    assert len(room_pub_times) >= 2 and room_pub_times[-1] == NOW + NOTICE_FRESH_S + 120, room_pub_times
    assert not any(t.name == "gw-room-heartbeat" and t.is_alive() for t in threading.enumerate()), (
        "heartbeat thread must exit cleanly before run_slots_pass returns"
    )

    # 2. When reload_event fires during a long pass, heartbeat stops advertising room and exits cleanly
    up2, coord2, state2 = S._make_git_fixture("room_heartbeat_reload")
    sync2, pub2, _ = S._make_git_sync_and_publish(up2)
    worker_self = coord2 / GW.WORKER_SELF_REL
    worker_self.parent.mkdir(parents=True, exist_ok=True)
    worker_self.write_text("# worker v1\n", encoding="utf-8")
    GW.write_whole_job_room(str(coord2), now=NOW, ready=True, load=1.0, cores=16)
    j2_rel = GW.JOBS_REL + "/reload-beacon-job"
    j2_dir = coord2 / j2_rel
    j2_dir.mkdir(parents=True, exist_ok=True)
    (j2_dir / "prompt.md").write_text("Reload check.\n", encoding="utf-8")
    (j2_dir / "item.txt").write_text("RM_RELOAD_BEACON\n", encoding="utf-8")
    ok_s2, out_s2, _ = pub2(coord2, "seed reload fixture", [
        GW.WORKER_SELF_REL, GW.ROOM_REL, j2_rel + "/prompt.md", j2_rel + "/item.txt",
    ])
    assert ok_s2, out_s2
    startup_code = {GW.WORKER_SELF_REL: GW._file_sha256(str(worker_self))}

    clock2 = [NOW]
    hb_synced_after_change = threading.Event()
    change_injected = [False]
    room_pubs_after_reload = []
    reexec_calls = []

    def sync2_with_code_change():
        ok_s, out_s = sync2(coord2)
        if ok_s and change_injected[0]:
            worker_self.write_text("# worker v2\n", encoding="utf-8")
            hb_synced_after_change.set()
        return ok_s, out_s

    def pub2_spy(repo_path, message, paths):
        if GW.ROOM_REL in paths and change_injected[0]:
            room_pubs_after_reload.append(paths)
        return pub2(repo_path, message, paths)

    def reload_session(_brief, _model, checkout, _session_dir, timeout=None):
        change_injected[0] = True
        clock2[0] = NOW + NOTICE_FRESH_S + 120
        assert hb_synced_after_change.wait(timeout=5.0), "heartbeat should call syn() when room ages"  # budget: fixture
        # Give heartbeat a moment to observe reload_event and exit without publishing room
        hb_threads = [t for t in threading.enumerate() if t.name == "gw-room-heartbeat"]
        for t in hb_threads:
            t.join(timeout=2.0)  # budget: fixture
            assert not t.is_alive(), "heartbeat should exit once reload_event is set"
        Path(checkout, j2_rel, "DONE.md").write_text("# Done\n", encoding="utf-8")
        return {"rc": 0}

    with patch.object(machine_line, "read_local", return_value={"load1": 1.0, "load5": 1.0, "cores": 16}), \
            patch.object(GW, "_run_door", side_effect=GW.DoorError("offline fixture")):
        res2 = GW.run_slots_pass(
            repo=str(coord2), state_dir=str(state2), machine="WorkDesktop", slots=1,
            now_fn=lambda: clock2[0], signin_check=lambda: (True, "ok"),
            syncer=sync2_with_code_change, slot_syncer=sync2,
            events_reader=lambda: [], slot_publisher=pub2_spy,
            session_runner=reload_session, model_name="gemini-4-neon-high",
            review_status_runner=lambda *a: (True, "OK"),
            fresh_reader=lambda *a: {"verdict": "CLEAN", "reads": 1, "records": []},
            printer=lambda *a, **k: None, report_room=True,
            startup_code=startup_code, exec_fn=lambda *a: reexec_calls.append(a),
            room_heartbeat_s=0.02,  # budget: fixture
        )

    assert res2["action"] == "restarted" and reexec_calls, (res2, reexec_calls)
    assert not room_pubs_after_reload, "heartbeat must not advertise room after reload_event: %r" % (room_pubs_after_reload,)
    assert not any(t.name == "gw-room-heartbeat" and t.is_alive() for t in threading.enumerate())

    # 3. When STOP appears on sync during a long pass, heartbeat exits without publishing room
    up3, coord3, state3 = S._make_git_fixture("room_heartbeat_stop")
    sync3, pub3, _ = S._make_git_sync_and_publish(up3)
    GW.write_whole_job_room(str(coord3), now=NOW, ready=True, load=1.0, cores=16)
    j3_rel = GW.JOBS_REL + "/stop-beacon-job"
    j3_dir = coord3 / j3_rel
    j3_dir.mkdir(parents=True, exist_ok=True)
    (j3_dir / "prompt.md").write_text("STOP check.\n", encoding="utf-8")
    (j3_dir / "item.txt").write_text("RM_STOP_BEACON\n", encoding="utf-8")
    ok_s3, out_s3, _ = pub3(coord3, "seed stop fixture", [
        GW.ROOM_REL, j3_rel + "/prompt.md", j3_rel + "/item.txt",
    ])
    assert ok_s3, out_s3

    clock3 = [NOW]
    hb_synced_after_stop = threading.Event()
    stop_injected = [False]
    room_pubs_after_stop = []

    def sync3_with_stop():
        ok_s, out_s = sync3(coord3)
        if ok_s and stop_injected[0]:
            (coord3 / GW.STOP_REL).write_text("owner pause mid-pass\n", encoding="utf-8")
            hb_synced_after_stop.set()
        return ok_s, out_s

    def pub3_spy(repo_path, message, paths):
        if GW.ROOM_REL in paths and stop_injected[0]:
            room_pubs_after_stop.append(paths)
        return pub3(repo_path, message, paths)

    def stop_session(_brief, _model, checkout, _session_dir, timeout=None):
        stop_injected[0] = True
        clock3[0] = NOW + NOTICE_FRESH_S + 120
        assert hb_synced_after_stop.wait(timeout=5.0), "heartbeat should call syn() when room ages"  # budget: fixture
        hb_threads = [t for t in threading.enumerate() if t.name == "gw-room-heartbeat"]
        for t in hb_threads:
            t.join(timeout=2.0)  # budget: fixture
            assert not t.is_alive(), "heartbeat should exit once STOP appears"
        Path(checkout, j3_rel, "DONE.md").write_text("# Done\n", encoding="utf-8")
        return {"rc": 0}

    with patch.object(machine_line, "read_local", return_value={"load1": 1.0, "load5": 1.0, "cores": 16}), \
            patch.object(GW, "_run_door", side_effect=GW.DoorError("offline fixture")):
        res3 = GW.run_slots_pass(
            repo=str(coord3), state_dir=str(state3), machine="WorkDesktop", slots=1,
            now_fn=lambda: clock3[0], signin_check=lambda: (True, "ok"),
            syncer=sync3_with_stop, slot_syncer=sync3,
            events_reader=lambda: [], slot_publisher=pub3_spy,
            session_runner=stop_session, model_name="gemini-4-neon-high",
            review_status_runner=lambda *a: (True, "OK"),
            fresh_reader=lambda *a: {"verdict": "CLEAN", "reads": 1, "records": []},
            printer=lambda *a, **k: None, report_room=True,
            room_heartbeat_s=0.02,  # budget: fixture
        )

    assert res3["action"] == "slots_done", res3
    assert not room_pubs_after_stop, "heartbeat must not advertise room after STOP: %r" % (room_pubs_after_stop,)
    assert not any(t.name == "gw-room-heartbeat" and t.is_alive() for t in threading.enumerate())


def main():
    tests = (
        t_marked_ticket_selector_picks_only_eligible_gemini_offline_work,
        t_brief_carries_title_prose_outcome_check_and_rules,
        t_claim_lands_before_work_and_push_race_takes_next_ticket,
        t_refusals_hand_back_unworkable_tickets_in_code,
        t_hands_off_blocks_landing_and_reads_fresh_after_sync_and_before_land,
        t_two_stalled_sessions_hand_back_the_ticket,
        t_signed_out_agy_writes_one_line_and_stops,
        t_stop_file_ends_cleanly_and_waits_until_removed,
        t_loop_runs_fresh_agy_session_with_storage_outside_repo_and_default_model,
        t_fresh_read_runs_once_beside_code_fix_without_diff_or_ticket,
        t_concurrent_fresh_reads_keep_separate_verdicts,
        t_status_file_reports_pass_and_lands_only_on_results,
        t_publish_failure_keeps_finished_fix_and_retries_without_another_session,
        t_kept_branch_names_are_valid_git_refs_even_for_colon_bearing_tickets,
        t_sanitize_ref_branch_holds_over_fuzzed_bad_ref_characters,
        t_landed_fix_recovers_failed_end_record,
        t_slots_run_multiple_tickets_in_isolated_checkouts_within_cap,
        t_a_slot_clones_and_catches_up_from_the_coordinator_on_this_disk,
        t_a_slot_whose_sync_fails_retries_and_a_sync_end_is_no_stalled_session,
        t_a_take_with_no_end_and_no_live_job_is_released_at_pass_start,
        t_a_slot_repairs_its_faults_of_form_and_the_job_goes_on,
        t_waiting_for_conductor_drops_a_publish_failure_whose_ticket_is_closed,
        t_an_unmarked_ticket_whose_whole_job_is_in_hand_is_not_taken_again,
        t_a_ticket_the_archmagi_lane_holds_is_not_taken,
        t_publish_probe_hang_guard_is_ten_times_the_longest_seen_start,
        t_slots_never_overlap_tickets_naming_same_file,
        t_wedged_slot_ends_by_hang_guard_without_blocking_other_slots,
        t_slot_landings_serialize_and_retry_when_main_moves,
        t_status_file_shows_each_slot_and_its_ticket,
        t_whole_job_folder_is_claimed_once_run_and_lands_done_md,
        t_unmarked_checked_ticket_is_taken_when_idle_and_held_mod_is_refused,
        t_whole_job_asking_for_live_game_is_refused_with_reason,
        t_whole_job_refusal_reads_only_ticket_text_not_job_prompt_boilerplate,
        t_work_router_can_route_whole_gemini_job_to_work_desktop,
        t_idle_worker_advertises_whole_job_room,
        t_a_free_slot_advertises_room_while_another_slot_works,
        t_one_slot_uses_the_whole_job_worker,
        t_only_committed_job_folders_are_admitted,
        t_an_unpublished_whole_job_retries_without_a_new_session,
        t_unreadable_owner_holds_stop_pickup,
        t_hang_guard_ends_the_session_process_group,
        t_work_router_starters_refuse_gemini_marked_tickets,
        t_control_replica_reads_holds_and_advancing_and_fails_closed,
        t_door_snapshot_arbitrates_with_git_replay_and_fails_closed,
        t_git_copy_reads_holds_switches_and_advancing_and_fails_closed,
        t_store_stop_takes_nothing,
        t_door_hear_tracks_cursor_and_passes_messages_as_data_only,
        t_idle_pass_keeps_message_for_next_session,
        t_door_follow_wakes_immediately_reconnects_and_reports_ten_min_outage,
        t_new_ticket_revision_reopens_hand_back_despite_worker_clock_ahead,
        t_handed_back_marked_ticket_not_reclaimed_and_pass_continues_to_workable_marked,
        t_hand_back_pass_continues_to_unmarked_checked_ticket_from_offer,
        t_hand_back_publish_refusal_clears_unpushed_commit,
        t_unmarked_selector_skips_owed_routed_and_list_effect_closed_tickets,
        t_ticket_stop_order_ends_only_ticket_in_hand_and_worker_takes_next,
        t_whole_worker_stop_order_is_named_says_when_it_ends_and_resumes,
        t_pass_start_failure_writes_one_line_in_status_and_lands_it,
        t_maturation_build_ticket_is_left_to_its_whole_job,
        t_a_marked_ticket_with_no_check_is_left_to_its_whole_job,
        t_worker_restarts_itself_when_its_code_changes_and_no_slot_job_is_in_flight,
        t_quiet_scan_files_from_door_are_read_and_marked_clean_when_idle,
        t_stale_index_lock_in_kept_cleanup_recovers_without_crashing_worker,
        t_agy_session_sets_git_optional_locks_zero,
        t_kept_journals_never_starve_slots_clean_closed_zombies_and_retry_moved_records,
        t_slots_parallelize_shared_tickets_md_dedupe_whole_jobs_and_survive_sync_error,
        t_control_read_uses_refreshed_clock_after_model_and_door_calls,
        t_unretryable_kept_whole_job_voids_running_receipt_and_launchd_sets_clear_findings_tools,
        t_long_slots_pass_refreshes_whole_job_room_beacon,
    )
    bad = 0
    for fn in tests:
        try:
            fn()
            print("PASS %s" % fn.__name__)
        except Exception as exc:  # noqa: BLE001
            bad += 1
            print("FAIL %s: %s: %s" % (fn.__name__, type(exc).__name__, exc))
    print("%d of %d pass" % (len(tests) - bad, len(tests)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
