#!/usr/bin/env python3
"""incident_packet.py - gather alarm facts from code and ops_watch, render an incident packet, and answer steady alarms.

Boundary page: design/specs/2026-11-23-alarm-facts/boundary.md
Acceptance:    design/specs/2026-11-23-agent-work-to-code/acceptance/rank9_alarm_facts_accept.py
Item:          RIMMANDRAKE_GATHER_ALARM_FACTS_BY_PROGRAM_MOST_END_ACKED

CLI:
    python3 src/RimMandrake/rimflow/incident_packet.py packet <metric> [--ops-dir DIR]
    python3 src/RimMandrake/rimflow/incident_packet.py answer <metric> [--ops-dir DIR]
"""
import argparse
import json
import math
import os
import re
import sys
import threading
import time
from collections.abc import Mapping

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import spend_talk  # noqa: E402

# budget: danger=a hung reader delays alarm launch; evidence=rank9_alarm_facts_accept.py contract deadline_s=20; longest=1s (local code and series reads)
DEFAULT_DEADLINE_S = 20.0
MAX_READINGS_SHOWN = 12
MAX_ACTS_SHOWN = 6
PARTS = ("definition", "readings", "owner_of_cause", "last_acts")
CODE_SOURCES = (
    "src/RimMandrake/Utils/ops_watch.py",
)


def _is_num(val):
    return isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(val)


def _fmt_age(age_s):
    if not _is_num(age_s):
        return "unknown age"
    if age_s < 0:
        return "0s ago"
    if age_s < 120:
        return "%ds ago" % int(round(age_s))
    if age_s < 7200:
        return "%.1fm ago" % (age_s / 60.0)
    if age_s < 172800:
        return "%.1fh ago" % (age_s / 3600.0)
    return "%.1fd ago" % (age_s / 86400.0)


def _clean_human_text(text):
    """Strip spend talk from human-written notes before they reach a launched agent."""
    stripped = spend_talk.strip(str(text or ""))
    # Guard against bare dollar figures that spend_talk might leave if formatted unusually.
    if "$" in stripped:
        stripped = re.sub(r"\$\s?\d[\d,.]*", "[redacted]", stripped)
    return stripped.strip()


def read_definition(metric, repo=REPO):
    """Read a metric's definition directly from code (never a prose doc page). -> {"text", "source"} or None."""
    if not isinstance(metric, str) or not metric.strip():
        return None
    target = metric.strip()
    quoted_rx = re.compile(r"""["']%s["']""" % re.escape(target))
    word_rx = re.compile(r"""(?:^|[^A-Za-z0-9_.-])%s(?:$|[^A-Za-z0-9_.-])""" % re.escape(target))
    for rel in CODE_SOURCES:
        full = os.path.join(repo, rel)
        try:
            with open(full, encoding="utf-8", errors="replace") as fh:
                lines = fh.readlines()
        except OSError:
            continue
        fallback = None
        for idx, line in enumerate(lines, start=1):
            if quoted_rx.search(line):
                snippet = " ".join(line.strip().split())
                return {"text": snippet, "source": "%s:%d" % (rel, idx)}
            if fallback is None and word_rx.search(line):
                fallback = {"text": " ".join(line.strip().split()), "source": "%s:%d" % (rel, idx)}
        if fallback is not None:
            return fallback
    return None


