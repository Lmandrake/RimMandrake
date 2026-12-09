#!/usr/bin/env python3
"""selftest_restamp_parked_certs.py: the promises of
design/specs/2026-12-08-restamp-parked-mod-certificates/boundary.md, one test per promise, each named as the promise
is. Item RIMMANDRAKE_RESTAMP_PARKED_MOD_CERTIFICATES_AFTER_PIPELINE_EDITS. No game, no tokens, no network."""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))

for _k in ("RM_MODLEDGER_WRITER", "RM_MODLEDGER_TOKEN"):
    os.environ.pop(_k, None)

import control as C                 # noqa: E402
import judge_certificate as JC      # noqa: E402
import maturation_dispatch as MD    # noqa: E402
import scratch_clone as SC          # noqa: E402

CLOCK = 1796770000.0
MOD = "Graffiti"


def _make_env():
    d = tempfile.mkdtemp(prefix="restamp_parked_")
    db = C.init(os.path.join(d, "control.db"), seed_settings=True)
    hf = os.path.join(d, "mod_owner_hold.json")
    with open(hf, "w", encoding="utf-8") as fh:
        json.dump({"holds": []}, fh)
    sd = os.path.join(d, "dispatch")
    os.makedirs(sd, exist_ok=True)
    saved = {k: os.environ.get(k) for k in ("RM_CONTROL_DB", "RM_CONTROL_SNAPSHOT", "RM_OWNER_HOLD_FILE",
                                            "RM_MATURATION_DISPATCH_DIR", "RM_DISPATCHER_STATE",
                                            "RM_PIPELINE_PAUSE_FILE")}
    os.environ["RM_CONTROL_DB"] = db
    os.environ.pop("RM_CONTROL_SNAPSHOT", None)
    os.environ.pop("RM_PIPELINE_PAUSE_FILE", None)
    os.environ["RM_OWNER_HOLD_FILE"] = hf
    os.environ["RM_MATURATION_DISPATCH_DIR"] = sd
    os.environ["RM_DISPATCHER_STATE"] = os.path.join(d, "dispatcher")
    return d, db, saved


def _restore_env(d, saved):
    for k, v in saved.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v
    shutil.rmtree(d, ignore_errors=True)


def _stale_rows(mod, tests, build="b1"):
    return [{"bar": "bar_" + t.lower(), "test": t, "clause": "ran_on_this_build", "status": "REFUSED",
             "observed": "the recorded run was on build old",
             "would_pass": "runs_today.build == %s-%s" % (t, build),
             "smallest_fix": "python3 src/RimMandrake/rimflow/maturation.py certificate %s --run" % mod}
            for t in tests]


def _red_seen_rows(mod, tests, blob="blob_now", proof_at="2026-12-06T05:05:00Z"):
    return [{"bar": "bar_" + t.lower(), "test": t, "clause": "red_seen", "status": "REFUSED",
             "observed": "%s: a deciding test nobody has seen fail (its red proof was of another version)" % t,
             "would_pass": "a planted fault recorded turning %s red" % t,
             "smallest_fix": "python3 src/RimMandrake/rimflow/maturation.py red-seen %s %s --patch <fault.patch>" % (mod, t),
             "proof_at": proof_at, "test_blob": blob}
            for t in tests]


def _base_cfg(advancing):
    return dict(MD.load_cfg(), advancing=list(advancing), enabled=True, max_live=0, launch_tries=3,
                stage_ceiling_tokens=15_000_000, cap_tokens=3_750_000, settle_s=180,
                blind_enabled=True, ingame_enabled=True, build_provider="claude", steward_provider="claude")


