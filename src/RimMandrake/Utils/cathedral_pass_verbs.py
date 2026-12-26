#!/usr/bin/env python3
"""cathedral_pass_verbs.py -- bridge-verb executor for CATHEDRAL_MECHANOID_PASS_VERBS_1.

Reads a gm_blackboard_shadow.py JSONL log, extracts the ordered mechanoid-pass verb events:
  * cathedral_pass_grant        -> jawa/static_call RimMandrake.Utinni.CathedralPass.CathedralPass.GrantToClan
  * cathedral_pass_revoke       -> jawa/static_call RimMandrake.Utinni.CathedralPass.CathedralPass.RevokeFromAll
  * cathedral_helix_pass_revoke -> jawa/faction_relations_set Mechanoid <-> RUT_Jawa_AscendantHelix kind=Hostile

gm_blackboard_shadow.py stays read-only by construction; this separate executor owns the write calls so a live
A2/GM run can apply the exact verbs recorded by the blackboard without weakening READ_TOOLS. Fail-closed: every
extracted call is validated against a strict three-verb allowlist (never Player relations, never War Lab code)
before any bridge call is made. Calls no LLM and no subprocesses (Oracle-absent by construction).

    python3 cathedral_pass_verbs.py <shadow_log.jsonl> [--dry-run] [--out <file>]
    python3 cathedral_pass_verbs.py <shadow_log.jsonl> --apply
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

PASS_CLASS = "RimMandrake.Utinni.CathedralPass.CathedralPass"
CATHEDRAL_FACTION = "Mechanoid"
HELIX_FACTION = "RUT_Jawa_AscendantHelix"

ALLOWED_SPECS = {
    "cathedral_pass_grant": (
        "jawa/static_call",
        {"type": PASS_CLASS, "method": "GrantToClan", "args": ""},
    ),
    "cathedral_pass_revoke": (
        "jawa/static_call",
        {"type": PASS_CLASS, "method": "RevokeFromAll", "args": ""},
    ),
    "cathedral_helix_pass_revoke": (
        "jawa/faction_relations_set",
        {"faction": CATHEDRAL_FACTION, "other": HELIX_FACTION, "kind": "Hostile", "dryRun": False},
    ),
}


def validate_verb_call(event_type, bridge_call, poll=None):
    """Fail-closed validation: accepts ONLY the three exact ruled pass verbs."""
    if event_type not in ALLOWED_SPECS:
        raise ValueError("poll %s unsupported pass verb event type %r" % (poll, event_type))
    if not isinstance(bridge_call, dict):
        raise ValueError("poll %s %s missing bridge_call dict" % (poll, event_type))
    expected_tool, expected_params = ALLOWED_SPECS[event_type]
    tool = bridge_call.get("tool")
    params = bridge_call.get("params")
    if tool != expected_tool:
        raise ValueError("poll %s %s tool %r refused (expected %r)" % (poll, event_type, tool, expected_tool))
    if not isinstance(params, dict) or params != expected_params:
        raise ValueError("poll %s %s params %r refused (expected %r)" % (poll, event_type, params, expected_params))
    return {"tool": tool, "params": dict(params)}


def extract_pass_verbs(records):
    """Extract and validate ordered mechanoid-pass verb calls from shadow-log records."""
    verbs = []
    helix_seen = False
    for rec in records:
        poll = rec.get("poll")
        ticks = rec.get("ticksGame") or 0
        for ev in rec.get("would_fire") or []:
            etype = ev.get("type")
            if etype not in ALLOWED_SPECS:
                continue
            call = validate_verb_call(etype, ev.get("bridge_call"), poll=poll)
            if etype == "cathedral_helix_pass_revoke":
                if helix_seen:
                    continue
                helix_seen = True
            verbs.append({
                "event_type": etype,
                "verb": ev.get("verb"),
                "target": ev.get("target"),
                "reason": ev.get("reason"),
                "poll": poll,
                "ticksGame": ticks,
                "tool": call["tool"],
                "params": call["params"],
            })
    return verbs


def transcript(records):
    """Game-day transcript of mechanoid-pass verbs in a shadow log."""
    out = []
    for item in extract_pass_verbs(records):
        day = (item["ticksGame"] or 0) / 60000.0
        out.append(
            "Day %5.2f  poll %3s  %-28s  reason=%-18s  %s %s"
            % (day, item["poll"], item["event_type"], item["reason"], item["tool"], json.dumps(item["params"], sort_keys=True))
        )
    return out


def apply_pass_verbs(records, rb=None, dry_run=True):
    """Validate every pass verb call, then invoke over RimBridge when dry_run is False."""
    verbs = extract_pass_verbs(records)
    planned = [{"tool": v["tool"], "params": v["params"], "event_type": v["event_type"], "poll": v["poll"]} for v in verbs]
    if dry_run:
        return {"dry_run": True, "applied": 0, "planned": planned}
    if rb is None:
        raise ValueError("apply_pass_verbs with dry_run=False requires a RimBridge client")
    responses = []
    for call in planned:
        resp = rb.call(call["tool"], call["params"])
        if not isinstance(resp, dict) or not resp.get("success"):
            raise RuntimeError("%s failed for %s (poll %s): %r" % (call["tool"], call["event_type"], call["poll"], resp))
        responses.append(resp)
    return {"dry_run": False, "applied": len(responses), "responses": responses}


def load_records(log_path):
    with open(log_path, encoding="utf-8") as f:
        return [json.loads(ln) for ln in f if ln.strip()]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("log", help="path to gm_blackboard_shadow.py JSONL log")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="validate and print planned verb calls (default)")
    mode.add_argument("--apply", action="store_true", help="apply each validated pass verb to a live game over RimBridge")
    ap.add_argument("--out", help="write transcript to this file in dry-run mode")
    args = ap.parse_args(argv)

    records = load_records(args.log)
    if args.apply:
        if HERE not in sys.path:
            sys.path.insert(0, HERE)
        from rimbridge_client import RimBridge, resolve_endpoint
        host, port, token = resolve_endpoint()
        with RimBridge(host, port, token) as rb:
            res = apply_pass_verbs(records, rb=rb, dry_run=False)
        print("cathedral_pass_verbs: applied %d verb(s) via RimBridge" % res["applied"])
        return 0

    res = apply_pass_verbs(records, dry_run=True)
    lines = transcript(records)
    text = "\n".join(lines) + ("\n" if lines else "")
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(text)
        print("cathedral_pass_verbs: %d verb(s) validated; %d lines -> %s" % (len(res["planned"]), len(lines), args.out))
    else:
        sys.stdout.write(text)
        sys.stderr.write("cathedral_pass_verbs: dry-run OK (%d verb(s) validated, 0 applied)\n" % len(res["planned"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