def packet(metric, facts):
    """Render an alarm incident packet from gathered `facts`. -> {"text": str, "could_not_look": [str]}."""
    if not isinstance(metric, str) or not metric.strip():
        raise ValueError("metric must be a non-empty string")
    f = facts if isinstance(facts, Mapping) else {}
    now = f.get("now") if _is_num(f.get("now")) else time.time()
    cnl = []
    lines = ["INCIDENT PACKET: %s" % metric.strip()]

    defn = f.get("definition")
    if defn is None:
        cnl.append("definition")
        lines.append("Definition: COULD NOT LOOK (not found in code)")
    elif isinstance(defn, dict) and defn.get("text") and defn.get("source"):
        lines.append("Definition: %s (%s)" % (defn["text"], defn["source"]))
    else:
        cnl.append("definition")
        lines.append("Definition: COULD NOT LOOK (malformed definition)")

    owner = f.get("owner_of_cause")
    if owner is None:
        cnl.append("owner_of_cause")
        lines.append("Owner of cause: COULD NOT LOOK")
    else:
        cleaned_owner = _clean_human_text(owner) or "(redacted)"
        lines.append("Owner of cause: %s" % cleaned_owner)

    readings = f.get("readings")
    if readings is None:
        cnl.append("readings")
        lines.append("Readings: COULD NOT LOOK")
    elif not isinstance(readings, list):
        cnl.append("readings")
        lines.append("Readings: COULD NOT LOOK (malformed readings)")
    elif not readings:
        lines.append("Readings: none (empty series)")
    else:
        ordered = sorted(
            [r for r in readings if isinstance(r, dict)],
            key=lambda r: r.get("t") if _is_num(r.get("t")) else -math.inf,
        )
        lines.append("Readings (%d total, showing up to %d newest):" % (len(ordered), MAX_READINGS_SHOWN))
        for r in ordered[-MAX_READINGS_SHOWN:]:
            t = r.get("t")
            age = _fmt_age(now - t) if _is_num(t) else "unknown age"
            lines.append("  - v=%s m=%s (%s)" % (r.get("v"), r.get("m"), age))

    acts = f.get("last_acts")
    if acts is None:
        cnl.append("last_acts")
        lines.append("Last acts: COULD NOT LOOK")
    elif not isinstance(acts, list):
        cnl.append("last_acts")
        lines.append("Last acts: COULD NOT LOOK (malformed acts)")
    elif not acts:
        lines.append("Last acts: none")
    else:
        lines.append("Last acts (showing up to %d newest):" % MAX_ACTS_SHOWN)
        for act in acts[-MAX_ACTS_SHOWN:]:
            if not isinstance(act, dict):
                continue
            ts = str(act.get("ts") or "unknown")
            cleaned = _clean_human_text(act.get("text") or "")
            if not cleaned:
                cleaned = "(spend wording removed)"
            lines.append("  - [%s] %s" % (ts, cleaned))

    lines.append("Plan:")
    lines.append("Trigger:")
    return {"text": "\n".join(lines), "could_not_look": cnl}


