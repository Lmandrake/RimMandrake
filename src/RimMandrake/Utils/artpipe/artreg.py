#!/usr/bin/env python3
"""artreg.py — the SOLE writer of `registry.jsonl` in the artpipe state dir (`state_dir.py`).

Design: `design/RimMandrake/art_regen_registry_design.md` (owner-ruled
2026-09-11). Item: `infrastructure/state/items/closed/ART_REGEN_REGISTRY_1.md`.

This is the tracking layer ABOVE `ART_PIPELINE_DAEMON_1`'s queue
(`pending/active/done/failed/`, `throughput.jsonl`) — it changes nothing
about that daemon's contract. `registry.jsonl` is an append-only event log;
every view (`status`, `render`) is DERIVED from replaying it, never
hand-edited. Callers write through this module — either its CLI, or (for
`fill_queue.py`/`artpiped.py`, which call this in-process to avoid a
subprocess spawn per job in a hot loop) its `record_*()` functions directly.
Either path ends up appending through the same `_append()` under the same
lock, so "one CLI owns every write" holds regardless of call shape.

**Identity** (design §1, not this script's call to redesign):
- A **target** is the thing that must exist: `<asset_key>/<facing>`, or bare
  `<asset_key>` when the job has no facing. Targets are never parsed back
  out of a job_id by guesswork at read time — every event that only knows a
  job_id (`generated`, `validated`) resolves its target by looking up the
  most recent `queued` event recorded for that job_id in the registry
  itself, unless the caller already knows it and passes `--target`.
- A **job** is one generation attempt against a target; job ids stay
  exactly as the daemon already knows them.
- **Iterations are counted from `queued` events** — one more than however
  many `queued` events already exist for this target — never parsed from a
  job-id suffix like `_v2`/`_r3`.

**Registry events** (one JSON object per line, append-only): `registered`,
`queued`, `generated`, `validated`, `sheeted` and `withdrawn` — `{event, target, notes, by, ts}`. `withdrawn`
retires a target whose `queued` record is stale (no job file exists anywhere,
so nothing will ever resolve it). It is accepted ONLY while the target's
current state is `queued`; the target's derived state becomes the terminal
`withdrawn` (counted separately, never as queued), and a later `queued` event
for the same target re-opens it normally. CLI: `withdraw --target T --notes N`.

Owner verdicts, commits and deploys are NOT tracked here: the art ledger
(`src/RimMandrake/Utils/art/art.py`, `infrastructure/state/art/`) owns them.
The old `verdict`/`committed`/`deployed` event kinds were retired 2026-11-03
(ART_VERSION_WRANGLING_1): their writers went 2026-10-09 and the live registry
never held one of them (0 of 39,860 events), so replay skips them as unknown.
"""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import re
import sys
import threading
import time
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
import shared_append  # noqa: E402 - common put its folder on the path

REGISTRY_PATH = common.QUEUE_ROOT / "registry.jsonl"
REGISTRY_LOCK = common.QUEUE_ROOT / "registry.jsonl.lock"
ART_STATUS_JSON = common.QUEUE_ROOT / "art_status.json"
ART_STATUS_HTML = common.QUEUE_ROOT / "art_status.html"

WEEKLY_WINDOW_MINUTES = 10080  # the "secondary" codex meter window == 7 days

EVENT_TYPES = ("registered", "queued", "generated", "validated", "sheeted",
               "withdrawn")


class RegError(ValueError):
    pass


# --------------------------------------------------------------------------
# storage: append-only, one lock for every read-compute-append cycle
# --------------------------------------------------------------------------

@contextmanager
def _locked():
    REGISTRY_LOCK.parent.mkdir(parents=True, exist_ok=True)
    fh = open(REGISTRY_LOCK, "a+")
    try:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
        yield
    finally:
        fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
        fh.close()


_READ: dict[str, tuple] = {}      # path -> (bytes read, the last of them, lines read, their events)
_READ_LOCK = threading.Lock()


def read_events(path: Path = REGISTRY_PATH) -> list[dict]:
    """Every event in file order. The file only grows, so a process parses each
    line once: a later call reads what came after the last one (the whole file
    again when its earlier bytes changed). A torn line is skipped with one
    stderr warning for each process; it marks a lost record (`restore`)."""
    if not path.is_file():
        return []
    with _READ_LOCK:
        at, mark, n, events = _READ.get(str(path), (0, b"", 0, []))
        data = shared_append.read(path, at - len(mark))
        if not data.startswith(mark):
            at, mark, n, events, data = 0, b"", 0, [], shared_append.read(path)
        data = data[len(mark):]
        end = data.rfind(b"\n") + 1
        for line in data[:end].split(b"\n")[:-1]:
            n += 1
            whole, torn = shared_append.split_torn(line)
            events.extend(json.loads(x) for x in whole)
            if torn:
                print(f"artreg: WARNING {path}:{n}: a torn line of {len(line)} bytes is skipped: a record was "
                      f"lost here. `artreg.py restore` finds it again", file=sys.stderr)
        _READ[str(path)] = (at + end, (mark + data[:end])[-64:], n, events)
        # a last line with no line end: its writer may still be at work, so it is no torn line yet
        return events + [json.loads(x) for x in shared_append.split_torn(data[end:])[0]]


