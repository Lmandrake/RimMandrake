#!/usr/bin/env python3
"""Offline acceptance for the fresh read beside its run."""
import contextlib
import hashlib
import io
import json
import os
import shutil
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import fresh_reader as FR
import codex_advice


class ReaderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name, "repo")
        self.root.mkdir()
        self.store = Path(self.temp.name, "records")
        self.git("init", "-q")
        self.git("config", "user.email", "test@example.net")
        self.git("config", "user.name", "Test")
        for path, data in {
            "code.py": "print('fixed')",
            "selftest_example.py": "assert True",
            "boundary.md": "Code: `code.py`",
            "maker-notes": "THE PRIOR VERDICT AND DIFF",
        }.items():
            (self.root / path).write_text(data)
        self.git("add", ".")
        self.git("commit", "-qm", "The maker's rationale")
        self.sha = self.git("rev-parse", "HEAD")
        self.git("update-ref", "refs/remotes/origin/main", self.sha)
        self.paths = ["code.py", "selftest_example.py"]
        self.module = FR.beside
        advice = patch.object(codex_advice, "advice", return_value={"state": "OK"})
        advice.start()
        self.addCleanup(advice.stop)
        self.inputs = patch.object(self.module, "page_inputs", return_value={"code.py": ["boundary.md", self.paths[1]]})
        self.inputs.start()
        self.addCleanup(self.inputs.stop)

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root, text=True).strip()

    def read(self, reader, repair=None):
        return self.module.read_fix(self.root, self.store, self.sha, self.paths, reader, repair=repair)

    def test_a_packet_over_the_input_cap_leaves_out_supporting_tests_largest_first(self):
        # 2026-12-03: the read of maturation_autonomy.py at 7afcbe5fc0fb sent 1,416,985 characters and Codex refused
        # every one (input_too_large, max 1,048,576): the read could not look at all
        files = {"code.py": "print('fixed')", "boundary.md": "Code: `code.py`", "selftest_big.py": "x" * 900,
                 "selftest_mid.py": "y" * 300, "selftest_small.py": "z" * 10}
        for rel, text in files.items():
            (self.root / rel).write_text(text)
        self.git("add", ".")
        self.git("commit", "-qm", "big tests")
        sha = self.git("rev-parse", "HEAD")
        supporting = {"code.py": ["boundary.md", "selftest_big.py", "selftest_mid.py", "selftest_small.py"]}
        with patch.object(self.module, "page_inputs", return_value=supporting), \
                patch.object(self.module, "PACKET_MAX_CHARS", 1000):
            packet = self.module.build_packet(self.root, sha, ["code.py"])
            self.assertLessEqual(len(json.dumps(packet)), 1000)
            self.assertEqual(sorted(packet.get("omitted") or ()), ["selftest_big.py"])
            for kept in ("code.py", "boundary.md", "selftest_mid.py", "selftest_small.py"):
                self.assertIn(kept, packet["files"])
        with patch.object(self.module, "page_inputs", return_value=supporting), \
                patch.object(self.module, "PACKET_MAX_CHARS", 40):
            with self.assertRaises(self.module.CouldNotLook) as raised:
                self.module.build_packet(self.root, sha, ["code.py"])
            self.assertIn("input cap", str(raised.exception))

        (self.root / "code.py").write_text("x" * 1200)
        self.git("add", "code.py")
        self.git("commit", "-qm", "oversized requested file")
        sha = self.git("rev-parse", "HEAD")
        with patch.object(self.module, "page_inputs", return_value={"code.py": ["boundary.md"]}), \
                patch.object(self.module, "PACKET_MAX_CHARS", 1000):
            with self.assertRaisesRegex(self.module.CouldNotLook, r"1[2-9][0-9]{2} characters.*input cap of 1000"):
                self.module.build_packet(self.root, sha, ["code.py"])

    def test_the_input_cap_never_drops_a_boundary_page(self):
        page = "boundary.md"
        (self.root / page).write_text("Code: `code.py`\n" + "The promise. " * 100)
        self.git("add", page)
        self.git("commit", "-qm", "Oversized boundary page")
        sha = self.git("rev-parse", "HEAD")
        with patch.object(self.module, "PACKET_MAX_CHARS", 1000), \
                patch.object(self.module, "page_inputs", return_value={"code.py": []}):
            self.module.build_packet(self.root, sha, ["code.py"])
        with patch.object(self.module, "PACKET_MAX_CHARS", 1000), \
                patch.object(self.module, "page_inputs", return_value={"code.py": [page]}):
            with self.assertRaisesRegex(self.module.CouldNotLook, r"1[0-9]{3} characters.*input cap of 1000"):
                self.module.build_packet(self.root, sha, ["code.py"])

    def test_pages_are_selected_at_the_fix_commit(self):
        page = "design/specs/fixture/boundary.md"
        row = "src/RimMandrake/Utils/boundary_pages.d/fixture.json"
        for rel, value in (
            (page, "Code: `code.py`. The committed promise."),
            (row, json.dumps({"page": page, "tests": "selftest_example.py"})),
        ):
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(value)
        self.git("add", page, row)
        self.git("commit", "-qm", "Name the promise and the test")
        sha = self.git("rev-parse", "HEAD")
        (self.root / page).write_text("THE PRIOR VERDICT")
        (self.root / row).unlink()
        self.inputs.stop()
        packet = self.module.build_packet(self.root, sha, ["code.py"])
        self.assertEqual(packet["inputs"]["code.py"], [page, "selftest_example.py"])
        self.assertIn("The committed promise", packet["files"][page])
        self.assertNotIn("THE PRIOR VERDICT", json.dumps(packet))

    def test_packet_reuses_its_page_reads(self):
        page = "design/specs/fixture/boundary.md"
        row = "src/RimMandrake/Utils/boundary_pages.d/fixture.json"
        text = "Code: `code.py`. The committed promise."
        for rel, value in ((page, text), (row, json.dumps({"page": page, "tests": "selftest_example.py"}))):
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(value)
        self.git("add", page, row)
        self.git("commit", "-qm", "Name the page and test")
        sha = self.git("rev-parse", "HEAD")
        (self.root / page).write_text("unpublished page edit")
        self.inputs.stop()
        actual = self.module.source_text
        counts = {}

        def read(*args):
            counts[args[2]] = counts.get(args[2], 0) + 1
            return actual(*args)

        for requested in (["code.py"], ["code.py", page]):
            counts.clear()
            with patch.object(self.module, "source_text", side_effect=read):
                packet = self.module.build_packet(self.root, sha, requested)
            expected_inputs = {"code.py": [page, "selftest_example.py"]}
            if page in requested:
                expected_inputs[page] = []
            self.assertEqual(packet, {"requested": requested, "inputs": expected_inputs, "files": {
                "code.py": "print('fixed')", page: text, "selftest_example.py": "assert True"}})
            self.assertLessEqual(counts[page], 1, counts)

    def test_the_packet_contains_only_review_inputs(self):
        (self.root / self.paths[0]).write_text("unpublished edit")

        def reader(packet):
            self.assertEqual(packet["files"], {
                "code.py": "print('fixed')",
                "selftest_example.py": "assert True",
                "boundary.md": "Code: `code.py`",
            })
            self.assertNotIn(self.sha, json.dumps(packet))
            return "new-reader", {path: {"decision": "PASS"} for path in self.paths}

        self.read(reader)

    def test_the_mod_packet_contains_no_result_or_lock_history(self):
        version = self.root / "design/concepts/Fake/version"
        version.mkdir(parents=True)
        table = "design/concepts/Fake/version/test_table.json"
        locked = "design/concepts/Fake/version/locked_bars.json"
        (self.root / table).write_text(json.dumps({"tests": {"T": {
            "bar": "B", "file": "selftest_example.py", "reads": ["code.py"],
            "runs_today": {"verdict": "THE PRIOR VERDICT"}
        }}, "bars": [{"id": "B", "decides": ["T"], "supports": [], "offline_green_today": "THE PRIOR VERDICT"}],
            "stages": {"offline": "THE PRIOR VERDICT"}}))
        (self.root / locked).write_text(json.dumps({"ids": ["B"], "history": ["THE PRIOR VERDICT"]}))
        self.git("add", "design")
        self.git("commit", "-qm", "Add the contract")
        sha = self.git("rev-parse", "HEAD")
        with patch.object(self.module, "page_inputs", return_value={"code.py": [locked, table]}):
            packet = self.module.build_packet(self.root, sha, ["code.py"])
        self.assertNotIn("THE PRIOR VERDICT", json.dumps(packet))
        self.assertIn("selftest_example.py", packet["files"])
        self.assertIn(locked, packet["files"])
        self.assertIn(table, packet["files"])
        self.assertEqual(json.loads(packet["files"][locked])["ids"], ["B"])
        definition = json.loads(packet["files"][table])["tests"]["T"]
        self.assertEqual(definition["bar"], "B")
        self.assertEqual(definition["file"], "selftest_example.py")
        # The cut is named in the file and keeps the bars' map: given a table with no `bars` under the real path, two
        # readers of WreckedMachines' range adapter (2026-12-13/14) wrote a FIX 'test_table.json has no bars key'.
        cut = json.loads(packet["files"][table])
        self.assertEqual(cut["bars"], [{"id": "B", "decides": ["T"], "supports": []}])
        self.assertIn("stages", cut["_cut"])
        self.assertIn("cut", cut["_cut"])

    def test_the_command_reads_beside_any_provider(self):
        for maker in ("claude", "codex", "gemini"):
            seen = []
            with patch.dict(os.environ, {"RM_FIXING_PROVIDER": maker}), \
                    patch.object(FR, "REPO", str(self.root)), \
                    patch.object(self.module, "record_store", return_value=self.store), \
                    patch.object(self.module, "check_stops"), \
                    patch.object(self.module, "read_fix", side_effect=lambda *a, **k: seen.append("read")), \
                    patch.object(FR, "flag_kind", return_value=None), \
                    patch.object(FR, "reader_tickets", side_effect=AssertionError("a fresh read touched the queue")):
                with contextlib.redirect_stdout(io.StringIO()):
                    command = "file" if maker == "claude" else "read"
                    self.assertEqual(FR.main([command, "--fix", self.sha, *self.paths]), 0)
            self.assertEqual(seen, ["read"])

    def test_every_codex_call_of_the_reader_names_the_readers_model(self):
        # 2026-12-20: the repair (`codex exec resume`) passed no -m, so Codex ran it on its CLI default (GPT-6.3 Astra,
        # a model too strong for review) while the blind read and the fork ran on the role's Sol. The user's words:
        # "Likely through a default." Every argv of codex_call carries -m with the role's model, on all three paths.
        seen = []
        events = "\n".join(json.dumps(e) for e in (
            {"type": "thread.started", "thread_id": "session-new"},
            {"type": "item.completed", "item": {"type": "agent_message", "text": "READY"}}))

        def run(argv, **kw):
            seen.append(argv)
            return subprocess.CompletedProcess(argv, 0, stdout=events, stderr="")

        with patch.object(codex_advice, "gate", return_value=0), patch.object(self.module.subprocess, "run", side_effect=run), \
                patch.object(self.module, "_reader_model", return_value="gpt-test-sol"):
            self.module.codex_call(self.root, "p")
            self.module.codex_call(self.root, "p", fork="prepared")
            self.module.codex_call(self.root, "p", resume="independent-session")
        self.assertEqual(len(seen), 3)
        for argv in seen:
            self.assertIn("-m", argv, argv)
            self.assertEqual(argv[argv.index("-m") + 1], "gpt-test-sol", argv)

    def _gemini_route_cases(self, *classes):
        """The Gemini route's promises are checked by Utils/selftest_fresh_reader_gemini_route.py; each page promise of the
        route has its named test here, which runs those cases."""
        import importlib
        import sys
        utils = str(Path(__file__).resolve().parent.parent / "Utils")
        if utils not in sys.path:
            sys.path.insert(0, utils)
        mod = importlib.import_module("selftest_fresh_reader_gemini_route")
        suite = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromTestCase(getattr(mod, c)) for c in classes)
        result = unittest.TextTestRunner(stream=io.StringIO()).run(suite)
        self.assertTrue(result.wasSuccessful(), "; ".join(str(f[0]) for f in result.failures + result.errors))

    def _claude_route_cases(self, *classes):
        """The Claude reader's promises are checked by Utils/selftest_fresh_reader_claude_route.py; each page promise of the
        Claude route has its named test here, which runs those cases."""
        import importlib
        import sys
        utils = str(Path(__file__).resolve().parent.parent / "Utils")
        if utils not in sys.path:
            sys.path.insert(0, utils)
        mod = importlib.import_module("selftest_fresh_reader_claude_route")
        suite = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromTestCase(getattr(mod, c)) for c in classes)
        result = unittest.TextTestRunner(stream=io.StringIO()).run(suite)
        self.assertTrue(result.wasSuccessful(), "; ".join(str(f[0]) for f in result.failures + result.errors))

    def test_when_codex_and_gemini_cannot_look_claude_reads(self):
        self._claude_route_cases("RouteCases", "RealRouter", "TweakKeepsItsOwnClaudeReader")

    def test_the_claude_reader_keeps_the_read_blind(self):
        self._claude_route_cases("ClaudeTransport")

    def test_the_claude_reader_runs_on_the_machine_the_router_names(self):
        self._claude_route_cases("RealRouter", "ClaudeTransport")

    def test_the_claude_repair_resumes_the_claude_session(self):
        self._claude_route_cases("ClaudeRepair")

    def test_the_read_goes_to_the_other_reader_with_no_wait(self):
        self._gemini_route_cases("RouteCases")

    def test_a_sealed_record_names_the_provider_and_model_that_read(self):
        self._gemini_route_cases("RouteCases")

    def test_the_repair_goes_back_to_the_reader_that_sealed(self):
        self._gemini_route_cases("RepairGoesToTheReader", "GeminiRepair")

    def test_the_gemini_reader_runs_where_agy_is(self):
        self._gemini_route_cases("GeminiTransport", "GeminiRepair", "GeminiPatchBack", "GeminiChoices")

    def test_the_gemini_read_and_the_repair_begin_with_a_title(self):
        """The read's own cases (whole and spilled) are in the Gemini route's tests; here, the prompt every provider's
        repair shares: a title line, then the instructions unchanged."""
        self._gemini_route_cases("GeminiTransport")
        findings = {"src/account_resets.py": {"decision": "FIX"}, "b.py": {"decision": "FIX"}, "c.py": {"decision": "FIX"}}
        title, _, rest = self.module.repair_prompt("/repo", self.sha, findings, None).partition("\n")
        self.assertEqual(title, "Code check, repairs: account_resets.py and 2 more")
        self.assertTrue(rest.startswith("Your judgment is sealed. Repair only your sealed findings now in /repo.\n"), rest)

    def test_every_sealed_caller_gets_the_gemini_route(self):
        self._gemini_route_cases("SealedCallers")

    def test_flagged_files_are_skipped(self):
        flags = {"code.py": "older", "selftest_example.py": "present"}
        unflagged = "other.py"
        for eligible in ([], [unflagged]):
            with self.subTest(eligible=eligible), \
                    patch.object(FR, "flag_kind", side_effect=flags.get), \
                    patch.object(self.module, "record_store", return_value=self.store), \
                    patch.object(self.module, "check_stops") as check_stops, \
                    patch.object(self.module, "read_fix") as read_fix, \
                    contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(FR.read_published(self.root, self.sha, [*flags, *eligible]), 0)
                if eligible:
                    check_stops.assert_called_once_with(eligible, hand=None)
                    read_fix.assert_called_once()
                    self.assertEqual(read_fix.call_args.args[3], eligible)
                else:
                    check_stops.assert_not_called()
                    read_fix.assert_not_called()

    def test_the_order_check_stops_resolved_reaches_the_router(self):
        # A launched run carries its ordered fix from its launch (no --ordered): check_stops resolves it, and the router
        # must see the same order, or it refuses the read as held by the mod's pipe off (item
        # RIMMANDRAKE_FIX_ROUTER_REFUSES_ORDERED_READ_ON_OFF_MOD).
        order = {"why": "the owner ordered it", "by": "conductor", "mods": ["Pyrelands"], "unit": "rm-x"}
        for gate, hand, want in (({"order": order, "passed": ["mod:Pyrelands"], "act": "ct_9"}, None, order),
                                 ({"order": order, "passed": [], "act": None}, None, order),
                                 (None, None, None), (None, "a hand why", None)):
            with self.subTest(gate=gate, hand=hand), \
                    patch.object(FR, "flag_kind", return_value=None), \
                    patch.object(self.module, "record_store", return_value=self.store), \
                    patch.object(self.module, "check_stops", return_value=gate), \
                    patch.object(FR, "route_fresh_read", return_value={"provider": "Codex"}) as route, \
                    patch.object(self.module, "read_fix"), \
                    contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(FR.read_published(self.root, self.sha, self.paths, hand=hand), 0)
                self.assertEqual(route.call_args.kwargs.get("order"), want)
                self.assertEqual(route.call_args.kwargs.get("hand"), hand)

    def test_a_fix_cannot_be_read_in_its_maker_session(self):
        self.git("commit", "--allow-empty", "-qm", "Fix", "-m", "Made-in-session: writer")
        self.sha = self.git("rev-parse", "HEAD")
        self.git("update-ref", "refs/remotes/origin/main", self.sha)
        with self.assertRaises(self.module.CouldNotLook):
            self.read(lambda _: ("writer", {p: {"decision": "PASS"} for p in self.paths}))
        self.assertFalse(self.module.completed(self.store, self.sha, self.paths))

    def test_only_a_sealed_decision_counts(self):
        with self.assertRaises(self.module.CouldNotLook):
            self.read(lambda _: ("new-reader", {"code.py": {"decision": "PASS"}}))
        self.assertFalse(self.module.completed(self.store, self.sha, self.paths))
        self.read(lambda _: ("new-reader", {p: {"decision": "PASS"} for p in self.paths}))
        self.assertTrue(self.module.completed(self.store, self.sha, self.paths))
        record = next(self.store.joinpath(self.sha).glob("*.json"))
        amended = json.loads(record.read_text())
        amended["session"] = "the-maker"
        record.write_text(json.dumps(amended))
        self.assertFalse(self.module.completed(self.store, self.sha, self.paths))

    def test_a_case_and_repair_given_as_lists_are_read_as_one_text(self):
        """A reader that answers a case or a repair as a list of sentences is a fault of form: the gate joins the
        list and seals the finding. An empty list or a list with an empty or non-text item stays CouldNotLook."""
        verdict = self.module.normalize_verdict(["code.py"], "new-reader", {"code.py": {
            "decision": "FIX", "case": ["input a gives b", "input c gives d"], "repair": ["Use e"]}})
        self.assertEqual(verdict["code.py"]["case"], "input a gives b; input c gives d")
        self.assertEqual(verdict["code.py"]["repair"], "Use e")
        for bad in ([], [""], ["x", 3], None, "  "):
            with self.assertRaises(self.module.CouldNotLook):
                self.module.normalize_verdict(["code.py"], "new-reader", {"code.py": {
                    "decision": "TEST GAP", "case": bad, "repair": "Use e"}})

    def test_a_second_fix_ends_the_read(self):
        decisions = {
            "code.py": {"decision": "FIX", "case": "This input gives the wrong result", "repair": "Use the right value"},
            "selftest_example.py": {"decision": "PASS"},
        }
        sessions = []
        repairs = []

        def resume(_, prompt, *, resume, name=None):
            sessions.append(resume)
            self.assertEqual(name, f"Fresh read repair: code.py for fix {self.sha[:7]}")
            self.assertIn("Your judgment is sealed.", prompt)
            self.assertIn("do not", prompt.lower())
            fixed = "print('reader repair')"
            (self.root / "code.py").write_text(fixed)
            flag = self.root / "infrastructure/state/code_review/flags/BENCH.jsonl"
            flag.parent.mkdir(parents=True)
            flag.write_text(json.dumps({"path": "code.py", "event": "flag",
                                        "sha256": hashlib.sha256(fixed.encode()).hexdigest()}) + "\n")
            (self.root / "selftest_example.py").write_text("assert 'reader repair'")
            self.git("add", "code.py", "selftest_example.py", str(flag))
            self.git("commit", "-qm", "Repair and flag", "-m", f"Made-in-session: {resume}")
            repair_sha = self.git("rev-parse", "HEAD")
            self.git("update-ref", "refs/remotes/origin/main", repair_sha)
            repairs.append(repair_sha)
            return resume, repair_sha

        with self.assertRaises(self.module.CouldNotLook):
            self.read(lambda _: ("independent-session", decisions))
        self.assertFalse(self.module.completed(self.store, self.sha, self.paths))
        with patch.object(self.module, "check_stops"), patch.object(self.module, "codex_call", side_effect=resume):
            self.read(lambda _: self.fail("a sealed finding was read again"),
                      repair=lambda records: self.module.repair_with_codex(self.root, self.store, records))
        self.assertTrue(self.module.completed(self.store, self.sha, self.paths))
        self.read(lambda _: self.fail("a completed file was read again"))
        self.assertEqual(sessions, ["independent-session"])
        self.assertTrue(self.module.completed(self.store, repairs[0], self.paths))
        import new_machinery_review
        with patch.object(self.module, "record_store", return_value=self.store):
            self.assertTrue(FR.current_completed(self.root, self.paths[1]))
            self.assertEqual(new_machinery_review.main(["holds", self.paths[1]], root=self.root), 0)
            (self.root / self.paths[1]).write_text("assert 'unpublished edit'")
            self.assertFalse(FR.current_completed(self.root, self.paths[1]))

    def test_repair_coverage_skips_only_covered_paths(self):
        code, test = self.paths
        directory = self.store / self.sha
        seal = "a" * 64
        self.module.write_record(directory / ("covered-" + seal + ".json"), {
            "decision_seal": seal, "repair_commit": self.sha, "paths": [test],
        })
        self.assertTrue(self.module.completed(self.store, self.sha, [test]))

        def reader(packet):
            self.assertEqual(packet["requested"], [code])
            return "new-reader", {code: {"decision": "PASS"}}

        self.read(reader)
        self.assertTrue(self.module.completed(self.store, self.sha, self.paths))

    def test_repair_receipt_must_match_its_decision(self):
        code = self.paths[0]
        verdict = {p: {"decision": "PASS"} for p in self.paths}
        verdict[code] = {"decision": "FIX", "case": "wrong output", "repair": "correct output"}
        with self.assertRaisesRegex(self.module.CouldNotLook, "sealed finding"):
            self.read(lambda _: ("new-reader", verdict))
        record_path, = (self.store / self.sha).glob("*.json")
        other = self.module.write_record(self.store / "other.json", {
            "commit": self.sha, "session": "another-reader", "decisions": verdict,
        })
        self.git("commit", "--allow-empty", "-qm", "Publish a repair")
        repair_sha = self.git("rev-parse", "HEAD")
        self.git("update-ref", "refs/remotes/origin/main", repair_sha)
        self.module.write_record(record_path.with_suffix(".repair.json"), {
            "decision_seal": other["seal_sha256"], "repair_commit": repair_sha,
        })
        self.assertFalse(self.module.completed(self.store, self.sha, [code]))

    def test_a_finding_repaired_in_a_shared_file_leaves_its_own_file_unchanged(self):
        # 2026-12-04 (RIMMANDRAKE_GUARD_TESTS_NAME_THEIR_PART_NOT_A_WHOLE_UNIT): a hook's finding was repaired in the
        # guard module that the hook calls; the hook's bytes stayed, and the read ended COULD NOT LOOK on every rerun
        flag = "infrastructure/state/code_review/flags/BENCH.jsonl"
        (self.root / "hook.py").write_text("import code")
        self.git("add", "hook.py")
        self.git("commit", "-qm", "the hook")
        fixed = "print('fixed in the shared code')"
        (self.root / "code.py").write_text(fixed)
        (self.root / flag).parent.mkdir(parents=True)
        (self.root / flag).write_text(json.dumps({"path": "code.py", "event": "flag",
                                                  "sha256": hashlib.sha256(fixed.encode()).hexdigest()}) + "\n")
        self.git("add", "code.py", flag)
        self.git("commit", "-qm", "repair both findings in code.py")
        landed = self.git("rev-parse", "HEAD")
        self.module.verify_published_flags(self.root, landed, ["hook.py", "code.py"], [])

    def test_a_finding_repaired_in_a_file_outside_the_findings_ends_the_read(self):
        # 2026-12-04 (RIMMANDRAKE_SEAL_FRESH_READ_WHEN_REPAIR_LANDS_IN_ANOTHER_FILE): the reader of 60660505ce07 decided
        # WallFaceLift.cs FIX because the statics census failed on it, and repaired the census (no finding of the read,
        # flagged); WallFaceLift.cs stayed, and the read ended COULD NOT LOOK on every rerun
        flag = "infrastructure/state/code_review/flags/BENCH.jsonl"
        (self.root / "lift.cs").write_text("static Func<int> f;")
        (self.root / "census.py").write_text("ALLOWED = []")
        self.git("add", "lift.cs", "census.py")
        self.git("commit", "-qm", "the read")
        base = self.git("rev-parse", "HEAD")
        fixed = "ALLOWED = ['lift.cs: f']"
        (self.root / "census.py").write_text(fixed)
        self.git("add", "census.py")
        self.git("commit", "-qm", "repair without its flag")
        unflagged = self.git("rev-parse", "HEAD")
        with self.assertRaisesRegex(self.module.CouldNotLook, "missing a changed file or its published flag: lift.cs"):
            self.module.verify_published_flags(self.root, unflagged, ["lift.cs"], [])
        (self.root / flag).parent.mkdir(parents=True)
        (self.root / flag).write_text(json.dumps({"path": "census.py", "event": "flag",
                                                  "sha256": hashlib.sha256(b"stale bytes").hexdigest()}) + "\n")
        self.git("add", flag)
        self.git("commit", "-qm", "a flag of other bytes")
        stale = self.git("rev-parse", "HEAD")
        with self.assertRaisesRegex(self.module.CouldNotLook, "missing a changed file or its published flag: lift.cs"):
            self.module.verify_published_flags(self.root, stale, ["lift.cs"], [])
        self.git("reset", "-q", "--hard", base)
        (self.root / "census.py").write_text(fixed)
        (self.root / flag).parent.mkdir(parents=True, exist_ok=True)
        (self.root / flag).write_text(json.dumps({"path": "census.py", "event": "flag",
                                                  "sha256": hashlib.sha256(fixed.encode()).hexdigest()}) + "\n")
        self.git("add", "census.py", flag)
        self.git("commit", "-qm", "repair the census, flagged")
        landed = self.git("rev-parse", "HEAD")
        self.module.verify_published_flags(self.root, landed, ["lift.cs"], [])
        self.git("reset", "-q", "--hard", base)
        made = "def census(): return []"
        (self.root / "census_rule.py").write_text(made)
        (self.root / flag).parent.mkdir(parents=True, exist_ok=True)
        (self.root / flag).write_text(json.dumps({"path": "census_rule.py", "event": "flag",
                                                  "sha256": hashlib.sha256(made.encode()).hexdigest()}) + "\n")
        self.git("add", "census_rule.py", flag)
        self.git("commit", "-qm", "repair in a new file, flagged")
        self.module.verify_published_flags(self.root, self.git("rev-parse", "HEAD"), ["lift.cs"], [])

    def test_a_flag_of_the_readers_bytes_holds_when_a_peer_landed_first(self):
        # 2026-12-05 (OPS_MATURATION_IDLE_ADVANCING_MOD_CBFQ_PJIH): the reader of 7ceda05c16 repaired and flagged
        # work_starters.py; a peer's commit on the same file landed first, ./publish rebased the repair onto it, and
        # the flag (of the bytes the reader saw) no longer matched the landed bytes: the read ended COULD NOT LOOK
        flag = "infrastructure/state/code_review/flags/BENCH.jsonl"
        lines = ["line %d" % i for i in range(40)]
        (self.root / "census.py").write_text("\n".join(lines) + "\n")
        self.git("add", "census.py")
        self.git("commit", "-qm", "the read")
        base = self.git("rev-parse", "HEAD")
        peer = list(lines)
        peer[2] = "peer entry"
        (self.root / "census.py").write_text("\n".join(peer) + "\n")
        self.git("add", "census.py")
        self.git("commit", "-qm", "a peer lands first")
        seen = list(lines)
        seen[30] = "reader repair"
        landed_text = list(peer)
        landed_text[30] = "reader repair"
        (self.root / "census.py").write_text("\n".join(landed_text) + "\n")
        (self.root / flag).parent.mkdir(parents=True)
        (self.root / flag).write_text(json.dumps({"path": "census.py", "event": "flag", "sha256": hashlib.sha256(
            ("\n".join(seen) + "\n").encode()).hexdigest()}) + "\n")
        self.git("add", "census.py", flag)
        self.git("commit", "-qm", "the repair, rebased onto the peer")
        landed = self.git("rev-parse", "HEAD")
        self.module.verify_published_flags(self.root, landed, ["census.py"], [], base=base)
        with self.assertRaisesRegex(self.module.CouldNotLook, "missing a changed file or its published flag"):
            self.module.verify_published_flags(self.root, landed, ["census.py"], [])
        other = list(lines)
        other[30] = "some other repair"
        (self.root / flag).write_text(json.dumps({"path": "census.py", "event": "flag", "sha256": hashlib.sha256(
            ("\n".join(other) + "\n").encode()).hexdigest()}) + "\n")
        self.git("add", flag)
        self.git("commit", "--amend", "-qm", "a flag of bytes no reader saw")
        with self.assertRaisesRegex(self.module.CouldNotLook, "missing a changed file or its published flag"):
            self.module.verify_published_flags(self.root, self.git("rev-parse", "HEAD"), ["census.py"], [], base=base)

    def test_a_later_flag_receipt_links_a_repair_landed_after_the_read(self):
        base = self.sha
        fixed = "print('reader repair landed with the parent work')"
        (self.root / "code.py").write_text(fixed)
        self.git("add", "code.py")
        self.git("commit", "-qm", "land the reader repair before its flag")
        repair = self.git("rev-parse", "HEAD")
        flag = self.root / "infrastructure/state/code_review/flags/BENCH.jsonl"
        flag.parent.mkdir(parents=True)
        flag.write_text(json.dumps({"path": "code.py", "event": "flag",
                                    "sha256": hashlib.sha256(fixed.encode()).hexdigest()}) + "\n")
        self.git("add", str(flag.relative_to(self.root)))
        self.git("commit", "-qm", "publish the exact-byte flag receipt separately")
        receipt = self.git("rev-parse", "HEAD")
        self.module.verify_published_flags(self.root, receipt, ["code.py"], [], base=base)
        # A receipt alone proves no code change when no read base was supplied.
        with self.assertRaisesRegex(self.module.CouldNotLook, "missing a changed file or its published flag"):
            self.module.verify_published_flags(self.root, receipt, ["code.py"], [])
        # An arbitrary new flag cannot turn bytes unchanged since the read into a repair.
        with self.assertRaisesRegex(self.module.CouldNotLook, "missing a changed file or its published flag"):
            self.module.verify_published_flags(self.root, receipt, ["code.py"], [], base=repair)
        with flag.open("a") as output:
            output.write(json.dumps({"path": "code.py", "event": "flag",
                                     "sha256": hashlib.sha256(b"older or different bytes").hexdigest()}) + "\n")
        self.git("add", str(flag.relative_to(self.root)))
        self.git("commit", "-qm", "a later flag names other bytes")
        with self.assertRaisesRegex(self.module.CouldNotLook, "missing a changed file or its published flag"):
            self.module.verify_published_flags(self.root, self.git("rev-parse", "HEAD"), ["code.py"], [], base=base)

    def test_a_gap_keeps_its_file_unflagged(self):
        flag = "infrastructure/state/code_review/flags/BENCH.jsonl"
        (self.root / flag).parent.mkdir(parents=True)
        (self.root / "selftest_example.py").write_text("assert True, 'exercise the promise'")
        self.git("add", "selftest_example.py")
        self.git("commit", "-qm", "Cover the gap")
        self.module.verify_published_flags(self.root, self.git("rev-parse", "HEAD"), [], ["code.py"])
        (self.root / flag).write_text(json.dumps({"path": "code.py", "event": "flag"}) + "\n")
        self.git("add", flag)
        self.git("commit", "-qm", "The gap must not be flagged")
        with self.assertRaisesRegex(self.module.CouldNotLook, "must stay unflagged"):
            self.module.verify_published_flags(self.root, self.git("rev-parse", "HEAD"), [], ["code.py"])

    def test_a_gap_repair_demonstrates_red_before_publishing(self):
        code, test = self.paths
        source = self.root / code
        test_file = self.root / test
        original = source.read_text()
        session = "independent-session"
        verdict = {
            code: {"decision": "TEST GAP", "case": "A wrong printed value passes",
                   "repair": "Assert that code.py prints fixed"},
            test: {"decision": "PASS"},
        }

        def run_test():
            return subprocess.run(["python3", test], cwd=self.root, capture_output=True, text=True)

        def resume(_, prompt, *, resume, name=None):
            self.assertEqual(resume, session)
            self.assertIn("show red on a planted fault and green on the real code", prompt)
            self.assertEqual(run_test().returncode, 0)
            source.write_text("print('wrong')")
            try:
                red = run_test()
            finally:
                source.write_text(original)
            if red.returncode == 0:
                raise self.module.CouldNotLook("the proposed test stayed green on the planted fault")
            self.assertIn("AssertionError", red.stderr)
            self.git("add", test)
            self.git("commit", "-qm", "Cover the printed value", "-m", f"Made-in-session: {resume}")
            landed = self.git("rev-parse", "HEAD")
            self.git("update-ref", "refs/remotes/origin/main", landed)
            return resume, landed

        def repair(records):
            return self.module.repair_with_codex(self.root, self.store, records)

        with patch.object(self.module, "check_stops"), patch.object(self.module, "codex_call", side_effect=resume):
            with self.assertRaisesRegex(self.module.CouldNotLook, "stayed green"):
                self.read(lambda _: (session, verdict), repair=repair)
            self.assertFalse(self.module.completed(self.store, self.sha, self.paths))
            self.assertEqual(self.git("rev-parse", "refs/remotes/origin/main"), self.sha)

            test_file.write_text("import subprocess\nassert subprocess.check_output(['python3', 'code.py']).strip() == b'fixed'\n")
            self.read(lambda _: self.fail("the sealed gap was read again"), repair=repair)
        self.assertTrue(self.module.completed(self.store, self.sha, self.paths))
        self.assertEqual(self.git("diff", "--name-only", self.sha, "HEAD"), test)

    def test_a_repair_keeps_the_callers_branch_and_unpublished_commit(self):
        # 2026-12-03: the reader branched from origin in the caller's clone and ./publish reset that branch; the
        # caller's polish commit, made after its last publish, dropped out of HEAD and the clone stayed on sealed-*
        code, test = self.paths
        branch = self.git("rev-parse", "--abbrev-ref", "HEAD")
        (self.root / "notes.txt").write_text("caller polish")
        self.git("add", "notes.txt")
        self.git("commit", "-qm", "polish: the caller's own unpublished commit")
        (self.root / "followup.txt").write_text("caller follow-up")
        self.git("add", "followup.txt")
        self.git("commit", "-qm", "polish: caller follow-up")
        mine = self.git("rev-parse", "HEAD")
        session = "independent-session"
        verdict = {code: {"decision": "TEST GAP", "case": "A wrong printed value passes",
                          "repair": "Assert that code.py prints fixed"}, test: {"decision": "PASS"}}

        def resume(_, prompt, *, resume, name=None):
            self.git("checkout", "-q", "-b", "sealed-gap", self.sha)
            (self.root / test).write_text("assert open('code.py').read() == \"print('fixed')\"\n")
            self.git("add", test)
            self.git("commit", "-qm", "Cover the printed value", "-m", f"Made-in-session: {resume}")
            landed = self.git("rev-parse", "HEAD")
            self.git("update-ref", "refs/remotes/origin/main", landed)
            return resume, landed

        with patch.object(self.module, "check_stops"), patch.object(self.module, "codex_call", side_effect=resume):
            self.read(lambda _: (session, verdict),
                      repair=lambda records: self.module.repair_with_codex(self.root, self.store, records))
        landed = self.git("rev-parse", "refs/remotes/origin/main")
        self.assertEqual(self.git("rev-parse", "--abbrev-ref", "HEAD"), branch)
        self.assertEqual((self.root / "notes.txt").read_text(), "caller polish")
        self.assertEqual((self.root / "followup.txt").read_text(), "caller follow-up")
        self.assertEqual(self.git("rev-parse", "HEAD~2"), landed)
        self.assertEqual(self.git("log", "--reverse", "--format=%s", f"{landed}..HEAD").splitlines(), [
            "polish: the caller's own unpublished commit",
            "polish: caller follow-up",
        ])
        self.assertNotEqual(self.git("rev-parse", "HEAD"), mine)      # replayed on the repair, not left behind it

    def test_a_repair_keeps_dirty_caller_bytes_and_skips_landed_commits(self):
        # A caller's local commit can already be published under another sha. Trying to cherry-pick it again
        # stops as empty; checking back out across a live ledger append then fails after the repair has landed.
        ledger = "infrastructure/state/ledger/events/BENCH.jsonl"
        shard = self.root / ledger
        shard.parent.mkdir(parents=True)
        shard.write_text('{"id":"base"}\n')
        (self.root / ".gitattributes").write_text("infrastructure/state/ledger/events/*.jsonl merge=union\n")
        self.git("add", ledger, ".gitattributes")
        self.git("commit", "-qm", "Ledger baseline")
        self.sha = self.git("rev-parse", "HEAD")
        self.git("update-ref", "refs/remotes/origin/main", self.sha)
        branch = self.git("branch", "--show-current")
        (self.root / "notes.txt").write_text("caller polish\n")
        self.git("add", "notes.txt")
        self.git("commit", "-qm", "Caller unpublished form of landed polish")
        caller = self.git("rev-parse", "HEAD")
        session = "independent-session"
        code, test = self.paths
        verdict = {code: {"decision": "TEST GAP", "case": "A wrong value passes",
                          "repair": "Check the printed value"}, test: {"decision": "PASS"}}

        def resume(_, prompt, *, resume, name=None):
            self.git("checkout", "-q", "-b", "sealed-gap", self.sha)
            (self.root / "notes.txt").write_text("caller polish\n")
            self.git("add", "notes.txt")
            self.git("commit", "-qm", "Published form of caller polish")
            shard.write_text('{"id":"base"}\n{"id":"upstream"}\n')
            self.git("add", ledger)
            self.git("commit", "-qm", "A peer's ledger append")
            (self.root / test).write_text("assert open('code.py').read() == \"print('fixed')\"\n")
            self.git("add", test)
            self.git("commit", "-qm", "Cover the gap", "-m", f"Made-in-session: {resume}")
            landed = self.git("rev-parse", "HEAD")
            self.git("update-ref", "refs/remotes/origin/main", landed)
            with shard.open("a") as stream:
                stream.write('{"id":"caller-dirty"}\n')
            (self.root / "untracked.txt").write_bytes(b"untracked caller bytes\x00")
            return resume, landed

        with patch.object(self.module, "check_stops"), patch.object(self.module, "codex_call", side_effect=resume):
            self.read(lambda _: (session, verdict),
                      repair=lambda records: self.module.repair_with_codex(self.root, self.store, records))
        landed = self.git("rev-parse", "refs/remotes/origin/main")
        self.assertTrue(self.module.completed(self.store, self.sha, self.paths))
        self.assertEqual(self.git("branch", "--show-current"), branch)
        self.assertEqual(self.git("rev-parse", "HEAD"), landed)
        self.assertEqual((self.root / "notes.txt").read_text(), "caller polish\n")
        self.assertEqual(shard.read_text(), '{"id":"base"}\n{"id":"upstream"}\n{"id":"caller-dirty"}\n')
        self.assertEqual((self.root / "untracked.txt").read_bytes(), b"untracked caller bytes\x00")
        self.assertEqual(self.git("diff", "--cached", "--name-only"), "")
        self.assertEqual(self.git("rev-parse", branch), landed)
        self.assertNotEqual(caller, landed)
        for state in ("CHERRY_PICK_HEAD", "sequencer", "rebase-merge", "rebase-apply"):
            self.assertFalse((self.root / self.git("rev-parse", "--git-path", state)).exists())

    def test_a_repair_carries_dirty_ledger_past_unpublished_commits(self):
        ledger = self.root / "infrastructure/state/ledger/events/BENCH.jsonl"
        ledger.parent.mkdir(parents=True)
        ledger.write_text('{"id":"base"}\n')
        (self.root / ".gitattributes").write_text("infrastructure/state/ledger/events/*.jsonl merge=union\n")
        self.git("add", ".gitattributes", "infrastructure")
        self.git("commit", "-qm", "Ledger baseline")
        base = self.git("rev-parse", "HEAD")
        branch = self.git("branch", "--show-current")
        with ledger.open("a") as stream:
            stream.write('{"id":"caller-commit"}\n')
        self.git("add", "infrastructure")
        self.git("commit", "-qm", "Caller ledger commit")
        caller = self.git("rev-parse", "HEAD")
        self.git("checkout", "-qb", "reader", base)
        (self.root / "repair.txt").write_text("reader repair\n")
        self.git("add", "repair.txt")
        self.git("commit", "-qm", "Reader repair")
        landed = self.git("rev-parse", "HEAD")
        with ledger.open("a") as stream:
            stream.write('{"id":"live-dirty"}\n')
        (self.root / "code.py").write_bytes(b"caller dirty code\n")
        self.module.keep_caller(self.root, branch, caller, landed)
        self.assertEqual(self.git("branch", "--show-current"), branch)
        self.assertEqual(self.git("rev-parse", "HEAD^"), landed)
        self.assertEqual(self.git("log", "-1", "--format=%s"), "Caller ledger commit")
        self.assertEqual(ledger.read_text(), '{"id":"base"}\n{"id":"caller-commit"}\n{"id":"live-dirty"}\n')
        self.assertEqual((self.root / "code.py").read_bytes(), b"caller dirty code\n")
        self.assertEqual(self.git("diff", "--cached", "--name-only"), "")

    def test_a_repair_restores_detached_caller_without_touching_dirty_bytes(self):
        self.git("checkout", "-q", "--detach", self.sha)
        (self.root / "notes.txt").write_text("caller commit\n")
        self.git("add", "notes.txt")
        self.git("commit", "-qm", "Detached caller commit")
        caller = self.git("rev-parse", "HEAD")
        self.git("checkout", "-qb", "reader", self.sha)
        (self.root / "repair.txt").write_text("reader repair\n")
        self.git("add", "repair.txt")
        self.git("commit", "-qm", "Reader repair")
        landed = self.git("rev-parse", "HEAD")
        (self.root / "peer.txt").write_text("peer committed after the repair\n")
        self.git("add", "peer.txt")
        self.git("commit", "-qm", "Later peer commit")
        peer = self.git("rev-parse", "HEAD")
        (self.root / "code.py").write_bytes(b"caller dirty\x00")
        self.module.keep_caller(self.root, "HEAD", caller, landed)
        self.assertEqual(self.git("rev-parse", "--abbrev-ref", "HEAD"), "HEAD")
        self.assertEqual(self.git("rev-parse", "HEAD^"), peer)
        self.assertEqual((self.root / "peer.txt").read_text(), "peer committed after the repair\n")
        self.assertEqual((self.root / "code.py").read_bytes(), b"caller dirty\x00")
        self.assertEqual((self.root / "notes.txt").read_text(), "caller commit\n")

    def test_a_true_dirty_overlap_leaves_caller_ref_and_bytes_reachable(self):
        branch = self.git("branch", "--show-current")
        (self.root / "code.py").write_text("caller committed choice\n")
        self.git("add", "code.py")
        self.git("commit", "-qm", "Caller choice")
        caller = self.git("rev-parse", "HEAD")
        self.git("checkout", "-qb", "reader", self.sha)
        (self.root / "code.py").write_text("reader committed repair\n")
        self.git("add", "code.py")
        self.git("commit", "-qm", "Reader repair")
        landed = self.git("rev-parse", "HEAD")
        dirty = b"dirty third choice\n"
        (self.root / "code.py").write_bytes(dirty)
        with contextlib.redirect_stderr(io.StringIO()) as messages:
            self.module.keep_caller(self.root, branch, caller, landed)
        self.assertIn("clone stays where the repair left it", messages.getvalue())
        self.assertEqual(self.git("rev-parse", branch), caller)
        self.assertEqual(self.git("rev-parse", "HEAD"), landed)
        self.assertEqual(self.git("branch", "--show-current"), "reader")
        self.assertEqual((self.root / "code.py").read_bytes(), dirty)
        self.assertEqual(self.git("diff", "--cached", "--name-only"), "")

    def test_a_conflicting_replay_restores_the_callers_old_head(self):
        branch = self.git("branch", "--show-current")
        path = self.paths[0]
        source = self.root / path
        source.write_text("print('caller polish')\n")
        self.git("add", path)
        self.git("commit", "-qm", "Caller polish")
        caller_head = self.git("rev-parse", "HEAD")

        self.git("checkout", "-q", "-b", "sealed-fix", self.sha)
        source.write_text("print('reader repair')\n")
        self.git("add", path)
        self.git("commit", "-qm", "Reader repair")
        landed = self.git("rev-parse", "HEAD")
        self.git("update-ref", "refs/remotes/origin/main", landed)

        self.module.keep_caller(self.root, branch, caller_head, landed)

        self.assertEqual(self.git("rev-parse", "HEAD"), caller_head)
        self.assertEqual(self.git("branch", "--show-current"), branch)
        self.assertEqual(self.git("status", "--porcelain"), "")
        for state in ("CHERRY_PICK_HEAD", "sequencer", "rebase-merge", "rebase-apply"):
            with self.subTest(state=state):
                self.assertFalse((self.root / self.git("rev-parse", "--git-path", state)).exists())

    def test_an_answer_without_the_stamp_takes_the_stamped_published_repair(self):
        # 2026-12-02: the reader's ./publish was cut while it waited, so a rerun printed another run's head; the reader
        # answered that sha, and its own stamped repair, already published, was refused for "missing maker stamp"
        code, test = self.paths
        session = "independent-session"
        verdict = {code: {"decision": "TEST GAP", "case": "a gap", "repair": "cover it"}, test: {"decision": "PASS"}}

        def resume(_, prompt, *, resume, name=None):
            (self.root / test).write_text("assert True, 'covered'\n")
            self.git("add", test)
            self.git("commit", "-qm", "Cover the gap", "-m", f"Made-in-session: {resume}")
            self.git("commit", "--allow-empty", "-qm", "Another run's commit")
            other = self.git("rev-parse", "HEAD")
            self.git("update-ref", "refs/remotes/origin/main", other)
            return resume, other

        with patch.object(self.module, "check_stops"), patch.object(self.module, "codex_call", side_effect=resume):
            self.read(lambda _: (session, verdict),
                      repair=lambda records: self.module.repair_with_codex(self.root, self.store, records))
        self.assertTrue(self.module.completed(self.store, self.sha, self.paths))

    def test_a_hand_committed_repair_with_no_stamp_is_unstamped_repair(self):
        # 2026-12-13: the reader ran git commit itself (only a Co-Authored-By trailer), then ./publish landed that commit
        # as it was; the read named it and was refused for "missing maker stamp" every 60 s for 55 minutes
        code, test = self.paths
        session = "independent-session"
        verdict = {code: {"decision": "TEST GAP", "case": "a gap", "repair": "cover it"}, test: {"decision": "PASS"}}

        def resume(_, prompt, *, resume, name=None):
            (self.root / test).write_text("assert True, 'covered by hand'\n")
            self.git("add", test)
            self.git("commit", "-qm", "Cover the gap", "-m", "Co-Authored-By: a model <noreply@example.com>")
            mine = self.git("rev-parse", "HEAD")
            self.git("update-ref", "refs/remotes/origin/main", mine)
            return resume, mine

        with patch.object(self.module, "check_stops"), patch.object(self.module, "codex_call", side_effect=resume):
            with self.assertRaises(self.module.UnstampedRepair):
                self.read(lambda _: (session, verdict),
                          repair=lambda records: self.module.repair_with_codex(self.root, self.store, records))
        self.assertFalse(self.module.completed(self.store, self.sha, self.paths))

    def test_an_unstamped_answer_without_a_stamped_repair_stays_unfinished(self):
        code, test = self.paths
        session = "independent-session"
        verdict = {
            code: {"decision": "TEST GAP", "case": "a gap", "repair": "cover it"},
            test: {"decision": "PASS"},
        }

        def resume(_, prompt, *, resume, name=None):
            (self.root / test).write_text("assert True, 'another run changed the test'\n")
            self.git("add", test)
            self.git("commit", "-qm", "Another run's commit", "-m", "Made-in-session: other-session")
            other = self.git("rev-parse", "HEAD")
            self.git("update-ref", "refs/remotes/origin/main", other)
            return resume, other

        with patch.object(self.module, "check_stops"), patch.object(self.module, "codex_call", side_effect=resume):
            with self.assertRaises(self.module.CouldNotLook):
                self.read(lambda _: (session, verdict),
                          repair=lambda records: self.module.repair_with_codex(self.root, self.store, records))
        self.assertFalse(self.module.completed(self.store, self.sha, self.paths))

    def test_an_unstamped_answer_with_two_stamped_repairs_stays_unfinished(self):
        code, test = self.paths
        session = "independent-session"
        verdict = {
            code: {"decision": "TEST GAP", "case": "a gap", "repair": "cover it"},
            test: {"decision": "PASS"},
        }

        def resume(_, prompt, *, resume, name=None):
            for expected in ("first", "second"):
                (self.root / test).write_text(f"assert True, '{expected} repair'\n")
                self.git("add", test)
                self.git("commit", "-qm", f"Publish the {expected} repair", "-m", f"Made-in-session: {resume}")
            self.git("commit", "--allow-empty", "-qm", "Another run's commit")
            other = self.git("rev-parse", "HEAD")
            self.git("update-ref", "refs/remotes/origin/main", other)
            return resume, other

        with patch.object(self.module, "check_stops"), patch.object(self.module, "codex_call", side_effect=resume):
            with self.assertRaises(self.module.CouldNotLook):
                self.read(lambda _: (session, verdict),
                          repair=lambda records: self.module.repair_with_codex(self.root, self.store, records))
        self.assertFalse(self.module.completed(self.store, self.sha, self.paths))

    def test_a_repair_that_has_not_published_says_so_and_how_to_finish(self):
        # 2026-12-02: the reader ended its turn while ./publish waited for a tree-check slot, and the run was told only
        # "give the published fix sha"
        words = "The scoped tests passed. ./publish is still waiting for a tree-check slot, so there is no SHA yet."
        verdict = {p: {"decision": "FIX", "case": "wrong result", "repair": "fix it"} for p in self.paths}
        prompts = []

        def resume(_, prompt, *, resume, name=None):
            prompts.append(prompt)
            return resume, words

        with patch.object(self.module, "check_stops"), patch.object(self.module, "codex_call", side_effect=resume):
            with self.assertRaises(self.module.CouldNotLook) as raised:
                self.read(lambda _: ("independent-session", verdict),
                          repair=lambda records: self.module.repair_with_codex(self.root, self.store, records))
        self.assertIn("still waiting for a tree-check slot", str(raised.exception))
        self.assertIn("run the same command again", str(raised.exception))
        self.assertIn("never end your turn while ./publish is still running", " ".join(prompts[0].split()))
        self.assertFalse(self.module.completed(self.store, self.sha, self.paths))

    def test_a_withdrawn_finding_ends_the_read_without_a_repair(self):
        # 2026-12-02 (e798ca85703): the reader sealed a TEST GAP, then in its repair session found that the finding
        # reversed a promise its page states; it published nothing, and "run the same command again" repeated forever
        # one sealed finding: the bare `WITHDRAWN: <why>` names it (two or more findings: each by its path, test below)
        verdict = {self.paths[0]: {"decision": "TEST GAP", "case": "case", "repair": "make the case refuse"},
                   self.paths[1]: {"decision": "PASS"}}
        prompts, answers = [], iter(["WITHDRAWN:", "WITHDRAWN: boundary.md promises the opposite of the sealed repair"])

        def resume(_, prompt, *, resume, name=None):
            prompts.append(prompt)
            return resume, next(answers)

        def repair(records):
            return self.module.repair_with_codex(self.root, self.store, records)

        with patch.object(self.module, "check_stops"), patch.object(self.module, "codex_call", side_effect=resume):
            with self.assertRaisesRegex(self.module.CouldNotLook, "names no reason"):
                self.read(lambda _: ("independent-session", verdict), repair=repair)
            self.assertFalse(self.module.completed(self.store, self.sha, self.paths))
            self.read(lambda _: self.fail("the sealed finding was read again"), repair=repair)
        self.assertIn("WITHDRAWN <path>:", prompts[0])
        self.assertTrue(self.module.completed(self.store, self.sha, self.paths))
        receipts = [json.loads(p.read_text()) for p in (self.store / self.sha).glob("*.repair.json")]
        self.assertEqual(len(receipts), 1)
        self.assertIn("promises the opposite", receipts[0]["withdrawn"])
        self.assertNotIn("repair_commit", receipts[0])
        self.assertEqual(self.git("rev-parse", "HEAD"), self.sha)

    def test_a_withdrawal_names_each_finding_it_drops_and_the_rest_are_repaired(self):
        # 2026-12-04 (fresh read of 169c559a2d7): the reader sealed six findings, then answered `WITHDRAWN: <why>` for
        # the one in Black.cs; read_fix took that answer for the whole record, so two FIX and three TEST GAP findings
        # ended the read with no repair and the read counted as complete
        code, test = self.paths
        verdict = {code: {"decision": "FIX", "case": "a wrong result", "repair": "fix it"},
                   test: {"decision": "TEST GAP", "case": "a gap", "repair": "cover it"}}
        prompts = []
        answers = iter(["WITHDRAWN: code.py reverses a promise that boundary.md states",
                        "WITHDRAWN selftest_example.py: no sealed case remains"])
        repaired = []

        def resume(_, prompt, *, resume, name=None):
            prompts.append(prompt)
            if repaired:
                (self.root / test).write_text("assert True, 'the gap is covered'\n")
                self.git("add", test)
                self.git("commit", "-qm", "Cover the gap", "-m", f"Made-in-session: {resume}")
                landed = self.git("rev-parse", "HEAD")
                self.git("update-ref", "refs/remotes/origin/main", landed)
                return resume, "%s\nWITHDRAWN code.py: boundary.md promises the opposite of the sealed repair" % landed
            return resume, next(answers)

        def repair(records):
            return self.module.repair_with_codex(self.root, self.store, records)

        with patch.object(self.module, "check_stops"), patch.object(self.module, "codex_call", side_effect=resume):
            # one reason for two findings: nothing is withdrawn, nothing completes, the reader is asked again
            with self.assertRaisesRegex(self.module.CouldNotLook, "names each finding"):
                self.read(lambda _: ("independent-session", verdict), repair=repair)
            self.assertFalse(self.module.completed(self.store, self.sha, self.paths))
            # a withdrawal of one finding by its path, and no published repair of the other: still not complete
            with self.assertRaisesRegex(self.module.CouldNotLook, "no published sha"):
                self.read(lambda _: self.fail("the sealed finding was read again"), repair=repair)
            self.assertFalse(self.module.completed(self.store, self.sha, self.paths))
            repaired.append(True)
            self.read(lambda _: self.fail("the sealed finding was read again"), repair=repair)
        self.assertIn("WITHDRAWN <path>:", " ".join(prompts[0].split()))
        self.assertTrue(self.module.completed(self.store, self.sha, self.paths))
        receipts = [json.loads(p.read_text()) for p in (self.store / self.sha).glob("*.repair.json")]
        self.assertEqual(len(receipts), 1)
        self.assertEqual(receipts[0]["repair_commit"], self.git("rev-parse", "HEAD"))
        self.assertEqual(list(receipts[0]["withdrawn"]), [code])
        self.assertIn("promises the opposite", receipts[0]["withdrawn"][code])

    def test_a_partial_withdrawal_still_requires_the_remaining_fix_flag(self):
        code, test = self.paths
        session = "independent-session"
        verdict = {code: {"decision": "FIX", "case": "a wrong result", "repair": "fix it"},
                   test: {"decision": "TEST GAP", "case": "a gap", "repair": "cover it"}}
        attempts = iter([False, True])

        def resume(_, prompt, *, resume, name=None):
            flagged = next(attempts)
            fixed = "print('corrected and flagged')" if flagged else "print('corrected')"
            (self.root / code).write_text(fixed)
            paths = [code]
            if flagged:
                flag = "infrastructure/state/code_review/flags/BENCH.jsonl"
                (self.root / flag).parent.mkdir(parents=True)
                (self.root / flag).write_text(json.dumps({
                    "path": code, "event": "flag", "sha256": hashlib.sha256(fixed.encode()).hexdigest(),
                }) + "\n")
                paths.append(flag)
            self.git("add", *paths)
            self.git("commit", "-qm", "Repair the remaining finding", "-m", f"Made-in-session: {resume}")
            landed = self.git("rev-parse", "HEAD")
            self.git("update-ref", "refs/remotes/origin/main", landed)
            return resume, f"{landed}\nWITHDRAWN {test}: the page names no such case"

        def repair(records):
            return self.module.repair_with_codex(self.root, self.store, records)

        with patch.object(self.module, "check_stops"), patch.object(self.module, "codex_call", side_effect=resume):
            with self.assertRaisesRegex(self.module.CouldNotLook, "missing a changed file or its published flag"):
                self.read(lambda _: (session, verdict), repair=repair)
            self.assertFalse(self.module.completed(self.store, self.sha, self.paths))
            self.read(lambda _: self.fail("the sealed finding was read again"), repair=repair)
        self.assertTrue(self.module.completed(self.store, self.sha, self.paths))

    def test_every_finding_withdrawn_by_its_path_ends_the_read_without_a_repair(self):
        code, test = self.paths
        verdict = {code: {"decision": "FIX", "case": "a wrong result", "repair": "fix it"},
                   test: {"decision": "TEST GAP", "case": "a gap", "repair": "cover it"}}

        def resume(_, prompt, *, resume, name=None):
            return resume, ("WITHDRAWN code.py: boundary.md promises the opposite\n"
                            "WITHDRAWN selftest_example.py: the page names no such case")

        with patch.object(self.module, "check_stops"), patch.object(self.module, "codex_call", side_effect=resume):
            self.read(lambda _: ("independent-session", verdict),
                      repair=lambda records: self.module.repair_with_codex(self.root, self.store, records))
        self.assertTrue(self.module.completed(self.store, self.sha, self.paths))
        receipt, = [json.loads(p.read_text()) for p in (self.store / self.sha).glob("*.repair.json")]
        self.assertNotIn("repair_commit", receipt)
        self.assertIn("promises the opposite", receipt["withdrawn"])
        self.assertIn("names no such case", receipt["withdrawn"])
        self.assertEqual(self.git("rev-parse", "HEAD"), self.sha)

    def test_blind_provider_refuses_a_tool_result(self):
        events = [{"type": "thread.started", "thread_id": "independent"},
                  {"type": "item.completed", "item": {"type": "command_execution"}},
                  {"type": "item.completed", "item": {"type": "agent_message", "text": "READY"}}]
        result = subprocess.CompletedProcess([], 0, "\n".join(map(json.dumps, events)), "")
        with patch.object(self.module.subprocess, "run", return_value=result) as runner:
            with self.assertRaisesRegex(self.module.CouldNotLook, "used a tool"):
                self.module.codex_call(self.root, "Preparation")
            argv = runner.call_args.args[0]
            self.assertIn("--ignore-user-config", argv)
            for tool in ("shell_tool", "unified_exec", "plugins", "hooks", "memories"):
                index = argv.index(tool)
                self.assertEqual(argv[index - 1], "--disable")

    def test_a_failed_codex_call_names_its_cause(self):
        """2026-12-09 on SteveDesktop: Codex exited 1 at its usage limit; the cause was only in the JSON events on
        stdout and stderr was empty, so the read said 'Codex reader exited 1: ' and named nothing
        (STEVE_LANE_UNSTICK_STALLED_UNOWNED_STALEHEARTBEAT_CDHWKZ_R3)."""
        limit = "You've hit your usage limit. Try again at 11:38 PM."
        events = [{"type": "thread.started", "thread_id": "s-new"}, {"type": "turn.started"},
                  {"type": "error", "message": limit}, {"type": "turn.failed", "error": {"message": limit}}]
        for rc in (1, 0):
            result = subprocess.CompletedProcess([], rc, "\n".join(map(json.dumps, events)), "")
            with patch.object(self.module.subprocess, "run", return_value=result):
                with self.assertRaisesRegex(self.module.CouldNotLook, "usage limit"):
                    self.module.codex_call(self.root, "Preparation")

    def test_a_codex_fresh_read_asks_the_line(self):
        """2026-12-12: 16 fresh reads on SteveDesktop started `codex exec` after Codex passed its line, and the gate was
        never asked (design/RimMandrake/codex_week_spent_2026-12-12.md section 3). Each Codex call asks it itself."""
        events = [{"type": "thread.started", "thread_id": "s-new"},
                  {"type": "item.completed", "item": {"type": "agent_message", "text": "READY"}}]
        result = subprocess.CompletedProcess([], 0, "\n".join(map(json.dumps, events)), "")
        for state, runs in (("LINE", 0), ("OK", 1), ("UNMEASURED", 1)):
            adv = {"state": state, "why": "codex has 5% left, line 10%"}
            with patch.object(codex_advice, "advice", return_value=adv), patch.object(codex_advice, "_record"), \
                    patch.object(self.module.subprocess, "run", return_value=result) as runner, \
                    contextlib.redirect_stderr(io.StringIO()):
                if runs:
                    self.module.codex_call(self.root, "Preparation")
                else:
                    with self.assertRaisesRegex(self.module.CouldNotLook, "leave line"):
                        self.module.codex_call(self.root, "Preparation")
            self.assertEqual(runner.call_count, runs, state)

    def test_every_codex_call_carries_a_name_in_words_for_the_fleet_page(self):
        """FLEET_NOW drew a fresh read as '01a239dc-70f5-71d0-bdb5-527bb42a67ce' (2026-12-02). Each Codex call that this
        module starts puts its name in AUGUR_JOB_NAME, which Augur reads from the hook tap and the process."""
        events = [{"type": "thread.started", "thread_id": "s-new"},
                  {"type": "item.completed", "item": {"type": "agent_message", "text": "READY"}}]
        result = subprocess.CompletedProcess([], 0, "\n".join(map(json.dumps, events)), "")
        for kw in ({}, {"fork": "s-prep"}, {"resume": "s-old"}):
            with patch.object(self.module.subprocess, "run", return_value=result) as runner:
                self.module.codex_call(self.root, "Preparation", name="Fresh read: code.py for fix 1a2b3c4", **kw)
            self.assertEqual(runner.call_args.kwargs["env"]["AUGUR_JOB_NAME"], "Fresh read: code.py for fix 1a2b3c4")
        names = []
        calls = iter([("s-prep", "READY"), ("s-read", '{"decision": "pass"}')])

        def fake_call(room, prompt, *, fork=None, resume=None, name=None):
            names.append(name)
            return next(calls)
        packet = {"requested": ["src/a/code.py", "src/b/selftest_example.py"], "inputs": {}, "files": {}}
        support = subprocess.CompletedProcess([], 0, "", "")
        with patch.object(self.module, "codex_call", side_effect=fake_call), \
                patch.object(self.module.subprocess, "run", return_value=support), \
                patch.object(self.module, "transcript", return_value=self.root / "code.py"):
            self.module.read_with_codex(self.store, packet, name=self.module.job_name("Fresh read", packet["requested"],
                                                                                      self.sha))
        self.assertEqual(names, ["Fresh reader: prepared session (brief only)",
                                 "Fresh read: code.py, selftest_example.py for fix %s" % self.sha[:7]])
        many = self.module.job_name("Fresh read repair", ["a/%d.py" % n for n in range(6)], self.sha)
        self.assertEqual(many, "Fresh read repair: 0.py, 1.py, 2.py (+3 more) for fix %s" % self.sha[:7])
        self.assertEqual(self.module.job_name("Tweak review", ["x/y.py"]), "Tweak review: y.py")

    def test_a_sealed_snapshot_covers_unchanged_file_bytes(self):
        # The real failure: validation_vines.py was unchanged in the later
        # reviewed snapshot, so its valid PASS was missed at its last edit SHA.
        (self.root/'code.py').write_text("print('new fixed bytes')")
        self.git('add','code.py')
        self.git('commit','-qm','First code fix','-m','Made-in-session: snapshot-maker')
        first=self.git('rev-parse','HEAD')
        (self.root/'selftest_example.py').write_text('assert 1 == 1')
        self.git('add','selftest_example.py')
        self.git('commit','-qm','Later complete snapshot','-m','Made-in-session: snapshot-maker')
        snapshot=self.git('rev-parse','HEAD')
        self.git('update-ref','refs/remotes/origin/main',snapshot)
        directory=self.module.read_fix(self.root,self.store,snapshot,self.paths,
            lambda _:('independent-snapshot-reader',{p:{'decision':'PASS'} for p in self.paths}))
        with patch.object(self.module,'record_store',return_value=self.store), \
                patch.object(FR,'covered_elsewhere',return_value=False), \
                patch.object(FR,'flag_kind',return_value=False):
            unrelated = self.store / self.sha / "unrelated.json"
            self.module.write_record(unrelated, {
                "commit": self.sha, "session": "other-reader",
                "decisions": {"selftest_example.py": {"decision": "PASS"}},
            })
            decision, = directory.glob("*.json")
            index_entry = next((self.store / "by-blob").glob(
                hashlib.sha256(b"code.py").hexdigest() + "/*.json"))
            with patch.object(self.module, "read_record", wraps=self.module.read_record) as reads:
                self.assertTrue(FR.current_completed(self.root, "code.py"))
            self.assertEqual(
                [call.args[0] for call in reads.call_args_list if call.args[0].is_file()],
                [index_entry, decision],
            )
            self.assertEqual(FR._paths_to_read(self.root,self.store,first,['code.py']),[])
            self.assertEqual(FR.unread_fix_commands(self.root,self.store,'snapshot-maker'),[])
            # Historical records can be backfilled by their known snapshot,
            # without a second judgment or a scan of all sealed records.
            shutil.rmtree(self.store/'by-blob')
            with patch.object(FR,'route_fresh_read',side_effect=AssertionError('duplicate inspection')):
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(FR.read_published(self.root,snapshot,self.paths),0)
            self.assertTrue(FR.current_completed(self.root,'code.py'))
            shutil.rmtree(self.store/'by-blob')
            self.assertEqual(FR.unread_fix_commands(self.root,self.store,'snapshot-maker'),[])
            self.assertTrue(FR.current_completed(self.root,'code.py'))
            self.assertFalse(self.module.blob_read_complete(self.root, self.store, self.sha, "selftest_example.py"))
            # Identical content under an unread path proves nothing about it.
            (self.root/'other.py').write_bytes((self.root/'code.py').read_bytes())
            self.git('add','other.py');self.git('commit','-qm','Unreviewed alias')
            self.git('update-ref','refs/remotes/origin/main',self.git('rev-parse','HEAD'))
            self.assertFalse(FR.current_completed(self.root,'other.py'))
            saved=(self.root/'code.py').read_bytes()
            (self.root/'code.py').write_text('unpublished dirty bytes')
            self.assertFalse(FR.current_completed(self.root,'code.py'))
            (self.root/'code.py').write_bytes(saved)
            # An index cannot stand in for its original seal.
            record=next(directory.glob('*.json'))
            body=json.loads(record.read_text());body['session']='tampered'
            record.write_text(json.dumps(body))
            self.assertFalse(FR.current_completed(self.root,'code.py'))
        print('snapshot coverage worst=0 duplicate reads or false completions; limit=0; cases=7')

    def test_blob_index_never_credits_pre_repair_faulty_bytes(self):
        original=(self.root/'code.py').read_bytes()
        def repair(records):
            (self.root/'code.py').write_text("print('actual repair')")
            self.git('add','code.py');self.git('commit','-qm','Repair')
            sha=self.git('rev-parse','HEAD')
            self.git('update-ref','refs/remotes/origin/main',sha)
            return sha
        self.module.read_fix(self.root,self.store,self.sha,['code.py'],
            lambda _:('independent-reader',{'code.py':{'decision':'FIX','case':'wrong result','repair':'fix result'}}),
            repair=repair)
        with patch.object(self.module,'record_store',return_value=self.store), \
                patch.object(FR,'covered_elsewhere',return_value=False), \
                patch.object(FR,'flag_kind',return_value=False):
            self.assertTrue(FR.current_completed(self.root,'code.py'))
            (self.root/'code.py').write_bytes(original)
            self.git('add','code.py');self.git('commit','-qm','Rollback to refused bytes')
            rollback=self.git('rev-parse','HEAD')
            self.git('update-ref','refs/remotes/origin/main',rollback)
            self.assertFalse(FR.current_completed(self.root,'code.py'))
            self.assertEqual(FR._paths_to_read(self.root,self.store,rollback,['code.py']),['code.py'])

    def test_blob_index_covers_withdrawn_and_unchanged_repaired_files(self):
        # Withdrawn findings and files left unchanged by a repair (e.g. a test-only gap repair)
        # cover their reviewed bytes via the blob index, and a tampered completion receipt clears no debt.
        (self.root / "code.py").write_text("print('withdrawn bytes')")
        self.git("add", "code.py")
        self.git("commit", "-qm", "Code before withdrawal", "-m", "Made-in-session: w-maker")
        first_w = self.git("rev-parse", "HEAD")
        (self.root / "selftest_example.py").write_text("assert 2 == 2")
        self.git("add", "selftest_example.py")
        self.git("commit", "-qm", "Snapshot for withdrawal", "-m", "Made-in-session: w-maker")
        snap_w = self.git("rev-parse", "HEAD")
        self.git("update-ref", "refs/remotes/origin/main", snap_w)
        store_w = Path(self.temp.name, "records-withdrawn")
        dir_w = self.module.read_fix(
            self.root, store_w, snap_w, ["code.py"],
            lambda _: ("reader-w", {"code.py": {"decision": "TEST GAP", "case": "c", "repair": "r"}}),
            repair=lambda _: self.module.Withdrawn("promise states the opposite"),
        )
        with patch.object(self.module, "record_store", return_value=store_w), \
                patch.object(FR, "covered_elsewhere", return_value=False), \
                patch.object(FR, "flag_kind", return_value=False):
            self.assertTrue(FR.current_completed(self.root, "code.py"))
            self.assertEqual(FR._paths_to_read(self.root, store_w, first_w, ["code.py"]), [])
            receipt_w, = dir_w.glob("*.repair.json")
            tampered_w = json.loads(receipt_w.read_text())
            tampered_w["withdrawn"] = "tampered"
            receipt_w.write_text(json.dumps(tampered_w))
            self.assertFalse(FR.current_completed(self.root, "code.py"))

        (self.root / "code.py").write_text("print('unchanged by repair')")
        self.git("add", "code.py")
        self.git("commit", "-qm", "Code left unchanged by repair", "-m", "Made-in-session: r-maker")
        first_r = self.git("rev-parse", "HEAD")
        (self.root / "selftest_example.py").write_text("assert 3 == 3")
        self.git("add", "selftest_example.py")
        self.git("commit", "-qm", "Snapshot for test-only repair", "-m", "Made-in-session: r-maker")
        snap_r = self.git("rev-parse", "HEAD")
        self.git("update-ref", "refs/remotes/origin/main", snap_r)
        store_r = Path(self.temp.name, "records-repaired")

        def repair_only_test(_records):
            (self.root / "selftest_example.py").write_text("assert 3 == 3, 'gap fixed'")
            self.git("add", "selftest_example.py")
            self.git("commit", "-qm", "Repair test only")
            sha = self.git("rev-parse", "HEAD")
            self.git("update-ref", "refs/remotes/origin/main", sha)
            return sha

        dir_r = self.module.read_fix(
            self.root, store_r, snap_r, ["code.py"],
            lambda _: ("reader-r", {"code.py": {"decision": "TEST GAP", "case": "gap", "repair": "add test"}}),
            repair=repair_only_test,
        )
        with patch.object(self.module, "record_store", return_value=store_r), \
                patch.object(FR, "covered_elsewhere", return_value=False), \
                patch.object(FR, "flag_kind", return_value=False):
            self.assertTrue(FR.current_completed(self.root, "code.py"))
            self.assertEqual(FR._paths_to_read(self.root, store_r, first_r, ["code.py"]), [])
            receipt_r, = dir_r.glob("*.repair.json")
            tampered_r = json.loads(receipt_r.read_text())
            tampered_r["at"] = "tampered"
            receipt_r.write_text(json.dumps(tampered_r))
            self.assertFalse(FR.current_completed(self.root, "code.py"))

    def test_the_stop_guard_reports_only_unread_fixes_made_here(self):
        check = "design/concepts/Example/checks/selftest_behavior.py"
        assembly = "src/RimMandrake/Example/Assemblies/Example.dll"
        for rel, data in (("code.py", b"second fix"), (check, b"assert True"), (assembly, b"MZ\0")):
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        self.git("add", "code.py", check, assembly)
        self.git("commit", "-qm", "Fix it", "-m", "Made-in-session: test-session")
        sha = self.git("rev-parse", "HEAD")
        self.git("update-ref", "refs/remotes/origin/main", sha)
        self.assertEqual(FR.unread_fix_commands(self.root, self.store, "other-session"), [])
        with patch.object(FR, "covered_elsewhere", return_value=False), \
                patch.object(FR, "flag_kind", side_effect={"code.py": "older"}.get):
            commands = FR.unread_fix_commands(self.root, self.store, "test-session")
            self.assertEqual(commands, [f"python3 src/RimMandrake/rimflow/fresh_reader.py read --fix {sha} {check}"])
            self.module.read_fix(self.root, self.store, sha, [check],
                                 lambda _: ("new-reader", {check: {"decision": "PASS"}}))
            self.assertEqual(FR.unread_fix_commands(self.root, self.store, "test-session"), [])

    def test_a_homed_mods_files_read_as_that_mod(self):
        # A mod built inside other mods' folders (design/concepts/<Mod>/code_home.json) owns the files of its homes: a
        # fresh read of DirectSun's fix in src/RimMandrake/CreatureBehaviors was refused as game work of a mod named
        # "CreatureBehaviors", which is no pipeline mod (2026-12-12, fix 482cd6b3dc). Read on this repo's own homes.
        f = self.module._mod_of_rel
        self.assertEqual(f("src/RimMandrake/CreatureBehaviors/live_direct_sun_scenes.py"), "DirectSun")
        self.assertEqual(f("src/RimMandrake/CreatureBehaviors/Source/RM_AirHeat.cs"), "DirectSun")
        self.assertEqual(f("src/RimMandrake/SolarMirrors/Source/Anything.cs"), "DirectSun")
        self.assertEqual(f("src/RimMandrake/WreckedMachines/range_scenes.py"), "WreckedMachines")
        self.assertEqual(f("src/RimMandrake/Pits/Source/Pit.cs"), "Pits")
        self.assertIsNone(f("src/RimMandrake/Utils/range_live.py"))

    def test_an_ordered_fix_passes_the_mod_off_and_none_does_not(self):
        # 2026-12-05: the owner ordered the FlowWorks humanlike guard landed while `pipe off FlowWorks` (ct_000395)
        # stood; the fresh read of 8c74c497b50e was refused "OFF by pipe" (check_stops). Item
        # RIMMANDRAKE_LET_ORDERED_FIX_PASS_GATES_ON_SWITCHED_OFF_MOD.
        import control as C
        db = str(Path(self.temp.name, "control.db"))
        holds = Path(self.temp.name, "holds.json")
        holds.write_text('{"holds": []}')
        env = {"RM_CONTROL_DB": db, "RM_CONTROL_UNSEEDED": "1", "RM_CONTROL_MODS": "FlowWorks,Graffiti",
               "RM_OWNER_HOLD_FILE": str(holds), "RM_CONTROL_ITEM": "", "RM_DETACHED_UNIT": "", "RM_ROLE_UNIT": "",
               "RIMFLOW_SEAT": "", "AGENT_SEAT": ""}
        path = ["src/RimMandrake/FlowWorks/Source/Swimming/RM_Swim.cs"]
        order = {"why": "Conductor: the owner ordered the guard landed now", "by": "conductor"}
        with patch.dict(os.environ, env):
            C.init(db)
            C.switch("mod:FlowWorks", True, "his word: FlowWorks waits", p=db)
            with self.assertRaisesRegex(self.module.CouldNotLook, "OFF by pipe"):
                self.module.check_stops(path)        # planted: no order, refused as on 2026-12-05
            with self.assertRaisesRegex(self.module.CouldNotLook, "fresh_reader.py read --ordered"):
                self.module.check_stops(path)        # the refusal names the ordered fix's path to pass
            self.assertTrue(C.admit({"family": "detached", "unit": "rm-detached-bench-fixer-1", "mod": "FlowWorks",
                                     "ordered_fix": order}, p=db)["ok"])
            self.assertTrue(C.admit({"family": "detached", "unit": "rm-detached-bench-plain-1", "item": "X"},
                                    p=db)["ok"])
            with patch.dict(os.environ, {"RM_ROLE_UNIT": "rm-detached-bench-fixer-1"}):
                passed = self.module.check_stops(path)
            self.assertEqual(passed["order"]["why"], order["why"])
            acts = [dict(a) for a in C._q("SELECT * FROM acts WHERE kind='ordered_fix'", p=db)]
            mine = [a for a in acts if '"gate": "fresh_reader"' in a["after"]]
            self.assertEqual(len(mine), 1, acts)
            self.assertEqual(mine[0]["why"], order["why"])
            self.assertIn("mod:FlowWorks", mine[0]["before"])
            with patch.dict(os.environ, {"RM_ROLE_UNIT": "rm-detached-bench-plain-1"}):
                with self.assertRaisesRegex(self.module.CouldNotLook, "OFF by pipe"):
                    self.module.check_stops(path)    # planted: a run with no order is still refused
                with self.assertRaisesRegex(self.module.CouldNotLook, "--ordered-fix"):
                    self.module.check_stops(path, hand="a helper orders itself")
            with patch.dict(os.environ, {"RIMFLOW_SEAT": "BENCH"}):
                self.assertEqual(self.module.check_stops(path, hand="the owner said land it")["order"]["by"],
                                 "conductor")
            C.switch("item:RIMMANDRAKE_PROBE_ORDERED", True, "this one item off", p=db)
            with patch.dict(os.environ, {"RM_ROLE_UNIT": "rm-detached-bench-fixer-1",
                                         "RM_CONTROL_ITEM": "RIMMANDRAKE_PROBE_ORDERED"}):
                with self.assertRaisesRegex(self.module.CouldNotLook, "item:RIMMANDRAKE_PROBE_ORDERED"):
                    self.module.check_stops(path)    # a narrow off (an item) is never passed by an order
            C.switch("mod:FlowWorks", True, "his hold", layer="owner", said="hold FlowWorks", p=db)
            with patch.dict(os.environ, {"RM_ROLE_UNIT": "rm-detached-bench-fixer-1"}):
                with self.assertRaisesRegex(self.module.CouldNotLook, "HELD BY OWNER"):
                    self.module.check_stops(path)    # his owner hold is never passed

    def test_an_ordered_fix_passes_broad_stops_and_none_does_not(self):
        import control as C

        holds = Path(self.temp.name, "holds.json")
        holds.write_text('{"holds": []}')
        path = ["src/RimMandrake/FlowWorks/Source/Swimming/RM_Swim.cs"]
        unit = "rm-role-steward-ordered-reader-1"
        order = {"why": "Conductor: land the FlowWorks fix now", "by": "conductor"}
        for index, scope in enumerate(("all", "family:role")):
            with self.subTest(scope=scope):
                db = str(Path(self.temp.name, f"control-{index}.db"))
                env = {"RM_CONTROL_DB": db, "RM_CONTROL_UNSEEDED": "1", "RM_CONTROL_MODS": "FlowWorks",
                       "RM_OWNER_HOLD_FILE": str(holds), "RM_CONTROL_ITEM": "", "RM_DETACHED_UNIT": "",
                       "RM_ROLE_UNIT": "", "RIMFLOW_SEAT": "", "AGENT_SEAT": ""}
                with patch.dict(os.environ, env):
                    C.init(db)
                    self.assertTrue(C.admit({"family": "role", "role": "Steward", "unit": unit,
                                             "mod": "FlowWorks", "ordered_fix": order}, p=db)["ok"])
                    C.switch(scope, True, "pause other work", p=db)
                    with self.assertRaisesRegex(self.module.CouldNotLook, "fresh_reader.py read --ordered") as blocked:
                        self.module.check_stops(path)
                    self.assertIn(scope, str(blocked.exception))
                    with patch.dict(os.environ, {"RM_ROLE_UNIT": unit}):
                        passed = self.module.check_stops(path)
                    self.assertEqual(passed["passed"], [scope])
                    acts = [a for a in C._q("SELECT * FROM acts WHERE kind='ordered_fix'", p=db)
                            if json.loads(a["after"]).get("gate") == "fresh_reader"]
                    act, = acts
                    self.assertEqual(act["id"], passed["act"])
                    self.assertEqual(act["why"], order["why"])
                    self.assertEqual(json.loads(act["after"])["by"], order["by"])
                    self.assertEqual(json.loads(act["before"])["passed"], [scope])

    def test_an_ordered_read_carries_its_order_into_the_repair_session(self):
        # 2026-12-05 12:17 PM PST: `fresh_reader.py read --ordered "<why>" --fix 8c74c497b50e` passed the stop on
        # FlowWorks (acts ct_000642, ct_000643) and the reader sealed two findings; then the Codex repair session read
        # `pipe why FlowWorks`, saw OFF and answered "BLOCKED: FlowWorks is stopped by `pipe` act `ct_000395`. The repair
        # session has no recorded ordered-fix exception." The order never reached that session: its prompt said only
        # "Respect owner holds and pipe stops". Item RIMMANDRAKE_CARRY_ORDERED_FIX_INTO_FRESH_READER_REPAIR_SESSION.
        import control as C
        db = str(Path(self.temp.name, "control.db"))
        holds = Path(self.temp.name, "holds.json")
        holds.write_text('{"holds": []}')
        env = {"RM_CONTROL_DB": db, "RM_CONTROL_UNSEEDED": "1", "RM_CONTROL_MODS": "FlowWorks,Graffiti",
               "RM_OWNER_HOLD_FILE": str(holds), "RM_CONTROL_ITEM": "", "RM_DETACHED_UNIT": "", "RM_ROLE_UNIT": "",
               "RIMFLOW_SEAT": "", "AGENT_SEAT": ""}
        rel = "src/RimMandrake/FlowWorks/Source/Swimming/RM_Swim.cs"
        (self.root / rel).parent.mkdir(parents=True)
        (self.root / rel).write_text("class Swim {}\n")
        self.git("add", rel)
        self.git("commit", "-qm", "the ordered guard")
        sha = self.git("rev-parse", "HEAD")
        self.git("update-ref", "refs/remotes/origin/main", sha)
        verdict = {rel: {"decision": "TEST GAP", "case": "a wrong pose passes", "repair": "cover the pose"}}
        why = "Conductor: the owner ordered the humanlike guard landed on 2026-12-05"
        prompts = []

        def session(_, prompt, *, resume, name=None):
            # the repair session's own judgment, as on 2026-12-05: it reads the stop and repairs only when its prompt
            # names the order that passes that stop and the act that recorded the pass
            prompts.append(prompt)
            acts = [a["id"] for a in C._q("SELECT id FROM acts WHERE kind='ordered_fix'", p=db)]
            if not (self.module.ORDER_HEAD in prompt and why in prompt and acts and acts[-1] in prompt):
                return resume, ("BLOCKED: FlowWorks is stopped by `pipe` act `ct_000395`. The repair session has no "
                                "recorded ordered-fix exception.")
            order_line = prompt.partition("ORDERED FIX:")[2].partition("\n")[0]
            self.assertIn("That stop does not apply to this repair", order_line)
            self.assertIn("The stop stays for all other work", order_line)
            self.assertIn("His owner holds and every other stop still bind", order_line)
            test = "src/RimMandrake/FlowWorks/selftest_swim_pose.py"
            (self.root / test).write_text("assert True\n")
            self.git("add", test)
            self.git("commit", "-qm", "cover the pose", "-m", f"Made-in-session: {resume}")
            landed = self.git("rev-parse", "HEAD")
            self.git("update-ref", "refs/remotes/origin/main", landed)
            return resume, landed

        def read(store, **kw):
            with patch.object(self.module, "build_packet", return_value={"requested": [rel]}), \
                    patch.object(self.module, "codex_call", side_effect=session):
                return self.module.read_fix(self.root, store, sha, [rel], lambda _: ("reader-session", verdict),
                                            repair=lambda records: self.module.repair_with_codex(
                                                self.root, store, records, **kw))

        with patch.dict(os.environ, env):
            C.init(db)
            C.switch("mod:FlowWorks", True, "his word: FlowWorks waits", p=db)
            # planted: a read with no order is refused before any repair session starts
            with self.assertRaisesRegex(self.module.CouldNotLook, "OFF by pipe"):
                read(Path(self.temp.name, "plain"))
            self.assertEqual(prompts, [])
            # the Conductor window's --ordered WHY: the repair session gets the order and publishes its repair
            with patch.dict(os.environ, {"RIMFLOW_SEAT": "BENCH"}):
                read(Path(self.temp.name, "hand"), hand=why)
            self.assertTrue(self.module.completed(Path(self.temp.name, "hand"), sha, [rel]), prompts[-1:])
            self.assertIn("The Conductor window ordered this fix", prompts[-1])
            self.assertIn("mod:FlowWorks", prompts[-1])
            # a launched run's order, read from its admitted spec: the repair session (whose env drops the run's unit)
            # gets the same order in its prompt
            self.git("update-ref", "refs/remotes/origin/main", sha)
            self.git("checkout", "-q", sha)
            self.assertTrue(C.admit({"family": "detached", "unit": "rm-detached-bench-fixer-1", "mod": "FlowWorks",
                                     "ordered_fix": {"why": why, "by": "conductor"}}, p=db)["ok"])
            with patch.dict(os.environ, {"RM_ROLE_UNIT": "rm-detached-bench-fixer-1"}):
                read(Path(self.temp.name, "run"))
            self.assertTrue(self.module.completed(Path(self.temp.name, "run"), sha, [rel]), prompts[-1:])
        # a read with nothing to pass carries no order: the stop rule stands in its prompt
        prompts.clear()
        self.git("update-ref", "refs/remotes/origin/main", sha)
        self.git("checkout", "-q", sha)
        with patch.object(self.module, "check_stops", return_value=None):
            with self.assertRaisesRegex(self.module.CouldNotLook, "no published sha"):
                read(Path(self.temp.name, "free"))
        self.assertNotIn(self.module.ORDER_HEAD, prompts[0])
        self.assertIn("Respect owner holds and pipe stops", prompts[0])

    def _off_the_advancing_list(self):
        """A control store whose advancing list does not name FlowWorks, no switch and no hold. -> (db, env, path)."""
        db = str(Path(self.temp.name, "control.db"))
        holds = Path(self.temp.name, "holds.json")
        holds.write_text('{"holds": []}')
        env = {"RM_CONTROL_DB": db, "RM_CONTROL_UNSEEDED": "1", "RM_CONTROL_MODS": "FlowWorks,Ignition",
               "RM_OWNER_HOLD_FILE": str(holds), "RM_CONTROL_ITEM": "", "RM_DETACHED_UNIT": "", "RM_ROLE_UNIT": "",
               "RIMFLOW_SEAT": "", "AGENT_SEAT": "", "RM_CONTROL_SNAPSHOT_NO_AUTO": "1"}
        return db, env, "src/RimMandrake/FlowWorks/Source/Swimming/RM_Swim.cs"

    def _seed_advancing(self, db):
        import control as C
        import control_settings as CS
        C.init(db)
        CS.seed_fixture_store(db, steps=("mod-pipeline-steering", "role-models"))
        CS.set_values({"mod_pipeline.advancing": ["Ignition"]}, "test: FlowWorks waits", p=db)

    def test_a_run_order_is_kept_when_no_switch_stands(self):
        # 2026-12-25: run 1798222959 was launched --ordered-fix on SouthDrawsFront, which no pipe off held. check_stops
        # passed no switch, so it dropped the order, and the router refused the read NOT ADVANCING on all three readers.
        import control as C
        db, env, path = self._off_the_advancing_list()
        unit = "rm-detached-bench-fixer-1"
        order = {"why": "Conductor order: repair of a visible fault", "by": "conductor"}
        with patch.dict(os.environ, env):
            self._seed_advancing(db)
            self.assertTrue(C.admit({"family": "detached", "unit": unit, "mod": "FlowWorks", "ordered_fix": order},
                                    p=db)["ok"])
            with patch.dict(os.environ, {"RM_DETACHED_UNIT": unit}):
                gate = self.module.check_stops([path])
            self.assertIsNotNone(gate, "the run's order is lost when no switch row stands")
            self.assertEqual((gate["order"]["why"], gate["passed"]), (order["why"], []))
            self.assertIsNone(gate.get("act"))
            acts = [a for a in C._q("SELECT * FROM acts WHERE kind='ordered_fix'", p=db)
                    if json.loads(a["after"]).get("gate") == "fresh_reader"]
            self.assertEqual(acts, [])
            prompt = self.module.repair_prompt(self.root, self.sha, {path: {"decision": "FIX"}}, gate)
            self.assertNotIn(self.module.ORDER_HEAD, prompt)     # nothing was passed: no order line with no stop
            self.assertIn("Respect owner holds and pipe stops", prompt)

    def test_a_published_fix_is_read_off_the_advancing_list_and_offs_still_refuse(self):
        # The one-mod rule stops game work of a waiting mod. A read of a commit that is on origin/main starts none.
        import control as C
        import work_router as WR
        db, env, path = self._off_the_advancing_list()
        (self.root / path).parent.mkdir(parents=True)
        (self.root / path).write_text("class Swim {}\n")
        self.git("add", path)
        self.git("commit", "-qm", "the published fix")
        sha = self.git("rev-parse", "HEAD")
        self.git("update-ref", "refs/remotes/origin/main", sha)

        def offered(offer, snap, **kw):
            stop = offer.get("owner_hold") or offer.get("pipe_stop")
            return {"provider": None, "why": stop} if stop else {
                "provider": "Codex", "model": FR.provider_model("codex"), "why": "open", "machine": None}

        fx = {"router_binds": True, "router_snapshot": {"waiting_policy": {"enabled": False}},
              "reader": lambda packet, route: ("new-reader", {path: {"decision": "PASS"}})}
        store = Path(self.temp.name, "sealed")

        def read(records=store):
            with patch.object(WR, "_route_offer", offered), \
                    patch.object(FR, "flag_kind", return_value=None), \
                    patch.object(FR, "covered_elsewhere", return_value=False), \
                    patch.object(self.module, "record_store", return_value=records), \
                    patch.object(self.module, "page_inputs", return_value={}), \
                    contextlib.redirect_stdout(io.StringIO()):
                return FR.read_published(self.root, sha, [path], router_fx=fx)

        def router():
            with patch.object(WR, "_route_offer", offered):
                return FR.route_fresh_read(self.root, sha, [path], router_fx=fx)

        with patch.dict(os.environ, env):
            self._seed_advancing(db)
            # planted: game work of the waiting mod is still refused, a judge's role too
            for spec in ({"family": "detached", "mod": "FlowWorks"}, {"family": "role", "role": "judge",
                                                                       "mods": ["FlowWorks"]}):
                self.assertIn("NOT ADVANCING", C.blocked(spec, p=db) or "", spec)
            self.assertEqual(read(), 0)
            self.assertTrue(self.module.completed(store, sha, [path]))
            self.assertIn("NOT ADVANCING", self.module.repair_prompt(self.root, sha, {}, None))
            C.switch("mod:FlowWorks", True, "FlowWorks off", p=db)
            with self.assertRaisesRegex(self.module.CouldNotLook, "OFF by pipe"):
                read(Path(self.temp.name, "off"))
            with self.assertRaisesRegex(self.module.CouldNotLook, "OFF by pipe"):
                router()                                    # the router's own check refuses too
            C.switch("mod:FlowWorks", False, "FlowWorks on", p=db)
            C.switch("role:fresh_reader", True, "no reads", p=db)
            with self.assertRaisesRegex(self.module.CouldNotLook, "role:fresh_reader"):
                router()
            C.switch("role:fresh_reader", False, "reads on", p=db)
            C.switch("mod:FlowWorks", True, "his hold", layer="owner", said="hold FlowWorks", p=db)
            with self.assertRaisesRegex(self.module.CouldNotLook, "HELD BY OWNER"):
                read(Path(self.temp.name, "held"))
            with self.assertRaisesRegex(self.module.CouldNotLook, "HELD BY OWNER"):
                router()

    def test_check_stops_and_completed_normalize_dot_slash_and_abs_paths(self):
        import mod_owner_hold

        held_row = {"mod": "HeldMod", "date": "2026-11-18", "said": "hold"}
        with patch.object(mod_owner_hold, "held", side_effect=lambda m, holds=None: held_row if m == "HeldMod" else None):
            with self.assertRaisesRegex(self.module.CouldNotLook, "HELD BY OWNER"):
                self.module.check_stops(["./src/RimMandrake/HeldMod/Foo.cs"])

        self.read(lambda _: ("new-reader", {p: {"decision": "PASS"} for p in self.paths}))
        self.assertTrue(self.module.completed(self.store, self.sha, ["./code.py"]))
        abs_code = str(self.root / "code.py")
        with patch.object(self.module, "record_store", return_value=self.store), \
                patch.object(FR, "covered_elsewhere", return_value=False), \
                patch.object(self.module, "check_stops"), \
                patch.object(self.module, "read_fix", side_effect=AssertionError("already sealed")):
            self.assertTrue(FR.completed_paths(self.root, self.sha, ["./code.py", abs_code]))
            self.assertTrue(FR.current_completed(self.root, "./code.py"))
            self.assertTrue(FR.current_completed(self.root, abs_code))
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(FR.read_published(self.root, self.sha, ["./code.py", abs_code]), 0)
            with self.assertRaises(self.module.judge.Refused):
                self.module.completed(self.store, self.sha, ["../outside.py"])
            with self.assertRaises(self.module.judge.Refused):
                FR.read_published(self.root, self.sha, [str(self.root.parent / "outside.py")])

    def test_mod_concept_checks_receive_version_inputs_in_packet(self):
        self.inputs.stop()
        version = self.root / "design/concepts/Fake/version"
        checks = self.root / "design/concepts/Fake/checks"
        version.mkdir(parents=True)
        checks.mkdir(parents=True)
        bars = "design/concepts/Fake/version/bars.md"
        locked = "design/concepts/Fake/version/locked_bars.json"
        table = "design/concepts/Fake/version/test_table.json"
        check_rel = "design/concepts/Fake/checks/selftest_behavior.py"
        (self.root / bars).write_text("- **b1.** Behavior holds.\n")
        (self.root / locked).write_text(json.dumps({"ids": ["b1"]}))
        (self.root / table).write_text(json.dumps({"tests": {}}))
        (self.root / check_rel).write_text("assert True\n")
        self.git("add", "design")
        self.git("commit", "-qm", "Add mod concept check")
        sha = self.git("rev-parse", "HEAD")
        packet = self.module.build_packet(self.root, sha, [check_rel])
        for expected in (bars, locked, table):
            self.assertIn(expected, packet["inputs"][check_rel])

    def test_flag_kind_respects_supplied_root(self):
        flags_dir = self.root / "infrastructure/state/code_review/flags"
        flags_dir.mkdir(parents=True)
        sha256 = hashlib.sha256((self.root / "code.py").read_bytes()).hexdigest()
        flag_line = json.dumps({
            "event": "flag", "path": "code.py", "why": "already reviewed and fixed",
            "ts": "2026-12-01T00:00:00Z", "seat": "BENCH", "sha256": sha256,
        })
        (flags_dir / "BENCH.jsonl").write_text(flag_line + "\n")
        with patch.object(self.module, "record_store", return_value=self.store), \
                patch.object(self.module, "check_stops") as check_stops, \
                patch.object(self.module, "read_fix") as read_fix, \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(FR.read_published(self.root, self.sha, ["code.py"]), 0)
            check_stops.assert_not_called()
            read_fix.assert_not_called()

    def test_stop_guard_deduplicates_session_commits_and_skips_deleted_files(self):
        (self.root / "code.py").write_text("print('v1')\n")
        (self.root / "temp_gone.py").write_text("print('temp')\n")
        self.git("add", "code.py", "temp_gone.py")
        self.git("commit", "-qm", "fix code", "-m", "Made-in-session: polish-session")
        c1 = self.git("rev-parse", "HEAD")
        (self.root / "code.py").write_text("print('v2')\n")
        self.git("rm", "-q", "temp_gone.py")
        self.git("add", "code.py")
        self.git("commit", "-qm", "polish: tidy code", "-m", "Made-in-session: polish-session")
        c2 = self.git("rev-parse", "HEAD")
        self.git("update-ref", "refs/remotes/origin/main", c2)
        self.assertNotEqual(c1, c2)
        with patch.object(FR, "covered_elsewhere", return_value=False):
            commands = FR.unread_fix_commands(self.root, self.store, "polish-session")
            self.assertEqual(commands, [f"python3 src/RimMandrake/rimflow/fresh_reader.py read --fix {c2} code.py"])
            self.module.read_fix(self.root, self.store, c2, ["code.py"],
                                 lambda _: ("new-reader", {"code.py": {"decision": "PASS"}}))
            self.assertEqual(FR.unread_fix_commands(self.root, self.store, "polish-session"), [])


