#!/usr/bin/env python3
"""selftest for slot_allocator.py's v3 split (HELPER_BUDGET_MIGRATE_INTO_DISPATCHER).

MATURATION gets the machine's whole helper budget (the v3 pace fit); the Conductor (the owner's window, the allocator's internal
key "BENCH") gets helpers only while he is present, and every helper-hour it runs is owed and paid back from MATURATION
after he leaves (his rule in slot_rules.json presence._doc). His word (the override) still stands over both.

    python3 src/RimMandrake/Utils/selftest_slot_allocator_v3.py
"""
import copy
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
os.environ.setdefault("RM_UNDER_SELFTEST", "1")   # no live account plan, Burn Mode or Codex brake is read
import slot_allocator as SA  # noqa: E402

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


# The cases run on the 2026-11-15 numbers (testdata/slot_rules_pinned.json, the same pin selftest_slot_allocator.py
# uses): the owner tunes the shipped file, and the "live rules file" checks below are the ones that read it.
R = pin_numbers(copy.deepcopy(SA.load_rules()),
                json.loads((HERE / "testdata" / "slot_rules_pinned.json").read_text(encoding="utf-8")))
R["split"] = {"rule": "v3", "conductor_session_n": 3}
# bench_min is a unit projection of afk_min (control_settings.SETTING_ALIASES; one clock since commit 3185c3eebb), and
# slot_allocator.presence reads afk_min: the pin's afk_min 60 beside bench_min 30 named two clocks, so the window case
# below (45 min) read BENCH. The cases were written on the 30 min window.
R["presence"] = dict(R["presence"], bench_min=30, afk_min=30)
R["advisory"] = {"enabled": False}   # the paced seats (the pace math); the advisory pass is tested below with RA


def d(state=None, rules=None, **kw):
    w = kw.get("owner_window_min")
    kw.setdefault("owner_window_t", None if w is None else NOW - w * 60)   # by default his last message was in BENCH
    return SA.decide(inp(**kw), state or {}, rules or R, NOW)


def seats(r):
    return r["seats"]["BENCH"], r["seats"]["MATURATION"]


def ov(**kw):
    o = {"ownerSaid": "You may use up to 6 subagents currently", "until": SA.iso_local(NOW + 100 * H),
         "set_at": SA.iso_local(NOW - H), "mode": None}
    o.update(kw)
    return o


# ---- the live rules file is v3
live = SA.load_rules()
check("Maturation holds the whole machine share", SA.split_seats(7, live["seats"], live, "ELSEWHERE", "CRUISE")
      == {"BENCH": 0, "MATURATION": 7})
check("slot_rules.json ships the v3 split (no 25% share)", (live.get("split") or {}).get("rule") == "v3"
      and "builder_share" not in (live.get("split") or {}), live.get("split"))
check("slot_rules.json sets the Conductor's session n", isinstance((live.get("split") or {}).get("conductor_session_n"), int),
      live.get("split"))

# ---- absent: the whole machine budget is MATURATION's
r = d(owner_window_min=300.0)
check("absent, CRUISE step 6 total -> CONDUCTOR 0, MATURATION 6", seats(r) == (0, 6) and r["n_total"] == 6, (r["seats"], r["why"]))
check("why says the Conductor is session-only", "session-only" in r["why"], r["why"])
check("why no longer speaks of a 25% share", "25%" not in r["why"], r["why"])
r = d(owner_window_min=300.0, rate_pct_per_h=1.2, mean_helpers=6.0)
check("absent, 13:05 baseline fit 4 -> MATURATION gets all 4 (v2 gave it 1)", seats(r) == (0, 4), (r["seats"], r["why"]))

# ---- present: Conductor session helpers on top, capped by the fit
r = d(owner_window_min=2.0)
check("present (he wrote 2 min ago), total 6 -> CONDUCTOR 3 (session n), MATURATION 6", seats(r) == (3, 6), (r["seats"], r["why"]))
r = d(owner_window_min=2.0, rate_pct_per_h=1.2, mean_helpers=6.0, week_pct_left=10.0, hours_to_week_reset=48.0)
tot = r["seats"]["MATURATION"]
check("present, a small fit -> CONDUCTOR never above the fit total", r["seats"]["BENCH"] == min(3, tot), (r["seats"], r["why"]))
r = d(owner_window_min=45.0, owner_card_min=5.0)
check("PHONE (window 45 min ago, card 5 min ago) is not a session -> CONDUCTOR 0", r["seats"]["BENCH"] == 0, (r["seats"], r["presence"]))
r = d(owner_window_min=2.0, week_pct_used=99.0, week_pct_left=1.0)
check("DARK -> nobody gets helpers, present or not", seats(r) == (0, 0), (r["seats"], r["token_mode"]))

