#!/usr/bin/env python3
"""Acceptance check for RIMMANDRAKE_OPEN_GEMINI_TO_EVERY_SONNET_LEVEL_TICKET_NOT_READ_ONLY.

An unordered, not read-only, offline ticket whose model is unset or Sonnet class routes to Gemini
when Gemini has room (including a checkless ticket as a whole job); offers naming Opus or Fable,
a blind judge role, an art job, a reserved job, or non-offline work do not. Both work_router.plan
and the router_sim_cases.json scenario verify this.
"""
import json
from pathlib import Path
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[4]
RIMFLOW = ROOT / "src" / "RimMandrake" / "rimflow"
UTILS = ROOT / "src" / "RimMandrake" / "Utils"
sys.path.insert(0, str(RIMFLOW))
sys.path.insert(0, str(UTILS))

import router_sim as S  # noqa: E402
import work_router as R  # noqa: E402

NOW = R.AP.stamp("2026-12-07T12:00:00-08:00")
RESET = R.AP.stamp("2026-12-09T12:00:00-08:00")


def _snap(offers, *, agy_left=71.0):
    meter = lambda left: dict(left=left, last_left=left, reset=RESET, state="MEASURED", ok=True, age_min=2, why="")
    return dict(
        schema=1,
        at=NOW,
        accounts={
            "codex": dict(meter(20.0), provider="Codex", line=25, stale=False, periods=[]),
            "steven": dict(meter(42.0), provider="Claude", line=30, stale=False, periods=[]),
            "agy": dict(meter(agy_left), provider="Gemini", stale=False, periods=[], session={}),
        },
        machines={
            R.ARCH: dict(live_account="steven", free_slots=1, gate=True, load_open=True, gemini_account="agy"),
            R.STEVE: dict(live_account="steven", free_slots=1, gate=True, load_open=True, gemini_account=None),
        },
        lanes={
            "Codex": {"slots": {"build": 0, "review": 0}, "states": {}, "tickets": {}},
            "Claude": {"ready": len(offers), "running": 0},
            "Outside reviewer": {"open": 0},
        },
        offers=list(offers),
        waits=[],
        runs=[],
        errors={},
    )


