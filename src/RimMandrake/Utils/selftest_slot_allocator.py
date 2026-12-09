#!/usr/bin/env python3
"""selftest for slot_allocator.py (SLOT_ALLOCATOR_BUILD_RULES_FILE).

Pure rules first (decide() on hand-built inputs: every mode line, the budget fit and its per-seat split, the 13:05
hand baseline, presence, the 5-hour brake, hysteresis, the owner's word, the lent-account rule for steven), then the instruments on fixture files (running-helper count from
subagent transcripts, owner presence from a main transcript, the account meter and the streams record), then the CLI's
one line. No real transcript, meter or ledger is read: every path is a fixture under a temp dir.

    python3 src/RimMandrake/Utils/selftest_slot_allocator.py
"""
import atexit
import fcntl
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
os.environ.setdefault("RM_UNDER_SELFTEST", "1")   # no live account plan, Burn Mode or Codex brake is read
import slot_allocator as SA  # noqa: E402
import account_live as AL  # noqa: E402

_TMPDIRS: list[str] = []


def _mkdtemp(prefix="slotalloc_"):
    d = tempfile.mkdtemp(prefix=prefix)
    _TMPDIRS.append(d)
    return d


atexit.register(lambda: [shutil.rmtree(d, ignore_errors=True) for d in _TMPDIRS])
_CA = _mkdtemp("slotalloc_ca_")  # fake switchers: the live login, never the real claude-account

FAILS = []
H = 3600.0
NOW = 1793050000.0


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  {detail}"))
    if not cond:
        FAILS.append(name)


def inp(**kw):
    base = {"seat": "BENCH", "account": "system", "source": "MEASURED", "week_pct_left": 40.0, "week_pct_used": 60.0,
            "hours_to_week_reset": 48.0, "week_resets_at": "2026-10-28T13:00-07:00", "session_pct_used": 18.0,
            "A1": 80, "D1": 32, "owner_window_min": None, "owner_card_min": None, "helpers_running": 2,
            "rate_pct_per_h": None, "mean_helpers": None, "override": None, "spare": []}
    base.update(kw)
    return base


def pin_numbers(shipped, pinned):
    """The shipped rules with every number in `pinned` laid over them (new keys still come from the shipped file)."""
    out = dict(shipped)
    for k, v in pinned.items():
        if k.startswith("_"):
            continue
        out[k] = pin_numbers(shipped.get(k) if isinstance(shipped.get(k), dict) else {}, v) if isinstance(v, dict) else v
    return out


SHIPPED = SA.load_rules()
_cr = (SHIPPED.get("token") or {}).get("CRUISE") or {}
_st = _cr.get("steps") or []
check("shipped slot_rules.json is sane: CRUISE n in [1, total_max], steps rise in P and n, fit raise_step >= 1",
      1 <= _cr.get("n", 0) <= SHIPPED.get("total_max", 0) and _st == sorted(_st)
      and all(0 <= s[1] <= _cr["n"] for s in _st) and (SHIPPED.get("fit") or {}).get("raise_step", 0) >= 1,
      (_cr, SHIPPED.get("total_max"), SHIPPED.get("fit")))
# The cases below were written against the 2026-11-15 numbers; the owner tunes the shipped file, so they run on those
# numbers pinned (testdata/slot_rules_pinned.json) and only the range check above reads his.
R = pin_numbers(SHIPPED, json.loads((Path(__file__).resolve().parent / "testdata" / "slot_rules_pinned.json")
                                    .read_text(encoding="utf-8")))
# The lent account's rule is its step in the account plan, its one home (RIMMANDRAKE_SETTLE_CODEX_LINE_STEVEN_GUARD_VERSION_
# CONFLICTS retired slot_allocator.lent_accounts): steven lent, leave 52 (at most 48% of his week used) while at most 48 h
# have passed since his reset (card 2026-10-28), no evening share, so the numbers below are the step's.
import account_plan as AP  # noqa: E402
PLAN = AP.first_plan()
PLAN["numbers"]["evening_share_pct"] = 0
PLAN["steps"] = [s_ for s_ in PLAN["steps"] if s_["use"] != "steven"] + [
    {"name": "steven", "use": "steven", "leave": 52, "when": "hours_since_reset <= 48"}]
# This file pins the v2 share split it was written against (kept as the rollback rule); the live v3 split
# (HELPER_BUDGET_MIGRATE_INTO_DISPATCHER) has its own test, selftest_slot_allocator_v3.py.
R["split"] = {"rule": "share", "builder_share": 0.25}
# ... and the PACED seats: token pacing is advisory by default since owner 2026-11-02 (slot_rules.json advisory);
# this file tests the pace math itself, so it turns the advisory pass off. The advisory pass has its own cases in
# selftest_slot_allocator_v3.py.
R["advisory"] = {"enabled": False}
_LEGACY_RULES = Path(_mkdtemp("slotalloc_rules_")) / "slot_rules_legacy.json"
_LEGACY_RULES.write_text(json.dumps(R))
os.environ["RM_SLOT_RULES"] = str(_LEGACY_RULES)  # the CLI subprocesses below read the same pinned rules


def d(state=None, **kw):
    return SA.decide(inp(**kw), state or {}, R, NOW)




# ---- token dial and the total
seats = lambda r: (r["seats"]["BENCH"], r["seats"]["MATURATION"])  # noqa: E731
r = d()
check("P from the meter: 40% left, 2.0 d -> 1.40", abs(r["inputs"]["P"] - 1.4) < 0.01, r["inputs"].get("P"))
check("P 1.40, no burn rate measured -> CRUISE step 6 total: BENCH 5, MATURATION 1",
      r["token_mode"] == "CRUISE" and seats(r) == (5, 1) and "no burn rate" in r["why"], (r["token_mode"], r["seats"], r["why"]))
check("no fixed cap of 5 anywhere", "cap 5" not in r["why"] and r["n_total"] == 6, r["why"])
r = d(rate_pct_per_h=1.2, mean_helpers=6.0)
check("13:05 hand baseline: 1.2%/h with 6 helpers, 40% over 48 h -> 4 total: BENCH 3, MATURATION 1",
      seats(r) == (3, 1) and "projected" in r["why"] and "69% of the rate" in r["why"], (r["seats"], r["why"]))
r = d(rate_pct_per_h=1.2, mean_helpers=6.0, rate_src="meter slope, 5 readings over 2.0 h")
check("why names where the rate came from", "meter slope" in r["why"], r["why"])
r = d({"token_mode": "CRUISE", "since": NOW - 5 * H, "total": 2}, rate_pct_per_h=1.2, mean_helpers=6.0)
check("the fit rises at most one per check: 2 -> 3, not 4", r["n_total"] == 3 and "raised one step" in r["why"], (r["n_total"], r["why"]))
r = d({"token_mode": "CRUISE", "since": NOW - 5 * H, "total": 8}, rate_pct_per_h=1.2, mean_helpers=6.0)
check("the fit falls at once: 8 -> 4", r["n_total"] == 4, r["n_total"])
r = d(rate_pct_per_h=0.5, mean_helpers=10.0)
check("a fit over the mode's ceiling stops at CRUISE 6", r["n_total"] == 6 and "ceiling 6" in r["why"], (r["n_total"], r["why"]))
r = d(rate_pct_per_h=1.2, mean_helpers=0.2)
check("too few helpers on average to fit a rate -> CRUISE step instead", r["n_total"] == 6 and "no burn rate" in r["why"], r["why"])
r = d(week_pct_left=10.0, week_pct_used=90.0, rate_pct_per_h=1.2, mean_helpers=6.0)
check("P 0.29 -> ALMOST_OUT, total 1: BENCH 1, MATURATION 0", r["token_mode"] == "ALMOST_OUT" and seats(r) == (1, 0), (r["token_mode"], r["seats"]))
r = d(week_pct_left=1.0, week_pct_used=99.0)
check("99% used -> DARK, 0 everywhere", r["token_mode"] == "DARK" and seats(r) == (0, 0), (r["token_mode"], r["seats"]))
r = d(week_pct_left=40.0, hours_to_week_reset=70.0)
check("CRUISE steps down with P when no rate: 0.96 -> 3 total (BENCH 3, MATURATION 0)", seats(r) == (3, 0), (r["inputs"]["P"], r["seats"]))
r = d(week_pct_left=40.0, hours_to_week_reset=115.0)
check("CRUISE steps down with P when no rate: 0.58 -> 2", r["n_total"] == 2, (r["inputs"]["P"], r["n_total"]))
# ---- hysteresis
st = {"token_mode": "CRUISE", "since": NOW - 5 * H, "pending": {"to": "BURN", "since": NOW - 2.5 * H}}
r = d(st, week_pct_left=80.0, hours_to_week_reset=40.0)
check("P 3.5 under 48 h, held 2 h -> BURN, ceiling 10", r["token_mode"] == "BURN" and r["n_total"] == 10, (r["token_mode"], r["n_total"]))
r = d({"token_mode": "CRUISE", "since": NOW - 5 * H}, week_pct_left=80.0, hours_to_week_reset=40.0)
check("BURN line just crossed (not held 2 h) -> still CRUISE", r["token_mode"] == "CRUISE"
      and r["state"]["pending"]["to"] == "BURN", r["state"])
ao = {"token_mode": "ALMOST_OUT", "since": NOW - 5 * H, "reset_at": "2026-10-28T13:00-07:00"}
r = d(ao, week_pct_left=20.0)
check("ALMOST_OUT holds at P 0.58 (leave line is 0.8)", r["token_mode"] == "ALMOST_OUT" and r["n_total"] == 1, r["token_mode"])
r = d(ao, week_pct_left=30.0)
check("ALMOST_OUT holds when P 0.88 is not yet held 2 h", r["token_mode"] == "ALMOST_OUT", r["token_mode"])
r = d(dict(ao, pending={"to": "CRUISE", "since": NOW - 2.5 * H}), week_pct_left=30.0)
check("ALMOST_OUT leaves after P > 0.8 held 2 h", r["token_mode"] == "CRUISE", r["token_mode"])
r = d(ao, week_pct_left=100.0, week_pct_used=0.0, hours_to_week_reset=167.0, week_resets_at="2026-11-04T13:00-07:00")
check("a weekly reset ends ALMOST_OUT at once", r["token_mode"] == "CRUISE", r["token_mode"])
r = d({"token_mode": "CRUISE", "since": NOW - 10 * 60}, week_pct_left=10.0, week_pct_used=90.0)
check("stepping DOWN to ALMOST_OUT ignores the 60 min minimum", r["token_mode"] == "ALMOST_OUT", r["token_mode"])
bu = {"token_mode": "BURN", "since": NOW - 3 * H}
r = d(bu, week_pct_left=40.0)
check("BURN holds at P 1.4 (leave line 1.2)", r["token_mode"] == "BURN", r["token_mode"])
r = d(bu, week_pct_left=30.0)
check("BURN under P 1.2 -> SWEEP, ceiling 3", r["token_mode"] == "SWEEP" and r["n_total"] == 3, (r["token_mode"], r["n_total"]))
r = d({"token_mode": "SWEEP", "since": NOW - 13 * H})
check("SWEEP ends after 12 h", r["token_mode"] == "CRUISE", r["token_mode"])
r = d(session_pct_used=95.0)
check("session window 95% used -> 0 everywhere whatever the mode", seats(r) == (0, 0) and "5-hour" in r["why"], (r["seats"], r["why"]))
r = d(source="UNMEASURED", week_pct_left=None, week_pct_used=None, hours_to_week_reset=None)
check("UNMEASURED meter, no history -> total 2, says blind", r["n_total"] == 2 and "UNMEASURED" in r["why"], (r["n_total"], r["why"]))
r = d({"token_mode": "ALMOST_OUT", "since": NOW - H, "total": 1}, source="UNMEASURED", week_pct_left=None, hours_to_week_reset=None)
check("UNMEASURED meter holds the previous mode and total", r["token_mode"] == "ALMOST_OUT" and r["n_total"] == 1, r["token_mode"])
r = d({"token_mode": "CRUISE", "since": NOW - 5 * H}, source="ESTIMATE", week_pct_left=80.0, hours_to_week_reset=40.0)
check("an ESTIMATE never enters BURN", r["token_mode"] == "CRUISE" and not r["state"].get("pending"), r["state"])
# ---- presence and queues
r = d(owner_window_min=4.0)
check("owner wrote 4 min ago -> BENCH presence, and NO lower N for it", r["presence"] == "BENCH" and seats(r) == (5, 1), (r["presence"], r["seats"]))
r = d(owner_window_min=70.0, owner_card_min=10.0)
check("old window and recent card -> PHONE, no BENCH cap", r["presence"] == "PHONE" and seats(r) == (5, 1), (r["presence"], r["seats"]))
r = d(owner_card_min=10.0)
check("a card 10 min ago -> PHONE", r["presence"] == "PHONE", r["presence"])
r = d(owner_window_min=70.0, owner_card_min=90.0)
check("no message and no card for 60 min -> AFK", r["presence"] == "AFK", r["presence"])
check("D1 32 -> PAYDOWN", d()["queue_mode"] == "PAYDOWN")
r = d(A1=10, D1=2)
check("A1 10, D1 2 -> CLEAR", r["queue_mode"] == "CLEAR", r["queue_mode"])
r = d({"queue_mode": "PAYDOWN"}, A1=70, D1=2)
check("PAYDOWN holds until A1 under 60", r["queue_mode"] == "PAYDOWN", r["queue_mode"])
r = d(A1=None, D1=None)
check("unmeasured queues fire nothing", r["queue_mode"] == "UNMEASURED", r["queue_mode"])
# ---- his word
ov = lambda **k: dict({"ownerSaid": "go to seven", "until": SA.iso_local(NOW + H)}, **k)  # noqa: E731
r = d(override=ov(n=7))
check("owner's word N 7 sets BENCH 7", r["seats"]["BENCH"] == 7 and "go to seven" in r["why"], (r["seats"], r["why"]))
r = d(override=ov(seats={"MATURATION": 2}))
check("owner's word per seat: MATURATION 2, BENCH as computed", seats(r) == (5, 2), r["seats"])
r = d(override=ov(n=7, until=SA.iso_local(NOW - 60)))
check("an expired owner word is ignored", seats(r) == (5, 1), r["seats"])
r = d(override=ov(mode="ALMOST_OUT"))
check("owner names ALMOST_OUT -> BENCH 1, MATURATION 0", seats(r) == (1, 0) and r["mode"].startswith("ALMOST_OUT"), (r["mode"], r["seats"]))
r = d(override=ov(n=7), session_pct_used=95.0)
check("the 5-hour brake binds even over the owner's word", seats(r) == (0, 0), r["seats"])
# ---- lent account: steven (owner 13:10). His rule is his step in the account plan (PLAN above).
check("plan data: steven is lent, his step leaves 52% (at most 48% used, card 2026-10-28) inside 48 h of his reset",
      SA.lent_set(PLAN) == {"steven"} and PLAN["steps"][-1]["leave"] == 52, (SA.lent_set(PLAN), PLAN["steps"][-1]))