def _append(event: dict, path: Path = REGISTRY_PATH) -> dict:
    if event.get("event") not in EVENT_TYPES:
        raise RegError(f"unknown event type {event.get('event')!r}")
    event.setdefault("ts", time.time())
    event.setdefault("by", "unknown")
    common.append_jsonl(path, event)
    return event


def _now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


# --------------------------------------------------------------------------
# target <-> job resolution
# --------------------------------------------------------------------------

_VER_OR_RETRY_SUFFIX = re.compile(r"_(?:v|r)\d+$")


def derive_target(job_id: str, facing: str | None) -> str:
    """Backfill-only helper: reconstruct `<asset_key>/<facing>` from a bare
    job_id + its job file's own `facing` field (never guessed from the id
    alone when a `queued` event already names the real target)."""
    base = job_id
    if facing:
        suffix = f"_{facing}"
        if base.endswith(suffix):
            base = base[: -len(suffix)]
    # strip trailing _v<N> / _r<N> repeatedly — a job can carry both
    # ("..._v1_r2") and either order.
    while True:
        m = _VER_OR_RETRY_SUFFIX.search(base)
        if not m:
            break
        base = base[: m.start()]
    return f"{base}/{facing}" if facing else base


def resolve_target_for_job(job_id: str, events: list[dict] | None = None) -> str | None:
    """Most recent `queued` event's target for this job_id, or None."""
    events = events if events is not None else read_events()
    best = None
    for ev in events:
        if ev.get("event") == "queued" and ev.get("job_id") == job_id:
            if best is None or ev.get("ts", 0) >= best.get("ts", 0):
                best = ev
    return best.get("target") if best else None


def _require_target(target: str | None, job_id: str | None,
                     events: list[dict]) -> str:
    if target:
        return target
    if job_id:
        resolved = resolve_target_for_job(job_id, events)
        if resolved:
            return resolved
        raise RegError(f"no 'queued' event found for job_id={job_id!r} — "
                        f"pass --target explicitly")
    raise RegError("need --target or a --job-id that resolves to one")


# --------------------------------------------------------------------------
# record_*() — the actual write API; the CLI subcommands are thin wrappers
# --------------------------------------------------------------------------

def record_registered(target: str, source: str, by: str = "unknown",
                       ts: float | None = None) -> dict:
    ev = {"event": "registered", "target": target, "source": source, "by": by}
    if ts is not None:
        ev["ts"] = ts
    return _append(ev)


def record_queued(target: str, job_id: str, notes: str = "", by: str = "unknown",
                   ts: float | None = None) -> dict:
    with _locked():
        events = read_events()
        iteration = 1 + sum(1 for e in events
                             if e.get("event") == "queued" and e.get("target") == target)
        ev = {"event": "queued", "target": target, "job_id": job_id,
              "iteration": iteration, "notes": notes, "by": by}
        if ts is not None:
            ev["ts"] = ts
        return _append(ev)


def record_generated(job_id: str, target: str | None = None,
                      elapsed_s: float | None = None, by: str = "unknown",
                      ts: float | None = None) -> dict:
    with _locked():
        events = read_events()
        target = _require_target(target, job_id, events)
        ev = {"event": "generated", "target": target, "job_id": job_id,
              "elapsed_s": elapsed_s, "by": by}
        if ts is not None:
            ev["ts"] = ts
        return _append(ev)


def record_validated(job_id: str, verdict: str, target: str | None = None,
                      by: str = "unknown", ts: float | None = None) -> dict:
    if verdict not in ("pass", "fail"):
        raise RegError("verdict must be 'pass' or 'fail'")
    with _locked():
        events = read_events()
        target = _require_target(target, job_id, events)
        ev = {"event": "validated", "target": target, "job_id": job_id,
              "verdict": verdict, "by": by}
        if ts is not None:
            ev["ts"] = ts
        return _append(ev)


def record_sheeted(target: str, sheet: str, by: str = "unknown") -> dict:
    return _append({"event": "sheeted", "target": target, "sheet": sheet, "by": by})


def record_withdrawn(target: str, notes: str, by: str = "unknown",
                      path: Path | None = None) -> dict:
    """Retire a stale `queued` target. Refuses loudly unless the target's
    CURRENT derived state is `queued`."""
    path = path or REGISTRY_PATH
    with _locked():
        cur = compute_target_states(read_events(path)).get(target)
        state = cur["state"] if cur else "unregistered"
        if state != "queued":
            raise RegError(f"cannot withdraw {target!r}: state is {state!r}, not 'queued'")
        return _append({"event": "withdrawn", "target": target, "notes": notes,
                         "by": by}, path)


