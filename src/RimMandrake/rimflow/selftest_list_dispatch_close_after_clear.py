#!/usr/bin/env python3
"""selftest: the ticket lane closes a guard-refused ops alarm after ops_watch notes it clear
(RIMMANDRAKE_RETRY_ALARM_ITEM_CLOSE_AFTER_ITS_ALARM_READS_CLEAR; page design/specs/2026-11-29-true-reading-ring/boundary.md).

On 2026-12-07 OPS_SCRATCH_DIRT_MEASURE_AT_END_YOGQ and OPS_SCRATCH_OUTSIDE_CAP_DRAIN_CLCI_TBVP rang at 11:28Z,
rm-deadman wrote `live --result kept` at 11:34Z (timers still running, clearing `live_broken`), `list_dispatch` had its
plain close refused at 11:35Z, and ops_watch wrote `ops_watch: cleared at 2026-12-07T12:24:53Z` at 12:25Z. Because
`alarm_facts` gated `ring_clear` on `live_broken`, the lane stayed blind to the clear note and sent both items to the
Conductor at 12:45Z.

This selftest checks:
1. A held check with a clear note of ops_watch newer than the refusal (both after a sweep `kept` and without `kept`)
   gives one `--ring-class true-reading` close carrying the clear reading as evidence, and no Needs Conductor line.
2. A held check with no ops_watch clear note (including a sweep `kept` alone or a non-RUNNER note) gives no close.
3. A clear note older than a newer ring (with or without a sweep `kept` after the newer ring) gives no close.
4. End-to-end through `list_effect.close_item` + real `cli.py close` on a temp ledger: `BROKEN -> KEPT -> CLEARED`
   closes the alarm item with `ringClass=true-reading` and the clear reading recorded on the close event.

    python3 src/RimMandrake/rimflow/selftest_list_dispatch_close_after_clear.py
"""
import os
import shutil
import subprocess as SP
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
sys.path[:0] = [HERE, UTILS]

TMP = tempfile.mkdtemp(prefix="selftest_ld_close_after_clear_")
os.environ["RM_OPS_WATCH_DIR"] = os.path.join(TMP, "ops")
os.environ["RM_UNDER_SELFTEST"] = "1"
for _k, _d in (("RM_LIST_DISPATCH_DIR", "ld"), ("RM_WORK_BUNDLE_DIR", "bundles"), ("RM_DISPATCHER_STATE", "state")):
    os.environ[_k] = os.path.join(TMP, _d)
    os.makedirs(os.environ[_k], exist_ok=True)

import list_dispatch as LD  # noqa: E402
import list_effect as LE  # noqa: E402
import model  # noqa: E402
from settings_source import SETTINGS_NAMES  # noqa: E402

FAILS = []
ID = "OPS_ALARM_CLEAR_RETRY_TEST"
CLEAR_TEXT = "ops_watch: cleared at 2026-12-07T12:24:53Z (disk.scratch_dirty_end now 0)"
CLEAR_TEXT_OLD = "ops_watch: cleared at 2026-12-07T09:00:00Z (disk.scratch_dirty_end now 0)"

FILED = {"event": "file", "id": ID, "for": "BENCH", "title": "Ops alarm SCRATCH_DIRTY_END", "kind": "task"}
PASS1 = {"event": "verify", "id": ID, "sha": "abcdef1", "level": "L0", "result": "pass", "config": "c", "evidence": "e"}
CLOSED = {"event": "close", "id": ID, "sha": "abcdef1", "live": "hook=wired_one.py"}
BROKEN = {"seat": "RUNNER", "event": "live", "id": ID, "result": "broken", "detail": "disk.scratch_dirty_end = 1"}
KEPT = {"seat": "RUNNER", "event": "live", "id": ID, "result": "kept", "detail": "sweep: running again"}
CLEARED = {"seat": "RUNNER", "event": "note", "id": ID, "text": CLEAR_TEXT}
CLEARED_OLD = {"seat": "RUNNER", "event": "note", "id": ID, "text": CLEAR_TEXT_OLD}

LANE_REFUSAL = (
    "close refused (a guard): close: %s has not earned its close at 2f9bebbf51: guard this fix died 10 time(s), "
    "so it closes only with a class guard test shown failing on the instance: `rimflow guard %s --test <selftest*.py>`"
    % (ID, ID)
)

CFG = {
    "enabled": True,
    "max_live": 2,
    "max_chain_depth": 2,
    "max_runs_per_item": 2,
    "max_never_started": 2,
    "sonnet_cap_usd": 5,
    "opus_cap_usd": 12,
    "seat": "BENCH",
}