def _base_fx(facts_fn, calls, other):
    return {
        "autonomy": False,
        "convergence": lambda root, rd: rd.update(convergence={}) or rd,
        "facts": facts_fn,
        "account": lambda: (True, "ok"),
        "releases": lambda: [],
        "known": lambda: set(),
        "clone": lambda: (0, 0),
        "clone_head": lambda: "abcdef1234567890",
        "pins": lambda: {},
        "build_provider": "claude",
        "steward_provider": "claude",
        "pipe_off_end": lambda now: ([], None),
        "cert_rerun": lambda mod, key: (calls.append((mod, key)) or 0, "STARTED rm-cert-rerun-%d" % len(calls),
                                        "rm-cert-rerun-%d" % len(calls)),
        "file": lambda *a, **k: (other.append(("file", a)) or True, "filed"),
        "launch": lambda *a, **k: (other.append(("launch", a)) or 0, "DETACHED x", "x"),
        "launch_brief": lambda *a, **k: (other.append(("brief", a)) or 0, "DETACHED y", "y"),
        "repair_launch": lambda *a, **k: (other.append(("repair", a)) or True, "repaired", None),
        "page_trigger": lambda: None,
    }


def _write_red_seen_repo(root, mod, test_id, target_rel, target_content, patch_text, test_script=None):
    target_abs = os.path.join(root, target_rel)
    os.makedirs(os.path.dirname(target_abs), exist_ok=True)
    with open(target_abs, "w", encoding="utf-8") as fh:
        fh.write(target_content)
    t_rel = "src/RimMandrake/%s/selftest_%s.py" % (mod, test_id.lower())
    t_abs = os.path.join(root, t_rel)
    os.makedirs(os.path.dirname(t_abs), exist_ok=True)
    with open(t_abs, "w", encoding="utf-8") as fh:
        fh.write(test_script or (
            "import sys\n"
            "txt = open(%r, encoding='utf-8').read()\n"
            "sys.exit(0 if 'GOOD_VALUE' in txt else 1)\n" % target_rel
        ))
    ev_dir = os.path.join(root, "design", "concepts", mod, "version", "evidence")
    os.makedirs(ev_dir, exist_ok=True)
    cmd = "%s %s" % (sys.executable, t_rel)
    t_entry = {"id": test_id, "kind": "offline", "stage": "4-5", "file": t_rel,
               "reads": [target_rel, t_rel], "command": cmd,
               "runs_today": {"ran": True, "rc": 0, "result": "PASS", "last": "PASS",
                              "at": "2026-12-08T00:00:00Z", "command": cmd}}
    t_entry["runs_today"]["build"] = JC.test_build(root, t_entry)
    table = {"tests": {test_id: t_entry},
             "bars": [{"id": "b1", "proves_at": "4-5", "offline_decides": [test_id], "decides": [test_id]}]}
    with open(os.path.join(root, "design", "concepts", mod, "version", "test_table.json"), "w", encoding="utf-8") as fh:
        json.dump(table, fh, indent=1)
    with open(os.path.join(ev_dir, "red_seen.json"), "w", encoding="utf-8") as fh:
        json.dump({test_id: {"rc": 1, "at": "2026-12-06T05:05:00Z", "file": t_rel, "test_blob": "old_blob_hash",
                             "command": cmd, "patch": patch_text, "patch_files": [target_rel],
                             "patch_sha": "deadbeef12345678"}}, fh, indent=1)
    with open(os.path.join(ev_dir, "red_seen_grandfather.json"), "w", encoding="utf-8") as fh:
        json.dump({}, fh)
    return t_rel, cmd