# ---- his word
r = d(owner_window_min=300.0, override=ov(seats={"BENCH": 6}))
check("his word BENCH 6 while absent -> CONDUCTOR 6 (his word stands over session-only), MATURATION keeps 6", seats(r) == (6, 6), (r["seats"], r["why"]))
check("his words quoted in why", "up to 6 subagents" in r["why"], r["why"])
r = d(owner_window_min=300.0, override=ov(seats={"CONDUCTOR": 4}))
check("override keyed CONDUCTOR folds to the Conductor seat", seats(r) == (4, 6), r["seats"])
r = d(owner_window_min=300.0, override=ov(n=5))
check("override n (no seats) speaks for the Conductor", seats(r) == (5, 6), r["seats"])
r = d(owner_window_min=300.0, override=ov(seats={"MATURATION": 2}))
check("override MATURATION 2 -> MATURATION 2, CONDUCTOR still session-only 0", seats(r) == (0, 2), r["seats"])

# ---- review r2 (Codex 2026-10-28): the Conductor's session is HIS window, not any window
r = d(owner_window_min=2.0, owner_window_t=NOW - 5 * H)
check("r2#2 a message 2 min ago in MATURATION's window (Conductor window quiet 5 h) -> CONDUCTOR 0, MATURATION 6",
      seats(r) == (0, 6), (r["seats"], r["why"]))
r = d(owner_window_min=2.0, owner_window_t=None)
check("r2#2 no Conductor-window message at all -> CONDUCTOR 0", r["seats"]["BENCH"] == 0, r["seats"])

# ---- review r1 (Codex 2026-10-28)
r = d(owner_window_min=2.0)
check("r1#1 the remembered machine total is the fit (MATURATION 6), not MATURATION + the Conductor's session helpers (9)",
      r["state"]["total"] == 6, r["state"].get("total"))
r = d(owner_window_min=2.0, week_pct_used=99.0, week_pct_left=1.0, override=ov(mode="CRUISE"))
check("r1#3 his word lifting DARK to CRUISE while he is present gives the Conductor its session helpers too",
      r["seats"]["BENCH"] == 3 and r["seats"]["MATURATION"] == 6, (r["seats"], r["mode"]))

# ---- overage: the Conductor's helpers are owed, paid back from MATURATION after he leaves
r = d({"overage_t": NOW - H}, owner_window_min=2.0, helpers_running={"BENCH": 2, "MATURATION": 0},
      helper_spans=None)
check("present, CONDUCTOR ran 2 helpers for 1 h -> 2 helper-h owed (its base is 0)",
      abs(r["overage"]["owed_h"] - 2.0) < 1e-6 and r["state"]["overage_base"].get("BENCH") == 0, (r["overage"], r["state"].get("overage_base")))
r = d({"overage_t": NOW, "overage_h": 40.0, "overage_base": {"BENCH": 0, "MATURATION": 6}}, owner_window_min=300.0,
      helpers_running={"BENCH": 0, "MATURATION": 0}, helper_spans=None)
check("absent, 40 helper-h owed, 42 h window -> MATURATION lowered by 1, CONDUCTOR stays 0",
      seats(r) == (0, 5) and r["overage"]["cut"] == 1, (r["seats"], r["overage"]))

# ---- token pacing is ADVISORY (owner 2026-11-02, TOKEN_LIMITS_TAME_BARK_NO_BITE): it never lowers the placed seats
check("slot_rules.json ships the advisory pass on", (live.get("advisory") or {}).get("enabled") is True
      and isinstance((live.get("advisory") or {}).get("n_total"), int), live.get("advisory"))
