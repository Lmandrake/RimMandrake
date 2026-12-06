#!/usr/bin/env python3
"""Offline promises for the Gemini worker, and for Gemini first in the ticket lane (codex_lane.py, account_plan.py):
design/specs/2026-12-01-work-router-gemini/boundary.md. The lane tests drive the real list_dispatch.tick and the real
codex_lane functions with fake readings (Gemini's leave line, the switch, the sign-in), fake launchers and a fake
note; no test reads the live account plan, starts a unit or writes the ledger."""
import json
import os
from pathlib import Path
import shutil
from subprocess import CompletedProcess
import sys
import tempfile
from tempfile import TemporaryDirectory

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
os.environ.setdefault("RM_UNDER_SELFTEST", "1")
_TMP = tempfile.mkdtemp(prefix="selftest_gemini_lane_")
os.environ["RM_LIST_DISPATCH_DIR"] = os.path.join(_TMP, "list_dispatch")
os.environ["RM_DISPATCHER_STATE"] = os.path.join(_TMP, "dispatcher")
os.environ["RM_OPS_WATCH_DIR"] = os.path.join(_TMP, "ops_watch")

import gemini_lane as GL  # noqa: E402


def t_a_gemini_run_requires_a_gemini_model():
    def never(*a, **kw):
        raise AssertionError("a non-Gemini model was started")

    with TemporaryDirectory() as work:
        for model in (None, "", "claude-opus", "orchestrator", "gemini-pro-orchestrator"):
            assert GL.run(work, "blind brief", model, work, None, runner=never)["state"] == "refused"


def t_live_model_list_controls_admission():
    from unittest.mock import patch

    import test_process

    model = "claude-opus-5-5-high"
    calls = []

    def runner(argv, **kwargs):
        calls.append(argv)
        return CompletedProcess(argv, 0, "done", "")

    with TemporaryDirectory() as work, patch.object(test_process, "under_test", return_value=False), \
            patch.dict("os.environ", {test_process.DOOR_MARK: ""}), \
            patch.object(GL, "listed_models") as listed:
        for reading in (frozenset({GL.DEFAULT_MODEL}), None):
            listed.return_value = reading
            result = GL.run(work, "blind brief", model, work, None, runner=runner)
            assert result["state"] == "refused" and not calls, (result, calls)
        listed.return_value = frozenset({model})
        result = GL.run(work, "blind brief", model, work, None, runner=runner)
        assert result["state"] == "whole_returned" and len(calls) == 1, (result, calls)


def t_a_fresh_read_returns_one_verified_record():
    with TemporaryDirectory() as work:
        called = []

        def runner(argv, **kwargs):
            assert argv[argv.index("--model") + 1] == GL.DEFAULT_MODEL
            assert "blind brief" in argv
            assert kwargs["cwd"] == work
            called.append(argv)
            Path(work, "proof").write_text("landed", encoding="utf-8")
            return CompletedProcess(argv, 0, "read finished", "")

        def verify(effect, clone):
            assert (effect, clone) == ("cmd:check", work)
            return ("holds", "one verified record") if Path(work, "proof").is_file() else ("fails", "no record")

        result = GL.run(work, "blind brief", GL.DEFAULT_MODEL, work, "cmd:check",
                        runner=runner, check=verify)
        assert len(called) == 1 and result["state"] == "whole_returned" and result["outcome"] == "holds", result
        assert Path(work, "answer.md").read_text(encoding="utf-8") == "read finished"
        result = GL.run(work, "blind brief", GL.DEFAULT_MODEL, work, "cmd:check",
                        runner=runner, check=lambda *a: ("fails", "no record at publication"))
        assert result["outcome"] == "fails", result


def t_one_gemini_account_has_unmeasured_allowance():
    account = GL.account()
    assert set(account["hosts"]) == {"Archmagi", "Work Desktop"}
    assert account["budget_basis"] == "one Claude Max account" and account["left"] is None
    with TemporaryDirectory() as work:
        def refused(argv, **kwargs):
            return CompletedProcess(argv, 1, "", "RESOURCE_EXHAUSTED: provider quota")
        result = GL.run(work, "read this", GL.DEFAULT_MODEL, work, None, runner=refused)
        assert result["state"] == "void" and result["quota_refusal"], result
        assert "RESOURCE_EXHAUSTED" in result["why"]