stv = lambda left, h: {"account": "steven", "pct_left": left, "pct_used": 100.0 - left, "hours_to_reset": h,  # noqa: E731
                       "resets_at": SA.iso_local(NOW + h * H), "source": "ESTIMATE"}
r = d(spare=[stv(31.0, 49.9)], plan=PLAN)
check("outside his window steven is off-limits: no spare line for him (31% left)", "steven" not in r["why"], r["why"])
ok, why = SA.check_plan(stv(31.0, 49.9), 1.0, NOW, PLAN)
check("outside his window any draw on steven is refused, even 1%", not ok and "no step" in why, why)
cp = lambda left, h, draw: SA.check_plan(stv(left, h), draw, NOW, PLAN)[0]  # noqa: E731
check("fresh reset (150 h to go), 80% left: up to 28% more is allowed (down to the step's 52)", cp(80, 150, 28) and not cp(80, 150, 29))
check("10 h after reset with 20% used: allowed up to 48% used", cp(80, 158, 28) and not cp(80, 158, 29))
check("edge: exactly 48 h after reset still in the window, just past it is 0", cp(80, 120, 28) and not cp(80, 119.9, 1))
check("60 h after reset (108 h to go), 20% used: 0", not cp(80, 108, 1))
check("30 h before reset, 20% used: 0 (no step of the plan opens it)", not cp(80, 30, 1))
check("near his reset (10 h), 31% left: 0", not cp(31, 10, 1))
check("fresh reset at 55% left: only 3% more (45% already used)", cp(55, 150, 3) and not cp(55, 150, 4))
check("fresh reset at 31% left (69% used): nothing", not cp(31, 150, 1))
bad = []
for left in range(0, 101, 3):
    for h in (1, 10, 23, 24, 25, 60, 119, 120, 150, 167):
        for draw in range(1, 101, 2):
            if cp(left, h, draw) and (left - draw < 52 or h < 120):
                bad.append((left, h, draw))
check("no accepted plan takes steven under his step's line or outside its window (sweep)", not bad, bad[:5])
r = SA.decide(inp(spare=[stv(80.0, 150.0)], plan=PLAN), {}, R, NOW)
check("a lent account is recommended only when the plan allows, naming the share and the step",
      "steven may lend 28%" in r["why"] and "step steven" in r["why"] and "never automatic" in r["why"], r["why"])
r = d(spare=[{"account": "lukas", "pct_left": 7.0, "pct_used": 93.0, "hours_to_reset": 51.0},
             {"account": "other", "pct_left": 40.0, "pct_used": 60.0, "hours_to_reset": 51.0}], plan=PLAN)
check("an owned spare is named over 10% left only", "other has 40% unused" in r["why"] and "lukas" not in r["why"], r["why"])
p = subprocess.run([sys.executable, str(HERE / "slot_allocator.py"), "plan", "--help"], capture_output=True, text=True, timeout=60)
check("CLI has a plan check for a lent account", p.returncode == 0 and "--draw" in p.stdout, p.stderr[-300:])

# ---- line
ln = SA.line(d())
check("one line: mode, N per seat, why", ln.startswith("CRUISE") and " N=5 BENCH, MATURATION 1 " in ln and "P 1.40" in ln
      and "\n" not in ln, ln)

# ---- instruments on fixtures
tmp = Path(_mkdtemp("slotalloc_"))
proj = tmp / "projects" / "-home-mandrake-rm-bench"
sub = proj / "sess1" / "subagents"
sub.mkdir(parents=True)
real_now = time.time()


def tx(name, recs, age):
    p = sub / f"agent-{name}.jsonl"
    p.write_text("".join(json.dumps(x) + "\n" for x in recs))
    os.utime(p, (real_now - age, real_now - age))
    return p


A = lambda stop, mid=None: {"type": "assistant", "timestamp": SA.iso_z(real_now - 3500),  # noqa: E731
                           "message": {"role": "assistant", "id": mid, "stop_reason": stop, "content": [{"type": "text", "text": "x"}]}}
U = {"type": "user", "timestamp": SA.iso_z(real_now - 3600), "message": {"role": "user", "content": "go on"}}
tx("working", [U, A("tool_use")], 30)
tx("between_calls", [U, A("tool_use"), {"type": "api-request"}], 400)
tx("done_old", [U, A("end_turn")], 400)
tx("done_just_now", [U, A("end_turn")], 20)
tx("ended_with_tool", [U, dict(A("end_turn"), message={"role": "assistant", "stop_reason": "end_turn", "content": [{"type": "tool_use"}]})], 20)
tx("ended_then_noise", [U, A("end_turn"), {"type": "api-request"}, {"type": "api-request-blob", "message": {"role": "assistant", "content": [{"type": "tool_use"}]}}], 20)
tx("resumed", [U, A("end_turn"), U], 60)
tx("dead_silent", [U, A("tool_use")], 2000)
tx("unparsable", [U], 50)
(sub / "agent-working.meta.json").write_text("{}")
run = SA.running_helpers([proj], real_now, R)
ids = sorted(x["id"] for x in run)
check("running helpers: a clean end_turn is finished AT ONCE; ambiguous endings still run",
      ids == ["between_calls", "ended_with_tool", "resumed", "unparsable", "working"], ids)
for extra in ("ended_with_tool", "ended_then_noise"):  # keep the mean-helpers fixture below as it was
    (sub / f"agent-{extra}.jsonl").unlink()

# ---- overage and payback
OV = {"ownerSaid": "go to 8", "until": SA.iso_local(NOW + 5 * H), "seats": {"BENCH": 8}}
r = d({"token_mode": "CRUISE", "since": NOW - 5 * H, "overage_t": NOW - H}, helpers_running={"BENCH": 8, "MATURATION": 1}, override=OV)
check("overage: 8 BENCH running over a computed 5 for 1 h under his word -> 3 helper-h owed, no payback while it holds",
      abs(r["overage"]["owed_h"] - 3.0) < 1e-6 and not r["overage"]["paying"] and seats(r)[0] == 8, (r["overage"], r["seats"]))
r2 = d(r["state"], helpers_running={"BENCH": 5, "MATURATION": 1}, owner_window_min=300.0)
check("overage: no lower N applies just because he is present (window 4 min, no debt -> BENCH 5)",
      seats(d(owner_window_min=4.0)) == (5, 1))
st = dict(r["state"], overage_t=NOW - 0.25 * H)
r2 = d(st, helpers_running={"BENCH": 5, "MATURATION": 1}, owner_window_min=300.0, hours_to_week_reset=26.0)
check("payback: word lapsed, he is away -> N lowered by ceil(owed / (hours to reset - margin)) = ceil(3/20) = 1: BENCH 4",
      r2["overage"]["paying"] and r2["overage"]["cut"] == 1 and seats(r2)[0] == 4 and "lowered by 1" in r2["why"], (r2["overage"], r2["seats"]))
check("payback: the deadline is before the reset", r2["overage"]["deadline_h"] < 26.0, r2["overage"])
r3 = d(st, helpers_running={"BENCH": 5, "MATURATION": 1}, owner_window_min=300.0, hours_to_week_reset=8.0)
check("payback: near the reset N is cut harder (ceil(3/2) = 2: BENCH 3)", seats(r3)[0] == 3 and r3["overage"]["cut"] == 2, (r3["overage"], r3["seats"]))
st9 = dict(r["state"], overage_h=40.0, overage_t=NOW)
r4 = d(st9, helpers_running={"BENCH": 1, "MATURATION": 0}, owner_window_min=300.0, hours_to_week_reset=8.0)
check("payback: never below N=1 for BENCH, and says the rest is forgiven at the reset",
      seats(r4)[0] >= 1 and "forgiven at the reset" in r4["overage"]["plan"], (r4["overage"], r4["seats"]))
r5 = d(dict(r["state"], overage_paying=True, overage_t=NOW - H), helpers_running={"BENCH": 2, "MATURATION": 0}, owner_window_min=300.0)
check("payback: unused helper-hours are credited and the debt falls (3 owed, 3 under for 1 h -> 0)",
      r5["overage"]["owed_h"] == 0 and r5["overage"]["credited_h"] == 3.0, r5["overage"])
r6 = d(dict(r["state"], overage_t=NOW - H), helpers_running={"BENCH": 5, "MATURATION": 1}, owner_window_min=3.0)
check("payback waits while he is in a window", not r6["overage"]["paying"] and seats(r6)[0] == 5 and r6["overage"]["owed_h"] == 3.0, (r6["overage"], r6["seats"]))
r7 = d(dict(r["state"], reset_at="2026-10-26T01:00-07:00", overage_t=NOW), helpers_running={"BENCH": 5, "MATURATION": 1}, owner_window_min=300.0)
check("a weekly reset forgives the remaining debt", r7["overage"]["owed_h"] == 0 and r7["overage"]["forgiven_h"] == 3.0, r7["overage"])
check("interactive work above N is recorded without any override",
      abs(d({"overage_t": NOW - 0.5 * H}, helpers_running={"BENCH": 7, "MATURATION": 1}, owner_window_min=2.0)["overage"]["owed_h"] - 1.0) < 1e-6)

# helper-minutes from span edges: a batch that started and ended between checks is charged; one that ended before the check
# does not credit the whole interval
_ov = {"overage_t": NOW - 0.5 * H, "overage_base": {"BENCH": 1, "MATURATION": 0}}
_sp = {"BENCH": [[NOW - 0.4 * H, NOW - 0.2 * H]] * 4, "MATURATION": []}
r = d(_ov, helpers_running={"BENCH": 0, "MATURATION": 0}, helper_spans=_sp, owner_window_min=2.0)
check("overage: 4 helpers that ran 12 min between checks and are gone at the check are charged (3 over x 0.2 h = 0.6)",
      abs(r["overage"]["accrued_h"] - 0.6) < 1e-6, r["overage"])
r = d(dict(_ov, overage_h=2.0), helpers_running={"BENCH": 0, "MATURATION": 0}, helper_spans={"BENCH": [[NOW - 0.5 * H, NOW - 0.4 * H]] * 5, "MATURATION": []},
      owner_window_min=300.0)
check("overage: helpers that finished early do not credit the whole interval as unused (allowance 1 idle 0.4 h -> credit 0.4, not 0.5)",
      abs(r["overage"]["credited_h"] - 0.4) < 1e-6, r["overage"])
r = d(_ov, helpers_running={"BENCH": 3, "MATURATION": 0}, helper_spans=None, owner_window_min=2.0)
check("overage: no spans measured -> falls back to the snapshot (2 over x 0.5 h = 1.0)", abs(r["overage"]["accrued_h"] - 1.0) < 1e-6, r["overage"])
check("span_excess_h integrates edges", SA.span_excess_h([[0, 1800], [900, 3600]], 0, 3600, 1) == (0.25, 0.0),
      SA.span_excess_h([[0, 1800], [900, 3600]], 0, 3600, 1))