def t_a_sealed_snapshot_covers_unchanged_file_bytes():
    return unittest.TestSuite((
        ReaderTests("test_a_sealed_snapshot_covers_unchanged_file_bytes"),
        ReaderTests("test_blob_index_never_credits_pre_repair_faulty_bytes"),
        ReaderTests("test_blob_index_covers_withdrawn_and_unchanged_repaired_files"),
    ))


def t_the_packet_contains_only_review_inputs():
    return ReaderTests("test_the_packet_contains_only_review_inputs")


def t_the_mod_packet_contains_no_result_or_lock_history():
    return ReaderTests("test_the_mod_packet_contains_no_result_or_lock_history")


def t_the_command_reads_beside_any_provider():
    return ReaderTests("test_the_command_reads_beside_any_provider")


def t_flagged_files_are_skipped():
    return ReaderTests("test_flagged_files_are_skipped")


def t_only_a_sealed_decision_counts():
    return ReaderTests("test_only_a_sealed_decision_counts")


def t_an_answer_without_the_stamp_takes_the_stamped_published_repair():
    return ReaderTests("test_an_answer_without_the_stamp_takes_the_stamped_published_repair")


def t_a_repair_keeps_dirty_caller_bytes_and_skips_landed_commits():
    return ReaderTests("test_a_repair_keeps_dirty_caller_bytes_and_skips_landed_commits")


