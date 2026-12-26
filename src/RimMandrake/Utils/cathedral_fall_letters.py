#!/usr/bin/env python3
"""cathedral_fall_letters.py -- the fall and mourning letter-injection lane for CATHEDRAL_EXPOSURE_COMPLETION_1.

Reads a gm_blackboard_shadow.py JSONL log, extracts the witnessed fall-stage letters (`cathedral_fall_stage`) and
gravship mourning letters (`gravship_mourning_register`) in order, lints every label and body through
cathedral_arc_lint.py at stage -1 (pre-reveal rules: the fall can come before the reveal), and either prints the
player-readable transcript (--dry-run, default) or posts each letter to a live game via the bridge tool
`jawa/send_letter` (--apply).

gm_blackboard_shadow.py itself stays read-only by construction; this separate lane owns the write act so a live
A3 run can post the exact letters the shadow log recorded without weakening the blackboard's READ_TOOLS gate.
Calls no LLM and no subprocesses (Oracle-absent by construction).

    python3 cathedral_fall_letters.py <shadow_log.jsonl> [--dry-run] [--out <file>]
    python3 cathedral_fall_letters.py <shadow_log.jsonl> --apply
"""
import argparse
import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LINT_PATH = os.path.abspath(os.path.join(HERE, "..", "RustCathedral", "cathedral_arc_lint.py"))
# Matches JawaBenchTerrainTools.SendLetter documented LetterDefs.
ALLOWED_LETTER_DEFS = frozenset({"NeutralEvent", "PositiveEvent", "NegativeEvent", "ThreatBig", "ThreatSmall"})
LETTER_EVENT_TYPES = frozenset({"cathedral_fall_stage", "gravship_mourning_register"})

_LINT_MOD = None


def _load_lint():
    global _LINT_MOD
    if _LINT_MOD is None:
        spec = importlib.util.spec_from_file_location("cathedral_arc_lint", LINT_PATH)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _LINT_MOD = mod
    return _LINT_MOD


def extract_letters(records):
    """Extract ordered, deduplicated fall-stage and mourning letters from shadow-log records.

    Raises ValueError on a malformed letter payload or an unknown LetterDef so no broken letter reaches the bridge.
    """
    seen = set()
    letters = []
    for rec in records:
        poll = rec.get("poll")
        ticks = rec.get("ticksGame") or 0
        for ev in rec.get("would_fire") or []:
            etype = ev.get("type")
            if etype not in LETTER_EVENT_TYPES:
                continue
            letter = ev.get("letter")
            if not isinstance(letter, dict):
                raise ValueError("poll %s %s event carries no structured letter dict" % (poll, etype))
            label = (letter.get("label") or "").strip()
            text = (letter.get("text") or "").strip()
            letter_def = (letter.get("letterDef") or "").strip()
            if not label or not text:
                raise ValueError("poll %s %s letter is missing label or text" % (poll, etype))
            if letter_def not in ALLOWED_LETTER_DEFS:
                raise ValueError("poll %s %s letter uses unsupported letterDef %r" % (poll, etype, letter_def))
            if etype == "cathedral_fall_stage":
                key = (etype, ev.get("stage_id") or label)
            else:
                idx = ev.get("line_index")
                key = (etype, idx if idx is not None else label)
            if key in seen:
                continue
            seen.add(key)
            letters.append({
                "event_type": etype,
                "key": key[1],
                "poll": poll,
                "ticksGame": ticks,
                "label": label,
                "text": text,
                "letterDef": letter_def,
            })
    return letters


def lint_letters(letters):
    """Lint every letter's label and text at stage -1 (pre-reveal rules) via cathedral_arc_lint.py."""
    lint = _load_lint()
    bad = []
    for item in letters:
        for field in ("label", "text"):
            for rule, term in lint.findings(item[field], -1):
                bad.append("%s:%s %s: %s -- %r" % (item["event_type"], item["key"], field, rule, term))
    return bad