def main():
    failures = []

    def expect(label, actual, wanted):
        if actual != wanted:
            failures.append(f"{label}: got {actual!r}, expected {wanted!r}")

    offers = [
        {"item": "SONNET", "model": "sonnet", "read_only": False, "needs": "offline", "has_check": True},
        {"item": "UNSET_NO_CHECK", "read_only": False, "needs": "offline", "has_check": False},
        {"item": "SONNET_ID", "model": "claude-sonnet-5-5-high", "read_only": False, "needs": "offline"},
        {"item": "OPUS", "model": "opus", "read_only": False, "needs": "offline"},
        {"item": "FABLE", "model": "claude-fable-5-2", "read_only": False, "needs": "offline"},
        {"item": "JUDGE", "model": "sonnet", "blind_judge": True, "read_only": False, "needs": "offline"},
        {"item": "JUDGE_ROLE", "role": "blind_judge", "read_only": False, "needs": "offline"},
        {"item": "ART_PIC", "picture": True, "read_only": False, "needs": "offline"},
        {"item": "ART_HOME", "home": "game:art-canon", "read_only": False, "needs": "offline"},
        {"item": "RESERVED", "reserved": "codex", "read_only": False, "needs": "offline"},
        {"item": "BRIDGE", "model": "sonnet", "read_only": False, "needs": "bridge"},
    ]
    by_item = {row["item"]: row for row in R.plan(_snap(offers))}
    expect("sonnet routes to Gemini", (by_item["SONNET"]["provider"], by_item["SONNET"]["account"]), ("Gemini", "agy"))
    expect("unset checkless routes to Gemini",
           (by_item["UNSET_NO_CHECK"]["provider"], by_item["UNSET_NO_CHECK"]["account"]), ("Gemini", "agy"))
    expect("sonnet full id routes to Gemini on agy pool",
           (by_item["SONNET_ID"]["provider"], by_item["SONNET_ID"]["account"]), ("Gemini", "agy"))
    expect("opus does not route to Gemini", by_item["OPUS"]["provider"], "Claude")
    expect("fable does not route to Gemini", by_item["FABLE"]["provider"], "Claude")
    expect("blind_judge does not route to Gemini", by_item["JUDGE"]["provider"], "Claude")
    expect("role=blind_judge does not route to Gemini", by_item["JUDGE_ROLE"]["provider"], "Claude")
    expect("picture art job does not route to Gemini", by_item["ART_PIC"]["provider"], None)
    expect("game:art home does not route to Gemini", by_item["ART_HOME"]["provider"], "Claude")
    expect("reserved job does not route to Gemini", by_item["RESERVED"]["provider"], "Claude")
    expect("unordered bridge does not route to Gemini", by_item["BRIDGE"]["provider"], "Claude")

    # When Gemini pool is exhausted, unordered Sonnet-class work falls back to Claude.
    fallback = R.plan(_snap([{"item": "SONNET", "model": "sonnet", "read_only": False, "needs": "offline"}], agy_left=0.0))
    expect("fallback to Claude when agy exhausted", fallback[0]["provider"], "Claude")

    # offer_rows propagates model, blind_judge, and art from Workshop status and ledger items.
    items = {}
    for iid, title, home, group, shape in (
        ("W_SONNET", "Fix parser", "pipeline:test", None, None),
        ("W_OPUS", "Design parser", "pipeline:test", None, None),
        ("W_JUDGE", "Judge change", "pipeline:test", None,
         {"parts": [{"name": "p1", "route": {"who": "judge", "ask": "judge it", "resumes": "close"}}]}),
        ("W_ART", "Wire sprite facing", "game:ship", "art", None),
    ):
        it = R.model.Item(iid, 0)
        it.title = title
        it.home = {"home": home, **({"group": group} if group else {})}
        it.shape = shape
        items[iid] = it
    lane = {"items": {
        "W_SONNET": {"decision": "launch", "model": "sonnet"},
        "W_OPUS": {"decision": "launch", "model": "opus"},
        "W_JUDGE": {"decision": "judge", "stage": "ready"},
        "W_ART": {"decision": "launch", "model": "sonnet"},
    }}
    with patch.object(R.MW, "mods", return_value=set()), patch.object(R.order_signals, "prose_text", return_value=""):
        projected = R.offer_rows(items, lane, {}, R.LD.load_cfg(), NOW, {})
    proj_routes = {row["item"]: row["provider"] for row in R.plan(_snap(projected))}
    expect("offer_rows W_SONNET -> Gemini", proj_routes.get("W_SONNET"), "Gemini")
    expect("offer_rows W_OPUS -> Claude", proj_routes.get("W_OPUS"), "Claude")
    expect("offer_rows W_JUDGE -> Claude", proj_routes.get("W_JUDGE"), "Claude")
    expect("offer_rows W_ART -> Claude", proj_routes.get("W_ART"), "Claude")

    # router_sim_cases.json includes and passes the Sonnet vs Opus Gemini routing scenario.
    cases_path = RIMFLOW / "router_sim_cases.json"
    sim_cases = json.loads(cases_path.read_text(encoding="utf-8"))
    case = next((c for c in sim_cases if c.get("id") == "gemini-sonnet-portfolio"), None)
    if case is None:
        failures.append("router_sim_cases.json missing case 'gemini-sonnet-portfolio'")
    else:
        try:
            sim = S.replay(case["events"], case.get("epoch", S.EPOCH))
            for expected in case["expect"]:
                if expected not in sim.trace:
                    failures.append(f"router_sim case missing {expected!r} in trace {sim.trace!r}")
        except Exception as exc:  # noqa: BLE001
            failures.append(f"router_sim case raised {type(exc).__name__}: {exc}")

    if failures:
        for line in failures:
            print(f"FAIL {line}")
        return 1
    print("PASS open_gemini_sonnet_portfolio_accept")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