def t_a_repair_carries_dirty_ledger_past_unpublished_commits():
    return ReaderTests("test_a_repair_carries_dirty_ledger_past_unpublished_commits")


def t_a_repair_restores_detached_caller_without_touching_dirty_bytes():
    return ReaderTests("test_a_repair_restores_detached_caller_without_touching_dirty_bytes")


def t_a_true_dirty_overlap_leaves_caller_ref_and_bytes_reachable():
    return ReaderTests("test_a_true_dirty_overlap_leaves_caller_ref_and_bytes_reachable")


def t_a_repair_keeps_the_callers_branch_and_unpublished_commit():
    return ReaderTests("test_a_repair_keeps_the_callers_branch_and_unpublished_commit")


def t_a_case_and_repair_given_as_lists_are_read_as_one_text():
    return ReaderTests("test_a_case_and_repair_given_as_lists_are_read_as_one_text")


def t_a_second_fix_ends_the_read():
    return unittest.TestSuite((
        ReaderTests("test_a_second_fix_ends_the_read"),
        ReaderTests("test_a_finding_repaired_in_a_shared_file_leaves_its_own_file_unchanged"),
        ReaderTests("test_a_finding_repaired_in_a_file_outside_the_findings_ends_the_read"),
        ReaderTests("test_a_flag_of_the_readers_bytes_holds_when_a_peer_landed_first"),
    ))