def t_agy_claude_model_is_admitted_and_booked_to_its_own_pool():
    import contextlib
    import io
    import json
    from unittest.mock import patch

    import codex_lane as CL
    import list_dispatch as LD
    import run_gemini_job as RGJ
    import whole_jobs as WJ
    import work_router as WR
    import test_process

    # (1) Door 1: gemini_lane.usable_model and gemini_lane.run
    for listed_claude in ("claude-opus-5-5-low", "claude-opus-5-5-medium", "claude-opus-5-5-high",
                          "claude-sonnet-5-5-low", "claude-sonnet-5-5-medium", "claude-sonnet-5-5-high"):
        assert GL.usable_model(listed_claude), listed_claude
        assert GL.is_claude_model(listed_claude), listed_claude
        assert GL.pool_of(listed_claude) == GL.CLAUDE_POOL and GL.pool_of(listed_claude) != GL.POOL
    assert GL.usable_model(GL.DEFAULT_MODEL) and not GL.is_claude_model(GL.DEFAULT_MODEL)
    assert GL.pool_of(GL.DEFAULT_MODEL) == GL.POOL
    for bad in (None, "", "claude-opus", "claude-unknown-9-9-high", "gemini-unknown-9",
                "gpt-5", "orchestrator", "gemini-pro-orchestrator", "gemini-pro-orchestrator-neon",
                "claude-orchestrator"):
        assert not GL.usable_model(bad), bad

    # Parsing `agy models` stdout admits listed non-orchestrator models and refuses orchestrators.
    sample_models = (
        "gemini-4-neon-high\tGemini 4 Neon (High)\n"
        "gemini-pro-orchestrator-neon\tOrchestrator (Neon)\n"
        "claude-opus-5-5-high\tClaude Opus 5.5 (High)\n"
        "claude-opus-5-6-high\tClaude Opus 5.6 (High)\n"
    )
    parsed = GL.parse_agy_models(sample_models)
    assert {"gemini-4-neon-high", "claude-opus-5-5-high", "claude-opus-5-6-high"} == parsed, parsed
    new_model = "claude-opus-5-6-high"
    assert new_model not in GL.KNOWN_MODELS
    assert GL.usable_model(new_model, listed=parsed)

    @contextlib.contextmanager
    def live_listing(models):
        with patch.object(test_process, "under_test", return_value=False), \
                patch.dict(os.environ, {test_process.DOOR_MARK: ""}), \
                patch.object(GL, "listed_models", return_value=models) as listed:
            yield listed
    assert not GL.usable_model("gemini-pro-orchestrator-neon", listed=parsed)
    assert not GL.usable_model("claude-opus-5-5-low", listed=parsed)

    # (2) Lane run record books claude- runs to the agy claude+gpt pool, not the gemini pool.
    with TemporaryDirectory() as work:
        called = []

        def runner(argv, **kwargs):
            called.append(argv)
            return CompletedProcess(argv, 0, "done", "")

        res = GL.run(work, "bridge proof", "claude-opus-5-5-high", work, None, runner=runner)
        assert res["state"] == "whole_returned" and res["model"] == "claude-opus-5-5-high", res
        assert res["account"] == GL.CLAUDE_POOL and res["account"] != GL.POOL, res
        assert len(called) == 1 and called[0][called[0].index("--model") + 1] == "claude-opus-5-5-high"

        # Augur snapshot exposes both pools separately; exhausting one leaves the other open.
        now = 1796226900.0
        snap = Path(work, "snapshot.json")
        snap.write_text(json.dumps({
            "valid_until": now + 120,
            "fleet": {
                "antigravity": {
                    "observed_at": now - 10,
                    "rows": [
                        {"pool": "Gemini Models", "window": "Weekly", "left_pct": 0.0,
                         "resets_at": now + 36000, "measured_at": now - 60},
                        {"pool": "Gemini Models", "window": "Five Hour", "left_pct": 95.0,
                         "resets_at": now + 3600, "measured_at": now - 60},
                        {"pool": "Claude and GPT models", "window": "Weekly", "left_pct": 96.0,
                         "resets_at": now + 72000, "measured_at": now - 60},
                        {"pool": "Claude and GPT models", "window": "Five Hour", "left_pct": 96.0,
                         "resets_at": now + 7200, "measured_at": now - 60},
                    ],
                },
            },
        }), encoding="utf-8")
        pools = GL.read_augur_pools(now, snapshot_path=snap)
        assert set(pools) == {GL.POOL, GL.CLAUDE_POOL}, pools
        assert pools[GL.POOL]["week_pct_left"] == 0.0
        assert pools[GL.CLAUDE_POOL]["week_pct_left"] == 96.0
        assert GL.pool_room_refusal(GL.POOL, pools, now) is not None
        assert GL.pool_room_refusal(GL.CLAUDE_POOL, pools, now) is None

        # A quota refusal on a claude- run books to agy claude+gpt and never sets gemini_quota.
        qjob = Path(work, "qjob")
        qjob.mkdir()
        (qjob / "result.json").write_text(json.dumps({
            "state": "void", "quota_refusal": True, "account": GL.CLAUDE_POOL,
            "model": "claude-opus-5-5-high", "why": "RESOURCE_EXHAUSTED",
        }), encoding="utf-8")
        cst = {"items": {"Q1": {"state": "sent", "kind": "gemini", "whole": True, "job": str(qjob)}}}
        CL.plan({}, cst, {"items": {}, "runs": {}}, now, (True, "ok"), (True, "ok"), (True, "ok"), lambda _: False)
        assert "gemini_quota" not in cst and GL.CLAUDE_POOL in (cst.get("agy_quota") or {}), cst

        # Door 2: run_gemini_job.py (model.txt) accepts listed claude-, books its pool, refuses bad names.
        clone = Path(work, "clone")
        clone.mkdir()
        job = Path(work, "job")
        job.mkdir()
        (job / "item.txt").write_text("TEST_ITEM\n", encoding="utf-8")
        (job / "prompt.md").write_text("Own {item} in {clone}.".replace("{item}", "TEST_ITEM"), encoding="utf-8")
        (job / "cwd.txt").write_text(str(clone) + "\n", encoding="utf-8")
        (job / "DONE.md").touch()
        (job / "model.txt").write_text(new_model + "\n", encoding="utf-8")
        seen_argv = []

        def fake_job_run(argv, **kwargs):
            seen_argv.append(argv)
            return CompletedProcess(argv, 0)

        with live_listing(parsed) as listed, patch.object(RGJ, "AGY", sys.executable), \
                patch.object(RGJ.subprocess, "run", side_effect=fake_job_run), \
                contextlib.redirect_stdout(io.StringIO()):
            job_res = RGJ.run(str(job))
            assert job_res["ok"] and job_res["model"] == new_model, job_res
            assert job_res["account"] == GL.CLAUDE_POOL, job_res
            assert seen_argv and seen_argv[0][seen_argv[0].index("--model") + 1] == new_model

            listed.return_value = parsed - {new_model}
            seen_argv.clear()
            try:
                RGJ.run(str(job))
            except ValueError:
                assert not seen_argv, seen_argv
            else:
                raise AssertionError(f"model.txt admitted delisted model {new_model!r}")

        for bad_model in ("claude-opus", "gemini-pro-orchestrator", "unknown-model"):
            (job / "model.txt").write_text(bad_model + "\n", encoding="utf-8")
            try:
                RGJ.run(str(job))
            except ValueError:
                pass
            else:
                raise AssertionError(f"run_gemini_job admitted bad model {bad_model!r}")

        # (3) Door 3: work_router.py send --model admits claude- for bridge on Archmagi, refuses bad names/hosts.
        bridge_item = {"title": "Bridge proof", "needs": "bridge", "provider": None}
        facts = {"items": {"BRIDGE_PROOF": bridge_item}, "runs": {}}
        sdir = Path(work, "sdir")
        sdir.mkdir()
        LD._write(str(sdir / "state.json"), {"codex_lane": {"items": {}}})
        with patch.object(LD, "sdir", return_value=str(sdir)), \
                patch.object(CL, "hand_facts", return_value=facts), \
                patch.object(WR, "ticket_is_published", return_value=True), \
                patch.object(WJ, "local_host", return_value=WR.ARCH):
            argv = ["send", "BRIDGE_PROOF", "--provider", "gemini",
                    "--model", new_model, "--host", WR.ARCH, "--dry-run"]
            with live_listing(parsed) as listed:
                for expected_rc, decision in ((0, "admissible"), (4, "refused")):
                    buf = io.StringIO()
                    with contextlib.redirect_stdout(buf):
                        rc = WR.main(argv)
                    assert (rc, json.loads(buf.getvalue())["decision"]) == (expected_rc, decision), (rc, buf.getvalue())
                    listed.return_value = parsed - {new_model}

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = WR.main(["send", "BRIDGE_PROOF", "--provider", "gemini",
                              "--model", "claude-opus-5-5-high", "--host", WR.STEVE, "--dry-run"])
            assert rc == 4 and json.loads(buf.getvalue())["decision"] == "refused", (rc, buf.getvalue())

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = WR.main(["send", "BRIDGE_PROOF", "--provider", "gemini",
                              "--model", "gemini-4-neon-high", "--host", WR.ARCH, "--dry-run"])
            assert rc == 4 and json.loads(buf.getvalue())["decision"] == "refused", (rc, buf.getvalue())

            for bad_model in ("claude-opus", "gemini-pro-orchestrator"):
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    rc = WR.main(["send", "BRIDGE_PROOF", "--provider", "gemini",
                                  "--model", bad_model, "--dry-run"])
                assert rc == 4 and json.loads(buf.getvalue())["decision"] == "refused", (bad_model, rc, buf.getvalue())

    # Standalone import with only rimflow on sys.path (acceptance form) still resolves Utils imports.
    import subprocess
    code = (
        "import sys; sys.path = [p for p in sys.path if not p.endswith('Utils')]; "
        "sys.path.insert(0, 'src/RimMandrake/rimflow'); "
        "import gemini_lane as GL; import time_budget; "
        "assert GL.usable_model('claude-opus-5-5-high', listed=GL.KNOWN_MODELS)"
    )
    standalone = subprocess.run([sys.executable, "-c", code], cwd=Path(__file__).resolve().parents[3],
                                capture_output=True, text=True)
    assert standalone.returncode == 0, standalone.stderr

    # (4) work_router.py send --help states claude- models, agy claude+gpt pool, and bridge work on Archmagi.
    help_buf = io.StringIO()
    with contextlib.redirect_stdout(help_buf):
        try:
            WR.main(["send", "--help"])
        except SystemExit as exc:
            assert exc.code == 0
    help_text = help_buf.getvalue().lower()
    assert "claude-" in help_text and "claude+gpt" in help_text and "bridge" in help_text and "archmagi" in help_text, help_text


