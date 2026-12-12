#!/usr/bin/env python3
"""Offline selftest for monitor_read.py and the Class 1 monitors moved onto it.

Promises: design/specs/2026-12-11-shared-reading-helper/boundary.md.
Item: RIMMANDRAKE_CLEAN_SHARED_READING_HELPER_FOR_ALARM_MONITORS.

    python3 src/RimMandrake/rimflow/selftest_monitor_read.py
    python3 src/RimMandrake/rimflow/selftest_monitor_read.py --acceptance
"""
import atexit
import errno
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
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
UTILS = os.path.join(REPO, "src", "RimMandrake", "Utils")
for _p in (HERE, UTILS):
    if _p not in sys.path:
        sys.path.insert(0, _p)
sys.dont_write_bytecode = True
os.environ["RM_UNDER_SELFTEST"] = "1"

TMP = tempfile.mkdtemp(prefix="selftest_monitor_read_")
atexit.register(shutil.rmtree, TMP, ignore_errors=True)
FAILS = []


def check(ok, what, got=None):
    print("%s %s%s" % ("PASS" if ok else "FAIL", what, "" if ok or got is None else "  got: %r" % (got,)))
    if not ok:
        FAILS.append(what)


def _git(cwd, *args):
    env = dict(os.environ, GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="test@example.com",
               GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@example.com")
    # budget: danger=a hung git fixture stalls the selftest; evidence=local temp git repo; longest=1s (local test run)
    return subprocess.run(["git", "-C", str(cwd)] + list(args), capture_output=True, text=True, env=env, timeout=30)


def _make_landed_and_unlanded_clones(base):
    """Build a bare origin repo plus two clones: one detached HEAD fully on origin/main, one with an unlanded commit."""
    origin = Path(base) / "origin.git"
    seed = Path(base) / "seed"
    landed = Path(base) / "landed_clone"
    unlanded = Path(base) / "unlanded_clone"
    origin.mkdir(parents=True)
    assert _git(origin, "init", "--bare", "-b", "main").returncode == 0
    assert _git(base, "clone", str(origin), str(seed)).returncode == 0
    (seed / "a.txt").write_text("one\n", encoding="utf-8")
    assert _git(seed, "add", "a.txt").returncode == 0
    assert _git(seed, "commit", "-m", "initial").returncode == 0
    assert _git(seed, "push", "-u", "origin", "main").returncode == 0
    (seed / "b.txt").write_text("two\n", encoding="utf-8")
    assert _git(seed, "add", "b.txt").returncode == 0
    assert _git(seed, "commit", "-m", "second").returncode == 0
    assert _git(seed, "push", "origin", "main").returncode == 0

    assert _git(base, "clone", str(origin), str(landed)).returncode == 0
    # Detach HEAD at origin/main (on no local branch with upstream — exact record.md L330 scenario)
    assert _git(landed, "checkout", "--detach", "origin/main").returncode == 0
    assert _git(landed, "branch", "-D", "main").returncode == 0

    assert _git(base, "clone", str(origin), str(unlanded)).returncode == 0
    (unlanded / "local.txt").write_text("unlanded\n", encoding="utf-8")
    assert _git(unlanded, "add", "local.txt").returncode == 0
    assert _git(unlanded, "commit", "-m", "unlanded work").returncode == 0
    return origin, landed, unlanded


def t_transient_read_error_retries_once():
    import monitor_read as MR

    # 1. Callable: one ENOMEM then success
    calls = {"n": 0}

    def flaky_call():
        calls["n"] += 1
        if calls["n"] == 1:
            raise OSError(errno.ENOMEM, "Cannot allocate memory")
        return ["ok"]

    ans = MR.read_with_retry(flaky_call, delay_s=0)
    check(ans.ok and ans.kind == "value" and ans.value == ["ok"] and calls["n"] == 2,
          "transient-read-error-retries-once: callable recovers on single retry", (ans, calls["n"]))

    # 2. Persistent error stops after 1 retry (2 total calls) -> could_not_look
    calls2 = {"n": 0}

    def always_enomem():
        calls2["n"] += 1
        raise OSError(errno.ENOMEM, "Cannot allocate memory")

    ans2 = MR.read_with_retry(always_enomem, delay_s=0)
    check(not ans2.ok and ans2.kind == "could_not_look" and calls2["n"] == 2 and "Cannot allocate memory" in ans2.cause,
          "transient-read-error-retries-once: persistent OSError returns could_not_look after 2 tries", (ans2, calls2["n"]))

    # 3. read_cmd retries transient output once (git ref race)
    cmd_calls = {"n": 0}

    def flaky_git():
        cmd_calls["n"] += 1
        if cmd_calls["n"] == 1:
            return subprocess.CompletedProcess(["git"], 1, "", "error: incorrect old value provided")
        return subprocess.CompletedProcess(["git"], 0, "ok\n", "")

    ans3 = MR.read_cmd(flaky_git, transient_words=("incorrect old value provided",), delay_s=0, label="git fetch")
    check(ans3.ok and ans3.kind == "value" and cmd_calls["n"] == 2,
          "transient-read-error-retries-once: read_cmd recovers from transient ref race", (ans3, cmd_calls["n"]))

    # subprocess.run captures bytes unless the runner requests text mode.
    binary_calls = {"n": 0}

    def flaky_binary_git():
        binary_calls["n"] += 1
        if binary_calls["n"] == 1:
            return subprocess.CompletedProcess(["git"], 1, b"", b"error: incorrect old value provided")
        return subprocess.CompletedProcess(["git"], 0, b"ok\n", b"")

    binary = MR.read_cmd(flaky_binary_git, transient_words=("incorrect old value provided",), delay_s=0)
    check(binary.ok and binary.kind == "value" and binary_calls["n"] == 2,
          "transient-read-error-retries-once: read_cmd recovers from transient byte output", (binary, binary_calls))

    timeout_calls = {"n": 0}

    def slow_command():
        timeout_calls["n"] += 1
        if timeout_calls["n"] == 1:
            raise subprocess.TimeoutExpired(["git"], 1)
        return subprocess.CompletedProcess(["git"], 0, "ok\n", "")

    recovered = MR.read_cmd(slow_command, delay_s=0)
    check(recovered.ok and recovered.kind == "value" and timeout_calls["n"] == 2,
          "transient-read-error-retries-once: read_cmd recovers from command timeout", (recovered, timeout_calls))

    # 4. read_json retries once on transient OSError then succeeds
    jp = os.path.join(TMP, "retry.json")
    Path(jp).write_text(json.dumps({"count": 7}), encoding="utf-8")
    real_open = open
    jcalls = {"n": 0}

    def flaky_open(path, *a, **kw):
        if os.path.abspath(str(path)) == os.path.abspath(jp):
            jcalls["n"] += 1
            if jcalls["n"] == 1:
                raise OSError(errno.ENOMEM, "Cannot allocate memory")
        return real_open(path, *a, **kw)

    with patch("builtins.open", side_effect=flaky_open):
        jans = MR.read_json(jp, delay_s=0)
    check(jans.ok and jans.value == {"count": 7} and jcalls["n"] == 2,
          "transient-read-error-retries-once: read_json retries transient OSError once", (jans, jcalls["n"]))


def t_four_answers_stay_apart():
    import monitor_read as MR
    import probe_result as PR

    # zero -> value(0), NOT empty
    z = MR.read_with_retry(lambda: 0, empty_if_empty_seq=True, delay_s=0)
    check(z.ok and z.kind == "value" and z.value == 0, "four-answers-stay-apart: 0 is value(0), not empty", z)

    # empty list with empty_if_empty_seq -> empty()
    e = MR.read_with_retry(lambda: [], empty_if_empty_seq=True, delay_s=0)
    check(e.ok and e.kind == "empty" and list(e) == [], "four-answers-stay-apart: [] is empty()", e)

    # missing optional JSON -> empty(); missing required JSON -> could_not_look
    missing = os.path.join(TMP, "does_not_exist.json")
    opt = MR.read_json(missing, missing="empty", delay_s=0)
    req = MR.read_json(missing, missing="could_not_look", delay_s=0)
    check(opt.kind == "empty" and opt.ok, "four-answers-stay-apart: optional missing json is empty", opt)
    check(req.kind == "could_not_look" and not req.ok, "four-answers-stay-apart: required missing json is could_not_look", req)

    # corrupt JSON -> failed (NOT could_not_look, NOT empty)
    bad = os.path.join(TMP, "bad.json")
    Path(bad).write_text("{broken json", encoding="utf-8")
    f = MR.read_json(bad, delay_s=0)
    check(f.kind == "failed" and not f.ok, "four-answers-stay-apart: corrupt json is failed, not could_not_look", f)

    # schema mismatch -> failed
    arr = os.path.join(TMP, "arr.json")
    Path(arr).write_text("[1, 2]", encoding="utf-8")
    sm = MR.read_json(arr, expect=dict, delay_s=0)
    check(sm.kind == "failed" and not sm.ok, "four-answers-stay-apart: wrong json type is failed", sm)

    # blind answers still refuse truthiness via probe_result.NotAnswered
    refused = False
    try:
        bool(req)
    except PR.NotAnswered:
        refused = True
    check(refused, "four-answers-stay-apart: blind answer raises NotAnswered on bool()")


def t_alarm_reason_uses_newest_live_state():
    import monitor_read as MR
    import probe_result as PR

    # newest_refusal picks newest by timestamp, never oldest
    refs = [
        {"id": "b_old", "at": 100, "outcome": "refused", "why": "10 kit lines held"},
        {"id": "b_new", "at": 300, "outcome": "refused", "why": "1 line left on held mod"},
        {"id": "b_mid", "at": 200, "outcome": "refused", "why": "5 lines left"},
    ]
    picked = MR.newest_refusal(refs)
    check(picked is not None and picked["id"] == "b_new",
          "alarm-reason-uses-newest-live-state: newest_refusal picks newest timestamp", picked)

    # superseded by newer non-refusal entry -> None
    with_work = refs + [{"id": "b_work", "at": 400, "outcome": "left_open", "why": "installed 9 of 10"}]
    check(MR.newest_refusal(with_work) is None,
          "alarm-reason-uses-newest-live-state: newer non-refusal supersedes old refusal", MR.newest_refusal(with_work))

    tied = [
        {"id": "z", "at": 100, "outcome": "refused", "why": "work was blocked"},
        {"id": "a", "at": 100, "outcome": "left_open", "why": "work moved on"},
    ]
    same_time = MR.newest_refusal(tied)
    check(same_time is None,
          "alarm-reason-uses-newest-live-state: non-refusal clears refusal at the same timestamp", same_time)

    # superseded by after timestamp -> None
    check(MR.newest_refusal(refs, after=350) is None,
          "alarm-reason-uses-newest-live-state: after timestamp supersedes older refusal")

    # build_alarm_reason returns None for done/closed state
    closed = MR.build_alarm_reason("ITEM_DONE", PR.failed("check failed"), state="done")
    check(closed is None, "alarm-reason-uses-newest-live-state: closed item produces no alarm", closed)

    # build_alarm_reason keeps could_not_look, failed, zero, and empty distinct
    r_cnl = MR.build_alarm_reason("ITEM_X", PR.could_not_look("ENOMEM"), state="open")
    r_fail = MR.build_alarm_reason("ITEM_X", PR.failed("bad json"), state="open")
    r_zero = MR.build_alarm_reason("ITEM_X", PR.value(0), state="open")
    r_empty = MR.build_alarm_reason("ITEM_X", PR.empty(), state="open")
    check(r_cnl["kind"] == "could_not_look" and "COULD NOT LOOK" in r_cnl["reason"],
          "alarm-reason-uses-newest-live-state: could_not_look reason", r_cnl)
    check(r_fail["kind"] == "failed" and "FAILED" in r_fail["reason"],
          "alarm-reason-uses-newest-live-state: failed reason", r_fail)
    check(r_zero["kind"] == "value" and "0" in r_zero["reason"] and r_zero["kind"] != r_empty["kind"],
          "alarm-reason-uses-newest-live-state: zero vs empty kept apart", (r_zero, r_empty))


def t_record_entry_old_bundle_refusal_does_not_override_newer_work():
    """Acceptance case 1 (record.md L265): 'An alarm recites an old refusal after the work moved on'."""
    import list_dispatch as LD
    import work_bundle as WB

    iid = "KIT_ART_INSTALL_FISHED_FROM_THE_WORKERS"
    # Case 1a: older bundle refused (at=100), newer bundle moved work forward (at=200, outcome="open")
    bundles_moved = {
        "b_old": {"id": "b_old", "at": 100, "state": "ended", "members": [iid], "units": [],
                  "outcomes": {iid: {"outcome": "refused", "why": "every one of the 10 kit lines is content of a held mod"}}},
        "b_new": {"id": "b_new", "at": 200, "state": "ended", "members": [iid], "units": [],
                  "outcomes": {iid: {"outcome": "open", "why": "9 of 10 installed"}}},
    }
    ov1 = WB.overlay({}, [iid], bundles_moved, live=lambda u: False)
    check("bundle_refused" not in (ov1.get(iid) or {}),
          "record-entry-old-bundle-refusal-does-not-override-newer-work: newer non-refusal bundle clears old refusal",
          ov1.get(iid))

    # Case 1b: two refusals in reverse insertion order (b_new first, b_old second) -> must keep b_new, never b_old
    bundles_two_refs = {
        "b_new": {"id": "b_new", "at": 200, "state": "ended", "members": [iid], "units": [],
                  "outcomes": {iid: {"outcome": "refused", "why": "only 1 line left on held mod"}}},
        "b_old": {"id": "b_old", "at": 100, "state": "ended", "members": [iid], "units": [],
                  "outcomes": {iid: {"outcome": "refused", "why": "every one of the 10 kit lines is content of a held mod"}}},
    }
    ov2 = WB.overlay({}, [iid], bundles_two_refs, live=lambda u: False)
    br2 = (ov2.get(iid) or {}).get("bundle_refused") or {}
    check(br2.get("id") == "b_new" and "only 1 line left" in str(br2.get("why")),
          "record-entry-old-bundle-refusal-does-not-override-newer-work: newest refusal wins regardless of dict order",
          br2)

    # Case 1c: park_gate ignores an old bundle_refused when a newer Work run ran after the refusal
    it = {"state": "open", "effect": "cmd:check", "verdict": "fails", "events": 5}
    att = [{"unit": "u_old", "at": 100, "kind": "work", "next": "keep going"},
           {"unit": "u_new", "at": 300, "kind": "work", "next": "keep going"}]
    run = {"live": [], "ended": ["u_old", "u_new"],
           "bundle_refused": {"id": "b_old", "at": 100, "why": "every one of the 10 kit lines is content of a held mod",
                              "classified": False}}
    refusal, _, _, _ = LD.park_gate({"max_runs_per_item": 5}, iid, it, {}, att, run, att, 400,
                                    bound=False, shape=False, judge=False, offer=False, take=False, solo=False,
                                    close_fix=None)
    check(refusal is None or "10 kit lines" not in str(refusal.get("why", "")),
          "record-entry-old-bundle-refusal-does-not-override-newer-work: park_gate drops refusal older than newer work",
          refusal)


def t_record_entry_wake_rechecks_landed_clone_live():
    """Acceptance case 2 (record.md L327): 'A wake line calls landed commits unlanded'."""
    import seat_restart as SR

    sub = os.path.join(TMP, "wake_git")
    os.makedirs(sub, exist_ok=True)
    _, landed, _ = _make_landed_and_unlanded_clones(sub)

    rec = {"aborted": False, "clones": {str(landed): ["14 commit(s) on no remote"]}}
    rows = list(SR._wake_clone_rows(rec))
    check(rows == [],
          "record-entry-wake-rechecks-landed-clone-live: landed detached clone is not reported as unlanded", rows)


def t_record_entry_passing_read_error_recovers_on_retry():
    """Real record entry (record.md L184): 'One passing read error rings an outage'."""
    import deadman_check as DC
    import ops_clocks as OC
    import role_launch as RL
    import run_peek as RP

    # 1. role_launch.chain_sweep: one ENOMEM then clean empty list -> no sweep_blind, no alarm
    calls = {"n": 0}

    def flaky_concepts():
        calls["n"] += 1
        if calls["n"] == 1:
            raise OSError(errno.ENOMEM, "Cannot allocate memory")
        return []

    rs, acts = {}, []
    RL.chain_sweep("Designer", rs, {"chain_stages": True}, 1000, lambda **k: acts.append(k), flaky_concepts)
    check(not rs.get("sweep_blind") and not rs.get("sweep_blind_n") and not acts and calls["n"] == 2,
          "record-entry-passing-read-error-recovers-on-retry: chain_sweep recovers on single retry", (rs, acts, calls))

    # 2. deadman_check.stamps: one ENOMEM then a readable ops_watch stamp.
    dm_dir = Path(TMP, "deadman")
    dm_dir.mkdir()
    (dm_dir / "state.json").write_text("{}", encoding="utf-8")
    dp = dm_dir / "status.json"
    dp.write_text(json.dumps({"t": 1796000000}), encoding="utf-8")
    real_open = open
    dcalls = {"n": 0}

    def flaky_dm_open(path, *a, **kw):
        if os.path.abspath(str(path)) == os.path.abspath(dp):
            dcalls["n"] += 1
            if dcalls["n"] == 1:
                raise OSError(errno.ENOMEM, "Cannot allocate memory")
        return real_open(path, *a, **kw)

    with patch.object(DC, "ops_dir", return_value=dm_dir), patch.object(DC, "dispatcher_dir", return_value=dm_dir):
        with patch("builtins.open", side_effect=flaky_dm_open):
            stamps = DC.stamps(mode="live")
    check(stamps.get("ops_watch") == 1796000000 and dcalls["n"] == 2,
          "record-entry-passing-read-error-recovers-on-retry: deadman_check.stamps recovers on retry", (stamps, dcalls))

    # 3. run_peek.check_ids: one ENOMEM on test_table.json then valid JSON -> succeeds
    rp_clone = os.path.join(TMP, "rp_clone")
    tt = os.path.join(rp_clone, "design", "concepts", "ModX", "version", "test_table.json")
    os.makedirs(os.path.dirname(tt), exist_ok=True)
    Path(tt).write_text(json.dumps({"tests": {"sc_a": {}}}), encoding="utf-8")
    rcalls = {"n": 0}

    def flaky_rp_open(path, *a, **kw):
        if os.path.abspath(str(path)) == os.path.abspath(tt):
            rcalls["n"] += 1
            if rcalls["n"] == 1:
                raise OSError(errno.ENOMEM, "Cannot allocate memory")
        return real_open(path, *a, **kw)

    with patch("builtins.open", side_effect=flaky_rp_open):
        ids = RP.check_ids(rp_clone, "ModX", repo=os.path.join(TMP, "norepo"))
    check(ids == {"sc_a"} and rcalls["n"] == 2,
          "record-entry-passing-read-error-recovers-on-retry: run_peek.check_ids recovers on retry", (ids, rcalls))

    # 4. ops_clocks.installed_units: one ENOMEM on unit file read then valid text -> succeeds
    udir = Path(TMP) / "systemd_units"
    udir.mkdir(exist_ok=True)
    uf = udir / "rm-test.service"
    uf.write_text("[Service]\nExecStart=/bin/true\n", encoding="utf-8")
    ucalls = {"n": 0}

    def flaky_oc_open(path, *a, **kw):
        if os.path.abspath(str(path)) == os.path.abspath(str(uf)):
            ucalls["n"] += 1
            if ucalls["n"] == 1:
                raise OSError(errno.ENOMEM, "Cannot allocate memory")
        return real_open(path, *a, **kw)

    with patch("builtins.open", side_effect=flaky_oc_open):
        got = OC.installed_units(udir)
    check(isinstance(got, dict) and isinstance(got.get("rm-test.service"), str) and ucalls["n"] == 2,
          "record-entry-passing-read-error-recovers-on-retry: ops_clocks.installed_units recovers on retry",
          (got, ucalls))


def t_record_entry_done_ticket_and_unread_verdict_never_ring_false_failure():
    """Real record entries (record.md L380 & L455): done ticket never rings; could_not_look verdict never says 'still fails'."""
    import list_dispatch as LD

    # 1. _need keeps could_not_look and failed distinct from "still fails"
    n_cnl = LD._need("ITEM_A", {"effect": "cmd:check", "verdict": "could_not_look", "out": "ENOMEM"}, "why", "act")
    n_fail = LD._need("ITEM_B", {"effect": "cmd:check", "verdict": "failed", "out": "syntax error"}, "why", "act")
    check("still fails" not in n_cnl["outcome"] and "could not look" in n_cnl["outcome"].lower(),
          "record-entry-done-ticket-and-unread-verdict-never-ring-false-failure: could_not_look not told as still fails",
          n_cnl["outcome"])
    check("still fails" not in n_fail["outcome"] and "failed" in n_fail["outcome"].lower(),
          "record-entry-done-ticket-and-unread-verdict-never-ring-false-failure: failed not told as still fails",
          n_fail["outcome"])

    # 2. execute() skips ringing NEEDS CONDUCTOR when live state is already done (record.md L380)
    rung = []
    rows = [{"item": "LIVE_RESTORE_RM_POOL_ROOM", "decision": "stopped", "why": "no program can close it",
             "need": LD._need("LIVE_RESTORE_RM_POOL_ROOM", {}, "w", "act"), "told_fp": [0, 1]}]
    facts = {"items": {"LIVE_RESTORE_RM_POOL_ROOM": {"state": "open"}}}
    st = {"items": {}}
    LD.execute({}, st, rows, [], facts, 1000,
               fx={"need": lambda txt, now, **kw: rung.append(txt),
                   "live_state": lambda iid: "done"})
    check(rung == [] and rows[0]["decision"] == "closed",
          "record-entry-done-ticket-and-unread-verdict-never-ring-false-failure: done ticket never rings",
          (rung, rows[0]))


def t_record_entry_cut_selftest_temp_folder_uses_selftest_prefix():
    """Real record entry (record.md L447): cut selftest temp folder uses selftest_ prefix recognized by scratch_reap."""
    import scratch_reap as SR

    src = Path(HERE, "selftest_gemini_scan_census.py").read_text(encoding="utf-8")
    prefixes = re.findall(r'tmpdir\("([^"]+)"\)', src)
    check(bool(prefixes) and all(p.startswith("selftest_") for p in prefixes),
          "record-entry-cut-selftest-temp-folder-uses-selftest-prefix: all tmpdir prefixes start with selftest_",
          prefixes)
    check(all(SR.runner_named(Path(p + "abcdefgh")) for p in prefixes),
          "record-entry-cut-selftest-temp-folder-uses-selftest-prefix: scratch_reap.runner_named recognizes each prefix",
          prefixes)


def t_correct_cases_stay_green():
    """Real problems still ring / stop / report cleanly."""
    import list_dispatch as LD
    import role_launch as RL
    import seat_restart as SR
    import work_bundle as WB

    # 1. Real unlanded clone STILL appears in _wake_clone_rows
    sub = os.path.join(TMP, "wake_git_stay")
    os.makedirs(sub, exist_ok=True)
    _, _, unlanded = _make_landed_and_unlanded_clones(sub)
    rec = {"aborted": False, "clones": {str(unlanded): ["1 commit(s) on no remote"]}}
    rows = list(SR._wake_clone_rows(rec))
    check(len(rows) == 1 and str(unlanded) in rows[0] and "commit(s) on no remote" in rows[0],
          "correct-cases-stay-green: real unlanded clone still reported at wake", rows)

    # 2. Current (newest) bundle refusal STILL stops in park_gate
    iid = "ITEM_ACTIVE_REFUSAL"
    bundles = {"b1": {"id": "b1", "at": 200, "state": "ended", "members": [iid], "units": [],
                      "outcomes": {iid: {"outcome": "refused", "why": "current refusal reason"}}}}
    ov = WB.overlay({}, [iid], bundles, live=lambda u: False)
    it = {"state": "open", "effect": "cmd:check", "verdict": "fails", "events": 2}
    att = [{"unit": "u1", "at": 150, "kind": "work", "next": "x"}]
    run = dict(ov[iid], ended=["u1"])
    refusal, _, _, _ = LD.park_gate({"max_runs_per_item": 5}, iid, it, {}, att, run, att, 300,
                                    bound=False, shape=False, judge=False, offer=False, take=False, solo=False,
                                    close_fix=None)
    check(refusal is not None and refusal["decision"] == "stopped" and "current refusal reason" in refusal["why"],
          "correct-cases-stay-green: current bundle refusal still stops", refusal)

    # 3. Failing check STILL reports "still fails"
    n = LD._need("ITEM_F", {"effect": "cmd:check", "verdict": "fails", "out": "FAIL 1"}, "w", "act")
    check("still fails" in n["outcome"], "correct-cases-stay-green: failing check still says still fails", n)

    # 4. Persistent ENOMEM across two ticks STILL alarms in chain_sweep
    rs, acts = {}, []
    RL.chain_sweep("Designer", rs, {"chain_stages": True}, 100, lambda **k: acts.append(k),
                   lambda: (_ for _ in ()).throw(OSError(errno.ENOMEM, "Cannot allocate memory")))
    RL.chain_sweep("Designer", rs, {"chain_stages": True}, 200, lambda **k: acts.append(k),
                   lambda: (_ for _ in ()).throw(OSError(errno.ENOMEM, "Cannot allocate memory")))
    check(len(acts) == 1 and acts[0]["kind"] == "role:Designer:chain_sweep",
          "correct-cases-stay-green: persistent ENOMEM still alarms on second blind tick", acts)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if "--acceptance" in argv:
        tests = (
            t_record_entry_old_bundle_refusal_does_not_override_newer_work,
            t_record_entry_wake_rechecks_landed_clone_live,
        )
    else:
        tests = (
            t_transient_read_error_retries_once,
            t_four_answers_stay_apart,
            t_alarm_reason_uses_newest_live_state,
            t_record_entry_old_bundle_refusal_does_not_override_newer_work,
            t_record_entry_wake_rechecks_landed_clone_live,
            t_record_entry_passing_read_error_recovers_on_retry,
            t_record_entry_done_ticket_and_unread_verdict_never_ring_false_failure,
            t_record_entry_cut_selftest_temp_folder_uses_selftest_prefix,
            t_correct_cases_stay_green,
        )
    for fn in tests:
        print("== %s" % fn.__name__)
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            check(False, "%s raised %s: %s" % (fn.__name__, type(e).__name__, e))
    print("RESULT: %s (%d failed)" % ("PASS" if not FAILS else "FAIL", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