# --------------------------------------------------------------------------
# derived state — one pass over a target's own events, in ts order
# --------------------------------------------------------------------------

def compute_target_states(events: list[dict]) -> dict[str, dict]:
    """target -> {state, iteration, renders, job_ids, sources,
    last_ts, notes_history}. Pure function of the event list — this IS the
    view; nothing here is stored, everything is replayed."""
    by_target: dict[str, list[dict]] = {}
    for ev in events:
        t = ev.get("target")
        if t is None:
            continue
        by_target.setdefault(t, []).append(ev)

    out = {}
    for target, evs in by_target.items():
        evs = sorted(evs, key=lambda e: e.get("ts", 0))
        state = "unregistered"
        iteration = 0
        renders = 0
        job_ids: list[str] = []
        sources: list[str] = []
        last_ts = None
        last_notes = None
        for ev in evs:
            last_ts = ev.get("ts", last_ts)
            kind = ev["event"]
            if kind == "registered":
                state = "registered"
                if ev.get("source"):
                    sources.append(ev["source"])
            elif kind == "queued":
                state = "queued"
                iteration = ev.get("iteration", iteration + 1)
                if ev.get("job_id"):
                    job_ids.append(ev["job_id"])
            elif kind == "generated":
                state = "generated"
                renders += 1
            elif kind == "validated":
                # a daemon-internal fail just means "still needs another
                # attempt" — the next `queued` event (a fresh job_id, the
                # daemon's own unchanged internal retry) supersedes this;
                # it is never an owner rejection (those live in the art ledger).
                state = "awaiting_verdict" if ev.get("verdict") == "pass" else "generated"
            elif kind == "sheeted":
                state = "awaiting_verdict"
            elif kind == "withdrawn":
                state = "withdrawn"
                last_notes = ev.get("notes") or last_notes
        out[target] = {
            "state": state, "iteration": iteration, "renders": renders,
            "job_ids": job_ids, "sources": sources, "last_ts": last_ts,
            "last_notes": last_notes,
        }
    return out


# --------------------------------------------------------------------------
# spend — join onto throughput.jsonl by job_id (§2)
# --------------------------------------------------------------------------

def load_throughput(path: Path = common.DEFAULT_THROUGHPUT_LOG) -> dict[str, list[dict]]:
    """job_id -> list of completion rows (never the pre-flight `record:
    intent` marker rows, which carry no status/cost and would silently
    zero out a real job's join if included)."""
    if not path.is_file():
        return {}
    by_id: dict[str, list[dict]] = {}
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if "status" not in row or "record" in row:
            continue
        jid = row.get("id")
        if jid:
            by_id.setdefault(jid, []).append(row)
    return by_id


def job_spend(row: dict) -> tuple[float, float, bool]:
    """(codex_window_pct, real_usd, fully_measured).

    🔴 Owner, 2026-09-11: "Don't estimate dollar amounts for Codex... it
    doesn't make sense." Codex rides the ChatGPT subscription — its honest
    unit is PERCENT OF THE WEEKLY WINDOW (the meter's own
    secondary_used_percent delta), never a synthesized dollar figure.
    Real dollars exist only where the provider reports them (`cost_usd`,
    i.e. gemini history — that channel is OFF as of the same ruling).
    `fully_measured` is False when a codex row has no usable meter pair."""
    pct = 0.0
    measured = True
    mb, ma = row.get("meter_before"), row.get("meter_after")
    if row.get("channel") == "codex":
        pb = mb.get("secondary_used_percent") if isinstance(mb, dict) else None
        pa = ma.get("secondary_used_percent") if isinstance(ma, dict) else None
        if pb is not None and pa is not None:
            pct = max(0.0, pa - pb)  # clamp a window-reset wraparound to 0, not negative
        else:
            measured = False
    usd = float(row.get("cost_usd") or 0.0)
    return pct, usd, measured


def target_spend(job_ids: list[str], throughput: dict[str, list[dict]]) -> dict:
    pct_total, usd_total = 0.0, 0.0
    any_row = False
    fully_measured = True
    for jid in job_ids:
        for row in throughput.get(jid, []):
            any_row = True
            pct, usd, m = job_spend(row)
            pct_total += pct
            usd_total += usd
            fully_measured = fully_measured and m
    status = "MEASURED" if any_row else "UNMEASURED"
    note = None if fully_measured or not any_row else \
        "partial: one or more codex rows had no usable meter pair"
    return {"codexPctWindow": round(pct_total, 2), "usd": round(usd_total, 4),
            "status": status, "note": note}


# --------------------------------------------------------------------------
# backfill (§5) — seed from throughput.jsonl + done/failed manifests
# --------------------------------------------------------------------------

