#!/usr/bin/env python3
"""cathedral_offer_letters.py -- transcript and fail-closed bridge executor for CATHEDRAL_MISSION_BOON_OFFERS_1.

Reads a gm_blackboard_shadow.py JSONL log:
  * --dry-run (default): validates every mission/boon/withdrawal bridge_call against the shipped favour defs,
    lints every offer string at stage -1 through cathedral_arc_lint.py, and prints the player-readable transcript
    in game-day order (lines in [brackets] are what the player does NOT see).
  * --apply: validates and lints every call fail-closed first, then executes each planned call over RimBridge:
      - cathedral_mission_offer           -> jawa/storyteller_fire (shipped RUT_GiveQuest_CathedralAssailantMission_*, dryRun=False)
      - cathedral_boon_offer              -> jawa/storyteller_fire (shipped RUT_CathedralGravtechBoon_*, dryRun=False)
      - cathedral_mission_offer_withdrawn -> jawa/quest_lifecycle (action=end, outcome=unknown, sendLetter=False, playSound=False)

gm_blackboard_shadow.py stays read-only by construction; this separate executor owns the write calls so a live
quicktest/GM run can fire the exact favours recorded by the blackboard without weakening ALLOWED_TOOLS. Calls no
LLM and no subprocesses (Oracle-absent by construction).

    python3 cathedral_offer_letters.py <shadow_log.jsonl> [--dry-run] [--out <file>]
    python3 cathedral_offer_letters.py <shadow_log.jsonl> --apply
"""
import argparse
import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LINT_PATH = os.path.abspath(os.path.join(HERE, "..", "RustCathedral", "cathedral_arc_lint.py"))
OFFER_ACTION_TYPES = frozenset({
    "cathedral_mission_offer",
    "cathedral_boon_offer",
    "cathedral_mission_offer_withdrawn",
})

if HERE not in sys.path:
    sys.path.insert(0, HERE)
import gm_blackboard_shadow as G  # noqa: E402

_LINT_MOD = None


def _load_lint():
    global _LINT_MOD
    if _LINT_MOD is None:
        spec = importlib.util.spec_from_file_location("cathedral_arc_lint", LINT_PATH)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _LINT_MOD = mod
    return _LINT_MOD


def validate_offer_call(event, catalogue, poll=None):
    """Fail-closed validation: accepts ONLY shipped mission/boon storyteller_fire calls and silent quest withdrawals.

    Returns None for a withdrawal whose quest never reached the quest list (quest_id is None and bridge_call is None).
    Raises ValueError on any disallowed tool, defName, action, parameter, or missing offer text.
    """
    if not isinstance(event, dict):
        raise ValueError("poll %s offer event is not a dict" % poll)
    etype = event.get("type")
    if etype not in OFFER_ACTION_TYPES:
        raise ValueError("poll %s unsupported offer event type %r" % (poll, etype))

    allowed_missions = {m["incident_def"] for m in catalogue["missions"]}
    allowed_mission_quests = {m["quest_def"] for m in catalogue["missions"]}
    allowed_boons = {b["incident_def"] for b in catalogue["boons"]}
    bridge_call = event.get("bridge_call")

    if etype in ("cathedral_mission_offer", "cathedral_boon_offer"):
        allowed = allowed_missions if etype == "cathedral_mission_offer" else allowed_boons
        incident_def = event.get("incident_def")
        if incident_def not in allowed:
            raise ValueError("poll %s %s incident_def %r refused (not in shipped catalogue)" % (poll, etype, incident_def))
        if not isinstance(bridge_call, dict):
            raise ValueError("poll %s %s missing bridge_call dict" % (poll, etype))
        tool = bridge_call.get("tool")
        params = bridge_call.get("params")
        if tool != "jawa/storyteller_fire":
            raise ValueError("poll %s %s tool %r refused (expected 'jawa/storyteller_fire')" % (poll, etype, tool))
        expected_params = {"incidentDef": incident_def, "dryRun": False}
        if (not isinstance(params, dict) or set(params.keys()) != set(expected_params.keys())
                or params.get("incidentDef") != incident_def or params.get("dryRun") is not False):
            raise ValueError("poll %s %s params %r refused (expected %r)" % (poll, etype, params, expected_params))
        letter = event.get("letter")
        if not isinstance(letter, dict):
            raise ValueError("poll %s %s missing letter dict" % (poll, etype))
        required_keys = ("label", "quest_name", "text") if etype == "cathedral_mission_offer" else ("label", "text")
        letter_fields = []
        for k in required_keys:
            val = (letter.get(k) or "").strip() if isinstance(letter.get(k), str) else ""
            if not val:
                raise ValueError("poll %s %s letter missing %s" % (poll, etype, k))
            letter_fields.append((k, val))
        return {
            "tool": tool,
            "params": {"incidentDef": incident_def, "dryRun": False},
            "letter_fields": letter_fields,
        }

    # cathedral_mission_offer_withdrawn
    qdef = event.get("quest_def")
    if qdef not in allowed_mission_quests:
        raise ValueError("poll %s withdrawal quest_def %r refused (not in shipped catalogue)" % (poll, qdef))
    qid = event.get("quest_id")
    if qid is None:
        if bridge_call is not None:
            raise ValueError("poll %s withdrawal with quest_id=None must have bridge_call=None (got %r)"
                             % (poll, bridge_call))
        return None
    if type(qid) is not int or qid < 0:
        raise ValueError("poll %s withdrawal quest_id %r refused (must be non-negative int)" % (poll, qid))
    if not isinstance(bridge_call, dict):
        raise ValueError("poll %s withdrawal for quest %d missing bridge_call dict" % (poll, qid))
    tool = bridge_call.get("tool")
    params = bridge_call.get("params")
    if tool != "jawa/quest_lifecycle":
        raise ValueError("poll %s withdrawal tool %r refused (expected 'jawa/quest_lifecycle')" % (poll, tool))
    expected_params = {
        "action": "end",
        "questId": qid,
        "outcome": "unknown",
        "sendLetter": False,
        "playSound": False,
    }
    if (not isinstance(params, dict) or set(params.keys()) != set(expected_params.keys())
            or params.get("action") != "end"
            or type(params.get("questId")) is not int or params.get("questId") != qid
            or params.get("outcome") != "unknown"
            or params.get("sendLetter") is not False
            or params.get("playSound") is not False):
        raise ValueError("poll %s withdrawal params %r refused (expected %r)" % (poll, params, expected_params))
    return {
        "tool": tool,
        "params": dict(expected_params),
        "letter_fields": [],
    }