check("owner 2026-11-04 (all token limits rescinded): the shipped advisory total is total_max, not a token step",
      (live.get("advisory") or {}).get("n_total") == live.get("total_max"), (live.get("advisory"), live.get("total_max")))
RA = copy.deepcopy(R)
RA["advisory"] = {"enabled": True, "n_total": 6}
r = d(rules=RA, owner_window_min=2.0, week_pct_used=99.0, week_pct_left=1.0)
check("advisory: DARK still places the floor and the Conductor's session (paced 0/0 kept as advice)",
      seats(r) == (3, 6) and r["advice"]["paced_seats"] == {"BENCH": 0, "MATURATION": 0} and r["token_mode"] == "DARK"
      and r["advice"]["short"] == {"BENCH": 3, "MATURATION": 6} and r["why"].startswith("ADVISORY"), (r["seats"], r.get("advice")))
r = d(rules=RA, owner_window_min=300.0, rate_pct_per_h=1.2, mean_helpers=6.0)
check("advisory: a pace fit of 4 is raised to the floor 6; advice says 4", seats(r) == (0, 6)
      and r["advice"]["paced_seats"]["MATURATION"] == 4, (r["seats"], r.get("advice")))
r = d({"overage_t": NOW, "overage_h": 40.0, "overage_base": {"BENCH": 0, "MATURATION": 6}}, rules=RA, owner_window_min=300.0,
      helpers_running={"BENCH": 0, "MATURATION": 0}, helper_spans=None)
check("advisory: the payback cut is owed and advised, not taken (MATURATION 6, paced 5, debt carried)",
      seats(r) == (0, 6) and r["advice"]["paced_seats"]["MATURATION"] == 5 and r["overage"]["cut"] == 1
      and r["state"]["overage_h"] > 0, (r["seats"], r.get("advice"), r["overage"]))
r = d(rules=RA, owner_window_min=2.0, session_pct_used=95.0)
check("advisory: the 5-hour session brake advises only", seats(r) == (3, 6)
      and r["advice"]["paced_seats"] == {"BENCH": 0, "MATURATION": 0}, (r["seats"], r.get("advice")))
r = d(rules=RA, owner_window_min=2.0)
check("advisory: when pacing places the same, no ADVISORY line and no shortfall", seats(r) == (3, 6)
      and "short" not in r["advice"] and not r["why"].startswith("ADVISORY"), (r["seats"], r["why"][:80]))
r = d(rules=RA, owner_window_min=300.0, week_pct_used=99.0, week_pct_left=1.0,
      override=ov(seats={"MATURATION": 1}))
check("advisory: his word still binds (MATURATION 1 by override)", seats(r)[1] == 1, (r["seats"], r["why"][:120]))
r0 = d(owner_window_min=2.0, week_pct_used=99.0, week_pct_left=1.0)
check("advisory off restores the paced decision exactly (no advice key)", "advice" not in r0 and seats(r0) == (0, 0), r0["seats"])

# ---- the legacy rule still works when named (rollback = set split.rule "share")
L = copy.deepcopy(R)
L["split"] = {"rule": "share", "builder_share": 0.25}
r = d(rules=L)
check("legacy share rule: total 6 -> BENCH 5, MATURATION 1", seats(r) == (5, 1), r["seats"])

# ---- the published names
check("seat_label maps the allocator key to v3 names", SA.seat_label("BENCH") == "CONDUCTOR" and SA.seat_label("MATURATION") == "MATURATION")
check("seat_key maps v3 names and the old window name to the allocator key",
      SA.seat_key("CONDUCTOR") == "BENCH" and SA.seat_key("bench") == "BENCH" and SA.seat_key("MATURATION") == "MATURATION")