def _parse_iso_ts(s: str | None) -> float | None:
    """Job files stamp `created` as `%Y-%m-%dT%H:%M:%SZ` (UTC) — parsed with
    calendar.timegm, never time.mktime, so this doesn't silently shift by the
    host's local timezone offset."""
    if not s:
        return None
    try:
        import calendar
        return float(calendar.timegm(time.strptime(s, "%Y-%m-%dT%H:%M:%SZ")))
    except (ValueError, OverflowError):
        return None


def backfill(done_dir: Path = common.DEFAULT_DONE, failed_dir: Path = common.DEFAULT_FAILED,
             by: str = "backfill", dry_run: bool = False) -> dict:
    """Seeds registered+queued+generated+validated for every job manifest
    already sitting in done/ or failed/, tagged `source: backfill`. Honest
    about what it can and cannot know: a manifest only proves the DAEMON's
    own verdict (did it produce a validator-clean image), never an owner
    accept/reject (the art ledger's business, not this registry's).
    Counts returned are MEASURED (this function counted the files
    itself, on this call, against the real directories passed in)."""
    manifests = []
    for d in (done_dir, failed_dir):
        if not d.is_dir():
            continue
        for p in sorted(d.glob("*.manifest.json")):
            job_path = d / (p.name[: -len(".manifest.json")] + ".json")
            if not job_path.is_file():
                continue
            manifests.append((job_path, p))

    existing = read_events()
    already_registered = {e["target"] for e in existing if e.get("event") == "registered"}
    already_queued_jobs = {e.get("job_id") for e in existing if e.get("event") == "queued"}

    targets_added, queued_added, generated_added, validated_added = 0, 0, 0, 0
    errors = []

    # Oldest first, by the job file's own `created` field where present, so
    # iteration numbers come out in a sane order.
    def _created_key(item):
        job_path, _m = item
        try:
            job = json.loads(job_path.read_text())
            return job.get("created") or ""
        except (OSError, ValueError):
            return ""

    for job_path, manifest_path in sorted(manifests, key=_created_key):
        try:
            job = json.loads(job_path.read_text())
            manifest = json.loads(manifest_path.read_text())
        except (OSError, ValueError) as exc:
            errors.append(f"{job_path}: {exc}")
            continue

        job_id = job.get("id", job_path.stem)
        if job_id in already_queued_jobs:
            continue  # already seeded (or genuinely live-registered) — never duplicate
        facing = job.get("facing")
        target = derive_target(job_id, facing)

        # already_registered/already_queued_jobs are updated identically in
        # both branches — dry-run must simulate the SAME dedup the real run
        # would apply (two manifests sharing a target, e.g. retries), or its
        # preview counts lie about what --apply will actually do.
        new_target = target not in already_registered
        already_registered.add(target)
        already_queued_jobs.add(job_id)
        if new_target:
            targets_added += 1
        queued_added += 1

        if dry_run:
            continue

        # Real historical time, not "now" — the job file's own `created`
        # stamp — so the scope chart built over
        # backfilled history isn't flattened onto the single moment this
        # command happened to run. Falls back to "now" only when a job file
        # predates the `created` field or is unparseable; generated/validated
        # get a monotonically later synthetic tick so they never precede
        # their own queued event.
        hist_ts = _parse_iso_ts(job.get("created")) or time.time()

        if new_target:
            record_registered(target, source="backfill", by=by, ts=hist_ts)
        record_queued(target, job_id, notes="", by=by, ts=hist_ts)

        elapsed_s = manifest.get("elapsed_s")
        record_generated(job_id, target=target, elapsed_s=elapsed_s, by=by,
                          ts=hist_ts + 1)
        generated_added += 1

        verdict = "pass" if manifest.get("status") == "ok" else "fail"
        record_validated(job_id, verdict, target=target, by=by,
                          ts=hist_ts + 1 + (elapsed_s or 1))
        validated_added += 1

    if dry_run:
        # apply always pairs exactly one generated+validated event with every
        # queued event — trivially knowable without writing anything.
        generated_added = validated_added = queued_added

    return {
        "manifests_scanned": {"value": len(manifests), "status": "MEASURED"},
        "targets_registered": {"value": targets_added, "status": "MEASURED"},
        "queued_events": {"value": queued_added, "status": "MEASURED"},
        "generated_events": {"value": generated_added, "status": "MEASURED"},
        "validated_events": {"value": validated_added, "status": "MEASURED"},
        "errors": errors,
        "dry_run": dry_run,
    }


# --------------------------------------------------------------------------
# restore — the events that the queue's own files show and the registry lost
# --------------------------------------------------------------------------

RESTORE_AGE_S = 600     # danger: a picture that finishes now has its throughput row some seconds before its events
SAME_END_S = 60         # one attempt's row and its `generated` event stand under 1 s apart; two attempts, minutes