# ---- Gemini first in the ticket lane ---------------------------------------------------------------------------------

NOW = 1795800000.0
EASY = "cmd:python3 src/RimMandrake/rimflow/selftest_some_tool.py"
G_OK = {"state": "OK", "why": "yes: agy has 90% left, over its 60% line (line schedule)"}
G_LINE = {"state": "LINE", "why": "NO: agy has 40% left, at or under its 60% line (line schedule)"}
C_OK = {"state": "OK", "why": "yes: codex has 80% left, over its 25% line"}


def _item(**kw):
    d = {"state": "open", "effect": EASY, "verdict": "fails", "out": "FAIL t_x", "title": "Fix the tool",
         "mod_work": {"mod": None}, "mod": None, "off": False, "held": False, "blocked": False, "wait_until": None,
         "claimed": None, "home": "pipeline:tools", "events": 3, "depth": 0, "needs": "offline"}
    d.update(kw)
    return d


def _cfg(**lane):
    import list_dispatch as LD
    c = LD.load_cfg()
    c["codex_lane"] = dict(c.get("codex_lane") or {}, enabled=True, gemini=True, **lane)
    c["hosts"] = {}
    return c


class _Tick(object):
    """One tick's fakes: Gemini's line, the switch and the sign-in; what each lane launched; the notes written."""
    def __init__(self, gemini=G_OK, first=True, available=True, load=1.0, pools=None):
        self.gemini, self.first, self.available, self.load, self.pools = gemini, first, available, load, pools or {}
        self.claude, self.codex, self.notes, self.packets = [], [], [], []

    def fx(self, items):
        def first():
            if isinstance(self.first, Exception):
                raise self.first
            return self.first

        def lane_launch(iid, job):
            with open(os.path.join(job, "job.json"), encoding="utf-8") as f:
                self.packets.append(json.load(f))
            self.codex.append(iid)
            return 0, "ok", "rm-codex-lane-%s" % iid

        return {"facts": lambda st: {"items": items, "runs": {}, "other_live": 0, "systems": None, "onboard": None,
                                     "load": self.load, "cores": 14, "recent": None, "hosts": {}, "pool": None},
                "account": lambda: (True, ""),
                "launch": lambda *a, **k: (self.claude.append((a[0], a[1])) or (0, "DETACHED u-%s" % a[0], "u-" + a[0])),
                "codex_notice": lambda: {}, "codex_advice": lambda: C_OK,
                "codex_launch": lane_launch, "codex_alive": lambda unit: True,
                "patch_check": lambda path: (True, ""), "need": lambda *a, **k: None,
                "gemini_first": first, "gemini_advice": lambda: self.gemini,
                "gemini_available": lambda: self.available, "agy_pools": lambda now: self.pools,
                "note": lambda iid, text: self.notes.append((iid, text)) or 0}