def extract_offer_calls(records, catalogue):
    """Extract, validate, and deduplicate ordered favour bridge calls from shadow-log records."""
    calls = []
    seen_offers = set()
    seen_withdrawals = set()
    for rec in records:
        poll = rec.get("poll")
        ticks = rec.get("ticksGame") or 0
        for ev in rec.get("would_fire") or []:
            etype = ev.get("type") if isinstance(ev, dict) else None
            if etype not in OFFER_ACTION_TYPES:
                continue
            validated = validate_offer_call(ev, catalogue, poll=poll)
            if validated is None:
                continue
            if etype == "cathedral_mission_offer_withdrawn":
                qid = ev.get("quest_id")
                if qid in seen_withdrawals:
                    continue
                seen_withdrawals.add(qid)
            else:
                key = (poll, etype, ev.get("incident_def"))
                if key in seen_offers:
                    continue
                seen_offers.add(key)
            calls.append({
                "event_type": etype,
                "poll": poll,
                "ticksGame": ticks,
                "incident_def": ev.get("incident_def"),
                "quest_def": ev.get("quest_def"),
                "quest_id": ev.get("quest_id"),
                "tool": validated["tool"],
                "params": validated["params"],
                "letter_fields": validated["letter_fields"],
            })
    return calls


def lint_offer_calls(calls):
    """Lint every mission/boon offer string at stage -1 (strictest pre-reveal rule set) via cathedral_arc_lint.py."""
    lint = _load_lint()
    bad = []
    for item in calls:
        for field, text in item.get("letter_fields") or ():
            for rule, term in lint.findings(text, -1):
                bad.append("%s:%s %s: %s -- %r" % (item["event_type"], item.get("incident_def"), field, rule, term))
    return bad


def apply_offer_calls(records, catalogue, rb=None, dry_run=True):
    """Validate and arc-lint every favour bridge call, then invoke over RimBridge when dry_run is False.

    Fail-closed: raises ValueError on any schema or arc-linter violation before making any bridge call.
    """
    calls = extract_offer_calls(records, catalogue)
    bad = lint_offer_calls(calls)
    if bad:
        raise ValueError("cathedral_offer_letters refused to apply: %s" % "; ".join(bad))
    planned = [
        {"tool": c["tool"], "params": dict(c["params"]), "event_type": c["event_type"], "poll": c["poll"]}
        for c in calls
    ]
    if dry_run:
        return {"dry_run": True, "applied": 0, "planned": planned}
    if rb is None:
        raise ValueError("apply_offer_calls with dry_run=False requires a RimBridge client")
    responses = []
    for call in planned:
        resp = rb.call(call["tool"], call["params"])
        if not isinstance(resp, dict) or not resp.get("success"):
            raise RuntimeError("%s failed for %s (poll %s): %r" % (call["tool"], call["event_type"], call["poll"], resp))
        if call["tool"] == "jawa/storyteller_fire" and resp.get("blockedByDialog"):
            raise RuntimeError("%s blocked by dialog for %s (poll %s): %r"
                               % (call["tool"], call["event_type"], call["poll"], resp))
        responses.append(resp)
    return {"dry_run": False, "applied": len(responses), "responses": responses}