def missing_events(root: Path | None = None, now: float | None = None) -> list[dict]:
    """The events that must have been written and are not there, oldest first:
    - fill_queue writes `registered` and then `queued` for each job, so one without the other shows the lost one;
    - each finished attempt of a queued job has a throughput row (or at least a manifest), and so a `generated` and a
      `validated` event.
    A job with no event at all is not named: it was filed by hand or before the registry, and nothing proves a loss."""
    root, now = root or common.QUEUE_ROOT, now or time.time()
    events = read_events(root / "registry.jsonl")
    by_target: dict[str, list[dict]] = {}
    queued: dict[str, dict] = {}
    ends: dict[tuple, list[float]] = {}
    for e in sorted(events, key=lambda e: e.get("ts", 0)):
        if e["event"] == "queued" and e.get("by") != "backfill":     # a backfilled job's times were made up from its file
            queued.setdefault(e.get("job_id"), e)
        if e["event"] in ("registered", "queued") and e.get("by") in ("fill_queue", "restore"):
            by_target.setdefault(e["target"], []).append(e)
        elif e["event"] in ("generated", "validated"):
            ends.setdefault((e["event"], e.get("job_id")), []).append(e["ts"])

    def job(job_id: str) -> dict:
        for d in ("pending", "active", "done", "failed"):
            try:
                return json.loads((root / d / f"{job_id}.json").read_text())
            except (OSError, ValueError):
                pass
        return {}

    unnamed: dict[str, list[tuple]] = {}        # target -> the jobs that no `queued` event names
    for d in ("pending", "active", "done", "failed"):
        for p in (root / d).glob("*.json") if (root / d).is_dir() else ():
            if p.name.endswith(".manifest.json") or p.name.startswith(".") or p.stem in queued:
                continue
            j = job(p.stem)
            unnamed.setdefault(derive_target(p.stem, j.get("facing")), []).append((_parse_iso_ts(j.get("created")) or 0, p.stem))

    out = []
    for target, evs in by_target.items():
        for i, e in enumerate(evs):
            if e["event"] == "queued" and (i == 0 or evs[i - 1]["event"] == "queued"):
                source = job(e["job_id"]).get("rimflow_item_id")
                if source:
                    out.append({"event": "registered", "target": target, "source": source, "ts": e["ts"] - 0.001})
            elif e["event"] == "registered" and (i + 1 == len(evs) or evs[i + 1]["event"] == "registered"):
                near = [x for x in unnamed.get(target, []) if abs(x[0] - e["ts"]) <= SAME_END_S]
                if len(near) == 1:
                    q = {"event": "queued", "target": target, "job_id": near[0][1], "ts": e["ts"] + 0.001}
                    queued[near[0][1]] = q
                    out.append(q)

    rows = load_throughput(root / "throughput.jsonl")
    for job_id, q in queued.items():
        done = [(r["ts"], r.get("elapsed_s"), r.get("status")) for r in rows.get(job_id, []) if r["ts"] >= q["ts"]]
        if not rows.get(job_id) and ("generated", job_id) not in ends:
            for d in ("done", "failed"):
                p = root / d / f"{job_id}.manifest.json"
                if p.is_file():
                    m = json.loads(p.read_text())
                    done.append((p.stat().st_mtime, m.get("elapsed_s"), m.get("status")))
        for ts, elapsed_s, status in done:
            if ts > now - RESTORE_AGE_S:
                continue
            for kind in ("generated", "validated"):
                if not any(abs(t - ts) <= SAME_END_S for t in ends.get((kind, job_id), [])):
                    out.append({"event": kind, "target": q["target"], "job_id": job_id, "ts": ts + (kind == "validated") * 0.001,
                                **({"elapsed_s": elapsed_s} if kind == "generated"
                                   else {"verdict": "pass" if status == "ok" else "fail"})})
    return sorted(out, key=lambda e: e["ts"])


def restore() -> list[dict]:
    """Write each of missing_events() with its own time."""
    out = []
    for e in missing_events():
        e = dict(e, by="restore")
        kind = e.pop("event")
        if kind == "registered":
            out.append(record_registered(**e))
        elif kind == "queued":
            out.append(record_queued(notes="restored: the first record was lost", **e))
        else:
            out.append((record_generated if kind == "generated" else record_validated)(**e))
    return out


# --------------------------------------------------------------------------
# fingerprint — content-based, per this repo's currency doctrine
# --------------------------------------------------------------------------

def _display_path(path: Path) -> str:
    # registry.jsonl lives in the state dir (outside the repo) since 2026-10-02.
    for root in (common.REPO_ROOT, common.QUEUE_ROOT):
        try:
            return str(path.resolve().relative_to(root.resolve()))
        except ValueError:
            continue
    return str(path)