def t_a_later_flag_receipt_links_a_repair_landed_after_the_read():
    return ReaderTests("test_a_later_flag_receipt_links_a_repair_landed_after_the_read")


def t_the_stop_guard_reports_only_unread_fixes_made_here():
    return ReaderTests("test_the_stop_guard_reports_only_unread_fixes_made_here")


def t_the_read_goes_to_the_other_reader_with_no_wait():
    return ReaderTests("test_the_read_goes_to_the_other_reader_with_no_wait")


def t_a_sealed_record_names_the_provider_and_model_that_read():
    return ReaderTests("test_a_sealed_record_names_the_provider_and_model_that_read")


def t_the_repair_goes_back_to_the_reader_that_sealed():
    return ReaderTests("test_the_repair_goes_back_to_the_reader_that_sealed")


def t_the_gemini_reader_runs_where_agy_is():
    return ReaderTests("test_the_gemini_reader_runs_where_agy_is")


def t_the_gemini_repair_resumes_in_the_read_room():
    """The repair's resumed conversation finds the read's room and the checkout its prompt names (the real ssh scripts
    against an agy that behaves as measured on Archmagi 2026-12-19); the cases live beside the Gemini route's tests."""
    import sys
    utils = str(Path(__file__).resolve().parent.parent / "Utils")
    if utils not in sys.path:
        sys.path.insert(0, utils)
    import selftest_fresh_reader_gemini_route as GR
    return unittest.defaultTestLoader.loadTestsFromTestCase(GR.GeminiRepairResumesWhereTheReadRan)


