#!/usr/bin/env python3
"""selftest: the sweep of the account plan (RIMMANDRAKE_SWEEP_ACCOUNT_BURN_REGIMES_TWO_FAULTS_ONE_DAY; page
design/specs/2026-11-25-account-plan-sweep/boundary.md). One check per promise, by its name. The two faults of
2026-11-25 (fixed at 391283b692 and d469f03d9d) are planted again in a copy of the code, and the sweep's quick part must
name each one; the published code must read green.

    python3 src/RimMandrake/Utils/selftest_account_plan_sweep.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parent
sys.path.insert(0, str(HERE))
import account_plan_sweep as S  # noqa: E402
sys.path.append(str(SRC / "rimflow"))
from settings_source import SETTINGS_NAMES  # noqa: E402

FAILS = []
P = "Utils/account_plan.py"
# the fault of 391283b692: a soft decision only because the live level is not read was a pending switch
UNREAD = [(P, '            return {**base, "do": "soft", "unread": True,   # no switch is pending: the level is only unread',
           '            return {**base, "do": "soft",   # planted: the unread mark is gone'),
          (P, '        return {**base, "do": "soft", "unread": True,       # no switch is pending: the level is only unconfirmed',
           '        return {**base, "do": "soft",       # planted: the unread mark is gone')]
# the fault of d469f03d9d: a machine on an account that no step uses was switched only at its line
NO_STEP = [(P, '    if not (n.get("account_end") or finished):', '    if not n.get("account_end"):')]
# planted faults of the line schedule (page design/specs/2026-11-27-account-line-schedule/boundary.md)
SCHED_FLAT = [(P, '        return {"line": clamp(info["pct"]), "schedule": info,', '        return {"line": hi, "schedule": info,')]
RAMP_AS_HOLD = [(P, '        pct = pts[j - 1]["pct"] + (pts[j]["pct"] - pts[j - 1]["pct"]) * (t - a) / (b - a)',
                 '        pct = pts[j]["pct"]')]
UNREAD_ZERO = [(P, '        hi = clamp(lv if is_num(lv) else 100.0)', '        hi = 0.0')]
CODEX_Q = "quick: Codex on the owner's example, with his own use"
BROKEN_Q = "quick: Codex with a line schedule that a hand edit broke"


def check(name, ok, detail=""):
    print(("ok    " if ok else "FAIL  ") + name + ("" if ok or not detail else ": " + str(detail)[:600]))
    if not ok:
        FAILS.append(name)


def quick_in_copy(plants, only=None):
    """-> ({region name: {check: count}}, output) of `account_plan_sweep.py quick` in a copy of the code, plants in."""
    tmp = Path(tempfile.mkdtemp(prefix="account_plan_sweep_selftest_"))
    try:
        root = tmp / "src" / "RimMandrake"
        for d in ("Utils", "rimflow", "contracts"):
            shutil.copytree(SRC / d, root / d, ignore=lambda here, names, d=d: (          # the copy holds the frozen fixtures
                shutil.ignore_patterns("__pycache__", "*.png", "*.dll")(here, names)
                | ({n for n in names if n in SETTINGS_NAMES} if Path(here).samefile(SRC / d) else set())))
        hooks = tmp / ".claude" / "hooks"
        hooks.mkdir(parents=True)
        shutil.copy(S.HOOK, hooks / S.HOOK.name)
        for rel, old, new in plants:
            p = root / rel
            text = p.read_text(encoding="utf-8")
            if text.count(old) != 1:
                return None, "the plant's anchor is found %d times in %s: %s" % (text.count(old), rel, old.strip()[:80])
            p.write_text(text.replace(old, new), encoding="utf-8")
        out = tmp / "quick.json"
        r = subprocess.run([sys.executable, str(root / "Utils" / "account_plan_sweep.py"), "quick", "--json", str(out)]
                           + (["--only", only] if only else []),
                           capture_output=True, text=True, timeout=900,   # budget: class=call (a hang guard)
                           env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONPATH=""))
        if (not plants and r.returncode != 0) or not out.exists():
            return None, r.stdout[-1500:] + r.stderr[-1500:]
        res = json.loads(out.read_text())
        return {x["name"]: {c: (v["count"], v["detail"]) for c, v in x["violations"].items()} for x in res}, r.stdout
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def t_the_sweep_runs_the_real_pass():
    n = "the_sweep_runs_the_real_pass"
    src = (HERE / "account_plan_sweep.py").read_text()
    check(n + ": each pass is account_plan.tick with seams", "AP.tick(seams=seams)" in src)
    for word in ("def decide(", "def notice_of(", "def new_run_gate(", "def machine_notice(", "def drained("):
        check(n + ": the sweep defines no %s of its own" % word.strip("("), word not in src)


def t_the_sweep_is_deterministic():
    n = "the_sweep_is_deterministic"
    reg = S.realize(S.QUICK[0][1], 3, 8)
    a, b = S.run_regime(reg), S.run_regime(reg)
    keep = lambda r: (r["violations"], r["measures"], r["bound"])   # noqa: E731
    check(n + ": the same regime and seed give the same violations, measures and bound", keep(a) == keep(b),
          (keep(a), keep(b)))
    check(n + ": a regime is drawn the same from its spec and seed", S.realize(S.QUICK[1][1], 2) == S.realize(
        S.QUICK[1][1], 2))


def t_the_sweep_touches_no_live_folder():
    n = "the_sweep_touches_no_live_folder"
    import subprocess as sp
    calls = []
    real = sp.run, sp.Popen

    def no_process(*a, **k):
        calls.append(a[0] if a else k.get("args"))
        raise AssertionError("the sweep started a process: %s" % (a[0] if a else k))
    sp.run, sp.Popen = no_process, no_process
    try:
        r = S.run_regime(S.realize(S.QUICK[2][1], 1, 6))
    finally:
        sp.run, sp.Popen = real
    check(n + ": a regime starts no process (no switcher, ssh, systemd, meter or ledger call)", not calls, calls[:3])
    check(n + ": and it ran its passes", r["passes"] >= 70, r["passes"])
    check(n + ": its folders are the scratch world's", str(S.ROOT).startswith(tempfile.gettempdir())
          and str(S.ACT.OUT).startswith(str(S.ROOT)) and S.ACT.OUT != S.ACT.LIVE_OUT
          and str(S.AP.plan_dir()).startswith(str(S.ROOT)) and str(S.AP.notice_dir()).startswith(str(S.ROOT)))
    check(n + ": a live folder set for the scratch world is refused", _refuses_live())


def _refuses_live():
    saved = S.ACT.LIVE_OUT
    try:
        S.ACT.LIVE_OUT = S.ROOT / "out"
        S.fresh_dirs()
    except AssertionError:
        return True
    finally:
        S.ACT.LIVE_OUT = saved
    return False


def t_the_quick_part_is_green_on_this_code():
    n = "the_quick_part_is_green_on_this_code"
    got, out = quick_in_copy([])
    expected = {name for name, _ in S.QUICK}
    check(n + ": every quick region reports and none violates", got is not None and set(got) == expected
          and not any(got.values()), got if got is not None else out)


def t_the_sweep_finds_the_fault_of_391283b692():
    n = "the_sweep_finds_the_fault_of_391283b692"
    got, out = quick_in_copy(UNREAD, only="reset passes with no level read")   # the one region that the check reads (item
    # RIMMANDRAKE_CUT_PUBLISH_GATE_TESTS_REDUNDANT_SLOW_UNSCOPED: the whole quick part took 6 s for each plant)
    hit = (got or {}).get("quick: the live account's reset passes with no level read for 20-60 min", {})
    check(n + ": with the unread mark gone, FALSE_PENDING in the region of a reset passed with no level",
          "FALSE_PENDING" in hit, got if got is not None else out)


def t_the_sweep_finds_the_fault_of_d469f03d9d():
    n = "the_sweep_finds_the_fault_of_d469f03d9d"
    got, out = quick_in_copy(NO_STEP, only="on an account that no step uses")   # the one region that the check reads
    hit = (got or {}).get("quick: SteveDesktop on an account that no step uses", {})
    check(n + ": with the machine switched only at its line, STUCK on SteveDesktop in that region",
          "STUCK" in hit and hit["STUCK"][1].get("machine") == S.STEVE, got if got is not None else out)


def t_the_sweep_finds_a_schedule_read_as_flat():
    n = "the_sweep_finds_a_schedule_read_as_flat"
    got, out = quick_in_copy(SCHED_FLAT, only="Codex")
    check(n + ": with the schedule's highest percent in place of its line, LINE_NOT_AS_TYPED on the owner's example",
          "LINE_NOT_AS_TYPED" in (got or {}).get(CODEX_Q, {}), got if got is not None else out)


def t_the_sweep_finds_a_ramp_read_as_a_hold():
    n = "the_sweep_finds_a_ramp_read_as_a_hold"
    got, out = quick_in_copy(RAMP_AS_HOLD, only="Codex")
    check(n + ": with a ramp read as a hold, LINE_NOT_AS_TYPED on the owner's example",
          "LINE_NOT_AS_TYPED" in (got or {}).get(CODEX_Q, {}), got if got is not None else out)


def t_the_sweep_finds_an_unreadable_schedule_free_to_burn():
    n = "the_sweep_finds_an_unreadable_schedule_free_to_burn"
    got, out = quick_in_copy(UNREAD_ZERO, only="Codex")
    check(n + ": with an unreadable schedule read as 0, FREE_TO_BURN in the region of a hand edit",
          "FREE_TO_BURN" in (got or {}).get(BROKEN_Q, {}), got if got is not None else out)


def t_a_kept_window_is_pending_only_near_emergency():
    """8cee39eb00 blind read: a protected-line hold (keep_window) is no pending switch far above emergency_pct, and is one
    near it, where the fleet-stop is due (the notice tells the kept window then)."""
    n = "a_kept_window_is_pending_only_near_emergency"
    held = {"do": "soft", "drain": True, "account_end": True, "keep_window": "fable-conductor"}
    check(n + ": far above emergency_pct a kept window is no pending switch",
          S.pending_truth({**held, "near_emergency": False}) is False)
    check(n + ": near emergency_pct the stop is pending", S.pending_truth({**held, "near_emergency": True}) is True)


def t_kept_window_notices_match_the_sweep_check():
    n = "kept_window_notices_match_the_sweep_check"
    S.fresh_dirs()
    reg = S.base()
    w = S.World(reg)
    w.plan_now = S.plan_of(reg, w.t0)
    for near_emergency, left in ((False, 18), (True, 4)):
        w.used[w.arch.live] = 100 - left
        d = {"do": "soft", "account": w.arch.live, "pct_left": left, "line": 20,
             "drain": True, "account_end": True, "keep_window": "fable-conductor",
             "near_emergency": near_emergency, "at": S.AP.iso(w.t)}
        notice = S.ACT.notice_of(d, w.t, {})
        S.ACT.write_atomic(S.AP.plan_dir() / "decision.json", d)
        S.ACT.write_atomic(S.AP.notice_dir() / "notice.json", notice)
        flags = []
        state = {"arch_refused": 0, "steve_refused": 0, "same": 0, "last_key": None, "max_over": 0}
        S.check_pass(w, reg, state, lambda check, detail: flags.append((check, detail)), [], 0, w.arch.live)
        check(n + ": no pending violation at %s%% left" % left,
              S.HK.switch_pending(notice) is near_emergency
              and not any(kind in ("FALSE_PENDING", "MISSED_PENDING") for kind, _ in flags), flags)


def t_the_bound_applies_a_schedule_when_written():
    n = "the_bound_applies_a_schedule_when_written"
    reg = S.base(hours=3, burn={"kind": "const", "rate": 0}, runs={"mode": "none"})
    reg["start"] = {"live": "lukas", "left": {"steven": 60, "system": 30, "lukas": 90},
                    "reset_h": {"steven": 150, "system": 1, "lukas": 2.5}}
    reg["schedules"] = [{"account": "system", "points": [[3, 40, "hold"]], "at_h": 2},
                        {"account": "lukas", "points": [[1, 95, "hold"]], "at_h": 2}]
    result = S.run_regime(reg)
    check(n + ": both models use the flat line at system's reset and the schedule at lukas's reset",
          result["measures"]["erased"]["system"] == result["bound"]["erased"] == 29
          and result["measures"]["erased"]["lukas"] == 0,
          (result["measures"]["erased"], result["bound"]))


def t_the_sweep_leaves_no_scratch_folder():
    """A sweep removes every scratch world it made: the main one, each pool worker's, and an importer's."""
    n = "the_sweep_leaves_no_scratch_folder"
    tmp = Path(tempfile.mkdtemp(prefix="account_plan_sweep_selftest_tmp_"))
    try:
        env = dict(os.environ, TMPDIR=str(tmp), PYTHONDONTWRITEBYTECODE="1")
        r = subprocess.run([sys.executable, str(HERE / "account_plan_sweep.py"), "quick", "--only", BROKEN_Q],
                           capture_output=True, text=True, timeout=900, env=env)   # budget: class=call (a hang guard)
        left = sorted(p.name for p in tmp.iterdir())
        check(n + ": `quick` with two pool workers leaves no folder", r.returncode == 0 and not left,
              (r.returncode, left, r.stdout[-300:] + r.stderr[-300:]))
        for x in tmp.iterdir():
            shutil.rmtree(x, ignore_errors=True)
        probe = ("import sys; sys.path.insert(0, sys.argv[1]); import account_plan_sweep as SW\n"
                 "SW.run_regime(SW.realize(SW.QUICK[2][1], 1, 1))\n")
        r = subprocess.run([sys.executable, "-c", probe, str(HERE)], capture_output=True, text=True, timeout=900,
                           env=env)   # budget: class=call (a hang guard)
        left = sorted(p.name for p in tmp.iterdir())
        check(n + ": an importer that runs a regime leaves no folder", r.returncode == 0 and not left,
              (r.returncode, left, r.stderr[-300:]))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    try:
        for t in (t_a_kept_window_is_pending_only_near_emergency, t_kept_window_notices_match_the_sweep_check,
                  t_the_bound_applies_a_schedule_when_written, t_the_sweep_runs_the_real_pass, t_the_sweep_is_deterministic, t_the_sweep_touches_no_live_folder,
                  t_the_quick_part_is_green_on_this_code, t_the_sweep_finds_the_fault_of_391283b692,
                  t_the_sweep_finds_the_fault_of_d469f03d9d, t_the_sweep_finds_a_schedule_read_as_flat,
                  t_the_sweep_finds_a_ramp_read_as_a_hold, t_the_sweep_finds_an_unreadable_schedule_free_to_burn,
                  t_the_sweep_leaves_no_scratch_folder):
            try:
                t()
            except Exception as e:  # noqa: BLE001  a check that broke is a FAIL of its promise, by name
                import traceback
                check(t.__name__[2:] + ": the check itself broke", False, "%s: %s | %s" % (
                    type(e).__name__, e, traceback.format_exc().strip().splitlines()[-3:]))
    finally:
        shutil.rmtree(S.ROOT, ignore_errors=True)
    print("\n%s: %d FAIL" % ("selftest_account_plan_sweep", len(FAILS)))
    for f in FAILS:
        print("  FAIL " + f)
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