def fingerprint_file(path: Path) -> dict:
    if not path.is_file():
        return {"path": str(path), "exists": False}
    data = path.read_bytes()
    return {
        "path": _display_path(path),
        "exists": True,
        "sha256_12": hashlib.sha256(data).hexdigest()[:12],
        "bytes": len(data),
        "lines": data.count(b"\n"),
    }


# --------------------------------------------------------------------------
# status / render
# --------------------------------------------------------------------------

STATE_ORDER = ("registered", "queued", "generated", "awaiting_verdict", "withdrawn",
               "unregistered")


def build_status(target_filter: str | None = None) -> dict:
    events = read_events()
    states = compute_target_states(events)
    if target_filter:
        states = {t: v for t, v in states.items() if t == target_filter}
    throughput = load_throughput()

    counts = {s: 0 for s in STATE_ORDER}
    for v in states.values():
        counts[v["state"]] = counts.get(v["state"], 0) + 1

    # histogram of COMPLETED renders per lane — a queued-only lane counts 0
    # and stays out (owner, 2026-09-11: "a queued item should show 0 iterations")
    hist: dict[int, int] = {}
    for v in states.values():
        if v["renders"]:
            hist[v["renders"]] = hist.get(v["renders"], 0) + 1

    per_target = {}
    total_usd, total_pct, total_measured_any = 0.0, 0.0, False
    for t, v in states.items():
        spend = target_spend(v["job_ids"], throughput)
        per_target[t] = {**v, "spend": spend}
        if spend["status"] == "MEASURED":
            total_usd += spend["usd"]
            total_pct += spend["codexPctWindow"]
            total_measured_any = True

    # the weekly window is the LAST 7 DAYS of codex meter deltas — never a
    # dollar estimate (owner rulings 2026-09-11: true window; no codex dollars)
    cutoff = time.time() - 7 * 86400
    week_pct, week_usd = 0.0, 0.0
    for rows in throughput.values():
        for row in rows:
            if row.get("ts", 0) >= cutoff:
                pct, usd, _ = job_spend(row)
                week_pct += pct
                week_usd += usd

    return {
        "generatedAt": _now_iso(),
        "sourceFingerprint": fingerprint_file(REGISTRY_PATH),
        "throughputFingerprint": fingerprint_file(common.DEFAULT_THROUGHPUT_LOG),
        "tornLines": {p.name: shared_append.torn_since(p)[0] if p.is_file() else 0
                      for p in (REGISTRY_PATH, common.DEFAULT_THROUGHPUT_LOG)},
        "targetCount": len(states),
        "stateCounts": counts,
        "iterationsHistogram": hist,
        "spend": {
            "codexPctAllTime": round(total_pct, 2),
            "pctWeeklyWindow": round(week_pct, 2),
            "geminiUsdTotal": round(total_usd, 4),
            "geminiUsdWeek": round(week_usd, 4),
            "status": "MEASURED" if total_measured_any else "UNMEASURED",
        },
        "perTarget": per_target,
    }


def print_status(st: dict, verbose: bool = False) -> None:
    print(f"=== ART REGISTRY STATUS ({st['generatedAt']}) ===")
    print(f"targets: {st['targetCount']}")
    print("torn lines (each marks a lost record): " + ", ".join(f"{k}={v}" for k, v in st["tornLines"].items()))
    print("by state: " + " ".join(f"{k}={v}" for k, v in st["stateCounts"].items() if v))
    if st["iterationsHistogram"]:
        hist = ", ".join(f"{k}:{v}" for k, v in sorted(st["iterationsHistogram"].items()))
        print(f"iterations histogram: {hist}")
    sp = st["spend"]
    note = "" if sp["status"] == "MEASURED" else " (UNMEASURED)"
    print(f"codex window: {sp['pctWeeklyWindow']}% (7d){note}, "
          f"{sp['codexPctAllTime']}% all-time; "
          f"gemini history ${sp['geminiUsdTotal']:.2f}")
    if verbose:
        print("per-target:")
        for t, v in sorted(st["perTarget"].items()):
            print(f"  {t:40s} state={v['state']:18s} iter={v['iteration']} "
                  f"renders={v['renders']} spend=${v['spend']['usd']:.4f}"
                  f"[{v['spend']['status']}]")


# --------------------------------------------------------------------------
# render — scope + histogram + spend, HTML + JSON
# --------------------------------------------------------------------------