def t_the_gemini_reader_runs_on_the_machine_the_router_names():
    """The cases live beside the Gemini route's tests: the read, the sealed record's machine, the repair."""
    import sys
    utils = str(Path(__file__).resolve().parent.parent / "Utils")
    if utils not in sys.path:
        sys.path.insert(0, utils)
    import selftest_fresh_reader_gemini_route as GR
    return unittest.TestSuite((
        GR.GeminiTransport("test_a_read_routed_to_the_other_machine_runs_there_though_agy_is_here"),
        GR.RouteCases("test_the_sealed_record_names_the_other_machine_that_read"),
        GR.GeminiPatchBack("test_a_read_that_ran_on_the_other_machine_is_repaired_there_though_agy_is_here"),
    ))


def t_the_gemini_read_and_the_repair_begin_with_a_title():
    return ReaderTests("test_the_gemini_read_and_the_repair_begin_with_a_title")


def t_every_sealed_caller_gets_the_gemini_route():
    return ReaderTests("test_every_sealed_caller_gets_the_gemini_route")


def t_when_codex_and_gemini_cannot_look_claude_reads():
    return ReaderTests("test_when_codex_and_gemini_cannot_look_claude_reads")


def t_the_claude_reader_keeps_the_read_blind():
    return ReaderTests("test_the_claude_reader_keeps_the_read_blind")