_hs = Path(_mkdtemp("slotalloc_hs_")) / "p" / "s1" / "subagents"
_hs.mkdir(parents=True)
(_hs / "agent-a.jsonl").write_text(json.dumps({"timestamp": SA.iso_z(real_now - 600)}) + "\n")
os.utime(_hs / "agent-a.jsonl", (real_now - 300, real_now - 300))
_sps = SA.helper_spans([_hs.parent.parent], real_now, H)
check("helper_spans reads first record .. last write", len(_sps) == 1 and abs(_sps[0][1] - _sps[0][0] - 300) < 2, _sps)

# R3: resumed transcript's idle gap is not running time
_g = Path(_mkdtemp("slotalloc_gap_")) / "p" / "s1" / "subagents"
_g.mkdir(parents=True)
(_g / "agent-g.jsonl").write_text("".join(json.dumps({"timestamp": SA.iso_z(real_now - t)}) + "\n" for t in (3000, 2900, 300, 200)))
os.utime(_g / "agent-g.jsonl", (real_now - 200, real_now - 200))
_gs = sorted(SA.helper_spans([_g.parent.parent], real_now, H, 600))
check("R3 helper_spans: a 2600 s idle gap splits a resumed transcript into two runs",
      len(_gs) == 2 and abs(_gs[0][1] - _gs[0][0] - 100) < 2 and abs(_gs[1][1] - _gs[1][0] - 100) < 2, _gs)
_gs2 = SA.helper_spans([_g.parent.parent], real_now, H, 600, R)
check("R3 helper_spans: a helper whose last record is not a clean end runs to now (tail kept for the next check)",
      len(_gs2) == 2 and abs(_gs2[1][1] - real_now) < 2, _gs2)
r = d({"overage_t": NOW - H, "overage_h": 5.0}, helpers_running={"BENCH": 1, "MATURATION": 0}, helper_spans={"BENCH": [[0]], "MATURATION": []})
check("R3 overage: a failing accounting step carries the persisted debt, never forgives it",
      r["overage"]["owed_h"] == 5.0 and r["state"]["overage_h"] == 5.0, r["overage"])
# R3: idle earlier in the interval is not credited against excess later
_st = {"overage_t": NOW - H, "overage_base": {"BENCH": 1, "MATURATION": 0}, "overage_h": 0.0}
r = d(_st, helpers_running={"BENCH": 0, "MATURATION": 0}, owner_window_min=300.0,
      helper_spans={"BENCH": [[NOW - 0.5 * H, NOW]] * 3, "MATURATION": []})
check("R3 overage: idle first half then 2 over in the second half -> 1.0 h owed, none credited back",
      abs(r["overage"]["owed_h"] - 1.0) < 1e-6 and r["overage"]["credited_h"] == 0, r["overage"])
r = d(dict(_st, overage_h=1.0), helpers_running={"BENCH": 0, "MATURATION": 0}, owner_window_min=300.0,
      helper_spans={"BENCH": [], "MATURATION": []})
check("R3 overage: prior debt is still credited by idle time", r["overage"]["credited_h"] == 1.0 and r["overage"]["owed_h"] == 0, r["overage"])
# R3: payback needs the previous check to have been payback time too
r = d(dict(_st, overage_h=1.0, overage_paying=False), helpers_running={"BENCH": 0, "MATURATION": 0}, owner_window_min=300.0,
      helper_spans={"BENCH": [], "MATURATION": []})
check("R3 overage: his word was live at the last check -> no credit for the interval", r["overage"]["credited_h"] == 0 and r["overage"]["owed_h"] == 1.0, r["overage"])
check("R3 overage: state carries overage_paying", r["state"]["overage_paying"] is True, r["state"])

# presence from a main transcript
mainp = proj / "sess1.jsonl"
recs = [{"type": "user", "timestamp": SA.iso_z(real_now - 50 * 60), "origin": {"kind": "human"},
         "message": {"role": "user", "content": "please build it"}},
        {"type": "user", "timestamp": SA.iso_z(real_now - 5 * 60), "origin": {"kind": "task-notification"},
         "message": {"role": "user", "content": "<task-notification>done</task-notification>"}},
        {"type": "user", "timestamp": SA.iso_z(real_now - 4 * 60),
         "message": {"role": "user", "content": [{"type": "tool_result", "content": "x"}]}},
        {"type": "assistant", "timestamp": SA.iso_z(real_now - 60), "message": {"role": "assistant", "content": "ok"}}]
mainp.write_text("x" * 100 + "\n" + "".join(json.dumps(x) + "\n" for x in recs))
t = SA.owner_last_window([proj], real_now)
check("owner presence: last human message, not a notification or tool result",
      t is not None and abs((real_now - t) / 60 - 50) < 0.2, t)
ts = SA.owner_window_times([proj], real_now, 3 * H)
check("S8b: owner_window_times lists his typed messages only (one, 50 min ago)",
      len(ts) == 1 and abs((real_now - ts[0]) / 60 - 50) < 0.2, ts)
mh = SA.mean_helpers([proj], real_now, 3 * H)
# Was "from first record to last write (about 2.1)": that rule is the defect MEAN_HELPERS_COUNTS_IDLE_GAPS_AS_RUNNING
# fixed (an idle gap read as running). Each fixture wrote 100 s an hour ago; its later mtime is past the 600 s gap.
check("mean helpers over 3 h integrate the writing runs, not the idle gap (6 x 100 s / 3 h = 0.056)", 0.05 < mh < 0.06, mh)
fp = tmp / "projects" / "-home-mandrake-rm-foundry"
fp.mkdir()
(fp / "s2.jsonl").write_text("".join(json.dumps(A("tool_use", m)) + "\n" for m in ("m1", "m2", "m2", "m3")))
old = dict(A("tool_use", "m0"), timestamp=SA.iso_z(real_now - 4 * H))
(fp / "s3.jsonl").write_text(json.dumps(old) + "\n" + json.dumps(A("end_turn", "m4")) + "\n")
n = SA.messages_in_window(tmp / "projects", real_now, 3 * H)
check("messages in the window: distinct ids, older ones dropped (4)", n == 4, n)

# full gather from fixture meter + streams + ledger
au = tmp / "au"
au.mkdir()
iso = SA.iso_local
(au / "latest.json").write_text(json.dumps({"schema": 1, "updated": iso(real_now), "accounts": {
    "system": {"account": "system", "machine": "testhost", "source": "MEASURED", "ts": iso(real_now),
               "measured_at": iso(real_now - 60), "week_pct_used": 60.0, "week_resets_at": iso(real_now + 48 * H),
               "session_pct_used": 18.0, "session_resets_at": iso(real_now + 3 * H)},
    "other": {"account": "other", "machine": "elsewhere", "source": "MEASURED", "ts": iso(real_now),
              "measured_at": iso(real_now - 60), "week_pct_used": 93.0, "week_resets_at": iso(real_now + 51 * H)}}}))
(au / "series.jsonl").write_text("")
os.environ["RM_ACCOUNT_USAGE_DIR"] = str(au)
srs = [{"ts": iso(real_now - k * 1800), "account": "system", "source": "MEASURED", "measured_at": iso(real_now - k * 1800),
        "week_pct_used": 60.0 - k * 0.5, "week_resets_at": iso(real_now + 48 * H)} for k in (4, 3, 2, 1, 0)]
(au / "series.jsonl").write_text("".join(json.dumps(x) + "\n" for x in srs))
rate, npts, span = SA.slope("system", iso(real_now + 48 * H), real_now, R)
check("slope from account_usage's series: 5 readings over 2 h, 1.0%/h", rate is not None and abs(rate - 1.0) < 0.01
      and npts == 5, (rate, npts, span))
rate, npts, span = SA.slope("system", iso(real_now + 48 * H), real_now, dict(R, fit=dict(R["fit"], slope_min_points=6)))
check("too few readings -> no slope (fallback to messages)", rate is None, rate)
# RIMMANDRAKE_SPLIT_RUNWAY_SLOPE_AT_MIDWEEK_GRANT_FALSE_CALM: used falls mid-week (99 -> 73, same reset), then burns
# 3%/h; a fit across the drop read negative, clamped to 0, runway 10 on a live account 4 h from empty (2026-11-17)
grant = [(5.5, 99.0), (5.0, 99.0), (4.5, 99.0), (4.0, 73.0), (3.0, 76.0), (2.0, 79.0), (1.0, 82.0), (0.0, 85.0)]
(au / "series.jsonl").write_text("".join(json.dumps({"ts": iso(real_now - h * H), "account": "system", "source": "MEASURED",
                                                     "measured_at": iso(real_now - h * H), "week_pct_used": u,
                                                     "week_resets_at": iso(real_now + 48 * H)}) + "\n" for h, u in grant))
OPS_FIT = {"fit": {"window_h": 6, "slope_min_points": 4, "slope_min_span_h": 2.0}}  # ops_watch_rules accounts_fit
rate, npts, span = SA.slope("system", iso(real_now + 48 * H), real_now, OPS_FIT)
check("a mid-week drop in used starts a new segment: 3%/h from the 5 readings after it", rate is not None
      and abs(rate - 3.0) < 0.01 and npts == 5, (rate, npts, span))
(au / "series.jsonl").write_text("".join(json.dumps({"ts": iso(real_now - h * H), "account": "system", "source": "MEASURED",
                                                     "measured_at": iso(real_now - h * H), "week_pct_used": u,
                                                     "week_resets_at": iso(real_now + 48 * H)}) + "\n"
                                         for h, u in [(4.0, 60.0), (3.0, 61.0), (2.5, 60.5), (2.0, 62.0), (0.0, 64.0)]))
rate, npts, span = SA.slope("system", iso(real_now + 48 * H), real_now, OPS_FIT)
check("a half-point wobble is not a grant: all 5 readings fit", rate is not None and npts == 5, (rate, npts, span))
(au / "series.jsonl").write_text(json.dumps(srs[-1]) + "\n")
streams = tmp / "streams"
streams.mkdir()
(streams / "series.jsonl").write_text(json.dumps({"t": real_now - 300, "measures": {
    "A1": {"v": 80, "m": "MEASURED"}, "D1": {"v": 32, "m": "MEASURED"}}}) + "\n")
owner = tmp / "OWNER.jsonl"
owner.write_text(json.dumps({"seat": "OWNER", "event": "note", "byCard": "Q -> A", "ts": SA.iso_z(real_now - 20 * 60)}) + "\n")
env = dict(os.environ, RM_OPS_WATCH_DIR=str(tmp / "ops_watch"), RM_ACCOUNT_USAGE_DIR=str(au), RM_STREAMS_DIR=str(streams), RM_SLOT_PROJECTS=str(tmp / "projects"),
           RM_SLOT_OWNER_LEDGER=str(owner), RM_SLOT_MACHINE="testhost", AGENT_SEAT="BENCH",
           RM_CLAUDE_ACCOUNT=AL.fake_switcher(_CA, "system"))  # hermetic: never the real claude-account
cli = [sys.executable, str(HERE / "slot_allocator.py")]
p = subprocess.run(cli + ["now", "--json"], env=env, capture_output=True, text=True, timeout=60)
try:
    j = json.loads(p.stdout)
except ValueError:
    j = {}
check("CLI now --json runs", p.returncode == 0 and j, p.stderr[-400:])
ji = j.get("inputs") or {}
check("burn account auto = this machine's live login (system, not the 93% one)", ji.get("account") == "system", ji)
check("gather reads A1/D1 from the streams record", ji.get("A1") == 80 and ji.get("D1") == 32, ji)
# MATURATION has no head window, so no transcript count:
# a missing key reads as unmeasured there, never as a measured 0 from the retired FOUNDRY window's folder
check("gather counts the fixture's 4 running helpers on BENCH and names no transcript count for MATURATION",
      ji.get("helpers_running") == {"BENCH": 4}, ji.get("helpers_running"))
check("one meter reading -> rate from this machine's message count", "4 messages" in (ji.get("rate_src") or ""), ji.get("rate_src"))
check("presence: window 50 min is inside the pinned 60-minute away interval -> BENCH", j.get("presence") == "BENCH", (j.get("presence"), ji))
p = subprocess.run(cli + ["now"], env=env, capture_output=True, text=True, timeout=60)
out = p.stdout.strip()
check("CLI now prints exactly one line naming mode and N", p.returncode == 0 and len(out.splitlines()) == 1
      and out.startswith("CRUISE") and "N=5 BENCH, MATURATION 1" in out, out)
p = subprocess.run(cli + ["now", "--write"], env=env, capture_output=True, text=True, timeout=60)
al = json.loads((streams / "allocation.json").read_text()) if (streams / "allocation.json").exists() else {}
check("--write records allocation.json with mode, N per seat and state", al.get("seats") == {"BENCH": 5, "MATURATION": 1}
      and al.get("state", {}).get("token_mode") == "CRUISE",
      al)