def _make_slim_git_repo(root):
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "config", "core.sparseCheckout", "true"], cwd=root, check=True)
    info = os.path.join(root, ".git", "info")
    os.makedirs(info, exist_ok=True)
    with open(os.path.join(info, "sparse-checkout"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(SC.SLIM_PATTERNS) + "\n")


def t_off_mod_stale_certificate_reruns_once_per_build():
    d, db, saved = _make_env()
    try:
        C.switch("mod:" + MOD, True, "Game content work is paused", p=db)
        cfg = _base_cfg([MOD])
        calls, other = [], []
        stale = _stale_rows(MOD, ["T_STALE_A", "T_STALE_B"], build="b1")
        state = {"result": None}

        def facts_fn():
            return {MOD: {"mod": MOD, "stage": "passed", "owed": None, "live_units": [], "stage_runs": {},
                          "run_tokens": {}, "certificate": {"ok": False, "rows": stale},
                          "cert_rerun_result": state["result"], "cert_rerun_landed": None}}

        fx = _base_fx(facts_fn, calls, other)
        rd1 = MD.tick(d, cfg, True, fx=fx, now=CLOCK, page=False)
        first_ok = (len(calls) == 1 and calls[0][0] == MOD and [x["mod"] for x in rd1["launched"]] == [MOD]
                    and rd1["mods"][MOD]["decision"] == "launched" and not other)
        # Second tick while still running on the same build key: zero launches
        rd2 = MD.tick(d, cfg, True, fx=fx, now=CLOCK + 60, page=False)
        second_running_ok = (len(calls) == 1 and rd2["launched"] == [] and not other)
        # Third tick after rerun finished on the same build key without clearing it: zero launches, no form repair
        state["result"] = {"unit": "rm-cert-rerun-1", "key": calls[0][1] if calls else "k",
                           "key_after": calls[0][1] if calls else "k", "ok": False, "published": None,
                           "error": "did not clear", "end": CLOCK + 300}
        rd3 = MD.tick(d, cfg, True, fx=fx, now=CLOCK + 400, page=False)
        st_disk = MD.read_state(os.path.join(MD.sdir(), "state.json"))
        repairs = ((st_disk.get("mods") or {}).get(MOD) or {}).get("form_repairs") or []
        third_ended_ok = (len(calls) == 1 and rd3["launched"] == [] and not other and not repairs
                          and rd3["mods"][MOD]["decision"] == "owner_hold")
        # Fourth tick on a fresh build while a pause of everything is active: withheld by the pause gate
        stale_b2 = _stale_rows(MOD, ["T_STALE_A", "T_STALE_B"], build="b2")
        with open(os.path.join(MD.sdir(), "pause.json"), "w", encoding="utf-8") as fh:
            json.dump({"all": {"why": "pause everything", "at": CLOCK, "until": None}, "mods": {}, "history": []}, fh)
        fx_all = _base_fx(lambda: {MOD: {"mod": MOD, "stage": "passed", "owed": None, "live_units": [],
                                         "stage_runs": {}, "run_tokens": {},
                                         "certificate": {"ok": False, "rows": stale_b2},
                                         "cert_rerun_result": state["result"], "cert_rerun_landed": None}}, calls, other)
        rd4 = MD.tick(d, cfg, True, fx=fx_all, now=CLOCK + 500, page=False)
        pause_all_ok = (len(calls) == 1 and rd4["launched"] == [] and not other
                        and rd4["mods"][MOD]["decision"] == "pipeline_paused")
        return first_ok and second_running_ok and third_ended_ok and pause_all_ok, {
            "calls": calls, "other": other, "repairs": repairs,
            "d1": rd1["mods"][MOD].get("decision"), "d2": rd2["mods"][MOD].get("decision"),
            "d3": rd3["mods"][MOD].get("decision"), "d4": rd4["mods"][MOD].get("decision"),
            "l1": rd1["launched"], "l2": rd2["launched"], "l3": rd3["launched"], "l4": rd4["launched"],
        }
    finally:
        _restore_env(d, saved)


def t_red_seen_stored_patch_replays_when_applicable():
    d, db, saved = _make_env()
    try:
        good_patch = "--- a/src/RimMandrake/Graffiti/Source/Sample.cs\n+++ b/src/RimMandrake/Graffiti/Source/Sample.cs\n@@ -1,2 +1,2 @@\n-GOOD_VALUE\n+BAD_VALUE\n tail\n"
        bad_patch = "--- a/src/RimMandrake/Graffiti/Source/Sample.cs\n+++ b/src/RimMandrake/Graffiti/Source/Sample.cs\n@@ -1,2 +1,2 @@\n-NONEXISTENT_LINE\n+BAD_VALUE\n tail\n"

        # Case 1: OFF mod with applicable stored patch -> exactly one replay, second tick gets none
        r1_dir = os.path.join(d, "repo_good")
        _write_red_seen_repo(r1_dir, MOD, "T_SETTINGS_SCREENS", "src/RimMandrake/Graffiti/Source/Sample.cs",
                             "GOOD_VALUE\ntail\n", good_patch)
        C.switch("mod:" + MOD, True, "Game content work is paused", p=db)
        cfg = _base_cfg([MOD])
        calls, other = [], []
        cv_good = JC.certify(r1_dir, MOD)

        def facts_good():
            return {MOD: {"mod": MOD, "stage": "blind_challenge", "owed": None, "live_units": [], "stage_runs": {},
                          "run_tokens": {}, "certificate": cv_good, "cert_rerun_result": None, "cert_rerun_landed": None}}

        fx = _base_fx(facts_good, calls, other)
        rd1 = MD.tick(r1_dir, cfg, True, fx=fx, now=CLOCK, page=False)
        rd2 = MD.tick(r1_dir, cfg, True, fx=fx, now=CLOCK + 60, page=False)
        off_good_ok = (len(calls) == 1 and [x["mod"] for x in rd1["launched"]] == [MOD]
                       and rd2["launched"] == [] and not other)

        # Case 2: OFF mod with non-applicable stored patch -> zero launches
        r2_dir = os.path.join(d, "repo_bad")
        _write_red_seen_repo(r2_dir, MOD, "T_SETTINGS_SCREENS", "src/RimMandrake/Graffiti/Source/Sample.cs",
                             "GOOD_VALUE\ntail\n", bad_patch)
        shutil.rmtree(MD.sdir(), ignore_errors=True)
        os.makedirs(MD.sdir(), exist_ok=True)
        calls_bad, other_bad = [], []
        cv_bad = JC.certify(r2_dir, MOD)

        def facts_bad():
            return {MOD: {"mod": MOD, "stage": "blind_challenge", "owed": None, "live_units": [], "stage_runs": {},
                          "run_tokens": {}, "certificate": cv_bad, "cert_rerun_result": None, "cert_rerun_landed": None}}

        rd_bad = MD.tick(r2_dir, cfg, True, fx=_base_fx(facts_bad, calls_bad, other_bad), now=CLOCK, page=False)
        off_bad_ok = (len(calls_bad) == 0 and rd_bad["launched"] == [] and not other_bad
                      and rd_bad["mods"][MOD]["decision"] == "owner_hold")

        # Case 3: Active (non-OFF) mod with applicable stored patch -> zero-token replay BEFORE token-spending builder
        C.switch("mod:" + MOD, False, "back on", p=db)
        shutil.rmtree(MD.sdir(), ignore_errors=True)
        os.makedirs(MD.sdir(), exist_ok=True)
        calls_act, other_act = [], []

        def facts_act():
            return {MOD: {"mod": MOD, "stage": "offline_build", "owed": "certificate", "live_units": [],
                          "stage_runs": {}, "run_tokens": {}, "certificate": cv_good,
                          "cert_rerun_result": None, "cert_rerun_landed": None}}

        rd_act = MD.tick(r1_dir, dict(cfg, max_live=2), True, fx=_base_fx(facts_act, calls_act, other_act),
                         now=CLOCK, page=False)
        active_ok = (len(calls_act) == 1 and [x["mod"] for x in rd_act["launched"]] == [MOD] and not other_act
                     and (rd_act["mods"][MOD].get("launch") or {}).get("cap_tokens") == 0)

        return off_good_ok and off_bad_ok and active_ok, {
            "off_good": (calls, rd1["launched"], rd2["launched"], other),
            "off_bad": (calls_bad, rd_bad["launched"], rd_bad["mods"][MOD].get("decision")),
            "active": (calls_act, rd_act["launched"], other_act, rd_act["mods"][MOD].get("cert_rerun_key")),
        }
    finally:
        _restore_env(d, saved)


def t_owner_hold_and_broad_stops_still_block_rerun():
    d, db, saved = _make_env()
    try:
        stale = _stale_rows(MOD, ["T_STALE_A"])
        cfg = _base_cfg([MOD])

        def run_tick(adv=None):
            shutil.rmtree(MD.sdir(), ignore_errors=True)
            os.makedirs(MD.sdir(), exist_ok=True)
            calls, other = [], []
            use_cfg = _base_cfg(adv if adv is not None else [MOD])

            def ffn():
                return {MOD: {"mod": MOD, "stage": "offline_build", "owed": "certificate", "live_units": [],
                              "stage_runs": {}, "run_tokens": {}, "certificate": {"ok": False, "rows": stale},
                              "cert_rerun_result": None, "cert_rerun_landed": None}}

            rd = MD.tick(d, use_cfg, True, fx=_base_fx(ffn, calls, other), now=CLOCK, page=False)
            return calls, rd

        # 1. Owner hold (HELD BY OWNER): tick launches nothing, control.admit refuses cert_rerun
        C.hold_owner(MOD, "stop this mod", date="2026-12-08", p=db)
        calls_owner, rd_owner = run_tick()
        adm_owner = C.admit({"family": "cert_rerun", "unit": "rm-cert-rerun-owner-1", "mod": MOD}, p=db)
        C.lift_owner(MOD, said="lifted for test", p=db)

        # 2. Control OFF on mod alone: control.admit ADMITS cert_rerun
        C.switch("mod:" + MOD, True, "parked", p=db)
        adm_off = C.admit({"family": "cert_rerun", "unit": "rm-cert-rerun-off-1", "mod": MOD}, p=db)

        # 3. pipe off all: tick launches nothing, control.admit refuses cert_rerun
        C.switch("all", True, "stop everything", p=db)
        calls_all, rd_all = run_tick()
        adm_all = C.admit({"family": "cert_rerun", "unit": "rm-cert-rerun-all-1", "mod": MOD}, p=db)
        C.switch("all", False, "back on", p=db)

        # 4. pipe off family:cert_rerun: control.admit refuses cert_rerun
        C.switch("family:cert_rerun", True, "stop reruns", p=db)
        adm_fam = C.admit({"family": "cert_rerun", "unit": "rm-cert-rerun-fam-1", "mod": MOD}, p=db)
        C.switch("family:cert_rerun", False, "back on", p=db)

        # 5. Non-advancing mod under OFF: tick launches nothing
        calls_nonadv, rd_nonadv = run_tick(adv=["DirectSun"])

        ok_all = (
            not calls_owner and rd_owner["mods"][MOD]["decision"] == "owner_hold" and not adm_owner["ok"]
            and adm_off["ok"]
            and not calls_all and not adm_all["ok"]
            and not adm_fam["ok"]
            and not calls_nonadv
        )
        return ok_all, {
            "owner": (calls_owner, rd_owner["mods"][MOD].get("decision"), adm_owner),
            "off_admit": adm_off,
            "all": (calls_all, rd_all["mods"][MOD].get("decision"), adm_all),
            "fam_admit": adm_fam,
            "nonadv": (calls_nonadv, rd_nonadv["mods"].get(MOD, {}).get("decision")),
        }
    finally:
        _restore_env(d, saved)


def t_replay_red_seen_reproves_and_worker_publishes_evidence():
    d, db, saved = _make_env()
    try:
        repo = os.path.join(d, "repo")
        good_patch = "--- a/src/RimMandrake/Graffiti/Source/Sample.cs\n+++ b/src/RimMandrake/Graffiti/Source/Sample.cs\n@@ -1,2 +1,2 @@\n-GOOD_VALUE\n+BAD_VALUE\n tail\n"
        _write_red_seen_repo(repo, MOD, "T_SETTINGS_SCREENS", "src/RimMandrake/Graffiti/Source/Sample.cs",
                             "GOOD_VALUE\ntail\n", good_patch)
        # Before replay: certify refuses on red_seen, replayable_red_seen finds it
        before = JC.certify(repo, MOD)
        can_replay = JC.replayable_red_seen(repo, MOD, before)
        # Replay updates red_seen.json and restores Sample.cs
        rp = JC.replay_red_seen(repo, MOD)
        after = JC.certify(repo, MOD)
        sample_after = open(os.path.join(repo, "src/RimMandrake/Graffiti/Source/Sample.cs"), encoding="utf-8").read()
        replay_ok = (not before["ok"] and can_replay == ["T_SETTINGS_SCREENS"]
                     and rp.get("replayed") == ["T_SETTINGS_SCREENS"] and not rp.get("failed")
                     and after["ok"] and sample_after == "GOOD_VALUE\ntail\n")

        # Worker invokes red-seen --replay when certificate has red_seen refusals and publishes red_seen.json by path
        ran = []
        rel_table = "design/concepts/%s/version/test_table.json" % MOD
        rel_red = "design/concepts/%s/version/evidence/red_seen.json" % MOD
        cv_refused = {"ok": False, "rows": _red_seen_rows(MOD, ["T_SETTINGS_SCREENS"]), "run": {"ran": 0, "skipped": 1}}
        cv_passed = {"ok": True, "rows": []}

        def fake_runner(argv, **kw):
            ran.append(list(argv))
            if "certificate" in argv:
                return subprocess.CompletedProcess(argv, 0, json.dumps(cv_refused), "")
            if "red-seen" in argv and "--replay" in argv:
                return subprocess.CompletedProcess(argv, 0, json.dumps({"replayed": ["T_SETTINGS_SCREENS"],
                                                                        "failed": {}, "skipped": {},
                                                                        "certificate": cv_passed}), "")
            if argv[:2] == ["git", "status"]:
                return subprocess.CompletedProcess(argv, 0, " M %s\n" % rel_red, "")
            if argv and argv[0] == "./publish":
                return subprocess.CompletedProcess(argv, 0, "PUBLISHED 9876fedc\n", "")
            return subprocess.CompletedProcess(argv, 0, "", "")

        res = MD.cert_rerun_worker(MOD, "rs-abc123", "rm-cert-rerun-rs-1", runner=fake_runner,
                                   take=lambda name: (repo, "made"), now=lambda: CLOCK)
        replay_calls = [a for a in ran if "red-seen" in a and "--replay" in a]
        pub_calls = [a for a in ran if a and a[0] == "./publish"]
        worker_ok = (bool(replay_calls) and bool(pub_calls) and rel_red in pub_calls[0]
                     and "-A" not in pub_calls[0] and res.get("published") == "9876fedc"
                     and res.get("ok") is True and res.get("key_after") is None)
        return replay_ok and worker_ok, {"before_ok": before["ok"], "can_replay": can_replay, "rp": rp,
                                         "after_ok": after["ok"], "ran": ran, "res": res}
    finally:
        _restore_env(d, saved)


def t_rerun_refuses_slim_clone_when_deciders_read_media():
    d, db, saved = _make_env()
    try:
        # Slim clone with a media-reading decider -> BOTH run_offline and cert_rerun_worker refuse without stamping FAIL
        slim = os.path.join(d, "slim")
        os.makedirs(slim)
        _make_slim_git_repo(slim)
        t_rel = "src/RimMandrake/WreckedMachines/selftest_art.py"
        os.makedirs(os.path.join(slim, os.path.dirname(t_rel)), exist_ok=True)
        with open(os.path.join(slim, t_rel), "w", encoding="utf-8") as fh:
            fh.write("import os\nassert os.path.isfile('src/RimMandrake/WreckedMachines/Textures/a.png')\n")
        t_dir = os.path.join(slim, "design", "concepts", "WreckedMachines", "version")
        os.makedirs(t_dir, exist_ok=True)
        cmd = "%s %s" % (sys.executable, t_rel)
        table = {"tests": {"T_ART": {"id": "T_ART", "kind": "offline", "stage": "4-5", "file": t_rel,
                                     "reads": ["src/RimMandrake/WreckedMachines/Textures", t_rel], "command": cmd,
                                     "runs_today": {"ran": True, "rc": 0, "result": "PASS", "build": "old", "command": cmd}}},
                 "bars": [{"id": "b_art", "proves_at": "4-5", "offline_decides": ["T_ART"], "decides": ["T_ART"]}]}
        tpath = os.path.join(t_dir, "test_table.json")
        with open(tpath, "w", encoding="utf-8") as fh:
            json.dump(table, fh, indent=1)

        invoked = []
        ro_slim = JC.run_offline(slim, "WreckedMachines",
                                 runner=lambda *a, **k: invoked.append(a) or subprocess.CompletedProcess(a[0], 1, "", ""),
                                 resume=True)
        stamp_after = json.load(open(tpath, encoding="utf-8"))["tests"]["T_ART"]["runs_today"]
        worker_called = []
        w_res = MD.cert_rerun_worker("WreckedMachines", "k1", "rm-cert-rerun-slim-1",
                                     runner=lambda a, **k: worker_called.append(a) or subprocess.CompletedProcess(a, 0, "", ""),
                                     take=lambda name: (slim, "slim"), now=lambda: CLOCK)

        # Slim clone with a non-media decider -> allowed!
        nm_rel = "src/RimMandrake/Ignition/selftest_logic.py"
        os.makedirs(os.path.join(slim, os.path.dirname(nm_rel)), exist_ok=True)
        with open(os.path.join(slim, nm_rel), "w", encoding="utf-8") as fh:
            fh.write("assert 1 + 1 == 2\n")
        nm_dir = os.path.join(slim, "design", "concepts", "Ignition", "version")
        os.makedirs(nm_dir, exist_ok=True)
        nm_cmd = "%s %s" % (sys.executable, nm_rel)
        nm_table = {"tests": {"T_LOGIC": {"id": "T_LOGIC", "kind": "offline", "stage": "4-5", "file": nm_rel,
                                          "reads": [nm_rel], "command": nm_cmd,
                                          "runs_today": {"ran": True, "rc": 0, "result": "PASS", "build": "old", "command": nm_cmd}}},
                    "bars": [{"id": "b_logic", "proves_at": "4-5", "offline_decides": ["T_LOGIC"], "decides": ["T_LOGIC"]}]}
        with open(os.path.join(nm_dir, "test_table.json"), "w", encoding="utf-8") as fh:
            json.dump(nm_table, fh, indent=1)
        ro_nonmedia = JC.run_offline(slim, "Ignition", resume=True)

        # Full clone (not slim) with media-reading decider -> allowed!
        full = os.path.join(d, "full")
        shutil.copytree(slim, full, ignore=shutil.ignore_patterns(".git"))
        subprocess.run(["git", "init", "-q"], cwd=full, check=True)
        tex = os.path.join(full, "src/RimMandrake/WreckedMachines/Textures/a.png")
        os.makedirs(os.path.dirname(tex), exist_ok=True)
        with open(tex, "wb") as fh:
            fh.write(b"fake")
        ro_full = JC.run_offline(full, "WreckedMachines", resume=True)

        ok_all = (
            bool(ro_slim.get("error")) and "media" in ro_slim["error"].lower() and not invoked
            and stamp_after.get("result") == "PASS" and stamp_after.get("build") == "old"
            and bool(w_res.get("error")) and "media" in w_res["error"].lower() and not worker_called
            and not ro_nonmedia.get("error") and ro_nonmedia.get("ran") == 1 and not ro_nonmedia.get("failed")
            and not ro_full.get("error") and ro_full.get("ran") == 1 and not ro_full.get("failed")
        )
        return ok_all, {"ro_slim": ro_slim, "stamp_after": stamp_after, "w_res": w_res,
                        "worker_called": worker_called, "ro_nonmedia": ro_nonmedia, "ro_full": ro_full}
    finally:
        _restore_env(d, saved)


def main():
    tests = [
        t_off_mod_stale_certificate_reruns_once_per_build,
        t_red_seen_stored_patch_replays_when_applicable,
        t_owner_hold_and_broad_stops_still_block_rerun,
        t_replay_red_seen_reproves_and_worker_publishes_evidence,
        t_rerun_refuses_slim_clone_when_deciders_read_media,
    ]
    fails = []
    for fn in tests:
        try:
            good, got = fn()
        except Exception as e:  # noqa: BLE001
            good, got = False, "%s: %s" % (type(e).__name__, e)
        print("%s  %s%s" % ("PASS" if good else "FAIL", fn.__name__[2:].replace("_", "-"),
                            "" if good else "  got: %r" % (got,)))
        if not good:
            fails.append(fn.__name__)
    if fails:
        print("FAIL selftest_restamp_parked_certs: %d of %d red" % (len(fails), len(tests)))
        return 1
    print("PASS selftest_restamp_parked_certs: %d tests" % len(tests))
    return 0


if __name__ == "__main__":
    sys.exit(main())