# ---- RIMMANDRAKE_FIX_SLOT_ALLOCATOR_OVERRIDE_AND_BURN_PICK (Codex 2026-11-17), findings 2-5, each red on its base
_tmp = Path(tempfile.mkdtemp(prefix="slot_v3_fixes_"))
_sd_old = os.environ.get("RM_STREAMS_DIR")
try:
    # finding 2: a resumed transcript's idle gap is not running time
    _ag = _tmp / "proj" / "sess" / "subagents"
    _ag.mkdir(parents=True)
    _rt = time.time()
    _f = _ag / "agent-gap.jsonl"
    _f.write_text("".join(json.dumps({"type": "assistant", "timestamp": SA.iso_z(t)}) + "\n"
                          for t in (_rt - 6 * H + 30, _rt - 6 * H + 60, _rt - 60, _rt - 30)), encoding="utf-8")
    os.utime(_f, (_rt - 30, _rt - 30))
    _mh = SA.mean_helpers([_tmp / "proj"], _rt, 6 * H)
    check("F2: one helper writing a minute at each end of 6 h averages ~0, not ~1 (the gap is idle)", _mh < 0.05, _mh)

    # findings 3-5: `set` keeps each word for its own seat and its own time
    os.environ["RM_STREAMS_DIR"] = str(_tmp / "streams")

    def _set(*args):
        rc = SA.main(["set", *args, "--owner-said", "test word"])
        return rc, json.loads((_tmp / "streams" / "slot_override.json").read_text(encoding="utf-8"))

    _set("--n", "6", "--hours", "4")
    rc, o = _set("--seat", "MATURATION", "--n", "1", "--hours", "4")
    r = d(override=o)
    check("F3: an unseated --n 6 survives a later --seat MATURATION --n 1 (BENCH keeps 6)",
          rc == 0 and seats(r) == (6, 1), (rc, o, r["seats"]))
    _set("--seat", "BENCH", "--n", "4", "--hours", "1")
    rc, o = _set("--seat", "MATURATION", "--n", "2", "--hours", "4")
    later = SA._override_live(o, time.time() + 2 * H) or {}
    check("F4: BENCH's 1 h word is not extended to 4 h by a later MATURATION word",
          rc == 0 and "BENCH" not in (later.get("seats") or {}) and (later.get("seats") or {}).get("MATURATION") == 2,
          (rc, o, later))
    check("F4: within its hour BENCH's word still holds", ((SA._override_live(o, time.time() + 0.5 * H) or {})
                                                           .get("seats") or {}).get("BENCH") == 4, o)
    # Codex review: a legacy alias key is the same seat, replaced, never revived when the new word lapses
    (_tmp / "streams" / "slot_override.json").write_text(json.dumps(
        {"ownerSaid": "old", "set_at": SA.iso_local(time.time()), "until": SA.iso_local(time.time() + 4 * H),
         "mode": None, "seats": {"CONDUCTOR": 6}}), encoding="utf-8")
    rc, o = _set("--seat", "BENCH", "--n", "1", "--hours", "1")
    later = SA._override_live(o, time.time() + 2 * H)
    check("F4: a CONDUCTOR-keyed word replaced by a BENCH word does not come back when BENCH's hour ends",
          rc == 0 and "CONDUCTOR" not in o["seats"] and later is None, (rc, o, later))
    # Codex review: once a seat's word lapses, the override's set_at is the kept seats' own, not the lapsed one's
    (_tmp / "streams" / "slot_override.json").unlink()
    _set("--seat", "BENCH", "--n", "4", "--hours", "4")
    first = json.loads((_tmp / "streams" / "slot_override.json").read_text(encoding="utf-8"))["set_at"]
    time.sleep(1.1)
    rc, o = _set("--seat", "MATURATION", "--n", "1", "--hours", "0.0001")
    time.sleep(0.5)
    kept = SA._override_live(o, time.time()) or {}
    check("F4: after MATURATION's word lapses, set_at is BENCH's own (a switching notice between them still binds)",
          kept.get("set_at") == first and (kept.get("seats") or {}) == {"BENCH": 4}, (first, kept))
    rc, o = _set("--n", "3", "--hours", "0")
    check("F5: --hours 0 expires at once, not at the weekly reset",
          rc == 0 and SA._override_live(o, time.time() + 1) is None, (rc, o))
except Exception as e:  # noqa: BLE001 -- a crash is a failing case, named
    check("F2-F5 ran without a crash", False, f"{type(e).__name__}: {e}")
finally:
    if _sd_old is None:
        os.environ.pop("RM_STREAMS_DIR", None)
    else:
        os.environ["RM_STREAMS_DIR"] = _sd_old
    shutil.rmtree(_tmp, ignore_errors=True)

print(f"\n{'GREEN' if not FAILS else 'RED'}: {len(FAILS)} failed")
sys.exit(1 if FAILS else 0)