def _svg_burnup(events: list[dict], width=760, height=280) -> str:
    reg_events = sorted([e for e in events if e.get("event") == "registered"],
                         key=lambda e: e.get("ts", 0))
    if not reg_events:
        return "<p>no registered events yet — nothing to chart</p>"

    all_ts = [e.get("ts", 0) for e in reg_events]
    t0, t1 = min(all_ts), max(all_ts)
    span = max(t1 - t0, 1.0)

    def x_of(ts):
        return 50 + (ts - t0) / span * (width - 90)

    scope_pts, seen_targets = [], set()
    cum = 0
    for e in reg_events:
        # a target re-registered still only counts once
        # toward SCOPE — it was already part of the scope, just reopened.
        if e["target"] not in seen_targets:
            seen_targets.add(e["target"])
            cum += 1
        scope_pts.append((e.get("ts", 0), cum, e.get("source", "")))

    max_y = max([p[1] for p in scope_pts] + [1])

    def y_of(v):
        return height - 40 - (v / max_y) * (height - 70)

    def path_of(pts):
        if not pts:
            return ""
        d = f"M {x_of(t0):.1f} {y_of(0):.1f}"
        prev_v = 0
        for ts, v, *_ in pts:
            d += f" L {x_of(ts):.1f} {y_of(prev_v):.1f} L {x_of(ts):.1f} {y_of(v):.1f}"
            prev_v = v
        d += f" L {x_of(t1):.1f} {y_of(prev_v):.1f}"
        return d

    labels = []
    for ts, v, source in scope_pts:
        if source:
            labels.append(
                f'<text x="{x_of(ts):.1f}" y="{y_of(v) - 6:.1f}" font-size="9" '
                f'fill="#d8c3a5" text-anchor="middle">{_esc(source)[:22]}</text>')

    svg = [f'<svg viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg" '
           f'style="background:#241a12;border-radius:8px">']
    svg.append(f'<line x1="50" y1="{height-40}" x2="{width-40}" y2="{height-40}" '
               f'stroke="#7a624a"/>')
    svg.append(f'<line x1="50" y1="20" x2="50" y2="{height-40}" stroke="#7a624a"/>')
    svg.append(f'<text x="10" y="20" font-size="10" fill="#d8c3a5">{max_y}</text>')
    svg.append(f'<text x="10" y="{height-40}" font-size="10" fill="#d8c3a5">0</text>')
    svg.append(f'<path d="{path_of(scope_pts)}" fill="none" stroke="#e8a33d" stroke-width="2"/>')
    svg.extend(labels)
    svg.append(f'<text x="{width-190}" y="20" font-size="11" fill="#e8a33d">'
               f'─ scope (registered)</text>')
    svg.append("</svg>")
    return "\n".join(svg)


def _svg_hist(hist: dict[int, int], width=380, height=200) -> str:
    if not hist:
        return "<p>no iterations recorded yet</p>"
    items = sorted(hist.items())
    max_v = max(v for _, v in items)
    bar_w = (width - 60) / max(len(items), 1)
    svg = [f'<svg viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg" '
           f'style="background:#241a12;border-radius:8px">']
    for i, (k, v) in enumerate(items):
        h = (v / max_v) * (height - 50)
        x = 40 + i * bar_w
        y = height - 30 - h
        svg.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w*0.7:.1f}" height="{h:.1f}" '
                   f'fill="#e8a33d"/>')
        svg.append(f'<text x="{x + bar_w*0.35:.1f}" y="{height-14}" font-size="10" '
                   f'fill="#d8c3a5" text-anchor="middle">{k}</text>')
        svg.append(f'<text x="{x + bar_w*0.35:.1f}" y="{y-4:.1f}" font-size="10" '
                   f'fill="#d8c3a5" text-anchor="middle">{v}</text>')
    svg.append("</svg>")
    return "\n".join(svg)


def _esc(s: str) -> str:
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