p = subprocess.run(cli + ["set", "--n", "2", "--owner-said", "two for now"], env=env, capture_output=True, text=True, timeout=60)
p2 = subprocess.run(cli + ["now"], env=env, capture_output=True, text=True, timeout=60)
check("set --owner-said takes effect", p.returncode == 0 and "N=2" in p2.stdout and "two for now" in p2.stdout, p.stderr + p2.stdout)
p = subprocess.run(cli + ["set", "--n", "2"], env=env, capture_output=True, text=True, timeout=60)
check("set without the owner's words is refused", p.returncode != 0, p.stdout)
subprocess.run(cli + ["clear"], env=env, capture_output=True, text=True, timeout=60)
p2 = subprocess.run(cli + ["now"], env=env, capture_output=True, text=True, timeout=60)
check("clear drops the owner's word", "N=5 BENCH" in p2.stdout, p2.stdout)
# finding 1 (b), Codex review: just switched to a login not yet measured here, `set` without --hours must not borrow the
# previous account's persisted reset (allocation.json state is system's) as the new word's expiry
_envsw = dict(env, RM_CLAUDE_ACCOUNT=AL.fake_switcher(_CA, "lukas"))
check("fixture: the persisted allocation state is the previous account's (system)",
      (al.get("state") or {}).get("account") == "system" and (al.get("state") or {}).get("reset_at"), al.get("state"))
p = subprocess.run(cli + ["set", "--n", "2", "--owner-said", "two"], env=_envsw, capture_output=True, text=True, timeout=60)
check("set after a switch to an unmeasured login: refused without --hours, never the old account's reset",
      p.returncode == 2 and "--hours" in p.stderr, (p.returncode, p.stdout, p.stderr))
p = subprocess.run(cli + ["set", "--n", "2", "--owner-said", "two", "--hours", "1"], env=_envsw, capture_output=True, text=True, timeout=60)
check("set after a switch to an unmeasured login: --hours still works", p.returncode == 0, (p.returncode, p.stderr))
subprocess.run(cli + ["clear"], env=env, capture_output=True, text=True, timeout=60)

check("CLI: no ops status -> the decision says so and changes nothing", "no ops watch status" in p2.stdout, p2.stdout)

# ---- the ops watch feed (ops_watch.py status.json, V3_ROLES_BUILD_EIGHT_CHAIRS_ONE_TABLE)
OPS_OK = {"ok": True, "age_min": 5, "root_free_gb": 450.0, "codex_runway": 3.0, "steve_state": "RUNNING",
          "steve_unowned_stall_min": 0.0, "steve_invalid_streak": 0, "alarms_open": []}
ops = lambda **k: dict(OPS_OK, **k)  # noqa: E731
base_seats = seats(d())
r = d(ops=ops(), codex_use=("OK", "yes: codex has 60% left, over its 25% line"))
check("ops all OK changes no seat", seats(r) == base_seats and r["ops"] == {"disk": "OK", "codex": "OK", "steve_lane": "OK"},
      (seats(r), r["ops"]))
r = d(ops=ops(root_free_gb=150.0))
check("disk under the DISK_LOW line caps the total at disk_brake_total", r["n_total"] == R["ops"]["disk_brake_total"]
      and r["ops"]["disk"] == "BRAKE" and "disk brake" in r["why"], (r["n_total"], r["why"]))
r = d(ops=ops(root_free_gb=150.0), override=ov(n=7))
check("his word stands over the disk brake (BENCH 7) and says so", r["seats"]["BENCH"] == 7
      and "his word stands over the disk brake" in r["why"], (r["seats"], r["why"]))
r = d(ops=ops(root_free_gb=None))
check("an UNMEASURED disk brakes nothing (never read as 0 GB)", seats(r) == base_seats and r["ops"]["disk"] == "UNMEASURED",
      (seats(r), r["ops"]))
r = d(ops=ops(codex_runway=0.6), codex_use=("OK", "yes: codex has 60% left, over its 25% line"))
check("a low Codex runway is no brake: the account plan's line is the one rule", r["ops"]["codex"] == "OK"
      and "Codex" not in r["why"], (r["ops"], r["why"]))
r = d(ops=ops(), codex_use=("LINE", "NO: codex has 20% left, at or under its 25% line"))
check("Codex at its leave line (the plan's answer) -> LINE advice with the plan's line, seats unchanged",
      r["ops"]["codex"] == "LINE" and seats(r) == base_seats and "at or under its 25% line" in r["why"], (r["ops"], r["why"]))
r = d(ops=ops(), codex_use=("UNMEASURED", "COULD NOT LOOK: no timed pass has read codex in the last 20 min"))
check("the plan could not be looked at -> the Codex advice is UNMEASURED, never OK", r["ops"]["codex"] == "UNMEASURED", r["ops"])
r = d(ops=ops())
check("no answer from the plan at all -> UNMEASURED", r["ops"]["codex"] == "UNMEASURED", r["ops"])
r = d(ops=ops(steve_unowned_stall_min=45.0))
check("Steve stalled 45 min unowned -> STALLED advice", r["ops"]["steve_lane"] == "STALLED" and "Steve lane STALLED" in r["why"],
      r["ops"])
r = d(ops=ops(steve_invalid_streak=3))
check("3 INVALID in a row -> INVALID_STREAK advice", r["ops"]["steve_lane"] == "INVALID_STREAK", r["ops"])
r = d(ops={"ok": False, "why": "ops watch status is 90 min old (rm-ops-watch.timer stopped?)"})
check("a stale ops status is ignored and named", seats(r) == base_seats and "90 min old" in r["why"]
      and r["ops"]["disk"] == "UNMEASURED", r["why"])
r = d(ops=ops(root_free_gb=150.0), session_pct_used=95.0)
check("the session brake still zeroes everything under a disk brake", r["n_total"] == 0, r["seats"])
od = tmp / "ops_watch_unit"
od.mkdir(parents=True, exist_ok=True)
os.environ["RM_OPS_WATCH_DIR"] = str(od)
(od / "status.json").write_text(json.dumps({"t": NOW - 600, "points": {
    "disk.root_free_gb": {"v": 100.0, "m": "MEASURED"}, "codex.runway": {"v": 0.5, "m": "ESTIMATE"},
    "steve.unowned_stall_min": {"v": None, "m": "UNMEASURED"}, "steve.invalid_streak": {"v": 4, "m": "MEASURED"}},
    "alarms": {"DISK_LOW:disk.root_free_gb": {"state": "OPEN"}, "X:y": {"state": "CLEARED"}}}))
oi = SA.ops_inputs(NOW, R)
check("ops_inputs reads MEASURED points, Codex ESTIMATE, drops UNMEASURED, lists open alarms",
      oi["ok"] and oi["root_free_gb"] == 100.0 and oi["codex_runway"] == 0.5 and oi["steve_unowned_stall_min"] is None
      and oi["steve_invalid_streak"] == 4 and oi["alarms_open"] == ["DISK_LOW:disk.root_free_gb"], oi)
oi = SA.ops_inputs(NOW + 3 * H, R)
check("ops_inputs: a status 3 h old is not ok", not oi["ok"] and "old" in oi["why"], oi)
(od / "status.json").write_text(json.dumps({"t": NOW - 600, "points": {
    "disk.root_free_gb": {"v": 50.0, "m": "ESTIMATE"}, "codex.runway": {"v": 0.4, "m": "ESTIMATE"},
    "steve.unowned_stall_min": {"v": 90, "m": "ESTIMATE"}, "steve.invalid_streak": {"v": 9, "m": "ESTIMATE"}}}))
oi = SA.ops_inputs(NOW, R)
check("ops_inputs: ESTIMATE disk and Steve readings are dropped; a Codex ESTIMATE counts",
      oi["ok"] and oi["root_free_gb"] is None and oi["steve_unowned_stall_min"] is None
      and oi["steve_invalid_streak"] is None and oi["codex_runway"] == 0.4, oi)
r = d(ops=oi)
check("an ESTIMATE low disk applies no brake", r["ops"]["disk"] == "UNMEASURED" and seats(r) == base_seats, r["ops"])
(od / "status.json").write_text(json.dumps({"t": NOW - 600, "points": {
    "disk.root_free_gb": {"v": "150", "m": "MEASURED"}, "codex.runway": {"v": None, "m": "MEASURED"},
    "steve.invalid_streak": {"v": float("inf"), "m": "MEASURED"}, "steve.state": {"v": 3, "m": "MEASURED"},
    "steve.unowned_stall_min": [1]}, "alarms": {"a": "OPEN"}}))
oi = SA.ops_inputs(NOW, R)
check("ops_inputs: malformed values (string GB, Infinity, a list point, a non-dict alarm) are ignored, not a crash",
      oi["ok"] and oi["root_free_gb"] is None and oi["steve_invalid_streak"] is None and oi["steve_state"] is None
      and oi["steve_unowned_stall_min"] is None and oi["alarms_open"] == [], oi)
r = d(ops=oi)
check("decide() survives a malformed ops status", r["ops"]["disk"] == "UNMEASURED", r["ops"])
for bad_t in ("NaN", "Infinity", None, True):
    (od / "status.json").write_text(json.dumps({"t": float(bad_t) if isinstance(bad_t, str) else bad_t, "points": {
        "disk.root_free_gb": {"v": 100.0, "m": "MEASURED"}}}))
    oi = SA.ops_inputs(NOW, R)
    check(f"ops_inputs: status time {bad_t!r} is not fresh", not oi["ok"], oi)

(od / "status.json").write_text('{"t": 1' + '0' * 400 + ', "points": {}}')
oi = SA.ops_inputs(NOW, R)
check("ops_inputs: a status time too big for a float is not fresh, not a crash", not oi["ok"], oi)
(od / "status.json").write_text(json.dumps({"t": NOW + 3600, "points": {"disk.root_free_gb": {"v": 1.0, "m": "MEASURED"}}}))
oi = SA.ops_inputs(NOW, R)
check("ops_inputs: a status stamped an hour in the future is not fresh", not oi["ok"] and "future" in oi["why"], oi)

# ---- GPT round K (2026-10-27): tightening fixes
r = d({"token_mode": "BURN", "since": NOW - 3 * H}, week_pct_left=2.0, week_pct_used=90.0)
check("BURN with P under the ALMOST_OUT line goes straight to ALMOST_OUT, not SWEEP",
      r["token_mode"] == "ALMOST_OUT", (r["token_mode"], r["inputs"]["P"]))
r = d(session_pct_used=95.0, source="STALE")
check("a STALE 5-hour reading brakes nothing (it may predate the reset)",
      r["n_total"] > 0 and "not braking" in r["why"], (r["seats"], r["why"]))
r = d(session_pct_used=95.0, source="ESTIMATE")
check("an ESTIMATE 5-hour reading brakes nothing", r["n_total"] > 0, r["seats"])
r = d({"token_mode": "SWEEP", "since": NOW - H, "total": 40}, source="UNMEASURED", week_pct_left=None,
      hours_to_week_reset=None, week_pct_used=None)
check("blind: a held total from an expired override is cut to the held mode's ceiling",
      r["n_total"] <= R["token"]["SWEEP"]["n"], (r["n_total"], r["why"]))
r = d(override=ov(mode="cross_hold_h"))
check("an override naming a scalar token key is not a mode (no crash, no relabel)",
      not r["mode"].startswith("cross_hold_h"), r["mode"])

r = d(override=ov(mode=["CRUISE"]))
check("an override whose mode is a list is not a mode (no crash)", r["mode"].endswith("+OWNER"), r["mode"])

r = d({"token_mode": "CRUISE", "since": NOW - 5 * H, "pending": {"to": "BURN", "since": NOW - 2.5 * H}, "total": 6},
      week_pct_left=10.0, week_pct_used=90.0, hours_to_week_reset=3.0)
check("BURN is never entered inside its own exit window (3 h to reset)", r["token_mode"] != "BURN", r["token_mode"])
r = d({"token_mode": "CRUISE", "since": NOW - 5 * H, "total": 6}, week_pct_used=99.0, week_pct_left=1.0,
      hours_to_week_reset=None)
check("MEASURED 99% used with no reset time is DARK, not a held CRUISE", r["token_mode"] == "DARK"
      and r["n_total"] <= R["token"]["DARK"]["n"], (r["token_mode"], r["n_total"]))

r = d({"token_mode": "CRUISE", "since": NOW - 5 * H, "queue_mode": "PAYDOWN"}, A1=20, D1=None)
check("an unmeasured D1 does not clear PAYDOWN", r["queue_mode"] == "PAYDOWN", r["queue_mode"])
r = d(override=ov(n=None, seats={"bench": 0}))
check("an override for seat 'bench' zeroes BENCH, never adds a 'bench' seat beside it",
      r["seats"].get("BENCH") == 0 and "bench" not in r["seats"], r["seats"])

