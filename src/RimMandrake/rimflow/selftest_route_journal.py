#!/usr/bin/env python3
"""Unit tests for route_journal.py promises.

Boundary: design/specs/2026-12-07-one-decider/route_journal_boundary.md.
Ticket: RIMMANDRAKE_JOURNAL_EVERY_START_WITH_ITS_OUTCOME.

Each promise on the boundary page has one test of the same name (`t_<promise>`).
Never touches live state.
"""
import io
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

os.environ["RM_UNDER_SELFTEST"] = "1"
HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.abspath(os.path.join(HERE, "..", "Utils"))
for _p in (HERE, UTILS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import route_journal as RJ  # noqa: E402

FAILS = []
T0 = 1796700000.0


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("FAIL:", msg)


def _tmp_journal(root, name="route_journal.jsonl"):
    p = Path(root) / name
    return str(p)


def t_every_start_writes_one_line():
    with tempfile.TemporaryDirectory(prefix="rj_start_") as tmp:
        jp = _tmp_journal(tmp)
        e1 = RJ.record_start(
            job="RIMMANDRAKE_UNIT_ONE",
            kind="build",
            machine="Archmagi",
            harness="gemini",
            model="gemini-4-neon-high",
            effort="high",
            account="agy",
            unit="rm-gemini-job-aaa111",
            why_chosen="Gemini first: check runs a test",
            climb_step=0,
            now=T0,
            path=jp,
        )
        check(e1 is not None, "every_start_writes_one_line: returned entry")
        # Duplicate start for same unit must not write a second line.
        RJ.record_start(
            job="RIMMANDRAKE_UNIT_ONE",
            kind="build",
            machine="Archmagi",
            harness="agy",
            model="gemini-4-neon-high",
            effort="high",
            account="agy",
            unit="rm-gemini-job-aaa111",
            why_chosen="duplicate call",
            climb_step=0,
            now=T0 + 5,
            path=jp,
        )
        # Second start for same job on another provider writes a second line.
        RJ.record_start(
            job="RIMMANDRAKE_UNIT_ONE",
            kind="build",
            machine="SteveDesktop",
            harness="codex",
            model="gpt-6.1-sol",
            effort="high",
            account="codex",
            unit="rm-codex-job-bbb222",
            why_chosen="climbed after Gemini check failed",
            climb_step="provider",
            now=T0 + 60,
            path=jp,
        )
        raw_lines = [ln for ln in Path(jp).read_text(encoding="utf-8").splitlines() if ln.strip()]
        check(len(raw_lines) == 2, f"every_start_writes_one_line: expected 2 raw lines, got {len(raw_lines)}")
        entries = RJ.read_entries(jp)
        check(len(entries) == 2, f"every_start_writes_one_line: expected 2 entries, got {len(entries)}")
        first = entries[0]
        check(first["job"] == "RIMMANDRAKE_UNIT_ONE", f"job mismatch: {first}")
        check(first["kind"] == "build", f"kind mismatch: {first}")
        check(first["machine"] == "Archmagi", f"machine mismatch: {first}")
        check(first["harness"] == "agy", f"gemini harness must normalise to agy: {first}")
        check(first["provider"] == "gemini", f"provider mismatch: {first}")
        check(first["model"] == "gemini-4-neon-high", f"model mismatch: {first}")
        check(first["effort"] == "high", f"effort mismatch: {first}")
        check(first["account"] == "agy", f"account mismatch: {first}")
        check(first["unit"] == "rm-gemini-job-aaa111", f"unit mismatch: {first}")
        check("Gemini first" in first["why_chosen"], f"why_chosen mismatch: {first}")
        check(first["climb_step"] == 0, f"climb_step mismatch: {first}")
        check(first["missing_start"] is False, f"missing_start should be False: {first}")
        check(entries[1]["harness"] == "codex" and entries[1]["climb_step"] == "provider",
              f"second start fields mismatch: {entries[1]}")


def t_every_end_completes_its_line():
    with tempfile.TemporaryDirectory(prefix="rj_end_") as tmp:
        jp = _tmp_journal(tmp)
        RJ.record_start(
            job="RIMMANDRAKE_UNIT_TWO",
            kind="build",
            machine="Archmagi",
            harness="claude",
            model="sonnet",
            effort="high",
            account="system",
            unit="rm-detached-ccc333",
            why_chosen="ticket lane",
            climb_step=0,
            now=T0,
            path=jp,
        )
        ended = RJ.record_end(
            unit="rm-detached-ccc333",
            job="RIMMANDRAKE_UNIT_TWO",
            outcome="landed",
            cause="closed by run",
            landed_sha="deadbeef1234",
            usage={"tokens": 18500, "unit": "weighted_v2"},
            now=T0 + 120,
            path=jp,
        )
        raw_lines = [ln for ln in Path(jp).read_text(encoding="utf-8").splitlines() if ln.strip()]
        check(len(raw_lines) == 1, f"every_end_completes_its_line: end must update in place, got {len(raw_lines)} lines")
        row = json.loads(raw_lines[0])
        check(row["outcome"] == RJ.OUTCOME_LANDED_FIRST, f"expected landed at first start, got {row.get('outcome')!r}")
        check(row["landed_sha"] == "deadbeef1234", f"landed_sha mismatch: {row}")
        check(row["cause"] == "closed by run", f"cause mismatch: {row}")
        check(row["model"] == "sonnet" and row["why_chosen"] == "ticket lane", f"start fields lost: {row}")
        check(row["ended_at"] is not None, f"ended_at missing: {row}")
        check(row["missing_start"] is False, f"missing_start should stay False: {row}")
        check(ended["outcome"] == RJ.OUTCOME_LANDED_FIRST, f"returned ended mismatch: {ended}")

        # End with no prior start line must still be kept and marked missing_start=True.
        orphan = RJ.record_end(
            unit="rm-orphan-unit-999",
            job="RIMMANDRAKE_ORPHAN_JOB",
            kind="build",
            machine="SteveDesktop",
            harness="codex",
            model="gpt-6.1-sol",
            effort="high",
            account="codex",
            outcome="failed",
            cause="check failed",
            usage=None,
            now=T0 + 200,
            path=jp,
        )
        raw_lines = [ln for ln in Path(jp).read_text(encoding="utf-8").splitlines() if ln.strip()]
        check(len(raw_lines) == 2, f"orphan end should add 1 line, got {len(raw_lines)}")
        row2 = json.loads(raw_lines[1])
        check(row2["missing_start"] is True, f"orphan end must set missing_start=True: {row2}")
        check(row2["unit"] == "rm-orphan-unit-999" and row2["outcome"] == RJ.OUTCOME_FAILED, f"orphan fields: {row2}")
        check(orphan["missing_start"] is True, f"returned orphan: {orphan}")


def t_system_fault_is_never_counted_against_a_model():
    with tempfile.TemporaryDirectory(prefix="rj_syskill_") as tmp:
        jp = _tmp_journal(tmp)
        # 18 landed at first start + 2 failed + 10 killed by the system = 20 model-ended, 30 started.
        for i in range(18):
            u = f"u-ok-{i}"
            RJ.record_start(job=f"J_OK_{i}", kind="build", machine="Archmagi", harness="agy",
                            model="gemini-4-neon-high", effort="high", account="agy", unit=u,
                            why_chosen="test", climb_step=0, now=T0 + i, path=jp)
            RJ.record_end(unit=u, job=f"J_OK_{i}", outcome="landed at first start", cause="passed",
                          landed_sha=f"aaa{i:04x}", usage=None, now=T0 + i + 10, path=jp)
        for i in range(2):
            u = f"u-fail-{i}"
            RJ.record_start(job=f"J_FAIL_{i}", kind="build", machine="Archmagi", harness="agy",
                            model="gemini-4-neon-high", effort="high", account="agy", unit=u,
                            why_chosen="test", climb_step=0, now=T0 + 100 + i, path=jp)
            RJ.record_end(unit=u, job=f"J_FAIL_{i}", outcome="failed", cause="selftest red",
                          usage=None, now=T0 + 100 + i + 10, path=jp)
        for i in range(10):
            u = f"u-kill-{i}"
            RJ.record_start(job=f"J_KILL_{i}", kind="build", machine="Archmagi", harness="agy",
                            model="gemini-4-neon-high", effort="high", account="agy", unit=u,
                            why_chosen="test", climb_step=0, now=T0 + 200 + i, path=jp)
            RJ.record_end(unit=u, job=f"J_KILL_{i}", outcome="killed by the system", cause="machine restart",
                          usage=None, now=T0 + 200 + i + 10, path=jp)

        card = RJ.build_card(RJ.read_entries(jp), now=T0 + 500)
        cells = card["cells"]
        check(len(cells) == 1, f"expected 1 cell, got {len(cells)}")
        c = cells[0]
        check(c["started"] == 30, f"started expected 30, got {c['started']}")
        check(c["landed_first"] == 18, f"landed_first expected 18, got {c['landed_first']}")
        check(c["failed"] == 2, f"system kills must not count as failed: {c}")
        check(c["killed_by_system"] == 10, f"killed_by_system expected 10, got {c['killed_by_system']}")
        check(c["ended"] == 20, f"ended denominator must exclude system kills (20), got {c['ended']}")
        check(c["rate"] is not None and abs(c["rate"] - 0.90) < 1e-6,
              f"rate must be 18/20=0.90 (excluding system kills), got {c['rate']}")


def t_card_gives_no_rate_under_twenty():
    with tempfile.TemporaryDirectory(prefix="rj_thin_") as tmp:
        jp = _tmp_journal(tmp)
        # Thin cell: 7 ended jobs on gemini/build (5 landed, 2 failed) -> NO rate.
        for i in range(7):
            u = f"u-g-{i}"
            RJ.record_start(job=f"JG_{i}", kind="build", machine="Archmagi", harness="agy",
                            model="gemini-4-neon-high", effort="high", account="agy", unit=u,
                            why_chosen="test", climb_step=0, now=T0 + i, path=jp)
            RJ.record_end(unit=u, job=f"JG_{i}",
                          outcome="landed at first start" if i < 5 else "failed",
                          cause="ok" if i < 5 else "red", now=T0 + i + 5, path=jp)
        # Thick cell (stays green): 20 ended jobs on codex/review (16 landed, 4 failed) -> 80.0% rate.
        for i in range(20):
            u = f"u-c-{i}"
            RJ.record_start(job=f"JC_{i}", kind="review", machine="Archmagi", harness="codex",
                            model="gpt-6.1-sol", effort="high", account="codex", unit=u,
                            why_chosen="test", climb_step=0, now=T0 + 50 + i, path=jp)
            RJ.record_end(unit=u, job=f"JC_{i}",
                          outcome="landed at first start" if i < 16 else "failed",
                          cause="ok" if i < 16 else "red", now=T0 + 50 + i + 5, path=jp)

        card = RJ.build_card(RJ.read_entries(jp), now=T0 + 500)
        by_key = {(c["kind"], c["provider"], c["model"]): c for c in card["cells"]}
        thin = by_key[("build", "gemini", "gemini-4-neon-high")]
        thick = by_key[("review", "codex", "gpt-6.1-sol")]
        check(thin["ended"] == 7 and thin["rate"] is None, f"thin cell must have rate=None: {thin}")
        check(thick["ended"] == 20 and thick["rate"] is not None and abs(thick["rate"] - 0.80) < 1e-6,
              f"20-job cell must show rate=0.80: {thick}")
        # Different kinds across providers -> better provider is unknown.
        check(card["comparison"]["better_provider"] == "unknown",
              f"different kinds across providers must say unknown: {card['comparison']}")
        check(card["comparison"]["different_kinds"] is True,
              f"different_kinds flag should be True: {card['comparison']}")

        rendered = RJ.format_card(card)
        thin_lines = [ln for ln in rendered.splitlines() if "gemini-4-neon-high" in ln]
        thick_lines = [ln for ln in rendered.splitlines() if "gpt-6.1-sol" in ln]
        check(thin_lines and "%" not in thin_lines[0], f"thin cell line must contain no '%': {thin_lines}")
        check(thick_lines and "80.0%" in thick_lines[0], f"20-job cell line must show 80.0%: {thick_lines}")
        check("better provider is unknown" in rendered.lower(),
              f"card must say better provider is unknown when kinds differ:\n{rendered}")

        # --days N window excludes older entries.
        RJ.record_start(job="J_OLD", kind="build", machine="Archmagi", harness="agy",
                        model="gemini-4-neon-high", effort="high", account="agy", unit="u-old",
                        why_chosen="old", climb_step=0, now=T0 - 10 * 86400, path=jp)
        RJ.record_end(unit="u-old", job="J_OLD", outcome="failed", cause="old",
                      now=T0 - 10 * 86400 + 5, path=jp)
        card_7d = RJ.build_card(RJ.read_entries(jp), days=7, now=T0 + 500)
        card_all = RJ.build_card(RJ.read_entries(jp), days=None, now=T0 + 500)
        check(card_7d["total_starts"] == 27 and card_all["total_starts"] == 28,
              f"days=7 should exclude 10-day-old entry: 7d={card_7d['total_starts']}, all={card_all['total_starts']}")


def t_missing_usage_reads_unmeasured():
    with tempfile.TemporaryDirectory(prefix="rj_usage_") as tmp:
        jp = _tmp_journal(tmp)
        for idx, bad in enumerate((None, 0, 0.0, "", {}, {"tokens": None}, {"tokens": 0})):
            u = f"u-bad-{idx}"
            RJ.record_start(job=f"JU_{idx}", kind="build", machine="Archmagi", harness="agy",
                            model="gemini-4-neon-high", effort="high", account="agy", unit=u,
                            why_chosen="test", climb_step=0, now=T0 + idx, path=jp)
            e = RJ.record_end(unit=u, job=f"JU_{idx}", outcome="landed at first start",
                              cause="ok", usage=bad, now=T0 + idx + 5, path=jp)
            check(e["usage"] == RJ.UNMEASURED, f"missing/zero usage {bad!r} must read UNMEASURED, got {e['usage']!r}")

        # Missing or corrupt spend.json in a job folder also reads UNMEASURED.
        empty_job = Path(tmp) / "empty_job"
        empty_job.mkdir()
        check(RJ.read_job_usage(str(empty_job)) == RJ.UNMEASURED, "missing spend.json must read UNMEASURED")
        corrupt_job = Path(tmp) / "corrupt_job"
        corrupt_job.mkdir()
        (corrupt_job / "spend.json").write_text("{not json", encoding="utf-8")
        check(RJ.read_job_usage(str(corrupt_job)) == RJ.UNMEASURED, "corrupt spend.json must read UNMEASURED")

        # Stays green: valid measured usage is preserved.
        good_job = Path(tmp) / "good_job"
        good_job.mkdir()
        (good_job / "spend.json").write_text(json.dumps({"total_tokens": 12345}), encoding="utf-8")
        got = RJ.read_job_usage(str(good_job))
        check(isinstance(got, dict) and got.get("tokens") == 12345, f"valid spend.json should preserve tokens: {got!r}")
        RJ.record_start(job="JU_GOOD", kind="build", machine="Archmagi", harness="claude",
                        model="sonnet", effort="high", account="system", unit="u-good",
                        why_chosen="test", climb_step=0, now=T0 + 50, path=jp)
        eg = RJ.record_end(unit="u-good", job="JU_GOOD", outcome="landed at first start",
                           cause="ok", usage={"tokens": 55000, "unit": "weighted_v2"}, now=T0 + 60, path=jp)
        check(isinstance(eg["usage"], dict) and eg["usage"]["tokens"] == 55000,
              f"measured usage must be kept: {eg['usage']!r}")


def t_journal_never_gates():
    # Unwritable path: safe_record_start and safe_record_end note the failure and never raise.
    bad_path = "/dev/null/impossible_dir/route_journal.jsonl"
    err = io.StringIO()
    old_stderr = sys.stderr
    try:
        sys.stderr = err
        r1 = RJ.safe_record_start(
            job="RIMMANDRAKE_NOGATE", kind="build", machine="Archmagi", harness="claude",
            model="sonnet", effort="high", account="system", unit="u-nogate",
            why_chosen="test", climb_step=0, now=T0, path=bad_path,
        )
        r2 = RJ.safe_record_end(
            unit="u-nogate", job="RIMMANDRAKE_NOGATE", outcome="failed",
            cause="test", now=T0 + 10, path=bad_path,
        )
    finally:
        sys.stderr = old_stderr
    check(getattr(r1, "kind", None) == "could_not_look" and getattr(r2, "kind", None) == "could_not_look",
          f"failed writes return could_not_look without raising: r1={r1!r}, r2={r2!r}")
    note_out = err.getvalue()
    check("route_journal" in note_out, f"failed write must be noted on stderr, got: {note_out!r}")
    # Module exposes no gate/refuse/route/hold decision function.
    for forbidden in ("refuse", "gate", "hold", "should_route", "ban_model", "route_for"):
        check(not hasattr(RJ, forbidden), f"route_journal must not expose gating function {forbidden!r}")


def main():
    t_every_start_writes_one_line()
    t_every_end_completes_its_line()
    t_system_fault_is_never_counted_against_a_model()
    t_card_gives_no_rate_under_twenty()
    t_missing_usage_reads_unmeasured()
    t_journal_never_gates()
    if FAILS:
        print(f"FAILED ({len(FAILS)}): " + "; ".join(FAILS))
        return 1
    print("OK: all 6 route_journal unit promises pass")
    return 0


if __name__ == "__main__":
    sys.exit(main())