def _fresh():
    d = os.environ["RM_LIST_DISPATCH_DIR"]
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)


def _tick(items, t, apply=False, keep=False, **lane):
    import list_dispatch as LD
    if not keep:
        _fresh()
    return LD.tick(_cfg(**lane), apply, fx=t.fx(items), now=NOW)


def _decision(rd, iid):
    return (rd["items"].get(iid) or {}).get("decision"), (rd["items"].get(iid) or {}).get("why") or ""


def t_an_easy_ticket_goes_to_gemini_first_while_its_line_has_room():
    t = _Tick()
    rd = _tick({"A": _item(), "B": _item(effect="cmd:python3 design/specs/x/thing_accept.py")}, t)
    for iid in ("A", "B"):
        d, why = _decision(rd, iid)
        assert d == "would_gemini" and "Gemini first" in why, (iid, d, why)
    t = _Tick()
    rd = _tick({"A": _item()}, t, apply=True)
    assert _decision(rd, "A")[0] == "gemini_sent", rd["items"]["A"]
    assert t.claude == [] and len(t.packets) == 1, (t.claude, t.packets)
    pk = t.packets[0]       # the unit runs Gemini, never Codex: the job names the provider and a Gemini model
    assert pk["provider"] == "gemini" and pk["model"] == GL.DEFAULT_MODEL and pk["whole"] is True, pk
    assert pk["kind"] == "gemini" and pk["account"] == GL.POOL, pk