def answer(metric, facts, route):
    """Decide whether a program route can answer this alarm or an agent must read it. -> ("program"|"agent", why)."""
    if not isinstance(route, dict):
        return ("agent", "could not look: no route definition for %s" % metric)
    rkind = route.get("route")
    if rkind != "program":
        return ("agent", "route for %s is %r, never answered by program" % (metric, rkind))

    band = route.get("band")
    if not isinstance(band, dict) or not band:
        return ("agent", "program route for %s has no band" % metric)
    lo = band.get("min")
    hi = band.get("max")
    if lo is None and hi is None:
        return ("agent", "program route for %s has neither min nor max in band" % metric)
    if (lo is not None and not _is_num(lo)) or (hi is not None and not _is_num(hi)):
        return ("agent", "program route for %s has non-numeric band bounds" % metric)
    if lo is not None and hi is not None and lo > hi:
        return ("agent", "program route for %s has inverted band [%s, %s]" % (metric, lo, hi))

    f = facts if isinstance(facts, Mapping) else {}
    readings = f.get("readings")
    if readings is None:
        return ("agent", "could not look: readings for %s are unreadable" % metric)
    if not isinstance(readings, list):
        return ("agent", "could not look: readings for %s are malformed" % metric)
    if len(readings) == 0:
        return ("agent", "readings for %s are empty (zero points recorded)" % metric)

    valid_dicts = [r for r in readings if isinstance(r, dict)]
    if not valid_dicts:
        return ("agent", "could not look: readings for %s contain no valid entries" % metric)
    ordered = sorted(valid_dicts, key=lambda r: r.get("t") if _is_num(r.get("t")) else -math.inf)
    last = ordered[-1]

    m_state = last.get("m")
    if m_state != "MEASURED":
        return ("agent", "last reading for %s is %r, not MEASURED" % (metric, m_state))
    v = last.get("v")
    if not _is_num(v):
        return ("agent", "could not look: last reading value %r for %s is not numeric" % (v, metric))
    t = last.get("t")
    if not _is_num(t):
        return ("agent", "could not look: last reading timestamp %r for %s is not numeric" % (t, metric))

    now = f.get("now") if _is_num(f.get("now")) else time.time()
    age_s = now - t
    max_age_s = route.get("max_age_s")
    if max_age_s is not None:
        if not _is_num(max_age_s) or max_age_s < 0:
            return ("agent", "route for %s has invalid max_age_s %r" % (metric, max_age_s))
        if age_s > max_age_s:
            return ("agent", "stale reading for %s: age %.0fs exceeds max_age_s %gs" % (metric, age_s, max_age_s))

    span = "[%s, %s]" % ("-inf" if lo is None else lo, "inf" if hi is None else hi)
    if lo is not None and v < lo:
        return ("agent", "reading %g for %s is out of band %s" % (v, metric, span))
    if hi is not None and v > hi:
        return ("agent", "reading %g for %s is out of band %s" % (v, metric, span))

    sr = route.get("slow_rise")
    if isinstance(sr, dict) and sr.get("days") is not None and sr.get("share") is not None:
        days = sr.get("days")
        share = sr.get("share")
        if _is_num(days) and _is_num(share) and days > 0 and share > 0:
            if lo is not None and hi is not None:
                width = float(hi) - float(lo)
            elif hi is not None and hi > 0:
                width = float(hi)
            elif lo is not None and lo != 0:
                width = abs(float(lo))
            else:
                width = 0.0
            if width > 0:
                cutoff = now - float(days) * 86400.0
                win = [
                    r for r in ordered
                    if r.get("m") == "MEASURED" and _is_num(r.get("v")) and _is_num(r.get("t")) and r["t"] >= cutoff
                ]
                if len(win) >= 2:
                    baseline = min(float(r["v"]) for r in win[:-1])
                    rise = float(v) - baseline
                    threshold = float(share) * width
                    if rise >= threshold:
                        return (
                            "agent",
                            "slow rise inside band for %s: rose %g over %gd (>= %g of band width %g)"
                            % (metric, rise, days, share, width),
                        )

    return ("program", "steady, fresh (age %.0fs), and inside band %s" % (max(0.0, age_s), span))


def gather(metric, readers, deadline_s=DEFAULT_DEADLINE_S):
    """Run each reader callable concurrently up to `deadline_s`; raising or hung readers yield None for their part."""
    if not isinstance(readers, Mapping):
        raise ValueError("readers must be a mapping of part name to callable")
    budget = float(deadline_s) if _is_num(deadline_s) and deadline_s > 0 else DEFAULT_DEADLINE_S
    out = {k: None for k in readers}
    lock = threading.Lock()
    threads = []

    def _run(part, fn):
        try:
            val = fn()
        except Exception:  # noqa: BLE001 - a raising reader yields None for its part
            val = None
        with lock:
            out[part] = val

    for part, fn in readers.items():
        if not callable(fn):
            out[part] = None
            continue
        th = threading.Thread(target=_run, args=(part, fn), daemon=True)
        th.start()
        threads.append(th)

    end = time.monotonic() + budget
    for th in threads:
        rem = end - time.monotonic()
        if rem > 0:
            th.join(rem)

    with lock:
        result = dict(out)
    if "now" not in result or not _is_num(result.get("now")):
        result["now"] = time.time()
    return result