def check(ok, msg):
    print(("ok    " if ok else "FAIL  ") + msg)
    if not ok:
        FAILS.append(msg)


def build_item(*evs):
    w = model.World()
    for i, e in enumerate(evs):
        ts = "2026-12-07T11:%02d:%02dZ" % (i // 60, i % 60)
        model._apply(dict({"ts": ts, "tsn": i + 1, "seat": "BENCH"}, **e), i, w, True)
    return w.items[ID]


def make_runner(evs):
    closes, needs, launched = [], [], []

    def fake_close(iid, text, why, ring_class=None):
        closes.append({"iid": iid, "text": text, "why": why, "ring_class": ring_class})
        x = build_item(*evs)
        if ring_class == "true-reading":
            if model.ring_unclear(x):
                return 1, "close refused (a guard): close: %s. Nothing changed." % model.ring_unclear(x)
            x = model.as_true_reading(x)
        return (1, LANE_REFUSAL) if model.guard_owed(x) else (0, "closed")

    fx = {
        "close": fake_close,
        "need": lambda text, now: needs.append(text) or "log",
        "launch": lambda *a, **k: launched.append(a[0]) or (0, "", "u-new"),
    }

    def tick(st, now):
        x = build_item(*evs)
        f = {
            "state": x.state,
            "blocked": False,
            "effect": "cmd:python3 src/RimMandrake/Utils/selftest_scratch_reap_preserve_enomem.py",
            "verdict": "holds",
            "depth": 0,
            "waits_on": [],
            "out": "PASS",
            "title": x.title,
            "events": len(x.history),
        }
        f.update(LD.alarm_facts(x))
        facts = {"items": {ID: f}, "runs": {ID: {"ended": ["u-fix"]}}, "other_live": 0}
        rows, launches = LD.decide(dict(CFG), st, facts, now)
        LD.execute(dict(CFG), st, rows, launches, facts, now, fx=fx)
        return rows[0]

    return tick, closes, needs, launched


def fresh_state(t0):
    return {
        "items": {
            ID: {
                "attempts": [
                    {
                        "at": t0 - 86400,
                        "unit": "u-fix",
                        "model": "sonnet",
                        "cap": 50.0,
                        "kind": "close_fix",
                        "failed": None,
                    }
                ]
            }
        }
    }


def t_clear_note_newer_than_refusal_closes_with_evidence_and_no_conductor_line():
    """Exact 2026-12-07 order (BROKEN -> KEPT -> refused close -> ops_watch cleared at) AND without KEPT."""
    t0 = 1_796_643_353.0

    # 1a. Exact 2026-12-07 order: ring -> sweep `kept` (clears live_broken) -> refused close -> ops_watch cleared note
    evs = [FILED, PASS1, CLOSED, BROKEN, KEPT]
    tick, closes, needs, launched = make_runner(evs)
    st = fresh_state(t0)
    r1 = tick(st, t0)
    check(r1["decision"] == "close_refused" and len(closes) == 1 and closes[0]["ring_class"] is None and not needs,
          "initial plain close refused by guard after sweep kept (%s, closes=%d)" % (r1["decision"], len(closes)))

    # Before ops_watch clears: waits, no close, no Conductor line
    r2 = tick(st, t0 + 600)
    check(r2["decision"] == "alarm_clear_wait" and len(closes) == 1 and not needs and not launched,
          "before ops_watch clears: waits with no close and no Conductor line (%s, closes=%d, needs=%d)"
          % (r2["decision"], len(closes), len(needs)))

    # ops_watch writes its cleared note (newer than the refusal)
    evs.append(CLEARED)
    af = LD.alarm_facts(build_item(*evs))
    check(af.get("ring_clear") is True and af.get("clear_note") == CLEAR_TEXT,
          "alarm_facts reads ops_watch clear note even after sweep kept (%s)" % af)

    # Next tick (even at +70 min, when 2026-12-07 escalated to Conductor!): one true-reading close with clear reading
    r3 = tick(st, t0 + 4200)
    check(r3["decision"] == "closed_by_check" and len(closes) == 2 and closes[1]["ring_class"] == "true-reading"
          and not needs and not launched,
          "clear note after sweep kept and refusal gives one true-reading close and no Conductor line "
          "(%s, closes=%s, needs=%d)" % (r3["decision"], [c["ring_class"] for c in closes], len(needs)))
    check(len(closes) == 2 and CLEAR_TEXT in closes[1]["text"],
          "true-reading close carries the ops_watch clear reading as evidence (%s)"
          % (closes[1]["text"][:160] if len(closes) >= 2 else None))

    # 1b. Without sweep `kept`: ring -> refused close -> ops_watch cleared note
    evs2 = [FILED, PASS1, CLOSED, BROKEN]
    tick2, closes2, needs2, _ = make_runner(evs2)
    st2 = fresh_state(t0)
    tick2(st2, t0)
    evs2.append(CLEARED)
    r4 = tick2(st2, t0 + 1200)
    check(r4["decision"] == "closed_by_check" and len(closes2) == 2 and closes2[1]["ring_class"] == "true-reading"
          and CLEAR_TEXT in closes2[1]["text"] and not needs2,
          "clear note without sweep kept also closes true-reading with clear reading as evidence and no Conductor line "
          "(%s, text=%s, needs=%d)" % (r4["decision"], closes2[-1]["text"][:120], len(needs2)))


def t_held_check_with_no_clear_note_gives_no_close():
    """No ops_watch clear note (neither alone, nor with sweep `kept`, nor with a non-RUNNER note) -> no close."""
    t0 = 1_796_643_353.0

    # 2a. Ring only, no clear note
    evs = [FILED, PASS1, CLOSED, BROKEN]
    tick, closes, needs, _ = make_runner(evs)
    st = fresh_state(t0)
    tick(st, t0)
    r = tick(st, t0 + 600)
    check(r["decision"] == "alarm_clear_wait" and len(closes) == 1 and not needs,
          "held check with no clear note gives no close (%s, closes=%d)" % (r["decision"], len(closes)))

    # 2b. Sweep `kept` alone is NOT ops_watch's clear note
    evs.append(KEPT)
    r = tick(st, t0 + 1200)
    check(r["decision"] == "alarm_clear_wait" and len(closes) == 1 and not needs,
          "sweep kept alone with no ops_watch clear note gives no close (%s, closes=%d)" % (r["decision"], len(closes)))

    # 2c. Non-RUNNER note or non-clear RUNNER note is NOT ops_watch's clear note
    evs.append({"seat": "BENCH", "event": "note", "id": ID, "text": CLEAR_TEXT})
    evs.append({"seat": "RUNNER", "event": "note", "id": ID, "text": "ops_watch: still over line"})
    r = tick(st, t0 + 1800)
    check(r["decision"] == "alarm_clear_wait" and len(closes) == 1 and not needs,
          "non-RUNNER clear note or other RUNNER note gives no close (%s, closes=%d)" % (r["decision"], len(closes)))

    # After ALARM_CLEAR_TELL_S with still no clear note: stopped, still no second close
    r = tick(st, t0 + 3601)
    check(r["decision"] == "stopped" and len(closes) == 1 and len(needs) == 1,
          "after the wait with no clear note: stopped once with no second close (%s, closes=%d, needs=%d)"
          % (r["decision"], len(closes), len(needs)))


def t_clear_note_older_than_newer_ring_gives_no_close():
    """A clear note from an older ring must not close after a newer ring (with or without sweep `kept`)."""
    t0 = 1_796_643_353.0

    # 3a. Ring #1 -> clear note -> newer Ring #2 -> refused close -> no close
    evs = [FILED, PASS1, CLOSED, BROKEN, CLEARED_OLD, BROKEN]
    af = LD.alarm_facts(build_item(*evs))
    check(af.get("ring_clear") is False and not af.get("clear_note"),
          "clear note older than a newer ring leaves ring_clear False (%s)" % af)
    tick, closes, needs, _ = make_runner(evs)
    st = fresh_state(t0)
    r1 = tick(st, t0)
    check(r1["decision"] == "close_refused" and len(closes) == 1 and closes[0]["ring_class"] is None,
          "newer ring tries plain close and gets refused (%s)" % r1["decision"])
    r2 = tick(st, t0 + 600)
    check(r2["decision"] == "alarm_clear_wait" and len(closes) == 1 and not needs,
          "clear note older than newer ring gives no close on later tick (%s, closes=%d)" % (r2["decision"], len(closes)))

    # 3b. Newer Ring #2 followed by sweep `kept` (still no clear note since Ring #2!)
    evs.append(KEPT)
    af2 = LD.alarm_facts(build_item(*evs))
    check(af2.get("ring_clear") is False and not af2.get("clear_note"),
          "sweep kept after newer ring does not revive an older clear note (%s)" % af2)
    r3 = tick(st, t0 + 1200)
    check(r3["decision"] == "alarm_clear_wait" and len(closes) == 1 and not needs,
          "older clear note + newer ring + sweep kept gives no close (%s, closes=%d)" % (r3["decision"], len(closes)))

    # 3c. Ring #1 -> KEPT -> refused close -> CLEARED -> Ring #2 before next tick -> no true-reading close
    evs3 = [FILED, PASS1, CLOSED, BROKEN, KEPT]
    tick3, closes3, needs3, _ = make_runner(evs3)
    st3 = fresh_state(t0)
    tick3(st3, t0)
    evs3.extend([CLEARED, BROKEN])
    af3 = LD.alarm_facts(build_item(*evs3))
    check(af3.get("ring_clear") is False and not af3.get("clear_note") and af3.get("ring_n") == 2,
          "clear note followed by newer ring after sweep kept resets ring_clear and bumps ring_n (%s)" % af3)
    r4 = tick3(st3, t0 + 600)
    check(r4["decision"] == "close_refused" and all(c["ring_class"] is None for c in closes3) and not needs3,
          "clear note followed by newer ring before tick gives no true-reading close (%s, classes=%s)"
          % (r4["decision"], [c["ring_class"] for c in closes3]))


def t_end_to_end_cli_close_after_kept_and_clear():
    """Real cli.py + temp ledger: BROKEN -> KEPT -> refused plain close -> CLEARED -> lane closes true-reading."""
    repo = os.path.join(TMP, "e2e_repo")
    led = os.path.join(TMP, "e2e_ledger", "events.jsonl")
    os.makedirs(repo)
    os.makedirs(os.path.dirname(led))
    open(led, "w").close()
    tree = os.path.join(repo, "src", "RimMandrake")

    def _no_live_settings(d, names):
        skip = shutil.ignore_patterns("__pycache__", "selftest*", "queue")(d, names)
        return skip | ({n for n in names if n in SETTINGS_NAMES} if os.path.samefile(d, HERE) else set())

    shutil.copytree(HERE, os.path.join(tree, "rimflow"), ignore=_no_live_settings)
    os.makedirs(os.path.join(tree, "Utils"))
    for f in ("rmpaths.py", "bridge_holder.py", "time_budget.py"):
        shutil.copy(os.path.join(UTILS, f), os.path.join(tree, "Utils"))

    env = {
        k: v
        for k, v in os.environ.items()
        if k not in ("AGENT_SEAT", "CLAUDE_SESSION_ID", "RIMFLOW_GITINDEX", "RM_ROLE_UNIT")
        and not k.startswith("GIT_")
    }
    env.update(
        RIMFLOW_LEDGER=led,
        RIMFLOW_SEAT="BENCH",
        RIMFLOW_ITEMS=os.path.join(TMP, "e2e_items"),
        RIMFLOW_PROBE="no-reading",
        RIMFLOW_GITINDEX="off",
        HOME=os.path.join(TMP, "e2e_home"),
        RM_DATA_ROOT=os.path.join(TMP, "e2e_data"),
        GIT_AUTHOR_NAME="t",
        GIT_AUTHOR_EMAIL="t@t",
        GIT_COMMITTER_NAME="t",
        GIT_COMMITTER_EMAIL="t@t",
    )
    os.makedirs(env["HOME"] + "/.claude/hooks", exist_ok=True)
    open(env["HOME"] + "/.claude/hooks/wired_one.py", "w").close()
    with open(os.path.join(env["HOME"], ".claude", "settings.json"), "w") as fh:
        fh.write('{"hooks": {"x": "wired_one.py"}}')

    def g(*a):
        return SP.run(["git"] + list(a), cwd=repo, env=env, capture_output=True, text=True).stdout.strip()

    def rf(*a, seat="BENCH"):
        e = dict(env, RIMFLOW_SEAT=seat)
        return SP.run(
            [sys.executable, os.path.join(tree, "rimflow", "cli.py")] + list(a),
            cwd=repo,
            env=e,
            capture_output=True,
            text=True,
            timeout=120,
        )

    g("init", "-q", "-b", "main")
    os.makedirs(os.path.join(repo, "src"), exist_ok=True)
    open(os.path.join(repo, "src", "fix.py"), "w").write("fix\n")
    g("add", "-f", "src/fix.py")
    g("commit", "-q", "-m", "initial fix")
    g("update-ref", "refs/remotes/origin/main", "HEAD")
    sha = g("rev-parse", "HEAD")[:12]

    iid = "OPS_ALARM_E2E_CLEAR_AFTER_KEPT"
    check(rf("file", iid, "--for", "BENCH", "--title", "Ops alarm e2e").returncode == 0, "e2e file")
    check(rf("verify", iid, "--sha", sha, "--level", "L0", "--result", "pass", "--config", "c", "--evidence", "e").returncode == 0,
          "e2e verify")
    check(rf("close", iid, "--sha", sha, "--live", "hook=wired_one.py").returncode == 0, "e2e first close")
    check(rf("live", iid, "--result", "broken", "--detail", "1 problem", seat="RUNNER").returncode == 0, "e2e ring")
    check(rf("live", iid, "--result", "kept", "--detail", "sweep: running again", seat="RUNNER").returncode == 0, "e2e sweep kept")

    def real_close(item_id, text, why, ring_class=None):
        argv = [
            sys.executable,
            os.path.join(tree, "rimflow", "cli.py"),
            "close",
            item_id,
            "--no-code",
            text,
            "--seat",
            "BENCH",
            "--why",
            why,
        ] + (["--ring-class", ring_class] if ring_class else [])
        r = SP.run(argv, cwd=repo, env=dict(env, RIMFLOW_SEAT="BENCH"), capture_output=True, text=True, timeout=120)
        said = ((r.stdout or "") + (r.stderr or "")).strip()
        return (0, said) if r.returncode == 0 else (r.returncode, LE.refusal_line(said))

    def read_world():
        old = model.EVENTS
        try:
            model.EVENTS = led
            return model.replay()
        finally:
            model.EVENTS = old

    t0 = 1_796_643_353.0
    st = fresh_state(t0)
    needs = []
    fx = {"close": real_close, "need": lambda text, now: needs.append(text) or "log"}

    def e2e_tick(now):
        x = read_world().items[iid]
        f = {
            "state": x.state,
            "blocked": False,
            "effect": "cmd:python3 src/RimMandrake/Utils/selftest_scratch_reap_preserve_enomem.py",
            "verdict": "holds",
            "depth": 0,
            "waits_on": [],
            "out": "PASS",
            "title": x.title,
            "events": len(x.history),
        }
        f.update(LD.alarm_facts(x))
        facts = {"items": {iid: f}, "runs": {iid: {"ended": ["u-fix"]}}, "other_live": 0}
        rows, launches = LD.decide(dict(CFG), st, facts, now)
        LD.execute(dict(CFG), st, rows, launches, facts, now, fx=fx)
        return rows[0]

    r1 = e2e_tick(t0)
    check(r1["decision"] == "close_refused" and not needs, "e2e plain close refused after sweep kept (%s)" % r1["decision"])

    check(rf("note", iid, "--text", CLEAR_TEXT, seat="RUNNER").returncode == 0, "e2e ops_watch clear note")
    r2 = e2e_tick(t0 + 3300)
    check(r2["decision"] == "closed_by_check" and not needs,
          "e2e lane closes via real cli.py after sweep kept + ops_watch clear note (%s, needs=%d)"
          % (r2["decision"], len(needs)))

    events = model.read(path=model.shard_path("BENCH", path=led))
    closed_ev = [e for e in events if e.get("event") == "close" and e.get("id") == iid and e.get("ringClass") == "true-reading"]
    check(len(closed_ev) == 1 and CLEAR_TEXT in str(closed_ev[0].get("noCode") or ""),
          "e2e ledger records true-reading close with ops_watch clear reading in noCode (%s)" % closed_ev)
    show = rf("show", iid).stdout
    check(show.split()[1:2] == ["done"] and "OWES A GUARD" not in show,
          "e2e item is done and owes no guard (%s)" % show.splitlines()[0])


def main():
    try:
        for fn in (
            t_clear_note_newer_than_refusal_closes_with_evidence_and_no_conductor_line,
            t_held_check_with_no_clear_note_gives_no_close,
            t_clear_note_older_than_newer_ring_gives_no_close,
            t_end_to_end_cli_close_after_kept_and_clear,
        ):
            try:
                fn()
            except Exception as e:  # noqa: BLE001
                check(False, "%s died: %s: %s" % (fn.__name__, type(e).__name__, e))
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    print("selftest_list_dispatch_close_after_clear: %s" % ("FAIL %d" % len(FAILS) if FAILS else "PASS"))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