def t_an_easy_ticket_takes_todays_route_when_gemini_has_no_room():
    import codex_lane as CL
    cases = (("at its leave line", _Tick(gemini=G_LINE), "leave line"),
             ("its line unread", _Tick(gemini={"state": "UNMEASURED", "why": "no plan step"}), "COULD NOT LOOK"),
             ("no sign-in", _Tick(available=False), "sign-in"),
             ("a closed 5-hour window", _Tick(pools={GL.POOL: {"source": "MEASURED", "stale": False,
                                                                "week_pct_left": 50.0, "session_pct_left": 0.0,
                                                                "session_resets_at": "2026-11-28T00:00:00Z"}}),
              "5-hour"),
             ("the machine over its line", _Tick(load=99.0), None))
    for why, t, said in cases:
        rd = _tick({"A": _item()}, t)
        d, row_why = _decision(rd, "A")
        if said is None:        # over the load line Codex waits for room too: neither provider sends it
            assert d not in ("would_gemini", "gemini_sent"), (why, d, row_why)
            continue
        assert d == "would_codex" and "Gemini cannot take it now" in row_why and said in row_why, (why, d, row_why)
    # every Gemini slot is held: the next easy ticket goes to Codex at once (nothing waits for Gemini)
    t = _Tick()
    items = {"A": _item(), "B": _item(), "C": _item()}
    rd = _tick(items, t, gemini_max_live=2)
    got = sorted(_decision(rd, i)[0] for i in items)
    assert got == ["would_codex", "would_gemini", "would_gemini"], got
    assert CL.GEMINI_MAX_LIVE == 2