def _read_ops_readings(metric, ops_dir):
    """Read series and latest status point for `metric` from `ops_dir`. Returns list or None when unreadable."""
    family = metric.split(".", 1)[0]
    series_path = os.path.join(ops_dir, "series", "%s.jsonl" % family)
    status_path = os.path.join(ops_dir, "status.json")
    points = []
    saw_source = False
    if os.path.isfile(series_path):
        try:
            with open(series_path, encoding="utf-8", errors="replace") as fh:
                for ln in fh:
                    ln = ln.strip()
                    if not ln:
                        continue
                    try:
                        row = json.loads(ln)
                    except ValueError:
                        continue
                    t = row.get("t")
                    pts = row.get("points") if isinstance(row.get("points"), dict) else row
                    pt = pts.get(metric) if isinstance(pts, dict) else None
                    if isinstance(pt, dict) and _is_num(t):
                        points.append({"t": t, "v": pt.get("v"), "m": pt.get("m", "UNMEASURED")})
            saw_source = True
        except OSError:
            pass
    if os.path.isfile(status_path):
        try:
            with open(status_path, encoding="utf-8", errors="replace") as fh:
                st = json.load(fh)
            saw_source = True
            t = st.get("t")
            pt = (st.get("points") or {}).get(metric)
            if isinstance(pt, dict) and _is_num(t):
                if not points or points[-1]["t"] < t:
                    points.append({"t": t, "v": pt.get("v"), "m": pt.get("m", "UNMEASURED")})
        except (OSError, ValueError):
            pass
    return points if saw_source else None


def _read_owner_of_cause(metric, routes_path=None):
    """Read the route's owner/reader from alarm_routes.json. -> str or None."""
    try:
        import incident as IN
        table = IN.load_table(routes_path)
        rt = IN.route_of(table, metric)
        if isinstance(rt, dict):
            return rt.get("reader") or rt.get("cause") or rt.get("route")
        return None
    except Exception:  # noqa: BLE001
        return None


def _read_last_acts(metric, ops_dir):
    """Read recent acks/lines touching `metric` from `told.jsonl`. -> list or None when unreadable."""
    told = os.path.join(ops_dir, "told.jsonl")
    if not os.path.isfile(told):
        return None
    acts = []
    matching_ids = set()
    try:
        with open(told, encoding="utf-8", errors="replace") as fh:
            rows = []
            for ln in fh:
                ln = ln.strip()
                if not ln:
                    continue
                try:
                    rows.append(json.loads(ln))
                except ValueError:
                    continue
    except OSError:
        return None
    for row in rows:
        iid = row.get("id")
        ms = row.get("metrics") or []
        if metric in ms or metric in (row.get("revisit_read") or {}):
            if iid:
                matching_ids.add(iid)
    for row in rows:
        if row.get("id") not in matching_ids:
            continue
        ev = row.get("ev")
        if ev == "acked" and row.get("plan"):
            acts.append({"ts": str(row.get("at") or row.get("t") or ""), "text": "acked: %s" % row["plan"]})
        elif ev == "line" and row.get("line"):
            acts.append({"ts": str(row.get("at") or row.get("t") or ""), "text": "line: %s" % row["line"]})
    return acts[-MAX_ACTS_SHOWN:]


def default_readers(metric, ops_dir=None, repo=REPO, routes_path=None):
    """Build standard readers for `metric` backed by code, ops_watch files, and alarm_routes.json."""
    od = ops_dir or os.environ.get("RM_OPS_WATCH_DIR", "/mnt/d/ClaudeWork/rimmandrake/ops_watch")
    return {
        "definition": lambda: read_definition(metric, repo=repo),
        "readings": lambda: _read_ops_readings(metric, od),
        "owner_of_cause": lambda: _read_owner_of_cause(metric, routes_path=routes_path),
        "last_acts": lambda: _read_last_acts(metric, od),
    }