# ---- review round P fixes
r = d({"token_mode": "CRUISE", "since": NOW - 5 * H, "queue_mode": "PAYDOWN"}, A1=None, D1=None)
check("PAYDOWN held when both queue counts are unmeasured", r["queue_mode"] == "PAYDOWN", r["queue_mode"])
r = d({"token_mode": "CRUISE", "since": NOW - 5 * H, "queue_mode": "CLEAR"}, A1=None, D1=None)
check("both queue counts unmeasured from CLEAR stays UNMEASURED", r["queue_mode"] == "UNMEASURED", r["queue_mode"])

ST = {"token_mode": "CRUISE", "since": NOW - 5 * H, "overage_h": 4.0, "overage_t": NOW - H, "total": 6}
r = d(ST, helpers_running={"BENCH": None, "MATURATION": None}, presence_unused=True)
check("unavailable helper counts do not credit overage debt", r["overage"]["owed_h"] == 4.0
      and r["overage"]["credited_h"] == 0 and "unavailable" in r["why"], (r["overage"], r["why"]))
r = d(ST, helpers_running={"BENCH": 0, "MATURATION": 0})
check("measured zero helpers still credits (control)", r["overage"]["credited_h"] > 0, r["overage"])
with tempfile.TemporaryDirectory() as td:
    _env_keys = ("RM_SLOT_PROJECTS", "RM_SLOT_OWNER_LEDGER", "RM_STREAMS_DIR", "RM_OPS_WATCH_DIR", "RM_CLAUDE_ACCOUNT")
    _saved_env = {k: os.environ.get(k) for k in _env_keys}
    _mn_save = SA.meter_now
    os.environ.update(RM_SLOT_PROJECTS=td, RM_SLOT_OWNER_LEDGER=str(Path(td) / "OWNER.jsonl"),
                      RM_STREAMS_DIR=td, RM_OPS_WATCH_DIR=td, RM_CLAUDE_ACCOUNT=AL.fake_switcher(_CA, "system"))
    SA.meter_now = lambda now: {"accounts": {}}
    try:
        _gm = SA.gather(NOW, R)
    finally:
        SA.meter_now = _mn_save
        for k, v in _saved_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    check("a missing transcript dir reads None, not 0",
          _gm["helpers_running"] == {"BENCH": None} and _gm["helper_spans"] == {"BENCH": None},
          (_gm["helpers_running"], _gm["helper_spans"]))

r = d(override=ov(mode="BURN", n=None, seats=None))
check("a mode-only override splits the mode total by the MATURATION share, not all to BENCH",
      r["seats"]["MATURATION"] == int(R["token"]["BURN"]["n"] * R["split"]["builder_share"]) and r["n_total"] == R["token"]["BURN"]["n"],
      (r["seats"], r["mode"]))

u, e = SA.override_until(None, None, None, NOW)
check("set without --hours and no known reset is an error, not 24 h", u is None and e and "unavailable" in e, (u, e))
u, e = SA.override_until(None, None, "2026-10-29T13:00-07:00", NOW)
check("set without --hours takes the meter's reset when nothing is persisted", u == "2026-10-29T13:00-07:00" and e is None, (u, e))
u, e = SA.override_until(None, "2026-10-01T00:00-07:00", None, NOW)
check("a persisted reset already past is not used", u is None and e, (u, e))
u, e = SA.override_until(2, None, None, NOW)
check("--hours still works with no reset", e is None and u, (u, e))

# ---- session cap (Conductor session mode)
CAP = 6.0
sit = lambda left=40.0, last=NOW - 0.5 * H: {"sitting": {"start": NOW - 1 * H, "start_left": left, "last_active": last,  # noqa: E731
                                                          "reset_at": "2026-10-28T13:00-07:00"}}
r = d(sit(), session_cap_pct=CAP, owner_window_t=NOW - 0.5 * H, week_pct_left=33.0, week_pct_used=67.0)
check("cap: a 7-point drop since sitting start -> BENCH 0 with the reason",
      r["seats"]["BENCH"] == 0 and "session cap reached: 7.0% of the week this sitting" in r["why"], (r["seats"], r["why"]))
r = d(sit(), session_cap_pct=CAP, owner_window_t=NOW - 0.5 * H, week_pct_left=36.0, week_pct_used=64.0)
check("cap: a 4-point drop leaves BENCH alone", r["seats"]["BENCH"] > 0 and "reached" not in r["why"], (r["seats"], r["why"]))
r = d(sit(), session_cap_pct=CAP, owner_window_t=NOW - 0.5 * H, week_pct_left=34.0, week_pct_used=66.0)
check("cap: exactly the cap (6.0) refuses", r["seats"]["BENCH"] == 0, r["seats"])
r = d({}, session_cap_pct=CAP, owner_window_t=NOW - 600, week_pct_left=40.0)
st = r["state"]["sitting"]
check("cap: first message after idle stamps a sitting at the current week_left", st["start_left"] == 40.0 and st["start"] == NOW - 600, st)
r = d(sit(), session_cap_pct=CAP, owner_window_t=NOW - 600, week_pct_left=20.0)
check("cap: a message 30 min into a live sitting keeps the old start (no reset of the allowance)",
      r["state"]["sitting"]["start_left"] == 40.0 and r["seats"]["BENCH"] == 0, r["state"]["sitting"])
old = {"sitting": {"start": NOW - 9 * H, "start_left": 60.0, "last_active": NOW - 5 * H, "reset_at": "2026-10-28T13:00-07:00"}}
r = d(old, session_cap_pct=CAP, owner_window_t=NOW - 300, week_pct_left=40.0)
check("cap: >= 2 h idle starts a fresh sitting, the old drop is forgotten", r["seats"]["BENCH"] > 0
      and r["state"]["sitting"]["start_left"] == 40.0, (r["seats"], r["state"]["sitting"]))
r = d(old, session_cap_pct=CAP, owner_window_t=None, week_pct_left=10.0)
check("cap: a dead sitting (idle > 2 h, no new message) caps nothing", r["seats"]["BENCH"] > 0, r["seats"])
# F9: the stamp survives a burn-account switch / weekly reset (re-based, drop carried)
def sit2(**kw):
    s0 = sit()["sitting"]
    s0.update({"account": "acctA", "carried": 0.0, "last_left": 34.0}, **kw)
    return {"sitting": s0}
r = d(sit2(), session_cap_pct=CAP, owner_window_t=NOW - 600, account="acctB", week_pct_left=80.0, week_pct_used=20.0)
sg = r["state"]["sitting"]
check("F9: account switch re-bases: 6 spent on A carried, B counted from its own reading, cap reached on the carry",
      sg["account"] == "acctB" and sg["start_left"] == 80.0 and sg["carried"] == 6.0 and r["seats"]["BENCH"] == 0, (sg, r["seats"]))
r = d(sit2(carried=2.0, last_left=39.0), session_cap_pct=CAP, owner_window_t=NOW - 600, account="acctB", week_pct_left=80.0, week_pct_used=20.0)
check("F9: after a switch, a 1-point spend on B plus 3 carried is under the cap, not a meaningless 40-point difference",
      r["state"]["sitting"]["carried"] == 3.0 and r["seats"]["BENCH"] > 0 and "reached" not in r["why"], (r["state"]["sitting"], r["why"]))
r = d(sit2(account="acctB", start_left=80.0, carried=3.0, last_left=80.0), session_cap_pct=CAP, owner_window_t=NOW - 600,
      account="acctB", week_pct_left=76.0, week_pct_used=24.0)
check("F9: carried 3 + 4 spent on B = 7 >= cap refuses", r["seats"]["BENCH"] == 0, (r["state"]["sitting"], r["why"]))
r = d(dict(sit2(), bench_n=2), session_cap_pct=CAP, owner_window_t=NOW - 600, account="acctB", source="UNMEASURED",
      week_pct_left=None, week_pct_used=None)
check("F9: switch with no measured reading: UNMEASURED hold, stamp not re-based, never unlimited",
      "session cap UNMEASURED" in r["why"] and r["seats"]["BENCH"] <= 2 and r["state"]["sitting"]["account"] == "acctA",
      (r["why"], r["state"]["sitting"]))
r = d(sit2(), session_cap_pct=CAP, owner_window_t=NOW - 600, account="acctA", week_resets_at="2026-11-04T13:00-07:00",
      week_pct_left=100.0, week_pct_used=0.0)
sg = r["state"]["sitting"]
check("F9: weekly reset mid-sitting carries the drop (6) instead of starting a new sitting", sg["carried"] == 6.0
      and sg["start"] == NOW - 1 * H and r["seats"]["BENCH"] == 0, (sg, r["seats"]))
r = d({"sitting": dict(sit()["sitting"])}, session_cap_pct=CAP, owner_window_t=NOW - 600, account="acctB", week_pct_left=36.0)
check("F9: an old unstamped sitting adopts the account without a spurious carry",
      r["state"]["sitting"]["carried"] == 0.0 or r["state"]["sitting"].get("carried") in (None, 0.0), r["state"]["sitting"])
# review U F9: reset_at jitter on ONE account (account_usage series.jsonl, 2026-10-27: lukas 16:00 x70 / 15:59 x5,
# steven 15:00 / 15:00:00 / 14:59, system 13:00 / 12:59) is the same reset: no re-base, no lost drop
JIT = ["2026-10-28T16:00-07:00", "2026-10-28T15:59-07:00", "2026-10-28T16:00-07:00", "2026-10-28T15:59-07:00",
       "2026-10-28T16:00:00-07:00", "2026-10-28T15:59-07:00"]
st_, drop = {}, None
for i, (left, ra) in enumerate(zip([50.0, 48.0, 46.0, 44.0, 42.0, 40.0], JIT)):
    sg, live, drop, _ = SA.sitting_step({"owner_window_t": NOW - 3000 + i * 300, "source": "MEASURED",
                                         "week_pct_left": left, "week_resets_at": ra, "account": "lukas"},
                                        st_, NOW - 3000 + i * 300)
    st_ = {"sitting": sg}
check("F9 jitter: 50 -> 40 with reset_at flipping 16:00/15:59 is a drop of 10 (was 2 before the tolerance)",
      drop == 10.0 and st_["sitting"]["carried"] == 0.0 and st_["sitting"]["start_left"] == 50.0, (drop, st_))
check("F9 jitter: same_reset sees the real variants as one reset, a week apart as two",
      SA.same_reset("2026-10-28T15:00-07:00", "2026-10-28T14:59-07:00")
      and SA.same_reset("2026-10-28T15:00:00-07:00", "2026-10-28T15:00-07:00")
      and not SA.same_reset("2026-10-28T13:00-07:00", "2026-11-04T13:00-07:00")
      and not SA.same_reset(None, "2026-10-28T13:00-07:00"), "same_reset")
sg, _, drop, _ = SA.sitting_step({"owner_window_t": NOW - 60, "source": "MEASURED", "week_pct_left": 100.0,
                                  "week_resets_at": "2026-11-04T16:00-07:00", "account": "lukas"}, st_, NOW - 60)
check("F9 jitter: a real weekly reset still re-bases and carries the 10", sg["carried"] == 10.0 and drop == 10.0,
      (sg, drop))
legacy = {"sitting": {"start": NOW - H, "start_left": 50.0, "last_active": NOW - 600, "account": "acctA",
                      "reset_at": "2026-10-28T16:00-07:00", "carried": 0.0}}
sg, _, drop, _ = SA.sitting_step({"owner_window_t": NOW - 60, "source": "MEASURED", "week_pct_left": 70.0,
                                  "week_resets_at": "2026-10-28T16:00-07:00", "account": "acctB"}, legacy, NOW - 60)
check("F9 LOW: a legacy stamp with no last_left re-bases as a fresh base (carried stays a number, not held)",
      sg["carried"] == 0.0 and drop == 0.0 and sg["start_left"] == 70.0, (sg, drop))
r = d(dict(sit(), bench_n=2), session_cap_pct=CAP, owner_window_t=NOW - 600, source="UNMEASURED", week_pct_left=None,
      week_pct_used=None)
check("cap: unmeasured reading holds BENCH at the last count and says UNMEASURED",
      r["seats"]["BENCH"] <= 2 and "session cap UNMEASURED" in r["why"] and r["state"]["bench_n"] == 2, (r["seats"], r["why"]))
r = d(sit(), session_cap_pct=CAP, owner_window_t=NOW - 600, source="STALE", week_pct_left=10.0)
check("cap: a STALE reading is unmeasured too, never 'unlimited'", "session cap UNMEASURED" in r["why"], r["why"])
r = d(sit(), session_cap_pct=None, owner_window_t=NOW - 600, week_pct_left=10.0)
check("cap: no cap configured -> no cap line", "session cap" not in r["why"], r["why"])
r = d(sit(), session_cap_pct=CAP, owner_window_t=NOW - 600, week_pct_left=20.0, override=ov(n=4, seats=None, mode=None))
check("cap: his word stands over the cap", r["seats"]["BENCH"] == 4, r["seats"])
cap_inputs = dict(owner_window_t=NOW - 600, week_pct_left=33.0, week_pct_used=67.0)
uncapped = d(sit(), **cap_inputs)
r = d(sit(), session_cap_pct=CAP, **cap_inputs)
check("cap: MATURATION keeps its positive allocation when BENCH reaches the sitting cap",
      uncapped["seats"]["MATURATION"] > 0 and seats(r) == (0, uncapped["seats"]["MATURATION"]),
      (uncapped["seats"], r["seats"]))