def t_a_hard_ticket_never_goes_to_gemini():
    import new_machinery_review as NMR
    sha = "da73cbc922e6053502f6a73143b74ef8d1bec958"
    hard = {"P": _item(effect="path-has:design/x.md::y"),               # a check that is no test: Opus
            "M": _item(mod_work={"mod": "FlowWorks"}, home="mod:FlowWorks"),   # a mod build: its pipeline
            "N": _item(needs="bridge"),                                   # live work: the game
            "R": _item(title=NMR.title(sha, ["src/RimMandrake/rimflow/x.py"], "BENCH") if hasattr(NMR, "title")
                       else "Review new machinery", effect="cmd:python3 src/RimMandrake/rimflow/new_machinery_review.py "
                       "holds src/RimMandrake/rimflow/x.py")}
    t = _Tick()
    rd = _tick(hard, t)
    for iid in hard:
        assert _decision(rd, iid)[0] not in ("would_gemini", "gemini_sent"), (iid, rd["items"].get(iid))


def t_an_ordered_ticket_keeps_its_order():
    t = _Tick()
    rd = _tick({"C": _item(provider="codex"), "K": _item(provider="claude"), "G": _item(provider="gemini")}, t)
    assert _decision(rd, "C")[0] == "would_codex", rd["items"].get("C")
    for iid in ("K", "G"):
        assert _decision(rd, iid)[0] not in ("would_gemini", "would_codex"), (iid, rd["items"].get(iid))


def t_the_switch_off_restores_todays_routes():
    import fresh_reader as FR
    sha = "da73cbc922e6053502f6a73143b74ef8d1bec958"
    paths = ["src/RimMandrake/rimflow/codex_lane.py"]
    reader_id = FR.ticket_id(sha)
    reader = _item(title=FR.title(sha, paths, "another run"), effect=FR.effect(sha, paths))
    for first in (False, RuntimeError("no row: ticket_lane.codex_lane.gemini_first")):
        # off, or a switch that cannot be read: the easy ticket goes to Codex, and a fresh read goes to Gemini as
        # before the rule, with no leave line asked (Gemini's line reads LINE here and is not read)
        t = _Tick(gemini=G_LINE, first=first)
        rd = _tick({"A": _item(), reader_id: reader}, t)
        assert _decision(rd, "A") == ("would_codex", _decision(rd, "A")[1]), (first, rd["items"]["A"])
        assert "Gemini" not in _decision(rd, "A")[1], (first, rd["items"]["A"])
        assert _decision(rd, reader_id)[0] == "would_gemini", (first, rd["items"].get(reader_id))
    # the switch is the control store's row (a test child's store is seeded from the settings fixture: on)
    import codex_lane as CL
    import control_settings as S
    assert CL.gemini_first_on({}) == (True, "on"), CL.gemini_first_on({})
    S.set_values({CL.GEMINI_FIRST: False}, "selftest: the switch off")
    try:
        on, why = CL.gemini_first_on({})
        assert on is False and CL.GEMINI_FIRST in why, (on, why)
    finally:
        S.set_values({CL.GEMINI_FIRST: True}, "selftest: the switch on again")


