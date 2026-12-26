#!/usr/bin/env python3
"""cathedral_stage_sync.py -- fail-closed bridge executor for CATHEDRAL_REGARD_BLACKBOARD_1 stage sync.

Reads a gm_blackboard_shadow.py JSONL log, extracts every ordered `stage_transition` event carrying
`jawa/cathedral_attitude_set_stage` (conduct postures 0 WARY, 1 TOLERATED, 2 VOUCHED; never 3 REVEALED),
validates every payload fail-closed, and either prints the game-day transcript (--dry-run, default) or
applies each transition to a live map over RimBridge (--apply).

gm_blackboard_shadow.py stays read-only by construction; this separate executor owns the write call so a
live A2/GM run can push the exact conduct-stage transitions recorded by the blackboard without weakening
READ_TOOLS. Calls no LLM and no subprocesses (Oracle-absent by construction).

    python3 cathedral_stage_sync.py <shadow_log.jsonl> [--dry-run] [--out <file>]
    python3 cathedral_stage_sync.py <shadow_log.jsonl> --apply [--allow-absent]
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

STAGE_EVENT_TYPE = "stage_transition"
STAGE_BRIDGE_TOOL = "jawa/cathedral_attitude_set_stage"
# Conduct posture stages only (arc §1). Stage 3 (REVEALED) is knowledge-only and must never be pushed to
# RM_MapComponent_BiomeAttitude.SetStage.
CONDUCT_STAGE_LABELS = {
    0: "WARY",
    1: "TOLERATED",
    2: "VOUCHED",
}


def validate_stage_call(event, poll=None):
    """Fail-closed validation: accepts ONLY valid conduct-stage transitions targeting jawa/cathedral_attitude_set_stage.

    Refuses non-int/bool stages, stage 3 (REVEALED), out-of-range stages, no-op transitions, mismatched labels,
    unexpected tools, and extra or missing params.
    """
    if not isinstance(event, dict):
        raise ValueError("poll %s stage event is not a dict" % poll)
    etype = event.get("type")
    if etype != STAGE_EVENT_TYPE:
        raise ValueError("poll %s unsupported stage event type %r" % (poll, etype))

    from_posture = event.get("from_posture")
    to_posture = event.get("to_posture")
    if type(from_posture) is not int or from_posture not in CONDUCT_STAGE_LABELS:
        raise ValueError("poll %s stage_transition from_posture %r refused (must be int in 0..2)" % (poll, from_posture))
    if type(to_posture) is not int or to_posture not in CONDUCT_STAGE_LABELS:
        raise ValueError("poll %s stage_transition to_posture %r refused (must be int in 0..2)" % (poll, to_posture))
    if from_posture == to_posture:
        raise ValueError("poll %s stage_transition %d -> %d is a no-op transition" % (poll, from_posture, to_posture))

    from_label = event.get("from_label")
    to_label = event.get("to_label")
    if from_label != CONDUCT_STAGE_LABELS[from_posture]:
        raise ValueError("poll %s stage_transition from_label %r mismatches from_posture %d (%r)"
                         % (poll, from_label, from_posture, CONDUCT_STAGE_LABELS[from_posture]))
    if to_label != CONDUCT_STAGE_LABELS[to_posture]:
        raise ValueError("poll %s stage_transition to_label %r mismatches to_posture %d (%r)"
                         % (poll, to_label, to_posture, CONDUCT_STAGE_LABELS[to_posture]))

    bridge_call = event.get("bridge_call")
    if not isinstance(bridge_call, dict):
        raise ValueError("poll %s stage_transition missing bridge_call dict" % poll)
    tool = bridge_call.get("tool")
    params = bridge_call.get("params")
    if tool != STAGE_BRIDGE_TOOL:
        raise ValueError("poll %s stage_transition tool %r refused (expected %r)" % (poll, tool, STAGE_BRIDGE_TOOL))
    if not isinstance(params, dict) or set(params.keys()) != {"stage"}:
        raise ValueError("poll %s stage_transition params %r refused (expected exact keys {'stage'})" % (poll, params))
    stage = params.get("stage")
    if type(stage) is not int or stage not in CONDUCT_STAGE_LABELS:
        raise ValueError("poll %s stage_transition params.stage %r refused (must be int in 0..2)" % (poll, stage))
    if stage != to_posture:
        raise ValueError("poll %s stage_transition params.stage %d mismatches to_posture %d" % (poll, stage, to_posture))

    return {
        "tool": STAGE_BRIDGE_TOOL,
        "params": {"stage": stage},
        "from_posture": from_posture,
        "to_posture": to_posture,
        "from_label": from_label,
        "to_label": to_label,
    }


def extract_stage_calls(records):
    """Extract and validate ordered stage-transition bridge calls from shadow-log records.

    Preserves multi-poll re-climb/demotion sequences (0->1->2->1->0->1->2->0) while deduplicating identical
    (poll, from_posture, to_posture) duplicates within a single poll.
    """
    calls = []
    seen_in_poll = set()
    for idx, rec in enumerate(records):
        if not isinstance(rec, dict):
            raise ValueError("record %d is not a JSON object" % idx)
        poll = rec.get("poll")
        ticks = rec.get("ticksGame") or 0
        go_dark = bool(rec.get("go_dark_fired_this_poll"))
        would_fire = rec.get("would_fire")
        if would_fire is None:
            would_fire = []
        elif not isinstance(would_fire, list):
            raise ValueError("record %d (poll %s) would_fire is not a list" % (idx, poll))
        for ev in would_fire:
            if not isinstance(ev, dict) or ev.get("type") != STAGE_EVENT_TYPE:
                continue
            validated = validate_stage_call(ev, poll=poll)
            key = (poll, validated["from_posture"], validated["to_posture"])
            if key in seen_in_poll:
                continue
            seen_in_poll.add(key)
            calls.append({
                "event_type": STAGE_EVENT_TYPE,
                "poll": poll,
                "ticksGame": ticks,
                "from_posture": validated["from_posture"],
                "to_posture": validated["to_posture"],
                "from_label": validated["from_label"],
                "to_label": validated["to_label"],
                "go_dark": go_dark,
                "regard_after": rec.get("cathedral_regard_after"),
                "exposure_after": rec.get("exposure_pressure_after"),
                "knowledge_revealed": bool(rec.get("knowledge_revealed")),
                "manners_source": rec.get("manners_source"),
                "kyber_sale_source": rec.get("kyber_sale_source"),
                "sacrilege_source": rec.get("sacrilege_source"),
                "tool": validated["tool"],
                "params": validated["params"],
            })
    return calls


def _fmt_num(val):
    return "%.2f" % val if isinstance(val, (int, float)) and type(val) is not bool else "?"


def transcript(records):
    """Game-day transcript of validated conduct-stage transitions in a shadow log."""
    out = []
    for item in extract_stage_calls(records):
        day = (item["ticksGame"] or 0) / 60000.0
        tags = []
        if item["go_dark"]:
            tags.append("[GO-DARK]")
        if item["knowledge_revealed"]:
            tags.append("[REVEALED kept]")
        suffix = ("  " + " ".join(tags)) if tags else ""
        out.append(
            "Day %5.2f  poll %3s  %-9s -> %-9s  regard=%-6s  exposure=%-5s  %s %s%s"
            % (
                day,
                item["poll"],
                item["from_label"],
                item["to_label"],
                _fmt_num(item["regard_after"]),
                _fmt_num(item["exposure_after"]),
                item["tool"],
                json.dumps(item["params"], sort_keys=True),
                suffix,
            )
        )
    return out


def apply_stage_calls(records, rb=None, dry_run=True, require_present=True):
    """Validate every stage transition fail-closed, then invoke jawa/cathedral_attitude_set_stage over RimBridge.

    Fail-closed: raises ValueError on any schema violation before calling the bridge once; in live apply mode,
    raises RuntimeError if the bridge returns success!=True, present!=True (unless require_present=False), or a
    read-back stage that does not equal the requested stage.
    """
    calls = extract_stage_calls(records)
    planned = [
        {
            "tool": c["tool"],
            "params": dict(c["params"]),
            "event_type": c["event_type"],
            "poll": c["poll"],
            "from_posture": c["from_posture"],
            "to_posture": c["to_posture"],
            "go_dark": c["go_dark"],
        }
        for c in calls
    ]
    if dry_run:
        return {"dry_run": True, "applied": 0, "skipped_absent": 0, "planned": planned}
    if rb is None:
        raise ValueError("apply_stage_calls with dry_run=False requires a RimBridge client")

    responses = []
    applied = 0
    skipped_absent = 0
    for call in planned:
        resp = rb.call(call["tool"], call["params"])
        if not isinstance(resp, dict) or resp.get("success") is not True:
            raise RuntimeError("%s failed on poll %s (stage=%d): %r"
                               % (call["tool"], call["poll"], call["params"]["stage"], resp))
        present = resp.get("present")
        if present is False:
            if require_present:
                raise RuntimeError("%s reported present=False on poll %s (stage=%d): %s"
                                   % (call["tool"], call["poll"], call["params"]["stage"],
                                      resp.get("reason") or resp))
            skipped_absent += 1
            responses.append(resp)
            continue
        if present is not True:
            raise RuntimeError("%s returned unexpected present=%r on poll %s: %r"
                               % (call["tool"], present, call["poll"], resp))
        got_stage = resp.get("stage")
        want_stage = call["params"]["stage"]
        if type(got_stage) is not int or got_stage != want_stage:
            raise RuntimeError("%s read-back stage mismatch on poll %s: expected %d, got %r"
                               % (call["tool"], call["poll"], want_stage, got_stage))
        applied += 1
        responses.append(resp)
    return {
        "dry_run": False,
        "applied": applied,
        "skipped_absent": skipped_absent,
        "responses": responses,
    }


def load_records(log_path):
    records = []
    with open(log_path, encoding="utf-8") as f:
        for line_no, raw in enumerate(f, start=1):
            ln = raw.strip()
            if not ln:
                continue
            obj = json.loads(ln)
            if not isinstance(obj, dict):
                raise ValueError("%s line %d is not a JSON object" % (log_path, line_no))
            records.append(obj)
    return records


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("log", help="path to gm_blackboard_shadow.py JSONL log")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="validate and print planned stage transitions (default)")
    mode.add_argument("--apply", action="store_true",
                      help="apply each validated stage transition to a live map via jawa/cathedral_attitude_set_stage")
    ap.add_argument("--allow-absent", action="store_true",
                    help="with --apply: tolerate present=False (off-Cathedral map or RustCathedralHum unloaded) as skipped")
    ap.add_argument("--out", help="write transcript to this file in dry-run mode")
    args = ap.parse_args(argv)

    records = load_records(args.log)
    if args.apply:
        if HERE not in sys.path:
            sys.path.insert(0, HERE)
        from rimbridge_client import RimBridge, resolve_endpoint
        host, port, token = resolve_endpoint()
        with RimBridge(host, port, token) as rb:
            res = apply_stage_calls(records, rb=rb, dry_run=False, require_present=not args.allow_absent)
        print("cathedral_stage_sync: applied %d transition(s) (%d skipped absent) via RimBridge"
              % (res["applied"], res["skipped_absent"]))
        return 0

    res = apply_stage_calls(records, dry_run=True)
    lines = transcript(records)
    text = "\n".join(lines) + ("\n" if lines else "")
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(text)
        print("cathedral_stage_sync: %d transition(s) validated; %d lines -> %s"
              % (len(res["planned"]), len(lines), args.out))
    else:
        sys.stdout.write(text)
        sys.stderr.write("cathedral_stage_sync: dry-run OK (%d transition(s) validated, 0 applied)\n"
                         % len(res["planned"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