check("cap: the shipped schedule has no session cap (owner 2026-11-04: all token limits rescinded)",
      SA.session_cap_pct() is None, SA.session_cap_pct())
_sch = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
_was = os.environ.get("RM_DISPATCHER_SCHEDULE")
try:
    json.dump({"roles": [{"name": "Conductor", "session_week_pct_cap": 6}]}, _sch)
    _sch.close()
    os.environ["RM_DISPATCHER_SCHEDULE"] = _sch.name
    check("cap: a configured value is read from the schedule", SA.session_cap_pct() == 6.0, SA.session_cap_pct())
finally:
    if _was is None:
        os.environ.pop("RM_DISPATCHER_SCHEDULE", None)
    else:
        os.environ["RM_DISPATCHER_SCHEDULE"] = _was
    try:
        os.unlink(_sch.name)
    except OSError:
        pass

# ---- code-review night 2026-10-27 (slot_allocator full-file review)
# S1: a one-minute reset_at jitter is the same reset for the token dial too, not a reset that drops ALMOST_OUT
r = d(ao, week_pct_left=30.0, week_resets_at="2026-10-28T12:59-07:00")
check("S1: reset_at jitter (13:00 -> 12:59) keeps ALMOST_OUT's hysteresis (P 0.88 not held 2 h)",
      r["token_mode"] == "ALMOST_OUT", (r["token_mode"], r["state"]))
# S2: a sitting that began unmeasured on account A, then measured on B: A's spend is unknown, held - never zero
sg, _, drop, _ = SA.sitting_step({"owner_window_t": NOW - 600, "source": "UNMEASURED", "week_pct_left": None,
                                  "week_resets_at": "2026-10-28T16:00-07:00", "account": "acctA"}, {}, NOW - 600)
sg, _, drop, _ = SA.sitting_step({"owner_window_t": NOW - 60, "source": "MEASURED", "week_pct_left": 80.0,
                                  "week_resets_at": "2026-10-28T16:00-07:00", "account": "acctB"}, {"sitting": sg}, NOW - 60)
check("S2: unmeasured start on A then a reading on B holds the drop unknown (None), not 0",
      drop is None and sg.get("carried") is None, (drop, sg))
sg2, _, drop2, _ = SA.sitting_step({"owner_window_t": NOW - 30, "source": "MEASURED", "week_pct_left": 70.0,
                                    "week_resets_at": "2026-10-28T16:00-07:00", "account": "acctB"}, {"sitting": sg}, NOW - 30)
check("S2: ... and stays held on the next reading", drop2 is None, (drop2, sg2))
sg3, _, drop3, _ = SA.sitting_step({"owner_window_t": NOW - 60, "source": "MEASURED", "week_pct_left": 80.0,
                                    "week_resets_at": "2026-10-28T16:00-07:00", "account": "acctA"},
                                   {"sitting": {"start": NOW - 600, "start_left": None, "last_active": NOW - 600,
                                                "account": "acctA", "reset_at": "2026-10-28T16:00-07:00",
                                                "carried": 0.0, "last_left": None}}, NOW - 60)
check("S2 control: unmeasured start then a reading on the SAME account takes it as the base (drop 0)",
      drop3 == 0.0 and sg3["start_left"] == 80.0, (drop3, sg3))
# S3: two writers (the scheduled tick and a manual `now --write`) must not share one temp file
_sd_old = os.environ.get("RM_STREAMS_DIR")
with tempfile.TemporaryDirectory() as _td:
    os.environ["RM_STREAMS_DIR"] = _td
    _real_replace, _nested = SA.os.replace, []

    def _racing_replace(src, dst):
        if not _nested:  # a second writer lands between this writer's temp write and its replace
            _nested.append(1)
            SA.write_atomic(Path(_td) / "allocation.json", json.dumps({"who": "second"}))
        return _real_replace(src, dst)
    SA.os.replace = _racing_replace
    err = None
    try:
        SA.write_atomic(Path(_td) / "allocation.json", json.dumps({"who": "first"}))
    except Exception as e:  # noqa: BLE001
        err = e
    finally:
        SA.os.replace = _real_replace
    got = json.loads((Path(_td) / "allocation.json").read_text(encoding="utf-8"))
    left_over = sorted(p.name for p in Path(_td).iterdir() if p.name != "allocation.json")
    check("S3: an interleaved second writer neither crashes the first nor publishes in its name",
          err is None and got == {"who": "first"} and not left_over, (err, got, left_over))
    # O1: `set` publishes his override by replace, never truncate-then-write (a collector reading mid-write saw
    # no override and published an allocation without his word)
    _replaced = []

    def _rec_replace(src, dst):
        _replaced.append(Path(dst).name)
        return _real_replace(src, dst)
    SA.os.replace = _rec_replace
    try:
        rc = SA.main(["set", "--n", "0", "--seat", "BENCH", "--owner-said", "bench off", "--hours", "2"])
    finally:
        SA.os.replace = _real_replace
    ov_now = json.loads((Path(_td) / "slot_override.json").read_text(encoding="utf-8"))
    left_over = sorted(p.name for p in Path(_td).iterdir()
                       if p.name not in ("allocation.json", "slot_override.json", "slot_override.json.lock"))
    check("O1: set writes slot_override.json by atomic replace, leaving no temp file",
          rc == 0 and "slot_override.json" in _replaced and ov_now["seats"] == {"BENCH": 0} and not left_over,
          (rc, _replaced, ov_now, left_over))
if _sd_old is None:
    os.environ.pop("RM_STREAMS_DIR", None)
else:
    os.environ["RM_STREAMS_DIR"] = _sd_old
# P1: a plan against a STALE/UNMEASURED reading is refused, never approved from an unusable number
for _src in ("STALE", "UNMEASURED"):
    ok, why = SA.check_plan(dict(stv(80.0, 150.0), source=_src), 10.0, NOW, PLAN)
    check(f"P1: check_plan refuses a {_src} reading of a lent account", not ok and "unmeasured" in why, why)
ok, why = SA.check_plan(stv(80.0, 150.0), 10.0, NOW, PLAN)
check("P1 control: the same ESTIMATE reading is allowed", ok, why)
_mn, _lr, _lp = SA.meter_now, SA.load_rules, SA.lent_plan
SA.lent_plan = lambda plan=None: (plan or PLAN, None)       # the CLI reads this plan, never the store's
SA.meter_now = lambda now: {"accounts": {"steven": {"week_pct_left": 80.0, "week_pct_used": 20.0,
                                                    "hours_to_week_reset": 150.0, "source": "STALE",
                                                    "week_resets_at": SA.iso_local(NOW + 150 * H)}}}
try:
    rc = SA.main(["plan", "--account", "steven", "--draw", "10"])
finally:
    SA.meter_now, SA.load_rules = _mn, _lr
check("P1: the plan CLI passes the reading's source on (a STALE meter is refused, rc 2)", rc == 2, rc)

# S4: an override naming only MATURATION leaves BENCH's sitting cap in force
r = d(sit(), session_cap_pct=CAP, owner_window_t=NOW - 0.5 * H, week_pct_left=33.0, week_pct_used=67.0,
      override=ov(n=2, seats={"MATURATION": 2}, mode=None))
check("S4: a MATURATION-only override keeps BENCH's session cap (BENCH 0, MATURATION 2)",
      r["seats"]["BENCH"] == 0 and r["seats"]["MATURATION"] == 2 and "session cap reached" in r["why"], (r["seats"], r["why"]))
r = d(sit(), session_cap_pct=CAP, owner_window_t=NOW - 0.5 * H, week_pct_left=33.0, week_pct_used=67.0,
      override=ov(n=3, seats={"bench": 3}, mode=None))
check("S4 control: an override naming BENCH stands over the cap", r["seats"]["BENCH"] == 3, r["seats"])
# S5: a blind (STALE) reading carrying the next week's reset_at must not consume the reset unapplied
r = d(ao, source="STALE", week_pct_left=100.0, week_pct_used=0.0, hours_to_week_reset=167.0,
      week_resets_at="2026-11-04T13:00-07:00")
check("S5: a STALE reading holds the mode and keeps the old reset_at in state",
      r["token_mode"] == "ALMOST_OUT" and SA.epoch(r["state"]["reset_at"]) == SA.epoch("2026-10-28T13:00-07:00"),
      (r["token_mode"], r["state"].get("reset_at")))
r = d(r["state"], week_pct_left=100.0, week_pct_used=0.0, hours_to_week_reset=167.0,
      week_resets_at="2026-11-04T13:00-07:00")
check("S5: ... so the first MEASURED reading of the new week still ends ALMOST_OUT at once",
      r["token_mode"] == "CRUISE", r["token_mode"])
# S6: account_usage marks an old poll with stale=True and keeps source MEASURED: the plan and the spare list see STALE
SA.meter_now = lambda now: {"accounts": {"steven": {"week_pct_left": 80.0, "week_pct_used": 20.0,
                                                    "hours_to_week_reset": 150.0, "source": "MEASURED", "stale": True,
                                                    "week_resets_at": SA.iso_local(NOW + 150 * H)}}}
_s6_keys = ("RM_SLOT_PROJECTS", "RM_SLOT_OWNER_LEDGER", "RM_STREAMS_DIR", "RM_OPS_WATCH_DIR", "RM_CLAUDE_ACCOUNT")
_s6_saved = {k: os.environ.get(k) for k in _s6_keys}
os.environ.update(RM_SLOT_PROJECTS=str(tmp / "projects"), RM_SLOT_OWNER_LEDGER=str(owner),
                  RM_STREAMS_DIR=str(streams), RM_OPS_WATCH_DIR=str(tmp / "ops_watch"),
                  RM_CLAUDE_ACCOUNT=AL.fake_switcher(_CA, "system"))
try:
    rc = SA.main(["plan", "--account", "steven", "--draw", "10"])
    g = SA.gather(NOW, R)
finally:
    SA.meter_now, SA.load_rules, SA.lent_plan = _mn, _lr, _lp
    for k, v in _s6_saved.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v
check("S6: plan refuses a MEASURED reading flagged stale (rc 2)", rc == 2, rc)
check("S6: gather lists no spare from a stale reading", not [x for x in g["spare"] if x["account"] == "steven"],
      g["spare"])