def t_fresh_reads_take_gemini_line_and_slots():
    import fresh_reader as FR
    sha = "da73cbc922e6053502f6a73143b74ef8d1bec958"
    paths = ["src/RimMandrake/rimflow/codex_lane.py"]
    rid = FR.ticket_id(sha)
    reader = _item(title=FR.title(sha, paths, "another run"), effect=FR.effect(sha, paths))
    rd = _tick({rid: reader}, _Tick())
    assert _decision(rd, rid)[0] == "would_gemini", rd["items"].get(rid)
    rd = _tick({rid: reader}, _Tick(gemini=G_LINE))       # Gemini at its line: the read stays with the Claude lane
    assert _decision(rd, rid)[0] != "would_gemini", rd["items"].get(rid)
    rd = _tick({"A": _item(), "B": _item(), rid: reader}, _Tick(), gemini_max_live=2)   # two builds hold both slots
    assert _decision(rd, rid)[0] != "would_gemini", rd["items"].get(rid)


def _seed_try(iid, failed, outcome, jobs=()):
    """The lane's record of a Gemini try that ended with `outcome`, and its job folder's result."""
    import list_dispatch as LD
    job = os.path.join(_TMP, "jobs", "%s-%d" % (iid, failed))
    os.makedirs(job, exist_ok=True)
    with open(os.path.join(job, "result.json"), "w", encoding="utf-8") as f:
        json.dump({"state": "whole_returned", "outcome": outcome, "why": "FAIL t_x still red", "model": GL.DEFAULT_MODEL,
                   "account": GL.POOL}, f)
    rec = {"state": "sent", "kind": "gemini", "whole": True, "job": job, "unit": "rm-codex-lane-%s" % iid, "at": NOW,
           "voids": 0}
    if failed:
        rec.update(gemini_failed=failed, gemini_jobs=list(jobs))
    _fresh()
    LD._write(os.path.join(LD.sdir(), "state.json"), {"codex_lane": {"items": {iid: rec}}})
    return job


def t_two_failed_gemini_tries_hand_the_ticket_to_opus():
    # the first try's check fails on its published result: Gemini tries once more
    job1 = _seed_try("A", 0, "fails")
    t = _Tick(gemini={"state": "OK", "why": "yes"})
    rd = _tick({"A": _item()}, t, apply=True, keep=True)
    assert _decision(rd, "A")[0] == "gemini_sent" and t.claude == [], (rd["items"]["A"], t.claude)
    # the second try fails too: an Opus run takes it, and the ticket's note names what Gemini tried
    job2 = _seed_try("A", 1, "fails", jobs=[job1])
    t = _Tick()
    import list_dispatch as LD
    rd = _tick({"A": _item()}, t, apply=True, keep=True)
    assert t.codex == [] and t.claude == [("A", "opus")], (t.codex, t.claude, rd["items"].get("A"))
    assert len(t.notes) == 1 and t.notes[0][0] == "A", t.notes
    note = t.notes[0][1]
    assert "GEMINI LANE" in note and job1 in note and job2 in note, note
    lane = LD._read(os.path.join(LD.sdir(), "state.json"), {})["codex_lane"]["items"]["A"]
    assert lane["gemini_failed"] == 2 and lane["handoff_noted"] is True, lane
    # a held check counts no failure: the ticket closes by its check, and Gemini is never handed off
    _seed_try("H", 0, "holds")
    t = _Tick()
    _tick({"H": _item(verdict="holds")}, t, apply=True, keep=True)
    lane = LD._read(os.path.join(LD.sdir(), "state.json"), {})["codex_lane"]["items"]["H"]
    assert not lane.get("gemini_failed") and t.notes == [], (lane, t.notes)
    # a check that could not look spends no try: it is no outcome of the work (failure_class: COULD NOT LOOK)
    _seed_try("C", 1, "could_not_look", jobs=["earlier"])
    t = _Tick()
    _tick({"C": _item()}, t, apply=True, keep=True)
    lane = LD._read(os.path.join(LD.sdir(), "state.json"), {})["codex_lane"]["items"]["C"]
    assert lane.get("gemini_failed") == 1 and t.notes == [] and t.claude == [], (lane, t.notes, t.claude)