def transcript(records):
    """Player-readable game-day transcript of a fall shadow log; bracketed lines are non-player state."""
    out = []
    seen = set()

    def day(r):
        return "Day %5.2f" % ((r.get("ticksGame") or 0) / 60000.0)

    for rec in records:
        for ev in rec.get("would_fire") or []:
            etype = ev.get("type")
            if etype == "cathedral_go_dark":
                out.append("%s  [go-dark flip #%s; exposure %.2f]"
                           % (day(rec), rec.get("go_dark_flip_count"), rec.get("exposure_pressure_after") or 0.0))
            elif etype == "cathedral_full_discovery":
                out.append("%s  [full discovery at exposure %.2f; knowledge gate unchanged]"
                           % (day(rec), rec.get("exposure_pressure_after") or 0.0))
            elif etype in LETTER_EVENT_TYPES:
                letter = ev.get("letter") or {}
                key = (etype, ev.get("stage_id") if etype == "cathedral_fall_stage" else ev.get("line_index"))
                if key in seen:
                    continue
                seen.add(key)
                out.append("%s  LETTER  [%s]  %s" % (day(rec), letter.get("letterDef", "?"), letter.get("label", "?")))
                for ln in (letter.get("text") or "").split("\n"):
                    out.append("            " + ln)
                out.append("")
            elif etype == "warzone_posture_flip":
                out.append("%s  [warzone posture flip active; faction-13 player hysteresis unchanged]" % day(rec))
            elif etype == "hutt_extraction_offer":
                offer = rec.get("hutt_extraction_offer") or {}
                out.append("%s  [Hutt extraction window: available=%s price=%s]"
                           % (day(rec), offer.get("extraction_available"), offer.get("extraction_price_silver")))
    return out


def inject_letters(records, rb=None, dry_run=True):
    """Validate and lint every fall/mourning letter, then post through jawa/send_letter when dry_run is False.

    Fail-closed: raises ValueError on any arc-linter finding before calling the bridge once.
    """
    letters = extract_letters(records)
    bad = lint_letters(letters)
    if bad:
        raise ValueError("cathedral_fall_letters refused to send: %s" % "; ".join(bad))
    payloads = [
        {"label": it["label"], "text": it["text"], "letterDef": it["letterDef"]}
        for it in letters
    ]
    if dry_run:
        return {"dry_run": True, "sent": 0, "planned": payloads}
    if rb is None:
        raise ValueError("inject_letters with dry_run=False requires a RimBridge client")
    responses = []
    for payload in payloads:
        resp = rb.call("jawa/send_letter", payload)
        if not isinstance(resp, dict) or not resp.get("success"):
            raise RuntimeError("jawa/send_letter failed for %r: %r" % (payload["label"], resp))
        responses.append(resp)
    return {"dry_run": False, "sent": len(responses), "responses": responses}


def load_records(log_path):
    with open(log_path, encoding="utf-8") as f:
        return [json.loads(ln) for ln in f if ln.strip()]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("log", help="path to gm_blackboard_shadow.py JSONL log")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="lint and print the player-readable transcript (default)")
    mode.add_argument("--apply", action="store_true", help="post each lint-clean letter to a live game via jawa/send_letter")
    ap.add_argument("--out", help="write transcript to this file in dry-run mode")
    args = ap.parse_args(argv)

    records = load_records(args.log)
    if args.apply:
        if HERE not in sys.path:
            sys.path.insert(0, HERE)
        from rimbridge_client import RimBridge, resolve_endpoint
        host, port, token = resolve_endpoint()
        with RimBridge(host, port, token) as rb:
            res = inject_letters(records, rb=rb, dry_run=False)
        print("cathedral_fall_letters: posted %d letter(s) via jawa/send_letter" % res["sent"])
        return 0

    res = inject_letters(records, dry_run=True)
    lines = transcript(records)
    text = "\n".join(lines) + ("\n" if lines else "")
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(text)
        print("cathedral_fall_letters: %d letter(s) lint-clean; %d transcript lines -> %s"
              % (len(res["planned"]), len(lines), args.out))
    else:
        sys.stdout.write(text)
        sys.stderr.write("cathedral_fall_letters: dry-run OK (%d letter(s) lint-clean, 0 sent)\n"
                         % len(res["planned"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