def render(out_html: Path = ART_STATUS_HTML, out_json: Path = ART_STATUS_JSON) -> dict:
    events = read_events()
    st = build_status()
    payload = st

    common.atomic_write_json(out_json, payload)

    html = f"""<!doctype html>
<html><head><meta charset="utf-8"><title>Art Regen Registry Status</title>
<style>
body{{background:#1b130d;color:#e8dcc8;font-family:system-ui,sans-serif;padding:24px;
      max-width:900px;margin:auto}}
h1,h2{{color:#e8a33d}}
table{{border-collapse:collapse;width:100%;margin:8px 0}}
td,th{{border:1px solid #4a3a2a;padding:4px 8px;text-align:left;font-size:13px}}
.fresh{{color:#9a8770;font-size:12px}}
.row{{display:flex;gap:24px;flex-wrap:wrap}}
</style></head><body>
<h1>Art Regen Registry</h1>
<p class="fresh">generatedAt {st['generatedAt']} — source registry {st['sourceFingerprint'].get('sha256_12','?')}
 ({st['sourceFingerprint'].get('lines','?')} lines) — throughput
 {st['throughputFingerprint'].get('sha256_12','?')} ({st['throughputFingerprint'].get('lines','?')} lines)</p>

<h2>Scope (registered targets)</h2>
{_svg_burnup(events)}

<h2>State counts</h2>
<table><tr>{"".join(f"<th>{k}</th>" for k, v in st['stateCounts'].items() if v)}</tr>
<tr>{"".join(f"<td>{v}</td>" for k, v in st['stateCounts'].items() if v)}</tr></table>

<div class="row">
<div><h2>Iterations histogram</h2>{_svg_hist(st['iterationsHistogram'])}</div>
<div><h2>Spend</h2>
<p>codex window: {st['spend']['pctWeeklyWindow']}% (7d) [{st['spend']['status']}],
 {st['spend']['codexPctAllTime']}% all-time; gemini history ${st['spend']['geminiUsdTotal']:.2f}</p>
</div>
</div>

</body></html>"""
    out_html.write_text(html)
    return {"html": str(out_html), "json": str(out_json), "payload": payload}


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def _add_common(ap):
    ap.add_argument("--by", default="unknown", help="seat/script identity recording this event")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("register"); _add_common(p)
    p.add_argument("--target", required=True)
    p.add_argument("--source", required=True)

    p = sub.add_parser("queued"); _add_common(p)
    p.add_argument("--target", required=True)
    p.add_argument("--job-id", required=True)
    p.add_argument("--notes", default="")

    p = sub.add_parser("generated"); _add_common(p)
    p.add_argument("--job-id", required=True)
    p.add_argument("--target")
    p.add_argument("--elapsed-s", type=float)

    p = sub.add_parser("validated"); _add_common(p)
    p.add_argument("--job-id", required=True)
    p.add_argument("--target")
    p.add_argument("--verdict", required=True, choices=("pass", "fail"))

    p = sub.add_parser("sheeted"); _add_common(p)
    p.add_argument("--target", required=True)
    p.add_argument("--sheet", required=True)

    p = sub.add_parser("withdraw"); _add_common(p)
    p.add_argument("--target", required=True)
    p.add_argument("--notes", required=True)

    p = sub.add_parser("backfill")
    p.add_argument("--done-dir", type=Path, default=common.DEFAULT_DONE)
    p.add_argument("--failed-dir", type=Path, default=common.DEFAULT_FAILED)
    p.add_argument("--by", default="backfill")
    p.add_argument("--dry-run", action="store_true")

    p = sub.add_parser("restore", help="write again the events that were lost (without --apply: count them)")
    p.add_argument("--apply", action="store_true")

    p = sub.add_parser("render")
    p.add_argument("--out-html", type=Path, default=ART_STATUS_HTML)
    p.add_argument("--out-json", type=Path, default=ART_STATUS_JSON)

    p = sub.add_parser("status")
    p.add_argument("--target")
    p.add_argument("--json", action="store_true")
    p.add_argument("-v", "--verbose", action="store_true")

    args = ap.parse_args(argv)

    if args.cmd in ("status", "render", "backfill", "restore"):
        # An absent state dir (a Mac, a wrong $ARTPIPE_STATE_DIR) must not read as an empty
        # registry: status would print "targets: 0" and backfill "manifests_scanned 0 MEASURED".
        common.state_dir.require(common.QUEUE_ROOT)

    try:
        if args.cmd == "register":
            ev = record_registered(args.target, args.source, by=args.by)
            print(json.dumps(ev))
        elif args.cmd == "queued":
            ev = record_queued(args.target, args.job_id, notes=args.notes, by=args.by)
            print(json.dumps(ev))
        elif args.cmd == "generated":
            ev = record_generated(args.job_id, target=args.target,
                                   elapsed_s=args.elapsed_s, by=args.by)
            print(json.dumps(ev))
        elif args.cmd == "validated":
            ev = record_validated(args.job_id, args.verdict, target=args.target, by=args.by)
            print(json.dumps(ev))
        elif args.cmd == "sheeted":
            ev = record_sheeted(args.target, args.sheet, by=args.by)
            print(json.dumps(ev))
        elif args.cmd == "withdraw":
            ev = record_withdrawn(args.target, args.notes, by=args.by)
            print(json.dumps(ev))
        elif args.cmd == "backfill":
            result = backfill(args.done_dir, args.failed_dir, by=args.by, dry_run=args.dry_run)
            print(json.dumps(result, indent=2))
            if result["errors"]:
                return 1
        elif args.cmd == "restore":
            evs = restore() if args.apply else missing_events()
            for ev in evs:
                print(json.dumps(ev, sort_keys=True))
            kinds = ", ".join(f"{k} {sum(e['event'] == k for e in evs)}" for k in EVENT_TYPES
                              if any(e["event"] == k for e in evs))
            print(f"{len(evs)} lost event(s) {'written again' if args.apply else 'found, none written'}"
                  + (f": {kinds}" if kinds else ""))
        elif args.cmd == "render":
            result = render(args.out_html, args.out_json)
            print(f"wrote {result['html']}")
            print(f"wrote {result['json']}")
        elif args.cmd == "status":
            st = build_status(args.target)
            if args.json:
                print(json.dumps(st, indent=2))
            else:
                print_status(st, verbose=args.verbose)
    except RegError as exc:
        print(f"artreg: ERROR {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