def incident_metrics(aid, status, ops_dir=None):
    """`incident:<id>#<reopens>` -> the metrics to packet: the one that incident opened on (told.jsonl). A brief is
    built before the tick that opens an incident writes its row, so then: the bad readings whose route cause is the
    id's cause (incident.py groups by it). [] = neither names one."""
    import incident as IN
    iid = aid[len("incident:"):].split("#", 1)[0]
    rows = IN.read_rows(IN.told_path(ops_dir))
    inc = IN.fold(rows or [])[0].get(iid)
    if inc and inc.get("metric"):
        return [inc["metric"]]
    table = IN.load_table()
    real = {k: v for k, v in status["alarms"].items() if not str(k).startswith("incident:")}
    found = []
    for metric in sorted(IN.readings(table, dict(status, alarms=real), time.time())[0]):
        rt = IN.route_of(table, metric) or {"cause": "unrouted"}
        if (rt.get("cause") or metric) == iid.rsplit("-", 1)[0]:
            found.append(metric)
    return found


def alarm_packets(status, keys, ops_dir=None, repo=REPO, routes_path=None, deadline_s=DEFAULT_DEADLINE_S):
    """Build incident packet texts for alarm `keys` from `status`; never raises on missing/unreadable sources."""
    if not isinstance(status, dict) or not keys:
        return []
    alarms = status.get("alarms")
    if not isinstance(alarms, dict):
        return []
    key_to_metrics = {}
    for aid, row in alarms.items():
        if not isinstance(row, dict) or row.get("state") != "OPEN":
            continue
        item = row.get("item")
        base_key = item if item else ("alarm:" + str(aid))
        worse = row.get("worse_n")
        full_key = "%s#w%d" % (base_key, worse) if isinstance(worse, int) and worse > 0 else base_key
        metrics = [str(aid).split(":", 1)[1] if ":" in str(aid) else str(aid)]
        if str(aid).startswith("incident:"):      # an incident's key names its ring, not a metric
            try:
                metrics = incident_metrics(str(aid), status, ops_dir) or metrics
            except Exception:  # noqa: BLE001 - a packet failure never blocks an alarm launch
                pass
        key_to_metrics[base_key] = metrics
        key_to_metrics[full_key] = metrics
    out = []
    seen_metrics = set()
    for metric in [m for k in keys
                   for m in (key_to_metrics.get(k) or key_to_metrics.get(str(k).split("#", 1)[0]) or ())]:
        if not metric or metric in seen_metrics:
            continue
        seen_metrics.add(metric)
        try:
            facts = gather(
                metric,
                default_readers(metric, ops_dir=ops_dir, repo=repo, routes_path=routes_path),
                deadline_s=deadline_s,
            )
            if facts.get("readings") is None and isinstance(status.get("points"), dict):
                pt = status["points"].get(metric)
                if isinstance(pt, dict) and _is_num(status.get("t")):
                    facts["readings"] = [{"t": status["t"], "v": pt.get("v"), "m": pt.get("m", "UNMEASURED")}]
            out.append(packet(metric, facts)["text"])
        except Exception as exc:  # noqa: BLE001 - a packet failure never blocks an alarm launch
            out.append("INCIDENT PACKET: %s\nCOULD NOT LOOK: %s\nPlan:\nTrigger:" % (metric, exc))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Gather alarm facts, render a packet, or evaluate a program route.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("packet", "answer"):
        p = sub.add_parser(name)
        p.add_argument("metric")
        p.add_argument("--ops-dir", default=None)
        p.add_argument("--deadline", type=float, default=DEFAULT_DEADLINE_S)
    args = ap.parse_args(argv)
    facts = gather(args.metric, default_readers(args.metric, ops_dir=args.ops_dir), deadline_s=args.deadline)
    if args.cmd == "packet":
        res = packet(args.metric, facts)
        print(res["text"])
        return 0
    import incident as IN
    rt = IN.route_of(IN.load_table(), args.metric)
    who, why = answer(args.metric, facts, rt)
    print("%s: %s" % (who.upper(), why))
    return 0 if who == "program" else 1


if __name__ == "__main__":
    sys.exit(main())