# A seat-specific set must read, merge and replace under the same lock as clear.
with tempfile.TemporaryDirectory() as _td:
    os.environ["RM_STREAMS_DIR"] = _td
    _read, _replace, _unlink = SA.read_json, SA.write_atomic, Path.unlink
    observed = []

    def probe_override_lock(action):
        with open(Path(_td) / "slot_override.json.lock", "a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                observed.append((action, True))
            else:
                observed.append((action, False))

    def read_override(path):
        if path.name == "slot_override.json":
            probe_override_lock("read")
        return _read(path)

    def replace_override(path, content):
        probe_override_lock("replace")
        return _replace(path, content)

    def unlink_override(path, *args, **kwargs):
        if path.name == "slot_override.json":
            probe_override_lock("clear")
        return _unlink(path, *args, **kwargs)

    SA.read_json, SA.write_atomic, Path.unlink = read_override, replace_override, unlink_override
    try:
        for seat in ("BENCH", "MATURATION"):
            SA.main(["set", "--seat", seat, "--n", "2", "--owner-said", "two", "--hours", "1"])
        override_path = Path(_td) / "slot_override.json"
        check("seat-specific words coexist", _read(override_path)["seats"] == {"BENCH": 2, "MATURATION": 2})
        SA.main(["clear"])
        check("seat-specific set and clear use one lock for the entire update",
              observed == [("read", True), ("replace", True)] * 2 + [("clear", True)]
              and not override_path.exists(), observed)
    finally:
        SA.read_json, SA.write_atomic, Path.unlink = _read, _replace, _unlink
        if _sd_old is None:
            os.environ.pop("RM_STREAMS_DIR", None)
        else:
            os.environ["RM_STREAMS_DIR"] = _sd_old

# S7: an older decision never overwrites a newer one in allocation.json (scheduled tick vs manual `now --write`)
with tempfile.TemporaryDirectory() as _td:
    os.environ["RM_STREAMS_DIR"] = _td
    try:
        SA.write({"t": NOW + 10, "who": "newer"})
        wrote = SA.write({"t": NOW, "who": "older"})
        got = json.loads((Path(_td) / "allocation.json").read_text(encoding="utf-8"))
        check("S7: a decision computed before the published one is not written over it",
              got["who"] == "newer" and wrote is False, (got, wrote))
        wrote = SA.write({"t": NOW + 20, "who": "newest"})
        got = json.loads((Path(_td) / "allocation.json").read_text(encoding="utf-8"))
        check("S7 control: a newer decision replaces it", got["who"] == "newest" and wrote is not False, (got, wrote))
    finally:
        if _sd_old is None:
            os.environ.pop("RM_STREAMS_DIR", None)
        else:
            os.environ["RM_STREAMS_DIR"] = _sd_old

# S8: two of his messages between checks: 1 h 59 min then 2 h 01 min after the stamp's last_active. The newest alone
# looks like a 2 h idle gap (a fresh sitting, spend forgotten); the one before it shows he never left.
T0 = NOW - 3 * H
st8 = {"sitting": {"start": T0 - H, "start_left": 40.0, "last_active": T0, "account": "acctA",
                   "reset_at": "2026-10-28T16:00-07:00", "carried": 0.0, "last_left": 35.0}}
i8 = {"source": "MEASURED", "week_pct_left": 33.0, "week_resets_at": "2026-10-28T16:00-07:00", "account": "acctA",
      "owner_window_t": T0 + 2.0 * H + 60, "owner_window_ts": [T0 + 2.0 * H - 60, T0 + 2.0 * H + 60]}
sg, _, drop, _ = SA.sitting_step(i8, st8, T0 + 2.0 * H + 120)
check("S8: a message inside the idle gap keeps the sitting (drop 7, start unchanged)",
      drop == 7.0 and sg["start"] == T0 - H and sg["last_active"] == T0 + 2.0 * H + 60, (drop, sg))
sg, _, drop, _ = SA.sitting_step(dict(i8, owner_window_ts=[T0 + 2.0 * H + 60]), st8, T0 + 2.0 * H + 120)
check("S8 control: a real 2 h gap still starts a new sitting", sg["start"] == T0 + 2.0 * H + 60 and drop == 0.0, (drop, sg))

# S9: the token dial's hysteresis belongs to one burn account: a switch starts the new account's dial fresh
r = d(dict(ao, account="acctA"), account="acctB", week_pct_left=30.0)
check("S9: ALMOST_OUT on acctA does not hold acctB (P 0.88) at one helper", r["token_mode"] == "CRUISE"
      and r["state"].get("account") == "acctB", (r["token_mode"], r["state"].get("account")))
r = d(dict(ao, account="acctA"), account="acctA", week_pct_left=30.0)
check("S9 control: the same account keeps ALMOST_OUT's hold", r["token_mode"] == "ALMOST_OUT", r["token_mode"])
# S10: a writer computes AND publishes under the one lock, so two writers cannot both build on the same old state
with tempfile.TemporaryDirectory() as _td:
    os.environ["RM_STREAMS_DIR"] = _td
    _cmp, seen = SA.compute, []

    def _probe_compute(*a, **k):
        with open(Path(_td) / "allocation.json.lock", "a") as lk:
            try:
                fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
                fcntl.flock(lk, fcntl.LOCK_UN)
                seen.append("unlocked")
            except BlockingIOError:
                seen.append("locked")
        return {"t": NOW + len(seen), "at": "x", "mode": "CRUISE", "n": 1, "seats": {"BENCH": 1}, "why": "w",
                "n_total": 1, "token_mode": "CRUISE", "queue_mode": "CLEAR", "presence": "-", "inputs": {}}
    SA.compute = _probe_compute
    try:
        err = None
        try:
            SA.publish(NOW)
            SA.main(["now", "--write", "--json"])
        except Exception as e:  # noqa: BLE001
            err = e
    finally:
        SA.compute = _cmp
        if _sd_old is None:
            os.environ.pop("RM_STREAMS_DIR", None)
        else:
            os.environ["RM_STREAMS_DIR"] = _sd_old
    check("S10: publish() and `now --write` compute while holding the allocation lock", err is None
          and seen == ["locked", "locked"], (err, seen))

# S11: helpers that ran within the allowance in force over the elapsed interval owe nothing when the new base drops
r = d({"overage_t": NOW - 0.25 * H, "overage_base": {"BENCH": 5, "MATURATION": 1}, "token_mode": "ALMOST_OUT",
       "since": NOW - 5 * H, "reset_at": "2026-10-28T13:00-07:00"},
      week_pct_left=10.0, week_pct_used=90.0, helpers_running={"BENCH": 5, "MATURATION": 1}, owner_window_min=2.0)
check("S11: a drop of the base to ALMOST_OUT charges no overage for the interval run under BENCH 5 / MATURATION 1",
      r["overage"]["accrued_h"] == 0 and isinstance(r["state"].get("overage_base"), dict)
      and r["state"]["overage_base"].get("BENCH", 0) <= 1, (r["overage"], r["state"].get("overage_base")))
r = d({"overage_t": NOW - 0.25 * H, "overage_base": {"BENCH": 1, "MATURATION": 0}}, helpers_running={"BENCH": 5, "MATURATION": 1},
      owner_window_min=2.0)
check("S11 control: above the interval's allowance is charged (5 helper over 1/0 x 0.25 h = 1.25)",
      abs(r["overage"]["accrued_h"] - 1.25) < 1e-6, r["overage"])
# S12: `set` until the reset takes the CURRENT burn account's reset, not the one persisted for the account before
with tempfile.TemporaryDirectory() as _td:
    os.environ["RM_STREAMS_DIR"] = _td
    _t = time.time()
    a_reset, b_reset = SA.iso_local(_t + 2 * H), SA.iso_local(_t + 100 * H)
    (Path(_td) / "allocation.json").write_text(json.dumps({"t": _t - 60, "state": {"reset_at": a_reset, "account": "acctA"}}))
    _g = SA.gather
    SA.gather = lambda now, rules=None: {"account": "acctB", "source": "MEASURED", "week_resets_at": b_reset}
    try:
        rc = SA.main(["set", "--n", "4", "--owner-said", "four until reset"])
        ovr = json.loads((Path(_td) / "slot_override.json").read_text(encoding="utf-8"))
    finally:
        SA.gather = _g
        if _sd_old is None:
            os.environ.pop("RM_STREAMS_DIR", None)
        else:
            os.environ["RM_STREAMS_DIR"] = _sd_old
    check("S12: set without --hours lasts until the current burn account's reset", rc == 0
          and SA.epoch(ovr["until"]) == SA.epoch(b_reset), (rc, ovr.get("until"), b_reset))

# S13: across a weekly reset only the new week's part of the interval is charged (the old week's debt is forgiven)
_rs = NOW - 60
r = d({"overage_t": NOW - 0.25 * H, "overage_h": 3.0, "overage_base": {"BENCH": 1, "MATURATION": 0},
       "reset_at": SA.iso_local(_rs)}, week_resets_at=SA.iso_local(_rs + 168 * H), hours_to_week_reset=168.0,
      week_pct_left=100.0, week_pct_used=0.0, helpers_running={"BENCH": 8, "MATURATION": 0}, owner_window_min=2.0)
check("S13: a 15-min interval straddling the reset by 1 min charges 7 x 1/60 h, and forgives the 3",
      abs(r["overage"]["accrued_h"] - 7 / 60) < 0.01 and r["overage"]["forgiven_h"] == 3.0, r["overage"])

# S14: debt run up after the reset while the meter was blind survives the meter's recovery; only old-week debt is forgiven
_rs = NOW - 0.5 * H
r1 = SA.decide(inp(source="UNMEASURED", week_resets_at=None, week_pct_left=None, week_pct_used=None,
                   hours_to_week_reset=None, helpers_running={"BENCH": 8, "MATURATION": 0}, owner_window_min=2.0),
               {"overage_t": NOW - 1 * H, "overage_h": 3.0, "overage_base": {"BENCH": 1, "MATURATION": 0},
                "reset_at": SA.iso_local(_rs)}, R, NOW)
r1["state"]["overage_base"] = {"BENCH": 1, "MATURATION": 0}
r2 = SA.decide(inp(week_resets_at=SA.iso_local(_rs + 168 * H), hours_to_week_reset=167.0, week_pct_left=99.0,
                   week_pct_used=1.0, helpers_running={"BENCH": 8, "MATURATION": 0}, owner_window_min=2.0),
               r1["state"], R, NOW + 0.25 * H)
check("S14: recovery after a blind reset forgives the 3 + 3.5 old-week h, keeps the 3.5 post-reset h, adds 1.75",
      abs(r2["overage"]["forgiven_h"] - 6.5) < 0.01 and abs(r2["overage"]["owed_h"] - 5.25) < 0.01,
      (r1["overage"], r2["overage"]))

# S15: a reset that lands a little before the persisted time still rolls the debt over (the meter's 15:59 vs 16:00)
_rs = NOW + 30
r = d({"overage_t": NOW - 0.25 * H, "overage_h": 12.0, "overage_base": {"BENCH": 1, "MATURATION": 0},
       "reset_at": SA.iso_local(_rs)}, week_resets_at=SA.iso_local(_rs + 168 * H), hours_to_week_reset=168.0,
      week_pct_left=100.0, week_pct_used=0.0, helpers_running={"BENCH": 1, "MATURATION": 0}, owner_window_min=2.0)
check("S15: a measured next-week reset 30 s before the persisted reset forgives the 12 h", r["overage"]["forgiven_h"] == 12.0
      and r["overage"]["owed_h"] == 0, r["overage"])
# S16: a STALE reading that names the new week is not a reset: it forgives nothing and does not clear overage_post_h
_rs = NOW - 0.5 * H
r = d({"overage_t": NOW - 0.25 * H, "overage_h": 4.0, "overage_post_h": 4.0, "overage_base": {"BENCH": 1, "MATURATION": 0},
       "reset_at": SA.iso_local(_rs)}, source="STALE", week_resets_at=SA.iso_local(_rs + 168 * H), hours_to_week_reset=167.0,
      helpers_running={"BENCH": 8, "MATURATION": 0}, owner_window_min=2.0)
check("S16: a STALE next-week reset forgives nothing; owed 4 + 1.75 kept as post-reset debt",
      r["overage"]["forgiven_h"] == 0 and abs(r["overage"]["owed_h"] - 5.75) < 0.01
      and abs(r["state"].get("overage_post_h", 0) - 5.75) < 0.01, (r["overage"], r["state"].get("overage_post_h")))

# R1: accounting garbage must never stop the owner's N being published (a crash leaves seats on a stale allocation)
_ov = {"ownerSaid": "burn", "until": SA.iso_local(NOW + H), "n": 16}
try:
    r = SA.decide(inp(override=_ov, helpers_running={"BENCH": 2, "MATURATION": 0}, helper_spans={"BENCH": [[0]], "MATURATION": []}),
                  {"overage_t": NOW - 0.25 * H, "overage_h": "bad", "overage_base": {"BENCH": "x", "MATURATION": 0}}, R, NOW)
    check("R1: bad overage state / malformed span still publishes his N 16", r["seats"]["BENCH"] == 16, r["seats"])
except Exception as e:  # noqa: BLE001
    check("R1: bad overage state / malformed span still publishes his N 16", False, repr(e))
try:
    r = SA.decide(inp(override={"ownerSaid": "burn", "n": "lots"}), {}, R, NOW)
    check("R1b: a non-numeric override n does not crash decide", True)
except Exception as e:  # noqa: BLE001
    check("R1b: a non-numeric override n does not crash decide", False, repr(e))
# R2: a clock that stepped back must not re-charge the same interval next check
r = d({"overage_t": NOW + 0.25 * H, "overage_h": 1.0, "overage_base": {"BENCH": 1, "MATURATION": 0}},
      helpers_running={"BENCH": 1, "MATURATION": 0}, owner_window_min=2.0)
check("R2: overage_t never moves backward", r["state"]["overage_t"] >= NOW + 0.25 * H, r["state"]["overage_t"])
# R3: set refuses a negative n and a non-finite or negative --hours
_env = dict(os.environ, RM_STREAMS_DIR=_mkdtemp("slotalloc_r3_"))
for args in (["--n", "-1"], ["--n", "2", "--hours", "-3"], ["--n", "2", "--hours", "nan"], ["--n", "2", "--hours", "inf"]):
    cp = subprocess.run([sys.executable, str(HERE / "slot_allocator.py"), "set", "--owner-said", "x", *args],
                        capture_output=True, text=True, env=_env)
    check(f"R3: set {' '.join(args)} is refused cleanly", cp.returncode == 2 and "Traceback" not in cp.stderr, (cp.returncode, cp.stderr[-200:]))

# round 3: the burn account is the live login, not the first of several same-instant readings
def _acc(name, method="live login"):
    return {"account": name, "machine": "archmagi", "source": "MEASURED", "method": method, "measured_at": "2026-10-28T10:00:00-07:00"}
_accs = {"lukas": _acc("lukas", "estimate from last poll"), "steven": _acc("steven"), "system": _acc("system")}
os.environ["RM_CLAUDE_ACCOUNT"] = AL.fake_switcher(_CA, "system")
check("burn account: a tie on measured_at picks the live login (system), not the first key (lukas)",
      SA.pick_burn_account(_accs, {"burn_account": "auto"}, "archmagi")[0] == "system", SA.pick_burn_account(_accs, {"burn_account": "auto"}, "archmagi"))
os.environ["RM_CLAUDE_ACCOUNT"] = AL.fake_switcher(_CA, None)
check("burn account: claude-account unreadable -> tie goes to a 'live login' method, not the first key",
      SA.pick_burn_account(_accs, {"burn_account": "auto"}, "archmagi")[0] == "steven", SA.pick_burn_account(_accs, {"burn_account": "auto"}, "archmagi"))
# RIMMANDRAKE_FIX_SLOT_ALLOCATOR_OVERRIDE_AND_BURN_PICK finding 1, the Conductor's option (b): right after a switch the
# named live login has no MEASURED reading here yet -> UNKNOWN, never paced on the previous account's quota
_old = {"steven": _acc("steven"), "system": _acc("system")}
os.environ["RM_CLAUDE_ACCOUNT"] = AL.fake_switcher(_CA, "lukas")
_pk = SA.pick_burn_account(_old, {"burn_account": "auto"}, "archmagi")
check("burn account: a named live login with no reading here is UNKNOWN (None), not the previous account", _pk[0] is None, _pk)
check("burn account: its reason names the login and says it is unmeasured here", "lukas" in _pk[1] and "no MEASURED reading" in _pk[1], _pk)
check("burn account: its reason never says the live login was unavailable (claude-account answered)",
      "unavailable" not in _pk[1], _pk)
_old_unmeasured = dict(_old, lukas=dict(_acc("lukas"), source="ESTIMATE"))
_pk = SA.pick_burn_account(_old_unmeasured, {"burn_account": "auto"}, "archmagi")
check("burn account: a named live login read only as ESTIMATE here is UNKNOWN too", _pk[0] is None, _pk)
_dk = SA.decide(inp(source="UNMEASURED", account=None, account_how=_pk[1], week_resets_at=None, week_pct_left=None,
                     week_pct_used=None, hours_to_week_reset=None), {}, R, NOW)
check("burn account UNKNOWN: the allocator holds blind and its why says the login is unmeasured",
      "UNMEASURED" in _dk["why"] and "UNKNOWN until the meter reads it" in _dk["why"], _dk["why"][:300])
os.environ["RM_CLAUDE_ACCOUNT"] = AL.fake_switcher(_CA, None)
_pk = SA.pick_burn_account(_old, {"burn_account": "auto"}, "archmagi")
check("burn account: claude-account unreadable still falls to the newest reading, and says it was unavailable",
      _pk[0] in ("steven", "system") and "unavailable" in _pk[1], _pk)
_fake = _mkdtemp("slotalloc_fake_") + "/ca"
Path(_fake).write_text("#!/bin/sh\nhead -c 5000 /dev/zero | tr '\\0' ' '\necho '{\"live\": \"system\", \"x\": \"'$(head -c 4000 /dev/zero | tr '\\0' a)'\"}'\n")
os.chmod(_fake, 0o755)
os.environ["RM_CLAUDE_ACCOUNT"] = _fake
check("burn account: a long claude-account answer is parsed whole (no tail truncation)", SA.live_login_name() == "system", SA.live_login_name())
os.environ["RM_CLAUDE_ACCOUNT"] = "/nonexistent/claude-account"
check("burn account: missing claude-account -> None, no crash", SA.live_login_name() is None)
os.environ.pop("RM_CLAUDE_ACCOUNT")
_ov = {"overage_t": NOW - 0.5 * H, "overage_base": {"BENCH": 1, "MATURATION": 0}}
_sp = {"BENCH": [[NOW - 0.4 * H, NOW - 0.2 * H]] * 4, "MATURATION": []}
# round 3: one seat with unreadable spans no longer disables span integration for the others
r = d(_ov, helpers_running={"BENCH": 0, "MATURATION": 2}, helper_spans={"BENCH": _sp["BENCH"], "MATURATION": None}, owner_window_min=2.0)
check("overage: MATURATION spans unreadable -> BENCH still integrated (0.6) + MATURATION snapshot (2 x 0.5 = 1.0)",
      abs(r["overage"]["accrued_h"] - 1.6) < 1e-6, r["overage"])
# round 3: post-reset debt is what ran after the reset, not a time-share of the interval
_pr = dict(_ov, reset_at=SA.iso_local(NOW - 0.25 * H))
r = d(_pr, helpers_running={"BENCH": 0, "MATURATION": 0}, helper_spans={"BENCH": [[NOW - 0.5 * H, NOW - 0.4 * H]] * 4, "MATURATION": []}, owner_window_min=2.0, week_resets_at=None)
check("overage: excess that ran wholly BEFORE the passed reset is not post-reset debt", r["state"].get("overage_post_h", 0) == 0, r["state"])
r = d(_pr, helpers_running={"BENCH": 0, "MATURATION": 0}, helper_spans={"BENCH": [[NOW - 0.2 * H, NOW - 0.1 * H]] * 4, "MATURATION": []}, owner_window_min=2.0, week_resets_at=None)
check("overage: excess that ran AFTER the passed reset is all post-reset debt (3 x 0.1 = 0.3)",
      abs(r["state"].get("overage_post_h", 0) - 0.3) < 1e-6, r["state"])

# ---- the standard switching plan (ACCOUNTS_PLAN_BUILD_STANDARD_SWITCHING): pool pacing and the soft notice
_pool = {"pct": 40.0, "rate_pct_h": 2.0, "deadline_h": 20.0, "cycle_end_h": 20.0, "parts": []}
r = d(pool=_pool)
check("pool pacing: P is the plan's required rate (2%/h x 168/100 = 3.36), not this account's own week",
      abs(r["inputs"]["P"] - 3.36) < 0.01, r["inputs"].get("P"))
r = d(pool=_pool, rate_pct_per_h=1.0, mean_helpers=2.0)
check("pool pacing: the fit's sustainable rate is the pool's 2.00%/h (2 helpers at 1%/h -> fits 4)",
      "sustainable 2.00%/h" in r["why"] and r["n_total"] == 4, (r["n_total"], r["why"]))
r = d(pool=dict(_pool, rate_pct_h=None))
check("pool pacing: a pool without a rate falls back to the account's own pace (1.40)",
      abs(r["inputs"]["P"] - 1.4) < 0.01, r["inputs"].get("P"))
_soft = {"state": "soft", "since": SA.iso_local(NOW - 300), "at": SA.iso_local(NOW - 60), "account": "system",
         "message": "switch pending: publish and finish; no new helpers"}
r = d(plan_notice=_soft)
check("soft notice: every seat 0, and the why says switch pending",
      all(v == 0 for v in r["seats"].values()) and "switch pending" in r["why"], (r["seats"], r["why"]))
r = d(plan_notice=dict(_soft, state="stop"))
check("stop notice: every seat 0", all(v == 0 for v in r["seats"].values()), r["seats"])
r = d(plan_notice=dict(_soft, at=SA.iso_local(NOW - 40 * 60)))
check("a 40-min-old notice (the plan timer stopped) zeroes nothing", r["seats"]["BENCH"] > 0, (r["seats"], r["why"]))
r = d(plan_notice=dict(_soft, at=SA.iso_local(NOW + 90)))
check("a notice stamped 90 s in the future (clock step) still zeroes every seat",
      all(v == 0 for v in r["seats"].values()), (r["seats"], r["why"]))
_ovn = {"ownerSaid": "run four on bench", "n": 4, "set_at": SA.iso_local(NOW - 30)}
r = d(plan_notice=_soft, override=_ovn)
check("his word set AFTER the soft notice stands over it (BENCH 4)", r["seats"]["BENCH"] == 4, (r["seats"], r["why"]))
r = d(plan_notice=_soft, override=dict(_ovn, set_at=SA.iso_local(NOW - 3600)))
check("his word set BEFORE the soft notice yields to it (BENCH 0)", r["seats"]["BENCH"] == 0, (r["seats"], r["why"]))
_pd = Path(_mkdtemp("slotalloc_pd_"))
os.environ["RM_SWITCH_PLAN_DIR"] = str(_pd)
_m = {"system": {"source": "MEASURED", "week_pct_left": 50.0, "week_resets_at": SA.iso_local(NOW + 100 * H),
                 "hours_to_week_reset": 100.0, "stale": False, "age_min": 1.0},
      "lukas": {"source": "MEASURED", "week_pct_left": 98.0, "week_resets_at": SA.iso_local(NOW + 120 * H),
                "hours_to_week_reset": 120.0, "stale": False, "age_min": 1.0}}
(_pd / "HOLD").write_text("owner's pause")
(_pd / "notice.json").write_text(json.dumps(_soft))
pi = SA.plan_inputs(_m, "system", NOW)
check("plan inputs: the engine's HOLD file -> no pool, no notice (the allocator paces as before)",
      pi.get("pool") is None and pi.get("plan_notice") is None, pi)
(_pd / "HOLD").unlink()
pi = SA.plan_inputs(_m, "system", NOW)
check("plan inputs: no HOLD (no state.json, no gate) -> the pool (49 + 96: system to its 1% floor, binding at lukas's reset, 120 h) and the notice",
      pi.get("pool") and abs(pi["pool"]["pct"] - 145) < 0.01 and abs(pi["pool"]["deadline_h"] - 120) < 0.01 and pi.get("plan_notice", {}).get("state") == "soft", pi)
os.environ.pop("RM_SWITCH_PLAN_DIR")

# ---- Burn Mode: the account plan's published state (./acct burn-mode) raises the pace to its target burn, never past it
_BMD = Path(_mkdtemp("slotalloc_bm_"))


def _bm(target=0.9, state="on", raise_ok=True, age_s=60, account="system"):
    return {"at": SA.iso_local(NOW - age_s), "raise_ok": raise_ok,
            "accounts": {account: {"state": state, "target_burn_pct_h": target}}}


_slow = dict(rate_pct_per_h=1.2, mean_helpers=6.0, pool={"pct": 40.0, "rate_pct_h": 0.4, "deadline_h": 100.0})
r = d(**_slow)
check("burn_mode: with no Burn Mode the pool pace fits 2", r["n_total"] == 2 and "Burn Mode" not in r["why"], (r["n_total"], r["why"]))
r = d(**_slow, burn_mode=_bm(0.9))
check("burn_mode: on and raise_ok true -> the pace rises to the target burn (0.9 points an hour fits 4), never past it",
      r["n_total"] == 4 and "Burn Mode" in r["why"] and "0.90" in r["why"], (r["n_total"], r["why"]))
r = d(**_slow, burn_mode=_bm(0.9, raise_ok=False))
check("burn_mode: raise_ok false -> no rise, and the why says so", r["n_total"] == 2 and "no raise" in r["why"], (r["n_total"], r["why"]))
r = d(**_slow, burn_mode=_bm(0.9, age_s=21 * 60))
check("burn_mode: a file older than 20 min -> no rise", r["n_total"] == 2, (r["n_total"], r["why"]))
r = d(**_slow, burn_mode=_bm(0.9, state="off"))
check("burn_mode: state off -> no rise", r["n_total"] == 2, (r["n_total"], r["why"]))
r = d(**_slow, burn_mode=_bm(0.9, state="unmeasured"))
check("burn_mode: state unmeasured -> no rise", r["n_total"] == 2, (r["n_total"], r["why"]))
r = d(**_slow, burn_mode=_bm(0.9, account="lukas"))
check("burn_mode: on for another account -> no rise", r["n_total"] == 2, (r["n_total"], r["why"]))
r = d(**_slow, burn_mode=_bm(0.2))
check("burn_mode: a target under the pace never lowers it", r["n_total"] == 2, (r["n_total"], r["why"]))
r = d(**_slow, burn_mode=_bm(None))
check("burn_mode: a target that is no number -> no rise", r["n_total"] == 2, (r["n_total"], r["why"]))
r = d(**_slow, burn_mode=_bm(float("inf")))
check("burn_mode: a target that is not finite -> no rise", r["n_total"] == 2, (r["n_total"], r["why"]))
r = d(**_slow, burn_mode="garbage")
check("burn_mode: an unreadable record -> no rise", r["n_total"] == 2, (r["n_total"], r["why"]))
os.environ["RM_ACCOUNT_PLAN_DIR"] = str(_BMD)
check("burn_mode: no file -> the reader gives None (could not look is not a state)", SA.burn_mode_input() is None)
(_BMD / "burn_mode.json").write_text(json.dumps(_bm(0.9)))
check("burn_mode: the reader gives the file that the account plan's pass wrote",
      (SA.burn_mode_input() or {}).get("accounts", {}).get("system", {}).get("target_burn_pct_h") == 0.9)
(_BMD / "burn_mode.json").write_text("{not json")
check("burn_mode: a broken file -> None", SA.burn_mode_input() is None)
os.environ.pop("RM_ACCOUNT_PLAN_DIR")

print(f"\n{'GREEN' if not FAILS else 'RED'}: {len(FAILS)} failed")
sys.exit(1 if FAILS else 0)