def t_the_claude_reader_runs_on_the_machine_the_router_names():
    return ReaderTests("test_the_claude_reader_runs_on_the_machine_the_router_names")


def t_the_claude_repair_resumes_the_claude_session():
    return ReaderTests("test_the_claude_repair_resumes_the_claude_session")


def t_a_withdrawn_finding_ends_the_read():
    return ReaderTests("test_a_withdrawn_finding_ends_the_read_without_a_repair")


def t_a_withdrawal_names_each_finding_it_drops_and_the_rest_are_repaired():
    return unittest.TestSuite((
        ReaderTests("test_a_withdrawal_names_each_finding_it_drops_and_the_rest_are_repaired"),
        ReaderTests("test_a_partial_withdrawal_still_requires_the_remaining_fix_flag"),
        ReaderTests("test_every_finding_withdrawn_by_its_path_ends_the_read_without_a_repair"),
    ))


def t_every_codex_call_carries_a_name_in_words_for_the_fleet_page():
    return ReaderTests("test_every_codex_call_carries_a_name_in_words_for_the_fleet_page")


def t_a_failed_codex_call_names_its_cause():
    return ReaderTests("test_a_failed_codex_call_names_its_cause")


def t_a_packet_over_the_input_cap_leaves_out_supporting_tests_largest_first():
    return ReaderTests("test_a_packet_over_the_input_cap_leaves_out_supporting_tests_largest_first")


