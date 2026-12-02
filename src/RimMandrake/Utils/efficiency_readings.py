#!/usr/bin/env python3
"""efficiency_readings.py — one read-only command printing the seven slender-pipeline readings.

Boundary page: design/specs/2026-12-01-efficiency-readings/boundary.md
Selftest:      src/RimMandrake/Utils/selftest_efficiency_readings.py
Plan table:    design/specs/2026-12-01-slender-pipeline/plan.md ("How we know it worked")

Usage:
    python3 src/RimMandrake/Utils/efficiency_readings.py --days 7
    python3 src/RimMandrake/Utils/efficiency_readings.py --since 2026-11-25
    python3 src/RimMandrake/Utils/efficiency_readings.py --days 7 --samples 20 --json out.json

Read-only: mutates no repository or runtime record and starts no agent or game.
"""
from __future__ import annotations

import argparse
import collections
import datetime
import json
import os
import re
import statistics
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_DEFAULT = HERE.parents[2]
RIMFLOW_DIR = REPO_DEFAULT / "src" / "RimMandrake" / "rimflow"
for _p in (str(HERE), str(RIMFLOW_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import model as rimflow_model  # noqa: E402
import probe_result  # noqa: E402
import rmpaths  # noqa: E402
import time_budget  # noqa: E402

PIPELINE_CODE_PREFIXES = (
    "src/RimMandrake/Utils/",
    "src/RimMandrake/rimflow/",
    "src/RimMandrake/bridgetools/",
    ".claude/",
)
PIPELINE_CODE_EXTS = (".py", ".cs", ".sh", ".ps1", ".psm1", ".bat", ".cmd")
PIPELINE_ROOT_SCRIPTS = frozenset(
    {"publish", "pipe", "bridge", "game", "tweak", "mirror", "sync", "measure", "testq", "acct", "deploy"}
)

FRESH_READ_ID_RX = re.compile(r"^RIMMANDRAKE_READ_FIX_|_WITH_FRESH_EYES$")
NEW_MACHINERY_ID_RX = re.compile(r"NEW_MACHINERY_REVIEW")
ROUTINE_STAGE_ID_RX = re.compile(r"^RIMMANDRAKE_(?:AUTOBUILD|DRIVE|JUDGE|STEWARD|ADVANCE|CONFIRM|RETAKE)_")
FAILURE_PREFIXES = (
    "OPS_",
    "LIVE_RESTORE_",
    "RELAPSE_",
    "SELFTEST_FIX_",
    "HARNESS_REPAIR_",
    "STEVE_LANE_",
    "NIGHTLY_",
)
FIX_VERB_ID_RX = re.compile(r"^(?:RIMMANDRAKE|RIMMASTER)_(?:FIX|REPAIR|UNSTICK|RESTORE|RECOVER|GREEN|TRIAGE)_")
OBSERVED_FAILURE_TEXT_RX = re.compile(
    r"\b(?:fail(?:s|ed|ing|ure)?|throws?|exception|crash(?:es|ed|ing)?|broken|outage|unreachable|relapsed?|"
    r"stuck|hung|hangs?|timed?\s*out|timeout|dead\b|died|red\s+decider|is\s+red|went\s+red|checks?\s+red|"
    r"selftest\S*\s+is\s+red|refused|refusal|stalled|corrupt(?:ed)?|torn|leaks?|regressed|regression|"
    r"wrong\s+(?:mod|list|value|path|seat|stage|result|count)|unmatched|oom|infinite\s+loop|"
    r"false\s+positive|false\s+death|blocks?\s+wearing|cannot\s+allocate)\b",
    re.I,
)
PASS_OBSERVED_RX = re.compile(r"\bto\s+passed\b", re.I)
PASS_WOULD_RX = re.compile(r"--to\s+passed\b", re.I)
SEMVER_RX = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")

MAX_TICK_GAP_S = 300.0  # cap inter-tick gaps so tick outages do not count as owner_hold


def parse_iso_ts(text: str) -> float:
    """Parse an ISO-8601 date or timestamp into UTC POSIX seconds."""
    s = text.strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        dt = datetime.datetime.fromisoformat(s + "T00:00:00+00:00")
    else:
        dt = datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
    return dt.timestamp()


def fmt_iso_utc(ts: float) -> str:
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def is_fresh_read_event(iid: str, ev: dict) -> bool:
    eff = str(ev.get("effect") or "")
    title = str(ev.get("title") or "")
    return (
        bool(FRESH_READ_ID_RX.search(iid))
        or "fresh_reader.py" in eff
        or title.startswith("Fresh read of a fix:")
    )


def classify_failure_ticket(iid: str, ev: dict) -> tuple[bool, str]:
    """Deterministic classifier for Reading 7 (tickets filed from a failure that happened)."""
    kind = str(ev.get("kind") or "").lower()
    title = str(ev.get("title") or "")
    eff = str(ev.get("effect") or "")

    if is_fresh_read_event(iid, ev):
        return False, "excl:fresh_reader"
    if NEW_MACHINERY_ID_RX.search(iid) or "new_machinery_review.py" in eff:
        return False, "excl:new_machinery_review"
    if kind in ("owed", "design", "notice", "review"):
        return False, f"excl:kind={kind}"
    if ROUTINE_STAGE_ID_RX.match(iid):
        return False, "excl:routine_stage"
    if iid.startswith(FAILURE_PREFIXES):
        return True, "F1:failure_prefix"
    if kind in ("bug", "fix", "alarm"):
        return True, f"F2:kind={kind}"
    if ev.get("ownerSaid"):
        return False, "excl:owner_order_non_bug"
    if FIX_VERB_ID_RX.match(iid):
        return True, "F3:fix_verb_id"
    if OBSERVED_FAILURE_TEXT_RX.search(title):
        return True, "F4:observed_failure_text"
    return False, "excl:other_non_failure"


def _even_sample(items: list[dict], limit: int) -> list[dict]:
    if limit <= 0 or not items:
        return []
    if len(items) <= limit:
        return list(items)
    step = len(items) / float(limit)
    return [items[int(i * step)] for i in range(limit)]


def _load_ledger_events(repo: Path) -> probe_result.Answer:
    head = repo / "infrastructure" / "state" / "ledger" / "events.jsonl"
    files = rimflow_model.ledger_files(str(head))
    if not files:
        return probe_result.could_not_look(
            f"no ledger files under {repo / 'infrastructure' / 'state' / 'ledger'}"
        )
    try:
        events = rimflow_model.read_clone(str(head))
    except (rimflow_model.LedgerError, OSError, ValueError, KeyError, TypeError) as exc:
        return probe_result.could_not_look(f"ledger unreadable: {exc}")
    return probe_result.value(events)


def _group_ledger_by_item(events: list[dict]) -> tuple[dict[str, list[dict]], int]:
    by_id: dict[str, list[dict]] = collections.defaultdict(list)
    bad_ts = 0
    for ev in events:
        iid = ev.get("id") or ev.get("name")
        ts_s = ev.get("ts")
        if not iid or not ts_s:
            continue
        try:
            t = parse_iso_ts(str(ts_s))
        except ValueError:
            bad_ts += 1
            continue
        rec = dict(ev)
        rec["_t"] = t
        by_id[str(iid)].append(rec)
    return by_id, bad_ts


def _make_reading(
    key: str,
    label: str,
    target: str,
    status: str,
    value: float | int | None,
    display: str,
    n: int | None,
    reason: str | None = None,
    details: dict | None = None,
) -> dict:
    return {
        "key": key,
        "label": label,
        "target": target,
        "status": status,
        "value": value,
        "display": display,
        "n": n,
        "reason": reason,
        "details": details or {},
    }


def _reading_could_not_look(key: str, label: str, target: str, cause: str) -> dict:
    return _make_reading(
        key=key,
        label=label,
        target=target,
        status="could not look",
        value=None,
        display="could not look",
        n=None,
        reason=cause,
    )


def _compute_ledger_readings(
    ledger_ans: probe_result.Answer,
    t0: float,
    t1: float,
    sample_limit: int,
) -> tuple[dict, dict, dict, dict]:
    """Compute Readings 1, 2, 3, and 7 from the ledger."""
    k1 = ("ticket_lead_mean_h", "a ticket, filing to close, mean", "under 4 h")
    k2 = ("ticket_wait_share_pct", "the wait before a run touches a ticket, share of the lead", "under 40%")
    k3 = ("fresh_read_tickets_filed", "fresh-read tickets filed in a week", "under 20")
    k7 = (
        "failure_tickets_filed",
        "tickets filed from a failure that happened, in a week",
        "not above baseline by >25%",
    )

    if not ledger_ans.ok:
        cause = ledger_ans.cause or "ledger unreadable"
        return (
            _reading_could_not_look(*k1, cause),
            _reading_could_not_look(*k2, cause),
            _reading_could_not_look(*k3, cause),
            _reading_could_not_look(*k7, cause),
        )

    by_id, bad_ts = _group_ledger_by_item(ledger_ans.value)

    non_fr_leads: list[float] = []
    all_leads: list[float] = []
    claimed_waits: list[float] = []
    claimed_leads: list[float] = []
    fresh_read_ids: list[str] = []
    failures: list[dict] = []
    non_failures: list[dict] = []
    reason_counts: collections.Counter = collections.Counter()

    for iid, evs in sorted(by_id.items()):
        open_evs = [e for e in evs if e.get("event") in ("file", "spawn")]
        if not open_evs:
            continue
        first_open = open_evs[0]
        t_open = first_open["_t"]
        fr = is_fresh_read_event(iid, first_open)

        if t0 <= t_open <= t1:
            if fr:
                fresh_read_ids.append(iid)
            is_fail, why = classify_failure_ticket(iid, first_open)
            reason_counts[why] += 1
            entry = {
                "id": iid,
                "ts": first_open.get("ts"),
                "event": first_open.get("event"),
                "kind": first_open.get("kind"),
                "rule": why,
                "title": str(first_open.get("title") or "").strip(),
            }
            if is_fail:
                failures.append(entry)
            else:
                non_failures.append(entry)

        closes_in_win = [e["_t"] for e in evs if e.get("event") == "close" and t0 <= e["_t"] <= t1]
        if t0 <= t_open <= t1 and closes_in_win:
            t_close = closes_in_win[-1]
            lead_s = t_close - t_open
            if lead_s < 0:
                continue
            all_leads.append(lead_s)
            if not fr:
                non_fr_leads.append(lead_s)
                touches = [
                    e["_t"]
                    for e in evs
                    if e.get("event") in ("claim", "start", "lease") and t_open <= e["_t"] <= t_close
                ]
                if touches:
                    wait_s = max(0.0, touches[0] - t_open)
                    claimed_waits.append(wait_s)
                    claimed_leads.append(lead_s)

    # Reading 1: ticket filing to close mean (non-fresh-read)
    if non_fr_leads:
        mean_h = statistics.mean(non_fr_leads) / 3600.0
        med_h = statistics.median(non_fr_leads) / 3600.0
        r1 = _make_reading(
            *k1,
            status="MEASURED",
            value=round(mean_h, 2),
            display=f"{mean_h:.2f} h",
            n=len(non_fr_leads),
            details={
                "median_h": round(med_h, 2),
                "all_tickets_n": len(all_leads),
                "all_tickets_mean_h": round(statistics.mean(all_leads) / 3600.0, 2) if all_leads else None,
                "bad_ts_skipped": bad_ts,
            },
        )
    else:
        r1 = _make_reading(
            *k1,
            status="MEASURED",
            value=None,
            display="n/a (n=0 in window)",
            n=0,
            details={"bad_ts_skipped": bad_ts},
        )

    # Reading 2: wait before first touch share of summed lead
    total_claimed_lead = sum(claimed_leads)
    if claimed_leads and total_claimed_lead > 0:
        share_pct = (sum(claimed_waits) / total_claimed_lead) * 100.0
        r2 = _make_reading(
            *k2,
            status="MEASURED",
            value=round(share_pct, 1),
            display=f"{share_pct:.1f}%",
            n=len(claimed_leads),
            details={
                "wait_median_min": round(statistics.median(claimed_waits) / 60.0, 1),
                "wait_mean_h": round(statistics.mean(claimed_waits) / 3600.0, 2),
                "sum_wait_h": round(sum(claimed_waits) / 3600.0, 1),
                "sum_lead_h": round(total_claimed_lead / 3600.0, 1),
            },
        )
    else:
        r2 = _make_reading(
            *k2,
            status="MEASURED",
            value=None,
            display="n/a (n=0 in window)",
            n=0,
        )

    # Reading 3: fresh-read tickets filed
    r3 = _make_reading(
        *k3,
        status="MEASURED",
        value=len(fresh_read_ids),
        display=str(len(fresh_read_ids)),
        n=len(fresh_read_ids),
    )

    # Reading 7: tickets filed from a failure that happened
    failures.sort(key=lambda x: (x["ts"] or "", x["id"]))
    non_failures.sort(key=lambda x: (x["ts"] or "", x["id"]))
    r7 = _make_reading(
        *k7,
        status="MEASURED",
        value=len(failures),
        display=str(len(failures)),
        n=len(failures) + len(non_failures),
        details={
            "failure_count": len(failures),
            "non_failure_count": len(non_failures),
            "rule_breakdown": dict(sorted(reason_counts.items())),
            "failure_samples": _even_sample(failures, sample_limit),
            "non_failure_samples": _even_sample(non_failures, sample_limit),
        },
    )
    return r1, r2, r3, r7


def _is_pipeline_code_path(rel_path: str) -> bool:
    if rel_path in PIPELINE_ROOT_SCRIPTS:
        return True
    return rel_path.startswith(PIPELINE_CODE_PREFIXES) and rel_path.endswith(PIPELINE_CODE_EXTS)


def _compute_pipeline_commit_reading(repo: Path, t0: float, t1: float) -> dict:
    """Compute Reading 4: pipeline code, commit to main, median (git log %ct - %at)."""
    key = "pipeline_commit_to_main_median_min"
    label = "pipeline code, commit to main, median"
    target = "under 3 min"

    if not (repo / ".git").exists():
        return _reading_could_not_look(key, label, target, f"not a git repository: {repo}")

    cmd = [
        "git",
        "-C",
        str(repo),
        "log",
        f"--since={fmt_iso_utc(t0)}",
        f"--until={fmt_iso_utc(t1)}",
        "--format=COMMIT %H %at %ct",
        "--name-only",
    ]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=time_budget.CALL_S,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return _reading_could_not_look(key, label, target, f"git log failed: {exc}")

    if proc.returncode != 0:
        err = (proc.stderr or "").strip() or f"exit {proc.returncode}"
        return _reading_could_not_look(key, label, target, f"git log error: {err}")

    durs: list[int] = []
    cur_at = 0
    cur_ct = 0
    cur_files: list[str] = []
    in_commit = False

    def flush() -> None:
        if not in_commit or not cur_files:
            return
        if not (t0 <= cur_ct <= t1):
            return
        dt = cur_ct - cur_at
        if dt < 0:
            return
        if any(_is_pipeline_code_path(p) for p in cur_files):
            durs.append(dt)

    for ln in proc.stdout.splitlines():
        if ln.startswith("COMMIT "):
            flush()
            parts = ln.split()
            if len(parts) >= 4:
                cur_at = int(parts[2])
                cur_ct = int(parts[3])
                cur_files = []
                in_commit = True
            else:
                in_commit = False
        elif ln.strip() and in_commit:
            cur_files.append(ln.strip())
    flush()

    if not durs:
        return _make_reading(
            key, label, target, status="MEASURED", value=None, display="n/a (n=0 in window)", n=0
        )

    med_min = statistics.median(durs) / 60.0
    mean_min = statistics.mean(durs) / 60.0
    sorted_durs = sorted(durs)
    p90_min = sorted_durs[min(len(sorted_durs) - 1, int(len(sorted_durs) * 0.9))] / 60.0
    return _make_reading(
        key,
        label,
        target,
        status="MEASURED",
        value=round(med_min, 2),
        display=f"{med_min:.1f} min",
        n=len(durs),
        details={"mean_min": round(mean_min, 2), "p90_min": round(p90_min, 2)},
    )


def _is_minor_or_patch_version(ver: str) -> bool:
    m = SEMVER_RX.match(str(ver or "").strip())
    if not m:
        return False
    major, minor, patch = int(m.group(1)), int(m.group(2)), int(m.group(3))
    return (major, minor, patch) > (0, 1, 0)


def _load_maturation_ticks(data_root: Path | None) -> probe_result.Answer:
    if data_root is None:
        return probe_result.could_not_look("RM_DATA_ROOT unavailable")
    ticks_path = data_root / "dispatcher" / "maturation" / "ticks.jsonl"
    if not ticks_path.is_file():
        return probe_result.could_not_look(f"maturation ticks missing: {ticks_path}")
    ticks: list[tuple[float, dict]] = []
    try:
        with open(ticks_path, encoding="utf-8") as fh:
            for lineno, line in enumerate(fh, 1):
                s = line.strip()
                if not s:
                    continue
                try:
                    d = json.loads(s)
                    if not isinstance(d, dict):
                        return probe_result.could_not_look(f"{ticks_path}:{lineno} is not a JSON object")
                    decs = d.get("decisions")
                    if decs is None:
                        decs = {}
                    if not isinstance(decs, dict):
                        return probe_result.could_not_look(f"{ticks_path}:{lineno} has non-object decisions")
                    ticks.append((float(d["at"]), decs))
                except (ValueError, KeyError, TypeError) as exc:
                    return probe_result.could_not_look(f"malformed tick at {ticks_path}:{lineno}: {exc}")
    except OSError as exc:
        return probe_result.could_not_look(f"cannot read {ticks_path}: {exc}")
    if not ticks:
        return probe_result.could_not_look(f"maturation ticks file is empty: {ticks_path}")
    ticks.sort(key=lambda x: x[0])
    return probe_result.value(ticks)


def _integrate_owner_hold_s(
    ticks: list[tuple[float, dict]], mod: str, t_start: float, t_end: float
) -> tuple[float, int]:
    hold_s = 0.0
    overlap = 0
    for i, (at, decs) in enumerate(ticks):
        if at < t_start:
            continue
        if at > t_end:
            break
        overlap += 1
        nxt = ticks[i + 1][0] if i + 1 < len(ticks) else at + 60.0
        dt = min(max(0.0, nxt - at), MAX_TICK_GAP_S)
        if at + dt > t_end:
            dt = max(0.0, t_end - at)
        val = decs.get(mod)
        st = val[0] if isinstance(val, list) and val else str(val or "")
        if st == "owner_hold":
            hold_s += dt
    return hold_s, overlap


def _compute_minor_mod_active_reading(
    repo: Path,
    data_root: Path | None,
    t0: float,
    t1: float,
) -> dict:
    """Compute Reading 5: minor mod version, lock to his walk, active time."""
    key = "minor_mod_active_lock_to_walk_median_h"
    label = "a minor mod version, lock to his walk, active time"
    target = "under 20 h"

    concepts_dir = repo / "design" / "concepts"
    if not concepts_dir.is_dir():
        return _reading_could_not_look(key, label, target, f"concepts directory missing: {concepts_dir}")

    ticks_ans = _load_maturation_ticks(data_root)
    if not ticks_ans.ok:
        return _reading_could_not_look(key, label, target, ticks_ans.cause or "ticks unreadable")
    ticks = ticks_ans.value

    record_paths = sorted(concepts_dir.glob("*/version/stage_record*.json"))
    if not record_paths:
        return _reading_could_not_look(key, label, target, f"no stage_record*.json under {concepts_dir}")

    matched: list[dict] = []
    for path in record_paths:
        try:
            rec = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            return _reading_could_not_look(key, label, target, f"unreadable stage record {path}: {exc}")
        if not isinstance(rec, dict):
            return _reading_could_not_look(key, label, target, f"stage record is not a JSON object: {path}")
        ver = str(rec.get("version") or "")
        if not _is_minor_or_patch_version(ver):
            continue
        mod = str(rec.get("mod") or path.parents[1].name)
        moves = rec.get("moves") or []
        if not isinstance(moves, list) or not moves:
            continue
        walk_moves = [m for m in moves if isinstance(m, dict) and m.get("to") == "his_walk"]
        if not walk_moves:
            # Support slender one-command passes that fast-forward straight to passed
            walk_moves = [m for m in moves if isinstance(m, dict) and m.get("to") == "passed"]
        if not walk_moves:
            continue
        try:
            t_lock = parse_iso_ts(str(moves[0]["at"]))
            t_walk = parse_iso_ts(str(walk_moves[0]["at"]))
        except (KeyError, TypeError, ValueError) as exc:
            return _reading_could_not_look(key, label, target, f"malformed move timestamp in {path}: {exc}")
        if not (t0 <= t_walk <= t1):
            continue
        clock_s = max(0.0, t_walk - t_lock)
        hold_s, overlap = _integrate_owner_hold_s(ticks, mod, t_lock, t_walk)
        if overlap == 0:
            return _reading_could_not_look(
                key,
                label,
                target,
                f"maturation ticks do not overlap {mod}@{ver} ({moves[0]['at']} to {walk_moves[0]['at']})",
            )
        active_s = max(0.0, clock_s - hold_s)
        matched.append(
            {
                "mod": mod,
                "version": ver,
                "lock_at": moves[0]["at"],
                "walk_at": walk_moves[0]["at"],
                "walk_stage": walk_moves[0]["to"],
                "clock_h": round(clock_s / 3600.0, 2),
                "owner_hold_h": round(hold_s / 3600.0, 2),
                "active_h": round(active_s / 3600.0, 2),
            }
        )

    if not matched:
        return _make_reading(
            key,
            label,
            target,
            status="MEASURED",
            value=None,
            display="n/a (n=0 in window)",
            n=0,
            details={"versions": []},
        )

    med_h = statistics.median([m["active_h"] for m in matched])
    return _make_reading(
        key,
        label,
        target,
        status="MEASURED",
        value=round(med_h, 2),
        display=f"{med_h:.1f} h",
        n=len(matched),
        details={"versions": matched},
    )


def _is_pass_refusal(rec: dict) -> bool:
    if rec.get("family") != "maturation_advance" or rec.get("kind") != "refusal":
        return False
    inner = rec.get("record") or {}
    if not isinstance(inner, dict):
        return False
    clause = str(inner.get("clause") or "")
    if clause in ("owner_said", "walk_build"):
        return True
    observed = str(inner.get("observed") or "")
    would_pass = str(inner.get("would_pass") or "")
    return bool(PASS_OBSERVED_RX.search(observed) or PASS_WOULD_RX.search(would_pass))


def _compute_pass_refusals_reading(data_root: Path | None, t0: float, t1: float) -> dict:
    """Compute Reading 6: refusals of his pass (from refusal_contract/refusals.jsonl)."""
    key = "pass_refusals"
    label = "refusals of his pass"
    target = "0"

    if data_root is None:
        return _reading_could_not_look(key, label, target, "RM_DATA_ROOT unavailable")
    ref_path = data_root / "refusal_contract" / "refusals.jsonl"
    if not ref_path.is_file():
        return _reading_could_not_look(key, label, target, f"refusal log missing: {ref_path}")

    pass_refs: list[dict] = []
    all_adv_refs = 0
    try:
        with open(ref_path, encoding="utf-8") as fh:
            for lineno, line in enumerate(fh, 1):
                s = line.strip()
                if not s:
                    continue
                try:
                    rec = json.loads(s)
                except ValueError as exc:
                    return _reading_could_not_look(key, label, target, f"malformed JSON at {ref_path}:{lineno}: {exc}")
                if not isinstance(rec, dict):
                    return _reading_could_not_look(key, label, target, f"non-object JSON at {ref_path}:{lineno}")
                if rec.get("family") != "maturation_advance" or rec.get("kind") != "refusal":
                    continue
                inner = rec.get("record")
                if inner is not None and not isinstance(inner, dict):
                    return _reading_could_not_look(key, label, target, f"non-object record at {ref_path}:{lineno}")
                ts_s = rec.get("at")
                if not ts_s:
                    return _reading_could_not_look(key, label, target, f"missing timestamp at {ref_path}:{lineno}")
                try:
                    ts = parse_iso_ts(str(ts_s))
                except ValueError as exc:
                    return _reading_could_not_look(key, label, target, f"malformed timestamp at {ref_path}:{lineno}: {exc}")
                if not (t0 <= ts <= t1):
                    continue
                all_adv_refs += 1
                if _is_pass_refusal(rec):
                    inner_d = inner or {}
                    pass_refs.append(
                        {
                            "at": ts_s,
                            "item": rec.get("item"),
                            "clause": inner_d.get("clause"),
                            "observed": str(inner_d.get("observed") or ""),
                        }
                    )
    except OSError as exc:
        return _reading_could_not_look(key, label, target, f"cannot read {ref_path}: {exc}")

    return _make_reading(
        key,
        label,
        target,
        status="MEASURED",
        value=len(pass_refs),
        display=str(len(pass_refs)),
        n=len(pass_refs),
        details={
            "all_maturation_advance_refusals": all_adv_refs,
            "pass_refusals": pass_refs,
        },
    )


def compute_all_readings(
    repo: Path,
    data_root: Path | None,
    t0: float,
    t1: float,
    sample_limit: int = 20,
) -> dict:
    ledger_ans = _load_ledger_events(repo)
    r1, r2, r3, r7 = _compute_ledger_readings(ledger_ans, t0, t1, sample_limit)
    r4 = _compute_pipeline_commit_reading(repo, t0, t1)
    r5 = _compute_minor_mod_active_reading(repo, data_root, t0, t1)
    r6 = _compute_pass_refusals_reading(data_root, t0, t1)
    return {
        "window": {
            "since": fmt_iso_utc(t0),
            "until": fmt_iso_utc(t1),
            "days": round((t1 - t0) / 86400.0, 2),
        },
        "readings": [r1, r2, r3, r4, r5, r6, r7],
    }


def format_markdown(report: dict, include_samples: bool = False) -> str:
    win = report["window"]
    lines = [
        f"Window: `{win['since']}` to `{win['until']}` ({win['days']} days)",
        "",
        "| reading | value | status | worked if |",
        "|---|---|---|---|",
    ]
    for row in report["readings"]:
        if row["status"] == "MEASURED":
            status_cell = f"MEASURED (n={row['n']})"
        else:
            status_cell = f"could not look: {row['reason']}"
        lines.append(f"| {row['label']} | {row['display']} | {status_cell} | {row['target']} |")

    if include_samples:
        r7 = next((r for r in report["readings"] if r["key"] == "failure_tickets_filed"), None)
        if r7 and r7["status"] == "MEASURED":
            det = r7["details"]
            lines.append("")
            lines.append(
                f"### Failure-ticket classifier breakdown (`{det['failure_count']}` failure / "
                f"`{det['non_failure_count']}` non-failure of `{r7['n']}` tickets opened in window)"
            )
            lines.append("")
            lines.append("| rule tag | count |")
            lines.append("|---|---:|")
            for tag, cnt in det["rule_breakdown"].items():
                lines.append(f"| `{tag}` | {cnt} |")

            def _emit_samples(heading: str, rows: list[dict]) -> None:
                lines.append("")
                lines.append(f"### {heading} ({len(rows)} shown)")
                lines.append("")
                lines.append("| # | ticket id | rule | title |")
                lines.append("|---:|---|---|---|")
                for idx, item in enumerate(rows, 1):
                    title = item["title"].replace("|", "\\|").replace("\n", " ")
                    lines.append(f"| {idx} | `{item['id']}` | `{item['rule']}` | {title} |")

            _emit_samples("Sample tickets: failure that happened", det["failure_samples"])
            _emit_samples("Sample tickets: not a failure", det["non_failure_samples"])

    return "\n".join(lines) + "\n"


def _resolve_data_root(arg: str | None) -> Path | None:
    if arg:
        return Path(arg)
    try:
        return rmpaths.rm_data_root()
    except rmpaths.RmDataRootUnset:
        return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Print the seven slender-pipeline efficiency readings from repository and runtime records."
    )
    parser.add_argument("--days", type=float, default=None, help="Lookback window in days (default: 7 if --since omitted).")
    parser.add_argument("--since", type=str, default=None, help="Window start (ISO date YYYY-MM-DD or timestamp).")
    parser.add_argument("--until", type=str, default=None, help="Window end (ISO date or timestamp; default: now UTC).")
    parser.add_argument("--json", dest="json_path", type=str, default=None, help="Write structured readings to this JSON file.")
    parser.add_argument(
        "--samples",
        type=int,
        default=0,
        help="Print N sample tickets of each side for the failure-ticket reading (e.g. --samples 20).",
    )
    parser.add_argument("--repo", type=str, default=None, help="Repository root override (default: this repo).")
    parser.add_argument("--data-root", type=str, default=None, help="Runtime data root override (default: rmpaths).")
    args = parser.parse_args(argv)

    if args.days is not None and args.since is not None:
        parser.error("pass either --days or --since, not both")

    try:
        t1 = parse_iso_ts(args.until) if args.until else datetime.datetime.now(datetime.timezone.utc).timestamp()
        if args.since:
            t0 = parse_iso_ts(args.since)
        else:
            days = 7.0 if args.days is None else args.days
            if days <= 0:
                parser.error("--days must be positive")
            t0 = t1 - days * 86400.0
    except ValueError as exc:
        parser.error(f"invalid date/timestamp: {exc}")

    if t0 > t1:
        parser.error("--since must not be after --until")

    repo = Path(args.repo).resolve() if args.repo else REPO_DEFAULT
    data_root = _resolve_data_root(args.data_root)
    sample_n = args.samples if args.samples > 0 else 20
    report = compute_all_readings(repo, data_root, t0, t1, sample_limit=sample_n)

    if args.json_path:
        out_path = Path(args.json_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    sys.stdout.write(format_markdown(report, include_samples=(args.samples > 0)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