def transcript(records, catalogue):
    missions = {m["quest_def"]: m for m in catalogue["missions"]}
    out, prev_boon_state, prev_stage, accepted = [], {}, None, set()

    def day(r):
        return "Day %5.2f" % ((r.get("ticksGame") or 0) / 60000.0)

    def letter(r, label, text, name=None):
        out.append("%s  LETTER  %s%s" % (day(r), label, ("  --  " + name) if name else ""))
        out.extend("            " + ln for ln in text.split("\n"))
        out.append("")

    for r in records:
        stage = r.get("conduct_posture_label")
        if stage != prev_stage:
            out.append("%s  [stage %s -> %s, Regard %.1f, Heat %.1f]" % (day(r), prev_stage, stage,
                                                                    r["cathedral_regard_after"], r["heat_after"]))
            prev_stage = stage
        for q in r.get("mission_quests", []):
            if q["state"] == "Ongoing" and q["id"] not in accepted:
                accepted.add(q["id"])
                m = missions[q["quest_def"]]
                out.append("%s  [the player accepts quest %s]" % (day(r), q["id"]))
                letter(r, m["arrival_letter"]["label"], m["arrival_letter"]["text"])
        for e in r["would_fire"]:
            t = e["type"]
            if t == "cathedral_mission_offer":
                letter(r, e["letter"]["label"], e["letter"]["text"], e["letter"]["quest_name"])
            elif t == "cathedral_mission_completed":
                m = missions[e["quest_def"]]
                letter(r, m["success_letter"]["label"], m["success_letter"]["text"])
                out.append("%s  [Regard +%.1f this poll from the completion; Heat %.2f]" % (
                    day(r), r["mission_completion_regard_gain_this_poll"], r["heat_after"]))
            elif t == "cathedral_boon_offer":
                letter(r, e["letter"]["label"], e["letter"]["text"])
                out.append("%s  [gift: %s; Heat %.1f, ceiling %.0f]" % (day(r), e["gifts"], e["heat_at_offer"],
                                                                     e["heat_ceiling"]))
            elif t in ("cathedral_mission_offer_lapsed", "cathedral_mission_offer_withdrawn"):
                out.append("%s  [%s: %s%s -- no letter]" % (day(r), t.replace("cathedral_", ""), e["quest_def"],
                                                           (" (%s)" % e["reason"]) if e.get("reason") else ""))
            elif t == "cathedral_mission_resolved" and "EndedFailed" in e["detail"]:
                out.append("%s  [quest %s failed: no Regard]" % (day(r), e["quest_id"]))
            elif t == "cathedral_mission_resolved" and "EndedOfferExpired" in e["detail"]:
                out.append("%s  [quest %s lapsed unanswered -- no letter]" % (day(r), e["quest_id"]))
            elif t == "cathedral_go_dark":
                out.append("%s  [GO-DARK: favours closed, held shut until tick %s]" % (
                    day(r), r["cathedral_offers"].get("dark_hold_until_tick")))
        for b in r["cathedral_offers"]["boons"]:
            was = prev_boon_state.get(b["incident_def"])
            if was is not None and was != b["state"] and ({"withheld_heat", "withheld_recent_sale"} & {was, b["state"]}):
                out.append("%s  [%s: %s -> %s at Heat %.1f]" % (day(r), b["incident_def"], was, b["state"],
                                                               r["heat_after"]))
            prev_boon_state[b["incident_def"]] = b["state"]
    return out


def load_records(log_path):
    with open(log_path, encoding="utf-8") as f:
        return [json.loads(ln) for ln in f if ln.strip()]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("log", help="path to gm_blackboard_shadow.py JSONL log")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true",
                      help="validate, arc-lint, and print the player-readable transcript (default)")
    mode.add_argument("--apply", action="store_true",
                      help="apply each validated favour call to a live game over RimBridge")
    ap.add_argument("--out", help="write transcript to this file in dry-run mode")
    a = ap.parse_args(argv)
    records = load_records(a.log)
    catalogue = G.load_cathedral_offer_catalogue()
    if a.apply:
        from rimbridge_client import RimBridge, resolve_endpoint
        host, port, token = resolve_endpoint()
        with RimBridge(host, port, token) as rb:
            res = apply_offer_calls(records, catalogue, rb=rb, dry_run=False)
        print("cathedral_offer_letters: applied %d call(s) via RimBridge" % res["applied"])
        return 0

    res = apply_offer_calls(records, catalogue, dry_run=True)
    lines = transcript(records, catalogue)
    text = "\n".join(lines) + "\n"
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(text)
        print("cathedral_offer_letters: %d call(s) validated; %d lines -> %s"
              % (len(res["planned"]), len(lines), a.out))
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
