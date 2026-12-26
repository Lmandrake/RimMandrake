#!/usr/bin/env python3
"""Offline selftest for artreg.py core promises (isolated via ARTPIPE_STATE_DIR).

Proves:
  1. derive_target strips trailing facing and repeated _vN/_rN suffixes in any order.
  2. record_queued counts iterations strictly from prior `queued` events, never from job_id suffixes.
  3. record_generated / record_validated resolve target from the latest `queued` event and refuse unknown job_ids or bad verdicts.
  4. compute_target_states replays the full lifecycle and keeps queued-only (0-render) targets out of iterationsHistogram.
  5. load_throughput drops pre-flight `record: intent` rows; job_spend computes codex weekly-% deltas, clamps wraparound
     to 0, flags missing meters; target_spend distinguishes MEASURED vs UNMEASURED.
  6. backfill dry_run matches real apply counts (including multi-attempt target dedup) and a second apply is idempotent.
  7. read_events skips a torn JSON line with one stderr warning for each process while keeping surrounding events; it parses
     each line once, reads a file again that was written new, and keeps the record after a run of zero bytes. The status counts torn lines.
  8. restore writes again each event that the queue's own files prove, once, and names no job that was filed by hand or backfilled.
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
_TD = tempfile.TemporaryDirectory(prefix="selftest_artreg_")
os.environ["ARTPIPE_STATE_DIR"] = _TD.name
sys.path.insert(0, str(HERE))
import artreg  # noqa: E402
import common  # noqa: E402

FAILS: list[str] = []
PASSED = 0


def ok(name: str, cond: bool, detail: str = "") -> None:
    global PASSED
    if cond:
        PASSED += 1
        print(f"PASS  {name}")
    else:
        FAILS.append(name)
        print(f"FAIL  {name}" + (f" -- {detail}" if detail else ""))


def _reset_registry() -> None:
    for p in (artreg.REGISTRY_PATH, artreg.REGISTRY_LOCK, common.DEFAULT_THROUGHPUT_LOG):
        if p.exists():
            p.unlink()


def test_derive_target() -> None:
    ok("derive_target strips facing and _vN/_rN",
       artreg.derive_target("vaewaste_megatardi_v1_r2_east", "east") == "vaewaste_megatardi/east")
    ok("derive_target strips _rN_vN order without facing",
       artreg.derive_target("crate_r3_v2", None) == "crate")
    ok("derive_target keeps name when suffix absent",
       artreg.derive_target("plain_rock", "south") == "plain_rock/south")


def test_write_api_and_lifecycle() -> None:
    _reset_registry()
    artreg.record_registered("beast/east", source="wave1", by="test", ts=100.0)
    q1 = artreg.record_queued("beast/east", "beast_v9_east", by="test", ts=101.0)
    ok("record_queued counts from queued events, not _v9 suffix (iter 1)", q1["iteration"] == 1, str(q1))

    # Queued-only target must not appear in iterationsHistogram (0 renders)
    st0 = artreg.build_status()
    ok("queued-only target has 0 renders and stays out of iterationsHistogram",
       st0["perTarget"]["beast/east"]["renders"] == 0 and st0["iterationsHistogram"] == {},
       str(st0["iterationsHistogram"]))

    # Unknown job_id without --target must raise RegError
    for fn, args in ((artreg.record_generated, ("no_such_job",)),
                     (artreg.record_validated, ("no_such_job", "pass"))):
        try:
            fn(*args)
            raised = False
        except artreg.RegError:
            raised = True
        ok(f"{fn.__name__} refuses unknown job_id without target", raised)

    # Invalid verdict must raise RegError
    try:
        artreg.record_validated("beast_v9_east", "maybe")
        bad_v_raised = False
    except artreg.RegError:
        bad_v_raised = True
    ok("record_validated refuses invalid verdict", bad_v_raised)

    # Target resolved from queued event + fail verdict returns to generated
    g1 = artreg.record_generated("beast_v9_east", elapsed_s=12.5, by="test", ts=102.0)
    ok("record_generated resolves target from queued event", g1["target"] == "beast/east", str(g1))
    v1 = artreg.record_validated("beast_v9_east", "fail", by="test", ts=103.0)
    ok("record_validated resolves target from queued event", v1["target"] == "beast/east", str(v1))
    s1 = artreg.compute_target_states(artreg.read_events())["beast/east"]
    ok("validated fail leaves state as generated with renders=1",
       s1["state"] == "generated" and s1["renders"] == 1 and s1["iteration"] == 1, str(s1))

    # Second attempt increments iteration to 2 even with _v1 suffix
    q2 = artreg.record_queued("beast/east", "beast_v1_east", by="test", ts=104.0)
    ok("second record_queued increments iteration to 2", q2["iteration"] == 2, str(q2))
    artreg.record_generated("beast_v1_east", elapsed_s=8.0, by="test", ts=105.0)
    artreg.record_validated("beast_v1_east", "pass", by="test", ts=106.0)
    s2 = artreg.compute_target_states(artreg.read_events())["beast/east"]
    ok("validated pass moves state to awaiting_verdict with renders=2",
       s2["state"] == "awaiting_verdict" and s2["renders"] == 2 and s2["iteration"] == 2, str(s2))

    # resolve_target_for_job picks the most recent queued event
    artreg.record_queued("beast/north", "reused_id", by="test", ts=200.0)
    artreg.record_queued("beast/south", "reused_id", by="test", ts=205.0)
    ok("resolve_target_for_job returns most recent queued target",
       artreg.resolve_target_for_job("reused_id") == "beast/south")


def test_spend_and_throughput() -> None:
    _reset_registry()
    tp = common.DEFAULT_THROUGHPUT_LOG
    rows = [
        {"ts": 1000.0, "id": "j1", "channel": "gemini", "record": "intent"},
        {"ts": 1001.0, "id": "j1", "channel": "codex", "status": "ok",
         "meter_before": {"secondary_used_percent": 10.0},
         "meter_after": {"secondary_used_percent": 12.5}, "cost_usd": 0.0},
        {"ts": 1002.0, "id": "j_wrap", "channel": "codex", "status": "ok",
         "meter_before": {"secondary_used_percent": 98.0},
         "meter_after": {"secondary_used_percent": 1.0}, "cost_usd": 0.0},
        {"ts": 1003.0, "id": "j_nometer", "channel": "codex", "status": "ok",
         "meter_before": None, "meter_after": None, "cost_usd": 0.0},
        {"ts": 1004.0, "id": "j_gem", "channel": "gemini", "status": "ok", "cost_usd": 0.08},
    ]
    tp.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    loaded = artreg.load_throughput(tp)
    ok("load_throughput excludes pre-flight record:intent rows",
       len(loaded.get("j1", [])) == 1 and "record" not in loaded["j1"][0], str(loaded.get("j1")))

    pct, usd, meas = artreg.job_spend(loaded["j1"][0])
    ok("job_spend computes codex weekly-% delta", pct == 2.5 and usd == 0.0 and meas is True, str((pct, usd, meas)))

    pct_w, _, meas_w = artreg.job_spend(loaded["j_wrap"][0])
    ok("job_spend clamps window-reset wraparound to 0.0", pct_w == 0.0 and meas_w is True, str((pct_w, meas_w)))

    pct_m, _, meas_m = artreg.job_spend(loaded["j_nometer"][0])
    ok("job_spend marks missing codex meter as unmeasured", pct_m == 0.0 and meas_m is False, str((pct_m, meas_m)))

    sp_unm = artreg.target_spend(["never_ran"], loaded)
    ok("target_spend reports UNMEASURED when no throughput rows exist",
       sp_unm["status"] == "UNMEASURED" and sp_unm["note"] is None, str(sp_unm))

    sp_part = artreg.target_spend(["j1", "j_nometer", "j_gem"], loaded)
    ok("target_spend sums codex %, gemini usd, and notes partial measurement",
       sp_part["status"] == "MEASURED" and sp_part["codexPctWindow"] == 2.5
       and sp_part["usd"] == 0.08 and sp_part["note"] is not None, str(sp_part))


def test_backfill_and_torn_line() -> None:
    _reset_registry()
    root = Path(_TD.name)
    done_d, fail_d = root / "done", root / "failed"
    done_d.mkdir(exist_ok=True)
    fail_d.mkdir(exist_ok=True)

    # Two attempts for the SAME target (one failed v1, one passed v2) -> 1 target, 2 queued
    (fail_d / "krayt_v1_east.json").write_text(json.dumps({
        "id": "krayt_v1_east", "facing": "east", "created": "2026-10-01T10:00:00Z"}))
    (fail_d / "krayt_v1_east.manifest.json").write_text(json.dumps({"status": "failed", "elapsed_s": 5.0}))
    (done_d / "krayt_v2_east.json").write_text(json.dumps({
        "id": "krayt_v2_east", "facing": "east", "created": "2026-10-01T11:00:00Z"}))
    (done_d / "krayt_v2_east.manifest.json").write_text(json.dumps({"status": "ok", "elapsed_s": 7.0}))

    dry = artreg.backfill(done_d, fail_d, dry_run=True)
    ok("backfill dry_run deduplicates shared target and writes nothing",
       dry["targets_registered"]["value"] == 1 and dry["queued_events"]["value"] == 2
       and dry["generated_events"]["value"] == 2 and dry["validated_events"]["value"] == 2
       and not artreg.REGISTRY_PATH.exists(), str(dry))

    real = artreg.backfill(done_d, fail_d, dry_run=False)
    ok("backfill apply matches dry_run counts exactly",
       all(real[k]["value"] == dry[k]["value"] for k in
           ("targets_registered", "queued_events", "generated_events", "validated_events")),
       f"dry={dry} real={real}")

    st = artreg.compute_target_states(artreg.read_events())["krayt/east"]
    ok("backfill produces awaiting_verdict, iteration=2, renders=2 in created order",
       st["state"] == "awaiting_verdict" and st["iteration"] == 2 and st["renders"] == 2, str(st))

    again = artreg.backfill(done_d, fail_d, dry_run=False)
    ok("backfill second run is idempotent (0 new events)",
       again["targets_registered"]["value"] == 0 and again["queued_events"]["value"] == 0, str(again))

    # Torn line skipped with stderr warning, surrounding events preserved
    with open(artreg.REGISTRY_PATH, "a", encoding="utf-8") as fh:
        fh.write("{torn json\n")
    artreg.record_sheeted("krayt/east", "sheet_01", by="test")
    err_buf = io.StringIO()
    with contextlib.redirect_stderr(err_buf):
        evs = artreg.read_events()
    ok("read_events warns on torn line and preserves surrounding events",
       "WARNING" in err_buf.getvalue() and evs[-1]["event"] == "sheeted" and len(evs) == 8,
       f"len={len(evs)} err={err_buf.getvalue()!r}")


def _reads() -> tuple[list[dict], str]:
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        return artreg.read_events(), err.getvalue()


def test_each_line_is_read_once() -> None:
    _reset_registry()
    artreg.record_registered("a", source="s", ts=1.0)
    _reads()
    with open(artreg.REGISTRY_PATH, "ab") as fh:
        fh.write(b'tail"}\n' + bytes(300) + b'{"event": "registered", "target": "b", "ts": 2.0}\n')
    evs, err = _reads()
    ok("a torn line and a run of zero bytes warn, and the record after the zero bytes stays",
       [e["target"] for e in evs] == ["a", "b"] and err.count("WARNING") == 2 and ":2:" in err and ":3:" in err, err)
    artreg.record_registered("c", source="s", ts=3.0)
    parsed, loads = [], json.loads
    json.loads = lambda x, *a, **k: parsed.append(x) or loads(x, *a, **k)
    try:
        evs, err = _reads()
    finally:
        json.loads = loads
    ok("a later read warns of nothing again and parses only the new line",
       [e["target"] for e in evs] == ["a", "b", "c"] and err == "" and len(parsed) <= 2, f"{err!r} {len(parsed)}")
    st = artreg.build_status()
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        artreg.print_status(st)
    ok("the status counts the torn lines", st["tornLines"]["registry.jsonl"] == 2 and "registry.jsonl=2" in out.getvalue(), out.getvalue())
    artreg.shared_append.drop_torn(artreg.REGISTRY_PATH)
    evs, err = _reads()
    ok("a file that was written new is read again from its start",
       [e["target"] for e in evs] == ["a", "b", "c"] and err == "" and artreg.build_status()["tornLines"]["registry.jsonl"] == 0, err)
    with open(artreg.REGISTRY_PATH, "ab") as fh:
        fh.write(b'{"event": "registered", "tar')
    evs, err = _reads()
    ok("a line that is still being written is no torn line", len(evs) == 3 and err == "", err)
    with open(artreg.REGISTRY_PATH, "ab") as fh:
        fh.write(b'get": "d", "ts": 4.0}\n')
    ok("and it is read when it is whole", _reads()[0][-1]["target"] == "d")


def test_restore() -> None:
    _reset_registry()
    root = common.QUEUE_ROOT
    for d in ("pending", "active", "done", "failed"):
        (root / d).mkdir(parents=True, exist_ok=True)
        for p in (root / d).iterdir():
            p.unlink()

    def job(name: str, at: float, row_at: float | None, status: str = "ok", folder: str = "done") -> None:
        (root / folder / f"{name}.json").write_text(json.dumps(
            {"id": name, "created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(at)), "rimflow_item_id": "ITEM"}))
        if row_at:
            common.append_jsonl(common.DEFAULT_THROUGHPUT_LOG, {"id": name, "ts": row_at, "elapsed_s": 5.0, "status": status})

    def whole(name: str, at: float, skip: tuple = (), by: str = "fill_queue", verdict: str = "pass") -> None:
        for kind, write in (("registered", lambda: artreg.record_registered(name, source="ITEM", by=by, ts=at)),
                            ("queued", lambda: artreg.record_queued(name, name, by=by, ts=at + 0.01)),
                            ("generated", lambda: artreg.record_generated(name, target=name, by="daemon", ts=at + 1000, elapsed_s=5.0)),
                            ("validated", lambda: artreg.record_validated(name, verdict, target=name, by="daemon", ts=at + 1000.1))):
            if kind not in skip:
                write()
    T = 1_700_000_000.0
    lost = {"noreg": "registered", "noqueue": "queued", "nogen": "generated", "noval": "validated"}
    for i, (name, kind) in enumerate({"fine": None, **lost}.items()):
        job(name, T + i * 5000, T + i * 5000 + 1000, status="error" if name == "noval" else "ok")
        whole(name, T + i * 5000, (kind,))
    job("byhand", T, T + 1000)                                              # no event at all: filed by hand
    job("old", T + 90000, T + 20)                                           # its times were made up from its files
    whole("old", T + 90000, ("generated", "validated"), by="backfill")
    now = time.time()
    job("fresh", now - 1200, now - 5)                                       # its events may still come
    whole("fresh", now - 1200, ("generated", "validated"))
    before = len(artreg.read_events())
    got = {e["target"]: e for e in artreg.missing_events()}
    ok("restore names the lost events and no other", {k: e["event"] for k, e in got.items()} == lost, str(got))
    ok("the count alone writes nothing", len(artreg.read_events()) == before)
    evs = {e["target"]: e for e in artreg.restore()}
    ok("a lost event has its own time, source, job and verdict",
       abs(evs["noreg"]["ts"] - (T + 5000)) < 1 and evs["noreg"]["source"] == "ITEM" and evs["noqueue"]["job_id"] == "noqueue"
       and evs["nogen"]["ts"] == T + 16000 and evs["nogen"]["elapsed_s"] == 5.0 and evs["noval"]["verdict"] == "fail", str(evs))
    ok("a second restore finds nothing", artreg.restore() == [] and len(artreg.read_events()) == before + 4)


def main() -> int:
    try:
        test_derive_target()
        test_write_api_and_lifecycle()
        test_spend_and_throughput()
        test_backfill_and_torn_line()
        test_each_line_is_read_once()
        test_restore()
    finally:
        _TD.cleanup()
    print(f"RESULT: {'FAIL' if FAILS else 'PASS'} ({PASSED}/{PASSED + len(FAILS)} passed)")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