def t_gemini_pacing_is_the_account_plans_leave_line():
    import account_plan as AP
    plan = json.loads(Path(REPO, "src/RimMandrake/Utils/account_plan.seed.json").read_text(encoding="utf-8"))["plan"]
    plan.setdefault("machines", {})
    args = AP.parser().parse_args(["account", "add", "agy", "--why", "selftest"])
    fn, _what = AP.change_of(args, NOW)
    plan = fn(plan)
    assert plan["accounts"]["agy"] == {"kind": "meter"} and AP.problems(plan, writing=True) == [], AP.problems(plan)
    try:
        fn(plan)
        raise AssertionError("a second add of agy was not refused")
    except AP.Refused:
        pass
    reset = NOW + 3.5 * 86400       # the middle of Gemini's week
    plan["steps"].append({"name": "agy", "use": "agy", "leave": 90})
    AP.put_schedule(plan, plan["steps"][-1], "%s=90 hold; %s=0 ramp" % (
        _point(reset - AP.WEEK + 600), _point(reset - 1800)))
    assert AP.problems(plan, writing=True) == [], AP.problems(plan, writing=True)

    def answer(left, at=NOW):
        row = {"source": "MEASURED", "stale": False, "week_pct_left": left, "week_resets_at": AP.iso(reset)}
        return AP.can_use(plan, {"now": at, "rows": {}, AP.AGY: AP.reading(row, at)}, AP.AGY)
    # the line ramps from 90 to 0 over the week: in the middle of the week it reads about 45
    assert answer(60)[0] == AP.OK, answer(60)
    assert answer(40)[0] == AP.NO, answer(40)       # spent faster than the week: no new Gemini job until time catches up
    assert answer(10, at=reset - 3600)[0] == AP.OK, answer(10, at=reset - 3600)    # near the reset, the rest is spent
    assert AP.can_use(plan, {"now": NOW, "rows": {}}, AP.AGY)[0] == AP.COULD_NOT_LOOK
    # gemini_lane.advice is that answer read by the lane (share() reads OK, LINE, UNMEASURED as Codex's door does)
    import codex_lane as CL
    assert CL.share(G_OK, "Gemini")[0] and not CL.share(G_LINE, "Gemini")[0]
    assert "Gemini's leave line" in CL.share({"state": "UNMEASURED", "why": "x"}, "Gemini")[1]
    assert GL.advice()["state"] == "UNMEASURED"       # a test child never reads the live plan


def _point(t):
    import account_plan as AP
    from datetime import datetime
    d = datetime.fromtimestamp(t, AP.TZ)
    return "%s %02d:%02d" % (AP.DAYS[d.weekday()].capitalize(), d.hour, d.minute)


def main():
    tests = (t_a_gemini_run_requires_a_gemini_model, t_live_model_list_controls_admission,
             t_a_fresh_read_returns_one_verified_record,
             t_one_gemini_account_has_unmeasured_allowance,
             t_agy_claude_model_is_admitted_and_booked_to_its_own_pool,
             t_an_easy_ticket_goes_to_gemini_first_while_its_line_has_room,
             t_an_easy_ticket_takes_todays_route_when_gemini_has_no_room,
             t_a_hard_ticket_never_goes_to_gemini, t_an_ordered_ticket_keeps_its_order,
             t_the_switch_off_restores_todays_routes, t_fresh_reads_take_gemini_line_and_slots,
             t_two_failed_gemini_tries_hand_the_ticket_to_opus, t_gemini_pacing_is_the_account_plans_leave_line)
    try:
        for test in tests:
            test()
            print("PASS", test.__name__)
    finally:
        shutil.rmtree(_TMP, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