def t_an_ordered_fix_passes_the_mod_off_and_none_does_not():
    return ReaderTests("test_an_ordered_fix_passes_the_mod_off_and_none_does_not")


def t_an_ordered_read_carries_its_order_into_the_repair_session():
    return ReaderTests("test_an_ordered_read_carries_its_order_into_the_repair_session")


def t_a_run_order_is_kept_when_no_switch_stands():
    return ReaderTests("test_a_run_order_is_kept_when_no_switch_stands")


def t_a_published_fix_is_read_off_the_advancing_list_and_offs_still_refuse():
    return ReaderTests("test_a_published_fix_is_read_off_the_advancing_list_and_offs_still_refuse")


def t_packet_reuses_its_page_reads():
    return ReaderTests("test_packet_reuses_its_page_reads")


def main():
    suite = unittest.TestSuite((
        t_a_sealed_snapshot_covers_unchanged_file_bytes(),
        t_a_packet_over_the_input_cap_leaves_out_supporting_tests_largest_first(),
        t_the_packet_contains_only_review_inputs(),
        ReaderTests("test_the_input_cap_never_drops_a_boundary_page"),
        ReaderTests("test_pages_are_selected_at_the_fix_commit"),
        t_the_mod_packet_contains_no_result_or_lock_history(),
        t_the_command_reads_beside_any_provider(),
        t_flagged_files_are_skipped(),
        ReaderTests("test_the_order_check_stops_resolved_reaches_the_router"),
        t_only_a_sealed_decision_counts(),
        ReaderTests("test_a_fix_cannot_be_read_in_its_maker_session"),
        t_a_second_fix_ends_the_read(),
        t_a_later_flag_receipt_links_a_repair_landed_after_the_read(),
        ReaderTests("test_repair_coverage_skips_only_covered_paths"),
        ReaderTests("test_repair_receipt_must_match_its_decision"),
        ReaderTests("test_a_gap_keeps_its_file_unflagged"),
        ReaderTests("test_a_gap_repair_demonstrates_red_before_publishing"),
        ReaderTests("test_blind_provider_refuses_a_tool_result"),
        t_a_failed_codex_call_names_its_cause(),
        ReaderTests("test_a_repair_that_has_not_published_says_so_and_how_to_finish"),
        t_an_answer_without_the_stamp_takes_the_stamped_published_repair(),
        t_a_repair_keeps_dirty_caller_bytes_and_skips_landed_commits(),
        t_a_repair_carries_dirty_ledger_past_unpublished_commits(),
        t_a_repair_restores_detached_caller_without_touching_dirty_bytes(),
        t_a_true_dirty_overlap_leaves_caller_ref_and_bytes_reachable(),
        t_a_repair_keeps_the_callers_branch_and_unpublished_commit(),
        ReaderTests("test_a_conflicting_replay_restores_the_callers_old_head"),
        ReaderTests("test_a_hand_committed_repair_with_no_stamp_is_unstamped_repair"),
        ReaderTests("test_an_unstamped_answer_without_a_stamped_repair_stays_unfinished"),
        ReaderTests("test_an_unstamped_answer_with_two_stamped_repairs_stays_unfinished"),
        t_the_stop_guard_reports_only_unread_fixes_made_here(),
        t_the_read_goes_to_the_other_reader_with_no_wait(),
        t_a_sealed_record_names_the_provider_and_model_that_read(),
        t_the_repair_goes_back_to_the_reader_that_sealed(),
        t_the_gemini_reader_runs_where_agy_is(),
        t_the_gemini_repair_resumes_in_the_read_room(),
        t_the_gemini_reader_runs_on_the_machine_the_router_names(),
        t_the_gemini_read_and_the_repair_begin_with_a_title(),
        t_every_sealed_caller_gets_the_gemini_route(),
        t_when_codex_and_gemini_cannot_look_claude_reads(),
        t_the_claude_reader_keeps_the_read_blind(),
        t_the_claude_reader_runs_on_the_machine_the_router_names(),
        t_the_claude_repair_resumes_the_claude_session(),
        t_a_withdrawn_finding_ends_the_read(),
        t_a_withdrawal_names_each_finding_it_drops_and_the_rest_are_repaired(),
        t_every_codex_call_carries_a_name_in_words_for_the_fleet_page(),
        ReaderTests("test_a_codex_fresh_read_asks_the_line"),
        ReaderTests("test_every_codex_call_of_the_reader_names_the_readers_model"),
        ReaderTests("test_check_stops_and_completed_normalize_dot_slash_and_abs_paths"),
        t_an_ordered_fix_passes_the_mod_off_and_none_does_not(),
        ReaderTests("test_a_homed_mods_files_read_as_that_mod"),
        ReaderTests("test_an_ordered_fix_passes_broad_stops_and_none_does_not"),
        t_an_ordered_read_carries_its_order_into_the_repair_session(),
        t_packet_reuses_its_page_reads(),
        t_a_run_order_is_kept_when_no_switch_stands(),
        t_a_published_fix_is_read_off_the_advancing_list_and_offs_still_refuse(),
        ReaderTests("test_mod_concept_checks_receive_version_inputs_in_packet"),
        ReaderTests("test_flag_kind_respects_supplied_root"),
        t_a_case_and_repair_given_as_lists_are_read_as_one_text(),
        ReaderTests("test_stop_guard_deduplicates_session_commits_and_skips_deleted_files"),
    ))
    return 0 if unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
